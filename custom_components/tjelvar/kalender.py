"""Frågor om kalendern och nya händelser. Ren text, utan Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
import re

from . import tid

_FI = re.I
_DAGORD = "(?:" + "|".join(tid.DAGAR) + ")"
_VI = r"(?:jag|vi|man)"
_VECKA = re.compile(r"\b(?:(?P<nv>nästa vecka)|(?P<v>(?:i|den här|hela|under|resten av) veckan|de närmaste dagarna|närmaste veckan|framöver)|(?P<h>(?:i|till) helgen|den här helgen))\b", _FI)
_FRAGOR = re.compile(rf"\bkalender|\b(?:inplanerat|inbokat|inbokad|inbokade|uppbokad)\b|\b(?:har|finns)\b.*\b(?:möten?|mötet|bokat|planerat|händelser|lektion(?:en|er)?|aktiviteter)\b|\b(?:vilka|vad för|några) (?:möten|lektioner|aktiviteter|händelser)\b.*\b(?:har|finns|står)\b|\bnästa (?:möte|händelse|sak|aktivitet|lektion|bokning)\b|\bpå schemat\b", _FI)
_DAGFRAGA = re.compile(rf"^(?:så |och |hej )?(?:vad (?:händer|sker|gör {_VI}|ska {_VI} göra|har {_VI}(?: för mig| för oss| för sig)?(?: kvar)?|är det som händer|står det)|har {_VI} (?:något|nåt|någonting)(?: annat)?(?: kvar| för mig| för oss)?|är {_VI} (?:upptagen|upptagna|ledig|lediga|fri|fria)|hur ser)\b", _FI)
_LEDIG = re.compile(rf"\bär {_VI} (?:ledig|lediga|fri|fria)\b", _FI)
_NASTA = re.compile(r"\bnästa (?P<w>möte|händelse|sak|aktivitet|lektion|bokning)\b", _FI)
_NAR = re.compile(rf"^(?:så |och |hej )?(?:när|vilken dag|vilken tid|hur dags|var|vem|vilka)\b", _FI)
_TOMMA = set("när var vem vilka vilken vilket vad är blir börjar slutar ska skall har jag vi du man den det de en ett till på i hos med av för om att och eller så min mitt mina vår vårt våra ditt din nästa dag tid dags hur mycket många få får gå åka ha träffa göra vara behöver enligt kalendern kalender personliga egen som här idag imorgon ikväll kväll någon något några kommer veckan vecka helgen igen egentligen planerat inplanerat".split())
_BOKA = re.compile(r"^(?:(?:kan|skulle|vill) du (?:kunna )?|jag vill |snälla )*(?P<v>boka(?: in)?|lägga? in|lägga? till|skriva? in|skriva? upp|skriva? ner|sätta? in|sätta? upp|föra? in|planera(?: in)?)\s+(?P<r>.+)$", _FI)
_I_KAL = re.compile(r"\s*\b(?:i|till|på|in i)\s+(?:min\s+|vår\s+|den\s+)?(?:(?P<n>\w+)\s+|(?P<n2>\w{3,}?)-?)?kalendern?\b", _FI)
_KL = r"(?:(?:klockan|kl\.?)\s+)?"
_SPANN = re.compile(rf"\b(?:mellan|från)\s+(?P<a>{_KL}(?:{tid._SPEC.replace('?P<', '?P<a_')}|{tid._N}))\s+(?:och|till)\s+(?P<b>{_KL}(?:{tid._SPEC.replace('?P<', '?P<b_')}|{tid._N}))(?!\w)", _FI)
_LANGD = re.compile(rf"\s*\bi\s+(?:(?P<h>{tid._N}|en)\s+timm(?:e|ar)(?P<x>\s+och\s+en\s+halv)?|(?P<hh>en\s+halvtimme)|(?P<ett>en\s+och\s+en\s+halv\s+timme)|(?P<m>{tid._N})\s+minuter)(?!\w)", _FI)


DAG = "Vilken dag och tid?"


@dataclass
class Fraga:
    """Vad som efterfrågas."""

    kind: str                                   # range, next, free, find
    start: datetime
    end: datetime
    label: str = ""                             # "imorgon", "på fredag"
    words: list[str] = field(default_factory=list)
    name: str | None = None                     # vems kalender
    ja: bool = True                             # går att svara ja eller nej på


@dataclass
class Bokning:
    """En ny händelse. Bara datum = hela dagen."""

    title: str
    start: datetime | date
    end: datetime | date
    name: str | None = None


def _spann(text: str, now: datetime) -> tuple[datetime, datetime, str] | None:
    """Tiden frågan gäller."""
    idag = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if m := _VECKA.search(text):
        if m["nv"]:
            a = idag + timedelta(days=7 - now.weekday())
            return a, a + timedelta(days=7), "nästa vecka"
        if m["h"]:
            a = idag + timedelta(days=max(0, 5 - now.weekday()))
            return max(a, now), idag + timedelta(days=7 - now.weekday()), "i helgen"
        return now, idag + timedelta(days=7), "den närmaste veckan"
    m = tid._DAY.search(text) or re.search(rf"\b(?P<dag>{_DAGORD})en\b", text, _FI)
    if not m:
        return None
    if "om" in m.re.groupindex:
        n, part = tid._day(m, now)
    else:
        n, part = (tid.DAGAR.index(m["dag"].lower()) - now.weekday()) % 7, None
    n = 7 if n == 0 and m["dag"] else n or 0           # "på lördag" sagt en lördag
    a = idag + timedelta(days=n)
    h = {"am": (0, 12), "pm": (12, 24), "natt": (0, 6)}.get(part, (0, 24))
    if re.search(r"kväll", m[0], _FI):
        h = (17, 24)
    if part == "natt" and n == 0:
        a += timedelta(days=1)
    s, e = a + timedelta(hours=h[0]), a + timedelta(hours=h[1])
    lab = tid.dag(a, now) or ("ikväll" if h[0] == 17 else "idag")
    return max(s, now) if n == 0 else s, e, lab + (" kväll" if h[0] == 17 and n else "")


def _namn(text: str) -> str | None:
    """'familjens kalender', 'Elsas kalender', 'i kalendern jobb'."""
    if m := re.search(r"\b(\w{3,}?)s?-?kalendern\b", text, _FI):
        return m[1].lower()
    m = re.search(r"\b(\w{3,})\s+kalender\b", text, _FI)
    if m and m[1].lower() not in ("min", "vår", "mina", "personliga", "egna", "den", "din", "någon", "vilken"):
        return re.sub(r"s$", "", m[1].lower())
    return None


def fraga(text: str, now: datetime) -> Fraga | None:
    """Är det en fråga om kalendern? "Vad händer på fredag", "när är mitt nästa möte"."""
    if f := _fraga(text, now):
        f.ja = bool(re.match(r"(?:så |och |hej )?(?:har|finns|är|står|händer|ska|kommer)\b", text.strip(), _FI))
    return f


def _fraga(text: str, now: datetime) -> Fraga | None:
    t = text.strip(" .!?")
    s = _spann(t, now)
    far = now + timedelta(days=60)
    if re.search(r"\b(?:lista\w*|handla|köpa|datum|temperatur\w*|för (?:dag|väder|vecka))\b", t, _FI):
        return None
    if re.search(r"\bdu\b", t, _FI) and not re.search(r"\bkalender", t, _FI) or tid._GOR.match(t):
        return None
    if m := _NASTA.search(t):
        return Fraga("next", now, far, words=[] if m["w"].lower() in ("sak", "händelse", "aktivitet", "bokning") else [m["w"].lower()], name=_namn(t))
    if s and (_DAGFRAGA.match(t) or _FRAGOR.search(t)) and not re.search(r"\b(?:väder|vädret|grader|varmt|kallt|regn\w*|snö\w*|klockan|datum|ute)\b", t, _FI):
        ord_ = [] if re.search(r"\bkalender|händer|inplanerat|inbokat", t, _FI) and not re.search(r"\blektion|\bmöte", t, _FI) else [w for w in ("möte", "lektion") if w in t.lower()]
        return Fraga("free" if _LEDIG.search(t) else "range", *s, words=ord_, name=_namn(t))
    if _FRAGOR.search(t) and not re.search(r"\blista\b", t, _FI) and not _NAR.match(t):
        idag = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return Fraga("range", now, idag + timedelta(days=7), "den närmaste veckan", [w for w in ("möte", "lektion") if w in t.lower()], _namn(t))
    return None


def sok(text: str, now: datetime) -> Fraga | None:
    """"När är tandläkaren", "vem ska jag äta middag med": orden letas upp bland händelserna."""
    t = text.strip(" .!?")
    if not (_NAR.match(t) or re.match(rf"^(?:kommer|ska|har|är)\b", t, _FI) or re.search(r"\bkalender", t, _FI)):
        return None
    ws = [w for w in re.findall(r"[\wåäöéü]+", t.lower()) if len(w) > 2 and w not in _TOMMA and w not in tid.DAGAR and w not in tid._MAN]
    s = _spann(t, now)
    return Fraga("find", s[0] if s else now, s[1] if s else now + timedelta(days=60), s[2] if s else "", ws, _namn(t)) if ws else None


def traff(ord_: list[str], e: dict) -> int:
    """Hur många av orden som finns i händelsen, oavsett böjning."""
    har = re.findall(r"[\wåäöéü]+", f"{e.get('summary') or ''} {e.get('description') or ''} {e.get('location') or ''}".lower())
    return sum(any(tid.samma(w, h) for h in har) for w in ord_)


def tider(e: dict, tz) -> tuple[datetime, datetime, bool]:
    """Start, slut och om det är hela dagen."""
    heldag = len(e["start"]) == 10
    f = lambda x: datetime.fromisoformat(x) if not heldag else datetime.fromisoformat(x + "T00:00")
    a, b = f(e["start"]), f(e["end"])
    fix = lambda x: x.astimezone(tz) if x.tzinfo else x.replace(tzinfo=tz)
    return fix(a), fix(b), heldag


def _en(e: dict, now: datetime, tz, dag: bool) -> str:
    a, b, heldag = tider(e, tz)
    d = (tid.dag(a, now) or "idag") if a >= now or a.date() >= now.date() else ""
    n = e.get("summary") or "något utan namn"
    if heldag:
        return f"{n} {d + ' ' if dag and d else ''}hela dagen" if (b - a).days <= 1 else f"{n} {'' if a > now else 'till och med '}{tid.dag(a if a > now else b - timedelta(days=1), now) or 'idag'}"
    return f"{n} {d + ' ' if dag and d else ''}{tid.kl(a)}" if a >= now else f"{n} till {tid.kl(b)}"


def _rad(xs: list[str]) -> str:
    return " och ".join([", ".join(xs[:-1]), xs[-1]]) if len(xs) > 1 else xs[0]


def svar(f: Fraga, ev: list[dict], now: datetime, tz) -> str | None:
    """Svaret i ord. None = inget som passar (för sökningar)."""
    if f.start.hour == f.start.minute == 0:            # festen som slutar ett på natten hör till dagen innan
        ev = [e for e in ev if not (tider(e, tz)[0] < f.start and tider(e, tz)[1] <= f.start + timedelta(hours=6))]
    ev = sorted(ev, key=lambda e: tider(e, tz)[0])
    if f.kind == "find":
        best = max((traff(f.words, e) for e in ev), default=0)
        hit = [e for e in ev if best and traff(f.words, e) == best]
        if not hit or best < max(1, len(f.words) / 3):
            return None
        return cap(_rad([_en(e, now, tz, True) for e in hit[:3]]))
    if f.words and (x := [e for e in ev if traff(f.words, e)]):
        ev = x
    elif f.words and f.kind == "range":                # det kan stå under ett annat namn: säg vad som finns
        inga = f"{'Nej, inga' if f.ja else 'Inga'} { {'möte': 'möten', 'lektion': 'lektioner'}[f.words[0]]}"
        andra = svar(replace(f, words=[], ja=False), ev, now, tz) if ev else ""
        return f"{inga}, men {andra[:1].lower()}{andra[1:]}" if ev else f"{inga} {f.label}"
    if f.kind == "next":
        ev = [e for e in ev if tider(e, tz)[0] >= now]
        return f"Nästa är {_en(ev[0], now, tz, True)}" if ev else "Det står inget mer i kalendern de närmaste två månaderna"
    en_dag = (f.end - f.start) <= timedelta(days=1)
    if not ev:
        inget = f"det står inget i kalendern {f.label}"
        return ("Ja, " if f.kind == "free" else "Nej, ") + inget if f.ja else cap(inget)
    r = _rad([_en(e, now, tz, not en_dag) for e in ev[:6]]) + (f" och {len(ev) - 6} till" if len(ev) > 6 else "")
    return f"{'Nej, ' if f.kind == 'free' else ''}{f.label if f.kind == 'free' else cap(f.label)} står det {r}" if en_dag else f"{'Nej, d' if f.kind == 'free' else 'D'}et står {r}"


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def boka(text: str, now: datetime) -> Bokning | tid.Nej | None:
    """"Boka tandläkare på fredag klockan tio", "lägg in semester i kalendern den 3 juli"."""
    m = _BOKA.match(text.strip(" .!?"))
    if not m or re.search(r"\blistan?\b|\blista\b", text, _FI) or tid._REMIND.search(text) or tid._WAKE.search(text) or tid._TIMER.search(text):
        return None
    t, v = m["r"], m["v"].lower()
    kal = _I_KAL.search(t)
    if not kal and not re.match(r"boka|planera|lägga? in|skriva? in|föra? in", v):
        return None
    namn = _namn(t) or (re.sub(r"s$", "", kal["n"].lower()) if kal and kal["n"] and kal["n"].lower() not in ("min", "vår", "den", "personliga") else None)
    t = _I_KAL.sub(" ", t, count=1) if kal else t
    if tid.varje(t):
        return tid.Nej("Återkommande händelser får du lägga in i kalendern själv")
    langd, slut = timedelta(hours=1), None
    if x := _LANGD.search(t):
        langd = timedelta(minutes=30 if x["hh"] else 90 if x["ett"] else tid.tal(x["m"]) if x["m"] else (tid.tal(x["h"]) or 1) * 60 + (30 if x["x"] else 0))
        t = tid._cut(t, x)
    cl = None
    if x := _SPANN.search(t):
        k = lambda s: tid._clock(re.fullmatch(rf"{_KL}(?:{tid._SPEC}|{tid._PLAIN})", s, _FI))
        cl, slut = k(x["a"]), k(x["b"])
        t = tid._cut(t, x)
    elif x := tid._CLOCK.search(t) or tid._LOOSE.search(t) or tid._VID.search(t):
        cl, t = tid._clock(x), tid._cut(t, x)
    if (x := tid.dag_ur(t, now)) is None:
        return tid.Nej("Säg en dag i taget")
    n, part, t, vecka = x
    titel = re.sub(r"\s+", " ", t).strip(" ,.-")
    titel = re.sub(r"^(?:in|ett|en|att|om)\s+", "", titel, flags=_FI)
    titel = re.sub(r"\s+(?:på|den|i|till|från|vid)$", "", titel, flags=_FI)
    if not titel:
        return tid.Nej("Vad ska det stå i kalendern?")
    if cl is None and n is None:
        return tid.Nej(DAG) if kal or v.startswith("boka") else None
    titel = cap(titel)
    if cl is None:
        a = (now + timedelta(days=7 if n == 0 and vecka else n)).date()
        return Bokning(titel, a, a + timedelta(days=1), namn)
    a = tid._at(cl, n, part, now, veckodag=vecka)
    b = a + langd
    if slut:
        b = a.replace(hour=slut[0], minute=slut[1])
        while b <= a:
            b += timedelta(hours=12 if not slut[2] else 24)
    return Bokning(titel, a, b, namn)


def bokat(b: Bokning, now: datetime) -> str:
    """'Tandläkare på fredag klockan 10.00 till 11.00'."""
    if not isinstance(b.start, datetime):
        d = datetime.combine(b.start, datetime.min.time(), now.tzinfo)
        return f"{b.title} {tid.dag(d, now) or 'idag'}, hela dagen"
    return f"{b.title} {tid.dag(b.start, now) or 'idag'} {tid.kl(b.start)} till {tid.kl(b.end)[8:]}"
