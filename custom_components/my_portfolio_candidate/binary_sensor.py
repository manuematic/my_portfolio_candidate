"""Binary-Sensor-Platform für My Portfolio Candidate – Kurs unterschritten."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorDeviceClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTR_BEZEICHNUNG,
    ATTR_KUERZEL,
    ATTR_ISIN,
    ATTR_ZIELKURS,
    ATTR_NOTIZ,
    ATTR_MEMO_ZIELKURS,
    ATTR_MEMO_STOPPKURS,
    ATTR_AKTUELLER_KURS,
    ATTR_DIFFERENZ_ABS,
    ATTR_DIFFERENZ_PCT,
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
    setup_candidate_entities(entry, async_add_entities, KursUnterschrittenSensor)


class KursUnterschrittenSensor(MyPortfolioCandidateEntity, BinarySensorEntity):
    """Binary Sensor: True wenn aktueller Kurs ≤ Zielkurs."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _name_suffix = " – Kurs unterschritten"

    def __init__(
        self,
        coordinator: MyPortfolioCandidateCoordinator,
        entry: MyPortfolioCandidateConfigEntry,
        kid_id: str,
    ) -> None:
        super().__init__(coordinator, entry, kid_id, "unterschritten")

    @property
    def is_on(self) -> bool:
        """True wenn Kurs ≤ Zielkurs."""
        return bool(self._data.get(ATTR_KURS_UNTERSCHRITTEN, False))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        base, data = self._base, self._data
        return {
            "integration":       "my_portfolio_candidate",
            "liste":             self.coordinator.liste_name,
            ATTR_BEZEICHNUNG:    base.get(ATTR_BEZEICHNUNG, ""),
            ATTR_KUERZEL:        base.get(ATTR_KUERZEL, ""),
            ATTR_ISIN:           base.get(ATTR_ISIN, ""),
            ATTR_ZIELKURS:       base.get(ATTR_ZIELKURS),
            ATTR_NOTIZ:          base.get(ATTR_NOTIZ, ""),
            ATTR_MEMO_ZIELKURS:  base.get(ATTR_MEMO_ZIELKURS),
            ATTR_MEMO_STOPPKURS: base.get(ATTR_MEMO_STOPPKURS),
            ATTR_AKTUELLER_KURS: data.get(ATTR_AKTUELLER_KURS) or 0.0,
            ATTR_DIFFERENZ_ABS:  data.get(ATTR_DIFFERENZ_ABS),
            ATTR_DIFFERENZ_PCT:  data.get(ATTR_DIFFERENZ_PCT),
        }

    @property
    def icon(self) -> str:
        return "mdi:alarm-light" if self.is_on else "mdi:alarm-light-outline"
