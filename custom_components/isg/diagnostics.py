"""Download diagnostics: settings, parsed values and the raw ISG pages."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator = data.get("coordinator")
    if coordinator is None:
        return {"entry": {"data": dict(entry.data), "options": dict(entry.options)}, "loaded": False}
    d = coordinator.data or {}
    return {
        "entry": {"data": dict(entry.data), "options": dict(entry.options)},
        "last_update_success": coordinator.last_update_success,
        "page_errors": coordinator.page_errors,
        "pages": coordinator.pages,
        "params": coordinator.params,
        "values": d.get("values", {}),
        "info": {f"{s} | {l}": v for (s, l), v in d.get("info", {}).items()},
        "programs": d.get("programs", {}),
        "raw_html": coordinator.raw_html,
    }
