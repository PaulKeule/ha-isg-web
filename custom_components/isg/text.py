"""Time programs (Heizen, Warmwasser, Lüfter) as one text field per weekday."""
from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.const import EntityCategory
from homeassistant.exceptions import ServiceValidationError

from .const import DAYS, DOMAIN, SLOTS_PER_DAY, TIME_PROGRAMS
from .isg_client import TIME_WINDOWS_PATTERN, quarters_to_text, text_to_quarters
from .entity import ISGPageEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    entities = []
    for page, (key, name, enabled) in TIME_PROGRAMS.items():
        days = coordinator.data["programs"].get(page)
        if not days:
            continue
        for idx, day in enumerate(days[:7]):
            entities.append(ISGTimeProgramText(coordinator, entry, page, key, name, enabled, idx, day["day"]))
    async_add_entities(entities)


class ISGTimeProgramText(ISGPageEntity, TextEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = TextMode.TEXT
    _attr_native_max = 60
    _attr_native_min = 0
    _attr_pattern = TIME_WINDOWS_PATTERN
    _attr_icon = "mdi:clock-time-four-outline"

    def __init__(self, coordinator, entry, page, key, program_name, enabled, idx, day_name):
        super().__init__(coordinator, page, program_name)
        self._idx = idx
        self._attr_unique_id = f"isg_{entry.entry_id}_prog_{key}_{idx}"
        self._attr_name = DAYS[idx] if idx < len(DAYS) else day_name
        self._attr_entity_registry_enabled_default = enabled

    def _day(self):
        days = self.coordinator.data["programs"].get(self._page) or []
        return days[self._idx] if self._idx < len(days) else None

    @property
    def native_value(self):
        day = self._day()
        return None if day is None else quarters_to_text(day["values"])

    @property
    def extra_state_attributes(self):
        return {"format": "06:00-19:00 oder 06:00-09:00, 12:00-15:00 (max. 3 Fenster, Viertelstunden) oder aus"}

    async def async_set_value(self, value: str) -> None:
        try:
            windows = text_to_quarters(value, SLOTS_PER_DAY)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        await self.coordinator.async_write_program(self._page, {self._idx: windows})
