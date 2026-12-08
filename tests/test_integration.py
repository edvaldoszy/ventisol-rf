"""Exercise the config flow, fan services, and native RF helpers in real HA Core."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import auth, config_entries, loader
from homeassistant.bootstrap import async_load_base_functionality
from homeassistant.components import radio_frequency as rf
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.runner import create_event_loop
from homeassistant.setup import async_setup_component

from custom_components.ventisol_rf import fan, sender
from custom_components.ventisol_rf.const import DOMAIN, MODEL
from custom_components.ventisol_rf.protocols.rf32_vb import (
    FREQUENCY,
    Command,
    decode_frame,
    decode_timings,
    encode_frame,
    encode_timings,
)

ADDRESS = 0x12345
TX = "radio_frequency.bench_tx"
RX = "radio_frequency.bench_rx"
FAN = "fan.bench_fan"


class BenchTransmitter(rf.RadioFrequencyTransmitterEntity):
    _attr_unique_id = "bench_tx"
    _attr_name = "Bench TX"

    def __init__(self):
        self.send = AsyncMock()

    @property
    def supported_frequency_ranges(self):
        return [(FREQUENCY, FREQUENCY)]

    async def async_send_command(self, command):
        await self.send(command)


class BenchReceiver(rf.RadioFrequencyReceiverEntity):
    _attr_unique_id = "bench_rx"
    _attr_name = "Bench RX"

    @property
    def supported_frequency_ranges(self):
        return [(FREQUENCY, FREQUENCY)]

    def receive(self, command, counter, address=ADDRESS, frequency=None):
        word = encode_frame(address, command, counter)
        self._handle_received_signal(
            rf.RadioFrequencyReceivedSignal(
                timings=encode_timings(word), frequency=frequency
            )
        )


async def exercise(tmp_path, scenario):
    (tmp_path / "custom_components").symlink_to(
        Path(__file__).resolve().parents[1] / "custom_components"
    )
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    loader.async_setup(hass)
    await loader.async_get_custom_components(hass)
    assert await async_load_base_functionality(hass)
    hass.auth = await auth.auth_manager_from_config(hass, [], [])
    assert await async_setup_component(hass, "radio_frequency", {})
    component: EntityComponent = hass.data[rf.DATA_COMPONENT]
    tx, rx = BenchTransmitter(), BenchReceiver()
    await component.async_add_entities([tx, rx])
    assert tx.entity_id == TX
    assert rx.entity_id == RX
    # Keep the burst scheduler from delaying service-heavy scenarios.
    with patch.object(sender, "sleep", new=AsyncMock()) as pause:
        await scenario(hass, tx, rx, pause)
    await hass.async_block_till_done()
    await hass.async_stop(force=True)


async def configure(hass, **overrides):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] == FlowResultType.FORM
    data = {
        "name": "Bench Fan",
        "address": "0x12345",
        "model": MODEL,
        "transmitter": TX,
        "receiver": RX,
    }
    for key, value in overrides.items():
        if value is None:
            data.pop(key)
        else:
            data[key] = value
    return await hass.config_entries.flow.async_configure(flow["flow_id"], data)


def test_configure_validate_and_reconfigure(tmp_path):
    async def scenario(hass, tx, rx, pause):
        with pytest.raises(InvalidData, match="transmitter"):
            await configure(hass, transmitter=RX)
        with pytest.raises(InvalidData, match="receiver"):
            await configure(hass, receiver=TX)
        invalid = await configure(hass, address="123456")
        assert invalid["errors"] == {"address": "invalid_address"}
        hass.config_entries.flow.async_abort(invalid["flow_id"])
        result = await configure(hass)
        assert result["type"] == FlowResultType.CREATE_ENTRY
        entry = result["result"]
        assert entry.unique_id == f"{MODEL}:12345"
        duplicate = await configure(hass, address="12345")
        assert duplicate["reason"] == "already_configured"
        original_id = er.async_get(hass).async_get(FAN).id
        flow = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"transmitter": TX, "receiver": RX}
        )
        assert result["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
        assert entry.state == ConfigEntryState.LOADED
        assert entry.data["receiver"] == er.async_get(hass).async_get(RX).id
        assert er.async_get(hass).async_get(FAN).id == original_id
        assert hass.states.get(FAN).attributes["rf_sync"] == "active"
        tx.send.assert_not_called()

    with asyncio.Runner(loop_factory=create_event_loop) as runner:
        runner.run(asyncio.wait_for(exercise(tmp_path, scenario), timeout=10))


def test_controls_reception_and_lifecycle(tmp_path):
    async def scenario(hass, tx, rx, pause):
        first = (await configure(hass))["result"]
        second = (await configure(hass, name="Other Fan", address="12346"))["result"]
        assert first.runtime_data is second.runtime_data
        registry = er.async_get(hass)
        timer_button = registry.async_get_entity_id(
            "button", DOMAIN, f"{first.unique_id}_timer_2h"
        )
        assert timer_button is not None
        assert hass.states.get(FAN).state == "off"
        assert hass.states.get(FAN).attributes["percentage"] == 0
        assert hass.states.get(FAN).attributes["direction"] == "forward"
        assert hass.states.get(FAN).attributes.get("preset_mode") is None
        tx.send.assert_not_called()

        async def service(name, **data):
            await hass.services.async_call(
                "fan", name, {"entity_id": FAN, **data}, blocking=True
            )

        def state():
            return hass.states.get(FAN)

        rx.receive(Command.SPEED_6, 7)
        rx.receive(Command.OFF, 0, frequency=315_000_000)
        rx.receive(31, 0)
        rx.receive(Command.OFF, 0, address=ADDRESS + 1)
        assert state().attributes["percentage"] == 100
        assert state().attributes["direction"] == "forward"
        assert hass.states.get("fan.other_fan").state == "off"
        tx.send.assert_not_called()

        rx.receive(Command.OFF, 0)
        rx.receive(Command.SPEED_6, 7)
        assert state().state == "off"
        rx.receive(Command.TIMER_1H, 0)
        assert state().state == "off"
        assert state().attributes.get("preset_mode") is None
        tx.send.assert_not_called()
        with patch.object(fan, "monotonic", return_value=fan.monotonic() + 1):
            rx.receive(Command.SPEED_6, 7)
        assert state().state == "on"

        await service("turn_off")
        await service("turn_on")
        await service("set_direction", direction="reverse")
        await hass.services.async_call(
            "button", "press", {"entity_id": timer_button}, blocking=True
        )
        assert state().attributes["direction"] == "reverse"
        assert state().attributes.get("preset_mode") is None
        words = []
        for call in tx.send.await_args_list:
            command = call.args[0]
            assert command.repeat_count == 9
            assert command.frequency == FREQUENCY
            assert command.modulation == rf.ModulationType.OOK
            words.append(decode_frame(next(decode_timings(command.get_raw_timings()))))
        assert [word.command for word in words] == [
            Command.OFF,
            Command.SPEED_6,
            Command.REVERSE,
            Command.TIMER_2H,
        ]
        assert [word.counter for word in words] == [0, 1, 2, 3]
        assert pause.await_count >= 1

        # A stale scene preset is ignored; timer actions are separate buttons.
        await service("turn_on", percentage=50, preset_mode="timer_1h")
        stale_scene_command = decode_frame(
            next(decode_timings(tx.send.await_args_list[-1].args[0].get_raw_timings()))
        )
        assert stale_scene_command.command == Command.SPEED_3

        tx.send.side_effect = HomeAssistantError("TX failed")
        with pytest.raises(HomeAssistantError, match="TX failed"):
            await service("set_percentage", percentage=16)
        assert state().attributes["percentage"] == 50

        async def competing_remote(command):
            rx.receive(Command.SPEED_3, 1)

        tx.send.side_effect = competing_remote
        await service("set_percentage", percentage=16)
        assert state().attributes["percentage"] == 50

        hass.states.async_set(RX, "unavailable")
        await hass.async_block_till_done()
        assert state().attributes["rf_sync"] == "unavailable"
        assert state().state == "on"
        hass.states.async_set(TX, "unavailable")
        await hass.async_block_till_done()
        assert state().state == "unavailable"
        assert hass.states.get(timer_button).state == "unavailable"
        rx.async_write_ha_state()
        await hass.async_block_till_done()
        assert rx._RadioFrequencyReceiverEntity__signal_callbacks
        rx.receive(Command.OFF, 2)
        tx.async_write_ha_state()
        await hass.async_block_till_done()
        assert state().state == "off"
        assert state().attributes["rf_sync"] == "active"
        assert hass.states.get(timer_button).state != "unavailable"

        registry = er.async_get(hass)
        assert first.data["receiver"] == registry.async_get(RX).id
        registry.async_update_entity(RX, new_entity_id="radio_frequency.renamed_rx")
        registry.async_update_entity(TX, new_entity_id="radio_frequency.renamed_tx")
        await hass.async_block_till_done()
        rx.receive(Command.SPEED_5, 3)
        assert state().attributes["percentage"] == 83
        tx.send.side_effect = None
        await service("turn_off")
        assert state().state == "off"

        started = asyncio.Event()
        release = asyncio.Event()
        second_started = asyncio.Event()
        seen = []

        async def block_first(command):
            frame = decode_frame(next(decode_timings(command.get_raw_timings())))
            seen.append(frame)
            if frame.address == ADDRESS:
                started.set()
                await release.wait()

        async def command_other_fan():
            second_started.set()
            await hass.services.async_call(
                "fan", "turn_on", {"entity_id": "fan.other_fan"}, blocking=True
            )

        tx.send.side_effect = block_first
        async with asyncio.TaskGroup() as group:
            group.create_task(service("turn_on"))
            await started.wait()
            group.create_task(command_other_fan())
            await second_started.wait()
            await asyncio.sleep(0)
            assert len(seen) == 1
            release.set()
        assert [frame.address for frame in seen] == [ADDRESS, ADDRESS + 1]
        assert [frame.counter for frame in seen] == [0, 0]

        assert await hass.config_entries.async_unload(first.entry_id)
        assert await hass.config_entries.async_unload(second.entry_id)
        assert not rx._RadioFrequencyReceiverEntity__signal_callbacks

    with asyncio.Runner(loop_factory=create_event_loop) as runner:
        runner.run(asyncio.wait_for(exercise(tmp_path, scenario), timeout=10))


def test_timer_buttons_are_stateless_actions(tmp_path):
    async def scenario(hass, tx, rx, pause):
        entry = (await configure(hass))["result"]
        registry = er.async_get(hass)
        timer_buttons = [
            registry.async_get_entity_id("button", DOMAIN, f"{entry.unique_id}_{key}")
            for key in ("timer_1h", "timer_2h", "timer_4h")
        ]
        assert all(timer_buttons)

        for entity_id in timer_buttons:
            await hass.services.async_call(
                "button", "press", {"entity_id": entity_id}, blocking=True
            )
            state = hass.states.get(FAN)
            assert state.state == "off"
            assert state.attributes["preset_mode"] is None
            assert state.attributes["preset_modes"] == [
                "timer_1h",
                "timer_2h",
                "timer_4h",
            ]
            assert not state.attributes["supported_features"] & int(
                fan.FanEntityFeature.PRESET_MODE
            )

        frames = [
            decode_frame(next(decode_timings(call.args[0].get_raw_timings())))
            for call in tx.send.await_args_list
        ]
        assert [frame.command for frame in frames] == [
            Command.TIMER_1H,
            Command.TIMER_2H,
            Command.TIMER_4H,
        ]
        assert [frame.counter for frame in frames] == [0, 1, 2]
        assert pause.await_count == 2

    with asyncio.Runner(loop_factory=create_event_loop) as runner:
        runner.run(asyncio.wait_for(exercise(tmp_path, scenario), timeout=10))


def test_counter_wraps_after_eight_actions(tmp_path):
    async def scenario(hass, tx, rx, pause):
        await configure(hass)

        for _ in range(9):
            await hass.services.async_call(
                "fan", "turn_off", {"entity_id": FAN}, blocking=True
            )

        frames = [
            decode_frame(next(decode_timings(call.args[0].get_raw_timings())))
            for call in tx.send.await_args_list
        ]
        assert [frame.counter for frame in frames] == [0, 1, 2, 3, 4, 5, 6, 7, 0]
        assert all(frame.address == ADDRESS for frame in frames)
        assert all(frame.command == Command.OFF for frame in frames)

    with asyncio.Runner(loop_factory=create_event_loop) as runner:
        runner.run(asyncio.wait_for(exercise(tmp_path, scenario), timeout=10))


def test_matching_rx_echo_does_not_retransmit(tmp_path):
    async def scenario(hass, tx, rx, pause):
        await configure(hass)

        async def echo_sent_frame(command):
            frame = decode_frame(next(decode_timings(command.get_raw_timings())))
            rx.receive(frame.command, frame.counter, address=frame.address)

        tx.send.side_effect = echo_sent_frame
        await hass.services.async_call(
            "fan",
            "set_percentage",
            {"entity_id": FAN, "percentage": 33},
            blocking=True,
        )

        assert tx.send.await_count == 1
        assert hass.states.get(FAN).attributes["percentage"] == 33

    with asyncio.Runner(loop_factory=create_event_loop) as runner:
        runner.run(asyncio.wait_for(exercise(tmp_path, scenario), timeout=10))
