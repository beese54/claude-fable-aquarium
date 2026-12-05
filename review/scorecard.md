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
