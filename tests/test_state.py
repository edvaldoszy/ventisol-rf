"""Test inferred Ventisol fan state without Home Assistant."""

import pytest

from custom_components.ventisol_rf.protocols.rf32_vb import SPEEDS, Command
from custom_components.ventisol_rf.state import FanState


def test_initial_state_and_power_transitions():
    state = FanState()

    assert state.percentage == 0
    assert state.current_direction == "forward"
    assert state.last_speed == Command.SPEED_1

    changed = state.apply(Command.SPEED_4)
    assert changed == "percentage"
    assert state.percentage == 67
    assert state.last_speed == Command.SPEED_4
    assert state.revision("percentage") == 1

    state.apply(Command.OFF)
    assert state.percentage == 0
    assert state.last_speed == Command.SPEED_4
    assert state.revision("percentage") == 2


def test_direction_revision_is_independent_from_power():
    state = FanState()

    state.apply(Command.REVERSE)

    assert state.current_direction == "reverse"
    assert state.percentage == 0
    assert state.revision("current_direction") == 1
    assert state.revision("percentage") == 0


def test_timer_commands_do_not_change_fan_state():
    state = FanState()

    for command in (Command.TIMER_1H, Command.TIMER_2H, Command.TIMER_4H):
        with pytest.raises(ValueError, match="does not update fan state"):
            state.apply(command)

    assert state.percentage == 0
    assert state.current_direction == "forward"
    assert state.revision("percentage") == 0
    assert state.revision("current_direction") == 0


def test_speed_map_covers_each_protocol_speed():
    state = FanState()

    for index, command in enumerate(SPEEDS, start=1):
        state.apply(command)
        assert state.percentage == round(index * 100 / len(SPEEDS))
