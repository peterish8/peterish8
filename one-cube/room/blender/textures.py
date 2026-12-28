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


def save(name, col, height, rough, strength, q=88, qn=90):
    """height is in pixels of relief."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * .5 * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * .5 * strength
    l = np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.stack([-dx / l * .5 + .5, dy / l * .5 + .5, np.clip(rough, 0, 1)], -1)
    for suffix, a, quality in (('c', col, q), ('n', nrm, qn)):
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('uint8'))
        im.save(f'{out}/{name}_{suffix}.png')
        im.save(f'{out}/{name}_{suffix}.webp', quality=quality, method=6, use_sharp_yuv=suffix == 'n')


def drift(n, seed, amp, harmonics=5, first=1):
    """Slow periodic wander along a board, in the unit of amp."""
    k = np.random.default_rng(seed)
    t = np.arange(n) / n * 2 * np.pi
    a = sum(k.normal() / (h ** 1.1) * np.sin(h * t + k.uniform(0, 6.28)) for h in range(first, first + harmonics))
    return a / max(a.std(), 1e-6) * amp


def plank(n, m, size, seed, depth, ring=.0032, off=0, knots=0, ss=2, wander=.007, pores=1.0, sway=.010, first=1):
    """One board sawn from a simulated log. Grain runs along x and wraps there.

    n, m pixels; size its real length and width. depth: how far the sawn face lies from the pith.
    Small depths give cathedral arches, a large off gives straight quarter-sawn lines.
    Returns tone (0 pale .. 1 dark), relief, and the pore mask."""
    k = np.random.default_rng(seed)
    M = m * ss
    y = ((np.arange(M) + .5) / M - .5)[:, None] * size[1]
    px = size[0] / n
    # The pith wanders along the trunk, so rings run out of the face as arches
    cy = off + drift(n, seed + 1, sway, 4)[None]
    cz = depth + drift(n, seed + 2, wander, 4)[None]
    r = np.hypot(y - cy, cz)
    r = r + .0011 * noise(n, .10 / px, .012 / size[1] * M, seed + 3, M) + .00035 * noise(n, .03 / px, .003 / size[1] * M, seed + 4, M)
    knot = np.zeros((M, n))
    X = np.arange(n)[None] * px
    for _ in range(knots):
        kx, ky, s = k.uniform(0, size[0]), k.uniform(-.38, .38) * size[1], k.uniform(.0035, .0085)
        dx = (X - kx + size[0] / 2) % size[0] - size[0] / 2
        d = np.hypot(dx / 1.5, y - ky)
        r = r + 1.5 * s * np.exp(-(np.hypot(dx / 3.6, y - ky) / (s * 2.1)) ** 2) * np.sign(k.uniform(-1, 1))
        inside = 1 - smooth(s * .72, s * 1.12, d + s * .07 * noise(n, 5, 5, seed + 40 + _, M))
        knot = np.maximum(knot, inside * (.72 + .2 * np.sin(d / .0011)))
        knot = np.maximum(knot, .8 * np.exp(-((d - s) / (s * .12)) ** 2))
    # Every year has its own width and colour
    w = np.maximum(.3, k.lognormal(0, .34, 700)) * ring
    w *= 1 + .35 * np.sin(np.arange(700) * .21 + k.uniform(0, 6))
    edge = np.concatenate([[0], np.cumsum(w)])
    pos = np.interp(np.abs(r), edge, np.arange(len(edge)))
    year = pos.astype(int); ph = pos - year
    hue = k.normal(0, 1, 702)[year]
    late = smooth(.30, .88, ph) * (1 - smooth(.93, 1, ph))
    early = np.exp(-(((ph + .06) % 1) / .20) ** 2)
    fine = noise(n, .020 / px, .55 * ss, seed + 5, M)
    vessel = noise(n, .0065 / px, .50 * ss, seed + 6, M)
    p = np.clip(vessel - 1.05, 0, 1.6) * (.22 + 1.15 * early) * pores
    p = p + np.clip(noise(n, .014 / px, .45 * ss, seed + 7, M) - 1.9, 0, 1.5) * .7 * pores
    broad = noise(n, .24 / px, .030 / size[1] * M, seed + 8, M)
    streak = noise(n, .55 / px, .004 / size[1] * M, seed + 9, M)
    tone = .33 + .155 * late + .035 * hue * (.4 + late) + .035 * fine + .045 * broad + .04 * streak + .30 * p
    tone = tone * (1 - knot) + knot * (.80 + .10 * fine)
    h = -1.0 * p - .16 * late - .10 * fine - .25 * knot
    sh = lambda a: a.reshape(m, ss, n).mean(1)
    return sh(tone), sh(h), sh(p)


OAK = [(0, hexc('e2bf8e')), (.30, hexc('cb9d66')), (.52, hexc('ab7a47')), (.78, hexc('74492a')), (1, hexc('40261a'))]
WALNUT = [(0, hexc('a87c55')), (.30, hexc('835a3b')), (.52, hexc('61402a')), (.78, hexc('3c2619')), (1, hexc('1f130d'))]

# --- floor: honed limestone. Four 0.9 m tiles sawn from four slabs, two quiet and two with soft seams; shell_extra.floor() lays each
# tile of the room from one of them, turned or mirrored, so no two neighbours match. The joint is drawn at the tile's edge
def aniso(n, su, sv, a, seed):
    """noise() with its long side turned by a. Filtered in the Fourier domain, so it still wraps."""
    f = np.fft.rfft2(np.random.default_rng(seed).standard_normal((n, n))); fy, fx = np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None]
    q = np.fft.irfft2(f * np.exp(-2 * np.pi ** 2 * (((fx * np.cos(a) + fy * np.sin(a)) * su) ** 2 + ((-fx * np.sin(a) + fy * np.cos(a)) * sv) ** 2)), s=(n, n))
    return (q - q.mean()) / q.std()


def pick(a, y, x):
    """Bilinear, wrapping: a bent by a slow field reads like stone that was folded while soft."""
    m = len(a); y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int); fy, fx = y - y0, x - x0
    g = lambda j, i: a[(y0 + j) % m, (x0 + i) % m]
    return (g(0, 0) * (1 - fx) + g(0, 1) * fx) * (1 - fy) + (g(1, 0) * (1 - fx) + g(1, 1) * fx) * fy


STONE = [(0, hexc('6f655b')), (.32, hexc('83786c')), (.55, hexc('91867a')), (.8, hexc('a1968a')), (1, hexc('b3a99c'))]
n, m = 2048, 1024
col, hgt, rough = np.zeros((n, n, 3)), np.zeros((n, n)), np.zeros((n, n))
gy, gx = np.mgrid[0:m, 0:m].astype(float)
for t in range(4):
    sd = 4000 + 60 * t; ang = (.5, .9, .3, .75)[t]
    wx, wy = 46 * noise(m, 150, 150, sd) + 13 * noise(m, 38, 38, sd + 1) + 3.0 * noise(m, 9, 9, sd + 2), 46 * noise(m, 150, 150, sd + 3) + 13 * noise(m, 38, 38, sd + 4) + 3.0 * noise(m, 9, 9, sd + 5)
    fold = lambda a: pick(a, gy + wy, gx + wx)
    bed = fold(aniso(m, 210, 34, ang, sd + 6))                       # the bedding of the stone
    cloud = .55 * fold(noise(m, 90, 90, sd + 7)) + .35 * noise(m, 26, 26, sd + 8) + .18 * noise(m, 8, 8, sd + 9)
    grain = .5 * noise(m, .8, .8, sd + 10) + .45 * noise(m, 1.9, 1.9, sd + 11) + .45 * fold(aniso(m, 14, 2.2, ang, sd + 15))
    tone = .49 + .040 * bed + .042 * cloud + .046 * grain
    rich = (.50, 1, .30, .80)[t]
    def vein(a, per, bend, w, live, k):
        """One family of seams that all run along a and bend, but never close into rings. Each is a soft band of paler stone that
        widens, thins and dies away, with a finer core here and there. Returns the band and the core."""
        f = np.sin(2 * np.pi * (-gx * np.sin(a) + gy * np.cos(a)) / m * per + per * (bend * noise(m, 170, 170, k) + .20 * noise(m, 48, 48, k + 1) + .060 * noise(m, 15, 15, k + 2) + .012 * noise(m, 4, 4, k + 3)) + k)
        g = np.hypot(np.roll(f, -1, 1) - np.roll(f, 1, 1), np.roll(f, -1, 0) - np.roll(f, 1, 0)) * .5 + 1.2e-3; d = np.abs(f) / g      # about the distance to the seam, in pixels
        on = smooth(0, 1, live + .75 * noise(m, 95, 95, k + 4) + .22 * noise(m, 26, 26, k + 5)); wide = w * np.exp(.55 * noise(m, 60, 60, k + 6))
        side = .5 + .5 * np.tanh(1.2 * f / g / wide)                          # it fades out more slowly on one side than on the other
        return on * np.exp(-(d / (wide * (.8 + 1.5 * side))) ** 1.1), on * smooth(.2, 1.1, noise(m, 34, 34, k + 7)) * np.exp(-(d / 1.3) ** 1.6)
    b1, c1 = vein(ang, 1.05, .95, 8.0, -.12 + .60 * rich, sd + 12); b2, c2 = vein(ang - .55, 1.3, 1.05, 5.0, -.50 + .55 * rich, sd + 20)
    v = np.clip(.62 * b1 + .42 * b2 + .07 * noise(m, 3, 3, sd + 44) * (b1 + b2), 0, 1); core = np.clip(c1 + .7 * c2, 0, 1)
    tone = tone + .095 * fold(noise(m, 150, 105, sd + 45)) + .030 * fold(aniso(m, 90, 26, ang, sd + 46))             # slow clouds
    c = ramp(tone, STONE)
    c = c * (1 + np.array([.009, 0, -.014]) * np.clip(fold(noise(m, 120, 120, sd + 22)), -1.5, 1.5)[..., None])   # iron stains it warm here, clay cool there
    c = c + (np.array([.850, .800, .730]) - c) * np.minimum(.74 * v + .36 * core, .85)[..., None]
    fleck = np.clip(noise(m, 1.5, 1.2, sd + 23) - 2.5, 0, 1); shell_ = np.clip(aniso(m, 5, 1.3, ang + 1, sd + 24) - 2.7, 0, 1)
    c = c * (1 - .20 * fleck)[..., None] + .10 * shell_[..., None]
    e = np.minimum(np.minimum(gx, m - 1 - gx), np.minimum(gy, m - 1 - gy)) + .5 + .22 * noise(m, 30, 30, sd + 25)
    lay = smooth(.9, 2.0, e); arris = smooth(1.0, 3.4, e)             # tight joint, a hair of softened edge
    c = c * lay[..., None] + np.array([.330, .300, .268]) * (1 - lay)[..., None]
    s = (slice(t // 2 * m, t // 2 * m + m), slice(t % 2 * m, t % 2 * m + m))
    col[s], hgt[s] = c, 1.9 * arris + .07 * grain - .5 * fleck + .5 * noise(m, 120, 120, sd + 26)
    rough[s] = .40 + .030 * noise(m, 70, 70, sd + 27) + .014 * grain + .05 * cloud * .5 - .05 * v + .10 * fleck + .38 * (1 - lay)
save('stone', col, hgt, rough, .45, 80, 84)

# --- furniture timber: a glued-up panel of six staves, .95 m each way
n = 1024
for name, pal, seed, por, rng, off in (('oak', OAK, 1100, 1.0, .0034, 0), ('walnut', WALNUT, 1500, .75, .0040, 0)):
    q = np.random.default_rng(seed)
    wd = np.array([176, 160, 184, 152, 188, 164]); at = np.concatenate([[0], np.cumsum(wd)])
    T, Hh, Pp = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n))
    for i in range(6):
        dp = (.018, .040, .026, .055, .014, .032)[i]; of = (.012, .08, -.02, .11, 0, -.05)[i]
        a = plank(n, wd[i], (.95, .95 * wd[i] / n), seed + 50 * i, dp, rng * q.uniform(.85, 1.2), of, knots=0, wander=.0055 if dp < .03 else .009, pores=por, sway=.0045)
        r_ = slice(at[i], at[i + 1])
        T[r_], Hh[r_], Pp[r_] = a[0] + q.normal(0, .014), a[1], a[2]
    if name == 'walnut':
        T = T + .085 * noise(n, 330, 17, seed + 8) + .03 * noise(n, 120, 5, seed + 9)
    c = ramp(T, pal)
    c = c * (1 + .025 * noise(n, 150, 60, seed + 7))[..., None]
    smear = noise(n, 60, 40, seed + 8)
    save(name, c, Hh, .44 + .16 * np.clip(Pp, 0, 1) + .10 * (T - .4) + .035 * smear + .012 * noise(n, 2, 1, seed + 6), .50, 84)

# --- reclaimed boards for the wall behind the desk: eight kinds of old timber, one to a row (pixels high, from the top),
# 1.2 m long and wrapping. Cleaned and oiled: age shows as colour, checks, saw marks and iron stains, not as dirt
BOARDS = [128, 104, 148, 120, 160, 112, 132, 120]
def stencil(w, h, text, size, x, y, gap=5, extra=None):
    """Letters cut as a stencil: every counter is held by a bridge. 1 where paint went."""
    from PIL import ImageDraw, ImageFont, ImageFilter
    im = Image.new('L', (w * 4, h * 4), 0); d = ImageDraw.Draw(im); f_ = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Black.otf', size * 4); cx = x * 4
    for ch in text:
        l_ = d.textlength(ch, font=f_); d.text((cx, y * 4), ch, font=f_, fill=255, anchor='ls')
        if ch in '0O4689ABDPQRC3': d.rectangle([cx + l_ / 2 - gap * 2, (y - size) * 4, cx + l_ / 2 + gap * 2, (y + 4) * 4], fill=0)
        cx += l_ + size * .22
    if extra: extra(d)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255
def cubemark(d):
    """Our own mark: three faces of a cube, one turning, and two arrows."""
    for i in range(3):
        for j in range(3): d.rectangle([2860 + i * 92, 100 + j * 92, 2932 + i * 92, 172 + j * 92], fill=255 if (i, j) != (1, 1) else 0)
    for x_ in (3270, 3480): d.polygon([(x_, 210), (x_ + 78, 100), (x_ + 156, 210)], fill=255); d.rectangle([x_ + 52, 240, x_ + 104, 372], fill=255)
GREY = [(0, hexc('b7a58c')), (.30, hexc('9a8770')), (.52, hexc('7b6956')), (.78, hexc('54463a')), (1, hexc('2f2721'))]
UMBER = [(0, hexc('8f6c4e')), (.30, hexc('704f37')), (.52, hexc('553a28')), (.78, hexc('38261b')), (1, hexc('1d130e'))]
PINE = [(0, hexc('bd9468')), (.30, hexc('9f764f')), (.52, hexc('805a3a')), (.78, hexc('573a27')), (1, hexc('301e16'))]
kind = [(GREY, .030, .02, 1, 1.0), (UMBER, .016, .0, 0, .7), (PINE, .022, .01, 3, .5), (GREY, .05, .09, 1, 1.3), (UMBER, .034, -.03, 2, 1.2), (PINE, .014, .012, 1, .8), (GREY, .026, .0, 2, 1.1), (PINE, .04, .06, 2, .6)]
col, hgt, rough = np.zeros((n, n, 3)), np.zeros((n, n)), np.zeros((n, n)); at_ = 0
for b, hb in enumerate(BOARDS):
    pal, dp, of, kn, age = kind[b]; q = np.random.default_rng(1900 + b); px = 1.2 / n
    T, Hh, Pp = plank(n, hb, (1.2, hb * px), 2300 + 40 * b, dp, .0030 * q.uniform(.9, 1.4), of, knots=kn, wander=.007, pores=.5, sway=.006)
    v = (np.arange(hb) + .5)[:, None] * px; u = (np.arange(n) + .5)[None] * px; e = np.minimum(v, hb * px - v) + .0006 * noise(n, 26, 200, 1950 + b, hb)
    # Weather opens the soft early wood, so an old face is ribbed
    T = np.clip(T + .05 * age * noise(n, 210, 1.5, 1960 + b, hb) + .05 * noise(n, 90, 14, 1970 + b, hb), 0, 1)
    c = ramp(T, pal)
    # Blade marks: shallow arcs of a big circular saw, gone in places
    arc = np.sin(2 * np.pi * (u + (v - hb * px / 2) ** 2 * 1.6 * (-1) ** b + .0015 * noise(n, 60, 60, 1980 + b, hb)) / .0105)
    saw = np.clip(arc - .35, 0, 1) * np.clip(noise(n, 90, 40, 1990 + b, hb) * .7 - .55, 0, 1) * np.clip(.6 + .5 * noise(n, 5, 14, 1995 + b, hb), 0, 1)
    c = c * (1 - .10 * saw)[..., None]
    # Checks that run with the grain
    chk = np.clip(noise(n, 60, .55, 2000 + b, hb) - 2.55, 0, .8) / .8 * age
    c = c * (1 - .72 * np.clip(chk, 0, 1))[..., None]
    # Old nail holes: a square hole, and iron that bled along the grain
    hole_ = np.zeros((hb, n)); iron = np.zeros((hb, n))
    for i in range(q.integers(3, 6)):
        nx, ny, s_ = q.uniform(0, 1.2), q.uniform(.16, .84) * hb * px, q.uniform(.0016, .0026)
        dx = (u - nx + .6) % 1.2 - .6; dy = v - ny
        hole_ = np.maximum(hole_, 1 - smooth(s_ * .8, s_ * 1.25, np.maximum(abs(dx), abs(dy)))); iron = np.maximum(iron, np.exp(-(np.abs(dx) / q.uniform(.010, .035)) - (dy / .0042) ** 2))
    c = c * (1 - iron[..., None] * np.array([.52, .56, .50]) * age * .8)
    relief = 1.0 * Hh * (1 + .8 * age) - .30 * saw - 2.2 * chk - 3.0 * hole_
    wear = np.clip(.86 + .20 * noise(n, 26, 10, 2010 + b, hb) + 1.2 * (.42 - T), .22, 1)     # paint stays in the grain, goes from the ribs
    if b == 3:                                     # the last of a coat of limewash
        k_ = np.clip(noise(n, 170, 20, 2020, hb) * .5 + .25 + 1.2 * (T - .42), 0, 1) * .42
        c = c + (hexc('cfc4b0') - c) * k_[..., None]
    if b == 5:                                     # and of a coat of blue
        k_ = smooth(.72, 1.1, noise(n, 90, 12, 2030, hb) * .6 + .3 * noise(n, 5, 3, 2031, hb)) * wear * .75
        c = c + (hexc('3f6274') - c) * k_[..., None]
    if b == 0:
        k_ = stencil(n, hb, 'LOT 43', 84, 92, 96, 5, cubemark) * wear * .86
        c = c + (hexc('241f1c') - c) * k_[..., None]
    if b == 6:
        k_ = stencil(n, hb, 'SERIES 54', 92, 150, 100, 6) * wear * .80
        c = c + (hexc('9c4320') - c) * k_[..., None]
    c = c * (1 - .95 * hole_)[..., None]
    c = c * (1 - .42 * np.exp(-np.clip(e, 0, 1) / .0022))[..., None]          # a rounded, darker arris
    r_ = slice(at_, at_ + hb); at_ += hb
    col[r_], hgt[r_] = c, relief + 1.2 * smooth(0, .004, e)
    rough[r_] = .62 + .08 * age * T + .10 * saw + .2 * hole_ + .03 * noise(n, 60, 20, 2040 + b, hb)
save('reclaim', col, hgt, rough, .55, 80, 82)

# --- rolled emulsion on old plaster: orange peel from the roller, the trowel's slow waves under it
peel = noise(n, 1.7, 1.9, 11) + .75 * noise(n, 3.4, 3.8, 12)
nap = np.clip(1 + .22 * noise(n, 60, 170, 17), .4, 1.7)           # each pass leaves a heavier or lighter nap
bumps = np.clip(peel, -1.1, 3) * nap
nib = np.clip(noise(n, 1.5, 1.5, 18) - 3.05, 0, 1) * 4              # dust caught in the paint
h = .30 * bumps + 1.7 * noise(n, 85, 85, 13) + .30 * noise(n, 22, 26, 19) + nib
c = .955 + .014 * noise(n, 120, 150, 14) + .004 * noise(n, 14, 60, 15) + .008 * np.clip(peel, -2, 2)
save('plaster', np.repeat(c[..., None], 3, -1), h, .80 + .045 * noise(n, 60, 110, 16) - .030 * np.clip(peel, -1.5, 2), .36, 80)

# --- limewash over fine plaster, for the dark walls. 1.8 m tile
# Rubbed back until no stroke shows from the middle of the room: a breath of slow tone, and a fine sanded grain up close
c = .955 + .0055 * noise(n, 170, 140, 1960) + .0030 * noise(n, 46, 40, 1961) + .0035 * noise(n, 1.3, 1.3, 1966)
save('limewash', np.repeat(c[..., None], 3, -1), .20 * noise(n, 1.3, 1.3, 1962) + .24 * noise(n, 4, 4, 1963) + .55 * noise(n, 90, 90, 1964), .86 + .008 * noise(n, 60, 60, 1965) + .006 * noise(n, 1.5, 1.5, 1967), .30, 86, 84)

# --- concrete cast against sawn boards: eight boards to the 0.99 m tile. Nearly white, since the material (or the painting on it)
# gives the colour; the boards' grain, their joints, the pores and the cement's cloud are here
q = np.random.default_rng(2100); bh = n // 8
T, G = np.zeros((n, n)), np.zeros((n, n))
for i in range(8):
    a = plank(n, bh, (.99, .99 / 8), 2110 + 20 * i, (.022, .05, .03, .015, .06, .026, .04, .018)[i], .0046, (.01, .1, -.02, 0, .12, .02, -.06, .01)[i], knots=[1, 0, 0, 1, 0, 0, 1, 0][i], wander=.007)
    r_ = slice(i * bh, i * bh + bh); G[r_] = -a[1] + a[1].mean(); T[r_] = q.normal(0, 1)
y = (np.arange(n) + .5)[:, None]; d = np.abs((y + bh / 2) % bh - bh / 2) + .7 * noise(n, 40, 3, 2300)
fin = np.exp(-(d / 1.5) ** 2) * np.clip(.55 + .6 * noise(n, 34, 6, 2301), 0, 1.3)      # paste that ran between two boards
lip = np.exp(-(d / 4.5) ** 2)
pore = np.zeros((n, n)); rim = np.zeros((n, n)); yy, xx = np.mgrid[-14:15, -14:15]
for i in range(1700):
    r = min(5.6, .75 * q.pareto(2.6) + .75); cx, cy = q.integers(0, n, 2); d_ = np.hypot(xx * q.uniform(.75, 1.2), yy * q.uniform(.75, 1.2)) + .16 * r * np.sin(np.arctan2(yy, xx) * 3 + q.uniform(0, 6)) + .10 * r * np.sin(np.arctan2(yy, xx) * 5 + q.uniform(0, 6))
    iy, ix = np.ix_((np.arange(-14, 15) + cy) % n, (np.arange(-14, 15) + cx) % n)
    pore[iy, ix] = np.maximum(pore[iy, ix], 1 - smooth(r * .45, r + .6, d_)); rim[iy, ix] = np.maximum(rim[iy, ix], np.exp(-((d_ - r - 1) / 1.6) ** 2))
sand = .6 * noise(n, .9, .9, 2310) + .5 * noise(n, 2, 2, 2311)
milk = noise(n, 85, 60, 2312) + .5 * noise(n, 24, 18, 2313) + .3 * noise(n, 8, 7, 2314)
c = .885 + .020 * T + .024 * milk + .013 * sand + .060 * np.clip(G, -1.2, 1.2) - .14 * fin - .030 * lip + .035 * rim * (1 - pore) - .42 * pore
c = np.clip(c, .1, 1)[..., None] * np.array([1.0, .992, .978])
save('concrete', c, 1.0 * G + .30 * sand + 1.1 * fin - .8 * lip + .7 * T - 4.6 * pore + 1.2 * milk * .5, .80 + .035 * milk + .02 * sand + .08 * pore, .62, 80, 82)

# --- ceiling: skimmed by hand, limewashed. 1.4 m tile
m = 512
y, x = np.mgrid[0:m, 0:m]
fan = np.zeros((m, m)); k = np.random.default_rng(171)
for i in range(46):                                                # trowel arcs
    cx, cy, R0, a0 = k.uniform(0, m), k.uniform(0, m), k.uniform(45, 95), k.uniform(0, 6.28)
    dx, dy = (x - cx + m / 2) % m - m / 2, (y - cy + m / 2) % m - m / 2
    d, a = np.hypot(dx, dy), (np.arctan2(dy, dx) - a0 + np.pi) % (2 * np.pi) - np.pi
    fan += k.uniform(.5, 1) * np.exp(-((d - R0) / 1.3) ** 2) * np.exp(-(a / .62) ** 2)
h = .8 * fan + .32 * noise(m, 1.1, 1.1, 172) + 2.4 * noise(m, 34, 34, 173)
c = .955 + .016 * noise(m, 70, 70, 177) + .008 * noise(m, 1.4, 1.4, 178) + .012 * fan
save('ceil', np.repeat(c[..., None], 3, -1), h, .88 + .03 * noise(m, 40, 40, 179) - .06 * np.clip(fan, 0, 1), .30, 80)

# --- satin paint, sprayed or rolled: pots, enamel, painted metal
h = noise(n, 60, 2.6, 21) * .12 + noise(n, 7, 7, 22) * .30 + noise(n, 1.6, 1.6, 25) * .05
c = .968 + .010 * noise(n, 90, 60, 23) + .004 * noise(n, 2, 2, 26)
save('paint', np.repeat(c[..., None], 3, -1), h, .45 + .04 * noise(n, 70, 50, 24) + .022 * noise(n, 3, 3, 27), .30, 80)

# --- brushed oil paint on old joinery, many coats deep. Brush runs along x
k = np.random.default_rng(211)
lay = noise(n, 420, 60, 212)                                       # overlapping strokes start and stop
bristle = .55 * noise(n, 210, 1.15, 213) + .45 * noise(n, 120, 2.6, 214) + .35 * noise(n, 300, 7, 215)
grain = plank(n, n, (.7, .7), 2200, .05, .0046, .05, wander=.012)[1]       # the timber still telegraphs
bump = smooth(.6, 1.2, np.abs(noise(n, 70, 40, 216)))
spot = noise(n, 11, 6, 217) + .30 * noise(n, 1.3, 1.3, 218)
chip = smooth(3.30, 3.42, spot)                                    # knocked to the undercoat
deep = smooth(3.72, 3.84, spot)                                    # and to the wood
fly = smooth(3.9, 4.3, noise(n, 1.7, 1.7, 219))
rub = np.clip(noise(n, 130, 26, 220) - .4, 0, 1.6)
h = .34 * bristle * (.6 + .4 * lay.clip(-1, 1)) + .30 * grain + .9 * noise(n, 40, 24, 221) * .5 - 2.4 * chip - 1.6 * deep
c = np.array([1, 1, 1.]) * (.950 + .010 * bristle + .013 * noise(n, 190, 70, 222))[..., None]
c = c * (1 - np.array([.012, .030, .062]) * (.5 + .5 * np.tanh(noise(n, 150, 90, 223)))[..., None])        # yellowed in patches
c = c * (1 - .035 * rub * np.clip(bristle + .3, 0, 1.5) * .6)[..., None]                                       # grime held by the brush marks
c = c + (np.array([.80, .77, .70]) - c) * (chip * .8)[..., None]
c = c + (np.array([.58, .45, .32]) - c) * deep[..., None]
c = c * (1 - .40 * fly)[..., None]
save('brush', c, h, .47 + .05 * noise(n, 120, 30, 224) + .03 * bristle + .25 * chip + .07 * rub, .40, 82)

# --- linen: plain weave, 128 threads each way. Yarns swell and thin, and are spun from visible fibres
y, x = np.mgrid[0:n, 0:n]
N = 128
k = np.random.default_rng(401)
tid = lambda a: np.floor(a).astype(int) % N
jx = noise(n, 2, 40, 41) * .55 + 1.3 * noise(n, 30, 170, 46)
jy = noise(n, 40, 2, 42) * .55 + 1.3 * noise(n, 170, 30, 47)
u, v = (x + jx) / n * N, (y + jy) / n * N
iu, iv = tid(u), tid(v)
thick = lambda s, ax: np.clip(1 + .17 * (noise(n, 1.0, 46, s) if ax else noise(n, 46, 1.0, s)) + .16 * k.normal(0, 1, N)[iu if ax else iv], .55, 1.6)
def yarn(t, w):
    d = np.abs(t % 1 - .5) * 2 / w
    return np.sqrt(np.clip(1 - d * d, 0, 1))
over = ((np.floor(u) + np.floor(v)) % 2) * 2 - 1
a, b = yarn(u, .96 * thick(43, 1)), yarn(v, .96 * thick(44, 0))
wa = a * (.60 + .40 * over * np.sin(np.pi * (v % 1)))
we = b * (.60 - .40 * over * np.sin(np.pi * (u % 1)))
top = wa > we
h = np.maximum(wa, we)
spin = np.where(top, np.sin(2 * np.pi * (v * 2.1 + u * 1.3)), np.sin(2 * np.pi * (u * 2.1 + v * 1.3)))
fib = np.where(top, noise(n, .55, 3.2, 48), noise(n, 3.2, .55, 49))
shade_u, shade_v = k.normal(0, 1, N)[iu], k.normal(0, 1, N)[iv]
c = .50 + .47 * h ** .8 + .035 * np.where(top, shade_u, shade_v) + .030 * fib * h + .018 * spin * h + .012 * noise(n, 120, 120, 50)
save('linen', np.repeat(c[..., None], 3, -1), h * 2.6 + .16 * fib + .12 * spin * h, .88 + .06 * (1 - h) + .02 * fib, .70, 72, 80)

# --- chunky knit: moss stitch in soft three-ply wool. Fat loops, every row set half a loop on, with small dark wells between
m = 768; cols, rows_ = 16, 20
yk, xk = np.mgrid[0:m, 0:m].astype(float)
u, v = xk / m * cols, (m - 1 - yk) / m * rows_
u = u + .085 * noise(m, 30, 30, 53); v = v + .085 * noise(m, 34, 24, 54)
k = np.random.default_rng(55)
size_ = k.normal(1, .05, (rows_, cols)); hue_ = k.normal(0, 1, (rows_, cols)); lean_ = k.normal(0, .05, (rows_, cols))
h, ply, sid = np.full((m, m), -.9), np.zeros((m, m)), np.zeros((m, m)); asp = cols / rows_
for dv in (-1, 0, 1):
    for du in (-1, 0, 1):
        iv = np.floor(v) + dv; half = .5 * (iv % 2); iu = np.floor(u - half) + du
        px_, py_ = u - half - iu - .5, (v - iv - .5) * asp; q = (iv.astype(int) % rows_, iu.astype(int) % cols)
        t = lean_[q] + .20 * (1 - 2 * (iv % 2)); a_, b_ = px_ * np.cos(t) - py_ * np.sin(t), px_ * np.sin(t) + py_ * np.cos(t)
        b_ = b_ + .30 * a_ * a_                                        # a loop arches over the one below
        d2 = (a_ / (.61 * size_[q])) ** 2 + (b_ / (.445 * size_[q])) ** 2
        z = np.sqrt(np.clip(1 - d2, 0, 1)) - .10 * py_
        on = (z > h) & (d2 < 1); h = np.where(on, z, h)
        ply = np.where(on, np.sin(2 * np.pi * (a_ * 3.1 + b_ * 3.4 * (1 - 2 * (iv % 2)))), ply); sid = np.where(on, hue_[q], sid)
H_ = np.clip(h, -.35, 1.05)
fuzz = noise(m, .9, .9, 52); hair = np.clip(noise(m, 8, .7, 56) - 1.9, 0, 1) + np.clip(noise(m, .7, 8, 57) - 1.9, 0, 1)
c = .46 + .38 * np.clip(H_, 0, 1) ** .7 + .055 * ply * np.clip(H_, 0, 1) + .035 * fuzz + .018 * sid + .07 * hair + .32 * np.minimum(H_, 0)
save('knit', np.repeat(c[..., None], 3, -1), H_ * 9.5 + 1.3 * ply * np.clip(H_, 0, 1) + .5 * fuzz + .9 * hair, .95 - .04 * np.clip(H_, 0, 1), .52, 74, 76)

# --- hand-knotted pile: rows of cut tufts, each leaning its own way
N = 168
k = np.random.default_rng(601)
gx, gy = x / n * N + .20 * noise(n, 16, 16, 61), y / n * N + .16 * noise(n, 40, 9, 62)
best, tid_ = np.full((n, n), 9.), np.zeros((n, n))
ox, oy, br, hi = k.uniform(-.24, .24, (N, N)), k.uniform(-.15, .15, (N, N)), k.normal(0, 1, (N, N)), k.normal(0, 1, (N, N))
ht = np.zeros((n, n))
for i in (-1, 0, 1):
    for j in (-1, 0, 1):
        cx_, cy_ = np.floor(gx) + i, np.floor(gy) + j
        I, J = cx_.astype(int) % N, cy_.astype(int) % N
        d = ((gx - cx_ - .5 - ox[J, I]) / 1.0) ** 2 + ((gy - cy_ - .5 - oy[J, I]) / .92) ** 2 - .05 * hi[J, I]
        on = d < best
        best = np.where(on, d, best); tid_ = np.where(on, br[J, I], tid_); ht = np.where(on, hi[J, I], ht)
z = np.sqrt(np.clip(1 - best / .55, 0, 1))
strand = noise(n, .8, .8, 63)
lie = noise(n, 60, 45, 64)                                          # brushed one way here, the other there
c = .50 + .34 * z + .045 * tid_ + .055 * strand + .012 * lie
save('pile', np.repeat(c[..., None], 3, -1), 2.6 * z + .45 * ht + .8 * strand + 1.6 * lie, np.full((n, n), .97), .52, 70, 74)

# --- moulded ABS: fine spark-eroded grain, a little yellowing
m = 512
h = noise(m, 1.5, 1.5, 71) * .6 + noise(m, 3.4, 3.4, 72) * .4
c = np.ones((m, m, 3)) * (.965 + .012 * noise(m, 60, 60, 73) + .007 * noise(m, 1.2, 1.2, 74))[..., None]
c = c * np.array([1, .992, .965])
save('abs', c, h, .47 + .05 * noise(m, 4, 4, 75) + .04 * noise(m, 60, 60, 76), .34, 82)

# --- brushed metal, handled: fine directional scratches, a few deeper ones, finger marks
h = noise(m, 90, .7, 81) + .5 * noise(m, 22, .6, 82)
deep = np.clip(noise(m, 26, .55, 83) - 2.5, 0, 1); smudge = np.clip(noise(m, 36, 30, 84), 0, 2)
save('metal', np.ones((m, m, 3)) * (.925 + .020 * h - .06 * deep - .025 * smudge)[..., None], h * .5 - 1.5 * deep, .32 + .035 * h + .07 * smudge + .15 * deep, .25, 80)

# --- uncoated paper
h = noise(m, 2.4, 2.4, 91) + .6 * noise(m, 14, 2, 92)
save('paper', np.ones((m, m, 3)) * (.955 + .012 * noise(m, 1.6, 1.6, 93))[..., None], h * .6, .88 + .02 * h, .24, 80)
