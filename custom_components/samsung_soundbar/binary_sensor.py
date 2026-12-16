"""Whether Home Assistant can reach the soundbar, so a lost soundbar shows up instead of just going grey."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SoundbarConfigEntry
from .entity import SoundbarEntity


async def async_setup_entry(hass: HomeAssistant, entry: SoundbarConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([Reachable(entry.runtime_data)])


class Reachable(SoundbarEntity, BinarySensorEntity):
    _attr_translation_key = "reachable"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "reachable")

    @property
    def available(self) -> bool:
        return True  # "off" is the answer when the soundbar can't be reached

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success
