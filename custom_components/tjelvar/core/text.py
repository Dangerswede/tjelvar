"""Svensk textnormalisering: ord, tal, fonetik och hashade n-gram.

Ren Python utan beroenden, så att exakt samma kod körs i träning och i Home Assistant.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

_UNITS = {"noll": 0, "en": 1, "ett": 1, "två": 2, "tre": 3, "fyra": 4, "fem": 5, "sex": 6, "sju": 7, "åtta": 8, "nio": 9}
_TEENS = {"tio": 10, "elva": 11, "tolv": 12, "tretton": 13, "fjorton": 14, "femton": 15, "sexton": 16,
          "sjutton": 17, "arton": 18, "nitton": 19}
_TENS = {"tjugo": 20, "tjugi": 20, "trettio": 30, "tretti": 30, "fyrtio": 40, "förti": 40, "fyrti": 40, "femtio": 50,
         "femti": 50, "sextio": 60, "sexti": 60, "sjuttio": 70, "sjutti": 70, "åttio": 80, "åtti": 80, "nittio": 90,
         "nitti": 90}
_ALT = lambda d: "|".join(sorted(d, key=len, reverse=True))
_SUB100 = rf"(?:(?P<{{p}}t>{_ALT(_TENS)})(?P<{{p}}u>{_ALT(_UNITS)})?|(?P<{{p}}x>{_ALT({**_TEENS, **_UNITS})}))"
_NUM_RE = re.compile(
    rf"^(?:(?P<th>{_ALT(_UNITS)})?tusen)?(?:(?P<hu>{_ALT(_UNITS)})?(?P<h>hundra))?(?:{_SUB100.format(p='a')})?$")


@lru_cache(maxsize=20000)
def word_number(w: str) -> float | None:
    """'tjugotvå' -> 22, 'hundrafemtio' -> 150, '21,5' -> 21.5, annars None."""
    if re.fullmatch(r"\d+(?:[.,]\d+)?", w):
        return float(w.replace(",", "."))
    m = _NUM_RE.match(w) if w else None
    if not m:
        return None
    v = 0
    if "tusen" in w:
        v += 1000 * _UNITS.get(m["th"] or "ett", 1)
    if m["h"]:
        v += 100 * _UNITS.get(m["hu"] or "ett", 1)
    if m["at"]:
        v += _TENS[m["at"]] + _UNITS.get(m["au"] or "noll", 0)
    elif m["ax"]:
        v += {**_TEENS, **_UNITS}[m["ax"]]
    return float(v)


@dataclass(slots=True)
class Tok:
    text: str            # normaliserad form som modellen ser
    start: int           # teckenposition i originalet
    end: int
    num: float | None    # talvärde om ordet kan läsas som tal


_TOK = re.compile(r"\d+(?:[.,]\d+)?(?![a-zåäö0-9])|[a-zåäöé]+(?:-[a-zåäöé]+)+(?![0-9a-zåäöé])|[^\W_]+(?::[a-zåäö]+)?|[%°,]", re.I)


def tokenize(s: str) -> list[Tok]:
    raw: list[Tok] = []
    for m in _TOK.finditer(s):
        w = m.group().lower()
        if w == "%":
            w = "procent"
        elif w == "°":
            w = "grader"
        elif ":" in w or "-" in w:                   # "tv:n" -> "tvn", "led-listen" -> "ledlisten"
            w = w.replace(":", "").replace("-", "")
        raw.append(Tok(w, m.start(), m.end(), word_number(w)))
    out: list[Tok] = []
    i = 0
    while i < len(raw):
        t = raw[i]
        if t.num is not None and not t.text[0].isdigit():
            # slå ihop isärskrivna talord: "tjugo två" -> 22, "två tusen sju hundra" -> 2700
            j, val, joined = i, t.num, t.text
            for k in range(i + 1, min(i + 6, len(raw))):
                if raw[k].num is None or raw[k].text[0].isdigit():
                    break
                joined += raw[k].text
                if (n := word_number(joined)) is not None:
                    j, val = k, n
            if j > i or t.text not in ("en", "ett"):
                out.append(Tok(_fmt(val), t.start, raw[j].end, val))
                i = j + 1
                continue
        out.append(t)
        i += 1
    # "tjugo komma fem" -> 20.5
    res: list[Tok] = []
    i = 0
    while i < len(out):
        if (i + 2 < len(out) and out[i + 1].text == "komma" and out[i].num is not None and out[i + 2].num is not None
                and out[i + 2].num < 10):
            v = out[i].num + out[i + 2].num / 10
            res.append(Tok(_fmt(v), out[i].start, out[i + 2].end, v))
            i += 3
        else:
            res.append(out[i])
            i += 1
    return res


def _fmt(v: float) -> str:
    return str(int(v)) if v == int(v) else str(v)


_NAME_JUNK = re.compile(r"\([^)]*\)|\[[^\]]*\]|\b0x[0-9a-f]+\b", re.I)


def name_words(name: str, limit: int = 8) -> list[str]:
    """Enhetsnamn -> ord. Städar bort Modbus-id, parenteser och dubbletter ('Läs 1 Lampa')."""
    s = _NAME_JUNK.sub(" ", name.replace("_", " ")).replace("Å", "å")
    seen, out = set(), []
    for t in tokenize(s):
        if t.text == "," or (t.text in seen and len(t.text) > 1):
            continue
        seen.add(t.text)
        out.append(t.text)
    if len(out) > limit:              # långa namn: enheten först, det särskiljande sist
        out = out[:2] + out[-(limit - 2):]
    return out or ["?"]


_PH = [(r"^(?:lj|hj|gj|dj)", "j"), (r"ck", "k"), (r"q", "k"), (r"c(?=[eiyäö])", "s"), (r"c", "k"), (r"x", "ks"),
       (r"z", "s"), (r"w", "v"), (r"ph", "f"), (r"th", "t"), (r"[éèë]", "e"), (r"(?<=[aeiouåäö])y(?=[aeiouåäö])", "j"),
       (r"(?<=[bdfghjklmnprstv])y(?=[aeiouåäö])", "j"), (r"nd$", "n"), (r"rn$", "ren"), (r"(.)\1+", r"\1")]
_PH = [(re.compile(a), b) for a, b in _PH]


@lru_cache(maxsize=50000)
def phonetic(w: str) -> str:
    """Grov svensk ljudnyckel: 'ljus'≈'jus', 'tänd'≈'tänn'."""
    for r, b in _PH:
        w = r.sub(b, w)
    return w


# --- MurmurHash3 x64 128, samma som floret använder --------------------------------------------
_M = 0xFFFFFFFFFFFFFFFF


def _rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & _M


def _fmix(k):
    k ^= k >> 33
    k = k * 0xFF51AFD7ED558CCD & _M
    k ^= k >> 33
    k = k * 0xC4CEB9FE1A85EC53 & _M
    return k ^ (k >> 33)


def murmur128(data: bytes, seed: int) -> tuple[int, int]:
    c1, c2 = 0x87C37B91114253D5, 0x4CF5AD432745937F
    h1 = h2 = seed
    n = len(data)
    for i in range(0, n // 16 * 16, 16):
        k1 = int.from_bytes(data[i:i + 8], "little")
        k2 = int.from_bytes(data[i + 8:i + 16], "little")
        h1 ^= _rotl(k1 * c1 & _M, 31) * c2 & _M
        h1 = ((_rotl(h1, 27) + h2) * 5 + 0x52DCE729) & _M
        h2 ^= _rotl(k2 * c2 & _M, 33) * c1 & _M
        h2 = ((_rotl(h2, 31) + h1) * 5 + 0x38495AB5) & _M
    tail = data[n // 16 * 16:]
    if len(tail) > 8:
        h2 ^= _rotl(int.from_bytes(tail[8:], "little") * c2 & _M, 33) * c1 & _M
    if tail:
        h1 ^= _rotl(int.from_bytes(tail[:8], "little") * c1 & _M, 31) * c2 & _M
    h1 ^= n
    h2 ^= n
    h1 = (h1 + h2) & _M
    h2 = (h2 + h1) & _M
    h1, h2 = _fmix(h1), _fmix(h2)
    h1 = (h1 + h2) & _M
    return h1, (h2 + h1) & _M


SEED = 2166136261


@lru_cache(maxsize=50000)
def floret_rows(w: str, buckets: int = 50000) -> tuple[int, ...]:
    """Radindex i den förtränade floret-tabellen (minn=4, maxn=5, 2 hashar)."""
    k = f"<{w}>"
    grams = [k] + [k[i:i + n] for n in (4, 5) for i in range(len(k) - n + 1)]
    rows = []
    for g in grams:
        h, _ = murmur128(g.encode(), SEED)
        rows += [(h & 0xFFFFFFFF) % buckets, (h >> 32) % buckets]
    return tuple(rows)


@lru_cache(maxsize=50000)
def gram_ids(w: str, buckets: int = 16384) -> tuple[int, ...]:
    """Egna, tränade n-gram: stavning (3-5) plus ljudnyckel (2-4). Rad 0 är utfyllnad."""
    k, p = f"<{w}>", f"[{phonetic(w)}]"
    g = {k} | {k[i:i + n] for n in (3, 4, 5) for i in range(len(k) - n + 1)}
    g |= {"~" + p} | {"~" + p[i:i + n] for n in (2, 3, 4) for i in range(len(p) - n + 1)}
    return tuple(sorted(1 + murmur128(x.encode(), 7)[0] % (buckets - 1) for x in g))
