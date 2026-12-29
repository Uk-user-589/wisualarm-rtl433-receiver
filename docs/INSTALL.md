# Install and operate (experimental preview)

Read the limitations in README before deploying. Do not stop or modify your physical alarms. Do not replace an existing receiver until the offline gates in VALIDATION.md pass.

## 1. Clone and prepare the host

On the Linux/Unraid host, install Git, Docker Engine and Docker Compose v2.
Install Python 3.12+ with NumPy in an isolated local environment if you
need to create a new recognition profile. Clone using your authorized
GitHub account/SSH key if the repository is private, or HTTPS when public.

```sh
git clone https://github.com/Uk-user-589/wisualarm-rtl433-receiver.git
cd wisualarm-rtl433-receiver
git rev-parse HEAD
umask 077
mkdir -p local
```

Use the documented release ref when available. If downloading a published release instead of cloning, download the project archive and its SHA256SUMS file from the same release, then run `sha256sum -c SHA256SUMS` before extracting. The checksum covers the named release asset, not GitHub-generated source archives. Use a private location
outside SMB shares for the checkout and local configuration. Commands with
`sudo` assume a non-root Linux administrator; on an Unraid root shell, omit
`sudo`. Do not change permissions recursively on appdata.

## 2. USB and local configuration

Use a supported Linux Docker host with Compose v2. Confirm the intended radio with `lsusb` and `udevadm info --query=property --name=/dev/bus/usb/BUS/DEVICE`. Ensure another process or container is not using it. Map **only** that node with read/write device access. Do not use privileged mode, broad /dev mounts, host networking, or add extra capabilities.

The sample UID/GID is 65532. Have the host administrator grant that group read/write permission on the specific dongle. A persistent udev rule should match the actual vendor, product, serial and physical port; verify ID_PATH before using it. For example (replace the placeholder path and serial):

```text
ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="0bda", ATTR{idProduct}=="2838", ATTR{serial}=="REPLACE_SERIAL", IMPORT{builtin}="path_id"
ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="0bda", ATTR{idProduct}=="2838", ATTR{serial}=="REPLACE_SERIAL", ENV{ID_PATH}=="REPLACE_PATH", GROUP="65532", MODE="0660"
```

Install via your distribution's persistent udev mechanism, reload rules, then verify the exact device on reconnect. Do not match all USB devices or make the node world-writable. If USB bus/device numbers change, stop the existing container, re-identify by physical port and serial, update `.env`, and recreate. A Docker restart alone does not update a stale USB mapping. Set reboot scheduling only after controlled tests; the sample deliberately has no automatic restart to reduce surprising access to a changed USB node. Unraid users can invoke Compose or an equivalent exact-device startup script from their array-start workflow after Docker and udev are ready.

For a first installation without a profile, build the image before running
the capture and local profile workflow (the image build does not require
the profile, broker or SDR):

```sh
sha256sum -c SOURCE.sha256
docker build -t wisu-rtl433:local .
# On the Docker host, create a private capture directory writable by the receiver UID.
sudo install -d -m 0700 -o 65532 -g 65532 local/captures
```

Follow [the capture and replay commands](VALIDATION.md) and
[profile provisioning](../PROFILE.md). Use the actual USB node and
separate filenames for repeated captures, read the resulting files as the
host administrator, and never run an active receiver on the same radio.

Keep local secrets outside the repository (or in ignored `local/`). Create the private profile using PROFILE.md; place your CA certificate and dedicated MQTT password in that directory as files `ca.crt` and `password` (one line). Do not copy a CA private key or broker private key. For a root-administered installation:

```sh
sudo chown root:65532 local
sudo chmod 750 local
sudo chown root:65532 local/profile.txt local/password local/ca.crt
sudo chmod 640 local/profile.txt local/password local/ca.crt
cp .env.example .env
chmod 600 .env
```

Edit .env with the exact device path, local directory, per-receiver instance name, broker host and username. For a new profile leave `WISU_SIGNAL_LABELS=unclassified`.
For the original numbered profile only, use `WISU_SIGNAL_LABELS=reference-v1`
to enable the historical context descriptions. `WISU_TIMESTAMP_ENTITY=0`,
`WISU_LOG_LEVEL=INFO` and `WISU_LOG_FORMAT=text` are the low-noise defaults. The broker hostname/IP **must match** the certificate SAN. Use a new instance ID and topic prefix for a candidate next to an existing integration. Do not run two live processes against one dongle. Compose uses read-only bind mounts and fails on missing files. The example port is 8883. There is no plaintext or insecure hostname option in the bridge.

## 3. Build and validate without hardware or network

```sh
sha256sum -c SOURCE.sha256
docker compose build
docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges:true \
    --entrypoint /usr/local/bin/rtl_433 wisu-rtl433:local -V
```

Check configuration with no device access: adapt absolute paths to your host. Pass only non-secret environment settings using arguments; the password stays in its file.

```sh
docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges:true \
    --env-file .env \
    --mount type=bind,src="$(realpath local/profile.txt)",dst=/run/wisu/profile.txt,readonly \
    --mount type=bind,src="$(realpath local/ca.crt)",dst=/run/wisu/ca.crt,readonly \
    --mount type=bind,src="$(realpath local/password)",dst=/run/wisu/password,readonly \
    wisu-rtl433:local --check
```

This verifies profile and CA readability, not broker connectivity or RF reception. Run offline regression checks before live deployment. Restrict the broker user to writing your instance's receiver/events/groups/health topics and its discovery configuration; allow reading the Home Assistant birth/status topic only if using discovery. Broker ACL syntax and provisioning depend on the broker. Do not give the receiver admin access. Use a trusted LAN and firewall the broker appropriately; credentials are not supplied in the MQTT URL.

## 4. Controlled live trial

Stop only the old RF receiver first, preserving its image, container, settings and backup. Confirm no process is using the selected SDR. Then:

```sh
docker compose up -d --no-build
docker compose ps
docker compose logs --tail 50 receiver
docker compose logs -f receiver
```

Look for the tuned radio, enabled receiver mode and `MQTT connected (TLS peer identity verified)`. Home Assistant MQTT listening should see a retained receiver online message, periodic health packets and new observations during a supervised test-button operation. A Ctrl+C in the log follower does not stop the container.

```sh
docker stats --no-stream "$(docker compose ps -q receiver)"
docker inspect --format 'Running={{.State.Running}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}}' "$(docker compose ps -q receiver)"
```

Watch an idle period, then use the manufacturer's test function and document timestamps. Do not rely on results to assess physical alarm health. If the broker is unavailable the bridge continues local observation logging and drops rather than queues historical activity. It reconnects with bounded backoff. If sample statistics stop for 60 seconds the bridge exits instead of claiming continuing receiver operation. This is not an RF health test.

## 5. Rollback and maintenance

```sh
docker compose stop receiver
```

Confirm it stopped before starting your previous receiver. If the candidate doesn't reconnect after USB reconnection, re-identify the node rather than broadening permissions. Leave the old image/container untouched until successful soak testing. Do not run both receivers simultaneously. Back up source, image, local profile, restricted credential file and discovery configuration in a private directory; encrypt copies leaving the host. Never check them into Git. Test restore separately. Track both broker certificate and CA expiry, review dependency updates, and rebuild/test before changing a working setup.

## 6. Upgrading an existing Compose installation

Preserve the old image and configuration before building. Back up the
private profile and secret files separately. Use a clean, pinned checkout;
never overwrite the existing configuration with examples.

```sh
# In the working installation, while the old observer is still running:
docker image tag wisu-rtl433:local wisu-rtl433:rollback
# In the new checkout, with your private .env and local directory prepared:
sha256sum -c SOURCE.sha256
docker compose build
```

Perform the offline configuration check and replay in sections 3 and
[VALIDATION.md](VALIDATION.md). Then stop the old observer before starting
the new one. For Compose-managed installations use the same project name
and existing instance/topic if intentionally upgrading the same HA device.
Check the fresh-statistics sensor after at least 45 seconds, and the
new description/group entities after a normal manufacturer test. Keep
rollback data until confirmed. If rolling back, stop/remove only the
new receiver container, restore the previous checkout/configuration and
retag the preserved image for that configuration before starting it.
Existing bespoke Unraid startup scripts pinned to an image ID must be
updated separately; do not point them at a different image without
validating the mapping and rollback.
