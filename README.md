# Aquarium Dream

A short film that starts with real phone footage of an empty 30 cm glass cube and a light being switched on, then lets the same tank come to life as ten different aquascapes, while one shoal of neon tetras swims a single unbroken path through all of them. Everything after the light comes on is a 3D scene built by code and path-traced in Blender through a camera solved from the real footage.

Built with Claude Fable 5.2 as a demonstration that whatever you can imagine, you can build.

**The film:** [`output/aquarium_dream.mp4`](output/aquarium_dream.mp4), 1 min 32 s, 1080x1920, with sound. This is the second cut, revised on the owner's note so that every close-up eases back out to the whole tank instead of cutting; the first cut (1 min 55 s, one wide frame throughout) is in the history at commit `f2170cf`.

**Download:** the [v1.0 release](https://github.com/beese54/claude-fable-aquarium/releases/tag/v1.0) has the film and the four shorts as files.

**The short:** a 20-second cut for a social feed, in two wordings and two shapes: [`output/aquarium_dream_short_a.mp4`](output/aquarium_dream_short_a.mp4) (first person, 9:16), [`..._a_4x5.mp4`](output/aquarium_dream_short_a_4x5.mp4) (4:5 for the feed), and the neutral wording as `..._b.mp4` and `..._b_4x5.mp4`.

Both were scored out of 10 by independent judges and reworked round by round against a bar of 8. The short reached it (8.0 for the first-person wording). The film went from 6.5 to 7.5 by editing alone and stopped there; in a blind choice both judges preferred the new cut to the first. [`review/scorecard.md`](review/scorecard.md) has every round, what the judges faulted, what was done, and what the film's last half point would take.

![The ten designs in film order: Iwagumi, Dutch garden, Mountain, Forest, Riverbed, Jungle, Blackwater, Lotus pond, Cove, Floating Islands](review/03_design_all.jpg)

Each of these is the same filmed tank. Below the waterline everything is rendered; `review/scores.md` records the independent realism reviews of the stills, the owner's feedback, and what was done about each point.

## How it works

1. **Plate.** The clip is tonemapped from HDR to SDR. A clean background frame is taken as the median of the last frames, after matching out the phone's still-settling exposure (`src/plate/prep_plate.py`).
2. **Camera.** The tank is a 30 cm cube with 5 mm glass, so its edges in the picture pin down the camera exactly: position, aim and focal length are solved to about 1.4 px (`src/plate/solve_camera.py`).
3. **Room.** Rays cast from that camera onto known planes give the floor, the wall 1.5 m behind, the card tray and the lamp. The filmed frame, with tank and lamp painted out, is projected back onto that geometry, so the room looks exactly as filmed and shows true parallax when the camera moves (`src/plate/measure_room.py`, `clean_plate.py`, `src/blender/room.py`).
4. **Tank.** A glass shell with real absorption (clear face-on, green edge-on), a water body whose surface is the sum of wave trains spreading from one corner and bouncing off the glass, and ten small LED sources where the real lamp's chips are, the middle two carrying most of the output (`src/blender/tank.py`, `src/blender/build.py`).
5. **Scapes.** Each of the ten is one Python module that lays out substrate, scanned stone, generated driftwood and plants, and animals (`src/blender/scapes/`). The kit they share is described in `src/blender/README.md`.
6. **Life.** One shoal of twelve neon tetras is simulated once for the whole film (`src/sim/school.py`) and posed identically in every scape, so the fish hold their course while one scape dissolves into the next. Each scape declares the open water the shoal may use, and every build reports any fish that comes within 11 mm of scenery; the fish, a red cherry shrimp and a nerite snail are meshes built and posed by code (`src/blender/fish.py`, `shrimp.py`, `snail.py`).
7. **The awakening.** The water level is animated in the scene; scape materials are invisible above a height that follows the surface, so the first scape appears beneath the rising water (`src/timeline.py`). The cut from footage to the still plate carries the last filmed frame's own detail and grain for a few frames, and the first rendered frames ease in over the filmed tank, so neither hand-over shows as a step.
8. **Camera move.** Once the first scape is established the camera eases into a slow push-in and drift, and returns to the filmed position before the end (`src/camera_move.py`).
9. **Composite.** While the camera is parked, everything the water does not touch comes straight from the filmed frame; only the wet part of the tank is rendered. Renders go through one invertible display transform shared with the plate, then get the phone's sharpening and grain measured from the footage (`src/colour.py`, `src/comp/composite.py`).
10. **Assembly.** The timeline in `config/timeline.json` numbers every frame of footage and render. The film shown is a cut of those frames (the timeline's `edit` list): runs of frames in order, the light-fitting played at three times its speed, and six closer looks, taken straight out of the double-size render so nothing is enlarged (`src/comp/assemble.py`). The film goes into a close-up by a cut or by a slow push-in that is then held; it always comes back by easing out to the whole tank, never by a cut. The next scape arrives through the water as a soft, wandering wipe; because the shoal is the same in both scapes, the fish stay solid and on course while the scape changes around them. The soundtrack is synthesised to the cut (`src/comp/audio.py`).
11. **The short.** `config/short.json` lists its shots and words; `src/comp/short.py` draws any frame from its number: a scape close-up as the cover, the filmed tank, the water rising, then a second on each scape in one tight framing with its name and a count, each cut carried by a flare of the tank's own lamp.

## Layout

| Path | What it is |
|---|---|
| `PROMPT.md` | The project brief |
| `specification.json`, `definition_of_done.md` | What is being built and how it is judged |
| `progress_tracking.json`, `tasks/todo.md` | Task ledger |
| `config/` | Timeline and captions, solved camera, measured room, asset list |
| `footage/` | The starting clip, audio removed |
| `src/plate/`, `src/blender/`, `src/sim/`, `src/comp/`, `src/qa/` | The pipeline, in the order above |
| `review/` | Stills and clips posted for feedback along the way; `scorecard.md` and `scores.md` hold the judging |
| `output/` | The finished film and the short |
| `assets/` | Asset manifest and the caption font |
| `skills/`, `.claude/skills/` | Reusable skills for Claude built from this project (see Skills below) |

Heavy intermediates (downloaded scans, frame sequences) are kept outside the repo in the work directory named in `config/paths.json`.

## Reproduce

Windows with an NVIDIA GPU, Git Bash, ffmpeg and Python 3.12.

```bash
bash init.sh                               # tools, Blender 4.5 LTS, folders
python src/assets/fetch_assets.py          # CC0 scans and textures (about 540 MB)
python src/plate/prep_plate.py             # needs the clip as Aquarium_Blank.mp4 in the repo root
python src/plate/solve_camera.py
python src/plate/measure_room.py
python src/plate/clean_plate.py
```

The committed clip in `footage/` has its audio removed; copy it to `Aquarium_Blank.mp4` to run the plate steps.

One still, then the film:

```powershell
.\render.ps1 -Scape 01_iwagumi -Frame 800 -Quality preview -Name look
python src/comp/assemble.py --needs        # frame ranges each scape must be rendered for
python src/render_all.py --quality super    # every scape in film order, one after another
python src/plate/clear_plate.py            # the plate without the lamp's clamp and cable, for the water to rise through
python src/comp/audio.py
python src/comp/assemble.py --out output/aquarium_dream.mp4
python src/qa/checks.py
python src/comp/short_audio.py --version a
python src/comp/short.py --version a --out output/aquarium_dream_short_a.mp4 --out45 output/aquarium_dream_short_a_4x5.mp4 --audio <work>/audio/short_a.wav
python src/qa/short_checks.py
```

`--quality super` renders at twice the film's size (2160x3840) and the compositor averages it down, which is where the fine detail in plants, sand and fish comes from. The same margin is what lets the cut frame a scape up to twice as close without enlarging anything. The film's 3,260 rendered frames took about 84 hours on a laptop RTX 4060 (65 to 130 seconds a frame, depending on the scape).

Sequence renders skip frames that already exist, so they can be stopped and resumed; this render was interrupted seven times and lost no frames. Every Blender render takes a machine-wide lock, so renders started side by side queue instead of overlapping. `src/comp/assemble_pieces.py` assembles the film in pieces of a few minutes each, keeps them, and after a change makes again only the pieces that differ. For a change that leaves the film's length alone (a caption, a framing), its `patch` command assembles only the stretch the change touches, splices it into a copy of the delivered film and proves that every other frame is untouched: one caption held longer took 4 min 36 s. Underneath, `assemble.py --range first-last` writes one section of the film, so a change to captions or transitions only needs the affected sections re-assembled and joined with ffmpeg's concat.

## Skills

Eight skills for Claude Code came out of this project, so that the next piece of work like it does not start from nothing. A skill is a folder with a `SKILL.md` (when to use it and how to do the job) and the scripts it runs; Claude loads it only when a task matches.

| Skill | What it is for | What it bundles |
|---|---|---|
| [`score-video-to-bar`](skills/score-video-to-bar/) | Rate any finished video out of 10 and improve it to a bar: evidence cut from the file, two fresh judges, the lower score, a stop rule | `evidence_pack.py` (frame strips, hard cuts, phone-width frames, stills, loudness, for any video), rubrics, a judge's brief, a scorecard template |
| [`cut-on-fixed-frames`](skills/cut-on-fixed-frames/) | Re-edit a rendered film without re-rendering: an edit list over fixed frame numbers, with speed changes, closer framings, eased camera moves and captions anchored to shots | `cutlist.py` (maps output frames to source frames; `validate` reports a cut back from a close-up, a move that lands on the wrong moment, a caption over a close-up, a camera that never rests; `diff` compares two cuts) |
| [`unattended-render`](skills/unattended-render/) | Run a job of hours or days on a laptop without losing it | `preflight.ps1` (power, sleep, lid, pending restart, updates, memory, GPU, disk; changes nothing), `run_frames.py` (one file per frame, resumable, locked, with an estimate and a status report) |
| [`cg-into-footage`](skills/cg-into-footage/) | Put a rendered 3D scene into real phone footage so it sits in the room | `solve_camera.py` (camera from an object of known size), `pick_helper.py` (reading pixel positions off a frame), `display_transform.py` (one tone curve for footage and render), a step-by-step method |
| [`blender-procedural-scenes`](skills/blender-procedural-scenes/) | Build and render 3D scenes entirely from Python in headless Blender: generated geometry, scattered instances, linear output, stills and review sheets, animation by frame number | `build.py` (entry point with quality presets, a resumable sequence and a scene check), `bl_kit.py`, `scatter.py` (Geometry Nodes), `develop.py` (stills, 100% crops, contact sheets), a worked scene, a table of traps |
| [`synth-ambient-sound`](skills/synth-ambient-sound/) | An ambient soundtrack made in code from a cue sheet, to a loudness target and the picture's exact length, with nothing to license | `ambient.py` (beds, held chords, bubbles, struck sounds, whoosh, swell; mastering; measuring; a picture of the sound; mux), `make_sound.py` (redo the track from an edit list in one command) |
| [`one-sim-many-scenes`](skills/one-sim-many-scenes/) | Keep moving things continuous across scene changes: simulate them once for the whole film and let every scene pose them from that run | `shared_sim.py` (the plan, a cache keyed to the model's version and inputs, the hand-over between scenes, checks with a self-test), `example_shoal.py` (the film's shoal), `blender_side.py` (posing and a touch test in the built scene) |
| [`aquarium-dream`](.claude/skills/aquarium-dream/) | Picking this project up again: changing the cut, patching or assembling the film, the checks, the shorts, the release | A runbook; it uses `src/comp/assemble_pieces.py` |

The first seven are general and self-contained: copy a folder into `~/.claude/skills/` (or link it there) and it is available in every project. The last one lives in `.claude/skills/`, so it loads only when Claude Code is working in this repository.

Each script was run on this project's real files, and each skill was then given to a fresh agent with a realistic request and nothing else. What each test was, and what was fixed from it, is recorded in `tasks/todo.md` (phases 9 and 10). Three results worth knowing: given only `cg-into-footage` and one frame of the empty tank, the agent read its own measurements off the picture and placed the camera within 2.4 mm of this project's solution; given only `cut-on-fixed-frames`, the earlier cut and the owner's complaint about it, the agent arrived at the same six closer looks as the delivered film; and the lifted shoal simulation in `one-sim-many-scenes`, given this film's plan, reproduces the film's shoal with zero difference.

The skills were then benchmarked: one realistic request per skill, run once with the skill and once without, and graded against statements written beforehand ([`skills/BENCHMARK.md`](skills/BENCHMARK.md)). With the skills 62 of 63 statements held, without them 58 of 63, and the skill runs took about a quarter less time. Most requests were solved well without help. The clearest gains were in rating a video (independent judges, a check at phone size) and in time; and in one case the run without the runbook found a quicker way to make a small change to the film than the runbook had, which is now `assemble_pieces.py patch`.

## How real is it

Not yet indistinguishable from footage. Independent reviewers, told only what is filmed and what is rendered, scored the ten stills at 3.7 and then 4.4 out of 10 for "would I believe this is a real filmed aquarium". Judged instead as a showcase film watched once on a phone, the finished cut scores 7.5 out of 10, with believability at 1.5 of 2: the fish read as flat and side-on in the closer framings, and the mirrored copies of the scape in the side glass show. `review/scores.md` keeps every round, what was fixed, and what remains: no readable net of ripple light on the bed, no wet highlights on stone, fish a little crisper than the render around them, and no layering in the cut of the bed at the glass.

## Credits and licences

- The code, the skills and the documents in this repository are under the MIT licence (`LICENSE`): use, change and share them freely, keeping the notice.
- The licence does not cover the film, the shorts, the filmed clip in `footage/` or the stills in `review/`. Those remain the owner's, all rights reserved; ask before reusing them.
- Scanned stones, wood, plants and textures: [Poly Haven](https://polyhaven.com) and [ambientCG](https://ambientcg.com), all CC0. Each asset is listed in `assets/MANIFEST.md`.
- Caption typefaces: Cormorant Garamond (the italic lead) and Jost (the small capitals), both under the SIL Open Font License (`assets/fonts/OFL.txt`, `assets/fonts/OFL-Jost.txt`).
- Rendered with [Blender](https://www.blender.org) Cycles.
- The scoring loop (a written rubric, fresh judges each round, fix the lowest criterion first) and the short-form rules (the first frame is the cover, the story reads muted, type inside the 4:5 crop) follow Meng To's [`workflow-score-to-target`](https://github.com/MengTo/Skills) and `long-video-to-short` skills (MIT).
