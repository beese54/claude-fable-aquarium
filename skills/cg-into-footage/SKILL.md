---
name: cg-into-footage
description: Put a rendered 3D scene into real footage from a phone or camera so that it sits in the room - same camera, same light, same colour, same grain - starting from a locked-off clip and an object of known size in the shot. Use this whenever a 3D render, Blender scene, product model or procedural animation has to be combined with filmed footage or a photograph - "make my real tank/desk/room come to life", "add a 3D object to this video", "match the camera", "the render looks pasted on", "the CG doesn't match the footage" - or when planning how to film a clip that will later get rendered content. Covers preparing the plate, solving the camera from a known object, rebuilding the room, one colour pipeline for plate and render, matching grain and sharpening, and checking the hand-over. Includes a camera solver and the shared display transform.
---

# Put a rendered scene into real footage

A render placed over footage looks pasted on for a small number of reasons, and each has a specific cure:

| What gives it away | Cure |
|---|---|
| The perspective is slightly off; edges do not line up | Solve the camera from an object of known size in the shot (step 2) |
| The render's surroundings are wrong: reflections show a studio, not the room | Rebuild the room and project the footage onto it (step 3) |
| Highlights and colour differ between render and footage | One tone curve for both, applied once (step 4) |
| The render is cleaner and softer or sharper than the footage | Measure the footage's grain and sharpening and give them to the render (step 5) |
| A visible step at the moment the render takes over | Take everything the render does not need from the footage itself, and check the hand-over with numbers (steps 6 and 7) |

This comes from a film that opens on a phone clip of an empty glass tank and lets the tank fill with rendered water, plants and fish. The worked example with all its code is at https://github.com/beese54/claude-fable-aquarium (`src/plate/`, `src/colour.py`, `src/blender/room.py`, `src/comp/composite.py`). `references/method.md` goes through each step in detail; read it when you reach that step.

## Before filming (if the clip does not exist yet)

- **Lock the camera off.** A tripod or a fixed rest. A hand-held clip needs tracking for every frame, which this skill does not cover.
- **Have an object of known size in the shot**, with corners and straight edges visible at different depths: a box, a tank, a table of measured size. Measure it with a ruler and write the numbers down.
- **Let the clip run on a few seconds after the last thing happens**, with nothing moving. Those still frames become the clean plate.
- **Note anything that will be in the footage but not in the 3D scene** (a cable, a clamp, a hand). It has to leave the picture on purpose, not vanish when the render takes over.

## 1. Prepare the plate

- Keep the original clip untouched and out of any public repo; work from copies. If a copy is committed, strip its audio and metadata first (`ffmpeg -i in.mp4 -c:v copy -an -map_metadata -1 out.mp4`).
- **Phone clips are usually HDR** (`ffprobe` shows `bt2020` and `arib-std-b67` or `smpte2084`). Tonemap to SDR once, with a fixed filter, and use that version everywhere. Skipping this gives grey, washed-out frames.
- **Make the clean plate** as the per-pixel median over time of the still frames at the end. It has the picture without the grain.
- **Check the exposure had settled.** A phone's auto-exposure keeps drifting for seconds after a light changes. If the still frames differ in brightness, match each to the last ones before taking the median.
- **Measure the grain** from the same frames (how much each frame differs from the median, by brightness). Step 5 needs it.

## 2. Solve the camera

Read features of the known object off the clean plate: pixel positions of corners you can see, and of points on straight edges whose ends you know. An image viewer shows the frame far too small for this, so make views you can read coordinates from:

```bash
python <this skill's folder>/scripts/pick_helper.py --image clean_plate.png --out views --overview            # whole frame, grid every 100 px
python <this skill's folder>/scripts/pick_helper.py --image clean_plate.png --out views --at 412,655 --at 890,640   # 14x view around each position
```

Find each feature roughly on the overview, make an enlarged view there, and read its position off the grid. Each block in the view is one pixel and the grid lines run through the middle of every fifth pixel, so the boundary between pixels 84 and 85 is 84.5. `--radius 55 --scale 8` gives more surroundings; `--stretch` brings out faint edges but changes the colours. Write the pixel positions with their real positions in millimetres into a picks file. Then check the picks and solve:

```bash
python <this skill's folder>/scripts/pick_helper.py --image clean_plate.png --out views --picks picks.json   # every pick marked, and all of them on picks_sheet.jpg
python <this skill's folder>/scripts/solve_camera.py --picks picks.json --image clean_plate.png \
    --out camera.json --overlay camera_overlay.jpg
```

It solves position, aim and focal length together and writes them in OpenCV form and as a Blender camera (`matrix_world`, lens and sensor fit). The picks format is at the top of the script. It needs `numpy`, `scipy` and `opencv-python`.

- **The object's frame:** X right, Y away from the camera, Z up, origin at the object's outer front-bottom-left corner. The scene is then built in the object's own measurements.
- **Points and lines.** Use at least six points spread in depth as well as across the picture; points all in one plane cannot fix the focal length. Often only about six corners are cleanly visible (the rest are hidden or murky). That is normal: lines make up the rest. A line is one pixel on a straight edge plus any two known positions on that edge, which need not be visible; pick the same edge at several pixels if it is long.
- **A murky corner** (sealant, glare, something in front): do not guess it. Read the edges that meet there where they are clean and enter them as lines, or intersect them to place the point.
- **An edge with width** (a glass seam, a bevel) shows as a band a few pixels wide. Use the middle of the band, every time.
- **A box with walls, such as a glass tank:** decide for each feature whether it is on the outside or the inside. Seen from the front, the outline of the front face is the outer box (X = 0 and X = width, Y = 0). The corners you see at the back, through the box, are the inner ones (one wall thickness in from each side, at Y = depth minus the wall). The floor you see is the top of the bottom pane (Z = one wall thickness), not Z = 0. Mixing inner and outer costs several pixels.
- **Aim for about 1.5 px RMS or better on the points** at 1080 px wide. The script fails if the points alone, or everything together, are worse than 2 px. It prints the error of every feature; re-read the worst ones rather than deleting them.
- **Look at the overlay**, on the double-size copy (`camera_overlay_2x.jpg`) or through `pick_helper.py --image camera_overlay_2x.jpg --at ...`. Red is the outer box, light blue the inner box, magenta your lines, green your picks. Every drawn line should lie on its real edge, above all edges you did not pick: those are the real test, more than the number.
- **Check the answer is believable:** the camera's height above the floor and its distance from the object should match where it was standing. `lens_mm` goes with the 36 mm sensor written beside it; it is not the phone's real lens.

## 3. Rebuild the room

The render needs the real surroundings: glass and water reflect and refract them, and if the camera moves they must show parallax.

- With the solved camera, cast rays through pixels onto planes you know (the floor the object stands on, the wall behind) to get the positions of the room's surfaces in the object's frame.
- Paint the object, and anything else the render will replace, out of the clean plate, and project that plate from the solved camera onto the rebuilt surfaces as an emissive material. From the solved position the room looks exactly as filmed; from nearby positions it shows true parallax.
- Build real geometry for things that cast light or shadow into the render (a lamp) or sit in front of it.

## 4. One colour pipeline

Renders are scene-linear; footage is display-referred. Use the bundled transform for both:

```python
from display_transform import display_to_linear, linear_to_display
plate_linear = display_to_linear(plate_srgb)      # once, when preparing the plate for the renderer
out = linear_to_display(composite_linear)         # once, at the end
```

Because one is the exact inverse of the other, filmed pixels that pass through the composite untouched come out exactly as filmed, and rendered highlights roll off the same way. Set the renderer's own view transform to raw or "Standard" so there is no second tone curve. `python display_transform.py` checks the round trip.

## 5. Match the footage's texture

- **Sharpening:** phones sharpen. Give the developed render a small unsharp mask and compare edges with the footage side by side (radius about 1 px and amount about 0.45 matched one phone).
- **Grain:** the clean plate has none (it is a median), so add grain to the whole composite, shaped like the footage's: strength by brightness as measured in step 1, slightly blurred so it is not single-pixel noise, with a little colour noise, and a new seed every frame.
- **Lighting:** match the direction, colour and softness of the real light. If a look problem shows in every scene, suspect the shared setup first (one unregistered light path cost two review rounds).

## 6. Composite: take from the footage whatever the render does not need

While the camera is at the filmed position, use rendered pixels only where the render changes the picture, and filmed pixels everywhere else, with a matte whose edge follows something real (a waterline, the object's outline). The room, the object's own rim, real smudges and bloom all stay real. If the virtual camera later moves, blend to the full render while the move is still too small to see, and return to the filmed position before the end if the film goes back to footage.

## 7. Check the hand-over with numbers

- **Footage as shown equals footage as filmed:** compare the film's footage frames with the tonemapped clip (SSIM); the example required 0.95 or better over all frames; well below that means something was done to the footage that should not have been.
- **No step at the cut from footage to plate or render:** the frame-to-frame difference across the cut should be no more than about 1.5 times the usual difference between neighbouring frames. Phone footage carries grain and fine detail that a clean plate lacks; ease the last filmed frame's detail out over about 10 frames and ease the first rendered frames in, instead of switching.
- **Things in the footage that are not in the scene leave on purpose,** before the render covers them, inside some visible event (a light swelling, a hand passing).
- **Then someone watches it.** Numbers find steps; only playback finds things that feel wrong.
