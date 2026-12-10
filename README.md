# Ventisol RF

A Home Assistant custom integration for Ventisol Aires ceiling fans with an Inverter motor. It uses the 32-bit OOK format inferred from the supplied remote and Home Assistant's native 433.92 MHz radio frequency entities. The reference radio is an ESP32 DevKit V1 with a CC1101 running the ESPHome IR/RF Proxy. Compatibility with other Ventisol models and separately sold remotes has not been verified.

Add the repository through the [Home Assistant Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=edvaldoszy&repository=ha-ventisol-rf&category=integration). Until it is included in the default catalog, Home Assistant will ask you to add it as a custom repository. You can also use the manual installation instructions below.

## Install and configure

1. Use Home Assistant Core 2026.12.0 or later. The reference ESPHome version is 2026.11.2. Set up the proxy using the [ESPHome instructions](#esphome-proxy).
2. Copy `custom_components/ventisol_rf` into the Home Assistant configuration directory under `custom_components/`. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → Ventisol RF**. Select **Aires Inverter**, name the fan and enter its paired remote's hexadecimal address. For example, the synthetic address `01234` is a five-digit address. See [Finding the remote address](#finding-the-remote-address) to find yours.
4. Select a compatible transmitter and receiver. The receiver is required to keep the entity synchronized with commands from the physical remote. Repeat for every fan. Fans can share the same proxy. Within one Home Assistant instance, each configured address must be unique. Use **Reconfigure** to change the proxy and keep the same fan entity.

After installing the integration, use the [Home Assistant setup link](https://my.home-assistant.io/redirect/config_flow_start/?domain=ventisol_rf) to open its configuration flow.

At startup, the entity assumes the fan is off, with forward direction and no timer selected. It sends no RF command at startup, and this assumed state may differ from the physical fan. After startup, it updates displayed power, speed and direction when Home Assistant sends a command successfully or when the receiver detects a matching command from the paired physical remote. Timer commands do not create fan state. `rf_sync` reports whether the receiver subscription is active or unavailable. A receiver outage leaves transmitter control available. The fan does not send state confirmations, so Home Assistant reports the last assumed state.

The fan exposes six speeds, off, forward and reverse. Three separate buttons send the 1-, 2- and 4-hour timer commands. They are one-shot actions: Home Assistant does not show a timer as active, report its expiration, or cancel it. Sending a timer does not change the fan's displayed power, speed or direction. Turn on without a percentage uses the most recently observed speed or starts at speed 1. The Wave and Lighting commands have not been captured and are not supported. Pairing is outside this version.

Automations that used `fan.set_preset_mode` for a timer should use `button.press` on the matching timer button instead. The fan no longer tracks an active timer. Older scene snapshots that contain a timer preset still restore the fan speed or power, but the legacy timer value is ignored and not retransmitted.

## Finding the remote address

To find an address, record a known button such as Off from the paired remote. The legacy ESPHome `remote_receiver` can use `dump: rc_switch` to provide 32-bit binary words. Convert one to eight hexadecimal digits, preserving leading zeros. The first five digits are the address. Press the button several times and confirm that the prefix stays the same and the counter varies. With two fans, capture each remote separately.

## ESPHome proxy

For the initial setup, use the [ESPHome proxy guide](esphome/README.md). It covers the reference ESP32/CC1101 configuration and notes alternatives for other compatible RF hardware.

## Troubleshooting and rollback

- If no RF entities appear in setup, confirm that the native RF integration is loaded and the selected entities support 433.92 MHz OOK.
- If physical remote commands do not update the fan, check receiver availability (`rf_sync`), the paired address and complete receiver events. Receiver failure does not necessarily prevent transmitter control.
- If a command call succeeds but the fan does not respond, remember that the integration has no physical transmission confirmation. Check proxy availability, CC1101 wiring, frequency and modulation; compatibility outside the tested Aires setup is unknown.
- Before updating, back up Home Assistant configuration and save the working integration and proxy firmware. If an update regresses, restore the previous `custom_components/ventisol_rf` directory and proxy firmware, then restart Home Assistant. Avoid removing/re-adding the config entry unless needed, to preserve entity IDs.

See [compatibility and bench status](docs/compatibility.md), [protocol details](docs/protocol-rf32-vb.md), [release notes](docs/RELEASE_NOTES_v0.1.0.md), and [contributing](CONTRIBUTING.md).
