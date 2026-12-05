# Lessons

Rules learned on this project. Newest first.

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
