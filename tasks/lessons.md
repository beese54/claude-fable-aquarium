# Lessons

Rules learned on this project. Newest first.

## Test a skill against no skill, and take what the other side finds (2026-12-08)
- What happened: each of the eight skills was run on one realistic request with and without the skill. Five of the eight no-skill runs passed every statement. On the project's own runbook the no-skill run did better than the runbook: it re-assembled only the 210 frames a caption touches and spliced them into a copy of the film (257 s), where the runbook's route left an hour of assembly.
- Rule: benchmark a skill against no skill before trusting it, the project's own runbook included. When the run without it finds a better way, put that way in the skill (`assemble_pieces.py patch`).
- Rule: a skill earns its place by what it adds that the model does not do unaided (a script that saves the time of writing one, independent judges, a loudness target, a guard against stale data), not by restating what it does anyway.
- Rule: when a result contradicts a statement written before the test, check the statement first. One of mine was wrong twice; say so in the write-up.

## An average hides one long fault (2026-12-08)
- What happened: the shared simulation's check passed a run with 0.6% of samples inside obstacles (limit 3%). All of it was one fish inside one rock for 24 frames in a row, exactly at a dissolve. A fresh agent found it by writing its own analysis.
- Rule: beside any share or mean of a fault, report the longest unbroken run of it and name who, where and when.
- Rule: a fault measured against a rough cover (a hand-drawn obstacle) is something to look at in the real scene, not a verdict. Say which it is.

## Give another program absolute paths (2026-12-08)
- What happened: Blender was given the relative output path `out/garden.exr` and wrote to `C:\out\`, at the root of the drive, then the script could not find its file. It was the first command in the new skill.
- Rule: make every path absolute before handing it to another program, and test a skill's first command from a folder other than the one it was written in.

## Owner feedback on the rough cut (2026-11-28)
- What happened: in the rough cut some fish moved backward or sideways. The shoal model moved each fish as a point pushed by forces and then pointed the body roughly along its travel, with the heading clamped toward side-on for the camera's sake, so body and motion could disagree. The owner also found the captions' type unsuited to the theme, and the picture not sharp enough (the rough cut was half size, low samples, heavily compressed, and I had not shown what full quality looks like).
- Rule: animals move the way their bodies allow. A fish goes where it points: it turns its body to change course and never slides backward or sideways. Check it with a number (motion along the heading is never negative), not by eye alone.
- Rule: do not bend physical behaviour to flatter the camera (the side-on clamp). Bias what the animal wants to do instead.
- Rule: when showing a low-quality draft, show one full-quality frame beside it, so the draft is judged for what it is meant to show.
- Rule: typography is part of the design. Offer a considered treatment, not a default face in one size.

## Owner feedback on the first five design stills (2026-11-28)
- What happened: the owner found the Iwagumi stones too big for the tank, the Dutch plant groups cramped into blocks, the Forest trees identical and symmetrically placed, the Blackwater too dark, and the Floating Islands big and crowded. They also asked that every tank leave the fish room to swim, and that the fish keep one steady path while the designs change.
- Rule: scale everything to the real tank. In a 30 cm cube a main stone or tree above about two fifths of the water depth, or a group that fills the width, reads as oversized. Leave more open water than feels necessary.
- Rule: arrange as nature would. No blocks, rows, hedges, repeated shapes or mirror symmetry. Every tree, stone and plant group is an individual; spacing is uneven; groups overlap at their edges.
- Rule: a mood (dark water, dim light) must not cost legibility. Judge brightness against the other scapes side by side.
- Rule: what carries across a cut must be continuous. The shoal is simulated once for the whole film and every scape poses the same fish; a scape declares its open water (SWIM) and the build reports any fish touching scenery.
- Rule: when feedback changes the designs, do not spend render time on a draft of the old ones. Apply the feedback first, then render.

## One render at a time (2026-11-28)
- What happened: I started a second Blender render alongside one already running. The machine (16 GB RAM) ran critically low on memory and Claude Code stopped both background jobs.
- Rule: run one Blender render at a time. Chain jobs in sequence in a single command instead of starting a second in parallel. This includes subagents: do not have several of them rendering at once for long stretches.
- Rule: when a background job is stopped for low memory, report it and wait to be asked before restarting.

## Register every object for the lamp's light (2026-11-28)
- What happened: plants scattered as instances were not Cycles caustics receivers, so they got no lamp light through the water, only soft fill. Two review rounds flagged "flat lighting" before the cause was found.
- Rule: when a look problem shows up in every scene, suspect the shared setup before the individual scenes. `build.py` now registers every object a scape creates.

## Version anything that is cached (2026-11-28)
- What happened: the shoal simulation cache was keyed on its arguments only, so a changed model silently reused old results.
- Rule: a cache key must include a version of the code that produced it.

## Scoring to a bar with judges who have not seen the work (2026-12-05)
- What happened: the owner asked for the film to be rated and improved until it scores 8/10. My own first score (6.5) matched two independent judges exactly, but their reasons were sharper than mine: a slow opening, identical holds, sub-lines too small for a phone, the lamp's clamp vanishing as the water rose. I had lived with all of these.
- Rule: before calling creative work finished, score it against a written rubric from evidence cut out of the finished file, and have fresh judges do the same without my history or hopes. Take the lower score.
- Rule: fix the lowest criterion first, re-judge with new judges and the same brief, and stop at the bar or after two flat rounds.

## A flat round means the design, not the detail (2026-12-05)
- What happened: the short for LinkedIn went 6.1, 7.25, 7.0 over three rounds while I adjusted sizes and timings. The judges kept naming the same two things (a small tank in a tall frame; thin type squeezed under it). Rebuilding the layout (tight framing on every scape, bold light type on a shade over the picture) moved it in one round where polishing had not.
- Rule: when two rounds of fixes leave the same faults named, stop adjusting and change the structure that causes them.

## Design for where it will be watched (2026-12-05)
- What happened: the film's captions and the short's first type were set for a full-size preview. At the width of a phone they were 8 to 13 px tall.
- Rule: check every piece of type at 390 px wide before showing it. For a feed, the first frame is the cover, the story must read muted, and nothing important sits in the bottom strip a player covers or outside the 4:5 crop.

## Keep frame numbers fixed and cut on top of them (2026-12-05)
- What happened: tightening the opening and shortening the holds could have meant renumbering 3,260 rendered frames, the shoal and the camera move. Instead the timeline kept its numbers and an edit list says which runs are shown, at what speed and in what framing. Nothing was re-rendered; closer framings come straight from the double-size renders.
- Rule: separate what happens (the timeline) from what is shown (the cut). Render with margin (size and length) and the edit stays free.

## The way back from a close-up is a move, not a cut (2026-12-06)
- What happened: the owner watched the second cut and said the film "zooms in and then abruptly goes back to the original image", and asked for a zooming-out transition. Every closer framing and every slow push-in ended on a hard cut back to the wide frame, ten times. Six judges had read frame strips of those cuts and none named it; a strip does not show how a cut feels in motion.
- Rule: after any closer framing, ease the camera back out to the wide frame with time running on; never cut back. A cut may take the film into a close-up (and may skip time there), not out of one.
- Rule: a framing at zoom 1.0 must be the full frame exactly (test the difference is zero), so a move can start or end on the wide shot without a jump. Anything applied only to close framings has to fade in with the zoom.
- Rule: captions wait until a pull-back is nearly out; over the close framing they sit on the picture and cannot be read.
- Rule: judges who read frames cannot judge how a cut feels. Say so, and treat the owner's eye on playback as the only test of motion.
- What happened next: I put a pull-back after all ten closer framings and two fresh judges marked the film down (7.5 to 7.25): ten identical moves in 72 s read as a camera that never rests. Six moves, a hold at the top of each push-in and 10 s wide rests brought it back to 7.5 with the judges calling the movement intentional.
- Rule: when a fix makes every move longer, cut the number of moves. Count the seconds the camera is at rest before rendering.

## A skill is not finished until someone who was not there has followed it (2026-12-07)
- What happened: five skills were written from this project. Each had its scripts tested on real files first, and each read complete to me. Then a fresh agent was given only the skill folder and a realistic request. All five could be followed to the end, and each agent came back with ten to twenty places where it had to guess: two different rules for one score, a timing estimate nearly four times too high, example numbers that were the real answers, a step that assumed the reader had made the video, a setting the script read wrongly (the lid action is hidden from the normal power query, so the first version reported none).
- Rule: test a skill, a runbook or any instructions with a reader who has none of the history, on a real task, and ask for every place it made them guess. What I know and they do not is invisible to me.
- Rule: test the bundled scripts on real files before that, so the cold reader's time goes on the instructions and not on bugs.
- Rule: a status or timing command that ran correctly exits 0. A non-zero exit reads as a failure to whoever is driving it.
- Rule: examples in instructions use made-up values, never the real answer to the worked case.
