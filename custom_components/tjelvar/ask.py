"""Åtgärder som fråga: "Ska jag låsa upp ytterdörren?"."""

from __future__ import annotations

from .core import replies
from .core.home import Home, Op


def risky(home: Home, op: Op) -> bool:
    """Sådant som släpper in någon i huset kräver ett ja."""
    if op.act == "unlock" or op.act == "open" and any(home.by_id[i].domain == "lock" for i in op.ids):
        return True
    return op.act in ("open", "setpos") and any(home.by_id[i].dclass in ("garage", "garage_door", "gate", "door") for i in op.ids)


_INF = {"on": "tända", "off": "släcka", "toggle": "växla", "dim": "dimra", "dim_up": "höja ljuset", "dim_down": "sänka ljuset", "color": "byta färg", "temp": "ändra ljuset", "open": "öppna", "close": "stänga", "stop": "stoppa", "lock": "låsa",
        "unlock": "låsa upp", "setpos": "ställa in", "climate_set": "ställa värmen på", "climate_up": "höja värmen", "climate_down": "sänka värmen", "vac_start": "starta dammsugaren", "vac_dock": "skicka hem dammsugaren",
        "vac_area": "dammsuga", "play": "spela musik", "pause": "pausa musiken", "next": "byta låt", "prev": "ta förra låten", "vol_set": "ställa volymen på", "vol_up": "höja volymen", "vol_down": "sänka volymen",
        "mute": "tysta ljudet", "unmute": "sätta på ljudet", "timer_start": "starta en timer", "timer_cancel": "ta bort timern", "fan_speed": "köra"}
_UTAN = {"climate_up", "climate_down", "vac_start", "vac_dock", "play", "pause", "next", "prev", "vol_up", "vol_down", "mute", "unmute", "timer_cancel"}       # säger redan vad det gäller


_FARG = {"vit": "vitt", "röd": "rött", "grön": "grönt", "blå": "blått", "gul": "gult", "turkos": "turkost"}


def ask(home: Home, op: Op) -> str:
    """Åtgärden i infinitiv: "släcka i köket"."""
    a, v = op.act, _INF.get(op.act, "göra det")
    es = [home.by_id[i] for i in op.ids]
    ent = op.scope == "entity" or not op.places and op.scope != "home" and 1 <= len(es) <= 3
    rum = f" {replies.where(op.places)}" if op.places and op.scope == "area" else ""
    if a in ("on", "off") and any(e.domain != "light" for e in es):
        if all(e.domain in ("cover", "valve") for e in es):
            v = {"on": "öppna", "off": "stänga"}[a]
        else:
            v = {"on": "sätta på", "off": "stänga av"}[a] if any(e.domain not in ("scene", "script") for e in es) else "köra"
    if a in ("climate_set", "vol_set"):
        return f"{v} {replies.num(op.args['v'])} {'grader' if a == 'climate_set' else 'procent'}{rum}"
    if a == "timer_start":
        return f"{v} på {replies.dur(op.args.get('h', 0) * 3600 + op.args.get('m', 0) * 60 + op.args.get('s', 0))}"
    if a == "play_media":
        return f"spela {op.args.get('q')}"
    if a == "broadcast":
        return f"ropa ut: {op.args.get('msg')}"
    if a.startswith("list_"):
        return {"list_add": f"lägga till {op.args.get('i')}", "list_remove": f"ta bort {op.args.get('i')}", "list_done": f"bocka av {op.args.get('i')}"}[a]
    if a in ("lock", "unlock"):
        return f"{v} {replies._lockname(es)}"
    if es and all(e.domain == "lawn_mower" for e in es):
        v = v.replace("dammsugaren", "gräsklipparen").replace("musiken", "gräsklipparen")
    n = op.args.get("v")
    med = f" med {replies.num(n)} {'grader' if a.startswith('climate') and n != 1 else 'grad' if a.startswith('climate') else 'procent'}" if n and a.endswith(("_up", "_down")) else ""
    if a in _UTAN:
        return v + rum + med
    x = op.args.get("_x")
    ut = f" utom {replies.names((replies.in_area(n) if n in home.areas else replies.title(home.by_id[n]) if n in home.by_id else n) for n in x)}" if x else ""
    if a in ("dim_up", "dim_down", "color", "temp"):
        c = replies._COL.get(op.args.get("c"), "") if a == "color" else ""
        return f"{v} {'på ' + replies.names(replies.title(e) for e in es) if ent else 'i hela huset' if op.scope == 'home' else replies.where(op.places)}{ut}" + (f" till {_FARG.get(c, c)}" if c else med)
    tail = replies.names(replies.title(e) for e in es) if ent else "i hela huset" if op.scope == "home" else replies.where(op.places)
    return f"{v} {tail}{ut}" + (f" till {replies.num(op.args['v'])} procent" if a == "dim" else f" på {replies.num(op.args['v'])} procent" if a in ("setpos", "fan_speed") else "")
