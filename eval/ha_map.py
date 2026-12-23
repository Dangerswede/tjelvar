"""Översätter Home Assistants intents till våra ramar, för facit i HA:s testsvit och för HA:s inbyggda tolk som baslinje."""
from eval.common import *
from tjelvar.schema import COLORS

SIMPLE = {"HassClimateSetTemperature": "climate_set", "HassClimateGetTemperature": "measure", "HassGetWeather": "weather", "HassMediaPause": "pause", "HassMediaUnpause": "play",
          "HassMediaNext": "next", "HassMediaPrevious": "prev", "HassSetVolume": "vol_set", "HassMediaPlayerMute": "mute", "HassMediaPlayerUnmute": "unmute", "HassVacuumStart": "vac_start",
          "HassVacuumReturnToBase": "vac_dock", "HassVacuumCleanArea": "vac_area", "HassNevermind": "nevermind", "HassBroadcast": "broadcast", "HassListAddItem": "list_add",
          "HassShoppingListAddItem": "list_add", "HassListCompleteItem": "list_done", "HassShoppingListCompleteItem": "list_done", "HassListRemoveItem": "list_remove", "HassStartTimer": "timer_start", "HassCancelTimer": "timer_cancel",
          "HassCancelAllTimers": "timer_cancel_all", "HassIncreaseTimer": "timer_inc", "HassDecreaseTimer": "timer_dec", "HassPauseTimer": "timer_pause",
          "HassUnpauseTimer": "timer_resume", "HassTimerStatus": "timer_status", "HassGetCurrentDate": "date", "HassGetCurrentTime": "time", "HassSetPosition": "setpos",
          "HassFanSetSpeed": "fan_speed", "HassMediaSearchAndPlay": "play_media", "HassSetVolumeRelative": "vol_up"}
COL = {"vit": "white", "röd": "red", "grön": "green", "blå": "blue", "gul": "yellow", "lila": "purple", "rosa": "pink", "turkos": "turquoise", "brun": "brown", "svart": "black"}
TK = {"hours": "h", "minutes": "m", "seconds": "s", "start_hours": "sh", "start_minutes": "sm", "start_seconds": "ss"}


def first(x):
    return x[0] if isinstance(x, list) else x


def ha2frame(intent, slots, home):
    s = {k: first(v) for k, v in (slots or {}).items()}
    f = Frame(SIMPLE.get(intent, "unknown"))
    nm = s.get("name")
    timer = "Timer" in intent
    if nm is not None and not timer:
        f.targets += [nm] if isinstance(nm, int) else [i for i, c in enumerate(home.cands) if c.kind == "entity" and any(home.by_id[r].name.lower() == str(nm).lower() for r in c.refs)]
    for k in ("area", "floor"):
        if k in s:
            f.targets += [i for i, c in enumerate(home.cands) if c.kind == k and c.refs[0].lower() == str(s[k]).lower()][:1]
    d = s.get("domain")
    if d is None and nm is not None and f.targets:
        d = home.by_id[home.cands[f.targets[0]].refs[0]].domain
    dc = s.get("device_class")
    if intent in ("HassTurnOn", "HassTurnOff"):
        on = intent.endswith("On")
        f.intent = {"cover": ("close", "open"), "valve": ("close", "open"), "lock": ("unlock", "lock")}.get(d, ("off", "on"))[on]
        if nm is None and d:
            f.slots["d"] = d
        if dc and nm is None:
            f.slots["dc"] = {"shade": "blind"}.get(dc, dc)
    elif intent == "HassSetPosition" and dc and nm is None:
        f.slots["dc"] = {"shade": "blind"}.get(dc, dc)
    elif intent == "HassLightSet":
        if "brightness" in s:
            f.intent, f.slots["v"] = "dim", float(s["brightness"])
        elif "color" in s:
            f.intent, f.slots["c"] = "color", COL.get(s["color"], s["color"])
        elif "temperature" in s:
            f.intent, f.slots["k"] = "temp", s["temperature"]
        f.slots["d"] = "light"
    elif intent == "HassGetState":
        f.intent = "q" if nm is not None else "which"
        if nm is None:
            f.slots.update({k: v for k, v in (("d", d), ("dc", dc), ("st", s.get("state"))) if v})
            if dc:
                f.slots.pop("d", None)
    elif intent == "HassClimateGetTemperature":
        f.slots["dc"] = "temperature"
    elif intent == "HassRespond":
        f.intent = "prat"
    for a, b in (("position", "v"), ("temperature", "v"), ("volume_level", "v"), ("percentage", "v"), ("item", "i"), ("message", "msg"), ("search_query", "q"), ("conversation_command", "cmd")):
        if a in s and intent != "HassLightSet":
            f.slots[b] = float(s[a]) if b == "v" else s[a]
    if intent == "HassVacuumStart" and ("floor" in s or "area" in s):
        f.intent = "vac_area"
    if timer:
        for a, b in TK.items():
            if a in s:
                f.slots[b] = float(s[a])
        if nm is not None:
            f.slots["n"] = str(nm).strip()
    return f


CHAT = {"greet", "thanks", "who", "help", "how", "joke", "night", "morning", "yes", "no", "unknown", "nevermind"}


def same_ha(home, gold, pred):
    """Tolerant jämförelse mot HA-facit: rätt åtgärd, rätt mål, rätt värden. Räckvidd utan rum jämställs med 'hemmet'."""
    if len(pred) != 1:
        return False
    if gold.intent == "prat":
        return pred[0].intent in CHAT - {"unknown", "nevermind"}

    def canon(f):
        f = Frame(f.intent, list(f.targets), list(f.excl), f.same, f.home or not f.targets, dict(f.slots))
        o = resolve(home, [f])[0]
        k = norm(o)
        a = dict(k[2]) if len(k) > 2 else {}
        if k[0] in ("fråga", "all", "count"):
            k = ("fråga", *k[1:])
            a.pop("st", None)
        a.pop("day", None), a.pop("asp", None)
        if isinstance(a.get("k"), (int, float)):
            a["k"] = float(a["k"])
        ents = any(home.cands[i].kind == "entity" for i in f.targets)
        dc = {"shutter": "blind", "shade": "blind", "garage_door": "garage"}.get(o.args.get("dc") or f.slots.get("dc"), o.args.get("dc") or f.slots.get("dc"))
        if len(k) == 2:
            return k, None, None
        return (k[0], tuple(sorted(a.items()))), tuple(sorted(o.ids)), (tuple(sorted(home.cands[i].refs[0] for i in f.targets if home.cands[i].kind != "entity")), None if ents else (o.args.get("_d") if not dc else None), dc)
    g, p = canon(gold), canon(pred[0])
    return g[0] == p[0] and ((g[1] and g[1] == p[1]) or (not g[1] and g[2] == p[2]) or (not g[1] and not p[1] and g[2][0] == p[2][0] and g[2][1] in (None, p[2][1])))
