# Scorecard: the film and the short, round by round

The owner's bar (2026-12-05): 8 out of 10, not perfection. This file records every round: the rubric, who judged, from what evidence, what each judge named as the worst fault, and what was changed in answer.

## How it is scored

- **Benchmark:** a polished showcase film watched once on a phone, at normal speed, in a social feed. Not "would this pass as real footage under pixel inspection" (that harsher question, asked of stills, is in `scores.md`).
- **Rubric for the film:** five criteria, 0 to 2 points each, half points allowed, total out of 10.
  1. Opening and pacing
  2. Believability on a phone at normal speed
  3. Design and variety of the ten scapes
  4. Motion and continuity
  5. Finish (captions, colour, polish; sound by measured levels only)
- **Anchors:** per criterion, 2 = a viewer notices nothing wrong, 1 = a flaw a viewer notices that does not spoil the film, 0 = distracting. Total: 6 = rough edges a viewer notices at normal speed, 8 = polished, only minor nits, 9 = nothing to send back.
- **Judges:** two fresh agents per round with no knowledge of the work, its history or earlier scores. They see only an evidence pack cut from the finished file by `src/qa/evidence.py`: frame strips at phone size, full-size stills, a table of shot lengths, the captions with their times, and measured loudness.
- **Official score:** the lower of the coordinator's own score and the judges' average. Never rounded up.
- **Stop rule:** 8.0 or more, or two rounds in a row that gain less than 0.5.
- **What no round has judged:** playback and sound. Judges read frames and numbers. Nobody in this process has watched the film move or heard it.

The method follows Meng To's `workflow-score-to-target` and the judging notes in his `long-video-to-short` skill (github.com/MengTo/Skills, MIT).

## Film, round 0: baseline (2026-12-05)

Evidence: `output/aquarium_dream.mp4` of commit f2170cf, 115.0 s.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.0 | 1.0 | 1.0 | Nothing moves for 4 s, light on at 14 s, first scape complete at 23 s; then ten identical 7 s holds and 2 s dissolves |
| Believability | 1.0 | 1.5 | 1.5 | Striped, smeared reflections of the plants in the side panes (Dutch, Blackwater); interior lit flat |
| Design and variety | 1.5 | 1.5 | 1.5 | Riverbed, Cove and Lotus are sparse with empty water above; Cove nearly repeats Mountain |
| Motion and continuity | 1.5 | 1.5 | 1.5 | The lamp's clamp and cable vanish as the water rises (21.2 to 22.4 s); all nine changes are the same ghosted cross-dissolve; a possible pop in the last half second |
| Finish | 1.5 | 1.0 | 1.0 | The caption sub-lines that carry the meaning are tiny, thin and pale at phone width, on screen about 1.5 s at full strength, and land in the dissolves |
| **Total** | **6.5** | **6.5** | **6.5** | |

**Official score: 6.5.**

What both judges would change first, in their order:

1. Re-cut the pacing: light on by about 6 s, first scape by about 10 s, uneven and shorter holds, a closer framing or two, total nearer 80 to 90 s.
2. Rebuild the captions: sub-line at least twice the size, heavier and darker, at full strength for 3 to 4 s, over the hold rather than the dissolve.
3. Continuity: keep the clamp and cable, vary the changes of scape and drive them from inside the tank, check the last frames.

Not judged: fish movement, water movement, the feel of the dissolves in motion, the sound beyond its levels, four of the scapes at full size.

## Film, round 1: an edit of the same frames (2026-12-05)

Nothing re-rendered. What changed: the opening tightened (still stretches cut, the light-fitting at double speed, light on at 4.4 s instead of 14 s); a closer framing inside every scape, cut from the double-size renders; holds shortened from 7 s to between 5 and 6.2 s; soft wipes inside the tank instead of flat dissolves; the captions' small capitals from 31 px to 44 px, heavier, and held over the scape instead of the change; the lamp's clamp and cable eased out of the plate before the water rises; the slat pattern taken out of the side panes and the light shaped top to bottom. 89.2 s instead of 115 s. All seven film checks pass.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.5 | 1.0 | 1.0 | The same cycle ten times (wide, a closer framing of about 2 s, wide, change; about 7.3 s each) with no build; first scape still only at about 10 s |
| Believability | 1.5 | 1.5 | 1.0 | In the closer framings the fish read as flat, evenly lit, side-on cut-outs with no shadow on the bed |
| Design and variety | 1.5 | 1.5 | 1.5 | Riverbed and Cove sparse; Cove repeats Mountain |
| Motion and continuity | 1.5 | 1.0 | 1.5 | Every closer framing is a punch-in on the same axis and nearly static inside; the clamp and cable still read as vanishing (now at 8.3 to 9.0 s); the ending reads as a hard stop |
| Finish | 1.5 | 1.5 | 1.5 | The captions' second lines still thin at phone width; credit near-illegible and up for 1.8 s; captions sit where a feed's own buttons go |
| **Total** | **7.5** | **6.5** | **6.5** | |

**Official score: 6.5. No gain on the baseline.** The edit answered the faults the first judges named (slow opening, equal holds, small captions, flat dissolves) and the second pair found new ones of the same weight, two of them made by the edit itself: a new sameness (the cycle), and close framings that show the fish more plainly than the wide shots did. My own score rose by a point; the judges' did not, and theirs is the one that counts.

Not judged: playback and sound, as before.

## Film, round 2: the cycle broken up (2026-12-05)

Still nothing re-rendered. What changed from round 1: the scapes no longer share one pattern (some are entered by a slow push-in, three changes of scape are seen in the closer framing, the sparse scapes get less time); closer framings eased from 1.7 to 1.8x down to 1.5x, so the fish are less exposed; the light-fitting at three times its speed (light on at 2.9 s); the lamp blooms before the water arrives and the clamp and cable leave inside that bloom; captions larger again (capitals 52 px, semi-bold), set higher, long lines broken in two; a 30-frame fade at the end. 87.6 s. All seven checks pass.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.5 | 1.5 | 1.5 | Opening now strong; still ten beats of one recipe over 88 s, with one 10.7 s uncut stretch across the two sparsest scapes |
| Believability | 1.5 | 1.5 | 1.5 | Closer framings show the composite: the bubble curtain reads as snow when enlarged, stepped copies of the scape in the side glass; Blackwater's tint reads as a flat overlay |
| Design and variety | 1.5 | 1.5 | 1.5 | Riverbed and Floating sparse; Mountain and Cove alike; the film ends on its emptiest tank |
| Motion and continuity | 1.5 | 1.5 | 1.5 | The clamp and cable still gone between two sampled frames; two closer framings under 1.5 s read as blips |
| Finish | 1.5 | 1.5 | 1.5 | The ending rushed: the credit at full strength for under a second before the fade |
| **Total** | **7.5** | **7.5** | **7.5** | |

**Official score: 7.5, up from 6.5.**

**Blind comparison with the first film (v1).** Two more fresh judges were each given both evidence packs as "Cut P" and "Cut Q", with the labels swapped between them, and asked which one to publish. Both chose the new cut and both called the choice clear. Their reasons, in the same order: the opening (first scape at about 8 s against 20 s), captions that can be read on a phone and sit on the scape they name, and variety against one locked frame for 115 s. What they said v1 does better: no cuts inside a scape, the light fitted in real time, framing always whole and centred.

What the judges asked for that is not done, and why:

- **Cut to 60 to 65 s.** The brief the owner approved gives every scape at least 7 s on screen; with ten scapes and the opening that puts the floor near 85 s.
- **Take the clamp and cable out under the flash of the lamp coming on.** That flash is in the owner's filmed footage; doing it there means painting two objects out of about two seconds of real footage, which the brief rules out (the clip is changed only by rotation, tonemapping and the cut). They leave in the lamp's bloom on the still plate instead. This is the owner's call.
- **Rebuild Riverbed, Cove and Blackwater; end on a richer scape; shade the fish.** All need new renders (hours per scape) and changes to designs the owner approved.

## Film, round 3: the faults of round 2 answered (2026-12-05)

What changed from round 2: the 10.7 s uncut stretch broken by a closer framing of the Forest; every closer framing at least 2 s; the bubble curtain kept out of the closer framings (enlarged, it read as snow) and thinned in the wide ones; the side panes softened outright where they are seen close; captions' second line arriving sooner; the ending given 6.5 s. 89.2 s. All seven checks pass.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.5 | 1.5 | 1.5 | "One template ten times": wide, closer framing, wide, change, at about 8 s a scape |
| Believability | 1.5 | 1.5 | 1.5 | The copies of the scape in the side glass now read as blurred rather than stepped; the fish as flat side-on profiles; the room's light does not change with the tank's |
| Design and variety | 1.5 | 1.5 | 1.5 | Riverbed sparse, Cove a twin of Mountain |
| Motion and continuity | 1.5 | 1.5 | 1.5 | The shoal barely changes in a second and swims in parallel; the first frames of rising water an opaque slab; the lit empty tank already shows a bright band where the waterline will be (that band is in the filmed footage) |
| Finish | 1.5 | 1.5 | 1.5 | The closing line up 2.9 s, less than the credit; the set itself (a scuffed card tray, a cable, a plain wall) |
| **Total** | **7.5** | **7.5** | **7.5** | |

**Official score: 7.5, level with round 2.** Four judges in a row have now given every criterion 1.5. The hand-over into the water, faulted in every earlier round, was called clean by one of them once they could see its frames.

## Film, round 4, the cut delivered on 2026-12-05

Two changes from round 3, both to its last two parts: the closing line held 4.1 s (the credit 2.2 s, then the fade), and Cove's second closer framing replaced by a slow push-in. 88.8 s. All seven checks pass. This was the file at `output/aquarium_dream.mp4` until the owner's note of 2026-12-06 (rounds 5 and 6 below); it is in the history at commit `0bca162`.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.5 | 1.5 | 1.5 | Opening quick (hands at 0.6 s, lamp on by 3.4 s, water at 6.4 s); after it, one unit of about 8 s ten times from one locked angle |
| Believability | 1.5 | 1.5 | 1.5 | Fish as flat side-on profiles in tidy same-direction rows; Blackwater a flat amber wash with its leaf floor curling up at the sides |
| Design and variety | 1.5 | 1.5 | 1.5 | Riverbed one bent plant on pebbles; Mountain and Cove near-duplicates; several scapes fill only the lower half of the tank |
| Motion and continuity | 1.5 | 1.5 | 1.5 | Closer framings are crops on the same axis; the clamp and cable go inside a lamp flare (one judge: clean; the other: hide it behind the water instead) |
| Finish | 1.5 | 1.5 | 1.5 | Captions legible and well set; the set itself (scuffed card base, olive-grey room) in every frame; captions sit where a feed's buttons go |
| **Total** | **7.5** | **7.5** | **7.5** | |

**Official score: 7.5. The scoring loop stopped here: two rounds in a row with no gain.** Rounds 5 and 6 were not run to chase the score; they answer a note from the owner.

## Film, round 5: the owner's note on the cuts back to wide (2026-12-06)

The owner watched the round-4 cut and wrote: "I don't like how the video zooms in and then abruptly goes back to the original image, it will be better if there is a zooming out transition." Every closer framing and every push-in in that cut ended on a hard cut back to the whole tank, ten times. Six judges had read frame strips of those cuts and none had named it: a strip of frames does not show how a cut feels in motion. This is the first thing in the film judged by someone watching it play.

What changed: after every closer framing the camera eases back out to the whole tank over 1.3 to 1.5 s with time running on (the fish swim through the move); nothing returns by a cut. A framing at zoom 1.0 is now the full frame exactly, so the pull-back's last frame and the wide shot's first are the same picture (measured difference 0.0 at four frames); the two things done only to closer framings (softer side panes, no bubble curtain) now come in with the zoom instead of switching. Captions wait until a pull-back is nearly out, because over a closer framing they sit on the picture. 90.1 s. All nine picture and sound checks pass.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.5 | 1.0 | 1.5 | Ten scapes on one recipe: whole tank and caption, closer, a 1.3 s ease-out, change |
| Believability | 1.5 | 1.5 | 1.5 | Fish flat and evenly lit in the closer framings; the same ripple pattern under the surface in every scape |
| Design and variety | 1.5 | 1.5 | 1.5 | Mountain and Cove alike, Riverbed thin, upper half of several tanks empty |
| Motion and continuity | 1.5 | 1.5 | 1.5 | The four push-ins reverse the instant they arrive, with no hold |
| Finish | 1.5 | 1.5 | 1.5 | Olive-grey room and stained base; credit at full strength for about 1.3 s |
| **Total** | **7.5** | **7.0** | **7.5** | |

**Official score: 7.25, down a quarter point.** Neither judge faulted a pull-back. Both said the same thing of the whole: ten excursions in 72 s, each returned by an identical ease-out, is a camera that never rests ("a formula, not intent"); about half of the film was in a closer framing or moving, and no wide rest lasted more than 4.4 s. The owner's fix was right and I had applied it to a cut with too many moves in it.

## Film, round 6, the delivered cut (2026-12-06)

What changed from round 5: six closer looks instead of ten, at most one for any scape, 7 to 16 s apart (a cut-in on Iwagumi; a push-in on the Dutch garden; three changes of scape seen close, Mountain to Forest, Riverbed to Jungle, Blackwater to Lotus; a push-in on Cove); each push-in held 1.5 s at its closest before the camera eases back; wide stretches of about 10 s between them, each with a change of scape inside it; the film ends on a still wide frame, with the credit held about 3.4 s before the fade. 92.1 s. All nine picture and sound checks pass. This is the file now at `output/aquarium_dream.mp4`.

| Criterion | Coordinator | Judge A | Judge B | Worst fault named |
|---|---|---|---|---|
| Opening and pacing | 1.5 | 1.5 | 1.5 | Opening strong; from 33 to 75 s the same cycle three times (about 10 s wide, a 4 s close shot, a 1.3 s pull-back) |
| Believability | 1.5 | 1.5 | 1.5 | Fish read as pasted: crisp, bright, side-on, in ladders, untinted in the amber water |
| Design and variety | 1.5 | 1.5 | 1.5 | Riverbed and Cove sparse, Cove repeats Mountain; Dutch and Forest plants look plastic |
| Motion and continuity | 1.5 | 1.5 | 1.5 | One judge: the 1.5x cut-ins on the same axis read as a jump, and closer framings slice the lamp at the frame edge. The other: the shoal holds a rigid column. Both called the pull-backs and the wipe clean |
| Finish | 1.5 | 1.5 | 1.5 | The stained card base and the cable in every frame; one judge found the captions' second line marginal at phone width, the other found the captions legible and well timed |
| **Total** | **7.5** | **7.5** | **7.5** | |

**Official score: 7.5, level with round 4, now with the owner's change in it.** On camera movement both judges wrote "intentional", against "too much" from both judges of round 5. What they would still adjust: the first 33 s is busier than the rest (three excursions with rests of about 4 s); the middle is regular; the last 12 s is still, and the Floating Islands never get a closer look (there is no room for one without shortening the closing line or the credit).

### Where the film stands

| | Baseline (v1) | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 | Round 6 (delivered) |
|---|---|---|---|---|---|---|---|
| Judges | 6.5, 6.5 | 6.5, 6.5 | 7.5, 7.5 | 7.5, 7.5 | 7.5, 7.5 | 7.0, 7.5 | 7.5, 7.5 |
| Length | 115.0 s | 89.2 s | 87.6 s | 89.2 s | 88.8 s | 90.1 s | 92.1 s |

The bar was 8. Editing took the film from 6.5 to 7.5 and no further; in rounds 2, 3, 4 and 6 every judge gave every criterion 1.5 out of 2. In a blind choice between the first film and the round-2 cut, both judges chose the new one and called it clear. Rounds 3 and 4 changed that cut only in the ways listed above. Rounds 5 and 6 answer the owner's note that the film must not cut back from a close-up: the way back is now always an eased pull-back. The delivered cut has not been compared blind with the round-4 cut; the owner asked for the change.

### What the last half point would take

None of it can be done by editing the frames that exist. In the judges' order of weight:

1. **The shoal.** The fish are seen side-on, swim in parallel and read as flat in the closer framings. Side-on was the owner's request at the rough cut; mixed headings and depths mean a new simulation and a full re-render (about 84 hours at the quality of this one).
2. **The same unit ten times.** Every scape is shown from one locked camera. A real second angle for some scapes needs new renders. Short of that, the brief's rule that each scape is on screen at least 7 s could be relaxed for the sparse ones, which would let the middle tighten to about 70 s: an hour's work, but it changes a requirement the owner approved.
3. **Riverbed, Cove and Blackwater.** Riverbed is sparse, Cove resembles Mountain, Blackwater's tint and leaf floor read as flat. These are designs the owner approved; rebuilding one is a few hours of work and about 9 hours of rendering each.
4. **The side glass.** The mirrored copies of the scape there are in the render. Softening them in the composite traded "stepped" for "blurred". Re-rendering only those two strips of every frame is possible; my estimate is 15 to 20 hours, unmeasured.
5. **The set.** A scuffed card tray and a plain wall are in the owner's footage. A grade can warm the room; it cannot change the tray.
6. **The clamp and cable.** They now leave inside the lamp's bloom on the still plate. Both obvious alternatives touch the filmed footage: painting them out under the flash as the lamp comes on, or painting them back in behind the water for the whole film.

The helper render the owner allowed (a fish matte and ripple light, four to eight hours) was not run: the believability faults the judges name are the fish's heading and formation and the side glass, which a matte does not change.

## The short for LinkedIn

Asked for on 2026-12-05: 10 to 20 seconds, all ten designs, made to hold a reader scrolling a feed. Two wordings were asked for: A in the first person, B neutral.

- **Benchmark:** short-form video by skilled creators: a first frame that stops the scroll, a clear promise in the first two seconds, a rhythm that holds, text readable on a phone.
- **Rubric:** first frame and first two seconds; story with the sound off; the ten designs; rhythm and cuts; text and finish. 0 to 2 each.
- **Evidence:** `src/qa/short_evidence.py`, cut from the rendered files: every 15th frame, the first 0.6 s, the lamp coming on, three cuts frame by frame, the closing lines, frames at phone width, frames of the 4:5 file.
- Two fresh judges every round; each scores both versions.

| Round | What was judged | A (judge 1, judge 2) | B (judge 1, judge 2) |
|---|---|---|---|
| 1 | 15 s. Opens on the filmed tank (A) or a wide scape (B); whole tank in frame throughout; dark serif type on the floor under the tank; scapes 0.7 to 1.0 s each | 6.0, 6.5 | 5.5, 6.0 |
| 2 | 18 s. Opens on a close-up of a finished scape, then the filmed tank; a second per scape | 7.5, 7.0 | 7.0, 7.5 |
| 3 | 18 s. Hybrid wording, heavier type, lamp's white-out tamed, two scapes framed closer | 7.0, 7.0 | 6.5, 7.0 |
| 4 | 19 s. Rebuilt: every scape in one tight framing, bold light type on a shade along the bottom, counter enlarged, camera eases back to the whole tank for the closing card | 8.0, 7.5 | 7.5, 7.0 |
| 5 | 20 s. End card held longer on a deeper shade, closing line at full size, filmed footage at one speed, one longer beat | 7.5, 8.0 | 7.0, 7.5 |
| 6 | 20 s. One hand shot, Dutch garden as cover and closing scape, deeper shade under the closing lines | 7.5, 7.5 | 7.5, 7.0 |
| 7 | 19 s, as delivered. One framing for all ten, the opening lines given more time, one closing card, the fact sheet corrected | **8.0, 8.0** | 8.0, 7.5 |

What each round's judges faulted, and what was done:

1. **Round 1.** The first frame of A was "a dusty empty glass box"; scapes too brief to register; the counter and credit tiny; type 4 px from the edge of the 4:5 file. Done: open on a finished scape with motion, first-person words after it; a second per scape; labels present from the first frame of each cut; larger type; softer lamp flares.
2. **Round 2.** The promise arrived late; nothing said "AI"; the tank small in a tall frame with dead floor below; Dutch seen twice; closing line smaller than the rest. Done: "Claude, an AI" named; the lamp's white-out eased; closing lines at full size.
3. **Round 3.** Flat. The same structural faults came back: type squeezed between the tray and the crop edge, a small tank, two scapes framed differently from the other eight. This was a layout that could not be polished further, so it was rebuilt rather than adjusted: tight framing on all ten (cut from the double-size renders, so nothing is enlarged), and light type on a shade over the bottom of the picture, well inside the 4:5 crop.
4. **Round 4.** Up to 7.75 for A. Left: the end card too brief and sitting on the white tray, the closing line smaller than the others, the lamp clipped in the 4:5 file's last frames, the promise landing after two seconds, the filmed footage changing speed four times. Done for round 5: end card held 2.5 s on a deeper shade; closing line at full size on three lines; the 4:5 crop rises as the camera pulls back so the lamp stays in; filmed footage at one speed with one jump; the promise on at 1.9 s; one longer beat (Blackwater) to break the even rhythm.

5. **Round 5.** Level with round 4 (A 7.75). Named by both judges: the line "I filmed an empty tank." on screen under a second and still fading in; the filmed footage in two snippets; Dutch garden seen twice (cover and 02/10); the closing line white on pale sand for its first frames, and too brief. Done for round 6: one continuous shot of the hands with its line there from the first frame; the lamp's flare carries the cut from the unlit tank straight to the rising water; Dutch garden moved to the end as 10/10, so the short closes on the scape it opened with and loops; rock scapes spaced apart and Cove framed on its arch; the shade deepens as the closing line arrives, and the line holds 1.8 s.

6. **Round 6.** Flat again (A 7.5). By the stop rule (two rounds in a row gaining under half a point) the scoring loop ends here. What the two judges named: three lines of words pass in 3.7 s and each wants longer (one judge asked for the opening slowed to 1.5, 1.5 and 2.0 s, the other for the promise inside 1.7 s); in 9:16 a cube tank shown whole fills only part of a tall frame; the closing takes a quarter of the runtime. Two faults were slips of mine in that round, not of the design: Cove framed differently from the other nine, and a fact sheet that gave the judges 47 px as the type's margin to the 4:5 crop when the files measure 72 px. Corrected in the delivered files: one framing for all ten; hook 1.0 s, second line 1.2 s, the promise held 2.0 s; the closing thought and the credit merged into one card held 2.7 s, which also gave that time back to the opening.

7. **Round 7, the delivered files.** A: 8.0 from both judges, with story-with-the-sound-off at full marks from both. B: 8.0 and 7.5. My own score for A is 8.5, so the official score, the lower of the two, is **8.0**. This round was run after the stop rule had been reached, because two of round 6's faults were my slips rather than the design's; it is reported as such. What the judges would still change, none of it done: the credit set smaller than the closing thought; the lamp just touching the top of the 4:5 file's last frames; the promise landing at 2.2 s rather than inside 2; the beats tightening toward the end instead of holding even; the scapes filling more of the 4:5 height.

**Result: version A (first person) 8.0, version B (neutral) 7.75.** Every judge from round 3 on preferred A for LinkedIn. Not judged in any round: playback (whether ten lamp flares in eleven seconds read as rhythm or flicker, how the sped-up hands look) and all sound.

On wording: in rounds 1 and 2 the judges split, and both asked for a hybrid (a claim on the first frame, then the first person). From round 3 on, with that hybrid in place, every judge preferred the first-person version (A) for LinkedIn.
