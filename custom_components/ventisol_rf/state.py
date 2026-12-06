"""Pure inferred state for the Ventisol fan protocol."""

from dataclasses import dataclass, field
from typing import Literal

from .protocols.rf32_vb import SPEEDS, Command

StateField = Literal["percentage", "current_direction"]

STATE_UPDATES: dict[Command, tuple[StateField, int | str]] = {
    Command.OFF: ("percentage", 0),
    **{
        command: (
            "percentage",
            round((index + 1) * 100 / len(SPEEDS)),
        )
        for index, command in enumerate(SPEEDS)
    },
    Command.FORWARD: ("current_direction", "forward"),
    Command.REVERSE: ("current_direction", "reverse"),
}


@dataclass
class FanState:
    """Track power, direction, last speed, and per-field revisions."""

    percentage: int = 0
    current_direction: str = "forward"
    last_speed: Command = SPEEDS[0]
    _revisions: dict[StateField, int] = field(
        default_factory=lambda: {"percentage": 0, "current_direction": 0}
    )

    def apply(self, command: Command) -> StateField:
        """Apply an observed state command and return the changed field."""
        try:
            attribute, value = STATE_UPDATES[command]
        except KeyError as err:
            raise ValueError(f"{command!r} does not update fan state") from err
        setattr(self, attribute, value)
        if command in SPEEDS:
            self.last_speed = command
        self._revisions[attribute] += 1
        return attribute

    def revision(self, attribute: StateField) -> int:
        """Return the version of one state field."""
        return self._revisions[attribute]
