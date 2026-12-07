"""Fixtures für My Portfolio Candidate."""
from unittest.mock import patch

import pytest

PRICE = {
    "aktueller_kurs": 95.0,
    "kurs_vortag": 96.0,
    "tages_aenderung_abs": -1.0,
    "tages_aenderung_pct": -1.04,
}
NO_PRICE = dict.fromkeys(PRICE)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Custom Integrations in Tests aktivieren."""
    yield


@pytest.fixture
def mock_price():
    """Kursabruf mocken (ING und Yahoo)."""
    with patch(
        "custom_components.my_portfolio_candidate.coordinator.fetch_price_ing",
        return_value=dict(PRICE),
    ) as ing, patch(
        "custom_components.my_portfolio_candidate.coordinator.fetch_price_yahoo",
        return_value=dict(PRICE),
    ) as yahoo:
        yield ing, yahoo
