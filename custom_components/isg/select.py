"""Dropdowns of the time program editor."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DEVICE_MANUFACTURER, DEVICE_MODEL, DOMAIN, EDITOR_DAY_CHOICES, EDITOR_PROGRAMS, TIME_OPTIONS


def editor_device(coordinator) -> DeviceInfo:
    host = coordinator.client.host
    return DeviceInfo(
        identifiers={(DOMAIN, f"isg_{host}_editor")},
        name="ISG – Zeitprogramm-Editor",
        manufacturer=DEVICE_MANUFACTURER,
        model=DEVICE_MODEL,
        configuration_url=f"http://{host}/?s=3,0",
    )


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    editor = data["editor"]
    coordinator = data["coordinator"]
    ents = [
        EditorSelect(coordinator, editor, entry, "program", "Programm", list(EDITOR_PROGRAMS), "mdi:format-list-bulleted"),
        EditorSelect(coordinator, editor, entry, "day", "Tag", list(EDITOR_DAY_CHOICES), "mdi:calendar-week"),
    ]
    for slot in range(3):
        for which, label in ((0, "von"), (1, "bis")):
            ents.append(
                EditorSelect(
                    coordinator, editor, entry, f"w{slot + 1}_{label}",
                    f"Fenster {slot + 1} {label}", TIME_OPTIONS,
                    "mdi:clock-start" if which == 0 else "mdi:clock-end",
                    slot=slot, which=which,
                )
            )
    async_add_entities(ents)


class EditorSelect(SelectEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator, editor, entry, key, name, options, icon, slot=None, which=None):
        self._coordinator = coordinator
        self._editor = editor
        self._key = key
        self._slot = slot
        self._which = which
        self._attr_unique_id = f"isg_{entry.entry_id}_editor_{key}"
        self._attr_name = name
        self._attr_options = options
        self._attr_icon = icon
        self._attr_device_info = editor_device(coordinator)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._editor.add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        return self._coordinator.last_update_success

    @property
    def current_option(self):
        if self._key == "program":
            return self._editor.program
        if self._key == "day":
            return self._editor.day
        return self._editor.slots[self._slot][self._which]

    @property
    def extra_state_attributes(self):
        if self._key == "day":
            # always present (possibly empty) so dashboards/Spook find the attribute
            return {"abweichende_tage": list(self._editor.differing_days)}
        return None

    async def async_select_option(self, option: str) -> None:
        if self._key == "program":
            self._editor.set_program(option)
        elif self._key == "day":
            self._editor.set_day(option)
        else:
            self._editor.set_slot(self._slot, self._which, option)
