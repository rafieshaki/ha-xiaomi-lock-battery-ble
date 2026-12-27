"""Latest firmware published by Xiaomi. Asks the server only, never the lock."""

from __future__ import annotations

from dataclasses import dataclass
import re

from homeassistant.core import HomeAssistant

from .const import MIOT_DOMAIN, MODEL


@dataclass(slots=True)
class Firmware:
    """`installed` is what the Xiaomi account last knew about the lock."""

    installed: str | None
    latest: str


def version_key(version: str) -> tuple[int, ...]:
    """2.7.0_0029 -> (2, 7, 0, 29)."""
    return tuple(int(part) for part in re.findall(r"\d+", version))


async def fetch_firmware(hass: HomeAssistant) -> Firmware | None:
    """None if Miot is not ready or if the server has no clear answer."""
    entities = (hass.data.get(MIOT_DOMAIN) or {}).get("entities") or {}
    for entity in list(entities.values()):
        device = getattr(entity, "device", None)
        cloud = getattr(device, "cloud", None)
        info = getattr(device, "info", None)
        if cloud is None or getattr(info, "model", None) != MODEL:
            continue
        try:
            answer = await cloud.async_request_api(
                "v2/device/latest_ver", {"model": MODEL}, debug=False
            )
        except Exception:  # noqa: BLE001 - Miot's own errors
            return None
        result = answer.get("result") if isinstance(answer, dict) else None
        version = result.get("version") if isinstance(result, dict) else None
        if not isinstance(version, str) or not version_key(version):
            return None
        return Firmware(getattr(info, "firmware_version", None) or None, version)
    return None
