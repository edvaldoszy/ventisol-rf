"""RF timer commands exposed as stateless buttons."""

from .protocols.rf32_vb import Command

TIMER_COMMANDS = {
    "timer_1h": Command.TIMER_1H,
    "timer_2h": Command.TIMER_2H,
    "timer_4h": Command.TIMER_4H,
}
