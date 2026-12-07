"""The renderer's side of a shared simulation, for Blender (4.2 or later).

    run = blender_side.Run("cache/shoal_ec56.npz", scale=0.001)    # the plan is in mm, Blender in metres
    movers = [make_my_fish(i) for i in range(run.count)]            # each scene builds the same movers
    run.pose(movers, frame)                                         # call from the scene's animate(ctx, frame)
    print(blender_side.touch_check(scene, run, first, last, ignore=movers + base_objects))

Every scene loads the same file and poses the same movers from it by film
frame. A scene never places the movers and never simulates; what it controls
is the room it declares in the plan. That is the whole trick: because two
scenes read the same row of the same run, the movers are in the same place in
both pictures at a dissolve.
"""
import numpy as np

import bpy
from mathutils import Matrix, Vector


class Run:
    def __init__(self, npz_file, scale=1.0):
        """scale converts the run's units to Blender's metres (0.001 for millimetres)."""
        self.data = dict(np.load(str(npz_file)))
        self.scale = float(scale)
        self.frame_start = int(self.data["frame_start"]) if "frame_start" in self.data else 0
        self.frames, self.count = self.data["pos"].shape[:2]

    def row(self, frame):
        """Index of a film frame in the run, held at the ends: a frame before the
        run starts shows its first row, never an error and never a wrap-around."""
        return min(max(int(frame) - self.frame_start, 0), self.frames - 1)

    def point(self, frame, i):
        return Vector(tuple(float(c) * self.scale for c in self.data["pos"][self.row(frame), i]))

    def value(self, name, frame, i):
        """Any other per-mover array in the run (phase, bend, speed ...) at this frame."""
        return float(self.data[name][self.row(frame), i])

    def pose(self, objects, frame, forward_axis="X", up=(0.0, 0.0, 1.0)):
        """Put each object where its mover is at this frame, pointing the way it
        swims, walks or flies. forward_axis is the object's own nose direction
        ("X", "-X", "Y", "-Y"). Objects keep their scale. Anything finer (a tail
        beat from `phase`, a body bend from `bend`) is the scene's own business:
        read it with value()."""
        k = self.row(frame)
        has_fwd = "fwd" in self.data
        for i, ob in enumerate(objects[: self.count]):
            loc = Vector(tuple(float(c) * self.scale for c in self.data["pos"][k, i]))
            if has_fwd:
                f = Vector(tuple(float(c) for c in self.data["fwd"][k, i])).normalized()
                side = Vector(up).cross(f)
                side = side.normalized() if side.length > 1e-6 else Vector((0.0, 1.0, 0.0))
                upv = f.cross(side)
                cols = {"X": (f, side, upv), "-X": (-f, -side, upv), "Y": (-side, f, upv), "-Y": (side, -f, upv)}[forward_axis]
                rot = Matrix((cols[0], cols[1], cols[2])).transposed()
                sc = ob.scale.copy()
                ob.matrix_world = Matrix.Translation(loc) @ rot.to_4x4() @ Matrix.Diagonal((*sc, 1.0))
            else:
                ob.location = loc


def touch_check(scene, run, first, last, ignore=(), reach=0.011, every=5, label="scene"):
    """Do the movers have room in the scene as built? For the frames first..last
    (the frames the scene is on screen), short rays are cast from each mover's
    middle in six directions; a sample counts as touching when any geometry not
    in `ignore` lies within `reach` metres. Returns one line to print, such as

        [touch] scene: 14/2040 samples (0.7%) within 11 mm: Stone2 x9 (e.g. frame 310 mover 4), Wood x5

    The plan's obstacles are rough covers drawn by hand; this is the test
    against the real geometry. Keep it under about 2%: fix the scene's declared
    room and obstacles (or move what is in the way), then run the simulation
    again. Pass the movers themselves and anything they may pass through
    (water, glass, a ground-fog volume) in `ignore`. A mover deep inside a
    large solid is farther than `reach` from all of its faces and is not
    counted here; the obstacle figures of `shared_sim.py check` cover that.
    """
    skip = {ob.name for ob in ignore}
    hidden = [ob for ob in ignore if not ob.hide_viewport]
    for ob in hidden:
        ob.hide_viewport = True            # hidden objects are not hit by scene.ray_cast
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    dirs = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    touched, example, total = {}, {}, 0
    for f in range(int(first), int(last) + 1, every):
        for i in range(run.count):
            p = run.point(f, i)
            total += 1
            for d in dirs:
                hit, _, _, _, ob, _ = scene.ray_cast(dg, p, d, distance=reach)
                if hit and ob is not None and ob.name not in skip:
                    touched[ob.name] = touched.get(ob.name, 0) + 1
                    example.setdefault(ob.name, (f, i))
                    break
    for ob in hidden:
        ob.hide_viewport = False
    n = sum(touched.values())
    detail = ", ".join(f"{name} x{c} (e.g. frame {example[name][0]} mover {example[name][1]})"
                       for name, c in sorted(touched.items(), key=lambda kv: -kv[1])[:6])
    return (f"[touch] {label}: {n}/{total} samples ({100.0 * n / max(total, 1):.1f}%) within {reach * 1000:.0f} mm"
            + (f": {detail}" if n else ""))
