"""Sådant som ska göras senare. Sparas på disk, så att det finns kvar efter en omstart."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
import logging
import time
from uuid import uuid4

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers import start
from homeassistant.helpers.event import async_track_point_in_utc_time, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.sun import get_astral_event_next, is_up
from homeassistant.util import dt as dt_util

from . import tid
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
SENT = timedelta(minutes=5)                            # var Home Assistant avstängt längre än så görs det inte i efterhand
VILA = {"num": 600}                                    # sekunder mellan två gånger för "varje gång": en temperatur kan pendla runt gränsen
OKANT = (None, "", "unavailable", "unknown")
_LIKA = {"open": {"open", "on", "opening"}, "closed": {"closed", "off"}, "locked": {"locked"}, "unlocked": {"unlocked", "open", "opening", "unlocking"},
         "on": {"on", "playing", "buffering", "cleaning", "mowing", "heat", "cool", "heat_cool", "auto", "open"}, "off": {"off", "idle", "paused", "standby", "docked", "closed"}, "home": {"home"}}
_VADER = {"rain": {"rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail"}, "snow": {"snowy", "snowy-rainy"}, "sun": {"sunny"}, "cloud": {"cloudy", "partlycloudy"}, "wind": {"windy", "windy-variant"}}


@dataclass
class Plan:
    """En sak som ska göras, så som den tolkades när den sades."""

    gor: str                                           # "släcka i hallen"
    nar: tid.Nar
    text: str = ""                                     # kommandot, utan tiden
    ops: list[dict] = field(default_factory=list)
    kind: str = "do"
    msg: str = ""
    device: str | None = None
    sat: str | None = None
    user: str | None = None
    utom: list[str] = field(default_factory=list)      # datum som hoppas över
    nasta: str | None = None                           # nästa klockslag, för att se om det missades
    sist: bool | None = None                           # villkorets senaste kända läge
    id: str = field(default_factory=lambda: uuid4().hex)


# ------------------------------------------------------------------ villkor
def _likt(s: State, want: str) -> bool:
    if want == "away":
        return s.state != "home"
    if want == "on" and s.entity_id.startswith("climate."):
        return s.state != "off"
    return s.state in _LIKA[want]


def _varde(s: State | None) -> float | None:
    """Mätvärdet, från en givare, en termostat eller vädret."""
    if s is None or s.state in OKANT:
        return None
    x = s.attributes.get({"climate": "current_temperature", "weather": "temperature"}.get(s.domain, "")) if s.domain in ("climate", "weather") else s.state
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def galler(hass: HomeAssistant, c: dict) -> bool | None:
    """Är villkoret uppfyllt just nu, och det andra om det finns två? None = det går inte att veta."""
    a, b = _galler(hass, c), _galler(hass, c["och"]) if c.get("och") else True
    return False if a is False or b is False else None if a is None or b is None else True


def _galler(hass: HomeAssistant, c: dict) -> bool | None:
    st = [hass.states.get(i) for i in c.get("ids", [])]
    kanda = [s for s in st if s and s.state not in OKANT]
    if c["k"] == "num":
        v = [x for s in st if (x := _varde(s)) is not None]
        if not v:
            return None
        x = sum(v) / len(v)
        return {">": x > c["v"], "<": x < c["v"], ">=": x >= c["v"], "<=": x <= c["v"]}[c["op"]]
    if c["k"] == "weather":
        if not kanda:
            return None
        s = kanda[0]
        ja = s.state in _VADER[c["what"]]
        if c["what"] == "wind" and (w := s.attributes.get("wind_speed")) is not None:
            ja = ja or w / {"km/h": 3.6, "mph": 2.237, "kn": 1.944}.get(s.attributes.get("wind_speed_unit"), 1) >= 8
        return ja != c["neg"]
    if c["k"] == "dark":
        sol = hass.states.get("sun.sun")
        h = sol.attributes.get("elevation") if sol else None
        morkt = h < (0 if c["t"].startswith("solen") else -6) if h is not None else not is_up(hass)
        return morkt == c["want"]
    alla = c["all"] if c["k"] == "state" else c["who"] == "all"
    if alla:
        if any(not _likt(s, c["want"]) for s in kanda):
            return False
        return True if st and len(kanda) == len(st) else None       # en som inte svarar kan vara den som är hemma
    if any(_likt(s, c["want"]) for s in kanda):
        return True
    return False if st and len(kanda) == len(st) else None


# ------------------------------------------------------------------ planerna
class Planer:
    """Håller reda på vad som ska göras och när."""

    def __init__(self, hass: HomeAssistant, kor: Callable[[Plan], Awaitable[str | None]], andrat: Callable[[], None]) -> None:
        """kor utför en plan och ger en felbeskrivning, eller None om allt gick bra."""
        self.hass, self._kor, self._andrat = hass, kor, andrat
        self._store: Store[list[dict]] = Store(hass, 1, f"{DOMAIN}.planer")
        self.alla: dict[str, Plan] = {}
        self._av: dict[str, Callable[[], None]] = {}
        self._korde: dict[str, float] = {}
        self._start: Callable[[], None] | None = None

    async def starta(self) -> None:
        """Läs in det som sparats. Det börjar gälla när hela Home Assistant är igång."""
        for d in await self._store.async_load() or []:
            try:
                p = Plan(**{**d, "nar": tid.Nar(**d["nar"])})
            except (TypeError, KeyError):
                _LOGGER.warning("Kunde inte läsa en sparad plan: %s", d)
                continue
            self.alla[p.id] = p
        self._start = start.async_at_started(self.hass, self._igang)

    async def _igang(self, _hass: HomeAssistant) -> None:
        nu = dt_util.utcnow()
        for p in list(self.alla.values()):
            missad = p.nasta and (t := dt_util.parse_datetime(p.nasta)) and t < nu
            if missad and nu - t <= SENT:
                await self._fyr(p)
                continue
            if missad:
                self._meddela(p, f"Jag skulle {p.gor} {self.nar(p, t)}, men då var Home Assistant avstängt. Det blev inte gjort.")
                if p.nar.days is None:
                    self.alla.pop(p.id)
                    continue
            self._bevaka(p)
        await self._spara()

    def stoppa(self) -> None:
        """Sluta bevaka. Planerna ligger kvar på disk."""
        if self._start:
            self._start()
        for av in self._av.values():
            av()
        self._av.clear()

    async def lagg(self, p: Plan) -> None:
        self.alla[p.id] = p
        self._bevaka(p)
        await self._spara()

    async def bort(self, ids) -> None:
        for i in list(ids):
            self.alla.pop(i, None)
            if av := self._av.pop(i, None):
                av()
        await self._spara()

    async def hoppa(self, p: Plan, dag: str) -> None:
        """Gör det inte just den dagen."""
        p.utom = [d for d in p.utom if d >= dt_util.now().date().isoformat()] + [dag]
        self._bevaka(p)
        await self._spara()

    async def _spara(self) -> None:
        await self._store.async_save([asdict(p) for p in self.alla.values()])
        self._andrat()

    # -------------------------------------------------------------- tiden
    def tidpunkt(self, p: Plan, efter: datetime | None = None) -> datetime | None:
        """Nästa gång det är dags. None för det som väntar på en händelse."""
        n, efter = p.nar, efter or dt_util.utcnow()
        if n.at:
            return dt_util.as_utc(datetime.fromisoformat(n.at).replace(tzinfo=dt_util.get_default_time_zone()))
        if n.sun:
            for _ in range(400):
                t = get_astral_event_next(self.hass, n.sun, efter, timedelta(minutes=n.offset))
                d = dt_util.as_local(t)
                if (n.days is None or d.weekday() in n.days) and d.date().isoformat() not in p.utom:
                    return t
                efter = t + timedelta(minutes=1)
        if n.time:
            h, m = map(int, n.time.split(":"))
            nu = dt_util.as_local(efter)
            for i in range(15):
                d = nu.date() + timedelta(days=i)
                t = datetime(d.year, d.month, d.day, h, m, tzinfo=dt_util.get_default_time_zone())
                if d.weekday() in (n.days or []) and dt_util.as_utc(t) > efter and d.isoformat() not in p.utom:
                    return dt_util.as_utc(t)
        return None

    def nar(self, p: Plan, sol: datetime | None = None) -> str:
        """Tiden i ord."""
        nu = dt_util.now()
        if p.nar.sun and p.nar.days is None and (sol := sol or self.tidpunkt(p)):
            sol = dt_util.as_local(sol)
        inte = [tid.dag(datetime.fromisoformat(d), nu.replace(tzinfo=None)) or "idag" for d in p.utom if d >= nu.date().isoformat()]
        return tid.beskriv(p.nar, nu.replace(tzinfo=None), sol.replace(tzinfo=None) if sol else None) + (f" utom {' och '.join(inte)}" if inte else "")

    # -------------------------------------------------------------- bevakningen
    def _bevaka(self, p: Plan) -> None:
        if av := self._av.pop(p.id, None):
            av()
        if (t := self.tidpunkt(p)) is not None:
            p.nasta = t.isoformat()

            @callback
            def dags(_now: datetime) -> None:
                self.hass.async_create_task(self._fyr(p), f"tjelvar {p.gor}")
            self._av[p.id] = async_track_point_in_utc_time(self.hass, dags, t)
            return
        c = p.nar.cond
        if not c:
            return
        # "när dörren öppnas" följer varje enhet för sig. Det senast kända läget räknas, så att en givare som tappar kontakten inte låter som en dörr
        per_enhet, och = c.get("edge") and not (c.get("all") or c.get("who") == "all"), c.get("och")
        lage = {i: _likt(s, c["want"]) for i in c["ids"] if (s := self.hass.states.get(i)) and s.state not in OKANT} if per_enhet else {}
        lasa = _galler if c.get("edge") else galler                       # "när någon kommer hem och det är mörkt": mörkret räknas bara när någon kommer
        nu = lasa(self.hass, c)
        if nu and p.sist is False and not per_enhet:                 # blev sant medan Home Assistant var avstängt
            self.hass.async_create_task(self._fyr(p), f"tjelvar {p.gor}")
        p.sist = nu if nu is not None else p.sist

        @callback
        def andrat(e) -> None:
            s = e.data["new_state"]
            if s is None or s.state in OKANT:
                return
            if per_enhet:
                ja, forr = _likt(s, c["want"]), lage.get(s.entity_id)
                lage[s.entity_id] = ja
            else:
                ja, forr = lasa(self.hass, c), p.sist
                if ja is None:
                    return
                if ja != forr:
                    p.sist = ja
                    self._store.async_delay_save(lambda: [asdict(x) for x in self.alla.values()], 5)
            if ja and forr is False and c.get("edge") and och and not galler(self.hass, och):
                return
            if ja and forr is False and p.id in self.alla and time.monotonic() - self._korde.get(p.id, -1e9) > VILA.get(c["k"], 10):
                self._korde[p.id] = time.monotonic()
                self.hass.async_create_task(self._fyr(p), f"tjelvar {p.gor}")
        self._av[p.id] = async_track_state_change_event(self.hass, [*c["ids"], *(och["ids"] if och and not c.get("edge") else [])], andrat)

    async def _fyr(self, p: Plan) -> None:
        """Det är dags. Engångsplaner tas bort först, så att de aldrig görs två gånger."""
        if self.alla.get(p.id) is not p:
            return
        n, nar = p.nar, self.nar(p, dt_util.parse_datetime(p.nasta) if p.nasta else None)
        if n.days is None and n.mode != "each":
            await self.bort([p.id])
        elif p.nasta:
            self._bevaka(p)
            await self._spara()
        if p.nasta and n.cond:
            ja = galler(self.hass, n.cond)
            if ja is None:
                self._meddela(p, f"Jag skulle {p.gor} {nar}, men jag kunde inte se om det stämde. Därför gjorde jag inget.")
            if not ja:
                return
        try:
            fel = await self._kor(p)
        except Exception:                              # noqa: BLE001 - ett fel här syns annars inte för någon
            _LOGGER.exception("Kunde inte utföra planen %s", p)
            fel = "Home Assistant svarade med ett fel"
        if fel:
            self._meddela(p, f"Jag skulle {p.gor} {nar}, men det gick inte. {fel}.")

    def _meddela(self, p: Plan, text: str) -> None:
        _LOGGER.warning(text)
        persistent_notification.async_create(self.hass, text, "Tjelvar", f"tjelvar_{p.id}")
