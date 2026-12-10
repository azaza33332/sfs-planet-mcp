pass

import io
import math

SCALE_REFERENCE = (1.305, 2.267)

PRESET_NAME = "土星环（1:1 实测）"

PRESET_POINTS = [
   (0.0000, 0.000), (0.0112, 0.108), (0.0244, 0.001), (0.0308, 0.188), (0.0386, 0.000),
   (0.0459, 0.208), (0.0572, 0.002), (0.0796, 0.265), (0.0801, 0.150), (0.0914, 0.216),
   (0.0972, 0.201), (0.1065, 0.223), (0.1124, 0.198), (0.1383, 0.252), (0.1500, 0.222),
   (0.1685, 0.373), (0.1832, 0.179), (0.1944, 0.417), (0.2110, 0.000), (0.2237, 0.441),
   (0.2286, 0.114), (0.2369, 0.507), (0.2408, 0.181), (0.2516, 0.537), (0.2521, 0.066),
   (0.2574, 0.606), (0.2589, 0.423), (0.2838, 0.756), (0.2970, 0.676), (0.3131, 0.763),
   (0.3141, 0.702), (0.3302, 0.754), (0.3473, 0.682), (0.3512, 0.776), (0.3527, 0.716),
   (0.3561, 0.766), (0.3635, 0.717), (0.3654, 0.760), (0.3713, 0.702), (0.3771, 0.748),
   (0.3864, 0.702), (0.4001, 0.968), (0.4016, 0.698), (0.4148, 0.891), (0.4201, 0.765),
   (0.4221, 0.945), (0.4255, 0.740), (0.4333, 0.920), (0.4377, 0.797), (0.4387, 0.999),
   (0.4426, 0.777), (0.4509, 0.934), (0.4626, 0.689), (0.4636, 0.858), (0.4670, 0.740),
   (0.4817, 0.898), (0.4978, 0.767), (0.5129, 0.930), (0.5222, 0.784), (0.5369, 0.941),
   (0.5589, 0.751), (0.5745, 0.852), (0.5882, 0.765), (0.5896, 0.857), (0.5979, 0.737),
   (0.6004, 0.870), (0.6043, 0.716), (0.6248, 0.876), (0.6282, 0.663), (0.6414, 1.000),
   (0.6478, 0.520), (0.6512, 0.898), (0.6566, 0.469), (0.6610, 0.665), (0.6619, 0.002),
   (0.6644, 0.472), (0.6649, 0.004), (0.6678, 0.417), (0.6702, 0.007), (0.6707, 0.375),
   (0.6712, 0.046), (0.6859, 0.347), (0.6966, 0.002), (0.6971, 0.458), (0.6976, 0.160),
   (0.7074, 0.609), (0.7093, 0.439), (0.7313, 0.703), (0.7435, 0.598), (0.7499, 0.702),
   (0.7699, 0.561), (0.7733, 0.674), (0.7738, 0.463), (0.7782, 0.565), (0.8090, 0.502),
   (0.8100, 0.525), (0.8412, 0.498), (0.8534, 0.569), (0.8691, 0.345), (0.8764, 0.575),
   (0.8823, 0.522), (0.8915, 0.538), (0.8935, 0.001), (0.8979, 0.572), (0.9345, 0.651),
   (0.9365, 0.088), (0.9384, 0.757), (0.9404, 0.003), (0.9936, 0.003), (0.9941, 0.325),
   (1.0000, 0.000),
]

PRESET_COLOR = (167, 154, 136)

PRESET_STRIATION = 0.08

DEFAULT_SEED = 20260911


def _hash01(i, seed):
    pass
    x = (int(i) * 374761393 + int(seed) * 668265263) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((x ^ (x >> 16)) & 0xFFFF) / 65535.0


def _value_noise(n, seed, cells):
    pass
    out = []
    for i in range(n):
        x = i / max(1, n - 1) * cells
        i0 = int(x)
        f = x - i0
        f = f * f * (3 - 2 * f)
        a = _hash01(i0, seed)
        b = _hash01(i0 + 1, seed)
        out.append(a + (b - a) * f)
    return out


def sample_points(points, u):
    pass
    if u <= points[0][0]:
        return points[0][1]
    if u >= points[-1][0]:
        return points[-1][1]
    for k in range(len(points) - 1):
        a, va = points[k]
        b, vb = points[k + 1]
        if a <= u <= b:
            span = b - a
            return va if span <= 0 else va + (vb - va) * (u - a) / span
    return points[-1][1]


def sample_color(color_points, u):
    pass
    if not color_points:
        return None
    pts = sorted((float(a), tuple(float(c) for c in rgb)) for a, rgb in color_points)
    if u <= pts[0][0]:
        return pts[0][1]
    if u >= pts[-1][0]:
        return pts[-1][1]
    for k in range(len(pts) - 1):
        a, ca = pts[k]
        b, cb = pts[k + 1]
        if a <= u <= b:
            span = b - a
            t = 0.0 if span <= 0 else (u - a) / span
            return tuple(ca[i] + (cb[i] - ca[i]) * t for i in range(3))
    return pts[-1][1]


def _color_series(n, color, color_points):
    pass
    if not color_points:
        return [tuple(float(c) for c in color)] * n
    pts = sorted((float(a), tuple(float(c) for c in rgb)) for a, rgb in color_points)
    out = []
    k = 0
    for i in range(n):
        u = i / (n - 1) if n > 1 else 0.0
        while k + 1 < len(pts) - 1 and u > pts[k + 1][0]:
            k += 1
        a, ca = pts[k]
        b, cb = pts[k + 1] if k + 1 < len(pts) else pts[k]
        span = b - a
        t = 0.0 if span <= 0 else max(0.0, min(1.0, (u - a) / span))
        out.append(tuple(ca[j] + (cb[j] - ca[j]) * t for j in range(3)))
    return out


def build_profile(width=2048, points=None, seed=DEFAULT_SEED, striation=PRESET_STRIATION,
                  striation_cells=140, fade=0.0, striation_octaves=1, striation_bias=1.0):
    pass
    w = max(8, int(width))
    pts = sorted((float(a), float(v)) for a, v in (points if points else PRESET_POINTS))
    prof = [sample_points(pts, i / (w - 1)) for i in range(w)]

    if striation > 0:
        octaves = max(1, int(striation_octaves))
        bias = max(0.0, min(1.0, float(striation_bias)))
        weight = sum(2.0 ** -k for k in range(octaves))
        for k in range(octaves):
            amp = float(striation) * (2.0 ** -k) / weight
            cells = max(2, int(striation_cells) * (2 ** k))
            noise = _value_noise(w, seed + k * 7919, cells)
            for i, n in enumerate(noise):
                factor = 1.0 - bias * amp * (1.0 - n) + (1.0 - bias) * amp * (2.0 * n - 1.0)
                prof[i] *= factor

    if fade > 0:
        f = min(0.45, float(fade))
        for i in range(w):
            u = i / (w - 1)
            prof[i] *= max(0.0, min(1.0, u / f, (1.0 - u) / f))

    return [max(0.0, min(1.0, p)) for p in prof]


def apply_gaps(points, gaps, softness=0.35):
    pass
    pts = sorted((float(a), float(v)) for a, v in points)
    for g in gaps:
        try:
            u0, u1 = float(g[0]), float(g[1])
        except (TypeError, ValueError, IndexError):
            raise ValueError("缝要写成 [起始, 结束]（0~1 的相对位置）") from None
        s = float(g[2]) if len(g) > 2 else softness
        u0, u1 = sorted((max(0.0, u0), min(1.0, u1)))
        width = u1 - u0
        if width <= 0:
            continue
        ramp = max(0.0, min(0.49, float(s))) * width
        v0, v1 = sample_points(pts, u0), sample_points(pts, u1)
        pts = [p for p in pts if not (u0 + ramp < p[0] < u1 - ramp)]
        pts += [(u0, v0), (u0 + ramp, 0.0), (u1 - ramp, 0.0), (u1, v1)]
        pts.sort()
    return pts


def add_ringlets(points, count=24, seed=DEFAULT_SEED, min_width=0.002, max_width=0.012,
                 depth=0.30, gain=0.15, region=(0.04, 0.96)):
    pass
    pts = sorted((float(a), float(v)) for a, v in points)
    lo, hi = float(region[0]), float(region[1])
    if hi <= lo:
        return pts
    for k in range(max(0, int(count))):
        c = lo + (hi - lo) * _hash01(k * 3 + 1, seed)
        half = (min_width + (max_width - min_width) * _hash01(k * 3 + 2, seed)) / 2.0
        amp = -float(depth) + (float(depth) + float(gain)) * _hash01(k * 3 + 3, seed)
        base = sample_points(pts, c)
        pts += [(max(0.0, c - half), base),
                (c, max(0.0, min(1.0, base + amp))),
                (min(1.0, c + half), base)]
        pts.sort()
    return pts


def _png_bytes(img, compress_level=6):
    buf = io.BytesIO()
    img.save(buf, "PNG", compress_level=compress_level)
    return buf.getvalue()


def profile_to_png(profile, color=PRESET_COLOR, height=32, color_points=None):
    pass
    from PIL import Image
    h = max(1, int(height))
    ramp = _color_series(len(profile), color, color_points)
    row = [tuple(max(0, min(255, int(round(ch * v)))) for ch in ramp[x]) + (255,)
           for x, v in enumerate(profile)]
    img = Image.new("RGBA", (len(profile), h))
    img.putdata(row * h)
    return _png_bytes(img)


def render_preview_png(profile, color=PRESET_COLOR, size=460, inner_ratio=None, outer_ratio=None,
                       planet_rgb=(120, 100, 80), bg=(11, 16, 38), supersample=3,
                       color_points=None):
    pass
    from PIL import Image, ImageDraw
    inner = float(inner_ratio if inner_ratio is not None else SCALE_REFERENCE[0])
    outer = float(outer_ratio if outer_ratio is not None else SCALE_REFERENCE[1])
    outer = max(1.01, outer)
    inner = max(0.0, min(inner, outer - 0.01))
    ss = max(1, int(supersample))
    side = max(64, int(size))
    s = side * ss
    img = Image.new("RGB", (s, s), bg)
    draw = ImageDraw.Draw(img)
    c = (s - 1) / 2.0
    scale = (s * 0.49) / outer
    n = len(profile)
    span = outer - inner

    ramp = _color_series(n, color, color_points)
    cum = [[0.0] * (n + 1) for _ in range(3)]
    for i, v in enumerate(profile):
        r, g, b = ramp[i]
        cum[0][i + 1] = cum[0][i] + r * v
        cum[1][i + 1] = cum[1][i] + g * v
        cum[2][i + 1] = cum[2][i] + b * v

    def window_mean(ch, u0, u1):
        a = max(0.0, min(1.0, u0)) * (n - 1)
        b = max(0.0, min(1.0, u1)) * (n - 1)
        if b < a:
            a, b = b, a
        i0, i1 = int(math.floor(a)), int(math.ceil(b))
        if i1 <= i0:
            i0 = i1 = min(n - 1, max(0, i0))
        return (cum[ch][i1 + 1] - cum[ch][i0]) / (i1 - i0 + 1)

    du = (1.0 / scale) / span
    for rr in range(int(round(inner * scale)), int(round(outer * scale)) + 1):
        u = (rr / scale - inner) / span
        col = tuple(max(0, min(255, int(round(window_mean(ch, u - du / 2, u + du / 2)))))
                    for ch in range(3))
        draw.ellipse([c - rr, c - rr, c + rr, c + rr], outline=col, width=1)
    pr = scale * 1.0
    if pr >= 1:
        draw.ellipse([c - pr, c - pr, c + pr, c + pr], fill=tuple(planet_rgb))
    if ss > 1:
        img = img.resize((side, side), Image.BOX)
    return _png_bytes(img, compress_level=1)


def _rocky_points():
    base = [(0.0, 0.00), (0.02, 0.45), (0.08, 0.62), (0.20, 0.55), (0.32, 0.68),
            (0.48, 0.58), (0.60, 0.64), (0.75, 0.50), (0.88, 0.58), (1.0, 0.00)]
    base = apply_gaps(base, [(0.36, 0.40), (0.61, 0.635), (0.79, 0.805)])
    return add_ringlets(base, count=26, seed=4801, min_width=0.003, max_width=0.016,
                        depth=0.35, gain=0.18)


PRESETS = {
    PRESET_NAME: {
        "points": PRESET_POINTS,
        "color": PRESET_COLOR,
        "color_points": None,
        "striation": PRESET_STRIATION,
        "cells": 140, "octaves": 1, "bias": 1.0, "fade": 0.0,
        "inner": SCALE_REFERENCE[0], "outer": SCALE_REFERENCE[1],
        "note": "控制点/颜色实测自原版环贴图；单色是原版的真实样子",
    },
    "木星薄纱环（示意）": {
        "points": [(0.000, 0.00), (0.020, 0.09), (0.200, 0.15), (0.340, 0.19),
                   (0.385, 0.16), (0.400, 0.55), (0.445, 0.60), (0.465, 0.18),
                   (0.700, 0.11), (0.900, 0.06), (1.000, 0.00)],
        "color": (180, 158, 130),
        "color_points": [(0.00, (196, 168, 140)), (0.40, (186, 160, 132)),
                         (0.46, (170, 152, 130)), (1.00, (150, 142, 132))],
        "striation": 0.10, "cells": 220, "octaves": 3, "bias": 0.0, "fade": 0.02,
        "inner": 1.32, "outer": 2.40,
        "note": "暗尘、宽阔薄纱 + 一道窄主环（比例取公开值，形态是创作）",
    },
    "天王星窄环（示意）": {
        "points": [(0.000, 0.03), (0.100, 0.09), (0.175, 0.10), (0.190, 0.52),
                   (0.205, 0.10), (0.335, 0.10), (0.350, 0.60), (0.365, 0.10),
                   (0.515, 0.10), (0.530, 0.44), (0.545, 0.10), (0.655, 0.10),
                   (0.670, 0.68), (0.690, 0.10), (0.815, 0.10), (0.830, 0.40),
                   (0.845, 0.10), (1.000, 0.03)],
        "color": (140, 148, 160),
        "color_points": [(0.00, (118, 126, 138)), (0.50, (140, 148, 160)),
                         (1.00, (150, 156, 166))],
        "striation": 0.06, "cells": 300, "octaves": 2, "bias": 0.0, "fade": 0.0,
        "inner": 1.64, "outer": 2.02,
        "note": "暗尘底 + 五道窄环（真环有 13 道，这里只画最亮的几条）",
    },
    "海王星细尘环（示意）": {
        "points": [(0.000, 0.00), (0.080, 0.05), (0.150, 0.08), (0.167, 0.50),
                   (0.185, 0.08), (0.450, 0.07), (0.600, 0.08), (0.800, 0.07),
                   (0.817, 0.62), (0.835, 0.07), (0.950, 0.04), (1.000, 0.00)],
        "color": (148, 132, 124),
        "color_points": [(0.00, (128, 118, 120)), (0.50, (148, 132, 124)),
                         (1.00, (138, 126, 118))],
        "striation": 0.08, "cells": 260, "octaves": 3, "bias": 0.0, "fade": 0.0,
        "inner": 2.05, "outer": 2.65,
        "note": "两道窄环夹着细尘；**弧环做不出来**（贴图只有径向一维）",
    },
    "岩屑环（示意）": {
        "points": _rocky_points(),
        "color": (160, 140, 116),
        "color_points": [(0.00, (120, 104, 88)), (0.45, (160, 140, 116)),
                         (1.00, (126, 110, 92))],
        "striation": 0.12, "cells": 180, "octaves": 3, "bias": 0.0, "fade": 0.0,
        "inner": 1.25, "outer": 2.15,
        "note": "块状结构 + 三道大缝 + 26 条窄环列（seed 固定，结果可复现）",
    },
    "冰晶环（示意）": {
        "points": [(0.000, 0.00), (0.015, 0.70), (0.100, 0.80), (0.280, 0.74),
                   (0.420, 0.86), (0.580, 0.78), (0.720, 0.82), (0.880, 0.70),
                   (0.985, 0.55), (1.000, 0.00)],
        "color": (222, 232, 242),
        "color_points": [(0.00, (196, 210, 230)), (0.50, (222, 232, 242)),
                         (1.00, (206, 218, 234))],
        "striation": 0.10, "cells": 380, "octaves": 4, "bias": 0.0, "fade": 0.0,
        "inner": 1.35, "outer": 2.30,
        "note": "高反照率冰粒：亮、边缘利落、四层细纹",
    },
}


def preset_names():
    pass
    return list(PRESETS)


def get_preset(name):
    pass
    return PRESETS.get(name) or PRESETS[PRESET_NAME]


def preset_colors(name):
    pass
    return get_preset(name)["color_points"]


def build_preset_profile(name=PRESET_NAME, width=2048, **overrides):
    pass
    p = get_preset(name)
    args = {
        "points": p["points"],
        "striation": p["striation"],
        "striation_cells": p["cells"],
        "striation_octaves": p["octaves"],
        "striation_bias": p["bias"],
        "fade": p["fade"],
    }
    args.update(overrides)
    return build_profile(width=width, **args)


def suggest_radii(planet_radius, name=None):
    pass
    r = float(planet_radius)
    p = get_preset(name) if name else PRESETS[PRESET_NAME]
    return round(r * p["inner"]), round(r * p["outer"])
