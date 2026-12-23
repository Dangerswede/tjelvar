"""Läser facit, bygger hem och jämför på UTFALL: samma åtgärd på samma enheter med samma värden."""
import re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tjelvar.home import Entity, Home, Op, resolve
from tjelvar.schema import Frame
from tjelvar.text import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
DOMS = {"light", "switch", "media_player", "lock", "binary_sensor", "sensor", "climate", "vacuum", "cover", "fan"}
KEYS = "e a f d dc x v st c k h m s sh sm ss n i q msg cmd miss day asp".split()
NUM = {"v", "h", "m", "s", "sh", "sm", "ss"}


def parse_spec(s, home):
    """-> lista av alternativ, var och en en lista ramar"""
    alts = []
    for alt in re.split(r"\s\|\s", s):
        combos = [[]]
        for fr in alt.split(" ; "):
            p = re.split(rf"\s+(?=(?:{'|'.join(KEYS)})=|home\b|same\b)", fr.strip())
            opts = [Frame(p[0])]
            for x in p[1:]:
                if x in ("home", "same"):
                    for o in opts:
                        setattr(o, x, True)
                    continue
                k, v = x.split("=", 1)
                if k in ("e", "a", "f", "x"):
                    new = []
                    for o in opts:
                        for vv in v.split("|"):
                            ix = []
                            for nm in vv.split("+"):
                                dom = None
                                if "/" in nm and nm.rsplit("/", 1)[1] in DOMS:
                                    nm, dom = nm.rsplit("/", 1)
                                hit = [i for i, c in enumerate(home.cands) if (c.kind != "entity" and k in ("a", "f", "x") and c.refs[0] == nm) or
                                       (c.kind == "entity" and k in ("e", "x") and any(home.by_id[r].name == nm and (not dom or home.by_id[r].domain == dom) for r in c.refs))]
                                assert hit, (nm, s)
                                ix += hit[:1] if k != "e" else hit
                            q = Frame(o.intent, list(o.targets), list(o.excl), o.same, o.home, dict(o.slots))
                            (q.excl if k == "x" else q.targets).extend(ix)
                            new.append(q)
                    opts = new
                else:
                    for o in opts:
                        o.slots[k] = float(v) if k in NUM or (k == "k" and v.isdigit()) else v
            combos = [c + [o] for c in combos for o in opts]
        alts += combos
    return alts


def norm(op: Op):
    act, a = op.act, {k: v for k, v in op.args.items() if not k.startswith("_") and k != "dc"}
    if op.problem == "missing":
        return (act, "missing")
    if act in ("q", "which", "measure"):
        act = "fråga"
        if a.get("st") in ("on", "open", "unlocked"):
            a.pop("st")
    if act in ("greet", "thanks", "who", "help", "how", "joke", "night", "morning", "prat"):
        return (act,)
    if act.startswith("timer"):
        tot = a.pop("h", 0) * 3600 + a.pop("m", 0) * 60 + a.pop("s", 0)
        so = a.pop("sh", 0) * 3600 + a.pop("sm", 0) * 60 + a.pop("ss", 0)
        a.update(tot=tot, so=so)
        if isinstance(a.get("n"), str):                  # integrationen matchar timernamn oavsett böjning
            a["n"] = re.sub(r"(?:en|n)$", "", a["n"].lower())
    for k, v in a.items():
        if isinstance(v, str):
            a[k] = " ".join(t.text for t in tokenize(v))
        elif isinstance(v, float):
            a[k] = round(v, 2)
    return (act, tuple(sorted(op.ids)), tuple(sorted(a.items())), op.problem, op.places if act == "vac_area" else ())


def ops_key(home, frames, here, last=None):
    return sorted(map(repr, map(norm, resolve(home, frames, here, last))))
