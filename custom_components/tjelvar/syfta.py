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


_FRAGA = re.compile(r"(?:(?:säg mig|tala om(?: för mig)?|berätta(?: för mig)?|kan du (?:säga|berätta|kolla)(?: för mig)?|kolla|vet du|(?:jag )?undrar|du|hej|hallå|och|men|okej|ok|eh|öh|alltså|förresten|snälla)\b[\s,]*(?:om\b\s*)?)*"
                    r"(?:(?:är|e)(?! du\b| det (?:ok|okej|möjligt|snällt|någon chans)\b)|var(?! så| snäll| vänlig| gullig)|vad(?! sägs| (?:\w+ )?\w+ det? (?:är|e)\b)|(?:i )?(?:vilken|vilket|vilka)|vem|vems|varför|när(?= (?:är|blir|ringer|slutar|går|kommer)\b)|hur(?! vore)|har(?! du (?:lust|möjlighet|tid|vägarna))|"
                    r"finns|står|lyser|spelar|spelas|brinner|regnar|snöar|blåser|laddar|klipper|håller|går(?! det? (?:bra )?att)|städar|värmer|sitter|ringer|rör|larmar|läcker|skiner|vattnas|rinner|blir|kommer|ska(?= (?:det|jag|vi)\b))\b", re.I)
_GOR = r"(?:tän[dn]|släck|sätt|stäng|öppna|starta|slå|lås|höj|sänk|väck|ställ|dra|dammsug|städa|spela|påminn|kör|vattna|dimra|aktivera|skruva|pausa|stoppa|ring)(?:er|ar|a|s|)?"
_TID = re.compile(r"\b(?:klockan|kl) (?:halv |kvart (?:i|över) |\w+ (?:i|över) )?(?:\d|ett\b|två|tre|fyr|fem|sex|sju|ått|nio|tio|elva|tolv)|\bvarje (?:dag|kväll|morgon|natt|helg|\w+dag)\b|\bvid (?:sol(?:ned|upp)gång|midnatt)|"
                  r"\bimorgon\b|\bi morgon\b|\b(?:om|ifall|när|så fort|så länge|såvida)\b(?! du (?:ändå|vill|kan|är snäll)| vi sover)(?:\s\w+){1,4}?\s(?:är|blir|kommer|går|gått|ringer|regnar|sjunker|stiger|öppnas|stängs|lämnar|sover|börjar|visar|överstiger|understiger)\b|"
                  r"\b(?:om|ifall|när) (?:det )?(?:regnar|snöar|blåser|mörknar|ljusnar)\b", re.I)


def question(text: str) -> bool:
    """En fråga om läget. "Är tvn på?" men inte "är du snäll och släcker", "kan du tända" eller "vad sägs om lite musik"."""
    text = re.sub(r"\b(?:eh|öh|ehm|äh|typ|liksom|alltså)\b\s*", "", text, flags=re.I)
    return bool(_FRAGA.match(text.strip())) and not re.search(r"\b(?:är|vara?) (?:du )?(?:så )?(?:snäll|gullig|vänlig)\b", text, re.I)


def bare(text: str) -> str | None:
    """"Släck lamporna": det vanligaste av allt får inte bero på vad lamporna råkar heta."""
    m = re.fullmatch(r"(?:(?:kan|skulle) du (?:kunna )?|snälla |du |hej )*(tänd|tända|släck|släcka) (?:lamporna|lampan|ljuset|belysningen|lyset)(?: här| här inne| i rummet)?(?:,? tack| nu| igen| snälla)*[\s.!?]*", text.strip(), re.I)
    return None if not m else "on" if m[1].lower().startswith("tänd") else "off"


def calendar(text: str) -> bool:
    """Frågor om kalendern kan Tjelvar inte svara på. Då får inte en lista läsas upp i stället."""
    return bool(re.search(r"\bkalender", text, re.I))


KINDS = {"mediespelaren": "media_player", "högtalaren": "media_player", "högtalarna": "media_player", "uttaget": "switch", "kontakten": "switch", "fläkten": "fan", "termostaten": "climate", "ventilen": "valve", "låset": "lock"}


def kind(text: str) -> str | None:
    """Slaget av sak som frågan gäller, när bara det nämns: "är mediespelaren igång"."""
    return next((KINDS[w] for w in words(text) if w in KINDS), None)


def later(text: str) -> bool:
    """Något som ska ske vid ett klockslag eller på ett villkor: "släck klockan tio", "starta fläkten om det är varmt"."""
    text = re.sub(r"\b(?:eh|öh|ehm|äh|typ|liksom|alltså)\b\s*", "", text, flags=re.I)
    return bool(_TID.search(text) and re.search(rf"\b{_GOR}\b", text, re.I))


def regret(text: str) -> bool:
    """"Ångra det", "nej strunt i det": det som nyss sades ska inte gälla."""
    return bool(re.fullmatch(r"(?:nej |nä |äh |okej |ok |men )*(?:ångra(?: det)?|strunta? i det(?: där)?|glöm det(?: där)?|det (?:var|blev) fel|inte så|avbryt|ta bort (?:det|den)|låt bli|låt det vara)[\s.!]*", text.strip(), re.I))


def both(text: str) -> bool:
    """Svar på "Vilken menar du?" som betyder allihop."""
    return bool(re.fullmatch(r"(?:ja,? )?(?:alla|allihop|allihopa|samtliga|båda|bägge|varenda en)(?: (?:två|tre|fyra|dörrarna|lamporna|tack|av dem))*[\s.!]*", text.strip(), re.I))


def everything(text: str) -> bool:
    """Sades det att alla ska med?"""
    return bool(re.search(r"\b(?:all[at]?|samtliga|båda|bägge|varenda|överallt|hela|varje|dörrarna|låsen|huset)\b", text, re.I))


def rings(text: str) -> bool:
    """'ringer det på dörren', men inte 'ring mamma'."""
    return bool(re.search(r"\bringer\b.*(?:\bpå[?.! ]*$|\bdörr)|\b(?:dörr|ring)klock\w*\b.*\bringer\b|\bringer\b.*\bringklock", text, re.I))


def motion(text: str) -> bool:
    return bool(re.search(r"\brörelser?\b", text, re.I))


def plain(text: str) -> str:
    """Artigheter och tillägg som inte ändrar betydelsen: "säg mig, är lampan tänd? svara ja eller nej"."""
    t = re.sub(r"[\s,.!?]+(?:svara|säg|svar)(?: bara| endast| kort| med)* ja eller nej[\s.!?]*$", "", text.strip(), flags=re.I)
    t = re.sub(r"(?<=\w)-(?=list(?:a|an|orna)\b)", " ", t)                       # "min att göra-lista"
    t = re.sub(r"\bhalvera (ljus\w*|belysning\w*|lampor\w*|lampan|volym\w*|ljud\w*)(.*?)(?=[\s,]*(?:tack)?[\s.!?]*$)", r"sänk \1\2 till hälften", t, count=1, flags=re.I)
    t = re.sub(r"^(?:säg mig|tala om för mig|kan du säga mig)[\s,:]+(?=\S)", "", t, flags=re.I)
    return re.sub(r"[\s,]+(?:är du snäll|om du är snäll|är du gullig|om du vill|om du kan)[\s.!?]*$", "", t, flags=re.I) or text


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
