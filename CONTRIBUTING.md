# Contributing

Use Python 3.14.10 for the Home Assistant Core 2026.12.0 test environment.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check custom_components tests
ruff format --check custom_components tests
```

Keep test addresses and signal fixtures synthetic. Add observations to the compatibility matrix with the fan, remote revision, proxy and versions actually tested.

The protocol module uses Python standard library types and is separate from the Home Assistant adapter. Keep timing, address and checksum tests with changes to the protocol. Keep Home Assistant API and entity lifecycle tests with changes to the integration. Timer button tests should verify the RF command and that timer presses do not add timer state to the fan entity. Keep a regression case for old scene data containing `preset_mode`.

Before publishing via GitHub or HACS, confirm that the manifest documentation and issue-tracker URLs point to the created canonical repository, review the bundled content, and run HACS and hassfest validation on the published repository.

## Recording proxy signals

For a proxy capture, subscribe to its receiver using Home Assistant's `radio_frequency.async_subscribe_receiver` in a development session. Record the entire event's signed timings in microseconds, frequency and modulation if reported, proxy and firmware versions, and the button pressed. Record individual presses and repeated presses for off, speeds, direction and timers. Keep event boundaries and trailing timing values.

Review captures before sharing. Remove network identifiers, credentials and unrelated log lines. Share paired addresses only with permission.
