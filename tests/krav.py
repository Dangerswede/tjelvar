"""Skriver ut paketen som Home Assistants egna delar behöver för testerna: python tests/krav.py | xargs pip install"""
import json
from importlib.util import find_spec
from pathlib import Path

ROT = Path(find_spec("homeassistant").submodule_search_locations[0]) / "components"
kvar, sett, krav = ["conversation", "calendar", "assist_pipeline", "assist_satellite", "intent", "todo", "weather", "media_player", "cover", "lawn_mower", "vacuum", "hassio"], set(), set()
while kvar:
    d = kvar.pop()
    f = ROT / d / "manifest.json"
    if d in sett or not f.exists():
        continue
    sett.add(d)
    m = json.loads(f.read_text())
    krav.update(m.get("requirements", []))
    kvar += m.get("dependencies", [])
print("\n".join(sorted(krav)))
