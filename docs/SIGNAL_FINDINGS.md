# Observed signals and their interpretation

This is an empirical RF observer for the WisuAlarm S05-R8-B, not a decoded
or authenticated alarm protocol. The numbers below were assigned to exact
recognition windows in the original private profile. **They are not on-air
alarm codes and cannot be assumed to mean the same thing in a different
profile.** The only verified assertion made by a match is that a locally
configured window matched. No unit identity, smoke state, battery state,
silence, alarm clearance, checksum or RF authentication has been established.

## Reference labels (optional)

For an installation using the original numbering scheme, set
`WISU_SIGNAL_LABELS=reference-v1`. Otherwise leave the default
`unclassified`. The preset publishes context descriptions only; it never
publishes an alarm state. Confidence below refers to the action association,
not a decoded command or the probability of detecting an emergency.

| Pattern | Format observed | Display description | Evidence and confidence |
|---|---|---|---|
| 1 | Short | Sensor-test-associated activity | 166 reference windows in one historical sensor experiment; low, not independently repeated. |
| 2 | Short / extended | Mixed-control activity (meaning unknown) | Two windows in one mixed-control recording; insufficient evidence. |
| 3 | Short | Alarm/test-associated activity | Repeated during supervised hold/test actions and interconnected sounding; moderate for this context, not specifically smoke. |
| 4 | Short / extended | Pairing-associated activity | Four live matching windows around a reported pairing exercise, and earlier pairing-entry-associated bursts; moderate/low, incomplete detection and imperfect action timing. |
| 5 | Short | Alarm/test-associated activity | Repeated alongside pattern 3 in controls, also during a sensor experiment; moderate for association with sounding/test activity, not specific to a cause. |
| 6 | Short | Mixed-control activity (meaning unknown) | Three windows in one mixed-control recording; insufficient evidence. |
| 7 | Short / extended | Hold-test/mixed-control activity | Seen in hold and mixed-control recordings; low, cannot identify a specific action or transition. |
| 8 | Short | Reconnect-associated activity | Thirteen windows in one reconnect recording; low, not a proven join/online command. |
| 9 | Short | Pairing-exit-associated activity | Earlier pairing-exit-associated group was missed by both formats; observed in other mixed-control recordings; low, not a unique pairing-exit signal. |
| 10 | Short / extended | Sensor-test-associated activity | Four reference windows in one historical sensor experiment; low, not verified smoke detection. |

The reference preset uses the wording in the table. All messages retain
`integrity: unverified`. `meaning: inferred` means the label describes
an observed context only; `unknown` means the association is insufficient
or the local pattern is not covered by the preset. No binary alarm state
or emergency automation is created.

## Retrospective capture results

These are **historical one-installation** results using the conventional
receiver and the original reference comparator, not a prospective detection
rate. Each row gives accepted reference windows and one-to-one matches for
signed 16-bit IQ (CS16) and the same recordings converted to unsigned 8-bit
IQ (CU8). Repetitions are RF windows, not distinct alarm incidents.

| Pattern | Reference | CS16 matched | Converted CU8 matched |
|---|---:|---:|---:|
| 1 | 166 | 151 | 150 |
| 2 | 2 | 2 | 2 |
| 3 | 720 | 712 | 711 |
| 4 | 16 | 11 | 11 |
| 5 | 768 | 757 | 753 |
| 6 | 3 | 3 | 3 |
| 7 | 24 | 20 | 19 |
| 8 | 13 | 13 | 13 |
| 9 | 18 | 15 | 15 |
| 10 | 4 | 3 | 3 |
| **Total** | **1734** | **1687** | **1680** |

The reference set and receiver were developed from related data: these
figures must not be interpreted as held-out accuracy, sensitivity,
specificity or false-alarm probability. The common 3/5 patterns dominate
the dataset. Two pairing-associated bursts were missed in earlier replay,
and there were ambiguous extra matches and timing differences. The
matching time was package onset, not physical action or delivery time.
No matches were observed during about 27 minutes of distinct recorded idle
controls. A single isolated press also produced no match; receiver silence
does not establish safety.

### Periodic RF heartbeat investigation

The historical background control with alarms disconnected lasted approximately
15 minutes 31 seconds; operational idle monitoring lasted approximately 12
minutes. Neither produced matching WisuAlarm windows. Periodic RF activity
roughly every 120 seconds was observed but not attributed to the alarms.
No alarm heartbeat has been identified. These limited controls cannot rule
out infrequent, different-format or otherwise missed transmissions. The
receiver's 15-second software statistics are not alarm heartbeat messages.

A later native 2.4 MS/s CU8 capture on an Unraid RTL-SDR produced 26 matching
observations through the added matched-tone path where the conventional
path had produced none. The portable build reproduced these 26 and the
165 observations from a CS16 hold-test recording, with zero observations
from a separate idle capture. In a live portable trial an interconnected
test produced 78 matching windows, 40 of pattern 3 and 38 of pattern 5,
grouped by receive time. All three physical alarms reportedly sounded.
A weekly stop/start on the previous local deployment also reconnected.
These are retrospective local checks of earlier software, not verification
of this release on every system. The original captures, profiles and raw
windows are deliberately not redistributed.

## RF characteristics and limits

Observed recordings used a 868.300 MHz tuning center and 2.4 MS/s complex
samples, consistent with nominal ~100 microsecond symbols and two
baseband tone hypotheses around -1.097 and -1.057 MHz in the Native CU8
capture. The conventional path and matched-tone path use the same private
window profile; the signal geometry and orientation are not a generalized
demodulator calibration. The short/extended names refer to 72/80-bit
recognition windows, not a proven full packet layout. The receiver uses
alternating preamble and a candidate sync structure; no validated CRC,
message fields or universal packet format are known. The tuning center
is not proof of the actual transmitted carrier frequency.

## Interpreting messages

- `events`: individual recognized windows, potentially repeated.
- `groups`: clusters using a 2-second quiet gap or 30-second maximum;
  all patterns in a group are observations, not a state transition.
- `health`: recent software statistics, not proof of radio reception.
- `receiver`: broker connection, not alarm availability.

Use the device's prescribed test function and independent fire protection.
Do not intentionally generate smoke/aerosol/fire or re-pair alarms to
validate this integration. If you cannot obtain a reproducible local
profile, do not assume the receiver works for your alarm group.
