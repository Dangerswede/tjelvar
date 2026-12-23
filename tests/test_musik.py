"""Musik: rätt spelare, rätt träff och ett ärligt svar. Sökträffarna är riktiga svar från Music Assistant med Spotify (december 2026)."""
import json
from pathlib import Path

import mockhome
import pytest
from homeassistant.components.media_player import BrowseMedia, MediaPlayerEntityFeature as M, SearchMedia
from homeassistant.exceptions import HomeAssistantError

SVAR = json.loads((Path(__file__).parent / "musik_svar.json").read_text())


@pytest.fixture
def ma(hemma, monkeypatch):
    """Rummens spelare beter sig som Music Assistants. `trasigt` är det som inte går att spela."""
    hass, by, say = hemma
    log, trasigt = [], set()
    P = mockhome.Player

    async def search(self, query):
        log.append(("sök", self.entity_id, query.search_query))
        r = SVAR.get(query.search_query.lower()) or []
        return SearchMedia(result=[BrowseMedia(title=t, media_class=c, media_content_type=ty, media_content_id=u, can_play=True, can_expand=False) for t, c, ty, u in r])

    async def play(self, media_type, media_id, **k):
        if any(x in media_id for x in trasigt):
            raise HomeAssistantError("The requested media item could not be found.")
        log.append(("spela", self.entity_id, media_id))
        self._s("playing")

    monkeypatch.setattr(P, "async_search_media", search)
    monkeypatch.setattr(P, "async_play_media", play)
    namn = {}
    for (n, d), es in by.items():
        for e in es if d == "media_player" else ():
            if e.r.get("areas") and e.available and n != "Spotify Olle":
                e._attr_supported_features = e.supported_features | M.SEARCH_MEDIA | M.PLAY_MEDIA
                e.async_write_ha_state()
                namn[e.entity_id] = n
    titel = {u: t for r in SVAR.values() for t, _, _, u in r}

    async def kör(text):
        log.clear()
        svar = await say(text)
        spelat = [(namn.get(x[1]), titel[x[2]]) for x in log if x[0] == "spela"]
        print("»", text, "→", svar, spelat)
        for es in by.values():
            for e in es:
                if isinstance(e, P) and e.state == "playing":
                    e._s("idle")
        return svar, spelat
    return kör, trasigt, say, by


async def test_ratt_artist_och_rum(ma):
    kör, trasigt, say, by = ma
    assert await kör("spela kent i köket") == ("Spelar kent.", [("Kök", "This is kent")])
    assert (await kör("spela håkan hellström i sovrummet"))[1] == [("Sovrum", "This Is Håkan Hellström")]
    assert (await kör("spela jazz i badrummet"))[1] == [("Badrum", "Jazz-mix")]
    assert (await kör("spela kent"))[1] == [("Kontor", "This is kent")]            # rösten kom från kontoret
    assert (await kör("spela kent på skruven"))[1] == [("Skruven", "This is kent")]
    assert (await kör("spela kent på spotify"))[1] == [("Kontor", "This is kent")]
    assert (await kör("spela kent i hela huset"))[1] == [("Huset", "This is kent")]


async def test_det_som_inte_gar_att_spela_hoppas_over(ma):
    kör, trasigt, say, by = ma
    trasigt |= {"playlist/37i9"}                                                    # Spotifys egna listor
    assert (await kör("spela kent i köket"))[1] == [("Kök", "Kents 50 bästa låtar")]
    trasigt |= {"playlist/", "artist/"}
    assert (await kör("spela kent i köket"))[1] == [("Kök", "kent - Pärlor")]
    trasigt |= {"track/", "album/"}
    svar, spelat = await kör("spela kent i köket")
    assert "gick inte att spela" in svar and not spelat


async def test_inget_hittat(ma):
    kör, trasigt, say, by = ma
    svar, spelat = await kör("spela brunnsviks blåsorkester i köket")
    assert "hittar ingen musik" in svar and not spelat


async def test_spela_musik_utan_ko(ma, monkeypatch):
    kör, trasigt, say, by = ma
    import custom_components.tjelvar.conversation as c
    assert (await say("spela musik i köket")) == "Musiken spelar."

    async def stum(self):
        """Kön är tom: inget händer."""
    monkeypatch.setattr(mockhome.Player, "async_media_play", stum)
    monkeypatch.setattr(c, "RESUME_SECONDS", 0)
    assert "ingen musik att fortsätta" in await say("spela musik i sovrummet")


async def test_fragar_efter_rum(ma, hass):
    kör, trasigt, say, by = ma
    from homeassistant.helpers import device_registry as dr
    reg = dr.async_get(hass)
    voice = reg.async_get(say.voice)
    reg.async_update_device(voice.id, area_id=None)
    assert (await kör("spela kent"))[0] == "I vilket rum?"
    assert (await kör("i köket"))[1] == [("Kök", "This is kent")]
