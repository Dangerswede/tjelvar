"""Mäter tolkningen av klockslag och villkor: python -m eval.planer [modell.npz] [-v]"""
import importlib.util
import os
import re
import sys
from datetime import datetime
from types import SimpleNamespace

from tjelvar.home import Entity, Home, resolve
from tjelvar.runtime import Tjelvar

ROT = os.path.join(os.path.dirname(__file__), "..")
NU = datetime(2026, 12, 26, 21, 55)
DAG = "mån tis ons tor fre lör sön".split()


def modul(namn):
    s = importlib.util.spec_from_file_location(namn, f"{ROT}/custom_components/tjelvar/{namn}.py")
    m = importlib.util.module_from_spec(s); sys.modules[namn] = m; s.loader.exec_module(m)
    return m


def kalender(v=False, fil="kalender"):
    """Kalenderfrågorna, mot en påhittad kalender."""
    import types
    pk = types.ModuleType("tj"); pk.__path__ = [f"{ROT}/custom_components/tjelvar"]; sys.modules["tj"] = pk
    import importlib
    kal, tid = importlib.import_module("tj.kalender"), importlib.import_module("tj.tid")
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Stockholm"); nu = NU.replace(tzinfo=tz)
    E = [("Tandläkare", "2026-12-27T10:00", "2026-12-27T11:00"), ("Middag med Elsa", "2026-12-27T18:00", "2026-12-27T21:00"), ("Möte med banken", "2026-12-28T13:00", "2026-12-28T14:00"), ("Sophämtning", "2026-12-29", "2026-12-30"),
         ("Fotboll Olle", "2026-12-30T17:00", "2026-12-30T18:30"), ("Nyårsfest", "2026-12-31T19:00", "2027-01-01T01:00"), ("Fika med Kerstin", "2026-12-26T14:00", "2026-12-26T15:00")]
    E = [dict(summary=a, start=b, end=c) for a, b, c in E]
    f = lambda x: x.strftime("%Y-%m-%dT%H:%M") if isinstance(x, datetime) else x.isoformat()
    ok = n = 0
    for l in open(f"{ROT}/eval/{fil}.txt", encoding="utf8"):
        if l.startswith("#") or "=>" not in l:
            continue
        t, vill = (x.strip() for x in l.split("=>")); n += 1
        if vill.startswith("boka:"):
            b = kal.boka(t, nu)
            s = f"boka: {b.title} | {f(b.start)} | {f(b.end)}" + (f" | {b.rrule}" if b.rrule else "") if isinstance(b, kal.Bokning) else str(b)
            r = s == vill
        elif fil != "kalender":
            a = kal.andra(t, nu)
            if isinstance(a, kal.Andring):
                e = kal.basta(a.sok, [e for e in E if kal.tider(e, tz)[1] > a.sok.start and kal.tider(e, tz)[0] < a.sok.end], nu, tz) if a.saker else None
                ny = kal.ny_tid(a, e, nu, tz) if e and a.kind == "flytta" else None
                s = "-" if e is None else f"bort: {e['summary']}" if a.kind == "bort" else "vägra" if isinstance(ny, tid.Nej) else f"flytta: {e['summary']} | {f(ny[0])} | {f(ny[1])}"
            else:
                s = "vägra" if isinstance(a, tid.Nej) else "-"
            r = s == vill
        else:
            q = kal.fraga(t, nu) or kal.sok(t, nu)
            ev = [e for e in E if kal.tider(e, tz)[1] > q.start and kal.tider(e, tz)[0] < q.end] if q else []
            s = kal.svar(q, ev, nu, tz) if q else "ingen kalenderfråga"
            r = all((w.strip()[1:] not in (s or "").lower()) if w.strip()[0] == "!" else w.strip() in (s or "").lower() for w in vill.split(","))
        ok += r
        if v:
            print("✓" if r else "✗", t, "→", s, "" if r else f"   VILL {vill}")
    print(f"KALENDER ({fil}) {ok}/{n} = {100 * ok / n:.1f} %")


def hem():
    es, cur = [], {}
    def slut():
        if cur:
            es.append(Entity(f"{cur['domain']}.e{len(es)}", cur["n"], cur["domain"], cur.get("areas"), cur.get("device_class", ""), cur.get("state", ""), (), {}))
    for l in open(f"{ROT}/tests/hem.txt", encoding="utf8"):
        if l.startswith("- names:"):
            slut(); cur = {"n": l[8:].strip().strip("'")}
        elif ":" in l and cur:
            k, v = l.strip().split(":", 1); cur.setdefault(k, v.strip().strip("'\""))
    slut()
    return Home(es, {e.area: () for e in es if e.area}, {})


def nar_text(n):
    """Tiden i samma form som i facit."""
    d = "" if n.days is None else "alla " if len(n.days) == 7 else ",".join(DAG[i] for i in n.days) + " "
    s = f"@{n.at}" if n.at else f"{d}{n.time}" if n.time else f"{d}sol {dict(sunset='ned', sunrise='upp', dusk='mörkt', dawn='ljust')[n.sun]}" + (f" {n.offset:+d}" if n.offset else "") if n.sun else ""
    if c := n.cond:
        m = {"now": "om", "next": "när", "each": "varje"}[n.mode]
        if c["k"] == "num":
            x = f"num {c['op']}{c['v']:g} " + ("Utetemperatur" if c["ute"] else c["_e"])
        elif c["k"] == "state":
            x = f"state {c['_e']} {c['want']}"
        elif c["k"] == "done":
            x = f"klar {c['mask']}" + (" laddad" if c["ladd"] else "")
        elif c["k"] == "person" and c["who"] not in ("any", "all", "jag"):
            x = f"person {c['who']}"
        elif c["k"] == "person":
            x = "person jag" if c["who"] == "jag" else "person " + ({("any", "home"): "kommer", ("all", "away"): "alla borta"}.get((c["who"], c["want"]), "?") if c["edge"] else {("all", "away"): "ingen"}.get((c["who"], c["want"]), "?"))
        elif c["k"] == "weather":
            x = "väder " + {"rain": "regn", "snow": "snö"}.get(c["what"], c["what"])
        else:
            x = "mörkt" if c["want"] else "ljust"
        x += f" i {c['i']}" if c.get("i") else ""
        s = f"{s} {m} {x}".strip()
    return s


def main(npz=f"{ROT}/custom_components/tjelvar/core/tjelvar.npz", v=False, fil="planer"):
    tid, m, h = modul("tid"), Tjelvar(npz), hem()
    m.set_home(h)
    gor = lambda t: [(o.act, tuple(sorted(o.ids)), o.problem, tuple(sorted((k, str(x)) for k, x in o.args.items() if k[0] != "_"))) for o in resolve(h, m.parse(t, "Kontor").frames, "Kontor")]
    ok = n = 0
    for l in open(f"{ROT}/eval/{fil}.txt", encoding="utf8"):
        if l.startswith("#") or "=>" not in l:
            continue
        t, rest = (x.strip() for x in l.split("=>"))
        cmd, nar = (x.strip() for x in rest.split("|"))
        n += 1
        got = tid.split(t, NU)
        if got is None:
            fick, rätt = "-", nar == "-"
        elif isinstance(got, tid.Nej):
            fick, rätt = "vägra", nar == "vägra"
        else:
            for d in got:
                if d.nar.cond and "q" in d.nar.cond:
                    o = resolve(h, m.parse(d.nar.cond["q"], "Kontor").frames, "Kontor")
                    d.nar.cond["_e"] = "flera" if o and len(o[0].ids) > 1 else h.by_id[o[0].ids[0]].name if o and o[0].ids else "?"
            fick = " ; ".join("nu" if d.nu else nar_text(d.nar) or f"efter {d.slut}" for d in got)
            vill = [x.strip() for x in cmd.split(" ; ")]
            rätt = fick == nar and len(vill) == len(got) and all(w == "↩" and d.vand or not d.vand and (w.startswith("!väck") and d.kind == "wake") or (w.startswith("!påminn") and d.kind == "remind" and d.msg == w[8:].strip()) or d.kind == "do" and w[:1] != "!" and gor(d.cmd) == gor(w) for w, d in zip(vill, got))
            fick += "  «" + " ; ".join("↩" if d.vand else d.cmd or f"{d.kind} {d.msg}" for d in got) + "»"
        ok += rätt
        if v and not rätt:
            print("✗", t, "\n    vill:", nar, "\n    fick:", fick, getattr(got, "why", ""))
    print(f"KLOCKSLAG OCH VILLKOR ({fil}) {ok}/{n} = {100 * ok / n:.1f} %")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "-v"]
    for f in ("planer", "planer2", "planer3", "planer4", "planer5"):
        main(*a, v="-v" in sys.argv, fil=f)
    kalender("-v" in sys.argv)
    kalender("-v" in sys.argv, "kalender2")
    kalender("-v" in sys.argv, "kalender3")
