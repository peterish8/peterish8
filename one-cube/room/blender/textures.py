"""Tileable PBR textures, made from filtered noise with numpy.

Every texture is original. Noise is filtered in the Fourier domain, so each tile
wraps without a seam. Each set is <name>_c (sRGB colour) and <name>_n (tangent
normal in RG, OpenGL convention, roughness in B).
Run: python textures.py OUTDIR
"""
import sys, os
import numpy as np
from PIL import Image

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
R = np.random.default_rng(8)


def noise(n, su, sv, seed=None, m=None):
    """Gaussian-filtered noise. su, sv are feature sizes in pixels along x and y."""
    m = m or n
    r = R if seed is None else np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((m, n)))
    fy = np.fft.fftfreq(m)[:, None]
    fx = np.fft.rfftfreq(n)[None]
    a = np.fft.irfft2(f * np.exp(-2 * np.pi ** 2 * ((fx * su) ** 2 + (fy * sv) ** 2)), s=(m, n))
    return (a - a.mean()) / a.std()


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(t, stops):
    t = np.clip(t, 0, 1)
    xs = [s[0] for s in stops]
    return np.stack([np.interp(t, xs, [s[1][k] for s in stops]) for k in range(3)], -1)


def hexc(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def save(name, col, height, rough, strength, q=88):
    """height is in pixels of relief."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * .5 * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * .5 * strength
    l = np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.stack([-dx / l * .5 + .5, dy / l * .5 + .5, np.clip(rough, 0, 1)], -1)
    for suffix, a, quality in (('c', col, q), ('n', nrm, 90)):
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('uint8'))
        im.save(f'{out}/{name}_{suffix}.png')
        im.save(f'{out}/{name}_{suffix}.webp', quality=quality, method=6)


def timber(n, seed, rings=9, knots=2, m=None):
    """Flat-sawn board, grain along x. Returns (tone 0..1, height)."""
    m = m or n
    y, x = np.mgrid[0:m, 0:n]
    # Low frequency drift gives cathedral arches, and stays long along the grain.
    warp = noise(n, n / 2.6, m / 10, seed, m) * rings * .032 + noise(n, n / 9, m / 70, seed + 1, m) * .16
    k = np.random.default_rng(seed + 9)
    shade = np.zeros((m, n))
    for _ in range(knots):
        cx, cy, s = k.uniform(0, n), k.uniform(0, m), k.uniform(.012, .026) * n
        dx = (x - cx + n / 2) % n - n / 2
        dy = (y - cy + m / 2) % m - m / 2
        d = np.sqrt((dx / 3.2) ** 2 + dy ** 2)
        warp += rings * .055 * np.exp(-(d / (s * 1.9)) ** 2)
        shade += np.exp(-(d / (s * .55)) ** 2)
    phase = (y / m * rings + warp) % 1
    late = smooth(.35, .93, phase) * (1 - smooth(.955, 1, phase))
    fibre = noise(n, n / 30, .8, seed + 2, m)
    pores = np.clip(noise(n, n / 85, .7, seed + 3, m) - 1.25, 0, 2)
    broad = noise(n, n / 4, m / 7, seed + 4, m)
    depth = .55 + .45 * np.clip(noise(n, n / 5, m / 14, seed + 5, m) * .5 + .5, 0, 1)
    tone = .37 + .17 * late * depth + .062 * fibre + .06 * broad + .17 * pores * (.35 + late) + .5 * shade
    return tone, -.9 * pores - .25 * late - .14 * fibre


OAK = [(0, hexc('d9ac74')), (.35, hexc('c08d55')), (.62, hexc('9d6a3b')), (1, hexc('54321b'))]
HONEY = [(0, hexc('cf8a4a')), (.35, hexc('b06a34')), (.62, hexc('854923')), (1, hexc('3d1f10'))]

# --- floor: 2 m tile, 16 boards with staggered butt joints and eased edges
n = 2048
src = [timber(n, 100 + 20 * i, rings=44 + 9 * i, knots=5) for i in range(3)]
col, hgt, rough = np.zeros((n, n, 3)), np.zeros((n, n)), np.zeros((n, n))
w = n // 16
k = np.random.default_rng(5)
yy, xx = np.mgrid[0:n, 0:n]
for b in range(16):
    cuts = np.sort((k.uniform(0, n) + np.array([0, k.uniform(.42, .58) * n])) % n).astype(int)
    for s in range(2):
        x0, x1 = cuts[s], cuts[(s + 1) % 2] + (n if s else 0)
        length = x1 - x0
        t, h = src[k.integers(3)]
        oy, ox = k.integers(n), k.integers(n)
        ys = (np.arange(w) + oy) % n
        xs = (np.arange(length) + ox) % n
        T, H = t[np.ix_(ys, xs)], h[np.ix_(ys, xs)]
        if k.random() < .5:
            T, H = T[::-1, ::-1], H[::-1, ::-1]
        v = np.arange(w)[:, None]
        u = np.arange(length)[None]
        edge = np.minimum(np.minimum(v, w - 1 - v), np.minimum(u, length - 1 - u)).astype(float)
        lip = smooth(0, 5, edge)
        gap = smooth(.4, 2.2, edge)
        c = ramp(T + k.normal(0, .075), HONEY) * k.uniform(.86, 1.12)
        c = c * (.22 + .78 * gap)[..., None]
        dst = (np.arange(length) + x0) % n
        rows = np.arange(b * w, b * w + w)
        col[np.ix_(rows, dst)] = c
        hgt[np.ix_(rows, dst)] = 5.0 * lip + .75 * H + k.normal(0, .3)
        rough[np.ix_(rows, dst)] = .36 + .13 * T + .4 * (1 - gap)
wear = noise(n, 210, 120, 77)
rough = rough + .055 * wear + .03 * noise(n, 5, 2, 78)
scr = np.clip(noise(n, 60, .7, 79) - 2.1, 0, 1)
rough += .16 * scr
save('floor', col * (1 + .035 * wear[..., None]), hgt, rough, .42, 86)

# --- furniture timber: 1 m tile
n = 1024
for name, pal, seed in (('oak', OAK, 31), ('walnut', [(0, hexc('9a6a45')), (.35, hexc('774b2d')), (.62, hexc('55311c')), (1, hexc('2a160d'))], 57)):
    t, h = timber(n, seed, rings=30, knots=2)
    save(name, ramp(t, pal), h, .43 + .16 * t + .03 * noise(n, 40, 40, seed + 8), .55)

# --- painted plaster: roller stipple over a trowelled wall
h = noise(n, 3.2, 3.2, 11) * .34 + noise(n, 9, 9, 12) * .5 + noise(n, 60, 60, 13) * 1.2
c = np.ones((n, n, 3)) * (.965 + .012 * noise(n, 90, 90, 14) + .006 * noise(n, 6, 6, 15))[..., None]
save('plaster', c, h, .82 + .03 * noise(n, 30, 30, 16), .30, 80)

# --- satin painted joinery: brush marks along x
h = noise(n, 120, 2.0, 21) * .32 + noise(n, 14, 14, 22) * .22
c = np.ones((n, n, 3)) * (.972 + .008 * noise(n, 70, 20, 23))[..., None]
save('paint', c, h, .46 + .035 * noise(n, 90, 9, 24), .34, 80)

# --- linen: plain weave with slubs. 64 threads each way across the tile
y, x = np.mgrid[0:n, 0:n]
N = 64
jx = noise(n, 3, 90, 41) * 1.3
jy = noise(n, 90, 3, 42) * 1.3
u, v = (x + jx) / n * N, (y + jy) / n * N
warpT = np.abs(np.sin(np.pi * u)) ** .7 * (.62 + .38 * np.sign(np.sin(np.pi * u) * np.sin(np.pi * v)) * np.abs(np.sin(np.pi * v)) ** .5)
weftT = np.abs(np.sin(np.pi * v)) ** .7 * (.62 - .38 * np.sign(np.sin(np.pi * u) * np.sin(np.pi * v)) * np.abs(np.sin(np.pi * u)) ** .5)
h = np.maximum(warpT, weftT)
slub = .05 * noise(n, 2, 120, 43) + .05 * noise(n, 120, 2, 44) + .03 * noise(n, 1.2, 1.2, 45)
c = np.ones((n, n, 3)) * (.60 + .36 * h + slub)[..., None]
save('linen', c, h * 4.2, .86 + .05 * (1 - h), .62, 82)

# --- chunky knit: V stitches in columns, for the throw and the pouf
cols, rows_ = 20, 26
u, v = x / n * cols, y / n * rows_
side = (u % 1) - .5
vv = v + np.abs(side) * 1.25 + .06 * noise(n, 30, 30, 51)
strand = np.abs(np.sin(np.pi * vv)) ** .8
lobe = np.clip(1 - (np.abs(np.abs(side) - .25) / .27) ** 2.4, 0, 1)
twist = .5 + .5 * np.sin(2 * np.pi * (vv * 4 + side * 6 * np.sign(side)))
h = strand * lobe
c = np.ones((n, n, 3)) * (.42 + .5 * h + .055 * twist * h + .035 * noise(n, 1.3, 1.3, 52))[..., None]
save('knit', c, h * 15 + twist * h * 1.6, .93 - .04 * h, .52, 82)

# --- looped rug pile
h = noise(n, 2.0, 2.0, 61) * .5 + np.abs(np.sin(np.pi * y / n * 72)) * 1.3 + noise(n, 7, 7, 62) * .55
c = np.ones((n, n, 3)) * (.80 + .075 * h - .06)[..., None]
save('pile', c, h * 2.3, np.full((n, n), .97), .6, 80)

# --- moulded ABS: fine spark-eroded grain, a little yellowing
m = 512
h = noise(m, 1.5, 1.5, 71) * .6 + noise(m, 3.4, 3.4, 72) * .4
c = np.ones((m, m, 3)) * (.965 + .012 * noise(m, 60, 60, 73) + .007 * noise(m, 1.2, 1.2, 74))[..., None]
c = c * np.array([1, .992, .965])
save('abs', c, h, .47 + .05 * noise(m, 4, 4, 75) + .04 * noise(m, 60, 60, 76), .34, 82)

# --- brushed metal
h = noise(m, 90, .7, 81)
save('metal', np.ones((m, m, 3)) * (.93 + .025 * h)[..., None], h * .5, .34 + .05 * h, .25, 80)

# --- uncoated paper
h = noise(m, 2.4, 2.4, 91) + .6 * noise(m, 14, 2, 92)
save('paper', np.ones((m, m, 3)) * (.955 + .012 * noise(m, 1.6, 1.6, 93))[..., None], h * .6, .88 + .02 * h, .24, 80)
