"""Svensk böjning för tal och svar: 'sovrum' -> 'sovrummet', 'kontor' -> 'på kontoret'."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_RULES = json.loads((Path(__file__).parent / "morph_rules.json").read_text(encoding="utf-8"))
_DEF = {"groventré": "groventrén", "groventre": "groventrén", "entré": "entrén", "entre": "entrén", "tv": "tvn", "wc": "wc",
        "teknik": "tekniken", "list": "listen", "ledlist": "ledlisten", "spa": "spat", "spotlight": "spotlighten",
        "spot": "spoten", "hall": "hallen", "garage": "garaget", "pool": "poolen", "sovrum": "sovrummet", "kontor": "kontoret",
        "fönster": "fönstret", "element": "elementet", "jacuzzi": "jacuzzin", "carport": "carporten", "uttag": "uttaget",
        "plafond": "plafonden", "pendel": "pendeln", "stereo": "stereon", "projektor": "projektorn", "router": "routern",
        "server": "servern", "nas": "nasen", "bilar": "bilarna", "element": "elementet", "frys": "frysen", "kyl": "kylen", "ugn": "ugnen", "lås": "låset", "timer": "timern"}
_PA = {"kontor", "altan", "balkong", "vind", "toalett", "terrass", "loft", "uteplats", "gård", "innergård", "övervåning",
       "undervåning", "bottenvåning", "nedervåning", "mellanvåning", "plan", "baksida", "framsida", "veranda", "vindsvåning",
       "wc", "toa", "muggen", "gästtoalett", "parkering", "uppfart", "tomt", "entréplan", "källarplan", "hemmakontor", "tak"}
_ADJ = {"stora", "lilla", "övre", "nedre", "gamla", "nya", "vita", "blå", "röda", "gula", "gröna", "inre", "yttre", "första", "andra", "tredje",
        "barnens", "främre", "bakre", "mellersta", "norra", "södra", "östra", "västra"}
_BARE = {"utomhus", "ute", "inomhus", "inne", "överallt", "hemma", "uppe", "nere"}


def _apply(w: str, table: dict) -> str:
    for n in range(len(w), -1, -1):
        r = (table.get("^" + w) if n == len(w) else None) or table.get(w[len(w) - n:] if n else "")
        if r:
            return w[:len(w) - r[0]] + r[1]
    return w


@lru_cache(maxsize=4096)
def definite(w: str) -> str:
    w = w.lower()
    if w in _DEF:
        return _DEF[w]
    if w.endswith(("rummet", "köket", "våningen", "huset", "sidan", "hallen")) or (len(w) > 4 and w.endswith(("orna", "arna", "erna"))):
        return w
    for k, v in _DEF.items():                       # sammansättningar ärver sista ledet: badrumsfönster
        if len(k) > 3 and w.endswith(k):
            return w[:-len(k)] + v
    if w.endswith("rum"):
        return w + "met"
    return _apply(w, _RULES["sd"])


def plural(w: str) -> str:
    return _apply(w.lower(), _RULES["pi"])


def definite_plural(w: str) -> str:
    return _apply(w.lower(), _RULES["pd"])


def _head(name: str) -> tuple[str, str]:
    p = name.strip().split()
    return " ".join(p[:-1]), p[-1] if p else ""


@lru_cache(maxsize=4096)
def area_definite(name: str) -> str:
    """'Sovrum' -> 'sovrummet', 'Stora sovrummet' -> 'stora sovrummet', 'Elsas rum' -> 'Elsas rum'."""
    pre, last = _head(name)
    if last.lower() in _BARE:
        return last.lower()
    if pre.lower().endswith("s") and last.islower() and not pre.lower().endswith(("våningens",)):
        return name                                  # genitiv: Elsas rum
    if last[-1:].isdigit() or (pre.lower() in _ADJ and last.lower().endswith(("en", "et", "an", "on", "rna"))):
        return name.lower()
    d = definite(last)
    return f"{pre.lower()} {d}" if pre else d


@lru_cache(maxsize=4096)
def in_area(name: str) -> str:
    """Rätt preposition: 'i köket', 'på kontoret', 'utomhus'."""
    d = area_definite(name)
    last = name.lower().split()[-1] if name.split() else ""
    if d in _BARE:
        return d
    base = last
    pa = base in _PA or any(base.startswith(p) and len(p) > 3 for p in _PA) or any(base.endswith(p) for p in
         ("kontor", "altan", "balkong", "våning", "våningen", "sidan", "sida", "toalett", "terrass", "vind", "loft", "uteplats"))
    return f"{'på' if pa else 'i'} {d}"


_FOGE = {"kök": "köks", "hall": "hall", "källare": "källar", "garage": "garage", "tvättstuga": "tvättstuge", "altan": "altan",
         "balkong": "balkong", "entré": "entré", "entre": "entre", "trädgård": "trädgårds", "vind": "vinds", "toalett": "toalett",
         "bastu": "bastu", "terrass": "terrass", "carport": "carport", "pool": "pool", "loft": "lofts", "soffa": "soff",
         "matsal": "matsals", "säng": "säng", "bord": "bords", "skrivbord": "skrivbords", "fönster": "fönster", "gata": "gatu", "bänk": "bänk"}


def compound(w: str) -> str:
    """Förled med fogemorfem: 'sovrum' -> 'sovrums', 'källare' -> 'källar'."""
    w = w.lower()
    if w in _FOGE:
        return _FOGE[w]
    if w.endswith(("rum", "kontor", "ing", "het", "tion", "tet", "skap", "förråd", "bibliotek", "stall", "gård")):
        return w + "s"
    if w.endswith("are"):
        return w[:-1]
    if w.endswith("stuga"):
        return w[:-1] + "e"
    if w.endswith("a") and len(w) > 3:
        return w[:-1]
    return w


def genitive(w: str) -> str:
    return w if w.endswith(("s", "x", "z")) else w + "s"


def join(prefix: str, head: str) -> str:
    """hall + lampa -> hallampa (aldrig tre likadana konsonanter)."""
    if len(prefix) > 1 and head and prefix[-1] == prefix[-2] == head[0]:
        return prefix + head[1:]
    return prefix + head
