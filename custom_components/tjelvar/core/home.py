"""Hemmet: enheter, rum, våningar, och översättning från ramar till konkreta åtgärder."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .morph import compound, definite, definite_plural, join, plural, swedish
from .schema import Frame
from .text import name_words

TYPES = ["pad", "none", "area", "floor", "light", "switch", "fan", "media_player", "cover", "climate", "lock", "vacuum",
         "scene", "script", "automation", "sensor", "binary_sensor", "todo", "button", "select", "number", "weather",
         "person", "lawn_mower", "other", "valve"]
TID = {t: i for i, t in enumerate(TYPES)}
DCL = ["", "temperature", "humidity", "battery", "battery_charging", "power", "energy", "motion", "occupancy", "presence",
       "door", "window", "opening", "garage_door", "garage", "gate", "smoke", "moisture", "plug", "connectivity", "lock",
       "distance", "duration", "timestamp", "enum", "monetary", "illuminance", "carbon_dioxide", "tv", "speaker", "outlet",
       "curtain", "blind", "shutter", "shade", "awning", "problem", "running", "energy_storage", "receiver", "other"]
DID = {t: i for i, t in enumerate(DCL)}
_ALIAS_T = {"input_boolean": "switch", "input_button": "button", "input_number": "number", "input_select": "select",
            "remote": "other", "humidifier": "fan", "device_tracker": "person", "siren": "switch"}


@dataclass
class Entity:
    id: str
    name: str
    domain: str
    area: str | None = None
    dclass: str = ""
    state: str | None = None
    aliases: tuple[str, ...] = ()
    attrs: dict = field(default_factory=dict)


@dataclass
class Cand:
    """En sak modellen kan peka på. Dubbletter med samma namn och typ delar kandidat."""
    kind: str                      # entity | area | floor
    words: list[str]
    type_id: int
    dc_id: int
    area: str | None
    refs: list[str]                # entity_id:n, eller rummets/våningens namn


@dataclass
class Home:
    entities: list[Entity]
    areas: dict[str, tuple[str, ...]]                 # namn -> alias
    floors: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = field(default_factory=dict)   # namn -> (alias, rum)

    def __post_init__(self):
        self.by_id = {e.id: e for e in self.entities}
        self.cands: list[Cand] = []
        for a, al in self.areas.items():
            for n in (a, *al):
                self.cands.append(Cand("area", name_words(n), TID["area"], 0, a, [a]))
        for f, (al, _) in self.floors.items():
            for n in (f, *al):
                self.cands.append(Cand("floor", name_words(n), TID["floor"], 0, None, [f]))
        seen: dict = {}
        for e in self.entities:
            t = TID.get(_ALIAS_T.get(e.domain, e.domain), TID["other"])
            for n in (e.name, *e.aliases):
                w = name_words(n)
                key = (tuple(w), t, e.dclass if t in (TID["sensor"], TID["binary_sensor"]) else "")
                if key in seen:
                    c = seen[key]
                    c.refs.append(e.id)
                    c.area = c.area or e.area
                else:
                    seen[key] = c = Cand("entity", w, t, DID.get(e.dclass or "", DID["other"]), e.area, [e.id])
                    self.cands.append(c)

        if not self.cands:                                 # tomt hem: modellen behöver minst en sak att titta på
            self.cands.append(Cand("area", ["hemmet"], TID["area"], 0, "Hemmet", ["Hemmet"]))

    def area_cand(self, area: str | None) -> int | None:
        return next((i for i, c in enumerate(self.cands) if c.kind == "area" and c.refs[0] == area), None)


_ROBOT = {"on": "vac_start", "off": "vac_dock", "vac_start": "vac_start", "vac_dock": "vac_dock", "pause": "pause"}
LIGHTISH = {"light"}
_COVER_DC = {"blind": {"blind", "shade", "shutter", ""}, "curtain": {"curtain"}, "shutter": {"shutter", "blind", "shade"},
             "awning": {"awning"}, "garage": {"garage", "garage_door"}, "gate": {"gate"}, "door": {"door"}, "window": {"window"}}
_BS_DC = {"window": {"window", "opening"}, "door": {"door", "opening", "garage_door"}, "opening": {"window", "door", "opening", "garage_door"},
          "motion": {"motion", "occupancy", "presence"}, "smoke": {"smoke"}, "moisture": {"moisture"}, "garage": {"garage_door"},
          "battery": {"battery"}}
_MEDIA = {"play", "pause", "next", "prev", "vol_set", "vol_up", "vol_down", "mute", "unmute", "play_media"}
_QUERY = {"which", "all", "count"}
DEFAULT_DOMAIN = {"dim": "light", "dim_up": "light", "dim_down": "light", "color": "light", "temp": "light",
                  "climate_set": "climate", "climate_up": "climate", "climate_down": "climate", "fan_speed": "fan",
                  "open": "cover", "close": "cover", "stop": "cover", "setpos": "cover", "lock": "lock", "unlock": "lock",
                  "vac_start": "vacuum", "vac_dock": "vacuum", **{m: "media_player" for m in _MEDIA}}
NEEDS_TARGET = set(DEFAULT_DOMAIN) | {"on", "off", "toggle"}
# vad en åtgärd kan göras med. Pekar modellen på något annat, till exempel en kalender att pausa, räknas inte pekningen
_CAN = {**{m: {"media_player"} for m in _MEDIA}, "pause": {"media_player", "vacuum", "lawn_mower"}, "lock": {"lock"}, "unlock": {"lock"},
        **{a: {"climate"} for a in ("climate_set", "climate_up", "climate_down")}, **{a: {"vacuum", "lawn_mower"} for a in ("vac_start", "vac_dock", "vac_area")}, "fan_speed": {"fan"},
        **{a: {"cover", "valve", "lock", "switch", "input_boolean"} for a in ("open", "close")}, "stop": {"cover", "valve"}, "setpos": {"cover", "valve"}}
_ALONE = {"fan", "climate", "valve", "media_player", "cover", "vacuum", "lock"}       # finns det bara en i hemmet är det den man menar
_WATER = re.compile(r"bevattn|vattning|vattenspridar|sprinkler|irrigat|watering|(?:vatten|ute|träd\w*)(?:kran|ventil|avstäng)|faucet|(?:water|main|garden) valve", re.I)


@dataclass
class Op:
    """En åtgärd efter att pekare, rum, undantag och syftningar är upplösta."""
    act: str
    ids: tuple[str, ...] = ()
    args: dict = field(default_factory=dict)
    scope: str = ""                 # entity | area | home | here | none
    places: tuple[str, ...] = ()
    problem: str = ""               # missing | where | empty

    def key(self):
        a = {k: (round(v, 2) if isinstance(v, float) else v.lower() if isinstance(v, str) else v) for k, v in self.args.items()}
        return (self.act, tuple(sorted(self.ids)), tuple(sorted(a.items())), self.problem)


_BELL = re.compile(r"dörrklock|ringklock|ringer|doorbell|door bell", re.I)


def is_water(e: Entity) -> bool:
    """Ventiler, och bevattning som styrs med en vanlig strömbrytare."""
    if e.domain == "valve":
        return e.dclass != "gas" and not re.search(r"\bgas|gasventil|radiator|värme", e.name, re.I)
    return e.domain in ("switch", "input_boolean") and bool(_WATER.search(e.name))


def named(home: Home, said: str, doms=("light", "switch", "input_boolean", "fan", "media_player", "cover", "climate", "lock", "vacuum", "lawn_mower", "valve", "scene", "script")) -> list[str]:
    """Enheter vars namn är en annan böjning av det som sades: "utomhushögtalarna" är Utomhushögtalare, "fläkten" är Sovrumsfläkt."""
    said = " ".join(name_words(said))
    if len(said) < 4:
        return []
    exact, tail, head = [], [], []
    stems = [x for x in (said[:-1], said[:-2]) if len(x) >= 5] if re.search(r"[te]?[nt]$", said) else []
    for e in home.entities:
        if e.domain not in doms:
            continue
        for n in (e.name, *e.aliases):
            w = [x for x in name_words(n) if not x.isdigit()]
            for x in dict.fromkeys(z for y in w for z in (y, *name_words(swedish(y)))):       # "Roborock Downstairs" kan kallas nedervåningen
                if len(x) < 3 or not x.isalpha():
                    continue
                forms = {x, definite(x), definite_plural(x), plural(x)}
                if len(w) == 1 and said in forms or " ".join(w) == said:
                    exact.append(e.id)
                elif said in forms or any(f.endswith(said) and len(f) - len(said) >= 3 for f in forms):
                    tail.append(e.id)
                elif e.domain != "light" and any(x.startswith(y) for y in stems):                     # "stäng av kaffet": Kaffebryggare
                    head.append(e.id)
    return list(dict.fromkeys(exact or tail or head))


_LAST = {"lampan": "light", "lamporna": "light", "ljuset": "light", "belysningen": "light", "lyset": "light", "fläkten": "fan", "fläktarna": "fan", "högtalaren": "media_player", "högtalarna": "media_player", "tvn": "media_player",
         "gardinen": "cover", "gardinerna": "cover", "persiennen": "cover", "persiennerna": "cover", "rullgardinen": "cover", "rullgardinerna": "cover", "termostaten": "climate", "elementet": "climate", "dörren": "lock", "låset": "lock"}


def in_room(home: Home, said: str, act: str) -> list[str]:
    """"Kökslampan" när rummet heter Kitchen och lampan något på engelska: rummet och slaget räcker."""
    said = "".join(name_words(said))
    for a in home.areas:
        w = name_words(swedish(a))
        first = [compound(w[-1])] if len(w) == 1 else []
        for f in (*first, *w[:1]):
            d = next((d for k, d in _LAST.items() if len(f) > 2 and said == join(f, k)), None)
            if d and (act not in _CAN or d in _CAN[act]) and (hit := [e.id for e in home.entities if e.area == a and e.domain == d]):
                return hit
    return []


_DOOR = re.compile(r"(\w{3,}?)s?(?:dörr|grind|port|lås)\w*|\b(front|back|rear|side|patio|garage|basement|balcony|terrace|shed|entrance|main)\b", re.I)
_SAME = [{"ytter", "entré", "entre", "front", "fram", "main", "entrance", "hall", "huvud"}, {"bak", "back", "rear"}, {"altan", "patio", "terrass", "terrace", "uteplats", "deck"}, {"källar", "basement"}, {"balkong", "balcony"}, {"förråd", "shed", "storage"}, {"sido", "side"}, {"garage"}]


def other_door(home: Home, said: str, eid: str) -> bool:
    """Sant om en namngiven dörr sades och låset sitter på en annan: "lås ytterdörren" får inte låsa bakdörren."""
    key = lambda w: next((i for i, g in enumerate(_SAME) if any(w.startswith(x) or x.startswith(w) for x in g)), w)
    keys = lambda t: {key((a or b).lower()) for a, b in _DOOR.findall(t)}
    e = home.by_id[eid]
    want, have = keys(said), keys(" ".join((e.name, *e.aliases))) - {key("smart"), key("dörr")}
    if not want or not have or want & have:
        return False
    rum = "".join(name_words(swedish(e.area or "")))
    return not any(isinstance(w, str) and rum and (rum.startswith(w) or w.startswith(rum[:4])) for w in want) and not (rum and key(rum) in want)


def is_bell(e: Entity) -> bool:
    """Dörrklockor märks ofta som "närvaro" i Home Assistant, men de säger inget om rörelse."""
    return e.domain == "binary_sensor" and bool(_BELL.search(e.name))


def _match(home: Home, areas, domain, dc, act) -> list[Entity]:
    out = []
    for e in home.entities:
        if areas is not None and e.area not in areas:
            continue
        d = e.domain
        if act in _QUERY or act == "measure":
            if act == "measure":
                ok = (d == "sensor" and e.dclass == dc) or (dc == "temperature" and d == "climate")
            elif dc in _BS_DC:
                ok = (d == "binary_sensor" and e.dclass in _BS_DC[dc]) or (d == "cover" and e.dclass in _COVER_DC.get(dc, ()))
                ok = ok and not is_bell(e)
                if ok and e.dclass == "opening" and dc in ("window", "door"):       # "opening" säger inte vad: läs namnet
                    n = e.name.lower()
                    ok = "lucka" not in n and "huv" not in n and (dc == "window") == ("fönst" in n)
            else:
                ok = is_water(e) if domain == "valve" else d == domain
        elif domain == "all":
            ok = d in ("light", "media_player", "fan")
        elif domain == "valve":
            ok = is_water(e)
        elif domain == "cover":
            ok = d == "cover" and (not dc or e.dclass in _COVER_DC.get(dc, {dc}))
        else:
            ok = d == domain and not (dc in ("tv", "speaker") and e.dclass != dc)
        if ok:
            out.append(e)
    return out


def strip_timer(n: str) -> str:
    n = re.sub(r"(?:timern?|klockan?)$", "", n.strip(), flags=re.I).strip(" -")
    return n


def resolve(home: Home, frames: list[Frame], here: str | None = None, last: Op | None = None) -> list[Op]:
    ops: list[Op] = []
    for f in frames:
        act, s = f.intent, dict(f.slots)
        dom, dc = s.pop("d", None) or DEFAULT_DOMAIN.get(act), s.pop("dc", None)
        cands = [home.cands[i] for i in f.targets]
        ents = [r for c in cands if c.kind == "entity" for r in c.refs]
        areas = [c.refs[0] for c in cands if c.kind == "area"]
        floors = [c.refs[0] for c in cands if c.kind == "floor"]
        prev = ops[-1] if ops else last
        op = Op(act, args={})
        if ents and act in _CAN:                             # "stäng fönstret" kan peka på en givare: då ska det sägas, inte bli en gardin
            ents = [i for i in ents if home.by_id[i].domain in _CAN[act]] or (ents if act in ("open", "close", "stop", "setpos") else [])
        if act in ("up", "down", "repeat") and prev:
            fam = "climate" if prev.act.startswith("climate") or prev.args.get("dc") == "temperature" else (
                "vol" if prev.act.startswith("vol") or prev.act in _MEDIA else "dim")
            if act == "repeat":
                if prev.act in ("time", "date", "unknown") or not cands:
                    act = "unknown"
                else:
                    act = prev.act
                    dom = dom or prev.args.get("_d") or DEFAULT_DOMAIN.get(act) or (home.by_id[prev.ids[0]].domain if prev.ids else "light")
                    dc = dc or prev.args.get("dc")
                    s = {**{k: v for k, v in prev.args.items() if not k.startswith("_") and k != "dc"}, **s}
            else:
                act = f"{fam}_{act}"
                dom = DEFAULT_DOMAIN[act]
                f = Frame(act, f.targets, f.excl, f.same or not cands, f.home, f.slots)
            op.act = act
        if "miss" in s and act in _ROBOT:                    # "gräsklipparen" som heter Automower: typen räcker
            kind = "lawn_mower" if "klippar" in s["miss"].lower() else "vacuum" if "dammsug" in s["miss"].lower() else ""
            if robots := tuple(e.id for e in home.entities if e.domain == kind):
                ops.append(Op(_ROBOT[act], robots, {}, "entity"))
                continue
        pool = set(areas) | {a for fl in floors for a in home.floors[fl][1]}
        if "miss" in s and act == "vac_area" and len(robot := named(home, s["miss"], ("vacuum",))) == 1:          # dammsugaren är döpt efter våningen
            ops.append(Op("vac_start", tuple(robot), {}, "entity"))
            continue
        if "miss" in s and act in NEEDS_TARGET and not pool and not named(home, s["miss"]) and (hit := in_room(home, s["miss"], act)):
            ops.append(Op(act, tuple(hit), {k: v for k, v in s.items() if k != "miss"} | {"_d": home.by_id[hit[0]].domain}, "entity"))
            continue
        if "miss" in s and act in NEEDS_TARGET and (hit := [i for i in named(home, s["miss"]) if (act not in _CAN or home.by_id[i].domain in _CAN[act]) and (not pool or home.by_id[i].area in pool)]):
            near = [i for i in hit if pool or home.by_id[i].area == here]
            hit = near or hit
            s.pop("miss")
            if len(hit) > 1 and not near:                      # flera kan vara menade: fråga
                ops.append(Op(act, tuple(hit), {**s, "_d": home.by_id[hit[0]].domain}, "entity", (), "where"))
                continue
            ents, areas, floors = hit, [], []
        if "miss" in s:
            op.problem, op.args = "missing", {"miss": s["miss"]}
            op.act = act
            ops.append(op)
            continue
        for k in ("n",):
            if k in s:
                s[k] = strip_timer(s[k]) or s[k]
        if act == "q" and not ents and not f.same:           # modellen säger att uppgiften inte finns
            ops.append(op)
            continue
        scoped = act in NEEDS_TARGET or act in _QUERY or act in ("measure", "vac_area")
        if scoped or act == "q":
            fl_areas = [a for fl in floors for a in home.floors[fl][1]]
            if len(areas) > 1 and floors and len({name_words(a)[0] for a in areas}) == 1 and (inne := [a for a in areas if a in fl_areas]):
                areas, floors, fl_areas = inne, [], []         # "alla sovrumslampor på övervåningen": bara de sovrum som ligger där
            pool = areas + fl_areas
            if ents:
                op.ids, op.scope = tuple(dict.fromkeys(ents)), "entity"
                if act == "vac_area":
                    op.scope, op.places = "area", tuple(pool) or ((here,) if here else ())
                elif pool:
                    inside = tuple(i for i in op.ids if home.by_id[i].area in pool)
                    op.ids = inside or op.ids
            elif f.same and prev and prev.ids:
                op.ids, op.scope, op.places = prev.ids, prev.scope, prev.places
                if prev.act.startswith("measure") or act.startswith("climate"):
                    op.ids = prev.ids
            elif act == "vac_area":
                op.places, op.scope = tuple(pool) or ((here,) if here else ()), "area"
                op.ids = tuple(e.id for e in home.entities if e.domain == "vacuum")
            elif pool:
                op.ids, op.scope, op.places = tuple(e.id for e in _match(home, set(pool), dom, dc, act)), "area", tuple(areas + floors)
            else:
                wide = f.home or act in _QUERY or act in ("measure",)
                m = _match(home, None if wide or not here else {here}, dom, dc, act)
                solo = _match(home, None, dom, dc, act)
                if not wide and dom in _ALONE and act in ("on", "off", "toggle") and (not here or not m):
                    m = solo if len(solo) == 1 else []
                    op.problem = "" if m else "where" if solo else "empty"
                elif not wide and dom not in ("light", "all") and act not in ("on", "off") and (not here or not m):
                    # ingen plats sagd: lås/termostat/dammsugare/spelare finns ofta bara en av
                    m = solo if len(solo) == 1 or dom in ("vacuum", "climate", "media_player", "cover") or len(solo) == 0 else []
                    if dom == "climate" and len(m) > 1:               # "höj värmen" menar huset, inte bilens avstängda klimat
                        m = [e for e in m if e.state not in ("off", "unavailable", "unknown")] or m
                    op.problem = "" if m else "where"
                elif not wide and not here:
                    m, op.problem = [], "where"
                if op.problem == "where" and dom in _ALONE:           # så att frågan kan räkna upp dem
                    m = solo
                op.ids, op.scope = tuple(e.id for e in m), "home" if wide else "here"
                op.places = (here,) if here and not wide else ()
            if f.excl:
                xc = [home.cands[i] for i in f.excl]
                xi = {r for c in xc if c.kind == "entity" for r in c.refs}
                xa = {c.refs[0] for c in xc if c.kind == "area"} | {a for c in xc if c.kind == "floor" for a in home.floors[c.refs[0]][1]}
                op.ids = tuple(i for i in op.ids if i not in xi and home.by_id[i].area not in xa)
                op.args["_x"] = tuple(c.refs[0] for c in xc)
            if not op.ids and not op.problem:
                op.problem = "empty"
        elif act.startswith("list_") or act in ("broadcast",):
            if act != "broadcast":
                ents = [i for i in ents if home.by_id[i].domain == "todo"]
            op.ids = tuple(ents)
            op.places = tuple(areas)
            if act != "broadcast" and not ents:               # bara en lista i hemmet: då är det den
                td = [e.id for e in home.entities if e.domain == "todo"]
                op.ids = tuple(td) if len(td) == 1 else ()
        elif act.startswith("timer") or act == "weather":
            op.places = tuple(areas)
        if dc and act in _QUERY | {"measure"}:
            op.args["dc"] = dc
        if dom:
            op.args["_d"] = dom
        op.args.update(s)
        ops.append(op)
    # "på listan personliga uppgifter": listans namn är inte en vara
    if len(adds := [o for o in ops if o.act == "list_add"]) > 1:
        for o in adds[1:]:
            if len(which := named(home, str(o.args.get("i", "")), ("todo",))) == 1:
                ops.remove(o)
                for x in ops:
                    if x.act == "list_add":
                        x.ids = tuple(which)
    return ops
