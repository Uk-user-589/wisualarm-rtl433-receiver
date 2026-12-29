# SPDX-License-Identifier: GPL-2.0-or-later
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"receiver"))
from wisu_profile import serialize, fnv1a

class DecoderTests(unittest.TestCase):
    def test_real_decoder_with_synthetic_bitbuffer(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            source = d/"source"
            subprocess.run([sys.executable, "-O", str(ROOT/"scripts/prepare_source.py"), str(source)],
                           check=True, stdout=subprocess.DEVNULL)
            exe = d/"decode"
            subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror",
                            "-I"+str(source/"include"), str(source/"src/devices/wisu.c"),
                            str(ROOT/"tests/decoder_harness.c"), "-o", str(exe)], check=True)
            profile = d/"profile"
            raw = bytes.fromhex("16260123456789abcdef")
            profile.write_bytes(serialize([(72,fnv1a(raw[:9]),11),(80,fnv1a(raw),22)]))
            # Separate process per case because the decoder reads its profile once.
            def run(width, pre, mode, path=profile):
                env = dict(os.environ)
                env.pop("WISU_PROFILE_FILE", None)
                if path is not None:
                    env["WISU_PROFILE_FILE"] = str(path)
                r = subprocess.run([str(exe),str(width),str(pre),str(mode)], env=env,
                                   check=True,capture_output=True,text=True)
                return tuple(map(int,r.stdout.split()))
            self.assertEqual(run(72,32,0), (1,1,11))
            # Use an 80-bit-only profile so the short prefix cannot consume it.
            profile.write_bytes(serialize([(80,fnv1a(raw),22)]))
            self.assertEqual(run(80,128,0), (1,1,22))
            self.assertEqual(run(80,32,0)[1], 0)
            self.assertEqual(run(80,128,1)[1], 0)
            self.assertEqual(run(80,128,2)[1], 0)
            self.assertEqual(run(80,128,0,None)[1], 0)
            profile.write_bytes(b"bad")
            self.assertEqual(run(80,128,0)[1], 0)

if __name__ == "__main__":
    unittest.main()
