# Home Assistant (optional)

Enable the MQTT integration with a trusted, authenticated broker. The receiver publishes a retained device discovery configuration to `homeassistant/device/wisu_<instance>/config` by default. Discovery is enabled by default; disable with `WISU_DISCOVERY=0` and supply your own entities if desired. Discovery is republished on broker connect and Home Assistant birth. See the official [MQTT integration](https://www.home-assistant.io/integrations/mqtt/) documentation.

| Topic under `wisu/<instance>/v1/` | Payload | QoS / retain |
|---|---|---|
| receiver | online / offline, broker Last Will | 1 / yes |
| events | One recognized RF window with unchanged machine fields, plus description, meaning and summary | 0 / no |
| groups | Proximity-grouped observations, counts by pattern and receiver path, first/last times, elapsed seconds, readable summary and close reason | 0 / no |
| health | Timestamped periodic rtl_433 statistics (every 15 seconds) | 0 / no |

All events and groups have unverified integrity. Grouping uses a 2-second gap and a maximum 30-second span; RF windows are counted, **not deduplicated** or attributed to individual alarms. The two receiver paths may see the same physical transmission. Separate alarms or interference occurring in one interval may be grouped together. A group can contain local observations missed by MQTT; QoS 0 is best effort. No events are intentionally replayed or retained.

Discovery creates:
- MQTT Connectivity (the MQTT bridge connection only)
- Last Observed Pattern; Last Observation Received
- Frame Format; Integrity Status; Receiver Path
- Receiver Statistics Fresh (stable diagnostic binary sensor, expires to unavailable after 45 seconds)
- Last RF Signal Description; Last RF Activity Summary
- Last RF Activity Group Size; Last RF Activity Group

The fresh-statistics sensor receives a stable ON value on each health message,
with no changing timestamp attributes or forced state updates. With an ordinary
Recorder configuration it should record state changes, not 5,760 distinct
heartbeat timestamps each day. The underlying health MQTT packets remain
available. Set `WISU_TIMESTAMP_ENTITY=1` only if you need the original
timestamp entity and accept the additional history. Health expiry is a
software diagnostic, not proof of reception. Existing timestamp entity
migration uses the documented MQTT device-discovery component removal
followed by the complete retained config. After upgrading, check the old
entity is gone; if HA missed the removal, restart/reload MQTT discovery or
disable that old timestamp entity once in its entity settings. No global
Recorder configuration is needed.

The statistics counters are upstream diagnostics; they do not measure matched-tone coverage or physical alarm status. The observation entities may remain unknown until a new observation arrives. If a connected receiver is silent, that does not mean no smoke, danger, or faults. These entities are deliberately not smoke, battery or safety entities.

After deployment visit Settings → Devices & services → MQTT → devices and find your receiver. If you use a different discovery prefix or topic, adjust the examples. Home Assistant chooses actual entity IDs; inspect them in Developer tools before copying YAML.

See `examples/home-assistant/dashboard.yaml` for an optional entities card, and `examples/home-assistant/activity-automation.yaml` for an optional diagnostic persistent notification on a grouped observation. Nothing requires a dashboard or notification to be installed; no alarm-condition automations are generated. The example must not be used as a fire warning.

If replacing a manual device discovery setup, use a new instance/topic during the trial to avoid overwriting historical identities and stale status. After successful validation, remove old discovery only if you no longer need it. To remove this candidate's entities, stop the receiver first, then publish a **zero-length retained payload** to its exact discovery configuration topic (not a wildcard) and clear its receiver retained status. Do not republish an old config with the same ID while the bridge is running.

## Readable messages and logging

Example observation (illustrative, original numbering scheme only):

```json
{
  "time": "2026-01-01T12:00:00.000+00:00",
  "model": "Wisu-S05-R8-B-experimental",
  "observation": "known_window",
  "pattern": 4,
  "frame_format": "short",
  "integrity": "unverified",
  "receiver_path": "matched_tones",
  "description": "Pairing-associated activity",
  "meaning": "inferred",
  "summary": "Pattern 4: Pairing-associated activity (inferred; unverified), short frame via matched_tones"
}
```

The reference preset is opt-in, not a universal codebook. See
[SIGNAL_FINDINGS.md](SIGNAL_FINDINGS.md). The default classifies nothing.
The `summary` field can be displayed in the supplied diagnostic automation.
Do not create a smoke alarm binary sensor from these messages.

Use `WISU_LOG_LEVEL=DEBUG` for individual observations and heartbeat
diagnostics. The default `INFO` prints startup/connection messages and
one line per RF group. `WISU_LOG_FORMAT=json` formats **bridge** log lines as
JSON records with optional structured data; use it with DEBUG for per-window
log consumers. Native rtl_433 startup diagnostics retain their native format.
MQTT payloads remain JSON regardless of log settings.
