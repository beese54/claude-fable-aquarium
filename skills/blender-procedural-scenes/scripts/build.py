"""Build a scene from a scene script and render it, headless.

  blender -b --python build.py -- --scene my_scene.py --quality draft --out out/still.exr
  blender -b --python build.py -- --scene my_scene.py --frame 120 --quality preview --out out/f120.exr
  blender -b --python build.py -- --scene my_scene.py --frames 1-240 --outdir out/frames --quality final
  blender -b --python build.py -- --scene my_scene.py --no-render                 # build, print the counts, run the scene's check
  blender -b --python build.py -- --scene my_scene.py --no-render --save look.blend   # then open look.blend to look around

A scene script is a Python file with:

  SETUP = dict(size=(1920, 1080), fps=30, glass=False, caustics=False)   # optional; a plain literal
  def build(ctx): ...             # required: make everything, including the camera
  def animate(ctx, frame): ...    # optional: put the scene in its state for this frame
  def check(ctx): ...             # optional: return a list of problems found (strings)

ctx is a dict: scene, frame, quality, set (values given with --set), and anything
build() adds for animate() and check() to use. After build(), ctx["made"] is the
list of objects the scene script created.

Options
  --scene FILE      the scene script (required)
  --quality NAME    draft | preview | final | super (see bl_kit.QUALITY); default preview
  --frame N         the frame to build and render (default 1)
  --out FILE.exr    where a single frame goes (scene-linear EXR; develop it with develop.py). Relative paths are
                    taken from the folder the command is run in.
  --frames A-B[:S]  render a sequence into --outdir as <frame:05d>.exr; frames that exist are skipped
  --outdir DIR      folder for a sequence
  --size WxH        override the scene's size
  --samples N       override the quality's sample count
  --set KEY=VALUE   pass a value to the scene (ctx["set"][KEY]); repeat for more. For trying a look without editing the
                    file, and for choosing a variant (--set variant=B). The value is read as a Python literal when it
                    is one (12, 0.5, True, (1, 2)) and as a plain string otherwise (B, dusk).
  --no-render       build and check only
  --save FILE.blend save the built scene
  --no-lock         do not wait for other renders (default: one render at a time on this machine)

Exit code: 0, or 1 when the scene's check reports problems or the build fails
(run Blender with --python-exit-code 1 to get a non-zero code for an exception).
"""
import argparse
import ast
import importlib.util
import sys
import time
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bl_kit as kit  # noqa: E402


def load_scene_script(path):
    path = Path(path).resolve()
    if not path.is_file():
        sys.exit(f"scene script not found: {path}")
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "build"):
        sys.exit(f"{path.name} has no build(ctx) function")
    return mod


def build(mod, frame, quality, out=None, size=None, samples=None, given=None):
    setup = dict(size=(1920, 1080), fps=30, glass=False, caustics=False)
    setup.update(getattr(mod, "SETUP", {}))
    scene = kit.reset_scene()
    device = kit.setup_render(scene, quality, size=size or setup["size"], fps=setup["fps"], out_path=out,
                              glass=setup["glass"], caustics=setup["caustics"], samples=samples)
    scene.frame_set(frame)
    before = set(bpy.data.objects)
    ctx = {"scene": scene, "frame": frame, "quality": quality, "set": given or {}, "setup": setup}
    mod.build(ctx)
    ctx["made"] = [ob for ob in bpy.data.objects if ob not in before]
    if scene.camera is None:
        sys.exit("the scene script made no camera: call bl_kit.add_camera(ctx['scene'], location, target) in build()")
    if setup["caustics"]:
        # Every object the scene made, including scatter sources that are in no
        # scene collection. One object left out is lit by soft fill alone.
        n = kit.receive_caustics(ctx["made"])
        print(f"[caustics] {n} objects set to receive light through glass and water")
    apply_frame(mod, ctx, frame)
    return scene, device, ctx


def apply_frame(mod, ctx, frame):
    """The whole state of the scene is a function of the frame number, so any
    frame can be rendered on its own, in any order, and comes out the same."""
    ctx["scene"].frame_set(frame)
    ctx["frame"] = frame
    if hasattr(mod, "animate"):
        mod.animate(ctx, frame)


def run_check(mod, ctx):
    if not hasattr(mod, "check"):
        return 0
    bpy.context.view_layer.update()          # object positions are up to date when check() reads them
    problems = mod.check(ctx) or []
    for p in problems:
        print(f"[check] PROBLEM: {p}", flush=True)
    print(f"[check] {len(problems)} problems" if problems else "[check] ok", flush=True)
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scene", required=True)
    ap.add_argument("--quality", default="preview", choices=list(kit.QUALITY))
    ap.add_argument("--frame", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--frames")
    ap.add_argument("--outdir")
    ap.add_argument("--size")
    ap.add_argument("--samples", type=int)
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--save")
    ap.add_argument("--no-lock", action="store_true")
    a = ap.parse_args(kit.script_args())

    given = {}
    for item in a.set:
        key, _, value = item.partition("=")
        try:
            given[key] = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            given[key] = value
    size = tuple(int(v) for v in a.size.lower().split("x")) if a.size else None
    mod = load_scene_script(a.scene)
    if not a.no_render and not a.no_lock:
        kit.render_lock()
    t0 = time.time()

    if a.frames:
        if not a.outdir:
            sys.exit("--frames needs --outdir")
        span, _, step = a.frames.partition(":")
        first, last = (int(v) for v in span.split("-"))
        frames = list(range(first, last + 1, int(step or 1)))
        outdir = Path(a.outdir).resolve()
        outdir.mkdir(parents=True, exist_ok=True)
        todo = [f for f in frames if not (outdir / f"{f:05d}.exr").is_file()]
        print(f"[seq] {len(frames)} frames requested, {len(frames) - len(todo)} already done", flush=True)
        if not todo:
            return
        # Build once, then only move the scene from frame to frame: the build and
        # loading the scene onto the GPU are paid once per run, not once per frame.
        scene, device, ctx = build(mod, todo[0], a.quality, None, size, a.samples, given)
        print(f"[build] {Path(a.scene).name} quality={a.quality} device={device} built in {time.time() - t0:.1f}s", flush=True)
        print(f"[stats] {kit.scene_stats()}", flush=True)
        for f in todo:
            t1 = time.time()
            apply_frame(mod, ctx, f)
            kit.render_to(scene, outdir / f"{f:05d}.exr")
            print(f"[frame] {f} {time.time() - t1:.1f}s", flush=True)
        print(f"[seq] done in {time.time() - t0:.0f}s")
        return

    if not a.out and not a.no_render:
        sys.exit("give --out FILE.exr for a single frame, --frames with --outdir for a sequence, or --no-render")
    scene, device, ctx = build(mod, a.frame, a.quality, a.out, size, a.samples, given)
    print(f"[build] {Path(a.scene).name} frame={a.frame} quality={a.quality} device={device} built in {time.time() - t0:.1f}s", flush=True)
    print(f"[stats] {kit.scene_stats()}", flush=True)
    failed = run_check(mod, ctx)
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.save).resolve()))
        print(f"[save] {a.save}")
    if not a.no_render:
        t1 = time.time()
        kit.render_to(scene, a.out)
        print(f"[render] {time.time() - t1:.1f}s -> {a.out}", flush=True)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
