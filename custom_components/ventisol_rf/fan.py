"""Optimistic fan control with optional physical remote synchronization."""

import logging
from asyncio import sleep
from collections import OrderedDict
from time import monotonic
from typing import Any

from homeassistant.components import radio_frequency as rf
from homeassistant.components.fan import (
    DIRECTION_FORWARD,
    DIRECTION_REVERSE,
    FanEntity,
    FanEntityFeature,
)
from homeassistant.const import CONF_ADDRESS, STATE_UNAVAILABLE
from homeassistant.core import Context, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.percentage import (
    ordered_list_item_to_percentage,
    percentage_to_ordered_list_item,
)

from . import VentisolConfigEntry
from .const import CONF_RECEIVER, CONF_TRANSMITTER, DOMAIN
from .protocols.rf32_vb import (
    FRAME_COUNT,
    FRAME_DURATION_US,
    FREQUENCY,
    SPEEDS,
    Command,
    decode_frame,
    decode_timings,
    encode_frame,
)
from .rf_adapter import raw_command

_LOGGER = logging.getLogger(__name__)
_DEDUPE_SECONDS = 0.35
_DIRECTIONS = {DIRECTION_FORWARD: Command.FORWARD, DIRECTION_REVERSE: Command.REVERSE}
_TIMERS = {
    "timer_1h": Command.TIMER_1H,
    "timer_2h": Command.TIMER_2H,
    "timer_4h": Command.TIMER_4H,
}
_UPDATES = {
    Command.OFF: ("percentage", 0),
    **{
        command: ("percentage", ordered_list_item_to_percentage(SPEEDS, command))
        for command in SPEEDS
    },
    **{
        command: ("current_direction", direction)
        for direction, command in _DIRECTIONS.items()
    },
    **{command: ("preset_mode", timer) for timer, command in _TIMERS.items()},
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentisolConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the fan entity for this entry."""
    async_add_entities([VentisolFan(entry)])


class VentisolFan(FanEntity):
    """An independently addressed Ventisol fan."""

    _attr_assumed_state = True
    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_speed_count = len(SPEEDS)
    _attr_percentage = 0
    _attr_current_direction = DIRECTION_FORWARD
    _attr_supported_features = (
        FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
        | FanEntityFeature.SET_SPEED
        | FanEntityFeature.DIRECTION
        | FanEntityFeature.PRESET_MODE
    )
    _attr_translation_key = "aires_inverter"

    def __init__(self, entry: VentisolConfigEntry) -> None:
        self._address = entry.data[CONF_ADDRESS]
        self._attr_preset_modes = list(_TIMERS)
        self._tx = entry.data[CONF_TRANSMITTER]
        self._rx = entry.data.get(CONF_RECEIVER)
        self._transmitter = entry.runtime_data
        self._counter = 0
        self._last_speed = SPEEDS[0]
        self._revisions = dict.fromkeys(
            ("percentage", "current_direction", "preset_mode"), 0
        )
        self._recent: OrderedDict[int, float] = OrderedDict()
        self._unlisten_states = None
        self._unsubscribe_rx = None
        self._rx_entity_id = None
        self._active = False
        self._attr_available = False
        self._attr_unique_id = entry.unique_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            manufacturer="Ventisol",
            model="Aires Inverter (B remote)",
            name=entry.title,
        )

    @property
    def is_on(self) -> bool | None:
        """Derive power from the last speed or off command."""
        if self.percentage is None:
            return None
        return self.percentage > 0

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Report whether remote synchronization is active."""
        status = "disabled"
        if self._rx:
            status = "active" if self._unsubscribe_rx else "unavailable"
        return {"rf_sync": status}

    @callback
    def _entity_id(self, stored: str | None) -> str | None:
        if stored:
            return er.async_resolve_entity_id(er.async_get(self.hass), stored)
        return None

    async def async_added_to_hass(self) -> None:
        """Track proxy state and registry renames."""
        await super().async_added_to_hass()
        self._active = True
        self.async_on_remove(self._stop_tracking)
        self.async_on_remove(
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._registry_updated
            )
        )
        self._track_proxies()

    @callback
    def _stop_tracking(self) -> None:
        self._active = False
        if self._unlisten_states:
            self._unlisten_states()
        self._stop_receiving()

    @callback
    def _stop_receiving(self) -> None:
        if self._unsubscribe_rx:
            self._unsubscribe_rx()
            self._unsubscribe_rx = None
            self._rx_entity_id = None
            self._recent.clear()

    @callback
    def _registry_updated(self, event: Event) -> None:
        selected = {
            self._entity_id(self._tx),
            self._entity_id(self._rx),
            self._rx_entity_id,
        }
        changed = {event.data.get("entity_id"), event.data.get("old_entity_id")} - {
            None
        }
        if selected & changed:
            self._track_proxies()

    @callback
    def _track_proxies(self) -> None:
        if self._unlisten_states:
            self._unlisten_states()
        ids = {self._entity_id(self._tx), self._entity_id(self._rx)} - {None}
        # Registry UUIDs without a current entity cannot appear in state events.
        self._unlisten_states = async_track_state_change_event(
            self.hass,
            [entity_id for entity_id in ids if "." in entity_id],
            self._refresh_proxies,
        )
        self._refresh_proxies()

    @callback
    def _proxy_available(self, entity_id: str | None) -> bool:
        state = self.hass.states.get(entity_id) if entity_id else None
        return state is not None and state.state != STATE_UNAVAILABLE

    @callback
    def _refresh_proxies(self, event: Event | None = None) -> None:
        if not self._active:
            return
        previous = (self.available, self._rx_entity_id)
        self._attr_available = self._proxy_available(self._entity_id(self._tx))
        rx_id = self._entity_id(self._rx)
        if self._rx_entity_id != rx_id or not self._proxy_available(rx_id):
            self._stop_receiving()
        if self._proxy_available(rx_id) and self._unsubscribe_rx is None:
            try:
                self._unsubscribe_rx = rf.async_subscribe_receiver(
                    self.hass, rx_id, self._handle_signal
                )
                self._rx_entity_id = rx_id
            except HomeAssistantError:
                _LOGGER.debug("RF receiver %s is not ready", rx_id)
        if previous != (self.available, self._rx_entity_id):
            self.async_write_ha_state()

    @callback
    def _handle_signal(self, signal: rf.RadioFrequencyReceivedSignal) -> None:
        if (
            not self._active
            or signal.frequency not in (None, FREQUENCY)
            or signal.modulation != rf.ModulationType.OOK
        ):
            return
        now = monotonic()
        while (
            self._recent and now - next(iter(self._recent.values())) >= _DEDUPE_SECONDS
        ):
            self._recent.popitem(last=False)
        for word in decode_timings(signal.timings):
            frame = decode_frame(word)
            if (
                frame is None
                or frame.address != self._address
                or frame.command not in _UPDATES
            ):
                continue
            repeated = word in self._recent
            self._recent[word] = now
            self._recent.move_to_end(word)
            if not repeated:
                _LOGGER.debug(
                    "RX %08X address=%05X command=%02X counter=%d", word, *frame
                )
                self.async_set_context(Context())
                self._apply_command(frame.command)

    @callback
    def _apply_command(self, command: Command) -> None:
        attribute, value = _UPDATES[command]
        self._revisions[attribute] += 1
        setattr(self, f"_attr_{attribute}", value)
        if command in SPEEDS:
            self._last_speed = command
        self.async_write_ha_state()

    async def _transmit(self, command: Command | None = None) -> None:
        context = self._context
        transmitter = self._transmitter
        async with transmitter.lock:
            if (remaining := transmitter.next_send - monotonic()) > 0:
                await sleep(remaining)
            if not self._active or not self._proxy_available(self._entity_id(self._tx)):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="transmitter_unavailable"
                )
            if command is None:
                command = self._last_speed
            attribute, _ = _UPDATES[command]
            revision = self._revisions[attribute]
            counter = self._counter
            self._counter = (counter + 1) % 8
            word = encode_frame(self._address, command, counter)
            transmitter.next_send = (
                monotonic() + FRAME_COUNT * FRAME_DURATION_US / 1_000_000
            )
            try:
                await rf.async_send_command(
                    self.hass, self._tx, raw_command(word), context=context
                )
            except HomeAssistantError:
                _LOGGER.debug("TX failed for %08X", word, exc_info=True)
                raise
            _LOGGER.debug(
                "TX %08X address=%05X command=%02X counter=%d",
                word,
                self._address,
                command,
                counter,
            )
            # A physical command for the same attribute can arrive during the await.
            if self._active and self._revisions[attribute] == revision:
                self.async_set_context(context or Context())
                self._apply_command(command)

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn on at a requested or remembered speed and optionally set a timer."""
        timer = self._timer_command(preset_mode) if preset_mode is not None else None
        if percentage is None:
            await self._transmit()
        else:
            await self.async_set_percentage(percentage)
        if timer is not None:
            await self._transmit(timer)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Send the absolute off command."""
        await self._transmit(Command.OFF)

    async def async_set_percentage(self, percentage: int) -> None:
        """Send the corresponding speed or off command."""
        command = (
            percentage_to_ordered_list_item(SPEEDS, percentage)
            if percentage
            else Command.OFF
        )
        await self._transmit(command)

    async def async_set_direction(self, direction: str) -> None:
        """Send a direction command."""
        if direction not in _DIRECTIONS:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="invalid_direction"
            )
        await self._transmit(_DIRECTIONS[direction])

    @staticmethod
    def _timer_command(preset_mode: str) -> Command:
        if preset_mode not in _TIMERS:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="invalid_timer"
            )
        return _TIMERS[preset_mode]

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Send a timer selection without changing inferred power or speed."""
        await self._transmit(self._timer_command(preset_mode))
