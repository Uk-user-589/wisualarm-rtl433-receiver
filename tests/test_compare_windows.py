# SPDX-License-Identifier: GPL-2.0-or-later
from collections import Counter
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_windows import rank


class ComparisonTests(unittest.TestCase):
    def test_rank_counts_recordings_not_phase_matches_and_filters_idle(self):
        a = (72, "00"*9)
        b = (80, "01"*10)
        c = (72, "02"*9)
        tests = [Counter({a:100,b:2,c:1}), Counter({a:1,b:30})]
        self.assertEqual(rank(tests, [Counter({b:1})]), [(2,72,"00"*9)])
