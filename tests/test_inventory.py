# SPDX-License-Identifier: GPL-2.0-or-later
import sys
from pathlib import Path
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
try:
    import numpy as np
    from collect_windows import candidates
except ImportError:
    np = None

@unittest.skipIf(np is None, "NumPy not installed (offline inventory only)")
class InventoryTests(unittest.TestCase):
    def test_synthetic_fsk(self):
        raw = bytes.fromhex("16260123456789abcd")
        bits = np.concatenate(([0,1]*20, np.unpackbits(np.frombuffer(raw,dtype=np.uint8)), [0]*8))
        frequencies = np.repeat(np.where(bits==1,-1097000,-1057000),240)
        phase = np.cumsum(frequencies)*2*np.pi/2400000
        samples = np.stack((np.cos(phase),np.sin(phase)),axis=1)
        data = np.round(samples*60+127.5).astype(np.uint8)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"synthetic.cu8"
            f.write_bytes(data.tobytes())
            rows = list(candidates(f,chunk_symbols=32))
            self.assertIn(raw.hex(), [x["window_hex"] for x in rows if x["width"]==72])
            f.write_bytes(bytes([128])*len(data)*2)
            self.assertEqual(list(candidates(f,chunk_symbols=32)),[])

if __name__ == "__main__":
    unittest.main()
