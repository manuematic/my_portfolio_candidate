"""My Portfolio Candidate – Home Assistant Integration."""
from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant

from .const import (
    PLATFORMS,
    CONF_LISTE_NAME,
    CONF_SCAN_INTERVAL,
    CONF_DATA_SOURCE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SOURCE,
)
from .coordinator import MyPortfolioCandidateConfigEntry, MyPortfolioCandidateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: MyPortfolioCandidateConfigEntry
) -> bool:
    scan_interval = entry.options.get(
        CONF_SCAN_INTERVAL,
        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )
    data_source = entry.options.get(
        CONF_DATA_SOURCE,
        entry.data.get(CONF_DATA_SOURCE, DEFAULT_SOURCE),
    )

    coordinator = MyPortfolioCandidateCoordinator(
        hass,
        entry,
        liste_name=entry.data[CONF_LISTE_NAME],
        entry_id=entry.entry_id,
        scan_interval=scan_interval,
        data_source=data_source,
    )

    await coordinator.async_setup()
    # Raises ConfigEntryNotReady if no price source is reachable
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_options))

    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: MyPortfolioCandidateConfigEntry
) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_options(
    hass: HomeAssistant, entry: MyPortfolioCandidateConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
