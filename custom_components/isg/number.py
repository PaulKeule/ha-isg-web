from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory

from .const import DOMAIN
from .entity import ISGPageEntity, entity_name

# NOTE: "K" is a temperature *difference* -> no device class (HA would treat it as Kelvin)
NUMBER_DEVICE_CLASS = {
    "°C": NumberDeviceClass.TEMPERATURE,
    "min": NumberDeviceClass.DURATION,
    "h": NumberDeviceClass.DURATION,
    "s": NumberDeviceClass.DURATION,
    "d": NumberDeviceClass.DURATION,
    "m³/h": NumberDeviceClass.VOLUME_FLOW_RATE,
}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    entities = [
        ISGNumberEntity(coordinator, entry, key, spec)
        for key, spec in coordinator.params.items()
        if spec.get("type") == "number"
    ]
    async_add_entities(entities)


class ISGNumberEntity(ISGPageEntity, NumberEntity):
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, entry, key: str, spec: dict):
        page = spec.get("page")
        super().__init__(coordinator, page, coordinator.pages.get(page, {}).get("name", f"?s={page}"))
        self._key = key
        self._spec = spec
        self._attr_unique_id = f"isg_{entry.entry_id}_{key}"
        self._attr_name = entity_name(coordinator.hass, "number", self._attr_unique_id, spec.get("name", key))
        self._attr_native_min_value = spec.get("min", 0)
        self._attr_native_max_value = spec.get("max", 100)
        self._attr_native_step = spec.get("step", 1)
        unit = spec.get("unit") or None
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = NUMBER_DEVICE_CLASS.get(unit)

    @property
    def native_value(self):
        val = self.coordinator.data["values"].get(self._key)
        return float(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else None

    async def async_set_native_value(self, value: float) -> None:
        decimals = int(self._spec.get("decimals", 0) or 0)
        to_write = round(float(value), decimals) if decimals else int(round(value))
        await self.coordinator.async_write_values({self._key: to_write})
