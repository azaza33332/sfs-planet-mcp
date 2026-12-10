pass
import json
import os
import re

from . import builders, library, validation
from .state import DictState

MAX_BODIES = 2000
G_SI = 6.674e-11
R_GAS = 8.314

ATM_REAL_DEPTH = {"Earth": 100000.0}
_ATM_DIFFICULTY_TOP = 10.0 / 3.0

_LUT_EXT = (".txt", ".png", ".jpg", ".jpeg")
_SHAPE_LUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape_luts")
_GAME_LUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heightmaps")


def _lut_stem(name):
    pass
    low = name.lower()
    for ext in _LUT_EXT:
        if low.endswith(ext):
            return name[: -len(ext)], name[-len(ext):].lower()
    return name, ""


def _resolve_lut_ref(name, dest=""):
    stem, ext = _lut_stem(name)
    if ext:
        return name
    if os.path.exists(os.path.join(_GAME_LUT_DIR, stem + ".txt")):
        return name
    for e in _LUT_EXT:
        if os.path.exists(os.path.join(_SHAPE_LUT_DIR, stem + e)):
            return stem + e
        if dest and os.path.exists(os.path.join(dest, "Heightmap Data", stem + e)):
            return stem + e
    return name


def normalize_heightmap_refs(text, dest=""):
    pass
    def repl(m):
        return m.group(1) + _resolve_lut_ref(m.group(2), dest)
    return re.sub(r"(AddHeightMap\(\s*)([A-Za-z0-9_.]+)", repl, text)


def num(x, nd=6):
    pass
    v = round(float(x), nd)
    return int(v) if v == int(v) and abs(v) < 1e15 else v


def compute_atm(p, t_k, m_kgmol, g, real_height=None):
    pass
    rho = p * m_kgmol / (R_GAS * t_k)
    hs = R_GAS * t_k / (m_kgmol * g)
    real = real_height if real_height else hs * 10.0
    return {"height": num(real / _ATM_DIFFICULTY_TOP, 3),
            "density": f"{rho / 245.0:.8f}", "curve": "10.0"}


def sphere_of_influence(a_config, mass, parent_mass, mult):
    pass
    return a_config * (mass / parent_mass) ** 0.4 * mult


def soi_multiplier(need, a_cfg, mass, parent_mass, cap=8.0):
    pass
    soi1 = sphere_of_influence(a_cfg, mass, parent_mass, 1.0)
    if soi1 <= 0 or soi1 >= need:
        return 1.0
    return min(cap, round(need / soi1 * 1.05 + 0.5, 2))


def _body_gravity(b):
    pass
    return b["g"] if b.get("g") is not None else 4.1914e-4 * b["R"]


def body_mass(b):
    pass
    g = _body_gravity(b)
    r_cfg = b["R"] * 1000.0 / (b.get("tier") or 20)
    return g * r_cfg * r_cfg / G_SI


def prepare_rows(bodies, build_state, progress=None):
    pass
    if len(bodies) > MAX_BODIES:
        raise ValueError(f"天体表太大（{len(bodies)} > {MAX_BODIES}）：先分批，别一次出包")
    by_name = {b["name"]: b for b in bodies}
    masses = {b["name"]: body_mass(b) for b in bodies}
    mults = {}
    for b in bodies:
        nm, parent = b.get("name"), b.get("parent")
        if not nm or not parent or parent not in masses:
            continue
        g = _body_gravity(b)
        r_cfg = b["R"] * 1000.0 / (b.get("tier") or 20)
        a_cfg = (b.get("a") or 0) * 1000.0 / 20.0
        atm_h = 0.0
        if b.get("atm"):
            atm_h = compute_atm(*b["atm"], g, ATM_REAL_DEPTH.get(nm))["height"]
        need = max(r_cfg * 1.35, atm_h * 1.1)
        mults[nm] = soi_multiplier(need, a_cfg, masses[nm], masses[parent])
    rows, problems, warn_total = [], [], 0
    for i, b in enumerate(bodies, 1):
        name = b["name"]
        if not name or not str(name).strip():
            problems.append("有一颗天体没有名字（会把配置写成 .txt）")
            continue
        try:
            st = build_state(b)
            stray = builders.unknown_state_keys(DictState(st))
            if stray:
                problems.append(f"{name}: 状态里有不存在的键 {stray}")
            built = builders.build_json(DictState(st))
            errs, warns = validation.validate(built)
            real_errs = [e for e in errs if "NaN" not in e]
            if real_errs:
                problems.append(f"{name}: {real_errs}")
            warn_total += len(warns)
            a_cfg = (b.get("a") or 0) * 1000.0 / 20.0
            parent = b.get("parent")
            if parent and parent not in by_name:
                problems.append(f"{name}: 母天体 {parent} 不在本表里（游戏里会找不到）")
            elif parent:
                mult = mults.get(name, 1.0)
                if mult > 1.0:
                    st["ORBIT_DATA.multiplierSOI"] = str(mult)
                    built = builders.build_json(DictState(st))
                pb = by_name[parent]
                p_mass = masses[parent]
                if pb.get("parent") is None:
                    p_soi = float("inf")
                else:
                    p_soi = sphere_of_influence(pb["a"] * 1000.0 / 20.0, p_mass,
                                                masses[pb["parent"]],
                                                mults.get(parent, 1.0))
                apo = a_cfg * (1 + (b.get("e") or 0.0))
                if apo > p_soi * 0.95:
                    problems.append(f"{name}: 远拱点 {apo:,.0f} 超出母 SOI {p_soi:,.0f}"
                                    f"（母={parent}）")
            rows.append((name, builders.dumps_strict(built, indent=1),
                         {"cn": b.get("cn"), "parent": parent, "rendered": built}))
        except Exception as exc:
            problems.append(f"{name}: 生成失败 {type(exc).__name__}: {exc}")
        if progress and (i % 100 == 0 or i == len(bodies)):
            progress(f"  构建 {i}/{len(bodies)}")
    return rows, problems, warn_total


def pack_dir(folder):
    pass
    folder = library._safe_name(folder)
    out = os.path.join(library.library_dir(), folder)
    if not library.is_under_project_root(out):
        raise ValueError("星球包只能写在项目根目录「星球输出/」下")
    return out


def prune_stale(out, keep_names, delete=False):
    pass
    data_dir = os.path.join(out, "Planet Data")
    if not os.path.isdir(data_dir):
        return []
    keep = {n + ".txt" for n in keep_names}
    stale = sorted(f for f in os.listdir(data_dir) if f.endswith(".txt") and f not in keep)
    if delete:
        for f in stale:
            os.remove(os.path.join(data_dir, f))
    return stale


def write_rows(out, rows, progress=None):
    pass
    data_dir = os.path.join(out, "Planet Data")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(os.path.join(out, "Texture Data"), exist_ok=True)
    os.makedirs(os.path.join(out, "Heightmap Data"), exist_ok=True)
    written = []
    for i, (name, text, _meta) in enumerate(rows, 1):
        safe = library._safe_name(name)
        path = os.path.join(data_dir, safe + ".txt")
        if not library.is_under_project_root(path):
            raise ValueError(f"拒绝写出项目根之外的路径：{path}")
        with open(path, "w", encoding="utf-8") as f:
            f.write(normalize_heightmap_refs(text, out))
        written.append(path)
        if progress and (i % 100 == 0 or i == len(rows)):
            progress(f"  写出 {i}/{len(rows)}")
    return written


def _num(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def surface_height(data, angle_deg):
    pass
    tfd = (data.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties") or {}
    lines = tfd.get("Normal") or next((v for v in tfd.values() if v), None) or []
    if not lines:
        return 0.0
    radius = _num((data.get("BASE_DATA") or {}).get("radius"), 0.0)
    if radius <= 0:
        return 0.0
    from . import preview
    prof = preview.compute_profile_from_formula(
        "\n".join(str(x) for x in lines), 361, radius,
        start_deg=float(angle_deg), span_deg=1.0)
    return round(float(prof[len(prof) // 2]), 1)


def normalize_space_center(space):
    pass
    if isinstance(space, str):
        space = {"address": space}
    if not isinstance(space, dict):
        raise ValueError('space_center 要给 {"address": "星球名", ...} 或直接给星球名')
    addr = str(space.get("address") or "").strip()
    if not addr:
        raise ValueError("space_center.address 不能为空（要填包内 Planet Data 的天体名）")
    for k in ("angle", "horizontalPosition", "height"):
        if space.get(k) is not None and _num(space[k], None) is None:
            raise ValueError(f"space_center.{k} 要是数字：{space[k]!r}")
    return {"address": addr,
            "angle": _num(space.get("angle"), 90.0),
            "position_LaunchPad": {
                "horizontalPosition": _num(space.get("horizontalPosition"), 365.0),
                "height": None if space.get("height") is None else _num(space["height"], 0.0)}}


def suggest_space_center(items):
    pass
    def orbiting(d):
        return bool(d.get("ORBIT_DATA"))

    def landable(d):
        return bool((d.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties"))

    pick = (next(((n, d) for n, d in items if orbiting(d) and landable(d)), None)
            or next(((n, d) for n, d in items if orbiting(d)), None)
            or (items[0] if items else None))
    if not pick:
        return {"address": "Earth", "angle": 90.0,
                "position_LaunchPad": {"horizontalPosition": 365.0, "height": 56.2}}
    name, data = pick
    return {"address": name, "angle": 90.0,
            "position_LaunchPad": {"horizontalPosition": 365.0,
                                   "height": surface_height(data, 90.0)}}


def write_space_center(out, space):
    pass
    spec = normalize_space_center(space)
    data_dir = os.path.join(out, "Planet Data")
    names = (sorted(os.path.splitext(f)[0] for f in os.listdir(data_dir) if f.endswith(".txt"))
             if os.path.isdir(data_dir) else [])
    if spec["address"] not in names:
        shown = "、".join(names[:12]) + ("…" if len(names) > 12 else "")
        raise ValueError(f"space_center.address「{spec['address']}」不在包里（现有：{shown or '（空）'}）")
    if spec["position_LaunchPad"]["height"] is None:
        try:
            with open(os.path.join(data_dir, spec["address"] + ".txt"), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
        spec["position_LaunchPad"]["height"] = surface_height(data, spec["angle"])
    with open(os.path.join(out, "Space_Center_Data.txt"), "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=2)
    return spec


def write_pack_meta(out, count, description=None, space_center=None):
    pass
    settings = {"includeDefaultPlanets": False, "includeDefaultHeightmaps": True,
                "includeDefaultTextures": True, "hideStarsInAtmosphere": True,
                "authorName": "SFS 星球生成器", "version": "1.0",
                "description": description or f"自定义星球包：{count} 天体"}
    with open(os.path.join(out, "Import_Settings.txt"), "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "Version.txt"), "w", encoding="utf-8") as f:
        f.write("1.6.00.16")
    if space_center is not None:
        write_space_center(out, space_center)
    else:
        with open(os.path.join(out, "Space_Center_Data.txt"), "w", encoding="utf-8") as f:
            json.dump({"address": "Earth", "angle": 90.0,
                       "position_LaunchPad": {"horizontalPosition": 365.0, "height": 56.2}},
                      f, indent=2)
    legacy = os.path.join(out, "Texture Data", "把自定义贴图放这里.txt")
    if os.path.exists(legacy):
        os.remove(legacy)


def render_previews(out, rows, size=512, progress=None):
    pass
    try:
        from . import render
    except ImportError as exc:
        return 0, f"跳过预览图：{exc}"
    prev_dir = os.path.join(out, "预览图")
    os.makedirs(prev_dir, exist_ok=True)
    for f in os.listdir(prev_dir):
        if f.lower().endswith(".png"):
            os.remove(os.path.join(prev_dir, f))
    n = 0
    for i, (name, _text, meta) in enumerate(rows, 1):
        data = meta.get("rendered")
        try:
            tfd = ((data or {}).get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties") or {}
            if not tfd.get("Normal"):
                continue
            png, _info = render.render_planet_png(data, size, ("Normal",))
            with open(os.path.join(prev_dir, library._safe_name(name) + ".png"), "wb") as f:
                f.write(png)
            n += 1
        except Exception as exc:
            if progress:
                progress(f"  预览失败 {name}: {type(exc).__name__} {exc}")
        if progress and (i % 100 == 0 or i == len(rows)):
            progress(f"  预览 {i}/{len(rows)}")
    return n, None


def write_shape_luts(out, rows, progress=None):
    pass
    shape_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape_luts")
    hmap_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heightmaps")
    dest = os.path.join(out, "Heightmap Data")
    os.makedirs(dest, exist_ok=True)
    used, missing = set(), set()
    for _name, text, _meta in rows:
        text = normalize_heightmap_refs(text, out)
        for ref in re.findall(r"AddHeightMap\(\s*([A-Za-z0-9_.]+)", text):
            stem, ext = _lut_stem(ref)
            if os.path.exists(os.path.join(shape_dir, stem + ".txt")):
                used.add(stem)
            elif os.path.exists(os.path.join(hmap_dir, stem + ".txt")):
                continue
            elif os.path.exists(os.path.join(dest, stem + (ext or ".txt"))):
                continue
            else:
                missing.add(stem)
    copied = []
    for stem in sorted(used):
        with open(os.path.join(shape_dir, stem + ".txt"), encoding="utf-8") as f:
            data = f.read()
        with open(os.path.join(dest, stem + ".txt"), "w", encoding="utf-8") as f:
            f.write(data)
        copied.append("Heightmap Data/" + stem + ".txt")
    if progress and copied:
        progress("  自定义形状 LUT %d 个已随包" % len(copied))
    return copied, sorted(missing)


def build_pack(folder, bodies, build_state, *, prune=False, previews=False,
               docs=None, root=None, progress=None, description=None):
    pass
    if root is not None:
        library.PROJECT_ROOT = root
        library.OUTPUT_DIR = os.path.join(root, "星球输出")
    out = pack_dir(folder)
    rows, problems, warn_total = prepare_rows(bodies, build_state, progress=progress)
    rep = {"folder": out, "requested": len(bodies), "built": len(rows),
           "problems": problems, "warnings": warn_total}
    if problems:
        rep["written"] = 0
        rep["aborted"] = True
        return rep
    stale = prune_stale(out, [r[0] for r in rows], delete=prune)
    rep["stale"] = stale
    rep["pruned"] = len(stale) if prune else 0
    rep["written"] = len(write_rows(out, rows, progress=progress))
    rep["shape_luts"], rep["missing_luts"] = write_shape_luts(out, rows, progress=progress)
    write_pack_meta(out, len(rows), description=description)
    if docs:
        docs(out)
    if previews:
        n, err = render_previews(out, rows, progress=progress)
        rep["previews"] = n
        if err:
            rep["preview_error"] = err
    rep["aborted"] = False
    return rep
