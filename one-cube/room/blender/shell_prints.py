"""The painting on the concrete wall and the rug's pattern. Both are original and drawn here, stroke by stroke.

printsWall  1.98 m of wall from (x .52, z 2.44) down and right: bare concrete colour with paint on it. The concrete's own grain
          and pores (concrete_c / concrete_n) are laid over it by the material, so they show through the paint.
printsRug   the rug, 2.9 x 2.0 m, in the top of the sheet.
Run: python shell_prints.py OUTDIR
"""
import sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

out = sys.argv[1]
hexc = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def blur(a, sx, sy=None):
    """Gaussian blur of a float picture, in the Fourier domain. It wraps at the borders, where nothing here is close enough to care."""
    h, w = a.shape; sy = sx if sy is None else sy; H = -(-h // 48) * 48; b = np.pad(a, ((0, H - h), (0, 0))) if H != h else a
    f = np.fft.rfft2(b.astype(np.float32)); fy, fx = np.fft.fftfreq(H)[:, None], np.fft.rfftfreq(w)[None]
    return np.fft.irfft2(f * np.exp(-2 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2)), s=(H, w))[:h]


def noise(h, w, sx, sy, seed):
    a = blur(np.random.default_rng(seed).standard_normal((h, w)), sx, sy); return (a - a.mean()) / a.std()


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def over(im, colour, a):
    """Paint: a is how much of the ground it hides."""
    a = np.clip(a, 0, 1)[..., None]; return im * (1 - a) + np.asarray(colour) * a


def spline(pts, n):
    P = np.array(pts, float); P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]]); m = len(P) - 3
    t = np.linspace(0, m, n); k = np.minimum(t.astype(int), m - 1); t = (t - k)[:, None]; a, b, c, d = (P[k + i] for i in range(4))
    q = .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))]); u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, q[:, i]) for i in (0, 1)], 1), s[-1]


def walk1(n, step, r):
    """A smooth random line of n values that wanders about once every step values, about -1..1."""
    m = max(4, int(n / step) + 3); k = r.standard_normal(m); x = np.linspace(0, m - 1.001, n); i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f)
    return k[i] * (1 - f) + k[i + 1] * f


# ------------------------------------------------------------------ the wall
N, SS = 1024, 3
S = N * SS; MM = S / 1980                   # canvas pixels to the millimetre
at = lambda x, z: ((x - .52) * 1000 * MM, (2.44 - z) * 1000 * MM)
sheet = lambda: Image.new('L', (S, S), 0)


def brush(pts, width, seed, load=1.0, dry=.6, bristles=150, fray=1.0, press=lambda t: 1):
    """One pull of a flat brush. Every bristle leaves its own line, runs out in its own time, and skips where the board marks dip."""
    r = np.random.default_rng(seed); q, L = spline([at(*p) for p in pts], 260); w = width * 1000 * MM; n = len(q)
    d = np.gradient(q, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    im = sheet(); dr = ImageDraw.Draw(im); t = np.linspace(0, 1, n); W = np.array([press(v) for v in t]) * w * (1 + .045 * walk1(n, 40, r))
    clump = walk1(bristles, 7, r)
    for b in r.permutation(bristles):
        s = (b + .5) / bristles * 2 - 1; s = s + r.normal(0, .010) * fray; edge = abs(s) ** 6
        ink = load * r.uniform(.85, 1.25) + .16 * clump[b] - .30 * edge * fray; have = ink - dry * t ** 1.6 + .20 * walk1(n, 26, r) + .12 * walk1(n, 7, r) - .25 * edge * t
        a, z = int(abs(r.normal(0, .010 + .012 * edge)) * n), n - int(abs(r.normal(0, .022 + .02 * edge)) * n * (1 + dry)); wob = .010 * walk1(n, 50, r)
        p = q + nrm * ((s + wob) * W / 2)[:, None]; th = max(1, w / bristles * r.uniform(1.2, 2.3)); val = int(np.clip(205 + 60 * min(1, ink), 0, 255))
        on = have > .22; on[:a] = False; on[z:] = False; i = 0
        while i < n - 1:
            if on[i]:
                j = i
                while j < n - 1 and on[j + 1]: j += 1
                if j - i > 1: dr.line([tuple(v) for v in p[i:j + 1]], fill=val, width=int(round(th)), joint='curve')
                i = j + 1
            else: i += 1
    # The paint that filled the middle of a wet stroke
    core = np.minimum(1.0, .62 * load) * W; wet = int(n * np.clip(1.05 - .75 * dry, .15, 1)); m = sheet(); md = ImageDraw.Draw(m)
    for i in range(2, wet):
        c = core[i] * .5 * (1 - .8 * (i / wet) ** 3); md.line([tuple(q[i] - nrm[i] * c), tuple(q[i] + nrm[i] * c)], fill=255, width=int(np.hypot(*(q[i] - q[i - 1])) + 3))
    a = np.asarray(im, float) / 255; c = np.asarray(m.filter(ImageFilter.GaussianBlur(2)), float) / 255
    return np.clip(np.maximum(a, c * (load > .7)), 0, 1)


def drips(list_, seed):
    """Paint too heavy to stay up. (x, z, length, width): it narrows, then ends in a bead."""
    im = sheet(); d = ImageDraw.Draw(im); r = np.random.default_rng(seed)
    for x, z, L, w in list_:
        px, py = at(x, z); L, w = L * 1000 * MM, w * 1000 * MM; k = 60; sway = walk1(k, 22, r) * w * .22
        for i in range(k):
            f = i / (k - 1); rr = w * .5 * (.75 * math.exp(-f / .05) + .62 - .18 * f + .52 * math.exp(-((f - 1) / .035) ** 2)); d.ellipse([px + sway[i] - rr, py + f * L - rr, px + sway[i] + rr, py + f * L + rr * 1.15], fill=255)
            if i: d.line([px + sway[i - 1], py + (i - 1) / (k - 1) * L, px + sway[i], py + f * L], fill=255, width=max(1, int(rr * 1.8)))
    return np.asarray(im, float) / 255


def spatter(cx, cz, spread, n, seed, size=.0022, way=None):
    im = sheet(); d = ImageDraw.Draw(im); r = np.random.default_rng(seed)
    for _ in range(n):
        a, q = r.uniform(0, 2 * math.pi), abs(r.normal(0, spread)); x, z = cx + q * math.cos(a), cz + q * math.sin(a) * .8
        if way: k = abs(r.normal(0, spread)); x, z = cx + way[0] * k + r.normal(0, spread * .22), cz + way[1] * k + r.normal(0, spread * .22)
        px, py = at(x, z); s = min(5.5, r.pareto(1.9) + .35) * size * 1000 * MM; e = r.uniform(.75, 1.25); d.ellipse([px - s * e, py - s / e, px + s * e, py + s / e], fill=int(r.uniform(190, 255)))
    return np.asarray(im, float) / 255


def torn(poly, seed, rough=.012, feather=.0):
    """A patch of paint with a ragged edge, as if a sheet had been torn off it."""
    m = sheet(); ImageDraw.Draw(m).polygon([at(*p) for p in poly], fill=255); a = blur(np.asarray(m, float) / 255, rough * 1000 * MM * .8)
    e = .16 * noise(S, S, 5, 5, seed) + .20 * noise(S, S, 28, 20, seed + 1) + .12 * noise(S, S, 1.6, 1.6, seed + 2)
    return smooth(.44, .52 + feather, a + e * (4 * a * (1 - a)))


def chalk(lines, seed, w=.0042, hard=.8):
    """Chalk only catches the high grains of the wall."""
    im = sheet(); d = ImageDraw.Draw(im); r = np.random.default_rng(seed)
    for pts in lines:
        q, L = spline([at(*p) for p in pts], max(12, int(len(pts) * 14))) if len(pts) > 2 else (np.array([at(*pts[0]), at(*pts[1])]) , 0)
        if len(pts) == 2: q = q[0] + (q[1] - q[0]) * np.linspace(-.02, 1.03, 24)[:, None]
        q = q + np.stack([walk1(len(q), 8, r), walk1(len(q), 8, r)], 1) * 1.3 * MM; g = walk1(len(q), 6, r)
        for i in range(1, len(q)): d.line([tuple(q[i - 1]), tuple(q[i])], fill=int(np.clip(205 + 45 * g[i], 90, 255)), width=max(1, int(w * 1000 * MM * (1 + .22 * g[i]))))
    a = blur(np.asarray(im, float) / 255, 1.0); g = noise(S, S, 1.3, 1.3, seed + 9)
    return a * smooth(-.5 - hard, .9 - hard, g)


def cube_lines(x, z, s, turn=0, grid=3):
    """A cube seen from a corner, with its nine fields to a side."""
    c, sn = math.cos(turn), math.sin(turn); R = lambda u, v: (x + (u * c - v * sn) * s, z + (u * sn + v * c) * s); h = .5; k = math.sqrt(3) / 2; L = []
    for i in range(grid + 1):
        f = i / grid
        for (ox, oz), (ax, az), (bx, bz) in (((0, 0), (-k, h), (0, -1)), ((0, 0), (k, h), (0, -1)), ((0, 0), (-k, h), (k, h))):
            L += [[R(ox + ax * f, oz + az * f), R(ox + ax * f + bx, oz + az * f + bz)], [R(ox + bx * f, oz + bz * f), R(ox + bx * f + ax, oz + bz * f + az)]]
    return L


def arc(x, z, r, a0, a1, n=9, sq=1.0):
    return [(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))), z + r * sq * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]


ORANGE, DEEP, CREAM, BLUE, NIGHT, BLACK = map(hexc, ('#e2691c', '#c04f12', '#e8dcc6', '#33617f', '#23475f', '#151313'))
y, x = np.mgrid[0:S, 0:S]
# Bare concrete: each board a shade of its own, the joint of two shutters at mid width, water marks under the tie holes
base = np.ones((S, S, 3)) * hexc('#a29b92')
r = np.random.default_rng(3); board = np.minimum((y / S * 16).astype(int), 15); half = (x > S * .5).astype(int)
tone = r.normal(0, .020, (16, 2))[board, half] + .020 * noise(S, S, 260, 150, 11) + .013 * noise(S, S, 60, 22, 12)
tone = tone - .10 * np.exp(-((x - S * .5 - 2 * noise(S, S, 3, 60, 13)) / 3.0) ** 2) * np.clip(.6 + .4 * noise(S, S, 8, 80, 14), 0, 1)
for hx in (.33, .99, 1.65):
    for hz in (.31, 1.30):
        X_, Y_ = hx / 1.98 * S, hz / 1.98 * S; run = np.exp(-((x - X_ - 6 * np.sin(y / 90 + hx)) / 20) ** 2) * smooth(Y_, Y_ + 30, y) * np.exp(-np.maximum(y - Y_, 0) / 330.); tone = tone - .045 * run
im = base * (1 + tone)[..., None]

# First layer, thin and wide: cream rolled over the right, a dark scrub on the left
a = torn([(1.63, 2.13), (2.02, 2.20), (2.37, 2.15), (2.41, 1.86), (2.33, 1.60), (1.98, 1.64), (1.72, 1.57), (1.58, 1.82)], 100, .016)
a = a * (.80 + .10 * noise(S, S, 50, 3, 103)) * smooth(-2.2, -1.2, noise(S, S, 24, 4, 104)); im = over(im, CREAM * (1 + .02 * noise(S, S, 40, 40, 105))[..., None], a * .93)
im = over(im, CREAM, brush([(.80, 1.36), (1.02, 1.345), (1.28, 1.37)], .07, 110, .75, .8) * .85)
a = brush([(.64, 2.02), (.70, 1.80), (.66, 1.55), (.71, 1.36)], .15, 120, .50, .5, 190); im = over(im, hexc('#4b4642'), a * .55)
# The orange: a torn field, scraped, with runs
a = torn([(1.00, 1.78), (1.12, 1.87), (1.30, 1.83), (1.42, 1.90), (1.60, 1.84), (1.66, 1.72), (1.86, 1.68), (1.88, 1.52), (1.76, 1.42), (1.60, 1.38), (1.42, 1.30), (1.22, 1.31), (1.06, 1.40), (.98, 1.55)], 130, .017)
sc = noise(S, S, 95, 2.4, 133); a = a * (1 - .85 * smooth(1.05, 1.6, sc) * smooth(.0, .9, noise(S, S, 150, 40, 134)))
a = np.maximum.reduce([a, brush([(.80, 1.80), (1.15, 1.835), (1.62, 1.79)], .15, 137, .95, .75, 210), brush([(1.98, 1.60), (1.55, 1.625), (1.05, 1.60)], .17, 138, 1.0, .7, 230), brush([(.96, 1.42), (1.35, 1.375), (1.90, 1.43), (2.12, 1.42)], .15, 139, .95, .8, 210), brush([(1.30, 1.255), (1.52, 1.265), (1.80, 1.245)], .085, 145, .85, .9)])
hue = np.clip(.5 + .30 * noise(S, S, 170, 60, 135) + .10 * noise(S, S, 60, 2.6, 136), 0, 1)[..., None]
im = over(im, ORANGE * hue + DEEP * (1 - hue), a * .97)
im = over(im, ORANGE, np.maximum.reduce([brush([(1.62, 1.30), (1.90, 1.33), (2.22, 1.29)], .085, 140, .8, .95), brush([(2.06, 2.31), (2.22, 2.325), (2.42, 2.30)], .045, 141, .8, .8), drips([(1.06, 1.36, .24, .008), (1.27, 1.27, .17, .010), (1.302, 1.27, .29, .007), (1.52, 1.29, .13, .009), (1.76, 1.38, .19, .008)], 142)]) * .97)
im = over(im, ORANGE, spatter(1.0, 1.95, .16, 70, 143) * .95); im = over(im, ORANGE, spatter(1.95, 1.45, .13, 60, 144) * .95)
# Ink blue, dragged across the bottom while the orange was wet
b = np.maximum.reduce([brush([(.70, 1.52), (.92, 1.50), (1.20, 1.545), (1.36, 1.53)], .080, 150, .95, .85), brush([(.76, 1.435), (.98, 1.425), (1.13, 1.44)], .070, 151, .9, .9), brush([(2.00, 1.80), (2.20, 1.775), (2.43, 1.82)], .052, 152, .85, .9)])
im = over(im, BLUE * (1 + .10 * noise(S, S, 60, 3, 153))[..., None], b * .96); im = over(im, NIGHT, brush([(.74, 1.475), (.95, 1.47), (1.10, 1.49)], .030, 154, .8, .9) * .8)
im = over(im, BLUE, drips([(.79, 1.42, .15, .007), (.90, 1.40, .23, .008), (2.31, 1.77, .12, .007)], 155) * .96); im = over(im, CREAM, spatter(1.25, 1.62, .20, 46, 156, .0018) * .95)
# A rounded square of cream on the orange: one field of a cube, turned
sq = brush([(1.60, 1.60), (1.60, 1.50), (1.70, 1.485), (1.71, 1.59), (1.61, 1.61)], .016, 160, .9, .3, 40); im = over(im, CREAM, sq * .95)

f = np.zeros((S, S)); px, py = at(2.13, 1.43)
for i in range(3):
    for j in range(3):
        u_, v_ = (x - px) / MM / 1000, -(y - py) / MM / 1000; c_, s_ = math.cos(.22), math.sin(.22); u_, v_ = u_ * c_ + v_ * s_ - (i - 1) * .062, -u_ * s_ + v_ * c_ - (j - 1) * .062; d_ = np.hypot(np.maximum(np.abs(u_) - .017, 0), np.maximum(np.abs(v_) - .017, 0)) - .009
        f = np.maximum(f, smooth(.0012, -.0012, d_) * (.95 if (i, j) not in ((0, 2), (2, 1)) else .35))
fog = smooth(-.6, .5, noise(S, S, 1.2, 1.2, 165)) * np.exp(-(np.hypot((x - px) / MM / 1000, (y - py) / MM / 1000) / .11) ** 4) * .16
im = over(im, BLACK, np.maximum(f * smooth(-2.4, -.8, noise(S, S, 1.5, 1.5, 166) + .7 * noise(S, S, 22, 22, 167)), fog))
dx_, dy_ = (x / MM + y / MM) / 16.97, (x / MM - y / MM) / 16.97; dot = np.hypot(dx_ % 1 - .5, dy_ % 1 - .5); px, py = at(2.22, 1.98)
im = over(im, ORANGE, smooth(.03, -.03, dot - .46 * np.clip(1 - np.hypot((x - px) / MM / 1000 / .30, (y - py) / MM / 1000 / .20), 0, 1) ** .7) * smooth(-1.6, -.6, noise(S, S, 2, 2, 168)) * .92)

# Chalk under the letters: the net of the cube, circles tried and wiped
white = hexc('#f0eadd')
C = cube_lines(.755, 2.20, .105, .10) + [arc(.755, 2.18, .155, 200, 470, 13), arc(.75, 2.185, .163, 30, 250, 13)] + cube_lines(2.375, 1.50, .070, -.16) + [[(1.02, 1.30), (1.35, 1.22), (1.68, 1.27), (2.05, 1.20)], [(.62, 1.30), (.90, 1.24), (1.16, 1.21)], [(.86, 1.98), (.94, 2.10), (1.10, 2.36)], [(2.12, 1.48), (2.02, 1.62), (2.10, 1.76), (2.05, 1.92)], arc(1.55, 2.30, .055, 0, 380, 11), arc(1.55, 2.30, .028, 0, 390, 9), [(1.61, 2.30), (1.88, 2.335), (2.05, 2.31)]]
im = over(im, white, chalk(C, 170) * .88)
C = [arc(2.13, 1.43, .150, 100, 265, 9), [(2.117, 1.281), (2.082, 1.300)], [(2.117, 1.281), (2.085, 1.262)]] + [[(2.32 + i * .024, 1.275), (2.317 + i * .024, 1.22)] for i in range(4)] + [[(2.305, 1.232), (2.41, 1.263)]] + [[(.585, 1.72 - i * .055), (.635, 1.72 - i * .055)] for i in range(5)] + [[(.61, 1.76), (.61, 1.44)]]
im = over(im, ORANGE * .35 + white * .65, chalk(C, 171, .0036) * .85); im = over(im, hexc('#8fb0c0'), chalk([[(1.36, 1.75), (1.62, 1.68), (1.80, 1.74), (2.02, 1.66)], [(1.38, 1.73), (1.60, 1.665), (1.82, 1.725)], arc(1.02, 1.62, .10, -30, 210, 11)], 172, .0034) * .8)

# The letters: R U R prime, one loaded brush
kx, kz = 1.0, 1.0
def glyph(x0, z0, tilt, strokes, seed, w):
    c, s = math.cos(tilt), math.sin(tilt); m = 0
    for i, (pts, load, dry, k) in enumerate(strokes):
        m = np.maximum(m, brush([(x0 + u * c - v * s, z0 + u * s + v * c) for u, v in pts], w * k, seed + i * 7, load, dry, 170))
    return m
Rs = lambda e: [([(-.012, .655), (.004, .43), (.000, .20), (-.022, -.03)], 1.2, .38, 1.05), ([(-.095, .575), (.10, .640), (.290, .585), (.335, .455), (.240, .345), (.020, .290)], 1.15, .42, .92), ([(.105, .300), (.215, .190), (.330 + e, .055), (.455 + e, -.075)], 1.05, .85, 1.0)]
U = [([(.000, .640), (-.022, .37), (.012, .135), (.135, .022), (.275, .075), (.352, .27), (.372, .47), (.392, .690)], 1.25, .40, 1.0)]
ink = np.maximum.reduce([glyph(.855, 1.610, -.035, Rs(-.02), 200, .108), glyph(1.372, 1.580, .03, U, 230, .106), glyph(1.868, 1.625, -.015, Rs(-.03), 260, .106), glyph(2.385, 2.06, 0, [([(.052, .235), (.026, .13), (-.026, .02)], 1.25, .5, .62)], 290, .108)])
ink = np.maximum(ink, drips([(.822, 1.585, .30, .013), (.846, 1.58, .115, .009), (.882, 1.60, .21, .007), (1.225, 1.630, 0.130, .008), (1.440, 1.585, 0.180, .012), (1.482, 1.575, 0.380, .014), (1.525, 1.575, 0.260, .008), (1.602, 1.590, 0.130, .011), (1.838, 1.630, 0.300, .013), (1.876, 1.620, 0.140, .009), (2.205, 1.630, 0.200, .008)], 300))
ink = np.maximum(ink, spatter(.86, 2.22, .11, 80, 301) ); ink = np.maximum(ink, spatter(1.42, 1.56, .10, 60, 302, way=(-.6, -.8))); ink = np.maximum(ink, spatter(2.42, 1.62, .12, 70, 303, way=(.3, -.9)))
mist = blur(spatter(1.45, 1.80, .30, 900, 304, .0011), 1.2) * .8; ink = np.maximum(ink, mist * .7)
sheen = (1 + .26 * noise(S, S, 50, 50, 305) + .10 * noise(S, S, 2.2, 2.2, 306))[..., None]
im = over(im, np.clip(BLACK * sheen, 0, 1), ink * .985)
# Last, on top: a chalk arrow for the turn, and a line that follows the R
im = over(im, white, chalk([arc(1.20, 2.27, .105, 150, 20, 9), [(1.299, 2.306), (1.318, 2.352)], [(1.299, 2.306), (1.250, 2.316)], [(.81, 1.70), (.845, 1.95), (.84, 2.18)], [(2.01, 2.21), (2.14, 2.17), (2.185, 2.06)]], 180, .0036, .6) * .85)
im = np.clip(im, 0, 1).reshape(N, SS, N, SS, 3).mean((1, 3))
g = Image.fromarray((im * 255 + .5).astype('uint8')); g.save(f'{out}/printsWall.png'); g.save(f'{out}/printsWall.webp', quality=88, method=6)

# ------------------------------------------------------------------ the rug
RW, RH, K = 1024, 706, 2                    # 2.9 x 2.0 m
w, h = RW * K, RH * K; M = w / 2.9
yy, xx = np.mgrid[0:h, 0:w]; u, v = (xx + .5) / M - 1.45, 1.0 - (yy + .5) / M     # metres from the middle, v to the back wall
LO, CR, CH, UM = map(hexc, ('#db6a1e', '#ebe0cc', '#38332f', '#86552f'))
grit = noise(h, w, 1.5, 1.5, 400); mid_ = noise(h, w, 7, 7, 401); wide = noise(h, w, 60, 60, 402)
def rsq(cx, cy, s, turn, rad=.22):
    """Distance to the edge of a turned, rounded square of half-size s: negative inside."""
    c, k = math.cos(turn), math.sin(turn); a, b = (u - cx) * c + (v - cy) * k, -(u - cx) * k + (v - cy) * c; rr = rad * s; qx, qy = np.abs(a) - s + rr, np.abs(b) - s + rr
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rr
fillin = lambda d, e=.0022: smooth(e, -e, d + .0016 * mid_ + .0010 * grit)
rug = np.ones((h, w, 3)) * CR * (1 + .012 * wide + .012 * mid_)[..., None]
# Printed weave: dashes in charcoal and rust, rubbed away in patches
def weave(box, colour, px, py, seed, keep, soft=.10):
    x0, x1, y0, y1 = box; k = np.random.default_rng(seed); i, j = np.floor(u / px).astype(int), np.floor(v / py).astype(int); cell = k.random((400, 400))[j % 400, i % 400]
    a = smooth(.46, .34, np.abs(u / px % 1 - .5)) * smooth(.46, .30, np.abs(v / py % 1 - .5)); inside = np.minimum(np.minimum(u - x0, x1 - u), np.minimum(v - y0, y1 - v))
    rub = smooth(-.55, .55, .8 * noise(h, w, 46, 30, seed + 1) + .5 * noise(h, w, 9, 6, seed + 2) + 2.2 * np.clip(inside / soft, -1, 1) - 1 + keep)
    return a * (cell < .84) * rub * smooth(-.004, .004, inside + .012 * mid_)
rug = over(rug, CH, weave((-1.45, -.62, -1.0, -.16), None, .0088, .0070, 410, .35) * .62); rug = over(rug, UM, weave((.30, 1.45, .22, 1.0), None, .0088, .0070, 420, .25) * .62)
rug = over(rug, CH, weave((.42, 1.12, -1.0, -.52), None, .0088, .0070, 430, .1) * .62); rug = over(rug, LO, weave((-1.45, -.95, .42, 1.0), None, .0088, .0070, 440, .5) * .60); rug = over(rug, UM, weave((-.55, .20, .55, 1.0), None, .0088, .0070, 450, -.1) * .60)
worn = lambda seed, k: smooth(k, k - .9, .75 * noise(h, w, 30, 22, seed) + .45 * noise(h, w, 5, 4, seed + 1) + .30 * grit)     # paint that has come off
def face(cx, cy, s, turn, cols, seed, gap=.90, rubk=1.55):
    """A turned cube face: nine rounded fields."""
    g = rug; c, k = math.cos(turn), math.sin(turn)
    for i in range(3):
        for j in range(3):
            a, b = (i - 1) * 2 * s / 3, (j - 1) * 2 * s / 3; col_ = cols[i + 3 * j]
            if col_ is not None: g = over(g, col_ * (1 + .025 * wide + .02 * mid_)[..., None], fillin(rsq(cx + a * c - b * k, cy + a * k + b * c, s / 3 * gap, turn, .34)) * worn(seed + i + 3 * j, rubk) * .97)
    return g
# Large quiet shapes first, then the faces, then the small loose fields
for cx, cy, s, t_, c_, k_ in ((-.70, .28, .37, .20, LO, 2.1), (.68, -.44, .40, -.16, LO, 2.0), (-1.22, -.72, .20, -.30, LO, 2.0), (1.22, .10, .20, .42, CH, 1.9), (-.12, -.78, .16, .12, CH, 1.7)):
    rug = over(rug, c_ * (1 + .025 * wide + .02 * mid_)[..., None], fillin(rsq(cx, cy, s, t_, .30)) * worn(460 + int(cx * 100) % 97, k_) * .98)
rug = over(rug, CR, fillin(np.abs(rsq(-.70, .28, .275, .20, .30)) - .0065) * worn(470, 1.3) * .9)
rug = face(.06, .30, .36, .52, [CH, CH, LO, CH, CR * .97, CH, LO, CH, CH], 500); rug = face(-.48, -.52, .235, -.24, [LO, CR, LO, CR, CH, CR, LO, CR, LO], 520, .86, 1.7)
rug = face(1.06, .66, .235, .16, [CR, LO, CR, LO, LO, CR, CR, LO, CR], 540, .86, 1.6); rug = face(1.18, -.76, .17, .70, [CH] * 4 + [LO] + [CH] * 4, 560, .86, 1.5)
for cx, cy, s, t_, c_ in ((-1.12, .10, .060, .4, CH), (-1.24, .30, .036, .1, LO), (-.22, -.12, .050, -.3, LO), (.20, -.28, .034, .5, CH), (.60, .16, .042, .2, LO), (.16, -.62, .046, -.2, LO), (-.86, -.24, .038, .6, CH), (-.30, .80, .045, .3, LO), (.46, .84, .034, -.4, CR)):
    rug = over(rug, c_, fillin(rsq(cx, cy, s, t_, .4)) * worn(600 + int(cx * 100) % 89, 1.9) * .97)
# Dragged print: long dry streaks across everything
st = noise(h, w, 80, 1.3, 620); rug = over(rug, CR * 1.02, smooth(1.75, 2.5, st) * smooth(.1, 1.1, noise(h, w, 120, 70, 621)) * .75); rug = over(rug, CH, smooth(2.0, 2.8, noise(h, w, 1.3, 60, 622)) * smooth(.3, 1.2, noise(h, w, 90, 90, 623)) * .6)
rug = np.clip(rug, 0, 1).reshape(RH, K, RW, K, 3).mean((1, 3)); sheet_ = np.ones((1024, 1024, 3)) * CR; sheet_[:RH] = rug; sheet_[RH:RH + 6] = rug[-1:]
g = Image.fromarray((sheet_ * 255 + .5).astype('uint8')); g.save(f'{out}/printsRug.png'); g.save(f'{out}/printsRug.webp', quality=82, method=6)
