"""Apply exact changes to already prepared pinned rtl_433 source."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1])
base=Path(__file__).resolve().parent.parent
def replace(s,a,b):
 if s.count(a)!=1:raise SystemExit("Unexpected patch layout: "+a)
 return s.replace(a,b)
p=root/"src/r_flow.c"
s=p.read_text()
s=replace(s,'#include "fatal.h"','#include "fatal.h"\n#include "wisu_matched_tones.inc"')
s=replace(s,'    return push_sdr_flow(cfg, NULL, 0);','    int result = push_sdr_flow(cfg, NULL, 0);\n    wisu_rx_reset();\n    return result;')
s=replace(s,'    get_time_now(&demod->now);\n\n    demod->frame_start_ago','    wisu_rx_reset();\n    get_time_now(&demod->now);\n\n    demod->frame_start_ago')
s=replace(s,'    int process_frame = 1;','    int wisu_events = 0;\n    int process_frame = 1;')
s=replace(s,'    // age the frame position if there is one','    wisu_events = wisu_rx_feed(cfg, iq_buf, len);\n\n    // age the frame position if there is one')
if s.count('return d_events;')!=2:raise SystemExit("Unexpected return layout")
s=s.replace('return d_events;', 'return d_events < 0 ? d_events : d_events + wisu_events;')
p.write_text("/* Modified for WisuAlarm receiver (matched-tone reception), 2026-12-29. */\n" + s)
shutil.copyfile(base/'src/wisu_matched_tones.inc',root/'src/wisu_matched_tones.inc')
p=root/'src/devices/wisu.c'
p.write_text(replace(p.read_text(),'"frame_format", "integrity", NULL','"frame_format", "integrity", "receiver_path", NULL'))
