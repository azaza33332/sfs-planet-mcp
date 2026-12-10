pass

INT_PATHS = {
    "ATMOSPHERE_VISUALS_DATA.GRADIENT.positionZ",
    "ORBIT_DATA.direction",
}

BOOL_PATHS = {
    "BASE_DATA.significant",
    "BASE_DATA.rotateCamera",
    "TERRAIN_DATA.collider",
    "TERRAIN_TEXTURE_DATA.planetTextureDontDistort",
    "WATER_DATA.lowerTerrain",
    "FRONT_CLOUDS_DATA.sharpenAlpha",
    "ACHIEVEMENT_DATA.Landed",
    "ACHIEVEMENT_DATA.Takeoff",
    "ACHIEVEMENT_DATA.Atmosphere",
    "ACHIEVEMENT_DATA.Orbit",
    "ACHIEVEMENT_DATA.Crash",
}


def _check_value(path, value, problems):
    if path in INT_PATHS:
        if isinstance(value, bool) or not isinstance(value, int):
            problems.append(
                f"{path} 必须是整数（游戏字段为 int32，浮点字面量 {value!r} 会让 "
                f"Newtonsoft 抛 \"not a valid integer\"、整颗天体加载失败）")
    elif path in BOOL_PATHS:
        if not isinstance(value, bool):
            problems.append(
                f"{path} 必须是布尔值 true/false（当前 {value!r}）")


def check(data):
    pass
    problems = []

    def walk(prefix, obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                path = f"{prefix}.{k}" if prefix else k
                _check_value(path, v, problems)
                walk(path, v)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(f"{prefix}[{i}]", v)

    walk("", data)
    return problems
