pass

import json
from pathlib import Path

from .. import builders
from ..constants import ENABLE_TO_TAB

_DIR = Path(__file__).resolve().parent

NAME_CN = {
    "Ariel": "天卫一", "Callisto": "木卫四", "Ceres": "谷神星", "Charon": "冥卫一",
    "Deimos": "火卫二", "Dione": "土卫四", "Earth": "地球", "Enceladus": "土卫二",
    "Europa": "木卫二", "Ganymede": "木卫三", "Hydra": "冥卫三", "Iapetus": "土卫八",
    "Io": "木卫一", "Jupiter": "木星", "Mars": "火星", "Mercury": "水星",
    "Mimas": "土卫一", "Miranda": "天卫五", "Moon": "月球", "Naiad": "海卫三",
    "Near_Earth_Asteroid": "近地小行星", "Neptune": "海王星", "Nix": "冥卫二",
    "Oberon": "天卫四", "Pan": "潘", "Phobos": "火卫一", "Pluto": "冥王星",
    "Proteus": "海卫八", "Puck": "天卫十五", "Rhea": "土卫五", "Saturn": "土星",
    "Sun": "太阳", "Tethys": "土卫三", "Thebe": "木卫十四", "Titan": "土卫六",
    "Titania": "天卫三", "Triton": "海卫一", "Umbriel": "天卫二", "Uranus": "天王星",
    "Venus": "金星",
}

LEGACY_ALIASES = {"被地球捕获的小行星": "Near_Earth_Asteroid"}



def _load_all():
    presets = {}
    for f in sorted(_DIR.glob("*.json")):
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict) or "BASE_DATA" not in raw:
            continue
        baseline = dict(presets_data_baseline())
        baseline.update(builders.json_to_state(raw))
        presets[f.stem] = baseline
    return presets


def presets_data_baseline():
    pass
    from .. import presets_data
    return presets_data.PRESET_STATES["自定义"]


_GAME_PRESETS = None


def all_presets():
    pass
    global _GAME_PRESETS
    if _GAME_PRESETS is None:
        _GAME_PRESETS = _load_all()
    return _GAME_PRESETS


def names():
    pass
    return list(all_presets().keys())


def display_name(stem):
    pass
    en = stem.replace("_", " ")
    return f"{NAME_CN.get(stem, stem)}（{en}）"


def display_names():
    pass
    return [display_name(s) for s in all_presets()]


def resolve(name):
    pass
    if name in all_presets():
        return name
    if name in LEGACY_ALIASES:
        return LEGACY_ALIASES[name]
    for stem in all_presets():
        if display_name(stem) == name or NAME_CN.get(stem) == name:
            return stem
    return None


def has(name):
    return resolve(name) is not None


def state_for(name):
    stem = resolve(name)
    if stem is None:
        raise KeyError(f"未知原版星球预设: {name}")
    return dict(all_presets()[stem])


def disabled_tabs(name):
    pass
    st = state_for(name)
    return [tab for key, tab in ENABLE_TO_TAB.items() if not st.get(key, False)]


def orbit_parent_choices():
    pass
    return names()
