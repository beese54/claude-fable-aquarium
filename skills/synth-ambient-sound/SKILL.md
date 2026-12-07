---
name: synth-ambient-sound
description: Make an ambient soundtrack for a video entirely in code - room tone, water, wind, held chords, bubbles, taps, clicks, whooshes and swells - timed from the edit, mastered to a loudness target and exactly as long as the picture, with no recorded samples and so no licensing question. Use this whenever a film, short, animation, render, screen recording or product video needs sound and there is no licensed music or recording to hand, whenever the user says "add sound", "it needs a soundtrack", "ambient audio", "sound design" or "the video is silent", whenever sound has to follow a cut that keeps changing, and whenever a track must hit a loudness figure (LUFS) or a true-peak limit. Also use it to measure any finished WAV or video for loudness, peaks, silence at the end and repetition. Includes ambient.py, which renders a track from a JSON cue sheet, measures it, draws it and puts it on the video, and make_sound.py, which redoes the whole track from an edit list with one command.
---

# An ambient soundtrack made in code

A track made by a script has three properties a downloaded one does not: nobody else owns any of it, it follows the edit (change the cut, run it again, and every sound is still on its picture), and the same cue sheet gives the same file every time (everything random is seeded).

This comes from a 92-second film whose whole soundtrack was generated: room tone and handling sounds over the filmed opening, water arriving, an underwater bed and a held chord that change colour with each of ten scenes, bubbles, and a breath of air on every transition. `scripts/ambient.py` is that generator made general. As a test it rebuilt the film's track from a cue sheet: exact length, -16.00 LUFS, every struck sound within a millisecond of its cue, and each scene within about 2 dB of the original.

**Nobody in this process has ears.** The tool measures and draws; it cannot tell you whether the track is pleasant. Say so when you hand it over, and ask the owner to listen once on headphones and once on a phone speaker.

## 1. Decide what the sound is for

- Most feeds play muted. The picture and captions must carry the story alone; sound adds place and weight. Do not put information only in the sound.
- Loudness: -16 LUFS integrated with a true-peak ceiling of -1.5 dBTP suits phones and the web (the tool's defaults). The ceiling sits half a decibel under -1 because encoding to AAC raises peaks slightly.
- Ambient, not music. A held open chord (root, fifth, octave: ratios 1, 1.5, 2) is neither major nor minor, so it colours a scene without telling the viewer what to feel. Anything with melody or rhythm is a different job.

## 2. Write the cue sheet from the edit

```bash
python scripts/ambient.py example cues.json
```

The cue sheet is JSON: the length, a list of **sections** (held atmospheres, one per scene or shot) and a list of **events** (single sounds at a time). The full format is at the top of `ambient.py`; the example shows every part.

- **Give the length as `"frames"` and `"fps"`, and set `"times": "frames"`** so that every `start`, `end` and `at` is a frame number of the film as cut. The track is then exactly as long as the picture, and nothing drifts. An `end` is where the next thing begins: a shot whose last frame is 119 ends at 120. Lengths (`duration`, `fade_in`, `fade_out`, `xfade`) stay in seconds.
- **Generate the cue sheet from the edit list in code; do not type times by hand.** `scripts/make_sound.py` is the pattern: two tables say what each shot and each moment sounds like, and one command turns the edit list into the cue sheet, the track, its picture and the finished video. Copy it and `ambient.py` next to the film and fill in the tables; whoever changes the cut later runs it again, without you. A track made for an earlier cut is the commonest sound fault, and `mux` refuses a track whose length differs from the video's.
- **A shot is either a held atmosphere or a passing sound.** Scenes become sections. A transition shot (water arriving, a dive, a wipe) becomes events across its length and gets no section; it is the gap in which the sections either side cross over.
- A sound for something *seen* (a tap, a switch, a splash) must land within half a frame of it: 17 ms at 30 fps. If the picture is filmed footage that the cut speeds up or trims, convert the moment's time in the clip through the cut; do not use the clip's own time.

| In a section | What it is | Settings (defaults) |
|---|---|---|
| `bed` | Shaped noise under everything. `kind`: `room` (air, optional mains hum), `water` (the muffled body of being under water), `wind` | `db` (-25 water, -50 room, -30 wind), `cut` Hz: lower is darker; `fizz` 0 to 1; `hum_hz`, `hum_db` |
| `pad` | A held chord with a breath of air on its partials | `root` Hz, `ratios` ([1, 1.5, 2]), `cut` Hz (900), `db` (-35), `air_db` |
| `bubbles` | Sparse single bubbles and short runs at random times | `rate` per second (0.5), `radius_mm` [1, 3]: bigger is lower, `cut` Hz, `db`. Rate times the scene's seconds is roughly how many you get: a 6-second scene at 0.5 has about three, and chance can leave it empty. For short scenes use 1 to 2.5 |

| Event | Use it for | Needs |
|---|---|---|
| `tap`, `click`, `clip` | A touch on glass or plastic, a switch, a spring clip | `at` |
| `hit` | Your own struck object | `at`, `modes`: [[Hz, decay s, level], ...], `duration` |
| `whoosh` | A transition: air that sweeps up and back down | `at`, `end` |
| `swell` | Something arriving: water, a wave | `at`, `end` |
| `flurry` | A cluster of fine bubbles, on a transition | `at`, `end`, `count` |
| `shimmer` | Light coming on, something waking. It arrives slowly (most of a second) and is very soft: over a room bed at -50 set `db` near -38. `root` is the chord root of the scene it leads into | `at`, `duration` (s), `root` |

Neighbouring sections cross over in the gap between them, so leave the gap where the picture's transition is. Sections of the same bed kind become one continuous bed whose settings glide; a change of kind (room to water) is a crossfade. A room or other dry scene usually has a bed and no chord.

## 3. Design rules

- **Only differences in level matter.** The whole mix is moved to the target at the end. What worked: room tone 25 dB under the main bed, the chord 10 dB under the bed, struck sounds peaking around -27 to -24, bubbles peaking near -11.
- **Give each scene its own colour** with three settings: the chord's root, how bright the bed is (`cut`), and how busy the bubbles are. Move the root by fourths and fifths between scenes (a fourth down from 146.83 Hz is 110, a fifth up is 220.2); with three or more scenes, come home to the first root at the end.
- **Darker means more muffled, not quieter.** The bed keeps its strength as `cut` falls, so a dark scene does not sound like a drop in volume.
- **Nothing may repeat.** Every held sound wanders on random curves and every bubble arrives at a random time. A loop is heard within seconds; the report checks for one.
- **Keep the weight between about 80 and 600 Hz.** Deep bass uses up headroom and a phone speaker cannot play it.
- **Width from difference.** Beds and chords are generated separately for left and right; one-source sounds (hum, taps) sit near the middle. The report's left/right figure should be near 0 for a bed and must not be near 1.

## 4. Render, and read what it prints

```bash
python scripts/ambient.py render cues.json track.wav --png track.png
```

A few seconds for a 20-second track, about 40 for a 90-second one. It exits 1 and lists `PROBLEMS` if any of these fail:

| Line | Good | A problem means |
|---|---|---|
| length | equals frames / fps to the sample | the cue sheet's length is wrong |
| loudness, true peak | within 0.5 of the target; under the ceiling | cross-checked against ffmpeg's own meter when ffmpeg is installed |
| last 10 ms | below -60 dB | the track would click when it stops; raise `fade_out` |
| gain; limiter | any gain; the limiter taking off up to about 2 dB on under 1% of samples | more than 3 dB or 2% prints a note: one layer is much peakier than the rest, so lower its `db` |
| bubbles per section | every section that asked for bubbles has some | none prints a note: raise that section's `rate` |
| each section's level | what its settings imply: scenes with the same `db` within a few dB of each other, a room about 25 dB under them | below -75 dB is reported as silent: the section has no layers |
| left/right | near 0 | near 1 is mono |
| `tap at ... heard at ...` | within 20 ms | the sound is off its picture |
| level stops resembling itself | later likeness well under 0.7 | a bed that repeats |

Then look at `track.png` (read the image): each section should show as its own band, events as marks along the bottom at their cues (two events on one frame share a mark), a whoosh as a rise and fall, a swell as a rush that starts within a third of a second and dies away slowly, the end fading to black. A section that looks the same as its neighbour will sound the same.

## 5. Put it on the picture

```bash
python scripts/ambient.py mux film_silent.mp4 track.wav film.mp4
```

The video is copied without re-encoding and the sound is stored as AAC at 192 kbit/s. Then measure the finished file, because that is what people will hear: `python scripts/ambient.py measure film.mp4`. Encoding moves the loudness by about a tenth and can raise the true peak by a few tenths of a decibel, which is what the ceiling's margin is for; it must still be under -1. `measure` takes any WAV or video, with or without a cue sheet.

## 6. Hand over honestly

Tell the owner: the track was made in code and measured, nobody has listened to it, and here is what to listen for (is anything harsh or tiring, do the scene changes feel like changes, is any sound late or early against its picture, does it hold up on a phone speaker). Tell them which number changes what: a layer's `db` for its level, `cut` for brightness, `rate` for busyness. And tell them that moving a cut reshuffles where the random bubbles fall, so a scene will not sound identical after a re-cut, though an unchanged edit always gives the identical file.

## Adding a sound

Three mechanisms make everything here, and new sounds should use them rather than samples:

- **Struck things** are a few decaying sine modes plus a contact tick (`modal_hit`). A `hit` event takes the modes directly; low, long modes sound large and wooden, high, short ones small and hard.
- **Continuous things** are noise shaped by a filter that moves in time (`shaped_noise`), with the movement on `slow_noise` curves.
- **Bubbles and drops** are a damped sine at about 3 / radius (m) Hz whose pitch rises as it dies (`bubble`).

To add an event kind, write a function that returns the sound, add its default level to `EVENT_DB` and a branch in `one_shots`. Rain, fire, footsteps and voices are not included.
