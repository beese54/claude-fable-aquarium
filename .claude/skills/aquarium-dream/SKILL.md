---
name: aquarium-dream
description: How to pick up the Aquarium Dream project (this repository) and work on it without rediscovering anything - changing the film's cut or captions, re-assembling the film in pieces, regenerating the sound, running the checks and their self-test, exporting the shorts, making a phone preview, updating the GitHub release, rendering a still, changing or adding an aquascape, or re-rendering. Use this at the start of any work in this repository, and whenever the user mentions the film, the short, the tank, a scape, the timeline, the cut, the captions, the fish or the release, even if the request looks small.
---

# Aquarium Dream: working on this project

A 92-second portrait film: the owner's phone clip of an empty 30 cm glass tank, which then comes to life as ten rendered aquascapes with one shoal of neon tetras swimming through all of them. Version 1.0 is released. The film scores 7.5 out of 10 against the owner's bar of 8; the 19-second short scores 8.0.

## Before you start

**The owner's request comes first.** Do what they asked; this skill tells you how. (`how_to_resume` in the ledger, which says to find the first unfinished task, applies only when the owner says "continue" with nothing else.)

**Check nothing else is going on:** `git status --short` (another session may be working here), and no Blender running.

**Read what the job needs, not everything:**

| For | Read |
|---|---|
| Any job | The standing rules below; the last three or four `notes` at the end of `progress_tracking.json` |
| A change to the film | `tasks/lessons.md` from "Design for where it will be watched" onward; "Where the film stands" in `review/scorecard.md` |
| Being asked how good it is, or what would improve it | `review/scorecard.md`, sections "Where the film stands" and "What the last half point would take" |
| Scapes, stills, renders | `src/blender/README.md` |
| How the pipeline works | `README.md` |

The owner's general working rules (plan first for anything non-trivial, a task list in `tasks/todo.md`, lessons after every correction, one commit per task with the ledger kept in step) apply here as everywhere.

## Where things are

| What | Where |
|---|---|
| Code, configuration, the finished films | this repository |
| The cut and the captions | `config/timeline.json` (`edit` and `captions`) |
| Everything heavy | the work folder, `%LOCALAPPDATA%\aquarium_dream` (set in `config/paths.json`). In Git Bash write it `"$LOCALAPPDATA/aquarium_dream/..."`; below it is `<work>` |
| The 3,260 rendered frames, 2160x3840 EXR | `<work>\renders\<scape>\NNNNN.exr`. About 84 hours of rendering. Never delete or overwrite them |
| The filmed plate and its measurements | `<work>\plate\` |
| The soundtrack | `<work>\audio\soundtrack.wav` |
| The shoal's one simulation | `<work>\cache\school_film_*.npz` |
| Pieces of an assembly | `<work>\pieces\210\` |
| Scratch (evidence packs, test files) | `<work>\qa_scratch\` |
| The original clip with room sound | `Aquarium_Blank.mp4` in the repo root, git-ignored. It stays local |

Plain `python` on the path is the project's Python (3.12, with numpy, scipy and OpenCV); `ffmpeg` and `gh` are on the path too. `init.sh` sets a new machine up.

## Standing rules

These come from the owner or from something that went wrong. They hold until the owner says otherwise.

- **The owner's bar is 8 out of 10, not perfection.** Score honestly and stop at the bar or when two rounds stop gaining.
- **The look is frozen** at the designs the owner approved (commit `33121e1`): no change to scapes, fish, lighting, water or `SWIM` unless they ask.
- **The filmed footage is not altered** beyond rotation, tonemapping, sound removal and the cut.
- **A cut may go into a close-up; the way back is an eased pull-back, never a cut** (`definition_of_done.md`, R8).
- **One heavy job at a time**: a Blender render, an assembly piece, an encode, the checks' self-test. This laptop has 16 GB; two at once gets every background job stopped. `assemble_pieces.py piece` refuses to start while Blender runs or another piece is assembling.
- **If a job is stopped for low memory, report it and wait to be asked** before restarting, unless the owner has given standing permission for that job. Background assemblies were stopped twice; foreground pieces are not.
- **Closing the laptop's lid puts it to sleep, even on mains power.** (An early note in the ledger says sleep was already disabled; that is the idle timer. The lid setting is separate and still set to sleep.) A sleeping machine runs nothing; when it wakes, a render carries on by itself and an assembly loses only the piece in hand. Tell the owner to keep the lid open during anything long.
- **The shoal is one simulation for the whole film.** Any change to a scape's `SWIM`, or to the timeline's segments, changes the fish from that point on and means re-rendering. Never mix frames from before and after.
- **Committing and pushing to `main` is standing practice** (the owner asked for progress saved to GitHub as commits). **Publishing is their decision**: ask before any `gh release` command, and never post to LinkedIn.
- **Commits** use the repository's own git identity (a GitHub no-reply address) and end with the session's attribution lines; one commit per task.

## Change the cut or the captions

Nothing is re-rendered: the cut is a list over fixed frame numbers. The general skill `cut-on-fixed-frames` explains the format and the rules; this is the project's sequence.

A caption is `{"text", "at": [shot id, frames into that shot], "for": frames}`, in frames of the film as shown at 30 fps (half a second is 15). A caption fades in over its first 18 frames or so and out over its last 14, so it is fully readable for about a second less than `for`.

1. Copy `config/timeline.json` to `<work>/qa_scratch/`, then edit `edit` and `captions`.
2. Validate, and compare with the copy:
   ```bash
   python skills/cut-on-fixed-frames/scripts/cutlist.py validate config/timeline.json --size 1080x1920
   python skills/cut-on-fixed-frames/scripts/cutlist.py diff <copy> config/timeline.json --size 1080x1920
   ```
   If `diff` lists source frames the new cut needs: frames 0 to 567 exist (the footage, then the held frame of the lit empty tank), and each scape's rendered range is printed by `python src/comp/assemble.py --needs` for the delivered cut. A frame outside those cannot be assembled.
   `validate` does not look at how a caption sits against the next camera move: leave about half a second of clear picture between a caption's end and the start of a push-in or a cut, or tell the owner you did not.
3. Regenerate the sound (37 s): `python src/comp/audio.py --no-report`. It follows the cut's timing, not the captions, but `join` refuses a soundtrack older than `config/timeline.json`, so run it after any edit that will be assembled in pieces. A `patch` that changes only captions or framings keeps the film's own sound and does not need it.
4. Look at single frames around each change before assembling (about a second each):
   ```bash
   python skills/cut-on-fixed-frames/scripts/cutlist.py map config/timeline.json --src <source frame>    # or --out <output frame>
   python src/comp/assemble.py --still <output frame> --out <work>/qa_scratch/<name>.jpg
   ```
5. Assemble, one command at a time, in the foreground. Which way depends on whether the film's length changes.

   **The length stays the same** (a caption retimed or reworded, a framing changed): patch the delivered film. This is the quick way and needs no pieces.
   ```bash
   python src/comp/assemble_pieces.py patch --out <work>/qa_scratch/film_new.mp4
   ```
   It compares `config/timeline.json` with the committed one, assembles only the stretch the change touches (between the film's nearest keyframes: about 4.5 minutes for one caption) and splices it into a copy of the delivered film. Nothing else is re-encoded, the film's own sound is kept, and it proves that every frame outside the stretch decodes identically. It needs `output/aquarium_dream.mp4` and `config/timeline.json` at `HEAD` to belong together, which they do while the repository is clean apart from your edit. Measured on one caption held 15 frames longer: 4 min 36 s, 11 film checks passing.

   **The length changes** (shots added, dropped, retimed): assemble in pieces.
   ```bash
   python src/comp/assemble_pieces.py status       # which pieces are missing, and about how long they will take
   python src/comp/assemble_pieces.py piece        # the next missing piece, about 4.5 minutes; repeat until none are missing
   python src/comp/assemble_pieces.py join --out <work>/qa_scratch/film_new.mp4
   ```
   A piece is keyed to exactly what it shows, so pieces already made for the same frames are reused. The first full assembly makes all 14 (about 63 minutes). Tell the owner the time before starting anything over ten minutes.

   A piece or a patch takes about four and a half minutes. If the tool running your commands moves a command to the background after three minutes, let it finish there and wait for it; do not start anything else meanwhile. `--frames 105` halves the length of a piece.
6. Check the new file (27 s), then the checks themselves (about 3 minutes, a heavy job; needed when shots changed, not for a caption's length):
   ```bash
   python src/qa/checks.py container intro_ssim seam frames timeline captions audio parallax livestock manifest footage --video <work>/qa_scratch/film_new.mp4
   python src/qa/selftest.py --rebuild       # its synthetic films follow the cut
   ```
7. Judge it in proportion to the change.
   - A small change the owner asked for (a caption's wording or length): the checks, a still, and their eye on the preview are enough. Note it in `review/scorecard.md` under the current round.
   - A change to shots, framings, camera moves or pacing: a judged round with two fresh judges (skill `score-video-to-bar`; the project's own pack is `python src/qa/evidence.py --video <file> --out <work>/qa_scratch/film_rN`, about 40 s), recorded as a new round in `review/scorecard.md`. Replace the film only if the round is at least as good.
8. Replace the film and make the phone copy (a two-pass encode, a few minutes, a heavy job). `NN` is the next number in `review/`:
   ```bash
   cp <work>/qa_scratch/film_new.mp4 output/aquarium_dream.mp4
   python src/comp/assemble_pieces.py preview --src output/aquarium_dream.mp4 --out review/NN_<name>_preview.mp4 --mb 27
   ```
9. Record, commit, push, in this order:
   - `tasks/todo.md` (owner feedback is numbered F1, F2, ...; planned tasks T<phase>.<n>), `tasks/lessons.md` if the owner corrected something, `README.md` if what it says about the film changed, and a task entry in `progress_tracking.json` (`id`, `phase`, `title`, `status`, `commit`, `next_action`).
   - Commit the work. Then put that commit's hash in the ledger entry and commit the ledger by itself. Push.
   - Last: `python src/qa/checks.py ledger repo`. These two pass only when everything is committed and pushed.
   - Send the owner the preview (with the file-sending tool if the session has one; otherwise the link `https://github.com/beese54/claude-fable-aquarium/raw/main/review/<file>`), and say that judges read frames and only their eye on playback tests how it moves.
10. The release's files are replaced only on the owner's word: `gh release upload v1.0 output/aquarium_dream.mp4 --clobber`.

**Backing a change out:** `git checkout config/timeline.json`, then regenerate the sound, because the restored file has a new modified time and the soundtrack then reads as out of date.

## The shorts

```bash
python src/comp/short.py --version a --plan                       # the shot and text table
python src/comp/short.py --version a --sheet <file>.jpg           # stills of every cut and text change; look before rendering
python src/comp/short_audio.py --version a                        # writes <work>/audio/short_a.wav
python src/comp/short.py --version a --out output/aquarium_dream_short_a.mp4 --out45 output/aquarium_dream_short_a_4x5.mp4 --audio <work>/audio/short_a.wav
python src/qa/short_checks.py
```

Version `a` is first person, `b` is neutral. Shots and words are in `config/short.json`. The four files in `output/` are the ones the judges scored; re-export them only if the frames they use change.

## A still of one scape

```powershell
.\render.ps1 -Scape 01_iwagumi -Frame 800 -Quality draft -Name mytest     # 540x960, a few seconds
.\render.ps1 -Scape 01_iwagumi -Frame 800 -Quality preview -Name mytest   # 1080x1920, about 20 s
python src/comp/composite.py <work>\renders\tests\mytest.exr out.jpg       # into the filmed frame, with grain
```

The first render after a cold start spends about 75 s loading. Renders take a machine-wide lock, so two started together queue.

## Changing or adding a scape, or re-rendering

Only if the owner asks: the look is frozen and a re-render is days of machine time.

1. Read `src/blender/README.md` (how a scape module is laid out, `SWIM`, `assets.mark_underwater`, which every object under water needs or it gets no lamp light).
2. Work on stills first and show the owner one still per changed scape before any sequence render. Beside a draft, show one full-quality frame.
3. Time one final-quality frame per scape (65 to 130 s each at double size), tell the owner the total, and get their go-ahead. The general skill `unattended-render` covers the rest.
4. `python src/comp/assemble.py --needs` lists the frames each scape needs; `python src/render_all.py --quality super` renders every missing frame, scape by scape, and can be stopped and restarted.

## The checks

`python src/qa/checks.py` runs thirteen: `container`, `intro_ssim` (the footage as shown is the footage as filmed), `seam` (no step where the render takes over), `frames`, `timeline`, `captions`, `audio`, `parallax`, `livestock`, `manifest` (every third-party asset is listed), `footage`, and two that look at the repository, not the film: `ledger` (every finished task has a commit hash) and `repo` (nothing uncommitted or unpushed). Name some to run only those; `--video <file>` checks a file other than `output/aquarium_dream.mp4`.

## Small things that cost time

- `progress_tracking.json` starts with a byte-order mark. Read and write it as `utf-8-sig`, with `json.dumps(d, indent=2, ensure_ascii=False) + "\n"`.
- Python passed to the shell in a heredoc loses doubled backslashes. Edit files that contain backslashes with the editor, not a script.
- Git Bash turns arguments that start with `/` into paths, so Windows tools with slash options (`powercfg /qh`) must run in PowerShell.
- Git's "LF will be replaced by CRLF" warnings are harmless here.
- Send the owner previews under 30 MB; the full film is 77 MB.
