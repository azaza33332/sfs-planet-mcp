pass

import json
import math
import os
import re

_HEIGHTMAPS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heightmaps")
_SHAPE_LUTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape_luts")
_LUT_CACHE = {}


def screen_point(cx, cy, r, deg):
    pass
    a = math.radians(deg)
    return cx + r * math.cos(a), cy - r * math.sin(a)


def angle_at(cx, cy, x, y):
    pass
    return math.degrees(math.atan2(cy - y, x - cx)) % 360.0


def qt_arc(start_deg, span_deg):
    pass
    return int(float(start_deg) * 16), int(float(span_deg) * 16)


def pil_arc(start_deg, span_deg):
    pass
    a0 = (-(float(start_deg) + float(span_deg))) % 360.0
    return a0, a0 + float(span_deg)


_DEFAULT_RADIUS_SCALE = {"Normal": 1.0, "Hard": 2.0, "Realistic": 20.0}


def difficulty_radius(base_radius, scale, difficulty):
    pass
    r = float(base_radius)
    v = scale.get(difficulty) if isinstance(scale, dict) else None
    if isinstance(v, (int, float)) and v > 0:
        return r * float(v)
    return r * _DEFAULT_RADIUS_SCALE.get(difficulty, 1.0)


_DEFAULT_ATMO_SCALE = {"Normal": 1.0, "Hard": 5.0 / 3.0, "Realistic": 10.0 / 3.0}


def atmosphere_scale(difficulty, physics_scale=None, visuals_scale=None):
    pass
    for src in (physics_scale, visuals_scale):
        v = src.get(difficulty) if isinstance(src, dict) else None
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    return _DEFAULT_ATMO_SCALE.get(difficulty, 1.0)


def scale_dict(text):
    pass
    try:
        d = json.loads(text or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


SHOCK_RHO = 1e-4
_DEFAULT_CURVE_SCALE = {"Normal": 1.0, "Hard": 1.5, "Realistic": 3.0}


def curve_scale(difficulty, curve_scale_json=None):
    pass
    v = curve_scale_json.get(difficulty) if isinstance(curve_scale_json, dict) else None
    if isinstance(v, (int, float)) and v > 0:
        return float(v)
    return _DEFAULT_CURVE_SCALE.get(difficulty, 1.0)


def atmosphere_density(h, density, curve, height):
    pass
    if h >= height:
        return 0.0
    c = float(curve)
    return float(density) * (math.exp(-c * float(h) / float(height)) - math.exp(-c))


def altitude_for_density(rho, density, curve, height):
    pass
    d, c = float(density), float(curve)
    if rho <= 0 or c <= 0:
        return None
    x = rho / d + math.exp(-c)
    if x >= 1.0:
        return None
    return -float(height) / c * math.log(x)


def load_heightmap(name):
    pass
    key = str(name).strip()
    stem = key
    for ext in (".txt", ".png", ".jpg", ".jpeg"):
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    if key in _LUT_CACHE:
        return _LUT_CACHE[key]
    pts = None
    for d in (_HEIGHTMAPS_DIR, _SHAPE_LUTS_DIR):
        try:
            with open(os.path.join(d, stem + ".txt"), encoding="utf-8") as f:
                pts = json.load(f).get("points")
        except Exception:
            pts = None
        if isinstance(pts, list) and pts:
            break
    if not isinstance(pts, list) or not pts:
        _LUT_CACHE[key] = None
        return None
    try:
        vals = [float(v) for v in pts]
    except (TypeError, ValueError):
        _LUT_CACHE[key] = None
        return None
    out = (vals, sum(vals) / len(vals))
    _LUT_CACHE[key] = out
    return out


def sample_lut(pts, u):
    pass
    n = len(pts)
    if n < 2:
        return pts[0] if pts else 0.0
    x = (u % 1.0) * (n - 1)
    i0 = int(x) % (n - 1)
    frac = x % 1.0
    a = pts[i0]
    b = pts[i0 + 1] if i0 + 1 < n else pts[n - 1]
    return a + (b - a) * frac


_DSL_FUNCS = ("AddHeightMap", "Add", "Multiply", "ApplyCurve", "ClampMinMax")
_STMT_RE = re.compile(r"^\s*(\w+)\s*=\s*(\w+)\s*\((.*)\)\s*$")


def _split_args(text):
    pass
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [a.strip() for a in out]


def parse_formula_stmt(line):
    pass
    m = _STMT_RE.match(str(line))
    if not m:
        return None
    var, func, argtxt = m.group(1), m.group(2), m.group(3)
    if func not in _DSL_FUNCS:
        return None
    return var, func, (_split_args(argtxt) if argtxt.strip() else [])


def _num_or(token, default):
    try:
        return float(str(token).strip())
    except (TypeError, ValueError):
        return default


def _apply_curve_pts(v, curve_pts):
    pass
    return sample_lut(curve_pts, v)


def parse_formula_line(line):
    m = re.match(r'\s*(\w+)\s*=\s*AddHeightMap\((.*)\)\s*$', line)
    if not m:
        return None
    var = m.group(1)
    args = [a.strip() for a in m.group(2).split(",")]
    noise = args[0] if args else "Perlin"
    size = args[1] if len(args) > 1 else "100"
    amp = args[2] if len(args) > 2 else "5"
    curve = args[3] if len(args) > 3 else "null"
    mask = args[4] if len(args) > 4 else "null"
    return var, noise, size, amp, curve, mask


def _value_noise2(x, y, seed):
    xi = math.floor(x); yi = math.floor(y)
    xf = x - xi; yf = y - yi
    def hh(ix, iy):
        nn = (ix * 374761393 + iy * 2246822519 + seed * 668265263) & 0xFFFFFFFF
        nn = ((nn ^ (nn >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((nn ^ (nn >> 16)) & 0xFFFF) / 65535.0
    u = xf * xf * (3 - 2 * xf); v = yf * yf * (3 - 2 * yf)
    a = hh(xi, yi); b = hh(xi + 1, yi); c = hh(xi, yi + 1); d = hh(xi + 1, yi + 1)
    return ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v) * 2 - 1


def _fbm2(x, y, seed, octaves=3):
    total = 0.0; amp = 1.0; norm = 0.0; fx, fy = x, y
    for o in range(octaves):
        total += amp * _value_noise2(fx, fy, seed + o * 57)
        norm += amp
        amp *= 0.5; fx *= 2.0; fy *= 2.0
    return total / norm if norm else 0.0


def _fallback_layer_value(noise, amp, reps, theta, seed):
    pass
    nx = math.cos(theta); ny = math.sin(theta)
    nl = noise.lower()
    if "ridge" in nl or "cliff" in nl or "chasma" in nl:
        return amp * (1.0 - abs(_fbm2(nx * reps, ny * reps, seed)))
    if "canyon" in nl:
        return -amp * (1.0 - abs(_fbm2(nx * reps, ny * reps, seed)))
    return amp * _fbm2(nx * reps, ny * reps, seed)


_STEEP_CACHE = {}


def lut_steepness(name):
    pass
    if name in _STEEP_CACHE:
        return _STEEP_CACHE[name]
    data = load_heightmap(name)
    v = data[0] if data else None
    out = None
    if v and len(v) > 1:
        d = max(abs(v[i + 1] - v[i]) for i in range(len(v) - 1))
        out = max(d, abs(v[0] - v[-1])) * len(v)
    _STEEP_CACHE[name] = out
    return out


def layer_slope(lut, tile, amp):
    pass
    s1 = lut_steepness(lut)
    tile = abs(float(tile))
    return abs(float(amp)) * s1 / tile if (s1 and tile > 0) else 0.0


def formula_slope_report(formula_text):
    pass
    stmts = [st for st in (parse_formula_stmt(ln) for ln in str(formula_text).split("\n")) if st]
    out_var = stmts[-1][0] if stmts else "OUTPUT"
    first = True
    rep = {"shape": 0.0, "detail_max": 0.0, "worst_line": ""}
    for var, func, args in stmts:
        if func != "AddHeightMap" or len(args) < 3:
            continue
        sl = layer_slope(args[0], _num_or(args[1], 0.0), _num_or(args[2], 0.0))
        if first and var == out_var:
            rep["shape"] = sl
            first = False
        elif sl > rep["detail_max"]:
            rep["detail_max"] = sl
            rep["worst_line"] = f"{var} = {func}({', '.join(args)})"
    return rep


def compute_profile_from_formula(formula_text, n=720, radius=None, start_deg=0.0, span_deg=360.0,
                                 return_var=None):
    pass
    n = max(8, int(n))
    r = float(radius) if radius and float(radius) > 0 else 1.0
    circ = 2 * math.pi * r
    _start = float(start_deg) / 360.0
    _du = float(span_deg) / 360.0 / n
    variables = {}
    last_var = None
    for ln in str(formula_text).split("\n"):
        st = parse_formula_stmt(ln)
        if not st:
            continue
        var, func, args = st
        acc = variables.setdefault(var, [0.0] * n)

        if func == "Add":
            x = _num_or(args[0] if args else None, 0.0)
            for i in range(n):
                acc[i] += x

        elif func == "Multiply":
            x = _num_or(args[0] if args else None, 1.0)
            for i in range(n):
                acc[i] *= x

        elif func == "ApplyCurve":
            c = load_heightmap(args[0]) if args else None
            if c is not None:
                for i in range(n):
                    acc[i] = sample_lut(c[0], acc[i])

        elif func == "ClampMinMax":
            lo = _num_or(args[0] if args else None, 0.0)
            hi = _num_or(args[1] if len(args) > 1 else None, 1.0)
            for i in range(n):
                acc[i] = max(lo, min(hi, acc[i]))

        elif func == "AddHeightMap":
            noise = args[0] if args else "Perlin"
            size_f = abs(_num_or(args[1] if len(args) > 1 else None, 0.0))
            amp_f = _num_or(args[2] if len(args) > 2 else None, 0.0)
            curve = args[3] if len(args) > 3 else "null"
            mask = args[4] if len(args) > 4 else "null"
            if size_f <= 0:
                continue
            lut = load_heightmap(noise)
            curve_pts = None
            if curve and curve.lower() not in ("null", ""):
                c = load_heightmap(curve)
                if c is not None:
                    curve_pts = c[0]
            base = None
            if mask and mask.lower() != "null":
                src = variables.get(mask)
                if src is not None:
                    base = src if src is not acc else list(acc)
            reps = circ / size_f
            seed = 1000 + len(variables) * 131
            for i in range(n):
                u = _start + _du * i
                theta = u * 2 * math.pi
                if lut is not None:
                    pts, _mean = lut
                    v = sample_lut(pts, u * reps)
                    if curve_pts is not None:
                        v = _apply_curve_pts(v, curve_pts)
                    v *= amp_f
                else:
                    v = _fallback_layer_value(
                        noise, amp_f, max(1.0, min(200.0, reps)), theta, seed)
                if base is not None:
                    v *= base[i]
                acc[i] += v
        last_var = var
    return list(variables.get(return_var or last_var, [0.0] * n))
