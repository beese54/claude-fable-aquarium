# Method, step by step

Details behind each step of `SKILL.md`, with the file in the worked example that does it. The example is https://github.com/beese54/claude-fable-aquarium ; paths below are in that repo.

Contents: 1 Plate · 2 Camera · 3 Room · 4 Colour · 5 Texture · 6 Composite · 7 Checks · What was specific to the example

## 1. Plate (`src/plate/prep_plate.py`)

**Tonemap HDR to SDR once.** The example's phone clip was HLG. The filter that worked:

```
zscale=t=linear:npl=140,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.5,zscale=t=bt709:m=bt709:r=tv
```

Encode the result near-lossless (`libx264 -preset slow -crf 6`, tagged bt709) and count frames before and after: the tonemapped clip must have exactly as many as the original. Every later step reads this clip, never the original, so that there is one version of "what was filmed".

**Frames as 16-bit PNG.** Extract the still frames at the end (and the start, if the scene looks different before something happens) as 16-bit PNG so the median is not quantised.

**Exposure matching.** If the mid-grey of the still frames drifts, a plain median blurs the drift into the plate. For each frame and channel, learn a monotonic one-dimensional curve that maps its values onto the average of the last five frames (bin the pixels by value, pair the mean of each bin with the mean of the same pixels in the reference, keep the curve non-decreasing), and apply it before the median. Record the drift; it also tells you from which frame the exposure can be called settled.

**Grain profile.** For each brightness band of the median (ten bands), the standard deviation over time of the luma of the frames minus the median. Also the correlation of that residual between neighbouring pixels (it shows how soft the grain is) and the per-channel deviation. Save it as JSON next to the plate. The darkest bands are dominated by moving edges, not grain; cap them when using the profile.

**Two plates if the light changes.** If a lamp is switched on during the clip, make one median before and one after. The camera is solved on whichever shows the object's edges best.

## 2. Camera (`scripts/solve_camera.py` here; `src/plate/solve_camera.py`, `config/camera_picks.json` there)

**Reading picks.** Use `pick_helper.py` and read pixel positions to half a pixel where the edge is crisp; a seam or bevel is a band a few pixels wide, and its middle is the edge. For glass or anything with thickness, decide for each feature whether it is on the outside or the inside (the rules for a box are in `SKILL.md`) and give the matching millimetres; the example's 5 mm glass was 14 to 17 px wide edge-on, so mixing them up costs many pixels.

**Points and lines.** A point constrains the fit in x and y. A line (a pixel on an edge, plus the edge's two ends in millimetres) constrains it only across the edge, which is exactly what is known when the edge's ends are hidden. The example used 8 points and 8 lines.

**What is solved.** Rotation (3), translation (3) and focal length (1), with the principal point fixed at the middle of the frame and no lens distortion. The start is the best of 18 focal lengths tried with a plain pose solve; the finish is a least-squares fit of all residuals. The example reached 1.4 px RMS on a 1080x1920 frame.

**If it will not fit.** In order of likelihood: a point's millimetres are for the wrong corner; inner and outer edges are mixed; the points are nearly in one plane; the object is not the size you think (measure it again); the lens distorts (a phone's wide camera does; use the main camera).

**Into Blender.** `camera.json` has `blender.matrix_world` (metres), `lens_mm` and the sensor fit. Set the render size to the footage's size (or a whole multiple of it), the sensor fit and size as given, and the lens. Shift stays zero.

## 3. Room (`src/plate/measure_room.py`, `src/plate/clean_plate.py`, `src/blender/room.py`)

**Measuring by ray casting.** A pixel plus the solved camera is a ray. Where it meets a known plane is a 3D point. The floor (or tray) the object stands on is the plane Z = 0 or a measured height; once a point on the wall's foot is known, the wall is a vertical plane through it. Read off: the wall's distance, the floor's extent, the position of any lamp or prop.

**Painting the object out.** The projected plate must not contain the object the render will replace, or the render's glass shows a second copy of it. In the example the wall, skirting and floor are horizontal structures, so the hole was filled row by row between the image margins either side of the object, after shearing out the camera's slight roll. Any fill that follows the scene's own structure works; a generic inpaint smears.

**Projection.** A material on the rebuilt floor and wall computes, from each surface point's world position and the solved camera, where that point lands in the plate, and emits the plate's linear colour there. Emission (not a lit texture) means the room is exactly as filmed and is also what the render's glass, water and shiny surfaces reflect.

**Real geometry where light is involved.** The lamp in the example is rebuilt as an object with small emitters where the real LEDs are, so it lights the scene from the right place.

## 4. Colour (`scripts/display_transform.py` here; `src/colour.py` there)

The transform is sRGB with a soft shoulder above a knee of 0.6. What matters is not the exact curve but that the plate is taken to linear with its inverse, the render is developed with it, and nothing else in the chain applies a tone curve. Check: composite the linear plate with no render and compare with the plate; the difference should be zero to rounding.

## 5. Texture (`src/comp/composite.py`: `unsharp`, `grain`)

**Sharpening** before grain, on the developed render only. Compare a rendered edge and a filmed edge at 400 percent.

**Grain** on the whole frame after compositing, since both the clean plate and the render lack it: Gaussian noise blurred by about 0.65 px and renormalised, scaled per pixel by the measured strength for that pixel's brightness; a little chroma noise blurred slightly more; a different seed for each frame (use the frame number).

## 6. Composite (`src/comp/composite.py`, `src/camera_move.py`)

**The matte.** One where the camera looks into what the render changed, zero elsewhere, feathered by about a pixel. In the example it is the part of the tank below the waterline, computed from the solved camera and the water level, so it follows the water as it rises.

**Spill.** Light from the render that would fall on real surroundings (a lit tank brightening the tray under it) is added to the plate through a soft matte, scaled by how much of the render is present.

**Moving the camera.** With the room rebuilt, the virtual camera can move a little for real parallax. The filmed plate only lines up at the solved position, so cross-fade from "plate outside the matte" to "render everywhere" during the first, imperceptible part of the move, and back at the end.

## 7. Checks (`src/qa/checks.py`: `check_intro_ssim`, `check_seam`)

**Footage untouched.** SSIM between the footage part of the finished film and the same frames of the tonemapped clip (the example required 0.95 or better; after a near-lossless encode it measured higher).

**Seam.** Mean absolute frame-to-frame difference for a window of frames either side of the hand-over; the difference across the hand-over itself must be within a small factor of the median of the others (the example used 30 frames either side and a factor of 1.5).

**Fine detail across the cut.** The last filmed frame minus a blurred copy of itself is its fine detail and grain. Adding that to the plate with a weight falling to zero over about 10 frames removes the step in texture. The first rendered frames fade in over about 24.

**A self-test for the checks.** Each check should pass on a good file and fail on a deliberately spoiled one (a brightened frame at the seam, a shifted render).

## What was specific to the example

- A glass tank: thickness, inner and outer edges, refraction, and a waterline as the matte's edge.
- A portrait phone clip at 1080x1920, 30 fps, HLG.
- The camera never moved in the footage. A moving camera needs tracking per frame.
- The plate's fill was easy because the background was a plain wall and floor.
