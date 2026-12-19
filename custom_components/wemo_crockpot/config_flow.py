"""Config flow and options flow for WeMo Crockpot integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_MAX_TIMER_MINUTES,
    CONF_REQUIRE_TIMER_FOR_HEAT,
    DEFAULT_MAX_TIMER_MINUTES,
    DOMAIN,
    MAX_TIMER_MINUTES,
    MIN_CONFIGURABLE_MAX_TIMER_MINUTES,
    validate_host,
)
from .coordinator import (
    CannotConnectError,
    NotACrockpotError,
    discover_crockpot_device,
)

_LOGGER = logging.getLogger(__name__)


class WeMoCrockpotConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for WeMo Crockpot."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> WeMoCrockpotOptionsFlow:
        """Return the options flow handler."""
        return WeMoCrockpotOptionsFlow(config_entry)

    async def _async_validate_and_discover(
        self, raw_host: str
    ) -> tuple[str | None, Any | None, str | None]:
        """Validate host and discover a verified WeMo Crock-Pot.

        Returns (normalized_host, device, error_key).
        """
        try:
            normalized_host = validate_host(raw_host)
        except ValueError:
            return None, None, "invalid_host"

        try:
            device = await self.hass.async_add_executor_job(
                discover_crockpot_device, normalized_host
            )
        except NotACrockpotError:
            return normalized_host, None, "not_crockpot"
        except (CannotConnectError, OSError):
            return normalized_host, None, "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error connecting to %s", normalized_host)
            return normalized_host, None, "unknown"

        return normalized_host, device, None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            normalized_host, device, error = await self._async_validate_and_discover(
                user_input[CONF_HOST]
            )
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(device.serial_number)
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: normalized_host}
                )
                return self.async_create_entry(
                    title=f"WeMo Crockpot ({normalized_host})",
                    data={CONF_HOST: normalized_host},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Allow updating the Crock-Pot IP/host without deleting the integration."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()
        current_host = reconfigure_entry.data.get(CONF_HOST, "")

        if user_input is not None:
            normalized_host, device, error = await self._async_validate_and_discover(
                user_input[CONF_HOST]
            )
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(device.serial_number)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    title=f"WeMo Crockpot ({normalized_host})",
                    data_updates={CONF_HOST: normalized_host},
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST, default=current_host): str}
            ),
            errors=errors,
        )


class WeMoCrockpotOptionsFlow(config_entries.OptionsFlow):
    """Handle safety and behavior options for WeMo Crockpot."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage safety options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_max = int(
            self._config_entry.options.get(
                CONF_MAX_TIMER_MINUTES, DEFAULT_MAX_TIMER_MINUTES
            )
        )
        current_require = bool(
            self._config_entry.options.get(CONF_REQUIRE_TIMER_FOR_HEAT, False)
        )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_MAX_TIMER_MINUTES, default=current_max
                    ): vol.All(
                        vol.Coerce(int),
                        vol.Range(
                            min=MIN_CONFIGURABLE_MAX_TIMER_MINUTES,
                            max=MAX_TIMER_MINUTES,
                        ),
                    ),
                    vol.Optional(
                        CONF_REQUIRE_TIMER_FOR_HEAT, default=current_require
                    ): bool,
                }
            ),
        )
