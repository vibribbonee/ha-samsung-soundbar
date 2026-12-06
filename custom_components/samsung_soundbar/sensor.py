"""The audio format the soundbar is playing (Dolby Atmos, PCM, ...)."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SoundbarConfigEntry
from .entity import SoundbarEntity


async def async_setup_entry(hass: HomeAssistant, entry: SoundbarConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([CodecSensor(entry.runtime_data)])


class CodecSensor(SoundbarEntity, SensorEntity):
    _attr_translation_key = "codec"
    _attr_icon = "mdi:surround-sound"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "codec")

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data or {}
        return data.get("codec") if data.get("on") else None
