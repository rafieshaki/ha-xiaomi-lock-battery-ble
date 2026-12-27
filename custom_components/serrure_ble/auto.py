"""Automatic reading after each locking."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from .const import READ_DELAY, RETRY_DELAY
from .reader import SerrureReader

MOVING = ("unlocked", "unlocking", "locking", "open", "opening")


class AutoRead:
    """Wait for the end of the locking, read once, retry only once."""

    def __init__(self, hass: HomeAssistant, reader: SerrureReader, lock_entity: str) -> None:
        self.hass = hass
        self.lock_entity = lock_entity
        self.reader = reader
        self._cancel: Callable[[], None] | None = None

    @callback
    def async_start(self) -> Callable[[], None]:
        stop = async_track_state_change_event(self.hass, [self.lock_entity], self._changed)

        @callback
        def unload() -> None:
            stop()
            self._clear()

        return unload

    @callback
    def _clear(self) -> None:
        if self._cancel is not None:
            self._cancel()
            self._cancel = None

    @callback
    def _schedule(self, delay: int, retry: bool) -> None:
        self._clear()

        async def run(_now: datetime) -> None:
            self._cancel = None
            # Key rejected: do not insist, only the button can try again.
            if self.reader.refused:
                return
            if await self.reader.async_read() or not retry or self.reader.refused:
                return
            if self._cancel is None:
                self._schedule(RETRY_DELAY, False)

        self._cancel = async_call_later(self.hass, delay, run)

    @callback
    def _changed(self, event: Event) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if old is None or new is None or old.state == new.state:
            return
        if new.state == "locked" and old.state in MOVING:
            self._schedule(READ_DELAY, True)
        elif new.state in MOVING:
            # The lock moved again before the reading: wait for the next locking.
            self._clear()
