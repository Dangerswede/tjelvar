"""Home Assistants egen svenska tolk (hassil + home_assistant_intents), uppsatt som i HA:s default_agent."""
from hassil import Intents, recognize_best
from hassil.string_matcher import UnmatchedRangeEntity
from hassil.intents import TextSlotList
from home_assistant_intents import get_intents
from eval.ha_map import *


class HA:
    def __init__(self, home):
        self.home = home
        self.it = Intents.from_dict(get_intents("sv"))
        names = [(" ".join(home.by_id[c.refs[0]].name.split()), i, {"domain": home.by_id[c.refs[0]].domain, **({"device_class": home.by_id[c.refs[0]].dclass} if home.by_id[c.refs[0]].dclass else {})}) for i, c in enumerate(home.cands) if c.kind == "entity"]
        self.sl = {"name": TextSlotList.from_tuples(names, allow_template=False), "area": TextSlotList.from_tuples([(a, a) for a in home.areas], allow_template=False),
                   "floor": TextSlotList.from_tuples([(a, a) for a in home.floors], allow_template=False)}

    def parse(self, t, here=None):
        f = lambda cx: recognize_best(t, self.it, slot_lists=self.sl, intent_context=cx, language="sv", best_metadata_key="hass_custom_sentence", best_slot_name="name")
        r = f({"area": here} if here else None) or (None if here else f({"area": "?"}))      # HA får alltid veta rummet
        if r is None:
            return [Frame("unknown")]
        s = {k: v.value for k, v in r.entities.items()}
        s = {k: (v.strip() if isinstance(v, str) else v) for k, v in s.items()}
        s = {k: v for k, v in s.items() if v != "?"}
        o = ha2frame(r.intent.name, s, self.home)
        if o.intent == "which" and r.response in ("how_many", "all"):
            o.intent = {"how_many": "count"}.get(r.response, "all")
        return [o]
