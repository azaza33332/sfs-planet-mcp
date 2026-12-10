pass
from dataclasses import dataclass


@dataclass(frozen=True)
class TypeDef:
    key: str
    cls: str
    cn: str
    note: str = ""
    materials: tuple = ()
    default_material: str | None = None
    relief: dict | None = None
    haumea_normals: bool = False
    surface: tuple = ("DryGround", "Dots02")


_TYPES = [
    TypeDef("asteroid_dark", "小行星", "碳质暗", "C/B/D 型碳质，最暗的一族",
            ("C", "B", "D"), "C", surface=("DarkDust02", "None")),
    TypeDef("asteroid_rust", "小行星", "锈红", "S/HEM 型，偏红棕",
            ("HEM", "S"), "HEM", surface=("DryGround", "Sand")),
    TypeDef("asteroid_grey", "小行星", "灰岩", "REG/E 型，灰色石质",
            ("REG", "E"), "REG", surface=("DryGround", "Dots02")),
    TypeDef("asteroid_metal", "小行星", "金属", "M 型铁镍，带金属高光",
            ("M",), "M", surface=("HardRocks02", "Dark_Dust")),
    TypeDef("asteroid_basalt", "小行星", "玄武", "V/A 型玄武质",
            ("V", "A"), "V", surface=("HardRocks02", "Dark_Dust")),
    TypeDef("centaur", "小行星", "半人马", "D/COM，冰尘混合",
            ("D", "COM"), "D", surface=("DarkDust02", "Dark_Dust")),
    TypeDef("comet", "彗星", "彗核", "COM/D，最暗的彗核",
            ("COM", "D"), "COM", surface=("DarkDust02", "None")),
    TypeDef("dwarf_pluto", "矮行星", "冥王", "冰质矮行星，暗红极区",
            relief=dict(big=(4, 8), small=160, rho_min=0.5, rho_max=7.0, relief=8.0),
            surface=("Ice02", "Snow")),
    TypeDef("dwarf_charon", "矮行星", "卡戎", "灰色冰质，大坑",
            relief=dict(big=(8, 14), small=220, rho_min=0.5, rho_max=9.0, relief=9.0),
            surface=("Ice02", "Snow")),
    TypeDef("dwarf_ceres", "矮行星", "谷神", "灰色，碳酸盐亮斑",
            relief=dict(big=(10, 16), small=350, rho_min=0.5, rho_max=11.0, relief=9.0),
            surface=("DryGround", "Dots02")),
    TypeDef("dwarf_haumea", "矮行星", "妊神", "高反照率冰质，无坑",
            haumea_normals=True, surface=("Ice02", "Snow")),
    TypeDef("dwarf_makemake", "矮行星", "鸟神", "红棕色冰质",
            relief=dict(big=(5, 10), small=120, rho_min=0.5, rho_max=8.0, relief=7.0),
            surface=("Ice02", "Dots02")),
    TypeDef("dwarf_eris", "矮行星", "阋神", "高反照率冰质",
            relief=dict(big=(5, 10), small=140, rho_min=0.5, rho_max=8.0, relief=7.0),
            surface=("Ice02", "Snow")),
    TypeDef("cratered_grey", "岩石行星", "灰色坑洼", "月球式灰岩",
            relief=dict(big=(12, 20), small=450, rho_min=0.5, rho_max=14.0, relief=10.0),
            surface=("DryGround", "Dots02")),
    TypeDef("cratered_iron", "岩石行星", "铁质坑洼", "水星式铁质",
            relief=dict(big=(14, 22), small=480, rho_min=0.4, rho_max=10.0, relief=10.0),
            surface=("DryGround", "HardRocks02")),
    TypeDef("twotone", "岩石行星", "双色", "土卫八式明暗两面",
            relief=dict(big=(10, 18), small=400, rho_min=0.5, rho_max=14.0, relief=9.0),
            surface=("Ice02", "Dots02")),
]

TYPES = {t.key: t for t in _TYPES}
CLASS_ORDER = ("小行星", "彗星", "矮行星", "岩石行星")

DEFAULT_RADIUS = {
    "asteroid_dark": 5.0e4, "asteroid_rust": 8.0e4, "asteroid_grey": 4.5e4,
    "asteroid_metal": 1.1e5, "asteroid_basalt": 2.1e5, "centaur": 1.1e5,
    "comet": 8.0e3,
    "dwarf_pluto": 1.19e6, "dwarf_charon": 6.06e5, "dwarf_ceres": 4.7e5,
    "dwarf_haumea": 7.8e5, "dwarf_makemake": 7.15e5, "dwarf_eris": 1.163e6,
    "cratered_grey": 1.737e6, "cratered_iron": 2.6e6, "twotone": 7.35e5,
}
