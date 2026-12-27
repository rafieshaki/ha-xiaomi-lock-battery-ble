"""Fetch the Bluetooth key through Xiaomi Miot, already signed in to the account."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from .const import MIOT_DOMAIN, MODEL


class KeyUnavailable(Exception):
    """`reason` is a translation key of the form."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


async def fetch_key(hass: HomeAssistant) -> tuple[str, str, int]:
    """(address, hex key, encryption type). Nothing is logged."""
    entities = (hass.data.get(MIOT_DOMAIN) or {}).get("entities") or {}
    device = None
    for entity in list(entities.values()):
        candidate = getattr(entity, "device", None)
        if candidate is not None and getattr(candidate, "model", None) == MODEL:
            device = candidate
            break
    if device is None:
        raise KeyUnavailable("no_lock")
    cloud = getattr(device, "cloud", None)
    if cloud is None or not device.info.mac:
        raise KeyUnavailable("no_cloud")
    try:
        answer = await cloud.async_request_api(
            "share/askbluetoothkey",
            {"type": "own", "did": str(device.did), "keyid": 0},
            debug=False,
        )
    except Exception as err:  # noqa: BLE001 - Miot's own errors
        raise KeyUnavailable("cloud_error") from err
    if not isinstance(answer, dict):
        raise KeyUnavailable("cloud_error")
    for part in (answer, answer.get("result"), answer.get("data")):
        if isinstance(part, dict) and part.get("key"):
            return device.info.mac.upper(), str(part["key"]), int(part.get("encrypt_type") or 0)
    raise KeyUnavailable("no_key")
