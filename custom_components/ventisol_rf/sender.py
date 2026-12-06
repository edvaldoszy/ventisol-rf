"""Serialize RF commands shared by fan and timer entities."""

from __future__ import annotations

from asyncio import sleep
from collections.abc import Callable
from time import monotonic

from homeassistant.components import radio_frequency as rf
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from . import Transmitter
from .const import DOMAIN
from .protocols.rf32_vb import (
    FRAME_COUNT,
    FRAME_DURATION_US,
    Command,
    encode_frame,
)
from .rf_adapter import raw_command


async def async_send_command(
    hass: HomeAssistant,
    transmitter: Transmitter,
    entity_id: str,
    address: int,
    command: Command,
    context: Context | None,
    is_active: Callable[[], bool],
) -> tuple[int, int]:
    """Send one protocol command through the shared paced transmitter."""
    async with transmitter.lock:
        if (remaining := transmitter.next_send - monotonic()) > 0:
            await sleep(remaining)
        state = hass.states.get(entity_id)
        if not is_active() or state is None or state.state == STATE_UNAVAILABLE:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="transmitter_unavailable"
            )

        counter = transmitter.counters.get(address, 0)
        transmitter.counters[address] = (counter + 1) % 8
        word = encode_frame(address, command, counter)
        transmitter.next_send = (
            monotonic() + FRAME_COUNT * FRAME_DURATION_US / 1_000_000
        )
        await rf.async_send_command(hass, entity_id, raw_command(word), context=context)
    return word, counter
