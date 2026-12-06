"""Ventisol RF integration."""

from asyncio import Lock
from dataclasses import dataclass, field

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import singleton

from .const import CONF_TRANSMITTER, DOMAIN


@dataclass
class Transmitter:
    """Serialize bursts for all fans using the same RF transmitter."""

    lock: Lock = field(default_factory=Lock)
    next_send: float = 0.0
    counters: dict[int, int] = field(default_factory=dict)


@singleton.singleton(DOMAIN)
def _transmitters(hass: HomeAssistant) -> dict[str, Transmitter]:
    return {}


type VentisolConfigEntry = ConfigEntry[Transmitter]


async def async_setup_entry(hass: HomeAssistant, entry: VentisolConfigEntry) -> bool:
    """Set up one fan."""
    transmitter = entry.data[CONF_TRANSMITTER]
    registry = er.async_get(hass)
    if registered := registry.async_get(transmitter):
        transmitter = registered.id
    entry.runtime_data = _transmitters(hass).setdefault(transmitter, Transmitter())
    await hass.config_entries.async_forward_entry_setups(
        entry, [Platform.FAN, Platform.BUTTON]
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VentisolConfigEntry) -> bool:
    """Unload the fan and its RF listeners."""
    return await hass.config_entries.async_unload_platforms(
        entry, [Platform.FAN, Platform.BUTTON]
    )
