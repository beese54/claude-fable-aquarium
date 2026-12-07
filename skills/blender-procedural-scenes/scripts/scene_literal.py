"""Read a scene script's settings without importing it. Standard library only,
so it works in ordinary Python as well as inside Blender.

    from scene_literal import read_literal
    garden = read_literal("example_scene.py", "GARDEN")

A scene script imports bpy and cannot be imported outside Blender. Anything a
tool outside Blender needs from it (a layout, the room a simulation may use,
the frames a scene is on screen) is written in the script as a top-level
`NAME = <literal>`: numbers, strings, lists, tuples and dicts only (also the
`dict(key=value, ...)` spelling), no names and no arithmetic. This function
returns that value.

    python scene_literal.py example_scene.py GARDEN      # print it as JSON
"""
import ast
import json
import sys
from pathlib import Path


def read_literal(py_file, name, default=None):
    for node in ast.parse(Path(py_file).read_text(encoding="utf-8-sig")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            try:
                v = node.value
                if isinstance(v, ast.Call) and getattr(v.func, "id", None) == "dict" and not v.args:
                    return {k.arg: ast.literal_eval(k.value) for k in v.keywords}       # dict(a=1, b=(2, 3))
                return ast.literal_eval(v)
            except ValueError:
                raise ValueError(f"{name} in {py_file} is not a plain literal (it contains a name or a call); "
                                 "write the numbers out so it can be read without running the file") from None
    return default


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    value = read_literal(sys.argv[1], sys.argv[2])
    if value is None:
        sys.exit(f"{sys.argv[1]} has no top-level {sys.argv[2]} = ...")
    print(json.dumps(value, indent=1))
