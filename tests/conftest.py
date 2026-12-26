import sys, os
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from homeassistant.config_entries import ConfigEntryState, ConfigFlow
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
try:                                                    # så heter testpaketet för nyare Home Assistant
    from pytest_homeassistant.common import MockConfigEntry, MockModule, MockPlatform, mock_config_flow, mock_integration, mock_platform
except ImportError:
    from pytest_homeassistant_custom_component.common import MockConfigEntry, MockModule, MockPlatform, mock_config_flow, mock_integration, mock_platform
from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
import mockhome
import custom_components
custom_components.__path__ = [os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "custom_components")), *custom_components.__path__]


KLAR = True if (MAJOR_VERSION, MINOR_VERSION) < (2026, 12) else None       # inbyggda integrationer får inte längre svara sant


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


@pytest.fixture
async def hemma(hass):
    """Riktig HA Core med ett påhittat hem och Tjelvar installerad som vilken integration som helst."""
    hass.config.language = "sv"
    await hass.config.async_set_time_zone("Europe/Stockholm")
    for d in ("homeassistant", "conversation", "intent"):
        assert await async_setup_component(hass, d, {})
    rows = mockhome.rows()
    objs = {}
    for i, r in enumerate(rows):
        if r["domain"] in mockhome.KINDS:
            objs.setdefault(r["domain"], []).append(mockhome.KINDS[r["domain"]](r, i))

    async def setup(hass, entry):
        await hass.config_entries.async_forward_entry_setups(entry, list(objs))
        return KLAR
    mock_integration(hass, MockModule("mockhome", async_setup_entry=setup))
    for d, es in objs.items():
        async def add(hass, entry, async_add, es=es):
            async_add(es)
        mock_platform(hass, f"mockhome.{d}", MockPlatform(async_setup_entry=add))
    mock_platform(hass, "mockhome.config_flow", None)
    e = MockConfigEntry(domain="mockhome")
    e.add_to_hass(hass)

    class Flow(ConfigFlow):
        """Tomt flöde: HA kräver att det finns."""
    with mock_config_flow("mockhome", Flow):
        assert await hass.config_entries.async_setup(e.entry_id)
        await hass.async_block_till_done()
    areg, ereg, dreg = ar.async_get(hass), er.async_get(hass), dr.async_get(hass)
    by = {}
    for d, es in objs.items():
        for x in es:
            a = x.r.get("areas")
            if a:
                area = areg.async_get_area_by_name(a) or areg.async_create(a)
                ereg.async_update_entity(x.entity_id, area_id=area.id)
            by.setdefault((x.r["name"], d), []).append(x)
    hass.states.async_set("script.godnattrutin", "off", {"friendly_name": "Godnattrutin"})
    from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
    for s in hass.states.async_all():
        if s.domain != "conversation":
            async_expose_entity(hass, "conversation", s.entity_id, True)
    voice = dreg.async_get_or_create(config_entry_id=e.entry_id, identifiers={("mockhome", "voice")}, name="Voice Kontor")
    dreg.async_update_device(voice.id, area_id=areg.async_get_area_by_name("Kontor").id)
    from homeassistant.components.intent import async_register_timer_handler
    timers = []
    async_register_timer_handler(hass, voice.id, lambda t, i: timers.append((t, i)))
    t = MockConfigEntry(domain="tjelvar", title="Tjelvar", options={"confirm_unlock": True, "ask_below": 55})
    t.add_to_hass(hass)
    assert await hass.config_entries.async_setup(t.entry_id)
    await hass.async_block_till_done()
    assert t.state is ConfigEntryState.LOADED
    agent = next(s.entity_id for s in hass.states.async_all("conversation") if "tjelvar" in s.entity_id)
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context

    async def say(text, conv="c1"):
        r = await async_converse(hass, text, conv, Context(), "sv", agent, voice.id)
        await hass.async_block_till_done()
        say.more = r.continue_conversation
        return r.response.speech["plain"]["speech"]
    say.more = False
    say.timers, say.entry, say.agent = timers, t, agent
    say.voice = voice.id
    yield hass, by, say


@pytest.fixture(name="mock_bluetooth_adapters")
def _no_bluetooth():
    """Blåtand används inte här."""
    yield
