"""The soundbar as a media player: power, volume, mute, input and sound mode."""
from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass, MediaPlayerEntity, MediaPlayerEntityFeature, MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SoundbarConfigEntry
from .api import SOUND_MODES, SOURCES, SoundbarError, SoundbarUnreachable
from .entity import SoundbarEntity

_SOURCE_IDS = {label: key for key, label in SOURCES.items()}
_MODE_IDS = {label: key for key, label in SOUND_MODES.items()}


async def async_setup_entry(hass: HomeAssistant, entry: SoundbarConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([SoundbarPlayer(entry.runtime_data)])


class SoundbarPlayer(SoundbarEntity, MediaPlayerEntity):
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_SET | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.SELECT_SOUND_MODE
    )
    _attr_source_list = list(SOURCES.values())
    _attr_sound_mode_list = list(SOUND_MODES.values())

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "player")

    @property
    def _data(self) -> dict:
        return self.coordinator.data or {}

    @property
    def state(self) -> MediaPlayerState:
        return MediaPlayerState.ON if self._data.get("on") else MediaPlayerState.OFF

    @property
    def volume_level(self) -> float | None:
        volume = self._data.get("volume")
        return None if volume is None or not self._data.get("on") else volume / 100

    @property
    def is_volume_muted(self) -> bool | None:
        return self._data.get("muted") if self._data.get("on") else None

    @property
    def source(self) -> str | None:
        source = self._data.get("source")
        return SOURCES.get(source, source) if self._data.get("on") and source else None

    @property
    def sound_mode(self) -> str | None:
        mode = self._data.get("sound_mode")
        return SOUND_MODES.get(mode, mode) if self._data.get("on") and mode else None

    async def _run(self, action, **optimistic) -> None:
        try:
            await self.coordinator.change(action, **optimistic)
        except SoundbarError as err:
            raise HomeAssistantError(str(err) if isinstance(err, SoundbarUnreachable) else f"The soundbar did not accept that: {err}") from err

    async def async_turn_on(self) -> None:
        await self._run(self.coordinator.soundbar.set_power(True), on=True)

    async def async_turn_off(self) -> None:
        await self._run(self.coordinator.soundbar.set_power(False), on=False)

    async def async_set_volume_level(self, volume: float) -> None:
        level = round(volume * 100)
        await self._run(self.coordinator.soundbar.set_volume(level), volume=level)

    async def async_volume_up(self) -> None:
        level = min(100, (self._data.get("volume") or 0) + 1)
        await self._run(self.coordinator.soundbar.set_volume(level), volume=level)

    async def async_volume_down(self) -> None:
        level = max(0, (self._data.get("volume") or 0) - 1)
        await self._run(self.coordinator.soundbar.set_volume(level), volume=level)

    async def async_mute_volume(self, mute: bool) -> None:
        await self._run(self.coordinator.soundbar.set_mute(mute), muted=mute)

    async def async_select_source(self, source: str) -> None:
        key = _SOURCE_IDS.get(source, source)
        await self._run(self.coordinator.soundbar.select_source(key), source=key)

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        key = _MODE_IDS.get(sound_mode, sound_mode)
        await self._run(self.coordinator.soundbar.set_sound_mode(key), sound_mode=key)
