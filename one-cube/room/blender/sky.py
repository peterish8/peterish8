"""Sunset sky as an equirectangular picture, matched to the sun in light.py.

sky.npy is what the page shows: u = atan2(y, -x) / 2pi + .5, so its centre column looks out of the window.
sky.hdr lights the room and sky4k.hdr lights the street; both are turned to suit Blender.
Usage: python sky.py OUTDIR
"""
import sys, math
import numpy as np

SUN_EL, SUN_AZ = math.radians(18.5), math.radians(17)
ROOM = .628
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
    e = np.clip(h, 0, 1)
    # Four bands, as a long path through dusty air sorts them: apricot, cream, pale blue-green, blue
    zen = np.array([.085, .190, .41]); high = mixc([.17, .29, .50], [.31, .40, .55], az ** 2)
    mid = mixc([.60, .48, .49], [1.15, .76, .47], az ** 2.2)
    hor = mixc([1.30, .60, .27], [2.45, .98, .27], az ** 2.4)
    col = mixc(high, zen, ss(.30, .95, e))
    col = mixc(mid, col, 1 - np.exp(-(e / .27) ** 1.35))
    col = mixc(hor, col, 1 - np.exp(-(e / .115) ** 1.15))
    # Glare round the sun: a tight core inside a wide veil of forward scattering
    ang = np.arccos(c)
    col = col + np.array([9.0, 5.2, 2.2]) * np.exp(-(ang / .045) ** 1.3)[..., None]
    col = col + np.array([2.7, 1.40, .54]) * np.exp(-(ang / .12))[..., None] + np.array([.56, .27, .10]) * np.exp(-(ang / .38))[..., None]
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
    return ((a - a.mean()) / a.std()).astype(np.float32)


def samp(a, x, y):
    n = a.shape[0]
    x, y = x * n, y * n
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - i, y - j
    g = lambda p, q: a[q % n, p % n]
    return g(i, j) * (1 - fx) * (1 - fy) + g(i + 1, j) * fx * (1 - fy) + g(i, j + 1) * (1 - fx) * fy + g(i + 1, j + 1) * fx * fy


def hg(c, g):
    """Henyey-Greenstein, scaled so that isotropic scattering is 1."""
    return (1 - g * g) / (1 + g * g - 2 * g * c) ** 1.5


def shade(col, d, tau, deep, ang):
    """Blend one cloud deck over the sky. tau is thickness along the view, deep the thickness towards the sun."""
    c = np.cos(ang)
    T = np.exp(-tau)[..., None]
    # Light that comes straight through thin edges, plus light that has bounced about inside
    warm = np.array([1.60, .74, .31])
    beam = (.16 * hg(c, .80) + .30 * hg(c, .25)) * np.exp(-.55 * deep)
    soft = .20 * np.exp(-.10 * deep)
    amb = mixc([.32, .26, .35], [.64, .42, .36], np.exp(-ang / .7))
    src = warm * np.minimum(beam + soft, 3.4)[..., None] + amb * (.55 + .45 * np.exp(-.35 * deep))[..., None]
    return col * T + src * (1 - T)


def panorama(w=4096, step=128):
    """Rows are worked out a band at a time, which keeps memory small."""
    N = [fbm(2048, 3, 1.55), fbm(1024, 4, 1.9), fbm(2048, 5, 1.15, .16, 1), fbm(1024, 21, 1.85), fbm(2048, 22, 1.05), fbm(2048, 31, 1.50, .19, 1.0), fbm(2048, 32, 1.25, .5, 1)]
    col = np.concatenate([band(w, y, min(y + step, w // 2), N) for y in range(0, w // 2, step)])
    # A breath of grain, so that eight-bit steps never line up into bands
    return col * (1 + np.random.default_rng(9).normal(0, .006, col.shape[:2]))[..., None].astype(np.float32)


def band(w, y0, y1, noise):
    h = w // 2
    n1, n2, n3, m1, m2, b1, b2 = noise
    v, u = np.mgrid[y0:y1, 0:w]
    a = ((u + .5) / w - .5) * 2 * math.pi
    e = (.5 - (v + .5) / h) * math.pi
    d = np.stack([-np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], -1)
    col = clear(d)
    z = np.maximum(d[..., 2], 0)
    ang = np.arccos(np.clip((d * TO_SUN).sum(-1), -1, 1))
    sun = TO_SUN[:2] / np.linalg.norm(TO_SUN[:2])

    # Ice cloud: long fibres combed by the wind, bent by slower swirls
    px, py = d[..., 0] / (z + .10), d[..., 1] / (z + .10)
    ca, sa = math.cos(.62), math.sin(.62)
    qx, qy = px * ca - py * sa, px * sa + py * ca
    wx, wy = .055 * samp(n2, px * .020, py * .020), .055 * samp(n2, px * .020 + .5, py * .020 + .3)
    fib = lambda ox, oy: samp(n3, (qx + ox) * .021 + wx + .1, (qy + oy) * .055 + wy * 2.4)
    veil = samp(n1, qx * .013 + wx * .6 + .37, qy * .030 + wy + .62)
    body = ss(.05, 1.9, veil + .30 * fib(0, 0))
    tau = 1.05 * body * (.35 + .65 * ss(-1.2, 1.6, fib(0, 0))) * ss(.015, .13, z) * (1 - .35 * ss(.6, 1, z))
    col = shade(col, d, tau, tau * .8, ang)

    # Mackerel cloud: small cells in loose flocks, brighter where the sun gets in from the side
    px, py = d[..., 0] / (z + .055), d[..., 1] / (z + .055)
    def cells(ox, oy):
        x, y = px + ox, py + oy
        rip = np.sin((x * .92 + y * .39) * 5.4 + 5.0 * samp(m1, x * .010 + .2, y * .010))
        return samp(m1, x * .017 + .06, y * .024 + .41) * 1.0 + .34 * samp(m2, x * .030, y * .042) + .20 * rip
    k = [cells(-j * .14 * sun[0] * -1 * -1, j * .14 * sun[1]) for j in range(3)]
    dens = [np.maximum(q - .62, 0) for q in k]
    tau = 1.9 * dens[0] * ss(.035, .16, z) * (1 - .5 * ss(.5, .95, z))
    col = shade(col, d, tau, 1.5 * dens[1] + 1.2 * dens[2] + .4 * dens[0], ang)

    # Low bars far off, seen edge on: flat bases, ragged lit tops
    el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1))); A = a / (2 * math.pi)
    def bars(de, da=0, fine=.42):
        E_ = el + de
        lump = samp(b1, (A + da) * 1.0 + .63, E_ / 62 + .2) + fine * samp(b2, (A + da) * 3.0 + .5, E_ / 30)
        env = np.exp(-((E_ - 6.8) / 3.2) ** 2) * 1.02 + np.exp(-((E_ - 13.2) / 2.0) ** 2) * .72
        return np.maximum(lump * .78 + env * 1.35 - 1.42 + .30 * np.exp(-((a - .46) / .34) ** 2) - .9 * np.exp(-(ang / .15) ** 2), 0)
    s0 = bars(0); up = .9 * bars(.35, 0, .30) + .7 * bars(.9, 0, .14) + .4 * bars(1.6, 0, .05)
    away = (a + SUN_AZ) / (2 * math.pi)
    side = bars(.2, -.004 * np.tanh(away * 40), .25)
    tau = 2.3 * s0 * ss(.8, 3.2, el)
    col = shade(col, d, tau, 1.7 * up + 1.1 * side, ang)
    # Dust near the horizon veils whatever lies far away
    f = np.exp(-np.maximum(el, 0) / 2.6) * .72
    q = d.copy(); q[..., 2] = np.maximum(q[..., 2], .02); q /= np.linalg.norm(q, axis=-1, keepdims=True)
    col = mixc(col, clear(q), f * (el > -1))
    # Ground haze below the horizon
    g = ss(0, -.05, d[..., 2])
    col = col * (1 - g)[..., None] + (haze(d) * .55) * g[..., None]
    return col.astype(np.float32)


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
    # What the room is lit by. Blender puts +x in the middle column of an environment picture, so the sky is turned
    # half way round for it; and it is dimmed so that the window lets in as much light as the exposure was set for
    turned = np.roll(p, p.shape[1] // 2, 1)
    save_hdr(out + '/sky.hdr', ROOM * turned.reshape(p.shape[0] // 2, 2, p.shape[1] // 2, 2, 3).mean((1, 3)))
    # What the street outside is lit by, full strength
    save_hdr(out + '/sky4k.hdr', turned)
    np.save(out + '/sky.npy', p.astype(np.float16))
    Image.fromarray((tonemap(p, .62) * 255).astype('uint8')).save(out + '/sky.png')
