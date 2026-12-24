"""Svarar på svenska. Allt som sägs byggs av verkliga tillstånd, så att svaret aldrig kan hittas på."""
from __future__ import annotations

import random
import re
from datetime import datetime

from .home import Entity, Home, Op, is_bell
from .morph import _BARE, area_definite, definite, in_area as _in_area

_LAMP = ("lampa", "belysning", "list", "slinga", "krona", "spotlight", "pendel", "plafond", "stjärna", "lykta", "spot", "armatur", "fläkt",
         "brytare", "uttag", "persienn", "gardin", "markis", "port", "dörr", "fönster", "maskin", "pump", "sugare", "bänk", "bord", "hylla", "lista")
_N = ["inga", "en", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv"]
_DAY = ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"]
_MON = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november", "december"]


# Rum med engelska namn får svenska svar: "i köket", inte "i kitchen"
_ROOMS = {a.strip(): b.strip() for a, b in (x.split("=") for x in """attic=Vind; back yard=Baksidan; backyard=Baksidan; balcony=Balkong; barn=Lada; basement=Källare; bathroom=Badrum; bedroom=Sovrum; bedroom 1=Sovrum 1; bedroom 2=Sovrum 2; bedroom 3=Sovrum 3; boiler room=Pannrum;
cabin=Gäststuga; cellar=Källare; children's room=Barnrum; cinema=Mediarum; closet=Klädkammare; common room=Allrum; conservatory=Uterum; corridor=Korridor; cottage=Stuga; deck=Altan; dining area=Matrum; dining
room=Matsal; dock=Brygga; downstairs bathroom=Nedre badrummet; downstairs hallway=Nedre hallen; entrance=Entré; entry=Entré; family room=Allrum; front hall=Entré; front yard=Framsidan; frontyard=Framsidan;
furnace room=Pannrum; game room=Spelrum; garden=Trädgård; greenhouse=Växthus; guest bathroom=Gästtoalett; guest house=Gäststuga; guest room=Gästrum; guest toilet=Gästtoalett; guestroom=Gästrum; hallway=Hall;
hobby room=Hobbyrum; home gym=Gym; home office=Hemmakontor; jetty=Brygga; kids room=Barnrum; kitchen=Kök; laundry=Tvättstuga; laundry room=Tvättstuga; library=Bibliotek; living room=Vardagsrum;
livingroom=Vardagsrum; lounge=Vardagsrum; main bedroom=Stora sovrummet; master bedroom=Stora sovrummet; media room=Mediarum; music room=Musikrum; nursery=Barnrum; office=Kontor; outdoor=Ute; outdoors=Ute;
outside=Ute; pantry=Skafferi; patio=Uteplats; play room=Lekrum; playroom=Lekrum; porch=Veranda; sauna=Bastu; server room=Serverrum; shed=Förråd; shower=Duschrum; shower room=Duschrum; small bedroom=Lilla
sovrummet; stable=Stall; stairs=Trapphus; stairway=Trapphus; stairwell=Trapphus; storage=Förråd; storage room=Förråd; study=Arbetsrum; sunroom=Uterum; tech room=Teknikrum; terrace=Terrass; toilet=Toalett; upper
hall=Övre hallen; upstairs bathroom=Övre badrummet; upstairs hallway=Övre hallen; utility room=Teknikrum; walk-in closet=Klädkammare; washroom=Tvättrum; wc=Toalett; wine cellar=Vinkällare; workshop=Verkstad;
yard=Trädgård""".replace("\n", " ").split(";"))}


def in_area(a: str) -> str:
    return _in_area(_ROOMS.get(a.lower(), a))


def num(v, dec=1) -> str:
    v = round(float(v), dec)
    return (str(int(v)) if v == int(v) else str(v)).replace(".", ",")


def names(xs) -> str:
    xs = list(dict.fromkeys(xs))
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " och " + xs[-1] if xs else ""


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def title(e: Entity) -> str:
    """Enhetens namn som det låter i en mening: 'Golvlampa' -> 'golvlampan', 'Olles säng' -> 'Olles säng'."""
    n = re.sub(r"\s*(\([^)]*\)|\[[^\]]*\])", "", e.name).replace("_", " ").replace("  ", " ").strip()
    p = n.split()
    if len(p) > 1 and p[-1].lower() == "lampa" and e.domain == "light" and not p[0].lower().endswith("s"):
        n = " ".join(p[:-1])
        p = p[:-1]
    if e.area and len(p) > 1:                          # "Stjärnlampa kontor" -> "stjärnlampan på kontoret"
        al = e.area.lower().replace("é", "e").split()
        lo = [x.lower().replace("é", "e") for x in p]
        rest = p[:-len(al)] if lo[-len(al):] == al else p[len(al):] if lo[:len(al)] == al else None
        if rest and len(rest) == 1 and rest[0].lower().endswith(_LAMP) and rest[0][1:].islower():
            return f"{definite(rest[0])} {in_area(e.area)}"
    if len(p) == 1 and p[0].lower().endswith(_LAMP) and p[0][1:].islower():
        return definite(p[0])
    if len(p) == 2 and p[1].isdigit() and p[0][1:].islower():
        return n.lower()
    return n if len(p) > 1 or not n[1:].islower() else n.lower()


def where(places) -> str:
    return names(in_area(p) if p[-1:] != "n" or p.lower() in _BARE else in_area(p) for p in places)


def dur(sec: float) -> str:
    sec = int(round(sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    out = []
    if h:
        out.append("en timme" if h == 1 else f"{h} timmar")
    if m:
        out.append("en minut" if m == 1 else f"{m} minuter")
    if s and not h:
        out.append("en sekund" if s == 1 else f"{s} sekunder")
    return names(out) or "ett ögonblick"


_COL = {"white": "vit", "red": "röd", "green": "grön", "blue": "blå", "yellow": "gul", "orange": "orange", "purple": "lila", "pink": "rosa",
        "turquoise": "turkos", "brown": "brun"}
_PL = {"vit": "vita", "röd": "röda", "grön": "gröna", "blå": "blå", "gul": "gula", "brun": "bruna"}
_KIND = {"light": ("lampa", "lampor"), "fan": ("fläkt", "fläktar"), "cover": ("solskydd", "solskydd"), "media_player": ("spelare", "spelare"), "switch": ("brytare", "brytare"),
         "lock": ("dörr", "dörrar"), "climate": ("termostat", "termostater"), "window": ("fönster", "fönster"), "door": ("dörr", "dörrar"),
         "opening": ("öppning", "öppningar"), "motion": ("rörelsesensor", "rörelsesensorer"), "blind": ("persienn", "persienner"), "curtain": ("gardin", "gardiner"), "person": ("person", "personer")}


def done(home: Home, op: Op) -> str:
    """Kvittens på en utförd åtgärd."""
    es = [home.by_id[i] for i in op.ids]
    one = title(es[0]) if len(es) == 1 else names(title(e) for e in es) if len(es) <= 3 else f"{_n(len(es))} enheter"
    ent = op.scope == "entity" or not op.places and op.scope != "home"
    pl = "" if ent else " i hela huset" if op.scope == "home" else " " + where(op.places)
    v, lit = op.args.get("v"), op.args.get("_d") in ("light", None) and all(e.domain == "light" for e in es)
    x = op.args.get("_x")
    ut = f" utom {names((in_area(n) if n in home.areas else title(home.by_id[n]) if n in home.by_id else n) for n in x)}" if x else ""
    many = len(es) > 1
    a = op.act
    if a in ("on", "off"):
        if es and all(e.domain in ("scene", "script", "automation") for e in es):
            return f"Kör {names(e.name.strip() for e in es)}"
        w = ("tänt", "släckt") if lit else ("satt på", "stängt av")
        if ent:
            return f"Jag har {w[a == 'off']} {one}{ut}"
        what = "" if lit else {"fan": " fläktarna", "media_player": " musiken", "switch": " uttagen", "all": " allt"}.get(op.args.get("_d"), "")
        return f"Jag har {w[a == 'off']}{what}{pl}{ut}"
    tgt = one if ent else f"ljuset{pl}"
    if a == "dim":
        return f"{cap(tgt)} är på {num(v)} procent"
    if a in ("dim_up", "dim_down"):
        t = op.args.get("_now")
        return f"Jag {'höjde' if a == 'dim_up' else 'sänkte'} {tgt}" + (f" till {num(t, 0)} procent" if t is not None else "")
    if a == "color":
        c = _COL.get(op.args.get("c"), "")
        return f"{cap(tgt)} är nu {_PL.get(c, c) if ent and many else c + ('t' if not ent and c in ('röd', 'grön', 'gul', 'vit', 'turkos') else 'tt' if not ent and c == 'blå' else '')}".replace("rödt", "rött").replace("vitt", "vitt").replace("vit" + "t", "vitt")
    if a == "temp":
        k = op.args.get("k")
        return f"{cap(tgt)} är nu {({'warm': 'varmvitt', 'cool': 'kallvitt', 'neutral': 'neutralvitt'}.get(k) or num(k) + ' kelvin')}"
    if a in ("open", "close", "stop"):
        return f"{ {'open': 'Öppnar', 'close': 'Stänger', 'stop': 'Stoppar'}[a]} {one if ent or len(es) <= 3 else 'solskydden' + pl}"
    if a == "setpos":
        return f"Ställer {one} på {num(v)} procent"
    if a in ("lock", "unlock"):
        return f"Jag har {'låst' if a == 'lock' else 'låst upp'} {_lockname(es)}"
    if op.scope == "here":
        pl = ""
    if a == "climate_set":
        return f"Värmen är ställd på {num(v)} grader{pl if not ent else ''}"
    if a in ("climate_up", "climate_down"):
        t = op.args.get("_now")
        return f"Jag {'höjde' if a == 'climate_up' else 'sänkte'} värmen{f' till {num(t)} grader' if t is not None else ''}{pl if not ent else ''}"
    if a == "fan_speed":
        return f"{cap(one)} går på {num(v)} procent"
    if a == "vol_set":
        return f"Volymen är {num(v)} procent"
    if a in ("vol_up", "vol_down"):
        t = op.args.get("_now")
        return f"Volymen {'höjd' if a == 'vol_up' else 'sänkt'}{f' till {num(t, 0)} procent' if t is not None else ''}"
    if a == "play_media":
        return f"Spelar {op.args.get('q')}"
    if a == "pause" and es and es[0].domain in ("vacuum", "lawn_mower"):
        return f"{'Gräsklipparen' if es[0].domain == 'lawn_mower' else 'Dammsugaren'} är pausad"
    if a in ("play", "pause", "next", "prev", "mute", "unmute"):
        return {"play": "Musiken spelar", "pause": "Musiken är pausad", "next": "Nästa låt", "prev": "Förra låten", "mute": "Ljudet är av", "unmute": "Ljudet är på"}[a]
    if a in ("vac_start", "vac_dock"):
        return ("Gräsklipparen" if es and all(e.domain == "lawn_mower" for e in es) else "Dammsugaren") + (" är igång" if a == "vac_start" else " åker hem")
    if a == "vac_area":
        return f"Dammsugaren städar {where(op.places)}" if op.places else "Dammsugaren är igång"
    return "Klart"


def _lockname(es):
    if len(es) != 1:
        return "alla dörrar"
    n = es[0].name.strip()
    if "dörr" in n.lower() or "port" in n.lower() or "grind" in n.lower():
        return title(es[0])
    return f"dörren {in_area(es[0].area)}" if es[0].area else f"låset {n}"


def _n(k):
    return _N[k] if k < len(_N) else str(k)


# ---------------------------------------------------------------------------------------- frågor
_BS = {"door": ("öppen", "stängd"), "window": ("öppet", "stängt"), "opening": ("öppen", "stängd"), "garage_door": ("öppen", "stängd"), "lock": ("olåst", "låst"),
       "motion": ("ser rörelse", "ser ingen rörelse"), "occupancy": ("känner av någon", "känner inte av någon"), "presence": ("hemma", "borta"), "smoke": ("larmar", "larmar inte"),
       "moisture": ("känner av vatten", "är torr"), "plug": ("inkopplad", "urkopplad"), "battery_charging": ("laddar", "laddar inte"), "battery": ("har låg batterinivå", "har bra batterinivå"),
       "connectivity": ("uppkopplad", "frånkopplad"), "running": ("igång", "inte igång"), "problem": ("har ett problem", "har inga problem"), "power": ("har ström", "har ingen ström"), "light": ("tänd", "släckt")}
_ST = {"on": "på", "off": "av", "playing": "spelar", "paused": "pausad", "idle": "står still", "docked": "står i dockan", "cleaning": "städar", "mowing": "klipper", "returning": "är på väg hem", "error": "har ett fel",
       "locked": "låst", "unlocked": "olåst", "open": "öppen", "closed": "stängd", "opening": "öppnas", "closing": "stängs", "home": "hemma", "not_home": "borta", "ready": "redo", "run": "igång", "finished": "klar",
       "inactive": "inte igång", "not_charging": "laddar inte", "charging": "laddar", "connect_cable": "väntar på laddkabeln", "ready_for_charging": "redo att ladda", "none": "inget", "heat": "värmer", "cool": "kyler", "auto": "på auto",
       "delayedstart": "väntar på fördröjd start", "no_precipitation": "ingen nederbörd", "standby": "i viloläge", "disconnected": "frånkopplad", "connected": "ansluten", "normal": "normalt"}
_U = {"%": "procent", "°C": "grader", "W": "watt", "kW": "kilowatt", "kWh": "kilowattimmar", "Wh": "wattimmar", "km": "kilometer", "m": "meter", "SEK/kWh": "kronor per kilowattimme",
      "min": "minuter", "h": "timmar", "lx": "lux", "ppm": "ppm", "A": "ampere", "V": "volt", "öre/kWh": "öre per kilowattimme", "m/s": "meter per sekund", "mil": "mil"}


_SUFFIX = re.compile(r"\s+(?:beräknad |återstående |elektrisk |uppskattad |batteriets )*(?:laddningsnivå|batterinivå|battery level|batteri|räckvidd|range|lås|låst|centrallås|stickkontakt|laddkabel|"
                     r"laddning|laddar|anslutning|städar|soc)(?:\s*\(soc\))?$", re.I)


def reading(e: Entity, now: datetime | None = None) -> str:
    """Ett tillstånd i löpande text."""
    n, s = title(e), (e.state or "").strip()
    if s in ("unavailable", "unknown", "", "None"):
        return f"jag får inget svar från {n} just nu" if s != "unknown" else f"{n} har inget värde just nu"
    if is_bell(e):
        return "det ringer på dörren" if s == "on" else "nej, det ringer inte på dörren"
    if e.domain == "light":
        b = e.attrs.get("brightness_pct")
        return f"{n} är {'tänd' if s == 'on' else 'släckt'}" + (f" på {num(b, 0)} procent" if s == "on" and b else "")
    own = _SUFFIX.sub("", n).strip() if len(n.split()) > 1 else n                # "Volvo Lås" -> "Volvo"
    if own and own != n:
        try:
            if e.dclass == "battery" and e.attrs.get("unit") == "%" and "mål" not in n.lower():
                return f"{own} har {num(s, 0)} procent"
            if e.dclass == "distance" and "räckvidd" in n.lower():
                v = float(s) / (1000 if e.attrs.get("unit") == "m" else 1)
                return f"{own} räcker {num(v, 0)} kilometer"
            if e.dclass == "timestamp":
                n = f"{own} klar" if False else n
        except ValueError:
            pass
        if e.domain == "binary_sensor" and e.dclass in ("lock", "plug", "battery_charging", "running", "connectivity"):
            n = own
    if e.domain == "binary_sensor":
        w = _BS.get(e.dclass, ("på", "av"))[s != "on"]
        if e.dclass == "opening" and "fönst" in e.name.lower():
            w = _BS["window"][s != "on"]
        verb = "" if w.split()[0] in ("ser", "känner", "larmar", "laddar", "har", "är") else "är "
        return f"{n} {verb}{w}"
    if e.domain == "media_player":
        t, a = e.attrs.get("media_title"), e.attrs.get("media_artist")
        if s == "playing" and t:
            return f"{n} spelar {t}" + (f" med {a}" if a else "")
    if e.domain == "climate":
        c, t = e.attrs.get("current_temperature"), e.attrs.get("temperature")
        return f"{n} är inställd på {num(t)} grader" + (f" och det är {num(c)} grader nu" if c else "") if t else f"{n} är {_ST.get(s, s)}"
    if e.domain == "lock":
        return f"{_lockname([e])} är {_ST.get(s, s)}"
    if e.dclass == "timestamp":
        try:
            t = datetime.fromisoformat(s)
            now = now or datetime.now(t.tzinfo)
            d = (t - now).total_seconds()
            return f"{n} är om {dur(d // 60 * 60)}, klockan {t.astimezone(now.tzinfo):%H.%M}" if 60 < d < 86400 else f"{n} är {_DAY[t.weekday()]} klockan {t:%H.%M}"
        except ValueError:
            pass
    try:
        v, u = float(s), e.attrs.get("unit") or ""
        if u in ("SEK/kWh", "kr/kWh", "öre/kWh"):
            return f"elen kostar {num(v, 2)} {'öre' if 'öre' in u else 'kronor'} per kilowattimme"
        if u == "m" and v >= 1000:
            v, u = v / 1000, "km"
        if u == "Wh" and v >= 1000:
            v, u = v / 1000, "kWh"
        big = u in ("km",) or abs(v) >= 100
        return f"{n} är {num(v, 0 if big or u in ('%', 'W') else 2 if 'SEK' in u else 1)} {_U.get(u, u)}".strip()
    except ValueError:
        w = _ST.get(s.lower(), s.replace("_", " ").lower() if s.islower() or "_" in s else s)
        verb = "" if w.split()[0] in ("spelar", "står", "städar", "är", "har", "laddar", "öppnas", "stängs", "väntar", "värmer", "kyler") else "är "
        return f"{n} {verb}{w}"


_ONLIKE = {"on": ("on", "playing", "open", "opening", "unlocked", "home", "cleaning"), "off": ("off", "idle", "closed", "locked", "standby", "paused"), "open": ("open", "on", "opening"), "closed": ("closed", "off"),
           "locked": ("locked",), "unlocked": ("unlocked", "open"), "home": ("home",), "away": ("not_home", "away")}


def answer(home: Home, op: Op, now: datetime | None = None) -> str:
    es = [home.by_id[i] for i in op.ids]
    live = [e for e in es if e.state not in ("unavailable", "unknown", None)]
    pl = " " + where(op.places) if op.places and op.scope == "area" else ""
    if op.act == "measure":
        dc = op.args.get("dc")
        vals = []
        for e in live:
            try:
                vals.append(float(e.state if e.domain == "sensor" else e.attrs.get("current_temperature")))
            except (TypeError, ValueError):
                pass
        word = {"temperature": "temperaturen", "humidity": "luftfuktigheten", "co2": "luftkvaliteten", "illuminance": "ljuset", "power": "elförbrukningen"}.get(dc, "det")
        if not vals and es:
            return cap(f"{word}{pl} går inte att läsa av just nu")
        if not vals:
            return cap(f"jag har ingen sensor för {word}{pl}")
        if len(op.places) != 1 and len(live) > 1:                      # hela huset: medelvärde av rumsgivare
            rooms = [(e, v) for e, v in zip(live, vals) if dc != "temperature" or 5 < v < 32]
            v = sum(x for _, x in rooms) / max(len(rooms), 1)
        else:
            v = vals[0]
        if dc == "temperature":
            return f"Det är {num(v)} grader{pl or ' inne'}"
        return cap(f"{word} är {num(v, 0)} {_U.get(live[0].attrs.get('unit') or '', live[0].attrs.get('unit') or '')}{pl}").replace("  ", " ")
    if op.act == "q":
        if not live:
            return cap(reading(es[0], now)) if es else "Den uppgiften finns inte i Home Assistant"
        return cap(names(reading(e, now) for e in live[:3]))
    kind = op.args.get("dc") or op.args.get("_d") or "light"
    sg, plr = _KIND.get(kind, ("enhet", "enheter"))
    st = op.args.get("st", "on")
    hit = [e for e in live if (e.state or "") in _ONLIKE.get(st, (st,))]
    adj = {"light": {"on": ("tänd", "tända"), "off": ("släckt", "släckta")}}.get(kind, {"on": ("på", "på"), "off": ("av", "av")}).get(st) or \
        {"open": ("öppen", "öppna"), "closed": ("stängd", "stängda"), "locked": ("låst", "låsta"), "unlocked": ("olåst", "olåsta"), "home": ("hemma", "hemma"), "away": ("borta", "borta")}.get(st, (st, st))
    if kind == "window" and st in ("open", "closed"):
        adj = {"open": ("öppet", "öppna"), "closed": ("stängt", "stängda")}[st]
    if not live and es:
        return cap(f"jag får inget svar från {names(title(e) for e in es[:3])} just nu")
    if not live:
        return f"Jag hittar inga {plr}{pl}"
    if kind == "motion":
        return cap(f"ja, det rör sig{pl or ' ' + names(in_area(e.area) for e in hit if e.area)}" if hit else f"nej, jag ser ingen rörelse{pl}")
    if kind == "media_player":
        t = [reading(e) for e in hit if e.state == "playing"]
        return cap(names(t)) if t else f"Nej, inget spelas{pl}"
    nm = names(title(e) + (f" {in_area(e.area)}" if not pl and e.area and e.area.lower() not in e.name.lower() else "") for e in hit[:5]) + (f" och {len(hit) - 5} till" if len(hit) > 5 else "")
    if op.act == "count":
        return cap(f"{_n(len(hit)) if hit else 'inga'} {sg if len(hit) == 1 else plr} är {adj[len(hit) != 1]}{pl}" + (f": {nm}" if 0 < len(hit) <= 5 else ""))
    if op.act == "all":
        miss = [e for e in live if e not in hit]
        if not miss:
            return cap(f"ja, alla {plr} är {adj[1]}{pl}")
        return cap(f"nej, {names(title(e) for e in miss[:4])} är inte {adj[len(miss) > 1]}")
    if not hit:
        return cap(f"nej, inga {plr} är {adj[1]}{pl}")
    return cap(f"{nm} är {adj[len(hit) > 1]}")


_COND = {"sunny": "soligt", "clear-night": "klart", "cloudy": "molnigt", "partlycloudy": "halvklart", "rainy": "regn", "pouring": "ösregn", "snowy": "snö", "snowy-rainy": "snöblandat regn", "fog": "dimma",
         "windy": "blåsigt", "windy-variant": "blåsigt och molnigt", "lightning": "åska", "lightning-rainy": "åska och regn", "hail": "hagel", "exceptional": "ovanligt väder"}


def weather(asp, day, cur: dict, fc: list[dict]) -> str:
    """cur = {condition, temperature, wind_speed}, fc = dagsprognoser {condition, temperature, templow, precipitation, wind_speed}"""
    c = lambda x: _COND.get(x, x or "okänt väder")
    if not day:
        t = cur.get("temperature")
        if asp == "temp":
            return f"Det är {num(t)} grader ute"
        if asp == "wind":
            return f"Det blåser {num((cur.get('wind_speed') or 0) / (3.6 if 'km' in (cur.get('wind_unit') or 'km/h') else 1), 0)} meter per sekund"
        wet = {"rain": ("rainy", "pouring", "lightning-rainy", "snowy-rainy"), "snow": ("snowy", "snowy-rainy")}.get(asp)
        if wet:
            w = "regnar" if asp == "rain" else "snöar"
            return f"Ja, det {w} nu" if cur.get("condition") in wet else f"Nej, det {w} inte just nu" + (f", men det väntas {num(fc[0]['precipitation'])} millimeter idag" if fc and (fc[0].get("precipitation") or 0) > .2 and asp == "rain" else "")
        return f"Det är {c(cur.get('condition'))} och {num(t)} grader ute"
    if not fc:
        return "Jag har ingen prognos just nu"
    w = {"today": "idag", "tonight": "ikväll", "tomorrow": "imorgon", "weekend": "i helgen"}[day]
    f = fc[0]
    hi, lo, mm = max(x.get("temperature") or 0 for x in fc), min((x.get("templow") if x.get("templow") is not None else x.get("temperature") or 0) for x in fc), sum(x.get("precipitation") or 0 for x in fc)
    if asp == "temp":
        return f"Det blir mellan {num(lo, 0)} och {num(hi, 0)} grader {w}"
    if asp in ("rain", "snow"):
        return f"Ja, det väntas {num(mm)} millimeter {w}" if mm > .2 else f"Nej, det ser torrt ut {w}"
    if asp == "wind":
        return f"Det blåser omkring {num((f.get('wind_speed') or 0) / 3.6, 0)} meter per sekund {w}"
    return f"Det blir {names(c(x.get('condition')) for x in fc)} {w}, mellan {num(lo, 0)} och {num(hi, 0)} grader"


def clock(now: datetime) -> str:
    return f"Klockan är {now.hour}.{now.minute:02d}"


def date(now: datetime, text: str = "") -> str:
    if "vecka" in text or "veckonummer" in text:
        return f"Det är vecka {now.isocalendar()[1]}"
    d = now.day
    o = {1: "första", 2: "andra", 3: "tredje", 4: "fjärde", 5: "femte", 6: "sjätte", 7: "sjunde", 8: "åttonde", 9: "nionde", 10: "tionde", 11: "elfte", 12: "tolfte", 20: "tjugonde", 21: "tjugoförsta", 22: "tjugoandra",
         30: "trettionde", 31: "trettioförsta"}.get(d) or (["trettonde", "fjortonde", "femtonde", "sextonde", "sjuttonde", "artonde", "nittonde"][d - 13] if d < 20 else "tjugo" + ["tredje", "fjärde", "femte", "sjätte", "sjunde", "åttonde", "nionde"][d - 23])
    return f"Det är {_DAY[now.weekday()]} den {o} {_MON[now.month - 1]}"


CHAT = {
    "greet": ["Hej! Vad kan jag göra?", "Hej!", "Hallå där!", "Tjena! Säg till om du vill ha något gjort."],
    "thanks": ["Varsågod!", "Ingen orsak!", "Det var så lite."],
    "who": ["Jag heter Tjelvar, som han som enligt Gutasagan kom till Gotland med elden. Jag bor här hemma hos dig och ingen annanstans.", "Tjelvar heter jag. Jag är en liten svensk modell som bara kör i ditt eget hus."],
    "help": ["Jag kan sköta lampor, värme, dörrar, musik, dammsugare, timers och listor, och svara på hur det står till hemma. Säg till exempel: släck allt utom i köket."],
    "how": ["Bara bra, alla lampor i behåll. Själv?", "Tack, det rullar på!", "Fint, tack!"],
    "joke": ["Varför gick lampan i terapi? Den kände sig så nedsläckt.", "Vad sa termostaten till elementet? Du är alldeles för het på gröten.", "Min dammsugare säger att jobbet suger. Jag sa att det är hela poängen.",
             "Hur många hemautomatörer krävs för att byta en glödlampa? Ingen, men först måste vi starta om."],
    "night": ["God natt! Sov gott.", "Sov så gott!"],
    "morning": ["God morgon!", "Godmorgon! Hoppas du sovit gott."],
    "nevermind": ["Okej.", "Då låter vi det vara."],
    "yes": ["Okej!"], "no": ["Okej, då gör jag inget."],
    "unknown": ["Det kan jag inte svara på.", "Det förstod jag inte riktigt."],
}


def chat(kind: str) -> str:
    return random.choice(CHAT.get(kind, CHAT["unknown"]))


_ADD = "Jag har lagt till "


def merge(parts: list[str]) -> str:
    """'Jag har släckt i köket' + 'Jag har tänt i hallen' -> en mening."""
    parts = list(dict.fromkeys(p.strip().rstrip(".") for p in parts if p))
    if not parts:
        return "Klart."
    add, k = [p[len(_ADD):] for p in parts if p.startswith(_ADD)], next((i for i, p in enumerate(parts) if p.startswith(_ADD)), 0)
    if len(add) > 1:                                   # flera varor blir en uppräkning
        parts = [p for p in parts[:k] if p] + [_ADD + names(add)] + [p for p in parts[k:] if not p.startswith(_ADD)]
    out = parts[0]
    for i, p in enumerate(parts[1:], 1):
        q = p
        if (m := re.match(r"(.+?) (är (?:på|nu) .+)", p)) and not p.startswith("Jag"):      # "… och den är på 20 procent"
            w, before = m[1][0].lower() + m[1][1:], parts[i - 1].lower()
            if w.lower() in before:
                p = f"{'de' if ' och ' in w else 'den' if w.split()[0][-1:] != 't' else 'det'} {m[2]}"
            elif w.startswith("ljuset ") and w[7:].lower() in before:
                p = f"ljuset {m[2]}"
        for pre in ("Jag har ", "Jag "):
            if p.startswith(pre) and parts[i - 1].startswith(pre):
                q = p[len(pre):]
                break
        else:
            q = p[0].lower() + p[1:] if len(p) > 1 and p[1:2].islower() else p
        out += (", " if i < len(parts) - 1 else " och ") + q
    return out + ("" if out[-1] in "!?" else ".")
