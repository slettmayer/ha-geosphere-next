"""The GeoSphere Austria Next integration."""

from __future__ import annotations

import asyncio

from homeassistant.const import Platform
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GeoSphereApiClient
from .const import CONF_AIR_QUALITY, STARTUP_SETUP_TIMEOUT
from .coordinator import (
    GeoSphereAirQualityCoordinator,
    GeoSphereCurrentCoordinator,
    GeoSphereForecastCoordinator,
    GeoSphereNextConfigEntry,
    GeoSphereNextData,
    forecast_store,
)
from .sensor import AIR_QUALITY_SENSOR_KEYS

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.WEATHER]


async def async_setup_entry(
    hass: HomeAssistant, entry: GeoSphereNextConfigEntry
) -> bool:
    """Set up GeoSphere Austria Next from a config entry."""
    client = GeoSphereApiClient(async_get_clientsession(hass))
    # While HA starts, the bootstrap waits on this setup; once it runs, nothing does.
    deadline = None if hass.state is CoreState.running else STARTUP_SETUP_TIMEOUT
    try:
        async with asyncio.timeout(deadline):
            forecast = GeoSphereForecastCoordinator(hass, entry, client)
            await forecast.async_config_entry_first_refresh()
            current = GeoSphereCurrentCoordinator(hass, entry, client, forecast)
            await current.async_config_entry_first_refresh()

            air_quality: GeoSphereAirQualityCoordinator | None = None
            if entry.options.get(CONF_AIR_QUALITY, False):
                air_quality = GeoSphereAirQualityCoordinator(hass, entry, client)
                await air_quality.async_config_entry_first_refresh()
            else:
                _remove_air_quality_entities(hass, entry)
    except TimeoutError as err:
        raise ConfigEntryNotReady(
            f"GeoSphere API did not answer within {STARTUP_SETUP_TIMEOUT} s "
            "during startup; retrying once Home Assistant has started"
        ) from err

    entry.runtime_data = GeoSphereNextData(
        forecast=forecast, current=current, air_quality=air_quality
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_air_quality_entities(
    hass: HomeAssistant, entry: GeoSphereNextConfigEntry
) -> None:
    """Drop leftover air-quality entities after the option was switched off."""
    registry = er.async_get(hass)
    unique_ids = {f"{entry.entry_id}-{key}" for key in AIR_QUALITY_SENSOR_KEYS}
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.unique_id in unique_ids:
            registry.async_remove(reg_entry.entity_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: GeoSphereNextConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant, entry: GeoSphereNextConfigEntry
) -> None:
    """Delete the entry's stored model runs."""
    await forecast_store(hass, entry.entry_id).async_remove()
