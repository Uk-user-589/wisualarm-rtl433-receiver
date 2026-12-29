# WisuAlarm rtl_433 Receiver

Receive wireless activity from interconnected WisuAlarm smoke alarms using an RTL-SDR USB receiver, and display recognised signals in Home Assistant via MQTT.

**Tested setup:** 3 × interconnected WisuAlarm Smoke Alarm WiFi units (model **S05-R8-B**). The receiver observes inter-alarm RF activity, not Wi-Fi traffic. Analysed and heavily assisted with the help of AI. I am not an RF expert and this is my first project in the space.

[Releases](https://github.com/Uk-user-589/wisualarm-rtl433-receiver/releases) · [Installation](docs/INSTALL.md) · [Signal findings](docs/SIGNAL_FINDINGS.md) · [Contribute](#help-improve-this-project)

**Important:** This is a receive-only experimental observer, not a certified fire warning system. It cannot reliably distinguish smoke from a manual test or determine whether an alarm is safe, healthy or cleared. Keep your physical alarms working independently.

<p align="center">
  <img src="docs/images/mqtt-integration.webp" alt="Home Assistant MQTT receiver device, sensors and diagnostics" width="750">
</p>

*Home Assistant MQTT integration showing historically observed RF activity, grouped observations and receiver diagnostics.*

## What can it do?

- Recognise RF patterns observed during interconnected alarm sounding, manual tests, sensor-triggered sounding and some pairing activities.
- Present human-readable descriptions of historically observed signals and group repeated RF observations.
- Automatically discover diagnostic entities in Home Assistant.
- Run in Docker with encrypted, authenticated MQTT and low-noise logging.

## How it works

```mermaid
flowchart LR
    A[Interconnected alarms] -. RF reception .-> B[RTL-SDR USB]
    B --> C[rtl_433 observer]
    C --> D[MQTT broker]
    D --> E[Home Assistant]
```

No RF transmission or alarm control is performed.

## What we have found

| Observed activity | Result |
|---|---|
| Interconnected alarms sounding | Recognised RF activity |
| Manual test | Recognised RF activity; isolated short press did not match |
| Sensor-triggered sounding | Recognised RF activity; not distinguishable reliably from test activity |
| Pairing | Partial recognition |
| Pairing exit | Tentative association; some bursts missed |
| Reconnection | Tentative association |
| Button hold | Recognised in some test contexts |
| Periodic alarm heartbeat | Not identified |
| Silence / all-clear | Not established |
| Low battery / fault | Not established |
| Individual alarm identity | Not established |

These are observations from one installation, not decoded alarm commands. The [full signal findings](docs/SIGNAL_FINDINGS.md) describe all ten historical pattern categories, confidence, RF characteristics and replay results.

### Is there an alarm heartbeat?

So far, no periodic RF heartbeat has been identified as originating from these alarms. Approximately 15 minutes 31 seconds of disconnected-alarm background monitoring and a further 12 minutes of operational idle monitoring produced no matching WisuAlarm windows. Periodic RF activity roughly every 120 seconds was observed but not attributed to the alarms. This is an open research question, not proof that no heartbeat exists.

The receiver's own 15-second software statistics are separate from any possible alarm heartbeat.

### Testing highlights

| Historical local result | Observations |
|---|---:|
| Physical interconnected alarms tested | 3 |
| Recognised pattern categories | 10 |
| Accepted reference windows across historical captures | 1,734 |
| Live interconnected test | 78 |
| Portable offline regression across two active recordings | 191 |
| Matching windows in recorded idle controls (~27 minutes) | 0 |

These are retrospective observations, not independent detection-accuracy measurements. See [validation and remaining gates](docs/VALIDATION.md).

## Home Assistant and example output

With the original reference numbering enabled, a grouped log might look like:

```text
[INFO] 78 RF windows: Alarm/test-associated activity (unverified); 8.100s; quiet_gap
```

Illustrative output based on historical activity; not a current log.

<p align="center">
  <img src="docs/images/rf-activity-history.webp" alt="Historical RF activity summary showing 78 recognised RF windows" width="550">
</p>

*Historical interconnected alarm test showing a group of 78 recognised RF windows, classified as alarm/test-associated activity (unverified).*

| Example dashboard entity | Example value |
|---|---|
| MQTT Connectivity | Connected |
| Receiver Statistics Fresh | On |
| Last RF Signal Description | Alarm/test-associated activity (inferred) |
| Last RF Activity Group Size | 78 |
| Integrity Status | Unverified |

The table contains illustrative dashboard values; the screenshots above are historical examples from the original installation. A stable software-health sensor avoids recording a new timestamp every 15 seconds by default. Individual JSON observations remain available for diagnostics. See the [Home Assistant guide](docs/HOME_ASSISTANT.md), [dashboard example](examples/home-assistant/dashboard.yaml) and [diagnostic notification example](examples/home-assistant/activity-automation.yaml).

## Getting started

**Tested hardware:** WisuAlarm S05-R8-B, RTL2832U/R820T2 USB SDR, Linux Docker on Unraid, MQTT and Home Assistant. Other hardware and alarm groups are not yet independently validated.

You need a dedicated RTL-SDR, a Linux Docker host, a TLS-enabled MQTT broker and a validated local recognition profile. Home Assistant is optional.

### Already have a compatible profile?

Follow the [installation guide](docs/INSTALL.md) to prepare USB permissions, your private profile, CA certificate and MQTT password. Copy [.env.example](.env.example) to .env and configure your receiver. From the prepared checkout:

```sh
docker compose build
docker compose up -d --no-build
docker compose logs -f receiver
```

Complete the offline checks in the installation guide before starting the receiver. Stop any other process using the same SDR first.

### New to this project?

Start with [local profile provisioning](PROFILE.md). The supplied tools help compare separate test-button and idle recordings and identify recurring candidate windows. A private profile must be reviewed and validated before use; no universal decoder or ready-made household profile is supplied. New profiles are unclassified by default. The optional historical descriptions apply only to the original numbering scheme.

See [installation and rollback](docs/INSTALL.md) for the complete walkthrough.

## Help improve this project

Owners of these alarms, SDR enthusiasts, Home Assistant users and developers are welcome to contribute. Even a report that the receiver does **not** recognise your alarms is useful. [Open an issue](https://github.com/Uk-user-589/wisualarm-rtl433-receiver/issues/new/choose) to report compatibility, contribute RF research or ask for help.

We would particularly welcome independent compatibility reports, evidence of periodic idle transmissions, better understanding of pairing and test patterns, protocol integrity research, installation improvements and documentation corrections.

See [contribution guidance](CONTRIBUTING.md) for what to include and how to protect private RF data. Use the manufacturer's normal test function only; do not disconnect, re-pair or deliberately expose alarms to smoke or aerosol for this project.

## Documentation

| Guide | What you will find |
|---|---|
| [Installation](docs/INSTALL.md) | Docker, USB, TLS, configuration, upgrades and rollback |
| [Recognition profiles](PROFILE.md) | Local capture, candidate comparison and profile creation |
| [Signal findings](docs/SIGNAL_FINDINGS.md) | Ten patterns, heartbeat investigation and RF evidence |
| [Home Assistant](docs/HOME_ASSISTANT.md) | Discovery, MQTT messages and dashboard examples |
| [Validation](docs/VALIDATION.md) | Build, source checksums, tests and replay |
| [Security](SECURITY.md) | Security and privacy considerations |
| [Contributing](CONTRIBUTING.md) | Compatibility reports and research contributions |

## Repository structure

| File or directory | Purpose |
|---|---|
| [.github/workflows/](.github/workflows/) | Automated build, validation and release checksums |
| [.github/ISSUE_TEMPLATE/](.github/ISSUE_TEMPLATE/) | Issue templates for contributors |
| [docs/](docs/) | Installation guides and RF findings |
| [examples/home-assistant/](examples/home-assistant/) | Home Assistant integration examples |
| [receiver/](receiver/) | MQTT bridge and profile handling |
| [scripts/](scripts/) | Build and RF analysis tools |
| [src/](src/) | WisuAlarm RF recognition code |
| [tests/](tests/) | Automated regression tests |
| [upstream/](upstream/) | Pinned rtl_433 source |
| [.dockerignore](.dockerignore) | Docker build exclusions |
| [.env.example](.env.example) | Example receiver configuration |
| [.gitignore](.gitignore) | Git exclusions |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution guidelines |
| [Dockerfile](Dockerfile) | Receiver container build |
| [LICENSE](LICENSE) | GPLv2 licence |
| [PROFILE.md](PROFILE.md) | RF recognition profile guide |
| [README.md](README.md) | Project overview |
| [SECURITY.md](SECURITY.md) | Security and privacy guidance |
| [SOURCE.sha256](SOURCE.sha256) | Source integrity checksums |
| [compose.yaml](compose.yaml) | Docker Compose deployment |

## Credits and license

Built on [rtl_433](https://github.com/merbanan/rtl_433). Bundled upstream source retains its original license and notices; new code and documentation are GPL-2.0-or-later. See [LICENSE](LICENSE). No private household profiles, raw recordings or credentials are distributed.
