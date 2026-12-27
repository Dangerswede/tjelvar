"""Klockslag, villkor och påminnelser: rätt sak, i rätt tid, en gång, även efter en omstart."""
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from homeassistant.util import dt as dt_util
from test_sakerhet import hus  # noqa: F401
try:
    from pytest_homeassistant.common import async_fire_time_changed
except ImportError:
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

SE = ZoneInfo("Europe/Stockholm")


@pytest.fixture
async def tid(freezer):
    """Klockan är lördag den 26 december 21.55."""
    freezer.move_to(datetime(2026, 12, 26, 21, 55, tzinfo=SE))
    return freezer


@pytest.fixture
async def senare(tid, hus):  # noqa: F811
    hass, by, say, ny, gjort = hus
    hass.config.latitude, hass.config.longitude = 58.4, 15.6

    async def till(*t):
        """Ställ fram klockan."""
        tid.move_to(datetime(*t, tzinfo=SE))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()

    async def ring():
        """Home Assistants egna timers räknar ned i verklig tid. Hjälp klockan på traven."""
        for _ in range(3):
            tid.tick(1)
            await asyncio.sleep(0)
            await hass.async_block_till_done()
    till.ring = ring
    return hass, by, say, ny, gjort, till


def planer(hass, say):
    return hass.states.get(say.agent).attributes["planerat"]


def slackt(gjort):
    """Enheterna som slagits av, i ordning."""
    return [i for t, ids, _ in gjort if t == "homeassistant.turn_off" for i in ids]


def tant(gjort):
    return [i for t, ids, _ in gjort if t == "homeassistant.turn_on" for i in ids]


def notiser(hass):
    from homeassistant.components.persistent_notification import _async_get_or_create_notifications
    return [n["message"] for n in _async_get_or_create_notifications(hass).values()]


async def starta_om(hass, say):
    assert await hass.config_entries.async_reload(say.entry.entry_id)
    await hass.async_block_till_done()


async def test_ett_klockslag_gors_en_gang(senare):
    hass, by, say, ny, gjort, till = senare
    assert await say("släck i hallen klockan tio") == "Okej, jag ska släcka i hallen klockan 22.00."
    assert not gjort and planer(hass, say) == ["släcka i hallen klockan 22.00"]
    await till(2026, 12, 26, 21, 59, 58)
    assert not gjort
    await till(2026, 12, 26, 22, 0, 1)
    en = slackt(gjort)
    assert en and all(hass.states.get(i).state == "off" for i in en) and planer(hass, say) == []
    await till(2026, 12, 27, 22, 0, 1)
    await till(2026, 12, 28, 10, 0, 1)
    assert slackt(gjort) == en and not notiser(hass)


async def test_planen_overlever_en_omstart(senare, hass_storage):
    hass, by, say, ny, gjort, till = senare
    await say("släck i hallen klockan tio")
    await say("tänd i köket varje dag klockan sju", "b")
    assert len(hass_storage["tjelvar.planer"]["data"]) == 2
    await starta_om(hass, say)
    assert planer(hass, say) == ["släcka i hallen klockan 22.00", "tända i köket varje dag klockan 7.00"] and not gjort
    await till(2026, 12, 26, 22, 0, 1)
    assert slackt(gjort) and len(hass_storage["tjelvar.planer"]["data"]) == 1
    await till(2026, 12, 27, 7, 0, 1)
    assert tant(gjort)
    assert await hass.config_entries.async_remove(say.entry.entry_id)
    assert "tjelvar.planer" not in hass_storage                       # borttagen integration lämnar inget efter sig


async def test_missat_gors_inte_i_efterhand(senare):
    """Var Home Assistant avstängt klockan tio ska det inte plötsligt släckas klockan elva. Men det ska synas."""
    hass, by, say, ny, gjort, till = senare
    await say("släck i hallen klockan tio")
    await say("tänd i köket varje dag klockan tio på kvällen", "b")
    assert await hass.config_entries.async_unload(say.entry.entry_id)
    await till(2026, 12, 26, 23, 0)
    assert await hass.config_entries.async_setup(say.entry.entry_id)
    await hass.async_block_till_done()
    assert not gjort and planer(hass, say) == ["tända i köket varje dag klockan 22.00"]
    assert any(n.startswith("Jag skulle släcka i hallen klockan 22.00, men då var Home Assistant avstängt") for n in notiser(hass))
    await till(2026, 12, 27, 22, 0, 1)
    assert tant(gjort) and not slackt(gjort)


async def test_en_kort_omstart_mitt_i_klockslaget(senare):
    hass, by, say, ny, gjort, till = senare
    await say("släck i hallen klockan tio")
    assert await hass.config_entries.async_unload(say.entry.entry_id)
    await till(2026, 12, 26, 22, 2)
    assert not gjort
    assert await hass.config_entries.async_setup(say.entry.entry_id)
    await hass.async_block_till_done()
    assert slackt(gjort) and not notiser(hass)


async def test_varje_vardag_och_hoppa_over_en_dag(senare):
    hass, by, say, ny, gjort, till = senare
    assert await say("tänd i köket varje vardag klockan sju") == "Okej, jag ska tända i köket varje vardag klockan 7.00."
    await till(2026, 12, 27, 7, 0, 1)                                 # söndag
    assert not gjort
    await till(2026, 12, 28, 7, 0, 1)
    assert tant(gjort)
    gjort.clear()
    s = await say("du behöver inte tända i köket imorgon", "c")
    assert s == "Okej, jag hoppar över det imorgon. Sedan fortsätter det som vanligt."
    await till(2026, 12, 29, 7, 0, 1)
    assert not gjort
    await till(2026, 12, 30, 7, 0, 1)
    assert tant(gjort)


async def test_sommartid(senare):
    """Natten till den 28 mars 2027 ställs klockan fram. Klockan sju är ändå klockan sju."""
    hass, by, say, ny, gjort, till = senare
    await till(2027, 3, 27, 12)
    await say("tänd i köket varje dag klockan sju")
    await till(2027, 3, 28, 6, 59)
    assert not gjort
    await till(2027, 3, 28, 7, 0, 1)
    assert tant(gjort)


async def test_solen(senare):
    hass, by, say, ny, gjort, till = senare
    assert await say("tänd fasadbelysningen varje dag en halvtimme före solnedgången") == "Okej, jag ska tända fasadbelysningen varje dag 30 minuter före solnedgången."
    s = await say("släck i hallen vid soluppgången", "b")
    assert s.startswith("Okej, jag ska släcka i hallen vid soluppgången, imorgon omkring 8."), s
    await till(2026, 12, 27, 14, 30)
    assert slackt(gjort) and not tant(gjort)                          # solen går ner omkring 15.10
    await till(2026, 12, 27, 14, 55)
    assert len(tant(gjort)) == 1
    await till(2026, 12, 28, 14, 55)
    assert len(tant(gjort)) == 2 and len(planer(hass, say)) == 1


async def test_om_kollas_nu(senare):
    hass, by, say, ny, gjort, till = senare
    g = ny("sensor.sov2", "Gillestuga temperatur", "Gillestuga", "21.5", device_class="temperature", unit_of_measurement="°C")
    s = await say("tänd i köket om det är varmare än 20 grader i gillestugan")
    assert s == "Jag har tänt i köket." and tant(gjort) and not planer(hass, say)
    gjort.clear()
    s = await say("släck i köket om det är kallare än 18 grader i gillestugan", "b")
    assert s == "Det är 21,5 grader i gillestugan. Ska jag släcka i köket när det är kallare än 18 grader i gillestugan?" and say.more and not gjort
    await say("ja", "b")
    assert planer(hass, say) == ["släcka i köket när det är kallare än 18 grader i gillestugan"] and not gjort
    for v in ("19", "unavailable", "18"):
        hass.states.async_set(g, v, hass.states.get(g).attributes)
        await hass.async_block_till_done()
    assert not gjort
    hass.states.async_set(g, "17.9", hass.states.get(g).attributes)
    await hass.async_block_till_done()
    assert slackt(gjort) and not planer(hass, say)
    gjort.clear()
    hass.states.async_set(g, "unavailable", {})
    s = await say("släck i köket om det är kallare än 18 grader i gillestugan", "c")
    assert not gjort and "inget" in s.lower() or "inte" in s.lower(), s


async def test_nar_dorren_oppnas(senare):
    hass, by, say, ny, gjort, till = senare
    d = ny("binary_sensor.bod", "Boddörr", "Uterum", "on", device_class="door")
    assert await say("tänd i hallen varje gång boddörren öppnas") == "Okej, jag ska tända i hallen varje gång boddörren öppnas."

    async def blir(v):
        hass.states.async_set(d, v, hass.states.get(d).attributes)
        await hass.async_block_till_done()
    for v in ("unavailable", "on", "unknown", "on"):                  # redan öppen: en givare som tappar kontakten är ingen dörr som öppnas
        await blir(v)
    assert not gjort
    await blir("off")
    assert not gjort
    await blir("on")
    assert len([g for g in gjort if g[0] == "homeassistant.turn_on"]) == 1
    await blir("off")
    await starta_om(hass, say)
    await till(2026, 12, 26, 23, 0)
    await blir("on")
    assert len([g for g in gjort if g[0] == "homeassistant.turn_on"]) == 2 and planer(hass, say)
    await say("släck i hallen när boddörren stängs", "b")
    await blir("off")
    assert slackt(gjort) and planer(hass, say) == ["tända i hallen varje gång boddörren öppnas"]


async def test_vem_som_ar_hemma(senare):
    hass, by, say, ny, gjort, till = senare
    a, k = ny("person.anna", "Anna", None, "home"), ny("person.klas", "Klas", None, "not_home")

    async def blir(p, v):
        hass.states.async_set(p, v, hass.states.get(p).attributes)
        await hass.async_block_till_done()
    assert await say("tänd i hallen när Klas kommer hem") == "Okej, jag ska tända i hallen nästa gång Klas kommer hem."
    assert await say("släck allt när alla har gått", "b") == "Okej, jag ska släcka i hela huset nästa gång alla har gått."
    assert "vet inte vem" in await say("tänd i hallen när Berit kommer hem", "c")
    await blir(k, "Jobbet")
    assert not gjort
    await blir(k, "home")
    assert tant(gjort) and not slackt(gjort)
    await blir(k, "not_home")
    await blir(a, "unavailable")                                      # det går inte att veta om Anna har gått
    assert not slackt(gjort)
    await blir(a, "not_home")
    assert slackt(gjort) and not planer(hass, say)
    s = await say("starta dammsugaren om ingen är hemma", "d")
    assert any(g[0] == "vacuum.start" for g in gjort), s


async def test_klockslag_med_villkor(senare):
    hass, by, say, ny, gjort, till = senare
    a = ny("person.anna", "Anna", None, "home")
    s = await say("släck allt varje dag klockan tio på kvällen om ingen är hemma")
    assert s == "Okej, jag ska släcka i hela huset varje dag klockan 22.00, om ingen är hemma."
    await till(2026, 12, 26, 22, 0, 1)
    assert not gjort and not notiser(hass)
    hass.states.async_set(a, "not_home", {"friendly_name": "Anna"})
    await till(2026, 12, 27, 22, 0, 1)
    assert slackt(gjort)
    gjort.clear()
    hass.states.async_set(a, "unavailable", {"friendly_name": "Anna"})
    await till(2026, 12, 28, 22, 0, 1)
    assert not gjort and any("kunde inte se" in n for n in notiser(hass))


async def test_en_pendlande_temperatur_gor_det_inte_om_och_om_igen(senare):
    hass, by, say, ny, gjort, till = senare
    g = ny("sensor.sov2", "Gillestuga temperatur", "Gillestuga", "19", device_class="temperature", unit_of_measurement="°C")
    await say("tänd i köket varje gång det blir kallare än 18 grader i gillestugan")
    for v in ("17.9", "18.1") * 5:
        hass.states.async_set(g, v, hass.states.get(g).attributes)
        await hass.async_block_till_done()
    assert len([x for x in gjort if x[0] == "homeassistant.turn_on"]) == 1


async def test_upplasning_kraver_ja_nar_den_planeras(senare):
    hass, by, say, ny, gjort, till = senare
    las = by[("Tvättstuga lås", "lock")][0] if ("Tvättstuga lås", "lock") in by else next(v[0] for (n, d), v in by.items() if d == "lock")
    s = await say("lås upp dörren imorgon klockan sju")
    assert s.startswith("Ska jag låsa upp") and s.endswith("imorgon klockan 7.00?") and say.more and not planer(hass, say)
    await say("nej")
    assert not planer(hass, say)
    await say("lås upp dörren imorgon klockan sju", "b")
    assert "imorgon klockan 7.00." in await say("ja", "b") and not gjort
    await till(2026, 12, 27, 7, 0, 1)
    assert ("lock.unlock", (las.entity_id,), {}) in gjort


async def test_vilken_dorr_och_nar(senare):
    """Motfrågan får inte tappa bort tiden: då hade dörren låsts på en gång."""
    hass, by, say, ny, gjort, till = senare
    ny("lock.altan", "Altandörr", "Uterum", "unlocked", ["lock", "unlock"])
    s = await say("lås upp dörren klockan elva")
    assert s.startswith("Vilken menar du") and not gjort
    assert await say("altandörren") == "Ska jag låsa upp altandörren klockan 23.00?" and not gjort
    await say("ja")
    assert planer(hass, say) == ["låsa upp altandörren klockan 23.00"] and not gjort
    ny("fan.sovrum", "Sovrumsfläkt", "Sovrum", "off", ["turn_on", "turn_off"])
    ny("fan.kallare", "Källarfläkt", "Källare", "off")
    s = await say("sätt på fläkten klockan elva", "b")
    assert say.more and not gjort, s
    assert "klockan 23.00" in await say("källarfläkten", "b") and not gjort


async def test_det_som_inte_gar_blir_en_notis(senare):
    hass, by, say, ny, gjort, till = senare
    f = ny("fan.sovrum", "Sovrumsfläkt", "Sovrum", "off", ["turn_on", "turn_off"])
    await say("sätt på sovrumsfläkten klockan tio")
    await say("stäng av sovrumsfläkten klockan elva", "b")
    hass.states.async_set(f, "unavailable", {"friendly_name": "Sovrumsfläkt"})
    await till(2026, 12, 26, 22, 0, 1)
    assert not gjort and any("svarar inte" in n for n in notiser(hass))
    hass.states.async_remove(f)
    await till(2026, 12, 26, 23, 0, 1)
    assert not gjort and any("finns inte längre" in n for n in notiser(hass))


async def test_nej_och_andra_tiden(senare):
    hass, by, say, ny, gjort, till = senare
    await say("släck i hallen klockan tio")
    assert await say("nej, klockan halv tolv") == "Okej, jag ska släcka i hallen klockan 23.30."
    assert planer(hass, say) == ["släcka i hallen klockan 23.30"]
    await say("nej")
    assert planer(hass, say) == []
    await say("nej")
    assert await say("släck i hallen imorgon") == "Vilken tid?" and say.more and not gjort
    assert await say("klockan sju") == "Okej, jag ska släcka i hallen imorgon klockan 7.00."


async def test_ett_nytt_kommando_ar_inget_svar(senare):
    """"Vilket menar du?" följt av en ny önskan får inte ta bort en plan."""
    hass, by, say, ny, gjort, till = senare
    await say("släck i hallen klockan tio")
    await say("släck i köket klockan tio")
    s = await say("ta bort planen")
    assert s.startswith("Vilket menar du") and say.more
    await say("tänd i köket klockan sju imorgon")
    assert len(planer(hass, say)) == 3
    await say("ta bort planen")
    assert await say("den i köket klockan tio") == "Okej, jag ska inte släcka i köket klockan 22.00."
    await say("stäng av tv klockan tio")
    await say("stäng av tv")                                          # ett vanligt kommando tar inte bort planen
    assert len(planer(hass, say)) == 3
    assert "allt planerat" in await say("ta bort alla planer")


async def test_fragor_och_fritext_blir_inga_planer(senare):
    hass, by, say, ny, gjort, till = senare
    for t in ["är det släckt i hallen klockan tio", "vad är klockan", "har jag släckt i hallen", "vad blir det för väder imorgon", "när går solen ner", "lägg till ring frisören klockan tio på inköpslistan", "ropa ut att maten är klar klockan sex",
              "släck i hallen om tio minuter", "väck mig om en halvtimme", "kan du släcka i köket om du är snäll"]:
        await say(t, t)
        assert planer(hass, say) == [], t


async def test_det_som_inte_gar_att_forsta_gors_inte(senare):
    hass, by, say, ny, gjort, till = senare
    for t in ["släck i hallen när filmen är slut", "höj värmen mellan sju och åtta", "tänd i köket mellan sju och åtta när någon kommer hem", "släck i hallen klockan tio annars klockan elva", "tänd i köket någon gång ikväll", "släck i köket om grannen är arg", "sätt på tv när jag är trött"]:
        s = await say(t, t)
        print(t, "→", s)
        assert not gjort and not planer(hass, say), t


async def test_tva_saker_i_samma_mening(senare):
    hass, by, say, ny, gjort, till = senare
    s = await say("tänd fasadbelysningen klockan sju och släck den klockan tio imorgon")
    assert s == "Okej, jag ska tända fasadbelysningen imorgon klockan 7.00 och släcka fasadbelysningen imorgon klockan 10.00."
    await till(2026, 12, 27, 7, 0, 1)
    assert tant(gjort) and not slackt(gjort)
    await till(2026, 12, 27, 10, 0, 1)
    assert slackt(gjort) == tant(gjort)


async def test_vackning_ringer_pa_enheten(senare):
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context
    hass, by, say, ny, gjort, till = senare
    assert await say("väck mig klockan sju") == "Okej, jag väcker dig imorgon klockan 7.00."
    assert await say("när ringer alarmet") == "Jag ska väcka dig imorgon klockan 7.00."
    r = await async_converse(hass, "väck mig klockan åtta", "u", Context(), "sv", say.agent)
    assert "kan inte ringa" in r.response.speech["plain"]["speech"] and len(planer(hass, say)) == 1        # skriven i webbläsaren: där finns inget som ringer
    await till(2026, 12, 27, 7, 0, 1)
    await till.ring()
    assert [t.value for t, _ in say.timers] == ["started", "finished"] and say.timers[0][1].name == "väckning"


async def test_paminnelse_lases_upp(senare):
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context, SupportsResponse  # noqa: F401
    hass, by, say, ny, gjort, till = senare
    sagt = []
    hass.states.async_set("assist_satellite.kontor", "idle", {"friendly_name": "Kontor", "supported_features": 1})
    hass.services.async_register("assist_satellite", "announce", lambda c: sagt.append((c.data["entity_id"], c.data["message"])))
    r = await async_converse(hass, "påminn mig klockan tio om att ringa min mamma", "p", Context(), "sv", say.agent, say.voice, "assist_satellite.kontor")
    assert r.response.speech["plain"]["speech"] == "Okej, jag påminner dig klockan 22.00 om att ringa din mamma."
    await till(2026, 12, 26, 22, 0, 1)
    assert [m for _, m in sagt] == ["Påminnelse: ringa din mamma."] and not say.timers
    await say("påminn mig klockan elva om tvätten")                   # utan högtalare som kan prata: timersignalen
    await till(2026, 12, 26, 23, 0, 1)
    await till.ring()
    assert say.timers and say.timers[0][1].name == "tvätten"


async def test_ta_bort_en_dag_eller_allt(senare):
    """"Väck mig inte på måndag" får inte ta bort väckningen för alltid."""
    hass, by, say, ny, gjort, till = senare
    await say("väck mig varje vardag klockan sex")
    assert await say("väck mig inte på måndag") == "Okej, jag hoppar över det på måndag. Sedan fortsätter det som vanligt."
    assert await say("när ringer alarmet") == "Jag ska väcka dig varje vardag klockan 6.00 utom på måndag."
    await till(2026, 12, 28, 6, 0, 1)
    await till.ring()
    assert not say.timers
    await till(2026, 12, 29, 6, 0, 1)
    await till.ring()
    assert say.timers
    assert await say("sluta väcka mig") == "Okej, jag ska inte väcka dig varje vardag klockan 6.00."
    assert planer(hass, say) == []


async def test_och_i_hallen_ocksa(senare):
    hass, by, say, ny, gjort, till = senare
    await say("tänd i köket imorgon klockan sju")
    assert await say("och i hallen också") == "Okej, jag ska tända i hallen imorgon klockan 7.00."
    assert await say("och släck den klockan tio imorgon") == "Okej, jag ska släcka i hallen imorgon klockan 10.00."
    assert len(planer(hass, say)) == 3 and not gjort


async def test_nar_jag_kommer_hem(senare):
    """Rösten säger inte vem det är. Appen gör det."""
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context
    hass, by, say, ny, gjort, till = senare
    u = await hass.auth.async_create_user("Anna")
    a = ny("person.anna", "Anna", None, "not_home", user_id=u.id)
    k = ny("person.klas", "Klas", None, "not_home", user_id="annan")
    assert await say("tänd i hallen när jag kommer hem") == "Jag hör inte vem du är. Säg ditt namn i stället."
    r = await async_converse(hass, "tänd i hallen när jag kommer hem", "app", Context(user_id=u.id), "sv", say.agent)
    assert r.response.speech["plain"]["speech"] == "Okej, jag ska tända i hallen nästa gång Anna kommer hem."
    hass.states.async_set(k, "home", hass.states.get(k).attributes)
    await hass.async_block_till_done()
    assert not gjort
    hass.states.async_set(a, "home", hass.states.get(a).attributes)
    await hass.async_block_till_done()
    assert tant(gjort)


async def test_tva_villkor(senare):
    """Det andra villkoret får inte tappas bort: då hade det tänts mitt på dagen."""
    hass, by, say, ny, gjort, till = senare
    a = ny("person.anna", "Anna", None, "not_home")
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20})
    assert await say("tänd i hallen när någon kommer hem om det är mörkt") == "Okej, jag ska tända i hallen nästa gång någon kommer hem och det är mörkt."
    assert planer(hass, say) == ["tända i hallen nästa gång någon kommer hem och det är mörkt"]

    async def blir(e, v, **k):
        hass.states.async_set(e, v, {**hass.states.get(e).attributes, **k})
        await hass.async_block_till_done()
    await blir(a, "home")
    assert not gjort and planer(hass, say)                            # ljust: vänta till nästa gång
    await blir("sun.sun", "below_horizon", elevation=-10)
    assert not gjort                                                  # ingen kom hem nu
    await blir(a, "not_home")
    await blir(a, "home")
    assert tant(gjort) and not planer(hass, say)
    gjort.clear()
    s = await say("släck i hallen om ingen är hemma och det är mörkt", "b")
    assert s == "Anna är hemma. Ska jag släcka i hallen när ingen är hemma och det är mörkt?" and not gjort
    await say("ja", "b")
    await blir("sun.sun", "above_horizon", elevation=20)
    await blir(a, "not_home")
    assert not gjort
    await blir("sun.sun", "below_horizon", elevation=-10)
    assert slackt(gjort)


async def test_oklar_tid_gors_inte_nu(senare):
    hass, by, say, ny, gjort, till = senare
    for t in ["släck i köket efter tio", "släck i köket före elva", "släck i köket innan det blir ljust", "släck i hallen så länge ingen är där", "släck i hallen imorgon bitti", "släck i köket klockan elva eller tolv", "tänd i köket på fredag eller lördag klockan sju"]:
        s = await say(t, t)
        assert not gjort and not planer(hass, say), (t, s)
    for t in ["släck i köket innan vi går", "tänd i köket när du ändå är igång", "släck i köket till natten"]:       # så säger man fast man menar nu
        await say(t, t)
        assert gjort, t
        gjort.clear()
