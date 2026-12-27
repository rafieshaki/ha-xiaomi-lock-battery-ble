"""Battery of a Xiaomi smart lock over Bluetooth, without Wi-Fi. Read only."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant

from .auto import AutoRead
from .const import CONF_LOCK_ENTITY, CONF_LTMK
from .reader import SerrureReader

PLATFORMS = [Platform.BUTTON, Platform.SENSOR, Platform.UPDATE]
type SerrureConfigEntry = ConfigEntry[SerrureReader]


async def async_setup_entry(hass: HomeAssistant, entry: SerrureConfigEntry) -> bool:
    entry.runtime_data = SerrureReader(
        hass, entry.data[CONF_ADDRESS], bytes.fromhex(entry.data[CONF_LTMK])
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if lock_entity := entry.options.get(CONF_LOCK_ENTITY):
        entry.async_on_unload(
            AutoRead(hass, entry.runtime_data, lock_entity).async_start()
        )
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SerrureConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: SerrureConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
