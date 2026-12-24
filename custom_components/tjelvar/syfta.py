"""Vad "den", "och kian" och "nej, ..." syftar på. Ren text, utan Home Assistant.

Modellen läser en mening i taget. I stället för att låta den gissa skrivs meningen om med det
man nyss talade om: "hur långt kommer den" -> "hur långt kommer volvon". Sedan tolkas den som vanligt.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .core.text import phonetic

_PRON = re.compile(r"\bden\b", re.I)
_DET = re.compile(r"\bden\s+(?:här|där|\w+[ae]\s+\w{2,}(?:n|t|a)|(?!öppen|ren|igen|sen)\w{2,}(?:en|et|an|ern))\b", re.I)   # "den röda lampan", "den saken": syftar inte bakåt
_FYLL = {"och", "men", "då", "med", "för", "hur", "är", "det", "gäller", "samma", "sak", "om", "nu"}
_PREP = {"i", "på", "från", "till", "åt", "under", "vid", "utom", "för", "hos"}
_NOT = {"mycket", "något", "annat", "igen", "sedan", "redan", "någon", "ingen", "vilken", "morgon", "annan", "mellan", "innan", "medan", "även", "eller", "många", "huset", "just"}
_DEF = re.compile(r"\w{2,}(?:en|et|an|ån|én|in|on|un|rn|ln|na)$")
_BORT = re.compile(r"(?:(?:kan|kunde|skulle) du |snälla )?(?:(?:ta|plocka) bort|stryk|radera) (.+?)(?: (?:igen|då|också|tack))*[.!?]*$", re.I)


def words(text: str) -> list[str]:
    return re.findall(r"[\wåäöéü]+", text.lower())


def device_in(text: str, devices) -> str | None:
    """Ordet i meningen som namnger en apparat med flera värden: 'volvon'."""
    for w in words(text):
        if any(w.startswith(d) and len(w) - len(d) <= 3 or phonetic(w) == phonetic(d) for d in devices):
            return w
    return None


def subject(text: str, devices) -> str | None:
    """Det meningen handlar om, så som det sades."""
    if (d := device_in(text, devices)):
        return d
    ws = words(text)
    return next((w for i, w in enumerate(ws) if len(w) >= 4 and w not in _NOT and _DEF.match(w) and not (i and ws[i - 1] in _PREP)), None)


def pronoun(text: str, subj: str | None, devices) -> str | None:
    """'hur långt kommer den' -> 'hur långt kommer volvon'."""
    if not subj or not _PRON.search(text) or _DET.search(text) or device_in(text, devices):
        return None
    return _PRON.sub(subj, text, count=1)


def ellipsis(text: str, before: str, subj: str | None, devices) -> str | None:
    """'och kian' efter 'laddar volvon' -> 'laddar kian'."""
    new = device_in(text, devices)
    if not new or not subj or not set(words(text)) <= _FYLL | {new} or not device_in(subj, devices):
        return None
    out = re.sub(rf"\b{re.escape(subj)}\b", new, before, count=1, flags=re.I)
    return out if out != before else None


def rings(text: str) -> bool:
    """'ringer det på dörren', men inte 'ring mamma'."""
    return bool(re.search(r"\bringer\b.*(?:\bpå[?.! ]*$|\bdörr)|\b(?:dörr|ring)klock\w*\b.*\bringer\b|\bringer\b.*\bringklock", text, re.I))


def motion(text: str) -> bool:
    return bool(re.search(r"\brörelser?\b", text, re.I))


def here(text: str) -> str:
    """'det är så mörkt' -> 'det är så mörkt här'."""
    return re.sub(r"^((?:oj |usch |men )?det är (?:\w+ )?(?:mörkt|ljust|kallt|varmt))[.!]*$", r"\1 här", text.strip(), flags=re.I)


def correction(text: str) -> str | None:
    """'nej, tänd i källaren i stället' -> 'tänd i källaren'."""
    m = re.match(r"(?:nej|nä+|nej men|äh|oj)\b[\s,.!]+(\S+\s+\S.*)$", text, re.I)
    return re.sub(r"\s+i ?stället[.!]*$", "", m[1], flags=re.I) if m else None


def removal(text: str) -> list[str]:
    """'ta bort mjölk och ägg' -> ['mjölk', 'ägg']. Tomt om det gäller en timer eller en namngiven lista."""
    m = _BORT.match(text.strip())
    if not m or re.search(r"\b(?:från|ur|på|i)\b|timer|klocka|larm|nedräkning", m[1], re.I):
        return []
    return [x.strip() for x in re.split(r"\s*,\s*|\s+och\s+", m[1]) if x.strip()]


def item(want: str, have: list[str]) -> tuple[str | None, bool]:
    """Varan på listan och om den säkert är den man menade. 'mjölken' är mjölk, men 'mjök' är värt en fråga."""
    w = want.lower().strip()
    forms = {w} | {w[: -len(s)] for s in ("n", "t", "en", "et", "na", "ena", "erna", "arna", "orna") if w.endswith(s) and len(w) - len(s) >= 2}
    low = [(x, x.lower().strip()) for x in have]
    for x, l in low:
        if l == w:
            return x, True
    for x, l in low:
        if l in forms:
            return x, True
    for x, l in low:                                   # "mjölk" när det står "2 liter mjölk"
        if any(re.search(rf"\b{re.escape(f)}\b", l) for f in forms if len(f) > 2):
            return x, True
    score = lambda l: max(SequenceMatcher(None, f, l).ratio() for f in forms)
    best = max(low, key=lambda p: score(p[1]), default=None)
    return (best[0], False) if best and score(best[1]) >= .74 else (None, False)
