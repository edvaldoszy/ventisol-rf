"""Timer action buttons for Ventisol fans."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import CONF_ADDRESS, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import VentisolConfigEntry
from .const import CONF_TRANSMITTER, DOMAIN
from .protocols.rf32_vb import Command
from .sender import async_send_command
from .timers import TIMER_COMMANDS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VentisolConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create timer buttons for this fan."""
    async_add_entities(
        VentisolTimerButton(entry, key, command)
        for key, command in TIMER_COMMANDS.items()
    )


class VentisolTimerButton(ButtonEntity):
    """Send one timer command without representing it as fan state."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False

    def __init__(self, entry: VentisolConfigEntry, key: str, command: Command) -> None:
        self._address = entry.data[CONF_ADDRESS]
        self._tx = entry.data[CONF_TRANSMITTER]
        self._transmitter = entry.runtime_data
        self._command = command
        self._active = False
        self._unlisten_tx = None
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = key
        self._attr_icon = "mdi:timer-outline"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            manufacturer="Ventisol",
            model="Aires Inverter (B remote)",
            name=entry.title,
        )

    async def async_added_to_hass(self) -> None:
        """Track whether this button can still send commands."""
        await super().async_added_to_hass()
        self._active = True
        self.async_on_remove(self._stop)
        self.async_on_remove(
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._registry_updated
            )
        )
        self._track_transmitter()

    @callback
    def _stop(self) -> None:
        self._active = False
        if self._unlisten_tx:
            self._unlisten_tx()
            self._unlisten_tx = None

    @property
    def available(self) -> bool:
        """Report transmitter availability for this action button."""
        state = self.hass.states.get(self._transmitter_entity_id())
        return self._active and state is not None and state.state != STATE_UNAVAILABLE

    @callback
    def _registry_updated(self, event) -> None:
        """Follow a renamed transmitter entity."""
        self._track_transmitter()

    @callback
    def _track_transmitter(self) -> None:
        """Refresh state when the selected transmitter changes availability."""
        if self._unlisten_tx:
            self._unlisten_tx()
            self._unlisten_tx = None
        entity_id = self._transmitter_entity_id()
        if "." in entity_id:
            self._unlisten_tx = async_track_state_change_event(
                self.hass,
                [entity_id],
                self._transmitter_state_changed,
            )
        self.async_write_ha_state()

    @callback
    def _transmitter_state_changed(self, event) -> None:
        """Write the button state after a proxy availability change."""
        self.async_write_ha_state()

    @callback
    def _transmitter_entity_id(self) -> str:
        """Resolve the selected transmitter's current entity ID."""
        return er.async_resolve_entity_id(er.async_get(self.hass), self._tx) or ""

    async def async_press(self) -> None:
        """Send the selected timer command."""
        await async_send_command(
            self.hass,
            self._transmitter,
            self._transmitter_entity_id(),
            self._address,
            self._command,
            self._context or Context(),
            lambda: self._active,
        )
