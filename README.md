# Ventisol RF

A Home Assistant custom integration for paired Ventisol Aires Inverter fans with version B remotes. It uses Home Assistant's native 433.92 MHz OOK radio frequency entities. The reference radio is an ESP32 DevKit V1 with a CC1101 running the ESPHome IR/RF Proxy.

## Install and configure

1. Use Home Assistant Core 2026.12.0 or later. The reference ESPHome version is 2026.11.2. Set up the proxy using the [ESPHome instructions](#esphome-proxy).
2. Copy `custom_components/ventisol_rf` into the Home Assistant configuration directory under `custom_components/`. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → Ventisol RF**. Select **Aires Inverter (B)**, name the fan and enter its paired remote's hexadecimal address. For example, the synthetic address `01234` is a five-digit address. See [Finding the remote address](#finding-the-remote-address) to find yours.
4. Select a compatible transmitter and receiver. The receiver is required to keep the entity synchronized with commands from the physical remote. Repeat for every fan. Fans can share the same proxy. Within one Home Assistant instance, each configured address must be unique. Use **Reconfigure** to change the proxy and keep the same fan entity.

At startup, the entity assumes the fan is off, with forward direction and no timer selected. It sends no RF command at startup, and this assumed state may differ from the physical fan. After startup, it updates the displayed state when Home Assistant sends a command successfully or when the receiver detects a supported command from the paired physical remote. `rf_sync` reports whether the receiver subscription is active or unavailable. A receiver outage leaves transmitter control available. The fan does not send state confirmations, so Home Assistant reports the last assumed state.

The fan exposes six speeds, off, forward, reverse and 1-, 2- and 4-hour timer selections. Turn on without a percentage uses the most recently observed speed or starts at speed 1. A timer preset records the last selection. The actual expiration, timer cancellation, lighting, and pairing are outside this version. Direction and timer commands leave the inferred power and speed alone.

## Finding the remote address

To find an address, record a known button such as Off from the paired remote. The legacy ESPHome `remote_receiver` can use `dump: rc_switch` to provide 32-bit binary words. Convert one to eight hexadecimal digits, preserving leading zeros. The first five digits are the address. Press the button several times and confirm that the prefix stays the same and the counter varies. With two fans, capture each remote separately.

## ESPHome proxy

For a dedicated ESP32 DevKit V1 and CC1101, copy both files from [esphome/](esphome/) next to the node configuration. Include the hardware package and retain the node's board, network, native API and OTA settings.

```yaml
packages:
  rf_proxy: !include rf-proxy.yaml
```

The reference package uses GPIO18/19/23 for SPI, GPIO27 for chip select, GPIO25 for TX and GPIO26 for RX. Confirm your wiring and avoid duplicate IDs or pin assignments when sharing an ESP32 with other components. The frequency on the entity is metadata. The CC1101 hardware frequency is configured separately and the radio switches between TX and RX.

### Migration and rollback

1. Save the working YAML and its dependencies, preserve a build of the legacy firmware, and back up Home Assistant.
2. For the first migration build, keep the working legacy firmware configuration and add only the entity package below. It reuses the legacy `rf_transmitter` and `rf_receiver` IDs. If your working configuration uses different IDs, edit the references in the entity package. Run `esphome config node.yaml` and `esphome compile node.yaml` before installing it on hardware.

   ```yaml
   packages:
     rf_proxy_entities: !include rf-proxy-entities.yaml
   ```

3. After installing the test firmware, confirm that both RF entities appear. Run the [bench checks](docs/compatibility.md#bench-checklist) while keeping a path back to legacy control. Once validated, move dashboards and automations to the new fan entities. The legacy three levels corresponded to RF speeds 2, 4 and 6. Disable the legacy controls and remove the legacy fan-specific YAML after successful migration. Use the standalone package only if it owns the SPI and remote components.
4. To roll back, disable the Ventisol RF config entries, restore the legacy automation and dashboard references, and restore the saved ESPHome configuration or firmware.

See [compatibility and bench status](docs/compatibility.md), [protocol details](docs/protocol-rf32-vb.md), and [contributing](CONTRIBUTING.md).
