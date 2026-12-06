# ESPHome RF proxy

For the initial setup, this project provides an ESPHome reference proxy for an ESP32 DevKit V1 and CC1101. The complete configuration is in [`rf-proxy.yaml`](rf-proxy.yaml). It defines the node, Wi-Fi/API/OTA settings, radio hardware and Home Assistant RF entities without packages or `!include` files.

Add `wifi_ssid`, `wifi_password` and a unique `api_encryption_key` to the ESPHome secrets store. From the repository root, validate and compile the configuration:

```sh
esphome config esphome/rf-proxy.yaml
esphome compile esphome/rf-proxy.yaml
```

OTA uses encryption with the same key as the native API. When updating an existing node, keep its current API encryption key unchanged so Home Assistant can continue connecting to it.

The pin map is for the reference ESP32 DevKit V1 + CC1101 dual-pin wiring: SPI CLK/MISO/MOSI use GPIO18/19/23, CS uses GPIO27, CC1101 GDO0 (TX) uses GPIO25 and GDO2 (RX) uses GPIO26. These are available general-purpose pins on the ESP32 DevKitC-1/`esp32dev` layout, and none are the ESP32 boot-strapping pins. Keep these explicit pins for this board and wire the CC1101 to match; for another board or a shared ESP32, change the assignments to match its pinout and avoid pins already used by other components. See the [ESPHome CC1101 wiring guide](https://esphome.io/components/cc1101/), [ESPHome SPI pin guidance](https://esphome.io/components/spi/) and [Espressif ESP32 GPIO reference](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/gpio.html).

The frequency on the Home Assistant RF entities is metadata. The CC1101 frequency is configured separately in this file, and the transmitter switches the radio between TX and RX.

## Migration and rollback

1. Save the current YAML and firmware, and back up Home Assistant.
2. For a dedicated proxy, configure the three secrets, run the validation and compile commands above, then install the resulting firmware. This file is a complete node configuration. If the ESP32 also runs other components, merge their settings into this same YAML and resolve any duplicate IDs or GPIO assignments; do not add another package or include.
3. Confirm that both RF entities appear, then run the [bench checks](../docs/compatibility.md#bench-checklist). After validation, move dashboards and automations to the new fan entity and timer buttons. The legacy three levels corresponded to RF speeds 2, 4 and 6.
4. To roll back, disable the Ventisol RF config entry, restore the legacy automation and dashboard references, and reinstall the saved ESPHome configuration or firmware.

## Other RF hardware

The Ventisol RF integration does not require ESPHome. It can use other RF transmitters and receivers that Home Assistant exposes as compatible radio frequency entities. Select those entities when setting up the integration. The receiver is needed to keep the fan state synchronized with commands from its physical remote.

If you use another ESPHome board or RF module, adapt the reference configuration to match its hardware and wiring. If you use a different RF proxy, follow that device or integration's setup instructions instead.
