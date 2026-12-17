from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .const import DOMAIN
from .entity import ISGPageEntity, entity_name


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        ISGSwitchEntity(coordinator, entry, key, spec)
        for key, spec in coordinator.params.items()
        if spec.get("type") == "switch"
    )


class ISGSwitchEntity(ISGPageEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, entry, key: str, spec: dict):
        page = spec.get("page")
        super().__init__(coordinator, page, coordinator.pages.get(page, {}).get("name", f"?s={page}"))
        self._key = key
        self._attr_unique_id = f"isg_{entry.entry_id}_{key}"
        self._attr_name = entity_name(coordinator.hass, "switch", self._attr_unique_id, spec.get("name", key))

    @property
    def is_on(self):
        val = self.coordinator.data["values"].get(self._key)
        return None if val is None else bool(val)

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_write_values({self._key: True})

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_write_values({self._key: False})
