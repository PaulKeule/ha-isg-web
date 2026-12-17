"""'Übernehmen' button of the time program editor."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from .const import DOMAIN
from .select import editor_device


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([EditorApplyButton(data["coordinator"], data["editor"], entry)])


class EditorApplyButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_name = "Übernehmen"
    _attr_icon = "mdi:content-save"

    def __init__(self, coordinator, editor, entry):
        self._coordinator = coordinator
        self._editor = editor
        self._attr_unique_id = f"isg_{entry.entry_id}_editor_apply"
        self._attr_device_info = editor_device(coordinator)

    @property
    def available(self) -> bool:
        return self._coordinator.last_update_success

    async def async_press(self) -> None:
        await self._editor.async_apply()
