# Ventisol RF

A Home Assistant custom integration for paired Ventisol Aires Inverter fans with version B remotes. It uses Home Assistant's native 433.92 MHz OOK radio frequency entities. The reference radio is an ESP32 DevKit V1 with a CC1101 running the ESPHome IR/RF Proxy.

## Install and configure

1. Use Home Assistant Core 2026.12.0 or later. The reference ESPHome version is 2026.11.2. Set up the proxy using the [ESPHome instructions](#esphome-proxy).
2. Copy `custom_components/ventisol_rf` into the Home Assistant configuration directory under `custom_components/`. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → Ventisol RF**. Select **Aires Inverter (B)**, name the fan and enter its paired remote's hexadecimal address. For example, the synthetic address `01234` is a five-digit address. See [Finding the remote address](#finding-the-remote-address) to find yours.
4. Select a compatible transmitter and receiver. The receiver is required to keep the entity synchronized with commands from the physical remote. Repeat for every fan. Fans can share the same proxy. Within one Home Assistant instance, each configured address must be unique. Use **Reconfigure** to change the proxy and keep the same fan entity.

At startup, the entity assumes the fan is off, with forward direction and no timer selected. It sends no RF command at startup, and this assumed state may differ from the physical fan. After startup, it updates displayed power, speed and direction when Home Assistant sends a command successfully or when the receiver detects a matching command from the paired physical remote. Timer commands do not create fan state. `rf_sync` reports whether the receiver subscription is active or unavailable. A receiver outage leaves transmitter control available. The fan does not send state confirmations, so Home Assistant reports the last assumed state.

The fan exposes six speeds, off, forward and reverse. Three separate buttons send the 1-, 2- and 4-hour timer commands. They are one-shot actions: Home Assistant does not show a timer as active, report its expiration, or cancel it. Sending a timer does not change the fan's displayed power, speed or direction. Turn on without a percentage uses the most recently observed speed or starts at speed 1. Lighting and pairing are outside this version.

Automations that used `fan.set_preset_mode` for a timer should use `button.press` on the matching timer button instead. The fan no longer tracks an active timer. Older scene snapshots that contain a timer preset still restore the fan speed or power, but the legacy timer value is ignored and not retransmitted.

## Finding the remote address

To find an address, record a known button such as Off from the paired remote. The legacy ESPHome `remote_receiver` can use `dump: rc_switch` to provide 32-bit binary words. Convert one to eight hexadecimal digits, preserving leading zeros. The first five digits are the address. Press the button several times and confirm that the prefix stays the same and the counter varies. With two fans, capture each remote separately.

## ESPHome proxy

For a dedicated ESP32 DevKit V1 and CC1101, use the single complete configuration in [esphome/rf-proxy.yaml](esphome/rf-proxy.yaml). It defines the node, Wi-Fi/API/OTA settings, radio hardware and Home Assistant RF entities; it does not use ESPHome packages or `!include`. Add `wifi_ssid`, `wifi_password` and a unique `api_encryption_key` to the ESPHome secrets store, then validate and compile the file:

```sh
esphome config esphome/rf-proxy.yaml
esphome compile esphome/rf-proxy.yaml
```

OTA uses encryption with the same key as the native API. When updating an existing node, keep its current API encryption key unchanged so Home Assistant can continue connecting to it.

The pin map is for the reference ESP32 DevKit V1 + CC1101 dual-pin wiring: SPI CLK/MISO/MOSI use GPIO18/19/23, CS uses GPIO27, CC1101 GDO0 (TX) uses GPIO25 and GDO2 (RX) uses GPIO26. These are available general-purpose pins on the ESP32 DevKitC-1/`esp32dev` layout, and none are the ESP32 boot-strapping pins. Keep these explicit pins for this board and wire the CC1101 to match; for another board or a shared ESP32, change the assignments to match its pinout and avoid pins already used by other components. See the [ESPHome CC1101 wiring guide](https://esphome.io/components/cc1101/), [ESPHome SPI pin guidance](https://esphome.io/components/spi/) and [Espressif ESP32 GPIO reference](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/gpio.html).

The frequency on the Home Assistant RF entities is metadata. The CC1101 frequency is configured separately in this file, and the transmitter switches the radio between TX and RX.

### Migration and rollback

1. Save the current YAML and firmware, and back up Home Assistant.
2. For a dedicated proxy, configure the three secrets, run the validation and compile commands above, then install the resulting firmware. This file is a complete node configuration. If the ESP32 also runs other components, merge their settings into this same YAML and resolve any duplicate IDs or GPIO assignments; do not add another package or include.
3. Confirm that both RF entities appear, then run the [bench checks](docs/compatibility.md#bench-checklist). After validation, move dashboards and automations to the new fan entity and timer buttons. The legacy three levels corresponded to RF speeds 2, 4 and 6.
4. To roll back, disable the Ventisol RF config entry, restore the legacy automation and dashboard references, and reinstall the saved ESPHome configuration or firmware.

See [compatibility and bench status](docs/compatibility.md), [protocol details](docs/protocol-rf32-vb.md), and [contributing](CONTRIBUTING.md).
