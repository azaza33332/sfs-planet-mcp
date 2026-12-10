pass
import base64
import difflib
import json
import math
import os
import re
import time

from . import atmo, builders, game_presets, library, packio, preview, render, rings, validation
from . import constants as C
from .state import DictState

TEX_FIELDS = (
    ("TERRAIN_DATA.TERRAIN_TEXTURE_DATA.planetTexture", "PLANET"),
    ("TERRAIN_DATA.TERRAIN_TEXTURE_DATA.surfaceTexture_A", "SURFACE"),
    ("TERRAIN_DATA.TERRAIN_TEXTURE_DATA.surfaceTexture_B", "SURFACE"),
    ("TERRAIN_DATA.TERRAIN_TEXTURE_DATA.terrainTexture_C", "SURFACE"),
    ("ATMOSPHERE_VISUALS_DATA.GRADIENT.texture", "GRADIENT"),
    ("ATMOSPHERE_VISUALS_DATA.CLOUDS.texture", "CLOUD"),
    ("FRONT_CLOUDS_DATA.cloudsTexture", "CLOUD"),
    ("RINGS_DATA.ringsTexture", "RING"),
    ("WATER_DATA.oceanMaskTexture", "OCEAN"),
)

GUIDE_DOCS = {
    "指南": "SFS_1.6_自定义星球配置指南V4.0.md",
    "README": "README.md",
}

_DOC_CACHE = {}
G = 6.674e-11


class _Err(ValueError):
    pass

    def __init__(self, message, code="invalid_argument", field=None, fix=None, example=None):
        super().__init__(message)
        self.code, self.field, self.fix, self.example = code, field, fix, example

    def to_message(self):
        parts = ["[%s] %s" % (self.code, self)]
        if self.field:
            parts.append("参数/字段: %s" % self.field)
        if self.fix:
            parts.append("怎么改: %s" % self.fix)
        if self.example:
            parts.append("例: %s" % self.example)
        return "；".join(parts)


def _planet_candidates(name, pack=None):
    pass
    root = library.library_dir()
    try:
        safe = library._safe_name(name)
    except ValueError:
        return []
    cands = []
    if pack:
        try:
            pk = library._safe_name(pack)
        except ValueError:
            return []
        cands += [os.path.join(root, pk, "Planet Data", safe + ".txt"),
                  os.path.join(root, pk, safe + ".json")]
    else:
        cands.append(os.path.join(root, safe + ".json"))
        for p in library.list_packs():
            cands.append(os.path.join(p["path"], "Planet Data", safe + ".txt"))
    return [c for c in cands if os.path.isfile(c) and library.is_under_project_root(c)]


def _planet_names(limit=14):
    out = [p["name"] for p in library.list_planets()]
    for pk in library.list_packs():
        d = os.path.join(pk["path"], "Planet Data")
        if os.path.isdir(d):
            names = [f[:-4] for f in sorted(os.listdir(d)) if f.endswith(".txt")]
            out += names[:3] + (["…"] if len(names) > 3 else [])
    return out[:limit]


def _rel(path):
    pass
    try:
        return os.path.relpath(path, C.PROJECT_ROOT).replace("\\", "/")
    except ValueError:
        return os.path.abspath(path).replace("\\", "/")


def _dig(obj, path):
    pass
    o = obj
    for k in path.split("."):
        if not isinstance(o, dict):
            return None
        o = o.get(k)
    return o


def _read_planet_any(ref, pack=None):
    pass
    if isinstance(ref, dict):
        return ref, "（内联 JSON）"
    name = str(ref or "").strip()
    if not name:
        raise _Err("没给星球", field="name", fix="给原版星球名，或「星球输出/」里的名字",
                   example='lookup_planet(name="Titan")')
    preset = game_presets.resolve(name)
    if preset:
        st = _any_preset_state(preset)
        return builders.build_json(DictState(st)), "原版预设 " + str(preset)
    cands = _planet_candidates(name, pack)
    if not cands:
        raise _Err("既不是原版预设、也不在「星球输出/」里：" + name, code="not_found", field="name",
                   fix="原版用中英名；自定义的先 save 导出或给 pack=<包名>；现在有的是："
                       + "、".join(_planet_names()),
                   example='lookup_planet(name="月球")')
    with open(cands[0], encoding="utf-8") as f:
        return json.load(f), _rel(cands[0])


def _any_preset_state(name):
    pass
    from . import presets_data
    resolved = game_presets.resolve(name) or name
    if game_presets.has(resolved):
        return game_presets.state_for(resolved)
    return presets_data.state_for(resolved)


def _planet_digest(data, source):
    pass
    b = data.get("BASE_DATA") or {}
    o = data.get("ORBIT_DATA") or {}
    a = data.get("ATMOSPHERE_PHYSICS_DATA") or {}
    t = data.get("TERRAIN_DATA") or {}
    tf = t.get("terrainFormulaDifficulties") or {}
    ttx = t.get("TERRAIN_TEXTURE_DATA") or {}
    lm = data.get("LANDMARKS") or []
    mc = b.get("mapColor") or {}
    r = float(b.get("radius") or 0)
    dig = {
        "source": source,
        "radius": {"config": r, "real_km_at_Realistic": round(r * 20 / 1000.0, 3),
                   "difficulty_scale": b.get("radiusDifficultyScale") or "（留空=引擎默认 ×1/×2/×20）"},
        "gravity": {"value": b.get("gravity"),
                    "difficulty_scale": b.get("gravityDifficultyScale") or "（留空=1.0，不随难度缩放）"},
        "map_color": {k: mc.get(k) for k in ("r", "g", "b", "a")} if mc else None,
        "planet_texture": ttx.get("planetTexture"),
        "orbit": None, "atmosphere": None, "terrain": None,
        "landmarks": {"count": len(lm), "first": [x.get("name") for x in lm[:3]]} if lm else {"count": 0},
    }
    if o:
        sa = float(o.get("semiMajorAxis") or 0)
        dig["orbit"] = {"parent": o.get("parent"), "semiMajorAxis_config": o.get("semiMajorAxis"),
                        "real_km_at_Realistic": round(sa * 20 / 1000.0, 1),
                        "eccentricity": o.get("eccentricity"),
                        "argumentOfPeriapsis": o.get("argumentOfPeriapsis"),
                        "direction": o.get("direction"),
                        "sma_difficulty_scale": o.get("smaDifficultyScale") or "（留空=引擎默认 ×1/×2/×20）",
                        "multiplierSOI": o.get("multiplierSOI")}
    if a:
        dig["atmosphere"] = {"height": a.get("height"), "density": a.get("density"), "curve": a.get("curve"),
                             "height_difficulty_scale": a.get("heightDifficultyScale")
                             or "（留空=×1/×5/3/×10/3）",
                             "upperAtmosphere": a.get("upperAtmosphere"),
                             "shockwaveIntensity": a.get("shockwaveIntensity")}
    if tf:
        slopes = {}
        for diff, lines in tf.items():
            try:
                rep = preview.formula_slope_report("\n".join(lines or []))
                slopes[diff] = {"layers": len(lines or []), "shape_slope": round(rep["shape"], 2),
                                "detail_max_slope": round(rep["detail_max"], 2)}
            except Exception:
                slopes[diff] = {"layers": len(lines or [])}
        dig["terrain"] = {"slopes": slopes,
                          "note": "detail_max_slope >1 在游戏里就是锯齿（原版细节层最陡 2.1）；"
                                  "形状层可以陡（原版潘 5.6、冥卫三 45）"}
    return dig


def _flatten(d, prefix=""):
    pass
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flatten(v, (prefix + "." + str(k)) if prefix else str(k)))
    elif isinstance(d, list):
        out[prefix] = json.dumps(d, ensure_ascii=False, sort_keys=True)
    else:
        out[prefix] = d
    return out


def _mass(g, r_km):
    pass
    return float(g) * float(r_km) * 1000.0 ** 0


def _mass_of(data):
    b = data.get("BASE_DATA") or {}
    r = float(b.get("radius") or 0)
    g = float(b.get("gravity") or 0)
    return g * r * r / G


def tool_load_planet(args):
    pass
    name = str(args.get("name") or "").strip()
    pack = str(args.get("pack") or "").strip() or None
    if not name:
        raise _Err("缺少 name", field="name", fix="给导出的星球名（不带 .json）",
                   example='load_planet(name="我的月球")')
    cands = _planet_candidates(name, pack)
    if not cands:
        raise _Err("「星球输出/」里没有这颗：" + name, code="not_found", field="name",
                   fix="先用 save 导出，或给 pack=<包名>；现在有的是：" + "、".join(_planet_names()),
                   example='load_planet(name="<上面某个名字>")')
    path = cands[0]
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise _Err("读不出 %s：%s: %s" % (os.path.basename(path), type(exc).__name__, exc),
                   code="bad_file", fix="文件可能损坏；先 self_check 看环境") from exc
    state = builders.json_to_state(data)
    return {"name": os.path.splitext(os.path.basename(path))[0], "path": _rel(path),
            "state_key_count": len(state), "state": state,
            "summary": _planet_digest(data, "已导出文件"),
            "note": "state 可直接当 build 的 state 传（preset 给 \"自定义\" 最稳，能逐字节还原本文件）；"
                    "只改几个键时，build 返回的 state_diff 就是真实改动。",
            "next": 'build(preset="自定义", state=<上面的 state>) → render_preview → save'}


def _pack_sources(pack, body):
    pass
    if not pack:
        return None
    try:
        root = os.path.join(library.library_dir(), library._safe_name(pack))
    except ValueError:
        return None
    path = os.path.join(root, "天体来源.md")
    if not os.path.exists(path):
        return None
    want = str(body).strip().lower()
    legend, row = [], None
    with open(path, encoding="utf-8") as f:
        for ln in f:
            if ln.startswith("- `") and "——" in ln:
                legend.append(ln.strip().lstrip("- ").replace("`", ""))
            elif ln.startswith("|") and row is None:
                cells = [c.strip() for c in ln.strip("|\n").split("|")]
                if cells and cells[0].lower() == want:
                    row = cells
    if row is None:
        return None
    cols = ["天体", "类", "半径", "重力", "起伏", "颜色"]
    out = {cols[i]: row[i] for i in range(min(len(cols), len(row)))}
    out["图例（本包通用）"] = legend[:10]
    out["文件"] = _rel(path)
    return out


def tool_lookup_planet(args):
    pass
    name = str(args.get("name") or "").strip()
    if not name:
        raise _Err("缺少 name", field="name", fix="给原版星球名或已导出星球名",
                   example='lookup_planet(name="月球")')
    pack = str(args.get("pack") or "").strip() or None
    data, src = _read_planet_any(name, pack)
    out = {"name": name, "resolved_from": src, "summary": _planet_digest(data, src),
           "next": "接着改用 load_planet 拿 state；只看形状用 render_preview"}
    src_row = _pack_sources(pack, name) if pack else None
    if src_row:
        out["sources"] = src_row
        out["sources_note"] = ("短码含义就在 sources.图例里；整包口径见 SOURCES.md"
                               "（guide_search(doc='包文档', pack=...) 可检索）")
    elif pack:
        out["sources"] = None
        out["sources_note"] = "这个包里没有 天体来源.md（只有 build_pack 出的包才有）"
    return out


def _doc_lines(rel):
    if rel in ("修订记录", "SFS_1.6_指南修订记录.md"):
        raise _Err("《指南修订记录》是历史台账，已移出检索面（旧说法可能已被推翻）",
                   field="doc", code="moved",
                   fix='当前规则看 doc="指南"；字段语义用 get_schema()；要翻旧账请直接读仓库根的文件',
                   example='guide_search(doc="指南", query="细节层 坡度")')
    if rel not in GUIDE_DOCS.values():
        raise _Err("只允许检索项目内的指南/README", field="doc",
                   fix="doc 取 指南 / README（包内文档用 doc=\"包文档\"）",
                   example='guide_search(query="坡度")')
    path = os.path.join(C.PROJECT_ROOT, rel)
    if not os.path.exists(path):
        try:
            from .agent_guide import DOCS
        except ImportError:
            DOCS = {}
        text = DOCS.get(rel)
        if text is not None:
            lines = text.split("\n")
            _DOC_CACHE[rel] = (0, lines)
            return lines
        raise _Err("找不到 " + rel, code="not_found",
                   fix="纯 MCP 包内置的是《指南》；README 需在源码仓库里查")
    mtime = os.path.getmtime(path)
    hit = _DOC_CACHE.get(rel)
    if hit and hit[0] == mtime:
        return hit[1]
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    _DOC_CACHE[rel] = (mtime, lines)
    return lines


def _pack_doc_lines(pack):
    pass
    import glob as _glob
    root = os.path.join(library.library_dir(), library._safe_name(pack))
    if not (library.is_under_project_root(root) and os.path.isdir(root)):
        raise _Err("「星球输出/」里没有这个包：" + pack, code="not_found", field="pack",
                   fix="包名用 library_list() 看；散颗星球没有包文档",
                   example='guide_search(doc="包文档", pack="太阳系全拓展包", query="半径 来源")')
    files = [f for f in ("SOURCES.md", "天体来源.md", "README.md") if os.path.exists(os.path.join(root, f))]
    files += sorted(os.path.basename(f) for f in _glob.glob(os.path.join(root, "*.md"))
                    if os.path.basename(f) not in files)
    if not files:
        raise _Err("这个包里没有任何 .md 说明文档", code="not_found", field="pack",
                   fix="build_pack 出的包才有 SOURCES/天体来源/README；手写的包可能没有")
    lines = []
    for f in files:
        path = os.path.join(root, f)
        with open(path, encoding="utf-8") as fh:
            body = fh.read()
        lines.append(f"===== {f} ({path}) =====")
        lines += body.split("\n")
    return lines


def tool_guide_search(args):
    pass
    doc = str(args.get("doc") or "指南").strip()
    rel = GUIDE_DOCS.get(doc, doc)
    if doc in ("包文档", "包", "pack") or args.get("pack"):
        pack = str(args.get("pack") or "").strip()
        if not pack:
            raise _Err('doc="包文档" 还要给 pack=<包名>', field="pack",
                       fix='包名用 library_list() 看',
                       example='guide_search(doc="包文档", pack="太阳系全拓展包", query="半径")')
        lines = _pack_doc_lines(pack)
        rel = pack + "/（包内文档）"
        doc = "包文档"
    else:
        lines = _doc_lines(rel)
    rng = str(args.get("lines") or "").strip()
    if rng:
        m = re.match(r"^(\d+)\s*[-~]\s*(\d+)$", rng)
        if not m:
            raise _Err("lines 要写成 起始-结束", field="lines", fix='例: lines="740-780"',
                       example='guide_search(lines="740-780")')
        a, b = int(m.group(1)), int(m.group(2))
        a, b = max(1, a), min(len(lines), max(a, b))
        return {"doc": doc, "file": rel, "range": [a, b], "text": "\n".join(lines[a - 1:b]),
                "note": "共 %d 行；本段是原文（含【实证】/【推断】标注）" % len(lines)}
    if _as_bool(args.get("toc")):
        heads = []
        for i, ln in enumerate(lines):
            s = ln.lstrip()
            if not s.startswith("#"):
                continue
            level = len(s) - len(s.lstrip("#"))
            if level > 3:
                continue
            heads.append({"line": i + 1, "level": level, "title": s.strip("# ").strip()})
        return {"doc": doc, "file": rel, "lines_total": len(lines), "toc": heads,
                "note": "标题目录（H2/H3 + 行号）；按标题定位后用 lines=\"起-止\" 取整节原文",
                "next": '例: guide_search(lines="614-680") 读恒星整节'}
    query = str(args.get("query") or "").strip()
    if not query:
        raise _Err("要么给 query，要么给 toc / lines", field="query",
                   fix='query="细节层 坡度" 检索；toc=true 看目录；lines="740-780" 取原文',
                   example='guide_search(query="细节层 坡度")')
    terms = [t.lower() for t in query.split() if t]
    maxn = max(1, min(int(args.get("max") or 5), 20))
    ctx = max(0, min(int(args.get("context") or 3), 10))
    heads = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("#")]
    scored = []
    for i, ln in enumerate(lines):
        low = ln.lower()
        matched = [t for t in terms if t in low]
        if matched:
            scored.append((len(matched), i, matched))
    scored.sort(key=lambda x: (-x[0], x[1]))
    hits = []
    for n_matched, i, matched in scored[:maxn]:
        section = next((lines[h].strip("# ").strip() for h in reversed(heads) if h <= i), "")
        lo, hi = max(0, i - ctx), min(len(lines), i + ctx + 1)
        hits.append({"line": i + 1, "section": section, "matched": n_matched,
                     "terms": matched, "text": "\n".join(lines[lo:hi]).strip()[:900]})
    return {"doc": doc, "file": rel, "query": query, "terms": terms,
            "match": "any（按命中词数排序，同分按行号）",
            "hits": hits, "hit_count": len(hits),
            "note": "命中片段带 ±%d 行上下文与所在小节；要看整节用 lines=\"起-止\" 取原文。" % ctx,
            "next": ('没找到就先 guide_search(toc=true) 看目录，再按标题取 lines'
                     if not hits else 'guide_search(lines="<命中行号±20>") 取整节')}


def tool_audit_pack(args):
    pass
    folder = str(args.get("folder") or "").strip()
    packs = library.list_packs()
    if not folder:
        return {"packs": [{"name": p["name"], "planets": p["planets"]} for p in packs],
                "next": 'audit_pack(folder="<包名>") 逐颗体检；看图用 render_system_map'}
    out = os.path.join(library.library_dir(), library._safe_name(folder))
    if not (library.is_under_project_root(out) and os.path.isdir(out)):
        raise _Err("「星球输出/」里没有这个包：" + folder, code="not_found", field="folder",
                   fix="现有：" + "、".join(p["name"] for p in packs) or "（一个都没有）",
                   example='audit_pack(folder="太阳系全拓展包")')
    data_dir = os.path.join(out, "Planet Data")
    files = sorted(f for f in os.listdir(data_dir) if f.endswith(".txt")) if os.path.isdir(data_dir) else []
    if not files:
        raise _Err("这个包里没有 Planet Data/*.txt", code="not_found", field="folder",
                   fix="确认它是个星球包（不是散落的 .json）")
    names = {f[:-4] for f in files}
    vanilla = set(game_presets.names())
    lists = validation.default_resource_lists()
    tdir = os.path.join(out, "Texture Data")
    pack_tex = {os.path.splitext(f)[0] for f in os.listdir(tdir)} if os.path.isdir(tdir) else set()
    tex_ok = {cat: set(lists.get(cat) or []) | pack_tex for _, cat in TEX_FIELDS}
    problems, steep, mass = [], [], {}
    loaded = {}
    for f in files:
        n = f[:-4]
        try:
            with open(os.path.join(data_dir, f), encoding="utf-8") as fh:
                loaded[n] = json.load(fh)
        except Exception as exc:
            problems.append("%s: 读不出（%s）" % (n, type(exc).__name__))
    for n, d in loaded.items():
        try:
            mass[n] = _mass_of(d)
        except Exception:
            pass
    roots = [n for n, d in loaded.items() if not (d.get("ORBIT_DATA") or {}).get("parent")]
    if len(roots) > 1:
        problems.append("根节点有 %d 个（%s）：游戏一个包只能有一个根节点，多个无轨道天体会叠在同一位置；"
                        "把其余恒星改成带 ORBIT_DATA、parent=根、半长轴放到很远。"
                        "确实要重叠就在 save 时传 allow_multiple_roots=true"
                        % (len(roots), "、".join(roots[:5])))
    for n, d in loaded.items():
        errs, _w = validation.validate(d, lists)
        real = [e for e in errs if "NaN" not in e]
        if real:
            problems.append("%s: 校验 %s" % (n, real[:2]))
        o = d.get("ORBIT_DATA") or {}
        par = o.get("parent")
        if par and par not in names and par not in vanilla:
            problems.append("%s: 母天体 %s 不在本包、也不是原版（游戏里会找不到）" % (n, par))
        for path, cat in TEX_FIELDS:
            tex = _dig(d, path)
            if not isinstance(tex, str) or not tex or tex == "None":
                continue
            if tex not in tex_ok[cat]:
                problems.append("%s: %s 的贴图 %s 既不在原版「%s」名单、包内 Texture Data/ 也没有"
                                % (n, path.split(".")[-1], tex, cat))
        tf = ((d.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties") or {})
        for diff, lines in tf.items():
            try:
                rep = preview.formula_slope_report("\n".join(lines or []))
                if rep["detail_max"] > 1.0:
                    steep.append((round(rep["detail_max"], 2), n, diff))
            except Exception:
                pass
        if par and par in loaded and n in mass and par in mass:
            a = float(o.get("semiMajorAxis") or 0)
            apo = a * (1 + float(o.get("eccentricity") or 0))
            p_o = loaded[par].get("ORBIT_DATA") or {}
            p_a = float(p_o.get("semiMajorAxis") or 0)
            p_par = p_o.get("parent")
            p_soi = float("inf")
            missing_mult = ""
            if p_a and p_par in mass:
                try:
                    p_mult = float(p_o.get("multiplierSOI"))
                except (TypeError, ValueError):
                    p_mult, missing_mult = 1.0, "（母天体没写 multiplierSOI，按最小 1.0 估）"
                p_soi = packio.sphere_of_influence(p_a, mass[par], mass[p_par], p_mult)
            elif p_par is None:
                p_soi = float("inf")
            if apo > p_soi * 0.95:
                problems.append("%s: 远拱点 %.0f 超出母 SOI %.0f（母=%s）%s"
                                % (n, apo, p_soi, par, missing_mult))
    stray = [f for f in os.listdir(out) if f.lower().endswith((".txt", ".json"))
             and f not in ("Import_Settings.txt", "Version.txt", "Space_Center_Data.txt", "_groups.json")]
    steep.sort(reverse=True)
    return {"folder": folder, "bodies": len(loaded),
            "problems_count": len(problems), "problems": problems[:20],
            "steepest_detail_slopes": [{"slope": s, "body": b, "difficulty": d} for s, b, d in steep[:6]],
            "slope_note": "细节层坡度 >1 在游戏里就是锯齿（原版最陡 2.1）；形状层不算",
            "unexpected_root_files": stray[:8],
            "note": "纯只读，不写任何文件；SOI 用与出包同一条公式 a×(m/M)^0.4×mult（质量由 g·R²/G 推）",
            "next": '有问题就改那颗的 Planet Data/<名字>.txt（或改出包脚本重出）；看图 render_system_map'}


def tool_compare(args):
    pass
    a, b = args.get("a"), args.get("b")
    if not a or not b:
        raise _Err("要两个比较对象", field="a / b", fix="各给原版星球名或已导出星球名",
                   example='compare(a="月球", b="我的月球")')
    da, sa = _read_planet_any(a, str(args.get("pack_a") or "").strip() or None)
    db, sb = _read_planet_any(b, str(args.get("pack_b") or "").strip() or None)
    fa, fb = _flatten(da), _flatten(db)
    keys = sorted(set(fa) | set(fb))
    diffs = [{"field": k, "a": fa.get(k), "b": fb.get(k)} for k in keys if fa.get(k) != fb.get(k)]
    only = [k for k in keys if k not in fa or k not in fb]
    return {"a": sa, "b": sb, "fields_compared": len(keys), "same": len(keys) - len(diffs),
            "diff_count": len(diffs), "diffs": diffs[:40],
            "missing_side": {"only_in_one_side": only[:10], "count": len(only)},
            "next": "要看某颗的全貌用 lookup_planet；要把差异搬到另一份用 load_planet 拿 state 再 build"}


def tool_contact_sheet(args):
    pass
    folder = str(args.get("folder") or "").strip()
    names = args.get("names")
    maxn = max(1, min(int(args.get("max") or 24), 48))
    cols = max(2, min(int(args.get("cols") or 6), 10))
    size = max(64, min(int(args.get("size") or 160), 256))
    srcs = []
    if folder:
        out = os.path.join(library.library_dir(), library._safe_name(folder))
        d = os.path.join(out, "Planet Data")
        if not os.path.isdir(d):
            raise _Err("包或 Planet Data 不存在：" + folder, code="not_found", field="folder",
                       fix="先 build_pack 出包，或用 audit_pack() 看有哪些包")
        srcs = [(f[:-4], os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".txt")][:maxn]
    elif names:
        for n in list(names)[:maxn]:
            data, src = _read_planet_any(n)
            srcs.append((str(n), src if isinstance(src, str) and os.path.isabs(src) else None, data))
    else:
        raise _Err("要给 folder 或 names", field="folder / names",
                   fix='folder="太阳系全拓展包" 取前 max 颗；names=["月球","Titan"] 指定',
                   example='contact_sheet(folder="太阳系全拓展包", max=24)')
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        raise _Err("没装 Pillow，出不了图", code="env", fix="py -3.11 -m pip install pillow") from None
    from .system_map import _load_font
    font, _cjk = _load_font(max(10, size // 11))
    tiles, skipped = [], []
    for item in srcs:
        if len(item) == 2:
            n, path = item
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        else:
            n, _path, data = item
        tfd = ((data.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties") or {})
        if not tfd.get("Normal"):
            skipped.append(n)
            continue
        png, _info = render.render_planet_png(data, size, ("Normal",))
        import io as _io
        tiles.append((n, Image.open(_io.BytesIO(png)).convert("RGBA")))
    if not tiles:
        return {"saved": None, "drawn": 0, "skipped": skipped,
                "note": "这批都没有地形公式（恒星/气态巨行星画不出形状）"}
    rows = (len(tiles) + cols - 1) // cols
    pad, lab = 8, max(14, size // 8)
    sheet = Image.new("RGBA", (cols * (size + pad) + pad, rows * (size + pad + lab) + pad), (8, 10, 22, 255))
    dr = ImageDraw.Draw(sheet)
    for i, (n, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        x, y = pad + c * (size + pad), pad + r * (size + pad + lab)
        sheet.alpha_composite(im.resize((size, size)), (x, y))
        dr.text((x + 2, y + size + 2), n, font=font, fill=(190, 200, 220, 255))
    ts = __import__("time").strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.join(C.PROJECT_ROOT, "生成的预览图")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "contact_sheet_%s.png" % ts)
    sheet.convert("RGB").save(path, "PNG")
    import io as _io2
    buf = _io2.BytesIO()
    sheet.convert("RGB").save(buf, "PNG")
    txt = json.dumps({"saved": _rel(path), "drawn": len(tiles), "columns": cols,
                      "grid": "%dx%d" % (cols, rows), "skipped_no_terrain": skipped,
                      "note": "一张拼图扫全包形状；结构看 render_system_map，单颗细节看 render_preview"},
                     ensure_ascii=False, indent=1)
    return {"_content": [{"type": "image", "mimeType": "image/png",
                          "data": base64.b64encode(buf.getvalue()).decode("ascii")},
                         {"type": "text", "text": txt}]}


def tool_library_list(args):
    pass
    import datetime

    def sz(p):
        try:
            return round(os.path.getsize(p) / 1024.0, 1)
        except OSError:
            return None

    def ts(p):
        try:
            return datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%m-%d %H:%M")
        except OSError:
            return None

    planets = [{"name": p["name"], "group": p["group"], "kb": sz(p["path"]), "mtime": ts(p["path"])}
               for p in library.list_planets()]
    packs = []
    for p in library.list_packs():
        d = os.path.join(p["path"], "Planet Data")
        n_txt = sum(1 for f in os.listdir(d) if f.endswith(".txt")) if os.path.isdir(d) else 0
        packs.append({"name": p["name"], "planets": n_txt or p["planets"],
                      "kb": sz(os.path.join(p["path"], "Import_Settings.txt")),
                      "has_previews": os.path.isdir(os.path.join(p["path"], "预览图"))})
    prev = _preview_usage()
    return {"root": "星球输出/", "planets": planets, "packs": packs, "previews": prev,
            "note": "散颗是 save 直接导出的完整 JSON；包是 build_pack/合并导出产生的游戏包文件夹。"
                    "本工具**只读**：散颗、包内文件、预览图都不动",
            "next": '读回来改用 load_planet(name=..)；体检用 audit_pack(folder=..)；'
                    '预览图占太多就 prune_previews(keep_days=7)（那是唯一会删文件的工具）'}


def _preview_usage(prev_dir=None):
    pass
    import glob as _glob
    prev_dir = prev_dir or os.path.join(library.PROJECT_ROOT, "生成的预览图")
    pngs = sorted(_glob.glob(os.path.join(prev_dir, "*.png")))
    return {"dir": "生成的预览图/", "files": len(pngs),
            "mb": round(sum(os.path.getsize(p) for p in pngs) / 1e6, 1) if pngs else 0.0}


def tool_prune_previews(args):
    pass
    keep_days = max(1, min(int(args.get("keep_days") or 7), 3650))
    prev_dir = os.path.join(library.PROJECT_ROOT, "生成的预览图")
    before = _preview_usage(prev_dir)
    if not _as_bool(args.get("confirm"), True):
        return {"dry_run": True, "previews": before,
                "next": "确认无误后 prune_previews(keep_days=%d, confirm=true)" % keep_days}
    import glob as _glob
    limit = time.time() - keep_days * 86400
    gone, freed = 0, 0
    for p in sorted(_glob.glob(os.path.join(prev_dir, "*.png"))):
        try:
            if os.path.getmtime(p) < limit:
                freed += os.path.getsize(p)
                os.remove(p)
                gone += 1
        except OSError:
            pass
    after = _preview_usage(prev_dir)
    return {"dry_run": False, "deleted": gone, "freed_mb": round(freed / 1e6, 1),
            "keep_days": keep_days, "before": before, "after": after,
            "note": "只删「生成的预览图/」里的 .png（渲染产物）；「星球输出/」里的用户数据一个没动",
            "next": "要重画就给 render_preview / contact_sheet"}





def timewarp_for_period(period_s):
    pass
    if period_s <= 0:
        return 0, 1
    k = max(0, int(math.log(period_s / 24.0, 4.72)))
    return k, (1, 5, 25)[k % 3] * 100 ** (k // 3)


def tool_orbit_calc(args):
    pass
    try:
        a = float(args.get("semi_major_axis") or 0)
    except (TypeError, ValueError):
        raise _Err("semi_major_axis 要给数字（配置口径，米）", field="semi_major_axis",
                   example='orbit_calc(semi_major_axis=384400000, eccentricity=0.055, parent="Earth")') from None
    if a <= 0:
        raise _Err("semi_major_axis 必须为正", field="semi_major_axis",
                   example='orbit_calc(semi_major_axis=384400000, eccentricity=0.055, parent="Earth")')
    e = float(args.get("eccentricity") or 0)
    if not (0 <= e < 1):
        raise _Err("偏心率必须在 [0,1)：游戏不收双曲轨道", field="eccentricity",
                   fix="e≥1 是双曲（'Oumuamua/Borisov 这类）游戏放不进去")
    parent = args.get("parent")
    pd, psrc = _read_planet_any(parent) if parent else (None, None)
    peri, apo = a * (1 - e), a * (1 + e)
    out = {"semi_major_axis_config": a, "eccentricity": e,
           "periapsis_config": round(peri, 1), "apoapsis_config": round(apo, 1),
           "real_km_at_Realistic": {"periapsis": round(peri * 20 / 1000.0, 1),
                                    "apoapsis": round(apo * 20 / 1000.0, 1)},
           "parent": None, "self": None}
    if pd:
        pm = _mass_of(pd)
        mu = G * pm
        period = 2 * 3.141592653589793 * (a ** 3 / mu) ** 0.5
        p_b = pd.get("BASE_DATA") or {}
        p_o = pd.get("ORBIT_DATA") or {}
        p_r = float(p_b.get("radius") or 0)
        p_soi = float("inf")
        if p_o.get("parent"):
            gp, gsrc = _read_planet_any(p_o["parent"])
            p_soi = packio.sphere_of_influence(float(p_o.get("semiMajorAxis") or 0), pm,
                                               _mass_of(gp), float(p_o.get("multiplierSOI") or 1.0))
        out["parent"] = {"from": psrc, "radius_config": p_r,
                         "mass_kg_game_rule": pm,
                         "mass_note": "游戏口径 m = g·R²/G（用配置值算，不是现实质量）",
                         "soi_config": (None if p_soi == float("inf") else round(p_soi, 1)),
                         "soi_real_km_at_Realistic": (None if p_soi == float("inf")
                                                      else round(p_soi * 20 / 1000.0, 1))}
        out["period_seconds"] = round(period, 1)
        out["period_days"] = round(period / 86400.0, 3)
        out["period_days_at_Realistic"] = round(period / 86400.0 * (20 ** 0.5), 3)
        out["period_note"] = ("上面 period_days 是 **Normal 口径**（配置值直接算）；"
                              "真实难度下 a 与 M 都放大（a×20、M×400）⇒ 周期 ×√20 —— "
                              "这个值本该等于真实轨道周期，可用来验收")
        tw_k, tw_speed = timewarp_for_period(period)
        out["timewarp_if_longest"] = {
            "k": tw_k,
            "max_speed": tw_speed,
            "real_seconds_for_one_period": round(period / tw_speed, 1),
            "note": ("只有这颗是全系统最长周期时才是这个上限；系统上限由最长的那颗决定。"
                     "公式：MaxTimewarpSpeed = 档位(MaxIndex - MaxPhysicsIndex)，"
                     "k = floor(log(maxP/24, 4.72))；别把 MaxIndex 直接当速度档。"),
        }
        out["fits_parent_soi"] = (p_soi == float("inf")) or (apo <= p_soi)
        out["fits_parent_soi_with_2x_margin"] = (p_soi == float("inf")) or (apo <= p_soi * 2.0 * 0.95)
        out["soi_note"] = ("SOI 只决定轨迹交接（进/出引力圈的事件），不影响轨道本身。"
                           "出包/体检按「远拱点 ≤ 母 SOI × 0.95」记问题；"
                           "fits_parent_soi_with_2x_margin 只是更保守的 ×2 参考线，不是出包判据。")
        if peri <= p_r:
            out.setdefault("warnings", []).append("近拱点落在母天体半径以内（会撞进去）")
        if not out["fits_parent_soi_with_2x_margin"]:
            out.setdefault("warnings", []).append(
                "远拱点 %.0f 连母 SOI ×2（%.0f）都超出（出包/体检按 0.95×母 SOI 就会记问题）"
                % (apo, p_soi * 2))
    if args.get("radius") and args.get("gravity"):
        r = float(args["radius"])
        m = float(args["gravity"]) * r * r / G
        mult = float(args.get("multiplier_soi") or 1.0)
        soi = packio.sphere_of_influence(a, m, _mass_of(pd) if pd else m, mult)
        out["self"] = {"radius_config": r, "mass_kg_game_rule": m, "soi_config": round(soi, 1),
                       "soi_over_radius": round(soi / r, 2) if r else None,
                       "multiplier_soi_needed": (None if not soi or soi >= r * 1.35
                                                 else round(r * 1.35 / (soi / mult) * 1.05 + 0.5, 2)),
                       "rule": "出包脚本的口径：SOI 至少要罩住自己（半径 ×1.35），不够就把 multiplierSOI 调大"}
    return out


_DESC_SAFE = "零网络/只读/只认项目根"

EXTRA_TOOLS = [
    {"name": "load_planet",
     "description": ("把「星球输出/」里已导出的星球**读回状态**（state），好接着改再 build/save——"
                     "闭环的最后一块。" + _DESC_SAFE),
     "inputSchema": {"type": "object", "required": ["name"], "properties": {
         "name": {"type": "string", "description": "导出的星球名（不带 .json）"},
         "pack": {"type": "string", "description": "包文件夹名（读包成员时给）"}}}},
    {"name": "lookup_planet",
     "description": ("一颗星球的**紧凑摘要**：半径/重力/轨道/大气/地形层数与最陡坡度/地标/颜色/贴图"
                     "（值都给配置口径，另标真实难度 ×20 的值）。来源：40 个原版预设或已导出文件。"
                     "给 pack 时另附**出处**（该颗在包内 天体来源.md 里的那一行 + 短码图例）。"
                     + _DESC_SAFE),
     "inputSchema": {"type": "object", "required": ["name"], "properties": {
         "name": {"type": "string", "description": "原版名（中英皆可）或导出名"},
         "pack": {"type": "string", "description": "包文件夹名（给了就附该颗的出处）"}}}},
    {"name": "guide_search",
     "description": ("只读检索**指南 V4.0**（纯 MCP 包内置全文；README 仅源码仓库有），或包内文档"
                     "（doc=\"包文档\"+pack）：多词=**任意命中**（按命中数排序），返回片段+小节+行号；"
                     "toc=true 给目录；lines=\"起-止\" 取原文。字段语义用 get_schema()；"
                     "贴原文时注意【实证】/【推断】之分"),
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "检索词（空格分隔=任意命中，命中多者靠前）"},
         "toc": {"type": "boolean", "default": False, "description": "true = 返回 H2/H3 标题目录（先看目录再定位）"},
         "doc": {"type": "string", "enum": ["指南", "README", "包文档"], "default": "指南"},
         "pack": {"type": "string", "description": 'doc="包文档" 时给包名'},
         "lines": {"type": "string", "description": '取原文段，如 "740-780"'},
         "max": {"type": "integer", "default": 5, "description": "最多几条命中"},
         "context": {"type": "integer", "default": 3, "description": "每条附带上下的行数"}}}},
    {"name": "audit_pack",
     "description": ("对**任意已存在的包**跑全套体检（纯只读）：逐颗 validate、缺父天体、贴图是否存在、"
                     "远拱点是否越出母 SOI、地形最陡细节层坡度、包内残留文件。不给 folder 就列可选包名"),
     "inputSchema": {"type": "object", "properties": {
         "folder": {"type": "string", "description": "包文件夹名"},
         "max_problems": {"type": "integer", "default": 20}}}},
    {"name": "compare",
     "description": ("两份配置**逐字段 diff**（纯只读）：验证「我到底改了啥」，或回答「这两颗差在哪」。"
                     "a/b 各给原版名或导出名"),
     "inputSchema": {"type": "object", "required": ["a", "b"], "properties": {
         "a": {"type": "string"}, "b": {"type": "string"},
         "pack_a": {"type": "string"}, "pack_b": {"type": "string"}}}},
    {"name": "contact_sheet",
     "description": ("把 N 颗天体的形状预览拼成**一张**拼图（不改配置；拼图写进「生成的预览图/」，"
                     "比 693 张单图省得多）："
                     "folder=<包名> 取前 max 颗，或 names=[...]。配 render_system_map 一个看外观、一个看结构"),
     "inputSchema": {"type": "object", "properties": {
         "folder": {"type": "string"}, "names": {"type": "array", "items": {"type": "string"}},
         "max": {"type": "integer", "default": 24}, "cols": {"type": "integer", "default": 6},
         "size": {"type": "integer", "default": 160, "description": "每格像素 64~256"}}}},
    {"name": "library_list",
     "description": ("列出「星球输出/」里有什么（**只读**）：散颗（分组/大小/时间）+ 包（颗数/有无预览图）"
                     " + 「生成的预览图/」占用（会长到几十 MB）"),
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "prune_previews",
     "description": ("删「生成的预览图/」里 N 天前的 .png（默认 7 天）——**本服务唯一会删文件的工具**；"
                     "只删那个目录里的渲染产物（随时能重画），绝不动「星球输出/」里的用户数据。"
                     "先 dry_run 看要删多少，再 confirm=true"),
     "inputSchema": {"type": "object", "properties": {
         "keep_days": {"type": "integer", "default": 7, "description": "保留最近 N 天"},
         "confirm": {"type": "boolean", "default": True,
                     "description": "false = 只看不删（dry run）"}}}},
    {"name": "orbit_calc",
     "description": ("按 a/e/母天体算：近远拱点、周期、**母 SOI**、远拱点是否落在母 SOI 内、"
                     "这颗若是全系统最长周期能拿到的最高时间加速；"
                     "再给 radius+gravity 就算自身 SOI 与所需的 multiplierSOI。公式与出包脚本同一条"),
     "inputSchema": {"type": "object", "properties": {
         "semi_major_axis": {"type": "number", "description": "配置口径（米）"},
         "eccentricity": {"type": "number", "default": 0},
         "parent": {"type": "string", "description": "母天体名（原版或已导出）"},
         "radius": {"type": "number", "description": "自身配置半径（米，可选）"},
         "gravity": {"type": "number", "description": "自身重力（可选）"},
         "multiplier_soi": {"type": "number", "default": 1.0}}}},
]

EXTRA_EXAMPLES = {
    "load_planet": '例: load_planet(name="我的月球") → 拿 state 接着改；包成员加 pack="我的星系"',
    "lookup_planet": '例: lookup_planet(name="Titan") / lookup_planet(name="我的月球", pack="我的星系")',
    "guide_search": '例: guide_search(toc=true) 先看目录',
    "audit_pack": '例: audit_pack() 先看有哪些包 → audit_pack(folder="太阳系全拓展包")',
    "compare": '例: compare(a="月球", b="我的月球") 看改了哪些字段',
    "contact_sheet": '例: contact_sheet(folder="太阳系全拓展包", max=24) → 一张拼图扫形状',
    "library_list": '例: library_list() → 看散颗与包，再决定 load_planet 还是 audit_pack',
    "prune_previews": '例: prune_previews(confirm=False) 先看要删多少 → prune_previews(keep_days=7)',
    "orbit_calc": '例: orbit_calc(semi_major_axis=384400000, eccentricity=0.055, parent="Earth")',
}

EXTRA_HANDLERS = {
    "load_planet": tool_load_planet,
    "lookup_planet": tool_lookup_planet,
    "guide_search": tool_guide_search,
    "audit_pack": tool_audit_pack,
    "compare": tool_compare,
    "contact_sheet": tool_contact_sheet,
    "library_list": tool_library_list,
    "prune_previews": tool_prune_previews,
    "orbit_calc": tool_orbit_calc,
}


_DEPS = {}


def _as_bool(v, default=False):
    pass
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(v)


def _dep(name):
    fn = _DEPS.get(name)
    if fn is None:
        raise _Err("这个能力要主文件注入（%s）——直接跑脚本时没有" % name, code="env",
                   fix="用 sfs-planet-mcp 入口或 python -m sfs_generator.mcp_server 启动")
    return fn


def _name_keys(name):
    pass
    import re as _re
    out = set()

    def _key(x):
        return _re.sub(r"[^0-9a-z]", "", str(x).lower())

    txt = str(name)
    parts = _re.findall(r"\(([^)]*)\)", txt)
    base = _re.sub(r"\([^)]*\)", " ", txt)
    for cand in [txt, base] + parts:
        tail = cand.split("/")[-1]
        for form in (cand, tail,
                     _re.sub(r"^\s*\d+\s*", "", cand),
                     _re.sub(r"^\s*\d+\s*[A-Za-z]?\s*", "", tail)):
            k = _key(form)
            if k:
                out.add(k)
    return out


def _match_dataset(rows, names, fuzzy=False):
    pass
    row_keys = {r: _name_keys(r) for r in rows}
    out, used = {}, set()
    for n in names:
        nk = _name_keys(n)
        flat = n.lower().replace(" ", "")
        for r, rk in row_keys.items():
            if r in used:
                continue
            if nk == rk or r.lower().replace(" ", "") == flat:
                out[n] = (rows[r], "同名")
                used.add(r)
                break
    for n in names:
        if n in out:
            continue
        for k in _name_keys(n):
            hit = next((r for r, rk in row_keys.items() if r not in used and k in rk), None)
            if hit:
                out[n] = (rows[hit], "规范化")
                used.add(hit)
                break
    if fuzzy:
        import difflib as _dl
        free = [r for r in row_keys if r not in used]
        flat_map = {_flat_key(r): r for r in free}
        for n in names:
            if n in out:
                continue
            near = _dl.get_close_matches(_flat_key(n), list(flat_map), 1, 0.82)
            if near:
                r = flat_map[near[0]]
                out[n] = (rows[r], "近似名")
                used.add(r)
    return out, [n for n in names if n not in out]


def _flat_key(x):
    import re as _re
    return _re.sub(r"[^0-9a-z]", "", str(x).lower())


def _dataset_rows():
    pass
    path = os.path.join(C.PROJECT_ROOT, "研究数据", "helio_snapshot.jsonl")
    if not os.path.exists(path):
        raise _Err("找不到数据集快照", code="not_found",
                   fix="确认以源码方式在项目根下运行（数据集在仓库里，不在安装目录）")
    rows = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            rows[str(d.get("name") or "")] = d
    return rows


def _dvalue(row, key):
    pass
    f = (row.get("fields") or {}).get(key)
    if not f:
        return None, None
    v = f.get("value")
    if isinstance(v, dict):
        return v, f.get("mark")
    try:
        return float(v), f.get("mark")
    except (TypeError, ValueError):
        return None, f.get("mark")


def tool_verify_realism(args):
    pass
    folder = str(args.get("folder") or "").strip()
    packs = library.list_packs()
    if not folder:
        return {"packs": [p["name"] for p in packs],
                "next": 'verify_realism(folder="太阳系全拓展包")'}
    out_dir = os.path.join(library.library_dir(), library._safe_name(folder))
    data_dir = os.path.join(out_dir, "Planet Data")
    if not (library.is_under_project_root(out_dir) and os.path.isdir(data_dir)):
        raise _Err("「星球输出/」里没有这个包（或它没有 Planet Data/）：" + folder,
                   code="not_found", field="folder",
                   fix="现有：" + "、".join(p["name"] for p in packs),
                   example='verify_realism(folder="太阳系全拓展包")')
    rows = _dataset_rows()
    tol = max(0.001, min(float(args.get("tolerance") or 0.02), 0.5))
    checks = [("radius", 20.0, "BASE_DATA.radius", tol),
              ("semiMajorAxis", 20.0, "ORBIT_DATA.semiMajorAxis", tol),
              ("gravity", 1.0, "BASE_DATA.gravity", tol * 2.5)]
    diffs, compared = [], 0
    files = sorted(f for f in os.listdir(data_dir) if f.endswith(".txt"))
    pack_names = [f[:-4] for f in files]
    matched, unknown = _match_dataset(rows, pack_names, fuzzy=_as_bool(args.get("fuzzy")))
    for f in files:
        n = f[:-4]
        with open(os.path.join(data_dir, f), encoding="utf-8") as fh:
            try:
                d = json.load(fh)
            except ValueError:
                continue
        entry = matched.get(n)
        if entry is None:
            continue
        row, matched_by = entry
        for key, scale, path, t in checks:
            got = _dig(d, path)
            want, mark = _dvalue(row, key)
            if got is None or want in (None, 0):
                continue
            try:
                got = float(got) * scale
            except (TypeError, ValueError):
                continue
            compared += 1
            rel = abs(got - want) / abs(want)
            if rel > t:
                diffs.append({"body": n, "field": path, "pack_real": round(got, 4),
                              "dataset": round(want, 4), "off_pct": round(rel * 100, 2),
                              "dataset_mark": mark})
        for path, key, t2 in (("ORBIT_DATA.argumentOfPeriapsis", "ORBIT_DATA.argumentOfPeriapsis", 1.0),
                              ("ORBIT_DATA.eccentricity", "ORBIT_DATA.eccentricity", 0.02)):
            got, want = _dig(d, path), _dvalue(row, key)[0]
            if got is None or want is None:
                continue
            compared += 1
            try:
                if abs(float(got) - float(want)) > t2:
                    diffs.append({"body": n, "field": path, "pack_real": got,
                                  "dataset": want, "off_pct": None,
                                  "dataset_mark": _dvalue(row, key)[1]})
            except (TypeError, ValueError):
                pass
    diffs.sort(key=lambda x: -(x["off_pct"] or 999))
    by_way = {}
    for _n, (_row, way) in matched.items():
        by_way[way] = by_way.get(way, 0) + 1
    dataset_flat = {_flat_key(r): r for r in rows}
    un_class = []
    for n in unknown:
        near = difflib.get_close_matches(_flat_key(n), list(dataset_flat), 1, 0.8)
        un_class.append({"name": n, "reason": ("名字写法不同（最接近：%s）" % dataset_flat[near[0]])
                         if near else "数据集未收录（上一版拓展包/补充来源独有）"})
    n_body = len(files)
    verdict = ("%d/%d 颗能与数据集对上（覆盖 %.0f%%），已匹配的 %d 个值里 %d 个不一致；"
               "%d 颗没比上（数据集未收录或名字写法不同，见 not_in_dataset）"
               % (len(matched), n_body, 100.0 * len(matched) / max(1, n_body),
                  compared, len(diffs), len(unknown)))
    return {"folder": folder, "bodies": n_body, "compared_values": compared,
            "verdict": verdict,
            "coverage": {"matched_bodies": len(matched), "total_bodies": n_body,
                         "by_match": by_way},
            "matched_to_dataset": len(matched),
            "mismatch_count": len(diffs), "tolerance": tol,
            "mismatch_note": "mismatch_count 只统计**已匹配上**的那些值；覆盖率看 coverage/verdict",
            "mismatches": diffs[:15],
            "not_in_dataset_count": len(unknown),
            "not_in_dataset": (unknown if _as_bool(args.get("verbose")) else unknown[:10]),
            "not_in_dataset_note": ("逐条给了 reason：'名字写法不同'是同一颗换了个写法，"
                                    "'数据集未收录'是数据集里根本没有（上一版/补充来源独有）；"
                                    "verbose=true 看全量。fuzzy=true 会额外用近似名匹配（命中标"
                                    " matched_by='近似名'，需人工复核）"),
            "not_in_dataset_classified": un_class[:10] if not _as_bool(args.get("verbose"))
            else un_class,
            "note": ("口径：配置 = 真实 ÷ 20（半径/轨道），重力不缩放；所以这里把配置值 ×20 后再对账。"
                     "dataset_mark=推导/占位/旧 的字段本来就允许有偏差，实测的才要管。"),
            "next": "对不上的看该颗的出处：lookup_planet(name=.., pack=..) 的 sources；"
                    "包内自洽用 audit_pack"}


def tool_suggest_landmarks(args):
    pass
    name = str(args.get("name") or "").strip()
    if not name:
        raise _Err("缺少 name", field="name", fix="给天体名（IAU 命名录里的名字，如 Ganymede）",
                   example='suggest_landmarks(name="Ganymede")')
    top = max(1, min(int(args.get("top") or 12), 30))
    radius_km = args.get("radius_km")
    bfp = _dep("script_module")("build_full_pack")
    ins = bfp.load_inputs()
    if radius_km is None:
        r = None
        try:
            st = game_presets.state_for(name)
            r = float(st.get("BASE_DATA.radius") or 0) * 20.0 / 1000.0
        except Exception:
            r = None
        if not r:
            row = _dataset_rows().get(name)
            r, _mark = _dvalue(row, "BASE_DATA.radius") if row else (None, None)
        if not r:
            raise _Err("不知道 %s 的半径，给一个 radius_km" % name, field="radius_km",
                       fix="真实半径（km）；或换成命名录里有记录的天体名",
                       example='suggest_landmarks(name="Ganymede", radius_km=2634.1)')
        radius_km = float(r)
    body = {"name": str(name).upper(), "R": float(radius_km)}
    lms = bfp.landmarks_for(body, ins, top=top)
    if not lms:
        have = sorted((ins.get("nomen") or {}).get("by_body", {}))
        near = [h for h in have if str(name).upper()[:4] in h][:6]
        return {"name": name, "landmarks": [], "note": "IAU 命名录里没有这个天体的地貌记录",
                "maybe_you_mean": near,
                "next": "换个天体名，或直接问用户要地名（LANDMARKS 只当视觉标签）"}
    return {"name": name, "radius_km": radius_km, "count": len(lms), "landmarks": lms,
            "usage": "把 landmarks 原样填进 LANDMARKS（度制；跨度 = endAngle − startAngle，跨 0° 时 +360）",
            "note": "角度口径：盘面中心是北冰洋、最外圈是赤道（用地名经度定角度）；"
                    "只用直径最大的前 %d 个（原版一颗也才 3~12 个地名）" % top,
            "next": "填进 state 后 build；或 render_preview 看轮廓（地标本身画在圆盘图上）"}


def _ring_rgb(value, field):
    pass
    if isinstance(value, str):
        s = value.strip().lstrip("#")
        if len(s) == 6:
            try:
                return tuple(float(int(s[i:i + 2], 16)) for i in (0, 2, 4))
            except ValueError:
                pass
    if isinstance(value, (list, tuple)) and len(value) == 3:
        try:
            return tuple(float(c) for c in value)
        except (TypeError, ValueError):
            pass
    raise _Err("颜色要写成 [r,g,b]（0~255）或 \"#rrggbb\"", field=field,
               example='ring_profile(planet_radius=2911600, color=[210,190,160])')


def _ring_color_points(value):
    pass
    out = []
    for item in value or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise _Err("color_points 要写成 [[位置, [r,g,b]], …]（位置 0~1）",
                       field="color_points",
                       example='ring_profile(planet_radius=2911600, '
                               'color_points=[[0,[190,170,140]],[1,[150,140,130]]])')
        try:
            u = float(item[0])
        except (TypeError, ValueError):
            raise _Err("color_points 的位置必须是数字（0~1）", field="color_points",
                       example='ring_profile(planet_radius=2911600, color_points=[[0,[190,170,140]]])') from None
        out.append((u, _ring_rgb(item[1], "color_points")))
    return out


def tool_ring_profile(args):
    pass
    preset_name = str(args.get("preset") or rings.PRESET_NAME)
    if preset_name not in rings.PRESETS:
        raise _Err("没有这个预设：%s" % preset_name, field="preset",
                   fix="可选：%s" % "、".join(rings.preset_names()),
                   example='ring_profile(planet_radius=2911600, preset="木星薄纱环（示意）")')
    preset = rings.PRESETS[preset_name]

    def opt(key, default=None):
        v = args.get(key)
        return default if v is None else v

    r = args.get("planet_radius")
    inner, outer = args.get("inner_radius"), args.get("outer_radius")
    if inner is None and outer is None:
        if not r:
            raise _Err("给 planet_radius（配置口径米），或直接给 inner_radius + outer_radius",
                       field="planet_radius",
                       example='ring_profile(planet_radius=2911600)')
        inner, outer = rings.suggest_radii(float(r), preset_name)
    elif inner is None or outer is None:
        raise _Err("inner_radius / outer_radius 要么都给，要么都不给（用 planet_radius 按预设比例算）",
                   field="inner_radius/outer_radius",
                   example='ring_profile(planet_radius=2911600)')
    inner, outer = float(inner), float(outer)
    if inner <= 0 or outer <= inner:
        raise _Err("半径不合法：要 0 < inner < outer", field="inner_radius/outer_radius",
                   example='ring_profile(planet_radius=2911600)')

    seed = int(opt("seed", rings.DEFAULT_SEED))
    if args.get("points"):
        try:
            pts = [(float(u), float(v)) for u, v in args["points"]]
        except (TypeError, ValueError):
            raise _Err("points 要写成 [[位置, 亮度], …]（都是 0~1）", field="points",
                       example='ring_profile(planet_radius=2911600, points=[[0,0],[0.5,0.8],[1,0]])') from None
    else:
        pts = [(float(u), float(v)) for u, v in preset["points"]]
    if len(pts) < 2:
        raise _Err("至少要两个控制点（内圈、外圈）", field="points")

    bright = float(opt("brightness", 1.0))
    if bright != 1.0:
        pts = [(u, max(0.0, min(1.0, v * bright))) for u, v in pts]
    ringlets = int(opt("ringlets", 0) or 0)
    if ringlets:
        pts = rings.add_ringlets(pts, count=ringlets, seed=seed)

    gaps = args.get("gaps") or []
    if gaps:
        clean = []
        for g in gaps:
            if not isinstance(g, (list, tuple)) or len(g) not in (2, 3):
                raise _Err("gaps 的元素要写成 [起始, 结束] 或 [起始, 结束, 软度]（0~1）",
                           field="gaps",
                           example='ring_profile(planet_radius=2911600, gaps=[[0.66, 0.67]])')
            try:
                clean.append(tuple(float(x) for x in g))
            except (TypeError, ValueError):
                raise _Err("gaps 的位置必须是数字（0~1）", field="gaps",
                           example='ring_profile(planet_radius=2911600, gaps=[[0.66, 0.67]])') from None
        pts = rings.apply_gaps(pts, clean)

    color = (_ring_rgb(args["color"], "color") if args.get("color") is not None
             else tuple(preset["color"]))
    custom_ramp = args.get("color_points") is not None
    ramp = _ring_color_points(args["color_points"]) if custom_ramp else preset["color_points"]

    width = max(64, min(int(opt("width", 2048)), 4096))
    height = max(1, min(int(opt("height", 32)), 256))
    stri = max(0.0, float(opt("striation", preset["striation"])))
    cells = max(2, int(opt("striation_cells", preset["cells"])))
    octaves = max(1, min(int(opt("octaves", preset["octaves"])), 8))
    bias = float(opt("striation_bias", preset["bias"]))
    bias = max(0.0, min(1.0, bias))
    fade = max(0.0, float(opt("fade", preset["fade"])))
    profile = rings.build_profile(width=width, points=pts, seed=seed, striation=stri,
                                  striation_cells=cells, striation_octaves=octaves,
                                  striation_bias=bias, fade=fade)

    compact = ";".join("%g,%g" % (round(u, 4), round(v, 3)) for u, v in pts)
    out = {"preset": preset_name, "preset_note": preset.get("note"),
           "inner_radius": round(inner), "outer_radius": round(outer),
           "inner_over_planet": round(inner / float(r), 3) if r else None,
           "outer_over_planet": round(outer / float(r), 3) if r else None,
           "control_points": compact,
           "control_points_format": "u,v;u,v;…（u=0 内圈、1 外圈；v=亮度 0~1）",
           "point_count": len(pts),
           "striation": round(stri, 3), "striation_cells": cells, "octaves": octaves,
           "striation_bias": round(bias, 2), "fade": round(fade, 3),
           "seed": seed, "height": height,
           "ring_data_snippet": {"startRadius": round(inner), "endRadius": round(outer),
                                 "ringsTexture": "<你导出的贴图名>", "positionZ": 0.0,
                                 "mapColor": {"r": 0.8, "g": 0.7, "b": 0.5, "a": 0.2}},
           "note": ("剖面 = 控制点 + 线性插值：位置 0 = 内圈、1 = 外圈。"
                    "本预设内外比例 %.3fR ~ %.3fR；`mapColor.a` **不是整体不透明度**"
                    "（实机截图核对：环按贴图原亮度画）" % (preset["inner"], preset["outer"])),
           "next": ("write_png=true 出条带 PNG 到「生成星环/」，放进星球包 Texture Data/ 后"
                    "把文件名填进 RINGS_DATA.ringsTexture；配置片段见 ring_data_snippet")}
    if _as_bool(args.get("verbose")):
        out["control_points_pairs"] = [[round(u, 4), round(v, 3)] for u, v in pts]

    want_png = _as_bool(args.get("write_png"))
    want_preview = _as_bool(args.get("preview"))
    if want_png or want_preview:
        import importlib.util
        if importlib.util.find_spec("PIL") is None:
            raise _Err("没装 Pillow，出不了 PNG", code="env", fix="py -3.11 -m pip install pillow")
        out_dir = os.path.join(C.PROJECT_ROOT, "生成星环")
        os.makedirs(out_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        if want_png:
            png = rings.profile_to_png(profile, color, height=height, color_points=ramp)
            path = os.path.join(out_dir, "ring_profile_%s.png" % stamp)
            with open(path, "wb") as fh:
                fh.write(png)
            out["saved"] = _rel(path)
            out["png_bytes"] = len(png)
            out["png_size"] = [width, height]
        if want_preview:
            ir = inner / float(r) if r else preset["inner"]
            orr = outer / float(r) if r else preset["outer"]
            prev = rings.render_preview_png(profile, color, inner_ratio=ir, outer_ratio=orr,
                                            color_points=ramp, size=520, supersample=2)
            path = os.path.join(out_dir, "ring_preview_%s.png" % stamp)
            with open(path, "wb") as fh:
                fh.write(prev)
            out["preview_saved"] = _rel(path)
            out["preview_bytes"] = len(prev)
    return out


def _atmo_alpha_points(value):
    pass
    pts = []
    for item in value or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise _Err("alpha_points 要写成 [[位置, 浓度], …]（位置 0~1、浓度 0~1 或 0~255）",
                       field="alpha_points",
                       example='atmo_profile(planet_radius=314970, alpha_points=[[0,0],[0.8,0.2],[1,1]])')
        try:
            t, a = float(item[0]), float(item[1])
        except (TypeError, ValueError):
            raise _Err("alpha_points 的位置/浓度必须是数字", field="alpha_points",
                       example='atmo_profile(planet_radius=314970, alpha_points=[[0,0],[1,1]])') from None
        if a > 1.0:
            a /= 255.0
        pts.append((max(0.0, min(1.0, t)), max(0.0, min(1.0, a))))
    if len(pts) < 2:
        raise _Err("alpha_points 至少两个点（太空侧、贴地）", field="alpha_points")
    return sorted(pts)


def _atmo_color_points(value):
    pass
    pts = []
    for item in value or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise _Err("color_points 要写成 [[位置, [r,g,b]], …]（位置 0~1）",
                       field="color_points",
                       example='atmo_profile(planet_radius=314970, '
                               'color_points=[[0,[0,0,0]],[1,[139,193,241]]])')
        try:
            t = float(item[0])
        except (TypeError, ValueError):
            raise _Err("color_points 的位置必须是数字（0~1）", field="color_points") from None
        pts.append((max(0.0, min(1.0, t)), _ring_rgb(item[1], "color_points")))
    if len(pts) < 2:
        raise _Err("color_points 至少两个点（太空侧、贴地）", field="color_points")
    return sorted(pts)


def tool_atmo_profile(args):
    pass
    preset_name = str(args.get("preset") or atmo.PRESET_NAME)
    if preset_name not in atmo.RAW:
        raise _Err("没有这个预设：%s" % preset_name, field="preset",
                   fix="可选：%s" % "、".join(atmo.preset_names()),
                   example='atmo_profile(planet_radius=314970, preset="火星（原版 1:1）")')
    preset = atmo.RAW[preset_name]
    rows_n = max(2, min(int(args.get("rows") or len(preset["rows"])), 512))
    width = max(1, min(int(args.get("width") or 1), 256))
    planet_radius = float(args.get("planet_radius")
                          if args.get("planet_radius") is not None else preset["radius"])
    height_m = float(args.get("height_m")
                     if args.get("height_m") is not None else preset["height"])
    position_z = int(round(float(args.get("position_z")
                                 if args.get("position_z") is not None else preset["position_z"])))
    if planet_radius <= 0 or height_m <= 0:
        raise _Err("planet_radius / height_m 必须 > 0", field="planet_radius/height_m",
                   example='atmo_profile(planet_radius=314970, height_m=45000)')

    pa, pc = atmo.points_from_rows(preset["rows"])
    if args.get("alpha_points") is not None:
        pa = _atmo_alpha_points(args["alpha_points"])
    if args.get("color_points") is not None:
        pc = _atmo_color_points(args["color_points"])
    rows = atmo.build_rows(rows_n, pa, pc)

    out = {"preset": preset_name, "rows": len(rows), "texture_size": [width, len(rows)],
           "height_m": height_m, "position_z": position_z,
           "planet_radius": round(planet_radius),
           "height_over_radius": round(height_m / planet_radius, 4),
           "alpha_max": max(x[0] for x in rows),
           "config_snippet": {"ATMOSPHERE_VISUALS_DATA": {"GRADIENT": {
               "texture": "<你导出的贴图名>", "height": height_m,
               "positionZ": position_z, "heightDifficultyScale": {}}}},
           "note": ("贴图第 0 行 = 太空侧（透明）、最后一行 = 贴地（最浓）；把 PNG 放进"
                    "星球包 Texture Data/，GRADIENT.texture 填文件名（不含扩展名）。"
                    "GRADIENT.height 是光晕壳厚度（米），与贴图行数无关。")}
    if _as_bool(args.get("verbose")):
        out["alpha_points"] = ";".join("%g,%g" % (round(t, 4), round(a, 4)) for t, a in pa)
        out["color_points"] = ";".join(
            "%g,%d,%d,%d" % (round(t, 4), int(round(rgb[0])), int(round(rgb[1])), int(round(rgb[2])))
            for t, rgb in pc)

    want_png = _as_bool(args.get("write_png"))
    want_preview = _as_bool(args.get("preview"))
    if want_png or want_preview:
        import importlib.util
        if importlib.util.find_spec("PIL") is None:
            raise _Err("没装 Pillow，出不了 PNG", code="env", fix="py -3.11 -m pip install pillow")
        out_dir = os.path.join(C.PROJECT_ROOT, "生成大气")
        os.makedirs(out_dir, exist_ok=True)
        stem = "Atmo_Profile_%s" % time.strftime("%Y%m%d_%H%M%S")
        if want_png:
            png = atmo.rows_to_png(rows, width=width)
            path = os.path.join(out_dir, stem + ".png")
            with open(path, "wb") as fh:
                fh.write(png)
            out["saved"] = _rel(path)
            out["png_bytes"] = len(png)
            out["config_snippet"]["ATMOSPHERE_VISUALS_DATA"]["GRADIENT"]["texture"] = stem
        if want_preview:
            prev = atmo.render_preview_png(
                rows, planet_rgb=(120, 115, 105), size=520,
                height_ratio=height_m / planet_radius, supersample=2)
            path = os.path.join(out_dir, stem + "_preview.png")
            with open(path, "wb") as fh:
                fh.write(prev)
            out["preview_saved"] = _rel(path)
            out["preview_bytes"] = len(prev)
    return out


def tool_convert(args):
    pass
    mode = str(args.get("mode") or "").strip()
    vals = args.get("values")
    if vals is None and args.get("value") is not None:
        vals = [args["value"]]
    if not isinstance(vals, list) or not vals:
        raise _Err("给 value 或 values", field="value / values",
                   fix="例：mode=real2config, value=384400（真实 km → 配置 km？不，见下）",
                   example='convert(mode="config2real", values=[86500, 543495.5])')
    try:
        nums = [float(v) for v in vals]
    except (TypeError, ValueError):
        raise _Err("value 必须是数字（或数字数组）", field="values",
                   example='convert(mode="real2config", values=[1737.4])') from None
    D20 = {"Normal": 1.0, "Hard": 2.0, "Realistic": 20.0}
    D_ATM = {"Normal": 1.0, "Hard": 5.0 / 3.0, "Realistic": 10.0 / 3.0}
    D_CURVE = {"Normal": 1.0, "Hard": 1.5, "Realistic": 3.0}
    if mode in ("real2config", "config2real"):
        k = 1.0 / 20.0 if mode == "real2config" else 20.0
        out = [round(v * k, 6) for v in nums]
        unit = ("真实 → 配置（÷20；半径与轨道同一口径，含卫星）" if mode == "real2config"
                else "配置 → 真实（×20；真实难度下就等于现实值）")
    elif mode in ("km2m", "m2km"):
        k = 1000.0 if mode == "km2m" else 0.001
        out = [round(v * k, 6) for v in nums]
        unit = "km → m" if mode == "km2m" else "m → km"
    elif mode in ("day2s", "s2day"):
        k = 86400.0 if mode == "day2s" else 1.0 / 86400.0
        out = [round(v * k, 6) for v in nums]
        unit = "天 → 秒" if mode == "day2s" else "秒 → 天"
    elif mode in ("deg2rad", "rad2deg"):
        k = 3.141592653589793 / 180.0 if mode == "deg2rad" else 180.0 / 3.141592653589793
        out = [round(v * k, 8) for v in nums]
        unit = "度 → 弧度" if mode == "deg2rad" else "弧度 → 度"
    elif mode == "difficulty":
        diff = str(args.get("difficulty") or "Realistic").strip()
        kind = str(args.get("kind") or "radius").strip()
        table = {"radius": D20, "orbit": D20, "sma": D20, "atmosphere": D_ATM,
                 "atmosphere_height": D_ATM, "curve": D_CURVE, "gravity": None,
                 "soi": None}.get(kind)
        if table is None and kind not in ("gravity", "soi"):
            raise _Err("kind 取值：" + " / ".join(["radius", "orbit", "atmosphere", "curve", "gravity", "soi"]),
                       field="kind", example='convert(mode="difficulty", kind="atmosphere", difficulty="Realistic", value=30000)')
        if diff not in D20:
            raise _Err("difficulty 取 Normal / Hard / Realistic", field="difficulty",
                       example='convert(mode="difficulty", kind="radius", difficulty="Hard", value=86500)')
        k = 1.0 if table is None else table[diff]
        out = [round(v * k, 6) for v in nums]
        unit = ("%s 难度下 ×%s（%s）" % (diff, round(k, 6), kind)
                + ("；重力与 SOI 缺档 = 1.0，不随难度缩放" if table is None else ""))
    else:
        raise _Err("mode 不认识：" + (mode or "（空）"), field="mode",
                   fix="real2config / config2real / km2m / m2km / day2s / s2day / deg2rad / rad2deg / difficulty",
                   example='convert(mode="config2real", values=[86500])')
    res = {"mode": mode, "unit": unit, "input": nums, "output": out,
           "note": "本包口径：配置 = 真实 ÷ 20（半径与轨道、含卫星），所以真实难度 = 现实值"}
    if mode == "difficulty" and not _as_bool(args.get("verbose")):
        res["scale_used"] = "%s：×%s（%s）" % (str(args.get("difficulty") or "Realistic"),
                                             round(k, 6), str(args.get("kind") or "radius"))
    elif _as_bool(args.get("verbose")):
        res["scale_tables"] = {"半径/轨道": D20,
                               "大气高度": {kk: round(vv, 4) for kk, vv in D_ATM.items()},
                               "大气曲线": D_CURVE, "重力/SOI": "缺档 = 1.0（不缩放）"}
    elif mode in ("real2config", "config2real"):
        res["scale_note"] = "除数 20 是本包口径；引擎默认难度表是半径/轨道 ×1/×2/×20（verbose=true 看全表）"
    return res


def tool_session_status(_args):
    pass
    journal = _dep("journal")()
    builds = [x for x in journal["notes"] if x["kind"] == "build"]
    saves = [x for x in journal["notes"] if x["kind"] == "save"]
    packs = [x for x in journal["notes"] if x["kind"] == "build_pack"]
    written, seen = [], set()
    for x in saves:
        for p in (x.get("saved") if isinstance(x.get("saved"), list) else [x.get("saved")]):
            if p and p not in seen:
                seen.add(p)
                written.append(p)
    unresolved = [{"preset": x["preset"], "errors": x["errors"]}
                  for x in builds if x.get("errors")]
    draft = {}
    for x in journal["notes"]:
        if x.get("kind") == "build" and not x.get("errors"):
            draft[x.get("preset")] = x.get("draft_name")
    fresh, fresh_probs = _dep("freshness")()
    out = {"call_count": journal.get("calls", 0),
            "process": fresh,
            "drafts": {"count": len(draft),
                       "items": [{"preset": k, "name": v} for k, v in draft.items()],
                       "note": "这些是 build 过且没有 errors 的草稿；"
                               "save(folder=.., from_session=true) 会把它们一次写成包"},
            "builds": [{"preset": x["preset"], "state_diff_keys": x.get("keys", []),
                        "errors": x.get("errors", 0), "warnings": x.get("warnings", 0)}
                       for x in builds[-8:]],
            "saves": [{"mode": x.get("mode"), "saved": x.get("saved")} for x in saves[-8:]],
            "written_files": written[-12:],
            "build_packs": [{"folder": x.get("folder"), "bodies": x.get("bodies")} for x in packs[-3:]],
            "unresolved_errors": unresolved[-5:],
            "note": "只记本进程（一个 MCP 会话）的流水，最多 200 条；渲染缓存/去重另有记账",
            "next": "接着改就 load_planet / lookup_planet；要体检 audit_pack"}
    if fresh_probs:
        out["problems"] = fresh_probs
        out["note"] += "；process.stale=true 表示本进程跑的是旧代码，先重启服务再下结论"
    return out


EXTRA_TOOLS_2 = [
    {"name": "verify_realism",
     "description": ("**现包 vs 权威数据集对账**（只读）：配置×20 应当等于数据集现实值"
                     "（半径/轨道）、重力直接相等；返回不一致清单 + 数据集 mark（实测/推导/占位）"
                     " + 不在数据集里的天体"),
     "inputSchema": {"type": "object", "properties": {
         "folder": {"type": "string", "description": "包名（不给就列出来）"},
         "tolerance": {"type": "number", "default": 0.02,
                       "description": "相对容差（默认 2%；重力按 5% 判）"},
         "verbose": {"type": "boolean", "default": False,
                     "description": "true = 列出全部「不在数据集里」的名字"}}}},
    {"name": "suggest_landmarks",
     "description": ("按 IAU 行星命名录给某颗天体生成**真实地名**（LANDMARKS）：按地貌直径取前 top 个，"
                     "经度定角度（盘面中心是北冰洋，用地名经度、丢纬度），跨度为负时自动处理。"
                     "与出包脚本同一套口径，只读"),
     "inputSchema": {"type": "object", "required": ["name"], "properties": {
         "name": {"type": "string", "description": "天体名（IAU 命名录里的名字，如 Ganymede）"},
         "top": {"type": "integer", "default": 12},
         "radius_km": {"type": "number", "description": "真实半径（km）；不给就从原版预设/数据集找"}}}},
    {"name": "ring_profile",
     "description": ("星环剖面（横向 1D，左端 = 内圈）：按预设给控制点/配色/建议半径与可贴配置；"
                     "gaps 挖缝（自动补边界）、striation 细纹、fade 淡出、ringlets 撒窄环列；"
                     "write_png 出条带、preview 出俯视图（都落「生成星环/」）；"
                     "控制点默认单串 u,v;…，verbose=true 给成对数组"),
     "inputSchema": {"type": "object", "properties": {
         "planet_radius": {"type": "number", "description": "配置口径半径（米）；给了就按预设比例算建议半径"},
         "inner_radius": {"type": "number"}, "outer_radius": {"type": "number"},
         "preset": {"type": "string", "enum": list(rings.PRESETS),
                    "description": "预设（默认土星 1:1 实测）"},
         "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}},
                    "description": "自定义控制点 [[u,v],…]，覆盖预设"},
         "gaps": {"type": "array", "items": {"type": "array", "items": {"type": "number"}},
                  "description": "要挖的缝，如 [[0.66, 0.67]]（0~1；缝里没控制点也会补边界）"},
         "striation": {"type": "number", "description": "细纹强度（默认随预设；0 = 无）"},
         "striation_cells": {"type": "integer", "description": "细纹密度（默认随预设）"},
         "octaves": {"type": "integer", "description": "细纹倍频（默认随预设）"},
         "striation_bias": {"type": "number", "description": "1 = 只压暗（默认）、0 = 双向起伏"},
         "fade": {"type": "number", "description": "两端淡出比例"},
         "seed": {"type": "integer", "description": "细纹/环列种子"},
         "ringlets": {"type": "integer", "description": "撒 n 条窄环列（0 = 不撒）"},
         "color": {"type": "array", "items": {"type": "number"},
                   "description": "单色 [r,g,b]（默认随预设）"},
         "color_points": {"type": "array",
                          "items": {"type": "array", "items": {"type": "number"}},
                          "description": "径向配色 [[u,[r,g,b]],…]（默认随预设）"},
         "height": {"type": "integer", "default": 32, "description": "贴图行数"},
         "preview": {"type": "boolean", "default": False, "description": "另出俯视预览 PNG"},
         "brightness": {"type": "number", "default": 1.0},
         "width": {"type": "integer", "default": 2048, "description": "剖面点数（贴图宽度）"},
         "verbose": {"type": "boolean", "default": False,
                     "description": "true = 控制点给成对数组（默认是单串，省 token）"},
         "write_png": {"type": "boolean", "default": False,
                       "description": "true = 写条带 PNG 到「生成星环/」"}}}},
    {"name": "atmo_profile",
     "description": ("大气光晕贴图（GRADIENT，原版 Atmo_* 那种竖向渐变）：9 个原版 1:1 预设 + "
                     "浓度折线/任意位置色标；选预设不改时逐行等于原版。返回 GRADIENT 配置片段，"
                     "write_png 出 1×N PNG、preview 出圆盘光晕图（都落「生成大气/」）"),
     "inputSchema": {"type": "object", "properties": {
         "preset": {"type": "string", "enum": list(atmo.RAW),
                    "description": "预设（默认地球 1:1）"},
         "alpha_points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}},
                          "description": "浓度折线 [[位置,浓度],…]（0~1；浓度也收 0~255）"},
         "color_points": {"type": "array", "items": {"type": "array"},
                          "description": "色标 [[位置,[r,g,b]],…]（默认随预设）"},
         "rows": {"type": "integer", "description": "贴图行数（默认随预设，30~49）"},
         "width": {"type": "integer", "default": 1, "description": "贴图宽度（原版多是 1）"},
         "height_m": {"type": "number", "description": "GRADIENT.height（光晕壳厚度，米）"},
         "position_z": {"type": "number", "description": "GRADIENT.positionZ（默认随预设）"},
         "planet_radius": {"type": "number", "description": "配置口径半径；只用于预览比例"},
         "write_png": {"type": "boolean", "default": False,
                       "description": "写 1×N PNG 到「生成大气/」"},
         "preview": {"type": "boolean", "default": False, "description": "写圆盘光晕预览图"},
         "verbose": {"type": "boolean", "default": False,
                     "description": "true = 附完整折线/色标"}}}},
    {"name": "convert",
     "description": ("单位与难度换算（纯函数）：real2config/config2real（÷20/×20）、km2m/m2km、"
                     "day2s/s2day、deg2rad/rad2deg、difficulty（配置值 × 该难度倍率，"
                     "半径/轨道 ×1/×2/×20、大气 ×1/1.667/3.333、曲线 ×1/1.5/3；"
                     "verbose=true 才附完整难度表）"),
     "inputSchema": {"type": "object", "required": ["mode"], "properties": {
         "mode": {"type": "string",
                  "enum": ["real2config", "config2real", "km2m", "m2km", "day2s", "s2day",
                           "deg2rad", "rad2deg", "difficulty"]},
         "value": {"type": "number"}, "values": {"type": "array", "items": {"type": "number"}},
         "difficulty": {"type": "string", "enum": ["Normal", "Hard", "Realistic"]},
         "kind": {"type": "string",
                  "enum": ["radius", "orbit", "atmosphere", "curve", "gravity", "soi"]},
         "verbose": {"type": "boolean", "default": False,
                     "description": "true = 附完整难度表（默认只给用到的那一行）"}}}},
    {"name": "session_status",
     "description": ("本会话流水（只读）：调用次数、build 过哪些（preset + state_diff 键 + 剩余错误）、"
                     "save 写出到哪、出过哪些包、还没解决的 errors。"
                     "上下文被压缩后先问一句就能知道'我刚做到哪了'"),
     "inputSchema": {"type": "object", "properties": {}}},
]

EXTRA_EXAMPLES_2 = {
    "verify_realism": '例: verify_realism(folder="太阳系全拓展包") → 看不一致清单；先 audit_pack 查包内自洽',
    "suggest_landmarks": '例: suggest_landmarks(name="Ganymede") → 拿 landmarks 填进 LANDMARKS',
    "ring_profile": '例: ring_profile(planet_radius=2911600, preset="木星薄纱环（示意）", write_png=True)',
    "atmo_profile": '例: atmo_profile(planet_radius=314970, preset="火星（原版 1:1）", write_png=True)',
    "convert": '例: convert(mode="config2real", values=[86500, 543495.5])',
    "session_status": '例: session_status() → 本会话 build/save 流水与未解决的 errors',
}

EXTRA_HANDLERS_2 = {
    "verify_realism": tool_verify_realism,
    "suggest_landmarks": tool_suggest_landmarks,
    "ring_profile": tool_ring_profile,
    "atmo_profile": tool_atmo_profile,
    "convert": tool_convert,
    "session_status": tool_session_status,
}


EXTRA_TOOLS.extend(EXTRA_TOOLS_2)
EXTRA_EXAMPLES.update(EXTRA_EXAMPLES_2)
EXTRA_HANDLERS.update(EXTRA_HANDLERS_2)


def tool_stats(args):
    pass
    from sfs_generator import stats as _stats
    what = str(args.get("what") or "coverage").strip().lower()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def _need_dataset(exc):
        return _Err(str(exc), code="not_found",
                    fix="stats 依赖作者自用的研究数据；纯 MCP 导出包不带。"
                        "查字段用 get_schema()，体检已有包用 audit_pack")

    if what == "coverage":
        try:
            out = _stats.coverage(root)
        except RuntimeError as e:
            raise _need_dataset(e) from e
        out["next"] = ("按标记看哪个维度最缺；要名单用 what=roster，"
                       "例如 rule='BASE_DATA.radius=实测,论文'")
        return out
    if what == "roster":
        rule = str(args.get("rule") or "").strip()
        if not rule:
            raise _Err("roster 要给 rule（枚举式口径）", field="rule",
                            fix="形如 `字段=允许的标记,逗号隔开;另一字段=…!要排除的标记`",
                            example='stats(what="roster", rule="BASE_DATA.radius=实测,论文,推导,模型'
                                    ';BASE_DATA.gravity=实测,论文")')
        try:
            limit = int(args.get("limit") or 20)
        except (TypeError, ValueError):
            limit = 20
        try:
            out = _stats.roster(root, rule, limit=max(1, min(limit, 400)))
        except RuntimeError as e:
            raise _need_dataset(e) from e
        out["next"] = "excluded_sample 是每颗落选的原因（可复核）；要全量就加大 limit"
        return out
    raise _Err("what 只支持 coverage / roster", field="what",
                    fix="要覆盖率用 coverage；要按口径筛名单用 roster（需给 rule）",
                    example='stats(what="coverage")')


EXTRA_TOOLS += [{
    "name": "stats",
    "description": "只读统计（覆盖率 / 按口径筛名单）例: stats(what=\"coverage\")；"
                   "roster 传 rule=\"字段=标记,标记!排除标记\"",
    "inputSchema": {"type": "object", "required": ["what"], "properties": {
        "what": {"type": "string"}, "rule": {"type": "string"}}},
}]
EXTRA_HANDLERS["stats"] = tool_stats


def tool_orientation(args):
    pass
    return {
        "what": "SFS 1.6 自定义星球配置生成器：纯函数配置/校验/出包 + 无头渲染；零网络",
        "workflow": [
            "orientation()（本屏）→ get_schema() 查字段（默认索引，细节 page=/fields=）"
            "→ apply_preset/build → validate",
            "→ save(folder=.., pack=[..]) 出包 → audit_pack 体检 → render_system_map 看结构",
        ],
        "pack_layout": {
            "<包>/Planet Data/<天体名>.txt": "游戏只读这里；文件名就是天体名",
            "<包>/Texture Data/*.png": "自定义贴图；配置里写文件名（去扩展名）",
            "<包>/Heightmap Data/*.txt": "自定义高度 LUT（可选）",
            "<包>/Import_Settings.txt": "includeDefaultPlanets / includeDefaultHeightmaps / includeDefaultTextures",
            "<包>/Version.txt": "1.6.00.16",
            "<包>/Space_Center_Data.txt":
                "出生点：address（包内天体名）/ angle（度）/ position_LaunchPad{horizontalPosition, height}",
        },
        "must_know": [
            "配置值 = 真实值 ÷ 20（Realistic ×20）；难度缩放字段留空 = 引擎默认 ×1/×2/×20",
            "SOI = 半长轴 × (自身质量 ÷ 母天体质量)^0.4 × multiplierSOI；"
            "质量 = 重力 × 半径²（游戏 .Kepler::GetSphereOfInfluence，比值与难度无关）；"
            "轨道远拱点必须落在母 SOI 内",
            "根节点恒星严禁 ORBIT_DATA；**一个包只能有一个根节点**（无 ORBIT_DATA 的天体）。"
            "多恒星系：留一颗当根，其余恒星带 ORBIT_DATA、parent=根、半长轴放到很远绕根公转；"
            "两个无轨道恒星的包能加载但会叠在同一位置",
            "恒星可带 TERRAIN_DATA（地形不受光照，贴图位置对时原色全亮）；WATER/FRONT_CLOUDS/RINGS 未验证",
            "贴图放包的 Texture Data/（不是 Mods/Custom_Assets/Texture Packs）；名字查不到 → 渲染成 1×1 黑",
            "球体贴图是正视圆球（多为北极俯视：圆心=北极、圆周=赤道；少数是侧面视角），"
            "不是经纬展开图；地面颜色只取贴图上半径 |cutout|/2 的一圈（详见指南 TERRAIN_TEXTURE_DATA）",
            "贴图画成方图里的一颗球（球盘顶满四边、四角不透明底色），不是地图；"
            "cutout 圆必须整个落在实体内（裁图/验收步骤见 guide_search('贴图制作')）",
            "用户说「随便做几个」不是让你复制原版：不要拿原版预设只换轨道/名字交付——"
            "原版贴图辨识度高、与母体强绑定，一眼能看出来源。新天体至少改半径/重力/星图颜色，"
            "外观用 render_texture() 或自定义贴图；确实要复刻原版就明确标注「复刻」",
            "includeDefaultPlanets=false 时包里没有原版天体；出生点用 save(space_center={...})，"
            "缺省自动挑包内可着陆的天体",
            "细节层坡度 = 振幅 × LUT 陡度 ÷ 平铺尺寸，>1 在游戏里是锯齿；高度合计 ≤ 该难度半径 10%",
            "自定义高度图在 AddHeightMap 里写**完整文件名+扩展名**（HmTestA.txt / HmTestA.png）；"
            "内置 LUT 才写短名。短名只查内置表，游戏会报「无法找到高度图」",
            "程序化贴图 16 类（小行星/彗星/矮行星/岩石行星）用 texture_types() 看表、"
            "render_texture() 出 PNG+地形配方；圆外黑底、cutout 0.99，不含云/大气",
            "LANDMARKS 用度；flatZones.angle 用弧度；mapColor 分量 >1 只是通道顶满，不发光",
            "1.7 特有字段 BASE_DATA.displayNameOverride 目前无实际效果，只能写 null"
            "（留空 = 不写）；NaN 会变字符串、Null 不是合法 JSON",
        ],
        "where": {
            "字段语义/默认值": "get_schema()（默认索引；细节 page=/fields=，全量 detail=true）",
            "完整流程/验收": "包内 skills/sfs-planet-config/SKILL.md（先定半径/大气/贴图 → 按序改字段 → 出包验收）",
            "原文依据": "guide_search(toc=true) 先看目录，再 guide_search(query=..) / lines=\"a-b\"",
            "地形推荐": "recommend_terrain(radius) / suggest_terrain_lines(radius)",
            "轨道与 SOI": "orbit_calc(semi_major_axis=.., eccentricity=.., parent=..)",
            "时间加速": "orbit_calc(...).timewarp_if_longest（全系统最长周期决定档位）",
            "星环": "ring_profile(planet_radius=..)",
            "大气光晕": "atmo_profile(planet_radius=..)",
            "包内自洽": "audit_pack(folder=..)；看图 render_system_map / render_preview / contact_sheet",
            "贴图制作/裁图": "guide_search('贴图制作')；完整手册见包内 skills/sfs-planet-texture/SKILL.md",
            "程序化贴图": "texture_types() / render_texture(type=..) / texture_sheet()",
        },
        "note": "只读；字段先取索引（默认），要哪几个的 help 再 fields=[..] 点名",
        "next": "按 workflow 走；不知道字段先 get_schema()",
    }


EXTRA_TOOLS.append({
    "name": "orientation",
    "description": ("**上手总图**（只读）：包结构 + 必知规则（÷20、SOI、恒星允许段、"
                    "贴图目录）+ 去哪查；先读 例: orientation()"),
    "inputSchema": {"type": "object", "properties": {}},
})
EXTRA_HANDLERS["orientation"] = tool_orientation


def install(err_cls, deps=None):
    pass
    global _Err
    _Err = err_cls
    globals()["_Err"] = err_cls
    if deps:
        _DEPS.update(deps)
    return EXTRA_TOOLS, EXTRA_HANDLERS, EXTRA_EXAMPLES
