"""Riktig Home Assistant Core: svensk mening in, verkligt ändrat tillstånd och svenskt svar ut."""
import asyncio

import pytest


def one(by, n, d):
    return by[(n, d)][0]


async def test_lampor(hemma):
    hass, by, say = hemma
    L = lambda n: one(by, n, "light")
    print(await say("släck stjärnan"))
    assert not L("Stjärna kontor").is_on
    print(await say("tänd odlingslampan och köksbänken"))
    assert L("Odlingslampa").is_on and L("Köksbänk").is_on
    print(await say("dimra den till 40 procent"))
    print(await say("släck allt utom i köket"))
    assert L("Köksbänk").is_on and not any(x.is_on for (n, d), xs in by.items() if d == "light" for x in xs if x.r.get("areas") != "Kök" and x.available)
    print(await say("tänd här inne"))
    assert L("Skrivbord").is_on and L("Stjärna kontor").is_on and not L("Olles säng").is_on
    print(await say("och i sovrummet också"))
    assert L("Olles säng").is_on
    print(await say("dimra sovrummet till trettio procent"))
    assert round(L("Olles säng").brightness / 2.55) == 30
    print(await say("gör golvlampan röd"))
    assert L("Golvlampa").hs_color[0] == 0


async def test_las_kraver_ja(hemma):
    hass, by, say = hemma
    lock = one(by, "Tvättstuga", "lock")
    s = await say("lås upp dörren i tvättstugan")
    print(s)
    assert lock.is_locked and say.more and "?" in s
    print(await say("nej"))
    assert lock.is_locked
    await say("lås upp dörren i tvättstugan")
    print(await say("ja"))
    assert not lock.is_locked
    print(await say("lås dörren"))
    assert lock.is_locked


async def test_varme_musik_dammsugare(hemma):
    hass, by, say = hemma
    c = one(by, "NIBE F1245 Climate 1", "climate")
    print(await say("sätt värmen på 21 grader"))
    assert c.target_temperature == 21 and one(by, "Kia Luftkonditionering", "climate").target_temperature == 21.0
    print(await say("höj värmen två grader"))
    assert c.target_temperature == 23
    p = next(x for x in by[("Kök", "media_player")] if x.r.get("areas"))
    print(await say("spela musik i köket"))
    assert p.state == "playing"
    print(await say("sänk volymen till 20 procent"))
    assert p.volume_level == .2
    print(await say("pausa musiken"))
    assert p.state == "paused"
    print(await say("starta dammsugaren"))
    assert one(by, "Dreame L10", "vacuum").activity == "cleaning"


async def test_fragor(hemma):
    hass, by, say = hemma
    for q, a in (("hur varmt är det i sovrummet", "17,4"), ("hur mycket batteri har kian", "70 procent"), ("är dörren låst", "låst"), ("vad är elpriset", "kron"), ("hur långt räcker volvon", "223 kilometer"),
                 ("är någon lampa tänd i köket", "inga lampor"), ("blir det regn imorgon", "4,2 millimeter"), ("hur varmt är det ute", "1,2 grader"), ("är fönstret på kontoret stängt", "stängt")):
        s = await say(q)
        print(q, "→", s)
        assert a in s, (q, s)


async def test_listor_och_timers(hemma):
    hass, by, say = hemma
    t = one(by, "Inköpslista", "todo")
    print(await say("lägg till mjölk och två paket kaffe på inköpslistan"))
    assert [x.summary for x in t.todo_items] == ["Smör", "Mjölk", "Två paket kaffe"]
    s = await say("vad står på inköpslistan")
    print(s)
    assert "mjölk" in s
    print(await say("ta bort smör från inköpslistan"))
    assert "Smör" not in [x.summary for x in t.todo_items]
    print(await say("sätt en timer på tio minuter"))
    assert say.timers[-1][1].seconds == 600
    s = await say("hur lång tid är det kvar på timern")
    print(s)
    assert "minut" in s
    print(await say("påminn mig om potatisen om 20 minuter"))
    s = await say("hur lång tid är det kvar på potatistimern")
    print(s)
    assert "potatisen" in s
    k = one(by, "Skrivbord", "light")
    assert k.is_on
    print(await say("släck kontoret om 2 sekunder"))
    assert k.is_on
    await asyncio.sleep(2.6)
    await hass.async_block_till_done()
    assert not k.is_on                                 # HA skickade tillbaka kommandot till Tjelvar när tiden gått ut


async def test_grans(hemma):
    hass, by, say = hemma
    s = await say("sätt på poolpumpen")
    print(s)
    assert "poolpumpen" in s
    before = {s.entity_id: s.state for s in hass.states.async_all() if s.domain != "conversation"}
    for q in ("vem vann melodifestivalen 1999", "nej men det var ju bra gjort av dem", "hej", "vad kan du göra", "berätta ett skämt"):
        print(q, "→", await say(q))
    assert before == {s.entity_id: s.state for s in hass.states.async_all() if s.domain != "conversation"}


async def test_reservagent(hemma):
    """Allmänna frågor går vidare till vald agent."""
    from unittest.mock import patch
    hass, by, say = hemma
    hass.states.async_set("conversation.ollama", "x")
    hass.config_entries.async_update_entry(say.entry, options={"confirm_unlock": True, "ask_below": 55, "fallback_agent": "conversation.ollama"})
    await hass.async_block_till_done()
    from homeassistant.components import conversation
    from homeassistant.helpers import intent
    r = intent.IntentResponse(language="sv")
    r.async_set_speech("Canberra.")
    real, seen = conversation.async_converse, []

    async def fake(h, text, conv, ctx, lang, agent, *a):
        seen.append((text, agent))
        return conversation.ConversationResult(response=r, conversation_id=conv)
    with patch("custom_components.tjelvar.conversation.conversation.async_converse", fake):
        assert await say("vad heter huvudstaden i australien") == "Canberra."
    assert seen == [("vad heter huvudstaden i australien", "conversation.ollama")]


async def test_saknad_uppgift_ger_inte_fel_bil(hemma):
    """Volvo har ingen låsgivare. Då ska svaret inte handla om Kia."""
    hass, by, say = hemma
    s = await say("är volvon låst")
    print(s)
    assert "Kia" not in s and "finns inte" in s
    assert "Kia" in await say("är kian låst")


async def test_dammsug_rum(hemma):
    """Rummet ska nå dammsugaren hela vägen genom HA:s rumskarta, även när roboten nämns."""
    from homeassistant.helpers import area_registry as ar, entity_registry as er
    hass, by, say = hemma
    v = one(by, "Dreame L10", "vacuum")
    s = await say("dammsug köket")                     # ingen karta kopplad än: begripligt svar, ingen krasch
    print(s)
    assert "Koppla rummen" in s
    sov = ar.async_get(hass).async_get_area_by_name("Sovrum").id
    er.async_get(hass).async_update_entity_options(v.entity_id, "vacuum", {"area_mapping": {sov: ["16"]}})
    print(await say("kan roboten dammsuga i sovrummet"))
    assert v.cleaned == ["16"]


async def test_pastaenden(hemma):
    """'Det är mörkt i köket' ska märkas, även när något redan lyser, och svaret ska stämma med det som hände."""
    hass, by, say = hemma
    L = lambda n: one(by, n, "light")
    pct = lambda n: round(L(n).brightness / 2.55) if L(n).is_on else 0
    await say("tänd köksbänken på 40 procent")
    print(s := await say("det är mörkt i köket"))
    assert pct("Köksbänk") == 65 and "65 procent" in s
    print(s := await say("det är för ljust i köket"))
    assert pct("Köksbänk") == 40 and "40 procent" in s
    await say("sätt köksbänken på 100 procent")
    print(await say("det är mörkt i köket"))
    assert L("Ledlist kök").is_on                       # köksbänken är redan på max: då tänds resten
    await say("släck i källaren")
    print(s := await say("det är ljust i källaren"))
    assert "redan släckt" in s and not L("Vägglampa källare h").is_on
    print(await say("det är mörkt i källaren"))
    assert L("Vägglampa källare h").is_on and L("Vägglampa källare v").is_on


async def test_varme_utan_termostat_i_rummet(hemma):
    hass, by, say = hemma
    c = one(by, "NIBE F1245 Climate 1", "climate")
    print(s := await say("det är kallt i sovrummet"))
    assert "ingen termostat i sovrummet" in s and say.more and c.target_temperature == 23
    print(await say("ja"))
    assert c.target_temperature == 24
    print(await say("det är varmt i sovrummet"))
    print(await say("ja"))
    assert c.target_temperature == 23 and one(by, "Kia Luftkonditionering", "climate").target_temperature == 21


async def test_grasklippare_och_markis(hemma):
    hass, by, say = hemma
    m, a = one(by, "Automower", "lawn_mower"), one(by, "Markis altan", "cover")
    assert await say("starta gräsklipparen") == "Gräsklipparen är igång." and m.activity == "mowing"
    assert one(by, "Dreame L10", "vacuum").activity == "docked"
    assert await say("skicka hem gräsklipparen") == "Gräsklipparen åker hem." and m.activity == "returning"
    print(await say("fäll ut markisen"))
    assert a.current_cover_position == 100              # en utfälld markis är öppen i Home Assistant
    print(await say("dra in markisen"))
    assert a.current_cover_position == 0
    print(await say("fäll ut markisen till hälften"))
    assert a.current_cover_position == 50


async def test_engelska_namn(hemma):
    """Rummen och prylarna heter något på engelska men man pratar svenska, och får svenska svar."""
    from homeassistant.helpers import area_registry as ar, entity_registry as er
    hass, by, say = hemma
    areg, ereg = ar.async_get(hass), er.async_get(hass)
    for sv, en in {"Kök": "Kitchen", "Kontor": "Office", "Sovrum": "Bedroom", "Källare": "Basement", "Hall": "Hallway"}.items():
        areg.async_update(areg.async_get_area_by_name(sv).id, name=en)
    for (n, d), en in {("Taklampa kök", "light"): "Kitchen Ceiling Light", ("Köksbänk", "light"): "Kitchen Counter", ("Skrivbord", "light"): "Desk Lamp", ("Kaffebryggare", "switch"): "Coffee Maker"}.items():
        ereg.async_update_entity(one(by, n, d).entity_id, name=en)
    await hass.async_block_till_done()
    s = await say("tänd i köket")
    print(s)
    assert s == "Jag har tänt i köket." and one(by, "Taklampa kök", "light").is_on
    print(await say("släck på kontoret"))
    assert not one(by, "Skrivbord", "light").is_on
    print(await say("tänd skrivbordslampan"))
    assert one(by, "Skrivbord", "light").is_on
    print(await say("sätt på kaffebryggaren"))
    assert one(by, "Kaffebryggare", "switch").is_on
