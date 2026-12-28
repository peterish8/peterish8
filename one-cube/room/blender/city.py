"""The neighbourhood outside the window.

A detailed street is modelled here (window reveals, rooms behind the glass, ironwork, roof clutter,
trees, cars) and path traced once. What the page draws is a light stand-in: a few thousand quads that
carry the picture. Each texel of the atlas is one ray, shot from where a visitor stands at the glass
through its own spot on a stand-in quad into the detailed scene. So reveals, railings, reflections
and leaves look right from the room, and the quads still slide past each other as you walk.

python city.py OUTDIR [samples]   ->  city.npz (quads, uv) and city.npy (linear colour atlas)
OUTDIR needs the files sky.py writes.
"""
import sys, os, math, random, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sky as SKY

GROUND = -17.0
EYE = np.array([-1.95, .60, 1.60])
S = int(os.environ.get('CITY_S', 2048))
QUADS = 6000
PAD = 2                # texels of overscan round each picture, for the smaller mip levels
R = random.Random(21)
UP = np.array([0, 0, 1.0])
# Places a visitor can stand; a stand-in quad nobody can see through the window is dropped
STAND = [(-2.27, -.15), (-2.27, .65), (-2.27, 1.45), (-1.5, .1), (-1.5, 1.3), (-.4, -.2), (.55, -.75), (2.05, -1.8), (1.0, 1.0), (.2, 1.8), (-1.2, -1.6), (2.2, .3)]


def lin(h):
    if not isinstance(h, str):
        return np.array(h, float)
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def jit(c, r, a=.08):
    return np.clip(lin(c) * (1 + r.uniform(-a, a)) * np.array([1 + r.uniform(-a, a) * .4, 1, 1 + r.uniform(-a, a) * .4]), .003, .92)


# ---------------------------------------------------------------- detailed scene

bags = {}             # (layer, material) -> lists of quads


class Frame:
    """Local axes: s along a wall, n out of it, t up."""
    def __init__(self, o, u=(0, 1, 0), n=(1, 0, 0), t=UP, layer='base'):
        self.o, self.M, self.layer = np.array(o, float), np.array([u, n, t], float), layer

    def pts(self, a):
        return self.o + np.asarray(a, float) @ self.M

    def at(self, s, n, t, layer=None):
        f = Frame(self.pts((s, n, t)), *self.M, layer or self.layer); return f

    def turn(self, a):
        c, s = math.cos(a), math.sin(a); m = self.M
        return Frame(self.o, m[0] * c + m[1] * s, m[1] * c - m[0] * s, m[2], self.layer)


WORLD = Frame((0, 0, 0), (1, 0, 0), (0, 1, 0))


def quads(F, mat, V, col, dirt=0, uv=None):
    """V (n,4,3) in local axes; col one colour, or per quad, or per corner."""
    V = np.asarray(V, float).reshape(-1, 4, 3); n = len(V)
    c = np.broadcast_to(np.asarray(col, float).reshape((1, 1, 3) if np.ndim(col) == 1 else (n, 1, 3) if np.ndim(col) == 2 else (n, 4, 3)), (n, 4, 3))
    k = np.empty((n, 4, 4), np.float32); k[..., :3] = c; k[..., 3] = dirt
    if uv is None:
        uv = V[..., [0, 2]] + V[..., 1:2] * np.array([1, 0])
    b = bags.setdefault((F.layer, mat), [[], [], []])
    b[0].append(F.pts(V).astype(np.float32)); b[1].append(k); b[2].append(np.asarray(uv, np.float32).reshape(n, 4, 2))


def box(F, mat, s0, s1, n0, n1, t0, t1, col, skip='', dirt=0):
    c = np.array([(s, n, t) for t in (t0, t1) for n in (n0, n1) for s in (s0, s1)], float)
    f = [i for i, k in enumerate(('+s', '-s', '+n', '-n', '+t', '-t')) if k not in skip]
    # Corner order: s fastest, then n, then t
    idx = np.array([[1, 3, 7, 5], [2, 0, 4, 6], [3, 2, 6, 7], [0, 1, 5, 4], [4, 5, 7, 6], [2, 3, 1, 0]])[f]
    quads(F, mat, c[idx], col, dirt)


def rod(F, mat, a, b, r, col):
    """Square bar between two points."""
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d); d /= max(L, 1e-9)
    p = np.cross(d, (0, 0, 1.0) if abs(d[2]) < .9 else (1.0, 0, 0)); p /= np.linalg.norm(p); q = np.cross(d, p)
    c = [a + (i * p + j * q) * r for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; e = [x + d * L for x in c]
    quads(F, mat, [[c[i], c[(i + 1) % 4], e[(i + 1) % 4], e[i]] for i in range(4)], col)


def tube(F, mat, s, n, t0, t1, r0, r1, col, k=14, cap=True, dirt=0):
    a = np.linspace(0, 2 * math.pi, k + 1); c, d = np.cos(a), np.sin(a)
    V = [[(s + r0 * c[i], n + r0 * d[i], t0), (s + r0 * c[i + 1], n + r0 * d[i + 1], t0), (s + r1 * c[i + 1], n + r1 * d[i + 1], t1), (s + r1 * c[i], n + r1 * d[i], t1)] for i in range(k)]
    if cap:
        V += [[(s, n, t1), (s + r1 * c[i], n + r1 * d[i], t1), (s + r1 * c[(i + 1)], n + r1 * d[(i + 1)], t1), (s, n, t1)] for i in range(k)]
    uv = [[(r0 * a[i], t0), (r0 * a[i + 1], t0), (r0 * a[i + 1], t1), (r0 * a[i], t1)] for i in range(k)] + [[(0, 0)] * 4] * (k if cap else 0)
    quads(F, mat, V, col, dirt, uv)


WARM = [(1, .60, .26), (1, .68, .36), (1, .54, .20), (1, .78, .52), (1, .64, .30), (1, .84, .60)]


def room_box(F, r, w, h, t0, lit, full=True, lim=(-9, 9, 9, 9)):
    """The room behind a window, lit by hand so that it costs no light paths: walls, lamp, a few things."""
    W_, D_, H = max(w + r.uniform(.8, 2.2), 2.6), r.uniform(3.2, 4.6), 2.75
    D_, H = min(D_, lim[2]), min(H, lim[3]); s0 = -W_ / 2 + r.uniform(-.4, .4); s1 = min(s0 + W_, lim[1]); s0 = max(s0, lim[0]); W_ = s1 - s0; b0 = t0 - (r.uniform(.75, .9) if H > 2 else .05); n1 = -.16; n0 = n1 - D_
    wall = jit(r.choice(['#d9cdb4', '#c7b79b', '#9fb0a6', '#c98f6b', '#b7b9bd', '#d8b98a', '#8d9f9a', '#e3dccb']), r)
    lamp = np.array([r.uniform(s0 + .3, s1 - .3), n1 - r.uniform(.4, .8) * D_, b0 + min(H - .3, r.choice([2.05, 2.2, 1.35, 1.5]))])
    tint = np.array(r.choice(WARM)); power = r.uniform(1.8, 3.5) if lit else 0
    def lum(P, N, alb):
        d = lamp - P; q = (d ** 2).sum(-1)
        e = power * np.maximum((d * N).sum(-1), 0) / np.maximum(q, .05) ** 1.5 * .9 + power * .085
        day = .10 * np.exp(-(n1 - P[..., 1]) / 1.5) * np.clip(1.2 - (P[..., 2] - b0) / 4, .3, 1.2)
        return alb * (e[..., None] * tint + day[..., None] * np.array([.75, .85, 1.0]))
    def pane(o, u, v, N, alb, k=5):
        g = np.linspace(0, 1, k + 1); o, u, v, N = (np.array(x, float) for x in (o, u, v, N))
        P = lambda i, j: o + g[i] * u + g[j] * v
        V = np.array([[P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)] for i in range(k) for j in range(k)])
        quads(F, 'glow', V, lum(V, N, alb))
    k = 5 if full else 2
    pane((s0, n0, b0), (W_, 0, 0), (0, 0, H), (0, 1, 0), wall, k)
    pane((s0, n0, b0), (0, D_, 0), (0, 0, H), (1, 0, 0), wall * .95, k); pane((s1, n0, b0), (0, D_, 0), (0, 0, H), (-1, 0, 0), wall * .95, k)
    pane((s0, n0, b0 + H), (W_, 0, 0), (0, D_, 0), (0, 0, -1), np.array([.72, .70, .66]), k); pane((s0, n0, b0), (W_, 0, 0), (0, D_, 0), (0, 0, 1), lin('#6d4a30'), k)
    def thing(a0, a1, c0, c1, z0, z1, col):
        c = np.array([(s, n, t) for t in (z0, z1) for n in (c0, c1) for s in (a0, a1)], float)
        idx = np.array([[1, 3, 7, 5], [2, 0, 4, 6], [3, 2, 6, 7], [4, 5, 7, 6]]); N = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, 0, 1.0]])
        V = c[idx]; quads(F, 'glow', V, lum(V, N[:, None], lin(col)))
    if not full:
        return
    # Cupboard or shelf, pictures, table; what is not lit reads as shape only
    x = r.uniform(s0 + .1, s1 - 1.3)
    thing(x, x + r.uniform(.8, 1.2), n0, n0 + .38, b0, b0 + r.uniform(1.2, 2.1), r.choice(['#5b3b25', '#b9ab93', '#7a5638', '#39474a']))
    if r.random() < .6:
        for j in range(3):
            z = b0 + .5 + j * .42
            for i in range(9):
                thing(x + .08 + i * .085, x + .08 + i * .085 + .07, n0 + .38, n0 + .44, z, z + r.uniform(.2, .33), r.choice(['#a4442f', '#d7c79c', '#2e5a63', '#c7923e', '#56603c', '#8a8580']))
    for _ in range(r.randint(1, 3)):
        p, q, a = r.uniform(s0 + .2, s1 - .8), b0 + r.uniform(1.35, 1.7), r.uniform(.3, .65)
        thing(p, p + a, n0, n0 + .03, q, q + a * r.uniform(.7, 1.3), '#2b241d'); thing(p + .04, p + a - .04, n0 + .03, n0 + .035, q + .04, q + a * .68, r.choice(['#dfd3b8', '#6f93a0', '#c56a44', '#8a9a6a']))
    p = r.uniform(s0 + .2, s1 - 1.5); q = n1 - r.uniform(1.2, 2.2)
    thing(p, p + 1.3, q - .8, q, b0 + .68, b0 + .74, '#8a5f3a')
    if lit:
        c = tint * power * 1.9
        a, b = (.16, .20) if lamp[2] - b0 > 1.8 else (.15, .24)
        tube(F, 'glow', lamp[0], lamp[1], lamp[2] - b / 2, lamp[2] + b / 2, a, a * .62, c, 8)
        if lamp[2] - b0 > 1.8:
            rod(F, 'glow', (lamp[0], lamp[1], lamp[2]), (lamp[0], lamp[1], b0 + H), .008, (.02, .02, .02))


def cloth_strip(F, s0, s1, n, t0, t1, col, r, glow=0, fold=.075, gather=0):
    """Hanging cloth with folds. Lit from behind it glows a little."""
    k = max(4, int((s1 - s0) / fold) * 2); x = np.linspace(s0, s1, k + 1); d = np.where(np.arange(k + 1) % 2, .022, -.022) * r.uniform(.7, 1.2) + np.array([r.uniform(-.006, .006) for _ in range(k + 1)])
    V = [[(x[i], n + d[i], t0), (x[i + 1], n + d[i + 1], t0), (x[i + 1], n + d[i + 1] * .8, t1), (x[i], n + d[i] * .8, t1)] for i in range(k)]
    quads(F, 'cloth', V, col)
    if glow:
        V = [[(a, b - .004, c) for a, b, c in q] for q in V]
        quads(F, 'glow', [[(a, b + .008, c) for a, b, c in q] for q in V], [np.asarray(col) * np.array([1, .62, .30]) * glow * (.75 + .25 * (i % 2)) for i in range(k)])


def window(F, r, w, h, st, lit, lod=0, lim=(-9, 9, 9, 9)):
    """One opening, origin at the middle of its foot on the wall face."""
    rev, fr, trim = st.get('reveal', .16), lin(st['frame']), lin(st['trim'])
    rc = trim if st.get('surround') else lin(st['col']) * .95
    a, b = -w / 2, w / 2
    quads(F, 'paint', [[(a, 0, 0), (a, -rev, 0), (a, -rev, h), (a, 0, h)], [(b, -rev, 0), (b, 0, 0), (b, 0, h), (b, -rev, h)], [(a, -rev, h), (b, -rev, h), (b, 0, h), (a, 0, h)], [(a, 0, 0), (b, 0, 0), (b, -rev, 0), (a, -rev, 0)]], rc, .25)
    # Sill with a drip, lintel by style
    box(F, 'paint', a - .09, b + .09, -.02, .085, -.09, 0, jit(trim, r, .05), '-n', .35)
    hd = st.get('head', 'stone')
    if hd == 'stone':
        box(F, 'paint', a - .12, b + .12, 0, .025, h, h + .21, jit(trim, r, .05), '-n', .3)
    elif hd == 'hood':
        box(F, 'paint', a - .14, b + .14, 0, .07, h + .10, h + .20, trim, '-n', .3); box(F, 'paint', a - .20, b + .20, 0, .17, h + .20, h + .27, trim, '-n', .5)
        if lod == 0:
            for x in (a - .1, b):
                box(F, 'paint', x, x + .1, 0, .12, h - .05, h + .20, trim * .92, '-n', .3)
    elif hd == 'arch' and lod < 2:
        k = max(7, int(w / .085)); e = np.linspace(-.42, .42, k)
        for i, q in enumerate(e):
            x = q / .42 * (w / 2 + .02); z = .10 * (1 - (q / .42) ** 2)
            V = [(x - .034, .012, h + z - .02), (x + .034, .012, h + z - .02), (x + .034 + q * .24, .012, h + z + .24), (x - .034 + q * .24, .012, h + z + .24)]
            quads(F, 'paint', [V], lin(st['col']) * r.uniform(.62, .95), .2)
    if st.get('surround') and lod < 2:
        for x0, x1 in ((a - .13, a), (b, b + .13)):
            box(F, 'paint', x0, x1, 0, .035, 0, h + (.1 if hd == 'hood' else 0), trim, '-n', .3)
    n = -rev + .02
    m = 'paint'
    def bar(s0, s1, t0, t1, d=0, e=.045):
        box(F, m, s0, s1, n - .06 + d, n - .06 + d + e, t0, t1, fr, '-n', .15)
    bar(a, a + .06, 0, h, 0, .07); bar(b - .06, b, 0, h, 0, .07); bar(a, b, 0, .07, 0, .07); bar(a, b, h - .07, h, 0, .07)
    kind = st.get('sash', 'sash')
    mid = h * r.choice([.5, .5, .5, .52])
    up = r.uniform(.12, .5) if kind == 'sash' and r.random() < .13 else 0
    g = n - .055
    if kind == 'sash':
        bar(a, b, mid - .03, mid + .03, .01)
        if lod == 0 and st.get('lites'):
            c = st['lites']
            for i in range(1, c):
                x = a + w * i / c; bar(x - .012, x + .012, mid, h, .005, .03)
            if c > 2:
                bar(a, b, (mid + h) / 2 - .012, (mid + h) / 2 + .012, .005, .03)
        if up:
            bar(a + .05, b - .05, up, up + .06, -.03); bar(a + .05, b - .05, mid + up * .6, mid + up * .6 + .05, -.03)
        gl = [(a, b, mid, h, g), (a, b, up, mid, g - .02)]
        if w > 1.6:
            for x in ((0,) if w < 2.2 else (-w / 6, w / 6)):
                bar(x - .05, x + .05, 0, h, 0, .07)
    else:
        for x in ((0,) if w < 1.7 else (-w / 6, w / 6)):
            bar(x - .035, x + .035, 0, h, 0, .055)
        q = h * .74
        if h > 1.7:
            bar(a, b, q - .03, q + .03, .004, .05)
        if lod == 0:
            for x in ((a / 2, b / 2) if st.get('lites') else ()):
                bar(x - .010, x + .010, 0, h, .004, .03)
        gl = [(a, 0, 0, h, g), (0, b, 0, h, g)]
    quads(F, 'glass', [[(s0, d, t0), (s1, d, t0), (s1, d + r.uniform(-.006, .006), t1), (s0, d + r.uniform(-.006, .006), t1)] for s0, s1, t0, t1, d in gl], (1, 1, 1))
    # Curtains and blinds: no two neighbours agree
    c = r.random(); cn = n - .12; gw = r.uniform(.25, .6) if lit else 0
    col = jit(r.choice(['#e6dfd0', '#e9e4da', '#d8c6a4', '#c9b79a', '#b86850', '#7f9a97', '#c79a4c', '#cfd3cf', '#a9b6a0']), r)
    if lod < 2:
        if c < .30:
            q = r.uniform(.16, .32) * w
            cloth_strip(F, a, a + q, cn, .02, h, col, r, gw); cloth_strip(F, b - q * r.uniform(.7, 1.2), b, cn, .02, h, col, r, gw)
        elif c < .48:
            q = r.uniform(.25, .85); box(F, 'cloth', a + .03, b - .03, cn - .005, cn, h * (1 - q), h, col, '-n')
            if gw:
                quads(F, 'glow', [[(a + .03, cn + .003, h * (1 - q)), (b - .03, cn + .003, h * (1 - q)), (b - .03, cn + .003, h), (a + .03, cn + .003, h)]], col * np.array([1, .6, .28]) * gw)
        elif c < .60:
            cloth_strip(F, a, b, cn, .02, h, col, r, gw * .9, .09)
        elif c < .72 and lod == 0:
            q = r.uniform(.4, 1.0); k = int(h * q / .055)
            for i in range(k):
                z = h - .05 - i * .055
                quads(F, 'cloth', [[(a + .04, cn, z), (b - .04, cn, z), (b - .04, cn - .03, z + .035), (a + .04, cn - .03, z + .035)]], col * .9)
        elif c < .78:
            cloth_strip(F, a, b, cn, .02, h * .46, col, r, gw)
    room_box(F.at(0, -rev, 0), r, w, h, 0, lit, lod == 0, lim)
    if lod == 0:
        if r.random() < st.get('ac', .06) and w < 1.5:
            box(F, 'paint', -.33, .33, -.1, .32, .02, .42, lin('#b9b5a8'), '', .5)
            for i in range(9):
                box(F, 'paint', -.29, .29, .32, .326, .06 + i * .037, .075 + i * .037, lin('#6c6a63'), '-n')
        elif r.random() < st.get('pots', .10):
            planter(F, r, a + .05, b - .05, -.02, .17, .0)
    if st.get('shutters') and lod < 2:
        q = w / 2 * .98
        sc = jit(st['shutters'], r, .06)
        for s in (-1, 1):
            if r.random() < .12:
                continue
            x0 = b if s > 0 else a - q
            box(F, 'paint', x0, x0 + q, .01, .05, .0, h, sc, '-n', .3)
            if lod == 0:
                for i in range(int(h / .07) - 2):
                    z = .09 + i * .07
                    if abs(z - h / 2) > .06:
                        quads(F, 'paint', [[(x0 + .06, .052, z), (x0 + q - .06, .052, z), (x0 + q - .06, .068, z + .045), (x0 + .06, .068, z + .045)]], sc * .8)


def planter(F, r, s0, s1, n0, n1, t0, big=1.0):
    box(F, 'paint', s0, s1, n0, n1, t0, t0 + .17 * big, jit(r.choice(['#9c5a3a', '#6d4b33', '#59665f', '#b98a5a']), r), '', .4)
    k = int((s1 - s0) * 90 * big); g = lin(r.choice(['#5e7a34', '#48692f', '#7d8f45', '#4d7350']))
    V, C = [], []
    fl = r.choice([None, '#c8402e', '#d98aa0', '#e2b13c', None])
    for i in range(k):
        p = np.array([r.uniform(s0, s1), r.uniform(n0, n1 + .06), t0 + .15 * big + abs(r.gauss(0, .13 * big))]); a, b = r.uniform(0, 6.28), r.uniform(-.7, .9); q = r.uniform(.03, .06) * (1 + big) / 2
        u = np.array([math.cos(a), math.sin(a), b]) * q; v = np.array([-math.sin(a), math.cos(a), r.uniform(-.5, .5)]) * q * .6
        V.append([p - u, p - v, p + u, p + v]); C.append(lin(fl) if fl and r.random() < .22 else g * r.uniform(.6, 1.5))
    quads(F, 'leaf', V, C)


def wall(F, mat, col, W, H, holes, soot=1.0):
    """Wall skin round its openings. Rain stains hang below sills and under the top."""
    xs = {0, W}; zs = {0, H, max(H - 1.3, .1), min(1.4, H * .5)}
    for a, b, c, d in holes:
        xs |= {a, b, max(a - .1, 0), min(b + .1, W)}; zs |= {c, d, max(c - 1.5, 0)}
    xs = sorted(xs); zs = sorted(zs)
    ho = np.array(holes, float).reshape(-1, 4); V, D = [], []
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if x1 - x0 < 1e-4:
            continue
        hx = ho[(ho[:, 0] < (x0 + x1) / 2) & (ho[:, 1] > (x0 + x1) / 2)]
        sx = ho[(ho[:, 0] - .101 < (x0 + x1) / 2) & (ho[:, 1] + .101 > (x0 + x1) / 2)]
        for j in range(len(zs) - 1):
            z0, z1 = zs[j], zs[j + 1]; m = (z0 + z1) / 2
            if z1 - z0 < 1e-4 or len(hx) and ((hx[:, 2] < m) & (hx[:, 3] > m)).any():
                continue
            q = sx[(sx[:, 2] >= z1 - 1e-6) & (sx[:, 2] - 1.5 < m)]
            f = (lambda z: .85 * max(0, 1 - (q[:, 2].min() - z) / 1.5)) if len(q) else (lambda z: 0)
            g = lambda z: min(1, f(z) + .75 * max(0, 1 - (H - z) / 1.3) + .7 * max(0, 1 - z / 1.4))
            V.append([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)]); D.append([g(z0), g(z0), g(z1), g(z1)])
    quads(F, mat, V, lin(col), np.array(D) * soot)


def scribble(F, r, s0, s1, n, t0, t1, col):
    """Lettering nobody can read: strokes with the rhythm of a word."""
    x = s0; h = t1 - t0
    while x < s1 - h * .4:
        if r.random() < .16:
            x += h * .5; continue
        w = h * r.uniform(.45, .75); e = h * .13
        for _ in range(r.randint(2, 3)):
            k = r.random()
            if k < .5:
                p = x + r.choice([0, w - e]); box(F, 'paint', p, p + e, n, n + .02, t0, t0 + h * r.choice([1, 1, .7]), col, '-n')
            else:
                p = t0 + r.choice([0, h / 2, h - e]); box(F, 'paint', x, x + w, n, n + .02, p, p + e, col, '-n')
        x += w + h * .2


def shop(F, r, W, H, st, door=False):
    """Shop front W wide: fascia, plate glass over a lit window full of goods, sometimes an awning."""
    c = lin(r.choice(['#23403f', '#5a2420', '#2a3240', '#3c3a34', '#6b4a24', '#1f3a2b'])); g = r.random
    lit = g() < .8; hw = W / 2
    box(F, 'paint', -hw, hw, 0, .14, H - .75, H - .12, c, '-n', .25); box(F, 'paint', -hw - .05, hw + .05, 0, .24, H - .12, H - .03, c * .8, '-n', .4)
    q = W * r.uniform(.45, .8); scribble(F, r, -q / 2, q / 2, .14, H - .58, H - .30, lin(r.choice(['#e8d9b0', '#d8a23c', '#dfe3dc', '#c8452e'])))
    for x in (-hw, hw - .14):
        box(F, 'paint', x, x + .14, 0, .10, 0, H - .75, c, '-n', .3)
    d0 = hw - .14 - 1.0 if g() < .5 else -hw + .14
    box(F, 'paint', -hw + .14, hw - .14, -.10, .04, 0, .55, c, '-n', .4)
    quads(F, 'glass', [[(-hw + .14, -.06, .55), (hw - .14, -.06, .55), (hw - .14, -.06, H - .75), (-hw + .14, -.06, H - .75)]], (1, 1, 1))
    for x in np.linspace(-hw + .14, hw - .14, max(2, int(W / 1.5)) + 1)[1:-1]:
        box(F, 'paint', x - .03, x + .03, -.08, 0, .5, H - .75, c * .9, '-n')
    box(F, 'paint', d0, d0 + 1.0, -.09, -.02, 0, 2.25, c * 1.3, '-n', .3); quads(F, 'glow', [[(d0 + .15, -.015, .9), (d0 + .85, -.015, .9), (d0 + .85, -.015, 2.05), (d0 + .15, -.015, 2.05)]], np.array([1, .62, .3]) * (.5 if lit else .02))
    t = np.array(r.choice(WARM[:5])); p = r.uniform(.9, 1.6) if lit else .03
    n0 = -2.6; a, b = -hw + .1, hw - .1; top = H - .6
    V = [[(a, n0, 0), (b, n0, 0), (b, n0, top), (a, n0, top)], [(a, -.1, 0), (a, n0, 0), (a, n0, top), (a, -.1, top)], [(b, n0, 0), (b, -.1, 0), (b, -.1, top), (b, n0, top)], [(a, n0, top), (b, n0, top), (b, -.1, top), (a, -.1, top)], [(a, -.1, .5), (b, -.1, .5), (b, n0, .5), (a, n0, .5)]]
    quads(F, 'glow', V, [t * p * k for k in (.62, .45, .45, .9, .35)])
    for row in range(3):
        for i in range(int(W / .24)):
            x = a + .1 + i * .24
            if g() < .8:
                z = .5 + row * .62; w = r.uniform(.12, .21); h = r.uniform(.15, .45); n = n0 + .5 if row else -.7
                quads(F, 'glow', [[(x, n, z), (x + w, n, z), (x + w, n, z + h), (x, n, z + h)]], lin(r.choice(['#c8402e', '#e2b13c', '#2f7f80', '#e8dfc8', '#6b8a3a', '#a4552e', '#dfa0a0', '#40566b'])) * t * p * 1.1)
    if st.get('awning', g() < .6):
        o, z = r.uniform(1.0, 1.45), H - .8; k = max(4, round(W / .32)); x = np.linspace(-hw, hw, k + 1)
        c1, c2 = lin(r.choice(['#b5432f', '#2f6f70', '#d29a3a', '#6b7f4a', '#354a63'])), lin('#e6dcc6')
        if g() < .35:
            c2 = c1 * .93
        V = [[(x[i], o, z - .62), (x[i + 1], o, z - .62), (x[i + 1], .1, z), (x[i], .1, z)] for i in range(k)] + [[(x[i], o + .004, z - .80 - .03 * (i % 2)), (x[i + 1], o + .004, z - .80 - .03 * (i % 2)), (x[i + 1], o, z - .62), (x[i], o, z - .62)] for i in range(k)]
        quads(F, 'cloth', V, [c1 if i % 2 else c2 for i in range(k)] * 2)
        rod(F, 'metal', (-hw, .1, z - .9), (-hw, o, z - .62), .014, (.05, .05, .05)); rod(F, 'metal', (hw, .1, z - .9), (hw, o, z - .62), .014, (.05, .05, .05))


def front_door(F, r, st):
    c = lin(r.choice(['#2d4a3c', '#6a2a20', '#2a3a55', '#4a3524', '#8a6a34'])); t = lin(st['trim'])
    for x in (-.85, .6):
        box(F, 'paint', x, x + .25, 0, .12, 0, 2.95, t, '-n', .5)
    box(F, 'paint', -.95, .95, 0, .22, 2.95, 3.2, t, '-n', .5)
    box(F, 'paint', -.6, .6, -.25, -.2, 0, 2.3, c, '-n', .3); quads(F, 'glow', [[(-.55, -.2, 2.36), (.55, -.2, 2.36), (.55, -.2, 2.9), (-.55, -.2, 2.9)]], np.array([1, .6, .28]) * 1.1)
    for x in (-.5, .06):
        for z, h in ((.25, .75), (1.15, .95)):
            box(F, 'paint', x, x + .44, -.2, -.185, z, z + h, c * .8, '-n', .2)
    for i in range(3):
        box(F, 'paint', -.95, .95, 0, .9 - i * .3, i * .16, (i + 1) * .16, lin('#8b847a'), '-n', .6)


def ironwork(F, r, s0, s1, floors, dz, st):
    """Fire escape: gratings, rails and stairs that cross from floor to floor."""
    c = lin(st.get('iron', '#23211f')); d = 1.05
    for j in range(floors):
        z = j * dz
        for i in range(12):
            n = .06 + i * (d - .06) / 11.5; box(F, 'metal', s0, s1, n, n + .035, z - .03, z, c)
        for x in (s0, (s0 + s1) / 2, s1 - .04):
            box(F, 'metal', x, x + .04, 0, d, z - .09, z - .03, c); rod(F, 'metal', (x + .02, .02, z - .75), (x + .02, d * .8, z - .06), .014, c)
        for h in (.5, .98):
            rod(F, 'metal', (s0, d, z + h), (s1, d, z + h), .016, c); rod(F, 'metal', (s0, 0, z + h), (s0, d, z + h), .016, c); rod(F, 'metal', (s1, 0, z + h), (s1, d, z + h), .016, c)
        for x in np.linspace(s0, s1, int((s1 - s0) / .14) + 1):
            rod(F, 'metal', (x, d, z), (x, d, z + .98), .008, c)
        for y in np.linspace(.12, d - .1, 6):
            rod(F, 'metal', (s0, y, z), (s0, y, z + .98), .008, c); rod(F, 'metal', (s1, y, z), (s1, y, z + .98), .008, c)
        if j < floors - 1:
            a, b = (s0 + .5, s1 - .5) if j % 2 else (s1 - .5, s0 + .5)
            for n in (.42, .92):
                rod(F, 'metal', (a, n, z), (b, n, z + dz), .024, c); rod(F, 'metal', (a, n, z + .85), (b, n, z + dz + .85), .012, c)
            for i in range(1, 13):
                q = i / 13; x = a + (b - a) * q; box(F, 'metal', x - .1, x + .1, .42, .92, z + dz * q - .012, z + dz * q, c)
    rod(F, 'metal', (s0 + .3, .5, -.05), (s0 + .3, .5, -2.4), .018, c); rod(F, 'metal', (s0 + .68, .5, -.05), (s0 + .68, .5, -2.4), .018, c)
    for i in range(8):
        rod(F, 'metal', (s0 + .3, .5, -.3 - i * .28), (s0 + .68, .5, -.3 - i * .28), .010, c)
    if r.random() < .9:
        planter(F, r, s0 + .15, s0 + .95, .75, .98, .0, 1.3)


def balcony(F, r, w, st):
    c = lin(st.get('iron', '#23211f')); d = .85; a = w / 2 + .35
    box(F, 'paint', -a, a, 0, d, -.16, -.02, lin(st['trim']) * .9, '-n', .6)
    for x in (-a + .1, a - .25):
        box(F, 'paint', x, x + .15, 0, d * .7, -.42, -.16, lin(st['trim']) * .85, '-n', .6)
    for h in (.08, .95):
        rod(F, 'metal', (-a + .03, d - .04, h), (a - .03, d - .04, h), .014, c)
        for x in (-a + .03, a - .03):
            rod(F, 'metal', (x, 0, h), (x, d - .04, h), .014, c)
    for x in np.linspace(-a + .03, a - .03, int(2 * a / .11)):
        rod(F, 'metal', (x, d - .04, 0), (x, d - .04, .95), .007, c)
    for y in np.linspace(.1, d - .1, 6):
        rod(F, 'metal', (-a + .03, y, 0), (-a + .03, y, .95), .007, c); rod(F, 'metal', (a - .03, y, 0), (a - .03, y, .95), .007, c)
    if r.random() < .75:
        planter(F, r, -a + .1, -a + .1 + r.uniform(.5, 1.5), d - .28, d - .06, 0, r.uniform(1, 1.8))
    if r.random() < .3:
        for i in range(r.randint(2, 4)):
            x = -a + .3 + i * .42; quads(F, 'cloth', [[(x, d - .01, .30), (x + .36, d, .30), (x + .36, d - .01, .97), (x, d - .02, .97)]], jit(r.choice(['#d9d2c2', '#c4583a', '#3f8a8c', '#8d9fb3']), r))


# ---------------------------------------------------------------- stand-in quads

patches = []


def patch(o, u, v, group='base', q=1.0, delta=1.6, corners=None, tag=None, keep=False):
    """Rectangle o + s*u + t*v, seen from the side u x v. corners picks a smaller shape inside it."""
    o, u, v = (np.array(a, float) for a in (o, u, v))
    n = np.cross(u, v); L = np.linalg.norm(n)
    if L < 1e-9:
        return
    patches.append(dict(o=o, u=u, v=v, n=n / L, group=group, q=q, delta=delta, st=corners or [(0, 0), (1, 0), (1, 1), (0, 1)], tag=tag, keep=keep))


def stand(F, s0, s1, n0, n1, t0, t1, group='relief', q=1.0, delta=.3, skip=''):
    """Stand-in for a box: every face, the unseen ones are dropped later."""
    P = lambda *a: F.pts(a); d = lambda a, b: b - a
    for k, o, u, v in (('+n', (s1, n1, t0), (s0, n1, t0), (s1, n1, t1)), ('-n', (s0, n0, t0), (s1, n0, t0), (s0, n0, t1)), ('+s', (s1, n0, t0), (s1, n1, t0), (s1, n0, t1)), ('-s', (s0, n1, t0), (s0, n0, t0), (s0, n1, t1)), ('+t', (s0, n0, t1), (s1, n0, t1), (s0, n1, t1)), ('-t', (s0, n1, t0), (s1, n1, t0), (s0, n0, t0))):
        if k in skip:
            continue
        o, a, b = P(*o), P(*u), P(*v); u, v = a - o, b - o
        c = o + (u + v) / 2
        if np.cross(u, v) @ (c - F.pts(((s0 + s1) / 2, (n0 + n1) / 2, (t0 + t1) / 2))) < 0:
            o, u = o + u, -u
        patch(o, u, v, group, q, delta)


swatches = {}


def ribbon(a, b, r, col):
    """Wire or rail as one thin quad turned to the window, with a flat colour of its own."""
    a, b = np.array(a, float), np.array(b, float)
    s = np.cross(b - a, (a + b) / 2 - EYE); s *= r / np.linalg.norm(s)
    D = np.linalg.norm((a + b) / 2 - EYE); key = (tuple(np.round(col, 4)), round(math.log(D) * 6), round(math.atan2((a - EYE)[1], -(a - EYE)[0]) * 8))
    q = swatches.setdefault(key, dict(col=np.array(col, float), p=(a + b) / 2, quads=[]))
    q['quads'].append(np.array([a - s, b - s, b + s, a + s]))


def hang(a, b, sag, r, col, k=8):
    a, b = np.array(a, float), np.array(b, float); p = [a + (b - a) * i / k - UP * sag * 4 * (i / k) * (1 - i / k) for i in range(k + 1)]
    for i in range(k):
        ribbon(p[i], p[i + 1], r, col)
    return p


def festoon(a, b, sag, step=.55, size=.026):
    """Bulbs on a slack wire."""
    a, b = np.array(a, float), np.array(b, float); hang(a, b, sag, .007, (.03, .03, .03), 10); k = max(2, int(np.linalg.norm(b - a) / step))
    for q in range(1, k):
        t = q / k; o = a + (b - a) * t - UP * (sag * 4 * t * (1 - t) + .06); ribbon(o - UP * size * 1.5, o + UP * size * 1.5, size, (7.5, 3.9, 1.35))


# ---------------------------------------------------------------- buildings

BRICK = ['#8f4a34', '#7a3f2e', '#a35c3f', '#6d3a2c', '#9a6a4c', '#b0805c', '#5f3a30']
STUCCO = ['#d8c29a', '#cfa36a', '#c98a62', '#d9d0bd', '#b9b8a6', '#c7b089', '#b66f52', '#9faea8', '#d6b27c', '#c3a99a']
IRON = (.030, .028, .026)
buildings = []


def style(r, mat=None):
    m = mat or r.choice(['brick', 'brick', 'stucco', 'stucco', 'stucco'])
    st = dict(mat=m, col=r.choice(BRICK if m == 'brick' else STUCCO), trim=r.choice(['#cdbfa6', '#b9aa92', '#d9d0bf', '#a99a86']), frame=r.choice(['#e2dccd', '#d5cfc0', '#3a4642', '#6b3a2c', '#ccc6b6', '#4a4038']), w=r.uniform(.95, 1.25), h=r.uniform(1.55, 1.95), bay=r.uniform(2.3, 3.1), reveal=r.uniform(.12, .22), head=r.choice(['stone', 'arch', 'hood'] if m == 'brick' else ['none', 'hood', 'stone', 'none']), sash='sash' if m == 'brick' else r.choice(['case', 'case', 'sash']), lites=r.choice([0, 2, 2, 3]), lit=r.uniform(.36, .62), roof='flat')
    st['surround'] = m == 'stucco' and r.random() < .6
    if m == 'stucco' and r.random() < .4:
        st['shutters'] = r.choice(['#4f6a5c', '#5c4433', '#6f8288', '#7a6a50'])
    return st


def building(x0, x1, y0, y1, floors, st, lod, seed, ground=False, M=0, fh=3.15, gh=3.9, z0=GROUND, name=''):
    """Register a building and its stand-ins. x1 is the side nearest us."""
    F = Frame(((x0 + x1) / 2, (y0 + y1) / 2, z0), (1, 0, 0), (0, 1, 0)).turn(M)
    a, b = (x1 - x0) / 2, (y1 - y0) / 2
    H = gh + (floors - 1) * fh + .35
    p = .0 if st['roof'] in ('gable', 'mansard') else .85
    B = dict(F=F, a=a, b=b, H=H, p=p, floors=floors, fh=fh, gh=gh, st=st, lod=lod, seed=seed, ground=ground, name=name, seen=set())
    B['walls'] = {'+x': (F.at(a, -b, 0), F.M[1], F.M[0], 2 * b), '-y': (F.at(-a, -b, 0), F.M[0], -F.M[1], 2 * a), '+y': (F.at(a, b, 0), -F.M[0], F.M[1], 2 * a), '-x': (F.at(-a, b, 0), -F.M[1], -F.M[0], 2 * b)}
    D = np.linalg.norm(F.o - EYE); top = H + p
    for k, (f, u, n, L) in B['walls'].items():
        # Upper storeys are what the room looks at; the street end gets fewer pixels
        cut = [0, top] if lod or top < 9 else [0, top - 7.4, top]
        for i in range(len(cut) - 1):
            patch(f.o + UP * cut[i], u * L, UP * (cut[i + 1] - cut[i]), 'base', st.get('q', 1) * (.62 if len(cut) > 2 and i == 0 else 1), min(1.7, D * .05 + .4), tag=(B, k))
    buildings.append(B)
    rich = lod < 2
    if st['roof'] == 'flat':
        T = F.at(0, 0, H); t = .24
        patch(T.pts((-a + t, -b + t, 0)), F.M[0] * 2 * (a - t), F.M[1] * 2 * (b - t), 'base', .8, .6, tag=(B, 'roof'))
        if rich:
            for q in ((-a, -a + t, -b, b), (a - t, a, -b, b), (-a, a, -b, -b + t), (-a, a, b - t, b)):
                stand(T, *q, 0, p, 'base', .8, .35, skip='-t' + ('+s' if q[1] == a and q[0] > 0 else '') + ('-s' if q[0] == -a and q[1] < 0 else '') + ('+n' if q[3] == b and q[2] > 0 else '') + ('-n' if q[2] == -b and q[3] < 0 else ''))
    elif st['roof'] == 'gable':
        # Ridge along the longer side
        T = F.at(0, 0, H) if a >= b else F.at(0, 0, H).turn(math.pi / 2); l, w = max(a, b), min(a, b); e = .35; rh = w * st.get('pitch', .62); B['ridge'] = (l, w, rh, T)
        for s in (-1, 1):
            o = T.pts((-l * s, -(w + e) * s, -e * rh / w)); patch(o, T.M[0] * 2 * l * s, T.M[1] * (w + e) * s + UP * rh * (1 + e / w), 'base', .9, .5, tag=(B, 'roof'))
        for s in (-1, 1):
            o = T.pts((l * s, -w * s, 0)); patch(o, T.M[1] * 2 * w * s, UP * rh, 'base', .8, .5, [(0, 0), (1, 0), (.5, 1), (.5, 1)], tag=(B, 'roof'))
    else:
        T = F.at(0, 0, H); i, h = 1.15, 2.7; B['mans'] = (i, h)
        c = [(-a, -b), (a, -b), (a, b), (-a, b)]; d = [(-a + i, -b + i), (a - i, -b + i), (a - i, b - i), (-a + i, b - i)]
        for k in range(4):
            p0, p1 = T.pts((*c[k], 0)), T.pts((*c[(k + 1) % 4], 0)); q0 = T.pts((*d[k], h)); L = np.linalg.norm(p1 - p0); u = p1 - p0; ux = u / L; v = q0 - p0; v = v - ux * (v @ ux)
            patch(p0, u, v, 'base', 1, .7, [(0, 0), (1, 0), (1 - i / L, 1), (i / L, 1)], tag=(B, 'roof'))
        patch(T.pts((-a + i, -b + i, h)), F.M[0] * 2 * (a - i), F.M[1] * 2 * (b - i), 'base', .7, .5, tag=(B, 'roof'))
    if rich and st['roof'] == 'flat':
        cornice(B, st)
    return B


def cornice(B, st):
    """Projecting eaves with brackets on the street sides."""
    r = random.Random(B['seed'] + 5); kind = st.get('cornice', r.choice(['bracket', 'plain', 'plain', 'none'])); st['cornice'] = kind
    if kind == 'none':
        return
    d, h = (.52, .80) if kind == 'bracket' else (.26, .42)
    c = lin(st.get('corn', st['trim'])); top = B['H'] + B['p'] - (0 if kind == 'bracket' else .22)
    for k in st.get('eaves', ['+x']):
        f, u, n, L = B['walls'][k]; f = Frame(f.o, u, n, layer='relief')
        if k == '+x':          # carried round the corner
            e = d if '-y' in st.get('eaves', ()) else 0; f, L = f.at(-e, 0, 0), L + e + (d if '+y' in st.get('eaves', ()) else 0)
        box(f, 'paint', 0, L, 0, d, top - .12, top, c, '-n', .35); box(f, 'paint', 0, L, 0, d * .80, top - .22, top - .12, c * .94, '-n', .45); box(f, 'paint', 0, L, 0, d * .34, top - h, top - .22, c * .9, '-n', .55)
        if kind == 'bracket':
            for i in range(int(L / .46) + 1):
                x = min(i * .46 + .06, L - .2); V = [(0, top - h), (d * .36, top - h), (d * .72, top - .24), (0, top - .24)]
                for e in (x, x + .12):
                    quads(f, 'paint', [[(e, a_, b_) for a_, b_ in V]], c * .82, .4)
                quads(f, 'paint', [[(x, V[1][0], V[1][1]), (x + .12, V[1][0], V[1][1]), (x + .12, V[2][0], V[2][1]), (x, V[2][0], V[2][1])]], c, .4)
        else:
            for i in range(int(L / .24)):
                box(f, 'paint', .04 + i * .24, .15 + i * .24, 0, d * .72, top - .30, top - .22, c, '-n', .3)
        stand(f, 0, L, 0, d, top - .22, top, 'relief', 1, .25, '-n'); stand(f, 0, L, 0, d * .36, top - h, top - .22, 'relief', 1, .3, '-n +t -t')


def detail(B):
    """Model what the visible sides of a building show."""
    r = random.Random(B['seed']); st, lod = B['st'], B['lod']; H, top = B['H'], B['H'] + B['p']
    for k, (f, u, n, L) in B['walls'].items():
        F = Frame(f.o, u, n)
        if k not in B['seen']:
            quads(F, st['mat'] if lod < 2 else 'paint', [[(0, 0, 0), (L, 0, 0), (L, 0, top), (0, 0, top)]], lin(st['col'])); continue
        rr = random.Random(B['seed'] * 7 + len(k) + ord(k[0]) * 3 + ord(k[1])); street = k in st.get('street', ['+x'])
        s = dict(st) if street or lod == 2 else dict(st, head='none' if st['mat'] == 'stucco' else 'arch', surround=False, shutters=None, w=min(st['w'], 1.0), h=min(st['h'], 1.5), lit=st['lit'] * .8)
        nb = max(1, int(round(L / (s['bay'] if street else s['bay'] * 1.35)))); bw = L / nb
        if lod == 2:
            far_wall(F, rr, L, B, s, nb, bw); continue
        holes, wins, blank = [], [], [False if street else rr.random() < .34 for _ in range(nb)]
        base = B['gh'] if (B['ground'] and street) else 0
        if st.get('mural') == k:
            blank = [i * bw < L * .66 and (i + 1) * bw > L * .10 for i in range(nb)]
        wide = [rr.random() < s.get('wide', .12) for _ in range(nb)]
        for j in range(B['floors']):
            t = 0 if j == 0 else B['gh'] + (j - 1) * B['fh']
            if j == 0 and base:
                continue
            for i in range(nb):
                if blank[i] or not street and rr.random() < .12:
                    continue
                w = min(s['w'] * (1.75 if wide[i] else 1), bw - .45); h = s['h'] * (1 if j < B['floors'] - 1 or st.get('even') else .86)
                door = street and st.get('balc') and (i + j) % st['balc'] == 0 and j > 0
                sill = .12 if door else .92; h = h + .78 if door else h; c = (i + .5) * bw
                holes.append((c - w / 2, c + w / 2, t + sill, t + sill + h)); wins.append((c, t + sill, w, h, door))
        q = [(a, b, c - base, d - base) for a, b, c, d in holes]
        wall(F.at(0, 0, base), st['mat'], jit(st['col'], rr, .03), L, top - base, q)
        for c, t, w, h, door in wins:
            g = F.at(c, 0, t); window(g, rr, w, h, dict(s, pots=.0 if door else s.get('pots', .1)), rr.random() < s['lit'], lod, (.28 - c, L - c - .28, .42 * (B['a'] if k[1] == 'x' else B['b']) * 2, 9))
            if door:
                balcony(g, rr, w, st)
        if street:
            # String courses, corner stones, rain pipe, cables
            if st.get('bands', rr.random() < .6):
                for j in range(1, B['floors']):
                    t = B['gh'] + (j - 1) * B['fh'] + (.0 if j == 1 else .02); box(F, 'paint', 0, L, 0, .10 if j == 1 else .05, t - (.24 if j == 1 else .08), t + .03, lin(st['trim']), '-n', .45)
            if st.get('quoins'):
                for j in range(int((top - base) / .36)):
                    w = .42 if j % 2 else .28
                    for x in (0, L - w):
                        box(F, 'paint', x, x + w, 0, .035, base + j * .36 + .012, base + j * .36 + .348, jit(st['trim'], rr, .06), '-n', .25)
        else:
            for _ in range(rr.randint(1, 3)):
                x = rr.uniform(.4, L - .4); rod(F, 'metal', (x, .03, rr.uniform(0, H * .5)), (x, .03, top), .012, lin('#3b3835'))
        x = L - .32 if rr.random() < .5 else .3
        rod(F, 'metal', (x, .09, 0), (x, .09, top - 1.0), .055, lin(rr.choice(['#6d6a62', '#4b4a45', '#7a5a42', '#8a8478']))); box(F, 'metal', x - .13, x + .13, 0, .22, top - 1.22, top - .94, lin('#5a5852'), '-n')
        if street and st.get('escape') is not None and st['escape'] < nb:
            i = st['escape']; ironwork(F.at(0, 0, B['gh'] + .14 + .62), rr, i * bw + .1, min(L, (i + 2) * bw) - .1, B['floors'] - 1, B['fh'], st)
        if base:
            wall(F, 'paint', lin(st.get('basecol', st['trim'])) * .8, L, base, [(.25, L - .25, 0, base - .3)])
            x = .25; W = L - .5; k_ = max(1, round(W / 4.2)); w = W / k_; dd = rr.randrange(k_) if k_ > 1 else -1
            for i in range(k_):
                g = F.at(x + (i + .5) * w, 0, 0)
                if i == dd:
                    quads(g, 'paint', [[(-w / 2, -.02, 0), (-.6, -.02, 0), (-.6, -.02, base - .3), (-w / 2, -.02, base - .3)], [(.6, -.02, 0), (w / 2, -.02, 0), (w / 2, -.02, base - .3), (.6, -.02, base - .3)], [(-.6, -.02, 2.9), (.6, -.02, 2.9), (.6, -.02, base - .3), (-.6, -.02, base - .3)]], jit(st['col'], rr), .4); front_door(g, rr, st)
                else:
                    shop(g, rr, w - .3, base - .25, st)
                    for e in (-w / 2, w / 2 - .15):
                        box(g, 'paint', e, e + .15, -.02, .06, 0, base - .3, lin(st['trim']), '-n', .5)
        if st.get('mural') == k:
            mural(F, rr, L, H, top)
    roof_skin(B, r)


def letters(text, h, face='/usr/share/fonts/opentype/inter/Inter-Black.otf', n=44):
    """Signwriter's capitals h high, as rectangles (x0, x1, z0, z1) from the left foot of the first letter."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(face, int(n / .727)); w = int(f.getlength(text)) + 8; im = Image.new('L', (w, n + 8), 0); ImageDraw.Draw(im).text((2, n + 2), text, font=f, fill=255, anchor='ls'); a = np.asarray(im) > 127
    out, open_ = [], {}
    for y in range(a.shape[0] + 1):
        row = np.diff(np.concatenate([[0], a[y].astype(int), [0]])) if y < a.shape[0] else np.zeros(w + 1, int); runs = set(zip(np.nonzero(row == 1)[0], np.nonzero(row == -1)[0]))
        for k in [k for k in open_ if k not in runs]:
            out.append((k[0], k[1], n + 2 - y, n + 2 - open_.pop(k)))
        for k in runs: open_.setdefault(k, y)
    return np.array(out, float) * h / n, w * h / n


def mural(F, r, L, H, top):
    """A sign painted straight on the bricks, long out of business: a pale field, a rule round it, two lines of capitals. Faded, but it reads."""
    s0, s1, t0, t1 = L * .085, L * .675, top - 3.30, top - .60; W = s1 - s0
    def field(a, b, c, d, n, col): quads(F, 'ghost', [[(a, n, c), (b, n, c), (b, n, d), (a, n, d)]], lin(col))
    field(s0, s1, t0, t1, .004, '#e9dab8')
    for a, b, c, d in ((s0 + .10, s1 - .10, t1 - .17, t1 - .10), (s0 + .10, s1 - .10, t0 + .10, t0 + .17), (s0 + .10, s0 + .17, t0 + .10, t1 - .10), (s1 - .17, s1 - .10, t0 + .10, t1 - .10)): field(a, b, c, d, .006, '#8c3a22')
    for text, z, h, col in (('TURN & SONS', t0 + 1.27, 1.02, '#14303f'), ('LOCKS  CLOCKS  KEYS', t0 + .44, .47, '#8c3a22')):
        q, w = letters(text, h); k = min(1, (W - .62) / w); x = (s0 + s1) / 2 - w * k / 2
        quads(F, 'ghost', [[(x + a * k, .007, z + c), (x + b * k, .007, z + c), (x + b * k, .007, z + d), (x + a * k, .007, z + d)] for a, b, c, d in q], lin(col))


def far_wall(F, r, L, B, st, nb, bw):
    """Distant sides: windows are single panes, some lit."""
    top = B['H'] + B['p']; quads(F, st.get('far', 'paint'), [[(0, 0, 0), (L, 0, 0), (L, 0, top), (0, 0, top)]], jit(st['col'], r), [[.6, .6, .5, .5]])
    G, L_, T = [], [], []; band = st.get('band')
    for j in range(B['floors']):
        t = (0 if j == 0 else B['gh'] + (j - 1) * B['fh']) + (.5 if band else .95)
        for i in range(nb):
            c = (i + .5) * bw; w, h = (bw * .92, B['fh'] * .62) if band else (min(st['w'], bw * .6), st['h'] * .95)
            V = [(c - w / 2, .01, t), (c + w / 2, .01, t), (c + w / 2, .01, t + h), (c - w / 2, .01, t + h)]
            (L_ if r.random() < st['lit'] * .85 else G).append(V)
            if not band:
                T.append([(c - w / 2 - .1, .03, t - .14), (c + w / 2 + .1, .03, t - .14), (c + w / 2 + .1, .03, t), (c - w / 2 - .1, .03, t)])
    if G:
        quads(F, 'pane', G, [np.ones(3) * r.uniform(.5, 1.3) for _ in G])
    if L_:
        quads(F, 'glow', L_, [np.array(r.choice(WARM)) * r.uniform(.5, 2.6) for _ in L_])
    if T:
        quads(F, 'paint', T, lin(st['trim']))


def roof_skin(B, r):
    st, F, H = B['st'], B['F'], B['H']; a, b = B['a'], B['b']; T = F.at(0, 0, H)
    if st['roof'] == 'flat':
        c = jit(r.choice(['#8f887c', '#77736c', '#9a8f80', '#a59a88', '#6c6a68']), r)
        quads(T, 'felt', [[(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0)]], c, 0, [[(-a, -b), (a, -b), (a, b), (-a, b)]])
        t, p = .24, B['p']
        if B['lod'] < 2:
            w, cc = lin(st['col']), jit(st['trim'], r)
            for q in ((-a, -a + t, -b, b), (a - t, a, -b, b), (-a, a, -b, -b + t), (-a, a, b - t, b)):
                e = .0; box(T, st['mat'], q[0] + .001, q[1] - .001, q[2] + .001, q[3] - .001, 0, p - .07, w, '+t -t', .55)
                box(T, 'paint', q[0] - (.03 if q[0] > -a else 0), q[1] + (.03 if q[1] < a else 0), q[2] - (.03 if q[2] > -b else 0), q[3] + (.03 if q[3] < b else 0), p - .07, p, cc, '-t', .5)
    elif st['roof'] == 'gable':
        l, w, h, T = B['ridge']; e = .35; c = lin(st.get('tile', r.choice(['#a4553a', '#8f4a35', '#6b5a50', '#b0633f'])))
        L = math.hypot(w + e, h * (1 + e / w))
        for s in (-1, 1):
            quads(T, 'tile', [[(-l * s, -(w + e) * s, -e * h / w), (l * s, -(w + e) * s, -e * h / w), (l * s, 0, h), (-l * s, 0, h)]], c, .3, [[(0, 0), (2 * l, 0), (2 * l, L), (0, L)]])
            quads(T, st['mat'] if B['lod'] < 2 else 'paint', [[(l * s, -w * s, 0), (l * s, w * s, 0), (l * s, 0, h), (l * s, 0, h)]], lin(st['col']), .3, [[(0, 0), (2 * w, 0), (w, h), (w, h)]])
        box(T, 'paint', -l, l, -.12, .12, h - .06, h + .06, c * .8)
    else:
        i, h = B['mans']; c = lin(st.get('tile', '#4c5258')); P = [(-a, -b), (a, -b), (a, b), (-a, b)]; Q = [(-a + i, -b + i), (a - i, -b + i), (a - i, b - i), (-a + i, b - i)]
        for k in range(4):
            p0, p1, q0, q1 = P[k], P[(k + 1) % 4], Q[k], Q[(k + 1) % 4]; L = math.hypot(p1[0] - p0[0], p1[1] - p0[1]); V = math.hypot(i, h)
            quads(T, 'tile', [[(*p0, 0), (*p1, 0), (*q1, h), (*q0, h)]], c, .2, [[(0, 0), (L, 0), (L - i, V), (i, V)]])
            if B['lod'] < 2:
                u = np.array([p1[0] - p0[0], p1[1] - p0[1], 0]) / L; g = Frame(T.pts((*p0, 0)), T.M[0] * u[0] + T.M[1] * u[1], T.M[0] * u[1] - T.M[1] * u[0]); m = max(1, int(L / 3.4))
                for j in range(m):
                    s = (j + .5) * L / m
                    box(g, 'paint', s - .62, s + .62, -1.2, -.12, .35, 2.05, lin(st['trim']), '-n +n', .3); wall(g.at(s - .62, -.12, .35), 'paint', lin(st['trim']), 1.24, 1.70, [(.19, 1.05, .20, 1.55)], .25); box(g, 'paint', s - .72, s + .72, -1.2, -.02, 2.05, 2.17, c * .8, '-n')
                    window(g.at(s, -.12, .55), r, .86, 1.35, dict(st, head='none', surround=False, shutters=None, reveal=.05), r.random() < st['lit'], 1, (-.6, .6, 1.0, 1.55))
        quads(T, 'felt', [[(*Q[0], h), (*Q[1], h), (*Q[2], h), (*Q[3], h)]], jit('#6c6a68', r), 0, [[Q[0], Q[1], Q[2], Q[3]]])
        box(T, 'paint', -a - .15, a + .15, -b - .15, b + .15, -.18, .0, lin(st['trim']), '-t +t', .5)


# ---------------------------------------------------------------- things on roofs

def rf(B, s, n):
    f = B['F'].at(s, n, B['H'] + (B['mans'][1] if B['st']['roof'] == 'mansard' else 0)); f.layer = 'relief'; return f


def stair_head(B, r, s, n, w=2.6, d=3.4, h=2.5):
    f = rf(B, s, n); st = B['st']; a, b = w / 2, d / 2
    box(f, st['mat'], -a, a, -b, b, 0, h, lin(st['col']) * .92, '-t', .5); box(f, 'paint', -a - .15, a + .15, -b - .15, b + .15, h, h + .13, lin('#77716a'), '-t', .5)
    box(f, 'paint', a, a + .04, -.45, .45, .1, 2.05, jit(r.choice(['#5d6b62', '#7a4a34', '#6f7a80']), r), '-s', .5); box(f, 'paint', a, a + .06, -.52, -.45, .1, 2.12, lin('#a39a88'), '-s'); box(f, 'paint', a, a + .06, .45, .52, .1, 2.12, lin('#a39a88'), '-s')
    quads(f, 'glow', [[(a + .05, -.09, 2.18), (a + .05, .09, 2.18), (a + .05, .09, 2.30), (a + .05, -.09, 2.30)]], np.array([1, .66, .34]) * 3)
    stand(f, -a, a, -b, b, 0, h, 'relief', 1, .25, '-t'); stand(f, -a - .15, a + .15, -b - .15, b + .15, h, h + .13, 'relief', 1, .15, '-t')


def tank(B, r, s, n, k=1.0):
    """Timber water tank on a braced iron stand."""
    f = rf(B, s, n); c = jit(r.choice(['#7d5a3e', '#6a4c36', '#8a6a4c']), r); e, z, h, q = 1.05 * k, 2.1 * k, 2.6 * k, 1.35 * k
    for x, y in ((-e, -e), (e, -e), (e, e), (-e, e)):
        box(f, 'metal', x - .06, x + .06, y - .06, y + .06, 0, z, lin('#3a3632')); stand(f, x - .06, x + .06, y - .06, y + .06, 0, z, 'relief', .5, .12, '+t -t')
    for x0, y0, x1, y1 in ((e, -e, e, e), (-e, -e, e, -e), (-e, e, e, e)):
        p = [f.pts((x0, y0, .15)), f.pts((x1, y1, z - .2)), f.pts((x1, y1, .15)), f.pts((x0, y0, z - .2))]
        ribbon(p[0], p[1], .022, IRON); ribbon(p[2], p[3], .022, IRON)
    box(f, 'metal', -e - .2, e + .2, -e - .2, e + .2, z, z + .14, lin('#4a443c')); stand(f, -e - .2, e + .2, -e - .2, e + .2, z, z + .14, 'relief', .7, .12)
    z += .14; tube(f, 'plank', 0, 0, z, z + h, q, q * .95, c, 28, True, .4)
    for i in range(6):
        tube(f, 'metal', 0, 0, z + .1 + i * h / 6, z + .13 + i * h / 6, q * 1.006 - i * .004, q * 1.006 - i * .004, lin('#2b2826'), 28, False)
    tube(f, 'tile', 0, 0, z + h, z + h + .95 * k, q * 1.08, .06, lin('#5b554d'), 28, False)
    a = np.linspace(0, 2 * math.pi, 13)
    for i in range(12):
        p = [f.pts((q * math.cos(t), q * math.sin(t), z)) for t in (a[i], a[i + 1])]; patch(p[0], p[1] - p[0], UP * h, 'relief', 1, .2)
        g = [f.pts((q * 1.08 * math.cos(t), q * 1.08 * math.sin(t), z + h)) for t in (a[i], a[i + 1])]; m = (g[0] + g[1]) / 2; patch(g[0], g[1] - g[0], f.pts((0, 0, z + h + .95 * k)) - m, 'relief', 1, .15, [(0, 0), (1, 0), (.5, 1), (.5, 1)])


def chimney(B, r, s, n, h=1.8, w=.95, d=.5, t0=0):
    f = rf(B, s, n).at(0, 0, t0); c = lin(r.choice(BRICK[:5])); box(f, 'brick', -d / 2, d / 2, -w / 2, w / 2, 0, h, c, '-t', .6); box(f, 'paint', -d / 2 - .06, d / 2 + .06, -w / 2 - .06, w / 2 + .06, h, h + .12, lin('#8d8272'), '', .6)
    stand(f, -d / 2 - .02, d / 2 + .02, -w / 2 - .02, w / 2 + .02, 0, h + .12, 'relief', 1, .2, '-t')
    for i in range(int(w / .3)):
        y = -w / 2 + .17 + i * .3; e = r.uniform(.28, .45); tube(f, 'paint', 0, y, h + .12, h + .12 + e, .10, .085, jit('#a8593c', r), 8, True, .4); stand(f, -.085, .085, y - .085, y + .085, h + .12, h + .12 + e, 'relief', .7, .1, '-t')


def ac(B, r, s, n, k=1.0):
    f = rf(B, s, n).turn(r.uniform(-.06, .06)); a, b, h = .45 * k, .55 * k, .95 * k; c = jit('#b7b4aa', r)
    box(f, 'paint', -a, a, -b, b, .18, h, c, '-t', .4); box(f, 'metal', -a, a, -b, -b + .08, 0, .18, IRON); box(f, 'metal', -a, a, b - .08, b, 0, .18, IRON)
    for i in range(12):
        z = .26 + i * (h - .34) / 12; box(f, 'paint', a, a + .012, -b + .06, b - .06, z, z + .02 * k, c * .42, '-s')
    tube(f, 'metal', 0, 0, h, h + .05, .33 * k, .33 * k, c * .3, 14); stand(f, -a, a, -b, b, .02, h + .03, 'relief', 1, .15, '-t')


def vent(B, r, s, n):
    f = rf(B, s, n); h = r.uniform(.7, 1.4); c = jit('#9a9a94', r); tube(f, 'metal', 0, 0, 0, h, .11, .11, c, 10); tube(f, 'metal', 0, 0, h, h + .22, .20, .13, c * .9, 10)
    stand(f, -.10, .10, -.10, .10, 0, h, 'relief', .8, .1, '-t +t'); stand(f, -.18, .18, -.18, .18, h, h + .22, 'relief', .8, .1)


def aerial(B, r, s, n, h=None):
    f = rf(B, s, n); h = h or r.uniform(1.8, 3.4); a = r.uniform(0, 3.14); ribbon(f.pts((0, 0, 0)), f.pts((0, 0, h)), .02, IRON)
    d = np.array([math.cos(a), math.sin(a), 0]); e = np.array([-d[1], d[0], 0]); c = np.array([0, 0, h - .15])
    ribbon(f.pts(c - d * .7), f.pts(c + d * .7), .011, IRON)
    for i in range(7):
        q = c + d * (-.65 + i * .2); l = .42 - i * .035; ribbon(f.pts(q - e * l), f.pts(q + e * l), .008, IRON)


def dish(B, r, s, n):
    f = rf(B, s, n); c = lin('#c9c5bb'); a = r.uniform(-.8, .8); d = np.array([math.cos(a), math.sin(a), .45]); d /= np.linalg.norm(d); p = np.cross(d, UP); p /= np.linalg.norm(p); q = np.cross(p, d); o = np.array([0, 0, .75]); k = np.linspace(0, 2 * math.pi, 13)
    V = [[o - d * .08, o + (p * math.cos(k[i]) + q * math.sin(k[i])) * .38, o + (p * math.cos(k[i + 1]) + q * math.sin(k[i + 1])) * .38, o - d * .08] for i in range(12)]; quads(f, 'paint', V, c, .3)
    stand(f, -.06, .06, -.3, .3, .47, 1.03, 'relief', .9, .3, '-t')
    ribbon(f.pts((0, 0, 0)), f.pts((0, 0, .7)), .02, IRON)


def skylight(B, r, s, n, w=1.8, d=1.2):
    f = rf(B, s, n); box(f, 'paint', -w / 2, w / 2, -d / 2, d / 2, 0, .32, lin('#8d8a82'), '-t +t', .5); lit = r.random() < .6
    quads(f, 'glow' if lit else 'pane', [[(-w / 2, -d / 2, .33), (w / 2, -d / 2, .33), (w / 2, d / 2, .33), (-w / 2, d / 2, .33)]], np.array([1, .66, .34]) * 1.1 if lit else (.8, .8, .8))
    for i in range(1, 4):
        x = -w / 2 + w * i / 4; box(f, 'paint', x - .02, x + .02, -d / 2, d / 2, .32, .35, lin('#5a5852'))
    stand(f, -w / 2, w / 2, -d / 2, d / 2, 0, .33, 'relief', 1, .12, '-t')


def washing(B, r, s, n0, n1, h=2.0):
    f = rf(B, s, 0); p = [f.pts((0, n0, h)), f.pts((0, n1, h))]
    for n in (n0, n1):
        ribbon(f.pts((0, n, 0)), f.pts((0, n, h + .05)), .025, IRON)
    hang(*p, .07, .007, (.2, .19, .18), 4); y = n0 + .4
    while y < n1 - .8:
        w, l = r.uniform(.35, 1.0), r.uniform(.5, 1.05); c = jit(r.choice(['#e2dccb', '#d9d2c2', '#c4583a', '#3f8a8c', '#e0b04c', '#8d9fb3', '#efe9dc', '#c9a7a0']), r); z = h - .07 - .02; b = r.uniform(-.10, .10); k = 6; g = np.linspace(0, 1, k + 1)
        x = lambda q, t: b * t + .035 * math.sin(q * 9 + b * 30) * t
        quads(f, 'cloth', [[(x(g[i], 1), y + w * g[i], z - l), (x(g[i + 1], 1), y + w * g[i + 1], z - l), (0, y + w * g[i + 1], z), (0, y + w * g[i], z)] for i in range(k)], c)
        for i in range(2):
            o = f.pts((b * .97, y + w * i / 2, z - l)); patch(o, f.pts((b * .97, y + w * (i + 1) / 2, z - l)) - o, f.pts((0, y + w * i / 2, z)) - o, 'relief', 1, .12, keep=True)
        y += w + r.uniform(.05, .3)


def terrace(B, r, s0, s1, n0, n1):
    """The roof garden opposite: decking, table, umbrella, planters and a string of lights."""
    f = rf(B, 0, 0); g = Frame(f.o, *f.M)
    k = int((n1 - n0) / .145)
    for i in range(k):
        y = n0 + i * .145; box(g, 'paint', s0, s1, y, y + .132, .02, .07, jit('#9a7350', r, .14), '-t', .3)
    for x0, x1, y0, y1, h in ((s1 - .55, s1, n0 + .1, n0 + 2.3, 1.7), (s1 - .5, s1, n1 - 2.6, n1 - .2, 1.3), (s0, s0 + 1.8, n1 - .5, n1, 2.0), (s0 + 2.2, s0 + 2.8, n0 + .1, n0 + .7, 2.3)):
        q = f.at((x0 + x1) / 2, (y0 + y1) / 2, .07); a, b = (x1 - x0) / 2, (y1 - y0) / 2
        q.layer = 'tree'; planter(q, r, -a, a, -b, b, 0, h); bush(q, r, a, b, .17 * h, .75 * h); clumps.append((q.pts((0, 0, .55 * h)), max(a, b) + .5, 'tree', 6))
    t = f.at((s0 + s1) / 2 + .3, (n0 + n1) / 2, .07); w = lin('#a5794e')
    box(t, 'paint', -.42, .42, -.8, .8, .70, .75, w, '', .2); stand(t, -.42, .42, -.8, .8, .70, .75, 'relief', 1, .1, '-t')
    for x, y in ((-.35, -.7), (.35, -.7), (.35, .7), (-.35, .7)):
        ribbon(t.pts((x, y, 0)), t.pts((x, y, .7)), .03, w * .3)
    for x, y, a in ((-.85, -.4, 0), (-.85, .45, .1), (.85, -.35, 3.1), (.95, .5, 2.9)):
        c = t.at(x, y, 0).turn(a); col = lin(r.choice(['#c9b38a', '#2f6f70', '#b5432f'])); box(c, 'paint', -.22, .22, -.22, .22, .42, .46, col); box(c, 'paint', -.22, -.18, -.22, .22, .5, .88, col)
        stand(c, -.22, .22, -.22, .22, .42, .46, 'relief', 1, .08); stand(c, -.22, -.18, -.22, .22, .5, .88, 'relief', 1, .08)
        for p in ((-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2)):
            ribbon(c.pts((*p, 0)), c.pts((*p, .42)), .016, IRON)
    u = f.at((s0 + s1) / 2 - .4, (n0 + n1) / 2 + .2, 0); c = lin('#cfa14a'); ribbon(u.pts((0, 0, .07)), u.pts((0, 0, 2.75)), .03, (.10, .06, .035)); a = np.linspace(0, 2 * math.pi, 9)
    for i in range(8):
        p = [np.array([1.35 * math.cos(x), 1.35 * math.sin(x), 2.15]) for x in (a[i], a[i + 1])]; top = np.array([0, 0, 2.72])
        quads(u, 'cloth', [[p[0], p[1], top, top], [p[0] - (0, 0, .16), p[1] - (0, 0, .16), p[1], p[0]]], c if i % 2 else lin('#e6dcc6'))
        m = (p[0] + p[1]) / 2; o = u.pts(p[0]); patch(o, u.pts(p[1]) - o, u.pts(top) - u.pts(m), 'relief', 1, .12, [(0, 0), (1, 0), (.5, 1), (.5, 1)]); patch(o - UP * .16, u.pts(p[1]) - o, UP * .16, 'relief', 1, .1)
    # Lights on a slack wire between poles
    P = [(s1 - .1, n0 + .1), (s1 - .1, n1 - .1), (s0 + .2, n1 - .1), (s0 + .2, n0 + .1)]
    for x, y in P:
        ribbon(f.pts((x, y, 0)), f.pts((x, y, 2.75)), .025, (.09, .06, .04))
    for i, j in ((0, 1), (1, 2), (3, 0), (1, 3)):
        festoon(f.pts((*P[i], 2.7)), f.pts((*P[j], 2.7)), .32)


def bush(F, r, a, b, t0, h, n=420, col=None):
    g = lin(col or r.choice(['#5e7a34', '#48692f', '#6d8440', '#4d7350'])); V, C = [], []
    for i in range(int(n * h)):
        p = np.array([r.gauss(0, .55) * a, r.gauss(0, .55) * b, t0 + h * r.random() ** .8]); d = np.array([r.gauss(0, 1) for _ in range(3)]); d /= np.linalg.norm(d); e = np.cross(d, (r.random(), r.random(), r.random())); e /= np.linalg.norm(e); q = r.uniform(.05, .11)
        V.append([p - d * q, p - e * q * .5, p + d * q, p + e * q * .5]); C.append(g * r.uniform(.55, 1.6))
    quads(F, 'leaf', V, C)


def pigeon(o, a, r):
    F = Frame(o, layer='tree').turn(a); c = lin(r.choice(['#6d7078', '#565a63', '#8a8784'])); k = np.linspace(0, 2 * math.pi, 11)
    S_ = [(-.21, .100, .012, .006), (-.12, .115, .034, .022), (-.04, .125, .060, .055), (.04, .140, .062, .062), (.10, .170, .045, .050), (.135, .215, .028, .032), (.150, .250, .026, .026), (.175, .255, .014, .014), (.205, .248, .002, .002)]
    for (x0, z0, w0, h0), (x1, z1, w1, h1) in zip(S_, S_[1:]):
        quads(F, 'paint', [[(x0, w0 * math.cos(k[i]), z0 + h0 * math.sin(k[i])), (x1, w1 * math.cos(k[i]), z1 + h1 * math.sin(k[i])), (x1, w1 * math.cos(k[i + 1]), z1 + h1 * math.sin(k[i + 1])), (x0, w0 * math.cos(k[i + 1]), z0 + h0 * math.sin(k[i + 1]))] for i in range(10)], c * (.55 if x0 > .09 else 1))
    for y in (-.022, .022):
        rod(F, 'paint', (.01, y, 0), (.01, y, .08), .005, (.35, .10, .08))
    clumps.append((F.pts((0, 0, .13)), .3, 'tree', 5))


def clutter(B, r, rich=1.0):
    """Roof furniture for a flat roof, placed with room round each piece."""
    a, b = B['a'] - .8, B['b'] - .8; used = []
    def spot(rad):
        for _ in range(30):
            s, n = r.uniform(-a + rad, a - rad) if a > rad else 0, r.uniform(-b + rad, b - rad) if b > rad else 0
            if all(math.hypot(s - x, n - y) > rad + q for x, y, q in used):
                used.append((s, n, rad)); return s, n
    def put(fn, rad, *k):
        p = spot(rad)
        if p:
            fn(B, r, *p, *k)
    if min(a, b) > 2.6:
        put(stair_head, 2.1)
    if r.random() < .38 * rich:
        put(tank, 1.6, r.uniform(.8, 1))
    for fn, rad, n in ((chimney, .8, r.randint(1, 3)), (ac, .8, r.randint(0, 3)), (vent, .3, r.randint(1, 3)), (skylight, 1.2, r.randint(0, 1)), (aerial, .5, r.randint(1, 2)), (dish, .5, r.randint(0, 2))):
        for _ in range(int(round(n * rich))):
            put(fn, rad)
    return used


# ---------------------------------------------------------------- street

clumps = []           # soft or rounded things that get a relief card: centre, radius, layer, cells


def tree(o, r, h=8.6, spread=2.7, n=8500, col=None, cells=10):
    """Trunk, forked limbs, then leaves in tufts at the ends of the twigs."""
    F = Frame(o, layer='tree').turn(r.uniform(0, 6)); bark = lin('#4a3a2c'); tips = []
    def limb(p, d, L, rad, depth):
        q = p + d * L; m = (p + q) / 2 + np.array([r.gauss(0, .05), r.gauss(0, .05), .03]) * L; rod(F, 'bark', p, m, rad, bark); rod(F, 'bark', m, q, rad * .8, bark)
        if depth == 0:
            tips.append(q); tips.append(m); return
        for _ in range(3 if depth > 1 else 4):
            e = d + np.array([r.gauss(0, .55), r.gauss(0, .55), r.gauss(.08, .28)]); e /= np.linalg.norm(e); limb(q, e, L * r.uniform(.62, .80), rad * .6, depth - 1)
    limb(np.zeros(3), np.array([r.gauss(0, .03), r.gauss(0, .03), 1.0]), h * .30, .13, 0); tips.clear()
    for _ in range(4):
        e = np.array([r.gauss(0, .5), r.gauss(0, .5), 1]); limb(np.array([0, 0, h * .29]), e / np.linalg.norm(e), h * .20, .075, 3)
    T = np.array(tips); c = np.array([0, 0, h * .64]); q = (T - c) / np.array([spread, spread, h * .36]); T = c + (T - c) / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1)
    g = lin(col or r.choice(['#6d8436', '#7c8a38', '#5d7a34', '#8f8a34'])); rn = np.random.default_rng(r.randrange(1 << 30))
    P = T[rn.integers(0, len(T), n)] + rn.normal(0, 1, (n, 3)) * [.30, .30, .22]; d = rn.normal(0, 1, (n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); e = np.cross(d, rn.normal(0, 1, (n, 3))); e /= np.linalg.norm(e, axis=1, keepdims=True); s = rn.uniform(.06, .12, (n, 1))
    quads(F, 'leaf', np.stack([P - d * s, P - e * s * .6, P + d * s, P + e * s * .6], 1), g * rn.uniform(.55, 1.5, (n, 1)) * (1 + rn.normal(0, .12, (n, 3))))
    clumps.append((F.pts((0, 0, h * .56)), max(spread, h * .5) + .7, 'tree', cells))


def car(o, a, r, col, kind='hatch'):
    """Lofted body with glasshouse, wheels and lamps."""
    F = Frame(o, layer='car').turn(a); L, zb = {'hatch': (4.0, 1.46), 'sedan': (4.5, 1.42), 'van': (4.9, 1.95)}[kind]; hl = L / 2
    if kind == 'van':
        X = [-hl, -hl + .12, -hl + .3, hl - 1.6, hl - 1.0, hl - .35, hl]; Z = [1.0, 1.85, zb, zb, 1.18, 1.02, .72]
    elif kind == 'sedan':
        X = [-hl, -hl + .15, -hl + .85, -hl + 1.55, -hl + 2.45, hl - 1.45, hl - .25, hl]; Z = [.72, .98, 1.02, zb - .02, zb, 1.0, .86, .62]
    else:
        X = [-hl, -hl + .10, -hl + .55, -hl + 1.3, -hl + 2.2, hl - 1.25, hl - .25, hl]; Z = [.80, 1.02, 1.36, zb, zb - .02, 1.0, .86, .60]
    nx, nq = 84, 22; x = np.linspace(-hl, hl, nx + 1); zt = np.interp(x, X, Z); k = np.ones(7) / 7; zt = np.convolve(np.pad(zt, 3, 'edge'), k, 'valid'); belt = np.minimum(zt, .94 + .02 * x / hl)
    half = .87 * (1 - np.abs(x / hl) ** 7 * .22 - np.abs(x / hl) ** 2 * .03)
    prof = []
    for i in range(nx + 1):
        H, b, w = zt[i], belt[i], half[i]; g = max(H - b, 0); p = []
        for q in np.linspace(0, 1, 9):
            z = .24 + (b - .24) * q; p.append((w * (.95 + .05 * math.sin(math.pi * min(1, q * 1.15))) - .04 * max(0, q - .85) / .15, z))
        w1 = p[-1][0]; tw = w1 - .30 * min(1, g / .45)
        for q in np.linspace(.2, 1, 5):
            p.append((w1 + (tw - w1) * q ** 1.3, b + (g - .05 * min(1, g / .2)) * q))
        e = p[-1]
        for q in np.linspace(.125, 1, 8):
            p.append((e[0] * (1 - q), e[1] + .05 * min(1, g / .2 + .4) * (1 - (1 - q) ** 2.2)))
        prof.append(p)
    P = np.array(prof); c = lin(col); V, C, G = [], [], []; slope = np.gradient(zt, x)
    for s in (-1, 1):
        for i in range(nx):
            for j in range(P.shape[1] - 1):
                q = [(x[i], s * P[i, j, 0], P[i, j, 1]), (x[i + 1], s * P[i + 1, j, 0], P[i + 1, j, 1]), (x[i + 1], s * P[i + 1, j + 1, 0], P[i + 1, j + 1, 1]), (x[i], s * P[i, j + 1, 0], P[i, j + 1, 1])]
                q = q if s < 0 else q[::-1]; xm = (x[i] + x[i + 1]) / 2; g = zt[i] - belt[i]
                roof = zt[i] > zb - .10
                pil = min(abs(xm - p) for p in ((X[3] + .1, 0) if kind != 'van' else (hl - 1.75,)))
                side = 8 <= j < 12 and g > .16 and pil > .05 and (kind != 'van' or xm > hl - 1.75)
                screen = j >= 13 and g > .06 and not roof and abs(slope[i]) > .22 and (kind != 'van' or xm > 0)
                if side or screen:
                    G.append(q)
                else:
                    k = c
                    if P[i, j, 1] < .33:
                        k = np.array([.02, .02, .02])
                    elif xm > hl - .16 and .5 < P[i, j, 1] < .78 and P[i, j, 0] > .5:
                        k = np.array([.75, .75, .7])
                    elif xm < -hl + .12 and .6 < P[i, j, 1] < .95 and P[i, j, 0] > .55:
                        k = np.array([.45, .02, .015])
                    V.append(q); C.append(k)
    quads(F, 'car', V, C); quads(F, 'pane', G, (.55, .55, .55))
    for wx in (-hl + .78, hl - .80):
        for s in (-1, 1):
            f = F.at(wx, s * .80, .31); A = np.linspace(0, 2 * math.pi, 21)
            for rad, d, cc in ((.375, .062, (.012, .012, .012)), (.315, .075, (.018, .018, .018)), (.20, .082, (.33, .33, .34))):
                quads(f, 'paint', [[(0, s * d, 0), (rad * math.cos(A[i]), s * d, rad * math.sin(A[i])), (rad * math.cos(A[i + 1]), s * d, rad * math.sin(A[i + 1])), (0, s * d, 0)] for i in range(20)], cc)
    return F


def person(o, a, r):
    F = Frame(o).turn(a); c, l = jit(r.choice(['#37424f', '#6b3b30', '#8a7a5c', '#2e3a36', '#b08a54']), r), jit(r.choice(['#23262d', '#3c3a38', '#4a4f60']), r); st = r.uniform(.12, .26)
    for s in (-1, 1):
        V0 = np.array([s * st * .8, s * .07, .06]); V1 = np.array([0, s * .08, .86]); rod(F, 'paint', V0, (V0 + V1) / 2 + np.array([.03, 0, 0]), .055, l); rod(F, 'paint', (V0 + V1) / 2 + np.array([.03, 0, 0]), V1, .075, l); box(F, 'paint', V0[0] - .07, V0[0] + .16, V0[1] - .045, V0[1] + .045, 0, .08, (.02, .02, .02))
        rod(F, 'paint', (0, s * .20, 1.38), (-s * .10, s * .25, 1.08), .045, c); rod(F, 'paint', (-s * .10, s * .25, 1.08), (-s * .10 + .10, s * .23, .84), .038, c)
    tube(F, 'paint', 0, 0, .82, 1.15, .17, .16, c, 10, False); tube(F, 'paint', 0, 0, 1.15, 1.45, .16, .19, c, 10); tube(F, 'paint', .01, 0, 1.45, 1.55, .055, .055, lin('#9a6a4c'), 8, False)
    for i, (z, q) in enumerate(((1.53, .07), (1.58, .10), (1.66, .11), (1.73, .08))):
        tube(F, 'paint', .015, 0, z, z + .07, q, q * .85, lin('#9a6a4c') if i < 1 else lin(r.choice(['#2a1f18', '#3d2a1c'])), 10)


def lamp_post(x, y, side, r, wire=None):
    f = Frame((x, y, GROUND + .14), (1, 0, 0), (0, 1, 0), layer='relief'); c = lin('#25302e')
    box(f, 'metal', -.11, .11, -.11, .11, 0, .9, c); box(f, 'metal', -.055, .055, -.055, .055, .9, 7.3, c); stand(f, -.11, .11, -.11, .11, 0, .9, 'relief', .5, .1, '-t'); stand(f, -.055, .055, -.055, .055, .9, 7.3, 'relief', .5, .1, '-t')
    e = 1.7 * side; box(f, 'metal', min(0, e), max(0, e), -.035, .035, 7.1, 7.17, c); stand(f, min(0, e), max(0, e), -.035, .035, 7.1, 7.17, 'relief', .5, .1)
    a = sorted((e * .72, e * 1.25)); box(f, 'metal', *a, -.13, .13, 7.04, 7.16, c); box(f, 'glow', *a, -.10, .10, 7.015, 7.04, (5.5, 3.2, 1.35)); stand(f, *a, -.13, .13, 7.01, 7.16, 'relief', .8, .1)


def street(r):
    F = Frame((0, 0, GROUND), (1, 0, 0), (0, 1, 0)); f = lambda x0, x1, y0, y1, z, mat, c, **k: quads(F, mat, [[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]], lin(c), 0, [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]])
    Y0, Y1 = -240, 250
    f(-900, -17.6, -700, 700, -.04, 'asphalt', '#565960'); f(-17.7, -2.6, Y0, Y1, 0, 'asphalt', '#565960')
    f(-5.6, -2.6, Y0, Y1, .14, 'slab', '#9a958d')
    # Raised pavements round each block, with kerbs
    def pave(x0, x1, y0, y1):
        f(x0, x1, y0, y1, .14, 'slab', '#9a958d'); c = lin('#a39c90')
        for i in range(int((y1 - y0) / 1.0)):
            for x in (x1,):
                box(F, 'paint', x - .02, x + .13, y0 + i, y0 + i + .985, -.05, .15, jit(c, r, .06), '-t', .4)
        for i in range(int((x1 - x0) / 1.0)):
            for y in (y0 - .13, y1):
                box(F, 'paint', x0 + i, x0 + i + .985, y, y + .15, -.05, .15, jit(c, r, .06), '-t', .4)
    for y0, y1 in ((5, 43), (55, 95), (107, 170), (182, 246), (-45, -7), (-97, -57), (-156, -109), (-232, -168)):
        pave(-74, -17.6, y0 - 2.4, y1 + 2.4)
        pave(-136, -82, y0 - 2.4, y1 + 2.4)
    # Tram rails in a paved bed
    f(-15.0, -9.2, Y0, Y1, .006, 'sett', '#7a746c')
    for x in (-14.35, -12.915, -11.05, -9.615):
        box(F, 'steel', x - .035, x + .035, Y0, Y1, 0, .012, lin('#8c8a86'), '-t'); box(F, 'paint', x + .04, x + .075, Y0, Y1, 0, .0085, (.012, .012, .012), '-t')
    # Markings, worn
    w = '#cfcabb'
    for y in (3.0, -5.2, 41, 56.2, -43.2, -58):
        for i in range(12):
            f(-17.2 + i * .98, -16.7 + i * .98, y - 1.3, y + 1.3, .010, 'mark', w)
    for i in range(40):
        f(-22 - i * 3.6, -23.7 - i * 3.6, -1.07, -.93, .012, 'mark', w)
    for _ in range(26):
        x, y, a, b = r.uniform(-17, -6), r.uniform(-40, 44), r.uniform(.6, 1.6), r.uniform(.8, 5); f(x, x + a, y, y + b, .004 + r.random() * .001, 'asphalt', r.choice(['#4a4b50', '#66655f', '#434449']))
    for _ in range(16):
        x, y, a, b = r.uniform(-120, -24), r.uniform(-4.4, 2.4), r.uniform(.8, 6), r.uniform(.6, 1.6); f(x, x + a, y, y + b, -.036 + r.random() * .001, 'asphalt', r.choice(['#4a4b50', '#66655f', '#434449']))
    for _ in range(14):
        x, y = r.uniform(-17, -8), r.uniform(-30, 40); tube(F.at(x, y, 0), 'metal', 0, 0, 0, .012, .33, .33, lin('#4a4642'), 20)
    # Fallen leaves gather along the kerb
    V, C = [], []
    for _ in range(5200):
        x = -17.45 + abs(r.gauss(0, .35)) if r.random() < .55 else -18.6 + r.gauss(0, .9); y = r.uniform(-45, 50); z = .02 if x > -17.6 else .16; a = r.uniform(0, 6.28); q = r.uniform(.035, .065); u, v = np.array([math.cos(a), math.sin(a), 0]) * q, np.array([-math.sin(a), math.cos(a), 0]) * q * .7; p = np.array([x, y, z + r.random() * .01]); V.append([p - u, p - v, p + u, p + v]); C.append(lin(r.choice(['#b98a34', '#a86a2c', '#7d7a34', '#8f5a2c'])) * r.uniform(.6, 1.2))
    quads(F, 'leaf', V, C)
    # Cafe tables, benches, bins, bollards, bicycles as bars
    def seat(x, y, a):
        g = F.at(x, y, .14).turn(a); c = lin(r.choice(['#b5432f', '#2f6f70', '#c9b38a'])); tube(g, 'paint', 0, 0, .70, .74, .32, .32, lin('#d9d2c2'), 16); rod(g, 'metal', (0, 0, 0), (0, 0, .7), .03, IRON)
        for s in (-1, 1):
            box(g, 'paint', s * .62 - .2, s * .62 + .2, -.2, .2, .42, .46, c); box(g, 'paint', s * .82 - .02, s * .82 + .02, -.2, .2, .46, .88, c)
            for p in ((-.18, -.18), (.18, -.18), (.18, .18), (-.18, .18)):
                rod(g, 'metal', (s * .62 + p[0], p[1], 0), (s * .62 + p[0], p[1], .42), .012, IRON)
    for i in range(5):
        seat(-19.3 + r.uniform(-.2, .2), 6.6 + i * 1.75, r.uniform(-.3, .3))
    for i in range(4):
        seat(-23.5 - i * 1.9, 3.75, 1.57 + r.uniform(-.2, .2))
    for y in (-10.5, 19.5, 31.0, -26):
        g = F.at(-18.6, y, .14); box(g, 'paint', -.22, .22, -.85, .85, .42, .47, lin('#7a5638')); box(g, 'paint', -.26, -.22, -.85, .85, .5, .86, lin('#7a5638')); box(g, 'metal', -.2, .2, -.7, -.64, 0, .42, IRON); box(g, 'metal', -.2, .2, .64, .7, 0, .42, IRON)
        tube(F.at(-18.4, y + 1.5, .14), 'metal', 0, 0, 0, .95, .24, .27, lin('#2d4a3c'), 14)
    for y in list(np.arange(-6.2, -9, -1.2)) + list(np.arange(6.0, 9.5, 1.2)):
        tube(F.at(-17.95, y, .14), 'metal', 0, 0, 0, .85, .06, .06, lin('#25302e'), 10)
    for y in (12.2, 12.9, 13.6, -14.2, -14.9):
        g = F.at(-18.2, y, .14).turn(r.uniform(-.1, .1)); c = lin(r.choice(['#b5432f', '#2f6f70', '#c9b38a', '#22303a']))
        for x in (-.52, .52):
            A = np.linspace(0, 6.283, 17)
            for i in range(16):
                rod(g, 'metal', (x + .33 * math.cos(A[i]), 0, .33 + .33 * math.sin(A[i])), (x + .33 * math.cos(A[i + 1]), 0, .33 + .33 * math.sin(A[i + 1])), .014, (.02, .02, .02))
        for a, b in (((-.52, .33), (-.08, .33)), ((-.08, .33), (.4, .82)), ((-.18, .84), (.4, .82)), ((-.08, .33), (-.18, .9)), ((-.52, .33), (-.18, .84)), ((.52, .33), (.38, .98))):
            rod(g, 'metal', (a[0], 0, a[1]), (b[0], 0, b[1]), .017, c)
        box(g, 'paint', -.3, -.08, -.06, .06, .9, .95, (.02, .02, .02)); rod(g, 'metal', (.36, -.27, 1.0), (.36, .27, 1.0), .014, IRON)
    # People, small and far enough to be only a gait and a shadow
    for x, y, a in ((-47, -4.9, .1), (-52, 3.9, 3.0), (-53.1, 3.4, 3.1), (-66, -4.6, 3.2), (-78, .8, 1.4), (-34, 3.5, .2), (-90, 3.3, 3), (-18.9, 24.5, 1.6), (-19.2, -22, -1.5), (-104, -4.4, 0), (-19.4, 36, 1.5), (-41, -4.8, 3)):
        person((x, y, GROUND + .14), a, r)


def tram(y0, y1, r):
    """Two-car tram at its stop: cream over teal, no markings."""
    c, d = lin('#d9cfb6'), lin('#2a6e6e'); m = (y0 + y1) / 2; F = Frame((-13.63, m, GROUND), (0, 1, 0), (1, 0, 0), layer='relief'); hw = 1.18; L = (y1 - y0) / 2
    for a, b in ((-L, -.35), (.35, L)):
        for s0, s1, w0, w1 in ((a, b, hw, hw),):
            box(F, 'car', a, b, -hw, hw, .32, 1.12, d); box(F, 'car', a, b, -hw, hw, 1.12, 1.30, c); box(F, 'car', a, b, -hw, hw, 2.45, 2.95, c)
            for i in range(6):
                q, t = i / 6 * 1.57, (i + 1) / 6 * 1.57; V = []
                for s in (-1, 1):
                    V.append([(a, s * (hw - .35 + .35 * math.cos(q)), 2.95 + .35 * math.sin(q)), (b, s * (hw - .35 + .35 * math.cos(q)), 2.95 + .35 * math.sin(q)), (b, s * (hw - .35 + .35 * math.cos(t)), 2.95 + .35 * math.sin(t)), (a, s * (hw - .35 + .35 * math.cos(t)), 2.95 + .35 * math.sin(t))])
                quads(F, 'car', V, c * .95)
            box(F, 'car', a, b, -hw + .22, hw - .22, 2.95, 3.26, c)
            quads(F, 'paint', [[(a, -hw + .35, 3.3), (b, -hw + .35, 3.3), (b, hw - .35, 3.3), (a, hw - .35, 3.3)]], lin('#8f8b80'), .6)
            for s in (-1, 1):
                quads(F, 'glow', [[(a + .1, s * (hw - .10), 1.3), (b - .1, s * (hw - .10), 1.3), (b - .1, s * (hw - .10), 2.45), (a + .1, s * (hw - .10), 2.45)]], np.array([1, .74, .44]) * .75)
                quads(F, 'glass', [[(a, s * (hw - .03), 1.3), (b, s * (hw - .03), 1.3), (b, s * (hw - .03), 2.45), (a, s * (hw - .03), 2.45)]], (1, 1, 1))
                for x in np.arange(a, b + .1, (b - a) / 8):
                    box(F, 'car', x - .05, x + .05, min(s * (hw - .06), s * hw), max(s * (hw - .06), s * hw), 1.3, 2.45, c)
                for x in (a + (b - a) * .30, a + (b - a) * .72):
                    box(F, 'paint', x - .65, x + .65, min(s * hw, s * (hw + .015)), max(s * hw, s * (hw + .015)), .4, 2.5, d * .6); quads(F, 'glow', [[(x + e - .22, s * (hw + .02), 1.0), (x + e + .22, s * (hw + .02), 1.0), (x + e + .22, s * (hw + .02), 2.3), (x + e - .22, s * (hw + .02), 2.3)] for e in (-.31, .31)], np.array([1, .72, .42]) * .6)
            for e, k in ((a, -1), (b, 1)):
                quads(F, 'pane', [[(e + k * .004, -hw + .15, 1.35), (e + k * .004, hw - .15, 1.35), (e + k * .004, hw - .15, 2.45), (e + k * .004, -hw + .15, 2.45)]], (.7, .7, .7))
                for q in (-.82, .82):
                    quads(F, 'glow', [[(e + k * .006, q - .13, .78), (e + k * .006, q + .13, .78), (e + k * .006, q + .13, .92), (e + k * .006, q - .13, .92)]], np.array([1, .86, .62]) * 5 if k < 0 else (1.6, .05, .03))
            for i in range(3):
                x = a + (b - a) * (.2 + .3 * i); box(F, 'paint', x - .7, x + .7, -.55, .55, 3.3, 3.58, lin('#a7a398'), '-t', .5); stand(F, x - .7, x + .7, -.55, .55, 3.3, 3.58, 'relief', .7, .12, '-t')
        stand(F, a, b, -hw, hw, .3, 2.98, 'relief', .8, .3, '-t +t')
        for s in (-1, 1):
            c3 = [(a, s * hw, 2.95), (a, s * (hw - .32), 2.95), (a, s * (hw - .32), 3.28)]; quads(F, 'car', [[*c3, c3[2]]], c); q0, q1, q2 = (F.pts(x) for x in ((a, s * hw, 2.98), (a, s * (hw - .3), 2.98), (a, s * (hw - .3), 3.3)))
            patch(q0, q1 - q0, q2 - q1, 'relief', .8, .2, [(0, 0), (1, 0), (1, 1), (1, 1)]) if s < 0 else patch(q1, q0 - q1, q2 - q1, 'relief', .8, .2, [(0, 0), (1, 0), (0, 1), (0, 1)])
            e, g = (a, b) if s > 0 else (b, a); o = F.pts((e, s * hw, 2.98)); patch(o, F.pts((g, s * hw, 2.98)) - o, F.pts((e, s * (hw - .30), 3.3)) - o, 'relief', .8, .3)
        stand(F, a, b, -hw + .30, hw - .30, 2.98, 3.3, 'relief', .8, .3, '+n -n +t -t'); o = F.pts((a, -hw + .30, 3.3)); patch(o, F.pts((a, hw - .30, 3.3)) - o, F.pts((b, -hw + .30, 3.3)) - o, 'relief', .8, .2)
    box(F, 'cloth', -.4, .4, -hw + .12, hw - .12, .45, 3.1, (.03, .03, .03)); stand(F, -.4, .4, -hw + .12, hw - .12, .45, 3.1, 'relief', .4, .1, '-t')
    x = -L * .45
    for a, b in (((x, 3.4), (x + .9, 4.6)), ((x + .9, 4.6), (x + .1, 5.85))):
        for s in (-.4, .4):
            ribbon(F.pts((a[0], s, a[1])), F.pts((b[0], s * .8, b[1])), .022, IRON)
    ribbon(F.pts((x + .1, -.8, 5.87)), F.pts((x + .1, .8, 5.87)), .03, IRON)


# ---------------------------------------------------------------- plan of the neighbourhood

def layout():
    r = R
    # Blocks opposite, either side of a street that runs away from us, a little off the sun
    def B_(y0, y1, fl, x0=-33.5, x1=-21, **k):
        st = style(r, k.get('mat')); st.update(lit=.58); st.update(k); return building(x0, x1, y0, y1, fl, st, 0, r.randrange(9999), True, name=k.get('name', ''))
    corner = dict(street=['+x', '-y'], eaves=['+x', '-y'])
    R1 = B_(5, 15.5, 4, name='R1', mat='stucco', col='#cdb48a', trim='#dcd2bd', frame='#37504c', shutters='#4c6a62', surround=True, head='hood', w=1.05, h=1.85, bay=2.62, sash='case', lites=2, balc=3, cornice='bracket', quoins=True, awning=True, **corner)
    R2 = B_(15.5, 27, 5, name='R2', mat='brick', col='#8a4732', trim='#c8b99e', frame='#d9d2c2', head='stone', w=1.12, h=1.80, bay=2.85, sash='sash', lites=2, escape=1, cornice='bracket', corn='#4a5a50', mural='-y', ac=.14)
    R3 = B_(27, 36, 5, mat='stucco', col='#c98f5e', trim='#e0d4bc', head='none', surround=True, shutters='#5b7276', w=1.0, h=1.9, bay=2.25, sash='case', balc=2, cornice='plain')
    R4 = B_(36, 43, 4, mat='brick', col='#a5775a', roof='mansard', cornice='none', eaves=[])
    L1 = B_(-19, -7, 5, name='L1', mat='brick', col='#6f3b2d', trim='#c3b294', frame='#24302e', head='hood', w=1.15, h=1.9, bay=2.4, sash='sash', lites=3, cornice='bracket', corn='#b9a888', street=['+x', '+y'], eaves=['+x', '+y'])
    L2 = B_(-29, -19, 4, mat='stucco', col='#a9b3a2', trim='#ddd6c6', head='stone', w=1.0, h=1.8, bay=2.5, sash='case', roof='mansard', eaves=[])
    L3 = B_(-45, -29, 6, mat='brick', col='#9c6243', trim='#cfc2a8', head='arch', escape=2, w=1.1, h=1.75, bay=2.7, sash='sash', lites=2, cornice='bracket')
    for y0, y1, fl in ((55, 67, 5), (67, 82, 6), (82, 95, 4), (107, 121, 6), (121, 139, 5), (139, 152, 6), (152, 170, 4), (182, 200, 6), (200, 222, 5), (-71, -57, 5), (-84, -71, 6), (-97, -84, 4), (-122, -109, 6), (-138, -122, 5), (-156, -138, 6), (-186, -168, 5), (-208, -186, 6)):
        st = style(r); building(-33.5, -21, y0, y1, fl, st, 1, r.randrange(9999), True)
    for i, x in enumerate((-20, -6, 8)):
        building(x, x + 13.8, 246 + i * 3, 262, (6, 5, 6)[i], style(r), 1, r.randrange(9999), True); building(x, x + 13.8, -250, -234 - i * 3, (5, 6, 5)[i], style(r), 1, r.randrange(9999), True)
    for B in (R2, R3, L1, L3):
        clutter(B, random.Random(B['seed'] + 1), 1.0)
    # Roof garden opposite the window
    q = random.Random(4); terrace(R1, q, -.6, 5.6, -4.4, 1.6); stair_head(R1, q, -4.6, -2.6); chimney(R1, q, 4.4, 4.5, 1.7, 1.3); chimney(R1, q, -4.9, -4.3, 1.5); ac(R1, q, -3.3, -1.2); ac(R1, q, -3.3, -2.8, .9); vent(R1, q, -1.5, 4.2); vent(R1, q, -5.0, .6); skylight(R1, q, .6, 3.2); washing(R1, q, -1.5, -4.2, .8, 2.0); aerial(R1, q, -4.6, 4.5, 3.4); dish(R1, q, 5.3, 4.6)
    tank(R2, q, -1.2, -2.2, 1.0)
    for y, a in ((-2.9, 1.9), (-2.45, .4), (-2.0, 2.6), (2.6, -.5), (4.4, 1.2)):
        pigeon(R1['F'].pts((R1['a'] + .22, y, R1['H'] + R1['p'])), a, q)
    for y, a in ((3.1, .3), (3.5, 1.4)):
        pigeon(L1['F'].pts((L1['a'] + .2, y, L1['H'] + L1['p'])), a, q)
    for B in (R4, L2):
        chimney(B, q, 0, B['b'] - 1.6, 1.4, 1.3); chimney(B, q, -2, -B['b'] + 1.5, 1.2); aerial(B, q, 1, 0)
    # Rows along the side streets and further blocks
    def ring(X0, X1, Y0, Y1, first=False, tall=0):
        d = 12.5
        def lot(x0, x1, y0, y1, fronts):
            c = np.array([(x0 + x1) / 2, (y0 + y1) / 2]); D = np.hypot(*(c - EYE[:2])); az = math.atan2(c[1] - EYE[1], -(c[0] - EYE[0]))
            fl = r.choice([3, 4, 4, 5, 5, 5, 6, 6]) + (1 if D > 85 and r.random() < .3 else 0)
            # Keep the lane of the sun low
            if abs(az + SKY.SUN_AZ) < .16:
                fl = min(fl, 5)
            st = style(r); st['street'] = fronts; st['eaves'] = fronts; st['roof'] = r.choices(['flat', 'gable', 'mansard'], [6, 2.6, 1.6])[0]
            b = building(x0, x1, y0, y1, fl, st, 0 if D < 52 else 1, r.randrange(9999), True, fh=r.uniform(3.0, 3.3))
            q = random.Random(b['seed'] + 1)
            if st['roof'] == 'flat':
                clutter(b, q, 1.0 if D < 75 else .6 if D < 110 else .35)
            elif st['roof'] == 'gable' and D < 130:
                l, w, h, T = b['ridge']
                for _ in range(q.randint(1, 2)):
                    s = q.uniform(-l * .8, l * .8); f = T.at(s, w * q.choice([-.35, .35]), h * .55, 'relief'); c_ = lin(q.choice(BRICK[:4])); e = h * .45 + q.uniform(.7, 1.3)
                    box(f, 'brick', -.45, .45, -.28, .28, 0, e, c_, '-t', .5); box(f, 'paint', -.5, .5, -.33, .33, e, e + .1, lin('#8d8272')); stand(f, -.45, .45, -.28, .28, 0, e + .1, 'relief', 1, .15, '-t')
            elif D < 130:
                chimney(b, q, q.uniform(-1, 1), b['b'] - 2, 1.3, 1.1)
        def run(a0, a1):
            x = a0; out = []
            while x < a1 - 5:
                w = r.uniform(7.5, 14); w = a1 - x if a1 - x - w < 7 else w; out.append((x, x + w)); x += w
            return out
        for a, b in run(X0, X1 - (d if first else 0)):
            lot(a, b, Y0, Y0 + d, ['-y'] + (['+x'] if b == X1 else [])); 
        for a, b in run(X0, X1 - (d if first else 0)):
            lot(a, b, Y1 - d, Y1, ['+y'] + (['+x'] if b == X1 else []))
        for a, b in run(Y0 + d, Y1 - d):
            if not first:
                lot(X1 - d, X1, a, b, ['+x'])
            lot(X0, X0 + d, a, b, ['-x'])
        # Yards with sheds
        cx0, cx1, cy0, cy1 = X0 + d + .5, X1 - d - .5, Y0 + d + .5, Y1 - d - .5
        if X1 > -90:
            for _ in range(3):
                x, y = r.uniform(cx0, cx1 - 5), r.uniform(cy0, cy1 - 4); st = style(r); st['roof'] = 'gable'; st['eaves'] = []; building(x, x + 5, y, y + 4, 1, st, 1, r.randrange(9999), gh=2.8)
            if X1 > -60:
                tree((r.uniform(cx0 + 2, cx1 - 2), r.uniform(cy0 + 2, cy1 - 2), GROUND), r, 11.5, 3.8, 9000, cells=7)
    ring(-72, -21, 5, 43, True); ring(-72, -21, -45, -7, True)
    ring(-134, -84, 5, 43); ring(-134, -84, -45, -7); ring(-72, -21 - 12.5, 55, 95); ring(-134, -84, 55, 100); ring(-72, -33.5, -97, -57); ring(-134, -84, -100, -57)
    ring(-196, -146, 5, 48); ring(-196, -146, -50, -7); ring(-196, -146, 60, 112); ring(-196, -146, -112, -62)
    skyline(r)
    # Street life
    street(r); tram(9.5, 33.5, r)
    for y in (-37, -30.5, -23, -15.5, 8.6, 16.5, 23.8, 32.4, 39.6):
        tree((-18.55, y, GROUND + .14), r, r.uniform(7.2, 8.8), r.uniform(2.1, 2.7), 8000, cells=9 if -26 < y < 26 else 7)
    for x, y in ((-41, 3.6), (-49, -5.6), (-58, 3.6), (-67, -5.6), (-90, 3.5), (-101, -5.5), (-113, 3.5)):
        tree((x, y, GROUND + .14), r, r.uniform(6.2, 7.6), r.uniform(1.8, 2.3), 6500 if x > -60 else 3500, cells=7 if x > -60 else 5)
    P = ['#8d2f22', '#2f5a66', '#c9c5bb', '#4a525c', '#b98a3a', '#7f8a8c', '#e2dccd', '#46583c', '#5c6f86', '#6b5a4a']
    y = -42
    while y < 41:
        k = r.choice(['hatch', 'hatch', 'sedan', 'van' if r.random() < .5 else 'hatch']); L = {'hatch': 4, 'sedan': 4.5, 'van': 4.9}[k]
        if not (-10.5 < y < 6.2) and r.random() < .82:
            car((-16.62 + r.uniform(-.06, .06), y + L / 2, GROUND), math.pi / 2 * r.choice([1, 1, -1]) + r.uniform(-.015, .015), r, r.choice(P), k); clumps.append((np.array([-16.62, y + L / 2, GROUND + .75]), L / 2 + .25, 'car', 8 if abs(y) < 27 else 6))
        y += L + r.uniform(.6, 1.4)
    x = -27
    while x > -130:
        for s, yy in ((0, 1.75), (3.14159, -3.75)):
            if r.random() < .7 and not -83 < x < -72:
                k = r.choice(['hatch', 'sedan', 'hatch', 'van']); car((x, yy, GROUND - .03), s + r.uniform(-.02, .02), r, r.choice(P), k)
                if x > -70:
                    clumps.append((np.array([x, yy, GROUND + .75]), 2.7, 'car', 6))
        x -= r.uniform(5.4, 7)
    Y = (-34, -11.5, 12.5, 36.0)
    for y in Y:
        lamp_post(-17.95, y, 1, r)
    for i, x in enumerate((-30, -48, -66, -92, -116)):
        street_lamp(x, 3.1 if i % 2 else -5.1, -1 if i % 2 else 1)
    # Overhead line: contact wire, carrier, and spans to the house fronts
    for x in (-13.63, -10.33):
        for y in range(-48, 56, 8):
            hang((x, y, GROUND + 5.92), (x, y + 8, GROUND + 5.92), .0, .008, IRON, 1); hang((x, y, GROUND + 6.75), (x, y + 8, GROUND + 6.75), .55, .008, IRON, 4)
            ribbon((x, y, GROUND + 5.92), (x, y, GROUND + 6.75), .006, IRON)
    for y in range(-40, 56, 16):
        hang((-20.9, y, GROUND + 7.6), (-2.7, y, GROUND + 7.6), .85, .008, IRON, 6)
    # Telephone wires over the side street
    hang((-22.5, 5, -3.4), (-23.2, -7, -1.2), .7, .010, IRON, 10); hang((-24.2, 5, -4.3), (-23.4, -7, -1.4), .8, .008, IRON, 10); hang((-38, 5, -4), (-38.5, -7, -5), .6, .010, IRON, 8)
    # Bulbs zigzag down the side street, over the café tables
    for (x0, y0, z0), (x1, y1, z1) in zip(((-23.5, 5, -7.4), (-27.5, -7, -7.0), (-32, 5, -7.6), (-37, -7, -7.2), (-42.5, 5, -7.8)), ((-27.5, -7, -7.0), (-32, 5, -7.6), (-37, -7, -7.2), (-42.5, 5, -7.8), (-49, -7, -7.4))):
        festoon((x0, y0, z0), (x1, y1, z1), .7, .72, .034)
    # Our own side of the street: it catches the full sun and throws it back across
    st = style(r, 'stucco'); st.update(col='#9aa0a4', lit=.1, roof='flat', cornice='none', shutters=None)
    F = Frame((-2.62, 58, GROUND), (0, -1, 0), (-1, 0, 0)); H = 25.5; L = 116; holes = []; rr = random.Random(3)
    for j in range(8):
        for i in range(40):
            if rr.random() < .93:
                c = 1.45 + i * 2.9; holes.append((c - .55, c + .55, .9 + j * 3.15, 2.7 + j * 3.15))
    wall(F, 'stucco', '#9aa0a4', L, H, holes)
    for a, b, c, d in holes:
        window(F.at((a + b) / 2, 0, c), rr, b - a, d - c, st, False, 1)


def street_lamp(x, y, s):
    """Older lantern post for the side street."""
    f = Frame((x, y, GROUND + .14), (1, 0, 0), (0, 1, 0), layer='relief'); c = lin('#25302e')
    box(f, 'metal', -.05, .05, -.05, .05, 0, 4.2, c); stand(f, -.05, .05, -.05, .05, 0, 4.2, 'relief', .6, .1, '-t'); box(f, 'glow', -.15, .15, -.15, .15, 4.25, 4.7, (4.2, 2.4, 1.0)); box(f, 'metal', -.2, .2, -.2, .2, 4.7, 4.82, c); stand(f, -.17, .17, -.17, .17, 4.2, 4.82, 'relief', .9, .1)


def skyline(r):
    """Everything past two hundred metres: districts at their own angles, a few landmarks."""
    sun = -SKY.SUN_AZ; placed = []
    def put(az, D, w, d, h, st, turn, fl=None):
        cx, cy = EYE[0] - D * math.cos(az), EYE[1] + D * math.sin(az); fh = 3.3 if not st.get('band') else 3.6
        building(cx - d / 2, cx + d / 2, cy - w / 2, cy + w / 2, max(1, int(h / fh)), st, 2, r.randrange(9999), M=turn, fh=fh, gh=fh); return cx, cy
    for d0, d1, n in ((205, 300, 62), (300, 460, 66), (460, 950, 62)):
        k = 0
        for _ in range(n * 9):
            if k == n:
                break
            az, D = r.uniform(-1.18, 1.18), r.uniform(d0, d1); cx, cy = -D * math.cos(az), D * math.sin(az); s = 1 + (D - 200) / 500; w, d = r.uniform(12, 26) * s, r.uniform(12, 20) * s; rad = max(w, d) * .56
            if cx > -204 or any(math.hypot(cx - a, cy - b) < rad + c for a, b, c in placed):
                continue
            placed.append((cx, cy, rad)); k += 1; turn = .24 * math.sin(az * 2.3 + 1) + .02 * r.gauss(0, 1)
            away = abs(az - sun); lim = 1.6 + D * math.tan(math.radians(r.uniform(.6, 2.6) + (1.4 if .25 < az < .75 else 0)))
            tower = away > .20 and r.random() < (.40 if .15 < az < 1.15 else .22 if az < -.55 else .08)
            top = 1.6 + D * math.tan(math.radians(r.uniform(4.0, 9.5) * (1 - .18 * (d0 > 400)))) if tower else lim
            if tower:
                w = min(w, r.uniform(16, 24) * s ** .5); d = min(d, w * 1.1)
            st = style(r); st.update(roof='flat' if tower or r.random() < .6 else 'gable', cornice='none', q=.9)
            if tower:
                st.update(col=r.choice(['#8a9296', '#a39c92', '#9a8878', '#77828a', '#b3a898']), band=r.random() < .55, bay=r.uniform(2.3, 3.2), lit=.52, trim='#a9a49a')
            put(az, D, w, d, top - GROUND, st, turn)
            if tower or r.random() < .35:
                b = buildings[-1]; f = b['F'].at(0, 0, b['H'], 'relief'); a_, b_, h = b['a'] * r.uniform(.25, .5), b['b'] * r.uniform(.25, .5), r.uniform(2.5, 5.5); box(f, 'paint', -a_, a_, -b_, b_, 0, h, lin(st['col']) * .8, '-t'); stand(f, -a_, a_, -b_, b_, 0, h, 'relief', 1, 1, '-t')
                if tower and r.random() < .6:
                    ribbon(f.pts((0, 0, h)), f.pts((0, 0, h + r.uniform(6, 15))), .18 + D * .0004, (.10, .09, .09))
    # Church: nave, square tower, spire
    x, y = -238, 78; c = lin('#a08a70'); f = Frame((x, y, GROUND), (1, 0, 0), (0, 1, 0), layer='relief').turn(.2)
    box(f, 'paint', -4, 4, -4, 4, 0, 34, c, '-t', .3); stand(f, -4, 4, -4, 4, 0, 34, 'relief', 1, 1, '-t')
    for i in range(4):
        e = f.turn(math.pi / 2 * i); quads(e, 'pane', [[(4.02, -.9 + k * 2.4 - 1.2, 25), (4.02, .5 + k * 2.4 - 1.2, 25), (4.02, .5 + k * 2.4 - 1.2, 31), (4.02, -.9 + k * 2.4 - 1.2, 31)] for k in (0, 1)], (.3, .3, .3)); box(e, 'paint', 3.8, 4.3, -4.3, 4.3, 33.4, 34.2, c)
        V = [(4.2, -4.2, 34), (4.2, 4.2, 34), (0, 0, 56), (0, 0, 56)]; quads(e, 'tile', [V], lin('#5f7a70')); o = e.pts(V[0]); patch(o, e.pts(V[1]) - o, e.pts(V[2]) - e.pts((4.2, 0, 34)), 'relief', 1.2, 1, [(0, 0), (1, 0), (.5, 1), (.5, 1)])
    ribbon(f.pts((0, 0, 56)), f.pts((0, 0, 60)), .14, (.12, .10, .08)); ribbon(f.pts((0, -.9, 58.4)), f.pts((0, .9, 58.4)), .12, (.12, .10, .08))
    # Dome on a drum, left of the sun
    f = Frame((-330, -196, GROUND), (1, 0, 0), (0, 1, 0), layer='relief'); c = lin('#b3a48c'); tube(f, 'paint', 0, 0, 0, 38, 11, 11, c, 24); a = np.linspace(0, 6.2832, 15)
    for i in range(14):
        p = [f.pts((11 * math.cos(q), 11 * math.sin(q), 20)) for q in (a[i], a[i + 1])]; patch(p[0], p[1] - p[0], UP * 18, 'relief', 1, 1)
    for j in range(4):
        q0, q1 = j / 4 * 1.45, (j + 1) / 4 * 1.45; r0, r1, z0, z1 = 11.4 * math.cos(q0), 11.4 * math.cos(q1), 38 + 13 * math.sin(q0), 38 + 13 * math.sin(q1); tube(f, 'paint', 0, 0, z0, z1, r0, r1, lin('#6f9186'), 28, j == 3)
        for i in range(14):
            p = [f.pts((r0 * math.cos(q), r0 * math.sin(q), z0)) for q in (a[i], a[i + 1])]; m = f.pts((r1 * math.cos((a[i] + a[i + 1]) / 2) * math.cos(.224), r1 * math.sin((a[i] + a[i + 1]) / 2) * math.cos(.224), z1)); k = .5 * r1 / r0; patch(p[0], p[1] - p[0], m - (p[0] + p[1]) / 2, 'relief', 1, 1, [(0, 0), (1, 0), (.5 + k, 1), (.5 - k, 1)])
    tube(f, 'paint', 0, 0, 50.5, 55, 1.8, 1.5, c, 10); stand(f, -1.5, 1.5, -1.5, 1.5, 50.5, 55, 'relief', 1, 1); ribbon(f.pts((0, 0, 55)), f.pts((0, 0, 60)), .3, (.13, .11, .09))
    # Brick chimney stack and a crane at rest
    f = Frame((-262, 24, GROUND), (1, 0, 0), (0, 1, 0), layer='relief'); tube(f, 'paint', 0, 0, 0, 44, 2.6, 1.7, lin('#8a4f3a'), 16); tube(f, 'paint', 0, 0, 42.5, 44.4, 2.0, 2.0, lin('#6d4030'), 16); a = np.linspace(0, 6.2832, 9)
    for i in range(8):
        p = [f.pts((2.6 * math.cos(q), 2.6 * math.sin(q), 0)) for q in (a[i], a[i + 1])]; m = [f.pts((1.72 * math.cos(q), 1.72 * math.sin(q), 44.4)) for q in (a[i], a[i + 1])]; patch(p[0], p[1] - p[0], (m[0] + m[1]) / 2 - (p[0] + p[1]) / 2, 'relief', 1, 1, [(0, 0), (1, 0), (.83, 1), (.17, 1)])
    o = np.array([-420, 205, GROUND]); top = 66; col = (.30, .20, .08)
    for a, b in (((-1, -1), (-1, -1)), ((1, 1), (1, 1))):
        ribbon(o + (0, a[0], 0), o + (0, b[0], top), .28, col)
    for i in range(16):
        ribbon(o + (0, -1, i * 4), o + (0, 1, i * 4 + 4), .16, col)
    for z in (top - 5, top - 2.6):
        ribbon(o + (0, -14, z), o + (0, 44, z), .24, col)
    for i in range(18):
        ribbon(o + (0, -14 + i * 3.2, top - 5), o + (0, -12.4 + i * 3.2, top - 2.6), .13, col)
    ribbon(o + (0, 0, top + 3), o + (0, 36, top - 2.6), .12, col); ribbon(o + (0, 0, top + 3), o + (0, -13, top - 2.6), .12, col); ribbon(o + (0, 0, top - 3), o + (0, 0, top + 3), .3, col); ribbon(o + (0, 27, top - 5), o + (0, 27, top - 24), .10, col)


def ground():
    z = GROUND + .05
    ys = [-236, -150, -100, -66, -45, -27, -13, -1, 10, 22, 36, 56, 86, 130, 180, 248]
    for a, b in zip(ys, ys[1:]):
        patch((-21.05, a, z), (12.0, 0, 0), (0, b - a, 0), 'base', .62, 2.4 if -45 <= a < 36 else 4.5)
        patch((-9.05, a, z), (4.6, 0, 0), (0, b - a, 0), 'base', .5, 1.0)
    xs = [-21, -28, -37, -50, -68, -95, -140, -200]
    for a, b in zip(xs[1:], xs):
        patch((a, -7.1, z), (b - a, 0, 0), (0, 12.2, 0), 'base', .9, 5.0)
    xs, ys = [-21, -34, -72, -84, -134, -146, -240, -400, -900], [-620, -300, -160, -100, -57, -45, -7, 5, 43, 55, 95, 160, 300, 620]
    for a, b in zip(xs[1:], xs):
        for c, d in zip(ys, ys[1:]):
            patch((a, c, GROUND - .06), (b - a, 0, 0), (0, d - c, 0), 'base', .5, 1.0)


# ---------------------------------------------------------------- what can be seen, and how finely

def corners(p):
    return np.array([p['o'] + s * p['u'] + t * p['v'] for s, t in p['st']])


def seen_from(bvh, P, n, eyes):
    """Which eyes see each point past the stand-ins and through the window opening."""
    from mathutils import Vector
    V = eyes[None] - P[:, None]; ok = V @ n > .004 * np.linalg.norm(V, axis=-1)
    k = (-2.55 - P[:, None, 0]) / V[..., 0]; y = P[:, None, 1] + V[..., 1] * k; z = P[:, None, 2] + V[..., 2] * k
    ok &= (y > -.45) & (y < 1.75) & (z > .80) & (z < 2.36)
    L = np.linalg.norm(V, axis=-1)
    for i, j in zip(*np.nonzero(ok)):
        d = V[i, j] / L[i, j]
        if bvh.ray_cast(Vector(P[i] + n * .012), Vector(d), L[i, j] - 2)[0] is not None:
            ok[i, j] = False
    return ok


def cull():
    global patches
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    V = np.concatenate([corners(p) for p in patches]); bvh = BVHTree.FromPolygons(V.tolist(), [(i, i + 1, i + 2, i + 3) for i in range(0, len(V), 4)])
    eyes = np.array([(x, y, z) for x, y in STAND for z in ((1.6,) if x > -2 else (1.6, 1.3))]); out = []
    for p in patches:
        c = corners(p).mean(0); D = np.linalg.norm(c - EYE); size = max(np.linalg.norm(p['u']), np.linalg.norm(p['v'])) / D
        if p['keep']:
            p['eye'] = EYE; out.append(p); continue
        lu, lv = np.linalg.norm(p['u']), np.linalg.norm(p['v'])
        nu, nv = (int(np.clip(4 + q / D * 30, 4, 16)) for q in (lu, lv))
        gs, gt = np.linspace(.012, .988, nu), np.linspace(.012, .988, nv); s, t = np.meshgrid(gs, gt, indexing='ij')   # out to the edges, or slivers between houses are missed
        q = np.array(p['st'], float); a = (q[0] * (1 - s[..., None]) + q[1] * s[..., None]) * (1 - t[..., None]) + (q[3] * (1 - s[..., None]) + q[2] * s[..., None]) * t[..., None]
        P = p['o'] + a[..., :1] * p['u'] + a[..., 1:] * p['v']
        ok = seen_from(bvh, P.reshape(-1, 3), p['n'], eyes)
        if not ok.any():
            continue
        if p['tag']:
            p['tag'][0]['seen'].add(p['tag'][1])
        if p['st'] == [(0, 0), (1, 0), (1, 1), (0, 1)] and max(nu, nv) > 4:
            # Keep only the part somebody can see
            g = ok.any(1).reshape(nu, nv); i, j = np.nonzero(g.any(1))[0], np.nonzero(g.any(0))[0]
            f = lambda g, a, b: (0 if a < 2 else g[a - 1], 1 if b > len(g) - 3 else g[b + 1]); (s0, s1), (t0, t1) = f(gs, i[0], i[-1]), f(gt, j[0], j[-1])
            p['o'] = p['o'] + s0 * p['u'] + t0 * p['v']; p['u'] = p['u'] * (s1 - s0); p['v'] = p['v'] * (t1 - t0)
        c = corners(p).mean(0); e = EYE
        if (EYE - c) @ p['n'] < .03 * np.linalg.norm(EYE - c):
            votes = ok.sum(0) * np.maximum((eyes - c) @ p['n'], 0) / np.linalg.norm(eyes - c, axis=1); e = eyes[int(votes.argmax())]
        p['eye'] = e
        # Something else's stand-in close in front of this one must not land in its picture
        d = p['delta']; hit = 0; Q = P.reshape(-1, 3)[ok.any(1)]
        for x in Q[::max(1, len(Q) // 30)]:
            w = e - x; w /= np.linalg.norm(w); hit += bvh.ray_cast(Vector(x + p['n'] * .012), Vector(w), d)[0] is not None
        if hit > .12 * min(len(Q), 30):
            p['delta'] = min(d, .35)
        out.append(p)
    print(len(patches), 'stand-ins, seen', len(out)); patches = out
    return bvh, eyes


def relief_cards(bvh, eyes):
    """Trees, bushes and cars: a net of quads bent to their visible surface, seen as one picture."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    L = {}
    for k in ('tree', 'car'):
        L[k] = np.concatenate([v for (l, m), b in bags.items() if l == k for v in b[0]])
    n = 0
    for c, rad, layer, cells in clumps:
        Q = L[layer]; m = np.linalg.norm(Q.mean(1) - c, axis=1) < rad; Q = Q[m]
        if not len(Q):
            continue
        f = c - EYE; D = np.linalg.norm(f); f = f / D; r = np.cross(f, UP); r /= np.linalg.norm(r); u = np.cross(r, f)
        W = Q.reshape(-1, 3) - EYE; z = W @ f; x, y = (W @ r) / z, (W @ u) / z; x0, x1, y0, y1 = x.min() - .001, x.max() + .001, y.min() - .001, y.max() + .001
        near = z.min() - .05; b = BVHTree.FromPolygons(Q.reshape(-1, 3).tolist(), [(i, i + 1, i + 2, i + 3) for i in range(0, len(Q) * 4, 4)])
        s = max(x1 - x0, y1 - y0) / cells; nx, ny = max(2, round((x1 - x0) / s)), max(2, round((y1 - y0) / s)); K = 6
        gx, gy = np.linspace(x0, x1, nx * K + 1), np.linspace(y0, y1, ny * K + 1); Z = np.full((nx * K, ny * K), np.nan)
        for i in range(nx * K):
            for j in range(ny * K):
                d = f + r * (gx[i] + gx[i + 1]) / 2 + u * (gy[j] + gy[j + 1]) / 2; h = b.ray_cast(Vector(EYE), Vector(d))[0]
                if h is not None:
                    Z[i, j] = (np.array(h) - EYE) @ f
        A = np.full((nx + 1, ny + 1), np.nan)
        for i in range(nx + 1):
            for j in range(ny + 1):
                q = Z[max(0, (i - 1) * K):(i + 1) * K, max(0, (j - 1) * K):(j + 1) * K]; q = q[~np.isnan(q)]
                if len(q):
                    A[i, j] = np.percentile(q, 35)
        A = np.where(np.isnan(A), np.nanmedian(A), A)
        V = EYE + (f + r * np.linspace(x0, x1, nx + 1)[:, None, None] + u * np.linspace(y0, y1, ny + 1)[None, :, None]) * A[..., None]
        F = [(i, j) for i in range(nx) for j in range(ny) if (~np.isnan(Z[i * K:(i + 1) * K, j * K:(j + 1) * K])).mean() > .04]
        P = np.array([(V[i, j] + V[i + 1, j + 1]) / 2 for i, j in F]); P = P + (EYE - P) * .02
        ok = seen_from(bvh, P, -f, eyes).any(1)
        F = [q for q, k in zip(F, ok) if k]
        if len(F) < 3:
            continue
        i0, i1, j0, j1 = min(i for i, j in F), max(i for i, j in F) + 1, min(j for i, j in F), max(j for i, j in F) + 1
        X, Y = x0 + (x1 - x0) / nx * np.array([i0, i1]), y0 + (y1 - y0) / ny * np.array([j0, j1])
        o = EYE + (f + r * X[0] + u * Y[0]) * near
        g = [[(V[i, j], ((i - i0) / (i1 - i0), (j - j0) / (j1 - j0))) for i, j in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))] for i, j in F]
        patches.append(dict(o=o, u=r * (X[1] - X[0]) * near, v=u * (Y[1] - Y[0]) * near, n=-f, group='relief', q=1.0 if D < 45 else .9, delta=0, st=None, net=g, eye=EYE, tag=None)); n += len(F)
    print('relief cards', len(clumps), 'quads', n)


def pack():
    """Texels in proportion to the angle each stand-in covers, then a skyline packer; shrink until all fits."""
    for p in patches:
        c = p['o'] + p['u'] / 2 + p['v'] / 2; w = np.linalg.norm(c - p['eye']); f = lambda a: 2 * math.asin(min(1, np.linalg.norm(np.cross(a, (c - p['eye']) / w)) / w / 2)) + .06 * np.linalg.norm(a) / w
        p['wa'], p['ha'] = f(p['u']) * p['q'], f(p['v']) * p['q']
    row = S // 6
    for i, k in enumerate(swatches.values()):
        k.update(x=i % row * 6 + 1, y=S - 6 * (i // row + 1) + 1)
    floor_ = S - 6 * ((len(swatches) + row - 1) // row); K = 1700.0
    while True:
        for p in patches:
            p['W'], p['H'] = int(np.clip(round(p['wa'] * K), 3, 1000)), int(np.clip(round(p['ha'] * K), 3, 1000))
        if sum((p['W'] + 2 * PAD) * (p['H'] + 2 * PAD) for p in patches) < S * floor_ * .985 and place(floor_):
            return K
        K *= .985


def place(limit):
    sky = [(0, 0, S)]          # x, height reached, width
    for p in sorted(patches, key=lambda p: (-p['H'], -p['W'])):
        w, h = p['W'] + 2 * PAD, p['H'] + 2 * PAD; best = None
        for i in range(len(sky)):
            x = sky[i][0]
            if x + w > S:
                break
            y, j, left = 0, i, w
            while left > 0:
                y = max(y, sky[j][1]); left -= sky[j][2]; j += 1
            if y + h <= limit and (best is None or (y + h, x) < best[:2]):
                best = (y + h, x, y, i)
        if best is None:
            return False
        top, x, y, i = best; p['x'], p['y'] = x + PAD, y + PAD; new = [(x, top, w)]; j = i; end = x + w
        while j < len(sky) and sky[j][0] < end:
            a, b, c = sky[j]
            if a + c > end:
                new.append((end, b, a + c - end))
            j += 1
        sky[i:j] = new
        k = 0
        while k < len(sky) - 1:
            if sky[k][1] == sky[k + 1][1]:
                sky[k:k + 2] = [(sky[k][0], sky[k][1], sky[k][2] + sky[k + 1][2])]
            else:
                k += 1
    return True


def ray_maps(group):
    """Start point and eye of the ray for every texel, overscan included."""
    P, Q = np.zeros((S, S, 3), np.float32), np.zeros((S, S, 3), np.float32)
    for p in patches:
        if p['group'] != group:
            continue
        yy, xx = np.mgrid[-PAD:p['H'] + PAD, -PAD:p['W'] + PAD]; s, t = (xx + .5) / p['W'], 1 - (yy + .5) / p['H']
        a = p['o'] + s[..., None] * p['u'] + t[..., None] * p['v']; k = 1 - p['delta'] / np.linalg.norm(p['o'] + p['u'] / 2 + p['v'] / 2 - p['eye'])
        w = slice(p['y'] - PAD, p['y'] + p['H'] + PAD), slice(p['x'] - PAD, p['x'] + p['W'] + PAD)
        P[w] = p['eye'] + (a - p['eye']) * k; Q[w] = p['eye']
    return P, Q


# ---------------------------------------------------------------- materials

HAZE_L = 340.0


def materials(out):
    import bpy
    M = {}
    haze_im = bpy.data.images.load(out + '/haze.hdr')

    class G:
        def __init__(s, name):
            s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.N, s.L = s.m.node_tree.nodes, s.m.node_tree.links; s.N.clear(); M[name] = s.m
            a = s.N.new('ShaderNodeAttribute'); a.attribute_name = 'col'; s.col, s.dirt = a.outputs['Color'], a.outputs['Alpha']
            u = s.N.new('ShaderNodeUVMap'); u.uv_map = 'uv'; s.uv = u.outputs[0]; s.pos = s.N.new('ShaderNodeNewGeometry').outputs['Position']
            s.m.cycles.emission_sampling = 'NONE'

        def n(s, kind, out=0, **k):
            q = s.N.new('ShaderNode' + kind); v = k.pop('v', ())
            for a, b in k.items():
                setattr(q, a, b)
            for a, b in (v.items() if isinstance(v, dict) else enumerate(v)):
                if hasattr(b, 'links'):
                    s.L.new(b, q.inputs[a])
                elif b is not None:
                    q.inputs[a].default_value = b
            return q.outputs[out]

        def math(s, op, *v):
            return s.n('Math', operation=op, v=v)

        def mul(s, a, b):
            return s.n('VectorMath', operation='MULTIPLY', v=(a, b))

        def scale(s, a, k):
            return s.n('VectorMath', operation='SCALE', v={0: a, 3: k})

        def mixc(s, f, a, b):
            q = s.N.new('ShaderNodeMix'); q.data_type = 'RGBA'
            for i, x in ((0, f), (6, a), (7, b)):
                if hasattr(x, 'links'):
                    s.L.new(x, q.inputs[i])
                else:
                    q.inputs[i].default_value = x if i == 0 else (*x, 1)
            return q.outputs[2]

        def noise(s, sc, detail=3, vec=None, rough=.55):
            m = s.n('VectorMath', operation='MULTIPLY', v=(vec or s.pos, sc if isinstance(sc, tuple) else (sc,) * 3)); return s.n('TexNoise', v={'Vector': m, 'Scale': 1.0, 'Detail': detail, 'Roughness': rough})

        def ramp(s, x, a, b, c=0., d=1.):
            return s.n('MapRange', interpolation_type='SMOOTHSTEP', v={0: x, 1: a, 2: b, 3: c, 4: d})

        def grime(s, c, k=.62):
            """Rain carries soot down from every ledge, in narrow runs."""
            r = s.ramp(s.noise((5.5, 5.5, .22), 4), .38, .70); d = s.math('MULTIPLY', s.dirt, s.math('ADD', s.math('MULTIPLY', r, .85), .15)); c = s.mixc(s.math('MULTIPLY', d, k), c, (.055, .046, .038))
            return s.scale(c, s.ramp(s.noise(.55, 4), .3, .72, .80, 1.16))

        def fog(s, sh):
            """Air between the window and the thing: it takes on the glow of the sky behind it."""
            e = tuple(EYE); d = s.n('VectorMath', operation='SUBTRACT', v=(s.pos, e)); D = s.n('VectorMath', out=1, operation='LENGTH', v=(d,)); sx = s.n('SeparateXYZ', v=(s.pos,), out=2)
            x = s.math('MULTIPLY', s.math('POWER', s.math('MULTIPLY', s.math('MAXIMUM', s.math('SUBTRACT', D, 16.0), 0.0), 1 / HAZE_L), 1.2), -1.0); f = s.math('SUBTRACT', 1.0, s.n('Math', operation='EXPONENT', v=(x,)))
            low = s.n('Math', operation='EXPONENT', v=(s.math('MULTIPLY', s.math('MAXIMUM', s.math('SUBTRACT', sx, GROUND), 0.0), -1 / 26.0),)); f = s.math('MULTIPLY', f, s.math('ADD', .84, s.math('MULTIPLY', low, .34)))
            f = s.math('MINIMUM', f, .97); f = s.math('MULTIPLY', f, s.n('LightPath', out='Is Camera Ray'))
            col = s.n('TexEnvironment', image=haze_im, v=(d,)); em = s.n('Emission', v=(col, 1.0)); return s.n('MixShader', v=(f, sh, em))

        def done(s, sh, fog=True):
            o = s.N.new('ShaderNodeOutputMaterial'); s.L.new(s.fog(sh) if fog else sh, o.inputs[0])

        def pbr(s, c, rough=.85, spec=.25, bump=None, metal=0):
            v = {'Base Color': c, 'Roughness': rough, 'Specular IOR Level': spec, 'Metallic': metal}
            if bump:
                v['Normal'] = s.n('Bump', v={'Strength': bump[1], 'Distance': bump[2], 'Height': bump[0]})
            return s.n('BsdfPrincipled', v=v)

        def sheen(s, k, normal=None):
            """Schlick's mirror share, the same from either side of a face."""
            f = s.n('LayerWeight', out='Facing', v={0: .5, 1: normal}); return s.math('MINIMUM', s.math('MULTIPLY', s.math('ADD', s.math('MULTIPLY', s.math('POWER', f, 5.0), .95), .045), k), 1.0)

        def bricks(s, w, h, mortar, vec=None, off=.5):
            q = s.N.new('ShaderNodeTexBrick'); q.offset = off; s.L.new(vec or s.uv, q.inputs['Vector'])
            for a, b in (('Scale', 1.0), ('Brick Width', w), ('Row Height', h), ('Mortar Size', mortar), ('Mortar Smooth', .3), ('Bias', 0.0), ('Color1', (.72, .72, .72, 1)), ('Color2', (1.22, 1.22, 1.22, 1)), ('Mortar', (1, 1, 1, 1))):
                q.inputs[a].default_value = b
            return q.outputs[0], q.outputs[1]

    g = G('brick'); v, m = g.bricks(.225, .075, .0055); c = g.mul(g.col, v); c = g.mixc(g.math('MULTIPLY', m, .75), c, tuple(lin('#a3937e')))
    # A paler patch here and there where a wall was repaired, and salt bloom
    c = g.mixc(g.ramp(g.noise(.33, 2), .62, .70, 0., .28), c, (.42, .33, .25)); g.done(g.pbr(g.grime(c), .9, .2, (m, -.4, .006)))
    g = G('stucco'); v, m = g.bricks(.225, .075, .0055); br = g.mul(v, (.30, .125, .075))
    c = g.scale(g.col, g.ramp(g.noise(2.6, 6, rough=.7), .25, .75, .84, 1.12)); c = g.grime(c, .55)
    bare = g.ramp(g.math('ADD', g.noise(.42, 7, rough=.62), g.math('MULTIPLY', g.dirt, .10)), .705, .715); c = g.mixc(bare, c, br); g.done(g.pbr(c, .92, .15, (g.noise(9, 4), .25, .01)))
    g = G('paint'); g.done(g.pbr(g.grime(g.scale(g.col, g.ramp(g.noise(6, 4), .3, .7, .88, 1.08)), .5), .6, .3))
    g = G('ghost'); w = g.ramp(g.noise(2.3, 8, rough=.72), .42, .68, .30, .02); c = g.pbr(g.grime(g.col, .4), .92, .1); g.done(g.n('MixShader', v=(w, g.n('BsdfTransparent'), g.fog(c))), False)
    g = G('mark'); w = g.ramp(g.noise(2.2, 8, rough=.75), .38, .60, .75, .05); g.done(g.n('MixShader', v=(w, g.n('BsdfTransparent'), g.fog(g.pbr(g.col, .8, .2)))), False)
    g = G('metal'); g.done(g.pbr(g.scale(g.col, g.ramp(g.noise(5, 4), .3, .7, .75, 1.2)), .5, .45))
    g = G('steel'); g.done(g.pbr(g.col, .22, .5, metal=.9))
    g = G('asphalt'); f = g.ramp(g.noise(.28, 6, rough=.66), .3, .7, .78, 1.18); q = g.ramp(g.noise(38, 2), .3, .7, .80, 1.18); crack = g.n('TexVoronoi', feature='DISTANCE_TO_EDGE', v={'Vector': g.scale(g.pos, .55), 'Scale': 1.0}); w = g.math('ADD', crack, g.math('MULTIPLY', g.noise(1.4, 4), .10)); c = g.scale(g.scale(g.col, f), q); c = g.scale(c, g.ramp(w, .043, .056, .55, 1.0)); g.done(g.pbr(c, g.ramp(g.noise(.4, 5), .35, .7, .42, .8), .42))
    g = G('slab'); v, m = g.bricks(.60, .60, .012); c = g.mul(g.col, v); c = g.mixc(m, c, (.07, .06, .05)); g.done(g.pbr(g.scale(g.scale(c, g.ramp(g.noise(.7, 5), .3, .7, .74, 1.12)), .92), .8, .3))
    g = G('sett'); v, m = g.bricks(.20, .12, .012); c = g.mixc(m, g.mul(g.col, v), (.04, .036, .032)); g.done(g.pbr(g.scale(c, g.ramp(g.noise(.6, 5), .3, .7, .76, 1.14)), .5, .5, (m, -.8, .012)))
    g = G('felt'); v, m = g.bricks(8.0, 1.0, .02); c = g.mixc(g.math('MULTIPLY', m, .6), g.col, (.06, .055, .05)); c = g.scale(c, g.ramp(g.noise(.5, 7, rough=.68), .28, .72, .62, 1.2)); wet = g.ramp(g.noise(.23, 3), .64, .70); c = g.mixc(g.math('MULTIPLY', wet, .55), c, (.035, .035, .035)); g.done(g.pbr(c, g.math('SUBTRACT', .85, g.math('MULTIPLY', wet, .78)), .4))
    g = G('tile'); v, m = g.bricks(.24, .30, .018); c = g.mul(g.col, v); c = g.mixc(m, c, (.030, .022, .018)); g.done(g.pbr(g.grime(g.scale(c, g.ramp(g.noise(1.1, 6), .3, .72, .70, 1.2)), .35), .85, .10, (m, -.9, .03)))
    g = G('plank'); sp = g.n('VectorMath', operation='DOT_PRODUCT', out=1, v=(g.uv, (0., 1., 0.))); sq = g.n('VectorMath', operation='DOT_PRODUCT', out=1, v=(g.uv, (1., 0., 0.))); v, m = g.bricks(3.0, .16, .010, g.n('CombineXYZ', v=(sp, sq, 0.))); c = g.mixc(m, g.mul(g.col, v), (.02, .015, .01)); g.done(g.pbr(g.grime(c, .5), .8, .2))
    g = G('leaf'); d = g.n('BsdfDiffuse', v=(g.col,)); t = g.n('BsdfTranslucent', v=(g.mul(g.col, (2.0, 1.95, .95)),)); s_ = g.n('MixShader', v=(.46, d, t)); g.done(g.n('MixShader', v=(.05, s_, g.n('BsdfAnisotropic', v={0: (1, 1, 1, 1), 1: .4}))))
    g = G('bark'); g.done(g.pbr(g.scale(g.col, g.ramp(g.noise((9, 9, 2)), .3, .7, .6, 1.3)), .9, .1))
    g = G('cloth'); d = g.n('BsdfDiffuse', v=(g.col,)); t = g.n('BsdfTranslucent', v=(g.col,)); g.done(g.n('MixShader', v=(.38, d, t)))
    g = G('car'); d = g.pbr(g.col, .4, .3); g.done(g.n('MixShader', v=(g.sheen(1.1), d, g.n('BsdfAnisotropic', v={0: (1, 1, 1, 1), 1: .06}))))
    g = G('glow'); g.done(g.n('Emission', v=(g.col, 1.0)))
    wave = lambda g, k: g.n('Bump', v={'Strength': k, 'Distance': .02, 'Height': g.noise((1.3, 1.3, .8), 2)})
    g = G('glass'); r = g.fog(g.n('BsdfAnisotropic', v={0: (.92, .95, 1, 1), 1: .015, 'Normal': wave(g, .5)})); g.done(g.n('MixShader', v=(g.sheen(2.3, wave(g, .5)), g.n('BsdfTransparent', v=((.90, .94, .93, 1),)), r)), False)
    g = G('pane'); d = g.n('BsdfDiffuse', v=(g.scale(g.col, .035),)); g.done(g.n('MixShader', v=(g.sheen(2.6, wave(g, .3)), d, g.n('BsdfAnisotropic', v={0: (.92, .95, 1, 1), 1: .03, 'Normal': wave(g, .5)}))))
    return M


OSL = '''shader atlas(output point position = 0, output vector direction = 0, output color throughput = 1) {
  point r = camera_shader_raster_position();
  color p = texture("%s", r.x, r.y, "interp", "linear", "wrap", "clamp", "blur", 0, "width", 0);
  color q = texture("%s", r.x, r.y, "interp", "linear", "wrap", "clamp", "blur", 0, "width", 0);
  if (q[2] < 1.0) { throughput = 0; position = point(0, 0, 500); direction = vector(0, 0, 1); return; }
  position = point(p[0], p[1], p[2]); direction = normalize(position - point(q[0], q[1], q[2]));
  position[2] = -position[2]; direction[2] = -direction[2];   // Cycles cameras look down +z
}'''


def store(path):
    """The detailed scene as plain arrays, one set per layer, ready for a fresh process."""
    D = {}; n = 0
    for layer in sorted({k[0] for k in bags}):
        P, C, U, I, mats = [], [], [], [], []
        for (l, m), b in bags.items():
            if l == layer:
                v = np.concatenate(b[0]); P.append(v); C.append(np.concatenate(b[1])); U.append(np.concatenate(b[2])); I.append(np.full(len(v), len(mats), np.int32)); mats.append(m)
        for k, x in zip('pcui', (P, C, U, I)):
            D[layer + '_' + k] = np.concatenate(x)
        D[layer + '_m'] = np.array(mats); n += len(D[layer + '_p'])
    np.savez(path, **D); print('detailed scene', n, 'quads')


def flush(path):
    """Stored arrays to Blender meshes."""
    import bpy
    D = np.load(path)
    for layer in sorted({k[:-2] for k in D.files}):
        P, C, U, I = (D[layer + '_' + k] for k in 'pcui'); k = len(P)
        ix, smooth = np.arange(k * 4), np.isin(I, [i for i, m in enumerate(D[layer + '_m']) if m in ('car', 'pane')]) & (layer == 'car')
        P, C = P.reshape(-1, 3), C.reshape(-1, 4)
        if smooth.any():
            # Coachwork is welded so that it shades as one curved skin
            a = np.nonzero(np.repeat(smooth, 4))[0]; _, first, back = np.unique(np.round(P[a], 3), axis=0, return_index=True, return_inverse=True); ix[a] = a[first][back.ravel()]
        me = bpy.data.meshes.new(layer); me.vertices.add(k * 4); me.vertices.foreach_set('co', P.ravel()); me.loops.add(k * 4); me.loops.foreach_set('vertex_index', ix.astype(np.int32)); me.polygons.add(k); me.polygons.foreach_set('loop_start', np.arange(0, k * 4, 4, dtype=np.int32)); me.polygons.foreach_set('material_index', I); me.polygons.foreach_set('use_smooth', smooth)
        a = me.attributes.new('col', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', C.ravel()); u = me.uv_layers.new(name='uv'); u.data.foreach_set('uv', U.ravel())
        for m in D[layer + '_m']:
            me.materials.append(bpy.data.materials[str(m)])
        me.update(calc_edges=True); o = bpy.data.objects.new(layer, me); bpy.context.scene.collection.objects.link(o)


def load(path):
    import bpy
    im = bpy.data.images.load(path); W, H = im.size; q = np.empty(W * H * im.channels, np.float32); im.pixels.foreach_get(q); q = q.reshape(H, W, -1)[::-1, :, :3].astype(float); bpy.data.images.remove(im); return q


def save_exr(path, a):
    import bpy
    im = bpy.data.images.new('x', a.shape[1], a.shape[0], float_buffer=True, alpha=False); im.colorspace_settings.name = 'Non-Color'
    b = np.ones((*a.shape[:2], 4), np.float32); b[..., :3] = a[::-1]; im.pixels.foreach_set(b.ravel()); im.update()
    sc = bpy.context.scene; sc.view_settings.view_transform = 'Raw'; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'; sc.render.image_settings.exr_codec = 'ZIP'
    im.save_render(path, scene=sc); bpy.data.images.remove(im)


def spread_edges(C, M):
    """Fill the gaps between pictures with their neighbours' colours, so small mip levels stay clean."""
    if M.shape[0] < 2:
        return C
    h = M.shape[0] // 2; w = M[..., None].astype(float); q = lambda x: x.reshape(h, 2, h, 2, -1).sum((1, 3)); a, b = q(C * w), q(w)
    low = spread_edges(a / np.maximum(b, 1e-9), b[..., 0] > 0); return np.where(M[..., None], C, low.repeat(2, 0).repeat(2, 1))


def model(out):
    """Stage one: build everything, find what shows, lay out the atlas."""
    import bpy, pickle  # bpy brings mathutils with it
    t0 = time.time(); step = lambda *a: print(*a, round(time.time() - t0), 's', flush=True)
    layout(); ground(); step('laid out', len(buildings), 'buildings'); bvh, eyes = cull(); step('culled')
    for b in buildings:
        detail(b)
    step('modelled'); relief_cards(bvh, eyes); K = pack(); nq = sum(len(p['net']) if p.get('net') else 1 for p in patches) + sum(len(q['quads']) for q in swatches.values())
    step('packed', round(K), 'texels a radian,', nq, 'quads'); assert nq <= QUADS, nq
    store(out + '/scene.npz')
    for p in patches:
        p['tag'] = None
    pickle.dump((patches, swatches), open(out + '/plan.pkl', 'wb'))


def trace(out, spp, group):
    """Stage two, each group in its own process to keep memory low: one ray bundle per texel."""
    import bpy, light, pickle
    global patches, swatches
    t0 = time.time(); step = lambda *a: print(*a, round(time.time() - t0), 's', flush=True)
    patches, swatches = pickle.load(open(out + '/plan.pkl', 'rb'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v, u = np.mgrid[0:512, 0:1024]; a = ((u + .5) / 1024 - .5) * 2 * math.pi; e = (.5 - (v + .5) / 512) * math.pi
    d = np.stack([-np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.clip(np.sin(e), .025, .16)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True); SKY.save_hdr(out + '/haze.hdr', np.roll(SKY.clear(d) * .88, 512, 1))
    materials(out); flush(out + '/scene.npz'); step('built')
    sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; n, l = w.node_tree.nodes, w.node_tree.links; t = n.new('ShaderNodeTexEnvironment'); t.image = bpy.data.images.load(out + '/sky4k.hdr'); l.new(t.outputs[0], n['Background'].inputs[0])
    s = light.add('SUN', 'sun', (0, 0, 5), 19.0, (1, .56, .25), angle=math.radians(1.1)); s.rotation_mode = 'QUATERNION'; s.rotation_quaternion = light.SUN_DIR.to_track_quat('-Z', 'Y')
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); sc.camera = c; c.data.type = 'CUSTOM'; c.data.custom_mode = 'INTERNAL'
    r = sc.render; r.engine = 'CYCLES'; r.resolution_x = r.resolution_y = S; cy = sc.cycles; cy.shading_system = True; cy.samples = spp; cy.max_bounces = 5; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transparent_max_bounces = 24; cy.sample_clamp_indirect = 3; cy.use_denoising = True; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02; cy.use_auto_tile = True; cy.tile_size = 1024; cy.filter_width = 1.1
    from cycles import osl
    C, M = (np.zeros((S, S, 3)), np.zeros((S, S), bool)) if group == 'base' else (np.load(out + '/raw.npy').astype(float), np.load(out + '/rawm.npy'))
    for g in (group,):
        P, Q = ray_maps(g); f = [f'{out}/{k}_{g}.exr' for k in 'pq']; save_exr(f[0], P); save_exr(f[1], Q); del P, Q
        x = bpy.data.texts.new(g + '.osl'); x.write(OSL % tuple(f)); ok, _, code, h = osl.update_internal_script(lambda k, m: print(k, m), x); assert ok
        c.data.custom_shader = x; c.data.custom_bytecode = code; c.data.custom_bytecode_hash = h; c.data.update_tag()
        for o in bpy.data.objects:
            if o.type == 'MESH':
                o.visible_camera = g != 'base' or o.name == 'base'
        r.filepath = f'{out}/atlas_{g}.exr'; bpy.ops.render.render(write_still=True); a = load(r.filepath)
        for p in patches:
            if p['group'] == g:
                k = slice(p['y'] - PAD, p['y'] + p['H'] + PAD), slice(p['x'] - PAD, p['x'] + p['W'] + PAD); C[k] = a[k]; M[k] = True
        step('traced', g)
    # Flat colours for wires, hazed by hand
    for q in swatches.values():
        d = q['p'] - EYE; D = np.linalg.norm(d); d = d / D; d[2] = np.clip(d[2], .025, .16); d /= np.linalg.norm(d); f = min(.97, (1 - math.exp(-(max(D - 16, 0) / HAZE_L) ** 1.2)) * (.84 + .34 * math.exp(-max(q['p'][2] - GROUND, 0) / 26)))
        k = slice(q['y'] - 1, q['y'] + 5), slice(q['x'] - 1, q['x'] + 5); C[k] = q['col'] * (1 - f) + SKY.clear(d) * .88 * f; M[k] = True
    np.save(out + '/raw.npy', C.astype(np.float32)); np.save(out + '/rawm.npy', M)
    export(out, C, M); step('done')


def export(out, C, M):
    from PIL import Image
    C = spread_edges(np.clip(C, 0, 16), M); V, UV = [], []
    for p in patches:
        f = lambda s, t: ((p['x'] + s * p['W']) / S, 1 - (p['y'] + (1 - t) * p['H']) / S)
        if p.get('net'):
            for q in p['net']:
                V += [a for a, _ in q]; UV += [f(*b) for _, b in q]
        else:
            V += list(corners(p)); UV += [f(*b) for b in p['st']]
    for q in swatches.values():
        for a in q['quads']:
            V += list(a); UV += [((q['x'] + 2) / S, 1 - (q['y'] + 2) / S)] * 4
    np.save(out + '/city.npy', C.astype(np.float32)); np.savez(out + '/city.npz', v=np.array(V, np.float32), uv=np.array(UV, np.float32))
    Image.fromarray((SKY.tonemap(C, .7) * 255).astype('uint8')).save(out + '/city.png'); print(len(V) // 4, 'quads')


def attach(out):
    """Add the finished city to a Blender scene as an emissive mesh."""
    import bpy
    z = np.load(out + '/city.npz'); C = np.load(out + '/city.npy')
    n = len(z['v'])
    me = bpy.data.meshes.new('cityMesh'); me.from_pydata([tuple(map(float, v)) for v in z['v']], [], [(i, i + 1, i + 2, i + 3) for i in range(0, n, 4)])
    l = me.uv_layers.new(name='uv'); l.data.foreach_set('uv', z['uv'].ravel())
    ob = bpy.data.objects.new('cityMesh', me); ob['bake'] = 'X'; bpy.context.scene.collection.objects.link(ob)
    im = bpy.data.images.new('cityTex', C.shape[1], C.shape[0], float_buffer=True, alpha=False); im.colorspace_settings.name = 'Non-Color'
    b = np.ones((*C.shape[:2], 4), np.float32); b[..., :3] = C[::-1]; im.pixels.foreach_set(b.ravel()); im.update()
    m = bpy.data.materials.new('cityMat'); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    t = N.new('ShaderNodeTexImage'); t.image = im; e = N.new('ShaderNodeEmission'); o = N.new('ShaderNodeOutputMaterial')
    L.new(t.outputs[0], e.inputs[0]); L.new(e.outputs[0], o.inputs[0]); me.materials.append(m)
    # Its light is already baked, so the sun must pass through it
    ob.visible_shadow = False
    return ob


if __name__ == '__main__':
    import subprocess
    out, spp = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 96
    if len(sys.argv) > 3:
        model(out) if sys.argv[3] == 'model' else trace(out, spp, sys.argv[3])
    else:
        for k in ('model', 'base', 'relief'):
            subprocess.check_call([sys.executable, os.path.abspath(__file__), out, str(spp), k])
