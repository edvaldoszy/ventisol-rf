"""Verify the RF protocol with synthetic addresses and timing vectors."""

import pytest

from custom_components.ventisol_rf.protocols.rf32_vb import (
    FRAME_DURATION_US,
    Command,
    Frame,
    decode_frame,
    decode_timings,
    encode_frame,
    encode_timings,
)

SYNTHETIC_ADDRESS = 0x01234
OFF_WORD = 0x01234B72
SPEED_1_WORD = 0x01234806


@pytest.mark.parametrize("address", [0, SYNTHETIC_ADDRESS, 0xABCDE, 0xFFFFF])
def test_round_trip(address):
    for command in Command:
        for counter in range(8):
            word = encode_frame(address, command, counter)
            assert decode_frame(word) == (address, command, counter)
            assert decode_frame(word ^ (1 << ((counter + command) % 32))) is None


@pytest.mark.parametrize(
    "fields",
    [(-1, 0, 0), (0x100000, 0, 0), (0, -1, 0), (0, 32, 0), (0, 0, -1), (0, 0, 8)],
)
def test_encode_bounds(fields):
    with pytest.raises(ValueError):
        encode_frame(*fields)


@pytest.mark.parametrize(
    ("word", "command", "counter"),
    [
        (OFF_WORD, Command.OFF, 7),
        (SPEED_1_WORD, Command.SPEED_1, 0),
        (0x01234916, Command.SPEED_2, 1),
        (0x01234E22, Command.SPEED_3, 2),
        (0x01234538, Command.SPEED_4, 3),
        (0x012347C5, Command.SPEED_5, 4),
        (0x0123465D, Command.SPEED_6, 5),
        (0x0123426A, Command.FORWARD, 6),
        (0x012348F9, Command.REVERSE, 7),
        (0x0123410F, Command.TIMER_1H, 0),
        (0x01234493, Command.TIMER_2H, 1),
        (0x01234CA8, Command.TIMER_4H, 2),
    ],
)
def test_golden_words(word, command, counter):
    assert decode_frame(word) == Frame(SYNTHETIC_ADDRESS, command, counter)
    assert encode_frame(SYNTHETIC_ADDRESS, command, counter) == word


def test_decode_bounds_and_checksum():
    for invalid in (-1, 0x100000000, OFF_WORD ^ 1):
        assert decode_frame(invalid) is None
    assert decode_frame(encode_frame(0xABCDE, 31, 7)) == Frame(0xABCDE, 31, 7)


@pytest.mark.parametrize("footer", [[248], [248, -3000], [248, -8800]])
def test_decode_jittered_waveform(footer):
    # Build an independent RX waveform with alternating, deterministic jitter.
    timings = []
    for index, bit in enumerate(f"{OFF_WORD:032b}"):
        mark, space = (730, -251) if bit == "1" else (238, -744)
        jitter = (-29, 7, 31, -12)[index % 4]
        timings.extend((mark + jitter, space + jitter))
    assert list(decode_timings([*timings, *footer])) == [OFF_WORD]


def test_decode_timing_limits_are_inclusive():
    timings = []
    for bit in f"{OFF_WORD:032b}":
        # Exercise the inclusive short-pulse and period limits at both ends.
        timings.extend((900, -230) if bit == "1" else (140, -700))
    assert list(decode_timings([*timings, 140, -8500])) == [OFF_WORD]


def test_decode_rejects_pulse_beyond_tolerance():
    timings = encode_timings(OFF_WORD)
    # The first bit is zero; its 140 µs short mark is below the 140 µs minimum.
    timings[0] = 139
    assert list(decode_timings(timings)) == []


def test_timings_and_framing():
    first, second = OFF_WORD, SPEED_1_WORD
    pulses = encode_timings(first)
    assert len(pulses) == 66
    assert sum(map(abs, pulses)) == FRAME_DURATION_US
    assert pulses[:2] == [220, -760]
    assert pulses[-2:] == [220, -8500]
    for length in (64, 65, 66):
        assert list(decode_timings(pulses[:length])) == [first]
    assert list(decode_timings([*pulses[:65], -3000])) == [first]
    assert list(decode_timings(pulses + encode_timings(second))) == [first, second]
    assert list(decode_timings([152, -3500, *pulses])) == [first]
    for bad in (
        pulses[:63],
        pulses[2:],
        [-120, *pulses],
        [-220, *pulses[1:]],
        [*pulses[:17], -3500, *pulses[18:]],
        [*pulses[:64], 600, -3000],
        encode_timings(first ^ 1),
    ):
        assert list(decode_timings(bad)) == []
