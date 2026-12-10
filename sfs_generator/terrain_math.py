pass

import math


def _tier(radius):
    if radius < 1000:
        return "微型天体 (R < 1 km)"
    if radius < 50000:
        return "小型天体 (1 ≤ R < 50 km)"
    if radius < 300000:
        return "中型天体 (50 ≤ R < 300 km)"
    return "大型天体 (R ≥ 300 km)"


def _base_amp(radius):
    pass
    if radius < 1000:
        return radius * 0.04
    if radius < 50000:
        return radius * 0.025
    if radius < 300000:
        return radius * 0.015
    return radius * 0.0075


def recommend_terrain(radius):
    pass
    r = float(radius)
    if not (r > 0):
        raise ValueError("半径必须大于 0")
    circ = 2 * math.pi * r
    base_amp = _base_amp(r)
    detail_tile = circ / 15.0
    detail_amp = base_amp * 0.075
    return {
        "tier": _tier(r),
        "circumference": round(circ, 3),
        "base_tile": round(circ, 3),
        "base_amp": round(base_amp, 3),
        "detail_tile": round(detail_tile, 3),
        "detail_amp": round(detail_amp, 3),
        "max_total_amplitude": round(r * 0.1, 3),
        "note": ("基底层第2位=行星周长；所有层振幅之和不得超过半径的10%，"
                 "且单层坡度=振幅×LUT陡度÷平铺尺寸 ≤1（超了游戏里就是一排锯齿）。"
                 "高度按 LUT 原值（0 基准）算：Perlin 层的实际起伏是振幅的 0.13~0.80 倍、"
                 "整体在名义半径之上（引擎不居中），没有负值"),
    }


def suggest_terrain_lines(radius):
    pass
    rec = recommend_terrain(radius)
    return [
        f"PLAINS = AddHeightMap(Perlin, {rec['base_tile']}, {rec['base_amp']})",
        f"OUTPUT = AddHeightMap(Perlin, {rec['detail_tile']}, {rec['detail_amp']})",
    ]
