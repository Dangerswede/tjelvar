"""Slumpade svenska hem + kommandon med facit. Text byggs som ord med markeringar (⟦id … id⟧) så att pekare
till ord överlever brus, omkastningar och talnormalisering."""
import json, random, re, glob, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tjelvar.home import Entity, Home, is_water
from tjelvar.morph import area_definite, compound, definite, definite_plural, genitive, in_area, join, plural
from tjelvar.schema import CONSTS, FID, V
from tjelvar.text import name_words, tokenize
from train.lex import *
from train.engelska import AREA as EN_AREA, FLOOR as EN_FLOOR, THING as EN_THING, Translator

HERE = os.path.dirname(os.path.abspath(__file__))
NOUNS = json.load(open(f"{HERE}/nouns.json"))
NLIST = [n for n in NOUNS if 3 <= len(n) <= 12 and n.isalpha() and not any(b in n for b in BANNED)]


def talbanken(split="train"):
    out = []
    for f in glob.glob(f"{HERE}/../../ext/UD_Swedish-Talbanken/*-{split}.conllu"):
        for l in open(f, encoding="utf8"):
            if l.startswith("# text = "):
                t = l[9:].strip().strip(".!?")
                if 2 <= len(t.split()) <= 16:
                    out.append(t.lower())
    return out


def europarl():
    """Bisatser och korta meningar ur Europarl (fritt att använda), som motexempel."""
    out = []
    for f in sorted(glob.glob(f"{HERE}/../../ext/ep/europarl_raw/swedish/*.sv")):
        for l in open(f, encoding="utf8"):
            for p in re.split(r"\s[,.:;()?!\-\"]\s?", l.strip().lower()):
                n = len(p.split())
                if 3 <= n <= 14:
                    out.append(p.strip())
                elif n > 14:
                    w = p.split()
                    out.append(" ".join(w[:random.Random(len(out)).randint(5, 13)]))
    return out


REAL = talbanken()
REAL = REAL * 3 + europarl()                             # ungefär lika mycket av varje


_ON, _NU, _KO = "b br d dr f fl g gr h j k kl kr l m n p pr r s sk sl sn st str t tr v z".split(), "a e i o u y å ä ö a e i o a e i o ai ey".split(), "l n r s x k q t m d v nd rk st lt ".split(" ")


def pseudo():
    """Påhittat märkesnamn, så att modellen måste jämföra bokstäver i stället för att känna igen märket."""
    n = W([(1, 1.2), (2, 5), (3, 1.5)])
    w = "".join(c(_ON) + c(_NU) + (c(_KO) if i == n - 1 or P(.25) else "") for i in range(n))
    return cap(w) if len(w) > 2 and w not in NOUNS else pseudo()


def brand_def(w):
    """'Enova' -> 'enovan', 'Kiroq' -> 'kiroqen'"""
    w = w.lower()
    return w + ("n" if w[-1] in "aoeiuyåäö" else "en") if P(.85) else w
c = random.choice


_HOS = {genitive(p).lower(): p.lower() for p in PEOPLE}
LOC = ("vid ", "över ", "bakom ", "hos ", "inne hos ", "i ", "på ", "ute", "utomhus", "uppe", "nere", "där", "både ", "utanför")


def P(p):
    return random.random() < p


def W(pairs):
    return random.choices([a for a, _ in pairs], [b for _, b in pairs])[0]


_SYN = {"Utomhus": ["ute", "utomhus", "utomhus", "därute"], "Ute": ["ute", "utomhus"], "Utanför": ["utanför", "ute"], "Toalett": ["på toan", "på toaletten"], "Gästtoalett": ["på gästtoan"],
        "Wc": ["på toan", "på wc"], "Vardagsrum": ["i vardagsrummet"] * 4 + ["i stora rummet"], "Tv-rum": ["i tv rummet", "i tvrummet"], "Master bedroom": ["i master bedroom", "i stora sovrummet"],
        "Övervåning": ["på övervåningen"] * 3 + ["på ovanvåningen", "uppe", "där uppe"], "Bottenvåning": ["på bottenvåningen"] * 3 + ["på nedervåningen", "nere", "där nere"],
        "Nedervåning": ["på nedervåningen"] * 3 + ["nere", "på bottenvåningen"], "Undervåning": ["på undervåningen"] * 3 + ["nere"], "Living room": ["i living room", "i vardagsrummet"], "Kitchen": ["i kitchen", "i köket"], "Bedroom": ["i bedroom", "i sovrummet"]}


EN = [False]                                            # byggs ett hem med engelska namn just nu?


def pk(xs):
    """I ett engelskt hem: bara ord som har en engelsk motsvarighet."""
    if not EN[0]:
        return xs
    return [x for x in xs if (x[0] if isinstance(x, tuple) else x).lower() in EN_THING] or xs


def noun():
    return c(pk(FURN)) if EN[0] else c(NLIST)


def lampnoun():
    if P(.75) or EN[0]:
        return c(pk(LAMP))
    n = c(NLIST if P(.6) else FURN)
    return join(compound(n), W([("lampa", 6), ("belysning", 2), ("spot", 1), ("list", .7), ("slinga", .5), ("lykta", .4)]))


def cap(s):
    return s[:1].upper() + s[1:]


ADJN = [(("smart", "smart", "smarta"), 6), (("stor", "stort", "stora"), 3), (("liten", "litet", "lilla"), 3), (("ny", "nytt", "nya"), 1), (("gammal", "gammalt", "gamla"), 1), (("vit", "vitt", "vita"), .7), (("svart", "svart", "svarta"), .7),
        (("rund", "runt", "runda"), .5), (("trådlös", "trådlöst", "trådlösa"), .5), (("bärbar", "bärbart", "bärbara"), .7), (("främre", "främre", "främre"), 1), (("bakre", "bakre", "bakre"), 1), (("extra", "extra", "extra"), .4), (("röd", "rött", "röda"), .3)]
# saker som brukar heta efter vad de är: "Sovrumsfläkt", "Smart lås"
KINDS = [(("lampa", "light", ""), 5), (("fläkt", "fan", ""), 2.5), (("högtalare", "media_player", "speaker"), 2.5), (("tv", "media_player", "tv"), 1), (("gardin", "cover", "curtain"), 2.5), (("persienn", "cover", "blind"), 1.5), (("rullgardin", "cover", "shade"), 1.5),
         (("garageport", "cover", "garage"), .8), (("markis", "cover", "awning"), .5), (("termostat", "climate", ""), 2), (("element", "climate", ""), .8), (("lås", "lock", ""), 2.5), (("dörrlås", "lock", ""), 1.2), (("dammsugare", "vacuum", ""), .8), (("ventil", "valve", ""), 1),
         (("belysning", "light", ""), 1), (("bordslampa", "light", ""), .8), (("golvlampa", "light", ""), .8), (("stereo", "media_player", ""), .3), (("luftrenare", "fan", ""), .5), (("kaffebryggare", "switch", ""), .4), (("vattenkokare", "switch", ""), .3)]
OUTSIDE = {"Trädgård", "Utomhus", "Ute", "Utanför", "Baksidan", "Framsidan", "Uteplats", "Altan", "Terrass", "Växthus", "Balkong", "Pool", "Garage", "Veranda", "Innergård", "Tomt", "Uppfart"}


# ------------------------------------------------------------------------------------------- hem
class H:
    """Ett hem plus hur varje sak kan nämnas i tal."""

    def __init__(self, size=None):
        self.ents, self.m, self.dev, self.nodev, self.numbered = [], defaultdict(list), [], [], {}
        size = size or W([("s", 3), ("m", 4), ("l", 3)])
        na = {"s": random.randint(1, 6), "m": random.randint(4, 12), "l": random.randint(8, 20)}[size]
        self.en = EN[0] = P(.28)
        areas = random.sample([a for a in AREAS if a in EN_AREA] if self.en else AREAS, min(na, len(AREAS)))
        if P(.14):                                         # flera rum av samma sort
            g = c([["Sovrum 1", "Sovrum 2"], ["Sovrum 1", "Sovrum 2", "Sovrum 3"], ["Sovrum 1", "Sovrum 2", "Sovrum 3", "Sovrum 4"], ["Sovrum", "Stora sovrummet"], ["Stora sovrummet", "Lilla sovrummet"], ["Övre badrummet", "Nedre badrummet"], ["Övre hallen", "Nedre hallen"]] + ([["Barnrum 1", "Barnrum 2"], ["Badrum 1", "Badrum 2"], ["Kontor 1", "Kontor 2"]] if not self.en else []))
            areas = [a for a in areas if not any(w in a.lower() for w in ("sovrum", "badrum", "hall", "barnrum", "kontor") if any(w in x.lower() for x in g))] + g
        for _ in range(random.randint(0, max(1, na // 3)) if not self.en else 0):
            areas.append(cap(compound(noun())) + "rum" if P(.75) else f"{genitive(c(PEOPLE))} rum")
        for a in areas[:]:
            if P(.05) and not self.en and a.isalpha() and a not in ("Bilar", "Teknik", "Utomhus", "Ute", "Utanför", "Energi", "Hemma", "Övrigt"):
                areas.append(cap(c(["grov", "sommar", "mini", "stor", "fin", "gäst", "ute", "barn", "vinter", "bak", "sido", "extra", compound(noun())]) + a.lower()))
        if P(.15) and not self.en:
            areas = [a.replace("é", "e") for a in areas]
        self.areas = {a: () for a in dict.fromkeys(areas)}
        for a in self.areas:
            if P(.05) and not self.en:
                self.areas[a] = (c(AREAS),)
        al = [a for a in self.areas if a not in ("Bilar", "Energi", "Övrigt", "Teknik", "Hemma")] or list(self.areas)
        self.real = al
        self.floors = {}
        if P(.4):
            fl = random.sample([f for f in FLOORS if f in EN_FLOOR] if self.en else FLOORS, random.randint(1, 3))
            rooms = al[:]
            random.shuffle(rooms)
            for i, f in enumerate(fl):
                self.floors[f] = ((), tuple(rooms[i::len(fl)]))
        self.weather = P(.85)
        k = {"s": 1, "m": 2, "l": 4}[size]
        for a in al:
            for _ in range(W([(0, 2), (1, 4), (2, 3), (3, 1.5), (4, .6)])):
                self.light(a)
            if P(.25):
                self.switch(a)
            if P(.12):
                self.fan(a)
            if P(.2):
                self.covers(a)
            if P(.35):
                self.speaker(a)
            if P(.18):
                self.tv(a)
            if P(.3):
                self.climate_sensor(a)
            if P(.25):
                self.opening(a)
            if P(.12):
                self.motion(a)
        if P(.35) and len(al) > 2:                         # samma slags lampa i flera rum: rummet avgör vilken
            b = lampnoun()
            rs = random.sample(al, 2)
            near = [(x, y) for x in al for y in al if x != y and x.lower() in y.lower()]
            for a in (c(near) if near and P(.7) else rs):
                i = self.add(self.style(b, a) if P(.4) else c([f"{cap(b)} {a.lower()}", f"{cap(b)} {a.lower()}", f"{a} {b}"]), "light", a)
                if self.ents[i].name.lower().startswith("led") and P(.5):
                    self.ents[i].name = self.ents[i].name.replace("Ledl", "Led-l")
                self.m[i] += [definite(b), definite(b), b]
        for _ in range(random.randint(0, k)):
            self.light(None)
        for _ in range(random.randint(0, k + 1)):
            self.switch(c(al) if P(.7) else None)
        for _ in range(W([(0, 3), (1, 5), (2, 2), (3, 1)])):
            self.lock(c(al) if P(.8) else None)
        nv = W([(0, 3), (1, 6), (2, 1.6), (3, .3)])
        if nv > 1 and P(.7):                                # en per våning eller rum: platsen avgör vilken
            self.vacs(al, nv)
        else:
            for _ in range(nv):
                self.vac(c(al) if P(.8) else None)
        if P(.22):
            self.mower(c(al) if P(.8) else None)
        for _ in range(W([(0, 2), (1, 6), (2, 1), (4, 1)])):
            self.thermostat(c(al) if P(.8) else None)
        if P(.1):
            self.valve(c(al))
        if P(.25):
            self.water(al)
        for a in al:
            if P(.16):
                self.adj_dev(a)
            if P(.16):
                self.comp_dev(a)
        if P(.35):                                         # batteriet i ett lås, en ventil eller en givare
            pool = [i for i, e in enumerate(self.ents) if e.domain in ("lock", "valve", "climate", "cover", "binary_sensor") and self.m.get(i) and "kupé" not in e.name.lower()]
            for i in random.sample(pool, min(len(pool), random.randint(1, 3))):
                e, T = self.ents[i], [t for t in self.m[i] if not t.startswith("@")]
                j = self.add(f"{e.name} {c(['Batteri', 'Batterinivå', 'Batteri'])}", "sensor", e.area, "battery")
                t = c(T) + (f" {in_area(e.area)}" if e.area and P(.4) and e.area.lower() not in e.name.lower() else "")
                self.dev.append(("batteri", [(j, [f"hur mycket batteri har {t}", f"är batteriet i {t} lågt", f"hur mycket batteri är det kvar i {t}", f"vad har {t} för batterinivå", f"behöver {t} nytt batteri", f"är batteriet lågt i {t}", f"batterinivån i {t}"])]))
        if P(.6):
            for s in random.sample(SCENES, random.randint(1, 5)):
                self.named(s, "scene", None)
        if P(.5):
            for s in random.sample(SCRIPTS, random.randint(1, 3)):
                self.named(s, "script" if P(.7) else "automation", None)
        for _ in range(W([(0, 3), (1, 3), (2, 4), (3, .5)])):
            self.car(c(list(self.areas)) if P(.6) else None)
        for _ in range(W([(0, 3), (1, 3), (2, 2), (3, 1)])):
            self.appliance(c(al))
        if P(.15) and not self.en:
            i = self.add(c(["Innetemperatur", "Temperatur inne", "Inne temperatur", "Inomhustemperatur", "Temperatur inomhus"]), "sensor", c(al) if P(.7) else None, "temperature")
            self.dev.append(("inne", [(i, ["hur varmt är det inne", "hur varmt är det inomhus", "vad är det för temperatur inne", "hur många grader är det inne", "vad är innetemperaturen", "hur kallt är det inne", "temperaturen inomhus"])]))
        if P(.3):
            self.heatpump(c(al))
        if P(.5):
            self.energy()
        for l in random.sample(LISTS, W([(0, 1.5), (1, 5), (2, 2), (3, 1)])):
            self.todo(l)
        for _ in range({"s": random.randint(0, 3), "m": random.randint(0, 15), "l": random.randint(10, 70)}[size]):
            self.junk(c(al))
        if self.weather:
            self.add(W([("Väder", 4), ("Hemma", 1), ("SMHI Hem", 1), ("Forecast Home", 1)]), "weather", None)
        if P(.45):
            for p in random.sample(PEOPLE + ["Jane", "Mohammed", "Fatima", "Kevin", "Mamma", "Pappa", "Farmor", "Alex", "Robin", "Zlatan"], random.randint(1, 3)):
                i = self.add(p, "person", None)
                self.m[i] += [p.lower()]
        order = list(range(len(self.ents)))
        random.shuffle(order)
        order = order[:150]
        remap = {o: n for n, o in enumerate(order)}
        ents = [self.ents[o] for o in order]
        EN[0] = False
        for n, e in enumerate(ents):
            e.id = f"{e.domain}.e{n}"
        self.home = Home(ents, self.areas, self.floors)
        self.enc, self.tr = self.home, None
        if self.en:
            self.translate(ents, order)
        self.cand = {}                                  # ny enhetsindex -> kandidat
        for ci, cd in enumerate(self.home.cands):
            if cd.kind == "entity":
                for r in cd.refs:
                    self.cand[int(r.split(".e")[1])] = ci
        self.acand = {a: self.home.area_cand(a) for a in self.areas}
        self.fcand = {cd.refs[0]: i for i, cd in enumerate(self.home.cands) if cd.kind == "floor"}
        self.m = {remap[o]: list(dict.fromkeys(t.lower() for t in v)) for o, v in self.m.items() if o in remap}
        self.dev = [(d, [(remap[i], q) for i, q in v if i in remap]) for d, v in self.dev]
        self.numbered = {k: [(remap[i], j) for i, j in v if i in remap] for k, v in self.numbered.items()}
        self.index = defaultdict(set)
        for i, v in self.m.items():
            for t in v:
                self.index[t].add(self.cand[i])
        self.bydom = defaultdict(list)
        for i, e in enumerate(ents):
            if self.m.get(i):
                self.bydom[e.domain].append(i)
        self.e = ents
        self.vocab = {w for cd in self.home.cands for w in cd.words}

    def translate(self, ents, order):
        """Samma hem med engelska namn: det är det modellen ser. Omnämnandena är kvar på svenska."""
        self.tr = tr = Translator(self.areas, PEOPLE, random)
        ga, ge = P(.85), P(.85)
        ar = {a: tr.areas.get(a, a) if ga else a for a in self.areas}
        fl = {}
        for f, (al, rooms) in self.floors.items():
            n = c(EN_FLOOR[f]) if ga else f
            fl[n if n not in fl else f] = (al, tuple(ar[r] for r in rooms))
        used, out = {}, []
        for o, e in zip(order, ents):
            n = tr.name(e.name, e.area) if (ge and P(.93) or e.name in self.areas) else None
            if e.name in self.areas:
                n = ar[e.name]
            if n and used.get((n.lower(), e.domain), e.name) != e.name or not n:
                n = e.name
            used[(n.lower(), e.domain)] = e.name
            out.append(Entity(e.id, n, e.domain, ar.get(e.area, e.area), e.dclass, e.state, e.aliases, e.attrs))
            if n != e.name and self.m.get(o) and P(.3) and len(n.split()) <= 4 and not any(n.lower() == x.lower() for x in ar.values()):
                self.m[o].append(n.lower())
        h = Home(out, {ar[a]: v for a, v in self.areas.items()}, fl)
        if [x.kind for x in h.cands] == [x.kind for x in self.home.cands] and [x.refs for x in h.cands if x.kind == "entity"] == [x.refs for x in self.home.cands if x.kind == "entity"]:
            self.enc = h

    def add(self, name, dom, area, dc="", alias=()):
        if dom in ("sensor", "binary_sensor") and dc in ("monetary", "distance", "power", "enum", "timestamp", "plug", "battery_charging", "running", "connectivity") and P(.25):
            dc = ""
        if dom == "lock":
            dc = ""                                     # riktiga lås har ingen device_class
        if any(b in name.lower() for b in BANNED):
            name = "Enhet"
        self.ents.append(Entity("", name, dom, area, dc, None, tuple(alias)))
        return len(self.ents) - 1

    def named(self, name, dom, area, extra=()):
        i = self.add(name, dom, area)
        w = " ".join(name.lower().split())
        self.m[i] += [w, *extra]
        if dom in ("script", "automation"):
            self.m[i] += [w.replace("rutin", "rutinen")] if w.endswith("rutin") else [w]
        return i

    def style(self, base, area):
        """Enhetsnamn i vild variation: 'Taklampa kök', 'Kök taklampa', 'Köks taklampa', 'taklampa_kok' …"""
        A = area or ""
        a = A.lower()
        n = W([(cap(base), 5), (f"{cap(base)} {a}", 4 if A else 0), (f"{A} {base}", 3 if A else 0), (f"{cap(definite(base))}", 1),
               (f"{cap(definite(base))} {in_area(A) if A else ''}".strip(), .5), (f"{cap(compound(A.split()[-1]) if A else '')} {base}".strip(), .5),
               (f"{cap(base)} - {A}", .5 if A else 0), (f"{base}_{a}".replace(" ", "_").replace("å", "a").replace("ä", "a").replace("ö", "o"), .3 if A else 0)])
        return n

    def light(self, area):
        k = random.random()
        if k < .62:
            b = lampnoun()
            num = P(.15)
            nm = self.style(b, area)
            if num:
                nn = random.randint(2, 4)
                if P(.3) and b != "lampa":
                    i = self.add(nm, "light", area if P(.5) else None)
                    self.m[i] += [definite(b), definite(b), b]
                for j in range(1, nn + 1):
                    i = self.add(f"{nm} {j}" + (" Lampa" if P(.1) else ""), "light", area)
                    self.m[i] += [f"{b} {j}", f"{definite(b)} {j}", f"{b} nummer {j}", f"{b} {num_words(j)}", f"{definite(b)} {num_words(j)}"]
                    self.numbered.setdefault((b, area), []).append((i, j))
                    if b != "lampa":                              # "lamporna" är alltid rummets lampor, även när några heter Lampa 1 och Lampa 2
                        self.m[i] += [f"@pl {definite_plural(b)}", f"@pl {plural(b)}"]
                    self.m[i] += ([f"@pl båda {definite_plural(b)}"] * 2 if nn == 2 else [f"@pl alla {definite_plural(b)}"])
                return
            i = self.add(nm + (" Lampa" if P(.05) and "lampa" not in nm.lower() else ""), "light", area)
            self.m[i] += [definite(b)] * 1 + [nm.lower(), b]
            if area:
                h = compound(area.split()[-1])
                self.m[i] += [join(h, definite(b)) if P(.5) else f"{genitive(area_definite(area))} {b}"]
        elif k < .74:                                  # lampa döpt efter möbel eller plats: "Skrivbord", "Matbord"
            f = c(FURN) if P(.6) else noun()
            nm = self.style(f, area)
            i = self.add(nm, "light", area)
            d, h = definite(f), compound(f)
            self.m[i] += [d, nm.lower(), join(h, "lampan"), join(h, "belysningen"), f"lampan {c(['vid', 'på', 'över', 'i', 'under', 'bakom'])} {d}", f"{c(['vid', 'vid', 'över', 'bakom'])} {d}", f"ljuset {c(['vid', 'på', 'över'])} {d}"]
        elif k < .765 and area and not self.en:         # lampan heter som rummet: "Uterummet", "Köket tak"
            d = area_definite(area)
            i = self.add(cap(d) if P(.55) else f"{cap(d)} {c(['tak', 'fönster', 'vägg', 'bord', 'lampa'])}", "light", area)
            self.m[i] += [self.ents[i].name.lower()] if " " in self.ents[i].name else []
        elif k < .775 and not self.en and not {"baksidan", "framsidan", "uppfarten", "gaveln", "bryggan", "altanen", "uthuset", "infarten", "trappan", "grinden", "gården", "carporten", "loftet", "hörnan"} & {area_definite(x) for x in self.areas}:
            n = c(["baksidan", "framsidan", "uppfarten", "gaveln", "bryggan", "altanen", "infarten", "trappan", "gården", "loftet"])
            if not any(e.name.lower() == n for e in self.ents):
                i = self.add(cap(n), "light", area if P(.6) else None)
                self.m[i] += [n, f"på {n}" if n != "trappan" else "i trappan", f"på {n}" if n != "trappan" else "i trappan", f"lampan på {n}" if n != "trappan" else "lampan i trappan"]
        elif k < .79:                                  # flera lampor i en: "Spottar kök", "Fönsterlampor"
            b = c(["spotlight", "fönsterlampa", "sänglampa", "taklampa", "vägglampa", "takspot", "adventsljusstake", "ljusslinga"]) if not self.en else c(["fönsterlampa", "ljusslinga"])
            p, dp = (("spottar", "spottarna") if b == "spotlight" and P(.6) else (plural(b), definite_plural(b))) if not self.en else (b, definite_plural(b))
            i = self.add(self.style(p, area) if definite(p) else cap(p), "light", area)
            self.m[i] += [dp, dp, dp, p]
        elif k < .82:                                  # personens lampa: "Elsas sänglampa", "Olle säng"
            p, f = c(PEOPLE), c(["säng", "sänglampa", "lampa", "skrivbord", "nattlampa", "läslampa", "taklampa", "rum", "bord"])
            nm = f"{p if P(.4) else genitive(p)} {f}"
            i = self.add(nm, "light", area)
            g = genitive(p).lower()
            self.m[i] += [f"{g} {f}", nm.lower()] + ([] if "lampa" in f else [f"lampan vid {g} {f}", f"{g} {join(compound(f), 'lampa')}"])
        elif k < .9 and area:                          # vänster/höger
            b = c(["lampa", "taklampa", "vägglampa", "spotlight", "sänglampa", "sänglampa", "fönsterlampa"])
            bare, short = P(.45) or self.en, P(.5)
            for s, lng, df in random.sample([("v", "vänster", "vänstra"), ("h", "höger", "högra"), ("fram", "fram", "främre"), ("bak", "bak", "bakre"),
                                             ("övre", "övre", "övre"), ("nedre", "nedre", "nedre")], 2):
                i = self.add((f"{cap(b)} {lng}" if bare else f"{cap(b)} {area.lower()} {s if short else lng}") + (" Lampa" if P(.15) and not bare else ""), "light", area)
                self.m[i] += ([f"@pl {definite_plural(b)}"] if b != "lampa" else []) + [f"@pl båda {definite_plural(b)}", f"@pl båda {definite_plural(b)}", f"{lng} {b}"] + [f"{df} {definite(b)}", f"{definite(b)} till {lng}" if lng in ("vänster", "höger") else f"{df} {b}", f"{b} {area.lower()} {lng}"]
        else:
            b = c(LIGHT_BRAND) if P(.6) else pseudo()
            nm = b if P(.6) else f"{b} {area or c(PEOPLE)}"
            i = self.add(nm, "light", area)
            self.m[i] += [b.lower(), nm.lower()]
            if P(.05):
                self.ents[i].aliases = (cap(lampnoun()),)
                self.m[i] += [definite(self.ents[i].aliases[0])]

    def switch(self, area):
        b = c(pk(SWITCHES)) if P(.8) else noun()
        nm = self.style(b, area)
        if P(.15):
            nm += c([" Brytare", " Uttag", " Av/På", " Switch", " Plugg"])
        i = self.add(nm, "switch" if P(.88) else "input_boolean", area, "outlet" if P(.2) else "")
        self.m[i] += [definite(b), definite(b), nm.lower().replace("/", " "), b]

    def fan(self, area):
        b = c(pk(FANS))
        i = self.add(self.style(b, area), "fan", area)
        self.m[i] += [definite(b), b]

    def covers(self, area):
        b, dc = c(pk(COVERS))
        dcl = {"garage": "garage"}.get(dc, dc)
        nm = self.style(b, area)
        if P(.3):
            for j, s in enumerate(random.sample(["vänster", "höger", "mitten", "1", "2"], 2)):
                i = self.add(f"{nm} {s}", "cover", area, dcl)
                self.m[i] += [f"{b} {s}", f"{nm.lower()} {s}"] + ([f"{'vänstra' if s == 'vänster' else 'högra'} {definite(b)}"] if s in ("vänster", "höger") else [])
            return
        i = self.add(nm, "cover", area, dcl)
        self.m[i] += [definite(b), definite(b), nm.lower()]
        if area:
            self.m[i] += [join(compound(area.split()[-1]), definite(b))]

    def valve(self, area):
        b = c(["huvudventil", "vattenventil", "bevattningsventil", "gasventil", "avstängningsventil", "radiatorventil", "kranventil"])
        i = self.add(self.style(b, area), "valve", area)
        self.m[i] += [definite(b), b]

    def adj_dev(self, area):
        """'Smart gardin' -> 'den smarta gardinen'. Ibland två av samma sort, så att ordet framför avgör."""
        b, dom, dc = W(KINDS)
        ett = definite(b)[-1:] == "t"
        for (ob, nt, df), _ in random.sample(ADJN, 2) if P(.4) else [(W(ADJN), 0)]:
            nm = f"{cap(nt if ett else ob)} {b if P(.75) else b.upper() if b == 'tv' else cap(b)}"
            if any(e.name.lower().startswith(nm.lower()) for e in self.ents):
                continue
            i = self.add(nm + (f" {area.lower()}" if P(.2) else ""), dom, area, dc)
            d = definite(b)
            self.m[i] += [f"{'det' if ett else 'den'} {df} {d}"] * 3 + [f"{df} {d}"] * 2 + [nm.lower()] + ([d] if b not in ("lampa", "belysning") else [])

    def comp_dev(self, area):
        """'Sovrumsfläkt' -> 'sovrumsfläkten', 'fläkten i sovrummet'. 'Utomhushögtalare' -> 'utomhushögtalarna'."""
        b, dom, dc = W(KINDS)
        w = area.split()[-1]
        if not w.isalpha() or (area.split()[0].lower() in _HOS):
            return
        if self.en or P(.25):
            nm, j = f"{area} {b}", join(compound(w), b)
        else:
            j = join(compound(w), b)
            nm = cap(j)
        if any(e.name.lower() == nm.lower() for e in self.ents):
            return
        i = self.add(nm, dom, area, dc)
        if b == "högtalare" and area in ("Utomhus", "Ute"):
            self.m[i] += ["utehögtalarna", "högtalarna ute", "utehögtalaren"]
        self.m[i] += [definite(j)] * 3 + [definite_plural(j)] * 2 + [j] + ([definite(b)] * 2 if b not in ("lampa", "belysning") else [])

    def water(self, al):
        """Ventiler och bevattning."""
        ute = [a for a in al if a in OUTSIDE]
        for k in range(W([(1, 5), (2, 2.5), (3, 1)])):
            a = None if P(.2) else c(ute) if ute and P(.8) else c(al)
            sw = P(.25)
            b = c(["bevattning", "vattenspridare", "sprinkler", "droppbevattning"]) if sw else c(["ventil", "ventil", "vattenventil", "huvudventil", "bevattningsventil", "trädgårdsventil", "vattenspridarventil", "utekran", "vattenkran", "sprinkler", "bevattning"])
            i = self.add(self.style(b, a) if P(.7) else cap(b), "switch" if sw else "valve", a, "" if sw or P(.4) else "water")
            d = definite(b)
            self.m[i] += [d, d, b] + ([definite_plural(b)] if b == "vattenspridare" else []) + ([f"ventilen {in_area(a)}"] if a and "ventil" in b else []) + (["ventilen"] if "ventil" in b else [])

    def speaker(self, area):
        k = random.random()
        nm = area if k < .5 else (pseudo() if P(.4) else c(SPEAKER_BRAND)) if k < .85 else self.style(c(["högtalare", "stereo", "radio"]), area)
        i = self.add(nm, "media_player", area, "speaker" if P(.8) else "")
        if P(.4):
            self.add(nm, "media_player", None, "speaker")          # gruppdubbletter, som Google Cast gör
        if k >= .5:
            self.m[i] += [nm.lower()]
        if P(.08):
            i = self.add(c(GROUPS), "media_player", None, "speaker")
            self.m[i] += [self.ents[i].name.lower()] if self.ents[i].name not in ("Överallt", "Nedervåningen", "Hela huset", "Uppe", "Nere") else []

    def tv(self, area):
        nm = W([("TV", 4), (f"TV {area.lower()}", 2), (f"{area} TV", 2), ("LG webOS TV", 1), ("Samsung TV", 1), ("Android TV", .5), ("Bravia", .5)])
        i = self.add(nm, "media_player", area, "tv")
        self.m[i] += ["tvn", "tvn", "teven", "tv", "tv apparaten"]
        if P(.2):
            self.add(nm, "media_player", area, "speaker")

    def climate_sensor(self, area):
        self.add(W([(f"Termometer {area.lower()}", 3), (f"{area} temperatur", 4), (f"Temperatur {area.lower()}", 2), (f"Aqara {area} Temperature", 1)]), "sensor", area, "temperature")
        if P(.6):
            self.add(f"{area} luftfuktighet" if P(.7) else f"Fuktsensor {area.lower()}", "sensor", area, "humidity")
        if P(.1):
            self.add(f"{area} koldioxid", "sensor", area, "carbon_dioxide")

    def opening(self, area):
        a = area.lower()
        h = compound(area.split()[-1])
        if P(.55):
            i = self.add(W([(f"Fönster {a}", 4), (f"{area} fönster", 3), (f"{cap(join(h, 'fönster'))}", 2), (f"Fönstersensor {a} Öppning", 1.5), (f"Fönster {a} contact", 1)]),
                         "binary_sensor", area, c(["window", "opening", "window"]))
            self.m[i] += [f"fönstret {in_area(area)}", join(h, "fönstret"), f"{genitive(area_definite(area))} fönster"]
        else:
            i = self.add(W([(f"Dörr {a}", 3), (f"{area} dörr", 3), (f"{cap(join(h, 'dörr'))}", 2), (f"Dörrsensor {a} Öppning", 2), (f"{area} - {c(self.real).lower()}  Öppning", 1)]),
                         "binary_sensor", area, c(["door", "opening", "door"]))
            self.m[i] += [f"dörren {in_area(area)}", join(h, "dörren"), f"dörren till {area_definite(area)}"]
        if P(.2):
            self.add(f"{self.ents[i].name} Batteri", "sensor", area, "battery")

    def motion(self, area):
        i = self.add(W([(f"Rörelse {area.lower()}", 2), (f"{area} rörelsesensor", 3), (f"{area} rörelsesensor  Rörelse", 2), (f"{area} närvaro", 1), (f"Motion {area}", 1)]),
                     "binary_sensor", area, c(["motion", "occupancy", "motion"]))
        self.m[i] += [f"rörelsesensorn {in_area(area)}"]

    def lock(self, area):
        b = c(["ytterdörr", "altandörr", "förrådsdörr", "källardörr", "balkongdörr", "garagedörr", "entrédörr", "grind", "bakdörr", "sidodörr", "ytterdörr"])
        k = random.random()
        if k < .55:
            i = self.add(cap(b) if P(.7) else c([f"{cap(b)} lås", f"Lås {b}", f"Dörrlås {b}"]), "lock", area)
            self.m[i] += [definite(b), definite(b), b, f"låset {'på' if P(.7) else 'till'} {definite(b)}"]
        elif k < .75 and area:                         # låset heter som rummet
            i = self.add(area, "lock", area)
            self.m[i] += [area_definite(area), f"dörren {in_area(area)}", f"låset {in_area(area)}", f"dörren till {area_definite(area)}"]
        else:
            nm = c(["Yale Doorman", "Nimly Touch", "Nuki", "Id Lock", "Danalock", "Glue Lock", "Aqara U200", "Yale Linus", "Dörrlås", "Smartlås"])
            i = self.add(nm, "lock", area)
            self.m[i] += [nm.lower()] + ([f"dörren {in_area(area)}"] if area else [])
        self.ents[i].aliases = ()

    def vac(self, area):
        if P(.6):
            self.dev.append(("vac", [(len(self.ents), ["var är {VACD}", "var står {VACD}", "vad gör {VACD}", "är {VACD} hemma i dockan", "vart är {VACD}", "har {VACD} fastnat"])]))
        nm = c(VAC) if P(.65) else f"{pseudo()} {c(['S5', 'S7 Max', 'X10', 'L20', 'Pro', 'J7', 'Ultra', 'Q5'])}" if P(.7) else pseudo()
        i = self.add(nm, "vacuum", area)
        self.m[i] += [nm.lower()] + ([brand_def(nm.split()[0])] * 2 + ([nm.split()[0].lower()[:-3] + " " + nm.split()[0].lower()[-3:]] if len(nm.split()[0]) > 6 else []) if nm not in VAC else [])
        for s, d, dc in random.sample([("Städtid", "sensor", "duration"), ("Fel på robotdammsugaren", "sensor", "enum"), ("Total städtid", "sensor", "duration"),
                                       ("Städar", "binary_sensor", "running"), ("Batteri", "sensor", "battery")], random.randint(0, 4)):
            j = self.add(f"{nm} {s}", d, area, dc)
            if s == "Batteri":
                self.dev.append((nm, [(j, ["hur mycket batteri har {VACD}", "är {VACD} laddad", "batterinivån på {VACD}", "hur laddad är {VACD}"])]))
            if s in ("Städtid", "Total städtid"):
                self.dev.append((nm, [(j, ["hur länge har {VACD} städat", "hur lång tid har {VACD} städat", "städtiden på {VACD}", "hur lång tid tog städningen"] if s == "Städtid" else ["hur länge har {VACD} städat totalt", "total städtid på {VACD}"])]))
            if s == "Städar":
                self.dev.append((nm, [(j, ["städar {VACD}", "är {VACD} igång", "håller {VACD} på och städar"])]))

    def vacs(self, al, n):
        b = c(["dammsugare", "robotdammsugare", "dammsugare"])
        pl = [(f, (f"på {f.lower() if f[-1].isdigit() or f.endswith('en') else definite(f)}"), next((r for r in v[1]), None)) for f, v in self.floors.items()] if P(.6) else []
        if len(pl) < 2 and not self.floors and P(.4):        # döpta efter våning, fast hemmet inte har några våningar inlagda
            pl = [(f, f"på {definite(f)}", c(al) if P(.7) else None) for f in c([["Övervåning", "Nedervåning"], ["Övervåning", "Bottenvåning"], ["Övervåning", "Nedervåning", "Källarvåning"]])]
        pl = pl if len(pl) > 1 else [(a, in_area(a), a) for a in al]
        for a, inn, room in random.sample(pl, min(n, len(pl))):
            own = P(.7)
            i = self.add(W([(f"{cap(b)} {a.lower()}", 5), (f"{a} {b}", 1.5), (f"{cap(definite(b))} {a.lower()}", 1), (f"{c(['Roborock', 'Roomba', 'Dreame', 'Xiaomi', pseudo()])} {a.lower()}", 2)]) if own else c(VAC), "vacuum", room)
            if own or a == room:
                self.m[i] += [f"{definite(b)} {inn}", f"{definite(b)} {inn}", f"dammsugaren {inn}", f"roboten {inn}"]
                if own and a not in self.areas and a not in self.floors:
                    self.dev.append(("vac", [(i, [f"!vac_start dammsug {definite(a)}", f"!vac_start <dammsug> {inn}", f"!vac_start <städa> {definite(a)}"])]))
            self.m[i] += [self.ents[i].name.lower()]

    def mower(self, area):
        nm = W([(c(["Automower", "Husqvarna Automower", "Worx Landroid", "Gardena Sileno", "Mammotion Luba", "Navimow", "Husqvarna 430X", "Stiga", "Bosch Indego", "Landroid", "Sileno", "Luba 2", "Dreame A1"]), 5),
                (c(["Robotgräsklippare", "Gräsklippare", "Robotgräsklippare", "Klipparen", "Gräsklipparen", "Klippan", "Fåret", "Bettan", "Sture"]), 5), (pseudo(), 1.5)])
        i = self.add(nm, "lawn_mower", area)
        self.mow = i
        w = nm.lower()
        self.m[i] += ["gräsklipparen"] * 4 + ["robotgräsklipparen", "robotgräsklipparen", "klipparen", "robotklipparen", w] + ([brand_def(w)] if " " not in w and w[-1] != "n" else [])
        self.dev.append(("mow", [(i, ["var är {M}", "klipper {M}", "är {M} igång", "vad gör {M}", "är {M} hemma", "står {M} i laddstationen", "har {M} fastnat", "håller {M} på och klipper", "är {M} klar", "laddar {M}"])]))
        if P(.4):
            j = self.add(f"{nm} {c(['Batteri', 'Batterinivå', 'Battery'])}", "sensor", area, "battery")
            self.dev.append((nm, [(j, ["hur mycket batteri har {M}", "är {M} laddad", "batterinivån på {M}", "hur laddad är {M}"])]))

    def thermostat(self, area):
        b = c(["termostat", "värmepump", "element", "golvvärme", "luftvärmepump", "radiator", "bergvärme", "luftkonditionering", "ac"])
        if self.en and b in ("bergvärme", "ac"):
            b = "termostat"
        nm = self.style(b, area) if P(.75) else c(["NIBE F1245 Climate 1", "Daikin", "Tado", "Netatmo", "Sensibo", "Mitsubishi MSZ", "Nibe S735 Climate System 1"])
        i = self.add(nm, "climate", area)
        self.m[i] += [definite(b) if b not in ("ac", "bergvärme", "golvvärme") else {"ac": "acn", "bergvärme": "bergvärmen", "golvvärme": "golvvärmen"}[b]] if b in nm.lower() else [nm.lower()]

    def todo(self, l):
        i = self.add(l, "todo", None)
        w = l.lower()
        if w.startswith("att ") and w != "att göra":
            self.m[i] += [w, w + " listan", w + " listan"]
            return
        if w.endswith(("uppgifter", "sysslor", "läxor", "presenter", "böcker", "filmer", "planer", "varor")):
            b = w.replace("mina ", "")
            self.m[i] += [f"bland mina {b}", f"bland {b}", f"bland mina {b}", f"mina {b}"]
        if not w.endswith("lista") and P(.6):
            self.m[i] += c([[f"listan {w}"], [f"listan {w}", f"min {w} lista"], [f"min lista {w}", f"listan som heter {w}"], [f"{w} listan", f"min {w} lista"], [f"{w} listan", w]])
            if w != "att göra" and P(.7):
                return
        elif w.endswith("lista") and P(.4):
            self.m[i] += [f"min {w}", f"vår {w}"]
        d = {"att göra": "att göra listan", "todo": "todo listan", "ica": "ica listan", "veckohandling": "veckohandlingen"}.get(w, definite(w) if w.endswith("lista") else w)
        self.m[i] += [d, d, w]

    def car(self, area):
        fake = P(.5)
        n = pseudo() + (f" {c(['X', 'E', 'GT', 'iV', '4', '5', '40'])}" if P(.15) else "") if fake else c(CARS)
        words = " ".join(name_words(n))
        w = words.split()
        d = {"bilen": "bilen", "elbilen": "elbilen", "tesla": "teslan", "volvo": "volvon", "leaf": "leafen", "audi": "audin", "kia": "kian", "skoda": "skodan", "zoe": "zoen",
             "cupra": "cupran", "octavia": "octavian", "corsa": "corsan", "mustang": "mustangen", "bmw": "bmwn", "golf": "golfen", "mercedes": "mercedesen", "niro": "niron",
             **({words: brand_def(words)} if fake and " " not in words else {}), "ioniq": "ioniqen", "ariya": "ariyan", "karoq": "karoqen", "elroq": "elroqen", "leon": "leonen"}.get(words, W([(words, 1), (words + "n" if words[-1] in "aoeiuy" else words + "en", 2)]) if len(w) == 1 and words.isalpha() else words)
        D = [d, d, d, words] + (["bilen"] if P(.5) and not any("bilen" in x[0] for x in self.dev) else [])
        S0 = [
            (["Laddningsnivå (SOC)", "Batteriets laddningsnivå", "Batterinivå", "Batteri", "Battery level", "SOC", "Laddningsnivå"], "sensor", "battery",
             ["hur mycket batteri har {D}", "hur laddad är {D}", "hur mycket batteri är det kvar i {D}", "vad har {D} för batterinivå", "batterinivån på {D}", "hur mycket ström har {D} kvar", "hur mycket är {D} laddad",
              "hur många procent har {D}", "vad är laddningsnivån på {D}", "hur mycket laddning har {D}", "hur mycket är det kvar i batteriet på {D}", "har {D} mycket batteri kvar", "hur står det till med batteriet i {D}", "hur full är {D}"]),
            (["Beräknad återstående räckvidd", "Elektrisk räckvidd", "Räckvidd", "Range", "Återstående räckvidd", "Uppskattad räckvidd"], "sensor", "distance",
             ["hur långt kan jag köra med {D}", "vad har {D} för räckvidd", "hur långt räcker {D}", "räckvidden på {D}", "hur långt kommer jag med {D}", "hur många mil räcker {D}", "hur långt räcker batteriet i {D}", "hur många mil har {D} kvar",
              "hur långt kommer man med {D}", "hur många kilometer kan {D} köra"]),
            (["Laddning", "Laddar", "Laddningsstatus", "Charging"], "binary_sensor", "battery_charging",
             ["laddar {D}", "laddar {D} just nu", "är {D} på laddning", "håller {D} på att ladda", "står {D} på laddning"]),
            (["Stickkontakt", "Laddkabel", "Plug", "Kabel ansluten"], "binary_sensor", "plug",
             ["är {D} inkopplad", "sitter kabeln i {D}", "är laddkabeln i {D}", "är {D} ansluten till laddaren", "har jag kopplat in {D}", "sitter sladden i på {D}"]),
            (["Lås", "Dörrlås", "Låst", "Centrallås"], "lock" if P(.5) else "binary_sensor", "lock", ["är {D} låst", "har jag låst {D}", "är {D} olåst", "glömde jag låsa {D}", "är det låst på {D}"]),
            (["Dörrar", "Doors"], "binary_sensor", "door", ["är dörrarna på {D} stängda", "är någon dörr öppen på {D}", "är alla dörrar stängda på {D}", "är dörrarna stängda på {D}"]),
            (["Fönster", "Rutor", "Windows"], "binary_sensor", "window", ["är fönstren på {D} stängda", "är någon ruta nere på {D}", "är fönstren stängda i {D}"]),
            (["Bagagelucka", "Baklucka", "Trunk"], "binary_sensor", "opening", ["är bagageluckan på {D} öppen", "är bagageluckan stängd på {D}", "är bakluckan på {D} stängd"]),
            (["Motorhuv", "Hood"], "binary_sensor", "opening", ["är motorhuven på {D} stängd", "är huven öppen på {D}"]),
            (["Körsträcka", "Mätarställning", "Odometer"], "sensor", "distance", ["hur långt har {D} gått", "hur många mil har {D} gått", "vad står mätaren på i {D}", "mätarställningen på {D}", "hur många kilometer har {D} rullat"]),
            (["Tid till full laddning", "Laddning klar", "Klar med laddning"], "sensor", "timestamp", ["när är {D} fulladdad", "när är {D} färdigladdad", "hur lång tid tar det innan {D} är laddad", "när är {D} klar med laddningen", "hur länge till laddar {D}"]),
            (["Laddningseffekt", "Laddeffekt", "Charging power"], "sensor", "power", ["hur snabbt laddar {D}", "vilken effekt laddar {D} med", "med hur många kilowatt laddar {D}"]),
            (["Målladdningsnivå", "Laddgräns"], "sensor", "battery", ["vad är laddgränsen på {D}", "hur mycket ska {D} laddas till", "till hur många procent laddas {D}"]),
            (["Måltemperatur i kupén", "Kupétemperatur"], "sensor", "temperature", ["hur varmt är det i {D}", "vad är det för temperatur i {D}"]),
            (["Laddningstyp"], "sensor", "enum", []), (["Anslutning"], "binary_sensor", "connectivity", ["är {D} uppkopplad", "har {D} kontakt"]), (["Återstående tid för luftkonditionering"], "sensor", "timestamp", [])]
        v = []
        for sufs, dom, dc, q in S0:
            if P(.55 if len(q) > 4 else .4):
                i = self.add(f"{n} {c(sufs)}", dom, area, dc)
                v.append((i, [x.replace("{D}", c(D)) for x in random.sample(q, min(4, len(q)))]))
            elif q:                                      # uppgiften finns inte: modellen ska erkänna det
                self.nodev += [x.replace("{D}", c(D)) for x in random.sample(q, min(2, len(q)))]
        if P(.35):
            i = self.add(f"{n} {c(['Laddning', 'Ladda', 'Charge switch'])}", "switch", area)
            v.append((i, ["!on börja ladda {D}", "!on <starta> laddningen av {D}", "!off sluta ladda {D}", "!off <stoppa> laddningen av {D}", "!on <ladda> {D}", "!off <avbryt> laddningen på {D}"]))
            v[-1] = (i, [x.replace("{D}", c(D)) for x in v[-1][1]])
        if P(.45):
            i = self.add(f"{n} {c(['Luftkonditionering', 'Klimat', 'Kupévärme', 'Climate', 'Klimatanläggning'])}", "climate", area)
            x = c(D)
            v.append((i, [t.replace("{D}", x) for t in ("!on <värm> upp {D}", "!on <starta> värmen i {D}", "!on <sätt> på luftkonditioneringen i {D}", "!off <stäng> av värmen i {D}", "!on <slå> på klimatanläggningen i {D}", "!on <starta> kupévärmen i {D}", "!off <stäng> av klimatet i {D}", "!on <förbered> {D}")]))
            v.append((i, [t.replace("{D}", x) for t in ("!set värmen i {D}", "!set luftkonditioneringen i {D}", "!set temperaturen i {D}", "!set klimatanläggningen i {D}")]))
        self.dev.append((n, v))

    def appliance(self, area):
        n = c(APPL)
        d = definite(n) if not n.endswith("en") else n.lower()
        pre = f"{pseudo()} " if P(.15) else ""
        short = {"tvättmaskinen": ["tvätten", "tvättmaskinen", "tvättmaskin"], "torktumlaren": ["torktumlaren", "torken", "tumlaren"], "diskmaskinen": ["diskmaskinen", "disken", "diskmaskinen"], "kylskåpet": ["kylskåpet", "kylen"], "frysen": ["frysen"]}.get(d, [d])
        S0 = [(["Driftstatus", "Status", "Maskinstatus", "Programstatus", "Operation state", "Läge"], "sensor", "enum",
               ["är {D} klar", "är {D} färdig", "är {D} igång", "hur går det för {D}", "vad gör {D}", "går {D} fortfarande", "är {D} klar än", "vad är statusen på {D}"]),
              (["Sluttid", "Programmets sluttid", "Klar klockan", "Finish time", "Återstående tid"], "sensor", "timestamp",
               ["när är {D} klar", "när blir {D} färdig", "hur lång tid har {D} kvar", "hur länge till går {D}", "hur mycket tid är kvar på {D}", "vilken tid är {D} klar"]),
              (["Dörr", "Lucka", "Door"], "sensor" if P(.5) else "binary_sensor", "enum" if P(.5) else "door", ["är {F} öppen", "är luckan till {F} stängd", "är luckan på {F} öppen", "står {F} öppen", "är dörren till {F} öppen"]),
              (["Programmets framsteg", "Progress"], "sensor", "", ["hur långt har {D} kommit", "hur många procent är {D} klar"]),
              (["Effekt", "Power"], "sensor", "power", ["hur mycket ström drar {F}", "vad drar {F} för effekt", "hur mycket el drar {F}"]),
              (["Temperatur"], "sensor", "temperature", ["hur kallt är det i {F}", "hur varmt är det i {F}", "vilken temperatur är det i {F}"]),
              (["Aktivt program", "Program"], "select", "", []), (["Fjärrstart"], "binary_sensor", "", []), (["Intensivzon"], "switch", "", []), (["Barnlås"], "switch", "", []), (["Tyst läge vid behov", "Tyst läge"], "switch", "", []), (["Glansgivande torkning", "Bubbelblötläggning", "Eco"], "switch", "", []), (["Fel", "Anslutning"], "binary_sensor", "problem", [])]
        v = []
        for sufs, dom, dc, q in S0:
            if P(.45):
                i = self.add(f"{pre}{n} {c(sufs)}", dom, area, dc)
                v.append((i, [x.replace("{D}", c(short)).replace("{F}", d) for x in random.sample(q, min(4, len(q)))]))
            elif q and P(.6):
                self.nodev += [x.replace("{D}", c(short)).replace("{F}", d) for x in random.sample(q, 1)]
        if P(.55):
            i = self.add(f"{pre}{n}{c([' Av/På', '', ' Brytare', ' Ström'])}", "switch", area)
            v.append((i, [f"!on <starta> {d}", f"!off <stäng> av {d}", f"!on <sätt> på {d}", f"!off <stoppa> {d}", f"!on <sätt> igång {d}"]))
        self.dev.append((n, v))

    def energy(self):
        T = [(["Elpris", "Nordpool Elpris", "Tibber Elpris", "Aktuellt elpris", "Nordpool kWh SE3", "Tibber Pulse Hemma Elpris", "Electricity price"], "sensor", "monetary",
              ["vad är elpriset", "vad kostar elen", "vad kostar strömmen just nu", "hur mycket kostar elen nu", "är elen dyr nu", "vad är elpriset just nu", "vad ligger elpriset på", "är det billig el nu", "vad är det för elpris"]),
             (["Elmätare Effekt", "Tibber Pulse Effekt", "Total effekt", "Elförbrukning", "P1 Power"], "sensor", "power",
              ["hur mycket el använder vi just nu", "hur mycket ström drar huset", "vad drar vi för effekt", "hur hög är elförbrukningen", "hur mycket el drar vi", "vad är elförbrukningen just nu"]),
             (["Solceller Effekt", "Solpaneler produktion", "Växelriktare effekt", "Solceller"], "sensor", "power",
              ["hur mycket producerar solcellerna", "hur mycket sol får vi in", "vad ger solcellerna just nu", "hur mycket el gör solpanelerna", "producerar solcellerna något"]),
             (["Hembatteri Laddningsnivå", "Hembatteri SOC", "Batterilager nivå", "Husbatteri Laddningsnivå (SOC)"], "sensor", "battery",
              ["hur mycket är hembatteriet laddat", "hur mycket är kvar i hembatteriet", "hur laddat är husbatteriet", "vad har hembatteriet för laddning", "hur mycket el finns i hembatteriet", "hur fullt är hembatteriet"]),
             (["Varmvatten temperatur", "Varmvattenberedare temp", "VP Varmvatten topp", "Varmvatten tanktemp"], "sensor", "temperature",
              ["hur varmt är varmvattnet", "vad är det för temperatur på varmvattnet", "vad är varmvattentemperaturen", "är varmvattnet varmt", "hur många grader är varmvattnet", "finns det varmvatten"]),
             (["Pool temperatur", "Badtunna temp", "Pooltemp"], "sensor", "temperature", ["hur varmt är det i poolen", "vad är det för temperatur i poolen", "är poolen varm", "hur varmt är vattnet i poolen"]),
             (["Utetemperatur", "Utomhustemperatur", "Temperatur ute", "Utegivare"], "sensor", "temperature", ["vad är utetemperaturen", "vad är utomhustemperaturen", "vad visar utegivaren", "hur är status på utomhustemperaturen", "vad säger utetemperaturen", "berätta vad utomhustemperaturen är"]),
             (["Framledning temp", "Värmesystem Framledning"], "sensor", "temperature", ["vad är framledningstemperaturen", "hur varm är framledningen", "vilken temperatur är det på framledningen"]),
             (["Brandvarnare", "Rökdetektor", "Brandvarnare hall"], "binary_sensor", "smoke", ["larmar brandvarnaren", "är det rök", "har brandvarnaren gått", "är brandvarnaren okej", "brinner det"]),
             (["Brandvarnare Batteri", "Rökdetektor batteri"], "sensor", "battery", ["hur mycket batteri har brandvarnaren", "är det batteri i brandvarnaren", "behöver brandvarnaren nytt batteri"]),
             (["Läckagesensor", "Vattenlarm", "Fuktvarnare"], "binary_sensor", "moisture", ["läcker det någonstans", "är det vatten på golvet", "larmar vattenlarmet", "har vi någon vattenläcka"]),
             (["Brevlåda", "Postlåda"], "binary_sensor", "opening", ["har posten kommit", "har vi fått post", "ligger det något i brevlådan"]),
             (["iPhone Batterinivå", "Pixel 8 Battery level", "Mobil batteri", "Samsung Galaxy Battery level"], "sensor", "battery", None)]
        v = []
        for names, dom, dc, q in random.sample(T, random.randint(2, 8)):
            nm = c(names)
            full = f"{pseudo()} {c([cap(noun()), pseudo(), 'Pulse', 'Home'])} {nm}" if q and P(.35) else f"{pseudo()} {nm}" if q and P(.2) else nm
            i = self.add(full, dom, c(self.real) if P(.4) else None, dc)
            if q is None:
                w = {"iPhone": "iphone", "Pixel": "pixel", "Mobil": "mobil", "Samsung": "samsung"}[nm.split()[0]]
                q = [f"hur mycket batteri har min {w}", f"hur mycket batteri är det i {w}en", f"batterinivån på min {w}", f"vad har min {w} för batterinivå", f"är min {w} laddad"]
            v.append((i, q))
        self.dev.append(("energi", v))

    def heatpump(self, area):
        """Maskin med tekniska namn: '{märke} Värmepump 1 Status (62017)'."""
        pre = f"{c([pseudo(), pseudo(), 'NIBE', 'IVT', 'Thermia', 'CTC', 'Bosch'])} {c([pseudo(), 'F' + str(random.randint(1100, 2300)), 'i' + str(random.randint(200, 999)), 'S735', ''])}".strip()
        T = [(["Värmepump 1 Status", "Status", "Värmesystem 1 Status", "Kompressor status"], "enum", ["hur mår värmepumpen", "vad gör värmepumpen", "är värmepumpen igång", "status på värmepumpen", "vad är statusen på värmepumpen", "går värmepumpen", "hur går det för värmepumpen", "jobbar värmepumpen"]),
             (["Varmvatten tanktemp", "Varmvatten Varmvatten temp", "Varmvatten topp", "Tank övre temp"], "temperature", ["hur varmt är varmvattnet", "hur varmt är vattnet i varmvattenberedaren", "hur varmt är det i beredaren", "vad är varmvattentemperaturen", "vad är det för temperatur på varmvattnet", "finns det varmvatten", "räcker varmvattnet"]),
             (["Värmesystem 1 Framledning temp", "Framledning", "Värmebärare fram"], "temperature", ["vad är framledningstemperaturen", "hur varm är framledningen", "vad är framledningen"]),
             (["Värmesystem 1 Returledning", "Returledning temp"], "temperature", ["vad är returtemperaturen", "hur varm är returledningen"]),
             (["Allmänt Utetemperatur"], "temperature", []), (["Värmepump 1 Drifttid/24h", "Drifttid"], "duration", ["hur länge har värmepumpen gått", "vad är drifttiden på värmepumpen"]), (["Spetsvärme Eleffekt kW", "Elpatron effekt"], "power", ["går elpatronen", "hur mycket drar elpatronen", "är elpatronen igång"]),
             (["Värmepump 1 VP in", "Värmepump 1 VP ut", "Värmepump 1 RPS", "Värmepump 1 Laddpump", "Värmepump 1 Mjukvaruversion", "Allmänt Radiatorvatten temp"], "temperature", []), (["Spetsvärme Ström L1", "Spetsvärme Ström L2"], "", [])]
        v = []
        for sf, dc, q in T:
            for nm in (random.sample(sf, min(2, len(sf))) if not q else [c(sf)]):
                if P(.7):
                    i = self.add(f"{pre} {nm}" + (f" ({random.randint(61000, 62999)})" if P(.5) else ""), "sensor", area, dc)
                    if q:
                        v.append((i, q))
        self.dev.append(("värmepump", v))

    def junk(self, area):
        h = "%06X" % random.randrange(1 << 24)
        self.add(f"{c(JUNKDEV).format(h=h)} {c(JUNK)}" + (f" ({random.randint(60000, 63000)})" if P(.3) else ""), W([("sensor", 6), ("binary_sensor", 3), ("switch", 1.2), ("number", 1), ("select", 1), ("button", 1)]),
                 area if P(.7) else None, W([("", 4), ("power", 1), ("connectivity", 1), ("enum", 1), ("temperature", .7), ("energy", .7), ("problem", .5)]))


# ------------------------------------------------------------------------------------------ fraser
class Clause:
    def __init__(self, text, labels):
        self.text, self.labels = text, labels              # labels: lista av ramar (listor)


def gen_dur(t):
    """'30 sekunder' -> '30 sekunders'"""
    return re.sub(r"(sekunder|minuter|timmar|timme|minut|kvart)( \d+⟧)?$", lambda m: m[1] + "s" + (m[2] or ""), t)


class G:
    """Skapar ett yttrande för ett hem."""

    def __init__(self, hm: H, here=None):
        self.h, self.here, self.n = hm, here, 0

    def inn(self, a):
        """'i köket', ibland en synonym som bara passar ett rum i det här hemmet."""
        if a in _SYN and P(.45):
            t = c(_SYN[a])
            w = t.split()[-1]
            if not any(w == area_definite(x).split()[-1] or w in x.lower().split() for x in [*self.h.areas, *self.h.floors] if x != a) and sum(any(w in y.split() for y in _SYN.get(x, [])) for x in [*self.h.areas, *self.h.floors]) == 1:
                return t
        if a.endswith(" rum") and a.split()[0].lower() in _HOS and P(.35):
            return c(["hos", "hos", "inne hos"]) + " " + _HOS[a.split()[0].lower()]
        if self.h.en and P(.05):
            return f"i {self.h.tr.areas.get(a, a).lower()}"
        if a in self.h.floors:
            return f"på {a.lower() if a[-1].isdigit() or a.endswith('en') else definite(a)}"
        return in_area(a)

    def df(self, a):
        t = self.inn(a)
        return area_definite(a) if "hos " in t else t.split(" ", 1)[1] if t.startswith(("i ", "på ")) else t if t in ("ute", "utomhus") else area_definite(a)

    # -- markeringar
    def mark(self, s):
        self.n += 1
        return f"⟦{self.n} {s} {self.n}⟧", ("S", self.n)

    def num(self, v, words=None):
        self.n += 1
        words = P(.45) if words is None else words
        t = num_words(v) if words else (str(v).replace(".", ",") if v != int(v) else str(int(v)))
        return f"⟦{self.n} {t} {self.n}⟧", ("N", self.n)

    # -- mål
    def ent(self, doms, want=None, area_ok=True, pl=True):
        """Omnämnande av en enhet som bara kan betyda en sak i det här hemmet (eller i rummet man står i)."""
        pool = [i for d in doms for i in self.h.bydom.get(d, []) if want is None or want(self.h.e[i])]
        for _ in range(6):
            if not pool:
                return None
            i = c(pool)
            e, ci = self.h.e[i], self.h.cand[i]
            t = c(self.h.m[i])
            if t.startswith("@pl "):
                if not pl:
                    continue
                cs = {x for x in self.h.index[t] if self.h.home.cands[x].area == e.area}
                if not cs:
                    continue
                txt = t[4:] + (f" {in_area(e.area)}" if e.area and (P(.5) or len(cs) != len(self.h.index[t])) else "")
                return txt, sorted(("C", x) for x in cs)
            same = self.h.index[t]
            if "lampan" == t or t in ("lampa", "ljuset", "belysningen"):
                if not e.area:
                    continue
                return None
            inn = f"{t} {in_area(e.area)}" if e.area else None
            if len(same) == 1:
                has_area = e.area and any(w in t for w in e.area.lower().split())
                if inn and area_ok and not has_area and P(.35):
                    return inn, [("C", ci)]
                return t, [("C", ci)]
            here = [x for x in same if self.h.home.cands[x].area == self.here]
            if self.here and len(here) == 1 and P(.6):
                return t, [("C", here[0])]
            if inn and area_ok and len([x for x in same if self.h.home.cands[x].area == e.area]) == 1:
                return inn, [("C", ci)]
        return None

    def area(self):
        a = c(self.h.real)
        return a, ("C", self.h.acand[a])

    def place(self, prep=True):
        """Rum, flera rum eller våning -> (text, etikett)."""
        if self.h.floors and P(.18):
            f = c(list(self.h.floors))
            return self.inn(f) if prep else self.df(f), [("C", self.h.fcand[f])]
        a, l = self.area()
        if P(.12) and len(self.h.real) > 2:
            o = random.sample([x for x in self.h.real if x != a], min(W([(1, 5), (2, 1)]), len(self.h.real) - 1))
            names = [a, *o]
            f = self.inn if prep else self.df
            parts = [f(names[0])] + [(f(x) if P(.55) else self.df(x)) for x in names[1:]]
            t = ", ".join(parts[:-1]) + " och " + parts[-1]
            return ("både " if P(.12) and len(parts) == 2 else "") + t, [("C", self.h.acand[x]) for x in names]
        return self.inn(a) if prep else self.df(a), [l]

    def lights(self, home_ok=True):
        """Ljus på rumsnivå."""
        r = random.random()
        g = W([("lampan", 3), ("lamporna", 4), ("ljuset", 3), ("belysningen", 2.5), ("lyset", 1), ("ljus", .6), ("alla lampor", 1.5), ("allt ljus", .6), ("lampor", .5), ("alla lamporna", .4), ("allt", .8),
               ("lite ljus", .5), ("samtliga lampor", .1), ("all belysning", .4), ("takljuset", .1), ("lampa", .15), ("ljusen", .3)])
        if r < .14 and home_ok:
            t = W([("överallt", 2), ("i hela huset", 2), ("alla lampor i huset", 2), ("alla lampor", 4), ("allt", 2.5), ("i hela lägenheten", .7), ("alla lampor i hela huset", 1), ("samtliga lampor", .3), ("allt ljus", 1.2),
                   ("hela huset", 1.2), ("alla ljus", .7), ("i alla rum", .7), ("all belysning", .8), ("lamporna överallt", .5), ("i varje rum", .2), ("ljuset i hela huset", .7), ("alla lampor hemma", .3), ("alla lamporna", .6), ("i huset", .5)])
            return t, ["home", "d:light"]
        if r < .26:
            t = W([("här", 2), ("här inne", 1.5), ("lampan", 2), ("ljuset", 2), ("lamporna", 2), ("belysningen", 1.5), ("", 1.5), ("i rummet", .7), ("i det här rummet", .4), ("lampan här", .6), ("ljuset här inne", .6), ("lamporna här", .6), ("lyset", .8), ("lite ljus", .4), ("där jag är", .1)])
            return t, ["d:light"]
        if r < .34:
            a, l = self.area()
            h = compound(a.split()[-1])
            if self.h.floors and P(.15):
                fl = c(list(self.h.floors))
                return f"{genitive(self.df(fl))} {c(['lampor', 'belysning', 'lampor', 'ljus'])}", [("C", self.h.fcand[fl]), "d:light"]
            t = W([(join(h, "belysningen"), 2), (join(h, "lamporna"), 2), (join(h, "ljuset"), 1), (join(h, "lampan"), 1.5), (f"{genitive(area_definite(a))} {c(['lampor', 'belysning', 'lampa'])}", 1)])
            if t in self.h.index:
                return f"{g} {in_area(a)}", [l, "d:light"]
            return t, [l, "d:light"]
        if r < .56:
            t, l = self.place(True)
            return t, l + ["d:light"]
        if r < .66:
            t, l = self.place(False)
            if t in self.h.index:
                return f"{g} {self.place_text(l)}", l + ["d:light"]
            return t, l + ["d:light"]
        t, l = self.place(True)
        return f"{g} {t}", l + ["d:light"]

    def place_text(self, l):
        out = []
        for _, ci in l:
            cd = self.h.home.cands[ci]
            out.append(in_area(cd.refs[0]) if cd.kind == "area" else "på " + definite(cd.refs[0]))
        return " och ".join(out)

    def pair(self):
        """'golvlampa 2 och 3'"""
        v = [(k, x) for k, x in self.h.numbered.items() if len(x) > 1 and sum(q[0] == k[0] for q in self.h.numbered) == 1]
        if not v:
            return None
        (b, _), x = c(v)
        (i, a), (j, d) = sorted(random.sample(x, 2), key=lambda q: q[1])
        w = num_words if P(.5) else str
        return c([f"{b} {w(a)} och {w(d)}", f"{b} {w(a)} och {w(d)}", f"{b} {w(a)} och {b} {w(d)}", f"{definite_plural(b)} {w(a)} och {w(d)}"]), [("C", self.h.cand[i]), ("C", self.h.cand[j])]

    def which(self, w, l):
        """"Termostaten" kan vara en viss enhet eller bara ett slag. I samma läge alltid samma svar: en enda (i rummet) pekas ut, annars bara slaget."""
        n = self.h.index.get(w)
        if not n:
            return l
        at = lambda a: [x for x in n if self.h.home.cands[x].area == a]
        if l:
            a = self.h.home.cands[l[0][1]] if len(l) == 1 and isinstance(l[0], tuple) else None
            one = at(a.refs[0]) if a and a.kind == "area" else []
            return [("C", one[0])] if len(one) == 1 else None
        one = list(n) if len(n) == 1 else at(self.here) if self.here else []
        return [("C", one[0])] if len(one) == 1 else []

    def fan1(self, l):
        """"Fläkten": den som heter så, annars den enda som finns (i rummet)."""
        L = self.which("fläkten", l)
        if L is None or L and L != l:
            return L
        f = [x for x in self.h.e if x.domain == "fan"]
        a = self.h.home.cands[l[0][1]] if len(l) == 1 else None
        near = [x for x in f if x.area == (a.refs[0] if a and a.kind == "area" else self.here if not l else None)]
        one = f if len(f) == 1 and not l else near
        return [("C", self.h.cand[self.h.e.index(one[0])])] if len(one) == 1 else l

    def alike(self):
        """'Alla sovrum', 'sovrumslamporna på övervåningen': flera rum av samma sort."""
        g = defaultdict(list)
        for a in self.h.real:
            m = re.search(r"(sovrum|badrum|barnrum|hall|kontor)(?:met|en|et)?(?: \d+)?$", a.lower())
            if m:
                g[m[1]].append(a)
        g = [(k, v) for k, v in g.items() if len(v) > 1]
        if not g:
            return None
        k, v = c(g)
        fl = ""
        if self.h.floors and P(.5):
            f = c(list(self.h.floors))
            inne = [a for a in v if a in self.h.floors[f][1]]
            if inne:
                v, fl = inne, " " + self.inn(f)
        d = {"hall": "hallarna", "kontor": "kontoren"}.get(k, k + "men")
        pl = "hallar" if k == "hall" else k
        i = in_area(cap(k)).split()[0]
        h = compound(k)
        t = c([f"alla lampor {i} {d}", f"lamporna {i} {d}", f"{i} alla {pl}", f"{i} {d}", f"ljuset {i} {d}", f"ljuset {i} alla {pl}", join(h, "lamporna"), "alla " + join(h, "lampor"), join(h, "belysningen"), f"alla {pl}", f"lamporna {i} alla {pl}"])
        if t in self.h.index:
            return None
        return t + fl, [("C", self.h.acand[a]) for a in v] + ["d:light"]

    def light_target(self, ent=.5, home_ok=True):
        if P(.25) and (e := self.alike()):
            return e
        if self.h.numbered and P(.06) and (e := self.pair()):
            return e
        if P(ent):
            e = self.ent(["light"])
            if e and P(.13):
                f = self.ent(["light"])
                if f and f[1] != e[1] and not set(f[1]) & set(e[1]):
                    g = self.ent(["light"]) if P(.3) else None
                    if g and not set(g[1]) & set(e[1] + f[1]):
                        return f"{e[0]}, {f[0]} och {g[0]}", e[1] + f[1] + g[1]
                    return f"{e[0]} och {f[0]}", e[1] + f[1]
            if e:
                return e
        return self.lights(home_ok)

    # -- satser per avsikt. <verb> böjs senare
    def onoff(self):
        on = P(.5)
        i = "on" if on else "off"
        r = random.random()
        if r < .72:
            t, l = self.light_target()
            if on:
                v = W([("<tänd> {T}", 6), ("<slå> på {T}", 2), ("<sätt> på {T}", 2), ("<tänd> upp {T}", .4), ("<knäpp> på {T}", .3), ("<starta> {T}", .3), ("jag vill ha {T} tänd", .1), ("<fixa> {T}", .1), ("<tänn> {T}", .15), ("<upplys> {T}", .02)])
                if "d:light" in l and t.startswith(LOC) and P(.3):
                    v = c(["jag vill ha ljus {T}", "<fixa> lite ljus {T}", "det behövs ljus {T}", "vi behöver lite ljus {T}", "<tänd> lite {T}", "vi kan ha tänt {T}", "jag vill ha tänt {T}", "kan man få lite ljus {T}", "<slå> på ljuset {T}", "det ska vara tänt {T}", "ljus {T}", "det är mörkt {T} <tänd>"])
                elif t.startswith(LOC) and "<starta>" in v:
                    v = "<tänd> {T}"
            else:
                v = W([("<släck> {T}", 6), ("<släck> ner {T}", .6), ("<stäng> av {T}", 2.5), ("<slå> av {T}", 1.5), ("<släk> {T}", .15), ("<knäpp> av {T}", .1)])
                if "d:light" in l and t.startswith(LOC) and P(.15):
                    v = c(["<släck> ljuset {T}", "jag vill ha släckt {T}", "det ska vara släckt {T}", "vi behöver inte ha tänt {T}", "jag vill ha det helt mörkt {T}", "det ska vara mörkt {T}", "jag vill ha mörkt {T}", "gör det helt mörkt {T}", "<släck> efter mig {T}", "<släck> efter dig {T}", "<se till att det är släckt> {T}", "jag är klar {T} så <släck>", "vi är klara {T} nu så <släck>"])
                    v = v.replace("<se till att det är släckt>", "se till att det är släckt")
            if v.startswith("<släck>") and t == "allt" and l == ["home", "d:light"]:
                pass
            elif not on and "allt" in t.split() and "<stäng> av" in v and "ljus" not in t:
                l = [x if x != "d:light" else "d:all" for x in l]
            if t == "allt" and on:
                t = "alla lampor"
            if P(.05) and t and not t.startswith(LOC) and t not in ("allt", "här", "här inne", "överallt"):
                v = "{T} " + ("på" if on else "av")
            return Clause(v.format(T=t), [[i, *l]])
        if r < .92:
            doms = W([(["switch", "input_boolean"], 6), (["media_player"], 4), (["fan"], 2), (["climate"], 1.5)])
            want = (lambda e: e.dclass == "tv") if doms == ["media_player"] and P(.85) else None
            if doms == ["fan"] and P(.4) or not (e := self.ent(doms, want)):
                if any(x.domain == "fan" for x in self.h.e):
                    t, l = self.place() if P(.45) else c([("", []), ("här", []), ("", []), ("", []), ("i hela huset", ["home"])])
                    g = "fläkten" if not l and P(.6) else c(["fläkten", "fläktarna", "alla fläktar", "ventilationen"])
                    if g == "fläkten" and l != ["home"]:
                        if (l := self.fan1(l)) is None:
                            return None
                        if l and self.h.home.cands[l[0][1]].kind == "entity":
                            return Clause((c(["<starta> {G} {T}", "<slå> på {G} {T}", "<sätt> på {G} {T}"]) if on else c(["<stäng> av {G} {T}", "<slå> av {G} {T}", "<stoppa> {G} {T}"])).format(G=g, T=t), [[i, *l]])
                    elif self.h.index.get(g):
                        g = "alla fläktar"
                    return Clause((c(["<starta> {G} {T}", "<slå> på {G} {T}", "<sätt> på {G} {T}"]) if on else c(["<stäng> av {G} {T}", "<slå> av {G} {T}", "<stoppa> {G} {T}"])).format(G=g, T=t), [[i, *l, "d:fan"]])
                return None
            t, l = e
            v = W([("<sätt> på {T}", 4), ("<slå> på {T}", 3), ("<starta> {T}", 3), ("<sätt> igång {T}", 1), ("<dra> igång {T}", .6), ("<aktivera> {T}", .4), ("<koppla> på {T}", .3)]) if on else W([("<stäng> av {T}", 6), ("<slå> av {T}", 3), ("<stoppa> {T}", 1), ("<släck> {T}", .4), ("<koppla> av {T}", .3), ("<stäng> ner {T}", .3)])
            return Clause(v.format(T=t), [[i, *l]])
        if r < .985:
            e = self.ent(["scene", "script", "automation"], pl=False)
            if not e:
                return None
            v = W([("<kör> {T}", 4), ("<aktivera> {T}", 4), ("<starta> {T}", 3), ("<sätt> på {T}", 2), ("<aktivera> scenen {T}", 1), ("<kör> scriptet {T}", .3), ("<kör> igång {T}", .5), ("<trigga> {T}", .3), ("<sätt> igång {T}", .4)])
            return Clause(v.format(T=e[0]), [["on", *e[1]]])
        e = self.ent(["light", "switch"])
        return Clause(c(["<ändra> läge på {T}", "växla {T}"]).format(T=e[0]), [["toggle", *e[1]]]) if e else None

    def state(self):
        """Påståenden som egentligen är önskemål: 'det är mörkt i köket', 'det är varmt här'. Och frågorna de liknar."""
        t, l = W([(self.place(), 6), (("", []), 1.5), (("här", []), 2), (("här inne", []), 1.5)])
        deg = lambda w: c([w, w, w, f"för {w}", f"för {w}", f"lite {w}", f"väldigt {w}", f"jätte{w}", f"så {w}", f"rätt {w}", f"ganska {w}", f"alldeles för {w}", f"lite för {w}", f"otroligt {w}", f"riktigt {w}", f"extremt {w}", f"super{w}"])
        say = lambda w: c([f"det är {deg(w)} {t}"] * 6 + [f"oj vad {w} det är {t}", f"vad {w} det är {t}", f"nu är det {deg(w)} {t}", f"jag tycker det är {deg(w)} {t}", f"det känns {deg(w)} {t}", f"fy vad {w} det är {t}", f"{t} är det {deg(w)}" if t else f"det är {deg(w)}"])
        r = random.random()
        if r < .4:
            up = P(.5)
            x = say(c(["mörkt", "mörkt", "mörkt", "dunkelt", "skumt"]) if up else c(["ljust", "ljust", "ljust"]))
            if P(.12):
                x = f"{c(['ljuset', 'lampan', 'belysningen'])} är {deg('svagt' if up else 'starkt')} {t}" if P(.5) else f"det är {deg('dåligt' if up else 'starkt')} ljus {t}"
            return Clause(x, [["dim_up" if up else "dim_down", *l, "d:light"]])
        if r < .68:
            up = P(.5)
            if P(.12):
                x = c(["jag fryser", "vi fryser", "jag är frusen", "brr", "jag huttrar"] if up else ["jag svettas", "vi svettas", "puh vad varmt", "jag kokar", "vi dör av värme"]) + (f" {t}" if t else "")
            else:
                x = say(c(["kallt", "kallt", "kallt", "kyligt", "svinkallt", "iskallt"]) if up else c(["varmt", "varmt", "varmt", "hett", "kvavt", "svettigt"]))
            return Clause(x, [["climate_up" if up else "climate_down", *l]])
        if r < .76:
            up = P(.4)
            return Clause(c([f"musiken är {deg('låg' if up else 'hög')} {t}", f"det är {deg('låg' if up else 'hög')} volym {t}", f"det är {deg('låg' if up else 'hög')} musik {t}", f"volymen är {deg('låg' if up else 'hög')} {t}"]), [["vol_up" if up else "vol_down", *l]])
        if r < .92:
            if P(.35):
                return Clause(c(["är det {A} {T}", "är det {A} {T} nu"]).format(A=c(["varmt", "kallt", "kyligt"]), T=t or "här"), [["measure", *l, "dc:temperature"]])
            if P(.6):
                return Clause(c(["är det ljust {T}", "är det tänt {T}", "är det upplyst {T}", "hur ljust är det {T}"]).format(T=t or "här"), [["which", *l, "d:light", "st:on"]])
            return Clause(c(["är det mörkt {T}", "är det släckt {T}", "är det helt mörkt {T}"]).format(T=t or "här"), [["all", *l, "d:light", "st:off"]])
        w = c(["mörkt", "ljust", "kallt", "varmt", "halt", "blött", "kyligt"])
        a = self.inn(c(self.h.real))
        return Clause(c([f"det är {deg(w)} ute", f"det är {deg(w)} ute {c(['idag', 'nu', 'i kväll', ''])}", f"det var {deg(w)} {a} igår", f"det var så {w} {a}", f"det blir {w} tidigt nu", f"det är {w} i {c(CITIES)}", f"{c(PEOPLE).lower()} sa att det var {w} {a}", f"det är tyst {a}", f"det är fint {a}", f"det är stökigt {a}", f"det är trångt {a}", f"det är mysigt {a}", f"det brukar vara {w} {a}", f"det är alltid {w} på vintern", f"förra året var det {w} {a}", f"det kommer bli {w} i helgen", f"tänk om det var {w} {a}"]), [["unknown"]])

    def brightness(self):
        t, l = self.light_target(.5, home_ok=P(.4))
        if t.split()[:1] and t.split()[0] in ("i", "på", "här", "överallt", "där", "både", "ute", "utomhus", "uppe", "nere", "utanför", "därute") or t in ("", "allt"):
            lit = c(["ljuset", "ljusstyrkan", "belysningen", "lamporna", "ljuset"])
            t = f"{lit} {t}".strip() if t != "allt" else "alla lampor"
        r = random.random()
        pct = lambda: W([(random.choice([5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 65, 70, 75, 80, 90, 100]), 6), (random.randint(1, 100), 2)])
        if r < .52:
            v = pct()
            n, nl = self.num(v)
            u = W([(" procent", 7), (" procents styrka", .25), (" procent ljusstyrka", .4), (" procents ljusstyrka", .5), (" procents effekt", .15), (" procent intensitet", .15), (" procents ljus", .1), (" %", 2 if n[3:4].isdigit() or "⟦" in n else 0), ("", 2)])
            f = W([("<sätt> {T} på {N}", 3), ("<sätt> {T} till {N}", 3), ("<dimra> {T} till {N}", 5), ("<dimma> {T} till {N}", .6), ("<dra> ner {T} till {N}", 1.2), ("<sänk> {T} till {N}", 1.6), ("<höj> {T} till {N}", 1.6), ("<ställ> {T} på {N}", 1), ("<ändra> {T} till {N}", .8), ("<dimra> ner {T} till {N}", .8),
                   ("{N} på {T}", .3), ("<ställ> in {T} på {N}", .5), ("<sätt> ljusstyrkan på {T} till {N}", .5), ("jag vill ha {T} på {N}", .4), ("<öka> {T} till {N}", .6), ("<minska> {T} till {N}", .6), ("<tänd> {T} på {N}", 1), ("{T} till {N}", .3), ("<kör> {T} på {N}", .3), ("{G} styrka till {N}", .3), ("<ändra> {G} ljusstyrka till {N}", .4), ("<sätt> {G} styrka på {N}", .3), ("<justera> {T} till {N}", .3), ("<skruva> ner {T} till {N}", .4)])
            if "tänd" in f and t.startswith("ljusstyrkan"):
                t = t.replace("ljusstyrkan", "ljuset")
            return Clause(f.format(T=t, N=n + u, G=genitive(t) if t.split()[-1][-1:] == "n" else t), [["dim", *l, "<v>", nl]])
        if r < .66:
            w, k = W([(("hälften", "#50"), 2), (("halv styrka", "#50"), 1.5), (("full styrka", "#100"), 2.5), (("max", "#100"), 2.5), (("maximal styrka", "#100"), .5), (("lägsta", "#1"), .8), (("minimum", "#1"), .6), (("halva styrkan", "#50"), .6), (("svagaste läget", "#1"), .4), (("högsta", "#100"), .6), (("lägsta nivå", "#1"), .5), (("maxljus", "#100"), .3), (("fullt", "#100"), .4), (("starkaste", "#100"), .6), (("svagaste", "#1"), .6), (("ljusaste", "#100"), .2), (("mörkaste", "#1"), .2), (("minsta styrka", "#1"), .4), (("minsta möjliga", "#1"), .2), (("högsta styrka", "#100"), .4), (("starkaste styrka", "#100"), .1)])
            f = W([("<sätt> {T} på {K}", 4), ("<dimra> {T} till {K}", 2.5), ("<dra> ner {T} till {K}" if k != "#100" else "<dra> upp {T} till {K}", 2), ("{K} på {T}", 1), ("<ställ> {T} på {K}", .6), ("<sänk> {T} till {K}" if k != "#100" else "<höj> {T} till {K}", 1.5), ("{T} på {K}", .4), ("<kör> {T} på {K}", .5)])
            if k == "#100" and P(.15) and "ljus" not in t:
                f = "maxa {T}"
            if P(.08) and k == "#100":
                f, t = c(["max ljus {T}", "fullt ljus {T}", "full belysning {T}"]), " ".join(t.split()[1:]) if t.split()[0] in ("ljuset", "ljusstyrkan", "belysningen", "lamporna") else "på " + t
            return Clause(f.format(T=t, K=w), [["dim", *l, "<v>", k]])
        up = P(.5)
        if r < .78:
            v = c([5, 10, 15, 20, 25, 30, 50])
            n, nl = self.num(v)
            f = c(["<höj> {T} med {N}", "<öka> {T} med {N}", "<dra> upp {T} med {N}", "<skruva> upp {T} {N}"]) if up else c(["<sänk> {T} med {N}", "<minska> {T} med {N}", "<dra> ner {T} med {N}", "<dimra> {T} med {N}"])
            return Clause(f.format(T=t, N=n + " procent"), [["dim_up" if up else "dim_down", *l, "<v>", nl]])
        sm = W([("", 5), (" lite", 4), (" lite grann", .5), (" något", .5), (" en aning", .4), (" rejält", .3), (" ännu mer", .3), (" lite till", .5), (" ett snäpp", .3)])
        f = (W([("<höj> {T}{S}", 4), ("<öka> {T}{S}", 2), ("<dra> upp {T}{S}", 2), ("<skruva> upp {T}{S}", 1.5), ("<gör> {T}{S} ljusare", 2), ("<gör> {T}{S} starkare", 1), ("<vrid> upp {T}{S}", .5), ("<dimra> upp {T}{S}", 1), ("starkare {T}", .4), ("<dimma> upp {T}{S}", .3), ("<ge> mer {T}", .1)]) if up else
             W([("<sänk> {T}{S}", 4), ("<minska> {T}{S}", 2), ("<dra> ner {T}{S}", 2), ("<skruva> ner {T}{S}", 1.5), ("<gör> {T}{S} svagare", 1), ("<gör> {T}{S} mörkare", 1.3), ("<dimra> {T}{S}", 2.5), ("<dimra> ner {T}{S}", 1.8), ("<dämpa> {T}{S}", 1.3), ("<vrid> ner {T}{S}", .5), ("svagare {T}", .4), ("<dimma> ner {T}{S}", .5), ("<dimma> {T}{S}", .3)]))
        if "d:light" in l and P(.3) and "home" not in l:
            pl = [x for x in l if x != "d:light"]
            w = self.place_text(pl) if pl else c(["här", "här inne", "", "i rummet"])
            f = c(["det är för mörkt {W}", "det är lite mörkt {W}", "<gör> det ljusare {W}", "jag behöver mer ljus {W}", "<gör> det lite ljusare {W}", "mer ljus {W}", "jag ser inget {W}", "lite mer ljus {W}", "lite starkare ljus {W}", "starkare ljus {W}", "det är för dunkelt {W}"]) if up else \
                c(["det är för ljust {W}", "<gör> det mörkare {W}", "det är lite ljust {W}", "<gör> det lite mysigare {W}", "lite mysigare belysning {W}", "mysigare ljus {W}", "kan vi få lite mysigare belysning {W}", "jag vill ha det lite mysigt {W}", "det är alldeles för ljust {W}", "lampan är för stark {W}", "mindre ljus {W}", "<gör> det lite mörkare {W}", "lite svagare ljus {W}", "<dimma> ner lite {W}", "<dimra> lite {W}", "<dimra> ner lite {W}", "svagare ljus {W}", "<dra> ner lite på ljuset {W}", "ljuset är för starkt {W}", "<dimra> {W}"])
            return Clause(f.format(W=w), [["dim_up" if up else "dim_down", *l]])
        return Clause(f.format(T=t, S=sm), [["dim_up" if up else "dim_down", *l]])

    def multi(self):
        """'sätt X på 25 procent och varmvitt': två ramar, den andra syftar på samma sak."""
        t, l = self.light_target(.6, home_ok=False)
        if not t or t.split()[0] in ("i", "på", "här", "överallt", "där", "både", "ute", "utomhus", "uppe", "nere"):
            t = f"{c(['ljuset', 'lamporna', 'belysningen'])} {t}".strip()
        n, nl = self.num(c([5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 100]))
        n += c([" procent", " procent", "", " %"]) if "⟦" in n else ""
        n = n.replace(" %", " procent")
        if P(.5):
            k, w = c([("warm", "varmvitt"), ("cool", "kallvitt"), ("neutral", "neutralvitt"), ("warm", "varmt ljus"), ("cool", "kallt ljus")])
            q = ["temp", f"k:{k}"]
        else:
            k, w = c([("red", "röd"), ("red", "rött"), ("blue", "blå"), ("blue", "blått"), ("green", "grön"), ("green", "grönt"), ("purple", "lila"), ("pink", "rosa"), ("orange", "orange"), ("yellow", "gul"), ("yellow", "gult"), ("white", "vit"), ("turquoise", "turkos")])
            q = ["color", f"c:{k}"]
        A, B = ["dim", *l, "<v>", nl], [q[0], "same", q[1]]
        if P(.55):
            return Clause(c(["<sätt> {T} på {N} och {W}", "<sätt> {T} till {N} och {W}", "<dimra> {T} till {N} och <gör> {P} {W}", "<sätt> {T} på {N} {W}", "<ställ> {T} på {N} och {W}", "<dimra> {T} till {N} och {W}"]).format(T=t, N=n, W=w, P=c(["den", "dem", "det"])).replace("<gör>", "gör"), [A, B])
        return Clause(c(["<gör> {T} {W} och dimra till {N}", "<sätt> {T} på {W} och {N}", "<gör> {T} {W} och dra ner {P} till {N}", "<gör> {T} {W} på {N}", "<sätt> {T} på {W} och sänk till {N}"]).format(T=t, N=n, W=w, P=c(["den", "dem", "det"])), [[q[0], *l, q[1]], ["dim", "same", "<v>", nl]])

    def color(self):
        t, l = self.light_target(.55, home_ok=P(.3))
        loc = t.split()[:1] and t.split()[0] in ("i", "på", "här", "överallt", "där", "både", "ute", "utomhus", "uppe", "nere", "utanför", "därute") or t == ""
        if P(.6):
            k, ws = c([("white", ["vit", "vitt", "vita"]), ("red", ["röd", "rött", "röda"]), ("green", ["grön", "grönt", "gröna"]), ("blue", ["blå", "blått", "blåa"]), ("yellow", ["gul", "gult", "gula"]),
                       ("orange", ["orange", "orange", "orangea"]), ("purple", ["lila", "lila", "lila"]), ("purple", ["violett", "violett", "violetta"]), ("pink", ["rosa", "rosa", "rosa"]), ("turquoise", ["turkos", "turkost", "turkosa"]), ("brown", ["brun", "brunt", "bruna"]), ("turquoise", ["cyan"] * 3)])
            lab = [["color", *l, f"c:{k}"]]
            if loc:
                f = c(["{1} ljus {T}", "<sätt> {1} ljus {T}", "jag vill ha {1} ljus {T}", "<gör> det {1} {T}", "<byt> till {1} ljus {T}", "<tänd> {1} ljus {T}", "<gör> ljuset {1} {T}", "<ändra> färgen till {0} {T}", "<gör> lamporna {2} {T}", "<gör> belysningen {0} {T}"])
            else:
                f = c(["<gör> {T} {0}", "<sätt> {T} på {0}", "<byt> färg på {T} till {0}", "<ändra> {T} till {0}", "<ändra> färgen på {T} till {0}", "{0} färg på {T}", "<gör> {T} {1}", "<gör> {T} {2}", "<sätt> {T} till {0}", "<låt> {T} lysa {1}", "<sätt> {1} ljus på {T}", "jag vill att {T} ska vara {0}", "<tänd> {T} i {1}", "<byt> {T} till {1}"])
            return Clause(f.format(*ws, T=t), lab)
        if P(.6):
            k, w = W([(("warm", "varmvitt"), 3), (("cool", "kallvitt"), 3), (("neutral", "neutralvitt"), 1), (("warm", "varmt"), 1.5), (("cool", "kallt"), 1), (("cool", "dagsljus"), .8), (("warm", "varmt vitt"), .8), (("cool", "kallt vitt"), .8), (("cool", "blåvitt"), .2), (("neutral", "neutralt vitt"), .5)])
            f = c(["{K} ljus {T}", "<sätt> {K} ljus {T}", "jag vill ha {K} ljus {T}", "<byt> till {K} ljus {T}", "<gör> ljuset {K} {T}", "<ställ> in {K} ljus {T}", "<tänd> {K} ljus {T}"]) if loc else c(["<sätt> {T} på {K}", "<gör> {T} {K}", "<ändra> {T} till {K}", "{K} ljus på {T}", "<sätt> {T} till {K}", "<byt> till {K} på {T}", "<ställ> {T} på {K}"])
            return Clause(f.format(K=w.replace("dagsljus", "dagsljus" if not f.startswith("{K} ljus") else "kallt"), T=t).replace("dagsljus ljus", "dagsljus"), [["temp", *l, f"k:{k}"]])
        v = c([2000, 2200, 2700, 3000, 3500, 4000, 4500, 5000, 6000, 6500])
        n, nl = self.num(v, P(.1))
        f = c(["<sätt> {N} kelvin {T}", "<ställ> in {N} kelvin {T}", "<ställ> in ljuset {T} på {N} kelvin", "{N} kelvin {T}", "<sätt> färgtemperaturen {T} till {N} kelvin"]) if loc else c(["<sätt> {T} på {N} kelvin", "<ställ> {T} på {N} kelvin", "<ändra> färgtemperaturen på {T} till {N}", "<sätt> {T} till {N} kelvin", "<ställ> in {N} kelvin på {T}"])
        return Clause(f.format(N=n, T=t), [["temp", *l, "k", nl]])

    def cover(self):
        k = W([("open", 4), ("close", 4), ("stop", .6), ("setpos", 2)])
        has = [e for e in self.h.e if e.domain == "cover"]
        if not has:
            return self.missing(cover=k)
        if P(.5):
            e = self.ent(["cover", "valve"] if k in ("open", "close") else ["cover"], pl=False)
            if not e:
                return None
            t, l = e
            if "ventil" in t and k in ("open", "close"):
                return Clause({"open": "<öppna> {T}", "close": "<stäng> {T}"}[k].format(T=t), [[k, *l]])
            garage = "port" in t or "grind" in t or "dörr" in t or "fönst" in t
        else:
            w, dc = c([("persiennerna", "blind"), ("persiennen", "blind"), ("rullgardinerna", "blind"), ("rullgardinen", "blind"), ("gardinerna", "curtain"), ("gardinen", "curtain"), ("markisen", "awning"), ("markiserna", "awning"),
                       ("garageporten", "garage"), ("garaget", "garage"), ("grinden", "gate"), ("jalusierna", "shutter"), ("fönstren", "window"), ("fönstret", "window"), ("solskydden", "blind"), ("porten", "garage")])
            from tjelvar.home import _COVER_DC
            if not any(x.dclass in _COVER_DC[dc] for x in has):
                return None
            if w in self.h.index:
                p, l = self.place() if P(.4) else ("", [])
                if (l := self.which(w, l)) is None:
                    return None
                return self.moved(k, f"{w} {p}".strip(), [*l, *([] if l else [f"dc:{dc}"])])
            garage = dc in ("garage", "gate", "window")
            r = random.random()
            if r < .6 and not garage or dc == "window":
                p, l = self.place()
                t, l = f"{w} {p}", l + [f"dc:{dc}"]
            elif r < .7 and not garage:
                t, l = f"alla {w} {c(['', 'i huset', 'i hela huset', 'överallt'])}".strip().replace("na ", " ", 1).replace("na", "", 1) if w.endswith("na") else w, ["home", f"dc:{dc}"]
            else:
                t, l = w, [f"dc:{dc}"]
        return self.moved(k, t, l, garage)

    def moved(self, k, t, l, garage=None):
        """Öppna, stäng, stoppa eller ställ in något som rör sig."""
        garage = any(x in t for x in ("port", "grind", "dörr", "fönst", "garage")) if garage is None else garage
        if k == "setpos":
            v = c([10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90, random.randint(1, 99)])
            n, nl = self.num(v)
            if P(.2):
                f, nl = c(["<öppna> {T} till hälften", "<sätt> {T} på hälften", "<dra> ner {T} halvvägs", "<öppna> {T} halvvägs", "<dra> upp {T} till hälften"]) if "markis" not in t else c(["<fäll> ut {T} till hälften", "<fäll> ut {T} halvvägs", "<öppna> {T} till hälften", "<rulla> ut {T} halvvägs"]), "#50"
            else:
                f = c(["<fäll> ut {T} till {N} procent", "<öppna> {T} till {N} procent", "<sätt> {T} på {N} procent", "<fäll> ut {T} {N} procent"]) if "markis" in t else c(["<öppna> {T} till {N} procent", "<sätt> {T} på {N} procent", "<ställ> {T} på {N} procent", "<sätt> {T} till {N} procent", "<öppna> {T} {N} procent", "<dra> {T} till {N} procent", "<ställ> in {T} på {N}", "<sätt> {T} till {N}", "<rulla> ner {T} till {N} procent", "<rulla> upp {T} till {N} procent", "<dra> ner {T} till {N} procent", "<rulla> ut {T} till {N} procent", "<dra> in {T} till {N} procent", "<stäng> {T} till {N} procent", "<höj> {T} till {N} procent", "<sänk> {T} till {N} procent"])
            return Clause(f.format(T=t, N=n), [["setpos", *l, "<v>", nl]])
        awn = "markis" in t
        if awn and k != "stop":
            v = {"open": ["<fäll> ut {T}", "<fäll> ut {T}", "<fäll> ut {T}", "<rulla> ut {T}", "<dra> ut {T}", "veva ut {T}", "<öppna> {T}", "<öppna> {T}", "<fäll> ner {T}", "<dra> ner {T}", "<rulla> ner {T}", "<kör> ut {T}", "veva ner {T}", "<sänk> {T}"],
                 "close": ["<fäll> in {T}", "<fäll> in {T}", "<fäll> in {T}", "<rulla> in {T}", "<dra> in {T}", "<dra> in {T}", "veva in {T}", "<stäng> {T}", "<stäng> {T}", "<ta> in {T}", "<dra> upp {T}", "<rulla> upp {T}", "<kör> in {T}", "veva upp {T}", "<fäll> upp {T}", "<höj> {T}"]}[k]
            return Clause(c(v).format(T=t), [[k, *l]])
        f = {"open": ["<öppna> {T}"] * (3 if not garage else 8) + ["<dra> upp {T}", "<dra> ifrån {T}", "<rulla> upp {T}", "<höj> {T}", "<fäll> upp {T}", "<lyft> {T}", "<ta> upp {T}", "<öppna> upp {T}", "<kör> upp {T}", "veva upp {T}"],
             "close": ["<stäng> {T}"] * (3 if not garage else 8) + ["<dra> ner {T}", "<dra> för {T}", "<rulla> ner {T}", "<sänk> {T}", "<fäll> ner {T}", "<dra> igen {T}", "<stäng> igen {T}", "<kör> ner {T}", "<ta> ner {T}", "veva ner {T}"],
             "stop": ["<stoppa> {T}", "stopp på {T}", "stanna {T}"]}[k]
        return Clause((f[0] if garage and P(.7) else c(f)).format(T=t), [[k, *l]])

    def locks(self):
        k = "lock" if P(.6) else "unlock"
        e = self.ent(["lock"], pl=False) if P(.75) else None
        if e:
            t, l = e
        elif P(.5) and self.h.bydom.get("lock"):
            t, l = c([("alla dörrar", ["home"]), ("alla lås", ["home"]), ("huset", ["home"]), ("överallt", ["home"])])
        else:
            locks = self.h.bydom.get("lock", [])
            if len(locks) != 1:
                t, l = c(["dörren", "låset"]), []
                if P(.5):
                    return None
            else:
                t, l = W([("dörren", 4), ("ytterdörren", 1), ("låset", .7), ("dörrn", .3), ("", .5), ("dörrarna", .3)]), [("C", self.h.cand[locks[0]])]
                if t in self.h.index or (t == "" and k == "lock" and P(.5)):
                    t = "dörren"
        f = c(["<lås> {T}"] * 4 + ["<lås> igen {T}", "<se till att> {T} är låst"]) if k == "lock" else c(["<lås> upp {T}"] * 5 + ["<öppna> låset på {T}" if t and "lås" not in t else "<lås> upp {T}"])
        f = f.replace("<se till att>", "se till att")
        return Clause(f.format(T=t).replace("se till att  är", "se till att det är"), [[k, *l]])

    def climate(self):
        r = random.random()
        w = W([("värmen", 5), ("temperaturen", 4), ("termostaten", 1.2), ("inomhustemperaturen", .3), ("värme", .3), ("tempen", .8)])
        t, l = W([(("", []), 5), ((lambda p: (" " + p[0], p[1]))(self.place()), 5)])
        if w in self.h.index:
            if (L := self.which(w, l)) is None:
                w = "värmen"
            else:
                l = L
        if P(.12):
            e = self.ent(["climate"], pl=False)
            if e:
                w, t, l = e[0], "", e[1]
        if r < .55:
            v = random.randint(15, 26) if P(.8) else c([19.5, 20.5, 21.5, 22.5, 18.5, 5, 10, 12, 28])
            lab = None
            if v != int(v) and P(.6):
                n, nl = self.num(int(v), P(.7))
                n, lab = n + " och en halv", [nl, "half"]
            else:
                n, nl = self.num(v)
                lab = [nl]
            u = W([(" grader", 7), ("", 2.5)]) if "halv" not in n else c([" grad", " grader", ""])
            f = W([("<sätt> {W}{T} till {N}", 4), ("<sätt> {W}{T} på {N}", 4), ("<höj> {W}{T} till {N}", 3), ("<sänk> {W}{T} till {N}", 3), ("<ställ> {W}{T} på {N}", 2), ("<ställ> in {W}{T} på {N}", 1), ("<ändra> {W}{T} till {N}", 1), ("jag vill ha {N}{T}", 1), ("<dra> upp {W}{T} till {N}", .6), ("<dra> ner {W}{T} till {N}", .6),
                   ("<öka> {W}{T} till {N}", .7), ("<skruva> upp {W}{T} till {N}", .4), ("{N}{T} tack", .2), ("det ska vara {N}{T}", .6), ("<minska> {W}{T} till {N}", .4)])
            if "{W}" not in f and "grad" not in u:
                u = " grader"
            return Clause(f.format(W=w, T=t, N=n + u), [["climate_set", *l, "<v>", *lab]])
        up = P(.5)
        k = "climate_up" if up else "climate_down"
        if r < .75:
            if P(.35):
                n, nl = c(["en grad", "ett par grader", "en halv grad"]), None
                nl = {"en grad": "#1", "ett par grader": "#2", "en halv grad": None}[n]
                lab = ["<v>", nl] if nl else ["<v>", "#0", "half"]
            else:
                x, nl = self.num(c([2, 3, 4, 5, 1.5, 0.5]))
                n, lab = x + " grader", ["<v>", nl]
            f = c(["<höj> {W}{T} {N}", "<höj> {W}{T} med {N}", "<öka> {W}{T} med {N}", "<dra> upp {W}{T} {N}", "{N} varmare{T}", "<skruva> upp {W}{T} {N}"]) if up else c(["<sänk> {W}{T} {N}", "<sänk> {W}{T} med {N}", "<minska> {W}{T} med {N}", "<dra> ner {W}{T} {N}", "{N} kallare{T}", "<skruva> ner {W}{T} {N}"])
            return Clause(f.format(W=w, T=t, N=n), [[k, *l, *lab]])
        s = W([("", 4), (" lite", 4), (" lite grann", .5), (" något", .4)])
        f = c(["<höj> {W}{T}{S}", "<dra> upp {W}{T}{S}", "<skruva> upp {W}{T}{S}", "<gör> det{S} varmare{T}", "<öka> {W}{T}{S}", "det är för kallt{T}", "<vrid> upp {W}{T}{S}", "det är lite kallt{T}", "mer värme{T}", "<höj> {W}{S}{T}", "jag fryser{T}"]) if up else \
            c(["<sänk> {W}{T}{S}", "<dra> ner {W}{T}{S}", "<skruva> ner {W}{T}{S}", "<gör> det{S} kallare{T}", "<gör> det{S} svalare{T}", "<minska> {W}{T}{S}", "det är för varmt{T}", "<vrid> ner {W}{T}{S}", "det är lite varmt{T}", "mindre värme{T}", "<sänk> {W}{S}{T}"])
        if P(.07) and "värme" in w and not self.h.index.get("värmen"):
            k = "on" if up else "off"
            return Clause(c(["<sätt> på värmen{T}", "<slå> på värmen{T}", "<starta> värmen{T}", "<sätt> på elementen{T}"] if up else ["<stäng> av värmen{T}", "<slå> av värmen{T}", "<stäng> av elementen{T}", "<stäng> av termostaterna{T}"]).format(T=t), [[k, *l, "d:climate"]])
        z = c([" till natten", " inför natten", " nu på kvällen", " medan vi är borta", " när vi sover", " lite till ikväll"]) if P(.1) and f.startswith("<") else ""
        if up and P(.08):
            f = c(["vi fryser{T}", "det är kallt{T}", "det är iskallt{T}", "jag fryser{T}", "det är svinkallt{T}"])
        return Clause(f.format(W=w, T=t, S=s) + z, [[k, *l]])

    def fanspeed(self):
        e = self.ent(["fan"])
        if P(.3) and any(x.domain == "fan" for x in self.h.e) and (l := self.fan1([])) is not None:
            e = "fläkten", l or ["d:fan"]
        elif P(.3) and any(x.domain == "fan" for x in self.h.e):
            t, l = self.place() if P(.6) else ("", [])
            if not self.h.index.get("fläktarna"):
                e = f"fläktarna {t}".strip(), [*l, "d:fan"]
        if not e:
            return None
        n, nl = self.num(c([10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90, 100]))
        f = c(["<sätt> {T} på {N} procent", "<kör> {T} på {N} procent", "<ställ> {T} på {N} procent", "<sätt> hastigheten på {T} till {N} procent", "<sätt> {T} till {N} procent", "<dra> ner {T} till {N} procent", "<höj> {T} till {N} procent"])
        if P(.25):
            f, nl = W([(("<sätt> {T} på max", "#100"), 1), (("<kör> {T} på full fart", "#100"), 1), (("<sätt> {T} på halvfart", "#50"), 1), (("<kör> {T} på halv fart", "#50"), .6)])
        return Clause(f.format(T=e[0], N=n), [["fan_speed", *e[1], "<v>", nl]])

    def media_loc(self, prep=True):
        r = random.random()
        if r < .42:
            return "", []
        if r < .5:
            return W([(" överallt", 2), (" i hela huset", 1), (" på alla högtalare", 1), (" i alla rum", .7)]), ["home"]
        if r < .72:
            e = self.ent(["media_player"], pl=False)
            if e:
                return f" på {e[0]}", e[1]
        t, l = self.place()
        if P(.12):
            w = c(["högtalaren", "högtalarna", "högtalaren", "mediespelaren", "stereon"])
            r = P(.5)
            if (L := self.which(w, l if r else [])) is not None:
                return f" {c(['på', 'på', 'i', 'från'])} {w}" + (f" {t}" if r else ""), L
        return " " + t, l

    def media(self):
        k = W([("play", 2), ("pause", 4), ("next", 2), ("prev", 1.2), ("vol_set", 4), ("vol_up", 3), ("vol_down", 3), ("mute", 1.2), ("unmute", .8), ("play_media", 6)])
        t, l = self.media_loc()
        N = nl = None
        if k == "play":
            f = c(["<spela> musik{T}", "<fortsätt> spela{T}", "<spela>{T}", "<sätt> på musiken{T}", "<starta> musiken{T}", "<sätt> på lite musik{T}", "<återuppta> musiken{T}", "<fortsätt> musiken{T}", "<spela> vidare{T}", "<sätt> igång musiken{T}", "<slå> på musiken{T}", "play{T}", "<dra> igång lite musik{T}", "<sätt> på musik{T}", "kan vi få lite musik{T}", "<spela> lite musik{T}", "<återuppta>{T}", "<fortsätt>{T}", "<fortsätt> med musiken{T}", "<återuppta> filmen{T}", "<fortsätt> filmen{T}", "<spela> upp{T}"])
        elif k == "pause":
            f = c(["<pausa>{T}", "<pausa> musiken{T}", "<stoppa> musiken{T}", "<stäng> av musiken{T}", "<sluta> spela{T}", "<slå> av musiken{T}", "paus{T}", "<stoppa>{T}", "<pausa> uppspelningen{T}", "<stoppa> uppspelningen{T}", "<stäng> av ljudet från musiken{T}", "<pausa> låten{T}", "<pausa> filmen{T}", "<pausa> radion{T}", "<stäng> av radion{T}", "<avsluta> musiken{T}", "tyst på musiken{T}"]).replace("<sluta>", "sluta")
        elif k == "next":
            f = c(["nästa låt{T}", "nästa{T}", "<byt> låt{T}", "<hoppa> över låten{T}", "<spela> nästa låt{T}", "<hoppa> till nästa låt{T}", "<hoppa> över den här låten{T}", "ny låt{T}", "nästa spår{T}", "<hoppa> över{T}", "<ta> nästa låt{T}", "jag gillar inte den här låten{T}"])
        elif k == "prev":
            f = c(["förra låten{T}", "föregående låt{T}", "<spela> förra låten{T}", "<spela> förra låten igen{T}", "<gå> tillbaka en låt{T}", "<hoppa> tillbaka{T}", "föregående{T}", "<ta> förra låten{T}", "föregående spår{T}", "tillbaka till förra låten{T}", "<spela> den förra låten{T}", "gå tillbaka{T}", "backa{T}", "backa tillbaka{T}", "gå bakåt{T}", "förra spåret{T}", "<spela> om förra{T}", "<spela> senaste låten{T}", "<spela> om{T}", "<spela> om låten{T}"]).replace("<gå>", "gå")
        elif k == "vol_set":
            v = c([5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, random.randint(1, 100)])
            N, nl = self.num(v)
            f = c(["<sätt> volymen{T} till {N} procent", "<sätt> volymen{T} på {N} procent", "<höj> volymen{T} till {N} procent", "<sänk> volymen{T} till {N} procent", "<ställ> volymen{T} på {N}", "volym {N}{T}", "<sätt> volymen{T} på {N}", "<dra> ner volymen{T} till {N}", "<ändra> volymen{T} till {N} procent", "<sänk> ljudet{T} till {N} procent", "volymen{T} till {N}", "<sätt> ljudet{T} på {N} procent", "<höj> ljudet{T} till {N}", "<skruva> ner volymen{T} till {N}"])
            if P(.12):
                f, nl = W([(("<sätt> volymen{T} på max", "#100"), 1), (("<sänk> volymen{T} till hälften", "#50"), 1.3), (("max volym{T}", "#100"), 1), (("<halvera> volymen{T}", "#50"), 0), (("full volym{T}", "#100"), .5)])
            return Clause(f.format(T=t, N=N), [["vol_set", *l, "<v>", nl]])
        elif k in ("vol_up", "vol_down"):
            up = k == "vol_up"
            s = W([("", 5), (" lite", 4), (" lite grann", .4), (" ännu mer", .2), (" något", .3), (" rejält", .2)])
            if P(.12):
                N, nl = self.num(c([5, 10, 15, 20, 25]))
                f = c(["<höj> volymen{T} med {N} procent", "<öka> volymen{T} med {N}"]) if up else c(["<sänk> volymen{T} med {N} procent", "<minska> volymen{T} med {N}"])
                return Clause(f.format(T=t, N=N), [[k, *l, "<v>", nl]])
            f = c(["<höj> volymen{T}{S}", "<höj>{S} volymen{T}", "<skruva> upp volymen{T}{S}", "<skruva> upp ljudet{T}{S}", "<höj> ljudet{T}{S}", "<höj> musiken{T}{S}", "högre volym{T}", "<dra> upp volymen{T}{S}", "<öka> volymen{T}{S}", "<spela>{S} högre{T}", "<vrid> upp volymen{T}{S}", "jag hör inte musiken{T}", "det är för lågt{T}", "högre musik{T}", "<skruva> upp musiken{T}{S}", "volym upp{T}"]) if up else \
                c(["<sänk> volymen{T}{S}", "<sänk>{S} volymen{T}", "<skruva> ner volymen{T}{S}", "<skruva> ner ljudet{T}{S}", "<sänk> ljudet{T}{S}", "<sänk> musiken{T}{S}", "lägre volym{T}", "<dra> ner volymen{T}{S}", "<minska> volymen{T}{S}", "<spela>{S} lägre{T}", "<vrid> ner volymen{T}{S}", "det är för högt{T}", "musiken är för hög{T}", "lägre musik{T}", "<dra> ner på ljudet{T}{S}", "<spela>{S} tystare{T}", "volym ner{T}", "det låter för mycket{T}"])
            return Clause(f.format(T=t, S=s), [[k, *l]])
        elif k == "mute":
            f = c(["<tysta>{T}", "<tysta> ljudet{T}", "<stäng> av ljudet{T}", "mute{T}", "<tysta> musiken{T}", "<slå> av ljudet{T}", "ljud av{T}", "<ta> bort ljudet{T}"])
        elif k == "unmute":
            f = c(["<sätt> på ljudet{T}", "<sätt> på ljudet igen{T}", "<slå> på ljudet{T}", "<slå> på ljudet igen{T}", "unmute{T}", "ljud på{T}", "<ta> tillbaka ljudet{T}", "<sätt> på ljudet{T} igen"])
        else:
            q = W([(c(ARTISTS), 4), (c(GENRES), 4), (f"{c(PEOPLE)} {cap(noun())}", 1.2), (f"{cap(noun())} av {c(ARTISTS)}", 1), (cap(noun()), .8), (f"{c(ARTISTS)}s senaste album", .3), (f"{cap(noun())} {noun()}", .8)])
            m, ml = self.mark(q)
            f = c(["<spela> {Q}{T}"] * 7 + ["<sätt> på {Q}{T}", "<starta> {Q}{T}", "jag vill höra {Q}{T}", "jag vill lyssna på {Q}{T}", "<spela> lite {Q}{T}", "<spela> upp {Q}{T}", "<spela> musik av {Q}{T}", "<spela> låten {Q}{T}", "<spela> artisten {Q}{T}", "<spela> spellistan {Q}{T}", "<spela>{T2} {Q}", "<sätt> igång {Q}{T}", "<kör> {Q}{T}"])
            if q.startswith(("lite", "något", "min", "mina", "en ")):
                f = "<spela> {Q}{T}"
            if "<sätt> på" in f and (not q[0].isupper() or P(.5)):
                f = "<spela> {Q}{T}"
            if "{T2}" in f:
                t = " " + t.strip() if t else ""
            return Clause(f.format(Q=m, T=t, T2=t), [["play_media", *l, "<q>", ml]])
        return Clause(f.format(T=t, S="", N=N), [[k, *l]])

    def mowing(self, i):
        t = c(self.h.m[i])
        if self.h.index[t] != {self.h.cand[i]}:
            return None
        l = [("C", self.h.cand[i])]
        k = W([("vac_start", 5), ("vac_dock", 4), ("pause", 1)])
        f = c({"vac_start": ["<starta> {T}", "<starta> {T}", "<starta> {T}", "<sätt> igång {T}", "<kör> igång {T}", "<kör> {T}", "<dra> igång {T}", "<skicka> ut {T}", "<sätt> på {T}", "<låt> {T} klippa", "<be> {T} att klippa", "klipp gräset", "klipp gräsmattan", "börja klippa gräset", "dags att klippa gräset", "dags för {T} att klippa", "gräset behöver klippas", "kan du klippa gräset", "<starta> gräsklippningen"],
               "vac_dock": ["<skicka> hem {T}", "<skicka> hem {T}", "<parkera> {T}", "<parkera> {T}", "<stoppa> {T}", "<stäng> av {T}", "<skicka> {T} till laddstationen", "<be> {T} åka hem", "<låt> {T} åka hem", "{T} kan åka hem", "sluta klippa gräset", "sluta klippa", "<avbryt> gräsklippningen", "<skicka> tillbaka {T}", "<docka> {T}", "<kör> hem {T}"],
               "pause": ["<pausa> {T}", "<pausa> gräsklippningen", "<pausa> {T} en stund"]}[k])
        return Clause(f.format(T=t), [[k, *l]])

    def vacuum(self):
        ms = self.h.bydom.get("lawn_mower", [])
        if ms and P(.45):
            return self.mowing(c(ms))
        vs = self.h.bydom.get("vacuum", [])
        if not vs:
            return self.missing(vac=True)
        i = c(vs)
        l = [("C", self.h.cand[i])]
        gen = W([("dammsugaren", 5), ("robotdammsugaren", 3), ("roboten", 1.5), ("dammsugarroboten", .5), ("städroboten", .5), ("dammis", .1), ("robotdamsugaren", .2)])
        t = gen if len(vs) == 1 and P(.7) or gen in self.h.m[i] else c(self.h.m[i])
        if t in self.h.index and self.h.index[t] != {self.h.cand[i]}:
            return None
        if len(vs) == 1 and P(.08):
            t, l = gen, []
        k = W([("vac_start", 4), ("vac_dock", 3), ("vac_area", 4), ("pause", .5)]) if len(vs) == 1 else W([("vac_start", 5), ("vac_dock", 3), ("vac_area", 1.5)])
        if k == "pause":
            return Clause(c(["<pausa> {T}", "<pausa> städningen", "<pausa> {T} en stund"]).format(T=t), [[k, *l]])
        if k == "vac_start":
            f = c(["<starta> {T}", "<starta> {T}", "<sätt> igång {T}", "<dra> igång {T}", "<kör> {T}", "<kör> {T}", "<kör> igång {T}", "<be> {T} att städa", "<sätt> på {T}", "<slå> på {T}", "<låt> {T} städa", "<skicka> ut {T}", "<be> {T} dammsuga", "dags för {T} att städa", "<starta> {T} nu", "<be> {T} börja dammsuga", "<låt> {T} börja städa", "<starta> städningen med {T}", "<kör> en runda med {T}", "<be> {T} att städa hela huset"])
            if P(.18):
                f, l = c(["<dammsug>", "<dammsug> överallt", "<dammsug> hela huset", "<börja> dammsuga", "<städa> golven", "<starta> städningen", "<dammsug> huset", "det behöver dammsugas"]).replace("<börja>", "börja"), []
            return Clause(f.format(T=t), [[k, *l]])
        if k == "vac_dock":
            f = c(["<skicka> hem {T}", "<skicka> {T} till dockan", "<stoppa> {T}", "<stäng> av {T}", "<be> {T} åka hem", "<parkera> {T}", "{T} kan åka hem", "<skicka> tillbaka {T}", "<avbryt> städningen", "<skicka> {T} till laddstationen", "<docka> {T}", "<låt> {T} åka hem", "<be> {T} att åka tillbaka", "<ta> hem {T}", "<sluta> dammsuga", "<skicka> {T} hem", "<skicka> {T} till basen", "<skicka> tillbaka {T} till basen", "<be> {T} åka tillbaka till basen", "<be> {T} att återvända till sin bas", "<låt> {T} åka till laddaren", "<skicka> {T} till laddaren", "<skicka> {T} till sin bas",
                   "{T} ska åka hem", "<be> {T} gå tillbaka till laddstationen", "<kör> hem {T}", "<kör> tillbaka {T} till dockan", "<be> {T} sluta städa", "{T} åk hem", "{T} åk till basen", "{T} åk tillbaka till basen", "{T} gå hem"]).replace("<docka>", "docka").replace("<sluta>", "sluta")
            return Clause(f.format(T=t), [[k, *(l if "{T}" in f else [])]])
        a, al = self.place()
        d, dl = self.place(False)
        if self.h.floors and P(.25):
            fl = c(list(self.h.floors))
            (a, d), al = (self.inn(fl), self.df(fl)), [("C", self.h.fcand[fl])]
            dl = al
        if P(.08) and self.here:
            return Clause(c(["<dammsug> här", "<dammsug> här inne", "<städa> här", "<dammsug> i det här rummet", "<moppa> här inne", "<dammsug> golvet här"]), [["vac_area"]])
        if len(vs) > 1:                                 # flera dammsugare: "dammsugaren på övervåningen" är en av dem, inte en plats att städa
            f = c([("<dammsug> {A}", 0), ("<dammsug> {D}", 1), ("<dammsug> {D}", 1), ("<städa> {D}", 1), ("<moppa> {D}", 1)])
            return Clause(f[0].format(A=a, D=d), [["vac_area", *(dl if f[1] else al)]])
        f = W([(("<dammsug> {A}", 0), 4), (("<dammsug> {D}", 1), 5), (("<städa> {D}", 1), 2.5), (("<be> {T} städa {D}", 1), 1), (("<be> {T} att dammsuga {A}", 0), 1), (("<moppa> {D}", 1), .6), (("<skicka> {T} till {D}", 1), .8), (("<låt> {T} dammsuga {A}", 0), 1), (("kan {T} städa {A}", 0), .7), (("<städa> {A}", 0), 1.2), (("<starta> {T} {A}", 0), 2.2), (("<slå> på {T} {A}", 0), 1), (("<kör> {T} {A}", 0), .7), (("<sätt> igång {T} {A}", 0), .5), (("det behöver dammsugas {A}", 0), .6), (("kan {T} ta {D}", 1), .3), (("det är smutsigt {A} <dammsug>", 0), .2)])
        L = (l if "{T}" in f[0] else []) + (dl if f[1] else al)
        return Clause(f[0].format(T=t, A=a, D=d), [["vac_area", *L]])

    def lists(self):
        ts = self.h.bydom.get("todo", [])
        shop = [i for i in ts if any(x in self.h.e[i].name.lower() for x in ("inköp", "handl", "shop", "ica", "mat"))]
        L, l = "", []
        if ts and P(.8):
            i = c(shop) if shop and P(.75) else c(ts)
            l = [("C", self.h.cand[i])]
            t = c(self.h.m[i])
            if len(self.h.index[t]) > 1:
                return None
            if t.startswith("bland "):
                m, ml = self.mark(c(TASKS + [definite(noun()), noun(), f"{noun()} och {noun()}"[:0] or noun()]))
                if P(.2):
                    return Clause(f"{c(['vad finns', 'vad har jag', 'finns det något'])} {t}", [["list_show", *l]])
                return Clause(c(["<lägg> till {I} {L}", "<lägg> {I} {L}", "<lägg> in {I} {L}", "<skriv> upp {I} {L}", "<sätt> upp {I} {L}"]).format(I=m, L=t), [["list_add", *l, "<i>", ml]])
            if i not in shop and P(.06) and len(ts) - len(shop) == 1:
                return Clause(c(["vad behöver jag göra", "vad ska jag göra idag", "vilka uppgifter har jag kvar", "vad har jag att göra", "vad har jag kvar att göra", "vilka sysslor är kvar", "vad ska göras idag", "finns det något jag måste göra", "vad står på min lista"]), [["list_show", *l]])
            isshop = i in shop
            if isshop and len(shop) == 1 and P(.25):
                t = c(["inköpslistan", "handlingslistan", "shoppinglistan", "handelslistan", "inköps listan"])
                if t in self.h.index and self.h.index[t] != {self.h.cand[i]}:
                    return None
        else:
            t, isshop = c(["listan", "inköpslistan", "handlingslistan"]) if not ts else "listan", True
        k = W([("list_add", 7), ("list_remove", 1.5), ("list_done", 1.5), ("list_show", 2)])
        if k == "list_show":
            f = c(["vad står på {L}", "vad finns på {L}", "<läs> upp {L}", "vad har vi på {L}", "vad är det på {L}", "<visa> {L}", "vad ska vi handla", "vad behöver vi köpa", "vad ligger på {L}", "är det något på {L}", "står det {X} på {L}", "finns {X} på {L}", "har vi skrivit upp {X} på {L}", "behöver vi köpa något", "vad saknas på {L}", "berätta vad som står på {L}", "hur många saker står på {L}", "hur många saker finns det på {L}", "hur många punkter har jag på {L}", "hur mycket är kvar på {L}", "hur många uppgifter har jag på {L}", "vad har jag på {L}", "är {L} tom", "vad är kvar på {L}"])
            return Clause(f.format(L=t, X=c(ITEMS)), [[k, *(l if "{L}" in f else [])]])
        def item():
            if isshop or P(.3):
                x = c(ITEMS) if P(.8) else c([noun(), plural(noun()), f"{noun()} {noun()}"])
                return (f"{c(QTY)} {x}" if P(.18) else x).replace("sparkling vatten", "bubbelvatten")
            return c(TASKS)
        if k == "list_add":
            n = W([(1, 7), (2, 2), (3, 1)])
            ms = [self.mark(item()) for _ in range(n)]
            txt = (", ".join(m for m, _ in ms[:-1]) + c([" och ", " och ", " samt ", ", "]) + ms[-1][0]) if n > 1 else ms[0][0]
            f = c(["<lägg> till {I} på {L}"] * 4 + ["<lägg> {I} på {L}", "<sätt> upp {I} på {L}", "<skriv> upp {I} på {L}", "<skriv> {I} på {L}", "<lägg> till {I} i {L}", "<sätt> {I} på {L}", "{I} på {L}", "<lägg> in {I} på {L}", "på {L} <lägg> till {I}", "<för> upp {I} på {L}"]).replace("<för>", "för")
            if isshop and P(.22):
                f, l = c(["vi behöver {I}", "vi behöver köpa {I}", "jag behöver {I}", "jag måste köpa {I}", "<köp> {I}", "vi måste handla {I}", "<lägg> till {I}", "<skriv> upp {I}", "påminn mig om att köpa {I}", "vi har slut på {I}", "{I} är slut", "det är slut på {I}", "vi måste ha {I}", "köp hem {I}", "vi saknar {I}", "handla {I}"]), []
            return Clause(f.format(I=txt, L=t), [["list_add", *l, "<i>", m[1]] for m in ms])
        x = item()
        m, ml = self.mark(x)
        if k == "list_remove" and isshop and P(.3):
            y = definite(x) if x.isalpha() and P(.3) else x
            m, ml = self.mark(y)
            return Clause(c(["<ta> bort {I}", "<ta> bort {I}", "<stryk> {I}", "vi behöver inte {I}", "vi behöver inte köpa {I}", "<ta> bort {I} igen", "<plocka> bort {I}"]).format(I=m), [["list_remove", "<i>", ml]])
        f = c(["<ta> bort {I} från {L}", "<stryk> {I} från {L}", "<ta> bort {I} på {L}", "<radera> {I} från {L}", "<plocka> bort {I} från {L}", "vi behöver inte {I} längre <ta> bort det från {L}", "<stryk> {I} på {L}"]).replace("<radera>", "radera") if k == "list_remove" else \
            c(["<bocka> av {I} på {L}", "<bocka> av {I}", "<bocka> av {I} från {L}", "<markera> {I} som klar på {L}", "jag har köpt {I}", "{I} är köpt", "<kryssa> av {I} på {L}", "vi har köpt {I} <bocka> av det"]).replace("<markera>", "markera").replace("<kryssa>", "kryssa")
        return Clause(f.format(I=m, L=t), [[k, *(l if "{L}" in f else []), "<i>", ml]])

    def dur(self, pre=""):
        """Tidslängd -> (text, etikett). pre='s' för timerns ursprungslängd."""
        key = lambda k: f"<{pre}{k}>"
        r = random.random()
        if r < .55:
            v = W([(c([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 45, 60, 90]), 5), (random.randint(2, 59), 2)])
            if v == 1:
                if P(.5):
                    n, l = self.num(1, False)
                    return f"{n} minut", [key("m"), l]
                return "en minut", [key("m"), "#1"]
            n, l = self.num(v)
            return f"{n} {W([('minuter', 9), ('min', .6), ('minuters', 0)])}", [key("m"), l]
        if r < .66:
            v = c([5, 10, 15, 20, 30, 45, 60, 90])
            n, l = self.num(v)
            return f"{n} sekunder", [key("s"), l]
        if r < .74:
            v = c([2, 3, 4, 5, 6, 8, 10, 12])
            if P(.5):
                if P(.5):
                    n, l = self.num(1, False)
                    return f"{n} timme", [key("h"), l]
                return "en timme", [key("h"), "#1"]
            n, l = self.num(v)
            return f"{n} timmar", [key("h"), l]
        if r < .82:
            return W([(("en halvtimme", [key("m"), "#30"]), 3), (("en kvart", [key("m"), "#15"]), 3), (("tre kvart", [key("m"), "#45"]), 1), (("en halv timme", [key("m"), "#30"]), 2), (("en halv minut", [key("s"), "#30"]), 1), (("halvtimme", [key("m"), "#30"]), .3), (("kvart", [key("m"), "#15"]), .3)])
        if r < .9:
            if P(.5):
                u, a, b = c([("timme", "h", "m"), ("minut", "m", "s")])
                return f"en och en halv {u}", [key(a), "#1", key(b), "#30"]
            v = c([2, 3, 4, 5])
            u, a, b = c([("timme", "h", "m"), ("timmar", "h", "m"), ("minut", "m", "s"), ("minuter", "m", "s")])
            n, l = self.num(v)
            return f"{n} och en halv {u}", [key(a), l, key(b), "#30"]
        h = c([1, 1, 2, 3, 4])
        if P(.6):
            if h == 1:
                ht, hl = "en timme", "#1"
                if P(.4):
                    n, hl = self.num(1, False)
                    ht = f"{n} timme"
            else:
                n, hl = self.num(h)
                ht = f"{n} timmar"
            if P(.15):
                return f"{ht} och {c(['en kvart'])}", [key("h"), hl, key("m"), "#15"]
            n, ml = self.num(c([5, 10, 15, 20, 25, 30, 40, 45, 50]))
            if P(.2):
                n3, sl = self.num(c([10, 15, 20, 30, 45]))
                return f"{ht}{c([' och ', ' ', ', '])}{n} minuter och {n3} sekunder", [key("h"), hl, key("m"), ml, key("s"), sl]
            if P(.12):
                n3, sl = self.num(c([10, 15, 20, 30, 45]))
                return f"{ht} och {n3} sekunder", [key("h"), hl, key("s"), sl]
            return f"{ht}{c([' och ', ' ', ' och '])}{n} minuter", [key("h"), hl, key("m"), ml]
        n, ml = self.num(random.randint(2, 20))
        n2, sl = self.num(c([10, 15, 20, 30, 45]))
        return f"{n} minuter{c([' och ', ' ', ' och '])}{n2} sekunder", [key("m"), ml, key("s"), sl]

    def tname(self):
        return c(TNAMES) if P(.75) else noun()

    def tref(self):
        """Vilken timer: ingen, namn, ursprungslängd."""
        r = random.random()
        if r < .4:
            return W([("timern", 8), ("min timer", 1), ("nedräkningen", .5), ("äggklockan", .5), ("timer", .5), ("alarmet", .4), ("larmet", .2)]), []
        if r < .6:
            n = self.tname()
            if P(.6):
                m, ml = self.mark(join(compound(n) if P(.4) else n, "timern"))
                return m, ["<n>", ml]
            m, ml = self.mark(n)
            return c([f"timern för {m}", f"timern som heter {m}", f"timern {m}"]), ["<n>", ml]
        if P(.33):
            a, al = self.area()
            h = join(compound(a.split()[-1]), "timer")
            return c([f"timern {self.inn(a)}", h + "n", h, f"{genitive(self.df(a))} timer", f"timern {self.inn(a)}", f"timer {self.inn(a)}"]), [al]
        t, l = self.dur("s")
        return c([f"timern på {t}", f"{gen_dur(t)} {c(['timern', 'timer'])}", f"timer på {t}"]), l

    def timer(self):
        k = W([("timer_start", 8), ("timer_cancel", 2), ("timer_cancel_all", .7), ("timer_inc", 2.4), ("timer_dec", 2.2), ("timer_pause", .8), ("timer_resume", .8), ("timer_status", 2.2), ("delay", 3)])
        if k == "delay":
            for _ in range(5):
                x = c([self.onoff, self.onoff, self.onoff, self.brightness, self.media, self.locks, self.cover, self.vacuum])()
                if x and "<" in x.text and not any(z in x.text for z in ("jag ", "det ", "vi ", "⟦")):
                    break
            else:
                return None
            d, l = self.dur()
            m, ml = self.mark(re.sub(r"\s+", " ", x.text).strip())
            f = c(["{C} om {D}", "{C} om {D}", "om {D} {C}", "{C} efter {D}", "{C} om cirka {D}"])
            return Clause(f.format(C=m, D=d), [["timer_start", *l, "<cmd>", ml]])
        if k == "timer_start":
            d, l = self.dur()
            if P(.3):
                n = self.tname()
                m, ml = self.mark(n)
                m2, ml2 = self.mark(join(compound(n) if P(.4) else n, "timer"))
                m3, ml3 = self.mark(definite(n))
                f, L = c([("<sätt> en timer för {M} på {D}", ml), ("<starta> en timer för {M} på {D}", ml), ("<sätt> en {M2} på {D}", ml2), ("<starta> en {M2} på {D}", ml2), ("<sätt> en timer på {D} för {M}", ml), ("<ställ> en timer på {D} för {M3}", ml3), ("{M2} {D}", ml2), ("timer för {M} {D}", ml),
                          ("<starta> en timer på {D} som heter {M}", ml), ("<sätt> en timer som heter {M} på {D}", ml), ("<ställ> en {M2} på {D}", ml2), ("<påminn> mig om {M3} om {D}", ml3), ("<säg> till om {M3} om {D}", ml3), ("ny {M2} på {D}", ml2), ("<påminn> mig om {D} om {M3}", ml3), ("<sätt> en timer på {D} till {M3}", ml3), ("<sätt> {M2}n på {D}", ml2)])
                f = f.replace("{M2}n", "{M2}")
                return Clause(f.format(M=m, M2=m2, M3=m3, D=d), [["timer_start", *l, "<n>", L]])
            f = W([("<sätt> en timer på {D}", 6), ("<ställ> en timer på {D}", 3), ("<starta> en timer på {D}", 4), ("<sätt> timer på {D}", 1), ("<sätt> timern på {D}", 1.5), ("timer {D}", 1.2), ("timer på {D}", 1), ("<ställ> en äggklocka på {D}", .6), ("<ge> mig en timer på {D}", .6), ("<räkna> ner {D}", .4), ("<väck> mig om {D}", 1), ("<säg> till om {D}", .8), ("<säg> till mig om {D}", .5),
                   ("{D} timer", .4), ("<ställ> klockan på {D}", .5), ("<starta> timer {D}", .5), ("<larma> om {D}", .4), ("<påminn> mig om {D}", .8), ("en timer på {D}", .7), ("ny timer på {D}", .4), ("<ställ> alarmet på {D}", .4), ("jag behöver en timer på {D}", .4), ("<starta> en {G} timer", .8), ("<sätt> en {G} timer", .6), ("{G} timer", .5), ("<ta> tid i {D}", .2), ("<skapa> en timer på {D}", .3), ("<sett> en timer på {D}", .15)])
            for a in ("räkna", "larma", "skapa"):
                f = f.replace(f"<{a}>", a)
            return Clause(f.format(D=d, G=re.sub("^(en|ett) ", "", gen_dur(d)) if d.startswith(("en ", "ett ")) and "och" not in d else gen_dur(d)), [["timer_start", *l]])
        t, l = self.tref()
        if k == "timer_cancel":
            f = c(["<avbryt> {T}", "<stoppa> {T}", "<stäng> av {T}", "<ta> bort {T}", "<avsluta> {T}", "<nollställ> {T}", "<slå> av {T}", "<radera> {T}", "strunta i {T}", "<tysta> {T}"]).replace("<radera>", "radera")
        elif k == "timer_cancel_all":
            t, l = c(["alla timers", "alla timrar", "samtliga timers", "alla mina timers", "alla timer", "alla nedräkningar"]), []
            f = c(["<avbryt> {T}", "<stoppa> {T}", "<stäng> av {T}", "<ta> bort {T}", "<rensa> {T}", "<nollställ> {T}"]).replace("<rensa>", "rensa")
        elif k in ("timer_inc", "timer_dec"):
            d, dl = self.dur()
            f = c(["<lägg> till {D} på {T}", "<förläng> {T} med {D}", "<öka> {T} med {D}", "<lägg> på {D} på {T}", "{D} till på {T}", "<ge> {T} {D} till", "<höj> {T} med {D}", "<lägg> till {D} till {T}", "<lägg> till {D}", "{D} mer på {T}", "<plussa> på {D} på {T}"]).replace("<plussa>", "plussa") if k == "timer_inc" else \
                c(["<dra> av {D} från {T}", "<korta> {T} med {D}", "<minska> {T} med {D}", "<ta> bort {D} från {T}", "<sänk> {T} med {D}", "<korta> ner {T} med {D}", "<dra> bort {D} från {T}", "<ta> av {D} på {T}", "<minska> {T} {D}", "<ta> bort {D} på {T}", "<förkorta> {T} med {D}", "{D} mindre på {T}"]).replace("<förkorta>", "förkorta")
            return Clause(f.format(D=d, T=t), [[k, *dl, *(l if "{T}" in f else [])]])
        elif k == "timer_pause":
            f = c(["<pausa> {T}", "<stoppa> {T} tillfälligt", "paus på {T}", "<frys> {T}", "<pausa> {T} lite"]).replace("<frys>", "frys")
        elif k == "timer_resume":
            f = c(["<fortsätt> {T}", "<återuppta> {T}", "<starta> {T} igen", "<fortsätt> med {T}", "<kör> vidare {T}", "<sätt> igång {T} igen", "<starta> om {T}" if False else "<fortsätt> räkna ner {T}"])
        else:
            f = c(["hur lång tid är det kvar på {T}", "hur mycket tid är det kvar på {T}", "hur länge är det kvar på {T}", "hur mycket är kvar på {T}", "när är {T} klar", "hur går det med {T}", "när ringer {T}", "hur mycket är det kvar på {T}", "status på {T}", "hur mycket tid har {T} kvar", "tid kvar på {T}", "{T} status"])
            if P(.2):
                f, l = c(["hur lång tid är det kvar", "hur länge är det kvar", "hur mycket tid är det kvar", "hur mycket tid återstår", "har jag någon timer igång", "vilka timers är igång", "är det någon timer på", "timer status", "timerstatus", "status på mina timers", "hur mycket är kvar på mina timers", "hur mycket tid har jag kvar", "när är det klart"]), []
        return Clause(f.format(T=t), [[k, *l]])

    def query(self):
        x = self._query()
        if x and re.search(r"\b(?:inne|inomhus)\b", x.text) and x.labels[0][0] != "q" and any(d == "inne" and v for d, v in self.h.dev):
            return None                                 # finns en innegivare är det den som menas
        return x

    def _query(self):
        r = random.random()
        if r < .075:                                                               # frågan gäller något som inte mäts här
            if P(.75) and self.h.nodev:
                x = c(self.h.nodev)
            else:
                b = brand_def(pseudo()) if P(.4) else c(["teslan", "volvon", "kian", "audin", "skodan", "polestaren", "bilen", "husbilen", "båten", "mopeden", "elcykeln", "husvagnen", "poolen", "torktumlaren", "ugnen", "frysen"])
                if self.h.vocab & {b, b[:-1], b[:-2]} or b in self.h.index:
                    return None
                x = c(["hur mycket batteri har {D}", "hur laddad är {D}", "är {D} låst", "laddar {D}", "hur långt räcker {D}", "är {D} klar", "är {D} inkopplad", "vad har {D} för räckvidd", "är {D} på laddning", "hur varmt är det i {D}"]).format(D=b)
            if any(x in q for _, v in self.h.dev for _, q in v) or (" bilen" in f" {x}" and self.h.dev and any("bilen" in y for _, v in self.h.dev for _, q in v for y in q)):
                return None
            return Clause(x, [["q"]])
        if r < .44:                                                                # bilar, vitvaror, energi
            dv = [(i, q) for _, v in self.h.dev for i, q in v if q]
            if (P(.16) or not dv) and (e := self.sensor()):
                return e
            if not dv:
                return None
            i, q = c(dv)
            x = c(q).replace("{VACD}", c(["dammsugaren", "robotdammsugaren", "roboten"])).replace("{M}", c(["gräsklipparen", "gräsklipparen", "robotgräsklipparen", "klipparen"]))
            L = [("C", self.h.cand[i])]
            if x.startswith("!"):
                k, x = x[1:].split(" ", 1)
                if k == "set":
                    n, nl = self.num(random.randint(16, 25))
                    return Clause(c(["<sätt> {X} på {N} grader", "<sätt> {X} till {N} grader", "<höj> {X} till {N}", "<ställ> {X} på {N} grader", "<sänk> {X} till {N} grader"]).format(X=x, N=n), [["climate_set", *L, "<v>", nl]])
                return Clause(x, [[k, *L]])
            if self.clash(i, x):
                return None
            return Clause(x, [["q", *L]])
        if r < .57:                                                                # är X på/öppen/låst?
            dom = W([("light", 4), ("switch", 2), ("media_player", 1.5), ("lock", 4), ("binary_sensor", 5), ("cover", 1.5), ("fan", .5), ("vacuum", 1), ("person", 1), ("climate", .5)])
            e = self.ent([dom], pl=False)
            locks = self.h.bydom.get("lock", [])
            if dom == "lock" and len(locks) == 1 and P(.5):
                e = c(["dörren", "det", "ytterdörren", "dörren"]), [("C", self.h.cand[locks[0]])]
            if not e:
                return None
            t, l = e
            f = {"light": ["är {T} tänd", "är {T} på", "är {T} släckt", "lyser {T}", "är {T} igång", "har jag släckt {T}", "är {T} av"],
                 "switch": ["är {T} på", "är {T} igång", "är {T} avstängd", "har jag stängt av {T}", "är {T} av", "går {T}", "är {T} påslagen"],
                 "media_player": ["är {T} på", "vad spelas på {T}", "spelar {T}", "är {T} igång", "vad är det för låt på {T}", "är {T} avstängd"],
                 "lock": ["är {T} låst", "är {T} låst", "har jag låst {T}", "är {T} olåst", "glömde jag låsa {T}", "har någon låst {T}", "är {T} upplåst", "kolla om {T} är låst"],
                 "binary_sensor": ["är {T} öppet", "är {T} stängt", "är {T} öppen", "är {T} stängd", "har jag stängt {T}", "står {T} öppet", "kolla om {T} är stängt", "glömde jag stänga {T}", "är {T} stängt"],
                 "cover": ["är {T} öppen", "är {T} stängd", "är {T} nere", "är {T} uppe", "har jag stängt {T}"], "fan": ["är {T} på", "går {T}"],
                 "vacuum": ["vad gör {T}", "är {T} igång", "städar {T}", "är {T} klar", "var är {T}", "är {T} hemma i dockan"],
                 "person": ["är {T} hemma", "var är {T}", "är {T} hemma nu", "har {T} kommit hem", "är {T} borta", "vart är {T}", "vart finns {T}", "var finns {T}", "var någonstans är {T}", "var befinner sig {T}", "vet du var {T} är"], "climate": ["vad står {T} på", "är {T} på", "vad är {T} inställd på", "hur är {T} inställd"]}[dom]
            if dom == "binary_sensor" and "rörelse" in t:
                f = ["ser {T} något", "är {T} aktiv", "vad säger {T}"]
            return Clause(c(f).format(T=t), [["q", *l]])
        if r < .61 and self.h.bydom.get("person"):
            k, st, f = c([("which", "home", ["vem är hemma", "är någon hemma", "är det någon hemma", "vilka är hemma", "är det någon där hemma"]), ("all", "home", ["är alla hemma", "har alla kommit hem"]),
                          ("which", "home", ["vem är det som är hemma", "vilka personer är hemma", "finns det någon hemma", "är det några hemma"]), ("which", "away", ["vem är borta", "vilka är borta", "vem är inte hemma"]), ("count", "home", ["hur många är hemma", "hur många personer är hemma"])])
            return Clause(c(f), [[k, "d:person", f"st:{st}"]])
        if r < .74:                                                                # någon/vilka/alla/hur många
            pl = P(.6)
            t, l = self.place() if pl else W([(("", []), 5), (("i huset", ["home"]), 2), (("någonstans", []), 1), (("i hela huset", ["home"]), 1), (("hemma", []), .6), (("just nu", []), .6)])
            dom = W([("light", 5), ("window", 3), ("door", 2.5), ("motion", 1.5), ("lock", 1), ("media", 1), ("switch", .5), ("cover", .7)])
            on = P(.7)
            if dom == "light":
                L = [*l, "d:light"]
                k, st, f = c([("which", "on", ["är någon lampa tänd {T}", "är det tänt {T}", "lyser det {T}", "vilka lampor är tända {T}", "vilka lampor är på {T}", "är lamporna på {T}", "är ljuset på {T}", "är det någon lampa på {T}", "vilka lampor lyser {T}", "är lampan tänd {T}", "har jag glömt släcka någon lampa {T}", "har vi tänt {T}", "är belysningen på {T}", "är det några lampor tända {T}", "vad är tänt {T}", "är lamporna tända {T}"]),
                              ("all", "off", ["glömde jag släcka {T}", "har jag släckt {T}", "kom jag ihåg att släcka {T}", "har vi släckt {T}", "är alla lampor släckta {T}", "är allt släckt {T}", "är det släckt {T}", "är lamporna släckta {T}", "har jag släckt allt {T}", "är alla lampor avstängda {T}", "är ljuset släckt {T}", "är lampan släckt {T}"]),
                              ("count", "on", ["hur många lampor är tända {T}", "hur många lampor är på {T}", "hur många lampor lyser {T}", "antal tända lampor {T}"]), ("all", "on", ["är alla lampor tända {T}", "är alla lampor på {T}"]),
                              ("which", "off", ["vilka lampor är släckta {T}", "är någon lampa släckt {T}"])][:: 1] if P(.6) else [("which", "on", ["är någon lampa tänd {T}", "är det tänt {T}", "vilka lampor är tända {T}", "lyser det {T}", "vilka lampor är på {T}"])])
            elif dom in ("window", "door"):
                L = [*l, f"dc:{dom}"]
                n = {"window": ("något fönster", "öppet", "fönster", "öppna", "stängda", "fönstren", "fönstret"), "door": ("någon dörr", "öppen", "dörrar", "öppna", "stängda", "dörrarna", "dörren")}[dom]
                k, st, f = c([("which", "open", [f"är {n[0]} {n[1]} {{T}}", f"vilka {n[2]} är öppna {{T}}", f"står {n[0]} {n[1]} {{T}}", f"är {n[5]} öppna {{T}}", f"finns det {n[0]} som är {n[1]} {{T}}", f"har vi några {n[2]} öppna {{T}}", f"är det {n[0]} {n[1]} {{T}}"]),
                              ("all", "closed", [f"är alla {n[2]} stängda {{T}}", f"är {n[5]} stängda {{T}}", f"har jag stängt alla {n[2]} {{T}}", f"är samtliga {n[2]} stängda {{T}}"]),
                              ("count", "open", [f"hur många {n[2]} är öppna {{T}}", f"hur många {n[2]} står öppna {{T}}"])])
                if P(.1) and dom == "window":
                    L = [*l, "dc:opening"]
                    f = ["är något öppet {T}", "står något öppet {T}", "är det något som står öppet {T}"] if k == "which" else ["är allt stängt {T}", "har jag stängt allt {T}"]
                    k, st = ("which", "open") if k == "which" else ("all", "closed")
            elif dom == "motion":
                L, k, st, f = [*l, "dc:motion"], "which", "on", ["är det någon {T}", "rör det sig {T}", "är någon {T}", "är det någon som rör sig {T}", "rör sig någon {T}", "finns det någon {T}", "är det rörelse {T}", "har någon varit {T}", "ser du någon {T}"]
                if not pl:
                    return None
            elif dom == "lock":
                L, k, st, f = [*l, "d:lock"], *c([("all", "locked", ["är alla dörrar låsta {T}", "är allt låst {T}", "är det låst överallt", "har jag låst alla dörrar {T}", "är alla lås låsta {T}"]), ("which", "unlocked", ["är någon dörr olåst {T}", "vilka dörrar är olåsta {T}", "är något olåst {T}", "är någon dörr upplåst {T}"])])
            elif dom == "media":
                L, k, st, f = [*l, "d:media_player"], "which", "on", ["spelas det musik {T}", "vad spelas {T}", "är musiken på {T}", "vad är det för låt {T}", "vad heter låten som spelas {T}", "vad lyssnar vi på {T}", "vilken låt är det här {T}", "vilka högtalare spelar {T}"]
            elif dom == "switch":
                L, k, st, f = [*l, "d:switch"], "which", "on", ["vilka uttag är på {T}", "är något uttag på {T}", "vilka brytare är på {T}"]
            else:
                L, k, st, f = [*l, "d:cover"], *c([("which", "open", ["är persiennerna uppe {T}", "är gardinerna öppna {T}", "vilka persienner är öppna {T}", "är rullgardinen uppe {T}"]), ("all", "closed", ["är alla persienner nere {T}", "är persiennerna stängda {T}", "är gardinerna fördragna {T}"])])
                dc = "curtain" if "gardin" in " ".join(f) and "rull" not in " ".join(f) else "blind"
                f = [x for x in f if ("persien" in x or "rullg" in x)]
                L = [*l, "dc:blind"]
            return Clause(c(f).format(T=t).strip(), [[k, *L, f"st:{st}"]])
        if r < .93:                                                                # mätvärden i rum
            t, l = self.place() if P(.75) else W([(("inne", []), 3), (("inomhus", []), 2), (("här", []), 2), (("här inne", []), 1.5), (("i huset", []), 1), (("", []), 1.2)])
            dc, f = W([(("temperature", ["hur varmt är det {T}", "hur varmt är det {T}", "vad är temperaturen {T}", "vad är det för temperatur {T}", "hur många grader är det {T}", "vilken temperatur är det {T}", "hur kallt är det {T}", "temperaturen {T}", "är det varmt {T}", "är det kallt {T}", "vad visar termometern {T}", "vad är tempen {T}", "vad har vi för temperatur {T}", "hur är temperaturen {T}", "hur många grader har vi {T}"]), 7),
                       (("humidity", ["vad är luftfuktigheten {T}", "hur fuktigt är det {T}", "hur hög är luftfuktigheten {T}", "hur är luftfuktigheten {T}", "vad är det för luftfuktighet {T}", "är det fuktigt {T}", "hur torr är luften {T}"]), 2),
                       (("co2", ["hur är luftkvaliteten {T}", "vad är koldioxidhalten {T}", "hur är luften {T}", "är luften dålig {T}"]), .6), (("illuminance", ["hur ljust är det {T}", "hur många lux är det {T}"]), .3), (("power", ["hur mycket el drar vi {T}", "hur mycket ström används {T}"]), .3)])
            if dc == "temperature" and l and P(.12):
                a = self.h.home.cands[l[0][1]]
                if len(l) == 1 and a.kind == "area" and a.refs[0] not in ("Utomhus", "Ute", "Utanför"):
                    return Clause(c(["hur varm är {D}", "hur kall är {D}", "hur varmt är {D}", "är {D} varm", "vad har {D} för temperatur"]).format(D=self.df(a.refs[0])), [["measure", *l, "dc:temperature"]])
            f = c(f)
            if t == "" and "är det" in f and "temperatur" not in f:
                t = "inne"
            return Clause(f.format(T=t).strip(), [["measure", *l, f"dc:{dc}"]])
        return self.weather()

    def sensor(self):
        """'Vad visar framledning temp?' – vilken givare som helst, vid namn."""
        pool = [i for i, e in enumerate(self.h.e) if e.domain in ("sensor", "number", "select") or (e.domain == "binary_sensor" and P(.2))]
        if not pool:
            return None
        i = c(pool)
        ci = self.h.cand[i]
        w = self.h.home.cands[ci].words
        if len(w) > 6 or sum(cd.words == w for cd in self.h.home.cands) > 1 or any(ch.isdigit() and len(x) > 4 for x in w for ch in x):
            return None
        t = " ".join(w)
        if P(.35) and w[-1].isalpha() and w[-1] in NOUNS:
            t = " ".join([*w[:-1], definite(w[-1])])
        return Clause(c(["vad är {T}", "vad visar {T}", "vad står {T} på", "hur är status på {T}", "status på {T}", "vad säger {T}", "berätta vad {T} är", "vad har {T} för värde", "läs av {T}", "kolla {T}", "vad ligger {T} på", "hur är {T}", "{T}"]).format(T=t), [["q", ("C", ci)]])

    def clash(self, i, x):
        """Samma fråga får inte passa två enheter (två bilar som båda kallas 'bilen')."""
        return sum(1 for _, v in self.h.dev for j, q in v if j != i and x in q) > 0

    def weather(self):
        d, dl = W([(("", []), 5), (("idag", ["day:today"]), 2), (("i dag", ["day:today"]), .6), (("imorgon", ["day:tomorrow"]), 3), (("i morgon", ["day:tomorrow"]), 1.5), (("i helgen", ["day:weekend"]), 1.2), (("till helgen", ["day:weekend"]), .4), (("ikväll", ["day:tonight"]), 1), (("i kväll", ["day:tonight"]), .5), (("nu", []), 1), (("just nu", []), .8), (("inatt", ["day:tonight"]), .4), (("på lördag", ["day:weekend"]), 0)])
        fut = dl and dl[0] in ("day:tomorrow", "day:weekend", "day:tonight")
        a, f = W([((None, ["hur är vädret {D}", "vad är det för väder {D}", "hur blir vädret {D}", "vad blir det för väder {D}", "vädret {D}", "väderprognos {D}", "berätta om vädret {D}", "väderrapport {D}", "vad säger prognosen {D}", "är det fint väder {D}", "blir det fint väder {D}", "hur ser det ut ute {D}", "är det halt ute {D}", "är det halka {D}", "hur är det ute {D}", "är det soligt eller molnigt {D}", "är det molnigt {D}", "är det klart väder {D}", "är det sol eller regn {D}", "är det mulet {D}", "är det soligt eller mulet ute {D}"]), 5),
                  (("rain", ["regnar det {D}", "blir det regn {D}", "kommer det regna {D}", "ska det regna {D}", "kommer det att regna {D}", "behöver jag paraply {D}", "behövs paraply {D}", "blir det torrt {D}", "ska jag ta med regnkläder {D}", "är det risk för regn {D}", "när slutar det regna {D}"]), 3),
                  (("temp", ["hur varmt blir det {D}", "vad blir det för temperatur {D}", "hur kallt blir det {D}", "blir det kallt {D}", "blir det varmt {D}", "blir det minusgrader {D}", "hur många grader blir det {D}"] if fut else ["hur varmt är det ute {D}", "vad är det för temperatur ute {D}", "hur kallt är det ute {D}", "hur många grader är det ute {D}", "temperaturen ute {D}", "är det kallt ute {D}", "är det varmt ute {D}", "vad är utetemperaturen {D}", "hur varmt är det utomhus {D}", "är det minusgrader ute {D}", "hur kallt är det utomhus {D}", "vad är temperaturen utomhus {D}"]), 5),
                  (("wind", ["blåser det {D}", "hur mycket blåser det {D}", "blir det blåsigt {D}", "hur blåsigt är det {D}", "hur många sekundmeter är det {D}", "är det mycket vind {D}", "kommer det blåsa {D}", "hur starkt blåser det {D}"]), 1.2),
                  (("snow", ["snöar det {D}", "blir det snö {D}", "kommer det snöa {D}", "ska det snöa {D}", "är det snö på väg {D}"]), 1), (("sun", ["blir det sol {D}", "är det soligt {D}", "skiner solen {D}", "när går solen upp {D}", "när går solen ner {D}", "när är det solnedgång {D}"]), .8)])
        x = c(f).format(D=d).strip()
        if "utetemperaturen" in x and any("utetemp" in e.name.lower() or "utomhustemp" in e.name.lower() for e in self.h.e):
            x = "hur varmt är det ute"
        if d in ("nu", "just nu") and any(w in x for w in ("blir", "kommer", "ska ", "prognos")):
            x = x.replace(f" {d}", "")
        return Clause(x, [["weather", *dl, *([f"asp:{a}"] if a else [])]])

    def clock(self):
        if P(.55):
            return Clause(c(["vad är klockan", "hur mycket är klockan", "vad är klockan nu", "hur mycket är klockan nu", "hur mycket är hon", "vad är tiden", "klockan", "säg vad klockan är", "vilken tid är det", "vet du vad klockan är", "tid", "vad är hon nu", "hur sent är det", "vad är klockan just nu"]), [["time"]])
        return Clause(c(["vad är det för dag", "vilken dag är det", "vad är det för datum", "vilket datum är det idag", "vad är det för dag idag", "vilken veckodag är det", "dagens datum", "vilken vecka är det", "vad är det för vecka", "vilken månad är det", "vad är det för datum idag", "vilket datum är det", "vilket veckonummer är det", "vilken dag är det i dag", "vad har vi för datum", "vilket år är det"]), [["date"]])

    def chat(self):
        k, f = c([("greet", ["hej", "hallå", "tjena", "hejsan", "tja", "hej hej", "god dag", "hej på dig", "tjenare", "halloj", "hallå där", "är du där", "hej du", "morsning", "goddag"]),
                  ("thanks", ["tack", "tack så mycket", "tackar", "tack ska du ha", "bra jobbat", "perfekt tack", "tusen tack", "toppen tack", "det var bra", "kanon", "snyggt", "bra tack", "grymt", "stort tack", "tack för hjälpen", "duktig"]),
                  ("who", ["vem är du", "vad heter du", "vad är du", "är du en robot", "vem har gjort dig", "vad är ditt namn", "är du en människa", "berätta om dig själv", "vem pratar jag med", "är du chatgpt", "vilken modell är du"]),
                  ("help", ["vad kan du göra", "hjälp", "vad kan jag säga", "vad kan du", "hur fungerar du", "vad kan du hjälpa till med", "vad förstår du", "vilka kommandon finns", "vad kan man be dig om", "hur använder man dig", "vad kan jag be dig om", "kan du hjälpa mig"]),
                  ("how", ["hur mår du", "hur är läget", "hur är det", "läget", "allt bra", "hur står det till", "mår du bra", "hur går det", "är allt bra med dig", "hur känns det"]),
                  ("joke", ["berätta ett skämt", "dra ett skämt", "säg något roligt", "kan du ett skämt", "dra en vits", "berätta en rolig historia", "skämta lite", "få mig att skratta", "har du något skämt", "berätta en vits"]),
                  ("night", ["god natt", "godnatt", "natti natti", "sov gott", "natti", "god natt då", "nu går vi och lägger oss", "jag går och lägger mig", "gonatt", "dags att sova"]),
                  ("morning", ["god morgon", "godmorgon", "morgon", "gomorron", "god morgon på dig", "jag är vaken", "god förmiddag", "morrn"]),
                  ("nevermind", ["glöm det", "strunt samma", "avbryt", "skit i det", "strunta i det", "nej glöm det", "inget", "låt bli", "nej strunt samma", "det var inget", "ingenting", "bry dig inte om det", "sluta", "strunt i det", "nej avbryt", "nej inget", "stopp", "skippa det", "det kvittar", "äh glöm det"]),
                  ("yes", ["ja", "japp", "jajamän", "ja tack", "absolut", "ja det stämmer", "ja gör det", "jo", "visst", "jadå", "okej", "ja precis", "gärna", "javisst", "kör på", "gör det", "ok", "stämmer", "jepp", "ja visst"]),
                  ("no", ["släck inte", "tänd inte", "släck inte {A}", "tänd inte {A}", "gör inte det", "nej släck inte {A}", "stäng inte av tvn", "stäng inte av den", "rör inte lampan", "lås inte dörren", "nej inte den", "nej inte {A}", "sänk inte", "höj inte värmen", "starta inte dammsugaren", "låt lampan vara tänd {A}", "nej låt det vara"]),
                  ("no", ["nej", "nepp", "nej tack", "nix", "nä", "absolut inte", "inte nu", "nej det behövs inte", "nej gör inte det", "nej det är bra", "nehej", "nä tack"])])
        return Clause(c(f).format(A=in_area(c(self.h.real))), [[k]])

    def unknown(self):
        r = random.random()
        if r < .1:                                                     # riktig mening med hemmets ord instoppade
            w = c(REAL).split()
            ix = [i for i, q in enumerate(w) if len(q) > 4]
            for i in random.sample(ix, min(len(ix), random.randint(1, 2))):
                w[i] = c(["lampan", "köket", "musiken", "dörren", "värmen", "ljuset", "tvn", "timern", "listan", "volymen", "sovrummet", area_definite(c(self.h.real)).lower(), definite(noun()), "släcka", "tända", "öppna", "spela", "höja"])
            x = " ".join(w)
        elif r < .13:
            who = c(["pappa", "mamma", "älskling", "hörru du", "raring", "gubben", "farmor", c(PEOPLE).lower(), c(PEOPLE).lower()])
            x = c(["{w} kan du öppna dörren", "{w} kan du stänga {n}", "{w} kom hit", "{w} har du släckt {in_a}", "{w} kan du tända {n}", "{w} gå och släck {in_a}", "{w} hjälp mig med {n}", "{w} var är {n}", "{w} sluta spela så högt", "{w} du får stänga av {n}", "{w} kan du hämta {n}", "{w} maten är klar", "{w} glöm inte {n}", "tala inte om det för {w}", "säg inte det till {w}", "berätta inte det för {w}", "säg det inte till någon", "tala inte om {n}",
                   "det är någon som har tänt {in_a} igen", "någon har glömt att släcka {in_a}", "vi pratade om att höja värmen {in_a}", "jag släckte {in_a} nyss", "jag har redan tänt {in_a}", "lampan {in_a} är trasig", "min bror har en likadan lampa", "vi ska städa {in_a} på {d}", "hon spelar piano jättebra", "han brukar låsa dörren", "det var släckt {in_a} när jag kom",
                   "jag tänkte dammsuga {in_a} sen", "vem har tänt {in_a}", "de har så fin belysning {in_a}", "kommer du ihåg när vi köpte {n}", "ska vi måla om {in_a}"]).format(w=who, n=c(["lampan", "tvn", "dörren", "musiken", definite(noun())]), in_a=in_area(a := c(self.h.real)), d=c(DAYSW))
        elif r < .2:
            q = c(REAL)
            x = c(["man kan säga att {q}", "{p} sa att {q}", "det är rimligt att säga att {q}", "jag skulle säga att {q}", "hon bad honom säga att {q}", "de berättade att {q}", "jag ropade att {q}", "vi kan väl säga att {q}", "han frågade om {q}", "jag undrar om {q}", "vill ni höra {q}", "jag hörde att {q}", "det spelar ingen roll om {q}", "som jag sa {q}", "välkommen tillbaka", "välkomna hit", "det är likadant överallt numera", "vi öppnar igen på {d}", "ta bort det där"]).format(q=q, p=c(PEOPLE), d=c(DAYSW))
            if len(x.split()) > 20:
                x = " ".join(x.split()[:18])
        elif r < .6:
            x = c(REAL)
        elif r < .68:
            w = c(REAL).split()                                          # avklippt mitt i, som när mikrofonen vaknar av tv:n
            i = random.randint(0, len(w) // 2)
            x = " ".join(w[i:i + random.randint(2, 8)])
            if len(x) < 6:
                x = "det var som sagt det"
        else:
            t = c(UNK_Q if P(.62) else UNK_S)
            n = noun()
            a = c(self.h.real)
            while "{n0}" in t:
                t = t.replace("{n0}", c([noun(), c(FURN), c(ITEMS), c(LAMP)] if P(.3) else [noun()]), 1)
            while "{num}" in t:
                t = t.replace("{num}", str(random.randint(2, 99)), 1)
            x = t.format(n=definite(n) if P(.7) else c([definite(c(LAMP)), "lampan", "tvn", "bilen", "musiken", "dörren", definite(c(FURN))]), i=c(ITEMS), p=c(PEOPLE), c=c(CITIES), adj=c(ADJ), day=c(DAYSW), in_a=in_area(a))
        return Clause(x.replace("<", "").replace(">", ""), [["unknown"]])

    def absent(self, words):
        return not (set(words) & self.h.vocab) and not any(w[:5] in v for w in words for v in self.h.vocab if len(w) >= 5 and len(v) >= 5)

    def missing(self, cover=None, vac=False):
        """Omnämner något som inte finns i hemmet: modellen ska säga vad som saknas, inte gissa."""
        if cover:
            has = False
            w = c(["persiennerna", "gardinerna", "rullgardinerna", "markisen", "garageporten", "persiennen", "rullgardinen", "grinden", "porten", "jalusierna"])
            m, ml = self.mark(w)
            t, l = self.place() if P(.5) and w not in ("garageporten", "grinden", "porten", "markisen") else ("", [])
            k = "open" if cover in ("open", "setpos", "stop") else "close"
            f = c(["<öppna> {M} {T}", "<dra> upp {M} {T}", "<rulla> upp {M} {T}", "<höj> {M} {T}"][:1 if w in ("garageporten", "grinden", "porten") else 4]) if k == "open" else c(["<stäng> {M} {T}", "<dra> ner {M} {T}", "<rulla> ner {M} {T}", "<sänk> {M} {T}"][:1 if w in ("garageporten", "grinden", "porten") else 4])
            return Clause(f.format(M=m, T=t).strip(), [[k, *l, "<miss>", ml]])
        if vac:
            m, ml = self.mark(c(["dammsugaren", "robotdammsugaren", "roboten"]))
            return Clause(c(["<starta> {M}", "<sätt> igång {M}", "<kör> {M}"]).format(M=m), [["vac_start" if P(1) else "on", "<miss>", ml]])
        if self.h.bydom.get("lock") and P(.25):                 # en annan dörr än de som finns: säg det, i stället för att låsa närmaste
            b = c(["ytterdörr", "altandörr", "förrådsdörr", "källardörr", "balkongdörr", "garagedörr", "entrédörr", "grind", "bakdörr", "sidodörr", "terrassdörr", "bastudörr", "cykelrum"[:0] or "stalldörr"])
            w = definite(b)
            if any(b in e.name.lower() or b[:5] in e.name.lower() or join(compound(e.area.split()[-1]), "dörr") == b if e.area else b[:5] in e.name.lower() for e in self.h.e) or w in self.h.index or self.h.tr:
                return None
            m, ml = self.mark(w)
            k = c(["lock", "lock", "unlock"])
            return Clause(c({"lock": ["<lås> {M}", "<lås> låset på {M}", "<lås> igen {M}"], "unlock": ["<lås> upp {M}", "<lås> upp låset på {M}", "<öppna> låset på {M}"]}[k]).format(M=m), [[k, "<miss>", ml]])
        on = P(.6)
        k = "on" if on else "off"
        if P(.5):
            for _ in range(10):
                a = c(AREAS + FLOORS) if P(.7) else cap(join(compound(noun()), "rum"))
                w = area_definite(a)
                if a.lower() in ("bilar", "teknik", "hemma", "övrigt", "energi", "ute", "utanför") or len(a.split()) > 1:
                    continue
                if self.absent([*a.lower().split(), *w.lower().split()]):
                    break
            else:
                return None
            full = in_area(a)
            pre = full[:len(full) - len(w)].strip()
            m, ml = self.mark(w)
            g = c(["", "lampan", "lamporna", "ljuset", "belysningen", "", "lyset", "allt", "alla lampor"])
            if on and g == "allt":
                g = "alla lampor"
            f = c(["<tänd> {G} {P} {M}", "<slå> på {G} {P} {M}", "<tänd> {G} {P} {M}"]) if on else c(["<släck> {G} {P} {M}", "<släck> {G} {P} {M}", "<stäng> av {G} {P} {M}" if g != "allt" else "<släck> {G} {P} {M}"])
            if not g and "på" in f:
                f = "<tänd> {G} {P} {M}"
            return Clause(re.sub(r"\s+", " ", f.format(G=g, P=pre, M=m)), [[k, "d:light", "<miss>", ml]])
        for _ in range(10):
            b = c([c(LAMP), c(SWITCHES), c(SWITCHES), lampnoun(), noun(), c(FANS), "gräsklippare"])
            w = definite(b)
            if self.absent([b, w]) and b not in ("lampa",):
                break
        else:
            return None
        m, ml = self.mark(w)
        light = b in LAMP or b.endswith(("lampa", "belysning"))
        f = (c(["<tänd> {M}", "<slå> på {M}"]) if on else c(["<släck> {M}", "<stäng> av {M}"])) if light else (c(["<starta> {M}", "<sätt> på {M}", "<slå> på {M}", "<sätt> igång {M}"]) if on else c(["<stäng> av {M}", "<stoppa> {M}", "<slå> av {M}"]))
        return Clause(f.format(M=m), [[k, "<miss>", ml]])

    def excluding(self):
        """'Släck allt utom …'"""
        on = P(.2)
        r = random.random()
        if r < .55:
            base, l = W([("allt", 5), ("alla lampor", 5), ("alla lampor i huset", 1), ("allt ljus", 1), ("i hela huset", .7), ("överallt", 1.3)]), ["home", "d:light"]
        else:
            t, l0 = self.place()
            base, l = f"{c(['allt', 'alla lampor', 'lamporna', 'allt ljus'])} {t}", l0 + ["d:light"]
        if on:
            base = base.replace("allt ljus", "alla lampor").replace("allt", "alla lampor")
        if len(l) > 2 or l[0] != "home" or P(.5):
            e = self.ent(["light"], None if l[0] == "home" else (lambda e: e.area and ("C", self.h.acand.get(e.area)) in l), area_ok=l[0] == "home")
            if not e or set(e[1]) & set(l):
                return None
            t, x = e
            if P(.15) and (g := self.ent(["light"])) and l[0] == "home" and not set(g[1]) & set(x):
                t, x = f"{t} och {g[0]}", x + g[1]
        else:
            t, x = self.place(P(.7))
        u = W([("utom", 5), ("förutom", 4), ("men inte", 1.5), ("bortsett från", .3), ("utan", .1), ("men låt", .5)])
        tail = " vara tänd" if u == "men låt" else ""
        if u == "men låt" and (on or t.startswith(LOC)):
            u, tail = "utom", ""
        v = c(["<tänd>", "<slå> på"]) if on else c(["<släck>", "<släck>", "<stäng> av", "<släck> ner"])
        if v == "<stäng> av" and base.split()[0] == "allt" and "ljus" not in base:
            l = [y if y != "d:light" else "d:all" for y in l]
        return Clause(f"{v} {base} {u} {t}{tail}", [["on" if on else "off", *l, "x", *x]])

    def follow(self):
        """Syftar på förra kommandot."""
        r = random.random()
        p = W([("den", 5), ("det", 2), ("dem", 2), ("dom", 1), ("de", .4)])
        ig = " igen" if P(.35) else ""
        if r < .3:
            on = P(.5)
            f = c(["<tänd> {P}", "<sätt> på {P}", "<slå> på {P}", "<starta> {P}"]) if on else c(["<släck> {P}", "<stäng> av {P}", "<slå> av {P}", "<släck> {P}"])
            return Clause(f.format(P=p) + ig, [["on" if on else "off", "same"]])
        if r < .42:
            n, nl = self.num(c([5, 10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90, 100]))
            f = c(["<sätt> {P} på {N} procent", "<dimra> {P} till {N}", "<dimra> {P} till {N} procent", "<sänk> {P} till {N} procent", "<höj> {P} till {N} procent", "<sätt> {P} på {N}", "<dra> ner {P} till {N} procent"])
            return Clause(f.format(P=p, N=n), [["dim", "same", "<v>", nl]])
        if r < .48:
            k, w = c([("red", "röd"), ("blue", "blå"), ("green", "grön"), ("white", "vit"), ("purple", "lila"), ("pink", "rosa"), ("orange", "orange"), ("yellow", "gul")])
            return Clause(c(["<gör> {P} {K}", "<byt> färg på {P} till {K}", "<ändra> {P} till {K}", "<sätt> {P} på {K}"]).format(P=p, K=w), [["color", "same", f"c:{k}"]])
        if r < .72:
            up = P(.5)
            f = c(["lite mer", "mer", "ännu mer", "lite högre", "högre", "starkare", "lite starkare", "<höj> lite till", "<höj> {P}", "<höj> {P} lite", "lite till", "<skruva> upp {P}", "ännu lite mer", "<dra> upp {P} lite till", "<höj> mer", "upp lite"]) if up else c(["lite mindre", "mindre", "lite lägre", "lägre", "svagare", "lite svagare", "<sänk> lite till", "<sänk> {P}", "<sänk> {P} lite", "<skruva> ner {P}", "ännu lite mindre", "<dra> ner {P} lite till", "<sänk> mer", "ännu svagare", "ner lite"])
            return Clause(f.format(P=p), [["up" if up else "down", "same"]])
        t, l = self.place() if P(.65) else (self.ent(W([(["light", "switch", "media_player", "cover"], 5), (["lock", "fan", "climate", "valve", "vacuum"], 3)])) or self.place())
        d = area_definite(self.h.home.cands[l[0][1]].refs[0]) if self.h.home.cands[l[0][1]].kind == "area" and len(l) == 1 else t
        f = c(["och {T} också", "och {T}", "{T} också", "samma sak {T}", "och {D} då", "{T} med", "gör samma sak {T}", "och {D} också", "{D} också", "gör likadant {T}", "{T}", "{D}", "samma {T}", "och {T} då", "och {T} med", "även {T}"])
        return Clause(f.format(T=t, D=d), [["repeat", *l]])

    def watering(self):
        """Ventiler och bevattning. Finns inget sådant ska det sägas."""
        has = [e for e in self.h.e if is_water(e)]
        if not has:
            w = c(["vattnet", "bevattningen", "ventilen", "vattenspridarna", "vattenspridaren", "kranen", "vattenventilen", "sprinklern", "huvudventilen"])
            if not self.absent([w]) or w in self.h.index:
                return None
            m, ml = self.mark(w)
            k, f = c([("open", ["<öppna> {M}"]), ("close", ["<stäng> {M}"]), ("on", ["<slå> på {M}", "<sätt> på {M}", "<starta> {M}"]), ("off", ["<stäng> av {M}", "<slå> av {M}", "<stäng> av {M}"])])
            return Clause(c(f).format(M=m), [[k, "<miss>", ml]])
        r = random.random()
        e = self.ent(["valve"], pl=False) if P(.7) else self.ent(["switch"], is_water, pl=False)
        if e and r < .3:
            k, f = c([("open", ["<öppna> {T}", "<öppna> {T}", "<vrid> upp {T}", "<skruva> upp {T}"]), ("close", ["<stäng> {T}", "<stäng> {T}", "<skruva> igen {T}", "<stäng> igen {T}"]), ("on", ["<slå> på {T}", "<sätt> på {T}", "<vrid> på {T}", "<starta> {T}"]), ("off", ["<stäng> av {T}", "<slå> av {T}", "<vrid> av {T}", "<stoppa> {T}"])])
            return Clause(c(f).format(T=e[0]), [[k, *e[1]]])
        if e and r < .4:
            n, nl = self.num(c([10, 20, 25, 30, 40, 50, 60, 75, 80, 100]))
            return Clause(c(["<öppna> {T} till {N} procent", "<sätt> {T} på {N} procent", "<ställ> {T} på {N} procent", "<öppna> {T} {N} procent", "<sätt> {T} till {N} procent"]).format(T=e[0], N=n), [["setpos", *e[1], "<v>", nl]])
        if e and r < .5:
            return Clause(c(["är {T} öppen", "är {T} stängd", "är {T} på", "är {T} av", "är {T} igång", "är {T} öppen eller stängd", "är {T} på eller av", "har jag stängt {T}", "är {T} avstängd"]).format(T=e[0]), [["q", *e[1]]])
        w = c(["vattnet", "vattnet", "bevattningen", "ventilen", "ventilerna", "vattenspridarna", "vattenspridaren", "kranen", "sprinklern", "alla ventiler", "vattenventilerna"])
        t, l = self.place() if P(.5) else ("", [])
        if self.h.index.get(w) or (w == "ventilen" and l and self.h.index.get(f"ventilen {t}")):
            w = "vattnet"
        if w == "alla ventiler" and not l:
            l = ["home"]
        L = [*l, "d:valve"]
        if r < .68:
            pl = w[-2:] in ("na", "er")
            k, st, f = c([("which", "open", ["är {W} på {T}", f"är {{W}} {'öppna' if pl else 'öppet' if w == 'vattnet' else 'öppen'} {{T}}", "är {W} igång {T}", "är {W} påslaget {T}" if w == "vattnet" else "är {W} på {T}", "vilka ventiler är öppna {T}", "är någon ventil öppen {T}", "vattnas det {T}", "rinner vattnet {T}"]),
                          ("all", "closed", ["är {W} av {T}", f"är {{W}} {'stängda' if pl else 'avstängt' if w == 'vattnet' else 'stängd'} {{T}}", "har jag stängt av {W} {T}", "är alla ventiler stängda {T}"])])
            x = c(f)
            if "alla ventiler" in x and not l:
                L = ["d:valve"]
            return Clause(x.format(W=w, T=t).strip(), [[k, *[y for y in L if y != "home"], f"st:{st}"]])
        on = P(.5)
        if r < .84:
            d = self.df(self.h.home.cands[l[0][1]].refs[0]) if len(l) == 1 and l != ["home"] else None
            f = (["<starta> bevattningen {T}", "vattna {T}", "börja vattna {T}", "<slå> på vattnet {T}", "<sätt> på vattnet {T}", "<sätt> igång bevattningen {T}", "dags att vattna {T}"] + ([f"vattna {d}"] * 3 if d and d not in ("ute", "utomhus") else ["vattna gräset", "vattna gräsmattan", "vattna rabatterna", "vattna växterna"] if not l else [])
                 if on else ["<stoppa> bevattningen {T}", "sluta vattna {T}", "<stäng> av vattnet {T}", "<stäng> av bevattningen {T}", "<slå> av vattnet {T}", "<avbryt> bevattningen {T}"])
            x = c(f)
            if "bevattningen" in x and self.h.index.get("bevattningen"):
                x = "<slå> på vattnet {T}" if on else "<stäng> av vattnet {T}"
            return Clause(x.format(T=t).strip(), [["on" if on else "off", *[y for y in L if y != "home"]]])
        k, v = c([("open", "<öppna>"), ("close", "<stäng>"), ("on", "<slå> på"), ("off", "<stäng> av"), ("on", "<sätt> på"), ("off", "<slå> av")])
        return Clause(f"{v} {w} {t}".strip(), [[k, *L]])

    def status(self):
        """'Är tvn igång, pausad eller stoppad?': frågor om läget, aldrig en åtgärd."""
        if P(.2):
            t, l = self.place()
            if P(.25):
                t, l = (t, l) if P(.6) else ("", [])
                return Clause(c(["hur hög är volymen {T}", "vad är volymen {T}", "vilken volym är det {T}", "hur högt är ljudet {T}", "vad är volymen satt till {T}", "hur hög är volymen {T} just nu"]).format(T=t), [["which", *l, "d:media_player", "st:on"]])
            return Clause(c(["är lampan {T} på eller av", "är det tänt eller släckt {T}", "är lamporna {T} tända eller släckta", "är ljuset {T} på eller av", "lyser det {T} eller är det släckt"]).format(T=t), [["which", *l, "d:light", "st:on"]])
        dom = W([("light", 5), ("switch", 3), ("media_player", 5), ("lock", 3), ("cover", 3), ("fan", 2.5), ("vacuum", 1.5), ("climate", 2), ("valve", 1), ("lawn_mower", .5), ("binary_sensor", 1.5)])
        e = self.ent([dom], pl=False)
        if not e or (dom == "binary_sensor" and "rörelse" in e[0]):
            return None
        t, l = e
        ett = definite(t.split()[-1])[-1:] == "t" and t.split()[-1][-1:] == "t"
        o = "öppet" if ett else "öppen"
        f = {"light": ["är {T} på eller av", "är {T} tänd eller släckt", "hur ljus är {T}", "hur starkt lyser {T}", "vilken ljusstyrka har {T}", "är {T} dimrad"], "switch": ["är {T} på eller av", "är {T} på eller avstängd", "är {T} igång eller avstängd"],
             "media_player": ["är {T} igång, pausad eller stoppad", "är {T} på eller av", "spelar {T} eller är den pausad", "är {T} pausad", "är {T} pausad eller igång", "är {T} avstängd eller på", "är {T} tyst", "spelas det något på {T}", "är musiken på {T} pausad", "vad är volymen på {T}", "hur hög är volymen på {T}", "vilken volym har {T}"],
             "lock": ["är {T} låst eller olåst", "är {T} låst eller öppen", "är {T} låst nu"], "cover": [f"är {{T}} {o} eller stäng{'t' if ett else 'd'}", "är {T} uppe eller nere", "hur mycket är {T} öppen", "är {T} på väg upp"], "fan": ["är {T} på eller av", "är {T} igång", "är {T} avstängd", "hur fort går {T}"],
             "vacuum": ["städar {T} eller är den hemma", "är {T} i sin bas", "laddar {T}", "är {T} igång eller hemma", "är {T} pausad"], "climate": ["är {T} på eller av", "värmer {T}", "är {T} igång", "vad är {T} ställd på", "vilken temperatur är {T} inställd på"],
             "valve": ["är {T} öppen eller stängd", "är {T} öppen"], "lawn_mower": ["klipper {T} eller laddar den", "är {T} pausad"], "binary_sensor": ["är {T} öppet eller stängt" if ett else "är {T} öppen eller stängd"]}[dom]
        return Clause(c(f * 2 + ["vad är statusen på {T}", "vad har {T} för status", "vilket läge är {T} i", "hur är läget med {T}", "i vilket läge är {T}", "status för {T}"]).format(T=t), [["q", *l]])

    def oclock(self):
        """'klockan halv åtta', 'klockan sju noll noll'"""
        h = c(range(1, 13)) if P(.7) else random.randint(13, 23)
        n = num_words(h) if P(.6) else str(h)
        return c([n, n, n, f"halv {n}", f"halv {n}", f"kvart över {n}", f"kvart i {n}", f"{n} {c(['och', ''])} {num_words(c([15, 20, 30, 45]))}".replace("  ", " "), f"tio över {n}", f"fem i halv {n}"])

    def later(self):
        """Klockslag och villkor kan modellen inte. Då får den inte göra det på en gång."""
        r = random.random()
        if r < .25:
            k = self.oclock()
            return Clause(c(["väck mig klockan {K}", "väck mig {K}", "ställ alarmet på {K}", "ställ väckarklockan på {K}", "ställ larmet på klockan {K}", "sätt ett alarm klockan {K}", "sätt ett alarm på {K}", "ställ klockan på {K}", "jag måste upp klockan {K}", "väck mig imorgon klockan {K}", "sätt alarmet till {K}", "påminn mig klockan {K}", "påminn mig klockan {K} om mötet",
                             "väckning klockan {K}", "ring mig klockan {K}", "ställ ett larm klockan {K} imorgon", "vilken tid är alarmet satt på", "stäng av väckarklockan imorgon"]).format(K=k), [["unknown"]])
        for _ in range(6):
            x = c([self.onoff, self.onoff, self.onoff, self.brightness, self.climate, self.cover, self.media, self.vacuum, self.locks, self.watering])()
            if x and x.text.startswith("<") and "⟦" not in x.text and "när" not in x.text and x.labels[0][0] != "unknown":
                break
        else:
            return None
        cmd = re.sub(r"\s+", " ", x.text).strip()
        a, d = in_area(c(self.h.real)), c(DAYSW)
        cond = c(["det är varmare än {N} grader", "det är kallare än {N} grader", "det blir kallare än {N} grader", "temperaturen är över {N}", "temperaturen går under {N} grader", "det är varmt", "det är kallt ute", "det är mörkt ute", "det regnar", "det börjar regna", "det är någon {A}", "det är ingen {A}", "ingen är hemma", "alla har gått", "någon kommer hem",
                  "dörren är öppen", "fönstret är öppet", "{P} kommer hem", "{P} är borta", "det blir mörkt", "solen går ner", "solen går upp", "tvn är på", "elpriset är lågt", "luftfuktigheten är över {N} procent", "det är natt", "filmen är slut", "alarmet ringer", "det är helg", "jag kommer hem", "jag går hemifrån", "vi har gått", "tvätten är klar"]).format(N=random.randint(3, 80), A=a, P=c(PEOPLE).lower())
        if r < .62:
            w = c(["om", "om", "om", "när", "när", "så fort", "ifall", "bara om", "så länge", "endast om"])
            if P(.35):
                m = re.match(r"<([^<>]+)>(.*)", cmd)
                return Clause(c([f"{w} {cond} {conj(cmd, 'imp')}", f"{w} {cond} så {conj(cmd, 'imp')}", f"{w} {cond}, {conj(cmd, 'imp')}", f"{w} {cond} {conj('<' + m[1] + '>', 'pres')} du{m[2]}", f"{w} {cond} ska du {conj(cmd, 'inf')}", f"{w} {cond} kan du {conj(cmd, 'inf')}"]), [["unknown"]])
            return Clause(f"{conj(cmd, 'imp') if P(.7) else 'kan du ' + conj(cmd, 'inf')} {w} {cond}", [["unknown"]])
        k = self.oclock()
        t = c([f"klockan {k}"] * 5 + [f"klockan {k} {z}" for z in ("imorgon", "ikväll", "varje dag", f"på {d}", "imorgon bitti")] + [f"imorgon klockan {k}", f"ikväll klockan {k}", "imorgon", "imorgon bitti", f"på {d}", f"på {d} kväll", "vid solnedgången", "vid solnedgång", "vid soluppgången", "varje kväll", "varje morgon", f"varje {d}", f"varje kväll klockan {k}", f"vid {k} tiden", "vid midnatt", f"till klockan {k}",
                                                                      f"mellan {num_words(random.randint(5, 9))} och {num_words(random.randint(10, 12))}", "en timme före solnedgången", "efter solnedgången"])
        if P(.3):
            m = re.match(r"<([^<>]+)>(.*)", cmd)
            return Clause(c([f"{t} {conj('<' + m[1] + '>', 'pres')} du{m[2]}", f"{t} ska du {conj(cmd, 'inf')}", f"{t} {conj(cmd, 'imp')}", f"kan du {t} {conj(cmd, 'inf')}"]), [["unknown"]])
        return Clause(f"{conj(cmd, 'imp') if P(.7) else 'kan du ' + conj(cmd, 'inf')} {t}", [["unknown"]])

    def broadcast(self):
        m, ml = self.mark(c(MESSAGES) if P(.75) else c(REAL))
        r = random.random()
        t, l = self.place() if r < .25 else ("", [])
        if l:
            f = c(["<säg> {T} att {M}", "<meddela> {T} att {M}", "<ropa> ut {T} att {M}", "<säg> till {T} att {M}"])
        else:
            f = c(["<säg> till alla att {M}", "<ropa> ut att {M}", "<meddela> alla att {M}", "<ropa> ut {M}", "<säg> i hela huset att {M}", "<sänd> ut att {M}", "<skicka> ut ett meddelande att {M}", "<säg> till familjen att {M}", "meddelande till alla {M}", "<berätta> för alla att {M}", "tala om att {M}", "tala om för alla att {M}", "informera att {M}", "informera alla att {M}", "hälsa att {M}", "<ropa> {M}", "<sänd> {M}", "<sänd> att {M}", "<skicka> meddelandet {M}", "<skicka> ut {M}", "annonsera {M}", "<säg> åt alla att {M}"]).replace("<sänd>", "sänd")
        return Clause(f.format(T=t, M=m), [["broadcast", *l, "<msg>", ml]])


KIND = [("onoff", 25), ("brightness", 12), ("state", 7), ("multi", 2), ("color", 6), ("cover", 5), ("locks", 4), ("climate", 7), ("fanspeed", 1.5), ("media", 13), ("vacuum", 5), ("lists", 8.5), ("timer", 11), ("query", 25), ("weather", 3), ("clock", 2.2), ("chat", 4.5),
        ("unknown", 24), ("missing", 5), ("excluding", 3), ("follow", 6), ("broadcast", 1.5), ("watering", 2.6), ("status", 3.5), ("later", 5)]
COMB = [("onoff", 30), ("brightness", 9), ("color", 3), ("cover", 4), ("locks", 5), ("climate", 5), ("media", 8), ("vacuum", 5), ("timer", 3), ("lists", 2), ("excluding", 2), ("query", 3), ("watering", 1.5)]
_NW1 = ["noll", "ett", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv", "tretton", "fjorton", "femton", "sexton", "sjutton", "arton", "nitton"]
_NW10 = ["", "", "tjugo", "trettio", "fyrtio", "femtio", "sextio", "sjuttio", "åttio", "nittio"]


def num_words(v):
    if v != int(v):
        return f"{num_words(int(v))} komma {num_words(int(round((v % 1) * 10)))}" if P(.6) else str(v).replace(".", ",")
    v = int(v)
    if v >= 1000:
        return (num_words(v // 1000) if v // 1000 > 1 or P(.5) else "") + "tusen" + (num_words(v % 1000) if v % 1000 else "")
    if v >= 100:
        return (num_words(v // 100) if v // 100 > 1 else "") + "hundra" + (num_words(v % 100) if v % 100 else "")
    if v >= 20:
        t = _NW10[v // 10]
        if P(.06):
            t = {"tjugo": "tjugi", "trettio": "tretti", "fyrtio": "förti", "femtio": "femti", "sextio": "sexti", "sjuttio": "sjutti", "åttio": "åtti", "nittio": "nitti"}[t]
        return t + ((" " if P(.08) else "") + _NW1[v % 10] if v % 10 else "")
    return _NW1[v]


_VB = re.compile(r"<([^<>]+)>")


def conj(text, form):
    return _VB.sub(lambda m: m[1] if form == "imp" else VERBS.get(m[1], (m[1], m[1]))[0 if form == "inf" else 1], text)


PRE_IMP = [("", 60), ("snälla ", 1.5), ("hej ", .6), ("hallå ", .4), ("hörru ", .4), ("du ", .6), ("okej ", .8), ("nu ", .3), ("var snäll och ", 1), ("vänligen ", .3), ("eh ", .6), ("öh ", .4), ("alltså ", .4), ("ja ", .4), ("ok ", .4), ("sen ", .2), ("snälla du ", .2), ("hallå där ", .1), ("jo ", .2), ("ehm ", .3), ("hej, ", .3), ("snälla, ", .2)]
PRE_INF = ["kan du ", "kan du ", "kan du ", "skulle du kunna ", "vill du ", "kan du vara snäll och ", "kan du ba ", "kan du typ ", "du kan du ", "eh kan du ", "jag vill att du ska ", "skulle du vilja ", "kan inte du ", "kan ni ", "går det att ", "hej kan du ", "är du snäll och ", "kan du snabbt ", "jag skulle vilja ", "du får gärna ", "kan du hjälpa mig att ", "du skulle du kunna ", "alltså kan du ", "kan inte du bara ", "du kan ", "man kan ", "vi kan ", "vi ska ", "kan man ", "dags att "]
PRE_PRES = ["jag vill att du ", "se till att du ", "jag skulle vilja att du ", "det vore bra om du "]
POST = [("", 78), (" tack", 6), (" snälla", 1.4), (" är du snäll", 1), (" nu", 1.5), (" åt mig", 1), (" för mig", .7), (" va", .3), (" direkt", .4), (" igen", .8), (" är du gullig", .1), (" okej", .3), (" då", .4), (" lite snabbt", .1), (" tack så mycket", .3), (" typ", .2), (", tack", 3), (", snälla", .5), (", är du snäll", .5), (", om du kan", .2)]
SOFT = ("time", "date", "greet", "thanks", "who", "help", "how", "joke", "night", "morning", "nevermind", "yes", "no", "unknown", "repeat", "q", "which", "all", "count", "measure", "weather", "timer_status")


def realize(cl, first=True):
    t = cl.text
    k = cl.labels[0][0]
    if k in SOFT or "<" not in t:
        if k in ("unknown", "yes", "no", "repeat", "nevermind"):
            return conj(t, "imp")
        pre = W([("", 85), ("kan du säga ", 1 if k in SOFT and k not in ("greet", "thanks") else 0), ("hallå ", .5), ("du ", 1), ("vet du ", .8 if k in SOFT and k not in ("greet", "thanks", "night") else 0), ("eh ", .5), ("hej ", .5), ("kan du kolla ", .7 if k in ("q", "which", "all", "measure") else 0), ("alltså ", .3), ("jag undrar ", .4 if k in ("q", "measure", "weather") else 0), ("säg mig ", 1 if k in ("q", "which", "all", "measure", "weather") else 0), ("säg mig, ", .7 if k in ("q", "which", "all", "measure", "weather") else 0), ("kan du berätta ", .5 if k in ("q", "measure", "weather") else 0)]) if first else ""
        return pre + conj(t, "imp") + (W([("", 95), (" tack", 2), (" nu", 1), (", tack", 1), (" svara ja eller nej", 1.2 if k in ("q", "which", "all") else 0), (" ja eller nej", .4 if k in ("q", "which", "all") else 0)]) if k not in ("greet", "thanks") else "")
    begins = t.startswith("<")
    if first and begins and P(.035) and not any(isinstance(z, str) and z in ("<q>", "<msg>", "<cmd>", "<i>") for z in cl.labels[-1]):
        if P(.4):
            return c(WHY_PRE) + conj(t, "imp")
        return (conj(t, "imp") if P(.6) else "kan du " + conj(t, "inf")) + c(WHY_K.get(k) or WHY_POST if P(.6) else WHY_POST)
    if not begins or P(.72):
        return (W(PRE_IMP) if first else "") + conj(t, "imp") + W(POST)
    if P(.88) or not first:
        return c(PRE_INF) + conj(t, "inf") + W(POST)
    return c(PRE_PRES) + conj(t, "pres") + W(POST)


WHY_PRE = ["jag ska laga mat så ", "vi ska äta så ", "det börjar bli mörkt så ", "barnen ska sova så ", "vi åker nu så ", "jag går och lägger mig så ", "vi ska titta på film så ", "jag är hemma nu så ", "det är sent så ", "vi är klara här så ", "jag kommer strax så ", "gästerna kommer snart så ", "jag hittar inte knappen "]
WHY_POST = [" jag ska sova", " vi ska äta nu", " barnen sover", " vi går nu", " jag ska jobba", " jag går ut nu", " vi är klara där", " jag orkar inte gå dit", " det är ingen där", " jag har händerna fulla", " innan vi går", " när du ändå är igång", " så vi kan sova", " om du kan"]
WHY_K = {"vol_up": [" musiken är för låg", " jag hör inget", " det är så lågt"], "vol_down": [" musiken är för hög", " det är så högt", " vi kan inte prata"], "dim_up": [" jag ser inget", " det är för mörkt", " jag ska läsa"], "dim_down": [" det är för ljust", " det skär i ögonen", " vi ska titta på film"],
         "on": [" det är mörkt", " jag ser inget", " det är så mörkt"], "climate_up": [" det är kallt", " jag fryser"], "climate_down": [" det är för varmt", " vi svettas"], "play_media": [], "timer_start": []}


def second(cl):
    """Följdsats: 'och sen släcker du …' eller 'och släck …'."""
    m = re.match(r"<([^<>]+)>(.*)", cl.text)
    if m and P(.15):
        return c(["sen ", "sedan ", "efter det "]) + VERBS.get(m[1], (m[1], m[1]))[1] + " du" + conj(m[2], "imp")
    return conj(cl.text, "imp")


def example(hm, here):
    for _ in range(40):
        g = G(hm, here)
        if P(.22):
            n = W([(2, 8), (3, 2), (4, .4)])
            cls = []
            for j in range(n):
                x = None
                if j and P(.18) and cls[-1].labels[-1][0] in ("on", "off", "dim", "color") and any(isinstance(z, tuple) and z[0] == "C" for z in cls[-1].labels[-1]):
                    x = g.follow()
                    while x.labels[0][0] in ("repeat", "up", "down"):
                        x = g.follow()
                x = x or getattr(g, W(COMB))()
                if x is None:
                    break
                cls.append(x)
            if len(cls) < 2:
                continue
            if P(.12) and len(cls) == 2:                                      # ellips: "sätt X på 20 och Y på 50 procent"
                a, l1 = g.light_target(.5, False)
                b, l2 = g.light_target(.5, False)
                if not a or not b or l1 == l2:
                    continue
                if P(.6):
                    (n1, k1), (n2, k2) = g.num(c([5, 10, 20, 25, 30, 40, 50])), g.num(c([15, 35, 45, 60, 70, 80, 90, 100]))
                    u1, u2 = c([("", ""), (" procent", " procent"), ("", " procent")])
                    v, p = c([("dimra", "till"), ("sätt", "på"), ("dimra", "på"), ("sätt", "till"), ("sänk", "till"), ("ställ", "på")])
                    txt, lab = f"{v} {a} {p} {n1}{u1} och {b} {p} {n2}{u2}", [["dim", *l1, "<v>", k1], ["dim", *l2, "<v>", k2]]
                else:
                    txt, lab = c([(f"släck {a} men tänd {b}", [["off", *l1], ["on", *l2]]), (f"tänd {a} men släck {b}", [["on", *l1], ["off", *l2]]), (f"tänd {a} och släck {b}", [["on", *l1], ["off", *l2]])])
            else:
                j = W([(" och ", 6), (", ", 1), (" och sen ", 1), (" och sedan ", .4), (" samt ", .2), (" plus ", .1), (" , ", .1), (" och också ", .1), (" och även ", .1)])
                parts = [realize(cls[0])] + [second(x) for x in cls[1:]]
                txt = (", ".join(parts[:-1]) + (c([" och ", ", ", " och sen ", ", och "])) + parts[-1]) if len(parts) > 2 else parts[0] + j + parts[1]
                txt = txt.replace("och sen sen", "och sen").replace("och sedan sen", "och sen").replace("sen efter det", "efter det").replace("sen sedan", "sedan").replace("sedan sedan", "sedan")
                lab = [y for x in cls for y in x.labels]
            if any(y[0] == "unknown" for y in lab):
                continue
        else:
            cl = getattr(g, W(KIND))()
            if cl is None:
                continue
            txt, lab = realize(cl), cl.labels
        r = finish(hm, txt, lab)
        if r:
            return r
    return finish(hm, "tack", [["thanks"]])


TYPO = {"o": "åa", "å": "oa", "ä": "e", "e": "äi", "ö": "o", "a": "ä", "i": "e", "y": "i", "u": "o", "k": "g", "g": "k", "t": "d", "d": "t", "b": "p", "p": "b", "s": "z", "c": "k", "v": "f", "m": "n", "n": "m", "r": "", "l": ""}
DIAL = {"lamporna": ["lampera", "lamperna", "lamporn"], "ljuset": ["ljust", "jusett", "juset", "lyset"], "ljus": ["jus"], "källaren": ["källarn"], "sovrummet": ["sovrumet", "sov rummet"], "badrummet": ["badrumet"], "och": ["å", "o", "åsså"], "till": ["ti", "til"], "mycket": ["mycke"], "något": ["nåt"], "någon": ["nån"], "temperaturen": ["tempraturen", "tempen"], "sedan": ["sen"], "det": ["de"], "är": ["e"], "dammsugaren": ["dammsugarn", "damsugaren"], "volymen": ["volumen"], "procent": ["prosent"], "tänd": ["tänn", "tend"], "släck": ["släk", "släkt", "slack"], "köket": ["kökett", "tjöket"], "inköpslistan": ["inköps listan"], "vardagsrummet": ["vardasrummet", "vardagsrumet"], "belysningen": ["belysninga"], "stäng": ["steng"], "sätt": ["sett"], "dörren": ["dörrn"], "klockan": ["klockarn"], "fönstret": ["fönsteret"]}


def noise(words):
    """Taligenkänningsfel: isärskrivning, hopskrivning, ljudlika bokstäver, dialekt, tvekljud."""
    out = []
    for w, tags in words:
        r = random.random()
        if w in DIAL and r < .09:
            for x in c(DIAL[w]).split():
                out.append((x, tags))
            continue
        if r < (.03 if len(w) > 6 else .015) and len(w) > 4 and w.isalpha():
            i = random.randrange(1, len(w))
            w = w[:i] + (c(TYPO[w[i]]) if TYPO.get(w[i]) else "") + w[i + 1:]
        elif r < (.045 if len(w) > 6 else .022) and len(w) > 5 and w.isalpha():
            i = random.randrange(1, len(w) - 1)
            w = w[:i] + w[i + 1:]
        elif r < .085 and len(w) > 7 and w.isalpha():
            i = split_point(w)
            out += [(w[:i], tags), (w[i:], tags)]
            continue
        elif r < .088:
            out.append((c(["eh", "öh", "liksom", "typ", "ehm", "alltså", "äh"]), frozenset()))
        out.append((w, tags))
    if P(.012) and len(out) > 4 and not out[0][1]:
        out = out[1:]
    return out


_HEADS = ("rummet", "lampan", "lampa", "lamporna", "belysningen", "listan", "listen", "dörren", "fönstret", "timern", "timer", "maskinen", "sugaren", "bordet", "porten", "slingan", "våningen", "vattnet", "batteriet", "rum", "ljuset", "gardinen", "gardinerna", "kontoret", "stugan", "boken", "papper", "mjölk")


def split_point(w):
    for h in _HEADS:
        if w.endswith(h) and len(w) - len(h) >= 3:
            return len(w) - len(h)
    return random.randrange(3, len(w) - 2)


def finish(hm, txt, lab):
    """Text med markeringar + etiketter -> ord och symbol-id."""
    if any(b in txt.lower() for b in BANNED):
        return None
    words, act = [], []
    for w in txt.replace(",", " , ").split():
        if w[0] == "⟦":
            act.append(int(w[1:]))
        elif w[-1] == "⟧":
            act.remove(int(w[:-1]))
        else:
            words.append((w, frozenset(act)))
    drop = P(.5)
    words = [x for x in words if not (drop and x[0] == ",")]
    while words and words[-1][0] == ",":
        words.pop()
    if P(.55):
        words = noise(words)
    s, spans = "", {}
    for w, tags in words:
        if s and w != ",":
            s += " "
        a = len(s)
        s += w
        for t in tags:
            x = spans.setdefault(t, [a, 0])
            x[1] = len(s)
    toks = tokenize(s)
    if not toks or len(toks) > 38:
        return None
    C = len(hm.home.cands)
    w0 = V + C

    def cover(t):
        a, b = spans[t]
        ix = [i for i, k in enumerate(toks) if k.start < b and k.end > a and k.text != ","]
        return (ix[0], ix[-1]) if ix else None
    ids = []
    for fi, fr in enumerate(lab):
        if fi:
            ids.append(FID["<sep>"])
        tg = [x for x in fr[1:] if isinstance(x, tuple) and x[0] == "C"]
        order, xs = [], False
        for x in fr[1:]:
            if x == "x":
                xs = True
            order.append(x)
        # kanonisk ordning: pekare, same/home, d/dc/st, undantag, övrigt
        head = [x for x in order[: order.index("x")] if isinstance(x, tuple) and x[0] == "C"] if xs else tg
        head = list(dict.fromkeys(head))
        rest = [x for x in order if not (isinstance(x, tuple) and x[0] == "C") and x != "x"]
        ex = [x for x in order[order.index("x"):] if isinstance(x, tuple) and x[0] == "C"] if xs else []
        flags = [x for x in rest if isinstance(x, str) and (x in ("same", "home") or x[:2] in ("d:", "dc", "st"))]
        rest = [x for x in rest if x not in flags]
        ids.append(FID[fr[0]])
        ids += [V + x[1] for x in head]
        ids += [FID[x] for x in sorted(flags, key=lambda x: ("same home".split() + ["d:", "dc", "st"]).index(x if x in ("same", "home") else x[:2]))]
        if ex:
            ids += [FID["x"]] + [V + x[1] for x in ex]
        for x in rest:
            if isinstance(x, str):
                ids.append(FID[x])
            else:
                if x[1] not in spans or not (cv := cover(x[1])):
                    return None
                if x[0] == "N":
                    ns = [i for i in range(cv[0], cv[1] + 1) if toks[i].num is not None]
                    if len(ns) != 1:
                        return None
                    ids.append(w0 + ns[0])
                else:
                    ids += [w0 + cv[0], w0 + cv[1]]
    if len(ids) > 46 or len(ids) != len([x for x in ids if x is not None]):
        return None
    return s, ids


if __name__ == "__main__":
    import time
    from tjelvar.schema import decode, FIXED
    from tjelvar.home import resolve
    random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    t = time.time()
    n = 0
    sz = []
    for _ in range(6):
        hm = H()
        sz.append(len(hm.home.cands))
        for _ in range(12):
            here = c(hm.real) if P(.6) else None
            s, ids = example(hm, here)
            fr = decode(ids, len(hm.home.cands), tokenize(s), s)
            def nm(i): x = hm.home.cands[i]; return ("@" if x.kind != "entity" else "") + " ".join(x.words)
            print(f"[{here}] {s}\n     " + " ; ".join(" ".join([f.intent, *("«%s»" % nm(i) for i in f.targets), *(["SAMMA"] if f.same else []), *(["HEMMET"] if f.home else []), *(["UTOM", *(nm(i) for i in f.excl)] if f.excl else []), *(f"{k}={v}" for k, v in f.slots.items())]) for f in fr))
    print(sz)
    t = time.time()
    hs = [H() for _ in range(20)]
    print("hem/s", 20 / (time.time() - t))
    t = time.time()
    for h_ in hs:
        for _ in range(100):
            example(h_, None)
    print("ex/s", 2000 / (time.time() - t))
