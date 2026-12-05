"""A second lit plate with the lamp's clamp and cable taken out of the tank.

The 3D scene has no clamp or cable inside the tank, so in the first cut they
simply vanished as the water rose past them. Instead they now leave on purpose:
as the lamp swells just before the water arrives, the filmed plate eases to this
one (src/timeline.py, plate_clear), so the water rises through a tank that is
already clear.

The clamp is refilled row by row from the pixels either side of it, which keeps
the horizontal lines of the glass behind (rim, waterline marks) unbroken; the
cable, which runs across the picture, is bridged down the columns.

  python src/plate/clear_plate.py        # writes <work>/plate/lit_plate_clear.png and a before/after still
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

BOX = (476, 564, 594, 668)                 # x0, y0, x1, y1 of the clamp inside the tank
STEM = (520, 532, 556, 566)                # the lamp's stem between the rim's froth line and the clamp
END = (246, 780, 268, 806)                 # where the cable meets the tank's back corner
# The cable, in pieces: where it runs across the picture it is bridged down the columns, where it runs down, along the rows.
ACROSS = [[(512, 705), (492, 716), (475, 722), (438, 735), (400, 746), (350, 758), (300, 780), (262, 800), (248, 812)],
          [(188, 942), (150, 974), (100, 996)],                                         # seen through the side pane
          [(100, 733), (156, 749), (206, 774), (244, 805)]]                             # and its reflection
DOWN = [[(534, 662), (527, 684), (512, 707)],
        [(250, 811), (241, 855), (219, 905), (188, 944)]]


def masks(shape):
    """(blocks, lines): what is refilled along the rows (clamp, stem, the cable where it runs down)
    and what is bridged down the columns (the cable where it runs across)."""
    blocks = np.zeros(shape[:2], np.uint8)
    for x0, y0, x1, y1 in (BOX, STEM, END):
        blocks[y0:y1, x0:x1] = 255
    lines = np.zeros(shape[:2], np.uint8)
    for line in ACROSS:
        cv2.polylines(lines, [np.array(line, np.int32)], False, 255, 21, cv2.LINE_AA)
    for line in DOWN:
        cv2.polylines(blocks, [np.array(line, np.int32)], False, 255, 23, cv2.LINE_AA)
    lines[blocks > 0] = 0
    return blocks > 0, lines > 0


def fill_runs(img, m, margin=3, sample=4):
    """Refill every masked run of each row with a ramp between the pixels just outside it."""
    out = img.copy()
    for y in np.nonzero(m.any(axis=1))[0]:
        xs = np.nonzero(m[y])[0]
        for r in np.split(xs, np.nonzero(np.diff(xs) > 1)[0] + 1):
            a, b = max(r[0] - margin, sample), min(r[-1] + margin, img.shape[1] - sample - 1)
            left = out[y, a - sample:a].mean(axis=0)
            right = out[y, b + 1:b + 1 + sample].mean(axis=0)
            t = np.linspace(0, 1, b - a + 1, dtype=np.float32)[:, None]
            out[y, a:b + 1] = left * (1 - t) + right * t
    return out


def clear(plate):
    blocks, lines = masks(plate.shape)
    out = plate.astype(np.float32)
    # the cable runs mostly across the picture, so it is bridged down the columns; the clamp, along the rows,
    # which keeps the horizontal lines of the glass behind it unbroken
    out = np.transpose(fill_runs(np.transpose(out, (1, 0, 2)).copy(), lines.T), (1, 0, 2))
    out = fill_runs(out, blocks)
    both = (blocks | lines).astype(np.float32)
    soft = cv2.GaussianBlur(out, (0, 0), 1.4)
    k = cv2.GaussianBlur(both, (0, 0), 2.0)[..., None]
    return out * (1 - k) + soft * k


def main():
    src = paths.PLATE / "lit_plate.png"
    plate = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
    cleared = clear(plate)
    out = paths.PLATE / "lit_plate_clear.png"
    cv2.imwrite(str(out), np.clip(cleared + 0.5, 0, 65535).astype(np.uint16))
    both = np.hstack([plate[380:1000, 0:720], np.clip(cleared, 0, 65535).astype(np.uint16)[380:1000, 0:720]])
    cv2.imwrite(str(paths.PLATE / "lit_plate_clear_check.jpg"), (both / 257).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
