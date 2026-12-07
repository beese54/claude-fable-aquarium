"""Worked example of a scene script: a small stone garden, 40 x 30 cm.

  blender -b --python build.py -- --scene example_scene.py --quality draft --out out/garden.exr
  python develop.py still out/garden.exr out/garden.jpg

It shows each idiom the skill describes: a literal layout that tools outside
Blender can read, ground from a height function, generated stones buried in
the ground, two scatters on one surface weighted by painted attributes, a lamp
from behind and above, animation as a pure function of the frame number, and a
check that runs without rendering.

Layout numbers are millimetres (x to the right, y away from the camera, z up,
origin at the front-left corner of the garden); Blender works in metres.
"""
import math

import bmesh
import bpy
from mathutils import Vector, noise

import bl_kit as kit
from bl_kit import MM
from scatter import collection_of, scatter

SETUP = dict(size=(1280, 720), fps=30)

# The design, as a plain literal (call it what suits the subject; here GARDEN):
# scene_literal.read_literal("example_scene.py", "GARDEN") gives it to any tool,
# inside Blender or out, without importing this file.
GARDEN = {
    "size": (400, 300),                                    # mm
    "stones": [                                            # (x, y, longest side mm, turn in degrees)
        (150, 170, 95, 20),
        (235, 205, 60, -35),
        (95, 120, 38, 70),
    ],
    "path": [(0, 60), (140, 90), (290, 60), (400, 110)],   # a swept line of clear sand
}
SEED = 7


def ground_height(x_mm, y_mm):
    """Height of the sand in mm: higher at the back, gentle dunes."""
    back = 18.0 * (y_mm / GARDEN["size"][1]) ** 1.5
    dunes = 3.0 * noise.noise(Vector((x_mm * 0.012, y_mm * 0.012, SEED)))
    return 12.0 + back + dunes


def near_path(x_mm, y_mm):
    """0..1: 1 on the path, falling to 0 about 25 mm either side of it."""
    best = 1.0e9
    pts = GARDEN["path"]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        t = max(0.0, min(1.0, ((x_mm - ax) * (bx - ax) + (y_mm - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        best = min(best, math.hypot(x_mm - ax - t * (bx - ax), y_mm - ay - t * (by - ay)))
    return max(0.0, 1.0 - best / 25.0)


def near_stone(x_mm, y_mm):
    """0..1: 1 at a stone's edge, falling away with distance; 0 under the stone."""
    w = 0.0
    for sx, sy, size, _ in GARDEN["stones"]:
        d = math.hypot(x_mm - sx, y_mm - sy) / (size * 0.5)
        if d < 0.8:
            return 0.0
        w = max(w, max(0.0, 1.0 - (d - 0.8) / 1.6))
    return w


def stone_mesh(name, longest_m, seed, collection=None, detail=4):
    """A rounded stone: an icosphere pushed about by layered noise, wider than tall.
    The size is put into the mesh itself, not the object's scale: a scatter
    resets its sources' location, rotation and scale, so a source that owes its
    size to its object scale would be instanced at the size of its raw mesh."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=0.5)
    for v in bm.verts:
        p = v.co.normalized()
        bulge = 0.30 * noise.noise(p * 1.3 + Vector((seed, 0, 0))) + 0.10 * noise.noise(p * 4.0 + Vector((0, seed, 0)))
        v.co = p * 0.5 * (1.0 + bulge) * longest_m
        v.co.z *= 0.62
        v.co.y *= 0.78
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def stone_material(name, base, seed):
    """Grey stone with mottling and a fine bump, all procedural (object space, no UVs)."""
    mat, nt, out = kit.new_material(name)
    N, L = nt.nodes, nt.links
    coord = N.new("ShaderNodeTexCoord")
    big = N.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 3.0 + seed
    big.inputs["Detail"].default_value = 6.0
    fine = N.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 60.0
    fine.inputs["Detail"].default_value = 8.0
    for n in (big, fine):
        L.new(coord.outputs["Object"], n.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (*[c * 0.45 for c in base], 1.0)
    ramp.color_ramp.elements[1].position = 0.70
    ramp.color_ramp.elements[1].color = (*base, 1.0)
    L.new(big.outputs["Fac"], ramp.inputs["Fac"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.002
    L.new(fine.outputs["Fac"], bump.inputs["Height"])
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.75
    L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    L.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def blade_tuft(name, height_m, seed, material):
    """A tuft of five thin blades, each a bent strip."""
    verts, faces = [], []
    for k in range(5):
        ang = k * 2.4 + seed
        lean = 0.25 + 0.2 * math.sin(seed * 3.1 + k)
        h = height_m * (0.7 + 0.3 * math.cos(seed + k * 1.7))
        wide = height_m * 0.035
        base = len(verts)
        for j in range(4):
            u = j / 3.0
            out = lean * h * u * u
            cx, cy = math.cos(ang) * out, math.sin(ang) * out
            sx, sy = -math.sin(ang) * wide * (1 - u * 0.9), math.cos(ang) * wide * (1 - u * 0.9)
            verts += [(cx - sx, cy - sy, h * u), (cx + sx, cy + sy, h * u)]
        faces += [(base + 2 * j, base + 2 * j + 1, base + 2 * j + 3, base + 2 * j + 2) for j in range(3)]
    obj = kit.new_mesh_object(name, verts, faces, smooth=True)
    obj.data.materials.append(material)
    return obj


def build(ctx):
    scene = ctx["scene"]
    w_mm, d_mm = GARDEN["size"]
    kit.add_world(scene, colour=(0.035, 0.04, 0.045))

    # Ground: a height function turned into a grid, then two painted weights.
    ground = kit.grid_surface("Sand", (0, w_mm * MM), (0, d_mm * MM),
                              lambda x, y: ground_height(x / MM, y / MM) * MM, step=4 * MM)
    ground.data.materials.append(kit.principled_material("SandMat", (0.62, 0.55, 0.44), roughness=0.9))
    xy = [(v.co.x / MM, v.co.y / MM) for v in ground.data.vertices]
    kit.set_point_attribute(ground, "pebbles", [max(near_stone(x, y), 0.15) * (1.0 - near_path(x, y)) for x, y in xy])
    kit.set_point_attribute(ground, "grass", [near_stone(x, y) ** 2 * (1.0 - near_path(x, y)) for x, y in xy])

    # Stones: buried by about a third, so they sit in the sand and not on it.
    stones = []
    for k, (x, y, size, turn) in enumerate(GARDEN["stones"]):
        st = stone_mesh(f"Stone{k}", size * MM, SEED + k * 5.3)
        st.rotation_euler = (0.0, 0.0, math.radians(turn))
        height = size * 0.62 * MM
        st.location = (x * MM, y * MM, ground_height(x, y) * MM + height * (0.5 - 0.33))
        st.data.materials.append(stone_material(f"StoneMat{k}", (0.33 + 0.04 * k, 0.34 + 0.03 * k, 0.36), k))
        stones.append(st)

    # Scatter 1: pebbles, three sizes of source, never overlapping (Poisson).
    pebble_mat = stone_material("PebbleMat", (0.42, 0.38, 0.33), 3)
    sources = []
    for k in range(3):
        p = stone_mesh(f"PebbleSrc{k}", 0.008, SEED + 40 + k, detail=2)
        p.data.materials.append(pebble_mat)
        sources.append(p)
    scatter(ground, collection_of("PebbleSources", sources), name="Pebbles", min_distance=0.007,
            weight_attr="pebbles", seed=SEED, scale=(0.5, 1.5), align="NORMAL", tilt=0.3, sink=0.001)

    # Scatter 2, on the same surface: grass in the lee of the stones, swaying.
    grass_mat = kit.principled_material("GrassMat", (0.16, 0.30, 0.07), roughness=0.6)
    tufts = [blade_tuft(f"TuftSrc{k}", 0.028, SEED + k * 2.2, grass_mat) for k in range(4)]
    scatter(ground, collection_of("TuftSources", tufts), name="Grass", density=9000.0, weight_attr="grass",
            seed=SEED + 1, scale=(0.6, 1.3), align="UP", tilt=0.15, sway=(0.12, 14.0, 0.6))

    # Light: the key from behind and above, so tops are bright and the sides
    # facing the camera fall into shade; a weak fill from the camera side.
    centre = Vector((w_mm * 0.5 * MM, d_mm * 0.5 * MM, 0.03))
    key = kit.add_area_light(scene, "Key", (0.30, 0.55, 0.45), centre, watts=float(ctx["set"].get("key_watts", 9.0)),
                             size=(0.12, 0.12), colour=(1.0, 0.96, 0.90))
    kit.add_area_light(scene, "Fill", (0.10, -0.50, 0.30), centre, watts=float(ctx["set"].get("fill_watts", 1.0)),
                       size=(0.6, 0.4), colour=(0.85, 0.92, 1.0))
    kit.add_camera(scene, location=(0.20, -0.42, 0.26), target=(0.20, 0.14, 0.03), lens_mm=50.0, focus_m=0.62, fstop=8.0)

    ctx.update(ground=ground, stones=stones, key=key, centre=centre)


def animate(ctx, frame):
    """The key lamp drifts sideways, 6 cm either way over ten seconds. Written as
    a function of the frame number alone: frame 137 looks the same whether it is
    rendered first, last or on another day."""
    t = frame / ctx["setup"]["fps"]
    key = ctx["key"]
    key.location.x = 0.30 + 0.06 * math.sin(2 * math.pi * t / 10.0)
    kit.look_at(key, ctx["centre"])


def check(ctx):
    """Things that are cheap to test and embarrassing in a render."""
    problems = []
    w, d = (v * MM for v in GARDEN["size"])
    for st in ctx["stones"]:
        lo, hi = kit.world_bounds(st)
        ground_z = ground_height(st.location.x / MM, st.location.y / MM) * MM
        buried = (ground_z - lo.z) / (hi.z - lo.z)
        if not 0.15 <= buried <= 0.6:
            problems.append(f"{st.name} is {100 * buried:.0f}% buried (want 15 to 60%)")
        if lo.x < 0 or lo.y < 0 or hi.x > w or hi.y > d:
            problems.append(f"{st.name} reaches outside the garden")
        if kit.in_view(ctx["scene"], st) < 1.0:
            problems.append(f"{st.name} is partly outside the camera's frame")
    return problems
