"""Ventisol Aires 32-bit OOK format, inferred from supplied remote captures."""

from collections.abc import Iterator, Sequence
from enum import IntEnum
from functools import reduce
from operator import xor
from typing import NamedTuple

FREQUENCY = 433_920_000
FRAME_COUNT = 10
FRAME_DURATION_US = 40_080
MAX_ADDRESS = 0xFFFFF

_ZERO = (220, -760)
_ONE = (700, -280)
_FOOTER = (220, -8500)


class Command(IntEnum):
    """Observed commands."""

    OFF = 0x16
    SPEED_1 = 0x10
    SPEED_2 = 0x12
    SPEED_3 = 0x1C
    SPEED_4 = 0x0A
    SPEED_5 = 0x0F
    SPEED_6 = 0x0C
    FORWARD = 0x04
    REVERSE = 0x11
    TIMER_1H = 0x02
    TIMER_2H = 0x09
    TIMER_4H = 0x19


SPEEDS = (
    Command.SPEED_1,
    Command.SPEED_2,
    Command.SPEED_3,
    Command.SPEED_4,
    Command.SPEED_5,
    Command.SPEED_6,
)


class Frame(NamedTuple):
    """A checksum-valid frame, possibly carrying an unknown command."""

    address: int
    command: int
    counter: int


def encode_frame(address: int, command: int, counter: int) -> int:
    """Pack fields and append the four-bit checksum."""
    if not (0 <= address <= MAX_ADDRESS and 0 <= command <= 31 and 0 <= counter <= 7):
        raise ValueError("RF32 field out of range")
    frame = (address << 12) | (command << 7) | (counter << 4)
    return frame | (_nibble_xor(frame) ^ 0xA)


def _nibble_xor(frame: int) -> int:
    return reduce(xor, ((frame >> shift) & 15 for shift in range(0, 32, 4)), 0)


def decode_frame(frame: int) -> Frame | None:
    """Unpack a 32-bit word when its checksum is valid."""
    if not 0 <= frame <= 0xFFFFFFFF or _nibble_xor(frame) != 0xA:
        return None
    return Frame(frame >> 12, (frame >> 7) & 31, (frame >> 4) & 7)


def encode_timings(frame: int) -> list[int]:
    """Encode one frame including the inter-frame space."""
    if not 0 <= frame <= 0xFFFFFFFF:
        raise ValueError("Expected a 32-bit frame")
    timings = []
    for bit in range(31, -1, -1):
        timings.extend(_ONE if frame & (1 << bit) else _ZERO)
    timings.extend(_FOOTER)
    return timings


def decode_timings(timings: Sequence[int]) -> Iterator[int]:
    """Decode segments bounded by idle spaces or an event boundary."""
    start = 0
    for index, pulse in enumerate(timings):
        if pulse <= -2500:
            # A gap should follow the footer mark, never a data mark.
            if (
                index - start == 65
                and (frame := _decode_segment(timings[start:index])) is not None
            ):
                yield frame
            start = index + 1
    if (frame := _decode_segment(timings[start:])) is not None:
        yield frame


def _decode_segment(pulses: Sequence[int]) -> int | None:
    if len(pulses) not in (64, 65):
        return None
    if len(pulses) == 65 and not 140 <= pulses[-1] <= 360:
        return None
    frame = 0
    for index in range(0, 64, 2):
        mark, space = pulses[index], -pulses[index + 1]
        short, long = sorted((mark, space))
        if not (
            140 <= short <= 360
            and 590 <= long <= 900
            and 840 <= mark + space <= 1130
            and 2 * short <= long
        ):
            return None
        frame = (frame << 1) | (mark > space)
    return frame if decode_frame(frame) is not None else None
