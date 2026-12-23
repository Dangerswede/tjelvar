"""Väljer vad som ska spelas bland sökträffarna. Ren Python, utan Home Assistant.

Första träffen duger inte: en sökning på "kent" ger artisten Corey Kent först, och "jazz" ger Olivia Dean.
Låtar och album heter "artist - titel" i Music Assistant, så rätt artist går att läsa ut där även när
artisten själv saknas bland träffarna.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

KIND = {"låten": "track", "låt": "track", "sången": "track", "albumet": "album", "skivan": "album", "plattan": "album", "spellistan": "playlist", "spellista": "playlist",
        "podden": "podcast", "podcasten": "podcast", "podcast": "podcast", "ljudboken": "directory", "boken": "directory",
        "artisten": "artist", "bandet": "artist", "gruppen": "artist", "kanalen": "radio", "radiokanalen": "radio", "radiostationen": "radio"}
GENRE = {"jazz", "rock", "pop", "hiphop", "hip hop", "rap", "metal", "hardrock", "klassiskt", "country", "blues", "soul", "reggae", "techno", "house", "punk", "indie", "disco",
         "dansband", "opera", "ambient", "lofi", "funk", "gospel", "folkmusik", "visor"}
_BEST = (r"^this is ", r"\b(best|basta|greatest|alla latar|hits|official)\b", r"\b(radio|mix)$")


@dataclass(frozen=True)
class Hit:
    """En sökträff."""

    title: str
    kind: str          # artist, album, track, playlist, podcast, directory (ljudbok), radio
    type: str
    uri: str

    @property
    def by(self) -> str:
        return self.title.split(" - ", 1)[0] if self.kind in ("track", "album") and " - " in self.title else self.title if self.kind == "artist" else ""

    @property
    def name(self) -> str:
        return self.title.split(" - ", 1)[1] if self.kind in ("track", "album") and " - " in self.title else self.title


def norm(s: str) -> str:
    """Små bokstäver utan prickar och skiljetecken: taligenkänningen skriver ibland 'hakan hellstrom'."""
    s = unicodedata.normalize("NFKD", s.casefold().replace("&", " och ")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _bare(s: str) -> str:
    return norm(re.sub(r"\(.*?\)|\[.*?\]| - .*$", "", s)) or norm(s)


def _same(a: str, b: str) -> bool:
    """Samma namn. Korta namn måste stämma exakt: kent är inte kenta."""
    return a == b or (min(len(a), len(b)) > 6 and SequenceMatcher(None, a, b).ratio() >= .88)


def _credit(h: Hit) -> str:
    return h.by and f"{h.name} med {h.by}"


def query(q: str) -> str:
    """Det som går att söka på: 'kent på spotify' -> 'kent'."""
    return re.sub(r"\s+(?:på|från|via|i|med)\s+(?:spotify|music assistant)$", "", q.strip(), flags=re.I)


def kind_of(text: str, q: str) -> str | None:
    """Sa man 'låten', 'skivan', 'podden' ...? Ordet står före titeln eller först i den."""
    head = text.casefold().split(q.casefold())[0].split()[-2:] + q.casefold().split()[:1]
    return next((KIND[w] for w in reversed(head) if w in KIND), None)


def pick(q: str, hits: list[Hit], kind: str | None = None) -> list[tuple[str, list[Hit]]]:
    """Vad som ska provas, i ordning: (namnet som läses upp, det som ska spelas). Tomt = inget passar."""
    words = q.split()
    if kind and len(words) > 1 and KIND.get(words[0].casefold()) == kind:
        q = " ".join(words[1:])
    n = norm(q)
    if re.fullmatch(r"(sveriges radio )?p[1-4]", n):
        kind = "radio"
    pool = [h for h in hits if h.title.strip() and (kind is None or h.kind == kind)]
    songs = [h for h in hits if h.kind in ("track", "album") and h.by]
    if kind == "radio":
        return [(h.title, [h]) for h in sorted((h for h in pool if n in norm(h.title)), key=lambda h: len(h.title))[:1]]

    # "kärleken väntar med kent"
    if (m := re.match(r"(.+) (?:med|av|från) (.+)$", q, re.I)):
        t, a = norm(m[1]), norm(m[2])
        both = [h for h in songs if _same(norm(h.by), a) and _same(_bare(h.name), t) and kind in (None, h.kind)]
        if both:
            h = min(both, key=lambda h: h.kind != "track")
            return [(_credit(h), [h])]
        if t in ("musik", "nagot", "nat", "latar", "allt", "en lat"):
            n = a

    genre = n in GENRE or re.search(r"(musik|latar|sanger|visor)$|\b\d0 ?tal", n)
    if genre and kind in (None, "playlist"):
        lists = [h for h in hits if h.kind == "playlist" and re.search(rf"\b{re.escape(n)}\b", norm(h.title))]
        if lists:
            h = min(lists, key=lambda h: len(norm(h.title)))
            return [(f"spellistan {_clean(h.title)}", [h])]

    if kind in (None, "artist") and not genre:
        named = [h for h in hits if h.kind == "artist" and _same(norm(h.title), n)] or [h for h in songs if _same(norm(h.by), n)]
        if named:
            return _artist(named[0].by, n, hits, songs)

    order = [kind] if kind else ["track", "album", "playlist", "podcast", "directory"]
    for k in order:
        if (h := next((h for h in pool if h.kind == k and n in (norm(h.name), _bare(h.name))), None)) or (h := next((h for h in pool if h.kind == k and _same(_bare(h.name), n)), None)):
            return [(_credit(h) or _clean(h.title), [h])]
    # "håkan hellström ramlar": alla ord ska finnas i träffen
    full = [h for h in pool if h.kind != "artist" and set(n.split()) - {"och"} <= set(norm(h.title).split())]
    if full:
        h = min(full, key=lambda h: (order.index(h.kind) if h.kind in order else 9, len(h.title)))
        return [(_credit(h) or _clean(h.title), [h])]
    # felhört: ta det som liknar mest, men bara om det verkligen liknar
    score = lambda h: max(SequenceMatcher(None, n, norm(x)).ratio() for x in (h.title, h.name))
    near = max((h for h in pool if h.kind != "artist"), key=score, default=None)
    return [(_credit(near) or _clean(near.title), [near])] if near and score(near) >= .7 else []


def _artist(name: str, n: str, hits: list[Hit], songs: list[Hit]) -> list[tuple[str, list[Hit]]]:
    """Artisten själv går inte alltid att spela (Spotify har stängt topplåtarna för vissa konton), så spellistan om artisten prövas före."""
    out, lists = [], [h for h in hits if h.kind == "playlist" and re.search(rf"\b{re.escape(n)}s?\b", norm(h.title))]
    who = [h for h in hits if h.kind == "artist" and _same(norm(h.title), n)]
    out += [[h] for h in who if h.uri.startswith("library://")]
    for p in _BEST:
        out += [[h] for h in lists if re.search(p, norm(h.title)) and [h] not in out][:1]
    out += [[h] for h in who if [h] not in out][:1]
    seen, own = set(), []
    for h in sorted((h for h in songs if _same(norm(h.by), n)), key=lambda h: h.kind != "track"):
        if (k := (h.kind, _bare(h.name))) not in seen:
            seen.add(k)
            own.append(h)
    if own:
        out.append(own)
    return [(name, x) for x in out]


def _clean(s: str) -> str:
    """Spellistor har ofta emojier i namnet, och de ska inte läsas upp."""
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) not in ("So", "Sk", "Cf", "Mn", "Cs", "Co"))).strip() or s
