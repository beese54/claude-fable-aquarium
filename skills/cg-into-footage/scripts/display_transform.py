"""One display transform shared by the filmed plate and the render, so that
filmed pixels come out of the composite exactly as they were filmed while
rendered highlights roll off the way the footage's do.

Renders are scene-linear. Footage is display-referred sRGB. Take the footage
back to scene-linear with the INVERSE of the same curve that will later be
applied to the render; then both go through one pipeline:

    plate_linear  = display_to_linear(plate_srgb)        # once, when the plate is prepared
    out_srgb      = linear_to_display(anything_linear)   # at the end of the composite

    display = srgb_oetf(shoulder(linear))
    shoulder(x) = x                                    for x <= KNEE
                = KNEE + S * (1 - exp(-(x - KNEE)/S))  with S = 1 - KNEE, for x > KNEE

Give the renderer the linear plate (as an emissive projection, or as its
environment) and set the renderer's own view transform to "Standard"/raw, so
that this is the only tone curve in the chain.

  python display_transform.py        # prints the round-trip error (must be below 1e-6)

Needs numpy.
"""
import numpy as np

KNEE = 0.6       # where the highlights start to roll off; lower is softer
_S = 1.0 - KNEE
_CLIP = 0.9995   # display white maps to a finite linear value (about 3.3)


def srgb_oetf(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def srgb_eotf(v):
    v = np.clip(v, 0.0, 1.0)
    return np.where(v <= 0.04045, v / 12.92, np.power((v + 0.055) / 1.055, 2.4))


def shoulder(x):
    x = np.maximum(x, 0.0)
    return np.where(x <= KNEE, x, KNEE + _S * (1.0 - np.exp(-(x - KNEE) / _S)))


def shoulder_inv(y):
    y = np.clip(y, 0.0, _CLIP)
    return np.where(y <= KNEE, y, KNEE - _S * np.log(1.0 - (y - KNEE) / _S))


def linear_to_display(x):
    """Scene-linear values (a render, or the linear plate) -> display sRGB in 0..1."""
    return srgb_oetf(shoulder(x))


def display_to_linear(v):
    """Display sRGB in 0..1 (footage) -> scene-linear, the exact inverse of linear_to_display."""
    return shoulder_inv(srgb_eotf(v))


if __name__ == "__main__":
    v = np.linspace(0, 1, 4097)
    err = np.abs(linear_to_display(display_to_linear(v)) - v)
    print(f"round-trip max error below clip: {err[v < 0.999].max():.2e}; display white -> linear {display_to_linear(1.0):.2f}")
    assert err[v < 0.999].max() < 1e-6
