"""Shared entity base and naming helpers."""
from __future__ import annotations

import re

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_MANUFACTURER, DEVICE_MODEL, DEVICE_NAME, DOMAIN
from .coordinator import ISGCoordinator

# Abbreviations that stay upper case in readable names
_KEEP_UPPER = {"WW", "NE", "HK", "AT", "ECO", "SG", "ISG", "WM", "WP", "AUS", "EIN"}


def pretty_name(raw: str) -> str:
    """"RAUMTEMP. TAG" -> "Raumtemp. Tag", "NE STUFE WW" -> "NE Stufe WW"."""
    if not raw or not raw.isupper():
        return raw

    def repl(m: re.Match) -> str:
        w = m.group(0)
        if w in _KEEP_UPPER or len(w) == 1:
            return w
        return w[0] + w[1:].lower()

    return re.sub(r"[A-ZÄÖÜß]+", repl, raw)


def slug(s: str) -> str:
    s = s.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def entity_name(hass, domain: str, unique_id: str, raw: str) -> str:
    """Existing entities keep their old (raw) name, new ones get a readable one."""
    if er.async_get(hass).async_get_entity_id(domain, DOMAIN, unique_id):
        return raw
    return pretty_name(raw)


class ISGPageEntity(CoordinatorEntity[ISGCoordinator]):
    """Entity that belongs to one ISG page (= one HA device)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ISGCoordinator, page: str, page_name: str) -> None:
        super().__init__(coordinator)
        host = coordinator.client.host
        self._page = page
        # identifiers unchanged from earlier versions -> devices keep user names
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"isg_{host}_{page}")},
            name=f"ISG – {page_name}",
            manufacturer=DEVICE_MANUFACTURER,
            model=DEVICE_MODEL,
            configuration_url=f"http://{host}/?s={page}",
        )
