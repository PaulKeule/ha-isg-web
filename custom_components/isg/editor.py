"""State of the dropdown based time program editor (shared by select + button entities)."""
from __future__ import annotations

from typing import Callable

from homeassistant.exceptions import ServiceValidationError

from .const import DAYS, EDITOR_DAY_CHOICES, EDITOR_PROGRAMS, SLOT_EMPTY, SLOTS_PER_DAY, TIME_OFF
from .isg_client import text_to_quarters


def _q2t(q: int) -> str:
    return f"{q // 4:02d}:{q % 4 * 15:02d}"


def _pairs(values: list[int]) -> list[tuple[int, int]]:
    return [
        (values[i], values[i + 1])
        for i in range(0, len(values) - 1, 2)
        if values[i] < SLOT_EMPTY and values[i + 1] < SLOT_EMPTY
    ]


class ProgramEditor:
    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator
        self.program = next(iter(EDITOR_PROGRAMS))
        self.day = next(iter(EDITOR_DAY_CHOICES))
        self.slots: list[list[str]] = [[TIME_OFF, TIME_OFF] for _ in range(SLOTS_PER_DAY)]
        self.differing_days: list[str] = []
        self.dirty = False          # unsaved changes in the time dropdowns
        self._listeners: list[Callable[[], None]] = []

    # ----- listeners -----
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    # ----- loading -----
    @property
    def page(self) -> str:
        return EDITOR_PROGRAMS[self.program]

    def _day_pairs(self, idx: int) -> list[tuple[int, int]] | None:
        days = (self.coordinator.data or {}).get("programs", {}).get(self.page) or []
        if idx >= len(days):
            return None
        return _pairs(days[idx]["values"])

    def load(self) -> None:
        """Fill the time dropdowns with what the ISG has for the selected day(s)."""
        idxs = EDITOR_DAY_CHOICES[self.day]
        first = self._day_pairs(idxs[0]) or []
        self.slots = [[TIME_OFF, TIME_OFF] for _ in range(SLOTS_PER_DAY)]
        for i, (a, b) in enumerate(first[:SLOTS_PER_DAY]):
            self.slots[i] = [_q2t(a), _q2t(b)]
        self.differing_days = [
            DAYS[i] for i in idxs[1:] if (self._day_pairs(i) or []) != first
        ]
        self.dirty = False
        self._notify()

    def refresh_if_clean(self) -> None:
        """New data from the ISG: show it, unless the user is editing."""
        if not self.dirty:
            self.load()

    # ----- changes from the UI -----
    def set_program(self, program: str) -> None:
        self.program = program
        self.load()

    def set_day(self, day: str) -> None:
        self.day = day
        self.load()

    def set_slot(self, slot: int, which: int, value: str) -> None:
        self.slots[slot][which] = value
        self.dirty = True
        self._notify()

    # ----- writing -----
    def windows_text(self) -> str:
        parts = []
        for i, (a, b) in enumerate(self.slots, start=1):
            if a == TIME_OFF and b == TIME_OFF:
                continue
            if a == TIME_OFF or b == TIME_OFF:
                raise ServiceValidationError(f"Fenster {i}: bitte 'von' und 'bis' setzen oder beide auf –")
            parts.append(f"{a}-{b}")
        return ", ".join(parts) if parts else "aus"

    async def async_apply(self) -> None:
        text = self.windows_text()
        try:
            windows = text_to_quarters(text, SLOTS_PER_DAY)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        idxs = EDITOR_DAY_CHOICES[self.day]
        await self.coordinator.async_write_program(self.page, {i: windows for i in idxs})
        self.load()
