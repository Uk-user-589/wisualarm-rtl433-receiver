#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Run the synthetic/local broker suite with a concise CI summary."""
import argparse
import os
from pathlib import Path
import sys
import unittest


def readable(test):
    name = test.id().rsplit(".", 1)[-1]
    if name.startswith("test_"):
        name = name[5:]
    return name.replace("_", " ").capitalize() + f" (`{test.id()}`)"


class Report(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.rows.append(("PASS", readable(test)))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.rows.append(("FAIL", readable(test)))

    def addError(self, test, err):
        super().addError(test, err)
        self.rows.append(("ERROR", readable(test)))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.rows.append(("SKIP", f"{readable(test)} — {reason}"))

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            self.rows.append(("FAIL", str(subtest)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-all", action="store_true", help="Fail if any test is skipped (CI)")
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parents[1] / "tests"))
    result = unittest.TextTestRunner(verbosity=2, resultclass=Report).run(suite)
    summary = ["## Receiver validation (synthetic and local TLS/MQTT tests)",
               "", "| Result | Check |", "|---|---|"]
    summary += [f"| {status} | {name.replace('|', '/')} |" for status, name in result.rows]
    summary += ["", f"Ran {result.testsRun}; failures {len(result.failures)}; errors {len(result.errors)}; skipped {len(result.skipped)}.",
                "No live RF or Home Assistant test is implied by this report."]
    print("\n".join(summary), flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(summary) + "\n")
    return 0 if result.wasSuccessful() and result.testsRun and (not args.require_all or not result.skipped) else 1


if __name__ == "__main__":
    sys.exit(main())
