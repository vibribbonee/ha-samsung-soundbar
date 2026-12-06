"""Polls the soundbar and applies changes optimistically until it confirms them."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Soundbar, SoundbarError
from .const import DOMAIN, SCAN_INTERVAL_SECONDS, SETTLE_SECONDS

_LOGGER = logging.getLogger(__name__)


class SoundbarCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry, soundbar: Soundbar) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN,
                         update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS))
        self.soundbar = soundbar
        self._settle = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.soundbar.status()
        except SoundbarError as err:
            raise UpdateFailed(str(err)) from err

    async def change(self, action, **optimistic: Any) -> None:
        """Runs a command, shows its result right away, and reads the real state once it has settled."""
        await action
        if self.data is not None:
            self.async_set_updated_data({**self.data, **optimistic})
        if self._settle:
            self._settle()

        async def settle(_now) -> None:
            self._settle = None
            await self.async_request_refresh()

        self._settle = async_call_later(self.hass, SETTLE_SECONDS, settle)

    async def async_shutdown(self) -> None:
        if self._settle:
            self._settle()
            self._settle = None
        await super().async_shutdown()
