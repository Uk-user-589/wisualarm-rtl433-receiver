# SPDX-License-Identifier: GPL-2.0-or-later
"""Optional localhost-only real broker integration; requires Paho 2 and Mosquitto."""
from pathlib import Path
import shutil
import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"receiver"))
from bridge import Mqtt, tls_context, discovery, observation, Grouper, MODEL
try:
    import paho.mqtt.client as mqtt
    HAVE_PAHO = hasattr(mqtt, "CallbackAPIVersion")
except ImportError:
    HAVE_PAHO = False

@unittest.skipUnless(HAVE_PAHO and shutil.which("mosquitto") and shutil.which("mosquitto_passwd"),
                     "Requires Paho 2, Mosquitto and mosquitto_passwd")
class BrokerTests(unittest.TestCase):
    def test_tls_mqtt_discovery_activity_and_offline(self):
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            cert, key = d/"cert.pem", d/"key.pem"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=local-test","-addext","subjectAltName=IP:127.0.0.1",
                            "-keyout",str(key),"-out",str(cert)], check=True, capture_output=True)
            subprocess.run(["mosquitto_passwd","-b","-c",str(d/"passwords"),"fixture","fixture-only"],
                           check=True,capture_output=True)
            # Mosquitto drops privileges when launched as root; CI uses an unprivileged runner.
            with socket.socket() as s:
                s.bind(("127.0.0.1",0))
                port = s.getsockname()[1]
            config = d/"broker.conf"
            config.write_text(f"listener {port} 127.0.0.1\nallow_anonymous false\n"
                              f"password_file {d/'passwords'}\ncertfile {cert}\nkeyfile {key}\n"
                              "persistence false\n")
            with subprocess.Popen(["mosquitto","-c",str(config)], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL) as broker:
                subscriber = None
                bridge = None
                try:
                    deadline = time.monotonic()+5
                    while time.monotonic()<deadline:
                        try:
                            with socket.create_connection(("127.0.0.1",port),timeout=.1):
                                break
                        except OSError:
                            if broker.poll() is not None:
                                self.fail("Local broker exited (run as an unprivileged user)")
                            time.sleep(.1)
                    else:
                        self.fail("Local broker did not listen")
                    messages = []
                    subscribed = threading.Event()
                    subscriber = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-sub")
                    subscriber.tls_set_context(tls_context(cert))
                    subscriber.username_pw_set("fixture","fixture-only")
                    subscriber.on_connect = lambda c,u,f,r,p: c.subscribe([("wisu/test/v1/#",1),("homeassistant/device/#",1)])
                    subscriber.on_subscribe = lambda c,u,m,r,p: subscribed.set()
                    subscriber.on_message = lambda c,u,m: messages.append((m.topic,m.payload,m.retain))
                    subscriber.connect("127.0.0.1",port,30)
                    subscriber.loop_start()
                    self.assertTrue(subscribed.wait(5))
                    args = SimpleNamespace(instance="test", topic="wisu/test/v1", name="Test receiver",
                                           host="127.0.0.1", port=port, ca=str(cert), username="fixture",
                                           password="fixture-only", discovery=True, discovery_prefix="homeassistant")
                    bridge = Mqtt(args)
                    bridge.start()
                    self.assertTrue(bridge.connected.wait(5))
                    row = observation(dict(model=MODEL, observation="known_window", pattern=4,
                                           frame_format="short", integrity="unverified"), "reference-v1")
                    group = Grouper(labels="reference-v1")
                    group.add(row, 1)
                    finished = group.finish("shutdown")
                    bridge.send("events", row)
                    bridge.send("groups", finished)
                    bridge.send("health", dict(time=row["time"], source="rtl_433_statistics",
                                              frames=dict(count=0,fsk=0,events=0)))
                    def has(topic, payload=None):
                        for _ in range(100):
                            if any(t==topic and (payload is None or b==payload) for t,b,_ in messages):
                                return True
                            time.sleep(.05)
                        return False
                    self.assertTrue(has("homeassistant/device/wisu_test/config"))
                    self.assertTrue(has("wisu/test/v1/receiver",b"online"))
                    self.assertTrue(has("wisu/test/v1/events"))
                    self.assertTrue(has("wisu/test/v1/groups"))
                    self.assertTrue(has("wisu/test/v1/health"))
                    def payloads(topic):
                        return [json.loads(b) for t,b,_ in messages if t == topic]
                    self.assertEqual(payloads("wisu/test/v1/events"), [row])
                    self.assertEqual(payloads("wisu/test/v1/groups"), [finished])
                    configs = payloads("homeassistant/device/wisu_test/config")
                    self.assertEqual(configs[0]["cmps"]["last_stats"], {"p":"sensor"})
                    self.assertEqual(configs[-1], discovery("test", "wisu/test/v1", "Test receiver"))
                    self.assertTrue(all(not retained for t,_,retained in messages
                                        if t.endswith(("/events","/groups","/health"))))
                    bridge.close()
                    bridge = None
                    self.assertTrue(has("wisu/test/v1/receiver",b"offline"))
                    # The broker has a valid IP SAN but no localhost DNS SAN.
                    # Correct CA alone must not permit this MQTT connection.
                    bad = Mqtt(SimpleNamespace(**{**vars(args),"instance":"wrong","host":"localhost","topic":"wisu/wrong/v1"}))
                    bad.start()
                    try:
                        self.assertFalse(bad.connected.wait(2))
                    finally:
                        bad.close()
                finally:
                    if bridge is not None:
                        bridge.close()
                    if subscriber is not None:
                        subscriber.disconnect()
                        subscriber.loop_stop()
                    broker.terminate()
                    broker.wait(timeout=5)

if __name__ == "__main__":
    unittest.main()
