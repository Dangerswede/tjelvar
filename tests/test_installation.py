"""Installationen så som den görs i gränssnittet: lägg till, ändra inställningar, avinstallera."""
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component


async def test_lagg_till_andra_ta_bort(hass):
    for d in ("homeassistant", "conversation"):
        assert await async_setup_component(hass, d, {})
    r = await hass.config_entries.flow.async_init("tjelvar", context={"source": "user"})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    e = r["result"]
    assert hass.states.async_all("conversation") and e.state.value == "loaded"
    from homeassistant.components.conversation import async_converse
    from homeassistant.core import Context
    agent = next(s.entity_id for s in hass.states.async_all("conversation") if "tjelvar" in s.entity_id)
    x = await async_converse(hass, "vad är klockan", None, Context(), "sv", agent)      # helt tomt hem ska också gå bra
    assert "Klockan är" in x.response.speech["plain"]["speech"]
    x = await async_converse(hass, "tänd i köket", None, Context(), "sv", agent)
    print(x.response.speech["plain"]["speech"])
    o = await hass.config_entries.options.async_init(e.entry_id)
    o = await hass.config_entries.options.async_configure(o["flow_id"], {"confirm_unlock": False, "ask_below": 40})
    assert o["type"] is FlowResultType.CREATE_ENTRY and e.options["ask_below"] == 40 and e.options["short_in_room"] is True      # på om man inte rör det
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(e.entry_id)
