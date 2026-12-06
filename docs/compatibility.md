# Compatibility

| Setup | Evidence |
| --- | --- |
| Two Ventisol Aires Inverter units with B remotes | Legacy ESPHome RAW transmission was exercised on two units. Legacy remote captures informed the protocol and decoder. |
| Home Assistant Core 2026.12.0, rf-protocols 4.3.0 | Local integration tests use the Core radio frequency and fan APIs. |
| ESPHome 2026.11.2, ESP32 DevKit V1, CC1101 | Local configuration and firmware build. On-air behavior requires a bench test. |
| Other Ventisol models or remote revisions | Compatibility unknown. |

## Bench checklist

- Connect a test proxy and check for two Home Assistant radio frequency entities. Press a remote button and confirm the RX timestamp and a corresponding entity change. Record signed proxy timings, including the end of each event.
- Send off, all six speeds, both directions and all three timer selections from Home Assistant on each fan. Observe the physical fan and record whether direction or timers affect speed or power. Confirm timer expiration independently.
- Check ten frames per transmission with a separate receiver or logic analyzer, including footer spacing and turnaround from TX to RX.
- Alternate Home Assistant commands with both physical remotes. Exercise simultaneous service calls to the two fans sharing a transmitter and verify addressing.
- Disconnect and reconnect the proxy, restart Home Assistant, and confirm recovery of remote synchronization. Verify that restart does not send an RF command.
