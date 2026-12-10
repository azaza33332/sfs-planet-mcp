pass
import math
import zlib

import numpy as np

from . import terrain as T

RING_N = 4096
DIFFS = ("Normal", "Hard", "Realistic")
RSCALE = {None: (1.0, 2.0, 20.0), "mid": (1.0, 2.0, 11.0), "lock": (1.0, 1.0, 1.0)}


def scale_of(b, diff):
    return RSCALE[b.rscale][DIFFS.index(diff)]


def main_amp(b, Rn, f_n, f_r):
    pass
    a_n, a_r = f_n * Rn, f_r * b.R

    def B(s):
        if s <= 2.0:
            return a_n * s
        q = math.log(a_r / (20.0 * a_n)) / math.log(10.0)
        return a_n * s * (s / 2.0) ** q
    return B


def rel(B, c):
    return lambda s, c=c: c * B(s)


def perR(Rn, c):
    pass
    return lambda s, c=c, Rn=Rn: c * Rn * s


def capS(Rn, k, steep, S):
    pass
    return S * 2.0 * math.pi * Rn / (steep * k)


def relk(B, c, k):
    pass
    return lambda s, c=c, k=k: c / k * B(s)


def det(Rn, f):
    pass
    return f * Rn


def CONST(var, amp, mask):
    pass
    return ("hm", var, "Iapetus", 1, amp, None, mask)


def INV(var, name, k):
    pass
    return [("hm", var, name, k, 1, None, None), ("mul", var, -1.0), ("add", var, 1.0), ("clamp", var, 0.0, 1.0)]


def HM(var, name, k, amp, curve=None, mask=None):
    return ("hm", var, name, k, amp, curve, mask)


def CR(B, var, k, mult=1.0, c=2.0):
    pass
    return INV(var, "Craters", k) + [CONST("OUTPUT", relk(B, -c * mult, k), var)]


def crater_notches():
    pass
    p = T.lut("Craters")
    n = len(p)
    out = []
    for i in range(n - 1):
        if p[i] < p[i - 1] and p[i] <= p[i + 1]:
            j = i
            while j > 0 and p[j] < 0.965:
                j -= 1
            m = i
            while m < n - 1 and p[m] < 0.965:
                m += 1
            out.append((i / (n - 1), (m - j) / 2.0 / (n - 1), 1.0 - p[i]))
    return out


_NOTCH = None


def notches():
    global _NOTCH
    if _NOTCH is None:
        _NOTCH = crater_notches()
    return _NOTCH


def wraps_for(Rn, small=False):
    pass
    base = Rn / 40000.0
    cap = (5, 17, 53) if small else (9, 41, 173)
    k1 = int(min(cap[0], max(1, round(base * 1.2))))
    k2 = int(min(cap[1], max(3, round(base * 6.0))))
    k3 = int(min(cap[2], max(11, round(base * 25.0))))
    return k1, k2, k3


def cratered_ops(B, Rn, kh=2, extra=None, maria_k=0, mult=(1.0, 1.0, 1.0), base=0.6):
    pass
    k1, k2, k3 = wraps_for(Rn)
    ops = []
    if kh:
        ops.append(HM("HI", "Perlin", kh, 1, "Curve8"))
        ops.append(HM("OUTPUT", "Perlin", 1, rel(B, base)))
        ops.append(HM("OUTPUT", "Perlin", 5, rel(B, 0.32), "Curve2", "HI"))
    else:
        ops.append(HM("OUTPUT", "Perlin", 1, rel(B, base)))
    if maria_k:
        ops.append(HM("MARE", "Perlin", maria_k, 1, "Curve8"))
    if extra:
        ops.extend(extra)
    for var, k, m in zip(("X1", "X2", "X3"), (k1, k2, k3), mult, strict=False):
        ops.extend(CR(B, var, k, m))
    ops.append(HM("OUTPUT", "Craters", k3 * 2 + 1, det(Rn, 0.00012)))
    ops.append(HM("OUTPUT", "Perlin", k3 * 5 + 3, det(Rn, 0.00004)))
    ops.append(HM("OUTPUT", "Noise", k3 * 13 + 7, det(Rn, 0.000012)))
    ops.append(("add", "OUTPUT", det(Rn, 0.00006)))
    return ops


def lump_ops(b, B, Rn, f=0.2, elong=0.0, rng=None):
    pass
    rng = rng or np.random.default_rng(zlib.crc32(b.name.encode("utf-8")))
    big = []
    pre = []
    ops = []
    if elong > 0:
        big.append(HM("OUTPUT", "PanRidge", int(rng.integers(1, 3)), rel(B, elong)))
    kmax = max(1, int(6.0 * 2.0 * math.pi / (T.steepness("Perlin") * f)))
    ka = int(rng.choice([k for k in (1, 2, 3) if k <= kmax]))
    big.append(HM("OUTPUT", "Perlin", ka, rel(B, float(rng.uniform(0.75, 1.0)))))
    kb = int(rng.choice([3, 4, 5]))
    big.append(HM("OUTPUT", "Perlin", kb, perR(Rn, min(0.15 * f, capS(Rn, kb, T.steepness("Perlin"), 0.9) / Rn))))
    if rng.random() < 0.45:
        mask = str(rng.choice(["Moon_Plains", "Mars_Plains", "Venus_Plains", "Mercury_Plains"]))
        km = int(rng.integers(1, 3))
        kc = int(rng.integers(2, 4))
        pre.append(HM("FACE", mask, km, 1))
        big.append(HM("OUTPUT", "Perlin", kc, perR(Rn, min(0.40 * f, capS(Rn, kc, T.steepness("Perlin"), 0.9) / Rn)), None, "FACE"))
    big.sort(key=lambda op: -abs(op[4](1.0)) * T.steepness(op[2]) * op[3])
    ops = pre + big + ops
    k1 = int(rng.integers(1, 4))
    k2 = int(rng.integers(5, 14))
    for var, k, S in (("X1", k1, 0.65), ("X2", k2, 0.5)):
        ops.extend(INV(var, "Craters", k))
        ops.append(CONST("OUTPUT", perR(Rn, -capS(Rn, k, T.steepness("Craters"), S) / Rn), var))
    ops.append(HM("OUTPUT", "Noise", 37, perR(Rn, 0.0014)))
    ops.append(HM("OUTPUT", "Perlin", 101, perR(Rn, 0.0005)))
    ops.append(HM("OUTPUT", "Iapetus", 1, perR(Rn, 0.0008)))
    return ops


def recipe_for(b, Rn):
    pass
    ct, name = b.ctype, b.name
    water = None

    def B(f_n, f_r):
        return main_amp(b, Rn, f_n, f_r)

    if ct == "terran":
        Bm = B(0.021, 0.00172)
        ops = [
            HM("SEA", "Perlin", 5, 1, "Curve8"),
            HM("SEA", "Perlin", 13, 1, "Curve8"),
            ("clamp", "SEA", 0.0, 1.0),
            HM("LAND", "Perlin", 2, 1, "Curve8"),
            HM("PL", "Mars_Plains", 1, 1),
            HM("OUTPUT", "Perlin", 1, Bm),
            HM("OUTPUT", "Perlin", 3, rel(Bm, 0.42), "Curve2", "LAND"),
            HM("OUTPUT", "Perlin", 9, rel(Bm, 0.21), "Curve2", "PL"),
            HM("OUTPUT", "Craters", 37, det(Rn, 0.00030), None, "LAND"),
            HM("OUTPUT", "Perlin", 97, det(Rn, 0.00052)),
            HM("OUTPUT", "Perlin", 331, det(Rn, 0.00013)),
            HM("OUTPUT", "Noise", 997, det(Rn, 0.00003)),
            ("add", "OUTPUT", det(Rn, 0.00018)),
        ]
        def water(v):
            return v["SEA"]
    elif ct == "ocean":
        Bm = B(0.016, 0.0013)
        ops = [
            HM("ISL", "Perlin", 9, 1, "Curve2"),
            HM("ISL2", "Perlin", 4, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 2, rel(Bm, 0.30), "Curve2"),
            HM("OUTPUT", "Perlin", 5, rel(Bm, 0.55), "Curve2", "ISL2"),
            HM("OUTPUT", "PanRidge", 7, rel(Bm, 0.30), "Curve4", "ISL"),
            HM("OUTPUT", "Perlin", 23, rel(Bm, 0.12), None, "ISL"),
            HM("OUTPUT", "Perlin", 131, det(Rn, 0.00030), None, "ISL"),
            HM("OUTPUT", "Noise", 631, det(Rn, 0.00004)),
            ("add", "OUTPUT", det(Rn, 0.00012)),
        ]
        def water(v):
            return 1.0 - np.clip(v["ISL"] + v["ISL2"], 0.0, 1.0)
    elif ct == "desert":
        Bm = B(0.020, 0.0040)
        ops = [
            HM("PL", "Mars_Plains", 1, 1),
            HM("HI", "Perlin", 2, 1, "Curve8"),
            HM("CY", "Perlin", 6, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, Bm),
            HM("OUTPUT", "Perlin", 4, rel(Bm, 0.42), None, "PL"),
            HM("OUTPUT", "PanRidge", 1, rel(Bm, 0.55), "Curve4", "PL"),
            HM("OUTPUT", "Perlin", 13, rel(Bm, 0.20), None, "PL"),
            HM("OUTPUT", "Perlin", 47, det(Rn, 0.00062)),
        ]
        ops += CR(Bm, "X", 21, 1.3)
        ops += [("clamp", "OUTPUT", 0.0, 1e12), CONST("OUTPUT", rel(Bm, -0.60), "CY"), ("clamp", "OUTPUT", 0.0, 1e12),
                HM("OUTPUT", "Craters", 173, det(Rn, 0.00022)),
                HM("OUTPUT", "Noise", 521, det(Rn, 0.00003)),
                ("add", "OUTPUT", det(Rn, 0.0009))]
    elif ct == "greenhouse":
        Bm = B(0.012, 0.0013)
        ops = [
            HM("PL", "Venus_Plains", 1, 1),
            HM("HI", "Perlin", 2, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, Bm),
            HM("OUTPUT", "Perlin", 5, rel(Bm, 0.38), "Curve2", "PL"),
            HM("OUTPUT", "Perlin", 19, rel(Bm, 0.14), "Curve2", "HI"),
            HM("OUTPUT", "Perlin", 83, det(Rn, 0.00030)),
            HM("OUTPUT", "Noise", 401, det(Rn, 0.00004)),
            ("add", "OUTPUT", det(Rn, 0.00015)),
        ]
    elif ct == "tidal_temperate":
        Bm = B(0.016, 0.0016)
        ops = [
            HM("LAND", "Perlin", 3, 1, "Curve8"),
            HM("SEA", "Perlin", 7, 1, "Curve8"),
            HM("PL", "Mercury_Plains", 1, 1),
            HM("OUTPUT", "Perlin", 1, Bm),
            HM("OUTPUT", "Perlin", 4, rel(Bm, 0.45), "Curve2", "LAND"),
            HM("OUTPUT", "Perlin", 11, rel(Bm, 0.20), "Curve2", "PL"),
            HM("OUTPUT", "Craters", 29, det(Rn, 0.00025), None, "LAND"),
            HM("OUTPUT", "Perlin", 89, det(Rn, 0.00040)),
            HM("OUTPUT", "Noise", 521, det(Rn, 0.00004)),
            ("add", "OUTPUT", det(Rn, 0.00015)),
        ]
        def water(v):
            return v["SEA"]
    elif ct == "snowball":
        Bm = B(0.010, 0.0016)
        ops = [
            HM("HI", "Perlin", 2, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.55)),
            HM("OUTPUT", "Perlin", 6, rel(Bm, 0.30), "Curve2", "HI"),
            HM("OUTPUT", "Perlin", 31, det(Rn, 0.00040)),
        ]
        ops += CR(Bm, "X", 9, 0.9)
        ops += [HM("OUTPUT", "Noise", 419, det(Rn, 0.00005)), ("add", "OUTPUT", det(Rn, 0.0002))]
    elif ct == "cold_superearth":
        Bm = B(0.012, 0.0011)
        ops = [
            HM("HI", "Perlin", 3, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.60)),
            HM("OUTPUT", "Perlin", 5, rel(Bm, 0.35), "Curve2", "HI"),
            HM("OUTPUT", "Perlin", 17, rel(Bm, 0.15), None, "HI"),
            HM("OUTPUT", "Perlin", 61, det(Rn, 0.00038)),
        ]
        ops += CR(Bm, "X", 13, 1.0)
        ops += [HM("OUTPUT", "Noise", 389, det(Rn, 0.00005)), ("add", "OUTPUT", det(Rn, 0.0002))]
    elif ct in ("lava", "scorched"):
        Bm = B(0.016, 0.0012)
        ops = [
            HM("HI", "Perlin", 3, 1, "Curve8"),
            HM("MELT", "Perlin", 7, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.55)),
            HM("OUTPUT", "Perlin", 5, rel(Bm, 0.50), "Curve2", "HI"),
            HM("OUTPUT", "Perlin", 19, rel(Bm, 0.16), None, "HI"),
        ]
        ops += CR(Bm, "X", 11, 1.0)
        ops += [HM("OUTPUT", "Noise", 431, det(Rn, 0.00005)), ("add", "OUTPUT", det(Rn, 0.0002))]
        if ct == "lava":
            def water(v):
                return v["MELT"]
    elif ct == "volcanic":
        Bm = B(0.014, 0.0014)
        ops = [
            HM("HI", "Perlin", 3, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 2, rel(Bm, 0.60)),
            HM("OUTPUT", "PanRidge", 11, rel(Bm, 0.45), "Curve4"),
            HM("OUTPUT", "Perlin", 9, rel(Bm, 0.30), "Curve2", "HI"),
            HM("OUTPUT", "Perlin", 37, det(Rn, 0.00055)),
        ]
        ops += CR(Bm, "X", 17, 1.8)
        ops += CR(Bm, "Y", 53, 1.2)
        ops += [HM("OUTPUT", "Noise", 613, det(Rn, 0.00005)), ("add", "OUTPUT", det(Rn, 0.0002))]
    elif ct == "titan":
        Bm = B(0.012, 0.0013)
        ops = [
            HM("LAKE", "Perlin", 5, 1, "Curve8"),
            HM("DUNE", "Perlin", 2, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, Bm),
            HM("OUTPUT", "Perlin", 5, rel(Bm, 0.36), "Curve2", "DUNE"),
            HM("OUTPUT", "Perlin", 23, det(Rn, 0.00025), None, "DUNE"),
            HM("OUTPUT", "Perlin", 101, det(Rn, 0.00008)),
            HM("OUTPUT", "Noise", 449, det(Rn, 0.00002)),
            ("add", "OUTPUT", det(Rn, 0.00012)),
        ]
        def water(v):
            return v["LAKE"]
    elif ct == "ice_ocean":
        Bm = B(0.0055, 0.0009)
        ops = [
            HM("RIFT", "Perlin", 20, 1, "Curve1"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.60)),
            HM("OUTPUT", "Perlin", 7, rel(Bm, 0.35)),
            HM("OUTPUT", "Perlin", 61, det(Rn, 0.00016)),
        ]
        ops += CR(Bm, "X", 9, 0.6)
        ops += [CONST("OUTPUT", rel(Bm, -0.45), "RIFT"), ("clamp", "OUTPUT", 0.0, 1e12),
                HM("OUTPUT", "Noise", 421, det(Rn, 0.00002))]
        def water(v):
            return np.clip(v["RIFT"] * 1.6, 0.0, 1.0)
    elif ct == "geyser_ice":
        Bm = B(0.006, 0.0012)
        ops = [
            HM("STRIPE", "Perlin", 40, 1, "Curve1"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.55)),
            HM("OUTPUT", "Perlin", 9, rel(Bm, 0.25)),
            HM("OUTPUT", "Perlin", 113, det(Rn, 0.00010)),
        ]
        ops += CR(Bm, "X", 7, 0.5)
        ops += [CONST("OUTPUT", rel(Bm, -0.40), "STRIPE"), ("clamp", "OUTPUT", 0.0, 1e12),
                HM("OUTPUT", "Noise", 397, det(Rn, 0.00002))]
    elif ct == "twotone":
        Bm = B(0.012, 0.0030)
        ops = [HM("OUTPUT", "Perlin", 1, rel(Bm, 0.55)), HM("OUTPUT", "Perlin", 6, rel(Bm, 0.30))]
        ops += CR(Bm, "X", 7, 1.0)
        ops += [HM("OUTPUT", "Craters", 89, det(Rn, 0.00014)), HM("OUTPUT", "Noise", 331, det(Rn, 0.00002)),
                ("add", "OUTPUT", det(Rn, 0.00008))]
    elif ct == "triton":
        Bm = B(0.010, 0.0020)
        ops = [
            HM("CANT", "Perlin", 9, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.55)),
            HM("OUTPUT", "Perlin", 23, rel(Bm, 0.33), None, "CANT"),
            HM("OUTPUT", "Perlin", 97, det(Rn, 0.00022)),
        ]
        ops += CR(Bm, "X", 5, 0.6)
        ops += [HM("OUTPUT", "Noise", 431, det(Rn, 0.00004))]
    elif ct == "cratered_iron":
        Bm = B(0.012, 0.0040)
        ops = [
            HM("PL", "Mercury_Plains", 1, 1),
            HM("HI", "Perlin", 2, 1, "Curve8"),
            HM("OUTPUT", "Perlin", 1, rel(Bm, 0.70)),
            HM("OUTPUT", "Perlin", 7, rel(Bm, 0.25), None, "HI"),
        ]
        ops += CR(Bm, "X1", 3, 1.6)
        ops += CR(Bm, "X2", 17, 1.0)
        ops += [HM("OUTPUT", "Craters", 91, det(Rn, 0.00012), None, "PL"), HM("OUTPUT", "Noise", 433, det(Rn, 0.00003))]

    elif ct in ("cratered_grey", "cratered_ice", "cratered_ice_dark", "cratered_ice_cliff", "canyon_ice",
                "cliff_ice", "ice_big", "dwarf_ceres", "dwarf_pluto", "dwarf_charon", "dwarf_makemake",
                "dwarf_eris", "ring_moonlet"):
        grey = ct in ("cratered_grey", "dwarf_charon")
        Bm = B(0.011 if grey else 0.010, 0.0032 if grey else 0.0025)
        extra = []
        kh, maria = 2, 0
        if ct == "cratered_grey":
            maria = 3
        elif ct == "cratered_ice_cliff":
            extra = [HM("CL", "Perlin", 9, 1, "Curve8"), CONST("OUTPUT", rel(Bm, 0.55), "CL")]
        elif ct == "cliff_ice":
            extra = [HM("CL", "Perlin", 6, 1, "Curve8"), CONST("OUTPUT", rel(Bm, 0.65), "CL"),
                     HM("CY", "Perlin", 14, 1, "Curve8"), CONST("OUTPUT", rel(Bm, -0.50), "CY")]
        elif ct == "canyon_ice":
            extra = [HM("CY", "Perlin", 12, 1, "Curve8"), CONST("OUTPUT", rel(Bm, -0.75), "CY")]
        elif ct == "ice_big":
            extra = [HM("OUTPUT", "Perlin", 17, rel(Bm, 0.35), None, "HI")]
        elif ct == "dwarf_ceres":
            extra = [HM("SPOT", "Perlin", 11, 1, "Curve2")]
        elif ct == "dwarf_pluto":
            kh = 0
            extra = [HM("RUG", "Perlin", 3, 1, "Curve8"),
                     HM("OUTPUT", "Perlin", 5, rel(Bm, 0.70), "Curve2", "RUG"),
                     HM("OUTPUT", "Perlin", 19, rel(Bm, 0.30), None, "RUG")]
        elif ct == "dwarf_makemake":
            extra = [HM("RUG", "Perlin", 4, 1, "Curve8"), CONST("OUTPUT", rel(Bm, 0.40), "RUG")]
        elif ct == "dwarf_eris":
            extra = [HM("RUG", "Perlin", 3, 1, "Curve8"), CONST("OUTPUT", rel(Bm, 0.45), "RUG")]
        elif ct == "dwarf_charon":
            extra = [HM("CY", "Perlin", 6, 1, "Curve8"), CONST("OUTPUT", rel(Bm, -0.75), "CY")]
        ops = cratered_ops(Bm, Rn, kh=kh, extra=extra, maria_k=maria)
    elif ct == "dwarf_haumea":
        Bm = B(0.22, 0.22)
        ops = [HM("OUTPUT", "PanRidge", 1, Bm), HM("OUTPUT", "Perlin", 1, rel(Bm, 0.04)),
               HM("OUTPUT", "Perlin", 9, det(Rn, 0.0022)), HM("OUTPUT", "Noise", 61, det(Rn, 0.0005))]
        ops += CR(Bm, "X", 3, 0.3, c=1.0)

    elif ct in ("asteroid_dark", "asteroid_rust", "asteroid_grey", "asteroid_metal", "asteroid_basalt",
                "centaur", "comet"):
        f = float(np.clip(0.28 * math.sqrt(5000.0 / max(b.R, 500.0)), 0.015, 0.26))
        if ct == "comet":
            f *= 1.2
        elif ct in ("asteroid_metal", "asteroid_basalt"):
            f *= 0.7
        Bm = B(f, f)
        elong = {"Whet": 0.16, "Gialar": 0.15, "Hronn": 0.10, "Ocelot": 0.09, "Gullveig": 0.09, "Vanta": 0.10}.get(name, 0.0)
        ops = lump_ops(b, Bm, Rn, f=f, elong=elong)
    else:
        raise KeyError(f"没有地形配方：{ct}（{name}）")
    return {"ops": ops, "water": water}


class Terrain:
    pass

    def __init__(self, b, d):
        self.body = b
        self.d = d
        self.Rn = d.R_c
        spec = recipe_for(b, self.Rn)
        self.ops = spec["ops"]
        self.water_fn = spec["water"]
        self.lines = {}
        self.radius = {}
        self.h = {}
        self.vars = {}
        for diff in DIFFS:
            s = scale_of(b, diff)
            R = d.R_c * s
            self.radius[diff] = R
            self.lines[diff] = T.lines(self.ops, R)
            self.h[diff], self.vars[diff] = T.run_lines(self.lines[diff], R, RING_N)
        self.hn = self.h["Normal"]
        self.v = self.vars["Normal"]
        self.water = self.water_fn(self.v) if self.water_fn else None
        self.craters = self._lut_craters()
        self.shape_slope, self.detail_slope, self.worst, self.detail_ratio = T.slope_report(self.ops, self.Rn)

    def _lut_craters(self):
        out = []
        inv_src = {}
        for op in self.ops:
            if op[0] == "hm" and op[1] in ("X", "X1", "X2", "X3", "Y"):
                inv_src[op[1]] = (op[2], op[3])
        const = {}
        for op in self.ops:
            if op[0] == "hm" and op[2] == "Iapetus" and op[6] is not None:
                const[op[6]] = op[4](1.0)
        for var, (_name, k) in inv_src.items():
            amp = const.get(var, 0.0)
            if amp >= 0:
                continue
            for pos, half, dep in notches():
                for m in range(k):
                    theta = (pos + m) / k * 360.0
                    rho = max(half / k * 360.0, 0.06)
                    depth = dep * abs(amp)
                    out.append((theta % 360.0, rho, depth))
        return out

    def height_deg(self, deg, diff="Normal"):
        i = int(round((deg % 360.0) / 360.0 * RING_N)) % RING_N
        return float(self.h[diff][i])

    _CURVE_STEEP = {"Curve1": 2.5, "Curve2": 1.6, "Curve4": 3.0, "Curve8": 3.0, "Pow": 1.5, "Pow3": 3.0}

    def coarse_profile(self, diff="Normal", n=32768):
        pass
        R = self.radius[diff]
        s = scale_of(self.body, diff)
        dense = {op[1]: op for op in self.ops
                 if op[0] == "hm" and op[1] != "OUTPUT" and op[3] * len(T.lut(op[2])) > n // 4}
        keep, fine = [], []
        for op in self.ops:
            if op[0] != "hm":
                if op[1] in dense:
                    continue
                keep.append(op)
                continue
            var = op[1]
            if var != "OUTPUT":
                if var not in dense:
                    keep.append(op)
                continue
            a = abs(op[4](s) if callable(op[4]) else op[4])
            if op[3] * len(T.lut(op[2])) > n // 4:
                fine.append(a * T.steepness(op[2]) * op[3] / (2.0 * math.pi * R))
                continue
            if op[6] is not None and op[6] in dense:
                src = dense[op[6]]
                fac = self._CURVE_STEEP.get(src[5], 1.0)
                fine.append(a * T.steepness(src[2]) * src[3] * fac / (2.0 * math.pi * R))
                continue
            keep.append(op)
        h, _ = T.run_lines(T.lines(keep, R), R, n)
        return h, max(fine) if fine else 0.0

    def numeric_slope(self, diff="Normal", n=32768):
        pass
        h, fine = self.coarse_profile(diff, n)
        R = self.radius[diff]
        ds = 2.0 * math.pi * R / n
        return max(float(np.abs(np.diff(h)).max() / ds), fine)


def ring_interp(values, deg):
    values = np.asarray(values)
    pos = (np.asarray(deg) % 360.0) / 360.0 * len(values)
    i0 = np.floor(pos).astype(int) % len(values)
    f = pos - np.floor(pos)
    return values[i0] * (1 - f) + values[(i0 + 1) % len(values)] * f
