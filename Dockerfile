# Pinned Debian 13 base index, retrieved 2026-12-20; apt security updates are not frozen.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS builder
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake python3 curl pkg-config librtlsdr-dev libusb-1.0-0-dev libssl-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build-context
COPY SOURCE.sha256 ./
COPY upstream/ ./upstream/
COPY src/ ./src/
COPY scripts/prepare_source.py scripts/patch_matched_tones.py scripts/build_native.sh scripts/select_protocol.py ./scripts/
RUN python3 -O scripts/prepare_source.py /build-context/source \
    && JOBS=4 bash scripts/build_native.sh /build-context/source /build-context/build /build-context/results \
    && dpkg-query -W > /build-context/results/builder-packages.txt
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime
LABEL org.opencontainers.image.title="Wisu experimental RF observer for rtl_433" \
      org.opencontainers.image.revision="657f24e8953d914d55368d1de96f4834331cdb07" \
      org.opencontainers.image.version="0.2.0" \
      org.opencontainers.image.description="Experimental receive-only observations; integrity unverified"
RUN apt-get update && apt-get install -y --no-install-recommends \
    librtlsdr0 libusb-1.0-0 libssl3t64 ca-certificates python3 python3-paho-mqtt \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /build-context/build/src/rtl_433 /usr/local/bin/rtl_433
COPY --from=builder /build-context/source/COPYING /usr/share/doc/wisu-rtl433/COPYING
COPY --from=builder /build-context/results/ /usr/share/doc/wisu-rtl433/build/
COPY SOURCE.sha256 /usr/share/doc/wisu-rtl433/SOURCE.sha256
COPY PROFILE.md /usr/share/doc/wisu-rtl433/PROFILE.md
RUN dpkg-query -W > /usr/share/doc/wisu-rtl433/runtime-packages.txt \
    && rtl_433 -V 2>&1 | grep -q 'RTL-SDR'
COPY receiver/ /opt/wisu/receiver/
COPY scripts/profile_tool.py /opt/wisu/scripts/profile_tool.py
# Build contexts may be checked out with umask 077. Keep code root-owned but readable by the runtime UID.
RUN chmod 0755 /opt/wisu /opt/wisu/receiver /opt/wisu/scripts \
    && chmod 0644 /opt/wisu/receiver/*.py /opt/wisu/scripts/profile_tool.py
ENV PYTHONDONTWRITEBYTECODE=1
USER 65532:65532
WORKDIR /tmp
RUN set -e; rtl_433 -R help > /tmp/protocols.txt 2>&1; \
    grep -Fq "[402]* WisuAlarm S05-R8-B (experimental diagnostic, integrity unverified)" /tmp/protocols.txt; \
    rm /tmp/protocols.txt
ENTRYPOINT ["/usr/bin/python3", "/opt/wisu/receiver/bridge.py"]
