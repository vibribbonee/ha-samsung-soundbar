"""Subwoofer level steps (the soundbar can step it, but not report it)."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SoundbarConfigEntry
from .api import SoundbarError, SoundbarUnreachable
from .entity import SoundbarEntity


async def async_setup_entry(hass: HomeAssistant, entry: SoundbarConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    async_add_entities([WooferButton(coordinator, "woofer_up", "WOOFER_PLUS", "mdi:plus-circle-outline"),
                        WooferButton(coordinator, "woofer_down", "WOOFER_MINUS", "mdi:minus-circle-outline")])


class WooferButton(SoundbarEntity, ButtonEntity):
    def __init__(self, coordinator, key: str, remote_key: str, icon: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        self._attr_icon = icon
        self._remote_key = remote_key

    @property
    def available(self) -> bool:
        return super().available and bool((self.coordinator.data or {}).get("on"))

    async def async_press(self) -> None:
        try:
            await self.coordinator.soundbar.press(self._remote_key)
        except SoundbarError as err:
            raise HomeAssistantError(str(err) if isinstance(err, SoundbarUnreachable) else f"The soundbar did not accept that: {err}") from err
