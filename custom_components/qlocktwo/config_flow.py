"""Config flow and options flow for the Qlocktwo integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import QlocktwoAPI, QlocktwoError
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_HOST,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    SCAN_INTERVAL_MAX,
    SCAN_INTERVAL_MIN,
)

try:
    import probatio as vol
except ImportError:  # Home Assistant Core before 2026.9
    import voluptuous as vol

LOGGER = logging.getLogger(__name__)

PORT_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=1,
        max=65535,
        mode=selector.NumberSelectorMode.BOX,
    )
)

SCAN_INTERVAL_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=SCAN_INTERVAL_MIN,
        max=SCAN_INTERVAL_MAX,
        step=1,
        mode=selector.NumberSelectorMode.BOX,
        unit_of_measurement="s",
    )
)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): PORT_SELECTOR,
    }
)


def _options_schema(entry: ConfigEntry) -> vol.Schema:
    """Return the options form schema with the current values."""
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str,
            vol.Required(CONF_PORT, default=entry.data[CONF_PORT]): PORT_SELECTOR,
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=entry.options.get(
                    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                ),
            ): SCAN_INTERVAL_SELECTOR,
        }
    )


async def _async_test_connection(
    hass: HomeAssistant, host: str, port: int
) -> str | None:
    """Check the connection. Return an error key or None when it works."""
    api = QlocktwoAPI(host, port, async_get_clientsession(hass))
    try:
        await api.async_get_color()
    except QlocktwoError:
        return "cannot_connect"
    except Exception:
        LOGGER.exception("Unexpected error while connecting to Qlocktwo")
        return "unknown"
    return None


class QlocktwoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Qlocktwo."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return QlocktwoOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host and port, then check the connection."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            if not host:
                errors[CONF_HOST] = "invalid_host"
            else:
                error = await _async_test_connection(self.hass, host, port)
                if error:
                    errors["base"] = error
            if not errors:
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


class QlocktwoOptionsFlow(OptionsFlow):
    """Change the host, port and poll interval of a Qlocktwo entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form, check the connection and reload the entry."""
        errors: dict[str, str] = {}
        entry = self.config_entry
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            scan_interval = int(user_input[CONF_SCAN_INTERVAL])
            if not host:
                errors[CONF_HOST] = "invalid_host"
            if not errors:
                error = await _async_test_connection(self.hass, host, port)
                if error:
                    errors["base"] = error
            if not errors:
                unique_id = f"{host.lower()}:{port}"
                other = self.hass.config_entries.async_entry_for_domain_unique_id(
                    DOMAIN, unique_id
                )
                if other is not None and other.entry_id != entry.entry_id:
                    return self.async_abort(reason="already_configured")
                options = {CONF_SCAN_INTERVAL: scan_interval}
                self.hass.config_entries.async_update_entry(
                    entry,
                    data={CONF_HOST: host, CONF_PORT: port},
                    options=options,
                    unique_id=unique_id,
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(entry),
            errors=errors,
        )
