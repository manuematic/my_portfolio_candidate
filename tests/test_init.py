"""Tests für Setup, Coordinator und Entitäten."""
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.my_portfolio_candidate import coordinator as coord
from custom_components.my_portfolio_candidate.const import (
    CONF_DATA_SOURCE, CONF_LISTE_NAME, DOMAIN,
)

from .conftest import NO_PRICE


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="liste", title="Liste",
        data={CONF_LISTE_NAME: "Liste", CONF_DATA_SOURCE: "yahoo_finance"},
    )
    entry.add_to_hass(hass)
    return entry


def _store(candidates: dict):
    return patch(
        "homeassistant.helpers.storage.Store.async_load",
        return_value={"kandidaten": candidates},
    )


CAND = {"k1": {"bezeichnung": "Apple", "kuerzel": "AAPL", "datenquelle": "yahoo_finance",
               "isin": "", "zielkurs": 100.0}}


async def test_setup_and_unload(hass: HomeAssistant, mock_price) -> None:
    entry = _entry(hass)
    with _store(CAND):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    state = hass.states.get("binary_sensor.my_portfolio_candidate_liste_apple_kurs_unterschritten")
    assert state is not None and state.state == "on"  # 95 <= 100

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retry_when_no_price(hass: HomeAssistant, mock_price) -> None:
    mock_price[1].return_value = dict(NO_PRICE)
    entry = _entry(hass)
    with _store(CAND):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_empty_list_sets_up(hass: HomeAssistant, mock_price) -> None:
    entry = _entry(hass)
    with _store({}):
        assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED


async def test_no_fetch_outside_boersenzeit(hass: HomeAssistant, mock_price) -> None:
    entry = _entry(hass)
    with _store(CAND):
        await hass.config_entries.async_setup(entry.entry_id)
    mock_price[1].reset_mock()
    with patch.object(coord, "_is_boersenzeit", return_value=False):
        await entry.runtime_data.async_refresh()
    mock_price[1].assert_not_called()
    assert entry.runtime_data.last_update_success


def test_boersenzeit_uses_berlin_time() -> None:
    class _Dt(datetime):
        @classmethod
        def now(cls, tz=None):
            # 08:30 UTC im Winter = 09:30 MEZ -> Börsenzeit
            return datetime(2026, 12, 7, 8, 30, tzinfo=ZoneInfo("UTC")).astimezone(tz)

    with patch.object(coord, "datetime", _Dt):
        assert coord._is_boersenzeit()
