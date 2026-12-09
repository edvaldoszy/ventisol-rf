# Compatibility

| Setup | Evidence |
| --- | --- |
| Two Ventisol Aires units with their supplied remotes | Legacy ESPHome RAW transmission was exercised on two units. Captures from the supplied remotes informed the protocol and decoder. No A/B remote revisions have been established. |
| Home Assistant Core 2026.12.0, rf-protocols 4.3.0 | Local integration tests use the Core radio frequency and fan APIs. |
| ESPHome 2026.11.2, ESP32 DevKit V1, CC1101 | Local configuration and firmware build succeeded. The owner installed the proxy and confirmed that its RF entities appeared and worked in Home Assistant. Individual fan commands have not yet been recorded as verified with this integration. |
| Ventisol Fênix, other Ventisol models, or separately sold remotes | Compatibility unknown; not physically validated. |

## Bench checklist

- Connect a test proxy and check for two Home Assistant radio frequency entities. Press a remote button and confirm the RX timestamp and a corresponding entity change. Record signed proxy timings, including the end of each event.
- Send off, all six speeds and both directions from the fan entity. Press each of the three timer buttons. Confirm timer actions leave the inferred power, speed and direction unchanged, observe physical behavior, and record whether timer expiration occurs as expected.
- Restore a scene containing an older `preset_mode` timer value and confirm it restores fan power/speed without sending a timer command. Migrate timer automations to the matching `button.press` action.
- Check ten frames per transmission with a separate receiver or logic analyzer, including footer spacing and turnaround from TX to RX.
- Alternate Home Assistant commands with both physical remotes. Exercise simultaneous service calls to the two fans sharing a transmitter and verify addressing.
- Disconnect and reconnect the proxy, restart Home Assistant, and confirm recovery of remote synchronization. Verify that restart does not send an RF command.
