"""Samtalsagenten: hemmet in, modellens tolkning ut, åtgärder i Home Assistant."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from homeassistant.components import conversation
from homeassistant.components.homeassistant.exposed_entities import async_should_expose
from homeassistant.components.media_player import MediaPlayerEntityFeature as Mp
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, floor_registry as fr, intent
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import TjelvarEntry, musik, syfta, tid
from .const import CONF_CONFIRM, CONF_FALLBACK, CONF_SHORT, CONF_SHY, DEFAULT_SHY, DOMAIN, MEMORY_SECONDS
from .ask import ask, risky
from .core import replies
from .core.home import Entity, Home, Op, is_bell, named, other_door, resolve
from .core.morph import area_definite, swedish
from .core.runtime import Result, Tjelvar
from .core.schema import Frame
from .core.text import name_words, phonetic
from .planer import Planer
from .senare import Senare

_LOGGER = logging.getLogger(__name__)
RESUME_SECONDS = 5                                     # så länge väntar vi på att musiken ska komma igång
WHOLE_HOUSE = {"huset", "hela huset", "hela hemmet", "alla", "alla rum", "överallt"}
KELVIN = {"warm": 2700, "neutral": 4000, "cool": 5500}
QUERIES = {"q", "which", "all", "count", "measure"}
READS = QUERIES | {"time", "date", "weather", "list_show", "timer_status"}
FREE = {"list_add", "list_remove", "list_done", "broadcast", "play_media"}            # här kan villkor och klockslag höra till texten
CHAT = {"greet", "thanks", "who", "help", "how", "joke", "night", "morning", "nevermind", "yes", "no", "unknown"}
# det här syns eller hörs i rummet, så "Klart" räcker som svar. Värme, lås och dammsugare får hela svaret: där märks inte ett hörfel direkt
SEEN = {"on", "off", "toggle", "dim", "dim_up", "dim_down", "color", "temp", "open", "close", "stop", "setpos", "fan_speed",
        "play", "pause", "next", "prev", "vol_set", "vol_up", "vol_down", "mute", "unmute"}
SEEN_DOMAINS = {"light", "switch", "input_boolean", "fan", "cover", "media_player"}
LATER = "Jag förstod inte riktigt när. Säg till exempel: släck i hallen klockan tio, eller: tänd i hallen när någon kommer hem."
ONLY_READ = {"sensor", "binary_sensor", "select", "number", "weather", "person", "calendar"}
ATTRS = ("current_temperature", "temperature", "media_title", "media_artist", "volume_level")


async def async_setup_entry(hass: HomeAssistant, entry: TjelvarEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    """Lägg till agenten."""
    async_add_entities([TjelvarAgent(entry)])


@dataclass
class Memory:
    """Vad som nyss sades från samma enhet."""

    at: float = 0
    last: Op | None = None
    pending: list[Op] = field(default_factory=list)      # väntar på ja/nej
    asked: list[Op] = field(default_factory=list)        # väntar på rum
    turn: list[Op] = field(default_factory=list)         # allt i förra meningen
    text: str = ""                                       # förra frågan, omskriven
    subject: str | None = None                           # det den handlade om: "volvon"
    sen: tid.Del | None = None                           # tiden för det som väntar på rum
    ja: Callable | None = None                           # görs om nästa svar är ja
    svar: Callable | None = None                         # tar hand om nästa svar, om det går att förstå
    halv: str = ""                                       # kommandot som väntar på en tid
    nyss: list[str] = field(default_factory=list)        # planen som nyss sparades, så att "nej" tar bort den


class Problem(Exception):
    """Något gick inte att utföra; texten läses upp."""


class Ask(Exception):
    """Åtgärden behöver ett ja först."""

    def __init__(self, text: str, op: Op) -> None:
        super().__init__(text)
        self.op = op


class TjelvarAgent(Senare, conversation.ConversationEntity):
    """Svensk samtalsagent."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = conversation.ConversationEntityFeature.CONTROL
    _unrecorded_attributes = frozenset({"planerat"})
    svarar = CHAT | READS
    fel = (Problem, Ask)

    def __init__(self, entry: TjelvarEntry) -> None:
        """Spara modell och inställningar."""
        self.entry, self.model = entry, entry.runtime_data
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name="Tjelvar", model="Tjelvar 1", entry_type=dr.DeviceEntryType.SERVICE)
        self._sig: Any = None
        self._mem: dict[str, Memory] = {}

    async def async_added_to_hass(self) -> None:
        """Ta fram det som planerades innan omstarten."""
        await super().async_added_to_hass()
        self.planer = Planer(self.hass, self._kor_plan, self.async_write_ha_state)
        await self.planer.starta()

    async def async_will_remove_from_hass(self) -> None:
        """Sluta bevaka. Planerna ligger kvar på disk."""
        self.planer.stoppa()
        await super().async_will_remove_from_hass()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Det som är planerat, så att det går att se utan att fråga."""
        return {"planerat": [self._rad(p) for p in self.planer.alla.values()]}

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        """Bara svenska."""
        return ["sv"]

    # ------------------------------------------------------------------ hemmet
    def _home(self) -> Home:
        """Exponerade enheter med rum, alias och tillstånd."""
        hass, areg, dreg, ereg, freg = self.hass, ar.async_get(self.hass), dr.async_get(self.hass), er.async_get(self.hass), fr.async_get(self.hass)
        ents = []
        for st in hass.states.async_all():
            if st.domain in ("conversation", "stt", "tts", "zone", "wake_word") or not async_should_expose(hass, conversation.DOMAIN, st.entity_id):
                continue
            reg, area, alias = ereg.async_get(st.entity_id), None, ()
            if reg:
                dev = dreg.async_get(reg.device_id) if reg.device_id else None
                aid = reg.area_id or _area_of(hass, dev)
                area = areg.async_get_area(aid) if aid else None
                alias = tuple(sorted(a for a in reg.aliases if isinstance(a, str) and a.strip()))
            at = {k: st.attributes[k] for k in ATTRS if st.attributes.get(k) is not None}
            if (b := st.attributes.get("brightness")) is not None:
                at["brightness_pct"] = round(b / 2.55)
            at["unit"] = st.attributes.get("unit_of_measurement")
            ents.append(Entity(st.entity_id, st.name, st.domain, area.name if area else None, st.attributes.get("device_class") or "", st.state, alias, at))
        areas = {a.name: tuple(sorted(x for x in a.aliases if isinstance(x, str))) for a in areg.async_list_areas()}
        floors = {f.name: (tuple(sorted(x for x in f.aliases if isinstance(x, str))), tuple(a.name for a in areg.async_list_areas() if a.floor_id == f.floor_id)) for f in freg.async_list_floors()}
        return Home(ents, areas, floors)

    def _parse(self, home: Home, text: str, here: str | None) -> Result:
        """Körs i en arbetstråd. Hemmet kodas om bara när något bytt namn, rum eller typ."""
        sig = tuple((c.kind, tuple(c.words), c.type_id, c.dc_id, c.area) for c in home.cands)
        if sig != self._sig:
            self.model.set_home(home)
            self._sig = sig
        self.model.home = home
        return self.model.parse(text, here)

    def _next(self, home: Home, r: Result, here: str | None) -> Result:
        """Den näst troligaste tolkningen, i samma arbetstråd som den första."""
        self.model.home = home
        return self.model.parse(r.text, here, r.next_best[0])

    def _here(self, user_input: conversation.ConversationInput) -> str | None:
        """Rummet där man pratar. Högtalarens eget rum går före enhetens, som i Home Assistant."""
        sat = er.async_get(self.hass).async_get(user_input.satellite_id) if user_input.satellite_id else None
        dev = dr.async_get(self.hass).async_get(user_input.device_id) if user_input.device_id else None
        aid = sat.area_id if sat and sat.area_id else _area_of(self.hass, dev)
        area = ar.async_get(self.hass).async_get_area(aid) if aid else None
        return area.name if area else None

    def _short(self, user_input: conversation.ConversationInput, home: Home, here: str | None, ops: list[Op]) -> bool:
        """Sant om man pratar med en högtalare och allt som styrdes finns i samma rum."""
        if not (here and user_input.satellite_id and self.entry.options.get(CONF_SHORT, True)):
            return False
        return all(o.act in SEEN and o.ids and not risky(home, o) and all(home.by_id[i].domain in SEEN_DOMAINS and home.by_id[i].area == here for i in o.ids) for o in ops)

    # ------------------------------------------------------------------ samtalet
    async def _async_handle_message(self, user_input: conversation.ConversationInput, chat_log: conversation.ChatLog) -> conversation.ConversationResult:
        """Tolka, utför, svara."""
        text = user_input.text.strip()
        home, here = self._home(), self._here(user_input)
        key = user_input.satellite_id or user_input.device_id or chat_log.conversation_id
        mem = self._mem.get(key)
        if mem is None or time.monotonic() - mem.at > MEMORY_SECONDS:
            self._mem = {k: m for k, m in self._mem.items() if time.monotonic() - m.at <= MEMORY_SECONDS}
            mem = self._mem[key] = Memory()
        mem.at = time.monotonic()
        text, r = await self._understand(home, text, here, mem)
        intents = [f.intent for f in r.frames]
        _LOGGER.debug("%r -> %s (p=%.2f, svagast %.2f)", text, r.frames, r.p, r.pmin)

        pending, asked, sen, ja, svar, halv, nyss = mem.pending, mem.asked, mem.sen, mem.ja, mem.svar, mem.halv, mem.nyss
        mem.pending, mem.asked, mem.sen, mem.ja, mem.svar, mem.halv, mem.nyss = [], [], None, None, None, "", []
        if (pending or ja) and intents[0] in ("yes", "no", "nevermind"):
            if intents[0] != "yes":
                return self._say(user_input, chat_log, "Okej, då låter jag bli.")
            return await ja(user_input, chat_log) if ja else await self._run(user_input, chat_log, home, here, pending, mem)
        if svar and (x := await svar(user_input, chat_log)) is not None:
            return x
        if nyss and (set(intents) <= {"no", "nevermind"} or syfta.regret(user_input.text)):
            await self.planer.bort(nyss)
            return self._say(user_input, chat_log, "Okej, då låter jag bli.")

        if asked and asked[0].ids and (chosen := asked[0].ids if syfta.both(text) else _chosen(home, asked[0].ids, text)):       # "Vilken menar du: ytterdörren eller altandörren?"
            asked[0].ids, asked[0].problem, asked[0].scope, asked[0].places = chosen, "", "entity", ()
            return await self._go(user_input, chat_log, home, here, asked, mem, sen)
        if not (asked and intents == ["repeat"]) and (x := await self._senare(user_input, chat_log, home, here, r, mem, halv, nyss)) is not None:
            return x
        ops = await self._ops(user_input, chat_log, home, here, text, r, asked, mem, sen)
        if not isinstance(ops, list):
            return ops
        slag = lambda o: {i.split(".")[0] for i in o.ids}
        same = sen and asked and any(o.act == asked[0].act and (not asked[0].ids or slag(o) & slag(asked[0])) for o in ops)          # "I vilket rum?" -> "i köket": tiden hör till
        return await self._go(user_input, chat_log, home, here, ops, mem, sen if same else None)

    async def _ops(self, user_input, chat_log, home: Home, here: str | None, text: str, r: Result, asked: list[Op], mem: Memory, sen: tid.Del | None = None) -> list[Op] | conversation.ConversationResult:
        """Åtgärderna, eller en motfråga om något är oklart. sen är tiden, om de ska göras senare."""
        opt, intents = self.entry.options, [f.intent for f in r.frames]
        nar = f" {self._nar(sen)}" if sen else ""
        # fritext som ropas ut, spelas eller skrivs ned kräver mer: tv-ljud får inte bli ett meddelande i hela huset
        free = any(f.intent in ("broadcast", "list_add", "play_media") for f in r.frames)
        shy = opt.get(CONF_SHY, DEFAULT_SHY)
        unsure = r.pmin * 100 < (max(shy, 80) if free and shy else shy)
        lost = r.pmin < .5 and set(intents) <= CHAT or r.pmin < .4 and set(intents) <= READS or r.pmin < .6 and intents == ["repeat"]       # hellre "det förstod jag inte" än ett svar om fel sak
        if intents == ["unknown"] or (unsure and "unknown" in intents) or lost and not asked or syfta.calendar(text) and set(intents) <= READS:
            return await self._fallback(user_input, chat_log)
        # "I vilket rum?" -> "köket": svaret kompletterar den obesvarade åtgärden
        frames = r.frames
        if syfta.question(text) and not all(f.intent in CHAT | READS for f in frames):       # en fråga får aldrig ändra något
            frames = [f for f in frames if f.intent in CHAT | READS]
            if not frames:
                return await self._fallback(user_input, chat_log)
        vantar = any(f.intent.startswith("timer") for f in frames)                            # "om tio minuter" sköts av en timer
        if any(f.intent not in CHAT | READS | FREE for f in frames) and (syfta.later(text) or not sen and not vantar and tid.nagot(text)):       # "släck klockan tio" får inte släcka nu
            return await self._fallback(user_input, chat_log)
        if any(f.intent == "timer_start" and f.slots.get("cmd") for f in frames) and not sen and tid.langd_utan_om(text):          # "i en halvtimme" är inte "om en halvtimme"
            return self._say(user_input, chat_log, f"{tid.VAND}.", error=True)
        ops = resolve(home, frames, here, asked[0] if asked and intents == ["repeat"] else mem.last)
        if any(o.act == "unknown" or o.act == "play_media" and not o.args.get("q") for o in ops):
            return await self._fallback(user_input, chat_log)

        for o in ops:
            if o.act == "play_media" and o.problem != "missing":
                o.args.setdefault("mk", musik.kind_of(text, o.args["q"]))
                o.args["_here"] = here
                try:
                    o.problem = "where" if self._players(home, o) is None else ""
                except Problem:                       # sägs i _run
                    o.problem = ""
        if (o := next((o for o in ops if o.problem == "missing"), None)) is not None:
            return self._say(user_input, chat_log, f"Jag hittar inget som heter {o.args['miss']} här hemma.", error=True)
        for o in ops:                                 # "lås upp dörren" i ett hus med flera lås: gissa inte, och ta inte alla
            if o.act == "unlock" and len(o.ids) > 1 and o.scope != "entity" and not syfta.everything(text):
                o.problem = "where"
            elif o.act in ("lock", "unlock") and o.scope == "entity" and len(o.ids) == 1 and len(ops) == 1 and other_door(home, text, o.ids[0]):       # rätt dörr finns inte: fråga
                o.ids, o.problem = tuple(e.id for e in home.entities if e.domain == "lock"), "where"
        if (o := next((o for o in ops if o.problem == "where"), None)) is not None:
            mem.asked, mem.sen = [o], sen
            val = [replies.title(home.by_id[i]) if o.act not in ("lock", "unlock") else replies._lockname([home.by_id[i]]) for i in o.ids]
            return self._say(user_input, chat_log, f"Vilken menar du: {' eller '.join([', '.join(val[:-1]), val[-1]])}?" if 1 < len(set(val)) <= 4 else "I vilket rum?", more=True)
        for o in ops:                                 # "det är kallt i sovrummet" i ett hus med en enda värmekälla
            if o.act.startswith("climate") and o.problem == "empty" and o.places:
                src = [e.id for e in home.entities if e.domain == "climate" and e.state not in ("off", "unavailable", "unknown")]
                if src:
                    rum = replies.where(o.places)
                    o.ids, o.problem, o.places, o.scope = tuple(src), "", (), "entity"
                    self._vid_ja(home, here, ops, mem, sen)
                    return self._say(user_input, chat_log, f"Det finns ingen termostat {rum}. Ska jag {ask(home, o)} i hela huset{nar}?", more=True)
        acts = [o for o in ops if o.act not in CHAT | READS]
        if acts and unsure and r.next_best and (r.pmin + r.next_best[1]) * 100 >= (max(shy, 80) if free and shy else shy):       # två tolkningar som ger samma sak är ingen osäkerhet
            other = await self.hass.async_add_executor_job(self._next, home, r, here)
            unsure = other.pmin * 100 < shy or _same(ops) != _same(resolve(home, other.frames, here, mem.last))
        if acts and (unsure or any(_annan_scen(home, text, o) for o in acts)):
            self._vid_ja(home, here, ops, mem, sen)
            if len(ops) == 1:                          # "Menade du sovrumsfläkten?" -> "källarfläkten"
                mem.asked, mem.sen = ops, sen
            q = replies.merge([ask(home, o) for o in acts]).rstrip(".")
            return self._say(user_input, chat_log, f"Menade du att jag ska {q}{nar}?", more=True)
        return ops

    def _vid_ja(self, home: Home, here: str | None, ops: list[Op], mem: Memory, sen: tid.Del | None) -> None:
        """Det som ska hända om svaret är ja."""
        if sen:
            mem.ja = lambda ui, log: self._boka_in(ui, log, home, here, [(sen, ops)], mem)
        else:
            mem.pending = ops

    async def _go(self, user_input, chat_log, home: Home, here: str | None, ops: list[Op], mem: Memory, sen: tid.Del | None = None) -> conversation.ConversationResult:
        """Utför, men fråga först om något släpper in någon i huset."""
        if sen:
            return await self._boka_in(user_input, chat_log, home, here, [(sen, ops)], mem)
        acts = [o for o in ops if o.act not in CHAT | READS]
        if self.entry.options.get(CONF_CONFIRM, True) and (farliga := [o for o in acts if risky(home, o)]):
            mem.pending = ops
            return self._say(user_input, chat_log, f"Ska jag {replies.merge([ask(home, o) for o in farliga]).rstrip('.')}?", more=True)
        return await self._run(user_input, chat_log, home, here, ops, mem)

    async def _understand(self, home: Home, text: str, here: str | None, mem: Memory) -> tuple[str, Result]:
        """Tolka meningen, med det som nyss sades i minnet."""
        async def parse(t: str) -> Result:
            return await self.hass.async_add_executor_job(self._parse, home, t, here)

        def sure(x: Result) -> bool:
            return not any(f.intent in CHAT for f in x.frames)

        text = syfta.here(syfta.plain(text))
        r = await parse(text)
        if (t := syfta.correction(text)) and (sure(x := await parse(t)) or syfta.removal(t)):
            text, r = t, x
        dev = self.model.devices
        one = r.frames[0] if len(r.frames) == 1 else None
        if one and one.intent in QUERIES | {"unknown"} and not one.same and (t := syfta.pronoun(text, mem.subject, dev)):
            x = await parse(t)
            if {f.intent for f in x.frames} <= QUERIES | {"unknown"}:            # hellre "den uppgiften finns inte" än svar om fel bil
                text, r = t, x
        elif one and one.intent in QUERIES | {"unknown", "repeat"} and mem.text and (t := syfta.ellipsis(text, mem.text, mem.subject, dev)) and sure(x := await parse(t)):
            text, r = t, x
        if (one := r.frames[0] if len(r.frames) == 1 else None) and one.intent in ("timer_cancel", "unknown") and (it := syfta.removal(text)):
            if (it := await self._off_list(home, it, mem)):
                r = Result(text, [Frame("list_remove", slots={"i": x}) for x in it], 1.0, 1.0)
        if one and syfta.rings(text) and (bell := next((i for i, c in enumerate(home.cands) if c.kind == "entity" and is_bell(home.by_id[c.refs[0]])), None)) is not None:
            r = Result(text, [Frame("q", [bell])], 1.0, 1.0)
        elif one and one.intent in ("which", "count", "all") and one.slots.get("d") == "person" and syfta.motion(text):
            one.slots.pop("d")                                                   # "är det rörelse någonstans" frågar inte vem som är hemma
            one.slots.update(dc="motion", st="on")
        if (act := syfta.bare(text)) and not any(c.kind == "entity" and " ".join(c.words) in ("lampan", "lamporna", "ljuset", "belysningen", "lyset") for c in home.cands):
            r = Result(text, [Frame(act, slots={"d": "light"})], 1.0, 1.0)
        ask = [f for f in r.frames if f.intent in READS] if syfta.question(text) else r.frames
        if len(ask) == 1 and (one := ask[0]).intent == "q" and not one.same:
            if not one.targets and (i := _battery(home, text, dev)) is not None:
                r = Result(text, [Frame("q", [i])], 1.0, 1.0)
            elif (d := syfta.kind(text)) and (f := _of_kind(home, text, d, one)):
                r = Result(text, [f], 1.0, 1.0)
        elif len(r.frames) == 1 and (one := r.frames[0]).intent in ("on", "off", "toggle") and one.targets and (d := syfta.kind(text)) and (f := _of_kind(home, text, d, one)):
            r = Result(text, [f], r.p, r.pmin)               # "stäng av fläkten" får inte stänga av en strömbrytare i ett annat rum
        kind = {f.intent for f in r.frames}
        if not kind <= CHAT | {"repeat"}:
            mem.subject = syfta.subject(text, dev)
            mem.text = text if kind <= QUERIES else ""
        return text, r

    async def _off_list(self, home: Home, items: list[str], mem: Memory) -> list[str]:
        """Varorna i 'ta bort mjölk', om det är inköpslistan som menas och inte en timer."""
        added = [o.args["i"] for o in mem.turn if o.act == "list_add"]
        if items[0].lower() in ("det", "den", "de", "dem", "dom", "det där", "allt det"):
            return added
        if any(o.act.startswith("list_") for o in mem.turn):
            return items
        if not (ids := self._lists(home, ())):
            return []
        have = await self._items(ids[0])
        return items if any(syfta.item(i, have)[1] for i in items) else []

    def _lists(self, home: Home, ids) -> list[str]:
        """Listan som nämndes, annars inköpslistan."""
        td = [e for e in home.entities if e.domain == "todo"]
        return [i for i in ids if self.hass.states.get(i)] or [e.id for e in td if any(w in e.name.lower() for w in ("inköp", "handl", "shop", "ica"))][:1] or [e.id for e in td][:1]

    async def _items(self, todo: str) -> list[str]:
        got = await self.hass.services.async_call("todo", "get_items", {"entity_id": [todo], "status": ["needs_action"]}, blocking=True, return_response=True)
        return [x["summary"] for x in got[todo]["items"]]

    async def _run(self, user_input, chat_log, home: Home, here: str | None, ops: list[Op], mem: Memory) -> conversation.ConversationResult:
        said, ok, failed, more = await self._utfor(user_input, home, ops, mem)
        if not failed and not more and self._short(user_input, home, here, ops):
            said = []                                  # blir "Klart."
        return self._say(user_input, chat_log, replies.merge(said), error=failed and not ok, more=more, ids=ok, query=all(o.act in QUERIES for o in ops))

    async def _utfor(self, user_input, home: Home, ops: list[Op], mem: Memory) -> tuple[list[str], list[str], bool, bool]:
        """Gör åtgärderna. Ger svaren, enheterna som lyckades, om något gick fel och om en motfråga väntar."""
        said, failed, more = [], False, False
        ok: list[str] = []
        for op in ops:
            try:
                said.append(await self._do(user_input, home, op))
                ok += op.ids
            except Problem as e:
                said.append(str(e))
                failed = True
            except Ask as e:
                said.append(str(e))
                mem.pending.append(e.op)
                more = True
            except (HomeAssistantError, ValueError, TimeoutError) as e:
                _LOGGER.warning("Kunde inte utföra %s: %s", op, e)
                said.append(_WHY.get(getattr(e, "translation_key", None) or "", "Det gick inte, Home Assistant svarade med ett fel"))
                failed = True
            if op.ids or op.places:
                mem.last = op
        mem.turn = ops
        return said, ok, failed, more

    def _say(self, user_input, chat_log, text: str, *, error=False, more=False, ids=(), query=False) -> conversation.ConversationResult:
        r = intent.IntentResponse(language=user_input.language)
        r.response_type = intent.IntentResponseType.QUERY_ANSWER if query else intent.IntentResponseType.ACTION_DONE
        if error:
            r.async_set_error(intent.IntentResponseErrorCode.NO_VALID_TARGETS, text)
        else:
            r.async_set_speech(text)
            r.async_set_results([intent.IntentResponseTarget(type=intent.IntentResponseTargetType.ENTITY, name=s.name, id=i) for i in dict.fromkeys(ids) if (s := self.hass.states.get(i))])
        chat_log.async_add_assistant_content_without_tools(conversation.AssistantContent(agent_id=user_input.agent_id, content=text))
        return conversation.ConversationResult(response=r, conversation_id=chat_log.conversation_id, continue_conversation=more)

    async def _fallback(self, user_input, chat_log) -> conversation.ConversationResult:
        """Allt som inte rör hemmet går vidare till den stora modellen, om en är vald."""
        agent = self.entry.options.get(CONF_FALLBACK)
        if agent and agent != self.entity_id and self.hass.states.get(agent):
            return await conversation.async_converse(self.hass, user_input.text, chat_log.conversation_id, user_input.context, user_input.language, agent, user_input.device_id, user_input.satellite_id, user_input.extra_system_prompt)
        return self._say(user_input, chat_log, LATER if syfta.later(user_input.text) else replies.chat("unknown"), error=True)

    # ------------------------------------------------------------------ åtgärder
    async def _call(self, user_input, domain: str, service: str, ids, **data) -> None:
        await self.hass.services.async_call(domain, service, {"entity_id": list(ids), **data}, blocking=True, context=user_input.context)

    def _live(self, home: Home, op: Op, here_first=True) -> list[State]:
        """Bara enheter som svarar. Av dubbletter (Cast-grupper m.m.) väljs den som hör till ett rum."""
        st = [s for i in op.ids if (s := self.hass.states.get(i)) and s.state not in ("unavailable", "unknown") or (s := self.hass.states.get(i)) and s.domain in ("scene", "script", "button", "input_button", "todo") and s.state != "unavailable"]
        if not st and op.ids:
            raise Problem(f"{replies.cap(replies.title(home.by_id[op.ids[0]]))} svarar inte just nu")
        best: dict[tuple[str, str], State] = {}
        for s in st:
            k = (s.name.lower(), s.domain)
            if k not in best or (home.by_id[s.entity_id].area and not home.by_id[best[k].entity_id].area):
                best[k] = s
        out = list(best.values())
        op.ids = tuple(s.entity_id for s in out)
        return out

    def _gar_inte(self, home: Home, op: Op) -> str | None:
        """Varför åtgärden inte går att göra, om det syns redan innan den provas."""
        if op.problem == "empty":
            w = f" {replies.where(op.places)}" if op.places else ""
            kind = replies._KIND.get(op.args.get("dc") or op.args.get("_d") or "", ("", "något sådant"))[1]
            return f"Jag hittar inga {kind}{w}" if kind != "något sådant" else f"Jag hittar inget sådant{w}"
        if op.act in ("on", "off", "toggle", "open", "close", "stop", "setpos") and (las := [i for i in op.ids if home.by_id[i].domain in ONLY_READ]):
            return f"{replies.cap(replies.title(home.by_id[las[0]]))} går bara att läsa av"
        return None

    async def _do(self, user_input, home: Home, op: Op) -> str:
        a, v, call = op.act, op.args.get("v"), lambda d, s, ids, **k: self._call(user_input, d, s, ids, **k)
        if a in CHAT:
            return replies.chat(a)
        if a == "time":
            return replies.clock(dt_util.now())
        if a == "date":
            return replies.date(dt_util.now(), user_input.text.lower())
        if a == "weather":
            return await self._weather(op)
        if a in QUERIES:
            if re.search(r"volym|ljudnivå|ljudet", user_input.text, re.I) and (vol := self._volume(home, op)):
                return vol
            svar = replies.answer(home, op, dt_util.now())
            if svar.startswith("Nej, inget spelas") and "paus" in user_input.text.lower() and (vilar := [home.by_id[i] for i in op.ids if home.by_id[i].state == "paused"]):
                svar = replies.cap(replies.names(replies.reading(e) for e in vilar[:4]))
            return replies.cap(svar[5:]) if svar.startswith("Nej, ") and user_input.text.lower().startswith(("vilk", "vad ")) else svar
        if a.startswith("timer"):
            return await self._timer(user_input, op)
        if a.startswith("list"):
            return await self._list(user_input, home, op)
        if a == "broadcast":
            await self._intent(user_input, "HassBroadcast", message=op.args["msg"])
            return "Meddelandet är skickat"
        if a == "play_media":
            return await self._play(user_input, home, op)
        if (hinder := self._gar_inte(home, op)):
            raise Problem(hinder)
        st = self._live(home, op)
        ids = [s.entity_id for s in st]
        if a == "on" and "mörk" in user_input.text.lower() and all(s.domain == "light" for s in st) and any(s.state == "on" for s in st):
            a = op.act = "dim_up"                      # "det är mörkt här" när något redan lyser: mer ljus
        if a in ("on", "off", "toggle"):
            by: dict[str, list[str]] = {}
            for s in st:
                by.setdefault(s.domain, []).append(s.entity_id)
            for d, x in by.items():
                if d in ("button", "input_button"):
                    await call(d, "press", x)
                elif d == "automation" and a == "on":
                    await call(d, "trigger", x)
                elif d in ("scene", "script") and a != "off":
                    await call(d, "turn_on", x)
                elif d == "media_player" and a == "on" and (paus := [s.entity_id for s in st if s.entity_id in x and s.state == "paused"]):
                    await call(d, "media_play", paus)              # "sätt igång högtalaren igen": den är redan på, men pausad
                    if rest := [i for i in x if i not in paus]:
                        await call("homeassistant", "turn_on", rest)
                elif d in ("cover", "valve"):
                    await call(d, f"{'open' if a == 'on' else 'close' if a == 'off' else 'toggle'}_{d}" if a != "toggle" else "toggle", x)
                else:
                    await call("homeassistant", {"on": "turn_on", "off": "turn_off", "toggle": "toggle"}[a], x)
        elif a in ("dim", "dim_up", "dim_down", "color", "temp"):
            await self._light(call, home, op, st)
        elif a in ("open", "close", "stop", "setpos"):
            for d in dict.fromkeys(s.domain for s in st):
                x = [s.entity_id for s in st if s.domain == d]
                if d == "lock" and a in ("open", "close"):
                    await call("lock", "unlock" if a == "open" else "lock", x)
                elif d in ("switch", "input_boolean") and a in ("open", "close"):       # bevattning på en vanlig strömbrytare
                    await call("homeassistant", "turn_on" if a == "open" else "turn_off", x)
                elif a == "setpos":
                    await call(d, f"set_{d}_position", x, position=int(v))
                else:
                    await call(d, f"{a}_{d}", x)
        elif a in ("lock", "unlock"):
            await call("lock", a, ids)
        elif a.startswith("climate"):
            t = v
            if a != "climate_set":
                now = [s.attributes["temperature"] for s in st if s.attributes.get("temperature") is not None]
                if not now:
                    raise Problem("Jag vet inte vad värmen är ställd på")
                t = now[0] + (v or 1) * (1 if a == "climate_up" else -1)
                op.args["_now"] = t
            await call("climate", "set_temperature", ids, temperature=t)
        elif a == "fan_speed":
            await call("fan", "set_percentage", ids, percentage=int(v))
        elif a == "pause" and st and st[0].domain in ("vacuum", "lawn_mower"):
            await self._robots(call, ids, "pause", "pause")
        elif a in ("play", "pause", "next", "prev", "vol_set", "vol_up", "vol_down", "mute", "unmute"):
            await self._media(call, home, op, st)
        elif a == "vac_start":
            await self._robots(call, ids, "start", "start_mowing")
        elif a == "vac_dock":
            await self._robots(call, ids, "return_to_base", "dock")
        elif a == "vac_area":
            if not op.places:
                raise Problem("Vilket rum ska dammsugas?")
            areg = ar.async_get(self.hass)
            await call("vacuum", "clean_area", ids, cleaning_area_id=[x.id for x in areg.async_list_areas() if x.name in op.places])
        else:
            raise Problem("Det kan jag inte göra än")
        return replies.done(home, op)

    def _volume(self, home: Home, op: Op) -> str | None:
        """'Hur hög är volymen?': den som spelar går före, annars de som är på."""
        es = [home.by_id[i] for i in op.ids if home.by_id[i].domain == "media_player" and home.by_id[i].attrs.get("volume_level") is not None]
        es = [e for e in es if e.state == "playing"] or es
        if not es:
            return None
        return replies.cap(replies.names(f"volymen på {replies.title(e)} är {replies.num(e.attrs['volume_level'] * 100, 0)} procent" for e in es[:3])) if len(es) > 1 else f"Volymen är {replies.num(es[0].attrs['volume_level'] * 100, 0)} procent"

    async def _light(self, call, home: Home, op: Op, st: list[State]) -> None:
        a, v, ids = op.act, op.args.get("v"), [s.entity_id for s in st if s.domain == "light"]
        if not ids:
            raise Problem(f"{replies.cap(replies.title(home.by_id[op.ids[0]]))} går inte att dimra")
        modes = lambda i: set(self.hass.states.get(i).attributes.get("supported_color_modes") or ())
        if a == "dim":
            await (call("light", "turn_on", ids, brightness_pct=int(v)) if v else call("light", "turn_off", ids))
        elif a in ("dim_up", "dim_down"):
            lvl = {i: round((self.hass.states.get(i).attributes.get("brightness") or 255) / 2.55) for i in ids if self.hass.states.get(i).state == "on"}
            w = f" {replies.where(op.places)}" if op.places else ""
            if a == "dim_down" and not lvl:
                raise Problem(f"Det är redan släckt{w}")
            step, room = int(v or 25), [i for i, p in lvl.items() if a == "dim_down" or p < 99]
            if room:
                await call("light", "turn_on", room, brightness_step_pct=step if a == "dim_up" else -step)
                new = [min(100, lvl[i] + step) if a == "dim_up" else max(1, lvl[i] - step) for i in room]
                op.args["_now"], op.ids = sum(new) / len(new), tuple(room)
            elif dark := [i for i in ids if i not in lvl]:           # det som lyser är redan på max, eller inget lyser: tänd resten
                await call("light", "turn_on", dark)
                op.act, op.ids = "on", tuple(dark)
                op.scope = "entity" if lvl else op.scope
            else:
                raise Problem(f"Ljuset{w} är redan på max")
        else:
            want = {"hs", "rgb", "rgbw", "rgbww", "xy"} if a == "color" else {"color_temp", "hs", "rgb", "rgbw", "rgbww", "xy"}
            can = [i for i in ids if modes(i) & want]
            if not can:
                raise Problem("De lamporna kan inte byta färg" if len(ids) > 1 else f"{replies.cap(replies.title(home.by_id[ids[0]]))} kan inte byta färg")
            op.ids = tuple(can)
            await call("light", "turn_on", can, **({"color_name": op.args["c"]} if a == "color" else {"color_temp_kelvin": int(KELVIN.get(op.args.get("k"), op.args.get("k")))}))

    async def _media(self, call, home: Home, op: Op, st: list[State]) -> None:
        a, v = op.act, op.args.get("v")
        if op.scope != "entity":                      # utan namn menar man det som låter just nu
            busy = [s for s in st if s.state in (("paused",) if a == "play" else ("playing",))]
            if not busy and op.scope == "here":
                busy = [s for e in home.entities if e.domain == "media_player" and (s := self.hass.states.get(e.id)) and s.state in (("paused",) if a == "play" else ("playing",))]
            st = busy or ([s for s in st if s.state != "off"] or st)[:1 if op.scope == "here" else None]
        ids = [s.entity_id for s in st]
        op.ids = tuple(ids)
        if a == "play":
            await self._resume(call, ids)
        elif a in ("pause", "next", "prev"):
            await call("media_player", {"pause": "media_pause", "next": "media_next_track", "prev": "media_previous_track"}[a], ids)
        elif a in ("mute", "unmute"):
            await call("media_player", "volume_mute", ids, is_volume_muted=a == "mute")
        elif a == "vol_set":
            await call("media_player", "volume_set", ids, volume_level=min(v, 100) / 100)
        else:
            sign = 1 if a == "vol_up" else -1
            for s in st:
                now = s.attributes.get("volume_level")
                if now is None:
                    await call("media_player", "volume_up" if sign > 0 else "volume_down", [s.entity_id])
                else:
                    new = min(max(now + sign * (v or 10) / 100, 0), 1)
                    op.args["_now"] = new * 100
                    await call("media_player", "volume_set", [s.entity_id], volume_level=round(new, 2))

    async def _robots(self, call, ids: list[str], vacuum: str, mower: str) -> None:
        for d, service in (("vacuum", vacuum), ("lawn_mower", mower)):
            if mine := [i for i in ids if i.startswith(d + ".")]:
                await call(d, service, mine)

    async def _resume(self, call, ids: list[str]) -> None:
        """Fortsätt spela, och säg som det är om det inte fanns något att fortsätta på."""
        try:
            await call("media_player", "media_play", ids)
        except HomeAssistantError as e:
            _LOGGER.debug("media_play: %s", e)
        else:
            for _ in range(RESUME_SECONDS * 5):
                if any((s := self.hass.states.get(i)) and s.state in ("playing", "buffering") for i in ids):
                    return
                await asyncio.sleep(.2)
        raise Problem("Det fanns ingen musik att fortsätta med. Säg vad du vill höra, till exempel en artist")

    def _players(self, home: Home, op: Op) -> list[str] | None:
        """Spelare som går att söka i. None = det går inte att veta vilket rum som menas."""
        can: dict[str, Entity] = {}
        for e in home.entities:
            s = self.hass.states.get(e.id) if e.domain == "media_player" else None
            f = Mp(int(s.attributes.get("supported_features") or 0)) if s else Mp(0)
            if s and s.state not in ("unavailable", "unknown") and Mp.SEARCH_MEDIA in f and Mp.PLAY_MEDIA in f:
                can[e.id] = e
        if not can:
            raise Problem("Ingen av spelarna går att söka i. Det brukar kräva Music Assistant")
        low = lambda x: x.casefold().strip()

        def best(room: str) -> list[str]:
            es = [e for e in can.values() if e.area == room]
            return [min(es, key=lambda e: (e.state != "playing", low(e.name) != low(room), e.name)).id] if es else []

        if op.scope == "entity":
            names = {low(home.by_id[i].name) for i in op.ids}
            if hit := [i for i in op.ids if i in can] or [i for i, e in can.items() if low(e.name) in names][:1]:
                return hit
        elif op.scope == "area":
            rooms = [r for p in op.places for r in (home.floors[p][1] if p in home.floors else (p,))]
            if hit := [i for r in rooms for i in best(r)]:
                return hit
            raise Problem(f"Det finns ingen spelare {replies.where(op.places)} som går att söka i")
        elif op.scope == "home":
            if hit := [i for i, e in can.items() if low(e.name) in WHOLE_HOUSE][:1]:
                return hit
            raise Problem("Jag hittar ingen spelargrupp för hela huset. Säg ett rum i stället")
        here = best(op.args.get("_here") or "")
        busy = [i for i, e in can.items() if e.state == "playing"]
        return here or (busy if len(busy) == 1 else list(can) if len(can) == 1 else None)

    async def _play(self, user_input, home: Home, op: Op) -> str:
        """Sök, välj rätt träff och spela. Går den inte att spela provas nästa."""
        q, ids = musik.query(op.args["q"]), self._players(home, op)
        if ids is None:
            raise Problem("Säg vilket rum musiken ska spelas i")
        op.ids = tuple(ids)
        svar = await self.hass.services.async_call("media_player", "search_media", {"entity_id": ids[0], "search_query": q}, blocking=True, context=user_input.context, return_response=True)
        found = (svar or {}).get(ids[0])
        hits = []
        for x in getattr(found, "result", None) or []:
            k = x.media_content_id.partition("://")[2].split("/")[0]
            k = "directory" if k == "audiobook" else k if k in ("artist", "album", "track", "playlist", "podcast", "radio") else str(getattr(x.media_class, "value", x.media_class))
            if x.can_play:
                hits.append(musik.Hit(x.title or "", k, x.media_content_type, x.media_content_id))
        plans = musik.pick(q, hits, op.args.get("mk"))
        if not plans:
            raise Problem(f"Jag hittar ingen musik som heter {q}")
        for name, what in plans:
            try:
                for i in ids:
                    await self._start(user_input, i, what)
            except HomeAssistantError as e:
                _LOGGER.warning("Kunde inte spela %s (%s): %s", what[0].title, what[0].uri, e)
                continue
            _LOGGER.debug("Spelar %s på %s", [h.uri for h in what], ids)
            return f"Spelar {name}"
        raise Problem(f"Jag hittade {plans[0][0]}, men det gick inte att spela")

    async def _start(self, user_input, player: str, what: list[musik.Hit]) -> None:
        reg, st = er.async_get(self.hass).async_get(player), self.hass.states.get(player)
        if len(what) > 1 and reg and reg.platform == "music_assistant":
            await self._call(user_input, "music_assistant", "play_media", [player], media_id=[h.uri for h in what], enqueue="replace")
            return
        more = {"enqueue": "replace"} if st and Mp.MEDIA_ENQUEUE in Mp(int(st.attributes.get("supported_features") or 0)) else {}
        await self._call(user_input, "media_player", "play_media", [player], media_content_id=what[0].uri, media_content_type=what[0].type, **more)

    async def _intent(self, user_input, intent_type: str, /, **slots) -> intent.IntentResponse:
        return await intent.async_handle(self.hass, DOMAIN, intent_type, {k: {"value": v} for k, v in slots.items() if v is not None}, user_input.text, user_input.context, user_input.language,
                                         conversation.DOMAIN, user_input.device_id, user_input.satellite_id, self.entity_id)

    async def _timer(self, user_input, op: Op) -> str:
        a, g = op.act, op.args
        sl = {k: int(g[s]) for k, s in (("hours", "h"), ("minutes", "m"), ("seconds", "s"), ("start_hours", "sh"), ("start_minutes", "sm"), ("start_seconds", "ss")) if g.get(s) is not None}
        if g.get("n"):
            sl["name"] = g["n"]
        if op.places:
            sl["area"] = op.places[0]
        if sl.get("name") and a != "timer_start":      # "potatistimern" ska hitta timern som startades "för potatisen"
            r = await self._intent(user_input, "HassTimerStatus")
            want = sl["name"].lower()
            hit = [x["name"] for x in r.speech_slots.get("timers", []) if x["name"] and _alike(want, x["name"].lower())]
            if hit:
                sl["name"] = hit[0]
        if g.get("cmd"):
            sl["conversation_command"] = g["cmd"]
        name = {"timer_start": "HassStartTimer", "timer_cancel": "HassCancelTimer", "timer_cancel_all": "HassCancelAllTimers", "timer_inc": "HassIncreaseTimer", "timer_dec": "HassDecreaseTimer",
                "timer_pause": "HassPauseTimer", "timer_resume": "HassUnpauseTimer", "timer_status": "HassTimerStatus"}[a]
        try:
            r = await self._intent(user_input, name, **sl)
        except intent.IntentHandleError as e:
            if a == "timer_cancel" and g.get("n") and syfta.removal(user_input.text):
                raise Problem(f"Jag hittar varken en timer eller en vara på listan som heter {g['n']}") from e
            raise Problem({"timer_not_found": "Jag hittar ingen sådan timer", "multiple_timers_matched": "Det finns flera timers, säg vilken", "no_timer_support": "Den här enheten kan inte ha timers"}.get(getattr(e, "response_key", None), "Det gick inte att ändra timern")) from e
        t = replies.dur(g.get("h", 0) * 3600 + g.get("m", 0) * 60 + g.get("s", 0))
        nm = f" för {g['n']}" if g.get("n") else ""
        if a == "timer_status":
            ts = r.speech_slots.get("timers", [])
            return replies.names(f"{replies.dur(x['total_seconds_left'])} kvar" + (f" på {x['name']}" if x["name"] else "") for x in ts) if ts else "Ingen timer är igång"
        if g.get("cmd"):
            return f"Okej, om {t}"
        return {"timer_start": f"Timer{nm} på {t}", "timer_cancel": "Timern är borttagen", "timer_cancel_all": "Alla timers är borttagna", "timer_inc": f"Lade till {t}", "timer_dec": f"Drog av {t}",
                "timer_pause": "Timern är pausad", "timer_resume": "Timern går igen"}[a]

    async def _list(self, user_input, home: Home, op: Op) -> str:
        ids = self._lists(home, op.ids)
        if not ids:
            raise Problem("Du har ingen lista i Home Assistant")
        name, item = replies.title(home.by_id[ids[0]]), op.args.get("i", "")
        if op.act == "list_add":
            await self._call(user_input, "todo", "add_item", ids[:1], item=replies.cap(item))
            return f"Jag har lagt till {item}"
        have = await self._items(ids[0])
        if op.act == "list_show":
            if have and user_input.text.lower().startswith("hur m"):
                return f"Det står {len(have) if len(have) > 12 else replies._n(len(have)) if len(have) > 1 else 'en'} {'saker' if len(have) > 1 else 'sak'} på {name}: {replies.names(x.lower() for x in have[:15])}"
            return f"På {name} finns {replies.names(x.lower() for x in have[:15])}" + (f" och {len(have) - 15} saker till" if len(have) > 15 else "") if have else f"{replies.cap(name)} är tom"
        hit, sure = syfta.item(item, have)
        if hit is None:
            raise Problem(f"{replies.cap(item)} står inte på {name}")
        if not sure:
            raise Ask(f"{replies.cap(item)} står inte på {name}. Menade du {hit.lower()}?", Op(op.act, op.ids, {**op.args, "i": hit}, op.scope, op.places))
        if op.act == "list_done":
            await self._call(user_input, "todo", "update_item", ids[:1], item=hit, status="completed")
            return f"{replies.cap(hit)} är avbockat"
        await self._call(user_input, "todo", "remove_item", ids[:1], item=hit)
        return f"Jag har tagit bort {hit.lower()}"

    async def _weather(self, op: Op) -> str:
        st = next((s for s in self.hass.states.async_all("weather") if s.state not in ("unavailable", "unknown")), None)
        if st is None:
            raise Problem("Jag har ingen vädertjänst att fråga")
        day, asp, fc = op.args.get("day"), op.args.get("asp"), []
        if asp == "sun" and (sun := self.hass.states.get("sun.sun")):
            word, k = ("ner", "next_setting") if sun.state == "above_horizon" else ("upp", "next_rising")
            return f"Solen går {word} klockan {dt_util.as_local(dt_util.parse_datetime(sun.attributes[k])):%H.%M}"
        try:
            r = await self.hass.services.async_call("weather", "get_forecasts", {"entity_id": st.entity_id, "type": "daily"}, blocking=True, return_response=True)
            now = dt_util.now().date()
            days = [(dt_util.as_local(dt_util.parse_datetime(f["datetime"])).date(), f) for f in r[st.entity_id]["forecast"]]
            off = {"tomorrow": lambda d: (d - now).days == 1, "weekend": lambda d: d.weekday() >= 5 and 0 <= (d - now).days < 7}.get(day, lambda d: d == now)
            fc = [f for d, f in days if off(d)][:2]
        except (HomeAssistantError, KeyError, ValueError):
            _LOGGER.debug("Ingen dygnsprognos från %s", st.entity_id)
        cur = {"condition": st.state, "temperature": st.attributes.get("temperature"), "wind_speed": st.attributes.get("wind_speed"), "wind_unit": st.attributes.get("wind_speed_unit")}
        return replies.weather(asp, None if day == "today" and not fc else day, cur, fc)


_WHY = {"area_mapping_not_configured": "Dammsugaren vet inte var rummen är än. Koppla rummen i dammsugarens inställningar i Home Assistant",
        "areas_not_mapped": "Det rummet är inte kopplat i dammsugarens karta än"}


def _alike(a: str, b: str) -> bool:
    """Samma ord i olika böjning: 'potatis', 'potatisen', 'pasta', 'pastan'."""
    n = min(len(a), len(b))
    return a[:n] == b[:n] and abs(len(a) - len(b)) <= 3 or n > 4 and a[:n - 1] == b[:n - 1] and abs(len(a) - len(b)) <= 3


def _area_of(hass: HomeAssistant, dev) -> str | None:
    """Enhetens rum. I nyare Home Assistant ärver en underenhet huvudenhetens rum."""
    if dev is None:
        return None
    inherit = getattr(dr, "async_get_effective_area_id", None)
    return inherit(hass, dev) if inherit else dev.area_id


def _same(ops: list[Op]) -> list:
    """Vad som skulle hända, oavsett hur det tolkades fram."""
    return [(o.act, tuple(sorted(o.ids)), o.problem, tuple(sorted((k, str(v)) for k, v in o.args.items() if not k.startswith("_")))) for o in ops]


def _battery(home: Home, text: str, devices) -> int | None:
    """Batterinivån hos apparaten som nämns. "Uppgiften finns inte" får inte sägas om en givare som finns."""
    if not re.search(r"batteri|hur laddad|laddningsnivå", text, re.I) or not (said := syfta.device_in(text, devices)):
        return None
    for i, c in enumerate(home.cands):
        e = home.by_id[c.refs[0]] if c.kind == "entity" else None
        if e and e.domain == "sensor" and e.dclass == "battery" and syfta.device_in(said, {c.words[0]}) and not re.search(r"mål|gräns|target|limit", e.name, re.I):
            return i
    return None


def _of_kind(home: Home, text: str, domain: str, frame: Frame) -> Frame | None:
    """"Är mediespelaren igång?" och "stäng av fläkten" ska handla om en spelare och en fläkt, i rummet som nämns om något nämns."""
    noun = next(w for w in syfta.words(text) if w in syfta.KINDS)
    if any(c.kind != "entity" for c in (home.cands[i] for i in frame.targets)) or any(home.by_id[r].domain == domain or noun[:4] in home.by_id[r].name.lower() for i in frame.targets for r in home.cands[i].refs):
        return None
    said = f" {' '.join(name_words(text))} "
    room = [i for i, c in enumerate(home.cands) if c.kind == "area" and any(f" {' '.join(name_words(n))} " in said for n in (c.refs[0], area_definite(c.refs[0]), area_definite(swedish(c.refs[0]))))]
    names = {home.cands[i].refs[0] for i in room}
    hit = [i for i, c in enumerate(home.cands) if c.kind == "entity" and home.by_id[c.refs[0]].domain == domain and (not names or c.area in names)]
    if frame.intent != "q":
        return Frame(frame.intent, hit if len(hit) == 1 else room, slots={"d": domain}) if any(e.domain == domain for e in home.entities) else None
    return Frame("q", hit) if len(hit) == 1 else Frame("which", room, slots={"d": domain, "st": "on"}) if hit else None


def _annan_scen(home: Home, text: str, op: Op) -> bool:
    """"Kör godnatt" när det bara finns en scen som heter Solnedgång: fråga hellre än att köra den."""
    es = [home.by_id[i] for i in op.ids]
    if op.act != "on" or op.scope != "entity" or not es or any(e.domain not in ("scene", "script", "automation") for e in es):
        return False
    said = syfta.words(text)
    return not any(tid.samma(a, b) or phonetic(a) == phonetic(b) or min(len(a), len(b)) > 3 and (a in b or b in a) for e in es for n in (e.name, *e.aliases) for b in syfta.words(n) for a in said)


def _chosen(home: Home, ids, text: str) -> tuple[str, ...]:
    """Vilken av de uppräknade som svaret pekar ut, vid namn eller rum."""
    said = f" {' '.join(name_words(re.sub(r'^(?:den|det|jag menar|menar) ', '', text.strip().lower())))} "
    es = [home.by_id[i] for i in ids]
    full = [e.id for e in es if any(f" {' '.join(name_words(n))} " in said for n in (e.name, replies.title(e)))]
    room = [e.id for e in es if e.area and any(f" {' '.join(name_words(n))} " in said for n in (e.area, area_definite(e.area)))]
    form = [i for i in named(home, re.sub(r"\b(?:den|det|i|på|vid|jag|menar|tack)\b", "", said), tuple({e.domain for e in es})) if i in ids]
    return next((tuple(x) for x in (full, form, room) if len(x) == 1), ())
