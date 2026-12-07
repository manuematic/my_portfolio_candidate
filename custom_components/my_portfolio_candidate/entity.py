"""Gemeinsame Basisklasse und Setup-Helfer für die Entitäten."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_BEZEICHNUNG, ATTR_KUERZEL, DOMAIN, NAME
from .coordinator import MyPortfolioCandidateConfigEntry, MyPortfolioCandidateCoordinator


class MyPortfolioCandidateEntity(CoordinatorEntity[MyPortfolioCandidateCoordinator]):
    """Basisklasse: ein Kandidat, ein Gerät pro Kandidatenliste."""

    _attr_has_entity_name = True
    _name_suffix = ""

    def __init__(
        self,
        coordinator: MyPortfolioCandidateCoordinator,
        entry: MyPortfolioCandidateConfigEntry,
        kid_id: str,
        unique_suffix: str,
    ) -> None:
        super().__init__(coordinator)
        self._kid_id = kid_id
        self._attr_unique_id = f"{kid_id}_{unique_suffix}"
        self._attr_name = self._compute_name()
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"{NAME} – {coordinator.liste_name}",
            manufacturer="My Portfolio Candidate",
            model="ING / Yahoo Finance",
            entry_type=DeviceEntryType.SERVICE,
        )

    @staticmethod
    def _display_name(kid: dict) -> str:
        bezeichnung = (kid.get(ATTR_BEZEICHNUNG) or "").strip()
        return bezeichnung if bezeichnung else kid.get(ATTR_KUERZEL, "Unbekannt")

    def _compute_name(self) -> str:
        return f"{self._display_name(self._base)}{self._name_suffix}"

    @property
    def _base(self) -> dict[str, Any]:
        return self.coordinator.get_kandidaten().get(self._kid_id, {})

    @property
    def _data(self) -> dict[str, Any]:
        if self.coordinator.data is None:
            return {}
        return self.coordinator.data.get(self._kid_id, {})

    @callback
    def _handle_coordinator_update(self) -> None:
        self._attr_name = self._compute_name()
        super()._handle_coordinator_update()


def setup_candidate_entities(
    entry: MyPortfolioCandidateConfigEntry,
    async_add_entities: AddEntitiesCallback,
    factory: Callable[
        [MyPortfolioCandidateCoordinator, MyPortfolioCandidateConfigEntry, str],
        MyPortfolioCandidateEntity,
    ],
) -> None:
    """Entitäten für vorhandene Kandidaten anlegen und neue dynamisch ergänzen."""
    coordinator = entry.runtime_data
    known_ids: set[str] = set()

    @callback
    def _add_new() -> None:
        new_entities = []
        for kid_id in coordinator.get_kandidaten():
            if kid_id not in known_ids:
                known_ids.add(kid_id)
                new_entities.append(factory(coordinator, entry, kid_id))
        if new_entities:
            async_add_entities(new_entities)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))
