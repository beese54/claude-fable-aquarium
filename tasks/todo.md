# Aquarium Dream: task list

The machine-readable ledger is `progress_tracking.json`. This file is the human view.

## Phase 0: setup
- [x] T0.1 Blueprint files, repo skeleton, public GitHub repo
- [x] T0.2 Install Blender 4.5 LTS; `init.sh` proves the toolchain

## Phase 1: plate and camera
- [x] T1.1 Plate prep: tonemapped intro, clip without audio, clean lit plate, grain profile
- [x] T1.2 Camera solve from tank corners; wireframe overlay still
- [x] T1.3 Room rebuild with plate projection; empty-tank render matches plate

## Phase 2: look test
- [x] T2.1 Base tank scene: glass, water, light, caustics, particles
- [ ] T2.2 Iwagumi look test still in the room. **Gate 1 (owner)**

## Phase 3: asset library
- [x] T3.1 Neon tetra
- [x] T3.2 Red shrimp and snail
- [x] T3.3 Plants
- [x] T3.4 CC0 asset sourcing and manifest

## Phase 4: the other four scapes
- [x] T4.1 Dutch garden
- [x] T4.2 Forest
- [x] T4.3 Blackwater Amazon
- [x] T4.4 Floating Islands
- [x] T4.5 Reviews and **Gate 2 (owner): five design stills**

## Phase 4b: owner feedback on the design stills (2026-11-28)
- [x] F1 One shoal for the whole film; fish hold their path through every transition
- [x] F2 Iwagumi: stones a fifth smaller
- [x] F3 Dutch: natural drifts instead of blocks
- [x] F4 Forest: every tree different, uneven placement
- [x] F5 Blackwater: brighter water, still tea-coloured
- [x] F6 Floating Islands: fewer, smaller, spaced out
- [x] F7 Five more designs: Mountain, Jungle, Cove, Riverbed, Lotus pond
- [x] F8 Ten stills reviewed (round 3: 3.7/10, round 4: 4.4/10) and posted. **Gate 2 again (owner)**
- [x] F9 Realism round 2: water surface, lamp shadows, fish sizes done; the rest recorded as known limitations
- [x] Gate 2: the owner approved the ten stills (2026-11-28); look frozen at commit 33121e1

## Phase 5: motion, sound, draft
- [x] T5.1 Animal and plant animation (baked)
- [x] T5.2 Camera moves
- [x] T5.3 Transitions
- [x] T5.4 Compositor, captions, encode
- [x] T5.5 Sound design
- [x] F10 Owner feedback on the rough cut: fish only swim forward and favour side-on; caption typography; double-size final render
- [x] T5.6 Rough cut reviewed by the owner (partial cut; feedback applied). **Gate 3 (owner)**

## Phase 6: final render
- [x] T6.1 Full-quality render at double size, scaled down (3,260 frames, about 84 hours of rendering, finished 2026-12-05)
- [x] T6.2 Final composite and automated QA (output/aquarium_dream.mp4, eleven film checks pass)

## Phase 7: delivery
- [x] T7.1 README
- [x] T7.2 Final video. **Gate 4 (owner)**: v1 approved 2026-12-05 ("The full video is great")
- [x] T7.3 Release, lessons, playbook entry, sleep setting (2026-12-06, on the owner's "Ok" to the report on the revised film): release v1.0 with the film and the four shorts; lessons are in `tasks/lessons.md`; playbook entry is Pattern BD (Rendered Film Producer) in the owner's playbooks library; the sleep setting needed nothing, because sleep was already off before the project and was never changed; no heartbeat job is left

## Phase 8: score to 8/10 and the LinkedIn short (asked 2026-12-05)
- [x] T8.1 Baseline scorecard for the film (two independent judges): 6.5/10
- [x] T8.2 LinkedIn short, versions A and B, 9:16 and 4:5: A scored 8.0 by both final judges, B 7.75
- [x] T8.3 Film, four judged rounds of editing: 6.5, 7.5, 7.5, 7.5; stopped at 7.5 (two flat rounds)
- [x] T8.4 Helper-render test: not run, by decision (it would not change the faults the judges named)
- [x] T8.5 Helper renders for all scapes: not needed
- [x] T8.6 Final assembly, checks, judges, blind compare with v1 (new cut preferred by both), delivery
- [x] F11 Owner's note on the second cut (2026-12-06): no abrupt return from a close-up. Every closer framing now eases back out to the whole tank; six closer looks instead of ten; judged 7.5 and 7.5 (round 6)

## Phase 9: skills from this project (asked 2026-12-07)
- [x] T9.1 Skill `score-video-to-bar` (general): evidence pack for any video, rubric, fresh judges, scorecard. Script run on the film (finds its six hard cuts) and on a short. Cold-read test: a fresh agent was asked to rate short B for LinkedIn with a bar of 8; it followed the skill with no failed command, started two judges and reported 7.25. Fixed from its feedback: one rule for the official score, a rate-only path, two passes for the pack, sheets small enough to be read at full size, a `--safe-area` outline, scorer need not be the maker, softer wording on still stretches
- [x] T9.2 Skill `cut-on-fixed-frames` (general): edit list over fixed frame numbers, with a validate command. `cutlist.py validate` passes the delivered cut (0 errors, 0 warnings) and reports all ten cuts back in the round-4 cut of commit 0bca162; its self-test has nine cases. Cold-read test: a fresh agent was given the round-4 edit list and the owner's complaint in their words; it produced a valid cut of 90.4 s and arrived at six closer looks by itself. Fixed from its feedback: before-and-after recipes (way back for a close-up, hold and way back for a push-in, dropping a look), a `diff` command, `available` and `render_scale` keys, caption re-anchoring explained, four more warnings
- [x] T9.3 Skill `unattended-render` (general): preflight, resumable frame runner, rules for a stopped job. `preflight.ps1` run on this laptop (it reads the hidden lid setting: closing the lid on mains still sleeps this machine). `run_frames.py` tested on a stand-in renderer: estimate, killed mid-chunk, the command left running is detected and waited for, the last frame is remade, a second job is refused by the lock, all frames made. Cold-read test: a fresh agent ran a 90-frame stand-in job through every step, stopped it once on purpose and finished it. Fixed from its feedback: `--estimate` separates start-up from seconds a frame, `--status` exits 0 and shows the last file written, times in minutes when short, one message to the owner after steps 1 and 2, where to keep the record, a cause-table row for a killed runner
- [x] T9.4 Skill `cg-into-footage` (general): camera solve from an object of known size, plate, colour, grain. `solve_camera.py` reproduces `config/camera.json` from `config/camera_picks.json` exactly (37 numeric fields, largest difference 0); `display_transform.py` round-trips to 3e-16; `pick_helper.py` is new, for reading pixel positions off a frame. Cold-read test: a fresh agent, given only the skill and the clean frame of the empty tank, read its own picks (6 points, 11 lines) and solved the camera to 0.94 px, at (152.4, -552.6, 144.1) mm against the project's (152.1, -555.0, 142.6). Fixed from its feedback: rules for inner and outer edges of a glass box, seams as bands, murky corners, an overlay legend and a double-size overlay, the fit now fails on the points alone as well as overall, a sheet of all picks, made-up numbers in the examples
- [x] T9.5 Skill `aquarium-dream` (this repo only, in `.claude/skills/`): how to pick the project up, with `src/comp/assemble_pieces.py`, which assembles the film in pieces. The helper was run on a 60-frame range (two pieces, joined; the same frame from two separate runs is identical, and the pieces match the delivered film to within encoding). Cold-read test: a fresh agent was asked, as the owner, to hold one caption half a second longer; it edited, validated, compared and made a still, then listed the remaining commands and put the timeline back. Fixed from its feedback: pieces are now keyed to what each one shows, so a one-caption change re-makes 1 piece of 14 instead of all of them; `status` exits 0; real durations (sound 37 s, eleven checks 27 s, self-test 193 s); the order of checks, commits and push; how much judging a small change needs; what the lid does; the owner's request comes before `how_to_resume`
- [x] T9.6 README section "Skills"; the four general skills linked into the owner's skills folder (all five now appear in a session's skill list); pointer rows under Pattern BD and a changelog entry in the owner's playbooks library; ledger hashes; the lesson from the cold-read tests in `tasks/lessons.md`

## Phase 10: the rest of the skills work (asked 2026-12-08: "Continue with what's not done")
The three items the phase 9 report listed as not done. Method as approved for phase 9: scripts lifted from the project's code, run on real files, then one fresh agent per skill with only the skill folder. One Blender render at a time, drafts only.
- [x] T10.1 MIT licence for the code and the skills (`LICENSE`), with a README note on what it covers
- [x] T10.2 Skill `blender-procedural-scenes` (general): a kit for building and rendering scenes from Python in headless Blender (entry point with quality presets, helpers, Geometry Nodes scatter, stills, 100% crops and contact sheets, a worked example, a table of traps). Tested with real draft and preview renders: still, resumable sequence, a failing check, the render lock, textured ground, light through a water surface, sun and sky. Cold-read test: a fresh agent was asked for a desert still in three variations with a close-up check of its pick, and delivered it in about 7 minutes. Fixed from its feedback: a relative output path was resolved by Blender against the drive root (now made absolute), sun and sky helpers with starting numbers, an in-frame test for checks, `--at` and `--crop` for looking closely, how to hold variants in one script, what to keep from Blender's output
- [x] T10.3 Skill `synth-ambient-sound` (general): `ambient.py` renders a track from a JSON cue sheet (beds, held chords, bubbles, struck sounds, whoosh, swell, shimmer), masters it to a loudness target and an exact length, measures it, draws it and puts it on the video; `make_sound.py` redoes a track from an edit list in one command. Tested by rebuilding the film's 92.067 s soundtrack from a cue sheet: exact length, -16.00 LUFS, -1.50 dBTP, struck sounds on cue, each scene within about 2 dB of the original. Cold-read test: a fresh agent gave a silent 20-second clip a soundtrack from its edit list and left a one-command redo. Fixed from its feedback: the redo script as a shipped pattern, what `end` means, transition shots as gaps, bubble counts per section and a note when a section gets none, measuring the finished video, a tighter length check in `mux`, what the gain and limiter lines mean. Nobody has listened to any of it; the skill says so and tells the reader to say so
- [x] T10.4 Skill `one-sim-many-scenes` (general): simulate the movers once for the whole film and let every scene pose them from that run. `shared_sim.py` holds the plan format and a builder for it, a cache keyed to the model's version and inputs, the hand-over of room between scenes, and checks with a self-test; `example_shoal.py` is the film's shoal model; `blender_side.py` poses objects from the run and tests them against the built scene. Given the film's plan the example reproduces the film's shoal with zero difference; the checks pass the film's run and fail six spoiled ones. Cold-read test: a fresh agent set up one shoal for a four-scene film. It found that the checks passed a run in which one fish was inside an obstacle for 24 frames at a dissolve (0.6% of samples, under the 3% limit). Fixed from its feedback: the checks report the longest stay inside an obstacle with mover, obstacle and frames (deep stays fail, rim-skims are listed to look at in the built scene), a `plan` command that builds the plan from a timeline and the scenes' literals, a record of the run in use, how to draw a room (a box is a wish, not a wall), where to look when a mover is caught at a change (the scene before), what each scene script must do
- [x] T10.5 With-and-without benchmark of all eight skills (skill-creator method): one realistic case per skill in its `evals/` folder, the same request run by a fresh agent with the skill and by one without (16 runs), graded against statements written beforehand, by measurement where a statement can be measured. 62 of 63 statements held with the skills, 58 of 63 without; the skill runs took 2,765 s against 3,745 s. Five cases tied at full marks. The run without the runbook found a quicker route for a small change to the film than the runbook had (re-assemble only the changed stretch and splice it in); that is now `assemble_pieces.py patch`, tested on one caption held longer: 4 min 36 s, every other frame identical, 11 film checks passing. Write-up and its limits in `skills/BENCHMARK.md`; workspace and review page kept outside the repo
- [x] T10.6 README covers the eight skills and the benchmark; junctions for the three new skills (all eight appear in a session's skill list); pointer rows and a changelog entry in the owner's playbooks library; three lessons in `tasks/lessons.md`; ledger hashes

## Review

Phase 8 (2026-12-05). The owner asked for the film to be rated and improved to 8/10, and for a 10 to 20 second short for LinkedIn.

- **Short: 8.0.** Seven judged rounds. It stalled near 7 until the layout was rebuilt (tight framing on every scape, bold light type on a shade over the picture). Version A (first person) scored 8.0 from both final judges; B (neutral) 8.0 and 7.5.
- **Film: 7.5, bar not reached.** Baseline 6.5. Four rounds of editing the existing frames (cut list, closer framings from the double-size renders, wipes, captions, clear plate) brought 7.5, confirmed by a blind choice against the first film, and then two flat rounds. What is left needs new renders or the owner's decisions; `review/scorecard.md` lists each with its cost.
- **Not done:** the helper renders (they would not have changed what the judges faulted); the release, lessons playbook and sleep setting (T7.3), which waited for the owner and were closed on 2026-12-06.
- **Known gap, closed 2026-12-06:** two livestock cases in the checks' self-test were stale; the fixtures now spoil a copy of the film's one shoal.

Phase 9 (2026-12-07). The owner asked which skills could be made from the project and for them to be built and pushed here. Five were: `score-video-to-bar`, `cut-on-fixed-frames`, `unattended-render`, `cg-into-footage` (general, in `skills/`) and `aquarium-dream` (this repo's runbook, in `.claude/skills/`). Every bundled script was run on the project's real files, and every skill was then followed by a fresh agent given only the skill and a realistic request; all five could be followed to the end and each test changed the skill. Not done: the full with-and-without benchmark from the skill-creator (by the plan), and the three candidates listed for later (`blender-procedural-scenes`, `synth-ambient-sound`, `one-sim-many-scenes`). The repo still has no licence file.

Phase 10 (2026-12-08). The owner said to continue with what phase 9 had left: a licence, the three later skills, the full benchmark. All done. `LICENSE` is MIT for the code, skills and documents (not the film or footage). `blender-procedural-scenes`, `synth-ambient-sound` and `one-sim-many-scenes` were lifted from the project's code, run on its real files (the sound tool rebuilt the film's track; the shoal model reproduces the film's shoal exactly) and each followed by a fresh agent, whose feedback changed all three. The benchmark (16 runs) found the skills worth a few statements and about a quarter of the time, found most requests solvable without them, and found a better way to make a small change to the film than the runbook had, which is now built in. Limits: one case per skill, one run each, graded by the skills' author; nobody has listened to any generated sound. Left for the owner: a stray 130 KB file at `C:\out\_garden.exr` from a test, which a safety check would not let be removed.

Owner's note (2026-12-06): the film must not cut back from a close-up. Done as an eased pull-back after every closer framing. The first version (ten pull-backs) scored 7.25; the delivered one (six closer looks, holds on the push-ins) 7.5, with both judges calling the movement intentional. `review/scorecard.md`, rounds 5 and 6.
