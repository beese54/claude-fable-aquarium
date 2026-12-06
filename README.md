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

Sequence renders skip frames that already exist, so they can be stopped and resumed; this render was interrupted seven times and lost no frames. Every Blender render takes a machine-wide lock, so renders started side by side queue instead of overlapping. `assemble.py --range first-last` writes one section of the film, so a change to captions or transitions only needs the affected sections re-assembled and joined with ffmpeg's concat.

## How real is it

Not yet indistinguishable from footage. Independent reviewers, told only what is filmed and what is rendered, scored the ten stills at 3.7 and then 4.4 out of 10 for "would I believe this is a real filmed aquarium". Judged instead as a showcase film watched once on a phone, the finished cut scores 7.5 out of 10, with believability at 1.5 of 2: the fish read as flat and side-on in the closer framings, and the mirrored copies of the scape in the side glass show. `review/scores.md` keeps every round, what was fixed, and what remains: no readable net of ripple light on the bed, no wet highlights on stone, fish a little crisper than the render around them, and no layering in the cut of the bed at the glass.

## Credits and licences

- Scanned stones, wood, plants and textures: [Poly Haven](https://polyhaven.com) and [ambientCG](https://ambientcg.com), all CC0. Each asset is listed in `assets/MANIFEST.md`.
- Caption typefaces: Cormorant Garamond (the italic lead) and Jost (the small capitals), both under the SIL Open Font License (`assets/fonts/OFL.txt`, `assets/fonts/OFL-Jost.txt`).
- Rendered with [Blender](https://www.blender.org) Cycles.
- The scoring loop (a written rubric, fresh judges each round, fix the lowest criterion first) and the short-form rules (the first frame is the cover, the story reads muted, type inside the 4:5 crop) follow Meng To's [`workflow-score-to-target`](https://github.com/MengTo/Skills) and `long-video-to-short` skills (MIT).
