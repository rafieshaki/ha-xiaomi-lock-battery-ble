"""Common entity base."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MODEL
from .reader import SerrureReader


class SerrureEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, reader: SerrureReader, key: str) -> None:
        self.reader = reader
        self._attr_translation_key = key
        self._attr_unique_id = f"{reader.address}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, reader.address)},
            name="Xiaomi lock (Bluetooth)",
            manufacturer="Xiaomi",
            model=MODEL,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.reader.async_add_listener(self.async_write_ha_state))
