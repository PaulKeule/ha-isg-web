"""Central polling of the ISG pages + verified writes."""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    INFO_PAGES,
    REFRESH_SECONDS,
    SLOT_EMPTY,
    SLOTS_PER_DAY,
    TIME_PROGRAMS,
    UNREACHABLE_ISSUE_AFTER,
)
from .isg_client import ISGClient, ISGConnectionError

_LOGGER = logging.getLogger(__name__)


def coerce(spec: dict, raw: Any):
    """Raw ISG string -> python value according to the param spec."""
    if raw is None:
        return None
    if spec.get("type") == "switch":
        try:
            return int(str(raw).strip()) == 1
        except ValueError:
            return None
    raw_dot = str(raw).strip().replace(",", ".")
    try:
        val = float(raw_dot)
    except ValueError:
        return None
    if int(spec.get("decimals", 0) or 0) == 0 and val == int(val):
        return int(val)
    return val


class ISGCoordinator(DataUpdateCoordinator[dict]):
    """data = {"values": {valX: v}, "info": {(SEC, LABEL): "text"},
               "programs": {page: [ {day, ids, values} ]}}"""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: ISGClient,
        pages: dict,
        params: dict,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"ISG {client.host}",
            update_interval=timedelta(seconds=REFRESH_SECONDS),
        )
        self.client = client
        self.entry = entry
        self.pages = pages          # settings pages {page: {"name": ...}}
        self.params = params        # {valX: spec}
        self.raw_html: dict[str, str] = {}   # last HTML per page (diagnostics)
        self.page_errors: dict[str, str] = {}
        self.info_page: dict[tuple[str, str], str] = {}   # info row -> page
        self._fail_count = 0
        self._issue_id = f"unreachable_{entry.entry_id}"

    # ----- pages to poll -----
    @property
    def settings_pages(self) -> list[str]:
        return sorted({spec["page"] for spec in self.params.values() if spec.get("page")})

    @property
    def all_pages(self) -> list[str]:
        return self.settings_pages + list(INFO_PAGES) + list(TIME_PROGRAMS)

    # ----- polling -----
    async def _async_update_data(self) -> dict:
        old = self.data or {"values": {}, "info": {}, "programs": {}}
        values = dict(old["values"])
        info = dict(old["info"])
        programs = dict(old["programs"])
        ok = 0
        self.page_errors = {}
        for page in self.all_pages:
            try:
                html = await self.client.fetch_page(page)
            except ISGConnectionError as err:
                self.page_errors[page] = str(err)
                # first page failing usually means the ISG is down: stop early
                if ok == 0 and len(self.page_errors) >= 2:
                    break
                continue
            ok += 1
            self.raw_html[page] = html
            self._apply_page(page, html, values, info, programs)

        if ok == 0:
            self._fail_count += 1
            if self._fail_count >= UNREACHABLE_ISSUE_AFTER:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    self._issue_id,
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="isg_unreachable",
                    translation_placeholders={
                        "host": self.client.host,
                        "minutes": str(self._fail_count * REFRESH_SECONDS // 60),
                    },
                )
            raise UpdateFailed(
                f"ISG {self.client.host} not reachable: "
                + "; ".join(self.page_errors.values())
            )

        if self._fail_count:
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
        self._fail_count = 0
        if self.page_errors:
            _LOGGER.debug("ISG: some pages failed: %s", self.page_errors)
        return {"values": values, "info": info, "programs": programs}

    def _apply_page(self, page, html, values, info, programs) -> None:
        if page in INFO_PAGES:
            for key, txt in ISGClient.parse_info_tables(html).items():
                info[key] = txt
                self.info_page.setdefault(key, page)
            return
        if page in TIME_PROGRAMS:
            parsed = ISGClient.parse_time_program(html)
            if parsed:
                programs[page] = parsed
            return
        raw = ISGClient.parse_values(html)
        for key, spec in self.params.items():
            if spec.get("page") == page and key in raw:
                values[key] = coerce(spec, raw[key])

    # ----- writing -----
    def format_for(self, key: str, value) -> str:
        spec = self.params.get(key, {})
        return ISGClient.format_value(value, int(spec.get("decimals", 0) or 0))

    async def _read_back(self, page: str) -> str:
        await asyncio.sleep(1)
        return await self.client.fetch_page(page)

    async def async_write_values(self, items: dict[str, Any]) -> None:
        """Write settings values and verify them by reading the page again."""
        formatted = {k: self.format_for(k, v) for k, v in items.items()}
        try:
            await self.client.write(formatted)
        except ISGConnectionError as err:
            raise HomeAssistantError(f"ISG nicht erreichbar: {err}") from err

        pages = {self.params[k]["page"] for k in items if k in self.params}
        data = {
            "values": dict(self.data["values"]),
            "info": self.data["info"],
            "programs": self.data["programs"],
        }
        mismatch: dict[str, tuple] = {}
        for attempt in range(2):
            mismatch = {}
            for page in pages:
                try:
                    html = await self._read_back(page)
                except ISGConnectionError as err:
                    raise HomeAssistantError(
                        f"Wert geschrieben, aber ISG antwortet nicht beim Nachlesen: {err}"
                    ) from err
                self.raw_html[page] = html
                self._apply_page(page, html, data["values"], {}, {})
            for k, wanted in items.items():
                got = data["values"].get(k)
                if not _same(wanted, got):
                    mismatch[k] = (wanted, got)
            if not mismatch:
                break
            await asyncio.sleep(2)

        self.async_set_updated_data(data)
        if mismatch:
            txt = ", ".join(
                f"{self.params.get(k, {}).get('name', k)}: gewünscht {w}, ISG meldet {g}"
                for k, (w, g) in mismatch.items()
            )
            _LOGGER.warning("ISG did not accept value(s): %s", txt)
            raise HomeAssistantError(f"ISG hat den Wert nicht übernommen ({txt})")

    async def async_write_program(self, page: str, day_windows: dict[int, list[tuple[int, int]]]) -> None:
        """Write time windows {day_index: [(start_q, end_q), ...]} and verify."""
        days = (self.data or {}).get("programs", {}).get(page)
        if not days:
            raise HomeAssistantError(f"Zeitprogramm {page} ist noch nicht gelesen")
        items: dict[str, str] = {}
        wanted: dict[int, list[int]] = {}
        for idx, windows in day_windows.items():
            ids = days[idx]["ids"]
            flat: list[int] = []
            for slot in range(min(SLOTS_PER_DAY, len(ids))):
                if slot < len(windows):
                    a, b = windows[slot]
                    items[ids[slot]] = f"{a};{b}"
                    flat += [a, b]
                else:
                    items[ids[slot]] = f"{SLOT_EMPTY};{SLOT_EMPTY}"
            wanted[idx] = flat
        try:
            await self.client.write(items)
        except ISGConnectionError as err:
            raise HomeAssistantError(f"ISG nicht erreichbar: {err}") from err

        programs = dict(self.data["programs"])
        bad: list[str] = []
        for attempt in range(2):
            try:
                html = await self._read_back(page)
            except ISGConnectionError as err:
                raise HomeAssistantError(
                    f"Zeiten geschrieben, aber ISG antwortet nicht beim Nachlesen: {err}"
                ) from err
            self.raw_html[page] = html
            parsed = ISGClient.parse_time_program(html)
            if parsed:
                programs[page] = parsed
            bad = [
                parsed[i]["day"]
                for i, flat in wanted.items()
                if not parsed or [v for v in parsed[i]["values"] if v < SLOT_EMPTY] != flat
            ]
            if not bad:
                break
            await asyncio.sleep(2)

        self.async_set_updated_data(
            {"values": self.data["values"], "info": self.data["info"], "programs": programs}
        )
        if bad:
            raise HomeAssistantError(
                "ISG hat das Zeitprogramm nicht übernommen für: " + ", ".join(bad)
            )


def _same(wanted, got) -> bool:
    if isinstance(wanted, bool) or isinstance(got, bool):
        return bool(wanted) == bool(got) and got is not None
    try:
        return abs(float(wanted) - float(got)) < 0.005
    except (TypeError, ValueError):
        return False


_NUM_RE = re.compile(r"^\s*(-?\d+(?:,\d+)?)\s*(.*?)\s*$")


def split_info_value(txt: str) -> tuple[Any, str | None]:
    """"99,6°C" -> (99.6, "°C"); "1" -> (1, None); "AUS" -> ("AUS", None)."""
    m = _NUM_RE.match(txt or "")
    if not m:
        return (txt, None)
    num = m.group(1)
    unit = m.group(2) or None
    if "," in num:
        return (float(num.replace(",", ".")), unit)
    return (int(num), unit)
