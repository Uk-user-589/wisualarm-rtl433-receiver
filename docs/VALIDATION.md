# Reproducible validation

## Candidate test coverage

Run from the repository root:

```sh
sha256sum -c SOURCE.sha256
python3 scripts/run_tests.py
```

The suite tests canonical local profile import/validation in both Python and C, exact synthetic fingerprint matches in the actual C decoder with a synthetic bitbuffer, negative cases (modified bytes, missing trailer and preamble, absent/invalid profile), an offline synthetic FSK candidate scan (requires NumPy), event allowlisting, discovery schema basics, bounded grouping policies, and real local TLS handshakes (correct DNS and IP SAN pass; incorrect DNS and unrelated CA fail). The decoder harness stubs output; it does not test a full rtl_433 stream. The TLS test exercises the exact Python SSL context factory but not Paho, Mosquitto or the receiver container. The optional real broker test below closes part of that gap.

For a Git checkout, Git tracks the integrity of committed files; SOURCE.sha256 verifies the pinned build inputs. For a published release, verify the named archive against its SHA256SUMS file before extracting. The release-package script archives tracked files only, excluding private local data.

## Native build and offline replay

Docker build runs pinned upstream native build and 33 CTests. For known CU8 recordings use a local profile, the exact capture settings, no hardware, no network, and no credentials. Run this against previously known and holdout data, with no installation-specific assumptions:

```sh
docker run --rm -i --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true --memory 256m --cpus 1 --pids-limit 64 \
  --mount type=bind,src="$(realpath local/profile.txt)",dst=/run/wisu/profile.txt,readonly \
  -e WISU_PROFILE_FILE=/run/wisu/profile.txt -e WISU_RX_PROFILE=matched-tones-v1 \
  --entrypoint /usr/local/bin/rtl_433 wisu-rtl433:local \
  -c /dev/null -R 402 -f 868300000 -s 2400000 \
  -Y hysteresis -Y magest -Y minlevel=-30 -Y minsnr=9 -Y filter=0.2 \
  -M time:rel -F log -F json -r cu8:- < local/test.cu8 > local/test-results.jsonl
```

Record SHA256 of original capture, exact settings and results locally. Compare ordered observations against independent known local baseline (normalize the renamed receiver path). Repeat with idle recordings, separate holdout test-button captures and conventional mode, and compare timing/false matches. For known CS16 WAV captures inspect the actual WAV metadata, extract data correctly, and replay with `-r cs16:-`; the extra tone path is inactive for CS16. Do not blindly strip an arbitrary WAV header. Idle results may legitimately be zero but do not establish detection sensitivity.

To capture a brief supervised test on a host with a free SDR, adapt the exact device and a writable **private** directory owned by UID/GID 65532; do not use the active receiver's USB concurrently:

```sh
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true --memory 256m --cpus 1 --pids-limit 64 \
  --device=/dev/bus/usb/BUS/DEVICE:/dev/bus/usb/BUS/DEVICE:rw \
  --mount type=bind,src="$(realpath local/captures)",dst=/capture \
  --entrypoint /usr/local/bin/rtl_433 wisu-rtl433:local \
  -c /dev/null -d 0 -R 402 -f 868300000 -s 2400000 -g 29.7 \
  -F log -w /capture/test_868300000Hz.cu8 -T 45
```

This can write approximately 216 MB in 45 seconds (2.4 MS/s × 2 bytes). Check disk space first, use a fresh filename on every run and maintain private permissions. Test only via manufacturer-approved test functions.

## Experimental preview validation and remaining gates

- [ ] Full Docker build and upstream CTests on target platform.
- [ ] Offline exact private regression against previous profile, independent holdouts and idle.
- [ ] Authenticated broker connection; reject wrong hostname and CA over the actual MQTT client.
- [ ] Verify retained discovery, online/offline (including abrupt disconnect), non-retained events, grouped activity, and health expiration with actual Home Assistant.
- [ ] Validate only one exact USB node passed through, unchanged runtime hardening, memory/CPU, repeat test-button trials, idle soak, startup, reconnect and USB re-enumeration/recreation.
- [ ] Repeat on an independent installation and compare evidence; characterize missed observations and background matches.
- [ ] Verify licensing/redistribution of upstream bundle, scan current files and history for secrets, review release documentation.

**No supported universal decoder or alarm-state integration until evidence supports it.** Even if every test passes, the project remains supplementary diagnostics, not a safety system.

## Optional authenticated localhost broker test

With Eclipse Paho MQTT 2.x, Mosquitto and mosquitto_passwd installed, the same test runner invocation exercises the actual bridge over TLS with a temporary local authenticated broker. Run as an unprivileged user. It checks discovery, connection and orderly offline messages, events, groups, and rejected DNS identity. Test-generated certificates and credentials are temporary and never production material. The GitHub validation workflow also specifies the full container build; hardware tests still require a real installation.

The runner prints a PASS/FAIL/SKIP report and, in CI, writes it to the
Actions job summary. CI uses `--require-all` so missing optional test
dependencies cannot silently count as full coverage. The suite also checks
opt-in signal descriptions, unchanged machine fields, logging modes, the
stable HA health configuration and migration payloads, and the offline
candidate ranking helper. A real Home Assistant instance is not run by
these tests. See [historical results and open interpretation questions](SIGNAL_FINDINGS.md).

## Source layout and developer setup

The bundled rtl_433 revision is `657f24e8953d914d55368d1de96f4834331cdb07`. Python 3.12+, a C compiler and OpenSSL CLI are needed for local tests; NumPy enables the optional synthetic IQ test and inventory utility. Use `docker build -t wisu-rtl433:local .` for the native build. The `src/` directory contains the native receiver, `receiver/` the MQTT bridge, `scripts/` the build and profile tools, and `tests/` the synthetic and broker tests. See the installation guide for deployment.
