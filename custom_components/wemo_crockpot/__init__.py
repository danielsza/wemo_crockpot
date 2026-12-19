"""WeMo Crockpot Integration for Home Assistant."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

from .const import DOMAIN
from .coordinator import (
    CannotConnectError,
    CrockpotCoordinator,
    NotACrockpotError,
    discover_crockpot_device,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.SELECT, Platform.NUMBER]

type CrockpotConfigEntry = ConfigEntry[CrockpotCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: CrockpotConfigEntry) -> bool:
    """Set up WeMo Crockpot from a config entry."""
    host = entry.data[CONF_HOST]

    try:
        device = await hass.async_add_executor_job(discover_crockpot_device, host)
    except ValueError as err:
        raise ConfigEntryError(f"Invalid Crock-Pot host {host!r}: {err}") from err
    except NotACrockpotError as err:
        raise ConfigEntryError(str(err)) from err
    except (CannotConnectError, OSError) as err:
        # Slow cookers are frequently unplugged between uses; retry automatically
        raise ConfigEntryNotReady(
            f"WeMo Crockpot at {host} is currently unreachable: {err}"
        ) from err
    except Exception as err:
        raise ConfigEntryNotReady(
            f"Failed to connect to WeMo Crockpot at {host}: {err}"
        ) from err

    _LOGGER.info(
        "Connected to WeMo Crockpot: %s (Type: %s, Model: %s)",
        getattr(device, "name", "unknown"),
        type(device).__name__,
        getattr(device, "model_name", "unknown"),
    )

    coordinator = CrockpotCoordinator(hass, entry, device, host)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: CrockpotConfigEntry
) -> None:
    """Reload entry when safety options change so entity limits update immediately."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: CrockpotConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
