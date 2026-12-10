pass
import base64
import json
import os
import re

from .constants import OUTPUT_DIR
from .texturegen.registry import DEFAULT_RADIUS, TYPES

_NAME_RE = re.compile(r"[0-9A-Za-z_\-\u4e00-\u9fff]{1,64}")


class _PlaceholderError(ValueError):
    def __init__(self, message, code="invalid_argument", field=None, fix=None, example=None):
        super().__init__(message)
        self.code, self.field, self.fix, self.example = code, field, fix, example


_Err = _PlaceholderError


def _render_mod():
    try:
        from .texturegen import render
        return render
    except ImportError as e:
        raise _Err(f"贴图渲染需要 numpy + Pillow：{e}。装：py -3.11 -m pip install numpy pillow",
                   code="missing_dependency",
                   fix="py -3.11 -m pip install numpy pillow",
                   example='render_texture(type="asteroid_dark", seed=3)') from e


def _sheet_mod():
    from .texturegen import sheet
    return sheet


def _type(key):
    td = TYPES.get(str(key))
    if td is None:
        raise _Err(f"未知类型: {key!r}", field="type",
                   fix="先调 texture_types() 看 16 个 key",
                   example='render_texture(type="asteroid_dark")')
    return td


def _stem(raw, default):
    s = str(raw or default).strip()
    if not _NAME_RE.fullmatch(s):
        raise _Err(f"名字不合法: {raw!r}", field="name",
                   fix="只用字母/数字/下划线/连字符/中文，1~64 字",
                   example='render_texture(type="cratered_grey", name="MoonRock")')
    return s


def _out_dir(args, name):
    out = args.get("out")
    if not out:
        out = os.path.join(OUTPUT_DIR, "贴图", name)
    return os.path.abspath(str(out))


def tool_texture_types(_args):
    rows = []
    for key, td in TYPES.items():
        rows.append({
            "key": key,
            "cls": td.cls,
            "cn": td.cn,
            "note": td.note,
            "materials": list(td.materials),
            "default_material": td.default_material,
            "default_radius": DEFAULT_RADIUS[key],
        })
    return {"count": len(rows), "classes": ["小行星", "彗星", "矮行星", "岩石行星"], "types": rows}


def tool_render_texture(args):
    key = args.get("type")
    td = _type(key)
    render = _render_mod()
    from .texturegen.spec import SurfaceSpec

    radius = args.get("radius")
    radius = float(radius) if radius is not None else float(DEFAULT_RADIUS[key])
    if not (radius > 0.0):
        raise _Err("radius 必须 > 0（米）", field="radius")
    seed = int(args.get("seed", 1))
    size = int(args.get("size", 512))
    if not (64 <= size <= 2048):
        raise _Err("size 取 64~2048", field="size")
    material = args.get("material")
    if material and td.materials and material not in td.materials:
        raise _Err(f"{key} 不支持材质 {material!r}；可选：{', '.join(td.materials)}",
                   field="material", fix="留空用默认材质，或从可选里选一个")
    name = _stem(args.get("name"), f"{key}_{seed}")
    out = _out_dir(args, name)
    spec = SurfaceSpec(name, key, radius, seed=seed, material=material)

    tex_dir = os.path.join(out, "Texture Data")
    png = os.path.join(tex_dir, name + ".png")
    render.render_png(spec, png, size=size, material=material)

    lines = render.terrain_lines(spec)
    info = {
        "type": key,
        "name": name,
        "radius": radius,
        "rscale": spec.rscale,
        "size": size,
        "texture": png,
        "config": render.config_for(spec, name, material=material),
        "terrain_lines": lines,
        "note": ("config 可直接塞 build(state=...)。用 terrain_lines（内置 LUT）时 "
                 "Import_Settings 的 includeDefaultHeightmaps 必须 true；"
                 "用 heightmap_lut（自定义 LUT）时公式已带 .txt，二者不要混用。"),
    }
    if args.get("bake_lut"):
        lut_points = int(args.get("lut_points", 721))
        files, formulas = render.bake_luts(spec, os.path.join(out, "Heightmap Data"),
                                           name, points=lut_points)
        info["heightmap_lut"] = {
            "points": lut_points,
            "files": files,
            "formulas": formulas,
        }
    if args.get("as_image", True):
        with open(png, "rb") as fh:
            data = base64.b64encode(fh.read()).decode("ascii")
        return {"_content": [
            {"type": "image", "mimeType": "image/png", "data": data},
            {"type": "text", "text": json.dumps(info, ensure_ascii=False, indent=1)},
        ]}
    return info


def tool_texture_sheet(args):
    render = _render_mod()
    sheet = _sheet_mod()
    from .texturegen.spec import SurfaceSpec

    raw = args.get("types")
    if raw is None:
        keys = list(TYPES)
    elif isinstance(raw, str):
        keys = [x.strip() for x in raw.split(",") if x.strip()]
    else:
        keys = [str(x).strip() for x in raw if str(x).strip()]
    if not keys:
        raise _Err("types 不能为空", field="types")
    for k in keys:
        _type(k)
    seed = int(args.get("seed", 1))
    size = int(args.get("size", 256))
    if not (64 <= size <= 2048):
        raise _Err("size 取 64~2048", field="size")
    out = args.get("out")
    if out and str(out).lower().endswith(".png"):
        path = os.path.abspath(str(out))
    else:
        path = os.path.join(os.path.abspath(str(out or os.path.join(OUTPUT_DIR, "贴图"))), "_sheet.png")

    items = []
    for key in keys:
        td = TYPES[key]
        spec = SurfaceSpec(key, key, DEFAULT_RADIUS[key], seed=seed)
        rgba = render.render_array(spec, size=size, material=td.default_material)
        items.append((td, rgba, f"R={DEFAULT_RADIUS[key]:,.0f} m · seed {seed}"))
    sheet.make_sheet(items, path, cell=260,
                     title=f"SFS 星球贴图 · {len(keys)} 类样张",
                     subtitle="程序化生成 · 圆盘外黑底 · 未叠云/大气")
    info = {"sheet": path, "count": len(keys), "types": keys, "seed": seed, "size": size}
    if args.get("as_image", True):
        with open(path, "rb") as fh:
            data = base64.b64encode(fh.read()).decode("ascii")
        return {"_content": [
            {"type": "image", "mimeType": "image/png", "data": data},
            {"type": "text", "text": json.dumps(info, ensure_ascii=False, indent=1)},
        ]}
    return info


EXTRA_TOOLS = [
    {
        "name": "texture_types",
        "description": ("列出 16 类可画天体（小行星/彗星/矮行星/岩石行星）、材质族与默认半径；只读。"
                        "例: texture_types()"),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "render_texture",
        "description": ("程序化生成一张球体贴图（RGBA，圆外黑底）+ 三档地形公式；"
                        "bake_lut=true 另写 721 点自定义 LUT。返回的 config 可直接塞 build(state=...)。"
                        '例: render_texture(type="asteroid_dark", seed=3)'),
        "inputSchema": {
            "type": "object", "required": ["type"],
            "properties": {
                "type": {"type": "string", "enum": list(TYPES),
                         "description": "类型 key；先调 texture_types() 看全表"},
                "seed": {"type": "integer", "default": 1, "description": "随机种子；同 type+seed 必得同一张"},
                "size": {"type": "integer", "default": 512, "description": "贴图边长，64~2048"},
                "radius": {"type": "number", "description": "真实半径（米）；不填按该类型默认值"},
                "material": {"type": "string",
                             "description": "小行星/彗星可选材质（C/B/D/S/M/E/V/A/HEM/REG/COM…）；留空用默认"},
                "name": {"type": "string", "description": "贴图/LUT 文件名；默认 <type>_<seed>"},
                "out": {"type": "string",
                        "description": "输出根目录；默认 星球输出/贴图/<name>，会写 Texture Data/ 与 Heightmap Data/"},
                "bake_lut": {"type": "boolean", "default": False,
                             "description": "true 额外写三档自定义 LUT（<name>.txt / _Hard / _Realistic）"},
                "lut_points": {"type": "integer", "default": 721, "description": "LUT 总点数，首尾闭合"},
                "as_image": {"type": "boolean", "default": True, "description": "true 直接回 PNG 预览"},
            },
        },
    },
    {
        "name": "texture_sheet",
        "description": ("把多类拼一张带中文标注的样张，默认 16 类全画。"
                        "例: texture_sheet(size=256)"),
        "inputSchema": {
            "type": "object",
            "properties": {
                "types": {"type": "array", "items": {"type": "string"},
                          "description": "要画的 key 列表；不填 = 全部 16 类"},
                "seed": {"type": "integer", "default": 1},
                "size": {"type": "integer", "default": 256, "description": "单颗边长，64~2048"},
                "out": {"type": "string", "description": "输出目录或 .png 路径；默认 星球输出/贴图/_sheet.png"},
                "as_image": {"type": "boolean", "default": True},
            },
        },
    },
]

EXTRA_EXAMPLES = {}
EXTRA_HANDLERS = {
    "texture_types": tool_texture_types,
    "render_texture": tool_render_texture,
    "texture_sheet": tool_texture_sheet,
}


def install(err_cls):
    global _Err
    _Err = err_cls
    globals()["_Err"] = err_cls
