---
name: one-sim-many-scenes
description: Keep moving things continuous across scene changes in a rendered or generated film by simulating them once for the whole film and letting every scene pose them from that one saved run - fish, birds, crowds, traffic, particles, a character, a swinging lamp. Use this whenever a film or animation has several scenes, sets or layouts that share creatures, characters or other moving objects, whenever something "jumps", "pops" or "teleports" at a cut, dissolve or transition, whenever creatures slide sideways or backward, swim through rocks or stand inside furniture, whenever a cached simulation or bake may be stale after a change, and when planning any multi-scene render with animated life in it. Includes shared_sim.py (the plan format, a cache keyed to the model's version and its inputs, the hand-over between scenes, checks with a self-test), a Blender helper for posing from the run and testing it against the built scene, and a worked shoal simulation.
---

# One simulation, many scenes

When each scene animates its own creatures, they are somewhere else in the next scene, and at every cut or dissolve the viewer sees them jump or sees two sets at once. The cure is to turn the arrangement round: **simulate the movers once, for the whole film, and let each scene do nothing but pose them from that run.** A scene no longer owns the movers. What it owns is the room it leaves them.

This comes from a film of ten aquarium layouts with one shoal of twelve fish that swims through all of them, across nine dissolves, without a break. The largest move of any fish in one frame at a change of layout is 1.3 mm, less than within a scene. `scripts/example_shoal.py` is that simulation; given the film's plan it reproduces the film's shoal exactly.

## What is in `scripts/`

| File | What it is |
|---|---|
| `shared_sim.py` | The plan format and a builder for it, the saved run and its cache, the hand-over of room between scenes, `check`, `selftest`. numpy only; runs in ordinary Python and inside Blender |
| `example_shoal.py` | A worked model: small fish that can only swim the way they point. Use it as it is for fish, or as the pattern for another model |
| `plan_example.json` | Three scenes with different open water and obstacles |
| `blender_side.py` | For Blender: load the run, pose objects from it by frame, and test the movers against the scene's real geometry |

Copy the `.py` files into the project (a `sim/` folder beside the scenes), so the film does not depend on where this skill is installed. Try it (about two seconds):

```bash
python scripts/example_shoal.py --plan scripts/plan_example.json --cache cache/
python scripts/shared_sim.py check cache/shoal_<hash>.npz --plan scripts/plan_example.json
python scripts/shared_sim.py selftest
```

## 1. Write the plan before any scene is final

The plan is one JSON file (format at the top of `shared_sim.py`): the film's length, and for each scene the frames it is on screen and the room it leaves free.

- **`first` and `last` count the dissolves.** A scene is "on screen" from the first frame any of it shows to the last, so neighbouring scenes overlap by the length of the transition. With cut points and a dissolve of d frames centred on each cut: first = its cut - d/2, last = the next cut + d/2 - 1.
- **`box` is where the movers want to be, not a wall.** Each mover's own place lies inside the box, but bodies stray past its faces by 25 to 35 mm, and for longer when the box has just moved. Draw the box that far inside water that is truly open, with no solid thing in it that is not listed as an obstacle. Give every scene real room, and put it where the camera sees the movers best.
- **`obstacles`** are cylinders standing on the ground (x, y, radius, top) or hanging (with a bottom). Cover anything a mover could pass through, generously. Where a hanging cover reaches a wall, keep the box away from that side at its height: a mover level with the cover is pushed sideways, and against a wall it has nowhere to go.
- **Each scene declares its own room, next to its own layout.** In the film every scene's script carried a literal (`SWIM = {"box": ..., "floor": ..., "obstacles": [...]}`). The person who moves a rock is then looking at the obstacle list that must move with it.
- **Build the plan in code; do not copy numbers by hand.** `python scripts/shared_sim.py plan --timeline timeline.json --scenes scenes/ --out plan.json` reads a timeline of cut points and each scene script's `SWIM` literal (without importing the script) and writes the plan. If your timeline has another shape, `build_plan` in `shared_sim.py` is twenty lines to adapt.

## 2. The model: where they want to be, then how they can move

A model has two halves, and keeping them apart is what makes the motion believable:

1. **What each mover wants**: its place in the group, distance from neighbours, the room's walls, the obstacles. This is ordinary flocking.
2. **What a body can do**: it turns toward what it wants no faster than the animal can, and moves forward along its own heading only. Slower through a turn, down to a hover when content, never backward or sideways.

Without the second half creatures drift like magnets, and the eye catches it immediately. In the film's rough cut each fish was a point pushed by forces with its body turned roughly along its travel; some moved backward or sideways, and the owner saw it on the first viewing. Check it with a number (motion along the heading is never negative), which `check` does, not by eye.

If the camera wants something of the movers (fish seen side-on, a crowd facing the stage), bias what they **want** in the first half. Do not clamp the body's heading for the camera's sake: that is how body and motion came to disagree.

Other things the example does that are worth keeping in any model: movers hold their course against small pulls (no jitter), speeds and moods differ per individual, the group breaks into knots of two to four instead of spacing evenly, and everything random comes from one seed.

**The run must be a pure function of the plan, the constants and the seed.** No wall-clock time, no unseeded randomness. Then any frame of any render can be made again later and matches.

## 3. The hand-over between scenes

`shared_sim.environment(scenes, frames, lead, ramp, min_shared)` gives, for every frame, the room the movers have and how strongly each scene's obstacles act:

- `lead` frames before the next scene appears, the movers start easing (over `ramp` frames) into room that is open in **both** scenes. They are already there when the picture changes, and ease out into the new scene's room afterwards.
- The next scene's obstacles switch on at the same early moment, so nothing is inside a rock when it appears.
- If two scenes share too little room (less than `min_shared` on an axis), the movers go to the next scene's room early; the current scene's obstacles still keep them out of its set.

The film used a lead of 100 frames and a ramp of 60 at 30 fps for creatures cruising at about 2 cm a second. Faster movers need less. A scene must be on screen for longer than the lead.

Two limits of the hand-over, both found the hard way:

- **Movers follow a room sideways much better than up or down.** The example's fish swim nearly level, so when the next scene's ceiling is lower they are slow to come down, and can still be above it when it arrives. If a scene has something hanging where the scene before it has open water, lower the earlier scene's box there or narrow it away from that side.
- **When a mover is caught at a change of scene, the room to change is usually the earlier scene's**, not the one in which the fault shows. A longer lead is rarely the cure: it moves the trouble into the earlier scene.

## 4. Save the run under a key that cannot go stale

```python
data, path, made = shared_sim.cached(cache_dir, "shoal", VERSION, inputs, lambda: simulate(...))
```

The file name carries a hash of `VERSION` and of `inputs`. `inputs` must hold everything the run is computed from: the plan, the count, the seed, every tunable passed in. **Bump `VERSION` in the same edit as any change to the model's code**; the inputs cannot know the code changed. The film's first cache was keyed on the arguments alone, and a changed model silently went on serving old motion.

Beside the runs, `cached` keeps `<name>_current.json` naming the run in use, and prints a `NOTE` when that changes. Old runs stay in the folder; trial plans never overwrite the real one.

## 5. Every scene poses from the run

In the renderer, each scene builds the same movers and sets them from the run by film frame; it never simulates and never places them. For Blender, every scene script does the same three things:

```python
run = blender_side.Run(path, scale=0.001)        # once: the run named in <name>_current.json; plan in mm, Blender in metres
movers = [make_fish(i) for i in range(run.count)]    # in build(): the same builder, the same count, the same order in every scene
run.pose(movers, frame)                          # every frame, with the FILM's frame number, not a count within the scene
```

Delete whatever placed or animated the movers in each scene before. `pose` takes `forward_axis="X"`, `"-X"`, `"Y"` or `"-Y"` for the way the model's nose points.

`Run.row(frame)` holds at the ends of the run, so a frame outside it shows the nearest row. Finer motion (a tail beat, a body bend) is stored in the run as extra arrays and read with `run.value(name, frame, i)`, so that it too is the same in both scenes of a dissolve. For another renderer the idea is the same: index the arrays by `frame - frame_start`.

## 6. Check the run, then check it against the built scenes

```bash
python scripts/shared_sim.py check cache/shoal_<hash>.npz --plan plan.json     # exits 1 with PROBLEMS
```

| It reports | A problem means |
|---|---|
| largest move in one frame, and at each change of scene | a jump: two runs joined, or a wrap-around |
| the run covers the film | movers would freeze when it ends |
| slowest motion along a mover's own heading; share moving sideways | bodies sliding backward or sideways |
| per scene: share inside its obstacles | the model ignores the obstacles, or they were added after the run was made |
| per scene: longest stay of one mover inside one obstacle, deeper than 10 | a mover caught in a rock, usually at a change of scene. The share alone hides it: 24 frames of one fish is 0.6% |
| per scene: share outside the room of the moment | the run was made for another plan. Some is normal: movers stray past the box and lag when it moves (the film's worst scene had 11% beyond 25 mm) |

Under `LOOK AT` it lists things that are not failures by themselves, with the mover, the obstacle and the frames: above all a mover that skims the rim of an obstacle for many frames. Whether that shows depends on how generously the obstacle was drawn, which only the built scene can tell. The film's own run has one (a fish 9 mm inside the cover of the main stone for two seconds); against the real stone it measured 0.9% and was left.

Limits are options (`--max-step`, `--max-backward`, `--inside-depth` ...); the defaults are in the plan's units for 30 mm fish, so set them to your movers' size and speed. `selftest` proves the checks fail on a run with a jump, backward motion, a short run, movers in a rock, movers out of their room and a mover caught at a change; run it after changing a check.

The plan's obstacles are covers drawn by hand. The test that counts is against the real geometry, once per scene, in the built scene: `blender_side.touch_check(scene, run, first, last, ignore=movers)` casts short rays from every mover and names what it touches. Keep it under about 2%. The fix is to change a declared room or obstacles (that scene's, or the one before it if the touch is at a change) or to move what is in the way, and run the simulation again. If the scenes are not built yet, say plainly that this test is still owed; `check` passing is not the end.

## 7. Freeze it before the long render

Changing any scene's room changes the path **from that scene onward**, because the run is one continuous motion. A frame rendered before the change and a frame rendered after it do not belong to the same film. So:

- Settle every scene's room and obstacles, pass `check` and every scene's touch check, and only then start the long render.
- Record the run's file name (its hash) with the render; `<name>_current.json` holds it. If a later change produces a different name, the frames already rendered are from another run and must be redone, or the change undone.
- For the project's own automated tests, spoil a copy of the real run (shift it, flip headings, cut it short) instead of inventing synthetic data, so the tests fail for the reasons the film could.
