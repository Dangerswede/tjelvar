"""Kalendern: läsa, och lägga in först efter ett ja."""
from datetime import date, datetime, timedelta

import pytest
from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.config_entries import ConfigFlow
from homeassistant.util import dt as dt_util
from conftest import KLAR, MockConfigEntry, MockModule, MockPlatform, mock_config_flow, mock_integration, mock_platform
from test_sakerhet import hus  # noqa: F401
from test_senare import SE, planer, senare, tid  # noqa: F401


class Kal(CalendarEntity):
    """En kalender i minnet, med Home Assistants egen kod runt om."""

    def __init__(self, namn, skriv):
        self._attr_name, self._attr_unique_id = namn, namn
        F = CalendarEntityFeature
        self._attr_supported_features = {True: F.CREATE_EVENT | F.DELETE_EVENT | F.UPDATE_EVENT, False: F(0), "google": F.CREATE_EVENT | F.DELETE_EVENT, "caldav": F.CREATE_EVENT}[skriv]
        self.ev, self.rrule = [], []

    @property
    def event(self):
        return None

    async def async_get_events(self, hass, start, end):
        dt = lambda x: x if isinstance(x, datetime) else datetime(x.year, x.month, x.day, tzinfo=dt_util.get_default_time_zone())
        return [e for e in self.ev if dt(e.end) > start and dt(e.start) < end]

    async def async_create_event(self, **k):
        self.rrule.append(k.get("rrule"))
        self.ev.append(CalendarEvent(start=k["dtstart"], end=k["dtend"], summary=k["summary"], description=k.get("description"), location=k.get("location"), uid=f"n{len(self.ev)}"))

    async def async_delete_event(self, uid, recurrence_id=None, recurrence_range=None):
        assert not recurrence_range                                   # aldrig alla kommande
        self.ev = [e for e in self.ev if (e.uid, e.recurrence_id) != (uid, recurrence_id)]

    async def async_update_event(self, uid, event, recurrence_id=None, recurrence_range=None):
        assert CalendarEntityFeature.UPDATE_EVENT & self.supported_features
        await self.async_delete_event(uid, recurrence_id)
        await self.async_create_event(**event)

    def lagg(self, namn, a, b=None, **k):
        k.setdefault("uid", f"{self.name}{len(self.ev)}")
        a = datetime.fromisoformat(a).replace(tzinfo=SE) if "T" in a else date.fromisoformat(a)
        self.ev.append(CalendarEvent(start=a, end=a + (timedelta(hours=1) if isinstance(a, datetime) else timedelta(days=1)) if b is None else datetime.fromisoformat(b).replace(tzinfo=SE), summary=namn, **k))


@pytest.fixture
async def kal(senare):  # noqa: F811
    hass, by, say, ny, gjort, till = senare
    fam, jobb = Kal("Familjen", True), Kal("Jobb", False)

    async def ladda(*es):
        async def setup(hass, entry):
            await hass.config_entries.async_forward_entry_setups(entry, ["calendar"])
            return KLAR
        mock_integration(hass, MockModule("mockkal", async_setup_entry=setup))

        async def add(hass, entry, async_add):
            async_add(es)
        mock_platform(hass, "mockkal.calendar", MockPlatform(async_setup_entry=add))
        mock_platform(hass, "mockkal.config_flow", None)
        e = MockConfigEntry(domain="mockkal")
        e.add_to_hass(hass)

        class Flow(ConfigFlow):
            """Tomt flöde: HA kräver att det finns."""
        with mock_config_flow("mockkal", Flow):
            assert await hass.config_entries.async_setup(e.entry_id)
            await hass.async_block_till_done()

    def visa(*es):
        from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
        for e in es:
            async_expose_entity(hass, "conversation", e.entity_id, True)
    fam.lagg("Tandläkare", "2026-12-27T10:00")
    fam.lagg("Middag med Elsa", "2026-12-27T18:00", "2026-12-27T21:00", location="Bistron")
    jobb.lagg("Möte med banken", "2026-12-28T13:00")
    fam.lagg("Sophämtning", "2026-12-29")
    fam.lagg("Nyårsfest", "2026-12-31T19:00", "2027-01-01T01:00")
    return hass, say, gjort, fam, jobb, ladda, visa


async def test_lasa_i_kalendern(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam, jobb)
    visa(fam, jobb)
    for t, svar in [("vad har jag i kalendern imorgon", "Imorgon står det Tandläkare klockan 10.00 och Middag med Elsa klockan 18.00."), ("när är tandläkaren", "Tandläkare imorgon klockan 10.00."), ("vem ska jag äta middag med", "Middag med Elsa imorgon klockan 18.00."),
                    ("vilka möten har jag på måndag", "Möte med banken på måndag klockan 13.00."), ("är jag ledig på onsdag", "Ja, det står inget i kalendern på onsdag."), ("är jag ledig imorgon", "Nej, imorgon står det"), ("har vi något på fredag", "Nej, det står inget i kalendern på fredag."),
                    ("vad står det i familjens kalender på måndag", "Det står inget i kalendern på måndag."), ("vad är nästa möte", "Nästa är Möte med banken på måndag klockan 13.00."), ("när börjar festen", "Nyårsfest på torsdag klockan 19.00."), ("vad står det i elsas kalender", "Jag hittar ingen kalender som heter elsa.")]:
        s = await say(t, t)
        assert s.startswith(svar) or svar.removeprefix("Möte med banken på måndag") in s and "Möte med banken" in s, (t, s)
    assert not [g for g in gjort if g[0] != "calendar.get_events"]


async def test_vanliga_fragor_gar_inte_till_kalendern(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam, jobb)
    visa(fam, jobb)
    for t in ["vad blir det för väder imorgon", "vad är klockan", "vad är det för dag imorgon", "vad har vi på inköpslistan", "är det någon i hallen", "är tv på", "hur varmt är det i sovrummet", "vad spelas"]:
        await say(t, t)
    assert not [g for g in gjort if g[0].startswith("calendar")]
    s = await say("när är mormors födelsedag")                       # finns inte i kalendern: då svarar den som förut
    assert "tandläkare" not in s.lower() and "middag" not in s.lower()


async def test_lagga_in_kraver_ja(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam, jobb)
    visa(fam, jobb)
    n = len(fam.ev)
    assert await say("boka frisör på onsdag klockan tio") == "Ska jag lägga in Frisör på onsdag klockan 10.00 till 11.00 i kalendern Familjen?" and say.more
    await say("nej")
    assert len(fam.ev) == n
    assert await say("boka tandläkare") == "Vilken dag och tid?" and say.more
    assert "Tandläkare på fredag klockan 10.00 till 11.00" in await say("på fredag klockan tio")
    await say("ja")
    assert (fam.ev[-1].summary, fam.ev[-1].start) == ("Tandläkare", datetime(2027, 1, 1, 10, tzinfo=SE)) and len(fam.ev) == n + 1
    await say("lägg in semester i kalendern den tredje juli")
    await say("ja")
    assert (fam.ev[-1].start, fam.ev[-1].end) == (date(2027, 7, 3), date(2027, 7, 4))
    await say("boka bord på fredag mellan sju och nio på kvällen")
    await say("ja")
    assert (fam.ev[-1].start.hour, fam.ev[-1].end.hour) == (19, 21)
    assert await say("lägg in padel i jobbkalendern imorgon klockan fyra") == "Kalendern går bara att läsa från Home Assistant."
    assert planer(hass, say) == []


async def test_vilken_kalender(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    olle = Kal("Olle", True)
    await ladda(fam, olle)
    visa(fam, olle)
    assert await say("boka frisör på onsdag klockan tio") == "Vilken kalender: Familjen eller Olle?" and say.more
    assert "i kalendern Olle?" in await say("Olles")
    await say("ja")
    assert [e.summary for e in olle.ev] == ["Frisör"]


async def test_kalendern_syns_inte(kal):
    """Home Assistant visar inte kalendrar för Assist från början. Då ska det sägas, och inget läsas ändå."""
    hass, say, gjort, fam, jobb, ladda, visa = kal
    from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
    await ladda(fam)
    async_expose_entity(hass, "conversation", fam.entity_id, False)
    s = await say("vad har jag i kalendern imorgon")
    assert "Exponera" in s and "Tandläkare" not in s
    assert not [g for g in gjort if g[0].startswith("calendar")]


async def test_heter_det_nagot_annat_sags_det_som_finns(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam, jobb)
    visa(fam, jobb)
    assert await say("vilka möten har jag imorgon") == "Inga möten, men imorgon står det Tandläkare klockan 10.00 och Middag med Elsa klockan 18.00."
    assert await say("har jag några möten på onsdag") == "Nej, inga möten på onsdag."


def finns(k, namn):
    return [(e.start.isoformat()[:16], e.end.isoformat()[:16]) for e in k.ev if e.summary == namn]


async def test_ta_bort_kraver_ja(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam, jobb)
    visa(fam, jobb)
    assert await say("ta bort tandläkaren imorgon") == "Ska jag ta bort Tandläkare imorgon klockan 10.00?" and say.more
    assert "låter jag bli" in await say("nej") and finns(fam, "Tandläkare")
    await say("avboka tandläkaren")
    assert await say("ja") == "Klart, Tandläkare är borttaget ur kalendern."
    assert not finns(fam, "Tandläkare") and finns(fam, "Middag med Elsa")
    assert await say("stryk mötet med banken på måndag") == "Den kalendern går inte att ändra i från Home Assistant."
    assert await say("avboka frisören") == "Det hittar jag inte i kalendern."
    assert await say("ta bort allt i kalendern imorgon") == "Ta en sak i taget i kalendern." and len(fam.ev) == 3


@pytest.mark.parametrize("sort", [True, "google"])
async def test_flytta(kal, sort):
    """Med och utan stöd för att ändra: Google kan bara lägga till och ta bort."""
    hass, say, gjort, fam, jobb, ladda, visa = kal
    f = Kal("Familjen", sort)
    f.ev = fam.ev
    await ladda(f)
    visa(f)
    assert await say("flytta tandläkaren till måndag klockan två") == "Ska jag flytta Tandläkare imorgon klockan 10.00 till måndag klockan 14.00?" and say.more
    assert finns(f, "Tandläkare") == [("2026-12-27T10:00", "2026-12-27T11:00")]
    assert await say("ja") == "Klart, Tandläkare är flyttat till måndag klockan 14.00."
    assert finns(f, "Tandläkare") == [("2026-12-28T14:00", "2026-12-28T15:00")]
    await say("skjut fram middagen med elsa en timme")
    await say("ja")
    assert finns(f, "Middag med Elsa") == [("2026-12-27T19:00", "2026-12-27T22:00")] and [e.location for e in f.ev if e.summary == "Middag med Elsa"] == ["Bistron"]
    await say("flytta sophämtningen till onsdag")
    await say("ja")
    assert finns(f, "Sophämtning") == [("2026-12-30", "2026-12-31")]
    assert await say("flytta nyårsfesten") == "Till vilken dag och tid? Säg till exempel: flytta tandläkaren till måndag klockan tio" and say.more
    assert await say("fredag klockan sju på kvällen") == "Ska jag flytta Nyårsfest på torsdag klockan 19.00 till fredag klockan 19.00?"
    await say("nej")
    assert finns(f, "Nyårsfest") == [("2026-12-31T19:00", "2027-01-01T01:00")]


async def test_kalender_som_bara_gar_att_lagga_till_i(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    f = Kal("Familjen", "caldav")
    f.ev = fam.ev
    await ladda(f)
    visa(f)
    n = len(f.ev)
    for t in ("ta bort tandläkaren imorgon", "flytta tandläkaren till måndag klockan tio"):
        assert await say(t) == "Den kalendern går inte att ändra i från Home Assistant."
        await say("ja")
    assert len(f.ev) == n


async def test_aterkommande(kal):
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam)
    visa(fam)
    assert await say("boka fotboll varje tisdag klockan sex") == "Ska jag lägga in Fotboll varje tisdag klockan 18.00 till 19.00, första gången på tisdag, i kalendern Familjen?"
    await say("ja")
    assert fam.rrule == ["FREQ=WEEKLY;BYDAY=TU"] and finns(fam, "Fotboll") == [("2026-12-29T18:00", "2026-12-29T19:00")]
    fam.lagg("Yoga", "2026-12-28T18:00", uid="y", recurrence_id="20261228T180000", rrule="FREQ=WEEKLY")
    fam.lagg("Yoga", "2027-01-04T18:00", uid="y", recurrence_id="20270104T180000", rrule="FREQ=WEEKLY")
    assert await say("ta bort yogan på måndag") == "Ska jag ta bort Yoga på måndag klockan 18.00, bara den gången?"
    await say("ja")
    assert finns(fam, "Yoga") == [("2027-01-04T18:00", "2027-01-04T19:00")]
    s = await say("boka simning varje onsdag klockan fem fram till juni")
    assert "Hur länge" in s and not finns(fam, "Simning"), s


async def test_inkopslistan_ar_ingen_kalender(kal):
    """"Ta bort mjölk" får aldrig röra en händelse som råkar heta så."""
    hass, say, gjort, fam, jobb, ladda, visa = kal
    fam.lagg("Köp mjölk", "2026-12-28T10:00")
    await ladda(fam)
    visa(fam)
    for t in ("ta bort mjölk", "ta bort mjölk från inköpslistan", "ta bort timern", "flytta musiken till köket", "ställ in ugnen", "stäng av tv"):
        s = await say(t, t)
        assert "kalender" not in s.lower() and not s.startswith("Ska jag"), (t, s)
        await say("ja", t)
    assert finns(fam, "Köp mjölk")


async def test_utan_behorighet(kal):
    """Den som inte får styra kalendern i Home Assistant får det inte genom Tjelvar heller."""
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context
    hass, say, gjort, fam, jobb, ladda, visa = kal
    await ladda(fam)
    visa(fam)
    await hass.auth.async_create_user("Ägare")                        # den första blir ägare och får allt
    u = await hass.auth.async_create_user("Gäst", group_ids=["system-read-only"])

    async def tala(t):
        return (await async_converse(hass, t, "g", Context(user_id=u.id), "sv", say.agent)).response.speech["plain"]["speech"]
    await tala("ta bort tandläkaren imorgon")
    assert await tala("ja") == "Det gick inte att ändra i kalendern." and finns(fam, "Tandläkare")
