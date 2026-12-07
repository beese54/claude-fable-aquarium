# Traps, what each looks like, and the cure

Each of these cost time on a real project. They are grouped by where the fault shows.

## The picture is flat, dark or black

| What you see | Cause | Cure |
|---|---|---|
| Things under water or behind glass are evenly lit, with no shadows and no bright tops | They are not receiving the lamp's light after it is bent by the surface. Only the soft fill reaches them | Cycles delivers that light only when three flags are set: the lamp `light.data.cycles.is_caustics_light = True`, the bending surface `obj.cycles.is_caustics_caster = True`, and **every** object it lands on `obj.cycles.is_caustics_receiver = True`. Set `SETUP = dict(caustics=True)` and `build.py` marks every object the scene made, including scatter sources, which sit in no scene collection and were the ones missed |
| The inside of a glass box is black or much darker than expected | Light paths are cut off before they get through all the surfaces (glass in, water in, water out, glass out is four) | `SETUP = dict(glass=True)`: 24 transmission bounces instead of 8 |
| Every still looks flat although the lamp is strong | The soft sources carry as much light as the lamp | Lower the fill until the lamp gives clearly more than half the light on an upward surface. Measure it: render once with the fill off and once with it on, and compare the brightness of the same upward surface with `develop.py still ... --crop left,top,right,bottom` (the whole picture misleads when the fill is a sky the camera can see) |
| A white rectangle shows in glass, water or a wet surface | An area light that is visible to reflections | `bl_kit.link_light(light, collection)` hides it from the camera and from reflections and limits it to one collection |
| A fill meant for one part of the scene lights the room | Lights act on everything by default | `link_light` (light linking: `receiver_collection`, `blocker_collection`) |
| A small dark area needs lifting (a cut face, a recess) | Adding a lamp for it costs samples and lights its neighbours | Give that surface's material a little emission of its own. It costs nothing and lights nothing else. It is an absolute amount, so retune it if the lamps change a great deal |
| The still is a different brightness or colour from the frames of the film | Two display transforms: Blender's view transform on one, your own curve on the other | Keep the view transform at Standard, write EXR, and put everything through one curve outside Blender (`develop.py`). Never save PNG or JPG from Blender for anything that will be compared with the film |
| White specks ("fireflies") | Single very bright paths | `sample_clamp_indirect = 8` (set by `setup_render`); lower it to 4 if specks remain, at the cost of dimmer focused light |

## Scatters

| What you see | Cause | Cure |
|---|---|---|
| The view is filled by a few enormous objects, or the instances are the wrong size | A scatter resets each source's location, rotation and scale. A source that owed its size to the object's scale is instanced at the size of its raw mesh | Build sources at their real size in the mesh data, standing at the origin, with their base at z = 0 |
| A second scatter on the same object sprouts from every instance of the first | Geometry Nodes also act on geometry inside instances | `scatter.py` separates the object's own mesh first; if you write your own node tree, do the same |
| Things grow down the vertical sides of a slab | A point weight painted on the top bleeds onto side faces that share its vertices | Flag the faces to use with `set_face_flag` and pass `faces_attr=`, or `up_only=True` |
| The source objects show up in the render where they were made | They are still linked to the scene | `collection_of(...)` moves them to a collection that is not in the scene |
| Carpet plants all lean the same way, or grass lies flat on a slope | `align` | `"UP"` grows straight up whatever the slope (grass, stems); `"NORMAL"` sits on the surface (pebbles, moss, leaves) |
| Scattered things hover just above the surface | Their origin is at their middle, or the surface is bumpy | `sink=` (metres into the surface along the instance's up) or `lift=` negative |
| Even, lawn-like coverage that reads as computer made | One density everywhere | Paint a weight that varies (dense in the lee of things, bare on paths), widen `scale=(lo, hi)`, use several sources |

## Headless Blender

| What happens | Cause | Cure |
|---|---|---|
| The script fails with "context is incorrect" | A `bpy.ops` operator that needs a selection, an active object or a window | Build with data calls: `bpy.data.meshes.new`, `from_pydata`, `bmesh`, `bpy.data.objects.new`, and link objects to a collection yourself |
| Blender exits 0 although the script raised an error | That is Blender's default | Start it with `--python-exit-code 1` |
| The render is "Saved" somewhere unexpected (the root of the drive) and the script then cannot find it | Blender resolves a relative render path against the drive root or the `.blend` file, not the folder the command was run in | Make every output path absolute before giving it to Blender (`Path(p).resolve()`); `bl_kit.render_to` and `build.py` do |
| The output looks fine but nothing was rendered | The error scrolled past in Blender's own output | Keep lines containing `Traceback`, `Error` and `Saved:` as well as the `[` lines; no `[render]` line means no render |
| The script's arguments are taken as Blender's | Everything before a bare `--` belongs to Blender | Put the script's arguments after `--` and read them with `bl_kit.script_args()` |
| Leftovers from an earlier build or a start-up file | The scene was not emptied | `bl_kit.reset_scene()` first, always |
| `import cv2` (or another package) fails inside Blender | Blender has its own Python with numpy but little else | Do image work outside Blender (`develop.py`). Keep what runs inside Blender to bpy, mathutils, bmesh, numpy and the standard library |
| A tool outside Blender cannot import the scene script | The script imports bpy | Keep what the tool needs as a top-level literal and read it with `scene_literal.read_literal` |
| A frame file is cut short after a crash and the resume skips it | It was written straight to its final name | `bl_kit.render_to` writes to a temporary name and renames |

## Time and memory

| What happens | Cause | Cure |
|---|---|---|
| Two renders at once: both are stopped, or the machine crawls | Two path-traced scenes do not fit in 16 GB | `bl_kit.render_lock()` (on by default in `build.py`): the second waits for the first |
| "Out of memory" from the denoiser while something else uses the GPU | The denoiser runs on the GPU and needs spare memory there | `BLENDER_CPU_DENOISE=1` |
| Each frame of a sequence takes a minute longer than a still | The scene is rebuilt and reloaded for every frame | Build once and loop over frames in one Blender process (`--frames`), with `use_persistent_data` on. On the film a cold start spent about 75 s loading before its first frame and a frame took 65 to 130 s, so paying the load on every frame would have added most of a frame's time to each one |
| Memory climbs with the number of plants or stones | Real copies of the mesh | Instance them (scatter, or objects sharing one mesh). Check `[stats]`: triangles count each mesh once |
| Texture memory is large | Scanned sets are 4K or 8K | Use the 1K or 2K version unless the surface fills the frame; `[stats]` prints the total megapixels loaded |
| Fine detail shimmers or goes soft in the film | Rendered at the film's size, every pixel is one sample of the edge | Render at double size and scale down (`super`): the same cost as `final`, each film pixel the average of four, and room for the edit to crop in |
| A long render has to be redone because a scene changed halfway | Frames from before and after the change do not match | Freeze the scenes (and any simulation they share) before the long render; get the owner's word on a sheet of stills first |

## Files

- EXR with DWAA compression at 16 bits is small (a few MB a frame at 2160 x 3840) and has no visible loss. It is lossy; use ZIP if the frames feed further measurement.
- Name sequence frames by their number in the film (`00137.exr`), never by their place in a run. The edit, the resume and the checks all rely on a frame number meaning one picture.
