pass

import base64
import math
import os

from .builders import landmark_span
from .preview import (
    atmosphere_scale,
    compute_profile_from_formula,
    difficulty_radius,
    formula_slope_report,
    pil_arc,
    screen_point,
)

_ATMO_COLORS = {
    "Atmo_Earth": (70, 130, 246), "Atmo_Mars": (214, 120, 66),
    "Atmo_Venus": (232, 202, 140), "Atmo_Titan": (224, 168, 70),
    "Atmo_Jupiter": (216, 196, 160), "Atmo_Saturn": (222, 206, 170),
    "Atmo_Uranus": (150, 220, 230), "Atmo_Neptune": (80, 120, 230),
    "Atmo_Sun": (255, 220, 120), "Atmo_Pluto": (170, 190, 210),
    "Atmo_Triton": (180, 210, 230), "Atmo_Enceladus": (190, 230, 240),
    "Atmo_Europa": (200, 220, 235),
}
_DEFAULT_ATMO = (120, 170, 255)


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp01(v):
    return max(0.0, min(1.0, _num(v, 0.0)))


def _mapcolor_rgb(mc):
    if not isinstance(mc, dict):
        return (153, 76, 38)
    return tuple(int(_clamp01(mc.get(k, 1.0)) * 255) for k in ("r", "g", "b"))


_DIFFICULTIES = ("Normal", "Hard", "Realistic")
_DIFF_CN = {"Normal": "正常", "Hard": "困难", "Realistic": "真实"}
_DIFF_OUTLINE = {"Normal": (150, 162, 184), "Hard": (255, 176, 80), "Realistic": (122, 200, 235)}


def collect_shape_info(data):
    pass
    base = data.get("BASE_DATA", {})
    radius = _num(base.get("radius"), 0.0)
    terrain = data.get("TERRAIN_DATA") or {}
    tfd = terrain.get("terrainFormulaDifficulties", {}) or {}
    formula = "\n".join(tfd.get("Normal") or [])
    atmo = data.get("ATMOSPHERE_PHYSICS_DATA") or {}
    vis = (data.get("ATMOSPHERE_VISUALS_DATA") or {}).get("GRADIENT", {})
    rings = data.get("RINGS_DATA")
    return {
        "view": "SFS 为 2D 游戏：此图为星球圆盘剖面（0° 在正右（赤道）、逆时针增大，与地标角度同一套），非 3D 球体渲染",
        "radius": radius,
        "gravity": base.get("gravity"),
        "map_color": _mapcolor_rgb(base.get("mapColor")),
        "formula": formula,
        "atmo_height": _num(atmo.get("height"), 0.0) if atmo else 0.0,
        "atmo_color": _ATMO_COLORS.get(vis.get("texture"), _DEFAULT_ATMO),
        "atmo_physics_scale": atmo.get("heightDifficultyScale") if atmo else None,
        "atmo_visuals_scale": vis.get("heightDifficultyScale"),
        "ring_start": _num((rings or {}).get("startRadius"), 0.0),
        "ring_end": _num((rings or {}).get("endRadius"), 0.0),
        "ring_color": _mapcolor_rgb((rings or {}).get("mapColor")),
        "landmarks": [lm for lm in (data.get("LANDMARKS") or []) if isinstance(lm, dict)],
    }


def difficulty_profile(data, difficulty, base_radius):
    pass
    scale_obj = (data.get("BASE_DATA") or {}).get("radiusDifficultyScale") or {}
    r_d = difficulty_radius(base_radius, scale_obj, difficulty)
    tfd = (data.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties") or {}
    lines = tfd.get(difficulty) or tfd.get("Normal") or []
    if not lines:
        return [0.0] * 720, r_d, 0.0, 0.0
    prof = compute_profile_from_formula("\n".join(lines), 720, r_d)
    k = base_radius / r_d
    return [v * k for v in prof], r_d, max(prof), min(prof)


TEXTURE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tga")


def open_texture(path):
    pass
    try:
        from PIL import Image
    except ImportError as e:
        raise ImportError("贴图预览需要 Pillow：pip install pillow") from e
    try:
        img = Image.open(path)
        img.load()
        return img.convert("RGBA")
    except (OSError, ValueError) as e:
        raise ValueError("读不出贴图 %s：%s" % (os.path.basename(str(path)), e)) from e


def _texture_layer(data, tex, pts, cx, cy, radius_px, size):
    pass
    try:
        from PIL import Image, ImageDraw
    except ImportError as e:
        raise ImportError("贴图预览需要 Pillow：pip install pillow") from e

    terrain = data.get("TERRAIN_DATA") or {}
    tt = terrain.get("TERRAIN_TEXTURE_DATA") or {}
    cutout = _num(tt.get("planetTextureCutout"), 0.99)
    dont_distort = bool(tt.get("planetTextureDontDistort")) or bool(data.get("WATER_DATA"))
    rotation = math.radians(_num(tt.get("planetTextureRotation"), 0.0))
    tw, th = tex.size
    if tw < 1 or th < 1:
        raise ValueError("贴图尺寸为空")
    src = tex.load()

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    mpx = mask.load()
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = max(0, int(math.floor(min(xs))))
    x1 = min(size - 1, int(math.ceil(max(xs))))
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(size - 1, int(math.ceil(max(ys))))
    w, h = x1 - x0 + 1, y1 - y0 + 1
    buf = bytearray(w * h * 4)
    cos_r, sin_r = math.cos(rotation), math.sin(rotation)
    half = cutout * 0.5
    surf_r = [math.hypot(p[0] - cx, p[1] - cy) for p in pts]
    n_pts = len(surf_r) or 1
    two_pi = 2.0 * math.pi

    for y in range(y0, y1 + 1):
        dy = cy - y
        row = (y - y0) * w
        for x in range(x0, x1 + 1):
            if not mpx[x, y]:
                continue
            dx = x - cx
            if dont_distort:
                ux = dx / radius_px
                uy = dy / radius_px
            else:
                r = math.hypot(dx, dy)
                if r < 1e-9:
                    ux = uy = 0.0
                else:
                    idx = int((math.atan2(dy, dx) % two_pi) / two_pi * n_pts) % n_pts
                    rs = surf_r[idx]
                    t = min(1.0, r / rs) if rs > 0 else 1.0
                    ux = dx / r * t
                    uy = dy / r * t
            if rotation:
                ux, uy = cos_r * ux + sin_r * uy, -sin_r * ux + cos_r * uy
            su = ux * half + 0.5
            sv = uy * half + 0.5
            tx = int(su * (tw - 1) + 0.5)
            ty = int((1.0 - sv) * (th - 1) + 0.5)
            if tx < 0:
                tx = 0
            elif tx >= tw:
                tx = tw - 1
            if ty < 0:
                ty = 0
            elif ty >= th:
                ty = th - 1
            r8, g8, b8, a8 = src[tx, ty]
            i = (row + (x - x0)) * 4
            buf[i] = r8
            buf[i + 1] = g8
            buf[i + 2] = b8
            buf[i + 3] = a8

    layer = Image.frombytes("RGBA", (w, h), bytes(buf))
    info = {
        "found": True,
        "size": [tw, th],
        "cutout": round(cutout, 6),
        "dont_distort": dont_distort,
        "rotation_deg": round(math.degrees(rotation), 6),
    }
    return layer, (x0, y0), info


def render_planet_png(data, size=512, difficulties=("Realistic",), texture_path=None):
    pass
    try:
        from PIL import Image, ImageDraw
    except ImportError as e:
        raise ImportError("星球形状渲染需要 Pillow：pip install pillow") from e

    size = int(size) if int(size) in (256, 512, 1024) else 512
    diffs = [d for d in (difficulties or ()) if d in _DIFFICULTIES] or ["Realistic"]
    info = collect_shape_info(data)
    radius = info["radius"]
    if radius <= 0:
        raise ValueError("BASE_DATA.radius 必须大于 0 才能渲染")

    profiles, raw_extent = {}, {}
    for d in diffs:
        profiles[d], r_d, hi, lo = difficulty_profile(data, d, radius)
        raw_extent[d] = (r_d, hi, lo)
    primary = diffs[0]
    profile = profiles[primary]
    r_primary, hi_p, lo_p = raw_extent[primary]
    max_terr = max(profile) if profile else 0.0
    info["terrain_max"] = round(hi_p, 2)
    info["terrain_min"] = round(lo_p, 2)
    info["difficulty_radius"] = round(r_primary, 2)
    info["radius_scale"] = round(r_primary / radius, 4) if radius else 1.0
    info["difficulties"] = diffs
    info["primary_difficulty"] = f"{_DIFF_CN[primary]}（{primary}）"
    a_scale = atmosphere_scale(
        primary,
        (info.get("atmo_physics_scale") or {}),
        (info.get("atmo_visuals_scale") or {}))
    atmo_m = info["atmo_height"] * a_scale if info["atmo_height"] > 0 else 0.0
    atmo_disp = atmo_m / info["radius_scale"] if info["radius_scale"] else atmo_m
    info["atmo_scale"] = round(a_scale, 6)
    info["atmo_height_scaled"] = round(atmo_m, 2)

    extent = radius + max(0.0, max_terr)
    for d in diffs[1:]:
        p = profiles[d]
        extent = max(extent, radius + max(0.0, max(p) if p else 0.0))
    if atmo_disp > 0:
        extent = max(extent, radius + atmo_disp)
    margin = max(24, int(size * 0.08))
    scale = (size / 2 - margin) / extent
    cx = cy = size / 2

    img = Image.new("RGB", (size, size), (11, 16, 38))
    draw = ImageDraw.Draw(img, "RGBA")

    import random
    rnd = random.Random(42)
    for _ in range(size // 4):
        x, y = rnd.uniform(0, size), rnd.uniform(0, size)
        b = rnd.randint(90, 200)
        draw.point((x, y), fill=(b, b, min(255, b + 20)))

    if atmo_disp > 0:
        r0 = radius * scale
        r1 = (radius + atmo_disp) * scale
        steps = 36
        ar, ag, ab = info["atmo_color"]
        for k in range(steps):
            rm = r0 + (r1 - r0) * (k + 0.5) / steps
            a = int(110 * (1 - k / steps))
            draw.ellipse([cx - rm, cy - rm, cx + rm, cy + rm],
                         outline=(ar, ag, ab, a), width=max(1, int(round((r1 - r0) / steps)) + 1))

    pts = []
    n = len(profile)
    for i in range(n):
        rr = max(1.0, radius + profile[i]) * scale
        pts.append(screen_point(cx, cy, rr, i / n * 360.0))
    draw.polygon(pts, fill=(*info["map_color"], 255))
    if texture_path:
        texture_info = {"found": False, "path": str(texture_path)}
        try:
            tex = open_texture(texture_path)
        except ValueError as e:
            texture_info["error"] = str(e)
        else:
            try:
                layer, origin, tex_meta = _texture_layer(
                    data, tex, pts, cx, cy, radius * scale, size)
            except ValueError as e:
                texture_info["error"] = str(e)
            else:
                img.paste(layer, origin, layer)
                texture_info = dict(tex_meta, path=str(texture_path))
        info["texture"] = texture_info
    draw.line(pts + [pts[0]], fill=(255, 255, 255), width=1)

    for d in diffs[1:]:
        ref = profiles[d]
        ref_pts = []
        m = len(ref)
        for i in range(m):
            rr = max(1.0, radius + ref[i]) * scale
            ref_pts.append(screen_point(cx, cy, rr, i / m * 360.0))
        draw.line(ref_pts + [ref_pts[0]], fill=(*_DIFF_OUTLINE[d], 220), width=2)
        draw.text((cx - 4 * scale, cy - (radius + (max(ref) if ref else 0)) * scale - 14),
                  _DIFF_CN[d], fill=_DIFF_OUTLINE[d] + (230,))


    lr = (radius + max(0.0, max_terr)) * scale + 8
    for lm in info["landmarks"]:
        try:
            s = float(lm.get("startAngle", 0)); e = float(lm.get("endAngle", 0))
        except (TypeError, ValueError):
            continue
        span = landmark_span(s, e)
        a0, a1 = pil_arc(s, span)
        draw.arc([cx - lr, cy - lr, cx + lr, cy + lr],
                 start=a0, end=a1, fill=(255, 176, 32, 255), width=4)

    try:
        from PIL import ImageFont
        font = ImageFont.load_default()
        cap_r = (f"{radius:,.0f}m" if abs(info["radius_scale"] - 1.0) < 1e-6
                 else f"{radius:,.0f}m(x{info['radius_scale']:g})")
        cap_atmo = (f"{info['atmo_height']:,.0f}m" if abs(info.get("atmo_scale", 1.0) - 1.0) < 1e-6
                    else f"{info['atmo_height']:,.0f}m(x{info['atmo_scale']:g})")
        caption = (f"R={cap_r}  g={info['gravity']}m/s^2  "
                   f"terrain +{info['terrain_max']:,.0f}/-{info['terrain_min']:,.0f}m  "
                   f"atmo {cap_atmo}  lm={len(info['landmarks'])}")
        tex = info.get("texture")
        if tex is not None:
            caption += "  tex=ok" if tex.get("found") else "  tex=MISSING"
        draw.text((10, size - 18), caption, fill=(200, 200, 210), font=font)
    except Exception:
        pass

    import io
    buf = io.BytesIO()
    img.save(buf, "PNG")
    info["size"] = size
    return buf.getvalue(), info


def _nice_length(target):
    pass
    if target <= 0:
        return 1.0
    k = math.floor(math.log10(target))
    for m in (1.0, 2.0, 5.0):
        if m * 10 ** k >= target * 0.9:
            return m * 10 ** k
    return 10.0 ** (k + 1)


def terrain_zoom_metrics(data, angle_deg=0.0, span_deg=5.0, difficulty="Normal", samples=None):
    pass
    base = data.get("BASE_DATA") or {}
    radius = _num(base.get("radius"), 0.0)
    if radius <= 0:
        raise ValueError("BASE_DATA.radius 必须大于 0 才能画地表特写")
    diff = difficulty if difficulty in _DIFFICULTIES else "Normal"
    tfd = ((data.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties") or {})
    lines = tfd.get(diff) or tfd.get("Normal") or []
    if not [ln for ln in lines if str(ln).strip()]:
        raise ValueError("这颗星球没有地形公式（TERRAIN_DATA 为空），画不出地表特写")

    r_d = difficulty_radius(radius, base.get("radiusDifficultyScale") or {}, diff)
    circ = 2 * math.pi * r_d
    angle = float(angle_deg) % 360.0
    span = max(0.05, min(180.0, float(span_deg)))
    n = int(samples) if samples else max(600, min(60000, int(span * 1200)))
    formula = "\n".join(str(ln) for ln in lines)
    prof = compute_profile_from_formula(formula, n, r_d,
                                        start_deg=angle - span / 2.0, span_deg=span)
    win_m = circ * span / 360.0
    spacing = win_m / (n - 1) if n > 1 else win_m
    slopes = formula_slope_report(formula)
    step = max((abs(prof[i + 1] - prof[i]) for i in range(n - 1)), default=0.0)
    info = {
        "difficulty": diff,
        "difficulty_radius": round(r_d, 2),
        "radius_scale": round(r_d / radius, 4) if radius else 1.0,
        "angle_deg": round(angle, 3),
        "span_deg": round(span, 3),
        "window_m": round(win_m, 2),
        "samples": n,
        "sample_spacing_m": round(spacing, 3),
        "height_min_m": round(min(prof), 3),
        "height_max_m": round(max(prof), 3),
        "relief_m": round(max(prof) - min(prof), 3),
        "max_slope": round(slopes["detail_max"], 3),
        "slope_ok": slopes["detail_max"] <= 1.0,
        "shape_slope": round(slopes["shape"], 3),
        "worst_slope_line": slopes["worst_line"],
        "max_step_m": round(step, 3),
    }
    return prof, info


def render_terrain_zoom(data, angle_deg=0.0, span_deg=5.0, difficulty="Normal",
                        width=900, height=420, samples=None):
    pass
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as e:
        raise ImportError("地表特写渲染需要 Pillow：pip install pillow") from e

    prof, info = terrain_zoom_metrics(data, angle_deg, span_deg, difficulty, samples)
    info["radius"] = _num((data.get("BASE_DATA") or {}).get("radius"), 0.0)
    info["map_color"] = _mapcolor_rgb((data.get("BASE_DATA") or {}).get("mapColor"))

    w = max(320, int(width))
    h = max(200, int(height))
    head, foot = 48, 26
    plot_top, plot_bot = head, h - foot
    plot_h = plot_bot - plot_top
    img = Image.new("RGB", (w, h), (14, 18, 34))
    draw = ImageDraw.Draw(img, "RGBA")

    hmin, hmax = info["height_min_m"], info["height_max_m"]
    span_h = hmax - hmin
    pad = span_h * 0.12 if span_h > 0 else max(1.0, abs(hmax) * 0.05 + 1.0)
    lo, hi = hmin - pad, hmax + pad
    rng = (hi - lo) or 1.0

    def y_of(v):
        return plot_bot - plot_h * (v - lo) / rng

    def x_of(i):
        return w * i / (len(prof) - 1) if len(prof) > 1 else 0.0

    import random
    rnd = random.Random(7)
    for _ in range(w // 6):
        x = rnd.uniform(0, w); y = rnd.uniform(plot_top, plot_bot)
        b = rnd.randint(70, 140)
        draw.point((x, y), fill=(b, b, min(255, b + 15)))

    if lo < 0.0 < hi:
        y0 = y_of(0.0)
        for x in range(0, w, 14):
            draw.line([(x, y0), (min(w, x + 7), y0)], fill=(120, 130, 150, 160), width=1)
        draw.text((6, y0 + 2), "0m", fill=(150, 160, 180))

    pts = [(x_of(i), y_of(v)) for i, v in enumerate(prof)]
    draw.polygon(pts + [(w, h), (0, h)], fill=(*info["map_color"], 255))
    draw.line(pts, fill=(255, 255, 255), width=2)

    bar = _nice_length(info["window_m"] * 0.25)
    bar_px = w * bar / info["window_m"] if info["window_m"] else w * 0.25
    bx0, by = 14, plot_bot - 10
    draw.line([(bx0, by), (bx0 + bar_px, by)], fill=(255, 255, 255), width=3)
    draw.line([(bx0, by - 4), (bx0, by + 4)], fill=(255, 255, 255), width=2)
    draw.line([(bx0 + bar_px, by - 4), (bx0 + bar_px, by + 4)], fill=(255, 255, 255), width=2)
    draw.text((bx0 + bar_px + 6, by - 6), f"{bar:,.0f} m", fill=(225, 225, 235))

    per_m_y = plot_h / rng
    per_m_x = (w / info["window_m"]) if info["window_m"] else 1.0
    info["vertical_exaggeration"] = round(per_m_y / per_m_x, 4) if per_m_x else 0.0

    font = ImageFont.load_default()
    line1 = (f"terrain close-up  R={info['difficulty_radius']:,.0f}m({info['difficulty']})  "
             f"angle={info['angle_deg']:g}deg  window={info['window_m']:,.0f}m")
    line2 = (f"height {info['height_min_m']:,.1f}..{info['height_max_m']:,.1f}m  "
             f"relief {info['relief_m']:,.1f}m  spacing {info['sample_spacing_m']:g}m")
    line3 = (f"detail slope max {info['max_slope']:.2f}  "
             f"({'OK (<=1)' if info['slope_ok'] else 'SPIKY: >1, sawteeth in game'})"
             f"  shape layer {info['shape_slope']:.2f}  step {info['max_step_m']:g}m"
             f"  vertical x{info['vertical_exaggeration']:g}")
    for k, txt in enumerate((line1, line2, line3)):
        draw.text((8, 4 + k * 14), txt, fill=(215, 220, 235) if k < 2 else
                  ((150, 240, 170) if info["slope_ok"] else (255, 140, 120)), font=font)
    draw.text((8, h - 18),
              "ground-level view (1D circular height profile); slope is measured in real meters, "
              "not affected by the vertical zoom", fill=(170, 175, 190), font=font)

    import io
    buf = io.BytesIO()
    img.save(buf, "PNG")
    info["size"] = [w, h]
    return buf.getvalue(), info


def render_to_base64(data, size=512):
    pass
    png, info = render_planet_png(data, size)
    return base64.b64encode(png).decode("ascii"), info
