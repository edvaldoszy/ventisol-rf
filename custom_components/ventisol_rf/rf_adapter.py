"""Adapt RF32 waveforms to Home Assistant's RF protocol library."""

from rf_protocols.commands.ook import OOKCommand

from .protocols.rf32_vb import FRAME_COUNT, FREQUENCY, encode_timings


def raw_command(word: int) -> OOKCommand:
    """Construct a command with nine repeats after the initial frame."""
    return OOKCommand(
        frequency=FREQUENCY, timings=encode_timings(word), repeat_count=FRAME_COUNT - 1
    )
