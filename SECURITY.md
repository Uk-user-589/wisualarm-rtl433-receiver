# Security, privacy and responsible use

The project is experimental and receive-only. A matching RF window is not an authenticated message. Do not use this receiver to turn alarms on/off, suppress emergency notifications, diagnose alarm health, or infer an all-clear. Use independently functioning alarms and manufacturer instructions.

## Transport

The normal service uses Eclipse Paho MQTT with Python SSL, a dedicated CA bundle, certificate verification, hostname/IP identity checking and a minimum TLS version of 1.2. No insecure switch is provided. The pinned upstream native MQTT implementation has a hostname verification gap: **do not use native rtl_433 MQTT output for this project**. Native rtl_433 is included for local/offline diagnostics. The bridge uses only JSON/log output and never passes broker credentials to that binary. Messages are not cryptographically authenticated at the RF layer; MQTT TLS does not fix this.

Use a dedicated low-privilege broker account and restrict its topic permissions. Avoid publishing sensitive raw RF bytes. Use an instance-specific unique topic and client ID. MQTT credentials are read from a read-only file, not Docker environment or command-line parameters. Keep host directories restricted. A container with access to a credential can read it, so Docker hardening is not a substitute for host security.

## Privacy

Do not commit household fingerprints, raw IQ, window inventories, alarm labels, internal network details, logs containing private evidence, private keys, passwords, or backups. The project has ignore rules but they are not a secret scanner. Review each commit, build context and any history before publishing. The public example profile is illustrative only.

Report security issues privately to the repository maintainer using GitHub's private vulnerability reporting if enabled. Do not post home-specific evidence or broker credentials in an issue.
