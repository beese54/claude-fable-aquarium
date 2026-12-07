"""Assemble the film in short pieces and join them, for a machine where one long
assembly gets stopped (16 GB of memory, and a guard that ends background jobs
when it runs low). Each piece is a foreground job of a few minutes; finished
pieces are kept, so the work can stop and carry on at any point.

  python src/comp/assemble_pieces.py status                  # which pieces exist, is the soundtrack current
  python src/comp/assemble_pieces.py piece                   # assemble the next missing piece (about 4.5 minutes for 210 frames)
  python src/comp/assemble_pieces.py piece --n 7             # assemble piece 7 again
  python src/comp/assemble_pieces.py join --out output/aquarium_dream.mp4     # join the pieces and add the sound
  python src/comp/assemble_pieces.py preview --src output/aquarium_dream.mp4 --out review/NN_preview.mp4 --mb 27
  python src/comp/assemble_pieces.py patch --out <work>/candidate.mp4        # a small change: only the stretch it touches

Run `piece` once per call, in the foreground, until `status` shows none missing.
Run `python src/comp/audio.py --no-report` first whenever the cut has changed.

`patch` is the quick way for a change that leaves the film's length alone (a
caption retimed or reworded, a framing changed). It compares the cut in
config/timeline.json with the committed one the delivered film was made from,
finds the frames that differ, assembles only the stretch between the film's
nearest keyframes (about 4.5 minutes for 210 frames) and splices it into a copy
of the delivered film; nothing else is re-encoded, and it proves that every
frame outside the stretch decodes identically. It refuses when the length
changes. A stretch longer than --frames is assembled one part per call: run
the same command again until it writes the file.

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


def shown(tl):
    """For each output frame, what decides its pixels apart from the drawing code:
    its source frame, its framing and every caption on it (a caption counts as on
    a frame from two frames before its start to two after its end, for safety)."""
    cut = timeline.Cut(tl)
    caps = [(c["start"] - 2, c["end"] + 2, json.dumps({k: v for k, v in c.items() if k != "at"}, sort_keys=True, default=str))
            for c in cut.captions()]
    out = []
    for j in range(cut.total):
        on = tuple(text for a, b, text in caps if a <= j < b)
        out.append((cut.src_at(j)[1], json.dumps(cut.window_at(j), default=str), on))
    return out


def keyframes(path):
    """Frame numbers at which the film's video can be cut without re-encoding."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=flags", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return [i for i, ln in enumerate(r.stdout.split()) if "K" in ln]


def frame_hashes(path):
    """A hash of every decoded frame, for proving that a spliced film is untouched outside the patch."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v", "-f", "framemd5", "-"], capture_output=True, text=True)
    return [ln.split(",")[-1].strip() for ln in r.stdout.splitlines() if ln and not ln.startswith("#")]


def patch(a, ap, tl, fps):
    """Re-assemble only the stretch of the film that a change touches and splice it
    into a copy of the delivered film, without re-encoding anything else."""
    if not a.out:
        ap.error("patch needs --out (a new file; the delivered film is never written to)")
    film = Path(a.film)
    if Path(a.out).resolve() == film.resolve():
        sys.exit("--out must not be the delivered film; make a candidate, check it, then copy it over")
    old = subprocess.run(["git", "-C", str(paths.REPO), "show", f"{a.base}:config/timeline.json"], capture_output=True)
    if old.returncode:
        sys.exit(f"cannot read config/timeline.json at {a.base}: {old.stderr.decode(errors='replace').strip()}")
    old_tl = json.loads(old.stdout.decode("utf-8-sig"))
    rest = lambda t: {k: v for k, v in t.items() if k not in ("edit", "captions")}  # noqa: E731
    if rest(old_tl) != rest(tl):
        sys.exit("something other than the edit list and the captions differs from the committed timeline; a patch cannot cover that. Use `piece` and `join`.")
    before, after = shown(old_tl), shown(tl)
    if len(before) != len(after):
        sys.exit(f"the film's length changes ({len(before)} to {len(after)} frames), so the sound and every later frame move. Use `piece` and `join`.")
    changed = [j for j in range(len(after)) if before[j] != after[j]]
    if not changed:
        sys.exit(f"the cut in config/timeline.json shows the same frames as the one at {a.base}; there is nothing to patch")
    total = len(after)
    if frames_in(film) != total:
        sys.exit(f"{film} has {frames_in(film)} frames but the cut at {a.base} has {total}; it was not made from that cut")
    keys = keyframes(film)
    start = max(k for k in keys if k <= changed[0])
    end = min((k for k in keys if k > changed[-1]), default=total)
    new_sound = any(before[j][0] != after[j][0] for j in changed)        # different source frames: the sound may follow them
    print(f"frames {changed[0]}-{changed[-1]} change ({len(changed)} frames); the film can be cut at {start} and {end}, "
          f"so frames {start}-{end - 1} are assembled again: {end - start} frames, about {(end - start) * 4.5 / 210:.1f} minutes")
    if len(changed) < 0.5 * (changed[-1] - changed[0] + 1) and end - start > 2 * a.frames:
        print("note: the changes are in separate places and everything between them is assembled too; two patches (one change at a time) would be quicker")
    sig = hashlib.sha1(json.dumps([code_key(), after[start:end], film.stat().st_size, start, end], default=str).encode()).hexdigest()[:10]
    folder = paths.WORK / "pieces" / f"patch_{sig}"
    folder.mkdir(parents=True, exist_ok=True)
    parts = [(k, min(end, k + a.frames) - 1) for k in range(start, end, a.frames)]
    name = lambda f0, f1: folder / f"part_{f0:05d}-{f1:05d}.mp4"  # noqa: E731
    missing = [p for p in parts if not name(*p).is_file()]
    if missing:
        if blender_running() and not a.force:
            sys.exit("Blender is running. One heavy job at a time: wait for it, or pass --force if it is idle.")
        if LOCK.is_file() and time.time() - LOCK.stat().st_mtime < 900:
            sys.exit(f"another piece seems to be assembling ({LOCK} is under 15 minutes old). One at a time.")
        f0, f1 = missing[0]
        LOCK.write_text(str(os.getpid()))
        try:
            tmp = folder / f"tmp_{f0:05d}.mp4"
            t0 = time.time()
            subprocess.check_call([sys.executable, str(SRC / "comp" / "assemble.py"), "--range", f"{f0}-{f1}", "--crf", str(a.crf),
                                   "--no-audio", "--out", str(tmp)])
            if frames_in(tmp) != f1 - f0 + 1:
                sys.exit(f"the part has {frames_in(tmp)} frames, expected {f1 - f0 + 1}; left as {tmp}")
            tmp.replace(name(f0, f1))
            print(f"assembled frames {f0}-{f1} in {time.time() - t0:.0f} s")
        finally:
            LOCK.unlink(missing_ok=True)
        if len(missing) > 1:
            print(f"{len(missing) - 1} more parts to assemble: run the same command again")
            return
    if new_sound:
        bad = sound_state(total, fps)
        if bad:
            sys.exit(f"the change moves source frames, so the sound may change, and {bad}. Run: python src/comp/audio.py --no-report")
    lst = folder / "list.txt"
    items = []
    if start > 0:
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", str(film), "-map", "0:v", "-c", "copy", "-frames:v", str(start), str(folder / "head.mp4")])
        items.append(folder / "head.mp4")
    items += [name(*p) for p in parts]
    if end < total:
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-ss", f"{end / fps:.6f}", "-i", str(film), "-map", "0:v", "-c", "copy", str(folder / "tail.mp4")])
        items.append(folder / "tail.mp4")
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in items), encoding="utf-8")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst)]
    if new_sound:
        cmd += ["-i", str(SOUND), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest"]
    else:
        cmd += ["-i", str(film), "-map", "0:v", "-map", "1:a", "-c", "copy"]            # the delivered film's own sound, untouched
    subprocess.check_call(cmd + ["-movflags", "+faststart", a.out])
    got = frames_in(a.out)
    if got != total:
        sys.exit(f"{a.out} has {got} frames, expected {total}")
    h_old, h_new = frame_hashes(film), frame_hashes(a.out)
    differ = [j for j in range(total) if (j < start or j >= end) and h_old[j] != h_new[j]]
    if len(h_old) != total or len(h_new) != total or differ:
        sys.exit(f"the candidate differs from the delivered film outside the patch (first at frame {differ[0] if differ else '?'}); do not use it")
    same_inside = sum(h_old[j] == h_new[j] for j in range(start, end))
    print(f"wrote {a.out}: {got} frames, {seconds_of(a.out):.2f} s, {Path(a.out).stat().st_size / 1e6:.1f} MB")
    sound = "regenerated" if new_sound else "the delivered film's, copied"
    print(f"every one of the {total - (end - start)} frames outside {start}-{end - 1} decodes identically to {film.name}; "
          f"inside it {end - start - same_inside} frames differ; sound: {sound}")
    print(f"next: python src/qa/checks.py --video {a.out}   then look at the changed stretch before copying it over {film.name}")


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
    ap.add_argument("command", choices=["status", "piece", "join", "preview", "patch"])
    ap.add_argument("--film", default=str(paths.OUTPUT / "aquarium_dream.mp4"), help="patch: the delivered film to splice into (it is only read)")
    ap.add_argument("--base", default="HEAD", help="patch: the commit whose config/timeline.json the delivered film was made from")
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
    if a.command == "patch":
        patch(a, ap, tl, fps)
        return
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
