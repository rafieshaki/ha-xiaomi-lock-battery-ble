"""One reading = connect, log in, read the batteries, disconnect."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from bleak_retry_connector import (
    BleakClientWithServiceCache,
    clear_cache,
    establish_connection,
)
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import BATTERIES
from .protocol import LockAuthError, LockError, LockReader

_LOGGER = logging.getLogger(__name__)
TOTAL_TIMEOUT = 90
ATTEMPTS = 2
# Clear answers from the lock: trying again would not change anything.
FINAL_STEPS = ("response", "value")
# Result by failing step; any other step is a plain "failed".
STEP_RESULTS = {"not seen": "not_seen", "channels": "no_channels"}
RESULTS = [
    "never",
    "reading",
    "ok",
    "auth_refused",
    "not_seen",
    "no_channels",
    "timeout",
    "bluetooth",
    "failed",
]
RECONNECT_DELAY = 3


class SerrureReader:
    """Read on demand and keep the last result."""

    def __init__(self, hass: HomeAssistant, address: str, ltmk: bytes) -> None:
        self.hass = hass
        self.address = address
        self._ltmk = ltmk
        self._lock = asyncio.Lock()
        self._listeners: set[Callable[[], None]] = set()
        self.values: dict[str, int] = {}
        self.last_read: datetime | None = None
        self.result = "never"
        self.trace: dict[str, Any] = {}
        self.refused = False

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(update)
        return lambda: self._listeners.discard(update)

    @callback
    def _publish(self, result: str) -> None:
        self.result = result
        for update in list(self._listeners):
            update()

    async def async_read(self) -> bool:
        """One reading; returns True if it worked."""
        if self._lock.locked():
            return False
        async with self._lock:
            self.trace = {"start": dt_util.utcnow().isoformat()}
            self._publish("reading")
            try:
                async with asyncio.timeout(TOTAL_TIMEOUT):
                    values = await self._read()
            except LockAuthError as err:
                self.refused = True
                self._fail("auth_refused", err)
            except LockError as err:
                self._fail(STEP_RESULTS.get(err.step, "failed"), err)
            except TimeoutError as err:
                self._fail("timeout", err)
            except Exception as err:  # noqa: BLE001 - Bluetooth libraries
                self._fail("bluetooth", err)
            else:
                self.values.update(values)
                self.last_read = dt_util.utcnow()
                self.refused = False
                self._publish("ok")
                return True
        return False

    @callback
    def _fail(self, result: str, err: BaseException) -> None:
        self.trace["error"] = f"{type(err).__name__}: {err}"
        _LOGGER.warning("%s (%s)", result, self.trace["error"])
        self._publish(result)

    async def _connect(self, use_cache: bool) -> Any:
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            raise LockError("not seen")
        return await establish_connection(
            BleakClientWithServiceCache,
            device,
            self.address,
            max_attempts=2,
            use_services_cache=use_cache,
            ble_device_callback=lambda: bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            ),
        )

    async def _forget_services(self, client: Any) -> None:
        """Clear the cached characteristics (proxy and adapter)."""
        for clear in (lambda: client.clear_cache(), lambda: clear_cache(self.address)):
            try:
                await clear()
            except Exception as err:  # noqa: BLE001 - optional, depends on the adapter
                _LOGGER.debug("Bluetooth cache not cleared: %s", type(err).__name__)

    @staticmethod
    def _path(client: Any) -> str:
        """Proxy or adapter used, for the diagnostics."""
        for name in ("_connected_scanner", "_scanner"):
            scanner = getattr(client, name, None)
            if label := getattr(scanner, "name", None) or getattr(scanner, "source", None):
                return str(label)
        return type(getattr(client, "_backend", None)).__name__

    async def _read(self) -> dict[str, int]:
        """Read; on an empty characteristic list or a lost link, start over."""
        tries: list[dict[str, Any]] = []
        self.trace["attempts"] = tries
        last: Exception = LockError("connect")
        for attempt in range(1, ATTEMPTS + 1):
            info: dict[str, Any] = {"number": attempt}
            tries.append(info)
            if attempt > 1:
                await asyncio.sleep(RECONNECT_DELAY)
            client = None
            try:
                client = await self._connect(use_cache=attempt == 1)
                info["via"] = self._path(client)
                values = await self._session(client, info)
            except LockAuthError as err:
                info["error"] = str(err)
                raise
            except LockError as err:
                info["error"] = str(err)
                if err.step in FINAL_STEPS:
                    raise
                last = err
            except Exception as err:  # noqa: BLE001 - Bluetooth libraries
                info["error"] = f"{type(err).__name__}: {err}"
                last = err
            else:
                info["ok"] = True
                return values
            finally:
                if client is not None:
                    if "ok" not in info:
                        await self._forget_services(client)
                    await self._disconnect(client)
        raise last

    async def _disconnect(self, client: Any) -> None:
        try:
            await client.disconnect()
        except Exception as err:  # noqa: BLE001 - link already lost
            _LOGGER.debug("Disconnect: %s", type(err).__name__)

    async def _session(self, client: Any, info: dict[str, Any]) -> dict[str, int]:
        reader = LockReader(client, self._ltmk)
        info["steps"] = reader.steps
        self.trace["channels"] = reader.characteristics
        await reader.prepare()
        standard = await reader.read_standard_battery()
        self.trace["standard_battery"] = standard
        try:
            await reader.login()
            values = {
                name: await reader.read_property(*address)
                for name, address in BATTERIES.items()
            }
        except LockError as err:
            self.trace["login"] = str(err)
            if standard is None:
                raise
            return {"serrure": standard}
        for name, value in values.items():
            if not 0 <= value <= 100:
                raise LockError("value", f"{name}={value}")
        return values
