"""Sensor-Platform für My Portfolio Candidate – aktueller Kurs."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTR_BEZEICHNUNG,
    ATTR_KUERZEL,
    ATTR_WKN,
    ATTR_ISIN,
    ATTR_ZIELKURS,
    ATTR_NOTIZ,
    ATTR_MEMO_ZIELKURS,
    ATTR_MEMO_STOPPKURS,
    ATTR_DATENQUELLE,
    ATTR_AKTUELLER_KURS,
    ATTR_DIFFERENZ_ABS,
    ATTR_DIFFERENZ_PCT,
    ATTR_KURS_VORTAG,
    ATTR_TAGES_ABS,
    ATTR_TAGES_PCT,
    ATTR_KURS_UNTERSCHRITTEN,
)
from .coordinator import MyPortfolioCandidateConfigEntry, MyPortfolioCandidateCoordinator
from .entity import MyPortfolioCandidateEntity, setup_candidate_entities

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyPortfolioCandidateConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    setup_candidate_entities(entry, async_add_entities, KandidatKursSensor)


class KandidatKursSensor(MyPortfolioCandidateEntity, SensorEntity):
    """Aktueller Kurs eines My Portfolio Candidate."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "EUR"

    def __init__(
        self,
        coordinator: MyPortfolioCandidateCoordinator,
        entry: MyPortfolioCandidateConfigEntry,
        kid_id: str,
    ) -> None:
        super().__init__(coordinator, entry, kid_id, "kurs")

    @property
    def native_value(self) -> float | None:
        val = self._data.get(ATTR_AKTUELLER_KURS)
        return round(float(val), 4) if val is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        base, data = self._base, self._data
        return {
            "integration":        "my_portfolio_candidate",
            "liste":              self.coordinator.liste_name,
            ATTR_DATENQUELLE:     base.get(ATTR_DATENQUELLE, ""),
            ATTR_BEZEICHNUNG:     base.get(ATTR_BEZEICHNUNG, ""),
            ATTR_KUERZEL:         base.get(ATTR_KUERZEL, ""),
            ATTR_WKN:             base.get(ATTR_WKN, ""),
            ATTR_ISIN:            base.get(ATTR_ISIN, ""),
            ATTR_ZIELKURS:        base.get(ATTR_ZIELKURS),
            ATTR_NOTIZ:           base.get(ATTR_NOTIZ, ""),
            ATTR_MEMO_ZIELKURS:   base.get(ATTR_MEMO_ZIELKURS),
            ATTR_MEMO_STOPPKURS:  base.get(ATTR_MEMO_STOPPKURS),
            ATTR_AKTUELLER_KURS:  data.get(ATTR_AKTUELLER_KURS),
            ATTR_DIFFERENZ_ABS:   data.get(ATTR_DIFFERENZ_ABS),
            ATTR_DIFFERENZ_PCT:   data.get(ATTR_DIFFERENZ_PCT),
            ATTR_KURS_UNTERSCHRITTEN: data.get(ATTR_KURS_UNTERSCHRITTEN, False),
            ATTR_KURS_VORTAG:     data.get(ATTR_KURS_VORTAG),
            ATTR_TAGES_ABS:       data.get(ATTR_TAGES_ABS),
            ATTR_TAGES_PCT:       data.get(ATTR_TAGES_PCT),
        }

    @property
    def icon(self) -> str:
        if self._data.get(ATTR_KURS_UNTERSCHRITTEN):
            return "mdi:alarm-light"
        return "mdi:chart-line"
