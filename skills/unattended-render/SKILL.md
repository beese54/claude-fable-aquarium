---
name: unattended-render
description: Run a job that takes hours or days on one workstation or laptop without losing it - a 3D render, a frame sequence, a long simulation, a batch encode, a big data or training run. Covers timing one unit before promising a date, checking the machine will stay awake, making the job resumable with one output file per unit, keeping to one heavy job at a time, watching it without babysitting, and what to do when it stops. Use this whenever a task will run for more than about ten minutes in the background, whenever the user says they will leave the machine, go to sleep or "let it run overnight", when a background job was killed, stopped or "ran out of memory", or before starting any render of more than a handful of frames. Includes a Windows pre-check script and a resumable frame runner.
---

# Run a long job unattended

A long job fails in dull ways: the machine sleeps, the lid closes, an update restarts it, memory runs out and something kills the process, or the session that started it is gone. None of these is interesting and each can cost hours. This skill makes the loss from any of them a few minutes.

It comes from a render of 3,260 path-traced frames on a 16 GB laptop: about 84 hours of rendering inside 6.6 days of wall time, through five low-memory stops, a seven-hour sleep when the lid was closed and one restart by Windows Update. No finished frame was lost, because every rule below was in place by the end. Most were not at the start.

Do steps 1 and 2 first, then send the owner one message with the time it will take, what the machine check found and what they need to do, and get their go-ahead for this job.

## 1. Time it before promising anything

Before starting, and before telling anyone how long it will take:

1. Run the job for a few units at final quality and record the seconds. With the bundled runner (step 3), `--estimate` makes one frame, then four more, and reports the start-up cost, the seconds a frame and the total for what is left. Separating the two matters: a renderer that took 75 s to load made a one-frame timing nearly four times too high. The frames it makes are kept and count as done.
2. Time every scene or input, not the one you happened to pick; they can differ by a factor of two.
3. Give the owner the total in hours (or minutes), not a per-frame figure.

## 2. Check the machine

On Windows run the bundled pre-check. It reads settings and changes nothing:

```powershell
powershell -ExecutionPolicy Bypass -File "<this skill's folder>\scripts\preflight.ps1" -OutDir <where the job writes> -NeedGB 4 -NeedDiskGB 20
```

`-NeedGB` is the free memory the job needs to start (4 was the working figure for one path-traced scene on a 16 GB machine; use what the job used while you timed it, plus a margin). `-NeedDiskGB` is the size of one output file times the number of files, plus a margin.

It reports mains power, sleep and hibernate timeouts, what closing the lid does, a pending restart, whether Windows Update is paused, free memory, GPU memory, free disk and any renderer already running. Each `WARN` line is something to tell the owner.

On macOS or Linux check the same things by hand: sleep settings (`pmset -g`, or the desktop's power settings), pending updates, free memory (`vm_stat`, `free -h`) and disk (`df -h`); `caffeinate -i <command>` or `systemd-inhibit <command>` keeps the machine awake for one command.

**Do not change power or update settings yourself.** They are the owner's, and a laptop left unable to sleep is their problem later. Tell them what you found and what you recommend, and let them choose. What usually has to be said:

- Keep it plugged in and keep the lid open.
- Keep this session open. If the machine restarts, nothing runs until they reopen it and say "continue".
- An update may restart the machine on a job longer than a day unless they pause updates.

## 3. Make the job resumable

The job must be safe to kill at any moment:

- **One output file per unit**, named by its number.
- **Skip what exists.** Starting the same command again continues where it stopped.
- **A log line per chunk** with a timestamp, so progress and the time of any stop can be read afterwards.
- **A lock**, so a second heavy job cannot start beside it by accident.

`scripts/run_frames.py` gives any command these properties. Change to the job's own folder and call the script by its full path, because `--out`, `--log` and the command are all relative to where you are (one line, so it pastes into PowerShell as well as a Unix shell):

```bash
python "<this skill's folder>/scripts/run_frames.py" --frames 1-3260 --out "renders/{frame:05d}.exr" --cmd "blender -b scene.blend -o renders/##### -s {first} -e {last} -a" --log renders/run.log --chunk 40
```

- `--out` is how the runner knows a frame is done. It must name the files the command really writes; if it does not, the runner sees nothing made and stops after two chunks.
- `{first}` and `{last}` are the first and last frame of a chunk of consecutive missing frames; `{frame}` is the same as `{first}`, for commands that take one frame (use `--chunk 1`).
- `--chunk` is how many frames one run of the command gets. Larger chunks pay start-up less often; smaller chunks lose less to a crash. 25 to 50 suits a renderer with a slow start.
- `--estimate` is the timing run of step 1.
- `--status` is the same command with `--status` added (`--cmd` may be left out). It reports how many frames exist, the last file written and when, whether a job is running, the last measured rate and the last log lines. It changes nothing, so it is safe at any time.
- `--min-free-gb 4` waits before each chunk until that much memory is free. It needs the `psutil` package and says so if it is missing.
- `--min-bytes N` counts a smaller output file as missing. Set it to about half the size of a normal frame, so a file cut short is made again.
- `--lock` names the lock; leave it at its default (`heavy-job`) so that every heavy job on the machine shares one. The lock is a small file in the system's temp folder (`--lock-dir` puts it elsewhere). A lock left behind by a killed run is recognised as free.
- After a stop that was not clean it deletes the newest file of the chunk in hand and makes it again, because that file may have been cut off mid-write. If the command outlived the runner (a killed shell can leave the renderer running), the next run waits for it instead of starting a second one.
- A run exits 0 when every frame exists, 1 when some are missing, 2 when another job holds the lock. `--status` and `--estimate` exit 0 whenever they could report.
- The log gets one line per finished chunk. For the time of a stop inside a chunk, `--status` gives the last file written and when.

If the project already has its own runner, check it has the same four properties rather than replacing it.

## 4. One heavy job at a time

Two renders, or a render and a video assembly, do not fit in 16 GB, and when memory runs critically low the tool running the jobs may stop all of them, not just the newest.

- Every heavy job run through the runner with the default lock name queues behind the others (`--wait`) or refuses to start.
- Subagents count. Do not have several of them rendering, encoding or assembling at once, and do not start a long job while they are iterating on test renders.
- Never send two heavy commands in one message. Chain them in sequence in one command, or wait for the first.
- If a renderer runs out of GPU memory when sharing the card, move its denoiser to the CPU or stop sharing the card.

## 5. Start it, and write down that you did

Before starting, write down in the project's ledger or task file (or, if there is none, a `render_ledger.md` beside the log): the exact command, the log path, the estimate, what you told the owner and the permission they gave, with its limits. A session that is summarised or restarted mid-job has only that record to go on.

Then start the job with your shell tool's background mode and add the start time to the record. A job started this way lives only as long as the session, which is why the owner is asked to keep the session open.

## 6. Watch it without babysitting

- Check with `--status` or the log, not by reading the job's full output.
- If you schedule a check-in, make it long (every hour or two for a job of days). Each check should answer three questions: is the log still advancing, how many units are left, and is the last file written whole.
- Do other work that is light. Stills, documents and planning are fine; anything that renders or encodes waits.

## 7. When it stops

Find out why before doing anything:

| What the log and the machine show | Cause |
|---|---|
| The job's process is gone, the session says background work was stopped for low memory | Low-memory guard |
| A gap in the log's timestamps, then it carries on by itself | The machine slept (on Windows, `powercfg /sleepstudy` or the System event log says why) |
| The session itself was closed; uptime is short | A restart, usually an update |
| The command's own output ends in an error | A crash: read `<log>.out` |
| The runner's process ended with no error of its own (the tool reports the background task as failed or killed) | Something outside ended it: a person, a guard, a closed terminal |

Then:

1. **Report it** to the owner: when it stopped (the last file written, from `--status`), why, how far it got.
2. **Check before restarting:** run `--status`. If it says the command is still going by itself (a killed runner can leave the renderer running), you do not need to end it: the next run waits for it. Check free memory with the pre-check, or pass `--min-free-gb` so the runner waits for it (4 GB was the working threshold on a 16 GB machine).
3. **Restart only inside the permission you were given.** A go-ahead to resume one job after a stop does not cover a different job, and does not cover the next stop unless they said it does. If you have no standing permission, wait to be asked.
4. **Record the stop and the restart** in the ledger with times and frame counts.

If the tool that runs your commands kills background jobs under memory pressure and does not kill foreground ones, a job that keeps being stopped can be run as a series of foreground pieces, each well inside the foreground time limit (pieces of about five minutes worked against a ten-minute limit), one at a time. Slower to drive, but it finishes.

## 8. When it finishes

- Count: `--status` says ALL DONE.
- Check the files written just before and just after each stop are whole: sort the outputs by modified time to find them, then load each one (an image that decodes at its full size is whole; a file much smaller than its neighbours is not).
- If any input changed during the run (a scene, a simulation, a setting), do not mix outputs from before and after. Decide which set is right and redo the other.
- Report honest numbers: hours of actual work and days of wall time, and every stop.
