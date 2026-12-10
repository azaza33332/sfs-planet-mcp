pass
import os

from .registry import CLASS_ORDER

_CLS_COL = {
    "小行星": (232, 168, 74),
    "彗星": (96, 200, 220),
    "矮行星": (168, 140, 230),
    "岩石行星": (120, 190, 120),
}


def make_sheet(items, path, cell=280, title="SFS 星球贴图 · 样张",
               subtitle="程序化生成 · 圆盘外黑底 · 未叠云/大气"):
    pass
    from PIL import Image, ImageDraw

    from sfs_generator.system_map import _load_font

    cols = 4
    gap, lab = 14, 68
    rows = max(1, (len(items) + cols - 1) // cols)
    w = gap + cols * (cell + gap)
    h = 78 + rows * (cell + lab + gap) + 26
    sheet = Image.new("RGB", (w, h), (16, 19, 26))
    dr = ImageDraw.Draw(sheet)
    f_title, _ = _load_font(22)
    f_name, _ = _load_font(18)
    f_ct, _ = _load_font(12)
    f_meta, _ = _load_font(12)
    dr.text((gap + 2, 16), title, font=f_title, fill=(235, 240, 248))
    dr.text((gap + 2, 46), subtitle, font=f_meta, fill=(150, 160, 176))
    for i, (td, rgba, sub) in enumerate(items):
        x = gap + (i % cols) * (cell + gap)
        y = 78 + (i // cols) * (cell + lab + gap)
        im = Image.fromarray(rgba).resize((cell, cell), Image.LANCZOS)
        sheet.paste(im, (x, y))
        dr.rectangle([x, y, x + cell - 1, y + cell - 1], outline=(44, 50, 62))
        dr.rectangle([x, y, x + 4, y + cell - 1], fill=_CLS_COL.get(td.cls, (120, 120, 120)))
        dr.text((x + 10, y + cell + 5), f"{td.cn}  ·  {td.cls}", font=f_name, fill=(238, 242, 250))
        dr.text((x + 10, y + cell + 28), td.key, font=f_ct, fill=(150, 162, 180))
        dr.text((x + 10, y + cell + 46), sub or td.note, font=f_meta, fill=(118, 130, 148))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path, optimize=True)
    return path, CLASS_ORDER
