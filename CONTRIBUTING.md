# Contributing

Welcome! Independent observations, negative results, documentation fixes and code improvements are all useful. No RF expertise is required to report compatibility.

## Compatibility reports

If you have access to this repository, [open an issue](https://github.com/Uk-user-589/wisualarm-rtl433-receiver/issues/new/choose) describing the alarm model, firmware if known, SDR model, host OS, receiver version, tuning/sample rate/gain, observation context, monitoring duration, expected and actual results. Include sanitised counts or logs, including zero matches. Do not publish addresses, device identifiers, household recognition profiles, raw IQ, credentials or private certificates.

## Research priorities

- Independent alarm-group compatibility.
- Whether any periodic RF heartbeat can be attributed to the alarms during ordinary operation.
- Distinguishing test, sounding, pairing and other contexts without assuming command meanings.
- Packet structure and integrity validation.
- Simpler installation and clearer documentation.

Keep physical protection working. Use only manufacturer-approved normal test functions; do not disconnect or re-pair alarms, generate smoke/aerosol/fire, or transmit RF for this project. Do not treat receiver silence as evidence of safety.

## Code and documentation

Explain the proposed change in an issue or pull request. Preserve existing machine-readable fields and private profile handling. Run the checks in [validation](docs/VALIDATION.md), and describe what was and was not tested. Synthetic fixtures must not contain private household data.

See [signal findings](docs/SIGNAL_FINDINGS.md) and [security](SECURITY.md) before sharing research material. Contributions are subject to the repository license.
