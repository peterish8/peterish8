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
HONEY = [(0, hexc('d3a062')), (.28, hexc('b67c45')), (.50, hexc('925b30')), (.76, hexc('5e371f')), (1, hexc('2e1a11'))]
WALNUT = [(0, hexc('a87c55')), (.30, hexc('835a3b')), (.52, hexc('61402a')), (.78, hexc('3c2619')), (1, hexc('1f130d'))]

# --- floor: a library of sixteen 125 mm x 2 m boards, one to a row. room.floor() lays each board of the
# room from its own row, so no two neighbours repeat. A board begins at u = 0 (rows 10..15 hold two, the second
# at u = 1.1 m), and its butt joint, end nails and dirt are drawn there. Rows 11..15 are the walked-on ones
n, m = 2048, 128
col, hgt, rough = np.zeros((n, n, 3)), np.zeros((n, n)), np.zeros((n, n))
k = np.random.default_rng(5)
px = 2.0 / n
# (depth, offset): cathedral, rift and quarter sawn boards mixed as they come out of a pack
SAWN = [(.020, .01), (.034, .05), (.012, -.012), (.05, .12), (.028, -.03), (.09, .02), (.016, .025), (.03, .16), (.045, -.02), (.024, .0),
        (.018, -.02), (.04, .07), (.026, .012), (.014, .0), (.06, -.10), (.032, -.01)]
for b in range(16):
    cuts = [0, n] if b < 10 else [0, round(1.1 / px), n]
    for s, (x0, x1) in enumerate(zip(cuts, cuts[1:])):
        L = x1 - x0
        dp, of = SAWN[(b + 7 * s) % 16]
        T, Hh, Pp = plank(n, m, (2.0, .125), 300 + 31 * b + 11 * s, dp, k.uniform(.0026, .0042), of, knots=[0, 1, 0, 2, 0, 1][b % 6] if not s else 1, wander=.006 + .3 * dp)
        T, Hh = T[:, :L], Hh[:, :L]
        v = (np.arange(m) + .5)[:, None] * px
        u = (np.arange(L) + .5)[None] * px
        worn = b > 10
        side = np.minimum(v, .125 - v)
        # Hand-laid edges are never quite straight
        side = side + .00028 * noise(n, 90, 400, 900 + b, m)[:, :L]
        end = u
        e = np.minimum(side, end)
        gap = smooth(.0004, .0016, e)                       # the open joint
        ease = smooth(.0003, .0040, e)                      # its rounded shoulders
        dirt = np.exp(-e / .0055) * np.clip(.55 + .30 * noise(n, 60, 3, 930 + b, m)[:, :L], 0, 1.3)
        c = ramp(T + k.normal(0, .025), HONEY)
        # Varnish yellows unevenly; long since rubbed off where people walk
        fade = np.clip(.5 + .33 * noise(n, 170, 26, 960 + b, m)[:, :L], 0, 1)
        if worn:
            pale = c.mean(-1, keepdims=True) * np.array([1.16, 1.0, .80])
            c = c + (pale - c) * (.30 * fade)[..., None]
        c = c * (1 - .34 * dirt)[..., None]
        # Oval nails, punched and stopped, near each end and over a joist
        nail = np.zeros((m, L))
        for nx in ([.022, .47, .94, 1.41, 1.88] if x1 - x0 > 1200 else [.022, .47]):
            for ny in (.026, .099):
                d = np.hypot(u - nx - k.normal(0, .003), v - ny - k.normal(0, .002))
                nail = np.maximum(nail, 1 - smooth(.0013, .0023, d))
        c = c * (1 - .62 * nail)[..., None]
        grit = np.array([.050, .036, .026])
        c = c * gap[..., None] + grit * (1 - gap)[..., None]
        rows, dst = slice(b * m, b * m + m), slice(x0, x1)
        col[rows, dst] = c
        hgt[rows, dst] = 3.4 * ease + 1.05 * Hh - .9 * nail + .35 * noise(n, 300, 34, 990 + b, m)[:, :L]
        rough[rows, dst] = (.40 if not worn else .47) + .10 * np.clip(Pp[:, :L], 0, 1) + .07 * (T - .4) + .34 * (1 - gap) + .16 * dirt + (.17 * fade if worn else .05 * fade)
# Scuffs and hairline scratches: short, faint, mostly along the walk
mask = np.repeat([.35 if b <= 10 else 1. for b in range(16)], m)[:, None]
scr = np.clip(noise(n, 34, .55, 79) - 2.35, 0, 1) + np.clip(noise(n, .6, 16, 80) - 2.7, 0, 1) * .8
swirl = np.clip(noise(n, 26, 7, 81) * .5 + noise(n, 3, 1.4, 82) * .5 - .62, 0, 1) * np.clip(noise(n, 110, 70, 83) - .3, 0, 1.4)
rough += mask * (.30 * scr + .16 * swirl) + .018 * noise(n, 2.2, 1.2, 78)
col *= (1 + mask * (.16 * scr + .05 * swirl))[..., None]
hgt -= mask * .35 * scr
save('floor', col, hgt, rough, .40, 80, 84)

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

# --- rolled emulsion on old plaster: orange peel from the roller, the trowel's slow waves under it
peel = noise(n, 1.7, 1.9, 11) + .75 * noise(n, 3.4, 3.8, 12)
nap = np.clip(1 + .22 * noise(n, 60, 170, 17), .4, 1.7)           # each pass leaves a heavier or lighter nap
bumps = np.clip(peel, -1.1, 3) * nap
nib = np.clip(noise(n, 1.5, 1.5, 18) - 3.05, 0, 1) * 4              # dust caught in the paint
h = .30 * bumps + 1.7 * noise(n, 85, 85, 13) + .30 * noise(n, 22, 26, 19) + nib
c = .955 + .014 * noise(n, 120, 150, 14) + .004 * noise(n, 14, 60, 15) + .008 * np.clip(peel, -2, 2)
save('plaster', np.repeat(c[..., None], 3, -1), h, .80 + .045 * noise(n, 60, 110, 16) - .030 * np.clip(peel, -1.5, 2), .36, 80)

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

# --- chunky knit: every stitch is two leaning legs of a three-ply yarn that tuck under the row above
cols, rows_ = 20, 26
u, v = x / n * cols, (n - 1 - y) / n * rows_
u = u + .045 * noise(n, 26, 26, 53); v = v + .06 * noise(n, 26, 26, 54)
h, ply, sid = np.full((n, n), -.2), np.zeros((n, n)), np.zeros((n, n))
asp = (n / rows_) / (n / cols)
k = np.random.default_rng(55)
size_ = k.normal(1, .055, (rows_, cols)); hue_ = k.normal(0, 1, (rows_, cols))
for dv in (-1, 0, 1):
    for leg in (-1, 1):
        iv = np.floor(v) + dv
        px_, py_ = (u % 1) - .5 - leg * .235, (v - iv - .62) * asp
        tilt = leg * .46
        q, w_ = px_ * np.cos(tilt) - py_ * np.sin(tilt), px_ * np.sin(tilt) + py_ * np.cos(tilt)
        q = q - leg * .16 * w_ * w_                                   # each leg bows outwards
        s_ = size_[iv.astype(int) % rows_, np.floor(u).astype(int) % cols]
        d2 = (q / (.235 * s_)) ** 2 + (w_ / .74) ** 4
        z = np.sqrt(np.clip(1 - d2, 0, 1)) - .34 * w_                 # the foot is on top, the head tucks in
        on = (z > h) & (d2 < 1)
        h = np.where(on, z, h); ply = np.where(on, np.sin(2 * np.pi * (w_ * 2.7 + leg * q * 2.2)), ply)
        sid = np.where(on, hue_[iv.astype(int) % rows_, np.floor(u).astype(int) % cols], sid)
H_ = np.clip(h, -.1, 1.1)
fuzz = noise(n, 1.0, 1.0, 52); hair = np.clip(noise(n, 9, .7, 56) - 2.1, 0, 1) + np.clip(noise(n, .7, 9, 57) - 2.1, 0, 1)
c = .30 + .52 * np.clip(H_, 0, 1) ** .8 + .060 * ply * H_ + .035 * fuzz + .015 * sid + .06 * hair
save('knit', np.repeat(c[..., None], 3, -1), H_ * 13 + 1.7 * ply * np.clip(H_, 0, 1) + .55 * fuzz + 1.0 * hair, .95 - .04 * H_, .50, 76, 78)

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
c = .50 + .34 * z + .045 * tid_ + .055 * strand + .035 * lie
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
