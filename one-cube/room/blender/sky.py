"""Sunset sky as an equirectangular HDR, matched to the sun in light.py.

Blender mapping: u = atan2(y, -x) / 2pi + .5, so the centre column looks out of the window.
Usage: python sky.py OUTDIR
"""
import sys, math
import numpy as np

SUN_EL, SUN_AZ = math.radians(18.5), math.radians(17)
TO_SUN = np.array([-math.cos(SUN_EL) * math.cos(SUN_AZ), -math.cos(SUN_EL) * math.sin(SUN_AZ), math.sin(SUN_EL)])


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mixc(a, b, t):
    return np.asarray(a) * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def clear(d):
    """Cloudless colour for unit directions, linear, sunlit wall is about 1."""
    h = np.clip(d[..., 2], -1, 1)
    c = np.clip((d * TO_SUN).sum(-1), -1, 1)
    flat = d[..., :2] / np.maximum(np.linalg.norm(d[..., :2], axis=-1, keepdims=True), 1e-6)
    az = np.clip((flat * TO_SUN[:2] / np.linalg.norm(TO_SUN[:2])).sum(-1), -1, 1) * .5 + .5
    zen = np.array([.13, .235, .43]); mid = mixc([.24, .34, .50], [.56, .47, .44], az ** 2)
    hor = mixc([.66, .43, .40], [2.15, .92, .33], az ** 2.2)
    e = np.clip(h, 0, 1)
    col = mixc(zen, zen, e) + 0
    col = mid * (1 - ss(.22, .85, e))[..., None] + zen * ss(.22, .85, e)[..., None]
    col = hor * np.exp(-e / .115)[..., None] + col * (1 - np.exp(-e / .115))[..., None]
    ang = np.arccos(c)
    col = col + np.array([5.6, 2.45, .72]) * np.exp(-(ang / .11))[..., None] + np.array([1.10, .45, .13]) * np.exp(-(ang / .42))[..., None]
    return col


def haze(d):
    """What distant buildings dissolve into: the sky just above the horizon."""
    q = d.copy(); q[..., 2] = .035
    q /= np.linalg.norm(q, axis=-1, keepdims=True)
    return clear(q) * .86


def fbm(n, seed, beta=1.75, sx=1, sy=1):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((n, n)))
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * sy, np.fft.fftfreq(n) * sx, indexing='ij')
    k = np.sqrt(fx ** 2 + fy ** 2); k[0, 0] = 1
    a = np.real(np.fft.ifft2(f / k ** beta))
    return (a - a.mean()) / a.std()


def samp(a, x, y):
    n = a.shape[0]
    x, y = x * n, y * n
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - i, y - j
    g = lambda p, q: a[q % n, p % n]
    return g(i, j) * (1 - fx) * (1 - fy) + g(i + 1, j) * fx * (1 - fy) + g(i, j + 1) * (1 - fx) * fy + g(i + 1, j + 1) * fx * fy


def panorama(w=4096):
    h = w // 2
    v, u = np.mgrid[0:h, 0:w]
    a = ((u + .5) / w - .5) * 2 * math.pi
    e = (.5 - (v + .5) / h) * math.pi
    d = np.stack([-np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], -1)
    col = clear(d)
    # Two cloud decks on planes overhead, thinned toward the zenith, lit from the sun side
    z = np.maximum(d[..., 2], 0)
    c = np.clip((d * TO_SUN).sum(-1), -1, 1)
    glow = np.exp(-np.arccos(c) / .55)
    for seed, base, scale, thr, op, stretch in ((3, .075, .036, .42, .80, 2.6), (11, .035, .013, .30, .62, 5.0)):
        n1, n2 = fbm(1024, seed, 1.72, 1, stretch), fbm(1024, seed + 1, 1.35)
        px, py = d[..., 0] / (z + base), d[..., 1] / (z + base)
        # Bands lie across the view, as they do near a horizon
        dens = lambda ox, oy: samp(n1, px * scale + ox + .31, py * scale + oy + .12) + .26 * samp(n2, px * scale * 3.1 + ox, py * scale * 3.1 + oy)
        t0 = dens(0, 0)
        t1 = dens(-.0055 * TO_SUN[0] * -1, .0055 * TO_SUN[1])
        cov = ss(thr, thr + 1.25, t0) * op * ss(.012, .10, z) * (1 - .55 * ss(.45, .95, z))
        thick = ss(thr + .5, thr + 2.1, t0)
        rim = np.clip((t0 - t1) * 2.2 + .45, 0, 1.25)
        lit = np.array([2.1, .84, .36]) * (.40 + 1.5 * glow)[..., None] * rim[..., None]
        body = mixc([.46, .33, .39], [.80, .40, .29], glow)
        cc = body * (1 - .42 * thick)[..., None] + lit * (.80 - .50 * thick)[..., None]
        col = col * (1 - cov)[..., None] + cc * cov[..., None]
    # Ground haze below the horizon
    g = ss(0, -.05, d[..., 2])
    col = col * (1 - g)[..., None] + (haze(d) * .55) * g[..., None]
    return col


def save_hdr(path, a):
    """Uncompressed Radiance RGBE."""
    a = np.maximum(a, 0).astype(np.float32)
    m = a.max(-1); e = np.zeros(m.shape, int); ok = m > 1e-32
    e[ok] = np.floor(np.log2(m[ok])).astype(int) + 1
    s = np.where(ok, 256.0 / np.exp2(e.astype(float)), 0)
    o = np.zeros((*m.shape, 4), np.uint8)
    o[..., :3] = np.clip(a * s[..., None], 0, 255); o[..., 3] = np.where(ok, e + 128, 0)
    with open(path, 'wb') as f:
        f.write(f'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {a.shape[0]} +X {a.shape[1]}\n'.encode()); f.write(o.tobytes())


def tonemap(a, ex=1.0):
    a = a * ex
    return np.clip((a * (2.51 * a + .03)) / (a * (2.43 * a + .59) + .14), 0, 1) ** (1 / 2.2)


if __name__ == '__main__':
    from PIL import Image
    out = sys.argv[1]
    p = panorama()
    save_hdr(out + '/sky.hdr', p[::2, ::2])
    np.save(out + '/sky.npy', p.astype(np.float16))
    Image.fromarray((tonemap(p, .62) * 255).astype('uint8')).save(out + '/sky.png')
