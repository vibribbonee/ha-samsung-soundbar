"""Samsung soundbar IP control (JSON-RPC over HTTPS on port 1516), independent of Home Assistant.

The soundbar hands out one access token at a time: asking for a new one (from here, the SmartThings app or
anything else) invalidates the previous one. A call that fails with an invalid token therefore gets a fresh
token and is retried once. The soundbar also cannot handle concurrent requests, so calls are serialised.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp

PORT = 1516
METHOD_NOT_FOUND = -32601

# What the soundbar calls its inputs, and how they read in Home Assistant.
SOURCES = {
    "HDMI_IN1": "HDMI 1",
    "HDMI_IN2": "HDMI 2",
    "E_ARC": "TV (eARC)",
    "ARC": "TV (ARC)",
    "D_IN": "Optical",
    "BT": "Bluetooth",
    "WIFI_IDLE": "Wi-Fi",
}
SOUND_MODES = {
    "STANDARD": "Standard",
    "SURROUND": "Surround",
    "GAME": "Game",
    "MUSIC": "Music",
    "DTS_VIRTUAL_X": "DTS Virtual:X",
    "ADAPTIVE": "Adaptive Sound",
}


class SoundbarError(Exception):
    """The soundbar could not be reached or refused the request."""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class SoundbarUnreachable(SoundbarError):
    """The soundbar did not answer at all (off, unplugged or another address)."""


class IpControlOff(SoundbarError):
    """The soundbar answers, but IP control is off: no token is issued."""


class Soundbar:
    def __init__(self, session: aiohttp.ClientSession, host: str, *, base_url: str | None = None,
                 timeout: float = 8) -> None:
        self.host = host
        self._session = session
        self._url = base_url or f"https://{host}:{PORT}/"
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._token: str | None = None
        self._lock = asyncio.Lock()

    def move(self, host: str) -> None:
        """The soundbar got a new address (DHCP): talk to it there from now on."""
        self.host = host
        self._url = f"https://{host}:{PORT}/"
        self._token = None

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            async with self._session.post(
                self._url, data=json.dumps(payload, separators=(",", ":")),
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                ssl=False, timeout=self._timeout,
            ) as response:
                if response.status == 400 and payload.get("method") == "createAccessToken":
                    raise IpControlOff("IP control is off on the soundbar")
                response.raise_for_status()
                text = await response.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise SoundbarUnreachable("The soundbar didn't answer. Is it on?") from err
        try:
            data = json.loads(text)
        except ValueError as err:
            raise SoundbarError("it sent an unreadable reply") from err
        if isinstance(data.get("error"), dict):
            raise SoundbarError(data["error"].get("message", "Error"), data["error"].get("code"))
        if "result" not in data:
            # A stale token answers with a bare {"code": ..., "message": ...}.
            raise SoundbarError("it sent an unexpected reply", data.get("code"))
        return data["result"]

    async def _token_now(self) -> str:
        result = await self._post({"jsonrpc": "2.0", "method": "createAccessToken", "id": 1})
        token = result.get("AccessToken")
        if not token:
            raise IpControlOff("The soundbar issued no access token")
        self._token = token
        return token

    async def call(self, method: str, **params: Any) -> dict[str, Any]:
        async with self._lock:
            for attempt in (1, 2):
                if self._token is None:
                    await self._token_now()
                try:
                    return await self._post({"jsonrpc": "2.0", "method": method, "id": 1,
                                             "params": {**params, "AccessToken": self._token}})
                except SoundbarError as err:
                    if err.code == METHOD_NOT_FOUND or isinstance(err, IpControlOff) or attempt == 2:
                        raise
                    self._token = None  # someone else took the token; get a new one and retry once
            raise AssertionError("unreachable")

    async def _set(self, method: str, **params: Any) -> None:
        result = await self.call(method, **params)
        if result.get("success") is False:
            raise SoundbarError("it refused the change")

    async def connect(self) -> None:
        """Checks that IP control answers; raises IpControlOff or SoundbarError."""
        async with self._lock:
            await self._token_now()

    async def status(self) -> dict[str, Any]:
        """Power first; the rest only matters (and is only reliable) while the soundbar is on."""
        power = (await self.call("powerControl")).get("power")
        state: dict[str, Any] = {"on": power == "powerOn"}
        for key, method, field in (("volume", "getVolume", "volume"), ("muted", "getMute", "mute"),
                                   ("source", "inputSelectControl", "inputSource"),
                                   ("sound_mode", "soundModeControl", "soundMode"), ("codec", "getCodec", "codec")):
            try:
                state[key] = (await self.call(method)).get(field)
            except SoundbarError:
                state[key] = None
        if state["volume"] is not None:
            try:
                state["volume"] = int(state["volume"])
            except (TypeError, ValueError):
                state["volume"] = None
        return state

    async def identifier(self) -> str | None:
        try:
            return (await self.call("getIdentifier")).get("identifier")
        except SoundbarError:
            return None

    async def set_power(self, on: bool) -> None:
        await self._set("powerControl", power="powerOn" if on else "powerOff")

    async def set_volume(self, volume: int) -> None:
        await self._set("volumeControl", volume=max(0, min(100, int(volume))))

    async def set_mute(self, muted: bool) -> None:
        await self._set("muteControl", mute=bool(muted))

    async def select_source(self, source: str) -> None:
        await self._set("inputSelectControl", inputSource=source)

    async def set_sound_mode(self, mode: str) -> None:
        await self._set("soundModeControl", soundMode=mode)

    async def press(self, key: str) -> None:
        """A remote key: VOL_UP, VOL_DOWN, MUTE, WOOFER_PLUS, WOOFER_MINUS."""
        await self._set("remoteKeyControl", remoteKey=key)


async def device_info(session: aiohttp.ClientSession, host: str) -> dict[str, str]:
    """The soundbar's stable id, name and model from its Tizen device API (port 8001); {} when unavailable."""
    try:
        async with session.get(f"http://{host}:8001/api/v2/", timeout=aiohttp.ClientTimeout(total=5)) as response:
            data = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError):
        return {}
    device = data.get("device") if isinstance(data, dict) else None
    if not isinstance(device, dict):
        return {}
    uuid = str(device.get("duid") or device.get("id") or "")
    return {
        "id": uuid.removeprefix("uuid:"),
        "name": str(device.get("name") or ""),
        "model": str(device.get("ModelNumber") or device.get("modelName") or ""),
        "firmware": str(device.get("firmwareVersion") or ""),
    }
