pass
import math

import numpy as np

from . import noise as N

TAU = 2.0 * math.pi


def _window(d, C, ext):
    n = d.n
    cy = float(C[2])
    t = (np.arange(n) + 0.5) / n * 2.0 - 1.0
    xs = np.nonzero(np.abs(t - C[0]) <= ext)[0]
    ys = np.nonzero(np.abs(t - cy) <= ext)[0]
    if xs.size == 0 or ys.size == 0:
        return None
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    return y0, y1, x0, x1, t[x0:x1][None, :], -t[y0:y1][:, None]


def _blur(a):
    p = np.pad(a, 1, mode="edge")
    k = np.array([1.0, 2.0, 1.0], dtype=np.float32) / 4.0
    b = p[:-2, :] * k[0] + p[1:-1, :] * k[1] + p[2:, :] * k[2]
    return b[:, :-2] * k[0] + b[:, 1:-1] * k[1] + b[:, 2:] * k[2]


def _smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a + 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _sphere_point(lat, lon):
    cl = math.cos(lat)
    return np.array([cl * math.cos(lon), cl * math.sin(lon), math.sin(lat)])


def build_crater_field(d, rng, big=(6, 13), small=120, rho_min=1.6, rho_max=8.2,
                       flat=0.50, depth=0.62, rim_h=0.26, ss=2):
    pass
    n2 = d.n * ss
    height = np.zeros((n2, n2), dtype=np.float32)
    t = (np.arange(n2) + 0.5) / n2 * 2.0 - 1.0

    items = []
    for _ in range(int(round(rng.integers(big[0], big[1])))):
        items.append((rho_min + (rho_max - rho_min) * rng.random() ** 1.6, 1.0))
    for _ in range(int(round(rng.uniform(0.8, 1.2) * small))):
        u = rng.random()
        items.append((0.45 + 1.95 * u ** 1.7, 0.50))

    for rho, gain in items:
        lat = math.asin(rng.uniform(-1.0, 1.0))
        lon = rng.uniform(-math.pi, 0.0)
        C = _sphere_point(lat, lon)
        if math.hypot(C[0], C[2]) > 0.85 - math.sin(math.radians(rho)) * 0.90:
            continue
        ext = math.sin(math.radians(rho)) * 1.7 + 2.0 / n2
        ys = np.nonzero(np.abs(t + float(C[2])) <= ext)[0]
        xs = np.nonzero(np.abs(t - float(C[0])) <= ext)[0]
        if xs.size == 0 or ys.size == 0:
            continue
        y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
        Xf = np.broadcast_to(t[x0:x1][None, :], (y1 - y0, x1 - x0))
        Yf = np.broadcast_to(-t[y0:y1][:, None], (y1 - y0, x1 - x0))
        zf = np.sqrt(np.clip(1.0 - Xf * Xf - Yf * Yf, 0.0, 1.0))
        inside = (Xf * Xf + Yf * Yf) <= 1.0
        dot = Xf * C[0] + (-zf) * C[1] + Yf * C[2]
        alpha = np.degrees(np.arccos(np.clip(dot, -1.0, 1.0)))
        q = alpha / max(rho, 1e-3)
        phi = np.arctan2(Yf - C[2], Xf - C[0]) + rng.uniform(0.0, TAU)
        q = q * (1.0 + 0.06 * (0.6 * np.cos(2.0 * phi) + 0.4 * np.cos(3.0 * phi + 1.7)))

        dep = gain * depth * (rho / 10.0) ** 0.85
        rim = rim_h * gain * (rho / 10.0) ** 0.6
        wall = _smoothstep(q, flat, 1.0)
        prof = -dep * (1.0 - wall)
        prof += rim * np.exp(-((q - 1.02) / 0.24) ** 2)
        if rho > 4.5:
            prof += 0.26 * dep * np.exp(-(q / 0.15) ** 2)
        out = q > 1.0
        prof[out] += 0.10 * dep * np.exp(-(q[out] - 1.0) / 0.45)
        m = inside & (q < 2.2)
        if not m.any():
            continue
        sub = height[y0:y1, x0:x1]
        sub[m] += prof[m]

    if ss > 1:
        height = height.reshape(d.n, ss, d.n, ss).mean(axis=(1, 3))
    return height


def shade_height(img, d, height, light=(-0.62, -0.52, 0.59), relief=17.0,
                 shade_base=0.50, shade_range=0.56, ao=0.85, ao_only_dark=True,
                 spec=0.0):
    pass
    L = np.asarray(light, dtype=np.float64)
    L /= np.linalg.norm(L)
    gy, gx = np.gradient(height)
    hx = -gx * relief
    hy = gy * relief

    zc = np.maximum(d.z, 0.16)
    t1 = np.stack([np.ones_like(d.x), d.x / zc, np.zeros_like(d.x)], -1)
    t2 = np.stack([np.zeros_like(d.x), d.y / zc, np.ones_like(d.x)], -1)
    n0 = np.stack([d.x, -d.z, d.y], -1)
    nrm = n0 + hx[..., None] * t1 + hy[..., None] * t2
    nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6)
    diff = np.clip((nrm * L).sum(-1), 0.0, 1.0)

    if ao_only_dark:
        ao_f = np.clip(1.0 + ao * np.minimum(height, 0.0), 0.25, 1.0)
    else:
        ao_f = np.clip(1.0 + ao * height, 0.30, 1.35)
    shade = shade_base + shade_range * diff
    out = img * (ao_f * shade)[..., None]
    if spec:
        gate = N.fbm3(d.sx * 20.0, d.sy * 20.0, d.sz * 20.0, octaves=3, seed=17)
        gate = np.clip((gate - 0.64) / 0.22, 0.0, 1.0)
        out = out + spec * (diff ** 4.0 * gate)[..., None]
    return out


def paint_craters_relief(img, d, rng, big=(6, 13), small=120, rho_min=1.6, rho_max=8.2,
                         flat=0.50, depth=0.62, rim_h=0.26, ss=2,
                         light=(-0.62, -0.52, 0.59), relief=17.0,
                         shade_base=0.50, shade_range=0.56, ao=0.85, blur=2, spec=0.0):
    pass
    h = build_crater_field(d, rng, big, small, rho_min, rho_max, flat, depth, rim_h, ss)
    for _ in range(blur):
        h = _blur(h)
    return shade_height(img, d, h, light, relief, shade_base, shade_range, ao, spec=spec)
