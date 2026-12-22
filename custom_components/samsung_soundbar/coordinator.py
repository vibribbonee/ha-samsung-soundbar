"""Polls the soundbar and applies changes optimistically until it confirms them."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Soundbar, SoundbarError, SoundbarUnreachable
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
            # Addresses change (DHCP). Ask the network where this soundbar is now, by its stable id.
            host = await find_soundbar(self.hass, self.config_entry.unique_id)
            if host and host != self.soundbar.host:
                _LOGGER.info("Soundbar moved from %s to %s", self.soundbar.host, host)
                self.soundbar.move(host)
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data={**self.config_entry.data, CONF_HOST: host})
                try:
                    return await self.soundbar.status()
                except SoundbarError as retry:
                    raise UpdateFailed(_reason(retry)) from retry
            raise UpdateFailed(_reason(err)) from err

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


async def find_soundbar(hass: HomeAssistant, device_id: str | None) -> str | None:
    """The soundbar's current IPv4 address from its zeroconf announcement, or None."""
    if not device_id or "." in device_id:  # set up by address without a device id
        return None
    try:
        from homeassistant.components import zeroconf
        from zeroconf import IPVersion
        from zeroconf.asyncio import AsyncServiceInfo

        aiozc = await zeroconf.async_get_async_instance(hass)
        info = AsyncServiceInfo("_samsungmsf._tcp.local.", f"uuid:{device_id}._samsungmsf._tcp.local.")
        if not await info.async_request(aiozc.zeroconf, 3000):
            return None
        addresses = info.parsed_addresses(IPVersion.V4Only)
        return addresses[0] if addresses else None
    except Exception:  # noqa: BLE001 - discovery is a best effort; polling simply retries
        _LOGGER.debug("Looking up the soundbar on the network failed", exc_info=True)
        return None


def _reason(err: SoundbarError) -> str:
    """A whole sentence: unreachable errors are one already, refusals are a reason."""
    return str(err) if isinstance(err, SoundbarUnreachable) else f"The soundbar answered oddly: {err}"
