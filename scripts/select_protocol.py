"""Require exactly one matching, default-disabled diagnostic protocol."""
import re, sys
lines = open(sys.argv[1]).read().splitlines()
found = [line for line in lines if "WisuAlarm S05-R8-B" in line]
if len(found) != 1:
    raise SystemExit("Expected exactly one Wisu protocol")
match = re.search(r"\[\s*(\d+)\s*\]\s*\*\s*WisuAlarm S05-R8-B \(experimental diagnostic, integrity unverified\)", found[0])
if not match:
    raise SystemExit("Wisu registration or opt-in marker changed: " + found[0])
print(match.group(1))
