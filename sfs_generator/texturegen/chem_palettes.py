pass
import numpy as np

CHEM = [
    dict(key="C", name="碳质球粒陨石", code="C 型",
         comp="含水硅酸盐 + 碳质/有机质，反照率最低的常见小行星",
         albedo=0.05, slope=(1.00, 1.00, 1.02), tint=(1.00, 1.00, 1.00),
         surfA="DarkDust02", surfB="None"),
    dict(key="B", name="蓝黑碳质", code="B 型",
         comp="含水黏土 + 磁铁矿，贝努/龙宫那种更暗、略偏蓝的碳质表面",
         albedo=0.045, slope=(0.98, 1.00, 1.04), tint=(1.00, 1.00, 1.00),
         surfA="DarkDust02", surfB="Dark_Dust"),
    dict(key="D", name="富有机质", code="D / P 型",
         comp="托林类有机大分子，特洛伊小行星与彗星的典型表面",
         albedo=0.04, slope=(1.12, 0.98, 0.88), tint=(1.00, 1.00, 1.00),
         surfA="Dark_Dust", surfB="None"),
    dict(key="S", name="球粒陨石", code="S 型",
         comp="橄榄石 + 辉石 + 少量铁镍，最常见的石质小行星",
         albedo=0.15, slope=(1.07, 1.00, 0.91), tint=(1.00, 1.00, 1.00),
         surfA="DryGround", surfB="Sand"),
    dict(key="M", name="铁镍金属", code="M 型",
         comp="铁镍合金为主，光谱平坦、金属反光",
         albedo=0.12, slope=(1.02, 1.00, 0.99), tint=(1.00, 1.00, 1.00),
         surfA="HardRocks02", surfB="Dark_Dust", spec=0.55,
         style=dict(relief=24.0, shade_range=0.64, small_count=300, soften=0.15)),
    dict(key="E", name="顽火辉石", code="E 型",
         comp="几乎无铁的顽火辉石，反照率最高的一类小行星",
         albedo=0.50, slope=(1.00, 1.00, 0.99), tint=(1.00, 1.00, 1.00),
         surfA="HardRocks02", surfB="Dots02"),
    dict(key="V", name="玄武质", code="V 型",
         comp="玄武岩质熔岩，辉石吸收带让它在可见光里偏橄榄灰",
         albedo=0.30, slope=(1.03, 1.00, 0.96), tint=(1.00, 1.02, 0.97),
         surfA="HardRocks02", surfB="Dark_Dust"),
    dict(key="A", name="橄榄石", code="A 型",
         comp="富橄榄石（橄榄陨铁那种），1 µm 吸收带 → 黄绿",
         albedo=0.25, slope=(1.04, 1.02, 0.92), tint=(1.00, 1.03, 0.96),
         surfA="HardRocks02", surfB="Dots02"),
    dict(key="PALL", name="橄榄陨铁", code="石铁",
         comp="橄榄石晶体嵌在铁镍里，切面一半黄绿一半金属",
         albedo=0.22, slope=(1.01, 1.02, 0.94), tint=(1.00, 1.02, 0.97),
         surfA="HardRocks02", surfB="Dots02", spec=0.35,
         style=dict(relief=20.0, soften=0.25)),
    dict(key="CAI", name="富钙铝包体", code="CAI",
         comp="刚玉/钙钛矿等高温难熔矿物，碳质球粒陨石里的白色包裹体",
         albedo=0.55, slope=(1.03, 1.00, 0.99), tint=(1.02, 1.00, 0.99),
         surfA="HardRocks02", surfB="None"),
    dict(key="ICE", name="水冰", code="冰质",
         comp="水冰为主，带少量暗色粉尘；欧罗巴/土卫二那类表面",
         albedo=0.60, slope=(0.94, 0.98, 1.08), tint=(1.00, 1.00, 1.00),
         surfA="Ice02", surfB="Snow"),
    dict(key="SULF", name="单质硫", code="硫质",
         comp="单质硫 + 二氧化硫霜（不是硫化物），木卫一那种黄橙喷发物",
         albedo=0.45, slope=(1.08, 1.02, 0.70), tint=(1.00, 1.00, 1.00),
         surfA="Sand", surfB="Dots02"),
    dict(key="HEM", name="赤铁矿", code="氧化铁",
         comp="三价铁氧化物（赤铁矿/针铁矿），火星尘与锈蚀金属",
         albedo=0.20, slope=(1.13, 0.90, 0.80), tint=(1.00, 1.00, 1.00),
         surfA="DryGround", surfB="Sand"),
    dict(key="REG", name="月壤", code="斜长岩",
         comp="斜长岩 + 撞击玻璃质，月球/水星那种中性灰风化层",
         albedo=0.10, slope=(1.02, 1.00, 0.98), tint=(1.00, 1.00, 1.00),
         surfA="DryGround", surfB="Dots02"),
    dict(key="COM", name="彗核", code="彗核",
         comp="暗色有机质 + 水冰混合，比煤还黑、略偏红",
         albedo=0.03, slope=(1.10, 0.96, 0.86), tint=(1.00, 1.00, 1.00),
         surfA="DarkDust02", surfB="None"),
    dict(key="CH4", name="氮甲烷冰", code="冥王星类",
         comp="氮冰与甲烷冰，冥王星/海卫一那种冷白微黄的挥发物壳",
         albedo=0.55, slope=(1.02, 1.00, 0.96), tint=(1.00, 1.00, 1.00),
         surfA="Snow", surfB="Ice02"),
]

MAT_BY_KEY = {m["key"]: m for m in CHEM}

L_MIN, L_MAX = 0.20, 0.50


def _grey(albedo):
    t = (albedo / 0.70) ** 0.55
    return L_MIN + (L_MAX - L_MIN) * t


def rgb_for(entry):
    g = _grey(entry["albedo"])
    c = np.array([g, g, g]) * np.array(entry["slope"]) * np.array(entry["tint"])
    c = np.clip(c, 0.0, 1.0)
    return (c * 255.0).round().astype(int)


def palette(entry, scale=1.0):
    pass
    base = rgb_for(entry)
    accent = np.clip(base * 1.55 + 18, 0, 255).astype(int)
    return dict(name=entry["name"], base=tuple(int(v) for v in base),
                accent=tuple(int(v) for v in accent),
                surfA=entry["surfA"], surfB=entry["surfB"], surfC="Neutral",
                map=tuple(round(float(v) / 255.0, 3) for v in base))


def table():
    out = []
    for e in CHEM:
        r, g, b = rgb_for(e)
        out.append((e["code"], e["name"], e["comp"], e["albedo"], (int(r), int(g), int(b))))
    return out


if __name__ == "__main__":
    for code, name, comp, alb, rgb in table():
        print(f"{code:6s} {name:6s} 反照率 {alb:.2f}  RGB {rgb}  {comp}")
