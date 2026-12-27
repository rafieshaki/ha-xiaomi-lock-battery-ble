"""Firmware of the lock: tells when a new version is out, never installs it."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from . import SerrureConfigEntry
from .entity import SerrureEntity
from .firmware import fetch_firmware, version_key

FIRST_CHECK = 120
INTERVAL = timedelta(days=1)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SerrureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FirmwareUpdate(entry.runtime_data, "firmware_xiaomi")])


class FirmwareUpdate(SerrureEntity, UpdateEntity):
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Leaves Xiaomi Miot the time to sign in after a restart.
        self.async_on_remove(async_call_later(self.hass, FIRST_CHECK, self._check))
        self.async_on_remove(
            async_track_time_interval(self.hass, self._check, INTERVAL)
        )

    async def _check(self, _now: datetime) -> None:
        await self.async_update()
        self.async_write_ha_state()

    async def async_update(self) -> None:
        """Also called by the homeassistant.update_entity action."""
        if (firmware := await fetch_firmware(self.hass)) is None:
            return
        self._attr_latest_version = firmware.latest
        self._attr_installed_version = firmware.installed

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        return version_key(latest_version) > version_key(installed_version)
