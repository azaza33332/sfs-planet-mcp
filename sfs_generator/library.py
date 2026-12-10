pass

import json
import os
import re
import shutil

from .constants import OUTPUT_DIR, PROJECT_ROOT

LIBRARY_DIRNAME = "星球输出"
GROUPS_FILE = "_groups.json"
UNGROUPED = "未分组"

DEFAULT_BASE = None

_NAME_RE = re.compile(r"[0-9A-Za-z_\-\u4e00-\u9fff '\u2019]{1,64}")


def library_dir(base=None):
    d = base or DEFAULT_BASE or OUTPUT_DIR
    os.makedirs(d, exist_ok=True)
    return d


def _safe_name(name):
    pass
    n = str(name).strip()
    if n.lower().endswith(".json"):
        n = n[:-len(".json")]
    if not _NAME_RE.fullmatch(n):
        raise ValueError(f"名称不合法（禁止 / \\ .. 等路径符号）: {name!r}")
    return n


def _ensure_json(name):
    return name if name.lower().endswith(".json") else name + ".json"


def is_under_project_root(path):
    root = os.path.normcase(os.path.abspath(PROJECT_ROOT))
    p = os.path.normcase(os.path.abspath(path))
    return p == root or p.startswith(root + os.sep)


def _write_json(path, data):
    from . import builders
    text = builders.dumps_strict(data)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def direct_export(data, name, base=None):
    pass
    name = _ensure_json(_safe_name(name))
    return _write_json(os.path.join(library_dir(base), name), data)


def merge_to_pack(items, pack, base=None, space_center=None, report=None):
    pass
    from . import packio
    pack = _safe_name(pack)
    out = os.path.join(library_dir(base), pack)
    data_dir = os.path.join(out, "Planet Data")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(os.path.join(out, "Texture Data"), exist_ok=True)
    os.makedirs(os.path.join(out, "Heightmap Data"), exist_ok=True)
    written = []
    root = os.path.abspath(library_dir(base))
    for name, data in items:
        td = data.get("TERRAIN_DATA") or {}
        tfd = td.get("terrainFormulaDifficulties") or {}
        for diff, lines in list(tfd.items()):
            if isinstance(lines, list):
                tfd[diff] = [packio.normalize_heightmap_refs(ln, out) for ln in lines]
        if isinstance(td.get("textureFormula"), list):
            td["textureFormula"] = [packio.normalize_heightmap_refs(ln, out)
                                    for ln in td["textureFormula"]]
        safe = _safe_name(name)
        if safe.lower().endswith(".json"):
            safe = safe[:-len(".json")]
        path = os.path.join(data_dir, safe + ".txt")
        if not os.path.abspath(path).startswith(root + os.sep):
            raise ValueError(f"拒绝写出库目录之外的路径：{path}")
        written.append(_write_json(path, data))
    packio.write_shape_luts(out, [(n, json.dumps(d, ensure_ascii=False), {})
                                  for n, d in items])
    meta_path = os.path.join(out, "Import_Settings.txt")
    stems = [os.path.splitext(os.path.basename(x))[0] for x in written]

    def _suggest():
        return packio.suggest_space_center(list(zip(stems, (d for _n, d in items), strict=False)))

    if not os.path.exists(meta_path):
        spec = space_center if space_center is not None else _suggest()
        packio.write_pack_meta(out, len(items),
                               description=f"合并导出：{pack}（{len(items)} 天体）",
                               space_center=spec)
        if report is not None:
            report.update(space_center=spec,
                          space_center_mode="explicit" if space_center is not None else "inferred")
    elif space_center is not None:
        spec = packio.write_space_center(out, space_center)
        if report is not None:
            report.update(space_center=spec, space_center_mode="explicit")
    else:
        cur = _read_space_center(out)
        in_pack = {os.path.splitext(f)[0] for f in os.listdir(data_dir) if f.endswith(".txt")}
        if cur and cur.get("address") not in in_pack:
            if set(in_pack) <= set(stems):
                spec = _suggest()
                packio.write_space_center(out, spec)
                if report is not None:
                    report.update(space_center=spec, space_center_mode="repaired")
            elif report is not None:
                report["space_center_broken"] = cur
    return written


def _read_space_center(out):
    pass
    path = os.path.join(out, "Space_Center_Data.txt")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else None
    except (OSError, ValueError):
        return None


def pack_planet_count(path):
    pass
    n = 0
    data_dir = os.path.join(path, "Planet Data")
    if os.path.isdir(data_dir):
        n += sum(1 for f in os.listdir(data_dir) if f.lower().endswith(".txt"))
    n += sum(1 for f in os.listdir(path) if f.lower().endswith(".json"))
    return n


def list_packs(base=None):
    pass
    d = library_dir(base)
    out = []
    for fn in sorted(os.listdir(d)):
        path = os.path.join(d, fn)
        if os.path.isdir(path):
            out.append({"name": fn, "path": path, "planets": pack_planet_count(path)})
    return out


def delete_pack(name, base=None):
    pass
    pack = _safe_name(name)
    root = os.path.abspath(library_dir(base))
    path = os.path.abspath(os.path.join(root, pack))
    if os.path.normcase(path) == os.path.normcase(root) or not path.startswith(root + os.sep):
        raise ValueError(f"包名不合法: {name!r}")
    if not os.path.isdir(path):
        raise ValueError(f"包文件夹不存在: {path}")
    count = pack_planet_count(path)
    shutil.rmtree(path)
    return count


def _groups_path(base=None):
    return os.path.join(library_dir(base), GROUPS_FILE)


def load_groups(base=None):
    try:
        with open(_groups_path(base), encoding="utf-8") as f:
            g = json.load(f)
        return g if isinstance(g, dict) else {}
    except Exception:
        return {}


def save_groups(groups, base=None):
    with open(_groups_path(base), "w", encoding="utf-8") as f:
        json.dump(groups, f, ensure_ascii=False, indent=2)


def set_group(file_name, group, base=None):
    pass
    fn = _ensure_json(_safe_name(file_name))
    groups = load_groups(base)
    for lst in groups.values():
        if fn in lst:
            lst.remove(fn)
    groups = {g: sorted(lst) for g, lst in groups.items() if lst}
    if group:
        g = _safe_name(group)
        groups.setdefault(g, [])
        if fn not in groups[g]:
            groups[g].append(fn)
        groups[g].sort()
    save_groups(groups, base)


def list_planets(base=None):
    pass
    d = library_dir(base)
    groups = load_groups(base)
    file_to_group = {fn: g for g, lst in groups.items() for fn in lst}
    out = []
    for fn in sorted(os.listdir(d)):
        if not fn.lower().endswith(".json") or fn == GROUPS_FILE:
            continue
        path = os.path.join(d, fn)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = None
        out.append({"name": fn[:-5], "file": fn, "path": path,
                    "group": file_to_group.get(fn, UNGROUPED), "data": data})
    return out


def delete_planet(file_name, base=None):
    fn = _ensure_json(_safe_name(file_name))
    path = os.path.join(library_dir(base), fn)
    if os.path.isfile(path):
        os.remove(path)
    groups = load_groups(base)
    changed = False
    for lst in groups.values():
        if fn in lst:
            lst.remove(fn)
            changed = True
    if changed:
        save_groups(groups, base)
    return os.path.isfile(path) is False
