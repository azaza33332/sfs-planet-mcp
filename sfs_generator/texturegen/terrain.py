pass
import json
import math
import os
import re

import numpy as np

HM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "heightmaps")

GENERIC_LUTS = {
    "Perlin", "Noise", "Craters", "PanRidge",
    "Moon_Plains", "Mars_Plains", "Venus_Plains", "Mercury_Plains",
    "Curve1", "Curve2", "Curve3", "Curve4", "Curve5", "Curve6", "Curve7", "Curve8", "Pow", "Pow3",
    "Iapetus", "Miranda",
}
CONST_LUTS = ("Iapetus", "Miranda")
NOISE_LUTS = ("Perlin", "Noise", "Craters", "PanRidge")
MASK_LUTS = ("Moon_Plains", "Mars_Plains", "Venus_Plains", "Mercury_Plains")
CURVE_LUTS = ("Curve1", "Curve2", "Curve3", "Curve4", "Curve5", "Curve6", "Curve7", "Curve8", "Pow", "Pow3")

_CACHE = {}
_STEEP = {}


def lut(name):
    if name not in _CACHE:
        if name not in GENERIC_LUTS:
            raise ValueError(f"只允许自带通用 LUT：{name}")
        with open(os.path.join(HM_DIR, name + ".txt"), encoding="utf-8") as f:
            _CACHE[name] = np.array([float(v) for v in json.load(f)["points"]], dtype=np.float64)
    return _CACHE[name]


def steepness(name):
    pass
    if name not in _STEEP:
        p = lut(name)
        d = np.abs(np.diff(p))
        _STEEP[name] = float(max(d.max(), abs(p[0] - p[-1])) * len(p))
    return _STEEP[name]


def evaluate_lut(name, x):
    pass
    p = lut(name)
    n = len(p)
    xx = np.asarray(x, dtype=np.float64) * (n - 1)
    fl = np.floor(xx)
    i0 = fl.astype(np.int64) % (n - 1)
    frac = xx - fl
    return p[i0] * (1.0 - frac) + p[i0 + 1] * frac


def HM(var, name, k, amp, curve=None, mask=None):
    return ("hm", var, name, int(k), amp, curve, mask)


def ADD(var, x):
    return ("add", var, float(x))


def MUL(var, x):
    return ("mul", var, float(x))


def CURVE(var, name):
    return ("curve", var, name)


def CLAMP(var, lo, hi):
    return ("clamp", var, float(lo), float(hi))


def _amp(a, s):
    return float(a(s) if callable(a) else a)


def lines(recipe, radius):
    pass
    C = 2.0 * math.pi * float(radius)
    out = []
    for op in recipe:
        kind = op[0]
        if kind == "hm":
            _, var, name, k, amp, curve, mask = op
            if k < 1:
                raise ValueError("圈数 k 必须是正整数")
            if name not in NOISE_LUTS and name not in MASK_LUTS and name not in CONST_LUTS:
                raise ValueError(f"高度图只能是通用噪声表/区域掩码/常量表：{name}")
            if curve is not None and curve not in CURVE_LUTS:
                raise ValueError(f"曲线不认识：{curve}")
            a = _amp(amp, 1.0)
            parts = [name, f"{C / k:.6f}", f"{a:.6g}"]
            if curve is not None or mask is not None:
                parts.append(curve or "null")
            if mask is not None:
                parts.append(mask)
            out.append(f"{var} = AddHeightMap({', '.join(parts)})")
        elif kind == "add":
            out.append(f"{op[1]} = Add({op[2]:.6g})")
        elif kind == "mul":
            out.append(f"{op[1]} = Multiply({op[2]:.6g})")
        elif kind == "curve":
            out.append(f"{op[1]} = ApplyCurve({op[2]})")
        elif kind == "clamp":
            out.append(f"{op[1]} = ClampMinMax({op[2]:.6g}, {op[3]:.6g})")
        else:
            raise ValueError(f"未知配方操作：{kind}")
    return out


def scaled(recipe, s):
    pass
    out = []
    for op in recipe:
        if op[0] == "hm":
            out.append(op[:4] + (_amp(op[4], s),) + op[5:])
        else:
            out.append(op)
    return out


def parse(text_lines):
    out = []
    for raw in text_lines:
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        m = re.match(r"^(\w+)\s*=\s*(\w+)\((.*)\)\s*$", line)
        if not m:
            raise ValueError(f"公式行无法解析：{line!r}")
        var, func, argtxt = m.group(1), m.group(2), m.group(3)
        depth, cur, args = 0, "", []
        for ch in argtxt:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            if ch == "," and depth == 0:
                args.append(cur.strip())
                cur = ""
            else:
                cur += ch
        if argtxt.strip():
            args.append(cur.strip())
        out.append((var, func, args))
    return out


def _num(tok):
    tok = tok.strip()
    if tok in ("", "null", "None"):
        return None
    return float(tok)


def run_lines(text_lines, radius, n):
    pass
    C = 2.0 * math.pi * float(radius)
    u = np.arange(n, dtype=np.float64) / n
    vars_ = {}
    for var, func, args in parse(text_lines):
        cur = vars_.setdefault(var, np.zeros(n, dtype=np.float64))
        if func == "AddHeightMap":
            if len(args) < 3:
                raise ValueError(f"AddHeightMap 至少 3 个参数：{args}")
            if args[0] not in NOISE_LUTS and args[0] not in MASK_LUTS and args[0] not in CONST_LUTS:
                raise ValueError(f"高度图只能是通用噪声表/区域掩码/常量表：{args[0]}")
            reps = C / float(_num(args[1]))
            v = evaluate_lut(args[0], u * reps)
            if len(args) > 3 and args[3] not in ("", "null", "None"):
                if args[3] not in CURVE_LUTS:
                    raise ValueError(f"曲线不认识：{args[3]}")
                v = evaluate_lut(args[3], v)
            layer = v * float(_num(args[2]))
            if len(args) > 4 and args[4] not in ("", "null", "None"):
                if args[4] not in vars_:
                    raise ValueError(f"掩码变量 {args[4]} 必须先于本行定义")
                layer = layer * vars_[args[4]]
            cur += layer
        elif func == "Add":
            cur += float(_num(args[0]))
        elif func == "Multiply":
            cur *= float(_num(args[0]))
        elif func == "ApplyCurve":
            cur[:] = evaluate_lut(args[0], cur)
        elif func == "ClampMinMax":
            cur[:] = np.clip(cur, float(_num(args[0])), float(_num(args[1])))
        else:
            raise ValueError(f"游戏不认识的函数：{func}")
    return vars_.get("OUTPUT", np.zeros(n)), vars_


def run_recipe(recipe, radius, n):
    pass
    return run_lines(lines(recipe, radius), radius, n)


def slope_report(recipe, radius):
    pass
    C = 2.0 * math.pi * float(radius)
    ops = [op for op in recipe if op[0] == "hm"]
    shape, detail, worst, detail_amp = 0.0, 0.0, "", 0.0
    first = True
    for op in ops:
        _, var, name, k, amp, curve, mask = op
        a = abs(_amp(amp, 1.0))
        sl = a * steepness(name) * k / C
        if first and var == "OUTPUT":
            shape = sl
            first = False
        else:
            detail_amp += a
            if sl > detail:
                detail, worst = sl, f"{var} {name} k={k} amp={a:g}"
    return shape, detail, worst, detail_amp / float(radius)


def wrap_circumference(radius):
    return 2.0 * math.pi * float(radius)
