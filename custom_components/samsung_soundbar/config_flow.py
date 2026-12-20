"""Find the soundbar (zeroconf or its address) and check that IP control answers."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import IpControlOff, Soundbar, SoundbarError, device_info
from .const import DOMAIN


class SoundbarConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._info: dict[str, str] = {}

    async def _check(self, host: str) -> tuple[str | None, dict[str, str]]:
        """An error key, or None with what the soundbar says about itself."""
        session = async_get_clientsession(self.hass, verify_ssl=False)
        try:
            await Soundbar(session, host).connect()
        except IpControlOff:
            return "ip_control_off", {}
        except SoundbarError:
            return "cannot_connect", {}
        return None, await device_info(session, host)

    def _title(self) -> str:
        # The model is on the device page; keeping it out of the name keeps entity IDs short.
        name, model = self._info.get("name"), self._info.get("model")
        return name or model or "Samsung Soundbar"

    def _entry(self, host: str) -> ConfigFlowResult:
        return self.async_create_entry(title=self._title(), data={
            CONF_HOST: host, "model": self._info.get("model", ""), "firmware": self._info.get("firmware", "")})

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            error, self._info = await self._check(host)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(self._info.get("id") or host, raise_on_progress=False)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self._entry(host)
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str}))

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        host = discovery_info.host
        device_id = str(discovery_info.properties.get("id", "")).removeprefix("uuid:")
        if not device_id:
            return self.async_abort(reason="not_soundbar")
        await self.async_set_unique_id(device_id)
        # A soundbar we know that moved to another address: follow it.
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
        self._info = await device_info(async_get_clientsession(self.hass, verify_ssl=False), host)
        if not self._info.get("model", "").upper().startswith("HW-"):
            return self.async_abort(reason="not_soundbar")  # a Samsung TV announces itself the same way
        self._host = host
        self.context["title_placeholders"] = {"name": self._title()}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error, info = await self._check(self._host)
            if error:
                errors["base"] = error
            else:
                self._info = info or self._info
                return self._entry(self._host)
        return self.async_show_form(step_id="confirm", errors=errors,
                                    description_placeholders={"name": self._title(), "host": self._host})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            error, self._info = await self._check(host)
            if error:
                errors["base"] = error
            else:
                if self._info.get("id"):
                    await self.async_set_unique_id(self._info["id"])
                    self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data_updates={CONF_HOST: host})
        return self.async_show_form(step_id="reconfigure", errors=errors, data_schema=vol.Schema({
            vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str}))
