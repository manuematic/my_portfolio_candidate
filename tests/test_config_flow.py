"""Tests für Config Flow und Options Flow."""
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.my_portfolio_candidate.const import (
    CONF_DATA_SOURCE, CONF_LISTE_NAME, CONF_SCAN_INTERVAL, DOMAIN,
)

from .conftest import NO_PRICE, PRICE

KANDIDAT = {
    "bezeichnung": "Apple", "kuerzel": "aapl", "datenquelle": "yahoo_finance",
    "wkn": "", "isin": "", "zielkurs": 100.0, "memo_zielkurs": 0.0,
    "memo_stoppkurs": 0.0, "notiz": "",
}


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    with patch("custom_components.my_portfolio_candidate.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_LISTE_NAME: "Liste", CONF_DATA_SOURCE: "ing", CONF_SCAN_INTERVAL: 10},
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Liste"
    assert result["data"][CONF_SCAN_INTERVAL] == 10


async def test_user_flow_invalid_name(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_LISTE_NAME: "   ", CONF_DATA_SOURCE: "ing"}
    )
    assert result["errors"] == {CONF_LISTE_NAME: "invalid_name"}


async def test_user_flow_duplicate_aborts(hass: HomeAssistant) -> None:
    MockConfigEntry(
        domain=DOMAIN, unique_id="liste", data={CONF_LISTE_NAME: "Liste"}
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_LISTE_NAME: "LISTE", CONF_DATA_SOURCE: "ing"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="liste", title="Liste",
        data={CONF_LISTE_NAME: "Liste", CONF_DATA_SOURCE: "yahoo_finance"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _add(hass, entry, user_input):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"action": "add"}
    )
    assert result["step_id"] == "add_kandidat"
    return await hass.config_entries.options.async_configure(result["flow_id"], user_input)


async def test_options_add_candidate(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    result = await _add(hass, entry, KANDIDAT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert len(entry.runtime_data.get_kandidaten()) == 1
    assert hass.states.async_all("sensor")
    assert hass.states.async_all("binary_sensor")


async def test_options_add_validation_errors(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    result = await _add(hass, entry, {**KANDIDAT, "kuerzel": " "})
    assert result["errors"] == {"kuerzel": "invalid_kuerzel"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**KANDIDAT, "datenquelle": "ing", "isin": ""}
    )
    assert result["errors"] == {"isin": "isin_required"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**KANDIDAT, "notiz": "x" * 51}
    )
    assert result["errors"] == {"notiz": "notiz_too_long"}


async def test_options_add_price_not_found(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    mock_price[1].return_value = dict(NO_PRICE)
    result = await _add(hass, entry, KANDIDAT)
    assert result["errors"] == {"base": "price_not_found"}
    assert not entry.runtime_data.get_kandidaten()


async def test_options_edit_and_delete(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    await _add(hass, entry, KANDIDAT)
    await hass.async_block_till_done()
    kid_id = next(iter(entry.runtime_data.get_kandidaten()))

    # Bearbeiten
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"action": "edit"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"kid_id": kid_id, "action": "edit"}
    )
    assert result["step_id"] == "edit_kandidat"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**KANDIDAT, "zielkurs": 90.0}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.runtime_data.get_kandidaten()[kid_id]["zielkurs"] == 90.0

    # Löschen: erst ohne, dann mit Bestätigung
    for confirm in (False, True):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"action": "edit"})
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"kid_id": kid_id, "action": "delete"}
        )
        assert result["step_id"] == "confirm_delete"
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"confirm": confirm}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert not entry.runtime_data.get_kandidaten()
    assert not hass.states.async_all("sensor")


async def test_options_settings(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"action": "settings"})
    assert result["step_id"] == "settings"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_DATA_SOURCE: "ing", CONF_SCAN_INTERVAL: 30}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_SCAN_INTERVAL] == 30


async def test_select_without_candidates_returns_to_menu(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    await _add(hass, entry, KANDIDAT)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Kandidaten verschwinden, nachdem das Menü angezeigt wurde
    entry.runtime_data._kandidaten.clear()
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"action": "edit"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"


async def test_options_edit_validation_errors(hass: HomeAssistant, mock_price) -> None:
    entry = await _setup(hass)
    await _add(hass, entry, KANDIDAT)
    await hass.async_block_till_done()
    kid_id = next(iter(entry.runtime_data.get_kandidaten()))

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"action": "edit"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"kid_id": kid_id, "action": "edit"}
    )
    assert result["step_id"] == "edit_kandidat"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**KANDIDAT, "kuerzel": " "}
    )
    assert result["errors"] == {"kuerzel": "invalid_kuerzel"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**KANDIDAT, "datenquelle": "ing", "isin": ""}
    )
    assert result["errors"] == {"isin": "isin_required"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**KANDIDAT, "notiz": "x" * 51}
    )
    assert result["errors"] == {"notiz": "notiz_too_long"}
    mock_price[1].return_value = dict(NO_PRICE)
    result = await hass.config_entries.options.async_configure(result["flow_id"], KANDIDAT)
    assert result["errors"] == {"base": "price_not_found"}
