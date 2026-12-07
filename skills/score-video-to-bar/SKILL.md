---
name: score-video-to-bar
description: Rate a finished video out of 10 and, if wanted, improve it round by round until it reaches a stated bar (for example 8/10), using evidence cut from the rendered file and fresh judges who have not seen the work. Use this whenever the user asks to rate, score, grade, review or critique a film, short, reel, animation, screen recording or any other video file, asks "is this good enough to post", wants a video improved "until it scores N", or wants two versions of a video compared. Also use it before calling any video you made finished, even if nobody asked for a score. Includes a script that builds the evidence pack from any video file.
---

# Score a video to a bar

Whoever made a video stops seeing its faults. This skill replaces "it looks good to me" with a score that someone else arrived at from the finished file, and a loop that raises it.

It came out of a 92-second film and a 19-second short that were scored this way over thirteen rounds. Three things from that work shape everything below:

- The maker's first score matched two independent judges exactly (6.5), but the judges' reasons were sharper and they were the ones worth fixing.
- Three rounds of adjusting sizes and timings moved nothing. Rebuilding the layout moved the score in one round.
- Six judges reading frame strips never noticed ten abrupt cuts. The owner noticed on first playback. Frames cannot show how a video feels in motion.

## Two ways to use it

- **Rate only** ("rate this", "is it good enough to post"): do steps 1 to 5 once, then report the official score, the worst faults, and what to fix first. Stop there.
- **Score to a bar** ("improve it until it scores 8"): do steps 1 to 5, then repeat 6 and 7 until the stop rule.

You may be scoring your own work or someone else's file. The steps are the same; where they say "your own score" it means whoever is running this skill.

## The loop

1. Write the benchmark and the rubric.
2. Build the evidence pack from the finished file.
3. Score it yourself, in writing, before anyone else does.
4. Have two fresh judges score it from the pack.
5. Official score = the lower of your own score and the judges' average. Record the round.
6. Fix the lowest criterion.
7. Re-render, rebuild the pack, judge again with new judges. Stop at the bar, or when two rounds in a row gain under half a point.

Keep everything in one file, `scorecard.md`, next to the pack: the benchmark and rubric at the top, then one section per round. Start it from `references/scorecard_template.md` and delete the sections you do not use.

## 1. Benchmark and rubric

Ask what the bar is if it was not given (8 is a sensible default: polished, only minor nits). Then write down, before looking at the video critically:

- **The benchmark:** who watches this, on what, how many times, at what speed. "A showcase film watched once on a phone in a social feed" is a different test from "passes as real footage under pixel inspection", and a score means nothing until this is fixed.
- **The rubric:** five criteria, 0 to 2 points each, half points allowed, total out of 10. Anchor each in words: 2 = a viewer notices nothing wrong, 1 = a flaw a viewer notices that does not spoil it, 0 = distracting.
- **Total anchors:** 6 = rough edges a viewer notices at normal speed; 8 = polished, only minor nits; 9 = nothing to send back.

`references/rubrics.md` has two rubrics that worked (a film, a short for a feed) and how to adapt them. Keep the rubric fixed across rounds, or scores cannot be compared.

## 2. Evidence pack

Judges look at evidence cut from the file a viewer would get, never at the project, the timeline or anyone's description of it. Build it with the bundled script, in two passes.

**First pass, plain:**

```bash
python <this skill's folder>/scripts/evidence_pack.py --video path/to/video.mp4 --out path/to/pack
```

It needs Python with `opencv-python` and `numpy`, and `ffmpeg`/`ffprobe` on the PATH. It reads the whole file (about 35 seconds for 90 seconds of 1080x1920) and writes:

- `01_overview.jpg`: 24 frames across the whole video
- `02_first_three_seconds.jpg`: the opening, where a feed viewer decides to stay
- `03_hard_cuts.jpg`: the frame either side of each hard cut it found
- `04_motion_a/b/c.jpg`: one second of movement at three points
- `05_ending.jpg`, `05b_last_second.jpg`: how it goes out
- `06_phone_width.jpg`: frames at 390 px wide, the size text is really read at
- `still_*.png`: full-size frames
- `facts.md`: container and streams, shot lengths, loudness, the files in the folder, and what the pack cannot show

Every sheet is kept under about 2000 px wide so that a reader sees each frame at its stated width; long strips are split into numbered parts.

**Read the first pack yourself.** Note the times at which captions or titles are on screen, and the moments most likely to go wrong (a transition, a hand-over between footage and render, a camera move, the last hold).

**Second pass, aimed at this video** (into the same folder; it replaces the first):

- `--text-at 3.5,41,88`: times of frames carrying text, so legibility is judged at phone width. Without it the phone-width frames are evenly spaced and may miss the text.
- `--safe-area 4:5`: outlines the centred area a feed's crop keeps, on those same frames, and prints its rows and columns in `facts.md`. Use it for anything headed for a feed that crops tall video.
- `--moments moments.json`: extra strips or stills for the moments you noted. The format is at the top of the script.
- `--notes notes.md`: what the file cannot say for itself. If you made the video: what the sound is made of, the caption texts, what each shot is meant to show. If you did not: the captions as you read them off the frames, and a plain statement of what you do not know. Keep it factual either way; do not explain faults away.

If a strip does not show the thing a judge needs to see, fix the pack before sending it to anyone.

## 3. Your own score first

Score each criterion from the pack and write one line on the worst fault per criterion, in the scorecard, before the judges report. It keeps you honest about how far apart you are.

## 4. Two fresh judges

Start two subagents with no knowledge of the work, its history or any earlier score. Tell the user you are doing so: each judge takes a few minutes and a fair amount of reading, and some setups want the user's go-ahead before agents are started. Give each only:

- the pack folder (they read `facts.md` first, then every image),
- the benchmark and rubric with anchors,
- the brief in `references/judge_brief.md`.

Do not tell them what changed, what you hope for, or what earlier judges said. A judge who knows the history scores the improvement, not the video. Use new judges every round for the same reason.

The brief asks each for: a score per criterion, the worst fault per criterion with its time, the three changes they would make first in order, and what they could not judge from the evidence.

Judges only read the pack. They must not re-render, re-encode or re-assemble anything. Wait for both reports before writing the round up.

If you cannot start subagents, say so in the scorecard: the score is then your own and unverified.

## 5. The official score

**Official score = the lower of your own total and the average of the two judges' totals.** Do not round up; a quarter point (7.25) is a valid score. Record the round in the scorecard: what changed since the last round, the table of scores, the worst fault named per criterion, what the judges would change first, and what was not judged.

Where the judges list the same changes in different orders, put first the ones both named, then the rest by how low the criterion they belong to scored.

For a rate-only request, report now (see Reporting) and stop.

## 6. Fix the lowest criterion

Work on the criterion with the lowest score, taking for each criterion the lower of your score and the judges' average. If two tie, take the one whose fault both judges named.

If a fault needs something expensive (a re-render, new footage), say what it would cost if you know how the video was made, and look for a way to answer it from what already exists. If you do not know how it was made, say that the cost depends on that.

**When two rounds name the same fault, stop adjusting and change the structure that causes it.** A caption that is still "thin at phone width" after two size increases needs a different treatment, not a third size.

Watch for faults the fix itself creates. Shortening every hold by the same amount removed "identical 7-second holds" and created "the same cycle ten times".

## 7. Judge again, and when to stop

Rebuild the pack from the new file and repeat from step 3 with new judges and the same brief. Stop when the official score reaches the bar, or after two rounds in a row that gain less than 0.5.

If it stalls below the bar, report the score as it is. Say what holds it there and what the remaining points would take (hours of rendering, a decision that belongs to the owner). A 7.5 reported as 7.5 with reasons is more useful than an 8 nobody else would give.

## Replacing a version someone already approved

Before a new version replaces an approved one, run a blind comparison: two fresh judges get both packs labelled only A and B (assign the letters at random, and differently for each judge), with the benchmark, and say which they would publish and why. Replace only if both prefer the new one. Keep the old version retrievable either way.

## What judges cannot see

Frame strips and loudness numbers do not show whether a cut jars, a camera move drags, a hold feels long, or what the sound is like. They also cannot show what a platform's own player draws over the picture (controls, captions, a progress bar, usually along the bottom) or which frame it picks as the cover. Say this in every report, and name the person who has to watch it play:

- Give the owner a copy they can open on their phone as well as the full file. If the file is too large to send, a two-pass encode to a target size does it: video bitrate in kbit/s = (target MB x 8000 / seconds) minus 128 for the sound, for example `ffmpeg -i in.mp4 -c:v libx264 -b:v 2200k -pass 1 -an -f null NUL` then `ffmpeg -i in.mp4 -c:v libx264 -b:v 2200k -pass 2 -c:a aac -b:a 128k -movflags +faststart out.mp4` (`/dev/null` in place of `NUL` outside Windows). Encoding is a heavy job; run it by itself.
- Treat what they say after watching as the only test of motion and sound. One sentence from playback can outweigh several rounds of frame-reading.
- Turn what they say into a rule and, where you can, a check, so the next cut cannot repeat it.

## Reporting

Lead with the official score and the bar. Then: the per-criterion table, the worst faults, what to fix first in order, what nobody judged, and, if the bar was not reached after the loop, what it would take. Give the path of the scorecard.
