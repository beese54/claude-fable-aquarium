"""Assemble the film in short pieces and join them, for a machine where one long
assembly gets stopped (16 GB of memory, and a guard that ends background jobs
when it runs low). Each piece is a foreground job of a few minutes; finished
pieces are kept, so the work can stop and carry on at any point.

  python src/comp/assemble_pieces.py status                  # which pieces exist, is the soundtrack current
  python src/comp/assemble_pieces.py piece                   # assemble the next missing piece (about 4.5 minutes for 210 frames)
  python src/comp/assemble_pieces.py piece --n 7             # assemble piece 7 again
  python src/comp/assemble_pieces.py join --out output/aquarium_dream.mp4     # join the pieces and add the sound
  python src/comp/assemble_pieces.py preview --src output/aquarium_dream.mp4 --out review/NN_preview.mp4 --mb 27

Run `piece` once per call, in the foreground, until `status` shows none missing.
Run `python src/comp/audio.py --no-report` first whenever the cut has changed.

Pieces live in <work>/pieces/<frames>/. Each piece's file name carries a key: a
hash of the code that draws a frame and of exactly what that piece shows (its
source frames, framings and captions). So a piece made for an earlier cut is
never joined into a later one, and after a small change (one caption retimed)
only the pieces that differ are missing and need making again.
--frames sets the piece length (default 210). --range A-B limits everything to
those output frames (for a test; joined without sound).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
import paths  # noqa: E402
import timeline  # noqa: E402

DRAWS_A_FRAME = ["src/timeline.py", "src/comp/assemble.py", "src/comp/composite.py", "src/colour.py", "src/camera_move.py"]
SOUND = paths.WORK / "audio" / "soundtrack.wav"
LOCK = Path(tempfile.gettempdir()) / "aquarium-heavy-job.lock"


def code_key():
    h = hashlib.sha1()
    for rel in DRAWS_A_FRAME:
        h.update((paths.REPO / rel).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def piece_key(tl, cut, f0, f1, code):
    """What decides the pixels of output frames f0..f1: the drawing code, the timeline
    apart from the cut, and for each frame its source frame and framing, plus every
    caption that touches the piece."""
    rest = {k: v for k, v in tl.items() if k not in ("edit", "captions")}
    shown = [(cut.src_at(j)[1], cut.window_at(j)) for j in range(f0, f1 + 1)]
    caps = [{k: v for k, v in c.items() if k != "at"} for c in cut.captions() if c["start"] <= f1 and c["end"] > f0]
    blob = json.dumps([code, rest, shown, caps], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:10]


def frames_in(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip().split(",")[0])
    except ValueError:
        return -1


def seconds_of(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip())


def blender_running():
    if sys.platform != "win32":
        return False
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq blender.exe", "/NH"], capture_output=True, text=True)
    return "blender.exe" in r.stdout.lower()


def sound_state(total, fps):
    """'' if the soundtrack fits the cut, else what is wrong with it."""
    if not SOUND.is_file():
        return "there is no soundtrack"
    with wave.open(str(SOUND)) as w:
        secs = w.getnframes() / w.getframerate()
    if abs(secs - total / fps) > 0.05:
        return f"the soundtrack is {secs:.2f} s but the cut is {total / fps:.2f} s"
    if SOUND.stat().st_mtime < (paths.CONFIG / "timeline.json").stat().st_mtime:
        return "the soundtrack is older than config/timeline.json"
    return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["status", "piece", "join", "preview"])
    ap.add_argument("--frames", type=int, default=210, help="output frames in a piece")
    ap.add_argument("--range", help="first-last output frames, inclusive, for a test")
    ap.add_argument("--n", type=int, help="piece: which piece (default the first one missing)")
    ap.add_argument("--out", help="join, preview: the file to write")
    ap.add_argument("--src", help="preview: the film to make a preview of")
    ap.add_argument("--mb", type=float, default=27.0, help="preview: target size in MB (a phone upload allows 30)")
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--force", action="store_true", help="piece: run even though Blender is running")
    a = ap.parse_args()
    fps = paths.timeline()["fps"]

    if a.command == "preview":
        if not a.src or not a.out:
            ap.error("preview needs --src and --out")
        secs = seconds_of(a.src)
        rate = int(a.mb * 8000 / secs - 128)
        log = str(Path(tempfile.gettempdir()) / "aquarium_preview_pass")
        base = ["ffmpeg", "-v", "error", "-y", "-i", a.src, "-c:v", "libx264", "-preset", "slow", "-b:v", f"{rate}k", "-passlogfile", log]
        subprocess.check_call(base + ["-pass", "1", "-an", "-f", "null", os.devnull])
        subprocess.check_call(base + ["-pass", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", a.out])
        print(f"wrote {a.out}: {Path(a.out).stat().st_size / 1e6:.1f} MB at {rate} kbit/s video, {secs:.2f} s")
        return

    tl = paths.timeline()
    cut = timeline.Cut(tl)
    total = cut.total
    first, last = (int(v) for v in a.range.split("-")) if a.range else (0, total - 1)
    folder = paths.WORK / "pieces" / str(a.frames)
    pieces = [(k, min(last + 1, k + a.frames) - 1) for k in range(first, last + 1, a.frames)]
    code = code_key()
    keys = [piece_key(tl, cut, f0, f1, code) for f0, f1 in pieces]
    name = lambda i: folder / f"p_{pieces[i][0]:05d}-{pieces[i][1]:05d}_{keys[i]}.mp4"  # noqa: E731
    done = [name(i).is_file() for i in range(len(pieces))]

    if a.command == "status":
        print(f"cut: {total} frames, {total / fps:.2f} s; pieces of {a.frames} frames in {folder}")
        for i, (f0, f1) in enumerate(pieces):
            print(f"  piece {i:2d}  frames {f0:5d}-{f1:5d}  {'done' if done[i] else 'MISSING'}")
        missing = len(pieces) - sum(done)
        print(f"{sum(done)} of {len(pieces)} pieces done" + (f"; {missing} to make, about {missing * 4.5 * a.frames / 210:.0f} minutes" if missing else ""))
        bad = sound_state(total, fps)
        print("soundtrack: " + (f"NOT READY, {bad}. Run: python src/comp/audio.py --no-report" if bad else "fits this cut"))
        return

    if a.command == "piece":
        i = a.n if a.n is not None else next((k for k, d in enumerate(done) if not d), None)
        if i is None:
            print("every piece is done; run: python src/comp/assemble_pieces.py join --out <file>")
            return
        if blender_running() and not a.force:
            sys.exit("Blender is running. One heavy job at a time: wait for it, or pass --force if it is idle.")
        if LOCK.is_file() and time.time() - LOCK.stat().st_mtime < 900:
            sys.exit(f"another piece seems to be assembling ({LOCK} is under 15 minutes old). One at a time.")
        folder.mkdir(parents=True, exist_ok=True)
        LOCK.write_text(str(os.getpid()))
        try:
            f0, f1 = pieces[i]
            part = folder / f"part_{pieces[i][0]:05d}.mp4"
            t0 = time.time()
            subprocess.check_call([sys.executable, str(SRC / "comp" / "assemble.py"), "--range", f"{f0}-{f1}", "--crf", str(a.crf),
                                   "--no-audio", "--out", str(part)])
            got = frames_in(part)
            if got != f1 - f0 + 1:
                sys.exit(f"piece {i} has {got} frames, expected {f1 - f0 + 1}; left as {part}")
            part.replace(name(i))
            left = len(pieces) - sum(done) - (0 if done[i] else 1)
            print(f"piece {i} done: frames {f0}-{f1} in {time.time() - t0:.0f} s; {left} pieces left")
        finally:
            LOCK.unlink(missing_ok=True)
        return

    if a.command == "join":
        if not a.out:
            ap.error("join needs --out")
        if not all(done):
            sys.exit(f"{len(pieces) - sum(done)} pieces are missing; run `piece` until `status` shows none missing")
        bad = "" if a.range else sound_state(total, fps)
        if bad:
            sys.exit(f"{bad}. Run: python src/comp/audio.py --no-report")
        lst = folder / "list.txt"
        lst.write_text("".join(f"file '{name(i).as_posix()}'\n" for i in range(len(pieces))), encoding="utf-8")
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst)]
        if a.range:
            cmd += ["-c", "copy", "-movflags", "+faststart", a.out]
        else:
            cmd += ["-i", str(SOUND), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-shortest", "-movflags", "+faststart", a.out]
        subprocess.check_call(cmd)
        got, want = frames_in(a.out), last - first + 1
        if got != want:
            sys.exit(f"{a.out} has {got} frames, expected {want}")
        print(f"wrote {a.out}: {got} frames, {seconds_of(a.out):.2f} s, {Path(a.out).stat().st_size / 1e6:.1f} MB" + (" (no sound: a test range)" if a.range else ""))


if __name__ == "__main__":
    main()
