# Ventisol Aires 32-bit OOK format

This format was inferred from captures of the remote supplied with a Ventisol Aires ceiling fan with an Inverter motor. The captures do not establish a separate A/B remote revision or compatibility with other models. The nominal carrier is 433.92 MHz OOK. Data is sent MSB first.

| Bits | Field |
| --- | --- |
| 31–12 | 20-bit address prefix, displayed with five hexadecimal digits |
| 11–7 | 5-bit command |
| 6–4 | 3-bit counter |
| 3–0 | 4-bit checksum |

The XOR of all eight nibbles is `0xA`. A valid checksum alone provides weak evidence, so the integration also requires valid timings, the configured address and a known command. Every local action takes one counter value modulo eight. Frames inside its burst use the same counter. Received frames can arrive in any counter order.

| Command | Hex | Command | Hex |
| --- | --- | --- | --- |
| Off | 16 | Forward | 04 |
| Speed 1 | 10 | Reverse | 11 |
| Speed 2 | 12 | Timer 1 hour | 02 |
| Speed 3 | 1C | Timer 2 hours | 09 |
| Speed 4 | 0A | Timer 4 hours | 19 |
| Speed 5 | 0F | | |
| Speed 6 | 0C | | |

| Symbol | Mark in µs | Space in µs |
| --- | ---: | ---: |
| 0 | 220 | 760 |
| 1 | 700 | 280 |
| Footer | 220 | 8500 |

A nominal frame occupies 40,080 µs. Core 2026.12.0 uses `rf-protocols==4.3.0`. Its `OOKCommand.repeat_count` counts additional repeats. The ESPHome platform adds one and the proxy uses that total with zero extra wait. The integration requests nine additional repeats for a ten-frame burst.

The RF decoder accepts 64 timing values at an event boundary, a trailing short footer mark, and full frames separated by negative idle gaps. Its experimental windows require 140–360 µs short pulses, 590–900 µs long pulses, a combined 840–1130 µs period and a long pulse at least twice the short pulse. A reported incompatible frequency or modulation filters the whole event. The ESPHome Core platform currently omits frequency on received events, so the configured receiver's frequency supplies that context.

Home Assistant stores TX and RX by registry ID where available. TX calls are serialized by transmitter and paced at the nominal burst duration because the ESPHome call returns without waiting for RF completion. RX deduplicates identical words for 350 ms since their most recent reception. A newer RX command for the same state field takes precedence over a pending TX call. The fan entity tracks inferred power and direction, but not an active timer. Timer commands are separate button actions. Old scene payloads that still contain a timer preset are accepted for restoring power or speed, but that legacy timer value is ignored.

- [Home Assistant 2026.12.0 ESPHome RF platform](https://github.com/home-assistant/core/blob/2026.12.0/homeassistant/components/esphome/radio_frequency.py)
- [ESPHome 2026.11.2 proxy send and receive implementation](https://github.com/esphome/esphome/blob/2026.11.2/esphome/components/ir_rf_base/ir_rf_base.cpp)
