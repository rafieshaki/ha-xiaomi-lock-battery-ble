"""Diagnostics, without the Bluetooth key."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import SerrureConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SerrureConfigEntry
) -> dict[str, Any]:
    reader = entry.runtime_data
    return {
        "result": reader.result,
        "values": reader.values,
        "last_read": reader.last_read.isoformat() if reader.last_read else None,
        "trace": reader.trace,
    }
