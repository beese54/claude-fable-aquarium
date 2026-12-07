"""Run a job that makes one file per frame so that it can be stopped at any
moment and started again without losing more than the frame in hand.

  python run_frames.py --frames 1-3260 --out "renders/{frame:05d}.exr" \
      --cmd "blender -b scene.blend -o renders/##### -s {first} -e {last} -a" \
      --log renders/run.log --lock myfilm --chunk 40

  python run_frames.py ... --estimate     # make one frame, then four more, and report start-up, seconds a frame and the total
  python run_frames.py ... --status       # how far it is; changes nothing (the same command with --status; --cmd may be left out)

Run it from the job's own folder: --out, --log and the command are relative to
where you are. --out must name the files the command really writes.

What it does:
  - Finds the frames whose output file is missing (or smaller than --min-bytes).
  - Runs --cmd over them in chunks of consecutive frames. In the command,
    {first} and {last} are the chunk's first and last frame, {frame} is the
    same as {first} (use it with --chunk 1), {step} is the step.
  - After each chunk, counts what now exists, appends one line to the log with
    the rate and the time left, and carries on. A chunk that makes nothing
    twice running stops the job (the command is broken, not slow).
  - Holds a lock (a file named after --lock, in the system's temp folder unless
    --lock-dir says otherwise), so a second job with the same lock name waits
    its turn (--wait) or refuses. A lock left by a killed run is seen as free.
  - After a stop that was not clean, the newest file of the chunk in hand is
    deleted and made again, because it may have been cut off mid-write. If the
    command outlived the runner that started it, the next run waits for it.
  - With --min-free-gb it waits, before each chunk, until that much memory is
    free (needs the psutil package, and says so if it is missing).
  - --min-bytes N counts a smaller output file as missing; set it to about half
    a normal frame's size so a file cut short is made again.

Exit code of a run: 0 all frames exist, 1 some are missing, 2 another job holds
the lock. --status and --estimate exit 0 when they could report.
The command's own output goes to <log>.out.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def parse_frames(spec, step):
    """'1-100' or '1-100,200-250' or '7' -> sorted list, taking every `step`th of each range."""
    out = []
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        out.extend(range(int(a), int(b or a) + 1, step))
    return sorted(set(out))


def alive(pid):
    """Is a process with this id running? (Never use os.kill(pid, 0) on Windows: it ends the process.)"""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, int(pid))            # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return code.value == 259                              # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def dur(seconds):
    """A length of time in words a person can use."""
    if seconds < 90:
        return f"about {seconds:.0f} s"
    if seconds < 5400:
        return f"about {seconds / 60:.0f} min"
    return f"about {seconds / 3600:.1f} hours"


class Lock:
    def __init__(self, name, folder=None):
        self.path = Path(folder or tempfile.gettempdir()) / f"{name}.lock"

    def holder(self):
        try:
            pid = int(self.path.read_text().split()[0])
        except (OSError, ValueError, IndexError):
            return None
        return pid if alive(pid) else None

    def take(self, wait, say):
        told = False
        while True:
            pid = self.holder()
            if pid is None:
                self.path.write_text(f"{os.getpid()} {time.strftime('%Y-%m-%d %H:%M:%S')}")
                return True
            if not wait:
                return False
            if not told:
                say(f"waiting for the job holding lock {self.path.name} (pid {pid})")
                told = True
            time.sleep(15)

    def release(self):
        try:
            if int(self.path.read_text().split()[0]) == os.getpid():
                self.path.unlink()
        except (OSError, ValueError, IndexError):
            pass


def free_gb():
    try:
        import psutil
        return psutil.virtual_memory().available / 2 ** 30
    except ImportError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", required=True, help="e.g. 1-3260 or 1-100,200-250")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--out", required=True, help="output file pattern with {frame}, e.g. renders/{frame:05d}.exr")
    ap.add_argument("--cmd", help="command to run for a chunk, with {first} {last} {frame} {step}")
    ap.add_argument("--log", required=True, help="progress log (appended)")
    ap.add_argument("--lock", default="heavy-job", help="jobs sharing a lock name never run together; keep the default so every heavy job on the machine shares one")
    ap.add_argument("--lock-dir", help="folder for the lock file (default: the system's temp folder)")
    ap.add_argument("--wait", action="store_true", help="wait for the lock instead of refusing")
    ap.add_argument("--chunk", type=int, default=25, help="most frames given to one run of the command")
    ap.add_argument("--min-bytes", type=int, default=1, help="an output smaller than this counts as missing")
    ap.add_argument("--min-free-gb", type=float, default=0, help="wait before each chunk until this much memory is free")
    ap.add_argument("--estimate", action="store_true", help="make one frame, then four more, and report start-up, seconds a frame and the total")
    ap.add_argument("--status", action="store_true", help="report progress and exit")
    a = ap.parse_args()

    frames = parse_frames(a.frames, a.step)
    log = Path(a.log)
    state = log.with_suffix(log.suffix + ".state")
    lock = Lock(a.lock, a.lock_dir)
    if a.min_free_gb and free_gb() is None:
        sys.exit("--min-free-gb needs the psutil package (pip install psutil); without it the check would silently do nothing")

    def out_of(f):
        return Path(a.out.format(frame=f))

    def missing():
        return [f for f in frames if not (out_of(f).is_file() and out_of(f).stat().st_size >= a.min_bytes)]

    def say(msg):
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def newest():
        """(frame, time written) of the output file written last, or None."""
        have = [f for f in frames if out_of(f).is_file()]
        if not have:
            return None
        f = max(have, key=lambda x: out_of(x).stat().st_mtime)
        return f, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(out_of(f).stat().st_mtime))

    def read_state():
        try:
            return json.loads(state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    if a.status:
        left = missing()
        st = read_state()
        pid = lock.holder()
        orphan = st.get("child") and not pid and alive(st["child"])
        print(f"{len(frames) - len(left)} of {len(frames)} frames exist, {len(left)} missing" + (f" (next: {left[0]})" if left else ": ALL DONE"))
        last = newest()
        if last:
            print(f"last file written: frame {last[0]} at {last[1]}")
        print(f"lock {lock.path.name}: " + (f"held by pid {pid}, so a job is running" if pid else
                                            "no runner holds it, but a command is still running (next line)" if orphan else "free, so nothing is running"))
        if st.get("rate") and left:
            print(f"last measured rate {st['rate']:.1f} s a frame: {dur(len(left) * st['rate'])} left while it runs")
        if st.get("in_hand") and not pid:
            print(f"the last run stopped without finishing frames {st['in_hand'][0]}-{st['in_hand'][-1]} (not a clean stop); the time of the last file written is when it stopped, to within one frame")
        if orphan:
            print(f"the command that run started is still going by itself (pid {st['child']}). Starting again is safe: the runner waits for it to end first")
        if log.is_file():
            print("last log lines:")
            for line in log.read_text(encoding="utf-8", errors="replace").splitlines()[-4:]:
                print("  " + line)
        sys.exit(0)

    if not a.cmd:
        ap.error("--cmd is needed unless --status is given")
    if not lock.take(a.wait, say):
        print(f"another job holds lock {lock.path.name} (pid {lock.holder()}); one heavy job at a time. Use --wait to queue behind it.")
        sys.exit(2)
    try:
        st = read_state()
        if st.get("child") and alive(st["child"]):             # the runner was stopped but its command lived on
            say(f"the command started by the last run is still running (pid {st['child']}); waiting for it to end")
            while alive(st["child"]):
                time.sleep(5)
        hand = [f for f in st.get("in_hand", []) if out_of(f).is_file()]
        if hand:                                               # the last run was cut off: its newest file may be half written
            cut = max(hand, key=lambda f: out_of(f).stat().st_mtime)
            when = time.strftime("%H:%M:%S", time.localtime(out_of(cut).stat().st_mtime))
            out_of(cut).unlink()
            say(f"the last run did not stop cleanly; it had made {len(hand)} frames of its chunk ({hand[0]}-{hand[-1]}). "
                f"Frame {cut}, written at {when}, was the last and will be made again")
        left = missing()
        say(f"start: {len(frames)} frames, {len(left)} to make")
        duds, timings = 0, []
        while left:
            size = a.chunk if not a.estimate else (1 if not timings else 4)
            run = [left[0]]                                    # a chunk of consecutive missing frames
            while len(run) < size and len(run) < len(left) and left[len(run)] == run[-1] + a.step:
                run.append(left[len(run)])
            if a.min_free_gb:
                told = False
                while (free_gb() or a.min_free_gb) < a.min_free_gb:
                    if not told:
                        say(f"waiting: {free_gb():.1f} GB of memory free, {a.min_free_gb:g} needed")
                        told = True
                    time.sleep(30)
            cmd = a.cmd.format(first=run[0], last=run[-1], frame=run[0], step=a.step)
            for f in run:
                out_of(f).parent.mkdir(parents=True, exist_ok=True)
            t0 = time.time()
            with open(str(log) + ".out", "a", encoding="utf-8", errors="replace") as fh:
                proc = subprocess.Popen(cmd, shell=True, stdout=fh, stderr=subprocess.STDOUT)
                state.write_text(json.dumps({**st, "in_hand": run, "child": proc.pid}), encoding="utf-8")
                rc = proc.wait()
            took = time.time() - t0
            now_left = missing()
            made = len(left) - len(now_left)
            if made:
                st["rate"] = took / made
                duds = 0
            else:
                duds += 1
            st["in_hand"], st["child"] = [], None
            state.write_text(json.dumps(st), encoding="utf-8")
            eta = f", {dur(len(now_left) * st['rate'])} left" if st.get("rate") and now_left else ""
            say(f"frames {run[0]}-{run[-1]}: exit {rc}, {made} made in {took:.0f} s" + (f" ({took / made:.1f} s a frame)" if made else "") + f", {len(now_left)} missing{eta}")
            left = now_left
            if a.estimate:
                if not made:
                    say(f"the command made nothing; see {log}.out")
                    sys.exit(1)
                timings.append((made, took))
                if len(timings) == 2 or not left:
                    (n1, t1), (n2, t2) = timings[0], timings[-1]
                    per = max((t2 - t1) / (n2 - n1), 0.0) if n2 > n1 else t1
                    start = max(t1 - per * n1, 0.0)
                    total = len(left) * per + -(-len(left) // a.chunk) * start
                    say(f"estimate: start-up {start:.0f} s a chunk, {per:.1f} s a frame; the {len(left)} frames left, in chunks of {a.chunk}, "
                        f"will take {dur(total)}. The {sum(n for n, _ in timings)} frames just made are kept and count as done")
                    sys.exit(0)
                continue
            if duds >= 2:
                say(f"two chunks running made nothing; stopping. See {log}.out for the command's output")
                break
        say("ALL DONE" if not left else f"INCOMPLETE: {len(left)} missing; run the same command again to continue")
        sys.exit(0 if not left else 1)
    finally:
        lock.release()


if __name__ == "__main__":
    main()
