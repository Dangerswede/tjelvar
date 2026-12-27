"""Start och slut, maskiner som blir klara och sådant som ska ha varit så ett tag."""

import pytest
from test_sakerhet import hus  # noqa: F401
from test_senare import planer, senare, slackt, starta_om, tant, tid  # noqa: F401


@pytest.fixture
async def m(senare):  # noqa: F811
    hass, by, say, ny, gjort, till = senare

    async def blir(e, v, **k):
        hass.states.async_set(e, v, {**hass.states.get(e).attributes, **k})
        await hass.async_block_till_done()
    return hass, say, ny, gjort, till, blir


# ------------------------------------------------------------------ start och slut
async def test_mellan_tva_klockslag(m):
    hass, say, ny, gjort, till, blir = m
    assert await say("tänd i hallen mellan sju och nio varje dag") == "Okej, jag ska tända i hallen varje dag klockan 7.00 och släcka i hallen varje dag klockan 9.00."
    assert not gjort
    for d in (27, 28):
        await till(2026, 12, d, 7, 0, 1)
        assert tant(gjort) and not slackt(gjort)
        await till(2026, 12, d, 9, 0, 1)
        assert slackt(gjort)
        gjort.clear()
    assert await say("tänd inte i hallen imorgon") == "Okej, jag hoppar över det imorgon. Sedan fortsätter det som vanligt."
    await till(2026, 12, 29, 7, 0, 1)
    await till(2026, 12, 29, 9, 0, 1)
    assert not gjort
    assert (await say("ta bort planen")).startswith("Okej, jag ska inte tända i hallen varje dag klockan 7.00") and planer(hass, say) == []


async def test_over_midnatt_och_hoppa_over(m):
    hass, say, ny, gjort, till, blir = m
    s = await say("tänd fasadbelysningen varje fredag mellan elva på kvällen och två")
    assert planer(hass, say) == [] or "varje lördag klockan 2.00" in s, s
    await say("ta bort alla planer")
    s = await say("släck i köket mellan elva och sex varje kväll", "b")
    assert s == "Okej, jag ska släcka i köket varje dag klockan 23.00 och tända i köket varje dag klockan 6.00.", s
    await say("nej", "b")
    assert planer(hass, say) == []                                    # nej tar bort båda


async def test_till_klockan_elva_borjar_nu(m):
    hass, say, ny, gjort, till, blir = m
    assert await say("tänd i hallen till klockan elva") == "Jag har tänt i hallen. Jag ska släcka i hallen klockan 23.00."
    assert tant(gjort) and planer(hass, say) == ["släcka i hallen klockan 23.00"]
    assert await say("och i köket också") == "Jag har tänt i köket. Jag ska släcka i köket klockan 23.00."
    gjort.clear()
    await till(2026, 12, 26, 23, 0, 1)
    assert len([g for g in gjort if g[0] == "homeassistant.turn_off"]) == 2 and not planer(hass, say)


async def test_i_tio_minuter_ar_inte_om_tio_minuter(m):
    """Förut tändes lampan EFTER tio minuter."""
    hass, say, ny, gjort, till, blir = m
    s = await say("tänd i hallen i tio minuter")
    assert s == "Jag har tänt i hallen. Jag ska släcka i hallen klockan 22.05." and tant(gjort)
    await starta_om(hass, say)
    await till(2026, 12, 26, 22, 4)
    assert not slackt(gjort)
    await till(2026, 12, 26, 22, 5, 1)
    assert slackt(gjort)
    gjort.clear()
    await say("tänd i köket om tio minuter", "b")                     # det är fortfarande en vanlig timer
    assert not tant(gjort) and not planer(hass, say)


async def test_mitt_i_tiden_borjar_direkt(m):
    hass, say, ny, gjort, till, blir = m
    assert await say("tänd i hallen mellan nio och elva") == "Jag har tänt i hallen. Jag ska släcka i hallen klockan 23.00."


async def test_solen_till_ett_klockslag(m):
    hass, say, ny, gjort, till, blir = m
    s = await say("tänd fasadbelysningen från solnedgången till klockan elva")
    assert s.startswith("Okej, jag ska tända fasadbelysningen vid solnedgången, imorgon omkring 15.") and s.endswith("och släcka fasadbelysningen imorgon klockan 23.00."), s


async def test_varmen_gar_tillbaka_till_det_den_var(m):
    hass, say, ny, gjort, till, blir = m
    ny("climate.gast", "Gästrum värme", "Gästrum", "heat", ["set_temperature"], temperature=17, current_temperature=17, supported_features=1, hvac_modes=["heat", "off"], min_temp=7, max_temp=30)
    s = await say("sätt värmen i gästrummet på 21 grader mellan sju och nio")
    assert s == "Okej, jag ska ställa värmen på 21 grader i gästrummet imorgon klockan 7.00 och ställa värmen på 17 grader i gästrummet imorgon klockan 9.00.", s
    await till(2026, 12, 27, 7, 0, 1)
    await till(2026, 12, 27, 9, 0, 1)
    assert [g[2]["temperature"] for g in gjort if g[0] == "climate.set_temperature"] == [21, 17]


async def test_det_som_inte_har_nagot_slut(m):
    """Lås, portar och hela huset görs aldrig tvärtom av sig själva."""
    hass, say, ny, gjort, till, blir = m
    ny("cover.port", "Garageport", "Garage", "closed", ["open_cover", "close_cover"], device_class="garage")
    for t in ("lås upp dörren mellan sju och nio", "släck allt mellan elva och sex", "höj värmen till klockan elva", "stäng garageporten till klockan elva", "dimra i hallen till 20 procent till klockan elva", "höj värmen i tio minuter när någon kommer hem", "kör filmkväll till klockan elva", "tänd i hallen till elva varje dag"):
        s = await say(t, t)
        assert not gjort and not planer(hass, say), (t, s)
        await say("nej", t)
    s = await say("öppna garageporten i tio minuter")                 # att öppna kräver ett ja, också här
    assert s == "Ska jag öppna garageporten nu och stänga garageporten klockan 22.05?" and not gjort, s
    await say("ja")
    assert [g[0] for g in gjort] == ["cover.open_cover"] and planer(hass, say) == ["stänga garageporten klockan 22.05"]


async def test_gick_det_inte_att_borja_planeras_inget_slut(m):
    hass, say, ny, gjort, till, blir = m
    ny("fan.gast", "Gästfläkt", "Gästrum", "unavailable", ["turn_on", "turn_off"])
    s = await say("sätt på gästfläkten i tio minuter")
    assert "svarar inte" in s and not planer(hass, say), s


async def test_musik_en_stund(m):
    hass, say, ny, gjort, till, blir = m
    s = await say("spela musik i vardagsrummet i en halvtimme")
    assert s.endswith("Jag ska pausa musiken i vardagsrummet klockan 22.25."), s
    await till(2026, 12, 26, 22, 25, 1)
    assert [g[0] for g in gjort] == ["media_player.media_play", "media_player.media_pause"]
    gjort.clear()
    for t in ("höj värmen i en timme", "spela kent i en halvtimme", "gör det rött i köket i tio minuter", "kör gurkmaskinen", "kör gurkmaskinen mellan två och fyra i natt"):
        s = await say(t, t)                                           # inget av det får göras om en stund i stället, eller krascha
        assert not gjort and not say.timers and not planer(hass, say), (t, s)


# ------------------------------------------------------------------ maskiner
async def test_nar_tvatten_ar_klar(m):
    hass, say, ny, gjort, till, blir = m
    t = ny("sensor.tvatt", "Tvättis maskinstatus", "Badrum", "ready", device_class="enum")
    from homeassistant.helpers import entity_registry as er
    er.async_get(hass).async_update_entity(t, name="Tvättmaskin maskinstatus")
    hass.states.async_set("sensor.e58x", "x")
    for e in [s.entity_id for s in hass.states.async_all("sensor") if s.name == "Tvättmaskin Maskinstatus"]:
        hass.states.async_remove(e)                                   # testhemmets egen svarar inte
    await blir(t, "ready", friendly_name="Tvättmaskin maskinstatus")
    assert await say("släck i köket när tvätten är klar") == "Okej, jag ska släcka i köket när tvätten är klar. Den är inte igång just nu."
    for v in ("unavailable", "ready", "delayedstart", "pause", "error"):
        await blir(t, v)
    assert not gjort                                                  # den har inte kört
    for v in ("run", "pause", "run", "unavailable", "run"):
        await blir(t, v)
    assert not gjort
    await starta_om(hass, say)
    await blir(t, "finished")
    assert slackt(gjort) and not planer(hass, say)
    assert await say("släck i köket när tvätten är klar", "b") == "Tvätten är redan klar."


async def test_klar_medan_home_assistant_var_avstangt(m):
    hass, say, ny, gjort, till, blir = m
    t = ny("sensor.disk", "Torktumlare status", "Badrum", "run", device_class="enum")
    await say("släck i köket när torktumlaren är klar")
    assert await hass.config_entries.async_unload(say.entry.entry_id)
    await blir(t, "finished")
    assert not gjort
    assert await hass.config_entries.async_setup(say.entry.entry_id)
    await hass.async_block_till_done()
    assert slackt(gjort) and not planer(hass, say)


async def test_egen_hjalpare(m):
    """Många har en egen brytare som slås på när maskinen är klar."""
    hass, say, ny, gjort, till, blir = m
    t = ny("input_boolean.tork", "Torktumlaren färdig", None, "off")
    await say("släck i köket när torktumlaren är klar")
    assert not gjort
    await blir(t, "on")
    assert slackt(gjort) and not planer(hass, say)


async def test_avbruten_maskin_ar_inte_klar(m):
    hass, say, ny, gjort, till, blir = m
    t = ny("sensor.disk", "Torktumlare status", "Badrum", "run", device_class="enum")
    assert await say("släck i köket när torktumlaren är klar") == "Okej, jag ska släcka i köket när torktumlaren är klar."
    for v in ("aborting", "error"):
        await blir(t, v)
    assert not gjort and planer(hass, say)


async def test_bara_en_sluttid(m):
    """Vissa märken visar bara när programmet slutar."""
    hass, say, ny, gjort, till, blir = m
    t = ny("sensor.tork", "Torktumlare sluttid", "Badrum", "2026-12-26T22:30:00+01:00", device_class="timestamp")
    await say("släck i köket när torktumlaren är klar")
    await blir(t, "2026-12-26T22:40:00+01:00")                        # programmet blev längre
    await till(2026, 12, 26, 22, 31)
    assert not gjort
    await till(2026, 12, 26, 22, 41)
    assert slackt(gjort)
    gjort.clear()
    await blir(t, "2026-12-26T23:40:00+01:00")
    await say("släck i köket när torktumlaren är klar", "b")
    await blir(t, "unavailable")                                      # avbrutet en timme i förväg
    await till(2026, 12, 27, 1, 0)
    assert not gjort and planer(hass, say)


async def test_tvattmaskin_pa_en_smart_kontakt(m):
    """Bara effekten syns. Maskinen står still en stund mitt i programmet."""
    hass, say, ny, gjort, till, blir = m
    t = ny("sensor.eff", "Torktumlare effekt", "Badrum", "850", device_class="power", unit_of_measurement="W")
    await say("släck i köket när torktumlaren är klar")
    await blir(t, "2")
    await till(2026, 12, 26, 21, 57)
    await blir(t, "900")
    await till(2026, 12, 26, 22, 5)
    assert not gjort
    await blir(t, "1.5")
    await blir(t, "1.2")
    await till(2026, 12, 26, 22, 9)
    assert slackt(gjort)


async def test_sag_till_nar_dammsugaren_ar_klar(m):
    hass, say, ny, gjort, till, blir = m
    v = next(s.entity_id for s in hass.states.async_all("vacuum"))
    await blir(v, "cleaning")
    assert await say("säg till varje gång dammsugaren är klar") == "Okej, jag säger till varje gång dammsugaren är klar."
    await blir(v, "returning")
    await till.ring()
    assert say.timers and say.timers[0][1].name == "dammsugaren är klar"
    n = len(say.timers)
    await blir(v, "docked")                                           # samma städning ger inte två besked
    await till.ring()
    assert len(say.timers) == n and planer(hass, say) == ["säga till varje gång dammsugaren är klar"]


async def test_sag_till_hogt_nar_bilen_ar_laddad(m):
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context
    hass, say, ny, gjort, till, blir = m
    sagt = []
    hass.states.async_set("assist_satellite.kontor", "idle", {"friendly_name": "Kontor", "supported_features": 1})
    hass.services.async_register("assist_satellite", "announce", lambda c: sagt.append(c.data["message"]))
    volvo = next(s.entity_id for s in hass.states.async_all("binary_sensor") if s.name == "Volvo Laddar")
    kontakt = next(s.entity_id for s in hass.states.async_all("binary_sensor") if s.name == "Volvo Stickkontakt")

    async def tala(t):
        return (await async_converse(hass, t, "x", Context(), "sv", say.agent, say.voice, "assist_satellite.kontor")).response.speech["plain"]["speech"]
    assert "Säg vilken: " in await tala("säg till när bilen är fulladdad")                       # två bilar i hemmet
    assert await tala("säg till när volvon är fulladdad") == "Okej, jag säger till när volvon är fulladdad. Den laddar inte just nu."
    await blir(kontakt, "on")
    await blir(volvo, "on")
    await blir(kontakt, "off")
    await blir(volvo, "off")                                          # sladden drogs ur
    assert not sagt and planer(hass, say)
    await blir(kontakt, "on")
    await blir(volvo, "on")
    await till(2026, 12, 27, 2, 0)
    await blir(volvo, "off")
    assert sagt == ["Volvon är fulladdad."]


async def test_okand_maskin_sags_direkt(m):
    hass, say, ny, gjort, till, blir = m
    s = await say("släck i köket när brödrosten är klar")
    assert s == "Jag ser inte när brödrosten är klar." and not planer(hass, say)
    s = await say("släck i köket när filmen är klar")
    assert not planer(hass, say), s


# ------------------------------------------------------------------ ett tag
async def test_ingen_i_hallen_pa_tio_minuter(m):
    hass, say, ny, gjort, till, blir = m
    antal = lambda: len([g for g in gjort if g[0] == "homeassistant.turn_off"])
    r = ny("binary_sensor.gang", "Rörelse gången", "Gången", "on", device_class="motion")
    assert await say("släck i köket varje gång det inte har varit någon i gången på tio minuter") == "Okej, jag ska släcka i köket varje gång det inte har varit någon i gången på tio minuter."
    await blir(r, "off")
    await till(2026, 12, 26, 22, 3)
    await blir(r, "on")
    await blir(r, "off")
    await till(2026, 12, 26, 22, 10)
    assert not gjort                                                  # bara sju minuter sedan
    await till(2026, 12, 26, 22, 14)
    assert antal() == 1
    await till(2026, 12, 26, 23, 0)
    assert antal() == 1                                            # en gång, inte om och om igen
    await blir(r, "on")
    await blir(r, "off")
    await till(2026, 12, 26, 23, 11)
    assert antal() == 2


async def test_ljus_vid_rorelse(m):
    """Den vanligaste automationen: tänd när någon kommer, släck en stund efter den sista rörelsen."""
    hass, say, ny, gjort, till, blir = m
    r = ny("binary_sensor.gang", "Rörelse gången", "Gången", "off", device_class="motion")
    s = await say("tänd i köket i fem minuter varje gång det blir rörelse i gången")
    assert s == "Okej, jag ska tända i köket varje gång det blir rörelse i gången och släcka i köket 5 minuter senare.", s
    await blir(r, "on")
    assert tant(gjort) and planer(hass, say)[1:] == ["släcka i köket klockan 22.00"]
    await blir(r, "off")
    await till(2026, 12, 26, 21, 58)
    await blir(r, "on")                                               # rörelse igen: räkna om
    await starta_om(hass, say)
    await till(2026, 12, 26, 22, 0, 30)
    assert not slackt(gjort)
    await till(2026, 12, 26, 22, 3, 1)
    assert not slackt(gjort)                                          # någon är kvar
    await blir(r, "off")
    await till(2026, 12, 26, 22, 8, 5)
    assert slackt(gjort) and len(planer(hass, say)) == 1
    n = len(gjort)
    await till(2026, 12, 26, 23, 0)
    assert len(gjort) == n
    assert await say("ta bort planen") == "Okej, jag ska inte tända i köket varje gång det blir rörelse i gången och släcka i köket 5 minuter senare."


async def test_en_stund_nar_nagon_kommer_hem(m):
    hass, say, ny, gjort, till, blir = m
    k = ny("person.klas", "Klas", None, "not_home")
    assert await say("tänd i hallen i tio minuter när någon kommer hem") == "Okej, jag ska tända i hallen nästa gång någon kommer hem och släcka i hallen 10 minuter senare."
    await blir(k, "home")
    assert tant(gjort) and planer(hass, say) == ["släcka i hallen klockan 22.05"]
    await till(2026, 12, 26, 22, 5, 1)
    assert slackt(gjort) and not planer(hass, say)
    gjort.clear()
    assert await say("tänd i hallen i tio minuter om klas är hemma", "b") == "Jag har tänt i hallen. Jag ska släcka i hallen klockan 22.15."
    await say("tänd i köket i tio minuter om ingen är hemma", "c")
    assert len(tant(gjort)) == len(set(tant(gjort))) and len(planer(hass, say)) == 1


async def test_dorren_har_statt_oppen(m):
    hass, say, ny, gjort, till, blir = m
    d = ny("binary_sensor.bod", "Boddörr", "Uterum", "off", device_class="door")
    assert await say("säg till om boddörren har varit öppen i fem minuter") == "Okej, jag säger till när boddörren har varit öppen i fem minuter."
    await blir(d, "on")
    await blir(d, "off")
    await till(2026, 12, 26, 22, 10)
    await till.ring()
    assert not say.timers
    await blir(d, "on")
    await till(2026, 12, 26, 22, 16)
    await till.ring()
    assert say.timers and say.timers[0][1].name == "boddörren har varit öppen i fem minuter"


async def test_fel_las_bevakas_inte(m):
    """Finns flera lås men inget på ytterdörren får det inte bli ett av de andra."""
    hass, say, ny, gjort, till, blir = m
    ny("lock.altan", "Altandörr", "Uterum", "locked", ["lock", "unlock"])
    s = await say("säg till om ytterdörren har varit olåst i tio minuter")
    assert "hittar inget" in s and not planer(hass, say), s


async def test_stang_av_den_efter_en_timme(m):
    hass, say, ny, gjort, till, blir = m
    s = await say("tänd i hallen klockan elva och släck den efter en timme")
    assert s == "Okej, jag ska tända i hallen klockan 23.00 och släcka i hallen i natt klockan 0.00.", s
    assert not gjort


async def test_paminn_nar_nagon_kommer_hem(m):
    hass, say, ny, gjort, till, blir = m
    k = ny("person.klas", "Klas", None, "not_home")
    assert await say("påminn mig när klas kommer hem om att ge honom paketet") == "Okej, jag påminner dig nästa gång klas kommer hem om att ge honom paketet."
    await blir(k, "home")
    await till.ring()
    assert say.timers and say.timers[0][1].name == "ge honom paketet"
