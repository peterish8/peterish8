"""The bed and everything soft or growing near it: bedding, bedside things, plants, pouf, lamps, soft toy, basket.

Bedding, the headboard's panels and the floor cushion come from bedding.npz, which bed_sim.py makes with Blender's cloth solver.
"""
import bpy, bmesh, json, math, random, os
import numpy as np
from mathutils import Vector, Matrix, Euler, noise
from lib import *
import lib

W, D, H = 5.0, 4.2, 2.65
T = Matrix.Translation
HERE_ = os.path.dirname(os.path.abspath(__file__))


def R(a, ax='Z'):
    return Matrix.Rotation(a, 4, ax)


# ---------------------------------------------------------------- tools

def dye(o, fn):
    """Tint an object by position: fn(co, normal) gives a colour (linear) for every corner."""
    me = o.data; nl = len(me.loops)
    vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
    n = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('normal', n)
    c = np.ones((nl, 4), np.float32); c[:, :3] = np.clip(fn(co.reshape(-1, 3), n.reshape(-1, 3)), 0, 1)[vi]
    me.color_attributes['col'].data.foreach_set('color', c.ravel())
    return o


def mixc(a, b, t):
    a, b = (np.array(lin(q) if isinstance(q, str) else q, float) for q in (a, b))
    return a + (b - a) * np.asarray(t, float)[..., None]


def fuzz(co, k, seed=0):
    return np.array([noise.noise(Vector(p) * k + Vector((seed * 7.1, seed * 3.3, 1.7))) for p in co])


def cloth(name, V, F, U, mat, tint=None, col=None, smooth=80, **k):
    """A mesh from arrays: vertices, quads, and a UV (metres) and colour for every corner."""
    me = bpy.data.meshes.new('t'); me.from_pydata(V.tolist(), [], [tuple(q) for q in F.tolist()])
    me.uv_layers.new(name='uv0').data.foreach_set('uv', np.asarray(U, np.float32).ravel())
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    o = make(name, bm, mat, uv=None, recalc=False, bake=k.pop('bake', 'V'), tint=tint, smooth=smooth, **k)
    if col is not None:
        base = np.array(lin(tint) if isinstance(tint, str) else tint or (1, 1, 1))
        c = np.ones((len(F) * len(F[0]), 4), np.float32); c[:, :3] = np.clip((col.reshape(-1, 3) if col.ndim == 3 else np.repeat(col, len(F[0]), 0)) * base, 0, 1)
        o.data.color_attributes['col'].data.foreach_set('color', c.ravel())
    return o


def vnormal(V, F):
    n = np.zeros_like(V); f = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    for i in range(4):
        np.add.at(n, F[:, i], f)
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]


def two_sided(V, F, U, thick, back, rim=True):
    """Give a sheet thickness. Only the part of the back that can be seen is kept (`back`, a mask of faces)."""
    n = vnormal(V, F); m = len(V); B = V - n * thick
    e = {}
    for i, q in enumerate(F.tolist()):
        for a in range(4):
            e.setdefault(frozenset((q[a], q[(a + 1) % 4])), []).append((i, a))
    F2, U2 = [F, (F + m)[back][:, ::-1]], [U, U[back][:, ::-1]]
    if rim:
        r = [(i, a) for q in e.values() if len(q) == 1 for i, a in q]
        rf, ru = [], []
        for i, a in r:
            b = (a + 1) % 4; p, q = F[i][a], F[i][b]
            rf.append((q, p, p + m, q + m)); ua, ub = U[i][a], U[i][b]; ru.append((ub, ua, ua + .002, ub + .002))
        F2.append(np.array(rf)); U2.append(np.array(ru))
    return np.concatenate([V, B]), np.concatenate(F2), np.concatenate(U2), [len(x) for x in F2]


def finer(g):
    """Twice as many points each way, along smooth curves."""
    for ax in (0, 1):
        g = np.moveaxis(g, ax, 0)
        p = np.concatenate([2 * g[:1] - g[1:2], g, 2 * g[-1:] - g[-2:-1]])
        mid = (-p[:-3] + 9 * p[1:-2] + 9 * p[2:-1] - p[3:]) / 16
        o = np.empty((len(g) * 2 - 1, *g.shape[1:])); o[::2] = g; o[1::2] = mid
        g = np.moveaxis(o, 0, ax)
    return g


def resample(g, m, n):
    """The same sheet with m by n cells."""
    g = finer(g)
    for ax, k in ((0, m), (1, n)):
        g = np.moveaxis(g, ax, 0); q = np.linspace(0, len(g) - 1, k + 1); i = np.minimum(q.astype(int), len(g) - 2); f = (q - i).reshape(-1, *[1] * (g.ndim - 1)); g = np.moveaxis(g[i] * (1 - f) + g[i + 1] * f, 0, ax)
    return g


def quads(nx, ny):
    j, i = np.mgrid[0:ny, 0:nx]; a = (j * (nx + 1) + i).ravel()
    return np.stack([a, a + 1, a + nx + 2, a + nx + 1], 1)


def quad_uv(nx, ny, w, h):
    j, i = np.mgrid[0:ny, 0:nx]; i, j = i.ravel(), j.ravel()
    return np.stack([np.stack([i + a, j + b], 1) * np.array([w / nx, h / ny]) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], 1).astype(float)


def seam(name, P, N, tint, mat='cloth', every=.0085, long=.0052, wide=.0012, up=.0006, **k):
    """A row of thread stitches lying on a surface."""
    P, N = np.asarray(P, float), np.asarray(N, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    at = lambda A, s: np.stack([np.interp(s, d, A[:, i]) for i in range(3)], 1)
    s = np.arange(every / 2, d[-1] - every, every)
    if not len(s):
        return
    a, b, n = at(P, s), at(P, s + long), at(N, s)
    t = b - a; w = np.cross(n, t); w *= wide / 2 / np.maximum(np.linalg.norm(w, axis=1), 1e-9)[:, None]; n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None] * up
    V = np.stack([a - w + n, b - w + n, b + w + n, a + w + n], 1).reshape(-1, 3); F = np.arange(len(V)).reshape(-1, 4)
    f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); F[(f * n).sum(1) < 0] = F[(f * n).sum(1) < 0][:, ::-1]
    return cloth(name, V, F, np.zeros((len(F), 4, 2)), mat, tint=tint, **k)


def sweep(name, prof, path, mat, up=(0, 1, 0), closed=True, caps=True, scale=None, **k):
    """Carry a closed (side, height) profile along a path."""
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); up = Vector(up); path = [Vector(p) for p in path]
    pl = [0]
    for a, b in zip(prof, prof[1:] + prof[:1]):
        pl.append(pl[-1] + math.dist(a, b))
    rings, run = [], [0]
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); n = t.cross(up).normalized() * -1
        q = scale(i / (len(path) - 1)) if scale else 1
        rings.append([bm.verts.new(p + up * a[0] * q + n * a[1] * q) for a in prof])
        if i:
            run.append(run[-1] + (p - path[i - 1]).length)
    m = len(prof)
    for i in range(len(path) - 1):
        for j in range(m if closed else m - 1):
            q = (j + 1) % m
            f = bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][q], rings[i][q]))
            for lp, uv in zip(f.loops, ((run[i], pl[j]), (run[i + 1], pl[j]), (run[i + 1], pl[j + 1]), (run[i], pl[j + 1]))):
                lp[l].uv = uv
    if caps and closed:
        bm.faces.new(rings[0]); bm.faces.new(rings[-1][::-1])
    return make(name, bm, mat, uv=None, bake=k.pop('bake', 'V'), **k)


def blob(name, c, r, mat, M=Matrix(), rot=(0, 0, 0), seg=20, rings=13, lump=.03, seed=0, shape=None, **k):
    """A stuffed or squeezed ball."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    for v in bm.verts:
        p = v.co.copy(); p *= 1 + lump * noise.noise(p * 2.1 + Vector((seed * 3.7, seed, 0)))
        if shape:
            p = Vector(shape(p))
        v.co = Vector((p.x * r[0], p.y * r[1], p.z * r[2]))
    return make(name, bm, mat, parent=M @ T(Vector(c)) @ Euler(rot).to_matrix().to_4x4(), bake='V', smooth=80, **k)


# ---------------------------------------------------------------- the bed

def stock():
    from room import P
    return [P['plank0'], P['plank1'], P['plank2']], [P['sawn0'], P['sawn1']]


def beam(name, L, w, h, M, art=0, off=0, r=.006, low=None, high=None, step=.085, across=(1, 1), rough=.0012, tint=None, ends=(True, True), seed=0, bake='V', **k):
    """A sawn timber along local x, w wide (y) and h high (z), centred. Its edges are eased and a little worn, its two ends show
    the rings. low(x) and high(x) cut the underside and the top; art picks the board, off slides along it."""
    planks, sawn = stock(); a = planks[art % 3]; e = sawn[seed % 2]; n = max(2, round(L / step)); xs = [-L / 2 + L * i / n for i in range(n + 1)]
    lo = low or (lambda x: -h / 2); hi = high or (lambda x: h / 2)
    for f in (low, high):       # stations where a cut turns a corner
        for x in getattr(f, 'at', ()):
            xs = [q for q in xs if abs(q - x) > step * .3] + [x]
    xs = sorted(xs); xs = [xs[0], xs[0] + r] + xs[1:-1] + [xs[-1] - r, xs[-1]]
    my, mz = across; corner = [(math.cos(q), math.sin(q)) for q in (0, math.pi / 4, math.pi / 2)]
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); rings = []; W_, run = [], []
    for i, x in enumerate(xs):
        z0, z1 = lo(x), hi(x); H_ = z1 - z0; inset = r if i in (0, len(xs) - 1) else 0; pts = []
        for sy, sz, q0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
            rr = r * (1 + .5 * max(0, noise.noise(Vector((x * 7 + seed * 3, q0 * 5.1, seed * 1.7)))))
            cs = corner if q0 % 2 == 0 else [(b, a_) for a_, b in corner]
            for c, s in cs:
                pts.append((sy * (w / 2 - rr + rr * c - inset), (z1 if sz > 0 else z0) - sz * (rr - rr * s + inset)))
            # Points between corners, so light can change across a wide face
            nxt = {0: (-1, 1), 1: (-1, -1), 2: (1, -1), 3: (1, 1)}[q0]; m = my if q0 % 2 == 0 else mz
            for t in range(1, m):
                y0_, z0_ = sy * (w / 2 - (r if q0 % 2 == 0 else 0)), (z1 if sz > 0 else z0) - sz * (0 if q0 % 2 == 0 else r)
                y1_, z1_ = nxt[0] * (w / 2 - (r if q0 % 2 == 0 else 0)), (z1 if nxt[1] > 0 else z0) - nxt[1] * (0 if q0 % 2 == 0 else r)
                pts.append((y0_ + (y1_ - y0_) * t / m, z0_ + (z1_ - z0_) * t / m))
        row = []
        for y, z in pts:
            wob = rough * noise.noise(Vector((x * 5 + seed, y * 22, z * 22 + seed * 2)))
            row.append(bm.verts.new((x, y + wob * (1 if y > 0 else -1), z + wob * (1 if z > (z0 + z1) / 2 else -1))))
        rings.append(row)
        if i == 0:
            d = [0]
            for p, q in zip(pts, pts[1:] + pts[:1]):
                d.append(d[-1] + math.dist(p, q))
    m = len(rings[0]); per = .25         # a board's picture is 2 m by .25 m
    turn = seed % 2; U = lambda x: a[0] + (a[2] - a[0]) * abs(turn - min(1, max(0, (x + L / 2) / 2.0 + off))); fold = lambda t: abs((t / per + seed * .37) % 2 - 1)
    for i in range(len(xs) - 1):
        for j in range(m):
            q = (j + 1) % m; f = bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][q], rings[i][q])); va, vb = fold(d[j]), fold(d[j + 1])
            for lp, (x, v) in zip(f.loops, ((xs[i], va), (xs[i + 1], va), (xs[i + 1], vb), (xs[i], vb))):
                lp[l].uv = (U(x), a[1] + (a[3] - a[1]) * (.01 + .98 * v))
    for s, i in ((0, 0), (1, len(xs) - 1)):
        if ends[s]:
            f = bm.faces.new(rings[i][::-1] if s else rings[i])
            for lp in f.loops:
                y, z = lp.vert.co.y, lp.vert.co.z; t = max(w, h) * 1.02
                lp[l].uv = (e[0] + (e[2] - e[0]) * (y / t + .5), e[1] + (e[3] - e[1]) * (min(1, max(0, (z - (lo(xs[i]) + hi(xs[i])) / 2) / t + .5))))
    bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    base = np.array(lin(tint) if isinstance(tint, str) else tint or (1, 1, 1)); co = np.array([v.co[:] for v in bm.verts]); bm.verts.index_update()
    # No two boards are the same colour, nor one board all along; the cut ends drink in the oil and go dark
    q = 1 + .10 * math.sin(seed * 2.7) + .11 * fuzz(co * np.array([1.0, 5, 5]), 1.6, seed) + .05 * fuzz(co * np.array([.5, 9, 9]), 6, seed + 3); c = []
    for f in bm.faces:
        e = .46 if abs(f.normal.x) > .9 else 1
        for lp in f.loops:
            c.append([*(base * q[lp.vert.index] * e * (1, 1 - .05 * (q[lp.vert.index] < .95), .97)), 1])
    o = make(name, bm, 'timber', parent=M, uv=None, recalc=False, bake=bake, smooth=40, tint=None, **k)
    o.data.color_attributes['col'].data.foreach_set('color', np.clip(np.array(c, np.float32), 0, 1).ravel())
    return o


def sculpted(name):
    """A hard part cut by sculta/bed.mjs, in metres."""
    d = json.load(open(HERE_ + '/../sculta/bed.json'))[name]; bm = bmesh.new(); v = [bm.verts.new([q / 1000 for q in p]) for p in d['v']]
    for f in d['a']:
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.dissolve_limit(bm, angle_limit=.01, verts=bm.verts, edges=bm.edges); bm.normal_update()
    return bm


def coach_bolt(at, rot, s=1.0):
    """A hexagon head on a washer, let slightly into the wood."""
    at = Vector(at)
    lathe('bedWasher', [(0, .0024), (.0135 * s, .0024), (.0148 * s, .0018), (.0152 * s, 0)], 'absDark', at, 20, rot, bake='V')
    bm = sculpted('coachBolt'); bmesh.ops.scale(bm, vec=(s, s, 1), verts=bm.verts); make('bedBolt', bm, 'steel', at + Euler(rot).to_matrix() @ Vector((0, 0, .0058)), rot, bake='V', tint='#4a4744', smooth=25)


def cuts(pts):
    """A straight-sided cut through (x, z) points."""
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    f = lambda x: float(np.interp(x, xs, zs)); f.at = xs[1:-1]
    return f


def bed(solid):
    from bed_sim import X0, X1, YF, YH, ZD, Z, MX0, MX1, MY0, MY1, YB, ZB, COLS, ROWS, PANEL
    cx, w = (X0 + X1) / 2, X1 - X0; th = .056; TOP = .301; L = YB - YF + .01
    Y = R(math.pi / 2)          # local x runs towards the headboard
    # Each side is two thick boards. The lower one is cut away towards the foot, so the end of the bed floats
    for s, art in ((-1, 0), (1, 1)):
        x = X0 + th / 2 if s < 0 else X1 - th / 2; mid = YF - .012 + L / 2
        beam('bedSide', L, th, .150, T((x, mid, TOP - .075)) @ Y, art, 0, .0075, across=(2, 4), seed=1 + art, step=.06 if s < 0 else .2)
        z0 = TOP - .1525 - .066
        low = cuts([(-L / 2, -.030), (-L / 2 + .50, -.030), (-L / 2 + .60, -.0705), (L / 2, -.0705)])       # a finger's width off the floor, so a line of shadow runs under it
        beam('bedSideLow', L, th - .006, .132, T((x - s * .003, mid, z0)) @ Y, art + 2, .0, .0075, low=low, high=lambda q: .066, across=(2, 3), seed=4 + art, step=.07 if s < 0 else .2, tint=(.90, .87, .84))
    for z_, h, art, tn in ((TOP - .075, .150, 1, None), (TOP - .1525 - .050, .100, 0, (.90, .87, .84))):
        beam('bedFoot', w - 2 * th - .001, th, h, T((cx, YF + th / 2 + .004, z_)), art, .22, .0075, across=(2, 4 if h > .12 else 3), seed=8 + art, step=.06, tint=tn)
    # Bolts: a pair where side meets foot, one either side of the cut, one by the headboard; two through each corner from the front
    for y, z_ in ((.052, .252), (.052, .118), (.62, .252), (.72, .075), (1.32, .252), (1.86, .252), (1.86, .075)):
        coach_bolt((X0 - .0003 + (.003 if z_ < .15 else 0), y, z_), (0, -math.pi / 2, 0))
    for x in (X0 + th / 2, X1 - th / 2):
        coach_bolt((x, YF - .0125, .240), (math.pi / 2, 0, 0), .9)
    # The base stands back in the dark. Deck boards lie across it
    box('bedPlinth', (w - .34, 1.30, .105), (cx, 1.24, .0525), 'black', .003, 1, bake='V')
    box('bedPlate', (w - .10, L - .10, .10), (cx, YF + .05 + L / 2, .165), 'black', 0, 1, bake='V')
    y = YF + th + .006; r = random.Random(9)
    for i in range(2):
        d = r.uniform(.118, .136); beam('bedDeck', w - 2 * th - .004, d, .030, T((cx, y + d / 2, ZD - .015 + r.uniform(-.001, .001))), i, r.uniform(0, .25), .003, across=(2, 1), seed=i + 20, step=.10); y += d + .004
    while y < YB - .08:
        d = min(YB - .05 - y, r.uniform(.12, .16)); beam('bedDeck', w - 2 * th - .004, d, .030, T((cx, y + d / 2, ZD - .015 + r.uniform(-.001, .001))), r.randrange(3), r.uniform(0, .28), .003, seed=r.randrange(40), step=.7); y += d + .004
    # Mattress in a fitted sheet: tight over the top, drawn into small gathers at the corners
    mw, ml = MX1 - MX0, MY1 - MY0
    bm = cube(mw, ml, Z - ZD, .045, 5, (0, 0, (Z + ZD) / 2))
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=17, use_grid_fill=True)
    # Sun and lamplight cross the bare end by the pillows, so it gets a closer mesh to hold their edges
    for n, at in ((Vector((0, 0, 1)), (ZD + .055, ZD + .09, ZD + .125)), (Vector((0, 1, 0)), np.arange(1.33, MY1 - .06, .045) - (MY0 + MY1) / 2)):
        for q in at:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * float(q), plane_no=n, dist=1e-4)
    for v in bm.verts:
        p = v.co; u, q = abs(p.x) / (mw / 2), abs(p.y) / (ml / 2); e = max(0, u - .55) / .45 * max(0, q - .72) / .28
        if p.z > Z - .03:
            p.z += .0035 * math.sin(p.x * 27 + 2.4 * math.sin(p.y * 6)) * (.35 + e) + .004 * math.sin(p.x * 5) * math.sin(p.y * 3.1) - .003
        else:
            p.x += math.copysign(.0040, p.x) * math.sin(p.y * 40 + p.z * 9) * (u > .97) * (.4 + max(0, q - .7) * 3)
    make('mattress', bm, 'cotton', ((MX0 + MX1) / 2, (MY0 + MY1) / 2, 0), uv='box', tint=SHEET)
    headboard()
    solid('bed', X0 - .02, X1 + .08, YF - .02, YH + .06, 0, .60)
    solid('bedHead', X0 - .02, X1 + .08, YB - .12, YH + .06, 0, ZB)


ORANGE, CHAR, CREAM, SHEET = '#b4500e', '#2b2724', '#d9cbb4', '#e6d9c4'


def headboard():
    """Six stuffed panels sewn to a padded board. The cloth came from the solver, so it is tight where it is sewn and slack below."""
    from bed_sim import X0, X1, YH, YB, ZB, COLS, ROWS, PANEL
    B = np.load(HERE_ + '/bedding.npz'); w = (X1 - X0) / COLS
    box('headBack', (X1 - X0 + .012, YH - YB + .012, ZB - .02), ((X0 + X1) / 2, (YB + YH) / 2, .02 + (ZB - .02) / 2), 'cloth', .016, 3, tint=ORANGE)
    for r in range(len(ROWS)):
        nx, ny = PANEL[r]
        for c in range(COLS):
            V, F, U = B[f'panel{r}{c}_v'].astype(float), B[f'panel{r}{c}_f'], B[f'panel{r}{c}_u'].astype(float)
            # Soft shade in the seams, where dust and shadow live and the nap is crushed
            i, j = np.arange(len(V)) % (nx + 1), np.arange(len(V)) // (nx + 1); e = np.minimum(np.minimum(i, nx - i), np.minimum(j, ny - j))
            sh = np.interp(e, [0, 1, 3], [.70, .90, 1.0])[F][..., None].repeat(3, -1)
            cloth('headPanel', V, F, U, 'cloth', tint=ORANGE, col=sh, smooth=80)
            if r:       # a row of saddle stitches just inside each seam
                n = vnormal(V, F); g = V.reshape(ny + 1, nx + 1, 3); m = n.reshape(ny + 1, nx + 1, 3)
                for a in ((slice(2, -2), 2), (slice(2, -2), nx - 2), (2, slice(2, -2))):
                    seam('headStitch', g[a], m[a], '#f0b083', every=.0125, long=.0085, wide=.0016, up=.0012)
    # Piping along the seams and round the outside, dipping a little between the panels
    dip = lambda x: -.006 * abs(math.sin(math.pi * (x - X0) / w)) ** .7
    for k in range(1, COLS):
        x = X0 + k * w; tube('headPipe', [(x, YB - .012, z) for z in np.linspace(ROWS[0][0], ZB, 8)], .0062, 'cloth', 6, bake='V', tint='#93400c')
    tube('headPipe', [(x, YB - .012, ROWS[1][0]) for x in np.linspace(X0, X1, 25)], .0062, 'cloth', 6, bake='V', tint='#93400c')
    rim = [(X0 - .001, YB - .006, z) for z in np.linspace(.32, ZB - .03, 9)] + [(X0 + .012, YB - .006, ZB - .008)] + [(x, YB - .006, ZB + .001 + dip(x)) for x in np.linspace(X0 + .035, X1 - .035, 37)] + [(X1 - .012, YB - .006, ZB - .008)] + [(X1 + .001, YB - .006, z) for z in np.linspace(ZB - .03, .32, 9)]
    tube('headPipe', rim, .0072, 'cloth', 7, bake='V', tint='#93400c')


def grid_of(U, F):
    nx = round(U[..., 0].max() / abs(U[0, 1, 0] - U[0, 0, 0]))
    return nx, len(F) // nx


def outline(V, F, nx, ny, first=True):
    """The points round the edge of a sheet, or of a bag's first side, in order."""
    at = lambda i, j: V[F[min(j, ny - 1) * nx + min(i, nx - 1)][_corner(F, nx)[(i == nx) + 2 * (j == ny)]]]
    return [at(i, 0) for i in range(nx)] + [at(nx, j) for j in range(ny)] + [at(i, ny) for i in range(nx, 0, -1)] + [at(0, j) for j in range(ny, -1, -1)]


def _corner(F, nx):
    """Which corner of a cell is (0, 0), (1, 0), (0, 1), (1, 1): bags may be stored turned over."""
    a, b, c = set(F[0]), set(F[1]), set(F[nx]); o = lambda q: int(np.where(F[0] == q)[0][0]); i1 = a & b; j1 = a & c; both = (i1 & j1).pop()
    return [o((a - i1 - j1).pop()), o((i1 - {both}).pop()), o((j1 - {both}).pop()), o(both)]


def seen(V, F, others, far=.45, rays=28):
    """Faces somebody could see: a ray from them gets out past the rest of the bedding. Their neighbours are kept too."""
    from mathutils.bvhtree import BVHTree
    vs, fs, k = [], [], 0
    for v, f in others:
        vs.append(v); fs += (f + k).tolist(); k += len(v)
    tree = BVHTree.FromPolygons(np.concatenate(vs).tolist(), fs); n = vnormal(V, F); c = V[F].mean(1); fn = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]]); fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-9)[:, None]
    g = np.arange(rays) + .5; ph = g * 2.399963; h = 1 - g / rays * .96; D = np.stack([np.sqrt(1 - h * h) * np.cos(ph), np.sqrt(1 - h * h) * np.sin(ph), h], 1); on = np.zeros(len(F), bool)
    for i in range(len(F)):
        z = Vector(fn[i]); x = z.orthogonal().normalized(); y = z.cross(x); o = Vector(c[i]) + z * .003
        for d in D:
            r = x * d[0] + y * d[1] + z * d[2]
            if r.z > -.55 and tree.ray_cast(o, r, far)[0] is None:
                on[i] = True; break
    for _ in range(2):
        q = np.zeros(len(V), bool); q[F[on]] = True; on = q[F].any(1)
    return on


def deep(V, F, k=.20):
    """Cloth is darker down in its folds, where it is rubbed less and holds its own shadow."""
    n = vnormal(V, F); d = np.zeros(len(V)); m = np.zeros(len(V))
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        for p, q in ((F[:, a], F[:, b]), (F[:, b], F[:, a])):
            e = V[q] - V[p]; np.add.at(d, p, (e * n[p]).sum(1) / np.maximum(np.linalg.norm(e, axis=1), 1e-6)); np.add.at(m, p, 1)
    d /= np.maximum(m, 1)
    for _ in range(2):
        t = d[F].mean(1); d = np.zeros(len(V)); m = np.zeros(len(V))
        for i in range(4):
            np.add.at(d, F[:, i], t); np.add.at(m, F[:, i], 1)
        d /= np.maximum(m, 1)
    return np.clip(1 - d * k * 5, 1 - k * 1.6, 1 + k * .5)


def cover(B, name, tints, trim, others, turned=9., mat='percale'):
    """A duvet: what can be seen of the stuffed bag, and the piped seam round it. Its reverse shows from `turned` (a part of its length) on."""
    V, F, U, S = (B[name + q] for q in ('_v', '_f', '_u', '_s')); back = (S == 1) & (U[..., 1].mean(1) > U[..., 1].max() * turned); on = seen(V, F, others); sh = deep(V, F)[F][..., None].repeat(3, -1)
    for s in (0, 1):
        q = on & (back == s)
        if q.any():
            # The solver needs an even weave; the eye only needs points where the cloth bends
            o = cloth(name + 'AB'[s], V, F[q], U[q], mat, tint=tints[s], col=sh[q]); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = .66; apply(o); normals(o.data, 80)
    nx, ny = grid_of(U, F[S == 0]); tube(name + 'Pipe', outline(V, F[S == 0], nx, ny), .0036, mat, 4, bake='V', tint=trim, caps=False)


def bag_of(B, name, mat, tint, uv, see, edge, hem=None, **k):
    """A stuffed pillow: faces nobody can see are left out, and a cord runs round its seam."""
    V, F, U, S = B[name + '_v'], B[name + '_f'], B[name + '_u'], B[name + '_s']; f0 = F[S == 0]
    nx, ny = grid_of(U, f0); n = vnormal(V, F); on = see(n[F].mean(1)) if see else np.ones(len(F), bool); sh = deep(V, F, .16)[F][..., None].repeat(3, -1)
    if mat == 'printCloth':
        from room import P
        p = P['weave']; sz = U.reshape(-1, 2).max(0); u = np.array([p[0], p[1]]) + U / sz * np.array([p[2] - p[0], p[3] - p[1]])
    else:
        u = U * uv
    cloth(name, V, F[on], u[on], mat, tint=tint, col=sh[on], **k)
    tube(name + 'Seam', outline(V, f0, nx, ny), edge[1], mat if mat != 'printCloth' else 'cloth', 5, bake='V', tint=edge[0], caps=False, **k)
    if hem:
        c = _corner(f0, nx)[0]; q = [f0[j * nx + hem[0]][c] for j in range(1, ny)]; seam(name + 'Hem', V[q], n[q], hem[1])
    return V


def bedding():
    from bed_sim import MX0, MX1, MY0, MY1, X0, X1, YF, YB, Z
    B = np.load(HERE_ + '/bedding.npz'); B = {k: B[k].astype(float if B[k].dtype.kind == 'f' else int) for k in B.files}
    def slab(x0, x1, y0, y1, z0, z1):
        v = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], float); return v, np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    solid_ = [slab(MX0 + .01, MX1 - .01, MY0 + .01, MY1, .2, Z - .008), slab(X0 + .01, X1 - .01, YF + .01, 2.0, 0, .29), slab(X0, X1, YB, 2.1, 0, 1.0), slab(2.499, 2.6, -1, 2.2, 0, 2.5)]
    of = lambda *q: [(B[k + '_v'], B[k + '_f']) for k in q]; every = solid_ + of('cream', 'dark', 'throw')
    cover(B, 'cream', (CREAM, CREAM), '#c3b295', every)
    # The charcoal cover has a warm grey reverse, which its folded end shows
    cover(B, 'dark', (CHAR, '#4d453f'), '#1d1a18', every, .72)
    front = lambda n: (n[:, 1] < .62) & (n[:, 2] > -.80)
    bag_of(B, 'pillowA', 'percale', CHAR, 1, front, ('#2b2622', .0026), (3, '#7a7068'))
    bag_of(B, 'pillowB', 'percale', CHAR, 1, front, ('#2b2622', .0026), (40, '#7a7068'))
    bag_of(B, 'pillowC', 'percale', SHEET, 1, lambda n: n[:, 2] > -.75, ('#cdbfa6', .0024), (3, '#a8987c'))
    V = bag_of(B, 'cushion', 'cloth', '#c4540c', 1.6, None, ('#93400c', .0042), live='mvPillow')
    base = Vector((*V[:, :2].mean(0), V[:, 2].min())); pivot('mvPillow', base); lib.cushionAt = base
    bag_of(B, 'patch', 'printCloth', None, 1, lambda n: n[:, 2] > -.80, ('#262425', .0040))
    knit(B['throw_v'], B['throw_f'], B['throw_u'], every)


def knit(V, F, U, others):
    """A thick throw in moss stitch. Its folds come from the solver; the loops are in the wool's own relief, and the hem is a cast-on cord."""
    nx, ny = grid_of(U, F); n = vnormal(V, F)
    if n[:, 2].mean() < 0:
        F, U, n = F[:, ::-1], U[:, ::-1], -n
    V2, F2, U2, k = two_sided(V + n * .004, F, U, .011, np.ones(len(F), bool)); on = seen(V2, F2, others); sh = deep(V, F, .16); sh = np.concatenate([sh, sh * .85])[F2][..., None].repeat(3, -1)
    cloth('throw', V2, F2[on], U2[on], 'wool', col=sh[on], smooth=80)
    # Loops along the edge: a fat cord that swells once a stitch
    G = V.reshape(ny + 1, nx + 1, 3); per = np.concatenate([G[0, :-1], G[:-1, nx], G[ny, :0:-1], G[::-1, 0]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(per, axis=0), axis=1))]; z = np.arange(0, d[-1], .0112)
    pts = np.stack([np.interp(z, d, per[:, a]) for a in range(3)], 1); L = len(pts)
    tube('throwEdge', pts, lambda t: .0068 + .0026 * abs(math.sin(math.pi * t * (L - 1) / 2)), 'wool', 6, bake='V', tint='#d8b8a0', caps=False)


def text(name, words, size, mat, tint=None, **k):
    """Raised lettering from Blender's own font, one sheet thick. words: (string, matrix) pairs."""
    obs = []
    for t, M in words:
        c = bpy.data.curves.new('t', 'FONT'); c.body = t; c.size = size; c.align_x = c.align_y = 'CENTER'; c.resolution_u = 2
        o = bpy.data.objects.new('t', c); bpy.context.scene.collection.objects.link(o); obs.append((o, M))
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new()
    for o, M in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(M); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for o, M in obs:
        c = o.data; bpy.data.objects.remove(o); bpy.data.curves.remove(c)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * .004); bm.normal_update()
    return make(name, bm, mat, bake='V', tint=tint, recalc=False, **k)


def old_book(M, t, h, d, tint, seed=0, spine=None, plate=None, bake='V', **k):
    """A cloth-bound book that has been read: soft, rubbed corners, a rounded spine, uneven pages.
    Lies flat. Spine along -x, front cover up."""
    r = random.Random(seed)
    def boards(z0, th, up):
        bm = cube(d, h, th, th * .45, 2, (0, 0, z0 + th / 2)); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .05], cuts=3, use_grid_fill=True)
        for v in bm.verts:
            u, w = v.co.x / d + .5, abs(v.co.y) / h * 2
            q = max(0, u - .90) / .10 * max(0, w - .92) / .08
            v.co.x -= .004 * q; v.co.y -= math.copysign(.004 * q, v.co.y)
            v.co.z += up * (.0016 * q + .0012 * u * u) * 1
        o = make('bookCover', bm, 'cloth', parent=M, bake=bake, smooth=45, **k)
        base, worn = np.array(lin(tint)), np.array(lin('#cdbb98'))
        def f(co, n):
            u, w = co[:, 0] / d + .5, np.abs(co[:, 1]) / h * 2
            e = np.clip(np.maximum((u - .965) / .035, (w - .975) / .025), 0, 1) * .35 + np.clip((u - .88) / .12, 0, 1) * np.clip((w - .90) / .10, 0, 1) * 1.6
            e = np.clip(e * (.7 + .6 * fuzz(co, 60, seed)), 0, .9)[:, None]
            return base * (1 - e) * (1 + .06 * fuzz(co, 25, seed)[:, None]) + worn * e
        dye(o, f)
    boards(0, .0026, 0); boards(t - .0026, .0026, 1)
    # Rounded spine with a joint either side
    n = 8; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
    for j in range(n + 1):
        a = math.pi * (j / n - .5); g.append([bm.verts.new((-d / 2 - .0042 * math.cos(a) + .001, y, t / 2 + math.sin(a) * t / 2)) for y in (-h / 2, h / 2)])
    if spine:
        from room import P
        s = P[spine]
    for j in range(n):
        f = bm.faces.new((g[j][1], g[j][0], g[j + 1][0], g[j + 1][1]))
        for lp, (a, b) in zip(f.loops, ((1, j), (0, j), (0, j + 1), (1, j + 1))):
            lp[l].uv = (s[0] + (s[2] - s[0]) * b / n, s[1] + (s[3] - s[1]) * a) if spine else (a * h, b / n * t)
    bm.normal_update()
    make('bookSpine2', bm, 'print' if spine else 'cloth', parent=M, uv=None, recalc=False, bake=bake, tint=None if spine else tint, smooth=60, **k)
    # Pages: hollow at the fore edge, a little fanned
    bm = cube(d - .007, h - .008, t - .0056, 0, 1, (-.0015, 0, t / 2)); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co).z) > t * .5], cuts=5)
    for v in bm.verts:
        q = (v.co.z / t - .5) * 2
        if v.co.x > 0:
            v.co.x -= .0022 * (1 - q * q) + r.uniform(0, .0005)
    o = make('bookPages2', bm, 'paper', parent=M, bake=bake, tint='#e9dcbd', smooth=30, **k)
    if plate:
        for w_, h_, c_, z_ in ((d * .56, h * .30, plate[0], 0), (d * .48, h * .24, plate[1], .0002)):
            bm = bmesh.new(); pts = rrect(w_, h_, .004, 3); bm.faces.new([bm.verts.new((p[0], p[1], z_)) for p in pts]); bm.normal_update()
            make('bookPlate', bm, 'paper', parent=M @ T((d * .02, h * .14, t + .0014)), bake=bake, tint=c_, recalc=False, **k)
        for i in range(3):
            box('bookRule', (d * (.34, .26, .16)[i], .0022, .0002), (d * .02, h * (.17, .145, .10)[i], t + .0018), 'paper', 0, 1, parent=M, bake=bake, tint=plate[0], **k)
    return T((0, 0, t + .0018))


def alarm(M):
    """Twin-bell clock. Its dial faces local -y with 12 straight up."""
    A = dict(parent=M, bake='V', live='mvAlarm'); up = (math.pi / 2, 0, 0); c = Vector((0, 0, .058))
    lathe('alCase', [(0, -.022), (.030, -.0215), (.040, -.017), (.0445, -.008), (.0450, .006), (.0465, .010), (.0480, .0125), (.0480, .0155), (.0465, .0180), (.0425, .0185), (.0405, .0160), (.0400, .0125)], 'absDark', c, 44, up, **A)
    o = lathe('alDial', [(0, .0128), (.020, .0127), (.0402, .0125)], 'paper', c, 44, up, tint='#f6efdc', **A)
    for i in range(60):
        t = i / 60 * 2 * math.pi; five = i % 5 == 0; L = .0042 if five else .0022
        box('alTick', (.0011 if five else .0005, .0003, L), (.0372 * math.sin(t) - L / 2 * math.sin(t), -.0130, .058 + .0372 * math.cos(t) - L / 2 * math.cos(t)), 'black', 0, 1, (0, t, 0), **A)
    text('alNum', [(str(i), M @ T((.0272 * math.sin(i * math.pi / 6), -.0132, .058 + .0272 * math.cos(i * math.pi / 6))) @ R(math.pi / 2, 'X')) for i in range(1, 13)], .0098, 'black', live='mvAlarm')
    # The little hand that sets the alarm belongs to the dial
    t = 3.45
    box('alSet', (.0009, .0003, .012), (.006 * math.sin(t), -.0136, .058 + .006 * math.cos(t)), 'red', 0, 1, (0, t, 0), **A)
    lib.dial = M @ Vector((0, -.0150, .058))
    for nm, tag, t, L, wd, y in (('alHour', 'mvHour', 2 * math.pi * (10 + 9 / 60) / 12, .0205, .0032, -.0144), ('alMin', 'mvMinute', 2 * math.pi * 9 / 60, .0320, .0024, -.0156)):
        # A spade hand: stem, swell, point
        q = M @ T((0, y, .058)) @ R(t, 'Y')
        bm = bmesh.new(); pts = [(-wd * .30, -.006), (-wd * .22, L * .48), (-wd * .62, L * .62), (0, L), (wd * .62, L * .62), (wd * .22, L * .48), (wd * .30, -.006)]
        a = [bm.verts.new((p[0], 0, p[1])) for p in pts]; b = [bm.verts.new((p[0], .0006, p[1])) for p in pts]
        bm.faces.new(a); bm.faces.new(b[::-1])
        for i in range(len(pts)):
            j = (i + 1) % len(pts); bm.faces.new((b[i], b[j], a[j], a[i]))
        bm.normal_update()
        make(nm, bm, 'black', parent=q, bake='V', live=tag, smooth=20)
        lathe(nm + 'Hub', [(0, .0010), (.0020, .0009), (.0026, .0002), (.0026, -.0006)], 'black' if tag == 'mvHour' else 'brass', (0, 0, 0), 14, up, parent=q, bake='V', live=tag)
        pivot(tag, M @ Vector((0, y, .058)))
    for s in (-1, 1):
        q = M @ T((s * .0270, .001, .1005)) @ R(s * .52, 'Y')
        lathe('alBell', [(.0172, -.0004), (.0184, .0002), (.0184, .0022), (.0170, .0062), (.0135, .0108), (.0080, .0138), (.0030, .0147), (0, .0148)], 'brass', (0, 0, 0), 28, parent=q, bake='V', live='mvAlarm')
        lathe('alBellIn', [(.0172, -.0004), (.0165, .0050), (.0120, .0100), (0, .0130)], 'black', (0, 0, 0), 20, parent=q, bake='V', live='mvAlarm', tint='#8a6a40')
        lathe('alBellNut', [(0, .0062), (.0022, .0058), (.0030, .0040), (.0030, .0010), (.0040, 0)], 'steel', (0, 0, .0142), 12, parent=q, bake='V', live='mvAlarm')
        tube('alPost', [(0, 0, -.012), (0, 0, .004)], .0022, 'steel', 8, parent=q, bake='V', live='mvAlarm')
        tube('alLeg', [(s * .0255, .002, .0235), (s * .0345, .003, .0060)], lambda t: .0044 - .0014 * t, 'brass', 10, **A)
        lathe('alFoot', [(0, .0088), (.0035, .0078), (.0050, .0045), (.0036, .0012), (0, .0002)], 'brass', (s * .0355, .003, 0), 14, **A)
    tube('alHam', [(0, .004, .098), (0, .004, .1115)], .0013, 'steel', 7, **A)
    tube('alHamHead', [(-.0058, .004, .1130), (.0058, .004, .1130)], lambda t: .0030 if .2 < t < .8 else .0036, 'steel', 10, **A)
    tube('alHandle', curve([(-.0325, .001, .1160), (-.0265, .001, .1290), (0, .001, .1385), (.0265, .001, .1290), (.0325, .001, .1160)], 22), .0019, 'brass', 8, **A)
    # Winding keys, set knob and feet of the works behind
    for x, z in ((-.014, .066), (.014, .066)):
        tube('alKeyRod', [(x, .021, z), (x, .029, z)], .0016, 'brass', 8, **A)
        box('alKey', (.0170, .0022, .0085), (x, .0300, z), 'brass', .0010, 2, (0, .5 * (1 if x > 0 else -.7), 0), **A)
    lathe('alSetKnob', [(0, .0070), (.0040, .0066), (.0046, .0010), (.0030, 0)], 'brass', (0, .0215, .044), 14, (-math.pi / 2, 0, 0), **A)
    pivot('mvAlarm', M.translation)


LAVA = [(0, 0), (.0305, 0), (.0335, .006), (.0362, .022), (.0388, .046), (.0398, .070), (.0390, .094), (.0362, .120), (.0318, .146), (.0268, .172), (.0226, .192), (.0212, .200), (0, .200)]


def lava(c):
    """Lava lamp. The glass is a closed surface of its own: the page fills it with moving wax."""
    c = Vector(c); g = .118
    lathe('lavaBase', [(0, 0), (.049, 0), (.0515, .0015), (.0520, .005), (.0480, .022), (.0400, .046), (.0335, .068), (.0318, .080), (.0330, .094), (.0365, .110), (.0385, .1185), (.0380, .1205), (.0350, .1195), (0, .116)], 'steel', c, 48, bake='V', tint='#3a3735')
    lathe('lavaRing', [(.0322, .0775), (.0338, .079), (.0338, .083), (.0322, .0845)], 'steel', c, 40, bake='V', tint='#d2561e')
    lathe('lavaGlass', LAVA, 'gloss', c + Vector((0, 0, g)), 40, bake='N', live='lava', tint='#f06a1c', smooth=70)
    lathe('lavaCap', [(.0236, 0), (.0240, .001), (.0236, .010), (.0200, .030), (.0168, .044), (.0160, .048), (.0135, .0505), (0, .0512)], 'steel', c + Vector((0, 0, g + .186)), 40, bake='V', tint='#3a3735', live='mvLavaCap')
    lathe('lavaCapIn', [(.0236, 0), (.0222, .0012), (.0190, .030), (.0150, .046), (0, .0475)], 'black', c + Vector((0, 0, g + .186)), 24, bake='V', live='mvLavaCap')
    pivot('mvLavaCap', c + Vector((0, 0, g + .186)))
    lib.lava = (c + Vector((0, 0, g)), LAVA)


def glasses(M):
    """Reading glasses, put down open: they stand on the rims and the tips of the arms. Front to -y."""
    k = dict(parent=M, bake='V', live='mvGlasses'); TORT = '#6b3a1c'
    def rim(s):
        pts = []
        for i in range(29):
            a = i / 28 * 2 * math.pi; x, z = math.cos(a), math.sin(a)
            pts.append(Vector((s * .0325 + .0245 * math.copysign(abs(x) ** .82, x) * (1 + .05 * z * s * -1), -.0012 * (1 - x * x) * 0, .0195 * math.copysign(abs(z) ** .84, z) * (1 - .06 * (z < 0)))))
        return pts
    for s in (-1, 1):
        o = tube('glRim', rim(s), .0021, 'gloss', 7, caps=False, **k); dye(o, lambda co, n: mixc(TORT, '#c98a3c', np.clip(.35 + .9 * fuzz(co, 90, 4), 0, 1)))
        tube('glHinge', [(s * .0570, .0005, .0070), (s * .0598, .0030, .0070)], .0022, 'brass', 7, **k)
        # The arms run back, a little inward, and turn down behind the ear
        sp = .003 if s > 0 else 0
        tube('glArm', curve([(s * .0596, .0020, .0072), (s * .0606, .0120, .0072), (s * (.0600 + sp), .0500, .0056), (s * (.0580 + sp), .0880, .0030), (s * (.0560 + sp), .1080, -.0040), (s * (.0545 + sp), .1240, -.0172)], 22), lambda t: .0017 + .0011 * max(0, (t - .5) / .5), 'gloss', 7, tint=TORT, **k)
        lathe('glPad', [(0, .0014), (.0024, .001), (.003, 0), (0, -.0006)], 'absLight', (s * .0085, .0036, -.0050), 10, (math.pi / 2, 0, 0), **k)
    tube('glBridge', curve([(-.0092, -.0002, .0040), (-.004, -.0010, .0072), (.004, -.0010, .0072), (.0092, -.0002, .0040)], 10), .0018, 'gloss', 7, tint=TORT, **k)
    pivot('mvGlasses', M.translation)


def bedside(solid):
    """A walnut block hung on the wall. Its front is one drawer with a finger slot cut in the top edge."""
    x0, x1, y0, y1, z0, h = .50, .94, 1.665, 2.045, .175, .50; x, y, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0; t = .026
    box('nsTop', (w, d, t), (x, y, h - t / 2), 'walnut', .0035, 3, bake='V' if False else 'A')
    box('nsBottom', (w, d, t), (x, y, z0 + t / 2), 'walnut', .0035, 3)
    for s in (-1, 1):
        box('nsSide', (t, d, h - z0 - 2 * t + .001), (x + s * (w - t) / 2, y, (z0 + h) / 2), 'walnut', .0015, 1, grain='z')
        # Mitred corners show as a fine dark line on the front edge
        for z_, a in ((h - t / 2, -s), (z0 + t / 2, s)):
            box('nsMitre', (.0007, .0004, t * 1.38), (x + s * (w - t) / 2, y0 - .0001, z_), 'black', 0, 1, (0, a * math.pi / 4, 0), bake='V')
    box('nsBack', (w - 2 * t, .010, h - z0 - 2 * t), (x, y1 - .012, (z0 + h) / 2), 'walnut', 0, tint='#8a7a70')
    # The drawer slides out as one piece
    fh, fw = .267, .382; dz, dy = (z0 + h) / 2, y0 + .012
    V = dict(bake='V', live='mvDrawer')
    bm = sculpted('drawerFront'); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .09], cuts=3, use_grid_fill=False); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.normal_update()
    make('nsDrawer', bm, 'walnut', (x, dy, dz), smooth=25, **V)
    bh = fh - .050; bz = dz - .012; bd = d - .075
    for s in (-1, 1):
        box('nsDrS', (.011, bd, bh), (x + s * (fw / 2 - .010), dy + .009 + bd / 2, bz), 'oak', .001, 1, grain='y', **V)
    box('nsDrB', (fw - .031, .010, bh), (x, dy + bd, bz), 'oak', .001, 1, **V); box('nsDrFr', (fw - .031, .010, bh), (x, dy + .016, bz), 'oak', .001, 1, **V)
    box('nsDrF', (fw - .031, bd - .01, .006), (x, dy + .009 + bd / 2, bz - bh / 2 + .010), 'oak', 0, grain='y', **V)
    pivot('mvDrawer', (x, dy, dz)); fl = bz - bh / 2 + .0132
    # In it: a notebook, a tin, a pencil and a coil of lead
    q = T((x - .075, dy + .150, fl)) @ R(.12)
    box('nsNote', (.125, .175, .014), (0, 0, .007), 'cloth', .003, 2, parent=q, tint=CHAR, **V); box('nsBand', (.006, .176, .0148), (.046, 0, .007), 'cloth', 0, 1, parent=q, tint='#d2561e', **V)
    lathe('nsTin', [(0, .030), (.030, .030), (.034, .028), (.034, 0), (0, 0)], 'steel', (x + .095, dy + .215, fl), 28, **V)
    tube('nsPencil', [(x + .03, dy + .05, fl + .004), (x + .135, dy + .105, fl + .004)], .0036, 'gloss', 6, tint='#d2561e', **V)
    tube('nsCoil', [(x + .085 + (.028 + .002 * math.sin(i)) * math.cos(i * .5), dy + .120 + .026 * math.sin(i * .5), fl + .0025 + .0012 * (i // 12)) for i in range(38)], .0022, 'absLight', 5, **V)
    solid('bedside', x0 - .01, x1 + .01, y0 - .01, 2.10, 0, h)
    # A book being read, glasses on it
    B = T((x + .098, y - .080, h)) @ R(-.24)
    old_book(B, .024, .190, .130, '#383a3d', 11, 'spine0', ('#e6dac6', '#c8551f'))
    tube('ribbon', curve([(.010, -.080, .012), (.012, -.096, .0118), (.015, -.106, .006), (.013, -.116, .0012), (.018, -.130, .0010)], 14), .0011, 'cloth', 5, parent=B, bake='V', tint='#c8551f')
    glasses(B @ T((.002, -.058, .0256 + .0205)) @ R(.10))
    alarm(T((x - .110, y - .105, h)) @ R(.30))
    lava((x - .130, y + .098, h))
    # A phone lead: up behind the top, across it to where the phone will lie
    lead = curve([(x + .175, y1 - .004, h - .06), (x + .172, y1 - .002, h + .001), (x + .160, y1 - .025, h + .0022), (x + .100, y1 - .075, h + .0019), (x + .020, y1 - .085, h + .0019), (x - .010, y1 - .150, h + .0019), (x + .015, y1 - .215, h + .0019), (x - .005, y1 - .285, h + .0019)], 54)
    tube('bsLead', lead, .0017, 'black', 6, bake='V'); q = T(lead[-1]) @ R(-1.75)
    box('bsTip', (.019, .0074, .0046), (.0085, 0, .0006), 'absDark', .0015, 2, parent=q, bake='V'); box('bsTipM', (.0070, .0066, .0021), (.0205, 0, .0006), 'steel', .0008, 1, parent=q, bake='V')


# ---------------------------------------------------------------- plants

def soil(c, r, z, seed, bits=46, hump=.006):
    """Potting mix: a lumpy skin with bark, grit and white perlite on it."""
    c = Vector(c); q = random.Random(seed); n, m = 9, 26
    bm = bmesh.new(); g = [[bm.verts.new((0, 0, z + hump))]]
    hgt = lambda x, y, t: z + hump * (1 - t * t) + .0035 * noise.noise(Vector((x * 60 + seed, y * 60, 0))) * (1 - t ** 6)
    for j in range(1, n + 1):
        t = j / n; g.append([bm.verts.new((r * t * math.cos(a), r * t * math.sin(a), hgt(r * t * math.cos(a), r * t * math.sin(a), t))) for a in [2 * math.pi * i / m for i in range(m)]])
    for i in range(m):
        bm.faces.new((g[0][0], g[1][i], g[1][(i + 1) % m]))
        for j in range(1, n):
            bm.faces.new((g[j][i], g[j + 1][i], g[j + 1][(i + 1) % m], g[j][(i + 1) % m]))
    o = make('soilTop', bm, 'soil', c, bake='V', smooth=60); dye(o, lambda co, n_: np.clip(.80 + .5 * fuzz(co, 70, seed), .4, 1)[:, None].repeat(3, 1))
    by = {}
    for _ in range(bits):
        a, rr = q.uniform(0, 6.28), r * .93 * math.sqrt(q.random()); x, y = rr * math.cos(a), rr * math.sin(a); kind = q.random()
        s = r * q.uniform(.020, .050); sc = (s, s * .8, s * .75) if kind < .45 else (s * 2.0, s * .7, s * .35)
        M = T((x, y, hgt(x, y, rr / r) + sc[2] * .25)) @ Euler((q.uniform(-.4, .4), q.uniform(-.4, .4), q.uniform(0, 6))).to_matrix().to_4x4()
        bm = by.setdefault('grit' if kind < .45 else 'bark', bmesh.new())
        v = [bm.verts.new(M @ Vector((p[0] * sc[0] * q.uniform(.7, 1.2), p[1] * sc[1] * q.uniform(.7, 1.2), p[2] * sc[2] * q.uniform(.7, 1.2)))) for p in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        for f in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)):
            bm.faces.new([v[i] for i in f])
    for k, bm in by.items():
        bm.normal_update(); make('soil_' + k, bm, 'paper' if k == 'grit' else 'soil', c, bake='V', smooth=30, tint='#cfc8b8' if k == 'grit' else '#ffffff')


def saucer(c, r, z, mat, tint=None):
    lathe('saucer', [(0, 0), (r * .86, 0), (r * .92, .003), (r, .019), (r * 1.005, .0225), (r * .975, .0225), (r * .90, .0065), (0, .0055)], mat, Vector(c) + Vector((0, 0, z)), 44, bake='V', tint=tint)


def snake_plant(solid):
    """Three crowns grown from one root: in each, stiff leaves rise in opposite pairs, the old ones outside and leaning."""
    c = Vector((-2.13, -1.02, 0)); z0 = .0062
    saucer(c, .150, 0, 'potStone', '#c9c4bc')
    pot = lathe('bigPot', [(0, 0), (.108, 0), (.114, .003), (.117, .010), (.146, .245), (.148, .250), (.1555, .254), (.158, .259), (.158, .288), (.1555, .2925), (.1500, .2940), (.1445, .2925), (.142, .286), (.139, .252), (.136, .235), (0, .230)], 'potStone', c + Vector((0, 0, z0)), 60, bake='V', tint='#c9c5be')
    dye(pot, lambda co, n: np.array(lin('#cfcac2')) * (1 + .30 * fuzz(co, 11, 3) + .16 * fuzz(co, 46, 5) - .22 * np.exp(-(co[:, 2] / .035) ** 2))[:, None])      # cast in a mould: clouds, and damp rising from the saucer
    soil(c, .1385, .262, 4, 64, .010)
    r = random.Random(21); k = 0
    for cx, cy, n, a0, tall in ((-.030, .034, 9, .4, .86), (.052, -.022, 6, 1.5, .68), (-.050, -.056, 4, 2.6, .42)):
        for i in range(n):
            t0 = i / max(1, n - 1)                      # 0 the oldest outside, 1 the newest in the middle
            a = a0 + i * math.pi + r.gauss(0, .30) + i * .16
            L = tall * (.58 + .42 * math.sin(math.pi * min(1, .28 + t0 * .72))) * r.uniform(.90, 1.06); w = .030 + .030 * L / tall * r.uniform(.8, 1.08)
            lean = (.34 * (1 - t0) ** 1.4 + .04) * r.uniform(.7, 1.3); off = .030 * (1 - t0) + .004; tw = r.uniform(-.8, .8)
            wob = r.uniform(0, 6.28); thick = .0052; m = 34 if L > .5 else 20; seed = k; k += 1
            dry = r.random() < .30; tipd = r.uniform(.03, .07) if dry else r.uniform(.010, .022)
            cut = r.uniform(.55, .7) if seed in (5, 12) else 1       # two were snapped and healed over
            bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); rows, info = [], []
            sec = [(-1, 0), (-.80, .20), (0, .5), (.80, .20), (1, 0), (.62, -.42), (-.62, -.42)]
            for j in range(m + 1):
                t = j / m * cut
                hw = w / 2 * (.50 + .50 * math.sin(math.pi * min(.5, t * .95))) * max(0, 1 - max(0, (t - .55) / .45) ** 2.3) ** .9 + .0011
                th = thick * (1.5 - .95 * t) + .0006
                ang = a + math.pi / 2 + tw * t
                rad = off + lean * L * t * t + .010 * math.sin(t * 5 + wob) * t
                q = c + Vector((cx + rad * math.cos(a), cy + rad * math.sin(a), .262 + L * (t - .22 * lean * t * t)))
                side = Vector((math.cos(ang), math.sin(ang), 0)); nn = Vector((math.sin(ang), -math.cos(ang), 0))
                if nn.dot(Vector((math.cos(a), math.sin(a), 0))) > 0:
                    nn = -nn
                chan = .34 * (1 - .75 * t); rip = .05 * math.sin(t * 21 + wob) * t
                rows.append([bm.verts.new(q + side * s * hw * (1 + rip * (abs(s) > .7)) + nn * (abs(s) ** 1.8 * hw * chan + (u - .0) * th * (.75 if u > 0 else 1.0) * (-1 if u > 0 else -1) * 1.0)) for s, u in sec])
            nsec = len(sec)
            for j in range(m):
                for i_ in range(nsec):
                    b = (i_ + 1) % nsec
                    f = bm.faces.new((rows[j][i_], rows[j][b], rows[j + 1][b], rows[j + 1][i_]))
                    for lp, (u, v) in zip(f.loops, ((i_, j), (i_ + 1, j), (i_ + 1, j + 1), (i_, j + 1))):
                        lp[l].uv = (u * .012, v / m * L)
            bm.faces.new(rows[-1])
            bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            o = make('snake', bm, 'leaf', uv=None, recalc=False, bake='V', smooth=62, sway=.005, sway0=.30)
            # Colour: dark crossbands on grey-green, a yellow margin, a papery tip
            me = o.data; nl = len(me.loops); vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
            J, I = np.divmod(vi, nsec); t = J / m; s = np.array([q[0] for q in sec])[I]; back = np.array([q[1] < 0 for q in sec])[I]
            v = t * L
            nb = lambda f_, sd: np.array([noise.noise(Vector((a_ * f_, b_ * 1.6, sd))) for a_, b_ in zip(v, s)])
            band = .5 + .5 * np.sin(v * 118 + 5.5 * nb(16, seed) + 1.1 * np.abs(s) * 2) + .5 * nb(60, seed + 9)
            col = mixc('#2c5a40', '#93b184', np.clip(band * .8 - .06, 0, 1)); young = max(0, 1 - L / .45)
            col = col * (1 - .25 * young) + np.array(lin('#8fb06a')) * .25 * young
            col = np.where(back[:, None], col * .80, col)
            rim_ = (np.abs(s) > .9)[:, None]; col = np.where(rim_, np.array(lin('#cdbf62')) * (1 - .15 * nb(9, 3))[:, None], col)
            col = col * (.62 + .38 * np.clip(v / .10, 0, 1))[:, None]
            e = np.clip((v - (L * cut - tipd)) / (tipd * .55), 0, 1); col = col + (np.array(lin('#a98a58' if cut == 1 else '#7b6a45')) * (1 - .5 * np.clip((v - L * cut + tipd * .2) / (tipd * .2), 0, 1))[:, None] - col) * e[:, None]
            C = np.ones((nl, 4), np.float32); C[:, :3] = np.clip(col, 0, 1); me.color_attributes['col'].data.foreach_set('color', C.ravel())
    solid('plant', c.x - .16, c.x + .16, c.y - .16, c.y + .16, 0, .9)


def heart(name, L, w, M, base, splash, r, curl=.5, fold=.30, dry=0, **k):
    """A pothos leaf: heart shaped, folded along the midrib, tip drooping, blotched with yellow."""
    U = [(-1, 0), (-.55, 0), (0, 0), (.55, 0), (1, 0)]; n = 7
    wid = [.34, .80, 1.0, .97, .80, .53, .24, .0]; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); rows, pos = [], []
    skew, wav, ph = r.uniform(-.10, .10), r.uniform(.03, .10), r.uniform(0, 6)
    for j in range(n + 1):
        t = j / n; y0 = -.10 + 1.10 * t; a = curl * t * t * 1.4; row = []
        for s, _ in U:
            x = s * w / 2 * wid[j]
            lobe = -.14 * L * abs(s) ** 1.5 * max(0, 1 - t * 3.2) if j < 2 else 0
            y = y0 * L * (1 - .10 * abs(s) * t) + lobe + skew * abs(x) * (1 if s > 0 else -1)
            z = abs(x) * fold - L * curl * t * t * .55 + wav * w * math.sin(t * 7 + ph + (s > 0) * 2) * abs(s) ** 2 * .5
            row.append(bm.verts.new((x, y, z)) if not (j == n and abs(s) > 0) else None)
        if j == n:
            row = [row[2]] * 5
        rows.append(row)
    cols = []
    seed = r.random() * 50
    def tone(s, j):
        q = noise.noise(Vector((s * 1.4 + (3 if s > 0 else 0), j * .55, seed))); b = np.array(lin(base))
        b = b * (1 + .22 * noise.noise(Vector((j * .8, s, seed + 5))))
        if q > .16 and abs(s) > .01:
            b = b + (np.array(lin(splash)) - b) * min(1, (q - .16) * 4.5)
        if s == 0:
            b = b * .55 + np.array(lin('#c4d489')) * .45
        if dry and j >= n - dry:
            b = b * .25 + np.array(lin('#9a7440')) * .75
        return b
    for j in range(n):
        for i in range(4):
            vs, ts = [], []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                if rows[b][a] not in vs:
                    vs.append(rows[b][a]); ts.append((U[a][0], b))
            f = bm.faces.new(vs)
            for lp, (s, b) in zip(f.loops, ts):
                lp[l].uv = (s * w / 2, b / n * L); cols.append(tone(s, b))
    bm.normal_update()
    o = make(name, bm, 'leaf', uv=None, recalc=False, bake='V', smooth=75, parent=M, **k)
    C = np.ones((len(cols), 4), np.float32); C[:, :3] = np.clip(np.array(cols), 0, 1); o.data.color_attributes['col'].data.foreach_set('color', C.ravel())
    return o


def look(p, fwd, up):
    """Local y along fwd, local z as near to up as it can be."""
    y = Vector(fwd).normalized(); x = y.cross(Vector(up)).normalized(); z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4(); m.translation = p
    return m


def pothos():
    """Trailing from the wall shelf. Stems kink at every node; leaves alternate, each on its own stalk, blade hung to face the room."""
    c = Vector((-.62, 1.98, 2.055)); top = c.z + .1
    saucer(c, .066, 0, 'absDark')
    lathe('hangPot', [(0, .0058), (.046, .0058), (.050, .008), (.0525, .014), (.0625, .092), (.0665, .0945), (.0695, .098), (.0700, .114), (.0680, .1165), (.0635, .1160), (.0610, .104), (.0580, .088), (0, .086)], 'potStone', c, 44, bake='V')
    soil(c, .0600, .101, 8, 30, .006)
    r = random.Random(17); sw = dict(sway=.004, swayTop=top)
    def stem(pts, n):
        cv = curve(pts, n * 3); out = []
        for i, p in enumerate(cv):       # a slight zigzag, one bend a node
            q = Vector(p); s = (i / 3) % 2; out.append(q + Vector((.0030 * (1 - abs(s - 1) * 2), 0, 0)) * min(1, i / 6))
        return out
    y1 = D / 2 - .012; front = D / 2 - .222
    vines = [(-2.75, .46, -.035), (-2.35, .28, -.02), (-2.0, .52, -.01), (-1.65, .30, .01), (-1.35, .60, .02), (-1.0, .40, .035), (-.55, .29, .03), (-.15, .47, .03), (.5, .12, .02)]
    for v, (a, L, dr) in enumerate(vines):
        dx, dy = math.cos(a), math.sin(a); fr = dy < -.35
        out = Vector((dx * (.085 if fr else .10), 0, 0)); yo = min(-.142, dy * .15) if fr else dy * .05
        P_ = [c + Vector((dx * .022, dy * .022, .102)), c + Vector((dx * .050, dy * .050, .135 + r.uniform(0, .012))), c + Vector((dx * .084, max(yo, dy * .095), .120)), c + Vector((dx * .100, yo - .004, .058))]
        k = max(2, round(L / .13))
        for q in range(1, k + 1):
            P_.append(c + Vector((dx * .105 + dr * q / k * 2 + r.uniform(-.014, .014), yo - .006 + r.uniform(-.006, .006), .058 - L * q / k)))
        for p in P_:
            p.y = min(p.y, y1)
        nodes = max(4, round((L + .12) / .046)); cv = stem(P_, nodes)
        o = tube('vine', cv, lambda t: .0021 - .0009 * t, 'leaf', 5, bake='V', **sw)
        dye(o, lambda co, n: mixc('#8a9a4c', '#5b7a3a', np.clip(.5 + fuzz(co, 40, v), 0, 1)))
        for i in range(1, nodes + 1):
            j = min(i * 3, len(cv) - 1); p = cv[j]; f = i / nodes; t = (cv[j] - cv[max(0, j - 2)]).normalized()
            side = 1 if (i + v) % 2 else -1; last = i == nodes
            s = (.066 - .030 * f) * r.uniform(.84, 1.14)                 # leaves shrink towards the growing tip
            hang = f > .25 or i > 2
            room = Vector((.25 * side + r.uniform(-.3, .3), -1, .28)).normalized()   # the way the blade faces: out to the room and up to the light
            if hang:
                d = Vector((side * r.uniform(.55, 1.0), -r.uniform(.35, .8), r.uniform(.05, .55))).normalized(); ps = r.uniform(.022, .036) * (1.2 - .5 * f)
            else:
                d = Vector((dx * .6 + side * .4, dy * .6 - .1, 1)).normalized(); ps = r.uniform(.030, .050); room = Vector((dx * .4, dy * .4 - .3, 1)).normalized()
            tip = p + d * ps
            tip.y = min(tip.y, y1 - .004)
            if last:
                # The newest leaf is still rolled
                tube('potNew', [p, p + t * .014, p + t * .032 + Vector((side * .004, -.003, 0))], lambda q: .0026 * (1 - q) ** .7 + .0003, 'leaf', 6, bake='V', tint='#a9c35f', **sw); continue
            o = tube('petiole', [p, p.lerp(tip, .5) + Vector((0, 0, .004)), tip], .0011, 'leaf', 5, bake='V', tint='#86a04c', caps=False, **sw)
            fwd = Vector((side * r.uniform(.15, .75), -r.uniform(.12, .45), -1)) if hang else Vector((dx + side * .3, dy - .2, -.25))
            M = look(tip, fwd, room)
            heart('pothos', s * 1.16, s, M, r.choice(['#3f7238', '#4a7f3d', '#376536', '#558a42']), '#cfcf6a', r, r.uniform(.25, .7), r.uniform(.15, .42), dry=(r.random() < .10) * r.choice((1, 2)), **sw)
            if r.random() < .35:
                tube('aerial', [p, p + Vector((-side * .006, -.003, -.006)), p + Vector((-side * .009, -.002, -.013))], .0007, 'leaf', 4, bake='V', tint='#8b7a4a', caps=False, **sw)


def succulent():
    """An echeveria on the desk: thick leaves in a tight spiral, tips blushed by the sun, two offsets at its foot."""
    from room import DESK
    c = Vector((-1.745, 1.93, DESK))
    lathe('sucPot', [(0, 0), (.038, 0), (.0405, .002), (.0425, .008), (.0495, .066), (.0500, .070), (.0500, .0755), (.0488, .0770), (.0460, .0768), (.0445, .0740), (.0432, .064), (0, .062)], 'potStone', c, 44, bake='V')
    soil(c, .0436, .0665, 12, 34, .003)
    r = random.Random(2)
    def rosette(p, n, size, s0):
        for i in range(n):
            t = i / (n - 1); a = i * 2.39996 + s0; el = .16 + 1.22 * t ** 1.15; L = size * (1 - .58 * t) * r.uniform(.94, 1.05); w = L * .46
            M = T(p + Vector((0, 0, .0015 + .010 * t * size / .05))) @ R(a) @ R(el, 'X') @ T((0, .003, 0))
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=1); bm.transform(R(math.pi / 2, 'X'))
            for v in bm.verts:
                q = v.co.y * .5 + .5
                wd = .34 + .66 * math.sin(math.pi * min(.5, q * .74)) if q < .68 else .985 * (1 - ((q - .68) / .32) ** 2.2) ** .75
                x = v.co.x / max(1e-3, math.sqrt(max(1e-6, 1 - v.co.y ** 2))) * wd if abs(v.co.y) < .999 else 0
                z = v.co.z / max(1e-3, math.sqrt(max(1e-6, 1 - v.co.y ** 2))) if abs(v.co.y) < .999 else 0
                v.co = Vector((x * w / 2, q * L, z * L * .085 * (1 - .5 * q) * (wd ** .6) + .22 * L * q * q + abs(x) ** 2 * w * .16))
            bm.normal_update()
            o = make('succ', bm, 'leaf', parent=M, bake='V', smooth=80)
            tone = r.uniform(-.1, .1)
            dye(o, lambda co, n_: mixc(mixc('#5f8f74', '#a7c79a', np.clip(co[:, 1] / L * .8 + tone + .25 * t, 0, 1)), '#c4685a', np.clip((co[:, 1] / L - .80) / .2, 0, 1) * .85))
    rosette(c + Vector((0, 0, .070)), 30, .054, 0); rosette(c + Vector((.031, -.014, .066)), 11, .019, 1); rosette(c + Vector((-.022, .029, .066)), 9, .016, 2)


def potted(solid=None):
    """What the scanned plant on the record shelf stands in, and a leaf it has dropped."""
    c = Vector((1.135, -D / 2 + .150, .800)); r = random.Random(3)
    M = T(c + Vector((.045, .130, .0030))) @ R(2.2) @ R(.10, 'X')
    heart('fallen', .046, .030, M, '#a07a35', '#c9a24e', r, .15, .22, dry=2)
    solid('plantPot', c.x - .16, c.x + .16, c.y - .16, 2.10, 0, .70)


# ---------------------------------------------------------------- pouf, pendants, wall lamp

def pouf(solid):
    """Hand-knitted with cord as thick as a finger: every stitch is there, in rows that draw in to the middle."""
    c = Vector((-1.74, -.205, 0)); r = random.Random(6)
    prof = curve([(.150, 0, .006), (.205, 0, .020), (.246, 0, .075), (.262, 0, .150), (.250, 0, .228), (.212, 0, .286), (.150, 0, .316), (.080, 0, .326), (.030, 0, .318)], 80)
    d = [0]
    for a, b in zip(prof, prof[1:]):
        d.append(d[-1] + (b - a).length)
    def at(s):
        s = max(0, min(d[-1], s)); i = max(1, next(i for i, q in enumerate(d) if q >= s - 1e-9)); q = (s - d[i - 1]) / max(1e-9, d[i] - d[i - 1])
        return prof[i - 1].lerp(prof[i], q)
    sag = lambda a, z: 1 + .018 * math.sin(a * 2 + 1) * z / .3 + .010 * math.sin(a * 5 + 2)
    def P_(a, s, up=0):
        p = at(s); q = at(s + .004) - at(s - .004); n = Vector((q.z, 0, -q.x)).normalized(); p = p + n * up; k = sag(a, p.z)
        return Vector((p.x * k * math.cos(a), p.x * k * math.sin(a), p.z + .006 * math.sin(a * 3) * (p.z > .2) * (p.z - .2) / .12))
    # The dark inside that shows between stitches
    bm = bmesh.new(); g = [[bm.verts.new(P_(2 * math.pi * i / 40, d[-1] * j / 22, -.0075)) for i in range(40)] for j in range(23)]
    for j in range(22):
        for i in range(40):
            bm.faces.new((g[j][i], g[j][(i + 1) % 40], g[j + 1][(i + 1) % 40], g[j + 1][i]))
    bm.faces.new(g[-1]); bm.normal_update()
    make('poufIn', bm, 'cloth', c, bake='V', smooth=80, tint='#1c1b1c')
    V, F, U, C = [], [], [], []
    rows, n0 = 19, 40; hgt = d[-1] / rows; nl, nw = 3, 3
    for j in range(1, rows):
        s0 = (j + .5) * hgt; rad = at(s0).x; n = n0 if rad > .160 else n0 // 2 if rad > .075 else n0 // 4; wid = 2 * math.pi / n
        for i in range(n):
            a0 = (i + .5) * wid + .004 * r.gauss(0, 1); tone = r.uniform(.86, 1.0) * (1 - .10 * (r.random() < .1)); fat = r.uniform(.94, 1.07); dj = r.gauss(0, .0012)
            for sd in (-1, 1):
                b0 = len(V)
                for q in range(nl + 1):
                    t = q / nl; s = s0 + dj + hgt * (.98 - 1.72 * t); mid = sd * wid * (.40 - .335 * t ** .8); body = max(.12, math.sin(math.pi * (.10 + .84 * t)) ** .62) * fat
                    hw = min(wid * .285, .0165 / max(rad, .03)) * body; lift = .0105 * body * min(1, rad * wid / .034 + .15)
                    for m in range(nw + 1):
                        e = m / nw * 2 - 1
                        V.append(P_(a0 + mid + e * hw, s + e * sd * hgt * .10, lift * math.sqrt(max(0, 1 - e * e * .96)) - .0045)); C.append(tone * (.70 + .30 * math.sqrt(max(0, 1 - e * e))) * (.80 + .20 * math.sin(math.pi * t)))
                for q in range(nl):
                    for m in range(nw):
                        x = b0 + q * (nw + 1) + m; F.append((x, x + 1, x + nw + 2, x + nw + 1)); U.append([(aa * .018, bb * .020 + i * .03) for aa, bb in ((m, q), (m + 1, q), (m + 1, q + 1), (m, q + 1))])
    V = np.array([tuple(v) for v in V]); F = np.array(F); U = np.array(U)
    f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 0]]); m = V[F].mean(1); out = m - np.array([0, 0, .16]); fl = (f * out).sum(1) < 0
    F[fl] = F[fl][:, ::-1]; U[fl] = U[fl][:, ::-1]
    cloth('poufKnit', V + np.array(c), F, U, 'cloth', tint='#4b484a', col=np.array(C)[F][..., None].repeat(3, -1), smooth=70)
    # The middle is drawn shut with a knot
    top = P_(0, d[-1]).z
    lathe('poufEye', [(0, .006), (.016, .005), (.030, .001), (.036, -.006)], 'cloth', c + Vector((0, 0, top - .001)), 22, bake='V', tint='#3a383a')
    for i in range(3):
        a = i * 1.05; tube('poufKnot', [Vector((.017 * math.cos(a) * s, .017 * math.sin(a) * s, .005 + .0075 * (1 - s * s) + .002 * i)) for s in (-1, -.6, 0, .6, 1)], .0050, 'cloth', 8, c + Vector((0, 0, top)), bake='V', tint='#4b484a')
    solid('pouf', c.x - .25, c.x + .25, c.y - .25, c.y + .25, 0, .32)


def pendant():
    """Two glass globes, one under the other, on a black cord over the bedside. The page draws the globes lit."""
    x, y, r = .775, 1.835, .064; zs = (1.015, 1.158)
    lathe('pendRose', [(0, 0), (.050, 0), (.050, -.020), (.047, -.0235), (.010, -.0245), (.0075, -.034), (0, -.034)], 'absDark', (x, y, H), 40, bake='V')
    cap = zs[1] + r - .006
    tube('pendCord', curve([(x, y, H - .030), (x + .0020, y, H - .45), (x - .0012, y, H - .95), (x, y, cap + .088)], 16), .0029, 'cloth', 7, bake='V', tint='#1a191a')
    lathe('pendCap', [(0, .092), (.0060, .092), (.0075, .084), (.0085, .080), (.0310, .079), (.0335, .0765), (.0335, .0050), (.0325, .0020), (.0300, 0), (0, .002)], 'absDark', (x, y, cap), 36, bake='V')
    for i, z in enumerate(zs):
        n = 16; pr = [(r * math.sin(math.pi * j / n), -r * math.cos(math.pi * j / n)) for j in range(n + 1)]; pr[0] = (0, -r); pr[-1] = (0, r)
        lathe('globe', pr, 'gloss', (x, y, z), 32, bake='N', live='globe', tint='#fff1da', smooth=80)
        lib.globes.append((x, y, z, r))
    # The collar that joins them
    mid = (zs[0] + zs[1]) / 2; g = (zs[1] - zs[0]) / 2 - r
    lathe('pendCollar', [(0, g + .010), (.0150, g + .010), (.0195, g + .006), (.0205, g + .003), (.0205, -g - .003), (.0195, -g - .006), (.0150, -g - .010), (0, -g - .010)], 'absDark', (x, y, mid), 28, bake='V')
    lib.lamp2 = Vector((x, y, zs[0]))


def wall_lamp():
    """A black arm lamp on the concrete by the headboard: sprung arms, a cone shade, its lead hanging where it likes."""
    k = dict(bake='V'); base = Vector((2.335, 2.050, 1.225)); X = lambda p: Vector(p)
    lathe('wlPlate', [(0, .014), (.030, .0135), (.038, .010), (.040, .003), (.040, 0)], 'absDark', base, 30, (math.pi / 2, 0, 0), **k)
    tube('wlStub', [base - Vector((0, .010, 0)), base - Vector((0, .062, 0))], .0085, 'absDark', 12, **k)
    a = base - Vector((0, .055, 0)); b = Vector((2.300, 1.925, 1.590)); c = Vector((2.035, 1.700, 1.475)); head = c + Vector((-.028, -.026, -.030))
    def arm(p, q, sep):
        d = (q - p).normalized(); side = d.cross(Vector((0, 0, 1))).normalized(); up = side.cross(d).normalized()
        for s in (-1, 1):
            tube('wlRod', [p + up * s * sep * .5, q + up * s * sep * .5], .0036, 'absDark', 7, **k)
        for e in (p, q):         # joint plates either side, with a knurled knob
            for s in (-1, 1):
                m = look(e + side * s * .0075, side * s, up)
                lathe('wlPlateS', [(0, .0025), (.0165, .0022), (.0180, 0), (.0165, -.001)], 'absDark', (0, 0, 0), 18, (-math.pi / 2, 0, 0), parent=m, **k)
            lathe('wlKnob', [(0, .017), (.0075, .0165), (.0085, .014), (.0085, .004), (.005, .002)], 'steel', (0, 0, 0), 12, (-math.pi / 2, 0, 0), parent=look(e + side * .008, side, up), tint='#55514d', **k)
        n = 60; L_ = (q - p).length; p0, p1 = .10, .46      # the spring
        tube('wlSpring', [p + d * (L_ * (p0 + (p1 - p0) * i / n)) + (side * math.cos(i * 1.257) + up * math.sin(i * 1.257)) * .0050 for i in range(n + 1)], .0009, 'steel', 4, **k)
        tube('wlHook', [p + up * sep * .5, p + d * L_ * p0], .0011, 'steel', 5, **k); tube('wlHook', [p + d * L_ * p1, p + d * L_ * .62, p + d * L_ * .64 - up * sep * .5], .0011, 'steel', 5, **k)
    arm(a, b, .020); arm(b, c, .020)
    ax = Vector((-.34, -.30, -.90)).normalized(); m = look(head, ax, Vector((0, 0, 1)))
    lathe('wlShade', [(.0165, -.052), (.0200, -.050), (.0215, -.030), (.0225, .000), (.0300, .016), (.0480, .052), (.0660, .094), (.0672, .098), (.0655, .0985), (.0465, .053), (.0285, .018), (.0205, .002), (0, .000)], 'absDark', (0, 0, 0), 36, (-math.pi / 2, 0, 0), parent=m, smooth=50, **k)
    lathe('wlBulb', [(0, .072), (.012, .070), (.0215, .060), (.0240, .048), (.0200, .032), (.0130, .018), (.0120, .002)], 'ceramicW', (0, 0, 0), 18, (-math.pi / 2, 0, 0), parent=m, **k)
    tube('wlNeck', [c, head - ax * .040], .0050, 'absDark', 8, **k)
    lathe('wlSwitch', [(0, .010), (.004, .0095), (.0048, .006), (.0040, 0)], 'steel', head - ax * .050, 10, tuple(ax.to_track_quat('-Z', 'Y').to_euler()), **k)
    y = 2.043
    tube('wlLead', curve([head - ax * .050, c + Vector((.020, .015, .020)), (c + b) / 2 + Vector((0, 0, -.034)), b + Vector((.012, -.006, -.012)), (a + b) / 2 + Vector((.026, 0, -.02)), a + Vector((.030, .010, -.05)), Vector((2.395, y, 1.10)), Vector((2.415, y, .95)), Vector((2.445, y, .70)), Vector((2.452, y, .45))], 54), .0024, 'black', 6, **k)


# ---------------------------------------------------------------- reading corner

def lamp(solid):
    """Slim black floor lamp between the door and the window, with a linen drum."""
    c = Vector((-2.23, -1.78, 0))
    lathe('flBase', [(0, .0165), (.0120, .0165), (.128, .0150), (.1345, .0128), (.1360, .0095), (.1360, .0025), (.1340, 0), (0, 0)], 'absDark', c, 56, bake='V')
    lathe('flCollar', [(.0062, .046), (.0100, .044), (.0112, .040), (.0112, .0190), (.0140, .0165)], 'absDark', c, 24, bake='V')
    tube('flStem', [(c.x, c.y, z) for z in (.016, .35, .70, 1.05, 1.352)], .0062, 'absDark', 12, bake='V')
    lathe('flSocket', [(.0062, 0), (.0120, .002), (.0150, .007), (.0150, .040), (.0135, .044), (0, .044)], 'absDark', c + Vector((0, 0, 1.334)), 20, bake='V')
    lathe('flBulb', [(0, 1.374), (.0135, 1.376), (.0140, 1.384), (.0215, 1.398), (.0300, 1.416), (.0290, 1.436), (.019, 1.454), (0, 1.461)], 'shade', c, 24, bake='N', live='bulbFloor')
    for s in (-1, 1):
        tube('flHarp', curve([(c.x + s * .014, c.y, 1.350), (c.x + s * .046, c.y, 1.385), (c.x + s * .056, c.y, 1.440), (c.x + s * .040, c.y, 1.520), (c.x, c.y, 1.566)], 16), .0017, 'steel', 7, bake='V')
    r0, r1, z0, z1 = .196, .178, 1.325, 1.580
    for k in range(3):
        a = k * 2.094 + .3
        tube('flArm', [(c.x, c.y, 1.568), (c.x + .06 * math.cos(a), c.y + .06 * math.sin(a), 1.568), (c.x + (r1 - .001) * math.cos(a), c.y + (r1 - .001) * math.sin(a), 1.577)], .0019, 'steel', 7, bake='V')
    lathe('flFinial', [(0, .016), (.0060, .015), (.0072, .010), (.0060, .003), (.0100, .0015), (.0100, 0)], 'absDark', c + Vector((0, 0, 1.567)), 18, bake='V')
    # The drum: linen on a stiff lining, with the lap where it was glued
    n = 60; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
    for j in range(8):
        t = j / 7; row = []
        for i in range(n):
            a = 2 * math.pi * i / n; rr = r0 + (r1 - r0) * t + (.0012 if i in (0, 1, 2) else 0) + .0008 * math.sin(a * 3 + 1); row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z0 + (z1 - z0) * t)))
        g.append(row)
    for j in range(7):
        for i in range(n):
            q = (i + 1) % n; f = bm.faces.new((g[j][i], g[j][q], g[j + 1][q], g[j + 1][i]))
            for lp, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (u / n * 6.28 * r0, v / 7 * (z1 - z0))
    bm.normal_update(); make('flShade', bm, 'shade', c, uv=None, recalc=False, bake='V', smooth=60, live='shade')
    for z_, r_ in ((z0 + .001, r0), (z1 - .001, r1)):
        tube('flTrim', [(r_ * math.cos(a), r_ * math.sin(a), z_) for a in [2 * math.pi * i / 44 for i in range(45)]], .0024, 'cloth', 5, c, caps=False, bake='V', tint='#2b2a2b')
    # Pull chain: beads, then a small drop
    p = c + Vector((.050, .060, 0)); n = 20; bm = bmesh.new()
    for i in range(n):
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.0021, matrix=T(p + Vector((0, 0, 1.392 - i * .0072))))
    make('flChain', bm, 'steel', bake='V', smooth=80)
    tube('flChainW', [(c.x + .013, c.y + .013, 1.378), (p.x, p.y, 1.392), (p.x, p.y, 1.245)], .0006, 'steel', 4, bake='V')
    lathe('flPull', [(0, .026), (.0036, .025), (.0040, .021), (.0040, .004), (.0030, 0), (0, 0)], 'timber', p + Vector((0, 0, 1.224)), 12, bake='V')
    # Flex along the skirting
    tube('flFlex', curve([(c.x - .02, c.y + .130, .010), (c.x - .06, c.y + .19, .0035), (c.x - .10, c.y + .30, .0035), (c.x - .165, c.y + .48, .0035), (c.x - .20, c.y + .62, .0035), (c.x - .215, c.y + .74, .0035)], 30), .0030, 'black', 7, bake='V')
    lib.floorLamp = c + Vector((0, 0, 1.43))
    solid('floorLamp', c.x - .14, c.x + .14, c.y - .14, c.y + .14, 0, 1.6)


def side_table(solid):
    """A slice of trunk on three bent rods, with a deck of cards, a book and a mug."""
    from room import P
    t, h = Vector((-1.98, -1.36, 0)), .50; q = P['stump']; r = random.Random(12)
    n = 48; rad = [.176 + .007 * math.sin(2 * math.pi * i / n * 2 + .7) + .005 * math.sin(2 * math.pi * i / n * 5 + 2) + r.uniform(-.0012, .0012) for i in range(n)]
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); prof = [(.86, -.062), (.965, -.062), (.995, -.056), (1.004, -.040), (1.0, -.018), (.994, -.005), (.975, 0), (.62, 0), (.28, 0)]; g = []
    for k, z in prof:
        g.append([bm.verts.new((rad[i] * k * math.cos(2 * math.pi * i / n), rad[i] * k * math.sin(2 * math.pi * i / n), h + z + (.0012 * noise.noise(Vector((i * .4, k * 9, 1))) if z < -.01 else 0))) for i in range(n)])
    mid = bm.verts.new((0, 0, h)); per = [2 * math.pi * i / n for i in range(n + 1)]
    pol = lambda k, i: (q[0] + (q[2] - q[0]) * (.5 + .49 * k * math.cos(per[i])), q[1] + (q[3] - q[1]) * (.5 + .49 * k * math.sin(per[i]))); pk = P['plank2']
    for j in range(len(prof) - 1):
        for i in range(n):
            m = (i + 1) % n; f = bm.faces.new((g[j][i], g[j][m], g[j + 1][m], g[j + 1][i])); side = 0 < j < 5
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (pk[0] + (pk[2] - pk[0]) * (.10 + .5 * a / n), pk[1] + (pk[3] - pk[1]) * (.5 + 3 * prof[b][1])) if side else pol(min(1, prof[b][0]), a)
    for i in range(n):
        f = bm.faces.new((g[-1][i], g[-1][(i + 1) % n], mid))
        for lp, uv in zip(f.loops, (pol(.28, i), pol(.28, i + 1), pol(0, 0))):
            lp[l].uv = uv
    f = bm.faces.new(g[0][::-1])
    for lp in f.loops:
        lp[l].uv = (q[0] + .001, q[1] + .001)
    bm.normal_update(); o = make('rtTop', bm, 'timber', t, uv=None, recalc=False, bake='V', smooth=40)
    dye(o, lambda co, n_: np.where((np.hypot(co[:, 0], co[:, 1]) > .160) & (co[:, 2] < h - .004), .62, 1.0)[:, None].repeat(3, 1))      # the darker skin under the bark
    for k in range(3):
        a = k * 2.094 + .5; d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0)); top = h - .064
        foot = d * .165; tube('rtLeg', [t + p for p in curve([d * .095 + s * .045 + Vector((0, 0, top)), d * .118 + s * .034 + Vector((0, 0, top * .60)), foot * .985 + s * .014 + Vector((0, 0, .030)), foot + Vector((0, 0, .0052)), foot * .985 - s * .014 + Vector((0, 0, .030)), d * .118 - s * .034 + Vector((0, 0, top * .60)), d * .095 - s * .045 + Vector((0, 0, top))], 26)], .0052, 'absDark', 8, bake='V')
        box('rtPlate', (.030, .118, .004), t + d * .095 + Vector((0, 0, top)), 'absDark', .001, 1, (0, 0, a), bake='V')
    solid('sideTable', t.x - .17, t.x + .17, t.y - .17, t.y + .17, 0, h)
    old_book(T(t + Vector((-.055, .050, h + .0004))) @ R(1.05), .024, .200, .138, '#2f5d7c', 21, 'spine6', ('#e8dab6', '#c8551f'))
    m = T(t + Vector((.075, -.045, h))) @ R(-.35)
    box('deck', (.0630, .0880, .0150), (0, 0, .0076), 'paper', .0008, 1, parent=m, bake='V', tint='#efe6d4')
    for i, a in enumerate((.95, .70, .42)):
        q = m @ T((-.030, -.030, .0004 + .0005 * i)) @ R(a) @ T((-.012, .085, 0)) @ R(-math.pi / 2, 'X')
        panel('fan', .063, .088, 'print2', (0, 0, 0), uv=P['cardBack'], parent=q, bake='V')
    panel('card', .063, .088, 'print2', (0, 0, 0), parent=m @ T((0, 0, .0156)) @ R(-math.pi / 2, 'X'), bake='N', live='card')
    # Thrown mug: finger rings under the glaze, bare clay foot
    c = t + Vector((.040, .105, h)); pr = [(0, .003), (.0275, .003), (.0285, .0005), (.0315, .0005), (.0330, .003), (.0352, .010)]
    for i in range(12):
        z = .014 + i * .0056; pr.append((.0368 + .0018 * math.sin(i / 11 * 2.4) + (.0005 if i % 2 else -.0002), z))
    pr += [(.0382, .0805), (.0390, .0830), (.0378, .0843), (.0358, .0828), (.0350, .076), (.0345, .030), (.028, .013), (0, .011)]
    o = lathe('mug2', pr, 'ceramicW', c, 44, bake='V'); dye(o, lambda co, n: mixc('#a5683f', '#e9efe6', np.clip((co[:, 2] - .013) / .004 + .5 * fuzz(co, 50, 3), 0, 1)) * (1 - .45 * np.exp(-((co[:, 2] - .0835) / .0022) ** 2) - .10 * np.clip(fuzz(co, 130, 7) * 3, 0, 1))[:, None])
    lathe('mug2Tea', [(0, .064), (.0346, .064)], 'coffee', c, 28, bake='V')
    tube('mug2H', curve([(.0355, 0, .070), (.050, 0, .0735), (.0605, 0, .062), (.0595, 0, .043), (.050, 0, .028), (.0360, 0, .022)], 22), lambda q: .0056 - .0016 * math.sin(math.pi * q), 'ceramicW', 10, c, (0, 0, 2.2), bake='V', tint='#e9efe6')


def weave(name, prof, mat, c, stakes, tone, seed=0, lift=.0034, **k):
    """Wicker: weavers pass over and under upright stakes, each row the other way from the last. prof is (radius, height) once a row."""
    seg = stakes * 2; r = random.Random(seed); m = len(prof); bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g, T_ = [], []
    for j in range(m):
        a, b = prof[max(0, j - 1)], prof[min(m - 1, j + 1)]; tx, tz = b[0] - a[0], b[1] - a[1]; q = math.hypot(tx, tz) or 1; nx, nz = tz / q, -tx / q
        hx, hz = (b[0] - a[0]) / 2 * .5, (b[1] - a[1]) / 2 * .5
        for sub, up in ((-.96, 0), (0, 1), (.96, 0)) if j else ((0, 1), (.96, 0)):
            row, tr = [], []
            for i in range(seg):
                th = 2 * math.pi * i / seg; o = lift * (.5 + .5 * math.cos(math.pi * i + math.pi * j)) if up else -.0010
                o = (o if up else lift * .12) + (.0008 if up else -.0012); rr = prof[j][0] + hx * sub + nx * o; zz = prof[j][1] + hz * sub + nz * o
                row.append(bm.verts.new((rr * math.cos(th), rr * math.sin(th), zz + .0006 * math.sin(th * 3 + j)))); tr.append((1.0 if up else .52) * (.80 + .20 * ((i + j) % 2 == 0)))
            g.append(row); T_.append((tr, r.uniform(.84, 1.05)))
    tn = []
    for j in range(len(g) - 1):
        for i in range(seg):
            q = (i + 1) % seg; f = bm.faces.new((g[j][i], g[j][q], g[j + 1][q], g[j + 1][i]))
            for lp, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (u * .012, v * .003); tn.append(T_[v][0][u % seg] * T_[v][1])
    bm.normal_update()
    o = make(name, bm, mat, c, uv=None, recalc=False, bake='V', smooth=75, **k)
    base = np.array(lin(tone)); C = np.ones((len(tn), 4), np.float32); C[:, :3] = np.clip(np.array(tn)[:, None] * base, 0, 1); o.data.color_attributes['col'].data.foreach_set('color', C.ravel())
    return o


def braid(name, R0, z, c, mat, tint, th=.0062, n=33, **k):
    """A plaited rim: three strands crossing in turn."""
    for s in range(3):
        pts = []
        for i in range(n * 2 + 1):
            a = 2 * math.pi * i / (n * 2); p = n / 3 * a * 1.0 + s * 2.094
            pts.append(((R0 + .0046 * math.sin(p)) * math.cos(a), (R0 + .0046 * math.sin(p)) * math.sin(a), z + .0034 * math.sin(2 * p)))
        tube(name, pts, th * .62, mat, 5, c, caps=False, bake='V', tint=tint, **k)


def yarn(c, r, tint, seed):
    q = random.Random(seed); c = Vector(c)
    blob('yarn', c, (r * .95,) * 3, 'cloth', seg=16, rings=10, lump=0, tint=tint)
    for i in range(7):
        ax = Vector((q.gauss(0, 1), q.gauss(0, 1), q.gauss(0, 1))).normalized(); u = ax.orthogonal().normalized(); v = ax.cross(u); off = q.uniform(-.55, .55)
        rr = math.sqrt(1 - off * off) * r
        for w in (0,):
            tube('yarnWrap', [c + ax * off * r + (u * math.cos(a) + v * math.sin(a)) * rr * 1.0 for a in [2 * math.pi * k / 16 for k in range(17)]], .0036, 'cloth', 4, bake='V', tint=tint, caps=False)


def basket(solid):
    """Lidded wicker basket for wool. The lid lifts; there is a half-finished ball or two inside."""
    c = Vector((-2.02, -.545, 0)); STRAW = '#a47c4e'
    pr = [(.128 + .034 * math.sin(math.pi * min(1, (j / 23) * .86 + .06)), .012 + j * .0108) for j in range(24)]
    weave('basket', pr, 'cloth', c, 28, STRAW, 2)
    bm = bmesh.new(); g = [[bm.verts.new(((q[0] - .005) * math.cos(a), (q[0] - .005) * math.sin(a), q[1])) for a in [2 * math.pi * i / 36 for i in range(36)]] for q in pr[::3] + pr[-1:]]
    for j in range(len(g) - 1):
        for i in range(36):
            bm.faces.new((g[j + 1][i], g[j + 1][(i + 1) % 36], g[j][(i + 1) % 36], g[j][i]))
    bm.faces.new(g[0]); bm.normal_update()
    make('basketIn', bm, 'cotton', c, recalc=False, bake='V', smooth=70, tint='#e6d8bc')
    braid('basketRim', pr[-1][0], pr[-1][1] + .006, c, 'cloth', STRAW); braid('basketFoot', pr[0][0] + .002, .0072, c, 'cloth', '#7d5a36')
    z = pr[-1][1]
    for a, tone in ((.6, '#d2561e'), (2.7, '#4b484a'), (4.6, '#d9cbb4')):
        yarn(c + Vector((.066 * math.cos(a), .066 * math.sin(a), z - .090)), .055, tone, int(a * 10))
    for s in (0, 1):
        tube('needle', [c + Vector((-.095 + .02 * s, .02 - .05 * s, z - .13)), c + Vector((.09, -.03 + .07 * s, z - .022))], .0022, 'oak', 7, bake='V'); lathe('needleEnd', [(0, .005), (.004, .004), (.005, 0), (0, -.004)], 'red', c + Vector((.09, -.03 + .07 * s, z - .022)), 12, bake='V')
    # Lid: woven the same way from the middle out
    z += .0125; lr = pr[-1][0] + .006; n = 13
    lid = [(lr - (lr - .012) * j / n, .024 * (1 - (1 - j / n) ** 2.2) * 1.0 + .002) for j in range(n + 1)]
    L = dict(live='mvBasketLid'); lc = c + Vector((0, 0, z))
    weave('basketLid', lid, 'cloth', lc, 24, STRAW, 9, lift=.0028, **L)
    braid('basketLidRim', lr + .001, .0028, lc, 'cloth', '#b98a50', **L)
    bm = bmesh.new(); a = [bm.verts.new((lr * .99 * math.cos(q), lr * .99 * math.sin(q), .001)) for q in [2 * math.pi * i / 36 for i in range(36)]]; b = bm.verts.new((0, 0, .018))
    for i in range(36):
        bm.faces.new((a[(i + 1) % 36], a[i], b))
    bm.normal_update(); make('basketLidIn', bm, 'cloth', lc, recalc=False, bake='V', smooth=80, tint='#a67c48', **L)
    tube('basketLoop', curve([(-.020, 0, .022), (-.017, 0, .044), (0, 0, .054), (.017, 0, .044), (.020, 0, .022)], 16), .0052, 'cloth', 8, lc, bake='V', tint='#2b2a2b', **L)
    pivot('mvBasketLid', lc)
    solid('basket', c.x - .16, c.x + .16, c.y - .16, c.y + .16, 0, z + .04)


def floor_cushion(solid):
    """A big cream floor cushion at the rug's near corner: two sides tied together at four points, blown up by the cloth solver."""
    from bed_sim import NS, TUFT
    B = np.load(HERE_ + '/bedding.npz'); c = Vector((-1.27, -.80, 0)); M = T(c + Vector((0, 0, .0215))) @ R(.34)
    V, F, S, U = B['seat_v'].astype(float), B['seat_f'], B['seat_s'], B['seat_u'].astype(float); V = V.copy(); V[:, 2] -= V[:, 2].min() - .001
    n = vnormal(V, F); fn = n[F].mean(1); on = fn[:, 2] > -.62; ij = np.round(U / U.max() * NS); near = np.min([np.hypot(ij[..., 0] - a, ij[..., 1] - b) for a in TUFT for b in TUFT], 0)
    sh = np.interp(near, [0, 1, 3], [.62, .86, 1.0])[..., None].repeat(3, -1)
    W = np.array(M); V2 = V @ W[:3, :3].T + W[:3, 3]
    cloth('floorCushion', V2, F[on], U[on] * 1.5, 'cloth', tint=CREAM, col=sh[on])
    at = {(int(a), int(b)): k for f, u in zip(F[S == 0], ij[S == 0]) for k, (a, b) in zip(f, u)}; m = NS
    ring = [(i, 0) for i in range(m)] + [(m, j) for j in range(m)] + [(i, m) for i in range(m, 0, -1)] + [(0, j) for j in range(m, -1, -1)]
    tube('floorCushionPipe', V2[[at[q] for q in ring]], .0048, 'cloth', 6, bake='V', tint='#a9977b', caps=False)
    for a in TUFT:
        for b in TUFT:
            p = Vector(V[at[a, b]]); top = V[[k for q, k in at.items() if math.hypot(q[0] - a, q[1] - b) < 1.6], 2].max()
            lathe('tuftBtn', [(0, .0060), (.0070, .0050), (.0105, .0016), (.0110, -.002)], 'cloth', (p.x, p.y, top - .001), 14, parent=M, bake='V', tint='#c8551f')
    # A paperback left open, face down, to keep the page
    q = M @ T((-.055, .02, float(np.percentile(V[np.hypot(V[:, 0] + .055, V[:, 1] - .02) < .13][:, 2], 93)))) @ R(.5); n = 7; hh, dd = .180, .112
    for name, off, half, tint in (('paperCover', .0, 0, '#c8551f'), ('paperLeaves', -.0024, .0045, '#e9dcbd')):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
        for i in range(-n, n + 1):
            t = i / n; x = (dd - half) * t; z = .030 * (1 - abs(t) ** 1.25) + .0035 * math.sin(abs(t) * math.pi) + .0065 + off
            g.append([bm.verts.new((x, y * (hh / 2 - half), z + (.004 * abs(t) ** 3 if y > 0 and t > 0 else 0))) for y in (-1, 0, 1)])
        lay = [g] if not half else [g, [[bm.verts.new(v.co + Vector((0, 0, -.0070 * abs(i - n) / n - .0004))) for v in row] for i, row in enumerate(g)]]
        for k, a in enumerate(lay):
            for i in range(2 * n):
                for j in range(2):
                    f = bm.faces.new((a[i][j], a[i + 1][j], a[i + 1][j + 1], a[i][j + 1]) if not k else (a[i][j + 1], a[i + 1][j + 1], a[i + 1][j], a[i][j]))
        if half:
            for i in range(2 * n):
                for j in (0, 2):
                    bm.faces.new((lay[0][i][j], lay[0][i + 1][j], lay[1][i + 1][j], lay[1][i][j]))
            for i in (0, 2 * n):
                for j in range(2):
                    bm.faces.new((lay[0][i][j], lay[0][i][j + 1], lay[1][i][j + 1], lay[1][i][j]))
        for f in bm.faces:
            for lp in f.loops:
                lp[l].uv = (lp.vert.co.x, lp.vert.co.y)
        bm.normal_update(); make(name, bm, 'paper', parent=q, uv=None, recalc=bool(half), bake='V', smooth=50, tint=tint)
    for sx, w_, d_ in ((-.056, .060, .034), (-.056, .036, .004)):
        box('paperMark', (w_, d_, .0004), (sx, .030 if d_ > .01 else -.020, .0305), 'paper', 0, 1, (0, -.235, 0), parent=q, bake='V', tint='#e9dfcf')
    solid('floorCushion', c.x - .38, c.x + .38, c.y - .38, c.y + .38, 0, .17)


# ---------------------------------------------------------------- soft toy

def bear(M):
    """An old bear with a darned side and one ear from another coat, in a hand-knitted scarf. Sits facing local -y; its seat is the origin."""
    FUR, PALE, k = '#a98f6c', '#e3d4b8', dict(live='mvTeddy')
    parts = []
    def fur(name, c, r, tint=FUR, **q):
        o = blob(name, c, r, 'rug', M, tint=tint, **{**k, **q}); parts.append((o, tint)); return o
    fur('bearBody', (0, .004, .080), (.063, .054, .083), seg=24, rings=16, lump=.05, seed=1, shape=lambda p: (p.x * (1.08 - .16 * p.z), p.y * (1.05 - .18 * p.z), p.z))
    fur('bearHead', (0, -.004, .200), (.062, .056, .054), seg=24, rings=15, lump=.035, seed=2, shape=lambda p: (p.x * (1 - .06 * p.z), p.y, p.z))
    fur('bearMuz', (0, -.050, .188), (.0275, .021, .0210), PALE, seg=16, rings=10, lump=.02, seed=3)
    for s in (-1, 1):
        fur('bearEar', (s * .0465, .004, .2425), (.0215, .0100, .0205), FUR if s < 0 else '#4b484a', rot=(0, s * .45, 0), seg=16, rings=9, seed=4, shape=lambda p: (p.x, p.y + .5 * (p.x ** 2 + p.z ** 2) * -1 + .4, p.z))
        fur('bearEarIn', (s * .0470, -.0035, .2420), (.0135, .0040, .0125), PALE, rot=(0, s * .45, 0), seg=12, rings=7, seed=5)
        fur('bearArm', (s * .0690, -.020, .108), (.0205, .0215, .0480), rot=((.55, s * -.50, 0)) if s < 0 else (.75, -.42, 0), seg=14, rings=12, lump=.05, seed=6 + s, shape=lambda p: (p.x * (1.02 - .12 * p.z), p.y * (1.02 - .12 * p.z), p.z))
        fur('bearLeg', (s * .0500, -.070, .0280), (.0270, .0600, .0265), rot=(0, 0, s * .30), seg=16, rings=12, lump=.05, seed=9 + s, shape=lambda p: (p.x * (1 - .10 * p.y), p.y, p.z * (1 - .16 * p.y) + .02))
        q = M @ T((s * .0675, -.1275, .0300)) @ R(s * .30) @ R(math.pi / 2 - .10, 'X')
        lathe('bearSole', [(0, .0042), (.013, .0038), (.0205, .0018), (.0235, -.0030)], 'cotton', (0, 0, 0), 20, parent=q, bake='V', tint='#e2c79b', smooth=80, **k)
        eye = M @ T((s * .0235, -.0530, .2095)) @ R(math.pi / 2 + .12, 'X') @ R(s * .38, 'Y')
        lathe('bearEye', [(0, .0042), (.0028, .0037), (.0048, .0022), (.0054, .0006), (.0050, -.0010)], 'gloss', (0, 0, 0), 14, parent=eye, bake='V', tint='#15100c', **k)
        lathe('bearGlint', [(0, .0007), (.0010, .0004), (.0012, 0)], 'gloss', (-.0016, .0018, .0033), 8, parent=eye, bake='V', **k)
    blob('bearNose', (0, -.0702, .1965), (.0088, .0048, .0062), 'cloth', M, seg=14, rings=8, lump=0, tint='#2a1a12', shape=lambda p: (p.x * (1 + .35 * p.z), p.y, p.z), **k)
    for pts in ([(0, -.0715, .1905), (0, -.0712, .1800)], [(-.0125, -.0655, .1775), (-.0065, -.0698, .1758), (0, -.0712, .1800)], [(.0125, -.0655, .1775), (.0065, -.0698, .1758), (0, -.0712, .1800)]):
        tube('bearMouth', pts, .0010, 'cloth', 5, parent=M, bake='V', tint='#2a1a12', **k)
    # Seams where the two halves of head and body were sewn, and a darn on the tummy
    front = lambda z: -.0500 * math.sqrt(max(0, 1 - ((z - .080) / .083) ** 2)) * (1.05 - .18 * (z - .08) / .083)
    P_ = [(0, front(z) - .0002, z) for z in np.linspace(.020, .140, 16)]; mt = np.array(M)
    seam('bearSeam', (np.c_[np.array(P_), np.ones(16)] @ mt.T)[:, :3], np.tile(mt[:3, :3] @ np.array([0, -1, 0]), (16, 1)), '#6b4526', every=.0070, long=.0042, wide=.0012, up=.0016, **k)
    q = M @ T((.030, front(.066) + .0050, .066)) @ R(.62) @ R(.25, 'Y')
    box('bearPatch', (.030, .0024, .030), (0, 0, 0), 'cloth', .0010, 2, parent=q, bake='V', tint='#d2561e', **k)
    for i in range(4):
        for s in (-1, 1):
            box('bearDarn', (.0009, .0008, .0052), (s * .0150, -.0016, -.0105 + i * .007), 'cloth', 0, 1, (0, 1.57 + s * .2, 0), parent=q, bake='V', tint='#f1dfb8', **k); box('bearDarn', (.0009, .0008, .0052), (-.0105 + i * .007, -.0016, s * .0150), 'cloth', 0, 1, (0, s * .2, 0), parent=q, bake='V', tint='#f1dfb8', **k)
    # Scarf, knitted, knotted at one side
    n, m = 40, 8; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
    for i in range(n):
        a = 2 * math.pi * i / n; w = 1 + .10 * math.sin(a * 5 + 1)
        g.append([bm.verts.new(((.0400 + .0125 * w * math.cos(b)) * math.cos(a) * 1.06, (.0400 + .0125 * w * math.cos(b)) * math.sin(a), .1500 + .0125 * math.sin(b) - .006 * math.cos(a - 4.4))) for b in [2 * math.pi * j / m for j in range(m)]])
    for i in range(n):
        for j in range(m):
            f = bm.faces.new((g[i][j], g[(i + 1) % n][j], g[(i + 1) % n][(j + 1) % m], g[i][(j + 1) % m]))
            for lp, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (v * .012, u * .008)
    bm.normal_update(); make('bearScarf', bm, 'knitWarm', parent=M, uv=None, bake='V', smooth=80, tint='#ff9a5c', **k)
    blob('bearKnot', (-.022, -.0470, .1420), (.0120, .0095, .0125), 'knitWarm', M, seg=12, rings=8, lump=.1, **k)
    for s, ln, dx in ((0, .060, -.004), (1, .046, .012)):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); pts = [((-.022 + dx * t * 1.4), -.0500 - .0085 * math.sin(math.pi * min(1, t * 1.1)) - s * .003 - .004 * t, .1400 - ln * t) for t in [i / 7 for i in range(8)]]
        rr = [[bm.verts.new((p[0] + sx * (.0085 + .003 * i / 7), p[1] + sy * .0022 + .0016 * abs(sx), p[2])) for sx, sy in ((-1, -1), (0, -1.25), (1, -1), (1, 1), (0, 1), (-1, 1))] for i, p in enumerate(pts)]
        for i in range(7):
            for j in range(6):
                f = bm.faces.new((rr[i][j], rr[i][(j + 1) % 6], rr[i + 1][(j + 1) % 6], rr[i + 1][j]))
                for lp, (u, v) in zip(f.loops, ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))):
                    lp[l].uv = (u * .010, v * ln / 7)
        bm.faces.new(rr[-1]); bm.normal_update(); make('bearTail', bm, 'knitWarm', parent=M, uv=None, bake='V', smooth=60, **k)
        for i in range(5):
            p = Vector((pts[-1][0] + (i - 2) * .0046, pts[-1][1], pts[-1][2])); tube('bearFringe', [p, p + Vector((0, -.001, -.010))], .0012, 'knitWarm', 4, parent=M, bake='V', **k)
    # Nap: short tufts that break up the outline
    r = random.Random(5); V, F, C, Nn = [], [], [], []
    for o, tint in parts:
        me = o.data; W_ = o.matrix_world; N_ = W_.to_3x3(); base = np.array(lin(tint)); ar = sum(p.area for p in me.polygons)
        for p in me.polygons:
            cnt = p.area * 25000; cnt = int(cnt) + (r.random() < cnt % 1)
            for _ in range(cnt):
                vs = [me.vertices[i].co for i in p.vertices]; a, b = r.random(), r.random(); q = vs[0].lerp(vs[1], a).lerp((vs[3] if len(vs) > 3 else vs[2]).lerp(vs[2], a), b); n_ = p.normal
                # Combed down and out, lying close, so each tuft shows its outer side
                d = Vector((r.gauss(0, .55), r.gauss(0, .55), r.gauss(-.45, .55))); d = (d - n_ * d.dot(n_)).normalized(); t = d.cross(n_); d = (d + n_ * r.uniform(.25, .75)).normalized(); ln = r.uniform(.0030, .0056)
                b0 = len(V); V += [W_ @ (q - t * .0011 - n_ * .0006), W_ @ (q + t * .0011 - n_ * .0006), W_ @ (q + d * ln)]; F.append((b0, b0 + 1, b0 + 2)); C += [base * r.uniform(.84, .96)] * 2 + [base * r.uniform(1.0, 1.3)]; Nn += [(N_ @ n_).normalized()] * 3
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in V]; l = bm.loops.layers.uv.new('uv0')
    for f in F:
        bm.faces.new([vs[i] for i in f])
    bm.normal_update(); o = make('bearNap', bm, 'rug', uv=None, recalc=False, bake='V', **k)
    c = np.ones((len(C), 4), np.float32); c[:, :3] = np.clip(np.array(C), 0, 1); o.data.color_attributes['col'].data.foreach_set('color', c.ravel())
    o.data.normals_split_custom_set(Nn)     # hairs take the light of the skin they grow from
    pivot('mvTeddy', M.translation)


def build(solid):
    # The bear sits on whatever the bedding came to under it, leaning as the ground there leans
    B = np.load(HERE_ + '/bedding.npz'); c = np.array([2.19, 1.09]); v = np.concatenate([B['dark_v'], B['cream_v'], B['throw_v']]).astype(float); v = v[np.hypot(*(v[:, :2] - c).T) < .10]
    g = np.floor((v[:, :2] - c) / .025).astype(int); up = v[[max(np.flatnonzero((g == q).all(1)), key=lambda i: v[i, 2]) for q in np.unique(g, axis=0)]]      # the top of it, a point for each finger's width
    A = np.c_[up[:, :2] - c, np.ones(len(up))]; k = np.linalg.lstsq(A, up[:, 2], rcond=None)[0]; z = k[2] + np.percentile(up[:, 2] - A @ k, 60); tilt = Vector((0, 0, 1)).rotation_difference(Vector((-k[0], -k[1], 1)).normalized()).to_matrix().to_4x4()
    bear(T((*c, float(z))) @ tilt @ R(-.55) @ R(-.12, 'X'))
    wall_lamp()
