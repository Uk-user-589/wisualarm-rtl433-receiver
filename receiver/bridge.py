#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Receive-only Wisu observer bridge. No RF transmission or verified alarm-state classification."""
import argparse
from collections import Counter, deque
from datetime import datetime, timezone
import json
import os
import re
import selectors
import signal
import ssl
import subprocess
import sys
import threading
import time
from wisu_profile import read as read_profile

VERSION = "0.2.0"
MODEL = "Wisu-S05-R8-B-experimental"
STATS_INTERVAL = 15
MAX_LINE = 65536
ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
TOPIC_RE = re.compile(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*")


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def tls_context(cafile):
    context = ssl.create_default_context(cafile=cafile)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


# These are associations for ONE historical label scheme, not protocol codes.
# Do not enable them for an unrelated locally numbered profile.
REFERENCE_LABELS = {
    1: "Sensor-test-associated activity",
    2: "Mixed-control activity (meaning unknown)",
    3: "Alarm/test-associated activity",
    4: "Pairing-associated activity",
    5: "Alarm/test-associated activity",
    6: "Mixed-control activity (meaning unknown)",
    7: "Hold-test/mixed-control activity",
    8: "Reconnect-associated activity",
    9: "Pairing-exit-associated activity",
    10: "Sensor-test-associated activity",
}
LOG_LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40}


def log(message, level="INFO", data=None):
    threshold = os.environ.get("WISU_LOG_LEVEL", "INFO")
    if LOG_LEVELS[level] < LOG_LEVELS.get(threshold, 20):
        return
    if os.environ.get("WISU_LOG_FORMAT", "text") == "json":
        row = dict(time=utc_now(), level=level, message=message)
        if data is not None:
            row["data"] = data
        print(json.dumps(row, separators=(",", ":")), file=sys.stderr, flush=True)
    else:
        print(f"{utc_now()} [{level}] {message}", file=sys.stderr, flush=True)


def signal_description(pattern, labels="unclassified"):
    if labels == "reference-v1" and pattern in REFERENCE_LABELS:
        return REFERENCE_LABELS[pattern], ("unknown" if pattern in (2, 6) else "inferred")
    return "Unclassified RF activity", "unknown"


def describe_group(patterns, count, labels):
    descriptions = sorted({signal_description(int(p), labels)[0] for p in patterns})
    # HA state strings have a length limit. Full machine counts remain in JSON.
    if len(descriptions) > 3:
        detail = "multiple contexts"
    else:
        detail = "; ".join(descriptions)
    return f"{count} RF windows: {detail} (unverified)"


def observation(obj, labels="unclassified"):
    if not isinstance(obj, dict) or obj.get("model") != MODEL or obj.get("observation") != "known_window":
        return None
    p = obj.get("pattern")
    fmt = obj.get("frame_format")
    path = obj.get("receiver_path", "legacy")
    if type(p) is not int or not 1 <= p <= 65535 or fmt not in ("short", "extended") or path not in ("legacy", "matched_tones") or obj.get("integrity") != "unverified":
        return None
    # Allowlist fields; do not forward raw decoder output or unexpected data.
    description, meaning = signal_description(p, labels)
    return dict(time=utc_now(), model=MODEL, observation="known_window", pattern=p,
                frame_format=fmt, integrity="unverified", receiver_path=path,
                description=description, meaning=meaning,
                summary=f"Pattern {p}: {description} ({meaning}; unverified), {fmt} frame via {path}")


def is_stats(obj):
    return (isinstance(obj, dict) and obj.get("enabled") == 1
            and isinstance(obj.get("frames"), dict) and isinstance(obj.get("stats"), list)
            and all(type(obj["frames"].get(k)) is int for k in ("count", "fsk", "events")))


class Grouper:
    """Time-based activity bursts, NOT alarm events, identities, or deduplication."""
    def __init__(self, gap=2., maximum=30., labels="unclassified"):
        if not 0 < gap < maximum:
            raise ValueError("Require 0 < grouping gap < maximum")
        self.gap, self.maximum = gap, maximum
        self.current = None
        self.labels = labels

    def finish(self, reason):
        if self.current is None:
            return None
        g = self.current
        self.current = None
        return dict(observation="rf_activity_group", integrity="unverified",
                    first_seen=g["first_seen"], last_seen=g["last_seen"],
                    count=g["count"], patterns=dict(sorted(g["patterns"].items())),
                    receiver_paths=dict(sorted(g["paths"].items())), reason=reason,
                    duration_seconds=round(g["last"] - g["started"], 3),
                    summary=describe_group(g["patterns"], g["count"], self.labels),
                    meaning=("inferred" if self.labels == "reference-v1" and
                             all(signal_description(int(p), self.labels)[1] == "inferred" for p in g["patterns"]) else "unknown"))

    def tick(self, now):
        g = self.current
        if g is not None:
            if now - g["started"] >= self.maximum:
                return self.finish("maximum_duration")
            if now - g["last"] >= self.gap:
                return self.finish("quiet_gap")
        return None

    def add(self, item, now):
        done = self.tick(now)
        if self.current is None:
            self.current = dict(started=now, first_seen=item["time"], count=0,
                                patterns=Counter(), paths=Counter())
        g = self.current
        g["last"] = now
        g["last_seen"] = item["time"]
        g["count"] += 1
        g["patterns"][str(item["pattern"])] += 1
        g["paths"][item["receiver_path"]] += 1
        return done


def discovery(instance, topic, name, timestamp_entity=False):
    components = {}
    def entity(key, title, state, template=None, **extra):
        cfg = dict(p="sensor", name=title, unique_id=f"wisu_{instance}_{key}",
                   state_topic=f"{topic}/{state}", **extra)
        if template:
            cfg["value_template"] = template
        cfg.setdefault("availability_topic", f"{topic}/receiver")
        components[key] = cfg
    components["connectivity"] = dict(
        p="binary_sensor", name="MQTT Connectivity", unique_id=f"wisu_{instance}_connectivity",
        device_class="connectivity", entity_category="diagnostic", state_topic=f"{topic}/receiver",
        payload_on="online", payload_off="offline")
    entity("pattern", "Last Observed Pattern", "events", "{{ value_json.pattern }}")
    entity("last_observation", "Last Observation Received", "events", "{{ value_json.time }}", device_class="timestamp")
    entity("frame_format", "Frame Format", "events", "{{ value_json.frame_format }}", entity_category="diagnostic")
    entity("integrity", "Integrity Status", "events", "{{ value_json.integrity }}", entity_category="diagnostic")
    entity("receiver_path", "Receiver Path", "events", "{{ value_json.receiver_path }}", entity_category="diagnostic")
    components["statistics"] = dict(
        p="binary_sensor", name="Receiver Statistics Fresh",
        unique_id=f"wisu_{instance}_statistics", device_class="connectivity",
        entity_category="diagnostic", state_topic=f"{topic}/health",
        value_template="{{ 'ON' if value_json.source | default('') == 'rtl_433_statistics' else 'OFF' }}",
        payload_on="ON", payload_off="OFF", availability_topic=f"{topic}/receiver",
        expire_after=45, force_update=False)
    if timestamp_entity:
        entity("last_stats", "Last Receiver Statistics", "health", "{{ value_json.time }}",
               device_class="timestamp", entity_category="diagnostic", expire_after=45)
    entity("description", "Last RF Signal Description", "events",
           "{{ value_json.description | default('Unclassified RF activity') }} ({{ value_json.meaning | default('unknown') }})")
    entity("group_summary", "Last RF Activity Summary", "groups",
           "{{ value_json.summary | default('Unverified RF activity') }}")
    entity("group_count", "Last RF Activity Group Size", "groups", "{{ value_json.count }}")
    entity("last_group", "Last RF Activity Group", "groups", "{{ value_json.last_seen }}", device_class="timestamp")
    return dict(dev=dict(ids=[f"wisu_rf_{instance}"], name=name, mf="Experimental",
                         mdl="RTL-SDR / Wisu RF observer", sw=VERSION),
                o=dict(name="Wisu rtl_433 observer", sw=VERSION), cmps=components)


class Mqtt:
    def __init__(self, args):
        import paho.mqtt.client as mqtt
        self.args = args
        self.mqtt = mqtt
        self.connected = threading.Event()
        self.pending = deque()
        self.connection_generation = 0
        self.pending_generation = 0
        self.dropped = 0
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"wisu-{args.instance}", protocol=mqtt.MQTTv311)
        self.client.tls_set_context(tls_context(args.ca))
        self.client.username_pw_set(args.username, args.password)
        self.client.will_set(args.topic + "/receiver", "offline", qos=1, retain=True)
        self.client.max_queued_messages_set(32)
        self.client.reconnect_delay_set(min_delay=2, max_delay=30)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_connect_fail = self.on_connect_fail
        self.client.on_message = self.on_message
        self.discovery_topic = f"{args.discovery_prefix}/device/wisu_{args.instance}/config"

    def publish_discovery(self):
        if self.args.discovery:
            timestamp = getattr(self.args, "timestamp_entity", False)
            doc = discovery(self.args.instance, self.args.topic, self.args.name, timestamp)
            if not timestamp:
                # HA device discovery requires an explicit empty component to remove
                # an entity from an earlier version. Follow with the complete config.
                removal = dict(doc, cmps=dict(doc["cmps"], last_stats={"p": "sensor"}))
                self.client.publish(self.discovery_topic, json.dumps(removal), qos=1, retain=False)
            self.client.publish(self.discovery_topic, json.dumps(doc), qos=1, retain=True)

    def on_connect(self, client, userdata, flags, reason, properties):
        if reason.is_failure:
            log(f"MQTT authentication/connection rejected: {reason}", "WARNING")
            return
        log("MQTT connected (TLS peer identity verified)")
        if self.args.discovery:
            client.subscribe(self.args.discovery_prefix + "/status", qos=0)
            self.publish_discovery()
        client.publish(self.args.topic + "/receiver", "online", qos=1, retain=True)
        self.connected.set()

    def on_disconnect(self, client, userdata, flags, reason, properties):
        self.connected.clear()
        self.connection_generation += 1
        log(f"MQTT disconnected: {reason}")

    def on_connect_fail(self, client, userdata):
        self.connected.clear()
        log("MQTT connection failed (network or TLS validation); retrying", "WARNING")

    def on_message(self, client, userdata, message):
        if self.args.discovery and message.topic == self.args.discovery_prefix + "/status" and message.payload == b"online":
            self.publish_discovery()

    def start(self):
        self.client.connect_async(self.args.host, self.args.port, keepalive=30)
        self.client.loop_start()

    def send(self, channel, obj):
        # Do not build an unbounded data backlog during a broker or network outage.
        if self.pending_generation != self.connection_generation:
            self.pending.clear()
            self.pending_generation = self.connection_generation
        while self.pending:
            try:
                if not self.pending[0].is_published():
                    break
            except (RuntimeError, ValueError):
                pass
            self.pending.popleft()
        if not self.connected.is_set() or len(self.pending) >= 32:
            self.dropped += 1
            return
        info = self.client.publish(f"{self.args.topic}/{channel}", json.dumps(obj, separators=(",", ":")),
                                   qos=0, retain=False)
        if info.rc == self.mqtt.MQTT_ERR_SUCCESS:
            self.pending.append(info)
        else:
            self.dropped += 1

    def close(self):
        if self.connected.is_set():
            info = self.client.publish(self.args.topic + "/receiver", "offline", qos=1, retain=True)
            try:
                info.wait_for_publish(timeout=3)
                if not info.is_published():
                    log("Offline acknowledgement not confirmed; relying on broker will", "WARNING")
                    # A clean DISCONNECT suppresses the will. Exit without it.
                    os._exit(1)
            except (RuntimeError, ValueError):
                log("Offline acknowledgement not confirmed; relying on broker will", "WARNING")
                os._exit(1)
        self.client.disconnect()
        self.client.loop_stop()
        log(f"MQTT messages dropped locally: {self.dropped}")


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", help="Check config/profile/CA; no network or SDR")
    a = p.parse_args()
    a.instance = os.environ.get("WISU_INSTANCE", "receiver")
    a.name = os.environ.get("WISU_NAME", "Wisu RF Receiver")
    a.topic = os.environ.get("WISU_TOPIC") or "wisu/" + a.instance + "/v1"
    a.discovery_prefix = os.environ.get("WISU_DISCOVERY_PREFIX", "homeassistant")
    a.discovery = os.environ.get("WISU_DISCOVERY", "1") == "1"
    a.host = os.environ.get("WISU_MQTT_HOST", "")
    a.port = int(os.environ.get("WISU_MQTT_PORT", "8883"))
    a.ca = os.environ.get("WISU_MQTT_CA", "/run/wisu/ca.crt")
    a.username = os.environ.get("WISU_MQTT_USERNAME", "")
    a.profile = os.environ.get("WISU_PROFILE_FILE", "/run/wisu/profile.txt")
    a.mode = os.environ.get("WISU_RX_PROFILE", "matched-tones-v1")
    a.gain = float(os.environ.get("WISU_GAIN", "29.7"))
    a.device = os.environ.get("WISU_SDR_INDEX", "0")
    a.labels = os.environ.get("WISU_SIGNAL_LABELS", "unclassified")
    a.timestamp_entity = os.environ.get("WISU_TIMESTAMP_ENTITY", "0") == "1"
    if (not ID_RE.fullmatch(a.instance) or not TOPIC_RE.fullmatch(a.topic)
            or not TOPIC_RE.fullmatch(a.discovery_prefix) or len(a.topic) > 128
            or len(a.discovery_prefix) > 128 or not 1 <= a.port <= 65535
            or not a.host or any(c.isspace() or c in "/@?#" for c in a.host)
            or not a.username or not 0 <= a.gain <= 50
            or not re.fullmatch(r"[0-9]{1,3}", a.device)
            or a.mode not in ("matched-tones-v1", "legacy")
            or os.environ.get("WISU_DISCOVERY", "1") not in ("0", "1")
            or a.labels not in ("unclassified", "reference-v1")
            or os.environ.get("WISU_TIMESTAMP_ENTITY", "0") not in ("0", "1")
            or os.environ.get("WISU_LOG_LEVEL", "INFO") not in LOG_LEVELS
            or os.environ.get("WISU_LOG_FORMAT", "text") not in ("text", "json")):
        raise ValueError("Invalid receiver configuration")
    with open(os.environ.get("WISU_MQTT_PASSWORD_FILE", "/run/wisu/password"), "r", encoding="utf-8") as f:
        a.password = f.read(4097).rstrip("\r\n")
    if not a.password or len(a.password) > 4096 or any(c in a.password for c in "\r\n\0"):
        raise ValueError("Invalid MQTT password file")
    a.patterns = {r[2] for r in read_profile(a.profile)}
    tls_context(a.ca)
    return a


def run(args):
    mqtt = Mqtt(args)
    env = dict(os.environ, WISU_PROFILE_FILE=args.profile, WISU_RX_PROFILE=args.mode)
    cmd = ["/usr/local/bin/rtl_433", "-c", "/dev/null", "-d", args.device, "-R", "402",
           "-f", "868300000", "-s", "2400000", "-g", str(args.gain), "-Y", "hysteresis",
           "-Y", "magest", "-Y", "minlevel=-30", "-Y", "minsnr=9", "-Y", "filter=0.2",
           "-M", f"stats:1:{STATS_INTERVAL}", "-F", "log", "-F", "json"]
    stopping = False
    def stop(signum, frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    group = Grouper(labels=args.labels)
    log(f"Starting RF observer at 868.300 MHz; {args.mode}; labels: {args.labels}")
    log("Receive-only diagnostics; signal meanings and integrity are unverified")
    with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, bufsize=0) as proc:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                mqtt.start()
                buf = b""
                last_stats = time.monotonic()
                def publish_group(item):
                    if item:
                        log(item["summary"] + f"; {item['duration_seconds']:.3f}s; {item['reason']}", data=item)
                        mqtt.send("groups", item)
                while not stopping:
                    if time.monotonic() - last_stats > 60:
                        raise RuntimeError("Receiver statistics stalled for 60 seconds")
                    for key, _ in selector.select(timeout=0.25):
                        chunk = os.read(key.fd, 8192)
                        if not chunk:
                            raise RuntimeError("Receiver output closed")
                        buf += chunk
                        while b"\n" in buf:
                            line, buf = buf.split(b"\n", 1)
                            if len(line) > MAX_LINE:
                                raise RuntimeError("Receiver output exceeded line limit")
                            try:
                                obj = json.loads(line)
                            except (ValueError, UnicodeError):
                                continue
                            item = observation(obj, args.labels)
                            if item and item["pattern"] in args.patterns:
                                log(item["summary"], "DEBUG", data=item)
                                mqtt.send("events", item)
                                publish_group(group.add(item, time.monotonic()))
                            elif is_stats(obj):
                                last_stats = time.monotonic()
                                health = dict(time=utc_now(), source="rtl_433_statistics",
                                              frames={k: obj["frames"][k] for k in ("count", "fsk", "events")},
                                              summary="Receiver statistics received")
                                mqtt.send("health", health)
                                log(health["summary"], "DEBUG", data=health)
                        if len(buf) > MAX_LINE:
                            raise RuntimeError("Receiver output exceeded line limit")
                    publish_group(group.tick(time.monotonic()))
                    if proc.poll() is not None:
                        raise RuntimeError("Receiver process exited")
                publish_group(group.finish("shutdown"))
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            mqtt.close()


def main():
    try:
        args = arguments()
        if args.check:
            print("Configuration, local recognition profile, and CA file validated; no network or SDR used")
        else:
            run(args)
    except (ImportError, ValueError, OSError, RuntimeError) as e:
        # Avoid printing user-controlled configuration or password values.
        log(f"Receiver stopped: {type(e).__name__}", "ERROR")
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
