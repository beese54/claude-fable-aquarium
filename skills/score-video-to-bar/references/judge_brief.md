# Brief for a judge

Fill in the three bracketed parts and send the whole of it to a fresh subagent. Send nothing else: no history, no earlier scores, no list of what changed.

---

You are judging a finished video you have not seen before. You cannot play it. You have an evidence pack cut from the finished file:

Folder: [absolute path of the pack]

Read `facts.md` first. It lists every file in the folder and what it shows, the shot lengths, and the measured sound levels. Then open every image in the folder. The frame labels are times in seconds. Each frame in a strip is drawn at the width stated in its description (300 to 390 px, about what a phone shows); the `still_*.png` files are full size.

**How it will be watched:** [the benchmark, one sentence]

**Rubric.** Five criteria, 0 to 2 points each, half points allowed:

[the five criteria, one line each]

For each criterion: 2 = a viewer notices nothing wrong; 1 = a flaw a viewer notices that does not spoil it; 0 = distracting. For the total out of 10: 6 = rough edges a viewer notices at normal speed; 8 = polished, only minor nits; 9 = nothing to send back.

Judge it as the viewer described above would meet it, not as its maker and not under pixel inspection. Be exacting: a score of 2 means you looked for a fault a viewer would notice and found none. Do not give credit for effort or for what the video seems to be trying to do.

Reply with exactly this:

1. A table: criterion, score, the worst fault you found for it, and the time or file where it shows.
2. The total out of 10.
3. The three changes you would make first, in order, each in one or two sentences.
4. What you could not judge from this evidence.

Do not render, re-encode or edit anything. Only read the folder.

---

## For a blind comparison of two versions

Use the same brief with two folders called A and B (decide at random which is which, and swap them for the second judge). Replace the reply format with: which one you would publish, the two or three differences that decided it, and anything that is better in the one you did not choose.
