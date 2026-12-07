"""Helpers for building and rendering a scene from Python in headless Blender.

Runs inside Blender's own Python (bpy, mathutils and the standard library only).
Put this file beside your scene scripts, or add its folder to sys.path.

    reset_scene()                          empty scene, metric units
    setup_render(scene, quality, ...)      Cycles, GPU if there is one, linear EXR out
    add_camera(scene, location, look_at)   perspective or orthographic
    add_area_light / add_sun / add_sky     a lamp, daylight, a sky the camera sees
    in_view(scene, obj)                    is it inside the camera's frame?
    new_mesh_object / box_object / grid_surface      meshes from plain lists
    principled_material / emission_material / pbr_box    materials without UVs
    receive_caustics(objects)              light through glass or water reaches them
    link_light(light, collection)          a light that lights one collection only
    render_lock()                          one render at a time on this machine
    render_to(scene, path)                 never leaves a half-written file
    read_literal(py_file, NAME)            a scene's settings, without importing it (from scene_literal.py)

Work in metres. If your layout numbers are millimetres, multiply by MM.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_literal import read_literal  # noqa: E402,F401  (works outside Blender too: import it from scene_literal there)

MM = 0.001

QUALITY = {
    #              samples, adaptive threshold, size in % of the film's size
    "draft":   dict(samples=48,  threshold=0.08,  pct=50),     # seconds: is everything where it should be?
    "preview": dict(samples=128, threshold=0.04,  pct=100),    # tens of seconds: judge the look, check a crop at 100%
    "final":   dict(samples=384, threshold=0.015, pct=100),
    # Twice the size each way, scaled down afterwards. Every pixel of the film is
    # then the average of four rendered ones, so fine edges and grain-sized
    # detail are resolved, not guessed; and the edit can later crop in to 2x
    # without going soft. A quarter of the samples per rendered pixel gives the
    # same light per film pixel, so it costs about the same as "final".
    "super":   dict(samples=112, threshold=0.03,  pct=200),
}


def script_args():
    """Arguments after the '--' on Blender's command line."""
    argv = sys.argv
    return argv[argv.index("--") + 1:] if "--" in argv else []


def reset_scene():
    """An empty scene in metres. Start every build with this, so nothing from a
    start-up file or an earlier build is left over."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return scene


def setup_render(scene, quality="preview", size=(1920, 1080), fps=30, out_path=None,
                 glass=False, caustics=False, samples=None):
    """Cycles with the settings that held up over a 3,260-frame render.

    size      the film's size in pixels (the quality's percentage is applied to it)
    glass     the scene has glass or water the camera looks through: allow long
              refraction chains. Without it a tank is black where light has to
              pass four or more surfaces.
    caustics  light focused by glass or water should land on things (see
              receive_caustics). Costs render time; leave off unless it is the look.
    samples   override the quality's sample count (for a quick sheet)
    Returns the device in use, "GPU" or "CPU".
    """
    q = QUALITY[quality]
    scene.render.engine = "CYCLES"
    device = "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
        except Exception:
            continue
        if gpus:
            for d in prefs.devices:
                d.use = d.type == backend
            device = "GPU"
            break
    scene.cycles.device = device

    c = scene.cycles
    c.samples = samples or q["samples"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = q["threshold"]
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    # Denoising on the GPU is faster but needs spare GPU memory. If a render
    # fails with an out-of-memory error from the denoiser (it happens when
    # something else is using the card), set BLENDER_CPU_DENOISE=1.
    try:
        c.denoising_use_gpu = os.environ.get("BLENDER_CPU_DENOISE") != "1"
    except Exception:
        pass
    if glass:
        c.max_bounces = 24
        c.transmission_bounces = 24
        c.glossy_bounces = 12
        c.transparent_max_bounces = 32
    else:
        c.max_bounces = 8
        c.transmission_bounces = 8
        c.glossy_bounces = 4
        c.transparent_max_bounces = 8
    c.diffuse_bounces = 4
    c.volume_bounces = 2
    c.caustics_reflective = bool(caustics)
    c.caustics_refractive = bool(caustics)
    c.blur_glossy = 0.3 if caustics else 1.0      # filter glossy: less of it keeps focused light sharp
    c.sample_clamp_indirect = 8.0                 # stops single bright paths becoming white specks
    c.use_persistent_data = True                  # keep the scene on the GPU between frames of a sequence

    r = scene.render
    r.resolution_x, r.resolution_y = int(size[0]), int(size[1])
    r.resolution_percentage = q["pct"]
    r.fps = int(fps)
    r.film_transparent = False
    # Renders stay scene-linear: 16-bit EXR, no look baked in. One display
    # transform is applied later, outside Blender (scripts/develop.py), so the
    # stills you judge and the frames of the film go through the same curve.
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "16"
    r.image_settings.exr_codec = "DWAA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    if out_path:
        r.filepath = str(Path(out_path).resolve())
    return device


def look_at(obj, target):
    """Turn a camera or a light so that it points at `target` (metres)."""
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def add_camera(scene, location, target, lens_mm=50.0, sensor_mm=36.0, focus_m=None, fstop=None, ortho_scale=None):
    """A camera at `location` looking at `target` (metres).

    focus_m, fstop   depth of field; leave both None for everything sharp
    ortho_scale      width of the view in metres: an orthographic camera, for
                     review sheets where pieces must be compared at one scale
    """
    data = bpy.data.cameras.new("Camera")
    obj = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(obj)
    obj.location = location
    look_at(obj, target)
    if ortho_scale:
        data.type = "ORTHO"
        data.ortho_scale = ortho_scale
    else:
        data.lens = lens_mm
        data.sensor_width = sensor_mm
    data.clip_start = 0.01
    data.clip_end = 100.0
    if focus_m and fstop:
        data.dof.use_dof = True
        data.dof.focus_distance = focus_m
        data.dof.aperture_fstop = fstop
    scene.camera = obj
    return obj


def add_world(scene, colour=(0.05, 0.05, 0.05), strength=1.0):
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*colour, 1.0)
    bg.inputs["Strength"].default_value = strength
    scene.world = world
    return world


def add_area_light(scene, name, location, target, watts, size=(0.3, 0.3), colour=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size
    ld.energy = watts
    ld.color = colour
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = location
    look_at(ob, target)
    return ob


def add_sun(scene, elevation_deg=25.0, azimuth_deg=135.0, strength=3.0, colour=(1.0, 0.93, 0.82), softness_deg=1.0):
    """Daylight. elevation is the sun's height above the horizon (10 to 25 for
    late afternoon and long shadows, 50 and more for midday); azimuth is where
    it comes FROM, in degrees anticlockwise from +x seen from above (with the
    camera looking along +y, 90 is straight behind the subject, 135 behind and
    to the left, 270 behind the camera). strength 3 with add_sky at 0.35 gives a
    normal exposure through develop.py; scale both together. softness_deg is the
    sun's apparent size: 0.5 is the real sun, 2 to 5 softens shadow edges."""
    import math
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy = strength
    ld.color = colour
    ld.angle = math.radians(softness_deg)
    ob = bpy.data.objects.new("Sun", ld)
    scene.collection.objects.link(ob)
    el, az = math.radians(elevation_deg), math.radians(azimuth_deg)
    toward_sun = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    ob.location = toward_sun * 10.0
    look_at(ob, (0.0, 0.0, 0.0))
    return ob


def add_sky(scene, horizon=(0.95, 0.72, 0.50), zenith=(0.25, 0.42, 0.75), strength=0.35, seen_strength=None):
    """A gradient sky as the world: `horizon` colour low down, `zenith` overhead.

    strength       how strongly the sky lights the scene (it is the fill: keep it
                   well below the sun)
    seen_strength  how bright the sky looks to the camera. A sky that looks right
                   is usually two or three times too strong as fill, so the two
                   are separate; None shows it at 2.5 times `strength`."""
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    coord = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(coord.outputs["Generated"], sep.inputs[0])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*horizon, 1.0)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (*zenith, 1.0)
    L.new(sep.outputs["Z"], ramp.inputs["Fac"])           # 0 at the horizon, 1 overhead; below the horizon stays the horizon colour
    path = N.new("ShaderNodeLightPath")
    mix = N.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    mix.inputs["A"].default_value = strength
    mix.inputs["B"].default_value = strength * 2.5 if seen_strength is None else seen_strength
    L.new(path.outputs["Is Camera Ray"], mix.inputs["Factor"])
    bg = N.new("ShaderNodeBackground")
    L.new(ramp.outputs["Color"], bg.inputs["Color"])
    L.new(mix.outputs["Result"], bg.inputs["Strength"])
    out = N.new("ShaderNodeOutputWorld")
    L.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = world
    return world


def in_view(scene, obj, margin=0.0):
    """Share of an object's bounding-box corners that fall inside the camera's
    frame (1.0 = all of it in shot, 0.0 = none). margin shrinks the frame by
    that fraction on every side. For a scene's check(): a subject that slid out
    of frame is cheap to test and costly to find in a render."""
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    inside = 0
    for c in obj.bound_box:
        p = world_to_camera_view(scene, scene.camera, obj.matrix_world @ Vector(c))
        inside += margin <= p.x <= 1 - margin and margin <= p.y <= 1 - margin and p.z > 0
    return inside / 8.0


# ---------------------------------------------------------------- meshes

def new_mesh_object(name, verts, faces, collection=None, smooth=False):
    """A mesh object from plain lists. No bpy.ops, so it works in any context."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def box_object(name, lo, hi, collection=None):
    """Axis-aligned box with outward normals. lo and hi in metres."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return new_mesh_object(name, v, f, collection)


def grid_surface(name, x_range, y_range, height_fn, step=0.005, collection=None):
    """A surface z = height_fn(x, y) over a rectangle (all metres), as a smooth
    grid: ground, a bed of sand, a hill. `step` is the grid spacing; keep it
    near the size of the smallest shape the height function has."""
    (x0, x1), (y0, y1) = x_range, y_range
    nx = max(1, int(round((x1 - x0) / step)))
    ny = max(1, int(round((y1 - y0) / step)))
    verts = [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, 0.0) for j in range(ny + 1) for i in range(nx + 1)]
    verts = [(x, y, height_fn(x, y)) for x, y, _ in verts]
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
             for j in range(ny) for i in range(nx)]
    return new_mesh_object(name, verts, faces, collection, smooth=True)


def set_point_attribute(obj, name, values):
    """Write a per-vertex float attribute, for example a 0..1 weight that says
    where a scatter should be dense (scatter.py reads it by name)."""
    me = obj.data
    attr = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT")
    attr.data.foreach_set("value", [float(v) for v in values])
    me.update()


def world_bounds(obj):
    """(min, max) corners of an object's bounding box in world space."""
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


# ---------------------------------------------------------------- materials

def new_material(name):
    """An empty node material: returns (material, node tree, output node)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    return mat, nt, out


def principled_material(name, base, roughness=0.5, metallic=0.0, **extra):
    """extra: any other Principled BSDF input by its name, e.g. **{"IOR": 1.33}."""
    mat, nt, out = new_material(name)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    for k, v in extra.items():
        bsdf.inputs[k].default_value = v
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def emission_material(name, colour, strength=1.0):
    mat, nt, out = new_material(name)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*colour, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return mat


_MAPS = {
    "colour": ("_diff_", "_Color", "_col_", "_albedo", "_basecolor", "_BaseColor"),
    "rough": ("_rough_", "_Roughness", "_roughness"),
    "height": ("_disp_", "_Displacement", "_height", "_Height"),
    "ao": ("_ao_", "_AmbientOcclusion", "_ao."),
}


def texture_files(folder):
    """The colour, roughness, height and AO maps of a scanned texture set, found
    by the names Poly Haven and ambientCG use."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"texture set folder not found: {folder}")
    found = {}
    for kind, keys in _MAPS.items():
        for f in sorted(folder.rglob("*")):
            if f.suffix.lower() in (".jpg", ".jpeg", ".png") and any(k in f.name for k in keys):
                found[kind] = f
                break
    if "colour" not in found:
        raise FileNotFoundError(f"no colour map found in {folder} (looked for names containing {_MAPS['colour']})")
    return found


def pbr_box(name, folder, scale=10.0, stretch=(1.0, 1.0, 1.0), tint=None, saturation=1.0, value=1.0,
            bump=0.6, bump_distance=0.001, roughness=None, blend=0.3, use_ao=True):
    """A scanned texture set laid on any mesh by box projection in object space.
    Generated geometry needs no UVs and shows no seams.

    scale          repeats per metre. Scanned sets are photographed at 0.4 to 2 m
                   a tile; on a small subject shrink them hard (8 to 16 repeats a
                   metre for a 30 cm scene) or the grain reads as boulders.
    tint           multiplies the colour; saturation and value adjust it
    bump           strength of the set's height map as a bump; bump_distance in metres
    roughness      a number overrides the set's roughness map
    """
    files = texture_files(folder)
    mat, nt, out = new_material(name)
    N, L = nt.nodes, nt.links
    coord = N.new("ShaderNodeTexCoord")
    mapping = N.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = tuple(scale * s for s in stretch)
    L.new(coord.outputs["Object"], mapping.inputs["Vector"])

    def tex(kind, colour_data):
        if kind not in files:
            return None
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(files[kind]), check_existing=True)
        if not colour_data:
            t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"
        t.projection_blend = blend
        L.new(mapping.outputs["Vector"], t.inputs["Vector"])
        return t.outputs["Color"]

    bsdf = N.new("ShaderNodeBsdfPrincipled")
    col = tex("colour", True)
    hsv = N.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = saturation
    hsv.inputs["Value"].default_value = value
    L.new(col, hsv.inputs["Color"])
    col = hsv.outputs["Color"]
    ao = tex("ao", False) if use_ao else None
    for other, factor in ((ao, 0.8), (tint, 1.0)):
        if other is None:
            continue
        m = N.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.blend_type = "MULTIPLY"
        m.inputs["Factor"].default_value = factor
        L.new(col, m.inputs["A"])
        if other is tint:
            m.inputs["B"].default_value = (*tint, 1.0)
        else:
            L.new(other, m.inputs["B"])
        col = m.outputs["Result"]
    L.new(col, bsdf.inputs["Base Color"])
    if roughness is not None:
        bsdf.inputs["Roughness"].default_value = roughness
    else:
        r = tex("rough", False)
        if r is not None:
            L.new(r, bsdf.inputs["Roughness"])
    h = tex("height", False)
    if h is not None and bump > 0:
        b = N.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = bump_distance
        L.new(h, b.inputs["Height"])
        L.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    L.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------- light

def receive_caustics(objects):
    """Let these objects be lit by light that has been bent by glass or water.

    Cycles only delivers that light (shadow caustics) when three things are set:
    the lamp (`light.data.cycles.is_caustics_light = True`), the surface that
    bends it (`obj.cycles.is_caustics_caster = True`) and every object it should
    land on (this function). An object left out is lit by whatever soft fill the
    scene has and nothing else: flat, with no shadows. Call it on everything,
    including the source objects of a scatter, which are in no scene collection
    and so are easy to miss. build.py does it for every object a scene makes
    when the scene's SETUP has caustics=True."""
    n = 0
    for ob in objects:
        if ob.type in {"MESH", "CURVE"} and not ob.cycles.is_caustics_caster:
            ob.cycles.is_caustics_receiver = True
            n += 1
    return n


def link_light(light_obj, collection, shadows_from_it_only=True, visible=False):
    """Make a light act on one collection only. For a soft fill that stands in
    for bounced light inside one part of the scene, without lighting the rest.

    visible=False also hides the light from the camera and from reflections, so
    it never shows as a white rectangle in glass or on wet surfaces."""
    light_obj.light_linking.receiver_collection = collection
    if shadows_from_it_only:
        light_obj.light_linking.blocker_collection = collection
    if not visible:
        light_obj.visible_camera = False
        light_obj.visible_glossy = False
        light_obj.visible_transmission = False


# ---------------------------------------------------------------- rendering

_LOCK = None


def _alive(pid):
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, int(pid))
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return code.value == 259
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def render_lock(name="blender-render", folder=None, poll_s=5.0):
    """Wait until no other render holds the lock, then hold it until this
    process ends. Two path-traced scenes at once do not fit in 16 GB of memory,
    and when memory runs out the system may stop both. With the lock, renders
    started side by side simply queue. The lock is a small file in the system's
    temp folder holding this process's id; one left by a killed render is free."""
    global _LOCK
    path = Path(folder or tempfile.gettempdir()) / f"{name}.lock"
    t0 = time.time()
    while True:
        try:
            pid = int(path.read_text().split()[0])
        except (OSError, ValueError, IndexError):
            pid = None
        if pid is None or pid == os.getpid() or not _alive(pid):
            try:
                path.write_text(f"{os.getpid()} {time.strftime('%Y-%m-%d %H:%M:%S')}")
                break
            except OSError:
                pass
        time.sleep(poll_s)
    if time.time() - t0 > 1.0:
        print(f"[lock] waited {time.time() - t0:.0f}s for another render to finish", flush=True)
    _LOCK = path
    import atexit
    atexit.register(release_lock)


def release_lock():
    global _LOCK
    if _LOCK is not None:
        try:
            if int(_LOCK.read_text().split()[0]) == os.getpid():
                _LOCK.unlink()
        except (OSError, ValueError, IndexError):
            pass
        _LOCK = None


def render_to(scene, path):
    """Render the current frame to `path`. The file is written under a temporary
    name and renamed when complete, so a render that is killed never leaves a
    half-written file that looks finished to whatever resumes the job."""
    # Always an absolute path: Blender resolves a relative render path against
    # the drive root or the .blend file, not the folder the command was run in.
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("_" + path.name)
    scene.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(path)
    return path


def scene_stats():
    """Counts worth printing after a build: they explain render time and memory."""
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    tris = sum(len(o.data.loop_triangles) or sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    px = sum(i.size[0] * i.size[1] for i in bpy.data.images if i.size[0])
    return dict(objects=len(bpy.data.objects), meshes=len(meshes), triangles=tris,
                materials=len(bpy.data.materials), images=len(bpy.data.images), texture_megapixels=round(px / 1e6, 1))
