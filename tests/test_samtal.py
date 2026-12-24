"""Samtal i flera steg: "den", "och Kiaen", "nej, ...", och varor på listan. De första är fel som hittades i skarp drift."""


async def test_den_ar_det_man_nyss_talade_om(hemma):
    hass, by, say = hemma
    for forst, sedan, om in (("hur mycket batteri har volvon?", "hur långt kommer den?", "Volvo"), ("hur mycket batteri har kian", "hur långt kommer den", "Kia"),
                             ("hur långt kommer volvon", "laddar den", "Volvo"), ("är kian låst", "är den låst", "Kia"), ("laddar volvon", "och kian", "Kia"),
                             ("laddar kian", "volvon då", "Volvo")):
        a, b = await say(forst), await say(sedan)
        print("»", forst, "→", a, "|", sedan, "→", b)
        assert b.startswith(om + " "), (sedan, b)
    await say("hur mycket batteri har volvon")
    assert "finns inte" in await say("är den låst")             # inte ytterdörren, inte den andra bilen


async def test_den_i_kommandon_och_utan_sammanhang(hemma):
    hass, by, say = hemma
    k = by[("Köksbänk", "light")][0]
    await say("tänd köksbänken")
    assert k.is_on
    await say("släck den")
    assert not k.is_on
    await say("hur mycket batteri har volvon")
    await say("tänd köksbänken")
    await say("dimra den till 20 procent")
    assert round(k.brightness / 2.55) == 20


async def test_ta_bort_fran_listan(hemma):
    hass, by, say = hemma
    lista = by[("Inköpslista", "todo")][0]
    har = lambda: {i.summary for i in lista.todo_items if i.status == "needs_action"}
    fore = har()
    await say("lägg till mjölk och ägg på inköpslistan")
    assert await say("ta bort mjölk") == "Jag har tagit bort mjölk."
    assert har() == fore | {"Ägg"}
    await say("lägg till mjölk på inköpslistan")
    r = await say("nej, ta bort mjök från inköpslistan")
    assert "Menade du mjölk?" in r and say.more and "Mjölk" in har()
    await say("ja")
    assert har() == fore | {"Ägg"}
    await say("tänd köksbänken")                                # listan är inte längre det man talar om
    assert await say("ta bort ägget") == "Jag har tagit bort ägg."
    await say("lägg till rostbröd")
    r = await say("ta bort ost från inköpslistan")
    assert "Rostbröd" in har(), r
    await say("nej")
    await say("lägg till diskmedel på inköpslistan")
    await say("ta bort det")
    assert "Diskmedel" not in har() and "Rostbröd" in har()


async def test_nej_och_sa_ett_nytt_kommando(hemma):
    hass, by, say = hemma
    k, lock = by[("Köksbänk", "light")][0], by[("Tvättstuga", "lock")][0]
    assert await say("nej, tänd köksbänken") == "Jag har tänt köksbänken."
    assert "Ska jag låsa upp" in await say("lås upp tvättstugan")
    await say("nej, släck köksbänken")
    assert lock.is_locked and not k.is_on
    await say("ja")
    assert lock.is_locked                                       # frågan är borta


async def test_timern_gar_fortfarande_att_ta_bort(hemma):
    hass, by, say = hemma
    await say("ställ en timer på tio minuter för äggen")
    assert await say("ta bort timern") == "Timern är borttagen."


async def test_vilka_far_inget_nej(hemma):
    hass, by, say = hemma
    for (n, d), es in by.items():
        for e in es if d == "light" else ():
            if e.available and e.is_on:
                await e.async_turn_off()
    assert await say("vilka lampor är tända i källaren") == "Inga lampor är tända i källaren."
    assert (await say("är det tänt i källaren")).startswith("Nej, ")


async def test_det_ar_morkt_utan_rum(hemma):
    hass, by, say = hemma
    k = by[("Skrivbord", "light")][0]
    await say("dimra kontoret till 30 procent")
    print(s := await say("det är mörkt"))
    assert not say.more and round(k.brightness / 2.55) == 55


async def test_rorelse_och_dorrklocka(hemma):
    """En dörrklocka är märkt som närvaro i Home Assistant. Den är ingen rörelse."""
    hass, by, say = hemma
    r, k = by[("Rörelse hall", "binary_sensor")][0], by[("Hall Dörrklockan ringer", "binary_sensor")][0]

    def satt(e, on):
        hass.states.async_set(e.entity_id, "on" if on else "off", hass.states.get(e.entity_id).attributes)

    for fraga in ("är det någon som rör sig i hallen", "är det rörelse i hallen", "rör sig någon i hallen"):
        satt(r, False), satt(k, True)
        assert await say(fraga) == "Nej, jag ser ingen rörelse i hallen.", fraga
        satt(r, True), satt(k, False)
        assert await say(fraga) == "Ja, det rör sig i hallen.", fraga
    assert await say("ringer det på dörren") == "Nej, det ringer inte på dörren."
    satt(k, True)
    assert await say("ringer det på dörren") == "Det ringer på dörren."
    print(s := await say("är det rörelse på kontoret"))
    assert s.startswith("Jag får inget svar från")         # sensorn finns men är borta
    print(s := await say("är det rörelse någonstans"))
    assert s == "Ja, det rör sig i hallen."
