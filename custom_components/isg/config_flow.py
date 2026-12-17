from __future__ import annotations
from typing import Any, Dict, Optional, List
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from .const import (
    DOMAIN,
    KNOWN_PAGES,
    AUTO_DISCOVER_ENABLED,
    AUTO_DISCOVER_PERSIST,
    AUTO_DISCOVER_SPARAMS,
)

NUM = re.compile(r"\d+")

def _parse_sparams(text: str) -> List[str]:
    """
    Accepts ISG page codes separated by space, semicolon or newline,
    e.g. "4,1  4,1,1; 3,6". Returns ["4,1", "4,1,1", "3,6"].
    """
    out: List[str] = []
    for m in re.findall(r"\d+(?:,\d+){1,2}", text or ""):
        if m not in out:
            out.append(m)
    return out

def _sparams_to_text(lst: List[str]) -> str:
    return ", ".join(lst or [])

class ISGConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: Optional[Dict[str, Any]] = None) -> FlowResult:
        errors: Dict[str, str] = {}
        if user_input is not None:
            host = (user_input.get("host") or "").strip()
            if not host:
                errors["host"] = "required"
            else:
                await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()
                errors.update(await self._async_check_isg(host))
            if not errors:
                return self.async_create_entry(title=f"ISG ({host})", data={"host": host})
        schema = vol.Schema({vol.Required("host"): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def _async_check_isg(self, host: str) -> Dict[str, str]:
        """Make sure an ISG web UI answers at this address."""
        from homeassistant.helpers.aiohttp_client import async_get_clientsession
        from .isg_client import ISGClient, ISGConnectionError

        client = ISGClient(host, async_get_clientsession(self.hass))
        try:
            html = await client.fetch_page("1,0")
        except ISGConnectionError:
            return {"base": "cannot_connect"}
        if not ISGClient.parse_info_tables(html):
            return {"base": "not_isg"}
        return {}

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        return ISGOptionsFlow(config_entry)

class ISGOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, entry: config_entries.ConfigEntry) -> None:
        self._entry = entry

    async def async_step_init(self, user_input: Optional[Dict[str, Any]] = None) -> FlowResult:
        return await self.async_step_pages(user_input)

    async def async_step_pages(self, user_input: Optional[Dict[str, Any]]) -> FlowResult:
        opts = self._entry.options or {}
        current_enabled = bool(opts.get("auto_discover_enabled", AUTO_DISCOVER_ENABLED))
        current_persist = bool(opts.get("auto_discover_persist", AUTO_DISCOVER_PERSIST))
        current_sparams = opts.get("auto_discover_sparams", AUTO_DISCOVER_SPARAMS)
        if not isinstance(current_sparams, list):
            current_sparams = AUTO_DISCOVER_SPARAMS

        # Pages already configured but not in the catalog (entered by hand earlier)
        extra_current = [p for p in current_sparams if p not in KNOWN_PAGES]

        errors: Dict[str, str] = {}

        if user_input is not None:
            enabled = bool(user_input.get("auto_discover_enabled"))
            persist = bool(user_input.get("auto_discover_persist"))
            selected = list(user_input.get("pages") or [])
            extra = _parse_sparams(user_input.get("extra_pages", ""))
            sparams = []
            for p in selected + extra:
                if p not in sparams:
                    sparams.append(p)

            if enabled and not sparams:
                errors["pages"] = "no_pages"

            if not errors:
                data = {
                    "auto_discover_enabled": enabled,
                    "auto_discover_persist": persist,
                    "auto_discover_sparams": sparams[:50],  # safety cap
                }
                return self.async_create_entry(title="", data=data)

        page_options = [
            SelectOptionDict(value=code, label=f"{label}  ({code})")
            for code, label in KNOWN_PAGES.items()
        ]
        schema = vol.Schema(
            {
                vol.Optional(
                    "pages",
                    default=[p for p in current_sparams if p in KNOWN_PAGES],
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=page_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    "extra_pages", default=_sparams_to_text(extra_current)
                ): str,
                vol.Required("auto_discover_enabled", default=current_enabled): bool,
                vol.Required("auto_discover_persist", default=current_persist): bool,
            }
        )
        return self.async_show_form(step_id="pages", data_schema=schema, errors=errors)
