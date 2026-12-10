pass

import os
import sys

APP_VERSION = "3.5"

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    PROJECT_ROOT = os.path.dirname(os.path.abspath(sys.executable))
else:
    PROJECT_ROOT = os.path.dirname(PACKAGE_DIR)

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "星球输出")

PLANET_TEXTURES = ["Ariel","Callisto","Ceres","Charon","Deimos","Dione","Earth_WithOceans","Enceladus","Europa","Ganymede","Hydra","Iapetus","Io","Mars","Mercury","Mimas","Miranda","Moon","Naiad","Asteroid","Neptune","Nix","Oberon","Pan","Phobos","Pluto","Proteus","Puck","Rhea","Saturn","Tethys","Thebe","Titan","Titania","Triton","Umbriel","Uranus","Venus"]
SURFACE_TEXTURES = ["DarkDust02","Neutral","Dots02","Snow","Sand","Ice02","HardRocks02","Circles02","Dark_Dust","Blured02","DryGround","None"]
GRADIENT_TEXTURES = ["Atmo_Earth","Atmo_Enceladus","Atmo_Europa","Atmo_Jupiter","Atmo_Mars","Atmo_Neptune","Atmo_Pluto","Atmo_Saturn","Atmo_Sun","Atmo_Titan","Atmo_Triton","Atmo_Uranus","Atmo_Venus","None"]
CLOUD_TEXTURES = ["Earth_Clouds","Earth_Clouds_Front","Jupiter","Neptune","Saturn","Uranus","Venus_Clouds_Front","None"]
RINGS_TEXTURES = ["Saturn_Rings","None"]
OCEAN_MASKS = ["Earth_OceanMask_V2","Titan_LakeMask","None"]
ROCK_TYPES = ["Rock Square","Rock Round"]
PARENT_BODIES = ["Sun","Earth","Mars","Jupiter","Saturn","Uranus","Neptune","None"]

PRIORITY_PRESETS = ("Earth", "Mars", "Sun", "Saturn", "Moon", "Near_Earth_Asteroid", "Pan")

ENABLE_TO_TAB = {
    "ENABLE.ATMOSPHERE_PHYSICS_DATA": "atmo",
    "ENABLE.ATMOSPHERE_VISUALS_DATA": "visuals",
    "ENABLE.TERRAIN_DATA": "terrain",
    "ENABLE.WATER_DATA": "water",
    "ENABLE.FRONT_CLOUDS_DATA": "clouds",
    "ENABLE.RINGS_DATA": "rings",
    "ENABLE.POST_PROCESSING": "post",
    "ENABLE.ORBIT_DATA": "orbit",
}

RESOURCE_CATEGORIES = [
    ("PLANET",  "星球贴图 planetTexture", PLANET_TEXTURES),
    ("SURFACE", "地表贴图 surfaceTexture", SURFACE_TEXTURES),
    ("GRADIENT","光晕贴图 GRADIENT.texture", GRADIENT_TEXTURES),
    ("CLOUD",   "云层/前置云贴图", CLOUD_TEXTURES),
    ("RING",    "星环贴图 ringsTexture", RINGS_TEXTURES),
    ("OCEAN",   "海洋掩码 oceanMaskTexture", OCEAN_MASKS),
    ("PARENT",  "父天体名称", PARENT_BODIES),
]
RESOURCE_LABEL = {k: lbl for k, lbl, _ in RESOURCE_CATEGORIES}
RESOURCE_BUILTIN = {k: lst for k, _, lst in RESOURCE_CATEGORIES}

CONFIG_PATH = os.path.join(PROJECT_ROOT, "sfs_generator_config.json")
STATUS_READY = "就绪 | Ctrl+G 生成 | 悬停控件查看提示"
TAB_ORDER = ["base","atmo","visuals","terrain","water","clouds","rings","orbit","post","achieve","landmarks","preview"]

DEFAULT_FOG = [
    {"color": {"r": 0.5, "g": 0.3, "b": 0.1, "a": 0.0}, "distance": 0.0},
    {"color": {"r": 0.4, "g": 0.2, "b": 0.05, "a": 0.5}, "distance": 500.0}
]
FOG_STATIC = [
    {"color": {"r": 0.5, "g": 0.3, "b": 0.1, "a": 0.0}, "distance": 0.0},
    {"color": {"r": 0.4, "g": 0.2, "b": 0.05, "a": 0.35}, "distance": 0.0}
]
PP_ATMO_FADE = [
    {"height": 0.0, "shadowIntensity": 1.75, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 50000.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_GAS_GIANT = [
    {"height": 0.0, "shadowIntensity": 1.75, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 20000.0, "shadowIntensity": 1.75, "starIntensity": 0.5, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 60000.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_NO_ATMO = [
    {"height": 0.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 1.0, "contrast": 1.1, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_SUN = [
    {"height": 0.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 0.9, "contrast": 0.8, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_SATURN = [
    {"height": 30000.0, "shadowIntensity": 1.35, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.1, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 100000.0, "shadowIntensity": 1.75, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 150000.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_MOON = [
    {"height": 10000.0, "shadowIntensity": 1.75, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 15000.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_CAUGHT_ASTEROID = [
    {"height": 3000.0, "shadowIntensity": 1.75, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0},
    {"height": 5000.0, "shadowIntensity": 1.75, "starIntensity": 1.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0}
]
PP_PAN = [
    {"height": 0.0, "shadowIntensity": 1.75, "starIntensity": 0.0, "hueShift": 0.0, "saturation": 0.95, "contrast": 1.2, "red": 1.0, "green": 1.0, "blue": 1.0}
]

POST_PROCESSING_NOTE = (
    "后处理滤镜（POST_PROCESSING）请保守使用：多数需求根本不需要动它——宁可不加，或只做一点点。"
    "原版 40 个星球的滤镜都贴着中性值（实测 63 帧：red/green/blue 0.85~1.11、saturation 0.80~1.25、"
    "contrast 0.80~1.50、hueShift ≤10、shadowIntensity 1.35~1.75），超出这个范围基本就是滤镜味过重。\n"
    "AI 生成星球最常见的翻车，是用滤镜去“染色”：大幅改 red/green/blue、saturation、contrast，"
    "把整颗星球的颜色都改掉了（那是全局滤镜，不是配色）。\n"
    "要改地貌/形状请改 TERRAIN_DATA；要改星球外观色请改 BASE_DATA.mapColor 与贴图名；"
    "确实需要才动 POST_PROCESSING，并且只做小幅调整（用户只说“微调/不要滤镜”时，宁可原样保留）。"
)
TERRAIN_NOTE = (
    "地形公式怎么写才不像锯齿（实测口径）：\n"
    "① 形状层/基底层：第 2 位填行星周长 2πR（LUT 正好绕一圈、首尾无缝），它决定轮廓，振幅不受 10% 限制。\n"
    "② 细节层：坡度 = 振幅 × LUT 陡度 ÷ 平铺尺寸，控制在 ≤1（1.0 ≈ 45°；陡度：Perlin 44、Craters 64、"
    "Noise 50、PanRidge 49、Moon 290）。原版细节层最陡 2.1、常规卫星都在 0.5 以下；"
    "振幅大而平铺尺寸小的层，进游戏就是满屏尖牙。\n"
    "③ 稳妥起步：细节层平铺尺寸取周长÷10~20、振幅 ≤ 基底振幅的 10%；想要更细的颗粒就同时把振幅降下来"
    "（suggest_terrain_lines 给的就是这个口径）。"
)
MAP_COLOR_NOTE = (
    "星图颜色（BASE_DATA.mapColor）决定星图上圆点与名字的颜色，建议取得鲜艳些：贴近该天体的真实色相，"
    "但别用灰暗色——星图上星点很小、背景又是黑的，灰暗色几乎认不出是哪颗星。"
    "分量可以 >1（原版太阳就是 {2,2,2}，逐通道顶满、不发光），但别整颗写成纯白。"
)
DEFAULT_LANDMARKS = []

TERRAIN_SNIPPETS = {
    "平原 + 陨石坑（默认类地）": [
        "PLAINS = AddHeightMap(Perlin, 2000, 5)",
        "OUTPUT = AddHeightMap(Craters, 800, 15, null, PLAINS)",
        "OUTPUT = AddHeightMap(Perlin, 100, 0.5)",
    ],
    "月球剖面基底（Moon_Normal，R=86500）": [
        "OUTPUT = AddHeightMap(Moon_Normal, 543495.5290710, 250)",
    ],
    "赤道脊飞碟轮廓（PanRidge，R=705）": [
        "OUTPUT = AddHeightMap(PanRidge, 4429.6456416, 500)",
    ],
    "密集双层陨石坑": [
        "OUTPUT = AddHeightMap(Craters, 500, 20)",
        "OUTPUT = AddHeightMap(Craters, 200, 10)",
    ],
    "平滑平原（低振幅）": [
        "OUTPUT = AddHeightMap(Perlin, 300, 3)",
    ],
    "月海平原 + 陨石坑": [
        "PLAINS = AddHeightMap(Moon_Plains, 800, 4)",
        "OUTPUT = AddHeightMap(Craters, 300, 12, null, PLAINS)",
    ],
    "峡谷剖面（TethysChasmata，土卫四）": [
        "OUTPUT = AddHeightMap(TethysChasmata, 1120000, 800)",
    ],
}

NOISE_TYPES = ["ArielCliffsCraters", "Cliff", "CliffsCraters", "CliffsCraters02", "Crater_Edge",
    "Craters", "CratersCharon", "CratersIapetus", "Deimos", "DioneChasmata", "HydraShape",
    "Iapetus", "IapetusRidge", "Io", "Mars", "Mars_Plains", "Mars_RSS", "Mercury",
    "Mercury_Plains", "MimasShape", "Miranda", "Moon", "Moon_Normal", "Moon_Plains",
    "NaiadShape", "NixShape", "Noise", "OberonChasma", "PanRidge", "Perlin", "Phobos",
    "PlutoCanyon", "Proteus", "PuckShape", "RheaShape", "TethysChasmata", "ThebeShape",
    "Titan", "UmbrielCraters", "Venus", "Venus_Plains"]
PP_FIELDS = ["height","shadowIntensity","starIntensity","hueShift","saturation","contrast","red","green","blue"]
PP_DEFAULTS = {"height":0.0,"shadowIntensity":1.75,"starIntensity":0.0,"hueShift":0.0,
    "saturation":0.95,"contrast":1.2,"red":1.0,"green":1.0,"blue":1.0}
