pass

import glob
import json
import math
import os

from .library import library_dir

MAJOR_KM = 1000.0
ALPHA_SMALL = 0.75
LEVELS_DRAWN = 2


def _read_body(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
    if not isinstance(data, dict) or "BASE_DATA" not in data:
        return None
    base = data.get("BASE_DATA") or {}
    orbit = data.get("ORBIT_DATA") or {}
    return {
        "name": os.path.splitext(os.path.basename(path))[0],
        "path": path,
        "radius": float(base.get("radius") or 0.0),
        "mapColor": base.get("mapColor") or {"r": 1, "g": 1, "b": 1, "a": 1},
        "parent": (str(orbit.get("parent")).strip() or None) if orbit else None,
        "a": float(orbit.get("semiMajorAxis") or 0.0),
        "e": float(orbit.get("eccentricity") or 0.0),
        "w": math.radians(float(orbit.get("argumentOfPeriapsis") or 0.0)),
    }


def scan_systems(base=None):
    pass
    d = library_dir(base)
    out = []
    for fn in sorted(os.listdir(d)):
        path = os.path.join(d, fn)
        if os.path.isdir(path):
            files = sorted(glob.glob(os.path.join(path, "Planet Data", "*.txt"))) or \
                sorted(glob.glob(os.path.join(path, "*.json")))
            if files:
                out.append({"kind": "pack", "name": fn, "files": files})
        elif fn.lower().endswith(".json") and not fn.startswith("_"):
            out.append({"kind": "loose", "name": "（散落文件）", "files": [path]})
    merged = None
    for s in list(out):
        if s["kind"] == "loose":
            if merged is None:
                merged = {"kind": "loose", "name": "（散落文件）", "files": []}
                out.append(merged)
            merged["files"].extend(s["files"])
            if s is not merged:
                out.remove(s)
    for s in out:
        s["bodies"] = [b for b in (_read_body(p) for p in s["files"]) if b]
    return out


def project_root_names(base=None):
    pass
    roots = set()
    for s in scan_systems(base):
        for b in s["bodies"]:
            if not b["parent"]:
                roots.add(b["name"])
    return roots


def build_tree(bodies, known_stars=(), major_km=MAJOR_KM):
    pass
    by_name = {b["name"]: b for b in bodies}
    errors, virtual, skipped = [], {}, []
    children = {}
    for b in bodies:
        children.setdefault(b["parent"], []).append(b)

    def is_star_name(name):
        if name in known_stars:
            return True
        kids = children.get(name, [])
        return any(k["radius"] >= major_km * 1000.0 for k in kids)

    roots, drawn = {}, {}

    def walk(node, level, root, missing_parent=None):
        if level > LEVELS_DRAWN:
            skipped.append(node["name"])
            return
        entry = dict(node)
        entry["level"] = level
        entry["root"] = root
        if missing_parent:
            entry["missing_parent"] = missing_parent
        drawn[node["name"]] = entry
        for k in children.get(node["name"], []):
            walk(k, level + 1, root, missing_parent)

    for b in sorted(bodies, key=lambda x: x["name"]):
        if b["parent"] is None:
            roots[b["name"]] = dict(b, level=1, virtual=False)
            walk(b, 1, b["name"])
            continue
        if b["parent"] in by_name:
            continue
        if is_star_name(b["parent"]):
            vname = b["parent"]
            if vname not in roots:
                roots[vname] = {"name": vname, "level": 1, "virtual": True, "radius": 0.0,
                                "mapColor": {"r": 1, "g": 0.95, "b": 0.7, "a": 1},
                                "parent": None, "a": 0.0, "e": 0.0, "w": 0.0, "path": None}
            walk(b, 2, vname, missing_parent=vname)
        else:
            errors.append(f"{b['name']}：父天体 {b['parent']} 不在本系统内（判为行星），"
                          f"已从图中移除")
            for k in children.get(b["name"], []):
                skipped.append(k["name"])
    return roots, drawn, skipped, virtual, errors


def system_stats(bodies):
    pass
    by_name = {b["name"]: b for b in bodies}
    levels = {}

    def lvl(n, seen=()):
        if n in levels:
            return levels[n]
        par = by_name[n]["parent"]
        v = 1 if not par or par not in by_name else lvl(par, seen + (n,)) + 1
        levels[n] = v
        return v

    for b in bodies:
        lvl(b["name"])
    dist = {}
    for v in levels.values():
        dist[v] = dist.get(v, 0) + 1
    return {"count": len(bodies), "levels": dist,
            "roots": sorted(b["name"] for b in bodies if not b["parent"])}


def _draw_panel(draw, txt, root, kids, cx, cy, rad, w, major_km, panel_left, panel_bottom, pw):
    pass
    placed = []

    def put_label(text, x, y, fill):
        plain = text if _load_font(12)[1] else text.encode("ascii", "replace").decode()
        bb = draw.textbbox((0, 0), plain, font=_load_font(12)[0])
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        cand = [(6, -th / 2), (6, -th - 4), (-tw - 6, -th / 2), (6, 3), (-tw - 6, -th - 4)]
        cand += [(6 * (1 + i // 8), (16 + 10 * (i % 8)) * (1 if i % 2 else -1)) for i in range(32)]
        for dx, dy in cand:
            lx, ly = x + dx, y + dy
            box = (lx - 2, ly - 1, lx + tw + 2, ly + th + 1)
            if box[2] > w - 2 or box[0] < 0:
                continue
            if any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3])
                   for b in placed):
                continue
            placed.append(box)
            txt(text, lx, ly, fill)
            return
        placed.append((x + 6, y - th, x + 6 + tw, y + 1))
        txt(text, x + 6, y - th / 2, fill)

    tag = f"{root['name']}（虚拟恒星：本系统未定义）" if root.get("virtual") else root["name"]
    c0 = _rgb(root.get("mapColor") or {"r": 1, "g": 1, "b": 1})

    if not kids:
        ccx = panel_left + pw / 2
        draw.ellipse([ccx - 9, cy - 9, ccx + 9, cy + 9],
                     fill=(int(c0[0] * 255), int(c0[1] * 255), int(c0[2] * 255), 255),
                     outline=(255, 255, 255, 255))
        put_label(tag, ccx + 4, cy, (255, 236, 180) if root.get("virtual") else (240, 240, 250))
        txt("no orbiting bodies in this system", panel_left + 12, panel_bottom - 14, (130, 138, 160))
        return

    r_min = max(root.get("radius") or 0.0, 1.0)
    r_max = max([k["a"] * (1 + k["e"]) for k in kids if k["a"] > 0] + [r_min * 10]) * 1.12
    span = max(math.log10(r_max) - math.log10(r_min), 1e-9)

    def r_px(dist):
        return rad * (math.log10(max(dist, r_min)) - math.log10(r_min)) / span

    k = math.ceil(math.log10(r_min))
    while k <= math.log10(r_max):
        rr = r_px(10 ** k)
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(46, 52, 74), width=1)
        txt(f"1e{k:g}m".replace("e+", "e"), cx + rr * 0.7071 + 3, cy - rr * 0.7071 - 11,
            (96, 104, 132))
        k += 1

    for b in kids:
        if b["a"] <= 0:
            continue
        a, e, w0 = b["a"], min(max(b["e"], 0.0), 0.95), b["w"]
        pts = [(cx + r_px(a * (1 - e * e) / (1 + e * math.cos(t / 180 * math.pi - w0)))
                * math.cos(t / 180 * math.pi),
                cy - r_px(a * (1 - e * e) / (1 + e * math.cos(t / 180 * math.pi - w0)))
                * math.sin(t / 180 * math.pi)) for t in range(181)]
        big = b["radius"] >= major_km * 1000.0
        alpha = 255 if big else int(255 * ALPHA_SMALL)
        draw.line(pts, fill=(120, 150, 210, 150 if big else 90), width=1)
        rr = r_px(a * (1 - e))
        x, y = cx + rr * math.cos(w0), cy - rr * math.sin(w0)
        size = 3.0 + 3.4 * max(0.0, math.log10(max(b["radius"], 1e3) / 1e3))
        rgb = _rgb(b["mapColor"])
        draw.ellipse([x - size, y - size, x + size, y + size],
                     fill=(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), alpha),
                     outline=(255, 255, 255, alpha))
        put_label(f"{b['name']} ({real_radius_km(b):,.0f}km)" if big else b["name"],
                  x + size, y + size / 2, (225, 228, 240, alpha))

    draw.ellipse([cx - 7, cy - 7, cx + 7, cy + 7],
                 fill=(int(c0[0] * 255), int(c0[1] * 255), int(c0[2] * 255), 255),
                 outline=(255, 255, 255, 255))
    put_label(tag, cx + 9, cy + 9, (255, 236, 180) if root.get("virtual") else (240, 240, 250))


def real_radius_km(body):
    pass
    try:
        from .preview import difficulty_radius
        return difficulty_radius(body.get("radius") or 0.0,
                                 body.get("rscale") or {}, "Realistic") / 1000.0
    except Exception:
        return (body.get("radius") or 0.0) * 20 / 1000.0


def _rgb(color):
    def ch(k, d):
        try:
            return max(0.0, min(2.0, float(color.get(k, d))))
        except (TypeError, ValueError):
            return d
    return ch("r", 1.0), ch("g", 1.0), ch("b", 1.0)


_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhl.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
)
_FONT_CACHE = {}


def _load_font(size=11):
    pass
    from PIL import ImageFont
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    font, cjk = None, False
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                font = ImageFont.truetype(path, size)
                cjk = True
                break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[size] = (font, cjk)
    return _FONT_CACHE[size]


def render_system_map(system, data=None, base=None, width=1100, major_km=MAJOR_KM,
                       verbose=False):
    pass
    try:
        from PIL import Image, ImageDraw
    except ImportError as e:
        raise ImportError("星系总览图需要 Pillow：pip install pillow") from e

    if data:
        bodies = [b for b in (_read_body_dict(d) for d in data) if b]
        sys_name, kind = "（直接传入）", "given"
    else:
        systems = scan_systems(base)
        match = [s for s in systems if s["name"] == system] or \
            [s for s in systems if s["kind"] == "pack" and system and system in s["name"]]
        if not match:
            names = [s["name"] for s in systems] or ["（星球输出为空）"]
            raise ValueError(
                f"找不到星系 '{system}'（参数 system）。\n"
                f"怎么改: 用「星球输出/」里的星系名或包文件夹名：{names}\n"
                f'例: render_system_map(system="{names[0]}")')
        bodies = match[0]["bodies"]
        sys_name, kind = match[0]["name"], match[0]["kind"]
    if not bodies:
        raise ValueError(f"星系 '{sys_name}' 里没有可读的星球配置（*.txt / *.json）")

    roots, drawn, skipped, _virtual, errors = build_tree(bodies, project_root_names(base), major_km)
    if not roots:
        raise ValueError(f"星系 '{sys_name}' 里没有任何根天体（都有父天体但父天体缺失）")

    panels = [roots[n] for n in sorted(roots)]
    for r in panels:
        r["kids"] = [drawn[k] for k in sorted(drawn) if drawn[k]["root"] == r["name"]]
    w = max(420, int(width))
    n_panels = len(panels)
    cols = 1 if n_panels <= 1 or w < 900 else min(2, n_panels)
    rows = math.ceil(n_panels / cols)
    panel_h = max(260, int(w / cols * 0.92))
    h = panel_h * rows + 84 + max(0, len(errors)) * 16
    img = Image.new("RGB", (w, h), (8, 10, 22))
    draw = ImageDraw.Draw(img, "RGBA")
    font, has_cjk = _load_font(13)
    font_s, _ = _load_font(12)

    def txt(s, x, y, fill):
        pass
        if not has_cjk:
            s = s.encode("ascii", "replace").decode("ascii")
        draw.text((x, y), s, fill=fill, font=font_s)

    for pi, root in enumerate(panels):
        pcol, row = pi % cols, pi // cols
        pw = w / cols
        top = row * panel_h + 40
        bot = top + panel_h - 24
        cx, cy = pcol * pw + pw * 0.44, (top + bot) / 2
        rad = min(pw * 0.40, (bot - top) / 2) - 6
        _draw_panel(draw, txt, root, root["kids"], cx, cy, rad, w, major_km, pcol * pw, bot, pw)

    txt(f"system map: {sys_name}   bodies={len(bodies)}  drawn={len(drawn)}"
        f"  skipped(level>{LEVELS_DRAWN})={len(skipped)}"
        f"  virtual_roots={sum(1 for r in panels if r.get('virtual'))}", 10, 8, (230, 234, 246))
    txt("radial = log10(distance from root), orbit = real a/e/omega, dot at perihelion;"
        f" filled = R>={major_km:g}km (real radius), {int(ALPHA_SMALL*100)}% opacity = smaller",
        10, 22, (150, 158, 180))
    y = h - 40
    if errors:
        for msg in errors[:6]:
            txt("ERROR " + msg, 10, y, (255, 140, 120))
            y += 14
    else:
        txt("no missing-parent errors", 10, y, (140, 200, 150))

    import io
    buf = io.BytesIO()
    img.save(buf, "PNG")
    info = {
        "system": sys_name, "kind": kind,
        "bodies_total": len(bodies),
        "drawn": sorted(drawn),
        "roots": [{"name": r["name"], "virtual": bool(r.get("virtual"))} for r in panels],
        "skipped_lower_levels": (sorted(skipped) if verbose else
                                 {"count": len(skipped), "sample": sorted(skipped)[:5],
                                  "note": "链上第三级及更深不画；要全量名单用 verbose=true"}),
        "errors": errors,
        "rules": {
            "levels_drawn": LEVELS_DRAWN,
            "alpha_small": ALPHA_SMALL,
            "major_km": major_km,
            "radial_axis": "log10（线性轴内行星会挤成一点）",
            "body_position": "画在各天体近日点方向 ω（看得见椭圆朝向）",
        },
        "size": [w, h],
        "data_freshness": _freshness(bodies),
    }
    return buf.getvalue(), info


def _freshness(bodies):
    pass
    import datetime
    stamps = []
    for b in bodies:
        if b.get("path") and os.path.exists(b["path"]):
            stamps.append(os.path.getmtime(b["path"]))
    if not stamps:
        return {}
    def fmt(t):
        return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
    return {"oldest": fmt(min(stamps)), "newest": fmt(max(stamps)), "files": len(stamps)}


def _read_body_dict(d):
    pass
    if not isinstance(d, dict) or "BASE_DATA" not in d:
        return None
    tmp = dict(d)
    tmp.setdefault("_name", (d.get("BASE_DATA") or {}).get("name"))
    base = d.get("BASE_DATA") or {}
    orbit = d.get("ORBIT_DATA") or {}
    return {
        "name": tmp.get("_name") or "?",
        "path": None,
        "radius": float(base.get("radius") or 0.0),
        "mapColor": base.get("mapColor") or {"r": 1, "g": 1, "b": 1, "a": 1},
        "parent": (str(orbit.get("parent")).strip() or None) if orbit else None,
        "a": float(orbit.get("semiMajorAxis") or 0.0),
        "e": float(orbit.get("eccentricity") or 0.0),
        "w": math.radians(float(orbit.get("argumentOfPeriapsis") or 0.0)),
    }
