pass
import math

import numpy as np
from PIL import Image

from . import noise as N

TAU = 2.0 * math.pi


class Disc:
    pass

    def __init__(self, n):
        self.n = n
        t = (np.arange(n) + 0.5) / n * 2.0 - 1.0
        x, y = np.meshgrid(t, -t)
        self.x, self.y = x, y
        self.r = np.hypot(x, y)
        self.z = np.sqrt(np.clip(1.0 - self.r * self.r, 0.0, 1.0))
        self.sx = x
        self.sy = -self.z
        self.sz = np.clip(y, -1.0, 1.0)
        self.ang = np.arctan2(y, x)
        self.lat = np.arcsin(self.sz)
        self.lon = np.arctan2(self.sy, x)
        self.inside = self.r <= 1.0

    @property
    def colat(self):
        pass
        return 90.0 - np.degrees(self.lat)

    def ring_weight(self, sigma_deg):
        pass
        return np.exp(-(((1.0 - self.r) * 90.0 / sigma_deg) ** 2))

    def lookup_ring(self, values, blur=1.0):
        pass
        values = np.asarray(values, dtype=np.float64)
        if blur > 0:
            k = int(max(1, round(blur)))
            ker = np.hanning(2 * k + 1)
            ker /= ker.sum()
            values = np.convolve(np.concatenate([values[-k:], values, values[:k]]), ker, mode="same")[k:k + len(values)]
        pos = (self.ang % TAU) / TAU * len(values)
        i0 = np.floor(pos).astype(np.int64) % len(values)
        f = pos - np.floor(pos)
        return values[i0] * (1 - f) + values[(i0 + 1) % len(values)] * f


def new_image(d):
    return np.zeros((d.n, d.n, 3), dtype=np.float64)


def blend(img, color, amount):
    pass
    a = amount[..., None] if amount.ndim == 2 else amount
    color = np.asarray(color, dtype=np.float64)
    return img * (1.0 - a) + color * a


def scale_rgb(img, factor):
    f = factor[..., None] if np.ndim(factor) == 2 else factor
    return img * f


def to_rgba(img, d, alpha=None):
    pass
    rgb = np.clip(img, 0.0, 1.0).copy()
    out = ~d.inside
    if out.any():
        rgb[out] = 0.0
    if alpha is None:
        a = np.full((d.n, d.n), 255, dtype=np.uint8)
    else:
        a = np.where(d.inside, np.clip(alpha, 0.0, 1.0) * 255.0 + 0.5, 0.0).astype(np.uint8)
    return np.dstack([(rgb * 255.0 + 0.5).astype(np.uint8), a])


def save_png(rgba, path):
    Image.fromarray(rgba).save(path, optimize=True)


def sphere_point(lat, lon):
    pass
    cl = math.cos(lat)
    return np.array([cl * math.cos(lon), cl * math.sin(lon), math.sin(lat)])


def great_circle_band(d, normal, half_width_deg, soft_deg=0.25):
    pass
    s = d.sx * normal[0] + d.sy * normal[1] + d.sz * normal[2]
    dist = np.degrees(np.arcsin(np.clip(np.abs(s), 0, 1)))
    return 1.0 - N.smoothstep(half_width_deg - soft_deg, half_width_deg + soft_deg, dist)


def angular_distance(d, C):
    pass
    dot = d.sx * C[0] + d.sy * C[1] + d.sz * C[2]
    return np.degrees(np.arccos(np.clip(dot, -1.0, 1.0)))


def limbc_point(ang_rad):
    pass
    return np.array([math.cos(ang_rad), 0.0, math.sin(ang_rad)])


def _window(d, C, ext):
    pass
    n = d.n
    cy = float(C[2])
    t = (np.arange(n) + 0.5) / n * 2.0 - 1.0
    xs = np.nonzero(np.abs(t - C[0]) <= ext)[0]
    ys = np.nonzero(np.abs(t + cy) <= ext)[0]
    if xs.size == 0 or ys.size == 0:
        return None
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    X = t[x0:x1][None, :]
    Y = -t[y0:y1][:, None]
    return y0, y1, x0, x1, X, Y


def paint_craters(img, d, rng, count, rho_min, rho_max, floor=0.72, rim=1.18, ejecta=1.0,
                  fresh=0.18, rays=0.0, tint=None, lat_range=(-1.0, 1.0), min_sep_lat=None):
    pass
    for _ in range(count):
        u = rng.random()
        rho = rho_min / (1.0 - u * (1.0 - rho_min / rho_max))
        rho = min(rho, rho_max)
        zc = rng.uniform(lat_range[0], lat_range[1])
        lat = math.asin(max(-1.0, min(1.0, zc)))
        lon = rng.uniform(0.0, TAU)
        C = sphere_point(lat, lon)
        is_fresh = rng.random() < fresh
        ext = math.sin(math.radians(min(rho, 90.0))) * (5.5 if (is_fresh and rays > 0) else 2.3)
        if math.hypot(C[0], C[2]) > 0.80 - math.sin(math.radians(rho)) * 1.1:
            continue
        w = _window(d, C, ext)
        if w is None:
            continue
        y0, y1, x0, x1, X, Y = w
        sub = img[y0:y1, x0:x1]
        Xf, Yf = np.broadcast_to(X, sub.shape[:2]), np.broadcast_to(Y, sub.shape[:2])
        depth = np.sqrt(np.clip(1.0 - Xf * Xf - Yf * Yf, 0.0, 1.0))
        Sx, Sy, Sz = Xf, -depth, Yf
        inside = (Xf * Xf + Yf * Yf) <= 1.0
        dot = Sx * C[0] + Sy * C[1] + Sz * C[2]
        alpha = np.degrees(np.arccos(np.clip(dot, -1.0, 1.0)))
        q = alpha / rho
        dep = 1.0 - 0.45 * (rho / rho_max) ** 0.3
        a_floor = (1.0 - N.smoothstep(0.50, 0.78, q)) * 0.50 * dep
        a_wall = np.exp(-((q - 0.86) / 0.09) ** 2) * 0.20
        a_rim = np.exp(-((q - 1.03) / 0.11) ** 2) * 0.42
        a_peak = (1.0 - N.smoothstep(0.05, 0.16, q)) * N.smoothstep(0.28, 0.45, rho / rho_max) * 0.35
        a_ej = (1.0 - N.smoothstep(1.0, 1.9, q)) * (0.22 if is_fresh else 0.07)
        m = inside & (q < 2.2)
        if rays > 0 and is_fresh:
            K = np.array([0.0, 0.0, 1.0]) if abs(C[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            e1 = np.cross(K, C)
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(C, e1)
            beta = np.arctan2(Sx * e2[0] + Sy * e2[1] + Sz * e2[2], Sx * e1[0] + Sy * e1[1] + Sz * e1[2])
            prof = rng.random(72)
            prof = np.convolve(np.r_[prof[-2:], prof, prof[:2]], [0.25, 0.5, 0.25], mode="same")[2:74]
            ray = np.interp((beta % TAU) / TAU, (np.arange(72) + 0.5) / 72, prof)
            ray = np.clip((ray - 0.35) * 2.6, 0.0, 1.0) ** 2
            a_ray = ray * np.exp(-np.clip(q - 1.0, 0, None) / 2.6) * N.smoothstep(1.02, 1.25, q) * rays
            a_ej = a_ej + a_ray
        factor = 1.0 - a_floor * 0.55 + a_wall + a_rim * (rim - 1.0) * 1.6 + a_peak + a_ej * (ejecta - 1.0 + 0.12)
        if tint is not None:
            tint = np.asarray(tint)
            k = np.clip(0.35 * (a_ej + a_rim + a_floor), 0.0, 1.0)[..., None]
            sub[m] = sub[m] * factor[m][..., None] * (1.0 - k[m]) + tint * k[m] * factor[m][..., None]
        else:
            sub[m] = sub[m] * factor[m][..., None]
        img[y0:y1, x0:x1] = sub


def paint_lut_craters(img, d, thetas_deg, rhos_deg, depths, dark=0.70, bright=1.22, tint=None, min_rho=None):
    pass
    n = d.n
    min_rho = min_rho if min_rho is not None else 0.16 / n * 57.3 * 2.0
    field = np.zeros((n, n))
    tfield = np.zeros((n, n))
    for th, rho, dep in zip(thetas_deg, rhos_deg, depths, strict=False):
        if rho < min_rho or dep <= 0.0:
            continue
        C = limbc_point(math.radians(th))
        ext = math.sin(math.radians(min(rho, 60.0))) * 1.5 + 1.5 / n
        w = _window(d, C, ext)
        if w is None:
            continue
        y0, y1, x0, x1, X, Y = w
        Xf, Yf = np.broadcast_to(X, (y1 - y0, x1 - x0)), np.broadcast_to(Y, (y1 - y0, x1 - x0))
        depth = np.sqrt(np.clip(1.0 - Xf * Xf - Yf * Yf, 0.0, 1.0))
        Sx, Sy, Sz = Xf, -depth, Yf
        inside = (Xf * Xf + Yf * Yf) <= 1.0
        dot = Sx * C[0] + Sy * C[1] + Sz * C[2]
        alpha = np.degrees(np.arccos(np.clip(dot, -1.0, 1.0)))
        q = alpha / rho
        strength = min(1.0, dep / 0.25)
        a_floor = (1.0 - N.smoothstep(0.62, 0.92, q)) * strength
        a_rim = np.exp(-((q - 1.04) / 0.16) ** 2) * strength
        m = inside & (q < 1.6)
        field[y0:y1, x0:x1][m] += a_rim[m] * 0.55 - a_floor[m] * 1.0
        tfield[y0:y1, x0:x1][m] += a_rim[m]
    fac = 1.0 + 0.28 * np.clip(field, -2.2, 1.0)
    img[:] = img * np.clip(fac, dark, bright)[..., None]
    if tint is not None:
        k = np.clip(tfield, 0.0, 1.0)[..., None] * 0.25
        img[:] = img * (1.0 - k) + np.asarray(tint) * k
    return img


def paint_lineae(img, d, rng, count, color, width_deg, strength, family=None, soft=0.35, vary=0.6):
    pass
    color = np.asarray(color, dtype=np.float64)
    axis = None if family is None else sphere_point(math.radians(family[0]), math.radians(family[1]))
    for i in range(count):
        if axis is None:
            v = rng.normal(size=3)
            v /= np.linalg.norm(v)
        else:
            ang = rng.uniform(0.0, TAU)
            K = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            e1 = np.cross(K, axis)
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(axis, e1)
            v = np.cos(ang) * e1 + np.sin(ang) * e2
        w = width_deg * (1.0 - vary * 0.5 + vary * rng.random())
        band = great_circle_band(d, v, w, soft_deg=w * 0.5 + 0.05)
        gate = N.smoothstep(0.30, 0.55, N.fbm3(d.sx * 3.1 + i, d.sy * 3.1, d.sz * 3.1, octaves=3,
                                              seed=int(rng.integers(1 << 30))))
        a = band * gate * strength
        img[:] = img * (1.0 - a[..., None]) + color * a[..., None]


def paint_cap(img, d, color, lat_deg, soft_deg, noise_deg=4.0, seed=1, both=True):
    pass
    lat_p = np.degrees(d.lat) + noise_deg * (N.fbm3(d.sx * 4.0, d.sy * 4.0, d.sz * 4.0, octaves=4, seed=seed) - 0.5) * 2.0
    a = N.smoothstep(lat_deg - soft_deg, lat_deg + soft_deg, lat_p)
    if both:
        a = np.maximum(a, N.smoothstep(lat_deg - soft_deg, lat_deg + soft_deg, -lat_p))
    return blend(img, np.asarray(color), a)


def paint_ring_layer(img, d, ring_values, color, sigma_deg, strength=1.0, blur=14.0, mask_inside=None):
    pass
    f = d.lookup_ring(ring_values, blur=blur) * d.ring_weight(sigma_deg) * strength
    if mask_inside is not None:
        f = f * mask_inside
    return blend(img, np.asarray(color, dtype=np.float64), np.clip(f, 0.0, 1.0))


def apply_ring_shading(img, d, height_norm, sigma_deg, light=1.16, dark=0.86, blur=0.8):
    pass
    hn = d.lookup_ring(height_norm, blur=blur) * d.ring_weight(sigma_deg)
    return img * (1.0 + (light - 1.0) * hn - (1.0 - dark) * (1.0 - hn) * 0.55)[..., None]


def vignette(img, d, amount=0.0, start=0.55):
    pass
    if amount <= 0:
        return img
    f = 1.0 + amount * (1.0 - N.smoothstep(0.0, 0.97, d.r / 1.0))
    return img * f[..., None]
