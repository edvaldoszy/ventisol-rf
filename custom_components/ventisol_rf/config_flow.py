"""Manual configuration and proxy reassignment."""

import re
from collections.abc import Callable

import probatio
from homeassistant import config_entries
from homeassistant.components import radio_frequency as rf
from homeassistant.const import CONF_ADDRESS, CONF_MODEL, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_RECEIVER, CONF_TRANSMITTER, DOMAIN, MODEL
from .protocols.rf32_vb import FREQUENCY


def _compatible(
    hass: HomeAssistant,
    discover: Callable[[HomeAssistant, int, rf.ModulationType], list[str]],
) -> list[str]:
    try:
        return discover(hass, FREQUENCY, rf.ModulationType.OOK)
    except HomeAssistantError:
        return []


class VentisolConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up an Aires Inverter version B fan."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Collect fan identity and RF entities."""
        return await self._async_form("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        """Replace RF entities while retaining the fan identity."""
        return await self._async_form("reconfigure", user_input)

    async def _async_form(self, step: str, user_input):
        transmitters = _compatible(self.hass, rf.async_get_transmitters)
        receivers = _compatible(self.hass, rf.async_get_receivers)
        if not transmitters:
            return self.async_abort(reason="no_transmitters")
        if not receivers:
            return self.async_abort(reason="no_receivers")

        entry = self._get_reconfigure_entry() if step == "reconfigure" else None
        registry = er.async_get(self.hass)
        errors: dict[str, str] = {}
        if user_input is not None:
            tx = user_input[CONF_TRANSMITTER]
            rx = user_input.get(CONF_RECEIVER)
            if tx not in transmitters:
                errors[CONF_TRANSMITTER] = "invalid_transmitter"
            if rx not in receivers:
                errors[CONF_RECEIVER] = "invalid_receiver"
            if entry is None:
                address = re.fullmatch(
                    r"(?:0[xX])?([0-9a-fA-F]{1,5})", user_input[CONF_ADDRESS].strip()
                )
                if address is None:
                    errors[CONF_ADDRESS] = "invalid_address"
                if not user_input[CONF_NAME].strip():
                    errors[CONF_NAME] = "invalid_name"
            if not errors:
                links = {}
                for key, entity_id in ((CONF_TRANSMITTER, tx), (CONF_RECEIVER, rx)):
                    registered = registry.async_get(entity_id) if entity_id else None
                    links[key] = registered.id if registered else entity_id
                if entry is not None:
                    return self.async_update_reload_and_abort(entry, data_updates=links)
                prefix = int(address[1], 16)
                await self.async_set_unique_id(f"{MODEL}:{prefix:05X}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip(),
                    data={CONF_MODEL: MODEL, CONF_ADDRESS: prefix, **links},
                )

        fields = {}
        if entry is None:
            fields.update(
                {
                    probatio.Required(CONF_MODEL, default=MODEL): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=MODEL, label="Aires Inverter (B)"
                                )
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    probatio.Required(CONF_NAME): str,
                    probatio.Required(CONF_ADDRESS): str,
                }
            )
        fields[probatio.Required(CONF_TRANSMITTER)] = EntitySelector(
            EntitySelectorConfig(include_entities=transmitters)
        )
        fields[probatio.Required(CONF_RECEIVER)] = EntitySelector(
            EntitySelectorConfig(include_entities=receivers)
        )
        suggested = user_input
        if suggested is None and entry is not None:
            suggested = {}
            for key, choices in (
                (CONF_TRANSMITTER, transmitters),
                (CONF_RECEIVER, receivers),
            ):
                stored = entry.data.get(key)
                registered = registry.async_get(stored) if stored else None
                if (
                    current := registered.entity_id if registered else stored
                ) in choices:
                    suggested[key] = current
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(fields), suggested
            ),
            errors=errors,
        )
