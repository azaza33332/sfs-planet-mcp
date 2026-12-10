pass

import math
import re

from .builders import landmark_span
from .constants import RESOURCE_BUILTIN, RESOURCE_LABEL


class Diag(list):
    pass

    def __init__(self):
        super().__init__()
        self.struct = []

    def add(self, msg, field=None, difficulty=None, layer=None):
        self.append(msg)
        self.struct.append({"field": field, "msg": msg,
                            "difficulty": difficulty, "layer": layer})


def default_resource_lists():
    pass
    from . import game_presets
    lists = {k: list(v) for k, v in RESOURCE_BUILTIN.items()}
    lists["PARENT"] = lists["PARENT"] + game_presets.names()
    return lists


_CONTOUR_STEMS = None


def _contour_stems():
    pass
    global _CONTOUR_STEMS
    if _CONTOUR_STEMS is None:
        from . import game_presets
        _CONTOUR_STEMS = tuple(s.lower() for s in game_presets.names())
    return _CONTOUR_STEMS


def validate(data, resource_lists=None):
    pass
    errors, warnings = Diag(), Diag()
    base = data.get("BASE_DATA", {})
    r = base.get("radius", 0)
    r_num = r if isinstance(r, (int, float)) else 0
    if r_num <= 0: errors.add("半径必须大于0", field="BASE_DATA.radius")
    if r_num > 3.4e38: errors.add("半径超出 float 上限 3.4e38", field="BASE_DATA.radius")
    if 0 < r_num < 100:
        warnings.add("半径小于100m，可能导致物理异常", field="BASE_DATA.radius")
    g = base.get("gravity", 0)
    if isinstance(g, (int, float)) and g > 300:
        warnings.add("表面重力超过指南参考上限 300 m/s²", field="BASE_DATA.gravity")

    orbit = data.get("ORBIT_DATA")
    if orbit:
        if not str(orbit.get("parent", "")).strip():
            errors.add("启用轨道时父天体不能为空", field="ORBIT_DATA.parent")
        ecc = orbit.get("eccentricity", 0)
        if isinstance(ecc, (int, float)) and not (0 <= ecc < 1):
            errors.add("偏心率必须在 [0, 1) 范围内，绝对不能等于 1",
                       field="ORBIT_DATA.eccentricity")
        if orbit.get("direction", 1) not in (1, -1):
            errors.add("轨道方向必须为 1 或 -1", field="ORBIT_DATA.direction")
        sma = orbit.get("semiMajorAxis", 0)
        if not isinstance(sma, (int, float)) or sma <= 0:
            errors.add("半长轴必须大于0", field="ORBIT_DATA.semiMajorAxis")
        elif r_num and sma <= r_num:
            warnings.add("半长轴不大于本星半径，请确认其大于父天体半径",
                         field="ORBIT_DATA.semiMajorAxis")
        soi = orbit.get("multiplierSOI", 4.0)
        if isinstance(soi, (int, float)) and not (1.0 <= soi <= 8.0):
            warnings.add("SOI 倍数超出实测范围（游戏自带 1.0~8.0；气态巨行星 1.0~1.5，月球 1.35）",
                         field="ORBIT_DATA.multiplierSOI")
        if (isinstance(sma, (int, float)) and sma > 0
                and isinstance(ecc, (int, float)) and 0 <= ecc < 1):
            apo = sma * (1 + ecc)
            if apo > 1.0e12:
                warnings.add(
                    f"远日点约 {apo:.2e} m 超出星图绘制范围（经验上限 ~1e12 m）：轨道线按弧段"
                    "绘制并随屏幕裁剪，极端轨道在星图上只显示局部弧、缩放时可见段还会变化"
                    "（实测远日点 4.5e12 会残缺、7.5e11 正常）；要完整显示请压缩半长轴",
                    field="ORBIT_DATA.semiMajorAxis")

    atmo = data.get("ATMOSPHERE_PHYSICS_DATA")
    if atmo:
        density = atmo.get("density", 0)
        if isinstance(density, (int, float)):
            if density < 0:
                errors.add("大气密度不能为负", field="ATMOSPHERE_PHYSICS_DATA.density")
            if density > 1.5:
                warnings.add("大气密度过大 (>1.5)，可能不真实",
                             field="ATMOSPHERE_PHYSICS_DATA.density")
        curve = atmo.get("curve", 8)
        if isinstance(curve, (int, float)) and not (5.0 <= curve <= 20.0):
            warnings.add("衰减曲率建议在 5.0~20.0 之间", field="ATMOSPHERE_PHYSICS_DATA.curve")
        shock = atmo.get("shockwaveIntensity", 0)
        if isinstance(shock, (int, float)) and not (0 <= shock <= 5.0):
            warnings.add("激波强度实际有效范围 0~5.0",
                         field="ATMOSPHERE_PHYSICS_DATA.shockwaveIntensity")

    terrain_data = data.get("TERRAIN_DATA")
    if terrain_data is None and orbit is not None and not data.get("FRONT_CLOUDS_DATA"):
        warnings.add("非恒星天体缺少 TERRAIN_DATA 将显示为纯黑天体（恒星与气态巨行星除外）",
                     field="TERRAIN_DATA")

    terrain_tex = (terrain_data or {}).get("TERRAIN_TEXTURE_DATA", {})
    vis = data.get("ATMOSPHERE_VISUALS_DATA", {})
    tex_checks = [
        (terrain_tex.get("planetTexture"), "PLANET"),
        (terrain_tex.get("surfaceTexture_A"), "SURFACE"),
        (terrain_tex.get("surfaceTexture_B"), "SURFACE"),
        (terrain_tex.get("terrainTexture_C", terrain_tex.get("surfaceTexture_C")), "SURFACE"),
        (vis.get("GRADIENT", {}).get("texture"), "GRADIENT"),
        (vis.get("CLOUDS", {}).get("texture"), "CLOUD"),
        ((data.get("FRONT_CLOUDS_DATA") or {}).get("cloudsTexture"), "CLOUD"),
        ((data.get("RINGS_DATA") or {}).get("ringsTexture"), "RING"),
        ((data.get("WATER_DATA") or {}).get("oceanMaskTexture"), "OCEAN"),
        ((orbit or {}).get("parent"), "PARENT"),
    ]
    for name, cat in tex_checks:
        if not name or name == "None":
            continue
        if resource_lists is not None and name not in resource_lists.get(cat, []):
            warnings.add(f"'{name}' 不在「{RESOURCE_LABEL[cat]}」的内置/自定义清单中，"
                         f"请确认对应文件存在且可调用（指南附录）",
                         field=cat, layer=f"{RESOURCE_LABEL[cat]}：{name}")

    si = terrain_tex.get("shadowIntensity")
    if isinstance(si, (int, float)) and not (0.0 <= si <= 13.0):
        warnings.add("阴影亮度超出实测范围（游戏自带 0.0~13.0）",
                     field="TERRAIN_DATA.TERRAIN_TEXTURE_DATA.shadowIntensity")

    keys = data.get("POST_PROCESSING", {}).get("keys", [])
    if not isinstance(keys, list):
        errors.add("POST_PROCESSING.keys 必须是数组", field="POST_PROCESSING.keys")
    elif keys:
        hs = [k.get("height", 0) for k in keys if isinstance(k, dict)]
        if hs != sorted(hs):
            errors.add("POST_PROCESSING keys 必须按 height 升序排列", field="POST_PROCESSING.keys")
        if hs and hs[0] < 0:
            errors.add("POST_PROCESSING height 最小有效值为 0.0",
                       field="POST_PROCESSING.keys")

    fogk = vis.get("FOG", {}).get("keys", [])
    if not isinstance(fogk, list):
        errors.add("FOG.keys 必须是数组", field="ATMOSPHERE_VISUALS_DATA.FOG.keys")

    rings = data.get("RINGS_DATA")
    if rings:
        s, e = rings.get("startRadius", 0), rings.get("endRadius", 0)
        if s >= e:
            errors.add("星环内半径必须小于外半径", field="RINGS_DATA.startRadius/endRadius")
        if r_num and s < r_num:
            warnings.add("星环内半径小于星球半径，星环可能穿入行星球体",
                         field="RINGS_DATA.startRadius")

    fz = (terrain_data or {}).get("flatZones", [])
    if isinstance(fz, list):
        for i, z in enumerate(fz):
            if isinstance(z, dict):
                ang = z.get("angle", 0)
                if isinstance(ang, (int, float)) and abs(ang) > 2 * math.pi + 1e-6:
                    warnings.add(f"flatZones[{i}].angle={ang} 超过 2π，疑似误用角度制（应为弧度）",
                                 field="TERRAIN_DATA.flatZones", layer=f"flatZones[{i}]")

    for i, lm in enumerate(data.get("LANDMARKS") or []):
        if isinstance(lm, dict):
            s, e = lm.get("startAngle", 0), lm.get("endAngle", 0)
            if isinstance(s, (int, float)) and isinstance(e, (int, float)):
                span = landmark_span(s, e)
                if not (0 <= s <= 360) or not (-360 <= e <= 720):
                    warnings.add(f"LANDMARKS[{i}] 角度应在 0~360 度（跨 0° 时终点可超过 360）",
                                 field="LANDMARKS", layer=f"LANDMARKS[{i}]")
                elif span > 360.0 + 1e-6:
                    warnings.add(f"LANDMARKS[{i}] 跨度 {span:.1f}° 超过一整圈",
                                 field="LANDMARKS", layer=f"LANDMARKS[{i}]")

    _stems = _contour_stems()

    def _is_contour(nl):
        if "shape" in nl or "ridge" in nl:
            return True
        return any(nl == s or nl.startswith(s + "_") for s in _stems)

    if r_num and terrain_data:
        from .preview import difficulty_radius
        tfd = terrain_data.get("terrainFormulaDifficulties", {})
        scale_obj = (data.get("BASE_DATA") or {}).get("radiusDifficultyScale") or {}
        for diff in ("Normal", "Hard", "Realistic"):
            r_d = difficulty_radius(r_num, scale_obj, diff)
            total = 0.0
            for idx, line in enumerate(tfd.get(diff, []) or []):
                m = re.search(r'AddHeightMap\(\s*([A-Za-z0-9_.]+)\s*,\s*[-\d.eE+]+,\s*([-\d.eE+]+)', line)
                if not m:
                    continue
                noise = m.group(1).lower()
                if idx == 0 or _is_contour(noise):
                    continue
                try:
                    total += abs(float(m.group(2)))
                except ValueError:
                    pass
            if total > r_d * 0.1:
                warnings.add(f"{diff} 难度非轮廓层振幅合计约 {total:.0f} m，超过指南建议的"
                                f"该难度半径 10%（{r_d*0.1:.0f} m）；个别预设也在此之上，"
                                f"仅作提示（易错点第二条）",
                                field="TERRAIN_DATA.terrainFormulaDifficulties", difficulty=diff)

    _MASK_TERRAIN_TOTALS = {"Earth_OceanMask_V2": 6.0, "Titan_LakeMask": 1519.0}
    _mask = (data.get("WATER_DATA") or {}).get("oceanMaskTexture")
    if r_num and terrain_data and _mask in _MASK_TERRAIN_TOTALS:
        total = 0.0
        for idx, line in enumerate((terrain_data.get("terrainFormulaDifficulties") or {}).get("Normal", []) or []):
            m = re.search(r'AddHeightMap\(\s*([A-Za-z0-9_.]+)\s*,\s*[-\d.eE+]+,\s*([-\d.eE+]+)', line)
            if not m:
                continue
            if idx == 0 or _is_contour(m.group(1).lower()):
                continue
            try:
                total += abs(float(m.group(2)))
            except ValueError:
                pass
        official = _MASK_TERRAIN_TOTALS[_mask]
        if total > official * 3:
            warnings.add(
                f"该星球用海陆掩码（{_mask}）：掩码贴图是按官方地形手绘的，非轮廓层振幅合计 "
                f"{total:.0f} m 已达官方（约 {official:.0f} m）的 3 倍以上——海岸线/湖泊会与掩码"
                "错位（海域被陆地顶出或被淹没）。想改起伏请同时自绘匹配的掩码与贴图",
                field="WATER_DATA.oceanMaskTexture")

    if terrain_data:
        from .preview import parse_formula_stmt
        tfd2 = terrain_data.get("terrainFormulaDifficulties", {})
        unknown = []
        for diff in ("Normal", "Hard", "Realistic"):
            for line in tfd2.get(diff, []) or []:
                if line.strip() and parse_formula_stmt(line) is None:
                    unknown.append(f"{diff}: {line.strip()[:60]}")
        if unknown:
            warnings.add("有公式行无法识别（游戏与预览都会忽略它）：" + "；".join(unknown[:3]),
                         field="TERRAIN_DATA.terrainFormulaDifficulties")

        from . import preview as _preview
        from .constants import NOISE_TYPES
        seen_lut = set()
        for diff in ("Normal", "Hard", "Realistic"):
            for line in (terrain_data.get("terrainFormulaDifficulties") or {}).get(diff, []) or []:
                for mm in re.finditer(r'AddHeightMap\(\s*([A-Za-z0-9_.]+)', line):
                    name = mm.group(1)
                    if "." in name or name in NOISE_TYPES or name in seen_lut:
                        continue
                    if _preview.load_heightmap(name):
                        seen_lut.add(name)
                        warnings.add(
                            f"自定义高度图在游戏里要写完整文件名（{name}.txt）；"
                            "内置 LUT 才写短名，否则游戏报「无法找到高度图」",
                            field="TERRAIN_DATA.terrainFormulaDifficulties",
                            layer=f"AddHeightMap({name})")

    if r_num and terrain_data:
        tfd = terrain_data.get("terrainFormulaDifficulties", {})
        cliff_used = []
        for diff in ("Normal", "Hard", "Realistic"):
            for line in tfd.get(diff, []) or []:
                m = re.search(r'AddHeightMap\(\s*([A-Za-z0-9_.]+)\s*,\s*([-\d.eE+]+)', line)
                if not m:
                    continue
                noise = m.group(1)
                if ("cliff" in noise.lower() or "chasma" in noise.lower()) and noise not in cliff_used:
                    cliff_used.append(noise)
                try:
                    if float(m.group(2)) <= 0:
                        warnings.add(f"公式行 '{noise}' 的平铺尺寸 {m.group(2)} 非正，该层会被忽略",
                                     field="TERRAIN_DATA.terrainFormulaDifficulties", difficulty=diff)
                except ValueError:
                    pass
        for noise in cliff_used:
            warnings.add(f"公式行使用了悬崖类函数 '{noise}'：易产生悬垂/撕裂显示故障，"
                         "建议降低振幅，或改用 Craters/Perlin 等无陡崖剖面",
                         field="TERRAIN_DATA.terrainFormulaDifficulties")
    return errors, warnings

