"""HA:s officiella svenska testmeningar (home-assistant/intents, tests/sv) som extern måttstock.
Delas i två halvor per fil: 'a' får synas i felanalys, 'b' rörs bara i slutmätningen."""
import glob, hashlib, os, sys, yaml
from eval.common import *
from tjelvar.home import _COVER_DC

ROOT = f"{HERE}/../../ext/intents/tests/sv"


def files(half):
    for f in sorted(glob.glob(f"{ROOT}/*/*.yaml")):
        r = os.path.relpath(f, ROOT)
        if ("a" if int(hashlib.md5(r.encode()).hexdigest(), 16) % 2 else "b") == half:
            yield r, yaml.safe_load(open(f, encoding="utf8"))


def build(d, intent=""):
    areas = {a["name"]: tuple(a.get("aliases", ())) for a in d.get("areas") or []}
    fl = {}
    for f in d.get("floors") or []:
        fl[f["name"]] = (tuple(f.get("aliases", ())), tuple(a["name"] for a in d.get("areas") or [] if a.get("floor") in (f["name"], f.get("id"))))
    es = []
    for i, e in enumerate(d.get("entities") or []):
        at = e.get("attributes") or {}
        es.append(Entity(f"{e['domain']}.e{i}", e["name"], e["domain"], e.get("area"), at.get("device_class", ""), str(e.get("state"))))
    for t in d["tests"]:                                    # HA:s filer utelämnar ofta själva prylen; lägg in en namnlös av rätt typ
        s = t.get("slots") or {}
        dom = s.get("domain") or {"HassVacuumStart": "vacuum", "HassVacuumCleanArea": "vacuum", "HassVacuumReturnToBase": "vacuum"}.get((t.get("intent") or {}).get("name") or intent)
        if dom and not isinstance(dom, list) and "name" not in s:
            ar = s.get("area") or next((a for a in fl.get(s.get("floor"), ((), ()))[1]), None) or next(iter(areas), None)
            dc = s.get("device_class") or ""
            if not any(e.domain == dom and (e.area == ar or not s.get("area")) and (not dc or e.dclass == dc) for e in es):
                es.append(Entity(f"{dom}.n{len(es)}", f"Enhet {len(es) + 1}", dom, ar, dc if isinstance(dc, str) else dc[0]))
    return Home(es, areas, fl)


if __name__ == "__main__":
    n = 0
    for r, d in files("a"):
        for t in d["tests"]:
            n += len(t["sentences"])
            if len(sys.argv) > 1 and sys.argv[1] in r:
                print(r, t.get("intent", {}).get("name"), t.get("slots"), t["sentences"][:3])
    print("halva a:", n)
