"""Config flow for the Qlocktwo integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector

from .api import QlocktwoAPI, QlocktwoError
from .const import DEFAULT_HOST, DEFAULT_PORT, DOMAIN

try:
    import probatio as vol
except ImportError:  # Home Assistant Core before 2026.9
    import voluptuous as vol

LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1,
                max=65535,
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
    }
)


class QlocktwoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Qlocktwo."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host and port, then check the connection."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            api = QlocktwoAPI(host, port, async_get_clientsession(self.hass))
            try:
                await api.async_get_color()
            except QlocktwoError:
                errors["base"] = "cannot_connect"
            except Exception:
                LOGGER.exception("Unexpected error while connecting to Qlocktwo")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(f"{host.lower()}:{port}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Qlocktwo",
                    data={CONF_HOST: host, CONF_PORT: port},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )
