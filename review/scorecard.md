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
