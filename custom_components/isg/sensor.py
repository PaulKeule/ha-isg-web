"""Read-only values from the ISG info pages (1,0 Anlage, 1,1 Wärmepumpe)."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory

from .const import DOMAIN, INFO_ENABLED, INFO_PAGES
from .coordinator import split_info_value
from .entity import ISGPageEntity, entity_name, slug

_ENERGY_FACTOR = {"Wh": 0.001, "kWh": 1.0, "MWh": 1000.0}


def _classes(section: str, label: str, unit: str | None):
    if unit == "°C":
        return SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT
    if unit in _ENERGY_FACTOR:
        return SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING
    if unit == "h":
        return SensorDeviceClass.DURATION, SensorStateClass.TOTAL_INCREASING
    if unit == "Hz":
        return SensorDeviceClass.FREQUENCY, SensorStateClass.MEASUREMENT
    if unit == "m³/h":
        return SensorDeviceClass.VOLUME_FLOW_RATE, SensorStateClass.MEASUREMENT
    if unit == "%":
        if "FEUCHTE" in label:
            return SensorDeviceClass.HUMIDITY, SensorStateClass.MEASUREMENT
        return None, SensorStateClass.MEASUREMENT
    return None, SensorStateClass.MEASUREMENT


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    entities = []
    for (section, label), txt in coordinator.data["info"].items():
        value, unit = split_info_value(txt)
        if isinstance(value, str):
            continue  # text-only rows are not useful as sensors
        page = coordinator.info_page.get((section, label), "1,0")
        entities.append(ISGInfoSensor(coordinator, entry, page, section, label, unit))
    async_add_entities(entities)


class ISGInfoSensor(ISGPageEntity, SensorEntity):
    def __init__(self, coordinator, entry, page, section, label, unit):
        super().__init__(coordinator, page, INFO_PAGES.get(page, f"?s={page}"))
        self._row = (section, label)
        self._unit = unit
        # same unique_id scheme as the 0.3.1 "Heizstufe" sensor
        self._attr_unique_id = f"{entry.entry_id}_info_{slug(section)}_{slug(label)}"
        self._attr_name = entity_name(
            coordinator.hass, "sensor", self._attr_unique_id, label
        )
        self._attr_native_unit_of_measurement = unit
        dc, sc = _classes(section, label, unit)
        self._attr_device_class = dc
        self._attr_state_class = sc
        if (section, label) not in INFO_ENABLED:
            # mostly duplicates of the Modbus integration
            self._attr_entity_registry_enabled_default = False
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        txt = self.coordinator.data["info"].get(self._row)
        if txt is None:
            return None
        value, unit = split_info_value(txt)
        if isinstance(value, str):
            return None
        if unit != self._unit and unit in _ENERGY_FACTOR and self._unit in _ENERGY_FACTOR:
            value = value * _ENERGY_FACTOR[unit] / _ENERGY_FACTOR[self._unit]
        return value

    @property
    def extra_state_attributes(self):
        return {"isg_section": self._row[0], "isg_page": self._page}
