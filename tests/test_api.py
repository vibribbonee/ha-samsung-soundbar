"""The IP control client against a stand-in soundbar."""
from __future__ import annotations

import json

import aiohttp
import pytest

from custom_components.samsung_soundbar.api import IpControlOff, Soundbar, SoundbarError, SoundbarUnreachable, device_info


class FakeSoundbar:
    """Behaves like the HW-Q990H: one token at a time, success:false for unknown values."""

    def __init__(self) -> None:
        self.ip_control = True
        self.token = None
        self.issued = 0
        self.state = {"power": "powerOn", "volume": "8", "mute": False, "inputSource": "HDMI_IN1",
                      "soundMode": "SURROUND", "codec": "PCM"}
        self.calls = []

    def handle(self, text: str):
        """(status, json reply or None), like the soundbar's HTTP server."""
        body = json.loads(text)
        method, params = body["method"], body.get("params", {})
        self.calls.append(method)
        if method == "createAccessToken":
            if not self.ip_control:
                return 400, None
            self.issued += 1
            self.token = f"token-{self.issued}"
            return self.reply({"AccessToken": self.token})
        if params.get("AccessToken") != self.token:
            return 200, {"code": -32000, "message": "Invalid token"}
        set_fields = {"powerControl": ("power", ("powerOn", "powerOff")),
                      "volumeControl": ("volume", None), "muteControl": ("mute", None),
                      "inputSelectControl": ("inputSource", ("HDMI_IN1", "HDMI_IN2", "E_ARC")),
                      "soundModeControl": ("soundMode", ("SURROUND", "GAME"))}
        get_fields = {"getVolume": "volume", "getMute": "mute", "getCodec": "codec"}
        if method in set_fields:
            field, allowed = set_fields[method]
            param = {"powerControl": "power", "volumeControl": "volume", "muteControl": "mute",
                     "inputSelectControl": "inputSource", "soundModeControl": "soundMode"}[method]
            if param not in params:
                return self.reply({field: self.state[field]})
            if allowed is not None and params[param] not in allowed:
                return self.reply({"success": False})
            self.state[field] = str(params[param]) if method == "volumeControl" else params[param]
            return self.reply({"success": True})
        if method in get_fields:
            return self.reply({get_fields[method]: self.state[get_fields[method]]})
        if method == "remoteKeyControl":
            return self.reply({"success": params.get("remoteKey") in ("WOOFER_PLUS", "WOOFER_MINUS")})
        if method == "getIdentifier":
            return self.reply({"identifier": "22_AV_HW-Q990H"})
        return 200, {"jsonrpc": "2.0", "id": "1", "error": {"code": -32601, "message": "Method not found"}}

    @staticmethod
    def reply(result):
        return 200, {"jsonrpc": "2.0", "id": "1", "result": result}


class Response:
    def __init__(self, status, payload):
        self.status, self._payload = status, payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def raise_for_status(self):
        if self.status >= 400:
            raise aiohttp.ClientResponseError(None, (), status=self.status)

    async def text(self):
        return json.dumps(self._payload)

    async def json(self, content_type=None):
        return self._payload


class Session:
    """Stands in for aiohttp.ClientSession: no sockets in tests."""

    def __init__(self, fake):
        self.fake = fake

    def post(self, url, data, **kwargs):
        if "unreachable" in url:
            raise aiohttp.ClientConnectionError("No route to host")
        return Response(*self.fake.handle(data))

    def get(self, url, **kwargs):
        if "unreachable" in url:
            raise aiohttp.ClientConnectionError("No route to host")
        return Response(200, {"device": {"duid": "uuid:3f14bd96-0000", "name": "Q-Series Soundbar",
                                         "ModelNumber": "HW-Q990H", "firmwareVersion": "1071.1"}})


@pytest.fixture
def soundbar():
    fake = FakeSoundbar()
    session = Session(fake)
    return fake, Soundbar(session, "192.0.2.10"), session


async def test_reads_the_full_state(soundbar):
    fake, client, _ = soundbar
    assert await client.status() == {"on": True, "volume": 8, "muted": False, "source": "HDMI_IN1",
                                     "sound_mode": "SURROUND", "codec": "PCM"}
    assert fake.issued == 1, "one token for many calls"


async def test_a_token_taken_by_another_app_is_renewed_once(soundbar):
    fake, client, _ = soundbar
    await client.set_volume(12)
    fake.token = "someone-else"  # e.g. the SmartThings app asked for its own
    await client.set_volume(15)
    assert fake.state["volume"] == "15"
    assert fake.issued == 2


async def test_ip_control_off_is_reported_as_such(soundbar):
    fake, client, _ = soundbar
    fake.ip_control = False
    with pytest.raises(IpControlOff):
        await client.connect()
    with pytest.raises(IpControlOff):
        await client.set_volume(10)


async def test_refused_values_raise(soundbar):
    fake, client, _ = soundbar
    with pytest.raises(SoundbarError):
        await client.set_sound_mode("NIGHT")
    with pytest.raises(SoundbarError):
        await client.select_source("NOPE")
    await client.select_source("E_ARC")
    assert fake.state["inputSource"] == "E_ARC"
    await client.press("WOOFER_PLUS")


async def test_volume_is_clamped(soundbar):
    fake, client, _ = soundbar
    await client.set_volume(140)
    assert fake.state["volume"] == "100"
    await client.set_volume(-3)
    assert fake.state["volume"] == "0"


async def test_off_and_unreachable(soundbar):
    fake, client, session = soundbar
    await client.set_power(False)
    assert (await client.status())["on"] is False
    gone = Soundbar(session, "unreachable")
    with pytest.raises(SoundbarUnreachable, match="didn't answer. Is it on"):
        await gone.status()


async def test_device_info_gives_a_stable_id(soundbar):
    _, _, session = soundbar
    assert await device_info(session, "192.0.2.10") == {
        "id": "3f14bd96-0000", "name": "Q-Series Soundbar", "model": "HW-Q990H", "firmware": "1071.1"}
    assert await device_info(session, "unreachable") == {}
