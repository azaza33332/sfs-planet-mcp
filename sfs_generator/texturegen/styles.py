pass
import zlib

import numpy as np

from . import chem_palettes as CP
from . import painters as P
from .painters import blend, jitter

GAS_TYPES = {"gas_jupiter", "gas_saturn", "ice_uranus", "ice_neptune", "hot_neptune", "cold_minineptune"}


def texture_size(b):
    if b.ctype in GAS_TYPES:
        return 2048 if b.ctype in ("gas_jupiter", "gas_saturn") else 1024
    if b.R >= 3.0e5:
        return 1024
    if b.R >= 4.0e4:
        return 512
    return 256


def facing_lon(b):
    pass
    return (getattr(b, "w", 0.0) + 180.0) % 360.0


GAS = {
    "gas_jupiter": dict(warp=8.5, turb=0.28, n_storms=7, storm_colors=((0.94, 0.52, 0.36), (0.98, 0.90, 0.76), (0.80, 0.50, 0.38)),
                        pole_dark=0.16, limb=0.10,
                        stops=[(0.00, (0.68, 0.58, 0.50)), (0.10, (0.82, 0.73, 0.60)), (0.20, (0.64, 0.44, 0.33)),
                               (0.28, (0.90, 0.83, 0.69)), (0.37, (0.70, 0.47, 0.33)), (0.45, (0.93, 0.87, 0.73)),
                               (0.54, (0.60, 0.40, 0.30)), (0.62, (0.88, 0.80, 0.66)), (0.72, (0.72, 0.50, 0.36)),
                               (0.81, (0.92, 0.86, 0.72)), (0.90, (0.76, 0.56, 0.42)), (1.00, (0.86, 0.76, 0.60))]),
    "gas_saturn": dict(warp=4.5, turb=0.08, n_storms=2, storm_colors=((0.90, 0.80, 0.58),), pole_dark=0.12, limb=0.08,
                       stops=[(0.00, (0.62, 0.56, 0.46)), (0.14, (0.80, 0.70, 0.52)), (0.26, (0.86, 0.77, 0.58)),
                              (0.38, (0.80, 0.68, 0.48)), (0.50, (0.90, 0.81, 0.60)), (0.62, (0.84, 0.72, 0.52)),
                              (0.74, (0.92, 0.84, 0.64)), (0.86, (0.86, 0.76, 0.55)), (1.00, (0.90, 0.82, 0.62))]),
    "ice_uranus": dict(warp=1.5, turb=0.04, n_storms=0, pole_dark=-0.08, limb=0.04,
                       stops=[(0.00, (0.74, 0.92, 0.90)), (0.30, (0.66, 0.88, 0.88)), (0.60, (0.60, 0.84, 0.86)),
                              (0.85, (0.56, 0.80, 0.84)), (1.00, (0.52, 0.77, 0.82))]),
    "ice_neptune": dict(warp=5.0, turb=0.10, n_storms=4, storm_colors=((0.50, 0.66, 0.98), (0.20, 0.30, 0.66)), pole_dark=0.14, limb=0.10,
                        stops=[(0.00, (0.10, 0.20, 0.52)), (0.20, (0.14, 0.28, 0.66)), (0.40, (0.12, 0.25, 0.62)),
                               (0.55, (0.20, 0.38, 0.80)), (0.66, (0.13, 0.27, 0.64)), (0.80, (0.18, 0.34, 0.76)),
                               (1.00, (0.12, 0.26, 0.62))]),
    "hot_neptune": dict(warp=5.5, turb=0.12, n_storms=5, storm_colors=((0.66, 0.72, 0.96), (0.90, 0.80, 0.70)), pole_dark=0.12, limb=0.10,
                        stops=[(0.00, (0.16, 0.18, 0.44)), (0.22, (0.28, 0.32, 0.66)), (0.42, (0.22, 0.26, 0.58)),
                               (0.56, (0.46, 0.44, 0.80)), (0.68, (0.26, 0.30, 0.64)), (0.84, (0.38, 0.36, 0.74)),
                               (1.00, (0.30, 0.30, 0.66))]),
    "cold_minineptune": dict(warp=2.0, turb=0.08, n_storms=3, storm_colors=((0.80, 0.86, 0.94),), pole_dark=0.08, limb=0.06,
                             stops=[(0.00, (0.40, 0.50, 0.66)), (0.30, (0.52, 0.64, 0.80)), (0.55, (0.46, 0.58, 0.76)),
                                    (0.75, (0.60, 0.72, 0.88)), (1.00, (0.54, 0.66, 0.84))]),
}


def paint(b, t=None, n=None):
    pass
    n = n or texture_size(b)
    ct = b.ctype
    sk = P.Skin(getattr(b, "rng_name", b.name), n, terrain=t, body=b,
                crater_relief=getattr(b, "crater_relief", None))
    r = sk.rng
    def J(c):
        return jitter(r, c)

    if ct in GAS_TYPES:
        g = GAS[ct]
        P.p_gas(sk, g["stops"], warp=g["warp"], turb=g["turb"], n_storms=g["n_storms"],
                storm_colors=g.get("storm_colors", ((1.0, 1.0, 1.0),)), pole_dark=g["pole_dark"], limb=g["limb"])
        sk.clouds = (sk.img.copy(), np.full((n, n), 1.0))
        return sk

    if ct == "terran":
        P.p_terran(sk, ocean=J((0.02, 0.12, 0.33)), shallow=J((0.06, 0.36, 0.45)), grass=J((0.33, 0.42, 0.16)),
                   forest=J((0.10, 0.25, 0.10)), sand=J((0.78, 0.68, 0.45)), dryness=0.55, ice_lat=72.0)
        sk.clouds = P.clouds(sk, cover=0.50, bands=0.22, seed=21)
    elif ct == "ocean":
        P.p_ocean(sk, deep=J((0.02, 0.11, 0.36)), shallow=J((0.07, 0.46, 0.52)), ice_lat=76.0)
        sk.clouds = P.clouds(sk, cover=0.62, bands=0.28, seed=22)
    elif ct == "tidal_temperate":
        P.p_terran(sk, ocean=J((0.03, 0.14, 0.30)), shallow=J((0.08, 0.36, 0.40)), grass=J((0.30, 0.40, 0.20)),
                   forest=J((0.12, 0.26, 0.14)), dryness=0.30, ice_lat=70.0)
        sk.clouds = P.clouds(sk, cover=0.52, bands=0.10, seed=23)
    elif ct == "desert":
        P.p_desert(sk, sand=J((0.82, 0.60, 0.38)), light=J((0.92, 0.76, 0.52)), dark=J((0.52, 0.31, 0.19)), cap=74.0)
    elif ct == "lava":
        P.p_lava(sk)
    elif ct == "scorched":
        P.p_scorched(sk, hot_lon=facing_lon(b))
    elif ct == "greenhouse":
        P.p_greenhouse(sk, [(0.00, (0.84, 0.76, 0.50)), (0.18, (0.93, 0.87, 0.62)), (0.36, (0.86, 0.74, 0.48)),
                            (0.52, (0.95, 0.90, 0.70)), (0.68, (0.88, 0.78, 0.54)), (0.84, (0.94, 0.88, 0.66)), (1.00, (0.90, 0.82, 0.56))],
                       warp=7.0)
    elif ct == "snowball":
        P.p_snowball(sk)
    elif ct == "cold_superearth":
        P.p_cratered(sk, J((0.50, 0.54, 0.59)), J((0.28, 0.31, 0.36)), J((0.72, 0.76, 0.81)), maria=0.45,
                     cap=((0.90, 0.92, 0.96), 10.0), rays=0.20, n_cr=240, rho=(0.6, 8.0))
    elif ct == "volcanic":
        P.p_cratered(sk, J((0.76, 0.64, 0.30)), J((0.40, 0.22, 0.10)), J((0.92, 0.86, 0.60)), maria=0.55, rays=0.0,
                     n_cr=140, rho=(0.6, 8.0), fresh=0.10, patches=0.6)
        img = sk.img
        p = sk.fbm(5.0, 5, seed=31)
        img = blend(img, np.array((1.0, 0.55, 0.10)), np.clip((p - 0.70) * 6.0, 0.0, 1.0) * 0.8)
        sk.img = img
        sk.shade(lo=0.90, hi=1.06)
    elif ct == "titan":
        P.p_titan(sk)
    elif ct == "ice_ocean":
        P.p_cratered(sk, J((0.86, 0.82, 0.72)), J((0.70, 0.60, 0.50)), J((0.95, 0.93, 0.88)), rays=0.0, n_cr=40,
                     rho=(0.5, 4.0), lineae=44, lineae_color=(0.62, 0.36, 0.22), fresh=0.0, speck=0.03, patches=0.15)
    elif ct == "geyser_ice":
        P.p_cratered(sk, J((0.95, 0.96, 0.99)), J((0.80, 0.86, 0.94)), J((1.0, 1.0, 1.0)), rays=0.0, n_cr=50,
                     rho=(0.5, 5.0), lineae=40, lineae_color=(0.55, 0.70, 0.88), fresh=0.0, speck=0.02, patches=0.10)
        st = sk.tvar("STRIPE")
        if st is not None:
            sk.img = X_paint_ring(sk.img, sk.d, st, (0.45, 0.62, 0.86), 8.0, 0.6)
        sk.shade()
    elif ct == "twotone":
        P.p_twotone(sk, light=J((0.88, 0.86, 0.82)), dark=J((0.34, 0.27, 0.22)), lon0=float(r.uniform(120.0, 240.0)))
    elif ct == "triton":
        P.p_cratered(sk, J((0.84, 0.78, 0.74)), J((0.62, 0.52, 0.50)), J((0.94, 0.90, 0.86)), maria=0.35,
                     cap=((0.96, 0.94, 0.90), 14.0), rays=0.0, n_cr=150, rho=(0.5, 8.0), fresh=0.05, speck=0.04)
    elif ct == "cratered_iron":
        P.p_cratered(sk, J((0.46, 0.42, 0.38)), J((0.28, 0.25, 0.23)), J((0.66, 0.62, 0.58)), maria=0.0, rays=0.15,
                     n_cr=700, rho=(0.4, 10.0), fresh=0.06, speck=0.09)
    elif ct == "cratered_grey":
        P.p_cratered(sk, J((0.58, 0.58, 0.58)), J((0.30, 0.30, 0.31)), J((0.78, 0.78, 0.78)), maria=0.75, rays=0.35,
                     n_cr=650, rho=(0.4, 16.0), fresh=0.12, speck=0.08)
    elif ct in ("cratered_ice", "ring_moonlet"):
        ICE = [((0.85, 0.87, 0.91), (0.50, 0.53, 0.58), (0.95, 0.96, 0.98)),
               ((0.79, 0.84, 0.92), (0.45, 0.51, 0.59), (0.92, 0.94, 0.98)),
               ((0.88, 0.86, 0.79), (0.54, 0.52, 0.45), (0.96, 0.95, 0.88)),
               ((0.86, 0.82, 0.83), (0.51, 0.47, 0.49), (0.95, 0.92, 0.93)),
               ((0.82, 0.83, 0.85), (0.47, 0.49, 0.52), (0.93, 0.94, 0.95))]
        i = zlib.crc32(b.name.encode("utf-8")) % len(ICE)
        c0, c1, c2 = ICE[i]
        P.p_cratered(sk, J(c0), J(c1), J(c2), maria=0.18 + 0.10 * ((i + 1) % 3), rays=0.22 + 0.08 * (i % 3),
                     n_cr=420 + 90 * (i % 4), rho=(0.4, 8.0 + 1.5 * (i % 3)), fresh=0.10 + 0.02 * (i % 3),
                     speck=0.04 + 0.01 * (i % 3))
    elif ct == "cratered_ice_dark":
        P.p_cratered(sk, J((0.46, 0.45, 0.44)), J((0.26, 0.25, 0.25)), J((0.70, 0.69, 0.67)), maria=0.30, rays=0.12,
                     n_cr=520, rho=(0.4, 8.0), fresh=0.06, speck=0.07)
    elif ct in ("cratered_ice_cliff", "cliff_ice", "canyon_ice"):
        P.p_cratered(sk, J((0.78, 0.80, 0.83)), J((0.50, 0.53, 0.58)), J((0.92, 0.93, 0.95)), maria=0.20, rays=0.25,
                     n_cr=420, rho=(0.4, 10.0), lineae=30 if ct != "cliff_ice" else 46,
                     lineae_color=(0.40, 0.42, 0.48), fresh=0.10, speck=0.05)
        for key, col in (("CL", (0.62, 0.64, 0.70)), ("CY", (0.42, 0.44, 0.50))):
            v = sk.tvar(key)
            if v is not None:
                sk.img = X_paint_ring(sk.img, sk.d, v, col, 9.0, 0.5)
        sk.shade(lo=0.86, hi=1.10)
    elif ct == "ice_big":
        P.p_cratered(sk, J((0.62, 0.60, 0.56)), J((0.34, 0.31, 0.29)), J((0.86, 0.85, 0.82)), maria=0.70, rays=0.25,
                     n_cr=480, rho=(0.4, 8.0), lineae=36, lineae_color=(0.70, 0.68, 0.64), fresh=0.10, speck=0.06)
    elif ct == "dwarf_pluto":
        P.p_dwarf(sk, "pluto")
        rug = sk.tvar("RUG")
        if rug is not None:
            sk.img = X_paint_ring(sk.img, sk.d, rug, (0.42, 0.26, 0.16), 12.0, 0.5)
    elif ct == "dwarf_charon":
        P.p_dwarf(sk, "charon")
    elif ct == "dwarf_haumea":
        P.p_dwarf(sk, "haumea")
    elif ct == "dwarf_makemake":
        P.p_dwarf(sk, "makemake")
    elif ct == "dwarf_eris":
        P.p_dwarf(sk, "eris")
    elif ct == "dwarf_ceres":
        P.p_dwarf(sk, "ceres")
    elif ct in ("asteroid_dark", "asteroid_rust", "asteroid_grey", "asteroid_metal", "asteroid_basalt", "centaur", "comet"):
        AST_MATS = {
            "asteroid_dark":  ("C", "B", "D"),
            "asteroid_grey":  ("REG", "E"),
            "asteroid_rust":  ("HEM", "S"),
            "asteroid_basalt": ("V", "A"),
            "asteroid_metal": ("M",),
            "centaur":        ("D", "COM"),
            "comet":          ("COM", "D"),
        }
        mats = AST_MATS[ct]
        pick = getattr(b, "material", None)
        key = getattr(b, "rng_name", b.name)
        mat = CP.MAT_BY_KEY[pick] if pick in mats else CP.MAT_BY_KEY[
            mats[zlib.crc32(key.encode("utf-8")) % len(mats)]]
        rgb = np.array(CP.rgb_for(mat), dtype=np.float64) / 255.0
        base = tuple(rgb)
        dark = tuple(np.clip(rgb * 0.52, 0.0, 1.0))
        light = tuple(np.clip(rgb * 1.45, 0.0, 1.0))
        P.p_asteroid(sk, J(base), J(dark), J(light),
                     fresh=0.08 if ct != "comet" else 0.0,
                     spec=float(mat.get("spec", 0.0)) * 0.5)

    else:
        raise KeyError(f"没有贴图画法：{ct}（{b.name}）")
    return sk


def X_paint_ring(img, d, rim, color, sigma, strength):
    from . import textures as X
    return X.paint_ring_layer(img, d, rim, color, sigma, strength)
