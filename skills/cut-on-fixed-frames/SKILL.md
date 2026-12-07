---
name: cut-on-fixed-frames
description: Edit a film made of rendered or generated frames without re-rendering anything, by keeping every frame's number fixed and describing the film as an edit list on top (which runs are shown, at what speed, in what framing, with eased camera moves and captions anchored to shots). Use this whenever a rendered, animated, simulated or code-generated video needs re-cutting - tightening an opening, shortening or reordering holds, adding close-ups, zooms, push-ins or pull-backs, retiming captions, fixing an abrupt cut or zoom - or when planning a render so that the edit stays free afterwards. Also use it when the user says a video "jumps", "cuts back abruptly", "zooms in and snaps back" or "the camera never rests". Includes cutlist.py, which maps output frames to source frames, validates a cut and compares two cuts.
---

# Cut on fixed frame numbers

When frames cost minutes each to make, the worst thing an edit can do is renumber them. If "tighten the opening" shifts every later frame, then the renders, anything simulated across the film, the camera path and the sound all have to be redone or re-indexed.

The way out is to keep two things apart:

- **The timeline** numbers every source frame once and never changes. Renders, simulations and camera moves are all written in these numbers.
- **The cut** (an edit list) says which runs of those frames are shown, in what order, at what speed and in what framing. Editing the film means editing this list.

On the project this came from, a 115-second film was re-cut six times (opening tightened from 14 s to 3 s, holds shortened, six close-ups and their camera moves added) and not one of its 3,260 path-traced frames was rendered again.

## Before rendering: leave room for the edit

- **Render larger than the film.** A render at twice the film's width gives a 2x close-up with nothing enlarged. Without that margin a close-up is an upscale and looks soft.
- **Render longer than each hold needs.** A second of extra frames either side of every hold lets a cut move later.
- **Number once.** Decide the timeline's frame numbers before the first render and write them down in one file that the renderer, the simulation and the assembler all read.

## The edit list

One JSON file. It can be the project's own timeline file; `cutlist.py` reads only the keys below and ignores the rest.

```json
{"fps": 30, "total_frames": 3450, "size": [1080, 1920],
 "render_scale": 2, "available": [[0, 505], [556, 3450]],
 "edit": [
   {"id": "wake",     "from": 556,  "to": 760},
   {"id": "hands",    "from": 128,  "to": 318, "speed": 3},
   {"id": "close_01", "from": 820,  "to": 880, "window": [490, 840, 1.5], "window_to": [540, 840, 1.5], "ease": "out"},
   {"id": "pull_01",  "from": 880,  "to": 920, "window": [540, 840, 1.5], "window_to": [540, 960, 1.0], "ease": true},
   {"id": "run_a",    "from": 920,  "to": 1035}],
 "captions": [{"text": "Imagine stillness.", "at": ["wake", 44], "for": 150}]}
```

- `from` is a shot's first source frame; `to` is one past its last. Shots play in list order.
- `speed` is a whole number: 3 shows every third frame.
- `window` is a closer framing: centre x, centre y and zoom, in film pixels (not render pixels). `window_to` turns it into a move from one framing to another across the shot.
- `ease`: `true` starts and settles gently (push-ins and pull-backs); `"out"` only settles (a drift that must come to rest before a pull-back, because the pull-back starts from stillness).
- A caption is anchored to a shot (`"at": [shot id, frames into it]`) and lasts `"for"` frames.
- `size` is the film's frame size. `render_scale` (optional) is how many times larger the source frames are; a zoom beyond it enlarges the picture. `available` (optional) lists the source frames that actually exist as `[first, last]` ranges. Fill it in whenever some numbered frames were never made: a re-cut easily asks for frames an earlier cut skipped.

## The tool

Run it from anywhere by its full path (`python <this skill's folder>/scripts/cutlist.py ...`).

```bash
python cutlist.py show     timeline.json            # every shot: when, how long, which frames, what framing; rests between closer looks
python cutlist.py validate timeline.json            # errors, warnings and notes; exit 1 on errors (--strict: on warnings too)
python cutlist.py diff     old.json new.json        # where two cuts first differ, source frames newly needed, every caption that moved
python cutlist.py map      timeline.json --out 1234 # which shot and source frame is on screen
python cutlist.py map      timeline.json --src 2100 # where a source frame appears, or that it was cut
python cutlist.py pieces   timeline.json --frames 210   # ranges for assembling in pieces
python cutlist.py selftest                          # the crop and the validator, tested on a made-up cut
```

`validate` needs the film's frame size (`"size"` in the file, or `--size 1080x1920`). Its thresholds can be changed: `--min-rest` (seconds on the whole frame between two closer looks, default 3) and `--caption-max-zoom` (closest framing a caption may be shown over, default 1.2).

## Rules a cut has to keep

These are what `validate` checks. Each one was learned from a fault someone saw.

**Errors (will look broken):**

- **The way back from a close-up is a move, not a cut.** A cut may take the film into a closer framing, and may skip time as it does. Coming back, the camera eases out to the whole frame with time running on. Cutting back reads as the picture snapping; the owner of the source film named it on first playback after six judges reading frame strips had missed all ten.
- **A pull-back continues the shot before it and lands on the shot after it.** Its first source frame is where the previous shot ended, and the next shot starts where it ends. Otherwise everything moving jumps at the start or end of the move.
- **A framing at zoom 1.0 is the whole frame exactly**, centred on the middle of the frame, so a move can begin or end on the wide shot without a one-pixel shift. `selftest` proves the crop returns identical pixels at zoom 1.0.
- **No jump between two close framings, and no skipped time inside a close-up.**
- **Captions do not overlap and stay inside the film.**
- **Every frame asked for exists** (when `available` is given).

**Warnings (judgement, but each cost a point with judges):**

- **A pull-back of about 1.3 s** (40 frames at 30 fps) with `"ease": true` worked. Under 0.75 s reads as a snap.
- **A drift settles before the pull-back starts.** Give the close shot before a pull-back `"ease": "out"`.
- **Hold at the top of a push-in** for at least a second; 1.5 s worked. A push-in that reverses at once reads as a mistake.
- **A closer look under about 2.5 s in all reads as a blip.**
- **Let the camera rest.** Less than 3 s on the whole frame between two closer looks, or more than about five closer looks a minute, reads as a camera that never rests.
- **Captions wait for the wide frame.** Over a close-up a caption sits on the picture. A caption may start once the pull-back has come out to about 1.2x: 24 frames into a 40-frame pull-back from 1.5x, 25 from 1.6x.
- **A short skip in the same wide framing** (under a second) reads as a stutter. Let the first shot run on, or skip more.
- **A framing that reaches outside the frame** is held at the edge, so a drift toward the edge stalls. The warning gives the nearest centre that fits.
- **A zoom beyond the render's margin** is an enlargement and looks soft.

**One rule the tool cannot check:** anything applied only to close framings must fade in with the zoom. If close-ups get extra softening, or lose an overlay that looks wrong enlarged, tie its strength to the zoom so it is zero at 1.0. Otherwise the last frame of a pull-back differs from the wide shot it lands on. Check it on real frames: the difference between the pull-back's last frame and the next shot's first should be zero apart from real motion.

## Recipes

**Give a cut-in close-up a way back.** The close shot gets `"ease": "out"`; a pull-back takes the next 40 source frames; the wide run starts where the pull-back ends.

```
before  {"id": "close_01", "from": 820, "to": 880, "window": [490,840,1.5], "window_to": [540,840,1.5]}
        {"id": "run_a",    "from": 880, "to": 1035}
after   {"id": "close_01", "from": 820, "to": 880, "window": [490,840,1.5], "window_to": [540,840,1.5], "ease": "out"}
        {"id": "pull_01",  "from": 880, "to": 920, "window": [540,840,1.5], "window_to": [540,960,1.0], "ease": true}
        {"id": "run_a",    "from": 920, "to": 1035}
```

**Give a push-in a hold and a way back.** The film gets longer by the hold and the pull-back, and the frames they use must exist.

```
before  {"id": "push_02", "from": 1035, "to": 1095, "window": [540,960,1.0], "window_to": [700,820,1.6], "ease": true}
        {"id": "run_b",   "from": 1150, "to": 1300}
after   {"id": "push_02", "from": 1035, "to": 1095, "window": [540,960,1.0], "window_to": [700,820,1.6], "ease": true}
        {"id": "hold_02", "from": 1095, "to": 1140, "window": [700,820,1.6]}
        {"id": "pull_02", "from": 1140, "to": 1180, "window": [700,820,1.6], "window_to": [540,960,1.0], "ease": true}
        {"id": "run_b",   "from": 1180, "to": 1300}
```

**Drop a closer look.** Do not delete the shot (that leaves a skip in the wide frame). Remove its `window`, `window_to` and `ease` and merge it into the wide run beside it, so the same frames play wide.

```
before  {"id": "run_c",    "from": 1515, "to": 1612}
        {"id": "close_03", "from": 1622, "to": 1682, "window": [400,870,1.5], "window_to": [440,870,1.5]}
        {"id": "run_c2",   "from": 1682, "to": 1855}
after   {"id": "run_c",    "from": 1515, "to": 1855}
```

**Which looks to drop.** Adding a pull-back to every look makes each one longer, and the rest between them shorter. Work it out per gap: a look needs its pull-back (1.3 s), then the caption that follows cannot start until the pull-back is nearly out, then the camera needs 3 s of rest before the next look. Where that does not fit, drop the look whose scene is weakest or whose neighbour is closest. Ten looks in 89 s became six.

**Captions when shots change.** A caption anchored to a shot moves with that shot. If a run gives its first 40 frames to a new pull-back, a caption anchored 5 frames into the run now sits 40 source frames later than before. Decide which you want (the same moment of the picture, or the same distance after the move) and re-anchor it; `diff` shows every caption's old and new time and the source frame it starts over. Keep the ids of shots that captions are anchored to, and name new shots for what they are (`pull_03`, `hold_02`).

## Working method

1. Keep a copy of the current list (`timeline_before.json`). `show` it and decide the change in terms of shots.
2. Edit the list, using the recipes above.
3. `validate`. Fix every error; read every warning and either fix it or decide it is intended.
4. `diff` against the copy: check that what should be unchanged is unchanged, that every newly needed source frame exists, and that each caption landed where you meant.
5. Read the rest line at the end of `show`: every gap between closer looks should be at least 3 s, and the film should not end with a long stretch that never moves if the rest of it does.
6. Regenerate the sound and anything else derived from the list. Everything that follows the picture follows the same list; nothing is slid by hand.
7. Assemble a few seconds around each changed join and look at the frames before assembling the whole film. On a machine short of memory, assemble in pieces (`pieces`) and join them without re-encoding.
8. Rerun whatever checks read the finished file. If they use fixtures built for the old cut, rebuild those first.
9. Someone has to watch it play. Frame strips cannot show whether a cut jars or a move drags; say so, and send a copy to the person who will judge it.

## Using it in an assembler

`scripts/cutlist.py` is also a small module; it needs only the standard library (`crop_zoom` needs `opencv-python` and `numpy`). Copy it into the project.

```python
from cutlist import Cut, crop_zoom
cut = Cut.load("config/timeline.json")
for j in range(cut.total):                  # j is a frame of the film as shown
    shot, n = cut.src_at(j)                 # n is the source frame to show
    img = load_source_frame(n)              # may be larger than the film
    w = cut.window_at(j)
    img = crop_zoom(img, w or (cut.size[0] / 2, cut.size[1] / 2, 1.0), cut.size)
    draw_captions(img, j, cut.captions())   # caption times are in output frames
```

Convert a source frame to its place in the film with `cut.out_frame(n)`, for sound events, checks and evidence strips that name moments of the timeline.
