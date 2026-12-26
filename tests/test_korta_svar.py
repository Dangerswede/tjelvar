"""Pratar man med en högtalare och allt som styrs finns i samma rum räcker "Klart." som svar."""
import pytest
from homeassistant.components.conversation import async_converse
from homeassistant.core import Context
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component


@pytest.fixture
def tal(hemma):
    """Samma hem, men man pratar med högtalaren i kontoret."""
    hass, by, say = hemma
    sat = er.async_get(hass).async_get_or_create("assist_satellite", "mockhome", "sat", device_id=say.voice, has_entity_name=True, original_name="Högtalare").entity_id

    async def tala(text):
        r = await async_converse(hass, text, "t1", Context(), "sv", say.agent, say.voice, sat)
        await hass.async_block_till_done()
        tala.more = r.continue_conversation
        return r.response.speech["plain"]["speech"]
    tala.sat = sat
    return hass, by, say, tala


async def test_samma_rum_ger_klart(tal):
    hass, by, say, tala = tal
    L = lambda n: by[(n, "light")][0]
    assert await tala("släck på kontoret") == "Klart."
    assert not L("Skrivbord").is_on and not L("Stjärna kontor").is_on
    assert await tala("tänd här inne") == "Klart."
    assert L("Skrivbord").is_on and L("Stjärna kontor").is_on
    assert await tala("dimra skrivbordet till 40 procent") == "Klart."
    assert round(L("Skrivbord").brightness / 2.55) == 40
    assert await tala("släck skrivbordet och stjärnan") == "Klart."
    assert not L("Skrivbord").is_on and not L("Stjärna kontor").is_on


async def test_annat_rum_ger_hela_svaret(tal):
    hass, by, say, tala = tal
    assert await tala("tänd i köket") == "Jag har tänt i köket."
    svar = await tala("tänd på kontoret och i köket")               # ett av rummen räcker inte
    assert svar != "Klart." and "köket" in svar
    assert await tala("släck allt") != "Klart."


async def test_det_som_inte_syns_far_hela_svaret(tal):
    hass, by, say, tala = tal
    assert await tala("är skrivbordet tänt") != "Klart."
    ereg, areg = er.async_get(hass), ar.async_get(hass)
    kontor = areg.async_get_area_by_name("Kontor").id
    for s in hass.states.async_all(["climate", "lock", "vacuum"]):       # även när de står i samma rum
        ereg.async_update_entity(s.entity_id, area_id=kontor)
    assert "22 grader" in await tala("sätt värmen på 22 grader")
    fraga = await tala("lås upp ytterdörren")
    assert fraga.endswith("?") and tala.more
    assert await tala("ja") != "Klart."
    assert await tala("starta dammsugaren") != "Klart."


async def test_fel_doljs_inte(tal):
    hass, by, say, tala = tal
    svar = await tala("släck skrivbordet och öppna garderoben")
    assert svar != "Klart."


async def test_skriven_text_och_avstangt_val(tal):
    hass, by, say, tala = tal
    assert await say("släck på kontoret") == "Jag har släckt på kontoret."      # utan högtalare: hela svaret
    hass.config_entries.async_update_entry(say.entry, options={**say.entry.options, "short_in_room": False})
    await hass.async_block_till_done()
    assert await tala("tänd på kontoret") == "Jag har tänt på kontoret."


async def test_hogtalarens_eget_rum_gar_fore_enhetens(tal):
    hass, by, say, tala = tal
    er.async_get(hass).async_update_entity(tala.sat, area_id=ar.async_get(hass).async_get_area_by_name("Kök").id)
    assert await tala("tänd i köket") == "Klart."
    assert await tala("tänd på kontoret") == "Jag har tänt på kontoret."


async def test_underenhet_arver_rummet(tal):
    """Ena kanalen på ett dubbelrelä har inget eget rum, men huvudenheten har det."""
    hass, by, say, tala = tal
    dreg, ereg, areg = dr.async_get(hass), er.async_get(hass), ar.async_get(hass)
    if not hasattr(dreg, "async_get_or_create_child"):
        pytest.skip("underenheter finns inte i den här versionen av Home Assistant")
    lampa = next(s.entity_id for s in hass.states.async_all("light") if s.name == "Skrivbord")
    hos = ereg.async_get(lampa).config_entry_id
    rela = dreg.async_get_or_create(config_entry_id=hos, identifiers={("mockhome", "rela")}, name="Relä")
    dreg.async_update_device(rela.id, area_id=areg.async_get_area_by_name("Kontor").id)
    kanal = dreg.async_get_or_create_child(config_entry_id=hos, identifiers={("mockhome", "rela-1")}, name="Kanal 1", parent_device_id=rela.id)
    ereg.async_update_entity(lampa, area_id=None, device_id=kanal.id)
    await hass.async_block_till_done()
    assert await tala("släck på kontoret") == "Klart."
    assert not by[("Skrivbord", "light")][0].is_on


async def test_genom_rostkedjan(tal, tmp_path, monkeypatch):
    """Samma väg som en riktig högtalare: ljud in, text, Tjelvar, tal ut. "Klart." talas in en gång och hämtas sedan färdigt."""
    from homeassistant.components import stt, tts
    from homeassistant.components.assist_pipeline import PipelineEventType as P, async_pipeline_from_audio_stream, async_update_pipeline
    from homeassistant.components.assist_pipeline.pipeline import AudioSettings, async_create_default_pipeline
    from pytest_homeassistant_custom_component.common import MockConfigEntry, MockModule, MockPlatform, mock_config_flow, mock_integration, mock_platform
    from homeassistant.config_entries import ConfigFlow
    hass, by, say, tala = tal
    monkeypatch.setattr(tts, "_init_tts_cache_dir", lambda hass, d: str(tmp_path))
    hort, talat = [], []

    class Oron(stt.SpeechToTextEntity):
        _attr_name, _attr_unique_id = "Öron", "oron"
        supported_languages, supported_formats, supported_codecs = ["sv"], [stt.AudioFormats.WAV], [stt.AudioCodecs.PCM]
        supported_bit_rates, supported_sample_rates, supported_channels = [stt.AudioBitRates.BITRATE_16], [stt.AudioSampleRates.SAMPLERATE_16000], [stt.AudioChannels.CHANNEL_MONO]

        async def async_process_audio_stream(self, metadata, stream):
            async for _ in stream:
                pass
            return stt.SpeechResult(hort.pop(0), stt.SpeechResultState.SUCCESS)

    class Rost(tts.TextToSpeechEntity):
        _attr_name, _attr_unique_id, _attr_default_language, _attr_supported_languages = "Röst", "rost", "sv", ["sv"]

        async def async_get_tts_audio(self, message, language, options):
            talat.append(message)
            return "mp3", message.encode()

    async def setup(hass, entry):
        await hass.config_entries.async_forward_entry_setups(entry, ["stt", "tts"])
        return True
    mock_integration(hass, MockModule("mockrost", async_setup_entry=setup))
    for d, x in (("stt", Oron()), ("tts", Rost())):
        async def add(hass, entry, async_add, x=x):
            async_add([x])
        mock_platform(hass, f"mockrost.{d}", MockPlatform(async_setup_entry=add))
    mock_platform(hass, "mockrost.config_flow", None)
    for d in ("stt", "tts", "assist_pipeline"):
        assert await async_setup_component(hass, d, {})
    e = MockConfigEntry(domain="mockrost")
    e.add_to_hass(hass)

    class Flow(ConfigFlow):
        """Tomt flöde: HA kräver att det finns."""
    with mock_config_flow("mockrost", Flow):
        assert await hass.config_entries.async_setup(e.entry_id)
        await hass.async_block_till_done()
    ear, mouth = (hass.states.async_all(d)[0].entity_id for d in ("stt", "tts"))
    kedja = await async_create_default_pipeline(hass, ear, mouth, "Svenska")
    await async_update_pipeline(hass, kedja, conversation_engine=say.agent, conversation_language="sv", language="sv", tts_language="sv", stt_language="sv")

    async def ljud():
        yield bytes(3200)

    async def prata(text):
        hort.append(text)
        ev = []
        await async_pipeline_from_audio_stream(
            hass, context=Context(), event_callback=ev.append, stt_stream=ljud(), pipeline_id=kedja.id, conversation_id="r1", device_id=say.voice, satellite_id=tala.sat,
            stt_metadata=stt.SpeechMetadata("sv", stt.AudioFormats.WAV, stt.AudioCodecs.PCM, stt.AudioBitRates.BITRATE_16, stt.AudioSampleRates.SAMPLERATE_16000, stt.AudioChannels.CHANNEL_MONO),
            audio_settings=AudioSettings(is_vad_enabled=False))
        assert not [x.data for x in ev if x.type is P.ERROR]
        ut = next(x.data["tts_output"] for x in ev if x.type is P.TTS_END)
        spelat = b"".join([c async for c in tts.async_get_stream(hass, ut["token"]).async_stream_result()])
        await hass.async_block_till_done(wait_background_tasks=True)
        return spelat.decode()

    assert await prata("släck på kontoret") == "Klart."
    assert await prata("tänd på kontoret") == "Klart."
    assert await prata("dimra skrivbordet till 40 procent") == "Klart."
    assert by[("Skrivbord", "light")][0].is_on and talat == ["Klart."]          # tre kommandon, en enda talsyntes
    assert await prata("tänd i köket") == "Jag har tänt i köket."
    assert talat == ["Klart.", "Jag har tänt i köket."]
