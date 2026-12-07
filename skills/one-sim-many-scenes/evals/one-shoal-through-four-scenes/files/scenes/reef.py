"""Reef scene. Units are mm in a 300 mm tank: x right, y away from the camera, z up."""
import bpy

SWIM = {
    "box": (50, 250, 40, 180, 130, 230),
    "floor": (55, 100),
    "obstacles": [(70, 220, 45, 150), (230, 230, 35, 120)],
}

def build(ctx):
    pass   # coral heads at the back corners (not shown here)
