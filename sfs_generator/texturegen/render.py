pass
import json
import math
import os
from dataclasses import replace

import numpy as np
from PIL import Image

from . import chem_palettes as CP
from . import painters, recipes, relief, styles
from .registry import TYPES
from .spec import DIFFS


def _paint_spec(spec, material=None):
    td = TYPES[spec.ctype]
    return replace(spec, material=material or spec.material, crater_relief=td.relief)


def render_array(spec, size=512, material=None):
    pass
    ps = _paint_spec(spec, material)
    sk = styles.paint(ps, None, int(size))
    td = TYPES[ps.ctype]
    if td.haumea_normals:
        h = sk.fbm(3.4, 5, seed=8) - 0.5
        sk.img = relief.shade_height(sk.img, sk.d, h, relief=5.0,
                                     shade_base=0.60, shade_range=0.42, ao=0.15)
    return painters.to_rgba(sk.img, sk.d, outside_alpha=255)


def save_png(rgba, path):
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    Image.fromarray(rgba).save(path, optimize=True)
    return path


def render_png(spec, path, size=512, material=None):
    return save_png(render_array(spec, size=size, material=material), path)


def terrain(spec):
    pass
    return recipes.Terrain(spec, spec.deriv())


def terrain_lines(spec, t=None):
    pass
    t = t or terrain(spec)
    return {d: list(t.lines[d]) for d in DIFFS}


def bake_luts(spec, out_dir, name, points=721, t=None):
    pass
    t = t or terrain(spec)
    os.makedirs(out_dir, exist_ok=True)
    n_out = max(2, int(points)) - 1
    files, formulas = {}, {}
    for diff in DIFFS:
        h = np.asarray(t.h[diff], dtype=np.float64)
        n = len(h)
        hh = np.r_[h, h[0]]
        x = np.linspace(0.0, float(n), n_out, endpoint=False)
        vals = np.interp(x, np.arange(n + 1), hh)
        vals = np.r_[vals, vals[0]]
        amp = float(np.max(np.abs(vals)))
        if not np.isfinite(amp) or amp <= 0.0:
            amp = 1.0
        lut = np.round(vals / amp, 6)
        fn = f"{name}.txt" if diff == "Normal" else f"{name}_{diff}.txt"
        path = os.path.join(out_dir, fn)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"points": [float(v) for v in lut]}, fh, separators=(",", ":"))
        circ = 2.0 * math.pi * float(t.radius[diff])
        formulas[diff] = [f"OUTPUT = AddHeightMap({fn}, {circ:.6f}, {amp:.6g})"]
        files[diff] = path
    return files, formulas


def config_for(spec, texture_name, material=None):
    pass
    td = TYPES[spec.ctype]
    mat_key = material or spec.material
    mat = CP.MAT_BY_KEY.get(mat_key) if mat_key else None
    surf_a, surf_b = (mat["surfA"], mat["surfB"]) if mat else td.surface
    surf_a = surf_a or "DryGround"
    return {
        "TERRAIN_TEXTURE_DATA.planetTexture": texture_name,
        "TERRAIN_TEXTURE_DATA.planetTextureCutout": 0.99,
        "TERRAIN_TEXTURE_DATA.planetTextureRotation": 0.0,
        "TERRAIN_TEXTURE_DATA.planetTextureDontDistort": False,
        "TERRAIN_TEXTURE_DATA.surfaceTexture_A": surf_a,
        "TERRAIN_TEXTURE_DATA.surfaceTextureSize_A": {"x": 15.0, "y": 8.0},
        "TERRAIN_TEXTURE_DATA.surfaceTexture_B": surf_b or "None",
        "TERRAIN_TEXTURE_DATA.surfaceTextureSize_B":
            {"x": 40.0, "y": 18.0} if surf_b else {"x": -1.0, "y": -1.0},
    }
