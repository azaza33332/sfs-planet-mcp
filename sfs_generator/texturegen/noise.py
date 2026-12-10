pass

import numpy as np

U64 = np.uint64


def _hash3(ix, iy, iz, seed):
    pass
    h = (ix.astype(U64) * U64(73856093)) ^ (iy.astype(U64) * U64(19349663)) ^ (iz.astype(U64) * U64(83492791))
    h ^= U64((int(seed) * 0x9E3779B1) & 0xFFFFFFFFFFFFFFFF)
    h ^= h >> U64(13)
    h *= U64(0x5BD1E9955BD1E995)
    h ^= h >> U64(15)
    return (h & U64(0xFFFFFF)).astype(np.float64) * (1.0 / 16777216.0)


def _hash2(ix, iy, seed):
    h = (ix.astype(U64) * U64(73856093)) ^ (iy.astype(U64) * U64(19349663))
    h ^= U64((int(seed) * 0x9E3779B1) & 0xFFFFFFFFFFFFFFFF)
    h ^= h >> U64(13)
    h *= U64(0x5BD1E9955BD1E995)
    h ^= h >> U64(15)
    return (h & U64(0xFFFFFF)).astype(np.float64) * (1.0 / 16777216.0)


def _fade(t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def vnoise3(x, y, z, seed=0):
    pass
    xf, yf, zf = np.floor(x), np.floor(y), np.floor(z)
    tx, ty, tz = x - xf, y - yf, z - zf
    xi, yi, zi = xf.astype(np.int64), yf.astype(np.int64), zf.astype(np.int64)
    u, v, w = _fade(tx), _fade(ty), _fade(tz)
    c000 = _hash3(xi, yi, zi, seed)
    c100 = _hash3(xi + 1, yi, zi, seed)
    c010 = _hash3(xi, yi + 1, zi, seed)
    c110 = _hash3(xi + 1, yi + 1, zi, seed)
    c001 = _hash3(xi, yi, zi + 1, seed)
    c101 = _hash3(xi + 1, yi, zi + 1, seed)
    c011 = _hash3(xi, yi + 1, zi + 1, seed)
    c111 = _hash3(xi + 1, yi + 1, zi + 1, seed)
    x00 = c000 + (c100 - c000) * u
    x10 = c010 + (c110 - c010) * u
    x01 = c001 + (c101 - c001) * u
    x11 = c011 + (c111 - c011) * u
    y0 = x00 + (x10 - x00) * v
    y1 = x01 + (x11 - x01) * v
    return y0 + (y1 - y0) * w


def fbm3(x, y, z, octaves=5, lacunarity=2.03, gain=0.5, seed=0):
    pass
    total = np.zeros_like(x, dtype=np.float64)
    amp, norm, f = 1.0, 0.0, 1.0
    for o in range(octaves):
        total += amp * vnoise3(x * f + o * 17.31, y * f + o * 9.17, z * f + o * 5.73, seed + o * 101)
        norm += amp
        amp *= gain
        f *= lacunarity
    return total / norm


def ridged3(x, y, z, octaves=4, lacunarity=2.07, gain=0.5, seed=0):
    pass
    total = np.zeros_like(x, dtype=np.float64)
    amp, norm, f = 1.0, 0.0, 1.0
    for o in range(octaves):
        n = 1.0 - np.abs(vnoise3(x * f + o * 13.7, y * f + o * 7.9, z * f + o * 3.1, seed + o * 57) * 2.0 - 1.0)
        total += amp * n * n
        norm += amp
        amp *= gain
        f *= lacunarity
    return total / norm


def fbm1(theta, freq, octaves=4, seed=0):
    pass
    return fbm3(np.cos(theta) * freq, np.sin(theta) * freq, np.full_like(theta, 0.37) * freq, octaves=octaves, seed=seed)


def vnoise2_tile(x, y, period, seed=0):
    pass
    xf, yf = np.floor(x), np.floor(y)
    tx, ty = x - xf, y - yf
    xi, yi = xf.astype(np.int64) % int(period), yf.astype(np.int64) % int(period)
    xp, yp = (xi + 1) % int(period), (yi + 1) % int(period)
    u, v = _fade(tx), _fade(ty)
    a = _hash2(xi, yi, seed)
    b = _hash2(xp, yi, seed)
    c = _hash2(xi, yp, seed)
    d = _hash2(xp, yp, seed)
    return (a + (b - a) * u) + ((c + (d - c) * u) - (a + (b - a) * u)) * v


def fbm2_tile(n, base_period, octaves=5, lacunarity=2, gain=0.5, seed=0):
    pass
    t = (np.arange(n) + 0.5) / n
    X, Y = np.meshgrid(t, t)
    total = np.zeros((n, n))
    amp, norm, p = 1.0, 0.0, int(base_period)
    for o in range(octaves):
        total += amp * vnoise2_tile(X * p, Y * p, p, seed + o * 31)
        norm += amp
        amp *= gain
        p *= int(lacunarity)
    return total / norm


def worley2_tile(n, cells, seed=0, jitter=0.85):
    pass
    t = (np.arange(n) + 0.5) / n
    X, Y = np.meshgrid(t, t)
    X, Y = X * cells, Y * cells
    cx, cy = np.floor(X), np.floor(Y)
    best = np.full((n, n), 1e9)
    second = np.full((n, n), 1e9)
    ids = np.zeros((n, n), dtype=np.int64)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            gx, gy = cx + dx, cy + dy
            wx = gx + jitter * _hash2(gx.astype(np.int64) % cells, gy.astype(np.int64) % cells, seed)
            wy = gy + jitter * _hash2(gx.astype(np.int64) % cells, gy.astype(np.int64) % cells, seed + 7)
            d = np.hypot(X - wx, Y - wy)
            closer = d < best
            second = np.where(closer, best, np.minimum(second, d))
            ids = np.where(closer, (gy.astype(np.int64) % cells) * cells + gx.astype(np.int64) % cells, ids)
            best = np.where(closer, d, best)
    return best, second, ids


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def palette(t, stops):
    pass
    pos = np.array([s[0] for s in stops], dtype=np.float64)
    cols = np.array([s[1] for s in stops], dtype=np.float64)
    out = np.empty(t.shape + (3,))
    for c in range(3):
        out[..., c] = np.interp(np.clip(t, pos[0], pos[-1]), pos, cols[:, c])
    return out
