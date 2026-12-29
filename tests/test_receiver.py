# SPDX-License-Identifier: GPL-2.0-or-later
import os
import contextlib
import io
import json
from unittest.mock import patch
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"receiver"), str(ROOT/"scripts")]
from wisu_profile import parse, serialize, fnv1a
from profile_tool import convert_legacy, convert_windows
from bridge import discovery, observation, Grouper, is_stats, tls_context, MODEL, log, signal_description, Mqtt

class ProfileTests(unittest.TestCase):
    def test_roundtrip_and_hash(self):
        h = fnv1a(bytes(range(9)))
        self.assertEqual(h, 0xb11d013568a3b7cf)
        self.assertEqual(parse(serialize([(72, h, 1), (80, h, 2)])), [(72, h, 1), (80, h, 2)])
        self.assertEqual(convert_windows("1 000102030405060708"), serialize([(72, h, 1)]))
        self.assertEqual(convert_legacy("/* test */\n{ UINT64_C(0x123), 72, 2 },"), serialize([(72, 0x123, 2)]))

    def test_c_parser_parity(self):
        valid = serialize([(72, 1, 1), (80, 1, 65535)])
        cases = [(valid, True), (valid[:-1], False), (valid+b"\n", False),
                 (valid+b"72 0000000000000001 2\n", False),
                 (b"wisu-profile-v1\n", False), (valid.replace(b"65535", b"65536"), False),
                 (valid.replace(b"72 ", b"72\t"), False), (valid.replace(b" 1\n", b" 01\n"), False),
                 (valid+b"\x00\n", False),
                 (serialize([(72, i, 3) for i in range(256)]), True)]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"check"
            subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I"+str(ROOT/"src"),
                            str(ROOT/"tests/profile_harness.c"), "-o", str(path)], check=True)
            for data, expected in cases:
                with self.subTest(expected=expected, length=len(data)):
                    f = Path(d)/"profile"
                    f.write_bytes(data)
                    try:
                        parse(data)
                        actual = True
                    except ValueError:
                        actual = False
                    result = subprocess.run([str(path), str(f)], capture_output=True)
                    self.assertEqual(actual, expected)
                    self.assertEqual(result.returncode == 0, expected)

class BridgeTests(unittest.TestCase):
    def item(self, pattern=2, **extra):
        return observation(dict(model=MODEL, observation="known_window", pattern=pattern,
                                frame_format="short", integrity="unverified", **extra))

    def test_observations_allowlist(self):
        self.assertEqual(self.item(extra_secret="discard")["receiver_path"], "legacy")
        self.assertNotIn("extra_secret", self.item(extra_secret="discard"))
        self.assertIsNone(self.item(pattern=True))
        self.assertIsNone(self.item(receiver_path="unknown"))
        self.assertIsNone(observation({"model": MODEL, "observation": "smoke"}))

    def test_stats_and_discovery(self):
        self.assertTrue(is_stats(dict(enabled=1, frames=dict(count=0, fsk=0, events=0), stats=[])))
        self.assertFalse(is_stats(dict(enabled=1, frames={}, stats=[])))
        doc = discovery("example", "wisu/example/v1", "Example")
        self.assertEqual(len(doc["cmps"]), 11)
        ids = [e["unique_id"] for e in doc["cmps"].values()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn("last_stats", doc["cmps"])
        health = doc["cmps"]["statistics"]
        self.assertEqual(health["p"], "binary_sensor")
        self.assertEqual(health["expire_after"], 45)
        self.assertFalse(health["force_update"])
        self.assertNotIn("json_attributes_topic", health)
        self.assertNotIn("time", health["value_template"])
        self.assertEqual(discovery("example", "wisu/example/v1", "Example", True)["cmps"]["last_stats"]["expire_after"], 45)
        self.assertNotIn("availability_topic", doc["cmps"]["connectivity"])

    def test_descriptions_are_opt_in_and_preserve_unverified_integrity(self):
        raw = dict(model=MODEL, observation="known_window", pattern=4,
                   frame_format="short", integrity="unverified")
        base = observation(raw)
        ref = observation(raw, "reference-v1")
        self.assertEqual(base["meaning"], "unknown")
        self.assertEqual(ref["description"], "Pairing-associated activity")
        self.assertEqual(ref["meaning"], "inferred")
        for k in ("model", "observation", "pattern", "frame_format", "integrity", "receiver_path"):
            self.assertEqual(base[k], ref[k])
        self.assertEqual(signal_description(99, "reference-v1")[1], "unknown")
        self.assertIn("unverified", ref["summary"])
        for p in (3,5):
            self.assertIn("Alarm/test-associated", signal_description(p, "reference-v1")[0])

    def test_repeated_statistics_discovery_migration(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        b = object.__new__(Mqtt)
        b.args = SimpleNamespace(instance="example", topic="wisu/example/v1",
                                 name="Example", discovery=True, timestamp_entity=False)
        b.discovery_topic = "homeassistant/device/wisu_example/config"
        b.client = Mock()
        b.publish_discovery()
        first, second = b.client.publish.call_args_list
        self.assertEqual(json.loads(first.args[1])["cmps"]["last_stats"], {"p":"sensor"})
        self.assertFalse(first.kwargs["retain"])
        self.assertNotIn("last_stats", json.loads(second.args[1])["cmps"])
        self.assertTrue(second.kwargs["retain"])
        b.client.reset_mock()
        b.args.timestamp_entity = True
        b.publish_discovery()
        self.assertEqual(b.client.publish.call_count, 1)
        self.assertIn("last_stats", json.loads(b.client.publish.call_args.args[1])["cmps"])

    def test_readable_logs_and_optional_json(self):
        out = io.StringIO()
        with contextlib.redirect_stderr(out), patch.dict(os.environ, {"WISU_LOG_LEVEL":"INFO", "WISU_LOG_FORMAT":"text"}):
            log("Group observed")
            log("Hidden detail", "DEBUG")
        self.assertIn("[INFO] Group observed", out.getvalue())
        self.assertNotIn("Hidden", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stderr(out), patch.dict(os.environ, {"WISU_LOG_LEVEL":"DEBUG", "WISU_LOG_FORMAT":"json"}):
            log("Observation", "DEBUG", {"integrity":"unverified"})
        self.assertEqual(json.loads(out.getvalue())["data"], {"integrity":"unverified"})

    def test_groups(self):
        g = Grouper(gap=2, maximum=5)
        self.assertIsNone(g.add(self.item(), 1))
        self.assertIsNone(g.add(self.item(3), 2.9))
        r = g.tick(4.9)
        self.assertEqual((r["count"], r["patterns"], r["reason"]), (2, {"2":1,"3":1},"quiet_gap"))
        self.assertEqual(r["duration_seconds"], 1.9)
        self.assertIn("2 RF windows", r["summary"])
        self.assertIsNone(g.tick(8))
        for i in range(5):
            self.assertIsNone(g.add(self.item(), 10+i))
        r = g.add(self.item(), 15)
        self.assertEqual((r["count"], r["reason"]), (5,"maximum_duration"))
        self.assertEqual(g.finish("shutdown")["count"], 1)

class TlsTests(unittest.TestCase):
    def test_certificate_hostname_and_trust(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            def make(name, san):
                cert, key = d/(name+".crt"), d/(name+".key")
                subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                                "-days", "2", "-subj", "/CN="+name, "-addext", "subjectAltName="+san,
                                "-keyout", str(key), "-out", str(cert)],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return cert, key
            cert, key = make("broker.example", "DNS:broker.example,IP:127.0.0.1")
            wrong, _ = make("other.example", "DNS:other.example")
            for ca, name, succeeds in [(cert,"broker.example",True),(cert,"127.0.0.1",True),
                                       (cert,"wrong.example",False),(wrong,"broker.example",False)]:
                server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                server.load_cert_chain(cert, key)
                with socket.socket() as listener:
                    listener.bind(("127.0.0.1",0))
                    listener.listen(1)
                    listener.settimeout(5)
                    def serve():
                        try:
                            conn, _ = listener.accept()
                            with conn, server.wrap_socket(conn, server_side=True) as s:
                                s.sendall(b"ok")
                        except (ssl.SSLError, OSError):
                            pass
                    t = threading.Thread(target=serve)
                    t.start()
                    try:
                        with socket.create_connection(listener.getsockname(), timeout=5) as conn:
                            if succeeds:
                                with tls_context(ca).wrap_socket(conn, server_hostname=name) as s:
                                    self.assertEqual(s.recv(2), b"ok")
                            else:
                                with self.assertRaises(ssl.SSLCertVerificationError):
                                    tls_context(ca).wrap_socket(conn, server_hostname=name)
                    finally:
                        t.join(6)

if __name__ == "__main__":
    unittest.main()
