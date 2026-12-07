---
name: blender-procedural-scenes
description: Build and render 3D scenes entirely from Python in headless Blender, with no clicking in the Blender window - generated geometry, scattered instances, Cycles settings, scene-linear output, stills and review sheets, and animation driven by the frame number. Use this whenever a 3D still, product shot, turntable, diorama, landscape, animation or set of design variants has to be made with Blender from code, whenever the user says "render this in Blender", "make a 3D scene of ...", "generate the scene procedurally" or "scatter ... over ...", and whenever a Blender render made from a script looks flat, dark, noisy, plastic or clay-like, comes out a different brightness from the stills, runs out of memory, or cannot be resumed. Includes a helper kit, an entry point with quality presets, a Geometry Nodes scatter, a tool for stills, 100% crops and contact sheets, and a worked example scene.
---

# Scenes from Python in headless Blender

A scene built by a script can be rebuilt exactly, changed by editing a number, rendered at any frame in any order and reviewed by someone who never opens Blender. This skill is the way of working that made that reliable, with the code to start from.

It comes from a film of ten aquarium layouts: every stone, plant, grain of sand and fish was generated or placed by Python, there was no `.blend` file in the project, and 3,260 frames were path-traced on one laptop. Tested with Blender 4.5 LTS.

## What is in `scripts/`

| File | Runs in | What it is |
|---|---|---|
| `build.py` | Blender | The entry point: builds a scene from a scene script, runs its check, renders a still or a resumable sequence |
| `bl_kit.py` | Blender | Helpers: render settings and quality presets, camera, lamps, sun and sky, meshes from lists, materials without UVs, light through glass, an in-frame test, a one-render-at-a-time lock |
| `scatter.py` | Blender | Thousands of instances on a surface with Geometry Nodes, weighted by attributes painted from Python |
| `develop.py` | ordinary Python | Renders into pictures: a still, crops at 100%, a labelled contact sheet (needs `numpy` and `opencv-python`) |
| `scene_literal.py` | either | Reads a scene script's settings without importing it |
| `example_scene.py` | Blender | A worked scene script showing every idiom below |

Copy the `.py` files into the project (for example into `src/blender/`), so the project does not depend on where this skill is installed.

## 1. Prove the machine first

Find Blender (`blender` on the PATH, or `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`, or `/Applications/Blender.app/Contents/MacOS/Blender`) and render the example:

```bash
blender -b --python-exit-code 1 --python build.py -- --scene example_scene.py --quality draft --out out/garden.exr
python develop.py still out/garden.exr out/garden.jpg
```

Everything after the bare `--` goes to `build.py`. On a laptop with a GPU the example builds in under a second and renders in about a second at draft or preview, and the build line says `device=GPU`; if it says `CPU`, expect minutes where this document says seconds. Open `garden.jpg`: three grey stones sunk in pale sand, pebbles everywhere except along a swept path, grass beside the stones. Look at every picture you make; a render that finished is not a render that is right.

In PowerShell call it as `& "C:\Program Files\...\blender.exe" -b ...`. Blender prints a great deal. Keep the lines that start with `[` (`[build]`, `[stats]`, `[check]`, `[frame]`, `[render]`) and any that contain `Traceback`, `Error` or `Saved:`. A run with no `[render]` or `[frame]` line rendered nothing, whatever else it printed.

## 2. Write the scene script

A scene script is one Python file (see the top of `build.py` for the contract):

```python
SETUP = dict(size=(1920, 1080), fps=30, glass=False, caustics=False)   # optional
LAYOUT = {...}                  # the design as a plain literal
def build(ctx): ...             # make everything, including the camera
def animate(ctx, frame): ...    # optional: the scene's state at this frame
def check(ctx): ...             # optional: return a list of problems
```

Rules that saved the most time:

- **One coordinate frame, written at the top of the file.** Say which way x, y and z go, where the origin is and what the units are. Lay out in millimetres or whatever the subject is measured in and multiply by `MM`; Blender works in metres.
- **The design is a literal.** Positions, sizes and the space things may use go in a top-level dict of plain numbers, named for the subject (`LAYOUT` above; the example calls its own `GARDEN`). `scene_literal.read_literal(file, "LAYOUT")` hands it to tools that run outside Blender (a simulation, a check, the edit) without importing the file, which they cannot do.
- **Variants live in one script.** Put each design in the literal under a name (`VARIANTS = {"A": {...}, "B": {...}}`), choose with `--set variant=B` and read it as `ctx["set"].get("variant", "A")`. One file per variant drifts apart within a day.
- **Make meshes from lists** (`new_mesh_object`, `grid_surface`, or `bmesh`), not with `bpy.ops`. Operators depend on a selection and a window that a headless run does not have.
- **No UVs.** Use procedural textures in object space, or `bl_kit.pbr_box` for a scanned texture set laid on by box projection. Generated geometry then needs no unwrapping and shows no seams.
- **Seed everything.** Each random choice takes a seed from the script, so the scene is the same on every build.
- **Give `build()` values to try** through `ctx["set"]` (`--set key_watts=12`), so a look can be tuned without editing the file, then write the chosen value back as the default.
- **Write a `check()`** for whatever is cheap to test and embarrassing in a render: things floating or buried, things outside the set, a subject out of the camera's view (`bl_kit.in_view(scene, obj)` is 1.0 when all of it is in frame). `--no-render` builds and checks in about a second, and exits 1 if there are problems.
- **Ground that runs to a horizon** cannot be one fine grid. Make a fine patch where the camera can see detail and a coarse one beyond it, a little lower, with the fine patch's relief faded out toward its edge.

For many small things on a surface use `scatter.py`: build a few source objects at their real size, with the size in the mesh and not in the object's scale, put them in `collection_of(...)`, paint a 0 to 1 weight on the surface with `set_point_attribute`, and call `scatter(...)`. The example does this twice on one surface.

## 3. The loop: draft, preview, crops, sheet

| Quality | Size | Use it to answer | On the film's scenes |
|---|---|---|---|
| `draft` | half | Is everything where it should be? | about 2 s |
| `preview` | full | Is the look right? | about 20 s |
| `final` | full | A finished still | minutes |
| `super` | double, scaled down later | Frames of a film: fine detail resolved, and room to crop in to 2x in the edit | 65 to 130 s a frame |

1. Work at `draft` until the layout is right. Overall brightness can be set at draft (the numbers below are as good there); do not judge materials, shadows or noise at draft.
2. Render a `preview` and develop it. `develop.py still` prints the mean brightness and the share of black and white pixels: a mean near 0.35 to 0.55 with under about 2% white is a normal exposure. If it is off, scale the lamps: light is linear, so half the watts is half the brightness before the curve.
3. **Look at 100% before calling anything finished:** `python develop.py crops render.exr crops.jpg --at 0.5,0.4 0.2,0.7 0.8,0.6`. A reduced still hides stone that looks like clay, leaves that look like plastic, and noise. Each `--at` is the centre of a crop as x,y fractions from the top-left; choose the subject, an edge where two materials meet and a patch of ground. Without `--at` the tool picks the most detailed parts, which are usually ground.
4. For several designs or variants, put them on one numbered sheet: `python develop.py sheet sheet.jpg a.exr b.exr c.exr --labels "Dunes,Forest,Cove" --tile 640 --cols 3`. Three tiles of 640 fill a sheet; the default tile of 400 suits five or more. Show the owner the sheet and get their word before any long render; a design changed after rendering costs the whole render.
5. To look around a built scene, `--no-render --save look.blend` and open the file.

Renders are written scene-linear (EXR, view transform Standard) and `develop.py` applies one display curve to all of them. The frames of the finished film must go through that same curve. If stills are judged through one curve and frames delivered through another, the film is not the one that was approved.

## 4. Light and layout that read as real

- Put the main lamp behind and above the subject. Tops go bright, the sides facing the camera fall into shade, and the picture has depth. Do not fight that with more fill; use pale ground to bounce light.
- Indoors and small: `add_area_light` in watts. The example's 40 cm garden is lit by a 9 W key at half a metre and a 1 W fill; light falls with the square of distance, so a subject twice as far needs four times the watts.
- Outdoors: `add_sun(scene, elevation_deg=18, azimuth_deg=120, strength=3.0)` with `add_sky(scene, strength=0.35)` is a normal exposure for late afternoon; scale the two together. The sky is the fill. `add_sky` shows the camera a brighter sky than the one that lights the scene, because a sky bright enough to look right is too strong as fill.
- Keep soft fill well below the key. When about half the light on a surface came from soft sources, nothing had a hot top or a hard shadow and every reviewer called the stills flat.
- Sink things into the ground by a quarter to a third. Nothing sits on top of a surface.
- Vary everything: size, spacing, lean, colour, density. Nothing in rows, blocks or mirror pairs. Even coverage reads as computer made.
- Scale to the subject. A feature needs about ten pixels on screen to read as an object; below about four it reads as texture. At 1080 pixels across a 30 cm subject a grain must be about 3 mm to read as a grain.
- Leave more empty space than feels necessary.

## 5. Animation is a function of the frame number

`animate(ctx, frame)` sets the scene's whole state from the frame number: positions computed from `frame / fps`, or looked up in a simulation that was run once and saved by frame (the `one-sim-many-scenes` skill). No state is carried from the previous frame. That is what makes a sequence safe to stop and resume, lets any single frame be rendered again on its own, and lets ten scenes share one moving thing.

```bash
blender -b --python-exit-code 1 --python build.py -- --scene my_scene.py --quality super --frames 1-900 --outdir out/frames
```

The scene is built once and only moved between frames; frames that already exist are skipped, and each file is written under a temporary name and renamed when complete. For anything that will run more than about ten minutes use the `unattended-render` skill (time it first, check the machine, wrap this command in its runner).

## 6. When every scene has the same fault, look at the shared setup

A fault that shows in all scenes is in the code they share, not in each scene. Two review rounds went on "flat lighting" before the cause was found in one line of shared setup. Read `references/traps.md` before building anything with glass, water or scatters, and whenever a render is flat, black, speckled, the wrong brightness, or out of memory. It lists each trap with what it looks like and the cure.

## 7. Memory and time

- **One render at a time.** `build.py` takes a machine-wide lock, so renders started side by side queue. Two path-traced scenes at once did not fit in 16 GB, and the system stopped both. Subagents rendering in parallel count.
- Read the `[stats]` line. Instances are nearly free; real copies and large textures are not.
- Time a few frames of every scene at the final quality before promising a date; scenes differed by a factor of two (65 to 130 s a frame).
- If the denoiser reports out of memory on the GPU, set `BLENDER_CPU_DENOISE=1`.
