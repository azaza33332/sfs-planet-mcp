pass
import math
import zlib

import numpy as np

from . import noise as N
from . import textures as X
from .textures import TAU, Disc, blend, sphere_point

palette = N.palette


def rng_of(name, salt=""):
    pass
    return np.random.default_rng(zlib.crc32(f"{name}|{salt}".encode()))


def jitter(rng, color, hue=0.03, val=0.06):
    pass
    c = np.array(color, dtype=np.float64)
    m = c.mean()
    c = c * (1.0 + val * (rng.random() * 2.0 - 1.0))
    c = c + hue * m * (rng.random(3) * 2.0 - 1.0)
    return tuple(np.clip(c, 0.0, 1.0))


def extend_outside(rgb, d, r_sample=0.975):
    pass
    n = d.n
    out = ~d.inside
    if not out.any():
        return rgb
    ang = np.arctan2(d.y[out], d.x[out])
    px = (np.cos(ang) * r_sample * 0.5 + 0.5) * n - 0.5
    py = (-np.sin(ang) * r_sample * 0.5 + 0.5) * n - 0.5
    x0 = np.floor(px).astype(int)
    y0 = np.floor(py).astype(int)
    fx, fy = px - x0, py - y0
    x1 = np.minimum(x0 + 1, n - 1)
    y1 = np.minimum(y0 + 1, n - 1)
    x0 = np.clip(x0, 0, n - 1)
    y0 = np.clip(y0, 0, n - 1)
    c = (rgb[y0, x0] * ((1 - fx) * (1 - fy))[:, None] + rgb[y0, x1] * (fx * (1 - fy))[:, None]
         + rgb[y1, x0] * ((1 - fx) * fy)[:, None] + rgb[y1, x1] * (fx * fy)[:, None])
    rgb = rgb.copy()
    rgb[out] = c
    return rgb


def to_rgba(img, d, alpha=None, outside_alpha=0):
    pass
    rgb = np.clip(img, 0.0, 1.0)
    if outside_alpha > 0:
        rgb = np.where(d.inside[..., None], rgb, 0.0)
    else:
        rgb = extend_outside(rgb, d)
    if alpha is None:
        a = np.where(d.inside, 255, outside_alpha).astype(np.uint8)
    else:
        a = np.where(d.inside, np.clip(alpha, 0.0, 1.0) * 255.0 + 0.5, outside_alpha).astype(np.uint8)
    return np.dstack([(rgb * 255.0 + 0.5).astype(np.uint8), a])


class Skin:
    pass

    def __init__(self, name, n=1024, terrain=None, body=None, crater_relief=None):
        self.name = name
        self.b = body
        self.t = terrain
        self.n = n
        self.d = Disc(n)
        self.rng = rng_of(name)
        self.crater_relief = crater_relief
        self.img = np.zeros((n, n, 3))
        self.clouds = None
        self.wmask = None
        self.blur = max(6.0, len(terrain.hn) / 50.0) if terrain is not None else 24.0

    def fbm(self, freq, octaves=5, seed=0):
        d = self.d
        return N.fbm3(d.sx * freq, d.sy * freq, d.sz * freq, octaves=octaves, seed=seed)

    def ridged(self, freq, octaves=4, seed=0):
        d = self.d
        return N.ridged3(d.sx * freq, d.sy * freq, d.sz * freq, octaves=octaves, seed=seed)

    @property
    def colat(self):
        pass
        return self.d.colat

    def tvar(self, key):
        if self.t is None or key not in self.t.v:
            return None
        return np.asarray(self.t.v[key], dtype=np.float64)

    def rim_field(self, rim, inner, sigma=6.5):
        pass
        r = self.d.r
        jitter = 0.025 * (self.fbm(4.0, 3, seed=77) - 0.5) * 2.0
        w = N.smoothstep(0.90, 0.995, r + jitter)
        return w * self.d.lookup_ring(rim, blur=self.blur) + (1.0 - w) * inner

    def ring(self, rim, sigma=10.0, blur=None):
        return self.d.lookup_ring(rim, blur=blur or self.blur) * self.d.ring_weight(sigma)

    def shade(self, sigma=10.0, lo=0.88, hi=1.08):
        pass
        if self.t is None:
            return
        hn = np.asarray(self.t.hn, dtype=np.float64)
        hn = (hn - hn.min()) / max(float(np.ptp(hn)), 1e-9)
        self.img = X.apply_ring_shading(self.img, self.d, hn, sigma, light=hi, dark=lo, blur=self.blur * 0.5)

    def lut_craters(self, dark=0.72, bright=1.20, tint=None):
        pass
        if self.t is None or not self.t.craters:
            return
        th = [c[0] for c in self.t.craters]
        rho = [c[1] for c in self.t.craters]
        dep = [c[2] for c in self.t.craters]
        X.paint_lut_craters(self.img, self.d, th, rho, dep, dark=dark, bright=bright, tint=tint)

    def finish(self):
        return to_rgba(self.img, self.d)


def _paint_craters(sk, n, rho_min, rho_max, **kw):
    pass
    rp = getattr(sk, "crater_relief", None)
    if rp:
        from . import relief as RL
        p = dict(rp)
        p.setdefault("big", (8, 14))
        p.setdefault("small", 200)
        p.setdefault("rho_min", rho_min)
        p.setdefault("rho_max", rho_max)
        p.setdefault("relief", 9.0)
        sk.img = RL.paint_craters_relief(sk.img, sk.d, sk.rng, **p)
    else:
        X.paint_craters(sk.img, sk.d, sk.rng, n, rho_min, rho_max, **kw)


def speckle(sk, amp=0.07, freq=9.0, seed=2):
    return (1.0 + amp * (sk.fbm(freq, 5, seed=seed) - 0.5) * 2.0)[..., None]


def storms(sk, count, colors, rad=(1.6, 5.5), lat=(10.0, 82.0), rim_bright=0.10, seed=0):
    pass
    d = sk.d
    rng = np.random.default_rng(zlib.crc32(f"{sk.name}|storm|{seed}".encode()))
    for _ in range(count):
        c = math.radians(rng.uniform(*lat))
        C = sphere_point(math.pi / 2.0 - c, rng.uniform(0.0, TAU))
        r = rng.uniform(*rad)
        q = X.angular_distance(d, C) / r
        a = 1.0 - N.smoothstep(0.62, 1.0, q)
        col = np.array(colors[rng.integers(len(colors))])
        sk.img = blend(sk.img, col, a * rng.uniform(0.55, 0.95))
        ring = np.exp(-((q - 1.08) / 0.16) ** 2) * rim_bright
        sk.img = sk.img * (1.0 + ring)[..., None]


def p_terran(sk, ocean=(0.02, 0.10, 0.30), shallow=(0.06, 0.34, 0.44), grass=(0.25, 0.43, 0.15),
             forest=(0.09, 0.27, 0.10), sand=(0.76, 0.66, 0.43), rock=(0.46, 0.41, 0.35),
             snow=(0.94, 0.95, 0.97), ice_lat=60.0, dryness=0.5):
    pass
    d = sk.d
    land_rim = 1.0 - np.clip(sk.t.water, 0.0, 1.0) if sk.t is not None and sk.t.water is not None \
        else N.smoothstep(0.5, 0.6, sk.fbm(2.3, 5, seed=1))
    f = sk.rim_field(land_rim, sk.fbm(2.3, 6, seed=1), sigma=10.0)
    land = N.smoothstep(0.46, 0.54, f)
    sk.wmask = np.clip((f - 0.36) / 0.28, 0.0, 1.0)
    depth = 1.0 - N.smoothstep(0.20, 0.46, f)
    img = palette(depth, [(0.0, shallow), (0.6, ocean), (1.0, tuple(c * 0.6 for c in ocean))])
    elev = N.smoothstep(0.56, 0.80, sk.fbm(3.4, 6, seed=3)) * land
    dry = N.smoothstep(0.50, 0.66, sk.fbm(1.9, 5, seed=4)) * dryness * (1.0 - elev)
    landc = palette(sk.fbm(6.0, 5, seed=2), [(0.0, forest), (0.5, grass), (1.0, tuple(c * 1.12 for c in grass))])
    landc = landc * (1.0 - dry[..., None]) + np.array(sand) * dry[..., None]
    landc = landc * (1.0 - elev[..., None]) + np.array(rock) * elev[..., None]
    img = img * (1.0 - land[..., None]) + landc * land[..., None]
    lat = np.abs(np.degrees(d.lat))
    cold = N.smoothstep(ice_lat - 12.0, ice_lat + 8.0, lat + 12.0 * (sk.fbm(4.0, 4, seed=5) - 0.5) * 2.0)
    snowm = np.clip(cold + N.smoothstep(0.80, 0.97, elev + cold * 0.25) * land, 0.0, 1.0)
    img = img * (1.0 - snowm[..., None]) + np.array(snow) * snowm[..., None]
    img = img * (1.0 + 0.10 * (sk.fbm(11.0, 4, seed=6) - 0.5) * 2.0 * (0.3 + land))[..., None]
    sk.img = img
    sk.shade(sigma=9.0, lo=0.86, hi=1.07)


def p_ocean(sk, deep=(0.02, 0.10, 0.34), shallow=(0.07, 0.44, 0.50), low=(0.30, 0.44, 0.20),
            high=(0.52, 0.47, 0.38), beach=(0.82, 0.76, 0.56), ice_lat=66.0):
    pass
    d = sk.d
    isl = sk.tvar("ISL")
    isl2 = sk.tvar("ISL2")
    rim = np.clip(isl + isl2, 0.0, 1.0) if isl is not None and isl2 is not None else np.zeros(len(sk.t.hn))
    inner = N.smoothstep(0.70, 0.78, sk.fbm(3.2, 6, seed=1)) * 0.9
    F = sk.rim_field(rim, inner, sigma=9.0)
    sk.wmask = np.clip((F - 0.30) / 0.30, 0.0, 1.0)
    landm = N.smoothstep(0.42, 0.62, F)
    img = np.ones_like(sk.img) * np.array(deep)
    img = blend(img, np.array(shallow), N.smoothstep(0.03, 0.40, F) * (1.0 - landm) * 0.9)
    img = blend(img, np.array(beach), N.smoothstep(0.40, 0.50, F) * (1.0 - N.smoothstep(0.52, 0.64, F)))
    img = blend(img, np.array(low), landm * (1.0 - N.smoothstep(0.72, 0.92, F)))
    img = blend(img, np.array(high), N.smoothstep(0.80, 1.0, F))
    lat = np.abs(np.degrees(d.lat))
    ice = N.smoothstep(ice_lat - 10.0, ice_lat + 6.0, lat + 10.0 * (sk.fbm(4.0, 4, seed=5) - 0.5) * 2.0)
    img = blend(img, np.array((0.93, 0.95, 0.98)), ice)
    sk.img = img
    sk.shade(sigma=8.0, lo=0.90, hi=1.06)


def p_desert(sk, sand=(0.80, 0.56, 0.34), light=(0.90, 0.73, 0.50), dark=(0.50, 0.30, 0.19),
             basalt=(0.33, 0.23, 0.19), cap=74.0):
    d = sk.d
    img = palette(sk.fbm(1.8, 6, seed=1), [(0.0, dark), (0.42, sand), (0.64, light), (1.0, sand)])
    img = img * speckle(sk, 0.10, 7.0, seed=2)
    img = blend(img, np.array(basalt), N.smoothstep(0.58, 0.70, sk.fbm(2.6, 5, seed=3)) * 0.55)
    sk.img = img
    X.paint_craters(sk.img, d, sk.rng, 150, 0.6, 7.0, fresh=0.05, floor=0.80)
    cy = sk.tvar("CY")
    if cy is not None:
        sk.img = X.paint_ring_layer(sk.img, d, cy, (0.30, 0.18, 0.12), 9.0, 0.55)
    X.paint_cap(sk.img, d, (0.95, 0.94, 0.92), cap, 3.0, noise_deg=4.0, seed=4)
    sk.shade(lo=0.88, hi=1.08)


def p_lava(sk, hot=(1.0, 0.50, 0.08), hotter=(1.0, 0.86, 0.40), rock=(0.20, 0.15, 0.13), ash=(0.40, 0.33, 0.29)):
    d = sk.d
    img = palette(sk.fbm(2.4, 6, seed=1), [(0.0, rock), (0.55, rock), (0.82, ash), (1.0, ash)])
    sea = N.smoothstep(0.60, 0.70, sk.fbm(2.0, 5, seed=7))
    img = blend(img, np.array(hot), sea * 0.9)
    img = blend(img, np.array(hotter), N.smoothstep(0.70, 0.80, sk.fbm(2.0, 5, seed=7)) * 0.6)
    crack = N.smoothstep(0.78, 0.95, sk.ridged(5.5, 4, seed=2))
    img = blend(img, np.array(hot), crack * 0.9)
    sk.img = img
    X.paint_craters(sk.img, d, sk.rng, 200, 0.6, 9.0, fresh=0.03, floor=0.75)
    if sk.t is not None and sk.t.water is not None:
        sk.img = X.paint_ring_layer(sk.img, d, sk.t.water, hot, 10.0, 1.0)
        sk.img = X.paint_ring_layer(sk.img, d, sk.t.water, hotter, 4.0, 0.75)
        sk.wmask = 1.0 - np.clip(np.clip(sk.ring(sk.t.water, 10.0) * 1.6, 0.0, 1.0) + sea * 0.95, 0.0, 1.0)
    sk.shade(lo=0.90, hi=1.06)


def p_scorched(sk, hot_lon=0.0, day=(0.66, 0.56, 0.44), night=(0.14, 0.12, 0.11)):
    pass
    d = sk.d
    img = palette(sk.fbm(2.0, 6, seed=1), [(0.0, (0.28, 0.24, 0.21)), (0.5, (0.46, 0.40, 0.33)), (1.0, day)])
    rg = sk.ridged(7.0, 4, seed=2)
    img = blend(img, np.array((0.07, 0.06, 0.06)), N.smoothstep(0.90, 0.985, rg) * 0.7)
    dd = np.abs(((np.degrees(d.ang) - hot_lon + 180.0) % 360.0) - 180.0)
    daym = 1.0 - N.smoothstep(40.0, 105.0, dd)
    img = img * (0.45 + 0.70 * daym)[..., None]
    img = blend(img, img * np.array((1.22, 1.06, 0.86)), daym * 0.6)
    sk.img = img
    X.paint_craters(sk.img, d, sk.rng, 320, 0.6, 10.0, fresh=0.08, floor=0.72)
    sk.shade(lo=0.88, hi=1.07)


def p_gas(sk, stops, warp=4.0, turb=0.30, n_storms=6, storm_colors=((1.0, 0.78, 0.55), (0.80, 0.50, 0.35)),
          pole_dark=0.10, limb=0.10, seed=7):
    pass
    d = sk.d
    w = (sk.fbm(3.0, 5, seed=seed) - 0.5) * 2.0 * warp + (sk.fbm(9.0, 4, seed=seed + 1) - 0.5) * 2.0 * warp * 0.45         + (sk.fbm(22.0, 3, seed=seed + 3) - 0.5) * 2.0 * warp * 0.18
    pos = np.clip(1.0 - np.abs(np.degrees(d.lat)) / 90.0 + w / 90.0, 0.0, 1.0)
    img = palette(pos, stops)
    img = img * (1.0 + turb * (sk.fbm(6.0, 5, seed=seed + 2) - 0.5) * 2.0)[..., None]
    sk.img = img
    if n_storms:
        storms(sk, n_storms, storm_colors, seed=seed)
    r = d.r
    sk.img = sk.img * (1.0 - pole_dark * (1.0 - N.smoothstep(0.0, 0.55, r)))[..., None]
    sk.img = sk.img * (1.0 + limb * N.smoothstep(0.80, 1.0, r))[..., None]


def p_greenhouse(sk, stops, warp=5.0):
    p_gas(sk, stops, warp=warp, turb=0.10, n_storms=0, pole_dark=0.05, limb=0.05, seed=17)


def p_titan(sk, haze=(0.80, 0.62, 0.33), dark=(0.46, 0.34, 0.17), lake=(0.06, 0.09, 0.11)):
    img = palette(sk.fbm(1.7, 6, seed=1), [(0.0, dark), (0.5, haze), (1.0, (0.88, 0.73, 0.44))])
    dune = sk.tvar("DUNE")
    if dune is not None:
        img = X.paint_ring_layer(img, sk.d, dune, (0.55, 0.40, 0.20), 12.0, 0.5)
    sk.img = img
    if sk.t is not None and sk.t.water is not None:
        sk.img = X.paint_ring_layer(sk.img, sk.d, sk.t.water, lake, 8.0, 1.0)
        sk.wmask = 1.0 - np.clip(sk.ring(sk.t.water, 8.0) * 1.6, 0.0, 1.0)
    sk.shade(lo=0.92, hi=1.04)


def p_snowball(sk, white=(0.93, 0.95, 0.98), blue=(0.70, 0.82, 0.92), crevasse=(0.45, 0.60, 0.76), dust=(0.60, 0.52, 0.44)):
    img = np.ones_like(sk.img) * np.array(white)
    img = blend(img, np.array(blue), N.smoothstep(0.45, 0.75, sk.fbm(2.2, 5, seed=1)) * 0.35)
    sk.img = img
    X.paint_lineae(sk.img, sk.d, sk.rng, 26, crevasse, 0.30, 0.45)
    X.paint_cap(sk.img, sk.d, tuple(c * 0.97 for c in white), 62.0, 8.0, noise_deg=8.0, seed=3)
    th = np.arange(1024) / 1024.0 * TAU
    streak = N.smoothstep(0.58, 0.80, N.fbm1(th, 3.0, octaves=4, seed=4))
    sk.img = X.paint_ring_layer(sk.img, sk.d, streak, dust, 9.0, 0.30)
    sk.shade(lo=0.90, hi=1.05)


def p_cratered(sk, base, dark, light, maria=0.0, cap=None, rays=0.25, n_cr=500, rho=(0.5, 16.0),
               lineae=0, lineae_color=(0.55, 0.40, 0.34), fresh=0.12, speck=0.07, tint=None, patches=0.35):
    pass
    d = sk.d
    img = np.ones_like(sk.img) * np.array(base)
    if maria > 0:
        img = blend(img, np.array(dark), N.smoothstep(0.52, 0.62, sk.fbm(2.1, 6, seed=1)) * maria)
    img = blend(img, np.array(light), N.smoothstep(0.60, 0.72, sk.fbm(3.4, 5, seed=3)) * 0.5)
    img = blend(img, np.array(dark), N.smoothstep(0.58, 0.70, sk.fbm(4.7, 5, seed=4)) * patches)
    sk.img = img * speckle(sk, speck, 9.0, seed=2)
    _paint_craters(sk, n_cr, rho[0], rho[1], fresh=fresh, rays=rays, tint=tint)
    if lineae:
        X.paint_lineae(sk.img, d, sk.rng, lineae, lineae_color, 0.32, 0.50)
    if cap is not None:
        X.paint_cap(sk.img, d, cap[0], cap[1], 10.0, noise_deg=6.0, seed=5)
    sk.lut_craters(tint=tint)
    sk.shade()


def p_twotone(sk, light=(0.86, 0.84, 0.80), dark=(0.20, 0.14, 0.10), lon0=200.0, tint=None):
    pass
    d = sk.d
    lon = np.degrees(d.lon)
    x = np.cos(np.radians(lon - lon0)) + (sk.fbm(3.2, 5, seed=1) - 0.5) * 1.1
    m = N.smoothstep(-0.12, 0.12, x)
    img = np.ones_like(sk.img) * np.array(light)
    img = blend(img, np.array(dark), m)
    sk.img = img * speckle(sk, 0.07, 9.0, seed=2)
    _paint_craters(sk, 520, 0.5, 14.0, fresh=0.10, rays=0.18, tint=tint)
    sk.lut_craters(tint=tint)
    sk.shade()


def p_asteroid(sk, base, dark, light, fresh=0.10, rays=0.0, relief=True, spec=0.0):
    pass
    d = sk.d
    img = palette(sk.fbm(3.0, 6, seed=1), [(0.0, dark), (0.5, base), (1.0, light)])
    sk.img = img * speckle(sk, 0.10, 12.0, seed=2)
    if relief:
        from . import relief as R
        sk.img = R.paint_craters_relief(sk.img, d, sk.rng, spec=spec)
    else:
        X.paint_craters(sk.img, d, sk.rng, max(40, sk.n // 3), 0.5, 9.0, fresh=fresh, rays=rays)
    sk.lut_craters()
    sk.shade(sigma=14.0, lo=0.84, hi=1.10)


def p_dwarf(sk, kind):
    rng = sk.rng
    if kind == "pluto":
        img = palette(sk.fbm(1.8, 6, seed=1), [(0.0, (0.42, 0.26, 0.16)), (0.5, (0.78, 0.66, 0.50)), (1.0, (0.90, 0.84, 0.72))])
        sk.img = img
        X.paint_cap(sk.img, sk.d, (0.30, 0.16, 0.10), 66.0, 8.0, noise_deg=10.0, seed=2)
        _paint_craters(sk, 160, 0.5, 7.0, fresh=0.04, floor=0.80)
    elif kind == "charon":
        img = palette(sk.fbm(2.0, 6, seed=1), [(0.0, (0.42, 0.40, 0.38)), (0.5, (0.62, 0.60, 0.57)), (1.0, (0.76, 0.74, 0.71))])
        sk.img = img
        X.paint_cap(sk.img, sk.d, (0.52, 0.30, 0.20), 62.0, 7.0, noise_deg=9.0, seed=2)
        _paint_craters(sk, 220, 0.5, 9.0, fresh=0.05, floor=0.80)
        cy = sk.tvar("CY")
        if cy is not None:
            sk.img = X.paint_ring_layer(sk.img, sk.d, cy, (0.38, 0.36, 0.34), 9.0, 0.6)
    elif kind == "haumea":
        sk.img = np.ones_like(sk.img) * np.array((0.90, 0.90, 0.92))
        gray = N.smoothstep(0.55, 0.75, sk.fbm(3.0, 4, seed=4))
        sk.img = sk.img * (1.0 - 0.10 * gray[..., None])
        X.paint_cap(sk.img, sk.d, (0.72, 0.40, 0.32), 70.0, 10.0, noise_deg=10.0, seed=2)
    elif kind == "makemake":
        img = palette(sk.fbm(2.2, 6, seed=1), [(0.0, (0.46, 0.26, 0.14)), (0.6, (0.74, 0.50, 0.32)), (1.0, (0.86, 0.72, 0.55))])
        sk.img = img
        _paint_craters(sk, 120, 0.5, 8.0, fresh=0.04, floor=0.82)
    elif kind == "eris":
        img = palette(sk.fbm(2.0, 6, seed=1), [(0.0, (0.72, 0.72, 0.74)), (0.6, (0.86, 0.85, 0.84)), (1.0, (0.94, 0.93, 0.90))])
        sk.img = img
        _paint_craters(sk, 140, 0.5, 8.0, fresh=0.03, floor=0.84)
    else:
        img = palette(sk.fbm(2.0, 6, seed=1), [(0.0, (0.30, 0.29, 0.27)), (0.5, (0.44, 0.43, 0.41)), (1.0, (0.56, 0.55, 0.52))])
        sk.img = img
        _paint_craters(sk, 420, 0.5, 11.0, fresh=0.06, floor=0.78)
        for _ in range(5):
            C = sphere_point(math.radians(rng.uniform(8.0, 72.0)), rng.uniform(0.0, TAU))
            q = X.angular_distance(sk.d, C) / rng.uniform(0.5, 1.4)
            sk.img = blend(sk.img, np.array((0.96, 0.95, 0.90)), (1.0 - N.smoothstep(0.5, 1.0, q)) * 0.85)
    sk.img = sk.img * speckle(sk, 0.06, 10.0, seed=6)
    sk.lut_craters()
    sk.shade()


def clouds(sk, cover=0.5, freq=2.4, tint=(1.0, 1.0, 1.0), alpha_max=1.0, bands=0.0, seed=11):
    pass
    d = sk.d
    q = 0.62 * sk.fbm(freq, 6, seed=seed) + 0.38 * sk.fbm(freq * 2.6, 5, seed=seed + 1)
    q = q + 0.10 * (sk.fbm(1.3, 4, seed=seed + 2) - 0.5)
    lo = 0.63 - 0.34 * cover
    a = N.smoothstep(lo, lo + 0.17, q) * alpha_max
    if bands:
        latd = np.degrees(d.lat) + 6.0 * (sk.fbm(1.5, 3, seed=seed + 3) - 0.5) * 2.0
        a = a * (1.0 + bands * np.cos(np.radians(latd * 7.0)))
    a = np.clip(a, 0.0, 1.0) * d.inside
    rgb = np.ones_like(sk.img) * np.array(tint)
    return rgb, a


def atmo_strip(top, ground, alpha_max=255, n=40, power=2.2, ground_rows=3):
    pass
    rows = []
    for i in range(n):
        u = i / (n - 1.0)
        a = alpha_max * (u ** power)
        if i >= n - ground_rows:
            a = alpha_max
        c = np.array(top) * (1.0 - u) + np.array(ground) * u
        rows.append([int(round(c[0] * 255)), int(round(c[1] * 255)), int(round(c[2] * 255)), int(round(a))])
    return np.array(rows, dtype=np.uint8).reshape(1, n, 4)


def star_strip(core=(1.0, 0.97, 0.86), glow=(1.0, 0.62, 0.18), n=64, photosphere=0.86):
    pass
    rows = []
    for i in range(n):
        u = i / (n - 1.0)
        if u >= photosphere:
            a, c = 255, core
        else:
            v = u / photosphere
            a = 255 * (v ** 3.2) * 0.55
            c = np.array(glow) * (0.6 + 0.4 * v)
        rows.append([int(round(c[0] * 255)), int(round(c[1] * 255)), int(round(c[2] * 255)), int(round(a))])
    return np.array(rows, dtype=np.uint8).reshape(1, n, 4)


def _tile_noise(n, base_period, octaves=5, seed=0):
    return N.fbm2_tile(n, base_period, octaves=octaves, seed=seed)


def surface_tile(kind, n=1024):
    pass
    if kind == "Dust":
        v = 0.5 + 0.30 * (_tile_noise(n, 48, 5, seed=1) - 0.5) + 0.12 * (_tile_noise(n, 192, 2, seed=2) - 0.5)
    elif kind == "Snow":
        v = 0.5 + 0.10 * (_tile_noise(n, 96, 3, seed=1) - 0.5) + 0.05 * (_tile_noise(n, 256, 2, seed=2) - 0.5)
    elif kind == "Ripples":
        t = (np.arange(n) + 0.5) / n
        Xg, Yg = np.meshgrid(t, t)
        warp = _tile_noise(n, 6, 3, seed=3) - 0.5
        v = 0.5 + 0.11 * np.sin(2 * math.pi * (Yg * 26 + 0.35 * warp)) + 0.08 * (_tile_noise(n, 64, 4, seed=4) - 0.5)
    elif kind == "Ice":
        f1, f2, _ = N.worley2_tile(n, 14, seed=5)
        edge = np.clip((f2 - f1) * 14.0, 0.0, 1.0)
        v = 0.5 + 0.16 * (edge - 0.6) + 0.10 * (_tile_noise(n, 40, 4, seed=6) - 0.5)
    elif kind == "Gravel":
        f1, _, ids = N.worley2_tile(n, 60, seed=7, jitter=1.0)
        v = 0.5 + 0.10 * (_tile_noise(n, 32, 4, seed=8) - 0.5) + 0.09 * np.clip(0.16 - f1, 0.0, None) * 6.0
    elif kind == "Pebbles":
        f1, _, ids = N.worley2_tile(n, 22, seed=9)
        v = 0.5 + 0.20 * np.clip(0.5 - f1, 0.0, 0.5) + 0.06 * ((ids % 7) / 7.0 - 0.5) + 0.06 * (_tile_noise(n, 80, 3, seed=10) - 0.5)
    elif kind == "Basalt":
        f1, f2, ids = N.worley2_tile(n, 9, seed=11)
        edge = np.clip((f2 - f1) * 10.0, 0.0, 1.0)
        v = 0.5 - 0.12 * edge + 0.07 * ((ids % 5) / 5.0 - 0.5) + 0.08 * (_tile_noise(n, 50, 4, seed=12) - 0.5)
    else:
        v = np.full((n, n), 0.5)
    g = np.clip(138.0 / 255.0 + (v - v.mean()) * 1.0, 0.0, 1.0)
    g8 = (g * 255.0 + 0.5).astype(np.uint8)
    return np.dstack([g8, g8, g8, np.full_like(g8, 255)])
