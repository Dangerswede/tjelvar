"""Samtalets del om det som ska ske senare, och om kalendern."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta
from functools import partial
import re

from homeassistant.components import conversation
from homeassistant.components.assist_satellite import AssistSatelliteEntityFeature
from homeassistant.components.calendar import CalendarEntityFeature
from homeassistant.components.calendar.const import DATA_COMPONENT
from homeassistant.components.intent import async_device_supports_timers
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.helpers import entity_registry as er, intent
from homeassistant.util import dt as dt_util

from . import kalender, syfta, tid
from .ask import ask, risky
from .const import CONF_CONFIRM, CONF_FALLBACK
from .core import replies
from .core.home import Home, Op, other_door, resolve
from .core.text import phonetic
from .planer import OKANT, Plan, Planer, fas, galler

UTE = re.compile(r"\bute|utomhus|outdoor|outside|\butegivare", re.I)
KALLT = re.compile(r"kyl|frys|fridge|freezer|ugn|oven|vatten|water|processor|cpu", re.I)
VILKEN = {"open": {"binary_sensor", "cover", "valve"}, "closed": {"binary_sensor", "cover", "valve"}, "locked": {"lock"}, "unlocked": {"lock"}}
TYST = "Den här enheten kan inte ringa eller prata av sig själv. Säg det till en högtalare i stället."
OSYNLIG = "Jag ser ingen kalender. Gör den synlig för Assist i Home Assistant, under Inställningar, Röstassistenter och Exponera."


TVART = {"on": "off", "off": "on", "open": "close", "close": "open", "pause": "play", "play": "pause", "mute": "unmute", "unmute": "mute", "vac_start": "vac_dock"}


class Oklart(Exception):
    """Villkoret går inte att hålla koll på; texten läses upp."""


def _du(s: str) -> str:
    """Det du sa, sagt tillbaka till dig."""
    for a, b in (("min", "din"), ("mitt", "ditt"), ("mina", "dina"), ("mig", "dig"), ("jag", "du"), ("vår", "er"), ("vårt", "ert"), ("våra", "era"), ("oss", "er"), ("vi", "ni")):
        s = re.sub(rf"\b{a}\b", f"\0{b}", s, flags=re.I)
    return s.replace("\0", "")


def _op(o: dict) -> Op:
    return Op(o["act"], tuple(o["ids"]), dict(o["args"]), o["scope"], tuple(o["places"]))


def _rad_op(o: Op) -> dict:
    """Åtgärden så som den sparas."""
    return {"act": o.act, "ids": list(o.ids), "args": {k: list(v) if isinstance(v, tuple) else v for k, v in o.args.items()}, "scope": o.scope, "places": list(o.places)}


class Senare:
    """Planer och kalender. Blandas in i samtalsagenten."""

    planer: Planer

    # ------------------------------------------------------------------ in
    async def _senare(self, ui, log, home: Home, here: str | None, r, mem, halv: str, nyss: list[str]) -> conversation.ConversationResult | None:
        """Svaret, om meningen handlar om tid, villkor, planer eller kalendern. Annars None."""
        raw, nu = syfta.plain(ui.text.strip()), dt_util.now()
        nu0, said, bytt = nu.replace(tzinfo=None), {f.intent for f in r.frames}, []
        if halv and tid.bara_tid(raw, nu0, dag=bool(kalender.boka(halv, nu)) or halv.endswith(" till")):                          # "Vilken tid?" -> "klockan sju"
            raw = f"{halv} {raw}"
        elif nyss and (t := syfta.correction(raw)):                  # "nej, klockan elva"
            forra = [p for i in nyss if (p := self.planer.alla.get(i))]
            if len(forra) == 1 and not forra[0].nar.cond and tid.bara_tid(t, nu0) and not forra[0].par:
                raw, bytt = f"{forra[0].text} {t}", nyss
            elif forra and not tid.kommando(t) and isinstance(tid._omrade(f"{forra[0].text} {t}", nu0), list):             # "nej, till klockan tolv"
                raw, bytt = f"{forra[0].text} {t}", nyss
            elif isinstance(tid.split(t, nu0), list):
                raw, bytt = t, nyss
        if (s := tid.styr(raw)) and (x := await self._styr(ui, log, home, s, said, mem, nu0)) is not None:
            return x
        if (x := await self._kalender(ui, log, home, raw, r, mem, nu)) is not None:
            return x
        if syfta.question(raw):
            return None
        if said == {"repeat"} and nyss and (p := self.planer.alla.get(nyss[0])) and len(p.ops) == 1 and (len(nyss) == 1 or p.par == nyss[1]):           # "och i hallen också"
            o, sen = _op(p.ops[0]), tid.Del(p.text, deepcopy(p.nar))
            if p.nu:
                o, sen = (self._tvart(home, [o]) or [o])[0], tid.Del(p.text, tid.Nar(), nu=True, sedan=tid.Del("", deepcopy(p.nar), vand=True))
            elif len(nyss) == 2:
                sen.sedan = tid.Del("", deepcopy(self.planer.alla[nyss[1]].nar), vand=True)
            ops = await self._ops(ui, log, home, here, raw, r, [o], mem, sen)
            return await self._boka_in(ui, log, home, here, [(sen, ops)], mem) if isinstance(ops, list) else ops
        d = tid.split(raw, nu0)
        if d is None:
            return None
        fri = said & {"list_add", "list_remove", "list_done", "broadcast", "play_media"}            # här kan klockslag och villkor höra till texten
        if isinstance(d, tid.Nej):
            if d.why != tid.VAND and (fri or not (said <= {"unknown"} or syfta.later(raw))):
                return None
            if d.why == tid.TID:
                mem.halv = raw
                return self._say(ui, log, d.why, more=True)
            return self._say(ui, log, d.why + ".", error=True)
        if len(d) == 2 and d[1].vand:                                # start och slut hör ihop, också genom en motfråga
            d[0].sedan, d = d[1], d[:1]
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
                    c, nu = n.cond, galler(self.hass, n.cond)
                    if n.mode == "now" and nu is None:
                        return self._say(ui, log, f"Jag kan inte se om {tid.villkoret(c)} just nu, så jag gör inget.", error=True)
                    if c["k"] == "done" and n.mode == "next" and nu:
                        return self._say(ui, log, f"{replies.cap(c['sak'])} är redan klar.")
                    if c.get("i") and nu:                             # har det redan varit så tillräckligt länge?
                        nu = c["k"] != "num" and all((x := self.hass.states.get(i)) and (dt_util.utcnow() - x.last_changed).total_seconds() >= c["i"] for i in c["ids"])
                    if nu and d.sedan and (n.mode == "now" or not c.get("hand") and not c.get("edge") and n.mode == "next"):          # börja nu, sluta om en stund
                        slut = self._slut(home, tid.Del(d.cmd, tid.Nar(), nu=True, sedan=d.sedan), ops)
                        return self._say(ui, log, f"{slut}.", error=True) if isinstance(slut, str) else await self._nu_och_sedan(ui, log, home, here, [(d, ops, gor), slut], mem)
                    if nu and (n.mode == "now" or n.mode == "next" and (c.get("i") or not c.get("hand")) and not c.get("edge")):       # det stämmer redan
                        return await self._go(ui, log, home, here, ops, mem) if d.kind == "do" else self._say(ui, log, f"Det är redan så. {lage}.")
                    if n.mode == "now":
                        if d.sedan:
                            return self._say(ui, log, f"{lage}, så jag gör inget. Säg när i stället för om, så väntar jag på det.", error=True)
                        n.mode = "next"
                        mem.ja = lambda ui, log, x=(d, ops, gor): self._spara(ui, log, home, [x], mem)
                        return self._say(ui, log, f"{lage}. Ska jag {gor} {tid.beskriv(n, dt_util.now().replace(tzinfo=None))}?", more=True)
            nya.append((d, ops, gor))
            if d.sedan and n.cond and not (n.at or n.time or n.sun):   # slutet räknas från när det händer
                if (ops2 := self._tvart(home, ops)) is None:
                    return self._say(ui, log, f"{tid.VAND}.", error=True)
                d.sedan.msg = {"gor": replies.names(ask(home, o) for o in ops2), "ops": [_rad_op(o) for o in ops2], "sek": int(d.sedan.slut[1:]), "medan": n.cond if n.cond.get("motion") else None}
            elif d.sedan:
                slut = self._slut(home, d, ops)
                if isinstance(slut, str):
                    return self._say(ui, log, f"{slut}.", error=True)
                nya.append(slut)
        fraga = self.entry.options.get(CONF_CONFIRM, True) and any(risky(home, o) for _, ops, _ in nya for o in ops)
        if klart[0][0].nu:
            gor = lambda ui, log: self._nu_och_sedan(ui, log, home, here, nya, mem)
        else:
            gor = lambda ui, log: self._spara(ui, log, home, nya, mem)
        if not fraga:
            return await gor(ui, log)
        mem.ja = gor
        return self._say(ui, log, f"Ska jag {' och '.join(f'{g} {self._nar(d)}' for d, _, g in nya)}?", more=True)

    def _tvart(self, home: Home, ops: list[Op]) -> list[Op] | None:
        """Det som ska hända när tiden är slut. None = det går inte att veta."""
        ut = []
        for o in ops:
            es = [home.by_id[i] for i in o.ids if i in home.by_id]
            if o.act == "climate_set":                               # tillbaka till det som var inställt
                v = {s.attributes.get("temperature") for i in o.ids if (s := self.hass.states.get(i))}
                if len(v) != 1 or None in v:
                    return None
                ut.append(Op(o.act, o.ids, {**o.args, "v": v.pop()}, o.scope, o.places))
                continue
            if o.act not in TVART or o.act == "off" and o.scope == "home" or not es and o.act != "play" or any(e.domain in ("scene", "script", "automation", "button", "climate") for e in es):
                return None
            n = Op(TVART[o.act], o.ids, {k: v for k, v in o.args.items() if k.startswith("_") or k == "dc"}, o.scope, o.places)
            if o.act == "close" and risky(home, n):                  # en garageport öppnas aldrig av sig själv
                return None
            ut.append(n)
        return ut

    def _slut(self, home: Home, d: tid.Del, ops: list[Op]) -> tuple[tid.Del, list[Op], str] | str:
        """Slutet som hör till starten, eller varför det inte går."""
        ops2 = self._tvart(home, ops)
        if ops2 is None:
            return tid.VAND
        n = d.sedan.nar
        if d.sedan.slut:                                             # "från solnedgången till klockan elva": nu går solen att räkna ut
            t = dt_util.now() if d.nu else self.planer.tidpunkt(Plan("", d.nar))
            t = dt_util.as_local(t).replace(tzinfo=None) if t else None
            x = d.sedan.slut
            e = t and (t + timedelta(seconds=int(x[1:])) if x[0] == "+" else tid.slut(t, x))
            if not e:
                return tid.SLUT
            n = tid.Nar(at=e.isoformat(timespec="minutes"))
        a, b = None if d.nu else self.planer.tidpunkt(Plan("", d.nar)), self.planer.tidpunkt(Plan("", n))
        if n.days is None and (b is None or a and b <= a):
            return tid.SLUT
        return tid.Del(d.cmd, n, vand=True, nu=d.nu), ops2, replies.names(ask(home, o) for o in ops2)

    async def _nu_och_sedan(self, ui, log, home: Home, here: str | None, nya, mem) -> conversation.ConversationResult:
        """Gör det första direkt och planera slutet. Gick det första inte att göra planeras inget."""
        said, ok, failed, more = await self._utfor(ui, home, nya[0][1], mem)
        if failed or more:
            return self._say(ui, log, replies.merge(said), error=failed and not ok, more=more, ids=ok)
        return await self._spara(ui, log, home, nya[1:], mem, replies.merge(said))

    def _nar(self, d: tid.Del) -> str:
        return "nu" if d.nu and not d.vand else self.planer.nar(Plan("", d.nar))

    async def _spara(self, ui, log, home: Home, nya: list[tuple[tid.Del, list[Op], str]], mem, forst: str = "") -> conversation.ConversationResult:
        if any(d.kind != "do" and not self._kan_ringa(ui, d.kind) for d, _, _ in nya):
            return self._say(ui, log, TYST, error=True)
        said, ps, mer = [], [], ""
        for d, ops, gor in nya:
            ring, msg, att = d.kind == "wake" and d.msg == "timer", _du(d.msg), "att " if d.att else ""
            mer += (d.nar.cond or {}).pop("mer", "")
            p = Plan(gor if d.kind == "do" else "säga till" if d.sag else "ringa" if ring else "väcka dig" if d.kind == "wake" else f"påminna dig om {att}{msg}", d.nar, d.cmd,
                     [_rad_op(o) for o in ops], d.kind, msg, ui.device_id, ui.satellite_id, ui.context.user_id, nu=d.nu, sag=d.sag, efter=d.sedan.msg if d.sedan and isinstance(d.sedan.msg, dict) else None)
            if d.vand and ps:
                p.par, ps[-1].par = ps[-1].id, p.id
            ps.append(p)
            nar = self.planer.nar(p) + (f" och {p.efter['gor']} {replies.dur(p.efter['sek'])} senare" if p.efter else "")
            said.append(f"ska {gor} {nar}" if d.kind == "do" else f"säger till {nar}" if d.sag else f"ringer {nar}" if ring else f"väcker dig {nar}" if d.kind == "wake" else f"påminner dig {nar} om {att}{msg}")
        for p in ps:
            await self.planer.lagg(p)
        mem.nyss = [p.id for p in ps]
        mem.last = next((o for _, ops, _ in reversed(nya) for o in reversed(ops) if o.ids or o.places), mem.last)       # "och släck den klockan tio"
        text = f"jag {' och '.join([said[0], *(x.removeprefix('ska ') for x in said[1:])])}."
        return self._say(ui, log, (f"{forst} {replies.cap(text)}" if forst else f"Okej, {text}") + mer, ids=[i for _, ops, _ in nya for o in ops for i in o.ids])

    # ------------------------------------------------------------------ villkoren
    async def _villkor(self, home: Home, here: str | None, c: dict, user: str | None = None) -> str:
        """Koppla villkoret till riktiga enheter. Ger läget just nu i ord."""
        now = dt_util.now()
        if c["k"] == "done":
            return self._maskin(home, c)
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
            ids = [i for i in ids if (home.by_id[i].domain in kan if kan else home.by_id[i].domain != "sensor") and (c["want"] not in ("locked", "unlocked") or home.by_id[i].domain == "lock" and not other_door(home, c["q"], i))]
        if not ids:
            raise Oklart(f"Jag hittar inget som visar om {c['t']}")
        c["ids"] = op.ids = ids
        s = replies.answer(home, op, now)
        return replies.cap(re.sub(r"^(?:Nej|Ja), ", "", s))

    def _maskin(self, home: Home, c: dict) -> str:
        """Hitta det som visar när maskinen är klar. Märkena gör på olika sätt."""
        reg, rx = er.async_get(self.hass), tid.MASKINER.get(c["mask"], ("", ""))[1]
        dom = {"dammsugare": "vacuum", "gräsklippare": "lawn_mower"}.get(c["mask"])
        bil = re.fullmatch(r"(?:el)?bil(?:en)?|laddningen", c["sak"], re.I)
        ladd = lambda e: e.domain == "binary_sensor" and (e.dclass == "battery_charging" or re.search(r"ladd(?:ar|ning)$|charging$", e.name, re.I))

        def passar(e) -> bool:
            if dom:
                return e.domain == dom
            if bil:
                return ladd(e)
            namn = (e.name, *e.aliases)
            return any(re.search(rx, n, re.I) for n in namn) if rx else any(tid.samma(a, b) for a in syfta.words(c["sak"]) if len(a) > 2 for n in namn for b in syfta.words(n)[:1])

        def typ(e) -> str | None:
            """Hur enheten säger att det är klart."""
            n = e.name.lower()
            if c["ladd"]:
                return "kor" if ladd(e) else "status" if e.domain == "sensor" and not e.attrs.get("unit_of_measurement") and re.search(r"(?:ladd|charg)\w*.*(?:status|state)|status.*(?:ladd|charg)", n) else None
            if e.domain in ("vacuum", "lawn_mower"):
                return "vac"
            if e.domain in ("input_boolean", "binary_sensor") and re.search(r"\b(?:klar|färdig|done|finished|complete)$", n) or e.domain == "sensor" and e.state in ("present", "confirmed"):
                return "flagga"
            if e.domain == "binary_sensor" and (e.dclass == "running" or re.search(r"\b(?:igång|running|in use)$", n)):
                return "kor"
            if e.domain == "sensor" and e.dclass in ("", "enum") and not e.attrs.get("unit_of_measurement") and re.search(r"status|state|tillstånd|läge|operation|\bjobb?\b|phase|\bfas\b", n) and not re.search(r"dörr|door|lucka|anslut|connect|filter", n):
                return "status"
            return {"timestamp": "tid", "power": "watt"}.get(e.dclass) if e.domain == "sensor" and (e.dclass != "timestamp" or re.search(r"slut|klar|finish|end|complet", n)) else None
        grupp: dict[str, list] = {}
        for e in home.entities:
            if passar(e):
                grupp.setdefault((syfta.words(e.name) or [e.id])[0], []).append(e)
        for es in grupp.values():                                     # allt annat på samma maskin hör också dit
            dev = {x.device_id for e in es if (x := reg.async_get(e.id)) and x.device_id}
            if not dom:
                es += [e for e in home.entities if e not in es and (x := reg.async_get(e.id)) and x.device_id in dev]
        val = {k: {e.id: t for e in es if (t := typ(e))} for k, es in grupp.items()}
        val = {k: v for k, v in val.items() if v}
        if len(val) > 1:
            namn = [min((home.by_id[i].name for i in v), key=len).split()[0] for v in val.values()]
            raise Oklart(f"Det finns flera att välja på. Säg vilken: {' eller '.join([', '.join(namn[:-1]), namn[-1]])}")
        if not val:
            raise Oklart(f"Jag ser inte när {c['sak']} är klar")
        k, hur = next(iter(val.items()))
        bast = {i: t for i, t in hur.items() if t not in ("tid", "watt")} or {i: t for i, t in hur.items() if t == "tid"} or hur
        c["hur"], c["ids"] = bast, list(bast)
        if c["ladd"]:
            c["kontakt"] = next((e.id for e in grupp[k] if e.domain == "binary_sensor" and e.dclass == "plug"), None)
        lage = [fas(self.hass.states.get(i), t) for i, t in bast.items()]
        if "kör" not in lage:
            c["mer"] = (" Den laddar inte just nu." if c["ladd"] else " Den är inte igång just nu.") if any(lage) else " Jag får ingen kontakt med den just nu, så det bygger på att den hörs av."
        return ""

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
        if not s.alla:
            hit = [p for i, p in enumerate(hit) if p.par not in {x.id for x in hit[:i]}]           # start och slut hör ihop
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
        return f"{p.gor} {self.planer.nar(p)}" + (f" och {p.efter['gor']} {replies.dur(p.efter['sek'])} senare" if p.efter and not p.fran else "")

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
        if len(ps) == 1 and (andra := self.planer.alla.get(ps[0].par or "")):
            ps = sorted([ps[0], andra], key=lambda p: p.nasta or "")
        if len(ps) <= 2 and (len(ps) == 1 or ps[0].par == ps[1].id) and ps[0].nar.days is not None and (dag := tid.en_dag(rest, now)):          # "väck mig inte imorgon": bara den dagen
            for i, p in enumerate(ps):                                # slutet kan vara efter midnatt
                over = i and (p.nar.time and ps[0].nar.time and p.nar.time < ps[0].nar.time or p.nar.sun in ("sunrise", "dawn"))
                await self.planer.hoppa(p, (datetime.fromisoformat(dag) + timedelta(days=1 if over else 0)).date().isoformat())
            return self._say(ui, log, f"Okej, jag hoppar över det {tid.dag(datetime.fromisoformat(dag), now) or 'idag'}. Sedan fortsätter det som vanligt.")
        rad = [self._rad(p) for p in ps]
        await self.planer.bort([p.id for p in ps])
        return self._say(ui, log, f"Okej, jag ska inte {' eller '.join(rad)}." if len(rad) == 1 or len(rad) == 2 and ps[0].par == ps[1].id else "Okej, allt planerat är borttaget." if not self.planer.alla else f"Okej, {replies._n(len(rad))} saker är borttagna.")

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
            op = _op(o)
            op.ids = tuple(i for i in op.ids if i in home.by_id)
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
                    await self.hass.services.async_call("assist_satellite", "announce", {"entity_id": p.sat, "message": f"{replies.cap(p.msg)}." if p.sag else f"Påminnelse: {p.msg}."}, blocking=True, context=ui.context)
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
        if b is None and (a := kalender.andra(raw, nu)) and (a.saker if isinstance(a, kalender.Andring) else ord_ or said <= {"unknown"} or r.pmin < .8):
            return await self._andra(ui, log, home, raw, a, ord_, mem, nu)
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
                if b.rrule:                                           # tjänsten kan inte lägga in något som återkommer
                    await self._far(ui, e.id)
                    await self.hass.data[DATA_COMPONENT].get_entity(e.id).async_create_event(summary=b.title, dtstart=b.start, dtend=b.end, rrule=b.rrule)
                else:
                    await self._call(ui, "calendar", "create_event", [e.id], summary=b.title, **tider)
            except (HomeAssistantError, ValueError):
                return self._say(ui, log, "Det gick inte att lägga in det i kalendern.", error=True)
            return self._say(ui, log, f"Klart, {b.title} står i kalendern.")
        mem.ja = lagg
        return self._say(ui, log, f"Ska jag lägga in {kalender.bokat(b, dt_util.now())} i kalendern {e.name}?", more=True)

    async def _far(self, ui, eid: str) -> None:
        """Får den som pratar styra kalendern? Tjänster kollar det själva, men det här går vid sidan av dem."""
        if ui.context.user_id and (user := await self.hass.auth.async_get_user(ui.context.user_id)) and not user.permissions.check_entity(eid, POLICY_CONTROL):
            raise HomeAssistantError("Saknar behörighet")

    async def _andra(self, ui, log, home: Home, raw: str, a: kalender.Andring | tid.Nej, ord_: bool, mem, nu: datetime) -> conversation.ConversationResult | None:
        """Ta bort eller flytta en händelse, efter ett ja."""
        kal = [e for e in home.entities if e.domain == "calendar" and e.state != "unavailable"]
        if not kal:
            return self._say(ui, log, OSYNLIG, error=True) if ord_ or self.hass.states.async_all("calendar") and isinstance(a, kalender.Andring) and re.match(r"(?:kan du )?(?:avboka|boka om|ställ in)", raw, re.I) else None
        if isinstance(a, tid.Nej):
            if a.why.startswith("Till vilken"):
                mem.halv = f"{raw} till"
                return self._say(ui, log, a.why, more=True)
            return self._say(ui, log, a.why + ("" if a.why.endswith("?") else "."), error=True)
        if a.sok.name:
            kal = [e for e in kal if any(tid.samma(a.sok.name, w) for w in syfta.words(e.name))]
            if not kal:
                return self._say(ui, log, f"Jag hittar ingen kalender som heter {a.sok.name}.", error=True)
        ev = []
        for e in kal:
            if ent := self.hass.data[DATA_COMPONENT].get_entity(e.id):
                try:
                    ev += [{"summary": x.summary, "description": x.description, "location": x.location, "start": x.start.isoformat(), "end": x.end.isoformat(), "x": x, "ent": ent} for x in await ent.async_get_events(self.hass, a.sok.start, a.sok.end)]
                except HomeAssistantError:
                    return self._say(ui, log, f"Jag får inget svar från kalendern {e.name}.", error=True)
        e = kalender.basta(a.sok, ev, nu, nu.tzinfo)
        if e is None:
            return self._say(ui, log, "Det hittar jag inte i kalendern.", error=True) if ord_ or re.match(r"(?:kan du )?(?:avboka|boka om|skjut|flytta)", raw, re.I) else None
        ent, x = e["ent"], e["x"]
        kan = ent.supported_features or 0
        andra = bool(kan & CalendarEntityFeature.UPDATE_EVENT)
        if not x.uid or not kan & CalendarEntityFeature.DELETE_EVENT and not (andra and a.kind == "flytta") or a.kind == "flytta" and not andra and not kan & CalendarEntityFeature.CREATE_EVENT:
            return self._say(ui, log, "Den kalendern går inte att ändra i från Home Assistant.", error=True)
        vad, gang = kalender._en(e, nu, nu.tzinfo, True), ", bara den gången" if x.recurrence_id or x.rrule else ""

        async def bort() -> None:
            await ent.async_delete_event(x.uid, recurrence_id=x.recurrence_id)

        async def gor(ui, log) -> conversation.ConversationResult:
            lagd = False
            try:
                await self._far(ui, ent.entity_id)
                if a.kind == "bort":
                    await bort()
                    return self._say(ui, log, f"Klart, {x.summary} är borttaget ur kalendern.")
                data = {"summary": x.summary, "dtstart": ny[0], "dtend": ny[1], **({"description": x.description} if x.description else {}), **({"location": x.location} if x.location else {})}
                if andra:
                    await ent.async_update_event(x.uid, data, recurrence_id=x.recurrence_id)
                else:
                    await ent.async_create_event(**data)
                    lagd = True
                    await bort()
            except (HomeAssistantError, NotImplementedError, ValueError):
                return self._say(ui, log, f"{x.summary} står nu på båda tiderna, för den gamla gick inte att ta bort." if lagd else "Det gick inte att ändra i kalendern.", error=True)
            return self._say(ui, log, f"Klart, {x.summary} är flyttat till {nytt}.")
        if a.kind == "flytta":
            ny = kalender.ny_tid(a, e, nu, nu.tzinfo)
            if isinstance(ny, tid.Nej):
                return self._say(ui, log, f"{ny.why}.", error=True)
            d = ny[0] if isinstance(ny[0], datetime) else datetime.combine(ny[0], datetime.min.time(), nu.tzinfo)
            nytt = ((tid.dag(d, nu) or "idag").removeprefix("på ") + (f" {tid.kl(d)}" if isinstance(ny[0], datetime) else ""))
        mem.ja = gor
        return self._say(ui, log, f"Ska jag ta bort {vad}{gang}?" if a.kind == "bort" else f"Ska jag flytta {vad} till {nytt}{gang}?", more=True)
