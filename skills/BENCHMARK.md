# Do the skills help? A with-and-without benchmark

2026-12-08. One realistic request per skill, run once by a fresh agent with the skill and once by a fresh agent without it, on the same inputs. Each run was graded against statements written before the runs. The requests and statements are in each skill's `evals/` folder, in the layout `claude plugin eval` reads, so the same cases can be run again.

## Result

| Skill | Request | Statements held with / without | Seconds with / without |
|---|---|---|---|
| `score-video-to-bar` | Rate a 19-second short against a bar of 8 | 8 of 8 / 5 of 8 | 373 / 162 |
| `cut-on-fixed-frames` | Fix a cut that snaps back from every close-up | 7 of 7 / 7 of 7 | 278 / 337 |
| `unattended-render` | Run a 90-frame job that survives a stop | 8 of 8 / 8 of 8 | 158 / 323 |
| `cg-into-footage` | Find the camera from one photo of a tank of known size | 7 of 7 / 7 of 7 | 328 / 461 |
| `blender-procedural-scenes` | A product still in three variations, with a close look | 8 of 8 / 8 of 8 | 451 / 771 |
| `synth-ambient-sound` | A soundtrack for a silent 20-second clip, redoable from its edit list | 9 of 9 / 8 of 9 | 155 / 372 |
| `one-sim-many-scenes` | One shoal through four dissolving scenes | 9 of 10 / 9 of 10 | 310 / 806 |
| `aquarium-dream` (this repo's runbook) | Hold one caption half a second longer | 6 of 6 / 6 of 6 | 712 / 513 |
| **All** | | **62 of 63 / 58 of 63** | **2,765 / 3,745** |

Tokens were about equal: 812 thousand with the skills, 851 thousand without (not counting the two judges that `score-video-to-bar` starts).

## What it shows

- **Most requests were solved without a skill.** Five of the eight cases are tied at full marks. Unaided, the model solved the camera to 5.5 mm, wrote a resumable job runner, found that closing this laptop's lid makes it sleep, built a mug on a table by a window, and said plainly that nobody had listened to its soundtrack.
- **Where a skill changed the result:**
  - Rating a video. Without the skill there were no independent judges, so the score (7.5) was one opinion, and nothing was checked at phone size. With it, two judges scored 7.5 and 7.0 and the official score was 7.25, the figure an earlier test of the same short had reached.
  - The soundtrack. Without the skill the finished file measured -18.1 LUFS against a floor of -18. With it, -16.1, on target.
- **Time.** The skill runs were faster in six of eight cases, often by half, because the script already existed: the soundtrack in 155 s against 372, the shoal in 310 s against 806. Rating a video was slower with the skill, because it runs two judges.
- **The run without the runbook beat the runbook.** Asked to hold a caption longer, the agent with the project's runbook assembled two pieces and reported about an hour of assembly left. The agent without it re-assembled only the 210 frames the caption touches and spliced them into a copy of the delivered film, in 257 seconds, with the film's checks passing. That route is now `python src/comp/assemble_pieces.py patch`, and the runbook uses it: the same change takes 4 min 36 s.
- **The shoal: two different answers, each missing one statement.** With the skill the fish flock and one of them skims a rock for 24 frames at a dissolve; the run reported it with a tested one-number fix but left the user's scenes as declared. Without the skill each fish laps in its own lane at a steady speed: nothing touches anything, nothing ever hovers, and nothing guards against a stale file. Which looks more like a shoal is not something these statements measure.
- **The re-cut: both pass, with different taste.** Without the skill all ten closer looks were kept, each given a way back (6.8 a minute; the validator warns that the camera never rests). With it, seven were kept with rests between. The project's own judges had scored those two choices 7.25 and 7.5.

## How far to trust it

- One case per skill and one run per configuration. A difference of one statement in one case could be reversed by a second run.
- The runs were graded by the author of the skills, not blind. Where a statement can be measured (length, loudness, positions, frame counts, errors from a validator) it was measured with a script; the rest was read from the run's reply.
- One statement was wrong as first written and was corrected twice. It expected a few minutes of work to be left after the caption change, then an hour; the no-skill run showed neither was required. It now asks only that the times fit the route proposed. Both runs pass it.
- The statements cannot see what a person would: whether the soundtrack is pleasant, whether the fish look alive, whether the mug is the better picture.
- Three of the eight skills were written the same day they were tested, by the same author who chose the requests.

## Changes made because of it

- `src/comp/assemble_pieces.py patch`: re-assemble only the stretch a change touches and splice it into a copy of the film, proving that every other frame is untouched. The runbook now uses it for any change that leaves the film's length alone.
- The runbook says what to do when a command of four and a half minutes is moved to the background.
