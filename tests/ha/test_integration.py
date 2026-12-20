"""Setup, discovery and control inside Home Assistant, with a stand-in soundbar."""
from __future__ import annotations

from ipaddress import ip_address
from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.const import CONF_HOST  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.samsung_soundbar.api import IpControlOff, SoundbarError  # noqa: E402
from custom_components.samsung_soundbar.const import DOMAIN  # noqa: E402

PLAYER = "media_player.q_series_soundbar_hw_q990h"
INFO = {"id": "3f14bd96-0000", "name": "Q-Series Soundbar", "model": "HW-Q990H", "firmware": "1071.1"}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


class Fake:
    instances: list["Fake"] = []
    reachable = True
    ip_control = True
    gone_from: set[str] = set()

    def __init__(self, session, host, **kwargs):
        self.host = host
        self.state = {"on": True, "volume": 8, "muted": False, "source": "HDMI_IN1", "sound_mode": "SURROUND", "codec": "PCM"}
        self.commands = []
        Fake.instances.append(self)

    def move(self, host):
        self.host = host

    def _check(self):
        if not Fake.reachable or self.host in Fake.gone_from:
            raise SoundbarError("gone")
        if not Fake.ip_control:
            raise IpControlOff("off")

    async def connect(self):
        self._check()

    async def status(self):
        self._check()
        return dict(self.state)

    async def set_power(self, on):
        self.commands.append(("power", on)); self.state["on"] = on

    async def set_volume(self, volume):
        self.commands.append(("volume", volume)); self.state["volume"] = volume

    async def set_mute(self, muted):
        self.commands.append(("mute", muted)); self.state["muted"] = muted

    async def select_source(self, source):
        self.commands.append(("source", source)); self.state["source"] = source

    async def set_sound_mode(self, mode):
        if mode == "NIGHT":
            raise SoundbarError("refused")
        self.commands.append(("mode", mode)); self.state["sound_mode"] = mode

    async def press(self, key):
        self.commands.append(("key", key))


@pytest.fixture
def soundbar():
    Fake.instances.clear()
    Fake.reachable = True
    Fake.ip_control = True
    Fake.gone_from = set()

    async def info(session, host):
        return dict(INFO) if host != "10.0.0.99" else {**INFO, "model": "QN90D", "id": "tv"}

    with patch("custom_components.samsung_soundbar.Soundbar", Fake), \
            patch("custom_components.samsung_soundbar.config_flow.Soundbar", Fake), \
            patch("custom_components.samsung_soundbar.config_flow.device_info", info), \
            patch("custom_components.samsung_soundbar.coordinator.find_soundbar", lambda hass, device_id: _nowhere()):
        yield Fake


async def _nowhere():
    return None


async def _setup(hass, host="192.0.2.10"):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=INFO["id"], title="Q-Series Soundbar (HW-Q990H)",
                            data={CONF_HOST: host, "model": "HW-Q990H", "firmware": "1071.1"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_set_up_by_address(hass, soundbar):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    soundbar.ip_control = False
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: "192.0.2.10"})
    assert result["errors"] == {"base": "ip_control_off"}, "says what to switch on"
    soundbar.ip_control = True
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: " 192.0.2.10 "})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Q-Series Soundbar (HW-Q990H)"
    assert result["result"].unique_id == INFO["id"]
    assert result["data"][CONF_HOST] == "192.0.2.10"


def _discovered(host, device_id="uuid:3f14bd96-0000"):
    return ZeroconfServiceInfo(ip_address=ip_address(host), ip_addresses=[ip_address(host)], port=8001,
                               hostname="soundbar.local.", type="_samsungmsf._tcp.local.",
                               name=f"{device_id}._samsungmsf._tcp.local.",
                               properties={"id": device_id, "fn": "Q-Series Soundbar"})


async def test_discovery_offers_it_and_follows_a_new_address(hass, soundbar):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"}, data=_discovered("192.0.2.10"))
    assert result["step_id"] == "confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"}, data=_discovered("192.0.2.77"))
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.0.2.77", "a DHCP change is followed by its stable id"


async def test_a_samsung_tv_is_not_offered(hass, soundbar):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "zeroconf"},
                                                       data=_discovered("10.0.0.99", "uuid:tv"))
    assert result["reason"] == "not_soundbar"


async def test_control(hass, soundbar):
    await _setup(hass)
    state = hass.states.get(PLAYER)
    assert state.state == "on"
    assert state.attributes["volume_level"] == 0.08
    assert state.attributes["source"] == "HDMI 1"
    assert state.attributes["sound_mode"] == "Surround"
    assert "TV (eARC)" in state.attributes["source_list"]
    assert hass.states.get("sensor.q_series_soundbar_hw_q990h_audio_format").state == "PCM"

    bar = soundbar.instances[-1]
    await hass.services.async_call("media_player", "volume_set", {"entity_id": PLAYER, "volume_level": 0.2}, blocking=True)
    await hass.services.async_call("media_player", "volume_up", {"entity_id": PLAYER}, blocking=True)
    await hass.services.async_call("media_player", "select_source", {"entity_id": PLAYER, "source": "TV (eARC)"}, blocking=True)
    await hass.services.async_call("media_player", "select_sound_mode", {"entity_id": PLAYER, "sound_mode": "Game"}, blocking=True)
    await hass.services.async_call("media_player", "volume_mute", {"entity_id": PLAYER, "is_volume_muted": True}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": "button.q_series_soundbar_hw_q990h_subwoofer_up"}, blocking=True)
    assert bar.commands == [("volume", 20), ("volume", 21), ("source", "E_ARC"), ("mode", "GAME"), ("mute", True), ("key", "WOOFER_PLUS")]
    state = hass.states.get(PLAYER)
    assert (state.attributes["source"], state.attributes["sound_mode"], state.attributes["is_volume_muted"]) == ("TV (eARC)", "Game", True), \
        "shown right away, before the soundbar reports it"

    with pytest.raises(Exception, match="did not accept"):
        await hass.services.async_call("media_player", "select_sound_mode", {"entity_id": PLAYER, "sound_mode": "NIGHT"}, blocking=True)

    await hass.services.async_call("media_player", "turn_off", {"entity_id": PLAYER}, blocking=True)
    assert hass.states.get(PLAYER).state == "off"
    assert hass.states.get("button.q_series_soundbar_hw_q990h_subwoofer_up").state == "unavailable"


async def test_unreachable_soundbar_retries_setup(hass, soundbar):
    soundbar.reachable = False
    entry = MockConfigEntry(domain=DOMAIN, unique_id=INFO["id"], data={CONF_HOST: "192.0.2.10"})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state.name == "SETUP_RETRY"


async def test_follows_the_soundbar_to_a_new_address(hass, soundbar):
    """Rolling DHCP: the old address stops answering; it is found again by its device id."""
    from datetime import timedelta
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    entry = await _setup(hass)
    soundbar.gone_from = {"192.0.2.10"}

    async def found(hass_, device_id):
        assert device_id == INFO["id"]
        return "192.0.2.55"

    with patch("custom_components.samsung_soundbar.coordinator.find_soundbar", found):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
        await hass.async_block_till_done()
    assert hass.states.get(PLAYER).state == "on", "never went unavailable"
    assert entry.data[CONF_HOST] == "192.0.2.55", "the new address is kept for the next start"


async def test_reachable_turns_off_when_the_soundbar_is_lost(hass, soundbar):
    entry = await _setup(hass)
    reachable = "binary_sensor.q_series_soundbar_hw_q990h_reachable"
    assert hass.states.get(reachable).state == "on"
    soundbar.reachable = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(reachable).state == "off"  # stays available, so dashboards can list it
    assert hass.states.get(PLAYER).state == "unavailable"


async def test_unloads_cleanly_and_sets_up_again(hass, soundbar):
    from homeassistant.config_entries import ConfigEntryState

    entry = await _setup(hass)
    players = hass.states.async_entity_ids("media_player")
    assert players and all(hass.states.get(p).state != "unavailable" for p in players)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert all(hass.states.get(p).state == "unavailable" for p in players)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
