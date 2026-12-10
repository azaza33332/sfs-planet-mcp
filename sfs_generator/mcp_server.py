pass

import argparse
import base64
import collections
import difflib
import glob
import hashlib
import json
import math
import os
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfs_generator import (
    builders,
    game_presets,
    library,
    packio,
    presets_data,
    render,
    system_map,
    terrain_math,
    validation,
)
from sfs_generator import constants as C
from sfs_generator.fields import FIELDS
from sfs_generator.state import DictState

SERVER_INFO = {"name": "sfs-planet-generator", "version": C.APP_VERSION}
PROTOCOL_VERSION = "2024-11-05"
INSTRUCTIONS = (
    "本机 SFS 1.6 星球配置工具（离线，只读写本机）。"
    "先调 orientation() 读一屏包结构/必知规则/去哪查；"
    "字段用 get_schema()（默认索引，细节 page=/fields=，一次拿全 detail=true）；"
    "主流程 apply_preset → build(state=差异) → render_preview 看图 → save 出包；"
    "贴图/地形用 texture_types()、recommend_terrain()。"
)
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent_schema.json")


def _load_schema():
    try:
        with open(SCHEMA_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"error": f"schema 文件缺失或损坏，请运行 scripts/export_schema.py 重新生成: {e}"}


_LONG_NOTE_KEYS = ("post_processing_note", "terrain_note", "map_color_note", "difficulty_scale_note")


def tool_get_schema(args):
    pass
    schema = _load_schema()
    if "error" in schema:
        return schema
    args = args or {}

    want = args.get("fields")
    page = str(args.get("page") or args.get("group") or "").strip()
    if want or page:
        fields = schema.get("fields") or {}
        if isinstance(want, str):
            want = [want]
        if want:
            missing = [k for k in want if k not in fields]
            picked = {k: fields[k] for k in want if k in fields}
        else:
            picked = {k: v for k, v in fields.items()
                      if page and (v.get("page") == page or v.get("group") == page
                                   or page in str(v.get("page_title", "")))}
            missing = []
        out = {"fields": picked, "count": len(picked)}
        if missing:
            out["unknown_fields"] = missing
            out["hint"] = "未知字段名；用 get_schema() 取索引，或 get_schema(page=...) 按页取"
        return out

    if bool(args.get("detail")) and not bool(args.get("index")):
        return schema

    force = bool(args.get("fresh"))
    usage = schema.get("usage") or {}
    pages, enums = {}, {}
    for k, v in (schema.get("fields") or {}).items():
        pg = str(v.get("page_title") or v.get("page") or "其它")
        pages.setdefault(pg, []).append([k, v.get("label", "")])
        if v.get("choices"):
            enums[k] = v["choices"]
    index_payload = {"v": schema.get("schema_version"),
                     "pages": sorted({str(v.get("page_title") or "")
                                      for v in (schema.get("fields") or {}).values()})}
    dup, rec = _dedup_check("get_schema:index", index_payload, force)
    if dup:
        out = _unchanged_reply(rec, "要细节可直接点名：get_schema(page='地形') / "
                                    "get_schema(fields=['TERRAIN.formula.Normal'])")
        out["pages"] = index_payload["pages"]
        out["field_count"] = len(schema.get("fields") or {})
        return out
    shared_enums = {}
    for k in list(enums):
        for cat, vals in (schema.get("resource_lists") or {}).items():
            if vals and set(enums[k]) == set(vals):
                shared_enums[k] = cat
                del enums[k]
                break
    out = {
        "tool": schema.get("tool"),
        "schema_version": schema.get("schema_version"),
        "usage": {k: v for k, v in usage.items() if k not in _LONG_NOTE_KEYS},
        "field_count": sum(len(v) for v in pages.values()),
        "fields_by_page": pages,
        "enum_fields": enums,
        "enum_shared_with_resource_lists": shared_enums,
        "resource_lists": schema.get("resource_lists"),
        "preset_display_priority": schema.get("preset_display_priority"),
        "terrain_math": {k: v for k, v in (schema.get("terrain_math") or {}).items()
                         if k == "recommend_terrain"},
        "hint": ("fields_by_page = [键, 标签]；枚举值见 enum_fields，"
                 "enum_shared_with_resource_lists 的字段去 resource_lists 查同名表。"
                 "细节：page='地形' 或 fields=['TERRAIN.formula.Normal']；全量：detail=true（≈30k）"),
        "note_index": sorted((schema.get("notes") or {}).keys()),
        "next": "apply_preset(name=..) 取完整状态，或直接 build(preset=.., state={..}) 只交差异",
    }
    _dedup_mark("get_schema:index", index_payload)
    return out


def tool_recommend_terrain(args):
    try:
        rec = terrain_math.recommend_terrain(args["radius"])
    except (KeyError, TypeError, ValueError):
        raise ToolError("缺少或非法的 radius", field="radius",
                        fix="传星球半径（米），例如 86500 表示半径 86.5 km",
                        example="recommend_terrain(radius=86500)") from None
    rec["next"] = "把推荐值填进 TERRAIN.formula.* 再 build(preset=.., state=..)"
    return rec


def tool_suggest_terrain_lines(args):
    try:
        lines = terrain_math.suggest_terrain_lines(args["radius"])
    except (KeyError, TypeError, ValueError):
        raise ToolError("缺少或非法的 radius", field="radius",
                        fix="传星球半径（米）",
                        example="suggest_terrain_lines(radius=86500)") from None
    return {"lines": lines, "note": C.TERRAIN_NOTE,
            "next": "把行填进 state 的 TERRAIN.formula.Normal（多行用 \\n 连接）再 build；"
                    "要更细的颗粒就同时把平铺尺寸调小、振幅降下来（见 note 的坡度预算）",
            "example_state": {"TERRAIN.formula.Normal": "\n".join(lines)}}


def _any_preset_state(name):
    pass
    if game_presets.has(name):
        st = game_presets.state_for(name)
    else:
        try:
            st = presets_data.state_for(name)
        except KeyError:
            raise ToolError(f"未知预设 '{name}'", field="name",
                            fix=f"用原版星球名（{game_presets.names()}）或 自定义（空白模板）",
                            example='apply_preset(name="月球")') from None
    st["_next"] = (f'build(preset="{name}", state={{"要改的字段键": "新值"}}) 只提交差异；'
                   f'render_preview(preset="{name}") 先看形状')
    _dedup_mark(f"apply_preset:{name}", {"name": name})
    return st


def tool_apply_preset(args):
    name = args["name"]
    if not args.get("fresh"):
        dup, rec = _dedup_check(f"apply_preset:{name}", {"name": name})
        if dup:
            return _unchanged_reply(rec, "要完整状态再调一次本工具即可（或加 fresh=true）；"
                                         "也可以直接 build(preset=.., state=..) 只提交差异")
    return _any_preset_state(name)


_ORBIT_PREFIXES = ("ORBIT_DATA.", "ENABLE.ORBIT_DATA")


def _vanilla_clone_note(preset, keys):
    pass
    keys = [str(k) for k in keys]
    if not keys or not game_presets.has(str(preset)):
        return None
    if not all(k.startswith(_ORBIT_PREFIXES) for k in keys):
        return None
    return ("这次只改了轨道，其余字段与原版预设完全一样——等于把原版星球原样搬到新轨道。"
            "原版贴图辨识度很高，而且和母体强绑定；这样做出来一眼能认出来源。"
            "新天体至少改 BASE_DATA（半径/重力/星图颜色）和外观：换贴图，或用 "
            "texture_types()/render_texture() 生成一张；确实要复刻原版就明确标注。")


def tool_build(args):
    pass
    preset = args.get("preset", "地球")
    try:
        merged = _any_preset_state(preset)
    except ValueError:
        raise
    merged.pop("_next", None)
    overrides = args.get("state") or {}
    preset_state = dict(merged)
    if not isinstance(overrides, dict):
        raise ToolError("state 不是对象", field="state",
                        fix="state 是 {字段键: 新值} 的字典，键见 get_schema() 的 fields"
                            "（index=true 时是 fields_by_page）",
                        example='build(preset="月球", state={"BASE_DATA.radius": "86500"})')
    unknown = [k for k in overrides if k not in merged]
    did_you_mean = {}
    for k in unknown:
        near = difflib.get_close_matches(str(k), list(merged), 1, 0.6)
        if near:
            did_you_mean[k] = near[0]
    merged.update(overrides)
    keys = [str(k) for k in overrides]

    state = DictState(merged)
    data = builders.build_json(state)
    errors, warnings = validation.validate(data, validation.default_resource_lists())
    issues = [i for i in builders.find_invalid_inputs(state)
              if not any(str(i).startswith(u + ":") for u in unknown)]
    notes = _load_schema().get("notes") or {}
    out = {
        "errors": errors,
        "warnings_count": len(warnings),
        "invalid_inputs": issues,
        "unknown_keys": unknown,
        "hint": ("errors 必须修复（save 现在也会拦，不会带错写盘）；"
                 "invalid_inputs 是按默认值兜底的无效输入；unknown_keys 是字段表里没有的键；"
                 "warnings_struct 是指南建议（每条带 msg + field，不再另发一份纯字符串）。"
                 "要完整 JSON 再调一次 build(include_json=True)；"
                 "写出用 save(preset=.., state=..) —— 不必来回搬 JSON。"),
    }
    if did_you_mean:
        out["did_you_mean"] = did_you_mean
        out["hint"] += "；did_you_mean 是拼错键的近似建议（键名以字段表为准）"
    if getattr(errors, "struct", None):
        out["errors_struct"] = errors.struct[:8]
    if getattr(warnings, "struct", None):
        out["warnings_struct"] = warnings.struct[:12]
        if len(warnings) > 12:
            out["warnings_truncated"] = len(warnings) - 12
    else:
        out["warnings"] = warnings
    if any(k.startswith("TERRAIN") for k in keys):
        out["terrain_note"] = notes.get("terrain_note") or C.TERRAIN_NOTE
    if any(k.startswith("BASE_DATA.mapColor") for k in keys):
        out["map_color_note"] = notes.get("map_color_note") or C.MAP_COLOR_NOTE
    if any(k.startswith("POST_PROCESSING") for k in keys):
        out["post_processing_note"] = notes.get("post_processing_note") or C.POST_PROCESSING_NOTE
    try:
        r_base = float(str(preset_state.get("BASE_DATA.radius") or 0) or 0)
        r_new = float(str(merged.get("BASE_DATA.radius") or 0) or 0)
    except (TypeError, ValueError):
        r_base = r_new = 0.0
    touched_terrain = any(str(k).startswith("TERRAIN") for k in keys)
    if r_base > 0 and r_new > 0 and not touched_terrain and abs(r_new / r_base - 1.0) > 0.2:
        ratio = r_new / r_base
        out["terrain_rescale_note"] = (
            "半径从基准预设的 %s m 改成了 %s m（×%.2f），但地形公式**没有跟着缩放**："
            "公式里的振幅是固定米数，是按基准半径配的，所以现在起伏占半径的比例只有原来的 1/%.2f。"
            "要真实感的地貌就换一套按新半径算的公式："
            'suggest_terrain_lines(radius=%d)（可直接粘的行）或 recommend_terrain(radius=%d)；'
            "确实想要球面平地（气巨/纯色球）就忽略这条"
            % (f"{r_base:,.0f}", f"{r_new:,.0f}", ratio, ratio, int(r_new), int(r_new)))
        out["hint"] += "；terrain_rescale_note 是「改了大小没改地形」的提醒（不是错误）"
    if any(k.startswith(("BASE_DATA.radius", "BASE_DATA.gravity", "ORBIT_DATA."))
           or k.startswith("BASE_DATA.timewarp") for k in keys):
        out["scale_note"] = notes.get("difficulty_scale_note") or ""
    if args.get("include_json"):
        out["json"] = data
    diff = {k: v for k, v in overrides.items() if str(preset_state.get(k)) != str(v)}
    out["state_diff"] = diff
    out["preset"] = preset
    _clone = _vanilla_clone_note(preset, diff)
    if _clone:
        out["vanilla_clone_note"] = _clone
    _journal_record("build", preset=preset, keys=sorted(str(k) for k in diff),
                    errors=len(errors), warnings=len(warnings),
                    diff=diff, draft_name=args.get("draft_name"))
    out["next"] = (f'save(name="星球名", preset="{preset}", state=<state_diff>) 写出；'
                   f'render_preview(preset="{preset}", state=<state_diff>) 先看图；'
                   f'要完整 JSON 再 build(include_json=True)')
    _fixed_keys = ["hint", "next", "terrain_note", "map_color_note", "post_processing_note",
                   "scale_note", "terrain_rescale_note", "vanilla_clone_note"]
    _fixed = {k: out[k] for k in _fixed_keys if k in out}
    if _fixed:
        _dup, _rec = _dedup_check("build:fixed", _fixed, bool(args.get("fresh")))
        if _dup:
            for k in _fixed:
                out.pop(k, None)
            out["omitted_repeated"] = sorted(_fixed)
            out["omitted_hint"] = "这些固定块与上次一致，未重复发送；要全文再调一次或加 fresh=true"
        else:
            _dedup_mark("build:fixed", _fixed)

    if args.get("preview"):
        try:
            png, _info = render.render_planet_png(data, int(args.get("preview_size") or 512), ("Normal",))
            import base64 as _b64
            body = _json_text(out)
            return {"_content": [{"type": "image", "mimeType": "image/png",
                                  "data": _b64.b64encode(png).decode("ascii")},
                                 {"type": "text", "text": body}]}
        except Exception as exc:
            out["preview_error"] = f"{type(exc).__name__}: {exc}（要图请单独调 render_preview）"
    return out


def tool_validate(args):
    data = args.get("data")
    if not isinstance(data, dict):
        raise ToolError("data 不是对象", field="data",
                        fix="给 build(include_json=True) 的完整 JSON；"
                            "或直接用 save(preset=.., state=..) —— 它内部会先跑同样的校验",
                        example='validate(data=<build(include_json=True) 的 json>)')
    errors, warnings = validation.validate(data, validation.default_resource_lists())
    try:
        builders.dumps_strict(data)
    except ValueError as e:
        errors.append(f"输出 JSON 格式不合法: {e}")
    out = {"errors": errors, "warnings_count": len(warnings), "ok": not errors,
           "next": ("通过后 save(name=.., preset=.., state=..) 写出"
                    if not errors else "先按 errors 修 state 再 build（build 的 invalid_inputs/warnings "
                                       "就是同一套检查）")}
    if getattr(errors, "struct", None):
        out["errors_struct"] = errors.struct[:8]
    if getattr(warnings, "struct", None):
        out["warnings_struct"] = warnings.struct[:12]
        if len(warnings) > 12:
            out["warnings_truncated"] = len(warnings) - 12
    else:
        out["warnings"] = warnings
    return out


def _write_gate(data, label, force):
    pass
    errors, warnings = validation.validate(data, validation.default_resource_lists())
    try:
        builders.dumps_strict(data)
    except ValueError as e:
        errors = list(errors) + [f"输出 JSON 格式不合法: {e}"]
    if errors and not force:
        fld = {x["msg"]: x.get("field") for x in getattr(errors, "struct", [])}
        lines = [m + (f"（字段 {fld[m]}）" if fld.get(m) else "") for m in errors[:6]]
        raise ToolError(
            f"{label} 校验没通过（{len(errors)} 条）——已拒绝写出，一个文件都没写：\n  - "
            + "\n  - ".join(lines),
            code="validation_failed", field="preset / state / data",
            fix="按上面的 errors 修 state 再 save；确实要带错写出（例如故意做实验）传 force=true",
            example='save(name="月球改", preset="月球", state={"BASE_DATA.radius": "86500"})')
    return errors, warnings


def _save_receipt(data, name, errors, warnings):
    pass
    b = data.get("BASE_DATA") or {}
    o = data.get("ORBIT_DATA") or {}
    return {"name": name,
            "radius": b.get("radius"), "gravity": b.get("gravity"),
            "parent": o.get("parent"),
            "has_terrain": bool((data.get("TERRAIN_DATA") or {}).get("terrainFormulaDifficulties")),
            "has_atmosphere": bool(data.get("ATMOSPHERE_PHYSICS_DATA") or {}),
            "validation": {"errors_count": len(errors), "warnings_count": len(warnings)}}


def _existing_info(path):
    pass
    if not os.path.exists(path):
        return None
    try:
        st = os.stat(path)
        return {"previous_mtime": _fmt_mtime(st.st_mtime),
                "previous_kb": round(st.st_size / 1024.0, 1)}
    except OSError:
        return {"previous_mtime": None, "previous_kb": None}


def _apply_space_center_report(out, rep):
    pass
    if rep.get("space_center"):
        out["space_center"] = rep["space_center"]
        out["space_center_mode"] = rep.get("space_center_mode")
        out["space_center_note"] = {
            "inferred": "未指定出生点 → 自动挑了包内一颗可着陆天体，高度按 Normal 地形估；"
                        "要精确就传 space_center={address, angle, height}",
            "repaired": "原出生点指向包外（旧版写死的 Earth），整包重写时已自动改成包内天体",
        }.get(rep.get("space_center_mode"), "出生点已按 space_center 写入 Space_Center_Data.txt")
    if rep.get("space_center_broken"):
        out["space_center_warning"] = (
            "包里的出生点仍指向包外（旧值 %r）；传 space_center 指定包内天体，"
            "或整包重写让它自动修" % rep["space_center_broken"].get("address"))
    return out


def _space_center_arg(args):
    pass
    sc = args.get("space_center")
    if sc is None or sc == "":
        return None
    if isinstance(sc, str):
        return {"address": sc}
    if isinstance(sc, dict):
        return sc
    raise ToolError("space_center 要给对象或星球名", field="space_center",
                    fix='例: space_center={"address": "主星-1号行星", "angle": 90}',
                    example='save(folder="我的星系", space_center={"address": "主星-1号行星"})')


def _pack_roots(folder, items):
    pass
    base = os.path.join(library.library_dir(), library._safe_name(folder), "Planet Data")
    bodies = {}
    if os.path.isdir(base):
        for path in glob.glob(os.path.join(base, "*.txt")):
            try:
                with open(path, encoding="utf-8") as fh:
                    bodies[os.path.splitext(os.path.basename(path))[0]] = json.load(fh)
            except (OSError, ValueError):
                continue
    for name, data in items:
        bodies[name] = data
    return [name for name, data in bodies.items()
            if not (data.get("ORBIT_DATA") or {}).get("parent")]


def _reject_multiple_roots(folder, items, allow=False):
    pass
    roots = _pack_roots(folder, items)
    if len(roots) <= 1:
        return roots
    if allow:
        return roots
    raise ToolError(
        f"这个包有 {len(roots)} 个根节点（{'、'.join(roots[:5])}）：游戏里两个根也能加载，"
        "但会叠在同一位置；一个包只应有一个根节点。",
        field="pack",
        fix="留一颗当根（不写 ORBIT_DATA）；其余恒星改成普通天体：带 ORBIT_DATA、"
            "parent=根节点、半长轴放到很远，让它们绕根公转。"
            "确实就是要多个根（明知会重叠）才传 allow_multiple_roots=true",
        example='save(folder="我的星系", pack=[{"name":"主星","preset":"太阳"},'
                '{"name":"伴星","preset":"太阳","state":{"ORBIT_DATA.parent":"主星",'
                '"ORBIT_DATA.semiMajorAxis":"5e12"}}])')


def _multi_root_warning(roots):
    return ("已按 allow_multiple_roots=true 写出 %d 个根节点（%s）：游戏能加载，"
            "但它们会叠在同一位置。除明确要做重叠演示外，正确做法是只留一个根，"
            "其余恒星带 ORBIT_DATA、parent=根、半长轴放到很远。"
            % (len(roots), "、".join(roots[:5])))



def _merge_with_space(items, folder, sc, report):
    pass
    try:
        return library.merge_to_pack(items, folder, space_center=sc, report=report)
    except ValueError as exc:
        if sc is not None and "space_center" in str(exc):
            raise ToolError(f"出生点写不进去：{exc}", field="space_center",
                            fix="address 必须是本包 Planet Data 里的天体名；"
                                "也可以不给 space_center，让工具自动挑包内可着陆的天体",
                            example='save(folder="我的星系", space_center={"address": "某颗行星"})') from None
        raise


def tool_save(args):
    pass
    force = _as_bool(args.get("force"))
    pack = args.get("pack")
    if isinstance(pack, list) and pack:
        items, warns, errs, clone_notes = [], {}, {}, {}
        for it in pack:
            if not isinstance(it, dict):
                raise ToolError("pack 的元素必须是对象", field="pack",
                                fix='每个元素形如 {"name": "木卫一", "preset": "月球", "state": {...}}',
                                example='save(folder="我的星系", pack=[{"name":"A","preset":"月球"},'
                                        '{"name":"B","preset":"火星"}])')
            n = str(it.get("name") or "").strip()
            if not n:
                raise ToolError("pack 里有元素缺 name", field="pack[].name",
                                fix="每颗都要给文件名（游戏里文件名就是天体名）")
            d = it.get("data")
            if not isinstance(d, dict):
                d = tool_build({**{k: it[k] for k in ("preset", "state") if k in it},
                                "include_json": True})["json"]
                _clone = _vanilla_clone_note(it.get("preset", ""),
                                             (it.get("state") or {}).keys())
                if _clone:
                    clone_notes[n] = _clone
            try:
                _e, _w = _write_gate(d, f"「{n}」", force)
            except ToolError as exc:
                exc.fix = (f"改好「{n}」再重跑（这一批 {len(pack)} 颗一个文件都没写）；"
                           + (exc.fix or ""))
                raise
            if _w:
                warns[n] = _w[:3]
            items.append((n, d))
        folder = str(args.get("folder", "").strip()) or "星球包"
        _roots = _reject_multiple_roots(folder, items, _as_bool(args.get("allow_multiple_roots")))
        sc_rep = {}
        saved = _merge_with_space(items, folder, _space_center_arg(args), sc_rep)
        _journal_record("save", mode="pack", saved=library._rel_paths(saved) if hasattr(library, "_rel_paths")
                        else saved, names=[n for n, _d in items])
        out = {"saved": saved, "mode": "pack", "count": len(saved),
               "summary": [_save_receipt(d, n, [], []) for n, d in items],
               "layout": f"星球输出/{folder}/Planet Data/*.txt + Import_Settings.txt（游戏读的就是这个布局）",
               "next": f'整包已写入 星球输出/{folder}/，可整个文件夹放进游戏的 Custom Solar Systems/；'
                       f'看图用 render_system_map(system="{folder}")，体检用 audit_pack(folder="{folder}")'}
        _apply_space_center_report(out, sc_rep)
        if len(_roots) > 1:
            out["multi_root_warning"] = _multi_root_warning(_roots)
        if clone_notes:
            out["vanilla_clone_note_by_body"] = clone_notes
        if warns:
            out["warnings_by_body"] = warns
            out["warnings_note"] = "这些是指南建议/阈值提示，不阻断写出"
        if force and errs:
            out["forced"] = True
        return out

    if _as_bool(args.get("from_session")):
        folder = str(args.get("folder", "")).strip() or "草稿包"
        drafts, seen = [], {}
        for rec in _SESSION["notes"]:
            if rec.get("kind") != "build" or rec.get("errors"):
                continue
            seen[rec["preset"]] = rec
        for preset_name, rec in seen.items():
            drafts.append((rec.get("draft_name"), preset_name, rec.get("diff") or {}))
        if not drafts:
            return {"mode": "from_session", "count": 0, "folder": folder,
                    "note": "本会话还没有成功的 build 草稿（有 errors 的不算）",
                    "next": '先 build(preset=.., state=.., draft_name="名字") 攒几颗，再 save(folder=.., from_session=true)'}
        names = [str(x) for x in (args.get("draft_names") or [])]
        items, report = [], []
        for i, (draft_name, preset_name, diff) in enumerate(drafts):
            nm = draft_name or (names[i] if i < len(names) else None) or f"{preset_name}{i + 1}"
            d = tool_build({"preset": preset_name, "state": diff, "include_json": True})["json"]
            _e, _w = _write_gate(d, f"草稿「{nm}」", force)
            items.append((nm, d))
            report.append({"name": nm, "from_preset": preset_name,
                           "state_diff_keys": sorted(str(k) for k in diff),
                           "warnings": len(_w)})
        _roots = _reject_multiple_roots(folder, items, _as_bool(args.get("allow_multiple_roots")))
        sc_rep = {}
        saved = _merge_with_space(items, folder, _space_center_arg(args), sc_rep)
        out = {"mode": "from_session", "folder": folder, "count": len(saved),
               "bodies": report, "saved": saved,
               "note": "本会话的草稿（同一预设只写最后一次；有 errors 的草稿不写）；"
                       "名字来自 build 的 draft_name / draft_names / 预设名+序号",
               "next": f'audit_pack(folder="{folder}") 体检；render_system_map(system="{folder}") 看结构'}
        _apply_space_center_report(out, sc_rep)
        if len(_roots) > 1:
            out["multi_root_warning"] = _multi_root_warning(_roots)
        return out

    data = args.get("data")
    if not isinstance(data, dict) and (args.get("state") or args.get("preset")):
        data = tool_build({**{k: args[k] for k in ("preset", "state") if k in args},
                           "include_json": True})["json"]
    if not isinstance(data, dict):
        raise ToolError("没有可写出的数据", field="data / preset+state",
                        fix="给 data（build(include_json=True) 的产物），"
                            "或给 preset+state 让 save 自己构建（省 token，推荐）",
                        example='save(name="月球改", preset="月球", state={"BASE_DATA.radius": "86500"})')
    name = str(args.get("name", "")).strip()
    folder = str(args.get("folder", "")).strip()
    legacy_path = str(args.get("path", "")).strip()
    if name and legacy_path:
        raise ToolError("name 与 path 只能给一个", field="name / path",
                        fix="直接导出给 name（推荐）；确实要用旧写法就只给 path",
                        example='save(name="我的月球", preset="月球", state={...})')

    errors, warnings = _write_gate(data, f"要写出的配置{'「' + name + '」' if name else ''}", force)

    mode = "merge" if folder else "direct"
    sc = _space_center_arg(args)
    if sc is not None and mode != "merge":
        raise ToolError("space_center 只对合并导出（folder=..）有意义",
                        field="space_center",
                        fix="给 folder 写成包；单独导出 .json 没有 Space_Center_Data.txt",
                        example='save(folder="我的星系", name="某颗", preset="月球", space_center="某颗")')
    sc_rep = {}

    if mode == "merge":
        _roots = _reject_multiple_roots(folder, [(name, data)],
                                        _as_bool(args.get("allow_multiple_roots")))
        prev = _existing_info(os.path.join(library.library_dir(), library._safe_name(folder),
                                           "Planet Data", library._safe_name(name) + ".txt"))
        saved = _merge_with_space([(name, data)], folder, sc, sc_rep)[0]
    elif name:
        prev = _existing_info(os.path.join(library.library_dir(), library._safe_name(name) + ".json"))
        saved = library.direct_export(data, name)
    else:
        legacy = legacy_path
        if not legacy:
            raise ToolError("缺少导出名", field="name",
                            fix="直接导出给 name；合并到包文件夹给 folder + name",
                            example='save(name="我的月球", preset="月球", state={...})')
        if not legacy.lower().endswith(".json"):
            raise ValueError("出于安全考虑只允许写出 .json 文件")
        prev = _existing_info(os.path.abspath(os.path.join(library.library_dir(), legacy)))
        saved = os.path.abspath(os.path.join(library.library_dir(), legacy))
        if not library.is_under_project_root(saved):
            raise ValueError("星球只能导出到项目根目录下（「星球输出/」）")
        os.makedirs(os.path.dirname(saved), exist_ok=True)
        with open(saved, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    _journal_record("save", mode=mode, saved=saved, names=[name] if name else [])
    out = {"saved": saved, "mode": mode,
           "summary": _save_receipt(data, name or None, errors, warnings),
           "note": ("导出仅限项目根目录「星球输出/」内；合并导出的包文件夹"
                    "（星球输出/<folder>/Planet Data/）可整个放入游戏的星球包目录使用。")}
    if not isinstance(args.get("data"), dict) and isinstance(args.get("state"), dict):
        clone_note = _vanilla_clone_note(args.get("preset", ""), args["state"].keys())
        if clone_note:
            out["vanilla_clone_note"] = clone_note
    _apply_space_center_report(out, sc_rep)
    if mode == "merge" and len(_roots) > 1:
        out["multi_root_warning"] = _multi_root_warning(_roots)
    if prev:
        out["overwrote"] = True
        out.update(prev)
    if warnings:
        out["warnings"] = warnings[:6]
        out["warnings_note"] = "指南建议/阈值提示，不阻断写出"
    if force and errors:
        out["forced"] = True
        out["errors"] = errors[:6]
        out["errors_note"] = "force=true 带上来的 errors：这份配置在游戏里可能不按预期表现"
    return out


_SCRIPT_MODULES = {}


_SERVER_STARTED_AT = time.time()


def _fmt_mtime(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else None


def _rel_to_root(path):
    try:
        return os.path.relpath(path, C.PROJECT_ROOT).replace("\\", "/")
    except ValueError:
        return os.path.abspath(path).replace("\\", "/")


def _git_head():
    pass
    root = C.PROJECT_ROOT
    try:
        import subprocess

        out = subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:
        pass
    try:
        head = open(os.path.join(root, ".git", "HEAD"), encoding="utf-8").read().strip()
        if head.startswith("ref: "):
            ref = head[5:]
            p = os.path.join(root, ".git", *ref.split("/"))
            if os.path.exists(p):
                return open(p, encoding="utf-8").read().strip()[:7]
            packed = os.path.join(root, ".git", "packed-refs")
            if os.path.exists(packed):
                for ln in open(packed, encoding="utf-8"):
                    if ln.rstrip().endswith(" " + ref):
                        return ln.split()[0][:7]
            return None
        return head[:7] or None
    except OSError:
        return None


def _code_newest_mtime():
    pass
    newest, newest_path = 0.0, None
    pats = [os.path.join(C.PROJECT_ROOT, "sfs_generator", "**", "*.py"),
            os.path.join(C.PROJECT_ROOT, "scripts", "build_full_pack.py"),
            os.path.join(C.PROJECT_ROOT, "scripts", "build_solar_pack.py")]
    for pat in pats:
        for p in glob.glob(pat, recursive=True):
            try:
                mt = os.path.getmtime(p)
            except OSError:
                continue
            if mt > newest:
                newest, newest_path = mt, p
    return newest, newest_path


def _config_sources():
    pass
    home = os.path.expanduser("~")
    cands = [("ZCode（全局）", os.path.join(home, ".zcode", "cli", "config.json"), ("mcp", "servers")),
             ("ZCode（项目级）", os.path.join(C.PROJECT_ROOT, ".zcode", "config.json"), ("mcp", "servers")),
             ("Qoder（全局）", os.path.join(home, ".qoder-cn", "settings.json"), ("mcpServers",)),
             ("Qoder（项目级）", os.path.join(C.PROJECT_ROOT, ".qoder", "mcp.json"), ("mcpServers",)),
             ("dsh", os.path.join(home, ".dsh", "profiles", "web", "cordis.patch.yml"), None)]
    out = []
    for label, path, keys in cands:
        if not os.path.exists(path):
            continue
        try:
            if keys is None:
                txt = open(path, encoding="utf-8").read()
                if "sfs-planet" not in txt:
                    continue
                out.append({"where": label, "path": _rel_to_root(path), "entry": "sfs-planet",
                            "note": "dsh 的 MCP 条目必须写在 `- insert:` 列表里，"
                                    "裸 - id: 会被当成覆盖、找不到就静默丢弃（实测踩过）"})
                continue
            data = json.load(open(path, encoding="utf-8"))
            node = data
            for k in keys:
                node = node.get(k) if isinstance(node, dict) else None
            if isinstance(node, dict) and "sfs-planet" in node:
                entry = node["sfs-planet"] if isinstance(node["sfs-planet"], dict) else {}
                cmd = entry.get("command") or entry.get("url") or "?"
                out.append({"where": label, "path": _rel_to_root(path),
                            "command": cmd,
                            "portable": (cmd == "sfs-planet-mcp")})
        except Exception:
            continue
    return {"found": out,
            "note": "只判断有没有这个键、command 是不是裸命令（sfs-planet-mcp = 换机器不用改）；"
                    "不读 env/header 内容",
            "portable_ok": all(x.get("portable", True) for x in out) if out else None}


def _freshness():
    pass
    newest, path = _code_newest_mtime()
    stale = newest > _SERVER_STARTED_AT + 1.0
    info = {"server_started_at": _fmt_mtime(_SERVER_STARTED_AT),
            "server_uptime_min": round((time.time() - _SERVER_STARTED_AT) / 60.0, 1),
            "git_head": _git_head(),
            "code_newest_mtime": _fmt_mtime(newest),
            "code_newest_file": _rel_to_root(path) if path else None,
            "stale": bool(stale)}
    probs = []
    if stale:
        probs.append("本进程代码落后于工作区：进程启动于 %s，而 %s 在 %s 改过（git %s）"
                     "→ 先重启 MCP 服务再下结论，否则工具清单与行为都是旧的"
                     % (info["server_started_at"], info["code_newest_file"],
                        info["code_newest_mtime"], info["git_head"]))
    return info, probs


def _tools_declared_chars():
    pass
    return len(json.dumps(TOOLS, ensure_ascii=False))


def _script_module(name):
    pass
    if name in _SCRIPT_MODULES:
        return _SCRIPT_MODULES[name]
    import importlib.util
    import re as _re
    if not _re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ToolError("脚本名不合法", field="source", fix="内部固定名，不接受任意路径")
    path = os.path.join(C.PROJECT_ROOT, "scripts", name + ".py")
    if not os.path.exists(path):
        raise ToolError(f"找不到出包脚本 scripts/{name}.py", code="not_found",
                        fix="纯 MCP 导出包不带 scripts/ 与研究数据；"
                            "出包与地名生成需在完整源码树下运行，其余工具不受影响")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _SCRIPT_MODULES[name] = mod
    return mod


def _as_bool(v, default=False):
    pass
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(v)


def tool_build_pack(args):
    pass
    src = str(args.get("source") or "solar_system").strip()
    if src != "solar_system":
        raise ToolError("未知的数据集", field="source",
                        fix="目前只有 'solar_system'（项目内 678 行太阳系权威数据集快照，装配出 698 颗）",
                        example='build_pack(source="solar_system", dry_run=True)')
    folder = str(args.get("folder") or "太阳系全拓展包").strip()
    dry = bool(args.get("dry_run"))
    prune = bool(args.get("prune"))
    previews = bool(args.get("previews"))
    with_moons = _as_bool(args.get("include_satellites"), True)

    bfp = _script_module("build_full_pack")
    ins = bfp.load_inputs()
    bodies = bfp.assemble(ins)
    if not with_moons:
        bodies = [b for b in bodies if not b.get("parent") or b["parent"] == "Sun"]

    def build_state(b):
        return bfp.base.build_body(b, bfp.base.STOCK, {})

    bfp.install_landmark_hook(ins)

    if dry:
        rows, problems, warns = packio.prepare_rows(bodies, build_state)
        by_class = collections.Counter(str(b.get("_class") or b.get("arch") or "?") for b in bodies)
        return {"source": src, "dry_run": True, "bodies": len(bodies),
                "built": len(rows), "warnings": warns,
                "problems_count": len(problems), "problems": problems[:20],
                "by_class": dict(by_class),
                "next": "没问题就去掉 dry_run 出包：实测写盘约 1 秒（再加 previews 约 2 分钟出预览图）"}

    rep = packio.build_pack(
        folder, bodies, build_state, prune=prune, previews=previews,
        description=f"太阳系全拓展包：{len(bodies)} 天体，NASA/JPL 实测值",
        docs=lambda out: bfp.write_docs(bodies, out))
    try:
        rel_folder = os.path.relpath(rep["folder"], C.PROJECT_ROOT).replace("\\", "/")
    except ValueError:
        rel_folder = os.path.abspath(rep["folder"]).replace("\\", "/")
    out = {
        "source": src, "folder": rel_folder,
        "bodies": rep["built"], "written": rep["written"],
        "warnings": rep["warnings"], "aborted": rep["aborted"],
        "problems_count": len(rep["problems"]), "problems": rep["problems"][:20],
        "stale": rep.get("stale", [])[:10], "pruned": rep.get("pruned", 0),
        "docs": ["README.md", "SOURCES.md", "天体来源.md", "Import_Settings.txt"],
        "note": ("两阶段出包：有任一问题就一个文件都不写；残留旧文件默认只报告（prune=true 才删）。"
                 "包目录只落在项目根「星球输出/」下。"),
        "next": f'看图用 render_system_map(system="{os.path.basename(rep["folder"])}")；'
                "单颗细节用 render_preview(preset=天体名)",
    }
    _journal_record("build_pack", folder=rel_folder, bodies=rep["built"],
                    written=rep["written"], problems=len(rep["problems"]))
    if rep.get("previews"):
        out["previews"] = rep["previews"]
    return out


def _pack_dir(pack):
    pass
    try:
        safe = library._safe_name(pack)
    except ValueError:
        return None
    for p in library.list_packs():
        if str(p.get("name", "")).lower() == safe.lower():
            return p["path"]
    return None


def _texture_from_pack(pack_path, tex_name):
    pass
    d = os.path.join(pack_path, "Texture Data")
    if not os.path.isdir(d):
        return None
    want = os.path.splitext(os.path.basename(str(tex_name)))[0].lower()
    for f in sorted(os.listdir(d)):
        stem, ext = os.path.splitext(f)
        if stem.lower() == want and ext.lower() in render.TEXTURE_EXTS:
            return os.path.join(d, f)
    return None


def _resolve_texture_arg(texture, pack_path=None):
    pass
    t = str(texture).strip()
    if not t:
        return None
    if os.path.isabs(t):
        return t if os.path.isfile(t) else None
    cands = [os.path.join(C.PROJECT_ROOT, t), os.path.join(library.library_dir(), t)]
    if pack_path:
        cands.append(os.path.join(pack_path, t))
    for c in cands:
        if os.path.isfile(c):
            return os.path.abspath(c)
    return None


def _rel_path(path):
    try:
        return os.path.relpath(path, C.PROJECT_ROOT).replace("\\", "/")
    except ValueError:
        return path


def tool_render_preview(args):
    pass
    data = args.get("data")
    pack = str(args.get("pack") or "").strip() or None
    name = str(args.get("name") or "").strip() or None
    texture_arg = str(args.get("texture") or "").strip() or None
    pack_path = None
    if pack:
        pack_path = _pack_dir(pack)
        if pack_path is None:
            raise ToolError("「星球输出/」里没有这个包：" + pack, code="not_found", field="pack",
                            fix="先 save/build_pack 出包，或给 texture=<图片路径>",
                            example='render_preview(pack="我的星系", name="月球")')
    if not isinstance(data, dict) and pack and name:
        try:
            safe_name = library._safe_name(name)
        except ValueError as e:
            raise ToolError(str(e), field="name",
                            fix="用包内 Planet Data 的文件名（不带 .txt）") from e
        src = os.path.join(pack_path, "Planet Data", safe_name + ".txt")
        if not os.path.isfile(src):
            raise ToolError("包里没有这颗：" + name, code="not_found", field="name",
                            fix="先用 lookup_planet / library_list 看包内成员",
                            example='render_preview(pack="%s", name="<包内星球>")' % pack)
        with open(src, encoding="utf-8") as f:
            data = json.load(f)
    if not isinstance(data, dict) and not (args.get("preset") or args.get("state")):
        raise ToolError("没有可渲染的配置", field="data / preset+state / pack+name",
                        fix="给 preset（可再给 state 改动）、build 的 data，或 pack+name",
                        example='render_preview(pack="我的星系", name="月球")')
    if not isinstance(data, dict):
        build_args = {k: args[k] for k in ("preset", "state") if k in args}
        build_args["include_json"] = True
        data = tool_build(build_args)["json"]

    texture_path = None
    texture_missing = None
    ttd = ((data.get("TERRAIN_DATA") or {}).get("TERRAIN_TEXTURE_DATA") or {})
    tex_name = str(ttd.get("planetTexture") or "").strip()
    if texture_arg:
        texture_path = _resolve_texture_arg(texture_arg, pack_path)
        if not texture_path:
            texture_missing = texture_arg
    elif pack_path and tex_name:
        texture_path = _texture_from_pack(pack_path, tex_name)
        if not texture_path:
            texture_missing = tex_name
    size = args.get("size", 512)
    diffs = tuple(d for d in (args.get("difficulties") or ["Realistic"])
                  if d in ("Normal", "Hard", "Realistic")) or ("Realistic",)
    span = args.get("span")
    window_m = args.get("window_m")
    angle = args.get("angle", 0.0)
    zoom = span is not None or window_m is not None
    tex_mtime = 0
    if texture_path and os.path.isfile(texture_path):
        tex_mtime = os.path.getmtime(texture_path)
    ckey = _cache_key("render_preview", data,
                      {"diffs": list(diffs), "size": size, "zoom": bool(zoom),
                       "span": span, "window_m": window_m, "angle": angle,
                       "tex": texture_path or texture_missing or "", "tex_mtime": tex_mtime})
    hit = None if args.get("fresh") else _cache_get(ckey)
    try:
        if hit is not None:
            png, info = hit
        elif zoom:
            diff = diffs[0]
            if span is None:
                r_num = (data.get("BASE_DATA") or {}).get("radius") or 0
                r_d = render.difficulty_radius(
                    float(r_num), (data.get("BASE_DATA") or {}).get("radiusDifficultyScale") or {}, diff)
                if r_d <= 0:
                    raise ValueError("BASE_DATA.radius 必须大于 0 才能按 window_m 换算视野")
                span = float(window_m) / (2 * math.pi * r_d) * 360.0
            w = int(size) if args.get("size") else 900
            png, info = render.render_terrain_zoom(
                data, angle_deg=float(angle), span_deg=float(span), difficulty=diff,
                width=w, height=max(200, int(w * 0.47)))
        else:
            png, info = render.render_planet_png(data, size, difficulties=diffs,
                                                 texture_path=texture_path)
        if hit is None:
            _cache_put(ckey, png, info)
            info["cached"] = False
    except ImportError as e:
        return {"_content": [{"type": "text", "text": str(e)}], "_isError": True}
    except ValueError as e:
        raise ValueError(str(e)) from None
    info["mode"] = "terrain_zoom" if zoom else "disk"
    if not zoom:
        if "texture" in info:
            info["texture"]["path"] = _rel_path(info["texture"]["path"])
            if not info["texture"].get("found"):
                info["texture"]["note"] = "贴图读不出来，本图用 mapColor 单色填充"
        elif texture_missing:
            info["texture"] = {
                "found": False, "want": texture_missing,
                "note": "包内 Texture Data 里没找到这张贴图（原版贴图名也在这里报），"
                        "本图用 mapColor 单色填充；把图片放进 Texture Data/ 再重跑即可",
            }
    try:
        r_num = float((data.get("BASE_DATA") or {}).get("radius") or 0)
        r_d = render.difficulty_radius(r_num, (data.get("BASE_DATA") or {}).get("radiusDifficultyScale") or {},
                                      diffs[0])
        hi = float(info.get("terrain_max") or 0)
        lo = float(info.get("terrain_min") or 0)
        if r_d > 0 and (hi or lo):
            pct = (hi - lo) / r_d * 100.0
            info["relief_pct"] = round(pct, 6)
            note = "起伏（%.1f~%.1f m）占该难度半径的 %.4f%%" % (lo, hi, pct)
            base_r = 0.0
            preset_arg = args.get("preset")
            if preset_arg:
                try:
                    base_r = float(str(game_presets.state_for(str(preset_arg)).get("BASE_DATA.radius") or 0) or 0)
                except Exception:
                    base_r = 0.0
            if base_r > 0 and abs(r_num / base_r - 1.0) > 0.2 and pct < 0.5:
                note += ("——半径是预设「%s」的 %.2f 倍、起伏却没变，多半是改了大小没换地形公式"
                         "（振幅是固定米数）：suggest_terrain_lines(radius=%d) 可拿一套按新半径算的"
                         % (preset_arg, r_num / base_r, int(r_num)))
            elif pct < 0.5:
                note += "（原版地球自己也只有 ~0.0004%：平坦不等于错，看你是不是要这种）"
            info["relief_note"] = note
    except (TypeError, ValueError, ZeroDivisionError):
        pass

    import time
    path = str(args.get("save_path", "")).strip()
    if not path:
        out_dir = os.path.join(C.PROJECT_ROOT, "生成的预览图")
        base = time.strftime("sfs_preview_%Y%m%d_%H%M%S")
        path = os.path.join(out_dir, base + ".png")
        n_seq = 2
        while os.path.exists(path):
            path = os.path.join(out_dir, f"{base}_{n_seq}.png")
            n_seq += 1
    if not path.lower().endswith(".png"):
        raise ValueError("save_path 只允许 .png 文件")
    path = os.path.abspath(os.path.expanduser(path))
    if not library.is_under_project_root(path):
        raise ValueError("预览图只能写到项目根目录下（默认「生成的预览图/」）")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)

    fixed = {
        "note": ("图片内容块仅对具备视觉能力的 agent 可见；纯文本 agent 可把 saved "
                 "路径展示给用户让其自行打开。"),
        "next": "形状满意就 save(preset=.., state=..) 写出；不满意改 TERRAIN/贴图后重跑本工具",
        "game_view": ("SFS 是 2D 游戏：本图是星球圆盘的 2D 剖面（0° 在正右（赤道）、逆时针增大，"
                      "与地标角度同一套），不是 3D 球体渲染；"
                      "地形剖面按游戏一维环形高度图 LUT 精确复现。"
                      "星环外观由 ringsTexture 贴图决定，不在此图中渲染。"),
    }
    dup_fixed, _rec = _dedup_check("render_preview:fixed", fixed, bool(args.get("fresh")))
    if not dup_fixed:
        _dedup_mark("render_preview:fixed", fixed)
    payload_txt = {"saved": path, "info": info}
    if not dup_fixed:
        payload_txt.update(fixed)
        payload_txt["how_to_read"] = (("地表特写：横轴 = 视野米数、纵轴 = 高度（放大倍数见 "
                                       "info.vertical_exaggeration）；info.max_slope 是这一段的最大坡度，"
                                       ">1 在游戏里就是锯齿（见 terrain_note）。换个 angle 可看别处。")
                                      if zoom else
                                      ("圆盘剖面：调 span / window_m 可改画地表特写（贴近地面看到的"
                                       "地形轮廓），细层锯齿只有特写才看得出来。"))
    else:
        payload_txt["omitted_repeated"] = ["note", "next", "game_view", "how_to_read"]
    text = _json_text(payload_txt)
    content = []
    if args.get("as_image", True):
        img_key = {"p": _cache_key("png", {}, {"d": png.hex()})}
        dup_img, _ = _dedup_check("render_preview:png", img_key,
                                  ("as_image" in args) or bool(args.get("fresh")))
        if dup_img:
            info["image_omitted"] = ("与上次同一张图，未重复发送；显式传 as_image=true 可强制重发")
            text = _json_text(payload_txt)
        else:
            _dedup_mark("render_preview:png", img_key)
            import base64
            content.append({"type": "image", "mimeType": "image/png",
                            "data": base64.b64encode(png).decode("ascii")})
    content.append({"type": "text", "text": text})
    return {"_content": content}


def tool_render_system_map(args):
    pass
    system = str(args.get("system") or "").strip()
    systems = system_map.scan_systems()
    if not system:
        raise ValueError("需要参数 system（星系名）；当前可选：" +
                         str([f"{s['name']}（{len(s['bodies'])} 天体）" for s in systems]))
    stamps = []
    for s_ in systems:
        if s_["name"] == system or (system and system in s_["name"]):
            stamps = [(b.get("path"), os.path.getmtime(b["path"]), os.path.getsize(b["path"]))
                      for b in s_["bodies"] if b.get("path") and os.path.exists(b["path"])]
            break
    ckey = _cache_key("render_system_map", stamps,
                      {"system": system, "size": args.get("size"),
                       "major_km": args.get("major_km"), "verbose": bool(args.get("verbose"))})
    hit = None if args.get("fresh") else _cache_get(ckey)
    try:
        if hit is not None:
            png, info = hit
        else:
            png, info = system_map.render_system_map(
                system, width=int(args.get("size") or 1100),
                major_km=float(args.get("major_km") or system_map.MAJOR_KM),
                verbose=bool(args.get("verbose")))
            _cache_put(ckey, png, info)
            info["cached"] = False
    except ImportError as e:
        return {"_content": [{"type": "text", "text": str(e)}], "_isError": True}

    import time
    path = str(args.get("save_path", "")).strip()
    if not path:
        out_dir = os.path.join(C.PROJECT_ROOT, "生成的预览图")
        base = time.strftime("sfs_system_%Y%m%d_%H%M%S")
        path = os.path.join(out_dir, base + ".png")
        n_seq = 2
        while os.path.exists(path):
            path = os.path.join(out_dir, f"{base}_{n_seq}.png")
            n_seq += 1
    if not path.lower().endswith(".png"):
        raise ValueError("save_path 只允许 .png 文件")
    path = os.path.abspath(os.path.expanduser(path))
    if not library.is_under_project_root(path):
        raise ValueError("预览图只能写到项目根目录下（默认「生成的预览图/」）")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)

    fixed = {
        "how_to_read": ("横轴是离根天体的距离取 log10（线性轴会把内行星挤成一点），"
                        "每个天体的轨道按真实 a/e 画成偏心曲线、圆点画在近日点方向 ω（看得见椭圆朝向）；"
                        "实心 = 半径 ≥ major_km 的大星球，75% 不透明 = 小天体（如近地小行星）；"
                        "虚拟恒星 = 该父天体不在本系统内定义（判为恒星），图上有标注；"
                        "errors 里的天体是父天体判为行星且缺失，已从图中移除。"),
        "note": ("图片内容块仅对具备视觉能力的 agent 可见；纯文本 agent 可把 saved 路径"
                 "展示给用户让其自行打开。available_systems 可列出其它星系。"),
        "next": "看某颗成员的细节用 render_preview(preset=名字)；要改结构就改对应文件后重跑本工具",
        "available_systems": [{"name": s["name"], "kind": s["kind"], "bodies": len(s["bodies"])}
                              for s in systems],
    }
    dup_fixed, _rec = _dedup_check("render_system_map:fixed", fixed, bool(args.get("fresh")))
    if not dup_fixed:
        _dedup_mark("render_system_map:fixed", fixed)
    payload_txt = {"saved": path, "info": info}
    if dup_fixed:
        payload_txt["omitted_repeated"] = ["note", "next", "how_to_read", "available_systems"]
    else:
        payload_txt.update(fixed)
    text = _json_text(payload_txt)
    content = []
    if args.get("as_image", True):
        img_key = {"p": _cache_key("png", {}, {"d": png.hex()})}
        dup_img, _ = _dedup_check("render_system_map:png", img_key,
                                  ("as_image" in args) or bool(args.get("fresh")))
        if dup_img:
            info["image_omitted"] = "与上次同一张图，未重复发送；显式传 as_image=true 可强制重发"
            text = _json_text(payload_txt)
        else:
            _dedup_mark("render_system_map:png", img_key)
            import base64
            content.append({"type": "image", "mimeType": "image/png",
                            "data": base64.b64encode(png).decode("ascii")})
    content.append({"type": "text", "text": text})
    return {"_content": content}


def tool_self_check(_args):
    pass
    import datetime

    checks, problems = {}, []
    try:
        import PIL

        from sfs_generator.system_map import _load_font
        font, cjk = _load_font(12)
        checks["pillow"] = {"ok": True, "version": PIL.__version__,
                            "cjk_font": bool(cjk), "font_path": getattr(font, "path", "?")}
        if not cjk:
            problems.append("没有中文字体：图形里的中文会退化成 ASCII（不影响数据正确性）")
    except ImportError:
        checks["pillow"] = {"ok": False}
        problems.append("没装 Pillow：所有出图工具（render_preview / render_system_map）不可用；"
                        "装：py -3.11 -m pip install pillow")
    try:
        import numpy
        checks["numpy"] = {"ok": True, "version": numpy.__version__}
    except ImportError:
        checks["numpy"] = {"ok": False}
        problems.append("没装 numpy：程序化贴图（render_texture / texture_sheet）不可用；"
                        "装：py -3.11 -m pip install numpy")

    schema_path = SCHEMA_PATH
    code_files = [p for p in (os.path.join(os.path.dirname(schema_path), n)
                              for n in ("fields.py", "constants.py", "spec.py"))
                  if os.path.exists(p)]
    newest_code = max([os.path.getmtime(p) for p in code_files] or [0])
    stale = os.path.getmtime(schema_path) < newest_code if os.path.exists(schema_path) else True
    def fmt(t):
        return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
    checks["agent_schema"] = {"path": schema_path, "fields": len(FIELDS),
                              "schema_mtime": fmt(os.path.getmtime(schema_path)) if
                              os.path.exists(schema_path) else None,
                              "newest_code_mtime": fmt(newest_code), "stale": bool(stale)}
    if stale:
        problems.append("agent_schema.json 比代码旧：跑 python scripts/export_schema.py 重新导出"
                        "（get_schema 现在下发的是旧文案）")

    systems = system_map.scan_systems()
    checks["output_dir"] = {"path": C.OUTPUT_DIR,
                            "writable": os.access(C.OUTPUT_DIR, os.W_OK)}
    checks["systems"] = [{"name": s["name"], "kind": s["kind"], "bodies": len(s["bodies"])}
                         for s in systems]
    if not systems:
        problems.append("「星球输出/」里还没有星系：先 build + save 一个包")
    checks["heightmaps"] = len(glob.glob(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "heightmaps", "*.txt")))
    checks["presets"] = len(game_presets.names())
    checks["config_sources"] = _config_sources()
    checks["process"], fresh_problems = _freshness()
    problems.extend(fresh_problems)
    checks["tools_declared_chars"] = _tools_declared_chars()
    checks["render_cache"] = {"entries": len(_CACHE), "max": _CACHE_MAX, **_CACHE_STATS}
    checks["dedup"] = {"keys": len(_SENT), "note": "同会话里同一份内容最多只去重一次；"
                                                   "fresh=true 可强制重发"}
    checks["ok"] = not problems
    checks["problems"] = problems
    checks["next"] = ("第一次上手先 orientation() 读一屏（包结构/必知规则/去哪查）；"
                      "然后 apply_preset 取底子 → build 改 → save 写出；"
                      "出图用 render_preview（单颗）或 render_system_map（整个星系）")
    return checks


TOOLS = [
    {
        "name": "get_schema",
        "description": (f"{len(FIELDS)} 个字段：默认索引（按页 [键,标签] + 枚举 + 贴图清单，"
                        "实测 8.0k 字符）；细节用 page= / fields= 点名，"
                        "一次拿全 detail=true（≈30k，含类型/单位/默认值/help）。"
                        '例: get_schema(fields=["TERRAIN.formula.Normal"])'),
        "inputSchema": {"type": "object", "properties": {
            "fields": {"type": "array", "items": {"type": "string"},
                       "description": "要完整帮助的字段键"},
            "page": {"type": "string", "enum": ["基础数据", "大气物理", "视觉效果", "地形", "水体",
                                                "前置云层", "星环", "后处理", "轨道", "成就", "地标"],
                     "description": "按页取整页字段的完整帮助"},
            "index": {"type": "boolean", "default": False,
                      "description": "true = 只要索引（默认已是索引；保留旧写法）"},
            "detail": {"type": "boolean",
                       "description": "true = 全量字段条目（≈30k）；默认只回索引"}}},
    },
    {
        "name": "recommend_terrain",
        "description": "按星球半径返回地形公式推荐值（基底层=行星周长法则，指南分档振幅）。"
                       "返回值里的 note 含「细节层坡度 ≤1 才不会在游戏里变成锯齿」的写法",
        "inputSchema": {"type": "object", "required": ["radius"],
                        "properties": {"radius": {"type": "number", "description": "星球半径（米）"}}},
    },
    {
        "name": "suggest_terrain_lines",
        "description": "按星球半径直接给出一套可用的 Normal 地形公式行（遵守叠加链规则）。"
                       "返回值里的 note 是改这套行时必须守的坡度预算（振幅大而平铺尺寸小 = 锯齿）",
        "inputSchema": {"type": "object", "required": ["radius"],
                        "properties": {"radius": {"type": "number", "description": "星球半径（米）"}}},
    },
    {
        "name": "apply_preset",
        "description": "返回某个预设的完整字段状态，作为 build 的底子：40 个游戏原版星球（中英双语名皆可）"
                       "或空白模板「自定义」",
        "inputSchema": {"type": "object", "required": ["name"],
                        "properties": {"name": {"type": "string",
                                                "description": "原版星球名（Earth/Titan/Sun、地球（Earth）均可）"
                                                               "或 自定义（空白模板）"}}},
    },
    {
        "name": "build",
        "description": ("把 state（只需含要修改的键）合并到基准预设上，构建最终星球 JSON 并返回校验诊断。"
                        "返回值里的 post_processing_note 是滤镜（POST_PROCESSING）使用须知："
                        "不要做大而夸张的滤镜，宁可不加或只加一点点"),
        "inputSchema": {"type": "object",
                        "properties": {"preset": {"type": "string", "default": "地球",
                                                  "description": "基准预设（原版星球名或 自定义）"},
                                       "state": {"type": "object",
                                                 "description": "只提交要改的键：{字段键: 新值}；"
                                                                "返回 state_diff 就是相对基准的真实改动"},
                                       "include_json": {"type": "boolean", "default": False,
                                                        "description": "true 才回显完整 JSON（save/render_preview "
                                                                       "可直接吃 preset+state，通常不需要）"},
                                       "preview": {"type": "boolean", "default": False,
                                                   "description": "true = 同一次调用里把形状图（Normal）一起回，"
                                                                  "省一次 render_preview 往返"},
                                       "preview_size": {"type": "integer", "default": 512}}},
    },
    {
        "name": "validate",
        "description": "校验一份完整的星球 JSON（build 产物），返回 errors/warnings",
        "inputSchema": {"type": "object", "required": ["data"], "properties": {"data": {"type": "object"}}},
    },
    {
        "name": "save",
        "description": ("导出到「星球输出/」：① name → <name>.json；② folder+name / pack=[...] → "
                        "一个**游戏能加载的包**（Planet Data/*.txt + 包级文件，同名覆盖即合并）；"
                        "③ from_session=true → 本会话草稿一次成包。写出前跑 build 同一套校验："
                        "errors 非空就拒写，force=true 才放行；多个根节点默认拒写，"
                        "确实要重叠演示才传 allow_multiple_roots=true。space_center=出生点"
                        "（不给就自动挑包内可着陆天体——自定义包没有原版 Earth）"),
        "inputSchema": {"type": "object",
                        "properties": {"name": {"type": "string",
                                                "description": "星球文件名（游戏里就是天体名）"},
                                       "folder": {"type": "string",
                                                  "description": "包文件夹名（给了就合并导出/写进这个包）"},
                                       "preset": {"type": "string",
                                                  "description": "配合 state 用，不必给 data"},
                                       "state": {"type": "object",
                                                 "description": "要改的键（内部先 build）"},
                                       "draft_name": {"type": "string",
                                                      "description": "草稿名（from_session 写包时当文件名）"},
                                       "data": {"type": "object",
                                                "description": "build 的完整 JSON"},
                                       "from_session": {"type": "boolean", "default": False,
                                                        "description": "true = 本会话无 errors 的草稿一次成包"},
                                       "draft_names": {"type": "array", "items": {"type": "string"},
                                                       "description": "给 from_session 的草稿按顺序命名"},
                                       "space_center": {
                                           "type": ["object", "string"],
                                           "description": "出生点：星球名，或 {address, angle, height}；省略自动挑包内可着陆天体"},
                                       "pack": {"type": "array",
                                                "description": "批量整包：元素 {name, preset, state}；folder 作包名",
                                                "items": {"type": "object"}},
                                       "force": {"type": "boolean", "default": False,
                                                 "description": "true = 有 errors 也写（默认拒写）"},
                                       "allow_multiple_roots": {
                                           "type": "boolean", "default": False,
                                           "description": "true = 明知多个根节点会重叠仍要写；默认拒写"},
                                       "path": {"type": "string",
                                                "description": "旧用法：相对「星球输出/」的路径"}},
                        "anyOf": [{"required": ["data"]}, {"required": ["preset"]},
                                  {"required": ["pack"]}, {"required": ["path"]}]},
    },
    {
        "name": "build_pack",
        "description": ("按权威数据集**整体出一个星球包**："
                        "source='solar_system' 用项目内 678 行快照装配出 698 颗（轨道实测、真实地名），"
                        "写进 星球输出/<folder>/（Planet Data/ + 包级文件 + README/SOURCES + 天体来源表）。"
                        "零网络、只写项目根、**两阶段**（任一颗失败就一个文件都不写）；"
                        "残留旧文件默认只报告（prune=true 才删）；dry_run=true 只装配校验不写盘"),
        "inputSchema": {"type": "object", "properties": {
            "source": {"type": "string", "enum": ["solar_system"], "default": "solar_system",
                       "description": "目前只有 solar_system（678 行快照 → 698 颗）"},
            "folder": {"type": "string", "description": "包文件夹名（写进 星球输出/<folder>/）"},
            "dry_run": {"type": "boolean", "default": False,
                        "description": "true = 只装配 + 校验 + 统计，不写任何文件"},
            "include_satellites": {"type": "boolean", "default": True,
                                   "description": "false = 只要行星与绕日小天体（去掉 471 颗卫星 → 227 颗）"},
            "prune": {"type": "boolean", "default": False,
                      "description": "true 才删除包内不在本次名单里的旧 .txt（改名残留）"},
            "previews": {"type": "boolean", "default": False,
                         "description": "另出 693 张预览图（约 2 分钟）"}}},
    },
    {
        "name": "self_check",
        "description": ("环境与数据新鲜度自检（只读）：Pillow/中文字体、agent_schema 是否比代码旧、"
                        "「星球输出/」里有哪些星系、原版预设与高度图是否到位。"
                        "图画不出来、字段读不到、怀疑数据过时时先跑它"),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "render_system_map",
        "description": ("把一个星系（「星球输出/」里的包或散落文件）画成总览图：横轴 = 离根天体距离 log10，"
                        "轨道按真实 a/e 画、圆点落在近日点方向 ω；只画两级（卫星不进图），"
                        "大星球实心、小天体 75% 不透明；父天体不在本系统时，判为恒星就画虚拟节点、"
                        "判为行星就移除该链并在 info.errors 说明"),
        "inputSchema": {"type": "object", "required": ["system"],
                        "properties": {"system": {"type": "string",
                                                  "description": "星系名（包文件夹名或「（散落文件）」）"},
                                       "size": {"type": "integer",
                                                "description": "图片宽度像素（默认 1100）"},
                                       "major_km": {"type": "number",
                                                    "description": "「大星球」半径阈值 km（默认 1000，≥ 实心）"},
                                       "verbose": {"type": "boolean",
                                                   "description": "true 时返回被裁掉的卫星全量名单（默认只给计数+示例）"},
                                       "fresh": {"type": "boolean", "default": False,
                                                 "description": "true = 跳过渲染缓存强制重画"},
                                       "as_image": {"type": "boolean",
                                                    "description": "false 时只返回文本（默认 true）"},
                                       "save_path": {"type": "string",
                                                     "description": "PNG 输出路径（默认写入项目「生成的预览图」目录）"}}},
    },
    {
        "name": "render_preview",
        "description": ("渲染星球形状图（地形剪影/大气光晕/地标）返回 PNG。SFS 是 2D 游戏："
                        "图是圆盘剖面（0° 在正右（赤道）、逆时针增大，与地标角度同一套）；"
                        "默认按【真实】难度画（配置值 = 真实 ÷20）。"
                        "★ 给 pack+name（或 texture）会把包内 `Texture Data/` 的贴图按游戏规则"
                        "（cutout / DontDistort / rotation）贴到星球上；找不到贴图时出单色图并在 "
                        "info.texture 注明。"
                        "★ 给 span（度）或 window_m（米）就改画【地表特写】，"
                        "返回值 info.max_slope > 1 在游戏里就是锯齿——细层只有特写看得出来"),
        "inputSchema": {"type": "object",
                        "properties": {"data": {"type": "object", "description": "build 产出的 JSON"},
                                       "pack": {"type": "string",
                                                "description": "包名（「星球输出/」下）；给 pack+name "
                                                               "可直接预览包内星球并自动用包内贴图"},
                                       "name": {"type": "string",
                                                "description": "包内星球名（Planet Data/<名>.txt，不带后缀）"},
                                       "texture": {"type": "string",
                                                   "description": "贴图图片路径（PNG/JPG 等）；不给则用包的 "
                                                                  "Texture Data/ 里 planetTexture 同名图片"},
                                       "preset": {"type": "string", "description": "基准预设（默认地球）"},
                                       "state": {"type": "object", "description": "要覆盖的状态键"},
                                       "span": {"type": "number",
                                                "description": "地表特写视野宽度（度，0.05~180）"},
                                       "angle": {"type": "number",
                                                 "description": "特写中心角度（度，0=正右/赤道；默认 0）"},
                                       "window_m": {"type": "number",
                                                    "description": "特写视野宽度（米）；与 span 二选一"},
                                       "size": {"type": "integer", "enum": [256, 512, 900, 1024],
                                                "description": "图片边长；圆盘图默认 512，"
                                                               "地表特写默认 900（宽幅）"},
                                       "difficulties": {"type": "array",
                                                        "items": {"type": "string",
                                                                  "enum": ["Normal", "Hard", "Realistic"]},
                                                        "description": "默认 [Realistic]；多选则首个填充、其余描边"},
                                       "fresh": {"type": "boolean", "default": False,
                                                 "description": "跳过渲染缓存强制重画"},
                                       "as_image": {"type": "boolean"},
                                       "save_path": {"type": "string",
                                                     "description": "PNG 路径（默认「生成的预览图/」）"}},
                        "anyOf": [{"required": ["data"]}, {"required": ["preset"]},
                                  {"required": ["state"]}, {"required": ["pack", "name"]}]},
    },
]

_TOOL_EXAMPLES = {
    "build_pack": '例: build_pack(source="solar_system", dry_run=True) → 看校验统计；'
                  'build_pack(source="solar_system", folder="我的太阳系") 再真出包',
    "get_schema": '例: get_schema(fields=["TERRAIN.formula.Normal"])',
    "recommend_terrain": "例: recommend_terrain(radius=86500)",
    "suggest_terrain_lines": "例: suggest_terrain_lines(radius=86500)",
    "apply_preset": '例: apply_preset(name="月球")',
    "build": '例: build(preset="月球", state={"BASE_DATA.radius": "86500"})',
    "validate": "例: validate(data=<build(include_json=True) 的 json>)",
    "save": '例: save(folder="我的星系", pack=[{name, preset, state}, ...])',
    "self_check": "例: self_check()",
    "render_system_map": '例: render_system_map(system="太阳系全拓展包")',
    "render_preview": '例: render_preview(preset="月球")；带包内贴图: '
                      'render_preview(pack="我的星系", name="月球")；'
                      '地表特写: render_preview(preset="月球", span=5)',
}
for _t in TOOLS:
    _ex = _TOOL_EXAMPLES.get(_t["name"])
    if _ex and "例:" not in _t["description"]:
        _t["description"] = _t["description"].rstrip() + " " + _ex


from sfs_generator import mcp_tools_extra as _extra

for _t in _extra.EXTRA_TOOLS:
    _ex = _extra.EXTRA_EXAMPLES.get(_t["name"])
    if _ex and "例:" not in _t["description"]:
        _t["description"] = _t["description"].rstrip() + " " + _ex
TOOLS.extend(_extra.EXTRA_TOOLS)

from sfs_generator import mcp_texture_tools as _tex

for _t in _tex.EXTRA_TOOLS:
    _ex = _tex.EXTRA_EXAMPLES.get(_t["name"])
    if _ex and "例:" not in _t["description"]:
        _t["description"] = _t["description"].rstrip() + " " + _ex
TOOLS.extend(_tex.EXTRA_TOOLS)

_ANNOT_READ = {"readOnlyHint": True}
_ANNOT_WRITE = {"destructiveHint": False, "idempotentHint": True}
_ANNOT_RENDER = {"destructiveHint": False}
_ANNOT_PRUNE = {"destructiveHint": True, "idempotentHint": True}
_ANNOTATIONS = {
    **{n: _ANNOT_READ for n in ("get_schema", "recommend_terrain", "suggest_terrain_lines",
                                "apply_preset", "build", "validate", "self_check",
                                "load_planet", "lookup_planet", "guide_search", "audit_pack",
                                "verify_realism", "suggest_landmarks", "compare",
                                "library_list", "orbit_calc", "convert", "session_status",
                                "stats", "orientation", "texture_types")},
    **{n: _ANNOT_WRITE for n in ("save", "build_pack")},
    **{n: _ANNOT_RENDER for n in ("render_preview", "render_system_map", "contact_sheet",
                                  "ring_profile", "atmo_profile", "render_texture",
                                  "texture_sheet")},
    "prune_previews": _ANNOT_PRUNE,
}
for _t in TOOLS:
    if _t["name"] in _ANNOTATIONS:
        _t["annotations"] = _ANNOTATIONS[_t["name"]]

_HANDLERS = {
    "get_schema": tool_get_schema,
    "recommend_terrain": tool_recommend_terrain,
    "suggest_terrain_lines": tool_suggest_terrain_lines,
    "apply_preset": tool_apply_preset,
    "build": tool_build,
    "validate": tool_validate,
    "save": tool_save,
    "build_pack": tool_build_pack,
    "self_check": tool_self_check,
    "render_system_map": tool_render_system_map,
    "render_preview": tool_render_preview,
    "prune_previews": None,
}
_HANDLERS.update(_extra.EXTRA_HANDLERS)
_HANDLERS.update(_tex.EXTRA_HANDLERS)

try:
    from sfs_generator.public_mode import PUBLIC as _PUBLIC
except ImportError:
    _PUBLIC = False
PUBLIC_EXCLUDED = frozenset({"stats", "build_pack", "verify_realism", "suggest_landmarks"})
if _PUBLIC:
    TOOLS[:] = [t for t in TOOLS if t["name"] not in PUBLIC_EXCLUDED]
    for _name in PUBLIC_EXCLUDED:
        _HANDLERS.pop(_name, None)



_CACHE = collections.OrderedDict()
_CACHE_STATS = {"hit": 0, "miss": 0}
_CACHE_MAX = 24


_SENT = {}
_CALL_SEQ = {"n": 0}

_SESSION = {"notes": []}


def _journal_record(kind, **info):
    _SESSION["notes"].append({"n": _CALL_SEQ["n"], "kind": kind, **info})
    del _SESSION["notes"][:-200]
    return _SESSION


def session_journal():
    pass
    return {"calls": _CALL_SEQ["n"], "notes": list(_SESSION["notes"])}


_DEDUP_WINDOW = 5


def _dedup_check(kind, payload, force=False):
    pass
    digest = _cache_key(kind, payload, {})
    rec = _SENT.get(kind)
    if (not force and rec and rec["digest"] == digest and rec["deduped"] is False
            and _CALL_SEQ["n"] - rec["at"] <= _DEDUP_WINDOW):
        _SENT[kind] = dict(rec, deduped=True)
        return True, rec
    return False, None


def _dedup_mark(kind, payload):
    digest = _cache_key(kind, payload, {})
    _SENT[kind] = {"digest": digest, "at": _CALL_SEQ["n"], "deduped": False}
    return digest


def _unchanged_reply(rec, how_to_get):
    pass
    return {"unchanged": True, "sha1": rec["digest"][:12],
            "hint": f"这份内容和上次下发的一致，未重复发送。{how_to_get}"
                    f"（MCP 不知道你的上下文有没有被压缩——若已经不记得内容，"
                    f"再调一次本工具或加 fresh=true 就会重发全量。）"}


def _cache_key(name, payload, params):
    h = hashlib.sha1()
    h.update(name.encode("utf-8"))
    for part in (payload, params):
        h.update(json.dumps(part, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8"))
    return h.hexdigest()


def _cache_get(key):
    if key in _CACHE:
        _CACHE.move_to_end(key)
        _CACHE_STATS["hit"] += 1
        png, info = _CACHE[key]
        return png, dict(info, cached=True)
    _CACHE_STATS["miss"] += 1
    return None


def _cache_put(key, png, info):
    _CACHE[key] = (png, dict(info, cached=False))
    _CACHE.move_to_end(key)
    while len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)


class ToolError(ValueError):
    pass

    def __init__(self, message, code="invalid_argument", field=None, fix=None, example=None):
        super().__init__(message)
        self.code, self.field, self.fix, self.example = code, field, fix, example

    def to_message(self):
        parts = [f"[{self.code}] {super().__str__()}"]
        if self.field:
            parts.append(f"参数/字段: {self.field}")
        if self.fix:
            parts.append(f"怎么改: {self.fix}")
        if self.example:
            parts.append(f"例: {self.example}")
        return "；".join(parts)


_extra.install(ToolError, {"script_module": _script_module,
                              "journal": session_journal,
                              "freshness": _freshness})
_tex.install(ToolError)


def _reply(msg_id, result):
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id, code, message):
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _json_text(obj, pretty_limit=4096):
    pass
    text = json.dumps(obj, ensure_ascii=False, indent=1)
    if len(text) > pretty_limit:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return text


def handle_request(msg):
    pass
    msg_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "initialize":
        return _reply(msg_id, {
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return _reply(msg_id, {})
    if method == "tools/list":
        return _reply(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        _CALL_SEQ["n"] += 1
        name = params.get("name", "")
        args = params.get("arguments") or {}
        handler = _HANDLERS.get(name)
        if handler is None:
            return _error(msg_id, -32602, f"未知工具: {name}")
        try:
            result = handler(args)
        except ToolError as e:
            return _reply(msg_id, {"content": [{"type": "text", "text": e.to_message()}],
                                   "isError": True})
        except (KeyError, TypeError) as e:
            return _reply(msg_id, {
                "content": [{"type": "text",
                             "text": f"[invalid_argument] 参数不合法（{type(e).__name__}: {e}）。"
                                     f"怎么改: 按 tools/list 里 {name} 的 inputSchema 传参"}],
                "isError": True,
            })
        except ValueError as e:
            return _reply(msg_id, {"content": [{"type": "text", "text": str(e)}], "isError": True})
        if isinstance(result, dict) and "_content" in result:
            reply = {"content": result["_content"]}
            if result.get("_isError"):
                reply["isError"] = True
            return _reply(msg_id, reply)
        return _reply(msg_id, {"content": [{"type": "text", "text": _json_text(result)}]})
    if method.startswith("notifications/"):
        return None
    return _error(msg_id, -32601, f"未知方法: {method}")


def _force_utf8_stdio():
    pass
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8", newline="\n")
        except (AttributeError, ValueError):
            pass


def serve(stdin=None, stdout=None):
    pass
    if stdin is None and stdout is None:
        _force_utf8_stdio()
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            resp = _error(None, -32700, "无法解析的 JSON")
        else:
            resp = handle_request(msg)
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()


def _print_json(obj, compact=False):
    print(json.dumps(obj, ensure_ascii=False,
                     separators=(",", ":") if compact else None,
                     indent=None if compact else 1))


def _as_json(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return text


def _cli_parser():
    ap = argparse.ArgumentParser(
        prog="sfs-planet-mcp",
        description="不带参数 = 启动 stdio MCP 服务（给 AI 宿主）；带 --call/--tools/--tool = 命令行单次调用。",
        epilog='例: sfs-planet-mcp --call convert --args \'{"mode":"km2m","value":1}\'',
    )
    ap.add_argument("--call", metavar="TOOL", help="调用一次工具，结果以 JSON 打到 stdout")
    ap.add_argument("--args", default="{}", metavar="JSON",
                    help='工具参数（JSON 对象）；"-" 表示从 stdin 读')
    ap.add_argument("--args-file", metavar="PATH", help="从文件读工具参数（与 --args 二选一）")
    ap.add_argument("--out", metavar="PATH", help="图片类工具的输出路径：文件，或已存在的目录")
    ap.add_argument("--tools", action="store_true", help="列出全部工具（名字 + 首行说明）")
    ap.add_argument("--tool", metavar="NAME", help="打印一个工具的完整 description/inputSchema")
    ap.add_argument("--compact", action="store_true", help="紧凑 JSON（默认缩进 1）")
    ap.add_argument("--version", action="version", version=str(SERVER_INFO.get("version", "?")))
    return ap


def _cli_args(ns, ap):
    if ns.args_file:
        if ns.args != "{}":
            ap.error("--args 与 --args-file 只能选一个")
        try:
            with open(ns.args_file, encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            ap.error("读不了 --args-file：%s" % e)
    elif ns.args == "-":
        text = sys.stdin.read()
    else:
        text = ns.args
    try:
        obj = json.loads(text or "{}")
    except ValueError as e:
        ap.error("--args 不是合法 JSON：%s" % e)
    if not isinstance(obj, dict):
        ap.error("--args 必须是 JSON 对象，例：{\"radius\": 86500}")
    return obj


def _cli_save_images(name, images, out):
    pass
    if not images:
        return []
    if not out:
        print("这次返回了 %d 张图片；加 --out <文件或目录> 才会保存" % len(images), file=sys.stderr)
        return []
    exts = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
    as_dir = out.endswith(("/", "\\")) or os.path.isdir(out) or len(images) > 1
    if as_dir:
        os.makedirs(out, exist_ok=True)
    saved = []
    for i, b in enumerate(images):
        if as_dir:
            path = os.path.join(out, name + ("" if i == 0 else "_%d" % (i + 1))
                                + exts.get(b.get("mimeType"), ".png"))
        else:
            path = out
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        with open(path, "wb") as f:
            f.write(base64.b64decode(b.get("data") or ""))
        saved.append(os.path.abspath(path))
    return saved


def _cli_call(name, arguments, out=None, compact=False):
    resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": name, "arguments": arguments}})
    if "error" in resp:
        err = resp["error"]
        print("[%s] %s" % (err.get("code"), err.get("message")), file=sys.stderr)
        return 2
    res = resp.get("result") or {}
    blocks = res.get("content") or []
    texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
    images = [b for b in blocks if b.get("type") == "image"]
    saved = _cli_save_images(name, images, out)
    if res.get("isError"):
        for t in texts:
            print(t, file=sys.stderr)
        return 1
    if len(texts) == 1 and not images:
        obj = _as_json(texts[0])
        if isinstance(obj, str):
            print(obj)
        else:
            _print_json(obj, compact)
        return 0
    payload = {}
    if saved:
        payload["saved"] = saved
    if texts:
        payload["result"] = _as_json(texts[0]) if len(texts) == 1 else texts
    _print_json(payload, compact)
    return 0


def _cli_dispatch(ns, ap):
    modes = [bool(ns.call), ns.tools, bool(ns.tool)]
    if sum(modes) > 1:
        ap.error("--call / --tools / --tool 只能选一个")
    if not any(modes):
        ap.error("要么 --call TOOL，要么 --tools / --tool NAME（不带参数才是 stdio 服务）")
    if ns.tools:
        for t in TOOLS:
            first = (t.get("description") or "").split("\n")[0]
            if len(first) > 64:
                first = first[:64].rstrip() + "…"
            print("%-22s %s" % (t["name"], first))
        return 0
    if ns.tool:
        found = next((t for t in TOOLS if t["name"] == ns.tool), None)
        if found is None:
            print("未知工具: %s（用 --tools 看全部）" % ns.tool, file=sys.stderr)
            return 2
        _print_json(found, ns.compact)
        return 0
    return _cli_call(ns.call, _cli_args(ns, ap), ns.out, ns.compact)


def main(argv=None):
    pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        serve()
        return 0
    _force_utf8_stdio()
    ap = _cli_parser()
    try:
        return _cli_dispatch(ap.parse_args(argv), ap)
    except SystemExit as e:
        return int(e.code or 0)


if __name__ == "__main__":
    sys.exit(main())
