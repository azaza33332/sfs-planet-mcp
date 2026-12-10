pass

import json


def _reject_constant(name):
    raise ValueError(f'含非标准常量 {name}（NaN/Infinity 必须写成字符串 "NaN"）')


def strict_loads(text):
    pass
    return json.loads(text, parse_constant=_reject_constant)


def dumps_strict(data, indent=2):
    pass
    from . import game_contract
    problems = game_contract.check(data)
    if problems:
        raise ValueError("游戏解析契约校验失败：" + "；".join(problems))
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    strict_loads(text)
    return text


def safe_float(value, default=0.0):
    pass
    try:
        v = str(value).strip()
        if v.lower() == "nan":
            return "NaN"
        return float(v)
    except Exception:
        return default


def safe_json(text):
    text = str(text).strip()
    if not text:
        return {}
    try:
        return strict_loads(text)
    except Exception as e:
        raise ValueError(f"JSON解析错误: {e}") from e


def _number_or_bool(text, default):
    pass
    token = str(text).strip()
    if token.lower() in ("true", "false"):
        return token.lower() == "true"
    return safe_float(token, default)


def get_color(color_map):
    pass
    return {"r": safe_float(color_map["r"], 1.0), "g": safe_float(color_map["g"], 1.0),
            "b": safe_float(color_map["b"], 1.0), "a": safe_float(color_map["a"], 1.0)}


def parse_formula(text):
    return [ln.strip() for ln in str(text).strip().split("\n") if ln.strip()]


def landmark_span(start, end):
    pass
    return float(end) - float(start) if end >= start else float(end) - float(start) + 360.0


def unknown_state_keys(state, fields=None):
    pass
    if fields is None:
        from .fields import FIELDS
        fields = FIELDS
    try:
        keys = list(state.keys())
    except AttributeError:
        return []
    return sorted(k for k in keys if k not in fields)


def find_invalid_inputs(state, fields=None):
    pass
    if fields is None:
        from .fields import FIELDS
        fields = FIELDS
    issues = []
    for key, spec in fields.items():
        if spec.kind == "color":
            if not isinstance(state.get(key), dict):
                continue
            for ch in ("r", "g", "b", "a"):
                s = str(state[key].get(ch, "")).strip()
                if s and s.lower() != "nan":
                    try:
                        float(s)
                    except ValueError:
                        issues.append(f"{key}.{ch}: '{s}' 不是有效数字，已按默认值处理")
            continue
        if spec.kind not in ("float", "json"):
            continue
        s = str(state.get(key) or "").strip()
        if not s:
            continue
        if spec.kind == "float":
            if s.lower() == "nan":
                continue
            try:
                float(s)
            except ValueError:
                issues.append(f"{key}: '{s}' 不是有效数字，已按默认值处理")
        else:
            try:
                json.loads(s)
            except ValueError as e:
                issues.append(f"{key}: 不是有效 JSON（{e}），已按空对象处理")
    dno = str(state.get("BASE_DATA.displayNameOverride", "") or "").strip()
    if dno and dno != "null":
        issues.append("BASE_DATA.displayNameOverride: 1.7 特有字段，目前只能填 null（或留空）")
    for k in unknown_state_keys(state, fields):
        issues.append(f"{k}: 状态里没有这个键（写了也不会进 JSON）——检查拼写，"
                      f"或改用真正的字段键（见 get_schema 的 fields）")
    return issues


def build_base_data(state):
    vel = str(state["BASE_DATA.velocityArrowsHeight"]).strip()
    vel_val = "NaN" if vel == "NaN" else safe_float(state["BASE_DATA.velocityArrowsHeight"], 600.0)
    out = {
        "radius": safe_float(state["BASE_DATA.radius"], 1500.0),
        "radiusDifficultyScale": safe_json(state["BASE_DATA.radiusDifficultyScale"]),
        "gravity": safe_float(state["BASE_DATA.gravity"], 0.15),
        "gravityDifficultyScale": safe_json(state["BASE_DATA.gravityDifficultyScale"]),
        "timewarpHeight": safe_float(state["BASE_DATA.timewarpHeight"], 800.0),
        "velocityArrowsHeight": vel_val,
        "mapColor": get_color(state["BASE_DATA.mapColor"]),
        "significant": state["BASE_DATA.significant"],
        "rotateCamera": state["BASE_DATA.rotateCamera"]
    }
    dno = str(state.get("BASE_DATA.displayNameOverride", "") or "").strip()
    if dno == "null":
        out["displayNameOverride"] = None
    return out


def build_atmo_data(state):
    if not state["ENABLE.ATMOSPHERE_PHYSICS_DATA"]:
        return None
    return {
        "height": safe_float(state["ATMOSPHERE_PHYSICS_DATA.height"], 4000.0),
        "density": safe_float(state["ATMOSPHERE_PHYSICS_DATA.density"], 0.005),
        "curve": safe_float(state["ATMOSPHERE_PHYSICS_DATA.curve"], 8.0),
        "curveScale": safe_json(state["ATMOSPHERE_PHYSICS_DATA.curveScale"]),
        "parachuteMultiplier": safe_float(state["ATMOSPHERE_PHYSICS_DATA.parachuteMultiplier"], 1.0),
        "upperAtmosphere": safe_float(state["ATMOSPHERE_PHYSICS_DATA.upperAtmosphere"], 0.5),
        "heightDifficultyScale": safe_json(state["ATMOSPHERE_PHYSICS_DATA.heightDifficultyScale"]),
        "shockwaveIntensity": safe_float(state["ATMOSPHERE_PHYSICS_DATA.shockwaveIntensity"], 2.0),
        "minHeatingVelocityMultiplier": safe_float(state["ATMOSPHERE_PHYSICS_DATA.minHeatingVelocityMultiplier"], 1.0)
    }


def build_visuals_data(state):
    if not state["ENABLE.ATMOSPHERE_VISUALS_DATA"]:
        return None
    return {
        "GRADIENT": {
            "texture": state["VISUALS.GRADIENT.texture"],
            "height": safe_float(state["VISUALS.GRADIENT.height"], 4000.0),
            "heightDifficultyScale": safe_json(state["VISUALS.GRADIENT.heightDifficultyScale"]),
            "positionZ": int(safe_float(state["VISUALS.GRADIENT.positionZ"], 1000.0))
        },
        "CLOUDS": {
            "texture": state["VISUALS.CLOUDS.texture"],
            "startHeight": safe_float(state["VISUALS.CLOUDS.startHeight"], 0.0),
            "width": safe_float(state["VISUALS.CLOUDS.width"], 1000.0),
            "height": safe_float(state["VISUALS.CLOUDS.height"], 1000.0),
            "alpha": safe_float(state["VISUALS.CLOUDS.alpha"], 0.0),
            "velocity": safe_float(state["VISUALS.CLOUDS.velocity"], 0.0)
        },
        "FOG": {"keys": safe_json(state["VISUALS.FOG.keys"])}
    }


def build_terrain_data(state):
    if not state["ENABLE.TERRAIN_DATA"]:
        return None
    return {
        "TERRAIN_TEXTURE_DATA": {
            "planetTexture": state["TERRAIN_TEXTURE_DATA.planetTexture"],
            "planetTextureCutout": safe_float(state["TERRAIN_TEXTURE_DATA.planetTextureCutout"], 1.0),
            "planetTextureRotation": safe_float(state["TERRAIN_TEXTURE_DATA.planetTextureRotation"], 0.0),
            "planetTextureDontDistort": state["TERRAIN_TEXTURE_DATA.planetTextureDontDistort"],
            "surfaceTexture_A": state["TERRAIN_TEXTURE_DATA.surfaceTexture_A"],
            "surfaceTextureSize_A": safe_json(state["TERRAIN_TEXTURE_DATA.surfaceTextureSize_A"]),
            "surfaceTexture_B": state["TERRAIN_TEXTURE_DATA.surfaceTexture_B"],
            "surfaceTextureSize_B": safe_json(state["TERRAIN_TEXTURE_DATA.surfaceTextureSize_B"]),
            "terrainTexture_C": state["TERRAIN_TEXTURE_DATA.terrainTexture_C"],
            "terrainTextureSize_C": safe_json(state["TERRAIN_TEXTURE_DATA.terrainTextureSize_C"]),
            "surfaceLayerSize": safe_float(state["TERRAIN_TEXTURE_DATA.surfaceLayerSize"], 10.0),
            "minFade": safe_float(state["TERRAIN_TEXTURE_DATA.minFade"], 0.0),
            "maxFade": safe_float(state["TERRAIN_TEXTURE_DATA.maxFade"], 1.0),
            "shadowIntensity": safe_float(state["TERRAIN_TEXTURE_DATA.shadowIntensity"], 3.0),
            "shadowHeight": safe_float(state["TERRAIN_TEXTURE_DATA.shadowHeight"], 5.0)
        },
        "terrainFormulaDifficulties": {
            diff: parse_formula(state.get(f"TERRAIN.formula.{diff}", ""))
            for diff in ("Normal", "Hard", "Realistic")
            if parse_formula(state.get(f"TERRAIN.formula.{diff}", ""))
        },
        "textureFormula": parse_formula(state.get("TERRAIN.textureFormula", "")),
        "verticeSize": safe_float(state["TERRAIN.verticeSize"], 2.0),
        "collider": state["TERRAIN.collider"],
        "flatZones": safe_json(state["TERRAIN.flatZones"]),
        "flatZonesDifficulties": safe_json(state["TERRAIN.flatZonesDifficulties"]),
        **_rocks_section(state)
    }


def _rocks_section(state):
    pass
    if not state["ENABLE.TERRAIN_ROCKS"]:
        return {}
    return {"rocks": {
        "rockType": state["TERRAIN.rocks.rockType"],
        "rockDensity": safe_float(state["TERRAIN.rocks.rockDensity"], 0.8),
        "minSize": safe_float(state["TERRAIN.rocks.minSize"], 0.2),
        "maxSize": safe_float(state["TERRAIN.rocks.maxSize"], 0.6),
        "powerCurve": safe_float(state["TERRAIN.rocks.powerCurve"], 2.0),
        "maxAngle": safe_float(state["TERRAIN.rocks.maxAngle"], 40.0)
    }}


def build_terrain_tex_snippet(state):
    td = build_terrain_data(state)
    return None if td is None else {"TERRAIN_TEXTURE_DATA": td["TERRAIN_TEXTURE_DATA"]}


def build_terrain_others_snippet(state):
    td = build_terrain_data(state)
    if td is None:
        return None
    return {k: td[k] for k in ("verticeSize", "collider", "flatZones", "flatZonesDifficulties", "rocks") if k in td}


def build_terrain_formula_snippet(state):
    return {"terrainFormulaDifficulties": {
        "Normal": parse_formula(state["TERRAIN.formula.Normal"]),
        "Hard": parse_formula(state["TERRAIN.formula.Hard"]),
        "Realistic": parse_formula(state["TERRAIN.formula.Realistic"])
    }}


def build_water_data(state):
    if not state["ENABLE.WATER_DATA"]:
        return None
    return {
        "oceanMaskTexture": state["WATER_DATA.oceanMaskTexture"],
        "lowerTerrain": state["WATER_DATA.lowerTerrain"],
        "oceanDepth": safe_float(state["WATER_DATA.oceanDepth"], 5000.0),
        "sand": get_color(state["WATER_DATA.sand"]),
        "floor": get_color(state["WATER_DATA.floor"]),
        "shallow": get_color(state["WATER_DATA.shallow"]),
        "deep": get_color(state["WATER_DATA.deep"]),
        "maskGradient_Water": safe_json(state["WATER_DATA.maskGradient_Water"]),
        "waterGradientWidthMultiplier": safe_float(state["WATER_DATA.waterGradientWidthMultiplier"], 1.0),
        "maskGradient_Terrain": safe_json(state["WATER_DATA.maskGradient_Terrain"]),
        "sandGradientWidthMultiplier": safe_float(state["WATER_DATA.sandGradientWidthMultiplier"], 1.0),
        "floorGradientWidthMultiplier": safe_float(state["WATER_DATA.floorGradientWidthMultiplier"], 1.0),
        "shoreNoiseSize": safe_json(state["WATER_DATA.shoreNoiseSize"]),
        "sandNoiseSize": safe_json(state["WATER_DATA.sandNoiseSize"]),
        "wavesSize": safe_json(state["WATER_DATA.wavesSize"]),
        "opacity_Surface": safe_float(state["WATER_DATA.opacity_Surface"], 0.5),
        "opacity_Far": safe_float(state["WATER_DATA.opacity_Far"], 0.5),
        "opacity_FullDarkness": safe_float(state["WATER_DATA.opacity_FullDarkness"], 0.5),
        "surfaceVisibilityDistance": safe_float(state["WATER_DATA.surfaceVisibilityDistance"], 100.0),
        "fullDarknessDepth": safe_float(state["WATER_DATA.fullDarknessDepth"], 500.0),
        "fullDarknessVisibilityDistance": safe_float(state["WATER_DATA.fullDarknessVisibilityDistance"], 50.0),
        "mapColor": get_color(state["WATER_DATA.mapColor"])
    }


def build_frontcloud_data(state):
    if not state["ENABLE.FRONT_CLOUDS_DATA"]:
        return None
    return {
        "cloudsTexture": state["FRONT_CLOUDS_DATA.cloudsTexture"],
        "cloudTextureCutout": safe_float(state["FRONT_CLOUDS_DATA.cloudTextureCutout"], 1.0),
        "fadeZoneHeight": safe_float(state["FRONT_CLOUDS_DATA.fadeZoneHeight"], 1000.0),
        "height": safe_float(state["FRONT_CLOUDS_DATA.height"], 5000.0),
        "positionZ": safe_float(state["FRONT_CLOUDS_DATA.positionZ"], 0.0),
        "sharpenAlpha": _number_or_bool(state["FRONT_CLOUDS_DATA.sharpenAlpha"], 1.0)
    }


def build_rings_data(state):
    if not state["ENABLE.RINGS_DATA"]:
        return None
    return {
        "ringsTexture": state["RINGS_DATA.ringsTexture"],
        "startRadius": safe_float(state["RINGS_DATA.startRadius"], 10000.0),
        "endRadius": safe_float(state["RINGS_DATA.endRadius"], 30000.0),
        "positionZ": safe_float(state["RINGS_DATA.positionZ"], 0.0),
        "mapColor": get_color(state["RINGS_DATA.mapColor"])
    }


def build_pp_data(state):
    if not state["ENABLE.POST_PROCESSING"]:
        return None
    return {"keys": safe_json(state["POST_PROCESSING.keys"])}


def build_orbit_data(state):
    if not state["ENABLE.ORBIT_DATA"]:
        return None
    return {
        "parent": state["ORBIT_DATA.parent"],
        "semiMajorAxis": safe_float(state["ORBIT_DATA.semiMajorAxis"], 20000000.0),
        "smaDifficultyScale": safe_json(state["ORBIT_DATA.smaDifficultyScale"]),
        "eccentricity": safe_float(state["ORBIT_DATA.eccentricity"], 0.1),
        "argumentOfPeriapsis": safe_float(state["ORBIT_DATA.argumentOfPeriapsis"], 0.0),
        "direction": 1 if str(state["ORBIT_DATA.direction_label"]).strip() in ("1", "顺时针1", "顺时针") else -1,
        "multiplierSOI": safe_float(state["ORBIT_DATA.multiplierSOI"], 4.0),
        "soiDifficultyScale": safe_json(state["ORBIT_DATA.soiDifficultyScale"])
    }


def build_ach_data(state):
    return {
        "Landed": state["ACHIEVEMENT_DATA.Landed"],
        "Takeoff": state["ACHIEVEMENT_DATA.Takeoff"],
        "Atmosphere": state["ACHIEVEMENT_DATA.Atmosphere"],
        "Orbit": state["ACHIEVEMENT_DATA.Orbit"],
        "Crash": state["ACHIEVEMENT_DATA.Crash"]
    }


def build_landmarks_data(state):
    pass
    lm = safe_json(state.get("LANDMARKS", "[]"))
    return lm if isinstance(lm, list) else []


def build_lm_snippet(state):
    lm = build_landmarks_data(state)
    return None if not lm else {"LANDMARKS": lm}


def build_json(state):
    result = {"version": "1.5"}
    result["BASE_DATA"] = build_base_data(state)
    atmo = build_atmo_data(state)
    if atmo:
        result["ATMOSPHERE_PHYSICS_DATA"] = atmo
    vis = build_visuals_data(state)
    if vis:
        result["ATMOSPHERE_VISUALS_DATA"] = vis
    terrain = build_terrain_data(state)
    if terrain:
        result["TERRAIN_DATA"] = terrain
    water = build_water_data(state)
    if water:
        result["WATER_DATA"] = water
    front = build_frontcloud_data(state)
    if front:
        result["FRONT_CLOUDS_DATA"] = front
    rings = build_rings_data(state)
    if rings:
        result["RINGS_DATA"] = rings
    pp = build_pp_data(state)
    if pp:
        result["POST_PROCESSING"] = pp
    orbit = build_orbit_data(state)
    if orbit:
        result["ORBIT_DATA"] = orbit
    result["ACHIEVEMENT_DATA"] = build_ach_data(state)
    result["LANDMARKS"] = build_landmarks_data(state)
    return result


def json_to_state(data):
    pass
    out = {}
    base = data.get("BASE_DATA", {})
    if "radius" in base:
        out["BASE_DATA.radius"] = str(base["radius"])
    if "gravity" in base:
        out["BASE_DATA.gravity"] = str(base["gravity"])
    if "timewarpHeight" in base:
        out["BASE_DATA.timewarpHeight"] = str(base["timewarpHeight"])
    if "velocityArrowsHeight" in base:
        v = base["velocityArrowsHeight"]
        out["BASE_DATA.velocityArrowsHeight"] = "NaN" if v == "NaN" else str(v)
    if "significant" in base:
        out["BASE_DATA.significant"] = bool(base["significant"])
    if "rotateCamera" in base:
        out["BASE_DATA.rotateCamera"] = bool(base["rotateCamera"])
    if "displayNameOverride" in base:
        v = base["displayNameOverride"]
        out["BASE_DATA.displayNameOverride"] = "null" if v is None else str(v)
    for key in ("radiusDifficultyScale", "gravityDifficultyScale"):
        if key in base:
            out[f"BASE_DATA.{key}"] = json.dumps(base[key])
    mc = base.get("mapColor", {})
    if mc:
        out["BASE_DATA.mapColor"] = {k: str(mc[k]) for k in ("r", "g", "b", "a") if k in mc}

    atmo = data.get("ATMOSPHERE_PHYSICS_DATA")
    out["ENABLE.ATMOSPHERE_PHYSICS_DATA"] = atmo is not None
    if atmo:
        for key in ("height", "density", "curve", "parachuteMultiplier", "upperAtmosphere",
                    "shockwaveIntensity", "minHeatingVelocityMultiplier"):
            if key in atmo:
                out[f"ATMOSPHERE_PHYSICS_DATA.{key}"] = str(atmo[key])
        for key in ("curveScale", "heightDifficultyScale"):
            if key in atmo:
                out[f"ATMOSPHERE_PHYSICS_DATA.{key}"] = json.dumps(atmo[key])

    vis = data.get("ATMOSPHERE_VISUALS_DATA")
    out["ENABLE.ATMOSPHERE_VISUALS_DATA"] = vis is not None
    vis = vis or {}
    grad = vis.get("GRADIENT", {})
    for jk, key in (("texture", "VISUALS.GRADIENT.texture"), ("height", "VISUALS.GRADIENT.height"),
                    ("positionZ", "VISUALS.GRADIENT.positionZ")):
        if jk in grad:
            out[key] = str(grad[jk])
    if "heightDifficultyScale" in grad:
        out["VISUALS.GRADIENT.heightDifficultyScale"] = json.dumps(grad["heightDifficultyScale"])
    clouds = vis.get("CLOUDS", {})
    for jk in ("texture", "startHeight", "width", "height", "alpha", "velocity"):
        if jk in clouds:
            out[f"VISUALS.CLOUDS.{jk}"] = str(clouds[jk])
    if "keys" in vis.get("FOG", {}):
        out["VISUALS.FOG.keys"] = json.dumps(vis["FOG"]["keys"], indent=2, ensure_ascii=False)

    terrain = data.get("TERRAIN_DATA")
    out["ENABLE.TERRAIN_DATA"] = terrain is not None
    terrain = terrain or {}
    out["ENABLE.TERRAIN_ROCKS"] = "rocks" in terrain
    tex = terrain.get("TERRAIN_TEXTURE_DATA", {})
    tex_c = tex.get("terrainTexture_C", tex.get("surfaceTexture_C"))
    tex_c_size = tex.get("terrainTextureSize_C", tex.get("surfaceTextureSize_C"))
    for jk in ("planetTexture", "planetTextureCutout", "planetTextureRotation",
               "surfaceTexture_A", "surfaceTexture_B",
               "shadowIntensity", "shadowHeight", "surfaceLayerSize", "minFade", "maxFade"):
        if jk in tex:
            out[f"TERRAIN_TEXTURE_DATA.{jk}"] = str(tex[jk])
    if tex_c is not None:
        out["TERRAIN_TEXTURE_DATA.terrainTexture_C"] = str(tex_c)
    if "planetTextureDontDistort" in tex:
        out["TERRAIN_TEXTURE_DATA.planetTextureDontDistort"] = bool(tex["planetTextureDontDistort"])
    for jk in ("surfaceTextureSize_A", "surfaceTextureSize_B"):
        if jk in tex:
            out[f"TERRAIN_TEXTURE_DATA.{jk}"] = json.dumps(tex[jk])
    if tex_c_size is not None:
        out["TERRAIN_TEXTURE_DATA.terrainTextureSize_C"] = json.dumps(tex_c_size)
    formulas = terrain.get("terrainFormulaDifficulties", {})
    for diff in ("Normal", "Hard", "Realistic"):
        out[f"TERRAIN.formula.{diff}"] = "\n".join(formulas.get(diff) or [])
    out["TERRAIN.textureFormula"] = "\n".join(terrain.get("textureFormula") or [])
    if "verticeSize" in terrain:
        out["TERRAIN.verticeSize"] = str(terrain["verticeSize"])
    if "collider" in terrain:
        out["TERRAIN.collider"] = bool(terrain["collider"])
    if "flatZones" in terrain:
        out["TERRAIN.flatZones"] = json.dumps(terrain["flatZones"], ensure_ascii=False)
    if "flatZonesDifficulties" in terrain:
        out["TERRAIN.flatZonesDifficulties"] = json.dumps(terrain["flatZonesDifficulties"],
                                                           ensure_ascii=False)
    rocks = terrain.get("rocks", {})
    for jk in ("rockType", "rockDensity", "minSize", "maxSize", "powerCurve", "maxAngle"):
        if jk in rocks:
            out[f"TERRAIN.rocks.{jk}"] = str(rocks[jk])

    water = data.get("WATER_DATA")
    out["ENABLE.WATER_DATA"] = water is not None
    if water:
        if "oceanMaskTexture" in water:
            out["WATER_DATA.oceanMaskTexture"] = str(water["oceanMaskTexture"])
        if "lowerTerrain" in water:
            out["WATER_DATA.lowerTerrain"] = bool(water["lowerTerrain"])
        if "oceanDepth" in water:
            out["WATER_DATA.oceanDepth"] = str(water["oceanDepth"])
        for jk in ("sand", "floor", "shallow", "deep", "mapColor"):
            col = water.get(jk)
            if isinstance(col, dict) and col:
                out[f"WATER_DATA.{jk}"] = {k: str(col[k]) for k in ("r", "g", "b", "a") if k in col}
        for jk in ("maskGradient_Water", "maskGradient_Terrain",
                   "shoreNoiseSize", "sandNoiseSize", "wavesSize"):
            if jk in water:
                out[f"WATER_DATA.{jk}"] = json.dumps(water[jk])
        for jk in ("waterGradientWidthMultiplier", "sandGradientWidthMultiplier",
                   "floorGradientWidthMultiplier", "opacity_Surface", "opacity_Far",
                   "opacity_FullDarkness", "surfaceVisibilityDistance",
                   "fullDarknessDepth", "fullDarknessVisibilityDistance"):
            if jk in water:
                out[f"WATER_DATA.{jk}"] = str(water[jk])

    front = data.get("FRONT_CLOUDS_DATA")
    out["ENABLE.FRONT_CLOUDS_DATA"] = front is not None
    if front:
        for jk in ("cloudsTexture", "cloudTextureCutout", "fadeZoneHeight", "height", "positionZ", "sharpenAlpha"):
            if jk in front:
                out[f"FRONT_CLOUDS_DATA.{jk}"] = str(front[jk])

    rings = data.get("RINGS_DATA")
    out["ENABLE.RINGS_DATA"] = rings is not None
    if rings:
        for jk in ("ringsTexture", "startRadius", "endRadius", "positionZ"):
            if jk in rings:
                out[f"RINGS_DATA.{jk}"] = str(rings[jk])
        rmc = rings.get("mapColor", {})
        if rmc:
            out["RINGS_DATA.mapColor"] = {k: str(rmc[k]) for k in ("r", "g", "b", "a") if k in rmc}

    out["ENABLE.POST_PROCESSING"] = "POST_PROCESSING" in data
    if "keys" in data.get("POST_PROCESSING", {}):
        out["POST_PROCESSING.keys"] = json.dumps(data["POST_PROCESSING"]["keys"], indent=2, ensure_ascii=False)

    orbit = data.get("ORBIT_DATA")
    out["ENABLE.ORBIT_DATA"] = orbit is not None
    if orbit:
        for jk in ("parent", "semiMajorAxis", "eccentricity", "argumentOfPeriapsis", "multiplierSOI"):
            if jk in orbit:
                out[f"ORBIT_DATA.{jk}"] = str(orbit[jk])
        for jk in ("smaDifficultyScale", "soiDifficultyScale"):
            if jk in orbit:
                out[f"ORBIT_DATA.{jk}"] = json.dumps(orbit[jk])
        if "direction" in orbit:
            out["ORBIT_DATA.direction_label"] = "顺时针" if int(orbit["direction"]) == 1 else "逆时针"

    ach = data.get("ACHIEVEMENT_DATA", {})
    for jk in ("Landed", "Takeoff", "Atmosphere", "Orbit", "Crash"):
        if jk in ach:
            out[f"ACHIEVEMENT_DATA.{jk}"] = bool(ach[jk])

    if "LANDMARKS" in data:
        lm = data["LANDMARKS"] if isinstance(data["LANDMARKS"], list) else []
        out["LANDMARKS"] = json.dumps(lm, indent=2, ensure_ascii=False)
    return out


class BuildersMixin:
    pass

    def build_base_data(self):
        return build_base_data(self.state)

    def build_atmo_data(self):
        return build_atmo_data(self.state)

    def build_visuals_data(self):
        return build_visuals_data(self.state)

    def build_terrain_data(self):
        return build_terrain_data(self.state)

    def build_terrain_tex_snippet(self):
        return build_terrain_tex_snippet(self.state)

    def build_terrain_others_snippet(self):
        return build_terrain_others_snippet(self.state)

    def build_terrain_formula_snippet(self):
        return build_terrain_formula_snippet(self.state)

    def build_water_data(self):
        return build_water_data(self.state)

    def build_frontcloud_data(self):
        return build_frontcloud_data(self.state)

    def build_rings_data(self):
        return build_rings_data(self.state)

    def build_pp_data(self):
        return build_pp_data(self.state)

    def build_orbit_data(self):
        return build_orbit_data(self.state)

    def build_ach_data(self):
        return build_ach_data(self.state)

    def build_landmarks_data(self):
        return build_landmarks_data(self.state)

    def build_lm_snippet(self):
        return build_lm_snippet(self.state)

    def build_json(self):
        return build_json(self.state)

    def safe_float(self, var_or_value, default=0.0):
        pass
        if hasattr(var_or_value, "get"):
            var_or_value = var_or_value.get()
        return safe_float(var_or_value, default)
