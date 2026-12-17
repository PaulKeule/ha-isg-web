"""Stiebel Eltron ISG Local – web based access to the ISG."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .auto_discover import async_autodiscover_pages
from .const import (
    AUTO_DISCOVER_ENABLED,
    AUTO_DISCOVER_PERSIST,
    AUTO_DISCOVER_SPARAMS,
    DAY_KEYS,
    DOMAIN,
    PAGES as BASE_PAGES,
    PARAMS as BASE_PARAMS,
    PROGRAM_KEYS,
    SLOTS_PER_DAY,
)
from .coordinator import ISGCoordinator
from .editor import ProgramEditor
from .isg_client import ISGClient, text_to_quarters
from .page_loader import async_build_runtime_catalog
from .storage import async_migrate_storage
from .unit_overrides import async_load_unit_overrides

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[str] = ["number", "switch", "sensor", "text", "select", "button"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SET_TIME_PROGRAM = "set_time_program"
SET_TIME_PROGRAM_SCHEMA = vol.Schema(
    {
        vol.Required("program"): vol.In(list(PROGRAM_KEYS)),
        vol.Required("days"): vol.All(cv.ensure_list, [vol.In(DAY_KEYS)]),
        vol.Required("windows"): cv.string,
        vol.Optional("config_entry_id"): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config) -> bool:
    async def _set_time_program(call: ServiceCall) -> None:
        entries = hass.data.get(DOMAIN, {})
        entry_id = call.data.get("config_entry_id")
        if entry_id:
            data = entries.get(entry_id)
        else:
            data = next(iter(entries.values()), None)
        if not data:
            raise ServiceValidationError("Keine geladene ISG-Integration gefunden")
        try:
            windows = text_to_quarters(call.data["windows"], SLOTS_PER_DAY)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        page = PROGRAM_KEYS[call.data["program"]]
        day_windows = {DAY_KEYS.index(d): windows for d in call.data["days"]}
        await data["coordinator"].async_write_program(page, day_windows)

    hass.services.async_register(
        DOMAIN, SERVICE_SET_TIME_PROGRAM, _set_time_program, schema=SET_TIME_PROGRAM_SCHEMA
    )
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await async_migrate_storage(hass)
    pages, params = await async_build_runtime_catalog(hass, BASE_PAGES, BASE_PARAMS)

    host = entry.data["host"]
    client = ISGClient(host, async_get_clientsession(hass))

    opt = entry.options
    enabled = opt.get("auto_discover_enabled", AUTO_DISCOVER_ENABLED)
    persist = opt.get("auto_discover_persist", AUTO_DISCOVER_PERSIST)
    sparams = opt.get("auto_discover_sparams", AUTO_DISCOVER_SPARAMS)
    if not isinstance(sparams, list):
        sparams = AUTO_DISCOVER_SPARAMS

    if enabled and sparams:
        auto_pages, auto_params = await async_autodiscover_pages(hass, client, sparams, persist=persist)
        pages.update(auto_pages or {})
        params.update(auto_params or {})

    # Only keep params of selected pages (+ base page), so deselected pages disappear
    wanted_pages = set(sparams) | set(BASE_PAGES)
    params = {k: v for k, v in params.items() if v.get("page") in wanted_pages}

    # Keep the entity type of the base params stable (WW-ECO stays a switch)
    for vid, base in BASE_PARAMS.items():
        if vid in params and params[vid].get("type") != base.get("type"):
            params[vid]["type"] = base["type"]

    try:
        unit_map = await async_load_unit_overrides(hass)
        for vid, unit in (unit_map or {}).items():
            if vid in params:
                params[vid]["unit"] = unit
    except Exception as e:  # noqa: BLE001
        _LOGGER.warning("ISG: failed to apply unit overrides: %s", e)

    coordinator = ISGCoordinator(hass, entry, client, pages, params)
    await coordinator.async_config_entry_first_refresh()

    editor = ProgramEditor(coordinator)
    editor.load()
    entry.async_on_unload(coordinator.async_add_listener(editor.refresh_if_clean))
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {"coordinator": coordinator, "editor": editor}
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok
