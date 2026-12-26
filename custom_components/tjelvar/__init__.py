"""Tjelvar: en liten svensk modell för Home Assistant. Körs helt lokalt i HA-processen."""

from __future__ import annotations

from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .core.runtime import Tjelvar

type TjelvarEntry = ConfigEntry[Tjelvar]


async def async_setup_entry(hass: HomeAssistant, entry: TjelvarEntry) -> bool:
    """Ladda viktfilen en gång och starta samtalsagenten."""
    entry.runtime_data = await hass.async_add_executor_job(Tjelvar, Path(__file__).parent / "core" / "tjelvar.npz")
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.CONVERSATION])
    return True


async def _reload(hass: HomeAssistant, entry: TjelvarEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TjelvarEntry) -> bool:
    """Ta bort agenten."""
    return await hass.config_entries.async_unload_platforms(entry, [Platform.CONVERSATION])


async def async_remove_entry(hass: HomeAssistant, entry: TjelvarEntry) -> None:
    """Integrationen tas bort helt: då ska inget planerat ligga kvar."""
    await Store(hass, 1, f"{DOMAIN}.planer").async_remove()
