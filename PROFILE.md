# Local RF observation profiles

A profile is a private table mapping an exact 72- or 80-bit empirical window to an opaque positive integer label. FNV-1a is used only as a lookup key. Neither the lookup nor an alternating preamble establishes packet authenticity or integrity. Labels do not encode alarm conditions, individual device IDs, or battery status.

The runtime profile parser accepts canonical ASCII only:

```text
wisu-profile-v1
72 0000000000000001 1
80 0000000000000002 2
```

The example values are illustrative, not actual known RF fingerprints. One entry per line, lower-case 16-digit hexadecimal fingerprint, positive pattern 1–65535, at most 256 rows, final newline required. Duplicate width/fingerprint pairs, malformed or empty profiles fail closed. The receiver reads the file once; restart to change profiles. The bridge refuses to start without a valid file. The raw native decoder without one emits no recognized windows.

## Existing privately maintained table

If you already have a compatible historical C include table, migrate it **locally**; do not upload the include or result:

```sh
mkdir -p local
python3 scripts/profile_tool.py import-legacy /path/to/local/old-profile.inc local/profile.txt
python3 scripts/profile_tool.py validate local/profile.txt
```

The import checks every entry and never overwrites an existing file. If Python is unavailable on your host, the built image includes the same utility (match output directory ownership to UID 65532):

```sh
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=bind,src=/absolute/path/to/old-profile.inc,dst=/input.inc,readonly \
  --mount type=bind,src=/absolute/path/to/private-output,dst=/output \
  --entrypoint /usr/bin/python3 wisu-rtl433:local \
  /opt/wisu/scripts/profile_tool.py import-legacy /input.inc /output/profile.txt
```

## New installation (research workflow)

1. Record several independent idle periods and supervised manufacturer test-button sessions. Record start/stop times and which test control you used; do not generate smoke, aerosol, or fire to test this software. Keep physical protection working. Do not re-pair the alarm group for this project.
2. With all other receiver containers stopped, capture headerless CU8 samples at 2.4 MS/s centered at 868.300 MHz (see [capture command](docs/VALIDATION.md)). Profiles are not automatically generated from RF.
3. On a local Python environment with NumPy installed, inventory candidate windows separately for each capture:

```sh
python3 scripts/collect_windows.py local/test.cu8 local/test-candidates.jsonl
python3 scripts/collect_windows.py local/idle.cu8 local/idle-candidates.jsonl
```

This fixed-tone scan examines approximately 100 μs symbol windows, 12 timing phases, a candidate sync marker and alternating preamble. Its output includes raw candidate bytes and sample offsets; phase matches can overlap and are **not** counts of packets. It assumes the documented sample format, orientation and tone offsets. A candidate may be noise or a substring of a longer candidate. It cannot establish that the RF source is an alarm. Absence of candidates may indicate incompatible settings or no reception.

4. Compare candidate values and time offsets across repetitions and idle captures.
   A local-only helper ranks windows present in two or more separate test inventories
   and absent from the supplied idle inventories. It creates a private CSV, not a profile:

```sh
python3 scripts/compare_windows.py --test local/test1-candidates.jsonl local/test2-candidates.jsonl \
  --idle local/idle-candidates.jsonl --output local/ranked-candidates.csv
```

   Create each inventory as in step 3, with a distinct capture and output filename. Only select consistently observed, independently checked windows. Assign arbitrary labels per exact window (or shared labels for equivalent observations if supported by evidence). Keep labels stable. Manually prepare private `local/windows.txt` with one decimal label, one space, and exactly 18 or 20 hex digits per line. Do not infer a smoke/test/silence command. The historical description preset is only applicable to the original numbering scheme, not new profiles. Then:

```sh
python3 scripts/profile_tool.py from-windows local/windows.txt local/profile.txt
python3 scripts/profile_tool.py validate local/profile.txt
```

5. Replay separate captures with your new profile before live use. If the candidate approach cannot be validated, stop; do not treat a non-matching or silent receiver as safe. Keep your local recordings and profile confidential.

## Receiver mode

The extra receiver is opt-in in native rtl_433 via `WISU_RX_PROFILE=matched-tones-v1` (the bridge selects it by default). It requires CU8 IQ, 2.4 MS/s, center 868.300 MHz, only protocol 402, and no RF level metadata. Unsupported arguments use only the conventional path. The experimental mode compares fixed baseband tones at −1.097 MHz and −1.057 MHz and nominal 100 μs symbols, based on a limited prior dataset. It is not a universal RF calibration. Conventional output omits receiver path; the bridge normalizes it to `legacy`. Matched-tone output uses `matched_tones`. Both paths share the same recognition table; a 1 ms guard within the matched-tone path is not cross-path deduplication.
