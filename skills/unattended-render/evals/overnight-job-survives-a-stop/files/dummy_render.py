"""Stand-in for a renderer: writes one small file per frame, slowly."""
import sys
import time
from pathlib import Path

first, last, outdir, pause = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), float(sys.argv[4])
for f in range(first, last + 1):
    time.sleep(pause)
    (outdir / f"{f:05d}.txt").write_text("frame %d\n" % f)
