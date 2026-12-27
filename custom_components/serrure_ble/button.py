"""Button that starts a reading."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SerrureConfigEntry
from .entity import SerrureEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SerrureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ReadButton(entry.runtime_data, "lire")])


class ReadButton(SerrureEntity, ButtonEntity):
    _attr_icon = "mdi:battery-sync"

    async def async_press(self) -> None:
        await self.reader.async_read()
