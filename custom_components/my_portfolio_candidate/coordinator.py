"""DataUpdateCoordinator für My Portfolio Candidate."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    STORAGE_KEY,
    STORAGE_VERSION,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SOURCE,
    SOURCE_ING,
    SOURCE_YAHOO,
    CONF_DATA_SOURCE,
    BOERSE_START_HOUR,
    BOERSE_END_HOUR,
    ATTR_BEZEICHNUNG,
    ATTR_KUERZEL,
    ATTR_WKN,
    ATTR_ISIN,
    ATTR_ZIELKURS,
    ATTR_DATENQUELLE,
    ATTR_AKTUELLER_KURS,
    ATTR_DIFFERENZ_ABS,
    ATTR_DIFFERENZ_PCT,
    ATTR_KURS_VORTAG,
    ATTR_TAGES_ABS,
    ATTR_TAGES_PCT,
    ATTR_KURS_UNTERSCHRITTEN,
)
from .yahoo_finance import fetch_price_yahoo
from .ing import fetch_price_ing

_LOGGER = logging.getLogger(__name__)

# Börsenzeit gilt in deutscher Ortszeit (MEZ/MESZ inkl. Sommerzeitumstellung)
_BOERSE_TZ = ZoneInfo("Europe/Berlin")

type MyPortfolioCandidateConfigEntry = ConfigEntry[MyPortfolioCandidateCoordinator]


def _is_boersenzeit() -> bool:
    """Prüft ob aktuell Börsenzeit (09:00–20:00 deutscher Ortszeit)."""
    now = datetime.now(_BOERSE_TZ)
    return BOERSE_START_HOUR <= now.hour < BOERSE_END_HOUR


async def async_fetch_price(
    session: aiohttp.ClientSession, kandidat: dict, default_source: str
) -> dict:
    """Kurs abrufen – ING primär (via ISIN), Yahoo als Fallback."""
    quelle = kandidat.get(ATTR_DATENQUELLE) or default_source

    if quelle == SOURCE_ING:
        isin = (kandidat.get(ATTR_ISIN) or "").strip()
        if isin:
            return await fetch_price_ing(session, isin)
        _LOGGER.warning(
            "ING gewählt aber kein ISIN für '%s' – Fallback auf Yahoo",
            kandidat.get(ATTR_KUERZEL, "?"),
        )

    # Yahoo Finance (Fallback oder explizit gewählt)
    return await fetch_price_yahoo(session, kandidat.get(ATTR_KUERZEL, ""))


class MyPortfolioCandidateCoordinator(DataUpdateCoordinator[dict[str, dict]]):
    """Coordinator: Kurse abrufen und Kandidaten-Daten verwalten."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        liste_name: str,
        entry_id: str,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
        data_source: str = DEFAULT_SOURCE,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_{entry_id}",
            update_interval=timedelta(minutes=scan_interval),
        )
        self.liste_name = liste_name
        self.entry_id = entry_id
        self.data_source = data_source
        self._store = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry_id}")
        self._kandidaten: dict[str, dict] = {}

    async def async_setup(self) -> None:
        """Gespeicherte Kandidaten-Daten laden."""
        stored = await self._store.async_load()
        if stored and "kandidaten" in stored:
            self._kandidaten = stored["kandidaten"]
        _LOGGER.debug(
            "Kandidatenliste '%s' geladen – %d Einträge, Quelle: %s",
            self.liste_name, len(self._kandidaten), self.data_source,
        )

    async def _async_update_data(self) -> dict[str, dict]:
        """Aktuelle Kurse für alle Kandidaten abrufen.

        Außerhalb der Börsenzeiten wird nicht abgerufen – außer beim allerersten
        Abruf, damit Setup prüft, dass die Kursquellen erreichbar sind.
        """
        if not self._kandidaten:
            return {}

        if self.data is not None and not _is_boersenzeit():
            _LOGGER.debug("Außerhalb Börsenzeiten – kein Kursabruf")
            return self.data

        session = async_get_clientsession(self.hass)
        previous = self.data or {}
        updated_data: dict[str, dict] = {}
        any_price = False

        for kid_id, kandidat in self._kandidaten.items():
            price_data = await async_fetch_price(session, kandidat, self.data_source)
            aktueller_kurs = price_data.get("aktueller_kurs")
            if aktueller_kurs is not None:
                any_price = True

            old = previous.get(kid_id, {})

            # Letzten bekannten Kurs behalten wenn Abruf fehlschlägt
            if aktueller_kurs is None:
                aktueller_kurs = old.get(ATTR_AKTUELLER_KURS)

            def _keep(key: str, attr: str):
                val = price_data.get(key)
                return val if val is not None else old.get(attr)

            kid_data = dict(kandidat)
            kid_data[ATTR_AKTUELLER_KURS] = aktueller_kurs
            kid_data[ATTR_KURS_VORTAG] = _keep("kurs_vortag", ATTR_KURS_VORTAG)
            kid_data[ATTR_TAGES_ABS] = _keep("tages_aenderung_abs", ATTR_TAGES_ABS)
            kid_data[ATTR_TAGES_PCT] = _keep("tages_aenderung_pct", ATTR_TAGES_PCT)

            zielkurs = kandidat.get(ATTR_ZIELKURS)
            has_target = bool(zielkurs) and float(zielkurs) > 0

            if aktueller_kurs is not None and has_target:
                diff_abs = round(aktueller_kurs - float(zielkurs), 4)
                kid_data[ATTR_DIFFERENZ_ABS] = diff_abs
                kid_data[ATTR_DIFFERENZ_PCT] = round(diff_abs / float(zielkurs) * 100.0, 2)
                kid_data[ATTR_KURS_UNTERSCHRITTEN] = bool(aktueller_kurs <= float(zielkurs))
            else:
                kid_data[ATTR_DIFFERENZ_ABS] = None
                kid_data[ATTR_DIFFERENZ_PCT] = None
                kid_data[ATTR_KURS_UNTERSCHRITTEN] = False

            updated_data[kid_id] = kid_data

        if not any_price:
            raise UpdateFailed("Kein Kurs von ING oder Yahoo Finance abrufbar")

        return updated_data

    # ── Kandidaten-Verwaltung ──────────────────────────────────────────────

    def get_kandidaten(self) -> dict[str, dict]:
        return self._kandidaten

    async def async_add_kandidat(self, kid_data: dict) -> str:
        kid_id = str(uuid.uuid4())
        self._kandidaten[kid_id] = kid_data
        await self._async_save()
        await self.async_request_refresh()
        return kid_id

    async def async_update_kandidat(self, kid_id: str, kid_data: dict) -> None:
        if kid_id not in self._kandidaten:
            raise ValueError(f"Kandidat {kid_id} nicht gefunden")
        self._kandidaten[kid_id].update(kid_data)
        await self._async_save()
        await self.async_request_refresh()

    async def async_remove_kandidat(self, kid_id: str) -> None:
        self._kandidaten.pop(kid_id, None)
        await self._async_save()
        if self.data:
            self.async_set_updated_data(
                {k: v for k, v in self.data.items() if k != kid_id}
            )

    async def _async_save(self) -> None:
        await self._store.async_save({"kandidaten": self._kandidaten})
