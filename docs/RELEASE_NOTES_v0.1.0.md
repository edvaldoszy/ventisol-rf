# Ventisol RF 0.1.0 — Release Notes (Draft)

**Status:** prepared locally; not published.

## What’s included

- Custom integration for Ventisol Aires ceiling fans with Inverter motors, using the RF format inferred from their supplied remotes.
- Fan entity with off, six speeds, and forward/reverse direction controls.
- Three separate buttons for the 1-, 2-, and 4-hour timer commands.
- Optional reception of physical remote commands to keep inferred fan state synchronized.
- ESPHome reference proxy for ESP32 DevKit V1 and CC1101.

## Requirements

Home Assistant Core 2026.12.0 or later. The reference proxy uses ESPHome 2026.11.2. Control requires compatible native RF entities for 433.92 MHz OOK. See the README and ESPHome proxy guide for installation and setup.

## Migration

Replace timer automations that use `fan.set_preset_mode` with `button.press` on the matching timer button. Older scenes can still restore power and speed, but a legacy timer `preset_mode` is not retransmitted. Fan state is inferred and does not confirm the physical effect of an RF transmission.

## Known compatibility and limitations

This release targets the Ventisol Aires setup used to infer the RF format. No A/B remote revisions have been established; Fênix and separately sold remotes are unverified. Wave and Lighting commands have not been captured. Timer buttons send one-shot actions; Home Assistant does not represent an active timer, its expiration, or cancellation. Pairing is not included. See `compatibility.md` for evidence and open questions. Marketplace availability and release publication depend on further preparation and authorization.

## Installation

When published, this section should link to the release artifact. Until then, follow the manual installation instructions in the README. This draft is not a downloadable release.
