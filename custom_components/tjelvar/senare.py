"""Samtalets del om det som ska ske senare, och om kalendern."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from functools import partial
import re

from homeassistant.components import conversation
from homeassistant.components.assist_satellite import AssistSatelliteEntityFeature
from homeassistant.components.calendar import CalendarEntityFeature
from homeassistant.components.intent import async_device_supports_timers
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import intent
from homeassistant.util import dt as dt_util

from . import kalender, syfta, tid
from .ask import ask, risky
from .const import CONF_CONFIRM, CONF_FALLBACK
from .core import replies
from .core.home import Home, Op, resolve
from .core.text import phonetic
from .planer import OKANT, Plan, Planer, galler

UTE = re.compile(r"\bute|utomhus|outdoor|outside|\butegivare", re.I)
KALLT = re.compile(r"kyl|frys|fridge|freezer|ugn|oven|vatten|water|processor|cpu", re.I)
VILKEN = {"open": {"binary_sensor", "cover", "valve"}, "closed": {"binary_sensor", "cover", "valve"}, "locked": {"lock"}, "unlocked": {"lock"}}
TYST = "Den här enheten kan inte ringa eller prata av sig själv. Säg det till en högtalare i stället."
OSYNLIG = "Jag ser ingen kalender. Gör den synlig för Assist i Home Assistant, under Inställningar, Röstassistenter och Exponera."


class Oklart(Exception):
    """Villkoret går inte att hålla koll på; texten läses upp."""


def _du(s: str) -> str:
    """Det du sa, sagt tillbaka till dig."""
    for a, b in (("min", "din"), ("mitt", "ditt"), ("mina", "dina"), ("mig", "dig"), ("jag", "du"), ("vår", "er"), ("vårt", "ert"), ("våra", "era"), ("oss", "er"), ("vi", "ni")):
        s = re.sub(rf"\b{a}\b", f"\0{b}", s, flags=re.I)
    return s.replace("\0", "")


class Senare:
    """Planer och kalender. Blandas in i samtalsagenten."""

    planer: Planer

    # ------------------------------------------------------------------ in
    async def _senare(self, ui, log, home: Home, here: str | None, r, mem, halv: str, nyss: list[str]) -> conversation.ConversationResult | None:
        """Svaret, om meningen handlar om tid, villkor, planer eller kalendern. Annars None."""
        raw, nu = syfta.plain(ui.text.strip()), dt_util.now()
        nu0, said, bytt = nu.replace(tzinfo=None), {f.intent for f in r.frames}, []
        if halv and tid.bara_tid(raw, nu0, dag=bool(kalender.boka(halv, nu))):                          # "Vilken tid?" -> "klockan sju"
            raw = f"{halv} {raw}"
        elif nyss and (t := syfta.correction(raw)):                  # "nej, klockan elva"
            forra = [p for i in nyss if (p := self.planer.alla.get(i))]
            if len(forra) == 1 and not forra[0].nar.cond and tid.bara_tid(t, nu0):
                raw, bytt = f"{forra[0].text} {t}", nyss
            elif isinstance(tid.split(t, nu0), list):
                raw, bytt = t, nyss
        if (s := tid.styr(raw)) and (x := await self._styr(ui, log, home, s, said, mem, nu0)) is not None:
            return x
        if (x := await self._kalender(ui, log, home, raw, r, mem, nu)) is not None:
            return x
        if syfta.question(raw):
            return None
        if said == {"repeat"} and len(nyss) == 1 and (p := self.planer.alla.get(nyss[0])) and len(p.ops) == 1:           # "och i hallen också"
            o, sen = p.ops[0], tid.Del(p.text, replace(p.nar, cond=deepcopy(p.nar.cond)))
            ops = await self._ops(ui, log, home, here, raw, r, [Op(o["act"], tuple(o["ids"]), dict(o["args"]), o["scope"], tuple(o["places"]))], mem, sen)
            return await self._boka_in(ui, log, home, here, [(sen, ops)], mem) if isinstance(ops, list) else ops
        d = tid.split(raw, nu0)
        if d is None:
            return None
        fri = said & {"list_add", "list_remove", "list_done", "broadcast", "play_media"}            # här kan klockslag och villkor höra till texten
        if isinstance(d, tid.Nej):
            if fri or not (said <= {"unknown"} or syfta.later(raw)):
                return None
            if d.why == tid.TID:
                mem.halv = raw
                return self._say(ui, log, d.why, more=True)
            return self._say(ui, log, d.why + ".", error=True)
        klart = []
        for x in d:
            if x.kind != "do":
                klart.append((x, []))
                continue
            text, r2 = await self._understand(home, x.cmd, here, mem)
            kan = {f.intent for f in r2.frames}
            if fri and not (kan == fri == {"play_media"} and r2.frames[0].slots.get("q")) and not re.match(r"(?:kan du |snälla )?(?:ropa ut|ropa|säg|meddela)\s+(?:\w+\s+)?(?:klockan|kl|imorgon|varje|när|om)\b", raw, re.I):
                return None
            if kan <= {"unknown"}:
                return await self._fallback(ui, log)
            if kan & self.svarar:
                return self._say(ui, log, "Det kan jag bara svara på direkt, inte senare.", error=True)
            ops = await self._ops(ui, log, home, here, text, r2, [], mem, x)
            if not isinstance(ops, list):
                if len(d) > 1:
                    mem.pending, mem.asked, mem.sen, mem.ja = [], [], None, None
                    return self._say(ui, log, "Det blev för mycket på en gång. Säg en sak i taget.", error=True)
                return ops
            if hinder := next((h for o in ops if (h := self._gar_inte(home, o))), None):
                return self._say(ui, log, f"{hinder}.", error=True)
            klart.append((x, ops))
        if bytt:
            await self.planer.bort(bytt)
        return await self._boka_in(ui, log, home, here, klart, mem)

    async def _boka_in(self, ui, log, home: Home, here: str | None, klart: list[tuple[tid.Del, list[Op]]], mem) -> conversation.ConversationResult:
        """Kolla villkoren, fråga om det som är farligt och spara resten."""
        nya = []
        for d, ops in klart:
            n, gor = d.nar, replies.names(ask(home, o) for o in ops)
            if n.cond:
                try:
                    lage = await self._villkor(home, here, n.cond, ui.context.user_id)
                    if o := n.cond.get("och"):
                        lage2 = await self._villkor(home, here, o, ui.context.user_id)
                        lage = lage2 if galler(self.hass, {**n.cond, "och": None}) else lage          # säg det som inte stämmer
                except Oklart as e:
                    return self._say(ui, log, f"{e}.", error=True)
                if not (n.at or n.time or n.sun):
                    nu = galler(self.hass, n.cond)
                    if n.mode == "now" and nu is None:
                        return self._say(ui, log, f"Jag kan inte se om {tid.villkoret(n.cond)} just nu, så jag gör inget.", error=True)
                    if nu and (n.mode == "now" or n.mode == "next" and not n.cond.get("hand") and not n.cond.get("edge")):       # det stämmer redan
                        return await self._go(ui, log, home, here, ops, mem)
                    if n.mode == "now":
                        n.mode = "next"
                        mem.ja = lambda ui, log, x=(d, ops, gor): self._spara(ui, log, home, [x], mem)
                        return self._say(ui, log, f"{lage}. Ska jag {gor} {tid.beskriv(n, dt_util.now().replace(tzinfo=None))}?", more=True)
            nya.append((d, ops, gor))
        if self.entry.options.get(CONF_CONFIRM, True) and any(risky(home, o) for _, ops, _ in nya for o in ops):
            mem.ja = lambda ui, log: self._spara(ui, log, home, nya, mem)
            return self._say(ui, log, f"Ska jag {' och '.join(f'{g} {self._nar(d)}' for d, _, g in nya)}?", more=True)
        return await self._spara(ui, log, home, nya, mem)

    def _nar(self, d: tid.Del) -> str:
        return self.planer.nar(Plan("", d.nar))

    async def _spara(self, ui, log, home: Home, nya: list[tuple[tid.Del, list[Op], str]], mem) -> conversation.ConversationResult:
        said, ids = [], []
        for d, ops, gor in nya:
            if d.kind != "do" and not self._kan_ringa(ui, d.kind):
                return self._say(ui, log, TYST, error=True)
            ring = d.kind == "wake" and d.msg == "timer"
            p = Plan(gor if d.kind == "do" else "ringa" if ring else "väcka dig" if d.kind == "wake" else f"påminna dig om {'att ' if d.att else ''}{_du(d.msg)}", d.nar, d.cmd,
                     [{"act": o.act, "ids": list(o.ids), "args": {k: list(v) if isinstance(v, tuple) else v for k, v in o.args.items()}, "scope": o.scope, "places": list(o.places)} for o in ops],
                     d.kind, _du(d.msg), ui.device_id, ui.satellite_id, ui.context.user_id)
            await self.planer.lagg(p)
            ids.append(p.id)
            nar = self.planer.nar(p)
            said.append(f"ska {gor} {nar}" if d.kind == "do" else f"ringer {nar}" if ring else f"väcker dig {nar}" if d.kind == "wake" else f"påminner dig {nar} om {'att ' if d.att else ''}{_du(d.msg)}")
        mem.nyss = ids
        mem.last = next((o for _, ops, _ in reversed(nya) for o in reversed(ops) if o.ids or o.places), mem.last)       # "och släck den klockan tio"
        return self._say(ui, log, f"Okej, jag {' och '.join([said[0], *(x.removeprefix('ska ') for x in said[1:])])}.", ids=[i for _, ops, _ in nya for o in ops for i in o.ids])

    # ------------------------------------------------------------------ villkoren
    async def _villkor(self, home: Home, here: str | None, c: dict, user: str | None = None) -> str:
        """Koppla villkoret till riktiga enheter. Ger läget just nu i ord."""
        now = dt_util.now()
        if c["k"] == "dark":
            c["ids"] = ["sun.sun"]
            nu = galler(self.hass, c) == c["want"]               # mörkt just nu, oavsett vad som frågades
            return f"Det är {'mörkt' if nu else 'inte mörkt'} ute" if not c["t"].startswith("solen") else f"Solen är {'nere' if nu else 'uppe'}"
        if c["k"] == "weather":
            s = next((s for s in self.hass.states.async_all("weather") if s.state not in OKANT), None)
            if s is None:
                raise Oklart("Jag har ingen vädertjänst att fråga")
            c["ids"] = [s.entity_id]
            return (await self._weather(Op("weather", args={"asp": {"rain": "rain", "snow": "snow", "wind": "wind"}.get(c["what"])}))).split(", men det väntas")[0].removeprefix("Nej, ").removeprefix("Ja, ").capitalize()
        if c["k"] == "person":
            ps = [e for e in home.entities if e.domain == "person"]
            if not ps:
                raise Oklart("Jag ser inte vilka som är hemma. Gör personerna synliga för Assist i Home Assistant först")
            if c["who"] == "jag":                                     # rösten säger inte vem det är, men appen vet vem som är inloggad
                jag = [e for e in ps if user and (s := self.hass.states.get(e.id)) and s.attributes.get("user_id") == user]
                if not jag and len(ps) > 1:
                    raise Oklart("Jag hör inte vem du är. Säg ditt namn i stället")
                ps = jag or ps
                c["t"] = re.sub(r"\bjag\b", ps[0].name, c["t"], count=1, flags=re.I)
            elif c["who"] not in ("any", "all"):
                w = phonetic(c["who"])
                ps = [e for e in ps if w in {phonetic(x) for x in (e.name.lower(), e.name.lower().split()[0], *(a.lower() for a in e.aliases))}]
                if len(ps) != 1:
                    raise Oklart(f"Jag vet inte vem {c['who']} är")
            c["ids"] = [e.id for e in ps]
            hemma = [e.name for e in ps if e.state == "home"]
            return f"{replies.names(hemma)} är hemma" if hemma else "Ingen är hemma" if len(ps) > 1 else f"{ps[0].name} är inte hemma"
        if c.get("ute") or c["k"] == "num" and c["q"] == tid._FRAGA["temp"] and c["v"] <= 10:           # noll grader menar man inte inomhus
            if not c["ute"]:
                c["ute"], c["t"] = True, c["t"] + " ute"
            g = [e for e in home.entities if e.domain == "sensor" and e.dclass == "temperature" and e.state not in OKANT and (UTE.search(e.name) or UTE.search(e.area or ""))]
            c["ids"] = [min(g, key=lambda e: len(e.name)).id] if g else [s.entity_id for s in self.hass.states.async_all("weather") if s.state not in OKANT][:1]
            if not c["ids"]:
                raise Oklart("Jag har ingen givare för temperaturen ute")
            s = self.hass.states.get(c["ids"][0])
            return f"Det är {replies.num(s.state if s.domain == 'sensor' else s.attributes.get('temperature') or 0)} grader ute"
        r = await self.hass.async_add_executor_job(self._parse, home, c["q"], here)
        op = next((o for o in resolve(home, r.frames, here) if o.act in ("q", "which", "all", "count", "measure") and o.ids), None)
        if op is None or r.pmin < .4 or len(r.frames) > 1:
            raise Oklart(f"Jag hittar inget som visar om {c['t']}")
        ids = list(op.ids)
        if c["k"] == "num":
            if op.act == "measure" and not op.places:                 # "om det är varmare än 23": rummet man står i, annars inomhus
                hit = [i for i in ids if here and home.by_id[i].area == here] or [i for i in ids if not UTE.search(home.by_id[i].name) and not UTE.search(home.by_id[i].area or "")]
                ids = [i for i in hit if not KALLT.search(home.by_id[i].name)] or hit or ids
                rum = replies.where((here,)) if here and home.by_id[ids[0]].area == here else "inne"
                c["t"] += f" {rum}" if c["q"] == tid._FRAGA["temp"] else ""
                op.places, op.scope = ((here,), "area") if rum != "inne" else ((), "home")
            if op.act != "measure":
                ids = [i for i in ids if home.by_id[i].domain == "sensor"][:1]
            if op.act != "measure" and c["q"].startswith("hur varmt"):
                raise Oklart(f"Jag hittar inget som visar om {c['t']}")
            enhet = str((self.hass.states.get(ids[0]) if ids else None) and self.hass.states.get(ids[0]).attributes.get("unit_of_measurement") or "") if ids else ""
            if c["q"] == tid._FRAGA["elpris"]:
                if "öre" in enhet.lower():
                    c["v"] = c["v"] * 100 if re.search(r"\b(?:öre|kr|kron\w+)$", c["t"], re.I) or c["v"] < 10 else c["v"]
                elif c["v"] >= 10:                                    # "under 50" när priset är i kronor: då var det öre
                    c["v"] /= 100
            if c["q"] == tid._FRAGA["effekt"] and "kilowatt" in c["t"].lower() and enhet == "W":
                c["v"] *= 1000
        else:
            kan = {"binary_sensor"} if c.get("motion") else VILKEN.get(c["want"])
            ids = [i for i in ids if (home.by_id[i].domain in kan if kan else home.by_id[i].domain != "sensor") and (c["want"] not in ("locked", "unlocked") or home.by_id[i].domain == "lock")]
        if not ids:
            raise Oklart(f"Jag hittar inget som visar om {c['t']}")
        c["ids"] = op.ids = ids
        s = replies.answer(home, op, now)
        return replies.cap(re.sub(r"^(?:Nej|Ja), ", "", s))

    # ------------------------------------------------------------------ fråga om och ta bort
    async def _styr(self, ui, log, home: Home, s: tid.Styr, said: set[str], mem, now: datetime) -> conversation.ConversationResult | None:
        alla = sorted(self.planer.alla.values(), key=lambda p: (p.nasta is None, p.nasta or ""))
        mina = [p for p in alla if s.kind in (None, p.kind)]
        if s.what == "list":
            if not mina:
                if s.kind == "wake" and any(re.search(r"alarm|väckarklock", e.name, re.I) for e in home.entities):
                    return None                                       # då menas nog en riktig sak som heter så
                return self._say(ui, log, {"wake": "Inget alarm är ställt.", "remind": "Du har inga påminnelser."}.get(s.kind or "", "Inget är planerat."), query=True)
            mem.nyss = [mina[0].id] if len(mina) == 1 else []
            rader = [self._rad(p) for p in mina[:6]] + ([f"{len(mina) - 6} saker till"] if len(mina) > 6 else [])
            return self._say(ui, log, f"Jag ska {replies.names(rader)}.", query=True)
        if not mina:
            return self._say(ui, log, {"wake": "Inget alarm är ställt.", "remind": "Du har inga påminnelser."}.get(s.kind or "", "Inget är planerat."), error=True) if s.saker and not self._heter(home, s.rest) else None
        poang = {p.id: n for p in mina if (n := tid.liknar(s.rest, f"{p.gor} {p.text} {tid.villkoret(p.nar.cond) if p.nar.cond else ''}", p.nar, now)) is not None}
        best = max(poang.values(), default=0)
        if not s.saker and best < 2 or not poang and self._heter(home, s.rest):                 # "stäng av tvn" gäller tvn, inte en plan
            return None
        if not poang:
            return self._say(ui, log, "Då ringer inget alarm." if s.kind == "wake" else "Det hittar jag inte bland det som är planerat.", error=True)
        hit = [p for p in mina if p.id in poang and (s.alla or poang[p.id] == best)]
        if len(hit) == 1 or s.alla:
            return await self._ta_bort(ui, log, hit, s.rest, now)
        mem.svar = partial(self._valj, hit)
        val = [self._rad(p) for p in hit[:4]]
        return self._say(ui, log, f"Vilket menar du: {' eller '.join([', '.join(val[:-1]), val[-1]])}?", more=True)

    def _heter(self, home: Home, text: str) -> bool:
        """Nämns en sak i hemmet, till exempel hemlarmet?"""
        w = [x for x in syfta.words(text) if x not in tid._TOMT and len(x) > 3]
        return any(tid.samma(a, b) for a in w for e in home.entities for b in syfta.words(e.name))

    def _rad(self, p: Plan) -> str:
        return f"{p.gor} {self.planer.nar(p)}"

    async def _valj(self, hit: list[Plan], ui, log) -> conversation.ConversationResult | None:
        """Svaret på "Vilket menar du?"."""
        now, t = dt_util.now().replace(tzinfo=None), ui.text.strip()
        if tid.kommando(t) or len(t.split()) > 8:                     # en ny önskan, inte ett svar
            return None
        if syfta.both(t):
            return await self._ta_bort(ui, log, hit, "", now)
        for i, w in enumerate(("första", "andra", "tredje", "fjärde")):
            if re.fullmatch(rf"(?:(?:den|det) )?{w}[\s.!]*", t, re.I) and i < len(hit):
                return await self._ta_bort(ui, log, [hit[i]], "", now)
        t = re.sub(r"^(?:(?:jag menar|att|den|det|som)\s+)+", "", t, flags=re.I)
        p = {x.id: n for x in hit if (n := tid.liknar(t if tid._har_tid(t) or not tid.bara_tid(t, now) else f"klockan {t}", f"{x.gor} {x.text}", x.nar, now))}
        val = [x for x in hit if p.get(x.id) == max(p.values(), default=0)]
        return await self._ta_bort(ui, log, val, "", now) if len(val) == 1 else None

    async def _ta_bort(self, ui, log, ps: list[Plan], rest: str, now: datetime) -> conversation.ConversationResult:
        if len(ps) == 1 and ps[0].nar.days is not None and (dag := tid.en_dag(rest, now)):          # "väck mig inte imorgon": bara den dagen
            await self.planer.hoppa(ps[0], dag)
            return self._say(ui, log, f"Okej, jag hoppar över det {tid.dag(datetime.fromisoformat(dag), now) or 'idag'}. Sedan fortsätter det som vanligt.")
        rad = [self._rad(p) for p in ps]
        await self.planer.bort([p.id for p in ps])
        return self._say(ui, log, f"Okej, jag ska inte {rad[0]}." if len(rad) == 1 else "Okej, allt planerat är borttaget." if not self.planer.alla else f"Okej, {replies._n(len(rad))} saker är borttagna.")

    # ------------------------------------------------------------------ när det är dags
    def _kan_prata(self, sat: str | None) -> bool:
        s = self.hass.states.get(sat) if sat else None
        return bool(s and s.attributes.get("supported_features", 0) & AssistSatelliteEntityFeature.ANNOUNCE)

    def _kan_ringa(self, ui, kind: str) -> bool:
        return bool(ui.device_id and async_device_supports_timers(self.hass, ui.device_id)) or kind == "remind" and self._kan_prata(ui.satellite_id)

    async def _kor_plan(self, p: Plan) -> str | None:
        """Utför en plan. Ger felet i ord, eller None."""
        user = p.user if p.user and await self.hass.auth.async_get_user(p.user) else None
        ui = conversation.ConversationInput(text=p.text, context=Context(user_id=user), conversation_id=None, device_id=p.device, satellite_id=p.sat, language="sv", agent_id=self.entity_id)
        if p.kind != "do":
            return await self._ring(ui, p)
        home, fel = self._home(), []
        for o in p.ops:
            op = Op(o["act"], tuple(i for i in o["ids"] if i in home.by_id), dict(o["args"]), o["scope"], tuple(o["places"]))
            if o["ids"] and not op.ids:
                fel.append("Enheten finns inte längre, eller är inte synlig för Assist")
                continue
            try:
                await self._do(ui, home, op)
            except self.fel as e:
                fel.append(str(e).rstrip("."))
            except (HomeAssistantError, ValueError, TimeoutError) as e:
                fel.append(f"Home Assistant svarade med ett fel: {e}".rstrip("."))
        return ". ".join(dict.fromkeys(fel)) or None

    async def _ring(self, ui, p: Plan) -> str | None:
        """Väck med timersignalen. Påminnelser läses upp, om högtalaren kan det."""
        if self._kan_prata(p.sat) and p.kind == "remind":
            for forsok in range(3):                                   # upptagen med ett annat svar: prova igen
                try:
                    await self.hass.services.async_call("assist_satellite", "announce", {"entity_id": p.sat, "message": f"Påminnelse: {p.msg}."}, blocking=True, context=ui.context)
                    return None
                except HomeAssistantError:
                    if forsok < 2:
                        await asyncio.sleep(10)
        try:
            await self._intent(ui, "HassStartTimer", seconds=1, name=p.msg or "väckning")
        except (intent.IntentError, HomeAssistantError):
            return "Högtalaren går inte att nå"
        return None

    # ------------------------------------------------------------------ kalendern
    async def _kalender(self, ui, log, home: Home, raw: str, r, mem, nu: datetime) -> conversation.ConversationResult | None:
        """Läs i kalendern, eller fråga om något ska läggas in."""
        said = {f.intent for f in r.frames}
        ord_ = bool(re.search(r"\bkalender", raw, re.I))
        b, q, tyst = kalender.boka(raw, nu), None, False
        if b is None:
            q = kalender.fraga(raw, nu)
            if q and not ord_ and said <= {"weather", "date", "time", "timer_status", "list_show", "help"} and r.pmin >= .8:
                q = None
            if q is None and (ord_ or said <= {"unknown"} or r.pmin < .5 or said == {"q"} and not any(f.targets or f.same for f in r.frames)):
                q, tyst = kalender.sok(raw, nu), not ord_             # "när är tandläkaren": svara bara om det finns i kalendern
        if b is None and q is None:
            return None
        kal = [e for e in home.entities if e.domain == "calendar" and e.state not in ("unavailable",)]
        if not kal:
            finns = b is not None or ord_ or not tyst and bool(self.hass.states.async_all("calendar"))
            return self._say(ui, log, OSYNLIG, error=True) if finns and not self.entry.options.get(CONF_FALLBACK) else None
        if namn := (b.name if isinstance(b, kalender.Bokning) else q.name if q else None):
            har = [e for e in kal if any(tid.samma(namn, w) for w in syfta.words(e.name))]
            if not har:
                return self._say(ui, log, f"Jag hittar ingen kalender som heter {namn}.", error=True)
            kal = har
        if isinstance(b, tid.Nej):
            if b.why == kalender.DAG:
                mem.halv = raw
                return self._say(ui, log, b.why, more=True)
            return self._say(ui, log, b.why + ("" if b.why.endswith("?") else "."), error=True)
        if b:
            skriv = [e for e in kal if (s := self.hass.states.get(e.id)) and s.attributes.get("supported_features", 0) & CalendarEntityFeature.CREATE_EVENT]
            if not skriv:
                return self._say(ui, log, "Kalendern går bara att läsa från Home Assistant.", error=True)
            if len(skriv) > 1:
                mem.svar = partial(self._vilken_kalender, b, skriv, mem)
                return self._say(ui, log, f"Vilken kalender: {' eller '.join([', '.join(e.name for e in skriv[:-1]), skriv[-1].name])}?", more=True)
            return self._fraga_boka(ui, log, b, skriv[0], mem)
        svar = await self.hass.services.async_call("calendar", "get_events", {"entity_id": [e.id for e in kal], "start_date_time": q.start.isoformat(), "end_date_time": q.end.isoformat()}, blocking=True, return_response=True, context=ui.context)
        ev = {(e.get("summary"), e["start"]): e for k in (svar or {}).values() for e in k["events"]}
        s = kalender.svar(q, list(ev.values()), nu, nu.tzinfo)
        if s is None:
            return None if tyst else self._say(ui, log, "Det hittar jag inte i kalendern.", query=True)
        return self._say(ui, log, s + ".", query=True)

    async def _vilken_kalender(self, b: kalender.Bokning, skriv, mem, ui, log) -> conversation.ConversationResult | None:
        hit = [e for e in skriv if any(tid.samma(re.sub(r"s?-?kalendern?$", "", a), b) for a in syfta.words(ui.text) for b in syfta.words(e.name) if len(a) > 2)]
        return self._fraga_boka(ui, log, b, hit[0], mem) if len(hit) == 1 else None

    def _fraga_boka(self, ui, log, b: kalender.Bokning, e, mem) -> conversation.ConversationResult:
        async def lagg(ui, log) -> conversation.ConversationResult:
            tider = {"start_date_time": b.start.isoformat(), "end_date_time": b.end.isoformat()} if isinstance(b.start, datetime) else {"start_date": b.start.isoformat(), "end_date": b.end.isoformat()}
            try:
                await self._call(ui, "calendar", "create_event", [e.id], summary=b.title, **tider)
            except (HomeAssistantError, ValueError):
                return self._say(ui, log, "Det gick inte att lägga in det i kalendern.", error=True)
            return self._say(ui, log, f"Klart, {b.title} står i kalendern.")
        mem.ja = lagg
        return self._say(ui, log, f"Ska jag lägga in {kalender.bokat(b, dt_util.now())} i kalendern {e.name}?", more=True)
