pass

import io
import math

from .atmo_presets import RAW

PRESET_NAME = "地球（原版 1:1）"


def preset_names():
    pass
    return list(RAW)


def get_preset(name):
    pass
    return RAW.get(name) or RAW[PRESET_NAME]


def preset_rows(name):
    pass
    return len(get_preset(name)["rows"])


def points_from_rows(rows):
    pass
    n = len(rows)
    if n <= 1:
        return [(0.0, rows[0][0] / 255.0)], [(0.0, tuple(rows[0][1:]))]
    alpha, color = [], []
    for i, (a, r, g, b) in enumerate(rows):
        t = i / (n - 1)
        alpha.append((t, a / 255.0))
        color.append((t, (r, g, b)))
    return alpha, color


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


def build_rows(height=32, alpha_points=None, color_points=None):
    pass
    h = max(2, int(height))
    if alpha_points is None and color_points is None:
        alpha_points, color_points = points_from_rows(get_preset(PRESET_NAME)["rows"])
    elif alpha_points is None or color_points is None:
        raise ValueError("alpha_points 和 color_points 要么都给，要么都不给")
    ap = sorted((float(a), max(0.0, min(1.0, float(v)))) for a, v in alpha_points)
    cp = sorted((float(a), tuple(max(0.0, min(255.0, float(c))) for c in rgb))
                for a, rgb in color_points)
    out = []
    for i in range(h):
        t = i / (h - 1)
        a = int(round(sample_points(ap, t) * 255.0))
        r, g, b = (int(round(c)) for c in sample_color(cp, t))
        out.append((max(0, min(255, a)), max(0, min(255, r)),
                    max(0, min(255, g)), max(0, min(255, b))))
    return out


def rows_to_png(rows, width=1):
    pass
    from PIL import Image
    w = max(1, int(width))
    h = len(rows)
    img = Image.new("RGBA", (w, h))
    data = []
    for a, r, g, b in rows:
        data.extend([(r, g, b, a)] * w)
    img.putdata(data)
    buf = io.BytesIO()
    img.save(buf, "PNG", compress_level=6)
    return buf.getvalue()


def _row_at(rows, u):
    n = len(rows)
    return rows[max(0, min(n - 1, int(round(u * (n - 1)))))]


def _ray(rows, b, h, samples=48):
    pass
    r_out = math.sqrt(max(0.0, (1.0 + h) ** 2 - b * b))
    if b >= 1.0:
        z0, z1 = -r_out, r_out
    else:
        z0, z1 = -r_out, -math.sqrt(max(0.0, 1.0 - b * b))
    if z1 <= z0:
        return (0.0, 0.0, 0.0), 0.0
    dz = (z1 - z0) / samples
    a_sum = 0.0
    cr = cg = cb = 0.0
    for k in range(samples):
        z = z0 + (k + 0.5) * dz
        rho = math.sqrt(b * b + z * z)
        u = max(0.0, min(1.0, 1.0 - (rho - 1.0) / h))
        a, r, g, bl = _row_at(rows, u)
        av = a / 255.0
        a_sum += av * dz
        cr += r * av * dz
        cg += g * av * dz
        cb += bl * av * dz
    if a_sum <= 0:
        return (0.0, 0.0, 0.0), 0.0
    return (cr / a_sum, cg / a_sum, cb / a_sum), a_sum


def render_preview_png(rows, planet_rgb=(120, 110, 100), size=520,
                       height_ratio=None, supersample=3, bg=(11, 16, 38),
                       gain=3.2):
    pass
    from PIL import Image, ImageDraw
    ss = max(1, int(supersample))
    side = max(64, int(size))
    s = side * ss
    img = Image.new("RGB", (s, s), bg)
    draw = ImageDraw.Draw(img, "RGBA")
    c = (s - 1) / 2.0
    ratio = float(height_ratio if height_ratio is not None else 45000.0 / 314970.0)
    ratio = max(0.002, min(ratio, 5.0))
    outer_px = s * 0.49
    scale = outer_px / (1.0 + ratio)
    r1 = scale * (1.0 + ratio)
    for rr in range(int(round(r1)), 0, -1):
        b = rr / scale
        col, tau = _ray(rows, b, ratio)
        alpha = 1.0 - math.exp(-tau * gain)
        if alpha < 0.004:
            continue
        rgb = tuple(max(0, min(255, int(round(x)))) for x in col)
        if b <= 1.0:
            pa = alpha
            rgb = tuple(max(0, min(255, int(round(planet_rgb[i] * (1 - pa) + rgb[i] * pa))))
                        for i in range(3))
            draw.ellipse([c - rr, c - rr, c + rr, c + rr], fill=rgb + (255,))
        else:
            draw.ellipse([c - rr, c - rr, c + rr, c + rr],
                         outline=rgb + (int(round(alpha * 255)),), width=1)
    if ss > 1:
        img = img.resize((side, side), Image.BOX)
    buf = io.BytesIO()
    img.save(buf, "PNG", compress_level=1)
    return buf.getvalue()
