"""Extract the pinned upstream source bundle; fail closed even with python -O."""
import hashlib
import pathlib
import sys
import tarfile
import shutil

base = pathlib.Path(__file__).resolve().parent.parent
root = pathlib.Path(sys.argv[1]).resolve()
if root.exists():
    raise SystemExit("Source destination already exists")
for line in (base / "SOURCE.sha256").read_text().splitlines():
    digest, name = line.split(maxsplit=1)
    if hashlib.sha256((base / name).read_bytes()).hexdigest() != digest:
        raise SystemExit("Source checksum mismatch: " + name)
with tarfile.open(base / "upstream/rtl_433-657f24e.tar.gz") as archive:
    for member in archive.getmembers():
        path = pathlib.PurePosixPath(member.name)
        if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
            raise SystemExit("Unexpected archive member: " + member.name)
    root.mkdir()
    archive.extractall(root, filter="data")
header = root / "include/rtl_433_devices.h"
cmake = root / "src/CMakeLists.txt"
h, c = header.read_text(), cmake.read_text()
marker = "    /* Add new decoders here. */"
cm = "    devices/malibu_surfband.c\n"
if h.count(marker) != 1 or "DECL(wisu)" in h or c.count(cm) != 1 or "devices/wisu.c" in c:
    raise SystemExit("Unexpected registration layout")
for name in ("wisu.c", "wisu_profile.h"):
    target = root / "src/devices" / name
    if target.exists():
        raise SystemExit("Decoder target already exists")
    shutil.copyfile(base / "src" / name, target)
header.write_text("/* Modified for WisuAlarm receiver (decoder registration), 2026-12-29. */\n" + h.replace(marker, "    DECL(wisu) " + chr(92) + "\n" + marker))
cmake.write_text("# Modified for WisuAlarm receiver (decoder build registration), 2026-12-29.\n" + c.replace(cm, cm + "    devices/wisu.c\n"))
print("Prepared pinned upstream source and Wisu extensions; no live changes")

import subprocess
subprocess.run([sys.executable, str(base/"scripts/patch_matched_tones.py"), str(root)], check=True)
