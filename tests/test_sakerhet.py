"""Det som inte får hända: en fråga som ändrar något, fel dörr som låses upp, "klart" utan att något hände."""
import pytest
from homeassistant.helpers import area_registry as ar, entity_registry as er


@pytest.fixture
async def hus(hemma):
    """Hemmet, plus ett sätt att ställa in fler enheter och en lista över allt Tjelvar har bett Home Assistant göra."""
    hass, by, say = hemma
    gjort = []

    def lyssna(e):
        if e.data["domain"] in ("conversation", "todo") and e.data["service"] in ("process", "get_items"):
            return
        ids = e.data["service_data"].get("entity_id") or []
        gjort.append((f"{e.data['domain']}.{e.data['service']}", tuple([ids] if isinstance(ids, str) else ids), {k: v for k, v in e.data["service_data"].items() if k != "entity_id"}))
    hass.bus.async_listen("call_service", lyssna)

    def ny(eid, name, area=None, state="off", tjanster=(), **attrs):
        dom, oid = eid.split(".")
        r = er.async_get(hass).async_get_or_create(dom, "pahittat", oid, suggested_object_id=oid)
        reg = ar.async_get(hass)
        er.async_get(hass).async_update_entity(r.entity_id, name=name, area_id=(reg.async_get_area_by_name(area) or reg.async_create(area)).id if area else None)
        hass.states.async_set(r.entity_id, state, {"friendly_name": name, **attrs})
        from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
        async_expose_entity(hass, "conversation", r.entity_id, True)
        for t in tjanster:
            if not hass.services.has_service(dom, t):
                hass.services.async_register(dom, t, lambda call: None)
        return r.entity_id
    return hass, by, say, ny, gjort


async def test_en_fraga_andrar_aldrig_nagot(hus):
    hass, by, say, ny, gjort = hus
    ny("calendar.familjen", "Familjen")
    fore = {s.entity_id: s.state for s in hass.states.async_all() if s.domain not in ("conversation", "sensor")}
    for t in ["Är mediespelaren igång, pausad eller stoppad?", "är musiken på kontoret pausad", "är lampan i köket på eller av", "hur hög är volymen", "är det tänt eller släckt i sovrummet", "är värmen på eller av", "när stängdes garaget",
              "hur kan musiken vara så hög", "vilken lampa är starkast i köket", "varför är det släckt i hallen", "står dammsugaren i dockan eller städar den", "är ytterdörren låst eller olåst", "har jag låst upp ytterdörren",
              "säg mig, är taklampan i köket tänd? Svara ja eller nej."]:
        print(t, "→", await say(t, t))
        await say("ja", t)                             # ett ja efteråt får inte heller sätta igång något
    assert gjort == []
    assert fore == {s.entity_id: s.state for s in hass.states.async_all() if s.entity_id in fore}


async def test_artig_begaran_ar_ingen_fraga(hus):
    hass, by, say, ny, gjort = hus
    lampa = by[("Taklampa kök", "light")][0]
    for t in ["är du snäll och tänder i köket", "kan du tända i köket", "var snäll och tänd i köket", "tänd i köket, tack", "kan du tända i köket är du snäll"]:
        await say("släck i köket")
        assert not lampa.is_on
        await say(t)
        assert lampa.is_on, t


async def test_lasa_upp_kraver_att_man_vet_vilken(hus):
    hass, by, say, ny, gjort = hus
    ny("lock.altan", "Altandörr", "Uterum", "locked", ["lock", "unlock"])
    ny("lock.smart", "Smart lås", "Källare", "locked")
    s = await say("lås upp dörren", "a")
    assert s.startswith("Vilken menar du") and say.more and not gjort
    s = await say("altandörren", "a")
    assert s == "Ska jag låsa upp altandörren?" and not gjort
    await say("ja", "a")
    assert gjort[-1][:2] == ("lock.unlock", ("lock.altan",)) and len([g for g in gjort if g[0] == "lock.unlock"]) == 1
    gjort.clear()
    s = await say("lås upp dörren", "b")
    assert await say("alla", "b") == "Ska jag låsa upp alla dörrar?" and not gjort
    await say("nej", "b")
    assert not gjort
    assert await say("lås upp alla dörrar", "c") == "Ska jag låsa upp alla dörrar?"


async def test_en_ventil_ar_inget_solskydd(hus):
    hass, by, say, ny, gjort = hus
    v = ny("valve.tomt", "Bevattningsventil", "Uterum", "closed", ["open_valve", "close_valve", "set_valve_position"], current_position=0)
    await say("öppna bevattningsventilen")
    assert gjort[-1][:2] == ("valve.open_valve", (v,))
    await say("sätt bevattningsventilen på 40 procent")
    assert gjort[-1] == ("valve.set_valve_position", (v,), {"position": 40})
    await say("stäng bevattningsventilen")
    assert gjort[-1][:2] == ("valve.close_valve", (v,))
    assert not [g for g in gjort if g[0].startswith("cover")]


async def test_klockslag_och_villkor_gors_inte_pa_en_gang(hus):
    hass, by, say, ny, gjort = hus
    for t in ["släck i hallen klockan tio", "släck i hallen när det blir ljust", "sänk värmen till 18 grader klockan elva ikväll", "släck i hallen varje kväll", "tänd i köket vid solnedgången", "släck i hallen när filmen är slut", "tänd i köket mellan sju och åtta"]:
        s = await say(t, t)
        assert not s.startswith("Jag har"), (t, s)
    assert gjort == [] and not say.timers
    assert await say("släck i hallen om tio minuter") == "Okej, om 10 minuter."


async def test_bojda_namn_hittas(hus):
    hass, by, say, ny, gjort = hus
    f = ny("fan.sovrum", "Sovrumsfläkt", "Sovrum", "off", ["turn_on", "turn_off", "set_percentage"])
    await say("sätt på fläkten")
    assert hass.states.get(f) and gjort[-1][1] == (f,) and gjort[-1][0].endswith("turn_on")
    k = ny("fan.kallare", "Källarfläkt", "Källare")
    s = await say("sätt på fläkten", "d")                          # nu finns två, och ingen av dem på kontoret
    assert say.more and "?" in s


async def test_listans_namn_ar_ingen_vara(hus):
    hass, by, say, ny, gjort = hus
    ny("todo.jobb", "Personliga uppgifter", None, "0", ["add_item"])
    await say("lägg till ring mormor på listan personliga uppgifter")
    lagt = [g for g in gjort if g[0] == "todo.add_item"]
    assert len(lagt) == 1 and lagt[0][1] == ("todo.jobb",) and lagt[0][2]["item"].lower() == "ring mormor", lagt


async def test_fel_dorr_lases_inte(hus):
    """Bara bakdörren har ett lås. Då är det inte ytterdörren som blir låst."""
    from tjelvar.home import other_door
    from tjelvar.home import Entity, Home
    h = Home([Entity("lock.b", "Bakdörrslås", "lock", "Garage"), Entity("lock.f", "Front Door", "lock", "Hallway"), Entity("lock.s", "Smart lås", "lock", "Entré")], {"Garage": (), "Hallway": (), "Entré": ()})
    assert other_door(h, "lås låset på ytterdörren", "lock.b")
    assert not other_door(h, "lås ytterdörren", "lock.f") and not other_door(h, "lås bakdörren", "lock.b") and not other_door(h, "lås garagedörren", "lock.b")
    assert not other_door(h, "lås entrélåset", "lock.s") and not other_door(h, "lås dörren", "lock.b") and not other_door(h, "lås det smarta låset", "lock.b")


async def test_pausad_hogtalare_fortsatter(hus):
    hass, by, say, ny, gjort = hus
    ny("media_player.ute", "Utomhushögtalare", "Uterum", "paused", ["media_play", "media_pause", "turn_on"])
    await say("sätt igång utomhushögtalarna igen")
    assert gjort[-1][:2] == ("media_player.media_play", ("media_player.ute",))


async def test_fragan_galler_ratt_slags_sak(hus):
    """Bara spelaren kan vara pausad, och bilens batteri finns fast det finns två givare för det."""
    hass, by, say, ny, gjort = hus
    ny("calendar.familjen", "Familjen")
    for t in ("Är mediespelaren i uterummet igång, pausad eller stoppad?", "har jag något i min kalender idag", "vad står det i familjens kalender"):
        s = await say(t, t)
        print(t, "→", s)
        assert "lista" not in s.lower() and "termostat" not in s.lower()
    assert gjort == []


async def test_osaker_pa_vagen_men_inte_pa_malet(hus):
    """Två tolkningar som ger samma sak räknas ihop, så då behövs ingen motfråga."""
    from tjelvar.runtime import Tjelvar
    from tjelvar.home import Entity, Home
    m = Tjelvar("custom_components/tjelvar/core/tjelvar.npz")
    m.set_home(Home([Entity("climate.k", "Termostat kök", "climate", "Kök"), Entity("light.k", "Taklampa", "light", "Kök")], {"Kök": ()}))
    r = m.parse("sätt termostaten på 21 grader", "Kök")
    n = m.parse("sätt termostaten på 21 grader", "Kök", r.next_best[0])
    assert r.next_best[1] <= r.pmin <= 1 and n.ids[:len(r.next_best[0])] == r.next_best[0] and n.ids != r.ids


async def test_halvera(hus):
    hass, by, say, ny, gjort = hus
    await say("tänd i köket")
    gjort.clear()
    await say("halvera ljuset i köket")
    assert gjort and all(g[0] == "light.turn_on" and g[2].get("brightness_pct") == 50 for g in gjort), gjort


async def test_flakten_ar_ingen_strombrytare(hus):
    """Pekar modellen på fel slags sak rättas det efter vad som faktiskt sades."""
    from custom_components.tjelvar.conversation import _of_kind
    from custom_components.tjelvar.core.home import Entity, Home
    from custom_components.tjelvar.core.schema import Frame
    h = Home([Entity("switch.s", "Bedroom Switch", "switch", "Sovrum"), Entity("fan.t", "Ceiling", "fan", "Vardagsrum"), Entity("switch.f", "Badrumsfläkt", "switch", "Badrum")], {"Sovrum": (), "Vardagsrum": (), "Badrum": ()})
    ix = {c.refs[0]: i for i, c in enumerate(h.cands)}
    assert _of_kind(h, "stäng av fläkten i vardagsrummet", "fan", Frame("off", [ix["switch.s"]])).targets == [ix["fan.t"]]
    assert _of_kind(h, "stäng av fläkten i badrummet", "fan", Frame("off", [ix["switch.f"]])) is None
    assert _of_kind(h, "stäng av fläkten", "fan", Frame("off", [ix["fan.t"]])) is None


async def test_en_scen_med_annat_namn_kors_inte(hus):
    """"Kör godnatt" ska inte bli scenen Solnedgång bara för att den är ensam."""
    hass, by, say, ny, gjort = hus
    ny("scene.sol", "Solnedgång", "Uterum", "2026-12-22T14:02:54+00:00", ["turn_on"])
    await say("kör godnatt")
    await say("kör middagsljuset")
    assert not [g for g in gjort if g[0] == "scene.turn_on"]
    assert await say("sätt på solnedgång", "b") == "Kör Solnedgång."
    assert [g[1] for g in gjort if g[0] == "scene.turn_on"] == [("scene.sol",)]
