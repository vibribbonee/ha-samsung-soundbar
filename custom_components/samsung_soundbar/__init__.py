"""Samsung Soundbar: local control over the soundbar's own IP control (no SmartThings cloud)."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Soundbar
from .coordinator import SoundbarCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.MEDIA_PLAYER, Platform.SENSOR]

type SoundbarConfigEntry = ConfigEntry[SoundbarCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: SoundbarConfigEntry) -> bool:
    soundbar = Soundbar(async_get_clientsession(hass, verify_ssl=False), entry.data[CONF_HOST])
    coordinator = SoundbarCoordinator(hass, entry, soundbar)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SoundbarConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
