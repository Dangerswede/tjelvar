"""När något ska göras: klockslag, dagar, solen och villkor. Ren text, utan Home Assistant.

"släck i hallen varje kväll klockan tio om ingen är hemma" delas i kommandot "släck i hallen",
tiden och villkoret. Kommandot läser modellen som vanligt. Det som inte går att förstå säkert
blir ett nej, aldrig en gissning: fel tid märks först när det redan har hänt.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import re

_ENTAL = ["noll", "ett", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv", "tretton", "fjorton", "femton", "sexton", "sjutton", "arton", "nitton"]
_TAL = {w: i for i, w in enumerate(_ENTAL)} | {"en": 1}
for _i, _t in enumerate(("tjugo", "trettio", "fyrtio", "femtio", "sextio", "sjuttio", "åttio", "nittio"), 2):
    _TAL |= {_t + ("" if not k else _ENTAL[k]): _i * 10 + k for k in range(10)} | {_t + "en": _i * 10 + 1}
_N = r"(?:\d{1,2}|" + "|".join(sorted(_TAL, key=len, reverse=True)) + ")"
DAGAR = ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"]
_MAN = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november", "december"]
_ORD = {w: i for i, w in enumerate("första andra tredje fjärde femte sjätte sjunde åttonde nionde tionde elfte tolfte trettonde fjortonde femtonde sextonde sjuttonde artonde nittonde tjugonde tjugoförsta tjugoandra tjugotredje tjugofjärde tjugofemte tjugosjätte tjugosjunde tjugoåttonde tjugonionde trettionde trettioförsta".split(), 1)}
_DAG = "(?:" + "|".join(DAGAR) + ")"
_FI = re.I

_KL = r"(?:\b(?:klockan|kl\.?)\s+)"
_SPEC = rf"(?P<half>halv\s+(?P<hn>{_N}))|(?P<rel>(?P<rm>kvart|{_N})(?:\s+minuter)?\s+(?P<ri>i|över)\s+(?P<rh>halv\s+)?(?P<rn>{_N}))|(?P<dig>\d{{1,2}}[:.]\d{{2}})(?!\s*(?:grad|procent|kron|%|°))"
_PLAIN = rf"(?P<h>{_N})(?:\s+och\s+(?P<m>{_N})(?!\w)|\s+(?P<m0>noll(?:\s+noll)?|\d{{2}}|femton|tjugo|trettio|fyrtiofem)(?!\w)(?!\s*(?:grad|procent|kron|%|°)))?"
_CLOCK = re.compile(rf"{_KL}(?:{_SPEC}|{_PLAIN})(?!\w)(?!\s*(?:grad|procent|kron|%|°))", _FI)
_LOOSE = re.compile(rf"(?:\b(?:på|till|vid)\s+)?\b(?:{_SPEC})(?!\w)", _FI)                         # "halv åtta" utan "klockan"
_BARE = re.compile(rf"(?:\b(?:på|till|vid)\s+)?\b(?P<h>{_N})(?!\w)(?!\s*(?:grad|procent|minut|timm|sekund|dag))", _FI)      # bara vid väckning: "väck mig sju"

_PART = {"morgon": "am", "morgonen": "am", "bitti": "am", "förmiddag": "am", "förmiddagen": "am", "eftermiddag": "pm", "eftermiddagen": "pm", "kväll": "pm", "kvällen": "pm", "natt": "natt", "natten": "natt"}
_P = r"(?:morgonen|morgon|bitti|förmiddagen|förmiddag|eftermiddagen|eftermiddag|kvällen|kväll|natten|natt)"
_RECUR = re.compile(rf"\b(?:varje|var|alla|på|om)\s+(?P<a>vardagar(?:na)?|vardag|helger(?:na)?|helg|dagar|dag|{_DAG}(?:ar(?:na)?)?|(?P<p>{_P}|morgnar(?:na)?|kvällar(?:na)?|nätter(?:na)?))(?:\s+(?P<p2>{_P}))?(?P<b>(?:\s*,\s*{_DAG}(?:ar(?:na)?)?)*(?:\s+och\s+{_DAG}(?:ar(?:na)?)?)?)(?!\w)", _FI)
_DAY = re.compile(rf"\b(?:(?P<om>i\s?övermorgon)|(?P<im>i\s?morgon)(?:\s+(?:på\s+)?(?P<p1>{_P}))?|i\s?(?P<p2>kväll|natt|eftermiddag|förmiddag)|(?P<idag>i\s?dag)|(?:nu\s+)?(?:på\s+|nästa\s+)?(?P<dag>{_DAG})(?:en)?(?:\s+(?P<p3>{_P}))?|på\s+(?P<p4>morgonen|förmiddagen|eftermiddagen|kvällen|natten)"
                  rf"|(?:den\s+)(?P<dn>\d{{1,2}}(?::?e|:?a)?|{'|'.join(sorted(_ORD, key=len, reverse=True))})\s+(?P<mn>{'|'.join(_MAN)})|(?:på\s+)?(?P<hog>nyårsafton|nyårsdagen|julafton|juldagen|annandagen|trettondagen))(?!\w)", _FI)
_HOG = {"nyårsafton": (12, 31), "nyårsdagen": (1, 1), "julafton": (12, 24), "juldagen": (12, 25), "annandagen": (12, 26), "trettondagen": (1, 6)}
_OFF = rf"(?:(?P<on>en\s+halvtimme|en\s+kvart|{_N}\s+(?:minuter|minut|timmar|timme))\s+(?P<od>före|innan|efter)\s+)"
_SUN = re.compile(rf"(?:{_OFF}|\b(?:vid|i|när|då|så\s+fort|så\s+snart)\s+)(?:(?P<ned>solnedgång(?:en)?|skymning(?:en)?|solen\s+(?:går|gått|har\s+gått)\s+ner)|(?P<upp>soluppgång(?:en)?|gryning(?:en)?|solen\s+(?:går|gått|har\s+gått)\s+upp))(?!\w)"
                  rf"|\b(?:när|då|så\s+fort|så\s+snart)\s+(?:det\s+)?(?:(?P<dusk>(?:blir|är|blivit|har\s+blivit)\s+mörkt|mörknar)|(?P<dawn>(?:blir|är|blivit|har\s+blivit)\s+ljust|ljusnar))(?:\s+(?:ute|utomhus))?(?!\w)", _FI)
_VID = re.compile(rf"\b(?:vid|runt|kring|omkring)\s+(?!en\b)(?P<h>{_N})(?:\s?-?\s?tiden)?(?!\w)(?!\s*(?:grad|procent|kron|%|°|öppna|och))", _FI)              # "vid elva", "vid elvatiden"
_FAST = re.compile(r"\b(?:(?:vid|klockan)\s+)?(?P<w>midnatt|lunchtid|lunch)(?!\w)", _FI)
# start utan slut, slut utan start och ungefär: hellre nej än halva saken
_NEJ = re.compile(rf"\d\s?[-–]\s?\d{{1,2}}(?![\d-])|\b(?:till|fram\s+till|tills|innan|före|efter|senast|från)\s+(?:{_KL}|(?:halv|kvart)\s+(?:i\b|över\b|{_N}(?!\w)))|\bmellan\s+(?:{_KL})?(?:halv\s+)?{_N}\s+och\s+(?:halv\s+)?{_N}(?!\s*(?:grad|procent))|\btills\b|\b(?:före|innan|efter|senast|strax\s+\w+)\s+(?!en\b|ett\b){_N}(?!\w)(?!\s*(?:minut|timm|sekund|grad|procent|dag|vecko|%))|\bnågon\s+gång\b|\bomkring\b.*\beller\b", _FI)

_IMP = {"tänder": "tänd", "släcker": "släck", "stänger": "stäng", "sätter": "sätt", "öppnar": "öppna", "startar": "starta", "slår": "slå", "låser": "lås", "höjer": "höj", "sänker": "sänk", "spelar": "spela", "kör": "kör", "drar": "dra", "dammsuger": "dammsug",
        "vattnar": "vattna", "pausar": "pausa", "dimrar": "dimra", "väcker": "väck", "ställer": "ställ", "skickar": "skicka", "städar": "städa", "fäller": "fäll", "aktiverar": "aktivera", "stoppar": "stoppa", "ropar": "ropa", "klipper": "klipp", "gör": "gör", "påminner": "påminn", "skruvar": "skruva", "vrider": "vrid", "rullar": "rulla", "laddar": "ladda"}
_VERB = r"(?:tänd|släck|stäng|sätt|öppna|starta|slå|lås|höj|sänk|spela|kör|dra|dammsug|vattna|pausa|dimra|väck|ställ|skicka|städa|fäll|aktivera|stoppa|ropa|klipp|gör|påminn|skruva|vrid|rulla|ladda|säg|sluta|avbryt|be|låt)"
_GOR = re.compile(rf"(?:(?:ska|kan|vill|skulle)\s+du\b|(?:{'|'.join(_IMP)})\s+du\b|\bdu\s+(?:kan|ska|får|{'|'.join(_IMP)})\b|{_VERB}\b)", _FI)
_HJALP = r"(?:ska|skall|kan|måste|brukar|vill|får|skulle|bör|kommer\s+att|hinner|tänker|tänkte|behöver|orkar)"
_VI = r"(?:vi|jag|ni|man|dom|de|han|hon|barnen|alla|någon)"
_ANNAN = re.compile(rf"\b{_VI}\s+{_HJALP}\s+(?:\w+\s+){{0,2}}?{_VERB}\b|\b(?!kan\s+(?:vi|man)\b){_HJALP}\s+{_VI}\s+(?:\w+\s+){{0,2}}?{_VERB}\b", _FI)             # "på fredag ska vi städa": det är inte Tjelvar som ska göra det
_ANNARS = re.compile(r"\bannars\b", _FI)


@dataclass
class Nar:
    """Tidpunkten, det återkommande eller det som ska inväntas."""

    at: str | None = None                       # en gång: 2026-12-26T22:00
    time: str | None = None                     # återkommande: 22:00
    days: list[int] | None = None               # 0 = måndag. None = en gång
    sun: str | None = None                      # sunset, sunrise, dusk, dawn
    offset: int = 0                             # minuter
    cond: dict | None = None                    # villkoret, se villkor(). Ett andra villkor ligger i cond["och"]
    mode: str = ""                              # för villkor: now = kolla nu, next = nästa gång, each = varje gång


@dataclass
class Del:
    """Ett kommando med sin tid."""

    cmd: str
    nar: Nar
    kind: str = "do"                            # do, wake, remind
    msg: str = ""
    att: bool = False                           # "om att ringa banken", inte "om tvätten"
    sag: bool = False                           # "säg till när tvätten är klar": det är själva händelsen som sägs
    nu: bool = False                            # görs på en gång. Det är slutet som är planerat
    vand: bool = False                          # slutet: tvärtom mot kommandot före
    slut: str = ""                              # slutet i ord, när starten följer solen och måste räknas ut först
    sedan: Del | None = None                    # slutet som hör till den här starten


@dataclass
class Nej:
    """Tiden eller villkoret går inte att lita på. why sägs högt."""

    why: str


VET_EJ = "Det kan jag inte hålla reda på"
TID = "Vilken tid?"
SLUT = "Start och slut förstod jag inte. Säg dem var för sig, till exempel: tänd i hallen klockan sju och släck i hallen klockan tio"
VAND = "Jag vet inte vad som ska hända efteråt. Säg det också, till exempel: sätt värmen på 22 klockan sju och på 19 klockan nio"


def tal(w: str) -> int | None:
    w = re.sub(r"\s+", "", w.lower())
    return int(w) if w.isdigit() else _TAL.get(w)


_HUR = rf"(?:(?:cirka|ungefär|typ|bara|minst|ca)\s+)?(?:(?P<hh>en\s+halvtimme|en\s+halv\s+timme|halvtimmen)|(?P<kv>en\s+kvart)|(?P<th>tre\s+kvart)|(?P<eh>en\s+och\s+en\s+halv\s+timme)|(?P<n>{_N})\s*(?P<e>sekunder|sekund|minuter|minut|min|timmar|timme)(?P<x>\s+och\s+en\s+halv)?)"


def langd(m: re.Match) -> int:
    """Sekunder."""
    if m["hh"] or m["kv"] or m["th"] or m["eh"]:
        return 1800 if m["hh"] else 900 if m["kv"] else 2700 if m["th"] else 5400
    e = {"s": 1, "m": 60, "t": 3600}[m["e"][0].lower()]
    return tal(m["n"]) * e + (e // 2 if m["x"] else 0)


# ------------------------------------------------------------------ tider
def _clock(m: re.Match) -> tuple[int, int, bool] | None:
    """Timme, minut och om timmen är entydig (13-24, 0 eller 07.00)."""
    g = m.groupdict()
    if g.get("dig"):
        a, b = re.split(r"[:.]", g["dig"])
        h, mi, exact = int(a), int(b), len(a) == 2 and a[0] == "0"
    elif g.get("half"):
        h, mi, exact = tal(g["hn"]) - 1, 30, False
        h = h % 24 if h >= 0 else 23
        exact = h > 12
        h = 12 if h == 0 and not exact else h           # "halv ett" är 12.30
    elif g.get("rel"):
        n, q = tal(g["rn"]), 15 if g["rm"].lower() == "kvart" else tal(g["rm"])
        t = n * 60 - (30 if g["rh"] else 0) + (q if g["ri"].lower() == "över" else -q)
        h, mi = t // 60 % 24, t % 60
        h, exact = (12, False) if h == 0 and n <= 12 else (h, h > 12)
    else:
        h, x = tal(g["h"]), g.get("m") or g.get("m0")
        mi = 0 if not x or x.lower().startswith("noll") else tal(x)
        exact = False
    if h is None or mi is None or not 0 <= h <= 24 or not 0 <= mi < 60:
        return None
    return h % 24, mi, exact or h > 12 or h == 0


def _hour(h: int, exact: bool, part: str | None, morgon: bool) -> list[int]:
    """Timmar som kan vara menade, troligast först."""
    if exact:
        return [h]
    if part == "am":
        return [h]
    if part == "pm":
        return [h + 12 if h < 12 else 0]               # "tolv ikväll" är midnatt
    if part == "natt":
        return [0 if h == 12 else h if h < 8 else h + 12]
    if morgon:
        return [h]
    return [h, (h + 12) % 24]


def _day(m: re.Match | None, now: datetime) -> tuple[int | None, str | None]:
    """Antal dagar fram och del av dygnet. None = inte sagt."""
    if m is None:
        return None, None
    g = m.groupdict()
    part = _PART.get((g["p1"] or g["p2"] or g["p3"] or g["p4"] or "").lower())
    if g["om"]:
        return 2, part
    if g["im"]:
        return 1, part
    if g["dag"]:
        d = (DAGAR.index(g["dag"].lower()) - now.weekday()) % 7
        return (d or 7) if "nästa" in m[0].lower() else d, part
    if g["mn"] or g["hog"]:
        if g["hog"]:
            mo, da = _HOG[g["hog"].lower()]
        else:
            w = re.sub(r":?[ea]$", "", g["dn"].lower()) if g["dn"][0].isdigit() else g["dn"].lower()
            mo, da = _MAN.index(g["mn"].lower()) + 1, int(w) if w.isdigit() else _ORD[w]
        for y in (now.year, now.year + 1):
            try:
                d = (datetime(y, mo, da).date() - now.date()).days
            except ValueError:
                continue
            if d >= 0:
                return d, part
        return None, part
    return (0 if g["idag"] or g["p2"] else None), part


def dag_ur(text: str, now: datetime) -> tuple[int | None, str | None, str, bool] | None:
    """Dagen, delen av dygnet, det som blir kvar och om det var en veckodag. "klockan sju på kvällen på fredag" har båda, i valfri ordning. None = två olika dagar."""
    n = part = None
    vecka = False
    while m := _DAY.search(text):
        a, p = _day(m, now)
        if a is not None and n is not None and a != n and not m["p2"]:
            return None
        n, part, vecka = a if n is None else n, part or p, vecka or bool(m["dag"])
        text = _cut(text, m)
    return n, part, text, vecka


def _at(c: tuple[int, int, bool], days: int | None, part: str | None, now: datetime, morgon=False, veckodag=False, kvall=5) -> datetime:
    """Nästa gång klockan är så mycket."""
    h, mi, exact = c
    base = now.replace(hour=0, minute=0, second=0, microsecond=0)
    hs = _hour(h, exact, part, morgon)
    if part == "natt" and hs[0] < 12 and days == 0 and now.hour >= hs[0]:
        days = 1                                        # "klockan ett i natt" sagt på kvällen
    if part == "pm" and hs[0] == 0 and days is not None:
        days += 1
    if days is None or days == 0 and not veckodag:
        can = sorted(base + timedelta(days=d, hours=x, minutes=mi) for d in ((0, 1) if days is None or part else (0,)) for x in hs)
        return next((t for t in can if t > now), can[-1] + timedelta(days=0 if can[-1] > now else 1))
    if len(hs) > 1:                                     # "imorgon klockan fyra": eftermiddag, men sju är på morgonen
        hs = [hs[1] if 1 <= h <= kvall else h]
    t = base + timedelta(days=days, hours=hs[0], minutes=mi)
    return t if t > now else t + timedelta(days=7 if veckodag else 1)


def varje(text: str) -> re.Match | None:
    """Det återkommande i "varje kväll" och "på måndagar". "På måndag" är en enda dag."""
    return next((m for m in _RECUR.finditer(text) if not m[0].lower().startswith(("på", "om")) or re.search(r"(?:ar|er)(?:na)?$", m["a"], _FI)), None)


def _days(m: re.Match) -> tuple[list[int], str | None]:
    a, p = m["a"].lower(), _PART.get((m["p2"] or m["p"] or "").lower())
    if m["p"] and m["p"].lower().startswith(("morgn", "kväll", "nätt")):
        p = {"m": "am", "k": "pm", "n": "natt"}[m["p"][0].lower()]
    if a.startswith("vardag"):
        d = [0, 1, 2, 3, 4]
    elif a.startswith("helg"):
        d = [5, 6]
    else:
        d = sorted({DAGAR.index(x.lower()) for x in re.findall(_DAG, a + (m["b"] or ""), _FI)}) or list(range(7))
    return d, p


# ------------------------------------------------------------------ villkor
_LEAD = r"(?:(?P<each>varje\s+gång|alla\s+gånger|alltid\s+när)|(?P<next>så\s+fort(?:\s+som)?|så\s+snart(?:\s+som)?|nästa\s+gång|när|då)|(?P<now>(?:bara\s+|endast\s+|men\s+bara\s+)?(?:om|ifall)|förutsatt\s+att|såvida))"
_TALET = rf"(?P<v>minus\s+{_N}|-?\d+(?:[.,]\d+)?|{_N}(?:\s+(?:komma|och)\s+{_N})?|noll)"
_ENH = r"(?:\s*(?:grader(?:\s+varmt)?|grad|procent|%|°c?|kronor|krona|kr|öre|watt|kilowatt|lux|ppm))?"
_PLATS = r"(?P<p>(?:i|på|vid|hos)\s+.+?|ute|utomhus|inne|inomhus|här(?:\s+inne)?)"
_OVER = r"(?P<o>varmare\s+än|hetare\s+än|högre\s+än|mer\s+än|större\s+än|dyrare\s+än|över|minst|kallare\s+än|svalare\s+än|lägre\s+än|mindre\s+än|billigare\s+än|under|högst)"
_BLIR = r"(?P<b>är|ligger\s+på|ligger|blir|blivit|har\s+blivit|går|gått|har\s+gått|stiger|sjunker|kommer|faller)(?:\s+(?:upp|ner|ned))?"
_VARDE = [
    (re.compile(rf"det\s+{_BLIR}(?:\s+{_PLATS})??\s+{_OVER}\s+{_TALET}{_ENH}(?:\s+{_PLATS.replace('?P<p>', '?P<p2>')})?", _FI), "temp"),
    (re.compile(rf"(?:temperaturen|tempen|värmen)(?:\s+{_PLATS})?\s+{_BLIR}\s+{_OVER}\s+{_TALET}{_ENH}(?:\s+{_PLATS.replace('?P<p>', '?P<p2>')})?", _FI), "temp"),
    (re.compile(rf"(?:luftfuktigheten|fuktigheten|fukten)(?:\s+{_PLATS})?\s+{_BLIR}\s+{_OVER}\s+{_TALET}{_ENH}(?:\s+{_PLATS.replace('?P<p>', '?P<p2>')})?", _FI), "fukt"),
    (re.compile(rf"(?:elpriset|elen|strömmen|elpriserna)()?\s+{_BLIR}\s+{_OVER}\s+{_TALET}{_ENH}", _FI), "elpris"),
    (re.compile(rf"(?:elförbrukningen|förbrukningen|effekten)()?\s+{_BLIR}\s+{_OVER}\s+{_TALET}{_ENH}", _FI), "effekt"),
    (re.compile(rf"(?:batteriet|batterinivån|laddningen)\s+(?:i|på|hos)\s+(?P<sak>.+?)\s+{_BLIR}\s+{_OVER}\s+{_TALET}{_ENH}", _FI), "batteri"),
    (re.compile(rf"(?P<sak>\S+)\s+(?:har|fått|har\s+fått|får)(?P<b>)\s+{_OVER}\s+{_TALET}\s*(?:procent|%)(?:\s+(?:batteri|laddning))?", _FI), "batteri"),
]
_FRAGA = {"temp": "hur varmt är det", "fukt": "hur hög är luftfuktigheten", "elpris": "hur mycket kostar elen", "effekt": "hur mycket el använder vi"}
_LAGE = {"open": r"öppen|öppet|öppna|öppnad|öppnat|öppnade", "closed": r"stängd|stängt|stängda", "locked": r"låst|låsta", "unlocked": r"olåst|olåsta|upplåst|upplåsta", "on": r"på|igång|tänd|tänt|tända|påslagen|påslaget|påslagna", "off": r"av|släckt|släckta|släckt|avstängd|avstängt|avstängda"}
_HAND = {"open": r"öppnas", "closed": r"stängs|stängts", "locked": r"låses", "unlocked": r"låses\s+upp", "on": r"tänds|startar|startas|slås\s+på|sätts\s+på|går\s+igång|går\s+på", "off": r"släcks|stängs\s+av|slås\s+av|stannar|går\s+av"}
_VEM = r"(?P<vem>någon|nån|ingen|inte\s+någon|alla|vi|jag|\w[\w-]+)"
_REGN = {"rain": r"regna|regnar|regn|ösregna|ösregnar", "snow": r"snöa|snöar|snö", "wind": r"blåsa|blåser|blåsigt"}


def _tal(s: str) -> float:
    s = s.lower().strip()
    neg = s.startswith(("minus", "-"))
    s = re.sub(r"^(?:minus\s+|-)", "", s)
    if re.fullmatch(r"\d+(?:[.,]\d+)?", s):
        v = float(s.replace(",", "."))
    else:
        a = re.split(r"\s+(?:komma|och)\s+", s)
        v = tal(a[0]) + (tal(a[1]) / 10 if len(a) > 1 else 0)
    return -v if neg else float(v)


# maskinen: så den kallas, och så den kan heta i Home Assistant
MASKINER = {
    "tvättmaskin": (r"(?:den |min )?tvätt(?:en|maskin(?:en)?)", r"tvättmaskin|washer|washing.?machine|\btvätt(?:en)?\b|\bwäsche"),
    "diskmaskin": (r"disk(?:en|maskin(?:en)?)", r"diskmaskin|dish.?washer|\bdisk(?:en)?\b"),
    "torktumlare": (r"tork(?:en|tumlare?n?|ningen)|tumlaren", r"tumlare|\bdryer|\btumble|\btork(?:en)?\b"),
    "dammsugare": (r"(?:robot)?dammsugar(?:e|en)|dammsugningen|städroboten|roboten", r"dammsug|vacuum|robo|roomba|dreame"),
    "gräsklippare": (r"(?:robot)?(?:gräs)?klipparen?|gräsklippningen", r"klipp|mower|automower|worx|navimow"),
    "skrivare": (r"(?:3d-?\s?)?(?:skrivaren?|utskriften?|printern?|printen)", r"skrivare|printer|bambu|prusa|octoprint|klipper|\bender"),
}
_KLAR = re.compile(r"(?P<s>.+?) (?:(?:är|blir|har blivit|blivit) (?P<a>klara?|klart|färdiga?|färdigt|(?:ful|full|färdig)?laddad(?:e)?|(?:full|färdig)laddat)|har (?P<b>gått|kört|städat|dammsugit|klippt|laddat|tvättat|diskat|torkat|skrivit ut) (?:klart|färdigt)|(?:gått|kört|laddat) (?:klart|färdigt)|(?P<c>laddat|städat|dammsugit|tvättat|diskat|torkat) (?:klart|färdigt))", _FI)


def villkor(text: str) -> dict | None:
    """Villkoret efter "om" eller "när". edge = det är händelsen som räknas, inte läget."""
    t = re.sub(r"\s+", " ", text.strip(" ,.!?")).strip()
    if m := re.fullmatch(rf"(?P<c>.+?) (?:på|i|under) {_HUR}", t, _FI):            # "det inte har varit någon i hallen på tio minuter"
        nu = re.sub(r"\b(?P<n1>inte\s+)?(?:har\s+)?(?P<n2>inte\s+)?(?:varit|stått|legat)\b", lambda x: "är inte" if x["n1"] or x["n2"] else "är", m["c"], count=1, flags=_FI)
        if (c := villkor(nu)) and c["k"] in ("state", "num", "person") and not c.get("edge") and langd(m) >= 5:
            return {**c, "i": langd(m), "hand": True, "t": t}
        return None
    if m := _KLAR.fullmatch(t):
        sak = m["s"].lower()
        if re.search(r"\b(?:timern?|jag|vi|du|det|den|maten|filmen|han|hon)$", sak):
            return None
        ladd = bool(re.search(r"ladda", t[len(sak):], _FI))
        mask = next((k for k, (rx, _) in MASKINER.items() if re.fullmatch(rx, sak, _FI)), sak)
        return {"k": "done", "sak": m["s"], "mask": mask, "ladd": ladd, "edge": True, "t": t}
    t = re.sub(r"^(?:det är så att|att)\s+", "", t, flags=_FI)
    t = re.sub(r"^(.+?) (inte|inte längre) (är|blir|står|regnar|snöar|blåser)\b", r"\1 \3 inte", t, flags=_FI)          # bisatsens ordföljd: "om dörren inte är låst"
    for rx, k in _VARDE:
        if m := rx.fullmatch(t):
            g = m.groupdict()
            o = g["o"].lower().split()[0]
            op = {"minst": ">=", "högst": "<="}.get(o) or (">" if o in ("varmare", "hetare", "högre", "mer", "större", "dyrare", "över") else "<")
            p = (g.get("p") or g.get("p2") or "").strip()
            q = f"hur mycket batteri har {g['sak']}" if k == "batteri" else f"{_FRAGA[k]} {p}".strip()
            v = _tal(g["v"])
            return {"k": "num", "q": q, "op": op, "v": v / 100 if k == "elpris" and re.search(r"\böre$", t, _FI) else v, "ute": p.lower() in ("ute", "utomhus") and k == "temp", "edge": False, "hand": not re.match(r"är|ligger|$", g["b"].lower()), "t": t}
    if m := re.fullmatch(rf"{_VEM} (?P<v>är hemma|kommer hem|kommit hem|har kommit hem|är borta|är ute|är hemifrån|går hemifrån|åker hemifrån|går|åker|har gått|har åkt|gått|åkt|lämnar (?:hemmet|huset)|har lämnat (?:hemmet|huset)|är kvar(?: hemma)?|är inte hemma)", t, _FI):
        w, v = m["vem"].lower(), m["v"].lower()
        away = not re.search(r"är hemma|kom|kvar", v)
        who = {"nån": "någon", "inte någon": "ingen", "vi": "alla" if away else "någon"}.get(w, w)
        if w not in ("någon", "nån", "ingen", "inte någon", "alla", "vi") and re.fullmatch(r"det|den|dörren|solen|filmen|tvn|musiken|\w+(?:en|et|an)", w):
            return None
        if who == "ingen":
            who, away = "alla", not away                # ingen är hemma = alla är borta
        return {"k": "person", "who": {"någon": "any", "alla": "all"}.get(who, who), "want": "away" if away else "home", "edge": not re.search(r"^är\b", v), "varit": bool(re.search(r"^har\b|gått$|åkt$|kommit", v)), "t": t}
    if m := re.fullmatch(r"det (?:(?P<b>börjar|slutar) |(?P<h>har börjat|har slutat) )?(?P<w>\w+)(?P<n> inte)?(?: (?:ute|utomhus))?", t, _FI):
        for k, rx in _REGN.items():
            if re.fullmatch(rx, m["w"], _FI) and m["w"].lower() not in ("snö", "regn"):
                return {"hand": bool(m["b"]), "k": "weather", "what": k, "neg": bool(m["n"]) or (m["b"] or "").lower() == "slutar" or "slutat" in (m["h"] or "").lower(), "t": t}
    if m := re.fullmatch(r"det (?:är|blir) (?P<n>inte )?(?P<w>soligt|sol|molnigt|mulet|regn|snö|blåsigt)(?: (?:ute|utomhus))?", t, _FI):
        return {"k": "weather", "what": {"soligt": "sun", "sol": "sun", "molnigt": "cloud", "mulet": "cloud", "regn": "rain", "snö": "snow", "blåsigt": "wind"}[m["w"].lower()], "neg": bool(m["n"]), "t": t}
    if m := re.fullmatch(r"(?:det (?:är|blir|har blivit) (?P<n>inte )?(?P<w>mörkt|ljust)(?: (?:ute|utomhus))?|(?P<s>solen (?:har gått|är|går) (?P<r>ner|upp|nere|uppe)))", t, _FI):
        dark = m["w"].lower() == "mörkt" if m["w"] else m["r"].lower().startswith("ne")
        return {"k": "dark", "want": dark != bool(m["n"]), "hand": bool(re.search(r"\bblir\b|\bgår\b", t, _FI)), "t": t}
    if m := re.fullmatch(rf"(?:det (?P<n0>inte )?(?P<b>är|blir|upptäcks) (?P<n>inte |ingen )?(?:någon |nån )?(?:rörelse|någon|nån|folk) {_PLATS}|(?P<b2>någon|nån) (?:är|kommer in|går in|kommer|rör sig) {_PLATS.replace('?P<p>', '?P<p2>')}|det (?:är|blir) (?P<n2>ingen|tomt) {_PLATS.replace('?P<p>', '?P<p3>')}|ingen är (?P<p4>(?:i|på|vid) .+))", t, _FI):
        p = m["p"] or m["p2"] or m["p3"] or m["p4"]
        neg = bool(m["n0"] or m["n"] or m["n2"] or m["p4"])
        return {"k": "state", "q": f"är det rörelse {p}", "want": "off" if neg else "on", "all": neg, "edge": False, "motion": True, "t": t}
    if m := re.fullmatch(rf"det (?:är|blir) (?P<n>inte )?(?P<a>tänt|släckt) {_PLATS}", t, _FI):
        want = "on" if (m["a"].lower() == "tänt") != bool(m["n"]) else "off"
        return {"k": "state", "q": f"är det tänt {m['p']}", "want": want, "all": want == "off", "edge": False, "t": t}
    for want, rx in _LAGE.items():
        if m := re.fullmatch(rf"(?P<s>(?!det\b|den\b|du\b)\S+(?: \S+){{0,6}}?) (?P<b>är|blir|står|har blivit|blivit) (?P<n>inte )?(?P<a>{rx})", t, _FI):
            if m["n"]:
                want = {"open": "closed", "closed": "open", "locked": "unlocked", "unlocked": "locked", "on": "off", "off": "on"}[want]
            return {"k": "state", "q": f"är {m['s']} {m['a']}", "want": want, "all": want in ("closed", "locked", "off") and not re.match(r"någo[nt]|nån", m["s"], _FI), "edge": m["b"].lower() != "är" and m["b"].lower() != "står", "t": t}
    adj = {"open": "öppen", "closed": "stängd", "locked": "låst", "unlocked": "olåst", "on": "på", "off": "av"}
    for want in ("unlocked", "off", "open", "closed", "locked", "on"):
        rx = _HAND[want]
        if m := re.fullmatch(rf"(?P<s>(?!det\b|den\b|du\b|solen\b)\S+(?: \S+){{0,6}}?) (?:{rx})", t, _FI):
            return {"k": "state", "q": f"är {m['s']} {adj[want]}", "want": want, "all": False, "edge": True, "t": t}
    if m := re.fullmatch(r"(?:någon|nån) (?P<v>öppnar|stänger av|stänger|låser upp|låser|tänder|släcker|sätter på|slår på|startar) (?P<s>.+)", t, _FI):
        want = {"öppnar": "open", "stänger": "closed", "stänger av": "off", "låser upp": "unlocked", "låser": "locked", "tänder": "on", "släcker": "off", "sätter på": "on", "slår på": "on", "startar": "on"}[m["v"].lower()]
        return {"k": "state", "q": f"är {m['s']} {adj[want]}", "want": want, "all": False, "edge": True, "t": t}
    return None


def _tva(text: str) -> dict | None:
    """Ett villkor, eller två med "och" emellan: "någon kommer hem och det är mörkt"."""
    if x := villkor(text):
        return x
    for m in re.finditer(r"\s+(?:och|samtidigt\s+som|medan)\s+", text, _FI):
        a, b = villkor(text[:m.start()]), villkor(text[m.end():])
        if a and b:
            return _ihop(a, b)
    return None


def _ihop(a: dict, b: dict) -> dict:
    """Det som händer inväntas. Det andra ska stämma när det händer."""
    if b.get("edge") and not a.get("edge"):
        a, b = b, a
    return {**a, "och": b}


def _cond(text: str) -> tuple[str, dict, str] | None | bool:
    """(kommando, villkor, läge). False = det finns ett villkor, men det går inte att förstå."""
    seen = False
    if m := re.match(rf"\s*{_LEAD}\s+", text, _FI):                                   # "när det regnar fäller du in markisen"
        mode = next(k for k in ("each", "next", "now") if m[k])
        for v in _GOR.finditer(text, m.end()):
            seen = True
            c = re.sub(r"[\s,]*(?:\b(?:så|då|sen|sedan))?(?:\s*\b(?:vill|önskar|skulle)\s+jag(?:\s+vilja)?(?:\s+att)?)?[\s,]*$", "", text[m.end():v.start()], flags=_FI)
            if c and (x := _tva(c)):
                return text[v.start():], x, mode
        return False if seen else None
    for m in re.finditer(rf"(?:,\s*|\s+){_LEAD}\s+", text, _FI):
        fore = text[:m.start()].rstrip(" ,")
        if not fore.strip() or m["now"] and _KOLLA.search(fore) or re.search(r"\b(?:kolla|se\s+efter|kontrollera|undrar|vet|berätta|fråga)$", fore, _FI):
            continue
        mode = next(k for k in ("each", "next", "now") if m[k])
        rest = text[m.end():]
        if re.fullmatch(r"(?:du (?:vill|kan|hinner|är snäll|orkar|ändå .*|får tid)|det går|möjligt)[\s.!]*", rest, _FI) or re.match(rf"(?:{_N}|en|ett|några|hallen|en stund)\b\s*(?:minut|timm|sekund|kvart|halvtimm|stund)", rest, _FI):
            continue                                    # "om du kan", "om tio minuter"
        seen = True
        if x := _tva(rest):
            return text[:m.start()], x, mode
    return False if seen else None


# ------------------------------------------------------------------ kommandot
def _cmd(t: str) -> str:
    t = re.sub(r"\s+", " ", t).strip(" ,.!?")
    t = re.sub(r"^(?:och|så|då|sen|sedan)\s+", "", t, flags=_FI)
    t = re.sub(r"\s+(?:och|så|då|på|vid|från|med|,)$", "", t, flags=_FI) if not re.search(rf"\b(?:sätt|slå|vrid|skruva|sätta|slå)\s+på$", t, _FI) else t
    if m := re.match(rf"(?:({'|'.join(_IMP)})\s+du|(?:(?:jag\s+(?:vill|skulle\s+vilja|önskar)|(?:vill|önskar)\s+jag|skulle\s+jag\s+vilja)\s+(?:att\s+)?)?du\s+({'|'.join(_IMP)}))\b\s*(.*)", t, _FI):
        t = f"{_IMP[(m[1] or m[2]).lower()]} {m[3]}".strip()
    t = re.sub(r"^du\s+(?:kan|ska|får)\b", "kan du", t, flags=_FI)
    t = re.sub(r"^(?:kan\s+du\s+)?se\s+till\s+att\s+det\s+är\s+(släckt|tänt)\b", lambda m: "släck" if m[1].lower() == "släckt" else "tänd", t, flags=_FI)
    t = re.sub(r"^låt\s+(.+?)\s+(?:gå|köra|städa|dammsuga|klippa|börja)$", r"starta \1", t, flags=_FI)
    return re.sub(r"^(?:ska du|kan (?:vi|man))\b", "kan du", t, flags=_FI)


def _cut(text: str, m: re.Match) -> str:
    return (text[:m.start()] + " " + text[m.end():]).strip()


_WAKE = re.compile(rf"\bväck(?:a|er)?\s+(?:mig|oss|du mig)\b|\b(?:ställ|sätt|starta|lägg|ha|skapa)(?:a|er)?\s+(?:på\s+)?(?:in\s+)?(?:ett\s+|en\s+|mitt\s+|min\s+)?(?:alarm(?:et)?|larm(?:et)?|väckarklock(?:an|a)|väckning(?:en)?|klockan(?=\s+(?:på|till)\s))\b|\bväckning\b|\bring\s+mig\b|\bbli\s+väckta?\b", _FI)
_SAGTILL = re.compile(r"\b(?:säga?|hojta|ropa|skrika?|pipa?)\s+till(?:\s+(?:mig|oss))?(?=\s+(?:när|om|så\s+fort|så\s+snart|varje\s+gång|ifall)\b)|\b(?:meddela|larma|varna|pinga|notifiera|upplys)\s+(?:mig|oss)(?=\s+(?:när|om|så\s+fort|så\s+snart|varje\s+gång|ifall)\b)", _FI)
_REMIND = re.compile(r"\b(?:påminn(?:a|er)?|säg till|säga till)\s+(?:du\s+)?(?:mig|oss)\b|\b(?:sätt|skapa|lägg in|lägg)\s+(?:en\s+)?påminnelse\b", _FI)
_LANGD = re.compile(rf"\b(?:om|på|i)\s+(?:cirka\s+|ungefär\s+|typ\s+|bara\s+)?(?:{_N}|en|ett|några|halv)\b(?:\s+och\s+(?:en\s+)?(?:halv|kvart|{_N}))?\s*(?:halv\s*)?(?:min|tim|sek|kvart|halvtim|dygn|stund)", _FI)      # "om en halvtimme" är en timer
_KOLLA = re.compile(r"\b(?:kolla|se|kontrollera|undrar|vet|säga|säg|berätta|fråga|bra|snällt|okej|ok|kul|fint|spela|starta|börja|läs|lite|göra)$", _FI)      # "kolla om det är låst", "det vore bra om du släcker"
_TIMER = re.compile(r"\b(?:\w*timer|\w*timern|nedräkning|(?:ta|tar)\s+tid(?:en)?|räkna\s+ner)\b", _FI)


def _when(text: str, now: datetime, *, wake=False) -> tuple[str, Nar] | Nej | None:
    """Klipp ut tiden. None = ingen tid sades."""
    text = re.sub(rf"\b(?:från(?:\s+och\s+med)?|med\s+start)\s+(?={_KL})", "", text, count=1, flags=_FI) if not re.search(r"\btills?\b", text, _FI) else text          # "från klockan sju" utan slut är en start
    if _NEJ.search(text) and not (wake and re.search(r"\btill\b", text, _FI) and not re.search(r"\bmellan\b|\btills\b", text, _FI)):
        if not re.search(rf"{_OFF}", text, _FI) or re.search(rf"\b(?:före|innan|efter)\s+{_KL}", text, _FI):
            return Nej(SLUT if not re.search(r"\bnågon\s+gång\b", text, _FI) else TID)
    t, days, part, cl = text, None, None, None
    if m := varje(t):
        days, part = _days(m)
        t = _cut(t, m)
    if m := _SUN.search(t):
        g = m.groupdict()
        off = 0
        if g["on"]:
            o = g["on"].lower()
            off = 30 if "halvtimme" in o else 15 if "kvart" in o else (tal(o.split()[0]) or 0) * (60 if "timm" in o else 1)
            off *= -1 if g["od"].lower() in ("före", "innan") else 1
        t = _cut(t, m)
        ev = "sunset" if g["ned"] else "sunrise" if g["upp"] else "dusk" if g["dusk"] else "dawn"
        if (d := _DAY.search(t)):
            n, _ = _day(d, now)
            if n and n > 1 or n == 1 and ev in ("sunset", "dusk") and now.hour < 15:
                return Nej("Solen kan jag bara följa till nästa gång den går upp eller ner, eller varje dag")
            t = _cut(t, d)
        return t, Nar(sun=ev, offset=off, days=days)
    if m := _CLOCK.search(t) or _LOOSE.search(t):
        cl = _clock(m)
        if cl is None:
            return Nej("Det klockslaget förstod jag inte")
        t = _cut(t, m)
        t = re.sub(r"\s*(?:-|\b)tiden\b", " ", t)
    elif m := _VID.search(t):
        cl, t = _clock(m), _cut(t, m)
    elif m := _FAST.search(t):
        cl = (0, 0, True) if m["w"].lower() == "midnatt" else (12, 0, True)
        t = _cut(t, m)
    d = _DAY.search(t)
    if cl is None and wake:
        rest = _cut(t, d) if d else t
        if m := _BARE.search(rest):
            cl = _clock(m)
            t = _cut(t, _BARE.search(t)) if _BARE.search(t) else t
            d = _DAY.search(t)
    if d and not (cl is None and days is None and d["p4"]):
        if (x := dag_ur(t, now)) is None:
            return Nej("Säg en dag i taget")
        n, p, t2, vecka = x
        part = p or part
    else:
        t2, n, vecka = t, None, False
    if cl is None:
        return Nej(TID) if days is not None or d and (d["im"] or d["om"] or d["dag"] or d["p2"] or d["mn"] or d["hog"]) else None
    if days is not None:
        hs = _hour(cl[0], cl[2], part, wake)
        h = hs[0] if len(hs) == 1 else hs[1] if 1 <= cl[0] <= 4 else cl[0]
        return t2, Nar(time=f"{h:02d}:{cl[1]:02d}", days=days)
    at = _at(cl, n, part, now, wake and part is None and not _TIMER.search(text), vecka)
    return t2, Nar(at=at.isoformat(timespec="minutes"))


_HALL = re.compile(rf"\b(?:varit|stått|legat)\b.*\b(?:på|i|under)\s+{_HUR}", _FI)


def _nar_det(text: str) -> Del | Nej | None:
    """"Säg till när tvätten är klar", "påminn mig om soporna när jag kommer hem"."""
    # "påminn mig när Klas kommer hem om att ge honom paketet": meddelandet först, så att villkoret står sist
    if m := re.match(rf"(?P<a>.*?\b(?:mig|oss|till))(?P<l>\s+{_LEAD})\s+(?P<c>.+?)\s+(?P<m>(?:om\s+)?att\s+.+|om\s+(?!det\b|någon\b).+)$", text, _FI):
        if _tva(m["c"]):
            text = f"{m['a']} {m['m']}{m['l']} {m['c']}"
    c = _cond(text)
    if not c:
        return c is False and _SAGTILL.search(text) and Nej(VET_EJ) or None
    rest, cond, mode = c
    c2 = _cond(rest)
    if c2:
        return Nej("Säg ett villkor i taget när jag ska säga till")
    nar = Nar(cond=cond, mode="each" if mode == "each" or re.search(r"\balltid\b", rest, _FI) else "next")
    msg = re.sub(r"\s+", " ", _REMIND.sub("", _SAGTILL.sub("", f"{rest} när", count=1), count=1)).strip(" ,.!?")
    msg = re.sub(r"^(?:kan|skulle|vill)\s+du\b|\s*\bnär$|\balltid\b", "", msg, flags=_FI).strip()
    if re.fullmatch(r"(?:kunna|säga?\s+till|hojta|du|snälla|\s)*", msg, _FI):
        return Del("säg till", nar, "remind", cond["t"], sag=True)
    att = bool(re.match(r"(?:kunna\s+)?(?:om\s+)?att\b", msg, _FI))
    msg = re.sub(r"^(?:kunna\s+)?(?:om\s+att|om|att)\s+(?:jag\s+(?:ska|måste)\s+)?", "", msg, flags=_FI).strip(" ,.!?")
    return Del(f"påminn mig om {'att ' if att else ''}{msg}", nar, "remind", msg, att)


def _single(text: str, now: datetime) -> Del | Nej | None:
    text = re.sub(r"\b(?:när|då)\s+klockan\s+(?:är|blir|slår)\s+", "klockan ", text, flags=_FI)
    if (_SAGTILL.search(text) or _REMIND.search(text)) and (x := _nar_det(text)):
        return x
    if _LANGD.search(text) and not _har_tid(text) and not _HALL.search(text):
        return None
    if _TIMER.search(text) and not re.search(rf"\btill\s+{_KL}", text, _FI):
        return None
    kind = "wake" if _WAKE.search(text) or _TIMER.search(text) else "remind" if _REMIND.search(text) else "do"
    if kind != "do":
        # "påminn mig om att ringa klockan nio": om är inget villkor här
        w = _when(text, now, wake=kind == "wake")
        if w is None:
            return Nej(TID)
        if isinstance(w, Nej):
            return w
        rest, nar = w
        if kind == "wake":
            if re.search(r"\b(?:om|ifall|när|såvida|förutsatt)\b", rest, _FI):
                return Nej("Jag kan bara väcka på ett klockslag, inte på ett villkor")
            if re.search(r"\bmed\s+\w", rest, _FI):
                return Nej("Jag kan bara väcka med en vanlig signal. Säg till exempel: väck mig klockan sju")
            return Del("sätt en timer", nar, "wake", "timer") if _TIMER.search(text) else Del("väck mig", nar, "wake")
        msg = _REMIND.sub("", rest, count=1)
        msg = re.sub(r"^(?:kan|skulle|vill)\s+du\b", "", re.sub(r"\s+", " ", msg).strip(" ,.!?"), flags=_FI)
        att = bool(re.match(r"\s*(?:kunna\s+)?(?:om\s+)?att\b", msg, _FI))
        msg = re.sub(r"^\s*(?:kunna\s+)?(?:om\s+att|om|att)\s+(?:jag\s+(?:ska|måste)\s+)?", "", msg, flags=_FI).strip(" ,.!?")
        msg = re.sub(r"\s+(?:om|att)$", "", msg)
        return Del(f"påminn mig om {'att ' if att else ''}{msg}", nar, "remind", msg, att) if msg else Nej("Vad ska jag påminna om? Säg till exempel: påminn mig klockan tio om tvätten")
    if not _GOR.search(text) or _ANNAN.search(text):
        return None
    alltid = re.search(r"\balltid\b", text, _FI)
    w = _when(text, now)
    if isinstance(w, Nej):
        return w
    rest, nar = w or (text, None)
    c = _cond(rest)
    if c is False:
        return Nej(VET_EJ)
    if c:
        rest, cond, mode = c
        c2 = _cond(rest)                                # "tänd i hallen när någon kommer hem om det är mörkt"
        if c2 is False or c2 and (cond.get("och") or c2[1].get("och")):
            return Nej("Säg högst två villkor i taget" if c2 else VET_EJ)
        if c2:
            rest, cond2, mode2 = c2
            vantar = mode if mode != "now" else mode2
            cond = {**cond, "och": cond2} if mode != "now" or mode2 == "now" else {**cond2, "och": cond}
            mode = vantar
        if _ANNARS.search(rest):
            return Nej("Säg det i två steg, utan annars")
        if alltid and mode == "next":
            mode, rest = "each", re.sub(r"\s*\balltid\b", "", rest, count=1, flags=_FI)
        if _LANGD.search(_cmd(rest)):
            return Nej("Säg det i två steg, först när det ska börja och sedan när det ska sluta")
        if mode == "now" and (cond.get("hand") or cond.get("edge") and not cond.get("varit")) and nar is None:
            mode = "next"                               # "om det börjar regna": det har inte hänt än
        if cond["k"] == "dark" and mode != "now" and nar is None and not cond.get("och"):                          # mörkret går att räkna ut, det behöver inte bevakas
            sun = ("sunset" if cond["want"] else "sunrise") if cond["t"].startswith("solen") else ("dusk" if cond["want"] else "dawn")
            return Del(_cmd(rest), Nar(sun=sun, days=list(range(7)) if mode == "each" else None))
        nar = replace(nar, cond=cond, mode="now") if nar else Nar(cond=cond, mode=mode)
    if nar is None:
        return None
    cmd = _cmd(rest)
    if _har_tid(cmd) or re.search(rf"\beller\s+(?:halv\s+)?{_N}$", cmd, _FI):
        return Nej("Säg en tid i taget")
    if cmd and not _GOR.match(cmd) or c and cmd.lower() == "spela":           # "spela när det regnar" är nog en låt
        return None                                     # "det var bra att du släckte klockan tio"
    return Del(cmd, nar) if cmd else Nej("Vad ska jag göra då?")


def _har_tid(t: str) -> bool:
    return bool(_CLOCK.search(t) or _VID.search(t) or _SUN.search(t) or _FAST.search(t))


# ------------------------------------------------------------------ start och slut
_NAGON = rf"(?:(?:klockan|kl\.?)\s+)?(?:halv\s+{_N}|(?:kvart|{_N})(?:\s+minuter)?\s+(?:i|över)\s+(?:halv\s+)?{_N}|\d{{1,2}}[:.]\d{{2}}|{_N}(?:\s+(?:noll(?:\s+noll)?|\d{{2}}|femton|trettio|fyrtiofem)(?!\w))?)"
_SOLEN = r"(?:(?:solned|solupp)gång(?:en)?|skymning(?:en)?|gryning(?:en)?|solen\s+går\s+(?:upp|ner)|det\s+(?:blir\s+(?:mörkt|ljust)|mörknar|ljusnar))"
_EN = rf"(?:{_NAGON}|midnatt|{_SOLEN})(?!\w)(?!\s*(?:grad|procent|kron|%|°))"
_MELLAN = re.compile(rf"\b(?:mellan\s+(?P<a>{_EN})\s+och\s+(?P<b>{_EN})|från\s+(?P<c>{_EN})\s+(?:och\s+)?(?:fram\s+)?till?s?\s+(?P<d>{_EN})|(?:\b(?:klockan|kl\.?)\s+)?(?P<e>\d{{1,2}}(?:[:.]\d{{2}})?)\s?[-–]\s?(?P<f>\d{{1,2}}(?:[:.]\d{{2}})?)(?![\d-])(?!\s*(?:grad|procent|%|°)))", _FI)
_TILL = re.compile(rf"\b(?:fram\s+)?till?s?\s+(?P<b>(?:(?:klockan|kl\.?)\s+){_EN}|(?:halv|kvart|\d{{1,2}}[:.]\d{{2}}){_EN[:0]}(?:\s+(?:i|över)\s+(?:halv\s+)?{_N}|\s+{_N}|)(?!\w)|(?:{_N})\s+(?:minuter\s+)?(?:i|över)\s+(?:halv\s+)?{_N}(?!\w)|midnatt|{_SOLEN})(?!\w)", _FI)
_UNDER = re.compile(rf"\b(?:i|under)\s+{_HUR}(?!\w)(?!\s+(?:till|sedan|sen))", _FI)
_BARA = re.compile(rf"(?<!\bom)(?<!\bpå)(?<!\bi)(?<!\befter)(?<!\bföre)(?<!\binnan)(?<!\btill)(?<!\bvar)(?<!\bmed)\s+{_HUR}$", _FI)                    # "sätt på pumpen en halvtimme"
_SENDAN = re.compile(rf"\s*(?:,\s*)?\b(?:och|sen|sedan)\s+(?:sen\s+|sedan\s+)?(?:(?:släck|stäng(?:\s+av)?|slå\s+av|sluta|stoppa|tänd|öppna|sätt\s+på)(?:\s+(?:den|det|dem|dom))?(?:\s+igen)?)\s+efter\s+{_HUR}$", _FI)                    # "… och stäng av den efter en timme"
_EJVAND = re.compile(r"\b(?:höj|höja|höjer|sänk|sänka|sänker|lås|låsa|låser|dimra|byt|skruva|vrid|ropa|ropar|säg)\b|\bsläck\w*\b.*\b(?:allt|alla|överallt|hela)\b", _FI)


def langd_utan_om(text: str) -> bool:
    """"Musik i köket i en halvtimme": hur länge, inte om hur länge."""
    return bool(_UNDER.search(text)) and not re.search(rf"\bom\s+{_HUR}", text, _FI) and not _TIMER.search(text)


def _ha(t: str) -> str:
    """"Ha tänt i hallen", "låt julgranen vara tänd": samma sak som tänd."""
    v = {"tänt": "tänd", "tänd": "tänd", "tända": "tänd", "släckt": "släck", "släckta": "släck", "på": "sätt på", "igång": "sätt på", "av": "stäng av", "öppen": "öppna", "öppet": "öppna", "stängd": "stäng", "stängt": "stäng"}
    a = "|".join(sorted(v, key=len, reverse=True))
    t = re.sub(r"\s+", " ", t).strip(" ,.!?")
    t = re.sub(r"^(?:kan|skulle)\s+du\s+(?:kunna\s+)?(?=(?:ha|låta?|hålla?)\b)", "", t, flags=_FI)
    t = re.sub(r"^jag\s+(?:vill|skulle\s+vilja)\s+(?=ha\b)", "", t, flags=_FI)
    if m := re.match(rf"jag\s+(?:vill|skulle\s+vilja)\s+att\s+(?:det\s+är\s+(tänt|släckt)\s+(.+)|(.+?)\s+(?:är|ska\s+vara)\s+({a})(?!\w)(.*))$", t, _FI):
        return f"{v[m[1].lower()]} {m[2]}" if m[1] else f"{v[m[4].lower()]} {m[3]}{m[5]}"
    t = re.sub(r"^låta?\s+(.+?)\s+(?:lysa|vara\s+tänd|stå\s+på)(?!\w)", r"tänd \1", t, flags=_FI)
    if m := re.match(rf"(?:ha|låta?(?:\s+det)?(?:\s+vara)?|hålla?)\s+(?:det\s+)?(tänt|släckt|på|igång)\s+(.+)", t, _FI):
        return f"{v[m[1].lower()]} {m[2]}"
    if m := re.match(rf"(?:ha|låta?|hålla?)\s+(.+?)\s+(?:vara\s+)?({a})(?!\w)(.*)$", t, _FI):
        return f"{v[m[2].lower()]} {m[1]}{m[3]}"
    return t


def _sagt(s: str) -> str:
    """Tiden så som resten av reglerna läser den."""
    if re.fullmatch(r"midnatt", s, _FI):
        return "vid midnatt"
    if re.fullmatch(_SOLEN, s, _FI):
        return ("när " if re.match(r"solen|det", s, _FI) else "vid ") + s
    return s if re.match(r"kl", s, _FI) else f"klockan {s}"


def slut(start: datetime, s: str) -> datetime | None:
    """Första gången efter start som klockan är så mycket."""
    if re.fullmatch(r"midnatt", s, _FI):
        c = (0, 0, True)
    else:
        m = _CLOCK.search(_sagt(s))
        c = _clock(m) if m else None
    if c is None:
        return None
    dag0 = start.replace(hour=0, minute=0, second=0, microsecond=0)
    return min(t for d in (0, 1, 2) for h in ([c[0]] if c[2] else [c[0], (c[0] + 12) % 24]) if (t := dag0 + timedelta(days=d, hours=h, minutes=c[1])) > start)


def _efter(n: Nar, now: datetime, s: str = "", sek: int = 0) -> Nar | Nej | None:
    """När det ska sluta: ett klockslag, solen eller en tid efter starten. None = starten följer solen och måste räknas ut först."""
    if s and re.fullmatch(_SOLEN, s, _FI):
        w = _when(_sagt(s), now)
        if not isinstance(w, tuple):
            return Nej(SLUT)
        d = n.days
        if d is not None and w[1].sun in ("sunrise", "dawn") and not (n.sun in ("sunrise", "dawn") or n.time and n.time < "05"):
            d = sorted((x + 1) % 7 for x in d)
        return Nar(sun=w[1].sun, days=d)
    if n.sun:
        if n.days is None:
            return None
        if sek:
            return replace(n, offset=n.offset + sek // 60) if sek >= 60 else Nej(SLUT)
        bas = now.replace(hour=15 if n.sun in ("sunset", "dusk") else 4, minute=0, second=0, microsecond=0)
    else:
        bas = datetime.fromisoformat(n.at) if n.at else now.replace(hour=int(n.time[:2]), minute=int(n.time[3:]), second=0, microsecond=0)
    t = bas + timedelta(seconds=sek) if sek else slut(bas, s)
    if t is None:
        return Nej("Det klockslaget förstod jag inte")
    if n.days is None:
        return Nar(at=t.isoformat(timespec="seconds" if t.second else "minutes"))
    return Nar(time=f"{t:%H:%M}", days=sorted((x + (t.date() - bas.date()).days) % 7 for x in n.days))


def _omrade(text: str, now: datetime) -> list[Del] | Nej | None:
    """"Tänd i hallen mellan sju och nio", "tänd till klockan elva", "sätt på fläkten i tio minuter"."""
    if _HALL.search(text) or _WAKE.search(text) or _REMIND.search(text) or _SAGTILL.search(text) or _TIMER.search(text):
        return None
    a = b = None
    sek = 0
    if m := _SENDAN.search(text):
        sek = langd(m)
    elif m := _MELLAN.search(text):
        a, b = m["a"] or m["c"] or m["e"], m["b"] or m["d"] or m["f"]
    elif m := _TILL.search(text):
        b = m["b"]
    elif m := _UNDER.search(text) or not re.search(rf"\b(?:om|på|efter|med|och|minska|öka|förläng|korta)\s+(?:{_N}|en|ehm?|öh)\b", text, _FI) and _BARA.search(text):
        sek = langd(m)
    else:
        return None
    rest = _ha(_cut(text, m))
    if not _GOR.match(rest) and not re.match(rf"(?:varje|alla|på|i\s?morgon|i\s?kväll|från|klockan|kl|när|om)\b", rest, _FI) or _ANNAN.search(rest):
        return None
    if re.search(rf"\b{_LEAD}\s", re.sub(r"\bom\s+du\s+(?:kan|vill)\b", "", rest), _FI) and (c := _cond(rest)) is not None:
        if not sek or not c or _har_tid(rest):
            return Nej("Säg det i två steg, först när det ska börja och sedan när det ska sluta")
        if _EJVAND.search(rest):
            return Nej(VAND)
        x = _single(rest, now)                          # "tänd i hallen i fem minuter när det blir rörelse"
        return [x, Del(x.cmd, Nar(), vand=True, slut=f"+{sek}")] if isinstance(x, Del) and x.kind == "do" else x or Nej(VET_EJ)
    if _EJVAND.search(rest):
        return Nej(VAND)
    if a or _har_tid(rest):
        x = _single(f"{rest} {_sagt(a)}" if a else rest, now)
        if not isinstance(x, Del):
            return x or Nej(SLUT)
        if x.kind != "do" or x.nar.cond:
            return Nej(SLUT)
        if b and re.match(r"solupp|gryn|det\s+(?:blir\s+ljust|ljusnar)|solen\s+går\s+upp", b, _FI) and x.nar.time and "05" < x.nar.time < "12" and not re.search(r"\b(?:morgon|förmiddag)", rest, _FI):
            x.nar.time = f"{int(x.nar.time[:2]) + 12}{x.nar.time[2:]}"                     # "från elva till soluppgången" är över natten
        d = _DAY.search(rest)
        if a and x.nar.at and not (d and (d["om"] or d["im"] or d["dag"] or d["mn"] or d["hog"])):               # mitt i tiden: börja nu
            at = datetime.fromisoformat(x.nar.at)
            for h in (12, 24):
                if (s := at - timedelta(hours=h)) <= now < (e := slut(s, b) or s) and (h == 24 or _clock(_CLOCK.search(_sagt(a)) or _CLOCK.search("klockan 13"))[2] is False):
                    return [Del(x.cmd, Nar(), nu=True), Del(x.cmd, Nar(at=e.isoformat(timespec="minutes")), vand=True)]
        n = _efter(x.nar, now, b or "", sek)
        if isinstance(n, Nej):
            return n
        return [x, Del(x.cmd, n or Nar(), vand=True, slut="" if n else b or f"+{sek}")]
    if sek:
        if varje(rest) or (d := _DAY.search(rest)) and not d["idag"]:
            return Nej(TID)
        t = now + timedelta(seconds=sek)
        n = Nar(at=t.isoformat(timespec="seconds" if t.second else "minutes"))
    else:
        w = _when(f"{rest} {_sagt(b)}", now)
        if not isinstance(w, tuple):
            return w or Nej(SLUT)
        rest, n = w
        if n.days is not None:
            return Nej("När ska det börja? Säg till exempel: tänd i hallen från klockan sju till klockan nio varje dag")
    cmd = _cmd(rest)
    if not _GOR.match(cmd) or _har_tid(cmd):
        return None
    return [Del(cmd, Nar(), nu=True), Del(cmd, n, vand=True)]


_KVAR = re.compile(rf"\b(?:tills|innan|så\s+länge|så\s+fort|så\s+snart|efter\s+att|varje\s+gång|när|ifall|såvida|förutsatt)\b|(?<!spela\s)(?<!spelar\s)\bom\b(?!\s+(?:{_N}|en|ett|några|cirka|ungefär|typ|halv|du|det\s+går|möjligt|att)\b)", _FI)


def nagot(text: str) -> bool:
    """Något om tid eller villkor som inte gick att reda ut. Då är det bättre att inte göra något alls."""
    text = re.sub(r"\b(?:eh|öh|ehm|äh|typ|liksom|alltså)\b\s*", "", text, flags=_FI)
    text = re.sub(r"\b(?:när\s+du\s+(?:ändå|har\s+tid|kan|hinner)|(?:när|medan)\s+(?:vi|jag)\s+(?:sover|är\s+borta)|innan\s+(?:vi|jag)\s+(?:går|sover|åker|sticker|lägger))\b", "", text, flags=_FI)          # "släck allt innan vi går" är nu
    return bool(_har_tid(text) or varje(text) or _NEJ.search(text) or _KVAR.search(text) or (d := _DAY.search(text)) and (d["im"] or d["om"] or d["dag"] or d["mn"] or d["hog"]))


def split(text: str, now: datetime) -> list[Del] | Nej | None:
    """Kommandon med tid eller villkor. None = en vanlig mening."""
    text = re.sub(r"\b(?:eh|öh|ehm|äh|typ|liksom|alltså)\b\s*", "", text.strip(), flags=_FI)
    text = re.sub(r"[\s,]+(?:tack|är du snäll|snälla)[\s.!?]*$", "", text, flags=_FI)
    text = re.sub(r"^(?:hej|okej|ok|du(?!\s+(?:kan|ska|får)\b)|snälla)[\s,]+", "", text, flags=_FI)
    text = re.sub(r"\bkan\s+(?:vi|man)\b", "kan du", text, count=1, flags=_FI)
    if (x := _omrade(text, now)) is not None:
        return x
    for m in re.finditer(r"\s*(?:,\s*)?\b(?:och|sen|sedan)\s+(?:sen\s+|sedan\s+)?", text, _FI):              # två tider: två kommandon
        a, b = text[:m.start()], text[m.end():]
        if _har_tid(a) and _har_tid(b) and _GOR.match(b):
            x, y = _single(a, now), _single(b, now)
            if isinstance(x, Del) and isinstance(y, Del) and x.kind == y.kind == "do":
                obj = re.sub(rf"^(?:kan du\s+\w+|{_VERB})(?:\s+(?:på|av|upp|ner|ned|igång|in|ut))?\s*", "", x.cmd, flags=_FI)
                y.cmd = re.sub(r"\b(?:den|det|dem|dom)\b(?!\s+\w+[ae]\b)", obj, y.cmd, count=1) if re.search(r"\b(?:den|det|dem|dom)\b", y.cmd, _FI) else y.cmd
                if re.fullmatch(rf"{_VERB}(?:\s+(?:på|av|upp|ner|ned))?", y.cmd, _FI):
                    y.cmd = f"{y.cmd} {obj}"
                if y.nar.at and x.nar.at and y.nar.at < x.nar.at and not _DAY.search(b):       # "tänd klockan sju och släck klockan sex": släcks efteråt
                    t = datetime.fromisoformat(y.nar.at)
                    while t.isoformat(timespec="minutes") < x.nar.at:
                        t += timedelta(hours=12 if t.hour < 12 else 24)
                    y.nar.at = t.isoformat(timespec="minutes")
                if y.nar.days is not None and x.nar.days is None and (x.nar.sun or x.nar.at) and not _DAY.search(a):       # "tänd vid solnedgången och släck klockan elva varje dag"
                    x = _single(f"{a} varje dag", now) if len(y.nar.days) == 7 else x
                    if not isinstance(x, Del):
                        return Nej(SLUT)
                if x.nar.sun in ("sunset", "dusk") and y.nar.time and "05" < y.nar.time < "12" and not re.search(r"\b(?:morgon|bitti|förmiddag)", b, _FI):       # efter solnedgången är elva på kvällen
                    y.nar.time = f"{int(y.nar.time[:2]) + 12}{y.nar.time[2:]}"
                return [x, y]
            return x if isinstance(x, Nej) else y if isinstance(y, Nej) else Nej(VET_EJ)
    d = _single(text, now)
    return [d] if isinstance(d, Del) else d


def bara_tid(text: str, now: datetime, dag=False) -> bool:
    """Svaret på "Vilken tid?": "klockan sju", "halv åtta imorgon", "sju". Med dag räcker "på fredag"."""
    if dag and (d := _DAY.search(text)) and not re.sub(r"\b(?:så|då|på|tack|kanske)\b|[\s,.!?]", "", _cut(text, d), flags=_FI):
        return True
    w = _when(text.strip(" .!?"), now, wake=True)
    return isinstance(w, tuple) and not re.sub(r"\b(?:så|då|på|vid|till|tack|säg|ta|i|kanske)\b|[\s,.!?]", "", w[0], flags=_FI)


def kommando(text: str) -> bool:
    """Börjar meningen med något som ska göras?"""
    return bool(_GOR.match(text.strip()))


# ------------------------------------------------------------------ fråga om och ta bort planer
_ALARM = r"(?:alarm\w*|väckarklock\w*|väckning\w*)"
_VILKA = [
    ("wake", re.compile(rf"^(?:vad|vilka|vilken|vilket|när|hur|har|är|finns|ringer)\b.*\b{_ALARM}\b|\b(?:när|vilken\s+tid|hur\s+dags|ska|kommer)\b.*\b(?:du\s+(?:att\s+)?väck(?:a|er)?|väcker\s+du)\s+(?:mig|oss)\b|\bblir\s+(?:jag|vi)\s+väckta?\b", _FI)),
    ("remind", re.compile(r"^(?:vad|vilka|när|har|finns)\b.*\bpåminnelse\w*|\b(?:vad|när)\b.*\bdu\s+(?:att\s+)?påminna\s+(?:mig|oss)\b", _FI)),
    (None, re.compile(r"\bhar\s+du\s+(?:\w+\s+)?(?:planer\b|planerat|schemalagt|på\s+gång)|\bvad\b.*\b(?:är|finns)\s+(?:\w+\s+)?(?:planerat|schemalagt)\b|\b(?:vad|vilka)\b.*\bplaner(?:na)?\s+(?:har\s+du|finns)|^(?:läs(?:\s+upp)?|visa)\s+(?:mig\s+)?(?:alla\s+)?(?:dina\s+)?planer(?:na)?\b|^vad\s+(?:ska|kommer)\s+du\s+(?:att\s+)?göra\b|\b(?:jag|vi)\s+bett\s+dig\b", _FI)),
]
_BORT = re.compile(rf"^(?:(?:kan|skulle)\s+du\s+(?:kunna\s+)?)?(?:ta\s+bort|avbryt|avboka|avbeställ|stryk|radera|glöm|strunta\s+i|ställ\s+in|stäng\s+av|slå\s+av|sluta|stoppa|skippa|hoppa\s+över|ångra|(?:ta|plocka)\s+(?=.*\bbort\b))\s*(?P<r>.*)$|^(?:du\s+)?(?:behöver\s+(?:du\s+)?inte|ska\s+(?:du\s+)?inte|slipper)\s+(?P<r2>.+)$|^(?P<r3>väck\s+(?:mig|oss)\s+inte.*|påminn\s+(?:mig|oss)\s+inte.*|{_VERB}\s+inte\s+.+)$", _FI)
_PLANORD = re.compile(rf"\b(?:{_ALARM}|påminnelse\w*|planer(?:na)?|planen|planerat|schemalagt|väck(?:a|er)?\s+(?:mig|oss)|påminna?\s+(?:mig|oss))\b", _FI)


@dataclass
class Styr:
    """Fråga om eller ta bort det som är planerat."""

    what: str                                   # list, cancel
    kind: str | None                            # wake, remind eller None för allt
    rest: str = ""
    alla: bool = False
    saker: bool = False                         # planer eller alarm nämns, så det kan inte gälla något annat


def styr(text: str) -> Styr | None:
    t = text.strip(" .,!?")
    if m := _BORT.match(t):
        r = m["r"] or m["r2"] or m["r3"] or ""
        k = "wake" if re.search(rf"\b{_ALARM}\b|\bväck(?:a|er)?\s+(?:mig|oss)\b", r, _FI) else "remind" if re.search(r"\bpåminn", r, _FI) else None
        saker = bool(_PLANORD.search(r))
        if not saker and re.match(r"(?:(?:kan|skulle)\s+du\s+(?:kunna\s+)?)?(?:stäng|slå|stoppa|ta|plocka|ställ|stryk|radera|ångra)\b", t, _FI):
            return None                                                    # "stäng av tvn klockan tio" är ett kommando, inte en ångrad plan
        return Styr("cancel", k, r, bool(re.search(rf"\b(?:alla|allt|samtliga)\b(?!\s+(?:i\b|på\b|lampor|ljus))|\b(?:planerna|alarmen|påminnelserna|väckningarna)\b", r, _FI)), saker)
    for k, rx in _VILKA:
        if rx.search(t):
            return Styr("list", k)
    return None


def stam(w: str) -> str:
    return re.sub(r"(?:erna|arna|orna|ens|ets|en|et|er|ar|or|na|n|t|s|a)$", "", w) if len(w) > 4 else w


def samma(a: str, b: str) -> bool:
    """Samma ord i olika form: "festen" och "nyårsfest", "familje" och "familjen"."""
    a, b = a.lower(), b.lower()
    return any(x == y or min(len(x), len(y)) > 3 and (x.startswith(y) or y.startswith(x) or y.endswith(x)) for x in {a, stam(a)} for y in {b, stam(b)})


_TOMT = set("att och eller den det de dem du dig jag mig vi oss inte ska behöver slipper kan vill i på av om till för med vid som en ett här längre sluta klockan kl dag dagen kväll kvällen morgon imorgon ikväll idag varje alla allt planen planerna planer planerat schemalagt igen tack sak saken alarm alarmet larmet väckning väckningen väckarklocka väckarklockan påminnelse påminnelsen påminnelser påminna påminn väcka väck när bort nu där".split())


def liknar(rest: str, vad: str, nar: Nar, now: datetime) -> int | None:
    """Hur väl en plan stämmer med det som sades. None = det är inte den."""
    n = 0
    if c := (_CLOCK.search(rest) or _LOOSE.search(rest) or _VID.search(rest)):
        k, t = _clock(c), nar.at[11:16] if nar.at else nar.time
        if not k or not t or int(t[3:]) != k[1] or (int(t[:2]) - k[0]) % (24 if k[2] else 12):
            return None
        n, rest = n + 2, _cut(rest, c)
    if m := varje(rest):
        if nar.days is None:
            return None
        rest = _cut(rest, m)
    elif m := _DAY.search(rest):
        d, _ = _day(m, now)
        if d is not None:
            dag_ = now.date() + timedelta(days=d)
            if nar.at and datetime.fromisoformat(nar.at).date() != dag_ or nar.days is not None and dag_.weekday() not in nar.days:
                return None
        n, rest = n + 1, _cut(rest, m)
    ord_ = [w for w in re.findall(r"[\wåäöéü]+", rest.lower()) if w not in _TOMT and len(w) > 1]
    har = re.findall(r"[\wåäöéü]+", vad.lower())
    hit = [w for w in ord_ if any(samma(w, h) for h in har)]
    return None if ord_ and len(hit) * 2 < len(ord_) else n + 2 * len(hit)


def en_dag(rest: str, now: datetime) -> str | None:
    """"väck mig inte imorgon": datumet, om bara en dag menas."""
    if varje(rest) or not (m := _DAY.search(rest)):
        return None
    d, _ = _day(m, now)
    return None if d is None else (now.date() + timedelta(days=d)).isoformat()


# ------------------------------------------------------------------ i ord
def dag(d: datetime, now: datetime, natt=False) -> str:
    n = (d.date() - now.date()).days
    if natt and n == 1 and d.hour < 5 and d - now < timedelta(hours=12):
        return "i natt"
    return "" if n == 0 else "imorgon" if n == 1 else f"på {DAGAR[d.weekday()]}" if 1 < n < 7 else f"den {d.day} {_MAN[d.month - 1]}"


def kl(t: datetime | str) -> str:
    h, m = (t.hour, t.minute) if isinstance(t, datetime) else map(int, t.split(":"))
    return f"klockan {h}.{m:02d}"


def dagar(ds: list[int]) -> str:
    if len(ds) == 7:
        return "varje dag"
    if ds == [0, 1, 2, 3, 4]:
        return "varje vardag"
    n = [DAGAR[d] for d in ds]
    return "varje " + (" och ".join([", ".join(n[:-1]), n[-1]]) if len(n) > 1 else n[0])


def villkoret(c: dict) -> str:
    return c["t"] + (f" och {c['och']['t']}" if c.get("och") else "")


_SOL = {"sunset": "solnedgången", "sunrise": "soluppgången"}


def beskriv(n: Nar, now: datetime, sol: datetime | None = None) -> str:
    """'imorgon klockan 7.00', 'varje dag vid solnedgången', 'nästa gång någon kommer hem'."""
    if n.at:
        t = datetime.fromisoformat(n.at)
        s = f"{dag(t, now, natt=True)} {kl(t)}".strip()
    elif n.time:
        s = f"{dagar(n.days or [])} {kl(n.time)}"
    elif n.sun:
        o = abs(n.offset)
        s = f"{o // 60 if o % 60 == 0 and o else o} {('timme' if o == 60 else 'timmar') if o and o % 60 == 0 else 'minuter'} {'före' if n.offset < 0 else 'efter'} " if o else ""
        s += _SOL.get(n.sun, "") or {"dusk": "när det blir mörkt", "dawn": "när det blir ljust"}[n.sun]
        s = s if o or n.sun in ("dusk", "dawn") else f"vid {s}"
        if n.days is not None:
            s = f"{dagar(n.days)} {s}"
        elif sol:
            s += f", {f'{dag(sol, now)} '.lstrip()}omkring {kl(sol)[8:]}"
    else:
        return f"{'varje gång' if n.mode == 'each' else 'nästa gång' if n.cond.get('edge') and n.cond['k'] != 'done' else 'när'} {villkoret(n.cond)}"
    return s + (f", om {villkoret(n.cond)}" if n.cond else "")
