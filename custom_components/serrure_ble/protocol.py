"""Bluetooth reader for Xiaomi locks (security chip login + MIoT spec).

Read only: this module can only build GET frames. It contains no command that
writes a setting, locks or unlocks.

Adapted from mehesbalazs/xiaomi-scooter-4-pro-2 (MIT, see THIRD_PARTY_NOTICES.md).
"""

from __future__ import annotations

import asyncio
import hashlib
import zlib
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESCCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def _uuid(short: int) -> str:
    return f"0000{short:04x}-0000-1000-8000-00805f9b34fb"


CONTROL = _uuid(0x0010)
LOGIN = _uuid(0x0016)
SPEC_WRITE = _uuid(0x001A)
SPEC_NOTIFY = _uuid(0x001B)
STD_BATTERY = _uuid(0x2A19)

LTMK_IV = bytes.fromhex("7aa4c68c590d4031b980d98b41023800")
SALT = b"smartcfg-login-salt"
INFO = b"smartcfg-login-info"
LOGIN_NONCE = bytes(range(16, 28))
READY = bytes.fromhex("00000101")
RECEIVED = bytes.fromhex("00000100")
DIRECT_ACK = bytes.fromhex("00000300")
FRAME = 18
STEP_TIMEOUT = 8.0


class LockError(Exception):
    """Communication failure; `step` tells at which stage."""

    def __init__(self, step: str, detail: str = "") -> None:
        super().__init__(f"{step}: {detail}" if detail else step)
        self.step = step
        self.detail = detail


class LockAuthError(LockError):
    """The lock rejected the key."""


def decrypt_ltmk(encrypt_type: int, key_hex: str, pin: str | None) -> bytes:
    """Key from the Xiaomi account -> 32-byte key."""
    raw = bytes.fromhex(key_hex)
    if encrypt_type == 0:
        key = raw
    elif encrypt_type == 1:
        if not pin:
            raise ValueError("pin")
        dec = Cipher(
            algorithms.AES(hashlib.md5(pin.encode()).digest()), modes.CBC(LTMK_IV)
        ).decryptor()
        key = dec.update(raw) + dec.finalize()
    else:
        raise ValueError(f"encrypt_type {encrypt_type}")
    if len(key) != 32:
        raise ValueError(f"length {len(key)}")
    return key


def build_get(siid: int, piid: int, tid: int) -> bytes:
    body = bytes([siid]) + piid.to_bytes(2, "little")
    length = (6 + len(body)) | 0x2000
    return length.to_bytes(2, "little") + tid.to_bytes(2, "little") + b"\x02\x01" + body


def parse_get(frame: bytes, siid: int, piid: int) -> int:
    """Integer value of a GET answer (op 3)."""
    if len(frame) < 11 or frame[4] != 3:
        raise LockError("response", f"op={frame[4] if len(frame) > 4 else '?'}")
    if frame[6] != siid or int.from_bytes(frame[7:9], "little") != piid:
        raise LockError("response", "other property")
    status = int.from_bytes(frame[9:11], "little")
    if status:
        raise LockError("response", f"code {status}")
    if len(frame) < 13:
        raise LockError("response", "no value")
    size = int.from_bytes(frame[11:13], "little") & 0x0FFF
    value = frame[13 : 13 + size]
    if not value or len(value) != size:
        raise LockError("response", "truncated value")
    return int.from_bytes(value, "little")


class LockReader:
    """One reading session on a connected Bleak client."""

    def __init__(self, client: Any, ltmk: bytes) -> None:
        self._client = client
        self._ltmk = ltmk
        self._queues: dict[str, asyncio.Queue[bytes]] = {}
        self._spec: asyncio.Queue[tuple[str, bytes]] = asyncio.Queue()
        self._no_response: dict[str, bool] = {}
        self._counter = 0
        self._tid = 0
        self._keys: tuple[bytes, bytes, bytes, bytes] | None = None
        self.steps: list[str] = []
        self.characteristics: list[str] = []

    async def _write(self, uuid: str, data: bytes) -> None:
        await self._client.write_gatt_char(
            uuid, data, response=not self._no_response.get(uuid, True)
        )

    async def _get(self, uuid: str, step: str, wait: float = STEP_TIMEOUT) -> bytes:
        try:
            return await asyncio.wait_for(self._queues[uuid].get(), wait)
        except TimeoutError as err:
            raise LockError(step, "no answer") from err

    async def prepare(self) -> None:
        """List the characteristics and subscribe to the answers."""
        found: dict[str, Any] = {}
        for service in self._client.services:
            for char in service.characteristics:
                uuid = str(char.uuid).lower()
                props = list(char.properties)
                self.characteristics.append(
                    f"{str(service.uuid)[4:8]}/{uuid[4:8]} {','.join(props)}"
                )
                found.setdefault(uuid, char)
                self._no_response[uuid] = "write-without-response" in props
        missing = [u[4:8] for u in (CONTROL, LOGIN) if u not in found]
        if missing:
            raise LockError("channels", "missing: " + ", ".join(missing))
        self.has_standard_battery = STD_BATTERY in found
        self.has_spec = SPEC_WRITE in found and SPEC_NOTIFY in found
        for uuid in (CONTROL, LOGIN):
            queue: asyncio.Queue[bytes] = asyncio.Queue()
            self._queues[uuid] = queue
            await self._client.start_notify(
                uuid, lambda _s, d, q=queue: q.put_nowait(bytes(d))
            )
        if self.has_spec:
            for uuid in (SPEC_WRITE, SPEC_NOTIFY):
                props = list(found[uuid].properties)
                if "notify" in props or "indicate" in props:
                    await self._client.start_notify(
                        uuid, lambda _s, d, u=uuid: self._spec.put_nowait((u, bytes(d)))
                    )
        self.steps.append("channels")

    async def read_standard_battery(self) -> int | None:
        """Standard Bluetooth battery level, if the lock exposes it without login."""
        if not self.has_standard_battery:
            return None
        try:
            value = bytes(await self._client.read_gatt_char(STD_BATTERY))
        except Exception:  # noqa: BLE001 - optional, the login takes over
            return None
        if value and value[0] <= 100:
            self.steps.append("standard battery")
            return value[0]
        return None

    async def _send_login(self, kind: int, payload: bytes, step: str) -> None:
        count = (len(payload) + FRAME - 1) // FRAME
        await self._write(LOGIN, bytes([0, 0, 0, kind]) + count.to_bytes(2, "little"))
        if (answer := await self._get(LOGIN, step)) != READY:
            raise LockError(step, answer.hex())
        chunks = [payload[i : i + FRAME] for i in range(0, len(payload), FRAME)]
        for num, chunk in enumerate(chunks, 1):
            await self._write(LOGIN, num.to_bytes(2, "little") + chunk)
        for _ in range(3):
            answer = await self._get(LOGIN, step)
            if answer == RECEIVED:
                return
            if answer[:4] != b"\x00\x00\x01\x05":
                raise LockError(step, answer.hex())
            for i in range(4, len(answer) - 1, 2):
                num = int.from_bytes(answer[i : i + 2], "little")
                if 1 <= num <= len(chunks):
                    await self._write(LOGIN, num.to_bytes(2, "little") + chunks[num - 1])
        raise LockError(step, "lost frames")

    async def _recv_login(self, step: str) -> bytes:
        head = await self._get(LOGIN, step)
        if head[:3] == b"\x00\x00\x02":
            await self._write(LOGIN, DIRECT_ACK)
            return head[4:]
        if len(head) < 6 or head[:3] != b"\x00\x00\x00":
            raise LockError(step, head.hex())
        count = int.from_bytes(head[4:6], "little")
        await self._write(LOGIN, READY)
        parts: dict[int, bytes] = {}
        while len(parts) < count:
            frame = await self._get(LOGIN, step)
            parts[int.from_bytes(frame[:2], "little")] = frame[2:]
        await self._write(LOGIN, RECEIVED)
        return b"".join(parts[k] for k in sorted(parts))

    async def login(self) -> None:
        """Key exchange login, then session keys."""
        await self._write(CONTROL, b"\xa4")
        hello = await self._get(LOGIN, "handshake")
        if len(hello) < 6 or hello[:3] != b"\x00\x00\x04":
            raise LockError("handshake", hello.hex())
        await self._write(LOGIN, b"\x00\x00\x05" + hello[3:])
        await asyncio.sleep(0.8)
        for uuid in (CONTROL, LOGIN):
            while not self._queues[uuid].empty():
                self._queues[uuid].get_nowait()
        self.steps.append("handshake")

        private = ec.generate_private_key(ec.SECP256R1())
        public = private.public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint
        )[1:]
        await self._write(CONTROL, bytes.fromhex("20000000"))
        await self._send_login(3, public, "send public key")
        remote = (await self._recv_login("lock public key"))[:64]
        if len(remote) != 64:
            raise LockError("lock public key", f"{len(remote)} bytes")
        self.steps.append("key exchange")

        try:
            peer = ec.EllipticCurvePublicKey.from_encoded_point(
                ec.SECP256R1(), b"\x04" + remote
            )
        except ValueError as err:
            raise LockError("lock public key", "invalid") from err
        derived = HKDF(algorithm=SHA256(), length=64, salt=SALT, info=INFO).derive(
            private.exchange(ec.ECDH(), peer) + self._ltmk
        )
        proof = AESCCM(derived[16:32], tag_length=4).encrypt(
            LOGIN_NONCE, zlib.crc32(remote).to_bytes(4, "little"), None
        )
        await self._send_login(5, proof, "send proof")
        result = await self._get(CONTROL, "login")
        if result[:1] in (b"\x22", b"\x23"):
            raise LockAuthError("login", result.hex())
        if result[:1] != b"\x21":
            raise LockError("login", result.hex())
        self._keys = (derived[0:16], derived[16:32], derived[32:36], derived[36:40])
        self.steps.append("login")

    async def read_property(self, siid: int, piid: int) -> int:
        """Read one property, with a second try if the lock stays silent."""
        if not self.has_spec:
            raise LockError("channels", "missing: 001a/001b")
        for attempt in (1, 2):
            try:
                return parse_get(await self._request(siid, piid), siid, piid)
            except LockError as err:
                if attempt == 2 or err.step != "read":
                    raise
                await asyncio.sleep(0.3)
        raise LockError("read")

    async def _request(self, siid: int, piid: int) -> bytes:
        assert self._keys is not None
        dev_key, app_key, dev_iv, app_iv = self._keys
        self._tid += 1
        while not self._spec.empty():
            self._spec.get_nowait()
        nonce = app_iv + bytes(4) + self._counter.to_bytes(4, "little")
        payload = self._counter.to_bytes(2, "little") + AESCCM(
            app_key, tag_length=4
        ).encrypt(nonce, build_get(siid, piid, self._tid), None)
        self._counter += 1
        chunks = [payload[i : i + FRAME] for i in range(0, len(payload), FRAME)]
        await self._write(SPEC_WRITE, bytes(4) + len(chunks).to_bytes(2, "little"))

        def decrypt(data: bytes) -> bytes:
            number = int.from_bytes(data[:2], "little")
            try:
                return AESCCM(dev_key, tag_length=4).decrypt(
                    dev_iv + bytes(4) + number.to_bytes(4, "little"), data[2:], None
                )
            except Exception as err:
                raise LockError("decrypt", f"{len(data)} bytes") from err

        expected: int | None = None
        parts: dict[int, bytes] = {}
        loop = asyncio.get_running_loop()
        deadline = loop.time() + STEP_TIMEOUT
        while True:
            try:
                source, data = await asyncio.wait_for(
                    self._spec.get(), max(0.01, deadline - loop.time())
                )
            except TimeoutError as err:
                raise LockError("read", "no answer") from err
            if data[:3] == b"\x00\x00\x01":
                if data[3:4] == b"\x01":
                    for num, chunk in enumerate(chunks, 1):
                        await self._write(SPEC_WRITE, num.to_bytes(2, "little") + chunk)
                elif data[3:4] == b"\x05":
                    for i in range(4, len(data) - 1, 2):
                        num = int.from_bytes(data[i : i + 2], "little")
                        if 1 <= num <= len(chunks):
                            await self._write(
                                SPEC_WRITE, num.to_bytes(2, "little") + chunks[num - 1]
                            )
            elif data[:3] == b"\x00\x00\x02":
                await self._write(source, DIRECT_ACK)
                answer = decrypt(data[4:])
                if self._is_answer(answer):
                    return answer
            elif data[:3] == b"\x00\x00\x00" and len(data) >= 6:
                expected, parts = int.from_bytes(data[4:6], "little"), {}
                await self._write(source, READY)
            elif expected and len(data) > 2:
                parts[int.from_bytes(data[:2], "little")] = data[2:]
                if len(parts) >= expected:
                    await self._write(source, RECEIVED)
                    answer = decrypt(b"".join(parts[k] for k in sorted(parts)))
                    expected = None
                    if self._is_answer(answer):
                        return answer

    def _is_answer(self, frame: bytes) -> bool:
        """Skip unsolicited messages from the lock (other transaction id)."""
        return len(frame) >= 6 and frame[4] == 3 and frame[2:4] == self._tid.to_bytes(2, "little")
