"""Inställningar för Tjelvar."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_CONFIRM, CONF_FALLBACK, CONF_SHORT, CONF_SHY, DEFAULT_SHY, DOMAIN


class TjelvarConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ett klick: inget att fylla i."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Skapa posten."""
        if user_input is not None:
            return self.async_create_entry(title="Tjelvar", data={}, options={CONF_CONFIRM: True, CONF_SHORT: True, CONF_SHY: DEFAULT_SHY})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Inställningar i efterhand."""
        return TjelvarOptions()


class TjelvarOptions(OptionsFlow):
    """Reservagent, bekräftelse, korta svar och försiktighet."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Visa och spara."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        o = self.config_entry.options
        fb = vol.Optional(CONF_FALLBACK, description={"suggested_value": o.get(CONF_FALLBACK)})
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            fb: selector.EntitySelector(selector.EntitySelectorConfig(domain="conversation")),
            vol.Required(CONF_CONFIRM, default=o.get(CONF_CONFIRM, True)): bool,
            vol.Required(CONF_SHORT, default=o.get(CONF_SHORT, True)): bool,
            vol.Required(CONF_SHY, default=o.get(CONF_SHY, DEFAULT_SHY)): selector.NumberSelector(selector.NumberSelectorConfig(min=0, max=95, step=5, unit_of_measurement="%")),
        }))
