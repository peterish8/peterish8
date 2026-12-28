"""The bed and everything soft or growing near it: bedding, bedside things, plants, pouf, lantern, soft toy, basket.

Bedding comes from bedding.npz, which bed_sim.py makes with Blender's cloth solver.
"""
import bpy, bmesh, math, random, os
import numpy as np
from mathutils import Vector, Matrix, Euler, noise
from lib import *
import lib

W, D, H = 5.0, 4.2, 2.65
X0, X1, YH, YF, MZ = 1.24, 2.34, 2.06, .06, .50     # bed: sides, head, foot, top of the mattress. bed_sim.py uses the same
T = Matrix.Translation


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

def bed(solid):
    cx, w = (X0 + X1) / 2, X1 - X0
    r = random.Random(7)
    def board(name, y, hs, hm, mirror):
        top = lambda x: hs + (hm - hs) * (math.cos(math.pi * max(-1, min(1, x / (w / 2)))) * .5 + .5)
        n = 8; a, b = -w / 2 + .029, w / 2 - .029; pw = (b - a) / n
        # Boards standing in a frame. Each is its own plank, so grain and tone change at every joint
        for i in range(n):
            x = a + (i + .5) * pw; bm = cube(pw - .0008, .020, 1, .0022, 1, (0, 0, .5))
            for v in bm.verts:
                z1 = top(x + v.co.x) - .016
                v.co.z = .235 + v.co.z * (z1 - .235)
            q = r.uniform(.90, 1.0)
            make(name + 'Plank', bm, 'honey', (cx + x, y + r.uniform(-.0006, .0006), 0), grain='z', tint=(q, q * r.uniform(.96, 1), q * r.uniform(.93, 1)))
        box(name + 'Low', (w - .058, .034, .082), (cx, y, .205), 'honey', .005, 2)
        # The curved top rail: a moulded section bent to the arch
        pr = [(-.017, -.030), (.017, -.030), (.020, -.026), (.020, -.004), (.024, .002), (.024, .012), (.017, .020), (.006, .024), (-.006, .024), (-.017, .020), (-.024, .012), (-.024, .002), (-.020, -.004), (-.020, -.026)]
        sweep(name + 'Cap', pr, [(cx + x, y, top(x)) for x in [(-w / 2 + .03) + (w - .06) * i / 44 for i in range(45)]], 'honey', smooth=32)
        for s in (-1, 1):
            px = cx + s * w / 2
            box(name + 'Post', (.062, .062, hs + .006), (px, y, .012 + (hs + .006) / 2), 'honey', .006, 3, grain='z')
            lathe(name + 'Foot', [(0, 0), (.022, 0), (.026, .004), (.028, .014)], 'absDark', (px, y, 0), 20, bake='V')
            lathe(name + 'Ball', [(.0305, 0), (.034, .003), (.034, .009), (.026, .013), (.019, .018), (.017, .026), (.021, .031), (.024, .034), (.021, .037), (.0195, .040), (.030, .050), (.0355, .064), (.0350, .078), (.028, .092), (.014, .101), (0, .103)], 'honey', (px, y, hs + .016), 30, bake='V')
            # Bed bolts, under little brass covers
            for z_, d in ((.30, .0),):
                lathe('boltCover', [(0, .0052), (.006, .005), (.0125, .0032), (.0140, .0008), (.0140, 0)], 'brass', (px + s * .031, y, z_), 20, (0, s * math.pi / 2, 0), bake='V')
                lathe('boltCover', [(0, .0052), (.006, .005), (.0125, .0032), (.0140, .0008), (.0140, 0)], 'brass', (px, y - mirror * .031, z_), 20, (mirror * math.pi / 2, 0, 0), bake='V')
    board('head', YH - .015, .84, 1.06, 1)
    board('footB', YF, .50, .62, 1)
    L = YH - YF; cy = (YH + YF) / 2
    for s in (-1, 1):
        box('sideRail', (.026, L - .078, .150), (cx + s * (w / 2 - .003), cy - .007, .300), 'honey', .004, 2, grain='y')
        box('railLedge', (.022, L - .10, .024), (cx + s * (w / 2 - .028), cy, .248), 'honey', .002, 1, grain='y')
        for y in (YF + .0315, YH - .0465):
            box('railGap', (.0275, .0016, .152), (cx + s * (w / 2 - .003), y, .300), 'black', 0, 1, bake='V')
    for i in range(9):
        box('slat', (w - .09, .068, .016), (cx, YF + .16 + i * .21, .268), 'oak', .002, 1)
    # Mattress in a fitted sheet: tight over the top, drawn into small gathers at the corners
    mw, ml = w - .07, L - .09
    bm = cube(mw, ml, .20, .045, 5, (0, 0, .39))
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=15, use_grid_fill=True)
    for v in bm.verts:
        p = v.co; u, q = abs(p.x) / (mw / 2), abs(p.y) / (ml / 2)
        e = max(0, u - .55) / .45 * max(0, q - .72) / .28
        p.z += (p.z > .47) * (.0030 * math.sin(p.x * 31 + 2 * math.sin(p.y * 6)) * (.35 + e) + .004 * math.sin(p.x * 5) * math.sin(p.y * 3.1))
        if p.z < .47:
            p.x += math.copysign(.0035, p.x) * math.sin(p.y * 46 + p.z * 9) * (u > .97) * (.3 + max(0, q - .7) * 3)
    make('mattress', bm, 'cotton', (cx, cy, 0), uv='box')
    solid('bed', X0 - .03, X1 + .1, YF - .03, YH + .04, 0, .60)
    solid('bedHead', X0 - .03, X1 + .1, YH - .06, YH + .04, 0, 1.1)


def bedding():
    B = np.load(os.path.dirname(os.path.abspath(__file__)) + '/bedding.npz'); B = {k: B[k].astype(float if B[k].dtype.kind == 'f' else int) for k in B.files}
    from room import P
    u0, v0, u1, v1 = P['duvet']; k = (u1 - u0) / 1.78
    CREAM, WHITE_ = '#f6efe2', '#fbf6ec'

    # Duvet: printed face, plain back where the back can be seen, a piped edge and a dimple of shade along the quilting
    V, F, S, U = B['duvet_v'], B['duvet_f'], B['duvet_s'], B['duvet_u']
    nx = round(U[..., 0].max() / (U[0, 1, 0] - U[0, 0, 0])); ny = len(F) // 2 // nx
    ij = np.round(U / np.array([U[..., 0].max() / nx, U[..., 1].max() / ny])).astype(int)
    from bed_sim import TIES
    near = np.min([np.hypot(ij[..., 0] - a, ij[..., 1] - b) for a, b in TIES], 0)       # a little shade in each tied-down dimple
    shade = np.where(near < .5, .60, np.where(near < 1.6, .82, .94))[..., None].repeat(3, -1)
    f = S == 0
    # The print is mirrored left to right, because the sheet was laid from the right-hand side
    cloth('duvet', V, F[f][:, ::-1], np.stack([u0 + (1.62 - U[f][..., 0]) * k, v0 + U[f][..., 1] * k], -1)[:, ::-1], 'printCloth', col=shade[f][:, ::-1])
    # Behind it the plain side, following the front at the thickness of the filling and closing on the seam
    F1 = F[f][:, ::-1]; n = vnormal(V, F1); top = (nx + 1) * (ny + 1); J, I = np.divmod(np.arange(top), nx + 1)
    deep = np.minimum(np.minimum(I, nx - I), np.minimum(J, ny - J)); V1 = V[:top] - n[:top] * (.030 * np.sqrt(np.clip(deep / 5, 0, 1)))[:, None]
    c, d_ = V[F1].mean(1), deep[F1].min(1)
    b = (c[:, 0] < X0 + .02) | (d_ < 4) & (c[:, 1] > YF + .10)
    cloth('duvetBack', V1, F1[b][:, ::-1], U[f][b] * 1.7, 'cotton', tint='#dfe3d8')
    at = lambda i, j: V[j * (nx + 1) + i]
    edge = [at(i, 0) for i in range(6, nx)] + [at(nx, j) for j in range(ny)] + [at(i, ny) for i in range(nx, 20, -1)]
    tube('duvetPipe', edge, .0042, 'cloth', 5, bake='V', tint='#2f7d80')

    # Flat sheet: its foot corner has come untucked, its top is folded back over the duvet
    V, F, U = B['under_v'], B['under_f'], B['under_u']
    keep = V[F].mean(1)[:, 0] < X0 + .06
    V2, F2, U2, _ = two_sided(V, F[keep][:, ::-1], U[keep][:, ::-1] * 1.9, .0016, np.ones(keep.sum(), bool))
    cloth('sheetLoose', V2, F2, U2, 'cotton', tint=WHITE_)
    V, F, U = B['turn_v'], B['turn_f'], B['turn_u']
    nx = round(U[..., 0].max() / (U[0, 1, 0] - U[0, 0, 0])); ny = len(F) // nx
    G = V.reshape(ny + 1, nx + 1, 3)
    row = np.arange(len(F)) // nx
    vis = (row > ny * .08) & ~((row < ny * .26) & (V[F].mean(1)[:, 0] < X0 + .12))      # the tucked end stays out of sight
    # Which way the visible side faces: up, on the part that lies on the duvet
    n = vnormal(V, F); mid = n.reshape(ny + 1, nx + 1, 3)[ny * 3 // 4, nx // 4:nx * 3 // 4, 2].mean(); fl = mid < 0
    F, U = F[vis], U[vis]; row = row[vis]
    if fl:
        F, U = F[:, ::-1], U[:, ::-1]
    V = V + vnormal(V, F) * .0045        # clear of the duvet under it
    G = V.reshape(ny + 1, nx + 1, 3)
    lay = V[F].mean(1)
    V2, F2, U2, m = two_sided(V, F, U * 1.9, .0022, (lay[:, 0] < X0 + .10) | (row > ny - 4))
    stripe = np.ones((len(F2), 3))
    for a, b_ in ((ny - 8, ny - 7), (ny - 6, ny - 5)):
        stripe[:len(F)][(row >= a) & (row < b_)] = np.array(lin('#4f8f8d'))
    cloth('sheetTurn', V2, F2, U2, 'cotton', tint=WHITE_, col=stripe)
    N = vnormal(V, F).reshape(ny + 1, nx + 1, 3)
    seam('sheetHem', G[ny - 3, 15:], N[ny - 3, 15:], '#c9bda6')

    # Pillows: the case is sewn along one edge and hemmed at its open end
    for q in (0, 1):
        V, F, U = B[f'pillow{q}_v'], B[f'pillow{q}_f'], B[f'pillow{q}_u']
        n = vnormal(V, F); seen = n[F].mean(1)[:, 2] > -.55       # what lies on the mattress is left out
        cloth('pillow', V, F[seen], U[seen] * 2.0, 'cotton', tint=(WHITE_, CREAM)[q])
        nx, ny = 46, 36; at = lambda i, j: V[j * (nx + 1) + i]
        ring = [at(i, 0) for i in range(nx)] + [at(nx, j) for j in range(ny)] + [at(i, ny) for i in range(nx, 0, -1)] + [at(0, j) for j in range(ny, -1, -1)]
        tube('pillowSeam', ring, .0020, 'cotton', 5, bake='V', tint='#e2d6bf', caps=False)
        N = vnormal(V, F); i = (4, nx - 4)[q]
        P_ = [j * (nx + 1) + i for j in range(1, ny)]
        seam('pillowHem', V[P_], N[P_], '#b9ab90')
    V, F, U = B['cushion_v'], B['cushion_f'], B['cushion_u']
    base = Vector((*V[:, :2].mean(0), V[:, 2].min()))
    cloth('cushion', V, F, U * .95, 'knitWarm', live='mvPillow')
    n_ = 32; at = lambda i, j: V[j * (n_ + 1) + i]
    ring = [at(i, 0) for i in range(n_)] + [at(n_, j) for j in range(n_)] + [at(i, n_) for i in range(n_, 0, -1)] + [at(0, j) for j in range(n_, -1, -1)]
    tube('cushionPipe', ring, .0040, 'cloth', 6, bake='V', tint='#e0a448', caps=False, live='mvPillow')
    pivot('mvPillow', base)
    lib.cushionAt = base

    if 'throw_v' in B:
        throw(B)


def throw(B):
    """Chunky wool: cables run the length of it, and stitches show along its bound edge."""
    V, F, U = B['throw_v'], B['throw_f'], B['throw_u']
    w, h = U[..., 0].max(), U[..., 1].max(); nx = round(w / (U[0, 1, 0] - U[0, 0, 0])); ny = len(F) // nx
    G = resample(V.reshape(ny + 1, nx + 1, 3), 76, 140); nx, ny = 140, 76
    F, U = quads(nx, ny), quad_uv(nx, ny, w, h)
    if vnormal(G.reshape(-1, 3), F)[:, 2].mean() < 0:
        F, U = F[:, ::-1], U[:, ::-1]
    N = vnormal(G.reshape(-1, 3), F).reshape(G.shape)
    y, x = np.mgrid[0:ny + 1, 0:nx + 1]; s, t = x / nx * w, y / ny * h
    rel = .0022 * np.cos(2 * math.pi * t / (h / 14))
    for c in (h * .19, h * .5, h * .81):
        d = t - c; p = .017 * np.sin(2 * math.pi * s / .15); q = .017 * np.sin(2 * math.pi * s / .15 + math.pi)
        near = np.abs(d) < .050
        a, b = np.exp(-((d - p) / .0125) ** 2) * (1 + .35 * np.cos(2 * math.pi * s / .15)), np.exp(-((d - q) / .0125) ** 2) * (1 - .35 * np.cos(2 * math.pi * s / .15))
        rel = np.where(near, .0165 * np.maximum(a, b) - .0040 * np.exp(-((np.abs(d) - .042) / .007) ** 2), rel)
    e = np.minimum(np.minimum(x, nx - x) / 3, np.minimum(y, ny - y) / 3).clip(0, 1); rel = rel * e
    G = G + N * (rel + .003)[..., None]
    V = G.reshape(-1, 3)
    lo = V[F].mean(1)
    V2, F2, U2, m = two_sided(V, F, U[..., ::-1] * .56, .009, (lo[:, 0] < X0 + .02) & (np.arange(len(F)) % nx > nx * .9))
    sh = (.62 + .38 * np.clip((rel - rel.min()) / (.010 - rel.min()), 0, 1)).ravel()
    col = np.ones((len(F2), 4, 3)); col[:len(F)] = sh[F][..., None]
    cloth('throw', V2, F2, U2, 'knit', col=col)
    # Cast-off edge: a chain of stitches
    def chain(P_, step=.0049):
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P_, axis=0), axis=1))]; q = np.arange(0, d[-1], step)
        pts = np.stack([np.interp(q, d, P_[:, i]) for i in range(3)], 1); n = len(pts)
        tube('throwEdge', pts, lambda t: .0040 + .0034 * abs(math.sin(math.pi * (t * (n - 1) * step) / .0150)), 'knit', 4, bake='V', tint='#e6f0ee')
    left = nx if G[0, -1, 0] < G[0, 0, 0] else 0
    k = nx // 7
    sl = slice(k, None) if left else slice(None, -k)
    chain(G[0, sl] - N[0, sl] * .004); chain(G[-1, sl] - N[-1, sl] * .004)
    hem = G[:, left] - N[:, left] * .004; chain(hem)
    # Tassels of five strands, tied near the top
    r = random.Random(31); V, F, U = [], [], []
    dirs = [(math.cos(a), math.sin(a)) for a in (0, 2.094, 4.189)]
    for i in range(27):
        a = (i + .5) / 27 * ny; j = int(a); p = Vector(hem[j] + (hem[min(j + 1, ny)] - hem[j]) * (a - j)); ln = r.uniform(.070, .088); lean = r.uniform(-.010, .010)
        for q in range(5):
            g = q * 1.257 + i; off = Vector((math.cos(g), math.sin(g), 0)); b0 = len(V)
            pr = [(.0020, 0, .0026), (.0036, .10, .0030), (.0024, .20, .0026), (.0050, .55, .0030), (.0060 + r.uniform(0, .004), 1, .0016)]
            for rad, tt, th in pr:
                c = p + off * rad + Vector((-.002, lean * tt * tt, .004 - ln * tt * (1 if tt < 1 else r.uniform(.94, 1.05))))
                V += [c + Vector((dx * th, dy * th, 0)) for dx, dy in dirs]
            for k_ in range(len(pr) - 1):
                for m in range(3):
                    n = (m + 1) % 3; F.append((b0 + k_ * 3 + m, b0 + k_ * 3 + 3 + m, b0 + k_ * 3 + 3 + n, b0 + k_ * 3 + n)); U.append(((m * .01, k_ * .03), (m * .01, k_ * .03 + .03), (m * .01 + .01, k_ * .03 + .03), (m * .01 + .01, k_ * .03)))
    V = np.array([tuple(v) for v in V]); F = np.array(F)
    cloth('throwFringe', V, F, np.array(U), 'knit', smooth=60, tint='#e6f0ee')


# ---------------------------------------------------------------- bedside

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
        q = M @ T((d * .02, h * .16, t + .0014)) @ R(-math.pi / 2, 'X') @ R(math.pi, 'X') @ R(0)
        for w_, h_, c_, z_ in ((d * .56, h * .30, plate[0], 0), (d * .48, h * .24, plate[1], .0002)):
            bm = bmesh.new(); pts = rrect(w_, h_, .004, 3); bm.faces.new([bm.verts.new((p[0], p[1], z_)) for p in pts]); bm.normal_update()
            make('bookPlate', bm, 'paper', parent=M @ T((d * .02, h * .14, t + .0014)), bake=bake, tint=c_, recalc=False, **k)
        for i in range(3):
            box('bookRule', (d * (.34, .26, .16)[i], .0022, .0002), (d * .02, h * (.17, .145, .10)[i], t + .0018), 'paper', 0, 1, parent=M, bake=bake, tint=plate[0], **k)
    return T((0, 0, t + .0018))


def alarm(M):
    """Twin-bell clock. Its dial faces local -y with 12 straight up."""
    A = dict(parent=M, bake='V', live='mvAlarm'); up = (math.pi / 2, 0, 0); c = Vector((0, 0, .058))
    lathe('alCase', [(0, -.022), (.030, -.0215), (.040, -.017), (.0445, -.008), (.0450, .006), (.0465, .010), (.0480, .0125), (.0480, .0155), (.0465, .0180), (.0425, .0185), (.0405, .0160), (.0400, .0125)], 'red', c, 44, up, **A)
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
    lathe('lavaBase', [(0, 0), (.049, 0), (.0515, .0015), (.0520, .005), (.0480, .022), (.0400, .046), (.0335, .068), (.0318, .080), (.0330, .094), (.0365, .110), (.0385, .1185), (.0380, .1205), (.0350, .1195), (0, .116)], 'steel', c, 48, bake='V', tint='#e8b56c')
    lathe('lavaRing', [(.0322, .0775), (.0338, .079), (.0338, .083), (.0322, .0845)], 'steel', c, 40, bake='V', tint='#8a5a2c')
    lathe('lavaGlass', LAVA, 'gloss', c + Vector((0, 0, g)), 40, bake='N', live='lava', tint='#e2622a', smooth=70)
    lathe('lavaCap', [(.0236, 0), (.0240, .001), (.0236, .010), (.0200, .030), (.0168, .044), (.0160, .048), (.0135, .0505), (0, .0512)], 'steel', c + Vector((0, 0, g + .186)), 40, bake='V', tint='#e8b56c', live='mvLavaCap')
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
    x, y, w, d, h = .90, 1.86, .44, .38, .54
    # Top with a rounded nosing and two boards glued edge to edge
    for s, q in ((-1, 1.0), (1, .955)):
        box('nsTop', (w + .03, (d + .02) / 2 - .0002, .024), (x, y + s * (d + .02) / 4, h - .012), 'honey', .0012 if 0 else .004, 3, tint=(q, q * .99, q * .97))
    for s in (-1, 1):
        box('nsBody', (.020, d - .03, .20), (x + s * (w / 2 - .020), y + .005, h - .124), 'honey', .002, grain='y')
    box('nsBody', (w - .04, .014, .20), (x, y + d / 2 - .012, h - .124), 'honey', .002)
    for z_ in (h - .220, h - .030):
        box('nsBody', (w - .04, d - .03, .012), (x, y + .005, z_), 'honey', .002)
    # The drawer slides out as one piece
    dz, dy = h - .124, y - d / 2 + .010
    V = dict(bake='V', live='mvDrawer')
    box('nsDrawer', (w - .066, .016, .171), (x, dy, dz), 'honey', .004, 3, **V)
    for s in (-1, 1):
        box('nsDrS', (.010, .27, .095), (x + s * (w / 2 - .042), dy + .143, dz - .014), 'oak', .001, 1, grain='y', **V)
    box('nsDrB', (w - .084, .010, .095), (x, dy + .275, dz - .014), 'oak', .001, 1, **V)
    box('nsDrF', (w - .084, .27, .006), (x, dy + .143, dz - .060), 'oak', 0, grain='y', **V)
    lathe('nsKnob', [(0, .030), (.012, .029), (.018, .022), (.016, .013), (.007, .008), (.008, 0)], 'red', (x, dy - .006, dz), 24, (math.pi / 2, 0, 0), **V)
    lathe('nsRose', [(0, .0030), (.0125, .0028), (.0145, .0012), (.0145, 0)], 'brass', (x, dy - .0076, dz), 24, (math.pi / 2, 0, 0), **V)
    pivot('mvDrawer', (x, dy, dz))
    q = T((x - .075, dy + .12, dz - .0555)) @ R(.12)
    box('nsNote', (.125, .175, .014), (0, 0, .007), 'cloth', .003, 2, parent=q, tint='#1f5d66', **V)
    box('nsBand', (.006, .176, .0148), (.046, 0, .007), 'cloth', 0, 1, parent=q, tint='#d8653a', **V)
    lathe('nsTin', [(0, .030), (.030, .030), (.034, .028), (.034, 0), (0, 0)], 'steel', (x + .10, dy + .19, dz - .057), 32, **V)
    box('nsShelf', (w - .05, d - .05, .016), (x, y, .13), 'honey', .003)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bm = cube(.036, .036, h - .024, .004, 2, (0, 0, (h - .024) / 2))
            for v in bm.verts:
                k = 1 - .22 * max(0, 1 - v.co.z / .11)
                v.co.x *= k; v.co.y *= k
            make('nsLeg', bm, 'honey', (x + sx * (w / 2 - .022), y + sy * (d / 2 - .022), 0), grain='z')
    solid('bedside', x - w / 2 - .02, x + w / 2 + .02, y - d / 2 - .02, D / 2, 0, h)
    # Books on the shelf below, and one being read on top
    z = .1388; r = random.Random(5)
    for i, (t, hh, dd, c, sp, a) in enumerate(((.034, .225, .155, '#254b52', 'spine2', 1.50), (.026, .205, .142, '#a5482f', 'spine0', 1.66), (.021, .190, .130, '#c79a45', 'spine1', 1.42), (.016, .175, .118, '#6f8f86', 'spine3', 1.78))):
        old_book(T((x - .055 + r.uniform(-.008, .008), y - .02, z)) @ R(a), t, hh, dd, c, i + 2, sp, (('#e8dab6', c),) [0] if i == 3 else None); z += t + .0012
    B = T((x + .088, y - .098, h)) @ R(-.20)
    old_book(B, .023, .185, .128, '#b6512f', 11, 'spine0', ('#ecdcb4', '#1f5a60'))
    tube('ribbon', curve([(.010, -.080, .012), (.012, -.096, .0118), (.015, -.106, .006), (.013, -.116, .0012), (.018, -.130, .0010)], 14), .0011, 'cloth', 5, parent=B, bake='V', tint='#2f7d80')
    glasses(B @ T((.002, -.058, .0246 + .0205)) @ R(.10))
    # Table lamp: turned ceramic base, pleated linen shade. The light itself stays where the page expects it
    c = (x + .07, y + .05, h)
    o = lathe('tlBase', [(0, .0015), (.056, .0015), (.0605, .003), (.0625, .007), (.0605, .013), (.052, .017), (.042, .022), (.034, .034), (.0365, .046), (.045, .066), (.056, .090), (.0615, .113), (.0590, .132), (.050, .152), (.034, .167), (.0185, .177), (.0150, .184), (.0145, .190), (0, .190)], 'ceramic', c, 56, bake='V')
    # Glaze runs thin over the edges and pools in the hollows
    dye(o, lambda co, n: mixc('#c9d9cf', '#ffffff', np.clip(.55 + .6 * fuzz(co, 16, 2), 0, 1)) * (1 - .30 * np.exp(-((co[:, 2] - .020) / .010) ** 2))[:, None])
    lathe('tlCork', [(0, 0), (.055, 0), (.055, .002), (0, .002)], 'black', c, 24, bake='V')
    lathe('tlNeck', [(.0165, .188), (.0170, .190), (.0170, .1935), (.0130, .1965), (.0085, .1990), (.0085, .207), (.0125, .209), (.0145, .214), (.0145, .246), (.0120, .249), (0, .249)], 'brass', c, 26, bake='V')
    tube('tlSwitch', [(c[0] + .012, c[1], h + .228), (c[0] + .024, c[1] - .004, h + .228)], .0022, 'brass', 8, bake='V')
    shade_('tlShade', c, .1215, .0700, .215, .370, 64, .0026)
    for z_, r_ in ((.2165, .1235), (.3688, .0712)):
        tube('tlTrim', [(r_ * math.cos(a), r_ * math.sin(a), z_) for a in [2 * math.pi * i / 40 for i in range(41)]], .0024, 'mustard', 5, c, caps=False, bake='V')
    ring = lambda r_, z_, n_: [(c[0] + r_ * math.cos(a), c[1] + r_ * math.sin(a), h + z_) for a in [2 * math.pi * i / n_ for i in range(n_ + 1)]]
    tube('tlSpider', ring(.0170, .3560, 16), .0012, 'brass', 6, bake='V', caps=False)
    for i in range(3):
        a = i * 2.094 + .4; tube('tlSpider', [(c[0] + .017 * math.cos(a), c[1] + .017 * math.sin(a), h + .356), (c[0] + .0705 * math.cos(a), c[1] + .0705 * math.sin(a), h + .366)], .0011, 'brass', 6, bake='V')
        tube('tlHarp', [(c[0] + .013 * math.cos(a), c[1] + .013 * math.sin(a), h + .240), (c[0] + .030 * math.cos(a), c[1] + .030 * math.sin(a), h + .290), (c[0] + .017 * math.cos(a), c[1] + .017 * math.sin(a), h + .356)], .0011, 'brass', 6, bake='V')
    lathe('tlBulb', [(0, .247), (.013, .249), (.0135, .256), (.021, .268), (.0275, .284), (.0265, .300), (.017, .313), (0, .318)], 'shade', c, 22, bake='N', live='bulbBed')
    lib.lamp2 = Vector((c[0], c[1], h + .285))
    alarm(T((x - .118, y - .098, h)) @ R(.30))
    lava((x - .150, y + .110, h))
    # Phone lead: over the back edge, down the wall to a plug
    px = x - .32; back = D / 2 - .012
    box('bsSocket', (.080, .008, .120), (px, back - .004, .300), 'absLight', .003, 3, bake='V')
    box('bsPlug', (.044, .030, .052), (px, back - .023, .312), 'absLight', .006, 3, bake='V', tint='#f2f0ea')
    lead = curve([(px, back - .023, .286), (px + .002, back - .025, .262), (px + .030, back - .020, .235), (px + .085, back - .014, .30), (px + .118, back - .013, .43), (px + .128, y + d / 2 + .016, h - .004), (px + .134, y + d / 2 + .004, h + .0030), (px + .155, y + .165, h + .0019), (px + .235, y + .122, h + .0018), (px + .285, y + .030, h + .0018), (px + .262, y - .040, h + .0018), (px + .282, y - .080, h + .0018), (px + .290, y - .140, h + .0019)], 78)
    tube('bsLead', lead, .0017, 'absLight', 6, bake='V')
    q = T(lead[-1]) @ R(-.60)
    box('bsTip', (.019, .0074, .0046), (.0085, 0, .0006), 'absLight', .0015, 2, parent=q, bake='V'); box('bsTipM', (.0070, .0066, .0021), (.0205, 0, .0006), 'steel', .0008, 1, parent=q, bake='V')
    # The lamp's own flex
    tube('tlFlex', curve([(c[0], c[1] + .058, h + .006), (c[0] - .01, c[1] + .085, h + .0035), (c[0] - .022, y + d / 2 + .010, h + .0035), (c[0] - .026, y + d / 2 + .022, h - .02), (c[0] - .10, back - .010, .36), (px + .070, back - .010, .20), (px + .03, back - .016, .165)], 40), .0026, 'cloth', 7, bake='V', tint='#c99a48')


def shade_(name, c, r0, r1, z0, z1, pleats, deep, live='shade', rows=8):
    """A lampshade in knife pleats: each fold has a long face and a short one, and no two are quite alike."""
    seg = pleats * 3; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); r = random.Random(pleats); g = []
    jit = [r.uniform(-.22, .22) for _ in range(pleats + 1)]; jit[-1] = jit[0]; dep = [r.uniform(.75, 1.2) for _ in range(pleats)]
    ang = []
    for p in range(pleats):
        for q, o in ((0, 0), (.62, 1), (.80, .15)):
            j = jit[p] * (1 - q) + jit[p + 1] * q
            ang.append(((p + q + j * .5) / pleats * 2 * math.pi, o * dep[p]))
    for j in range(rows + 1):
        t = j / rows; R_ = r0 + (r1 - r0) * t; k = deep * (1 - .35 * t)
        g.append([bm.verts.new(((R_ + k * (o - .5) - .0010 * math.sin(math.pi * t)) * math.cos(a), (R_ + k * (o - .5) - .0010 * math.sin(math.pi * t)) * math.sin(a), z0 + (z1 - z0) * t)) for a, o in ang])
    for j in range(rows):
        for i in range(seg):
            q = (i + 1) % seg
            f = bm.faces.new((g[j][i], g[j][q], g[j + 1][q], g[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (a / seg * 6.28 * r0 * 1.3, b / rows * (z1 - z0))
    bm.normal_update()
    return make(name, bm, 'shade', c, uv=None, recalc=False, bake='V', smooth=24, live=live)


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
    saucer(c, .150, 0, 'terracotta')
    lathe('bigPot', [(0, 0), (.108, 0), (.114, .003), (.117, .010), (.146, .245), (.148, .250), (.1555, .254), (.158, .259), (.158, .288), (.1555, .2925), (.1500, .2940), (.1445, .2925), (.142, .286), (.139, .252), (.136, .235), (0, .230)], 'ceramic', c + Vector((0, 0, z0)), 60, bake='V')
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
    c = Vector((-.815, D / 2 - .105, 1.674)); top = c.z + .1
    saucer(c, .066, 0, 'terracotta')
    lathe('hangPot', [(0, .0058), (.046, .0058), (.050, .008), (.0525, .014), (.0625, .092), (.0665, .0945), (.0695, .098), (.0700, .114), (.0680, .1165), (.0635, .1160), (.0610, .104), (.0580, .088), (0, .086)], 'terracotta', c, 44, bake='V')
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
        out = Vector((dx * (.085 if fr else .10), 0, 0)); yo = min(-.120, dy * .13) if fr else dy * .05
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
    lathe('sucPot', [(0, 0), (.038, 0), (.0405, .002), (.0425, .008), (.0495, .066), (.0500, .070), (.0500, .0755), (.0488, .0770), (.0460, .0768), (.0445, .0740), (.0432, .064), (0, .062)], 'ceramicW', c, 44, bake='V')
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
    c = Vector((1.99, -D / 2 + .21, .8155)); r = random.Random(3)
    M = T(c + Vector((-.115, .085, .0030))) @ R(2.2) @ R(.10, 'X')
    heart('fallen', .046, .030, M, '#a07a35', '#c9a24e', r, .15, .22, dry=2)


# ---------------------------------------------------------------- pouf, lantern

def pouf(solid):
    """Hand-knitted with cord as thick as a finger: every stitch is there, in rows that draw in to the middle."""
    c = Vector((-1.35, -.75, 0)); r = random.Random(6)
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
    make('poufIn', bm, 'knitWarm', c, bake='V', smooth=80, tint='#7a4a2c')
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
    cloth('poufKnit', V + np.array(c), F, U, 'cloth', tint='#d07a45', col=np.array(C)[F][..., None].repeat(3, -1), smooth=70)
    # The middle is drawn shut with a knot
    top = P_(0, d[-1]).z
    lathe('poufEye', [(0, .006), (.016, .005), (.030, .001), (.036, -.006)], 'cloth', c + Vector((0, 0, top - .001)), 22, bake='V', tint='#b9683a')
    for i in range(3):
        a = i * 1.05; tube('poufKnot', [Vector((.017 * math.cos(a) * s, .017 * math.sin(a) * s, .005 + .0075 * (1 - s * s) + .002 * i)) for s in (-1, -.6, 0, .6, 1)], .0050, 'cloth', 8, c + Vector((0, 0, top)), bake='V', tint='#d07a45')
    solid('pouf', c.x - .25, c.x + .25, c.y - .25, c.y + .25, 0, .32)


def pendant():
    """Paper lantern over a spiral of wire. export.py finds its paper by distance from light.LANTERN, so it keeps its size."""
    c = Vector((.55, -.25, H)); z = H - .43
    lathe('rose', [(0, 0), (.052, 0), (.055, -.002), (.055, -.010), (.050, -.016), (.030, -.024), (.012, -.030), (.0075, -.038), (0, -.038)], 'joinery', c, 40, bake='V')
    tube('flex', curve([(c.x, c.y, H - .034), (c.x + .0015, c.y, H - .12), (c.x - .001, c.y, H - .20), (c.x, c.y, H - .262)], 12), .0031, 'mustard', 8, bake='V')
    seg, turns, sub, RR = 56, 15, 3, .188; N = turns * sub; r = random.Random(4)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
    crease = [r.uniform(-1, 1) for _ in range(seg)]
    for j in range(N + 1):
        a = math.pi * (.070 + .860 * j / N); q = math.sin(math.pi * ((j / sub) % 1)); row = []
        for i in range(seg):
            # Paper pulls in between the hoops of wire, and has fine upright creases from being folded flat
            puff = (-.0034 + .0012 * crease[i]) * q; th = 2 * math.pi * i / seg; rad = (RR + puff) * math.sin(a) ** .94 * (1 + .004 * math.sin(th * 2 + a * 3))
            row.append(bm.verts.new((rad * math.cos(th), rad * math.sin(th), -(RR + puff) * .97 * math.cos(a))))
        g.append(row)
    for j in range(N):
        for i in range(seg):
            f = bm.faces.new((g[j][i], g[j][(i + 1) % seg], g[j + 1][(i + 1) % seg], g[j + 1][i]))
            for lp, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (u / seg * 1.1, v / N * .55)
    bm.normal_update()
    make('lantern', bm, 'paper', (c.x, c.y, z), uv=None, recalc=False, bake='V', smooth=26, tint='#f5ecd9')
    for z_, r_ in ((-RR * .97 * math.cos(math.pi * .070), RR * math.sin(math.pi * .070) ** .94), (-RR * .97 * math.cos(math.pi * .93) , RR * math.sin(math.pi * .93) ** .94)):
        tube('lanternHoop', [(r_ * math.cos(a), r_ * math.sin(a), z_) for a in [2 * math.pi * i / 28 for i in range(29)]], .0016, 'steel', 6, (c.x, c.y, z), caps=False, bake='V')
    top = z + RR * .97 * math.cos(math.pi * .07)
    for s in (-1, 1):
        tube('lanternWire', [(c.x + s * RR * math.sin(math.pi * .07) ** .94, c.y, top), (c.x + s * .012, c.y, top + .012), (c.x, c.y, top + .012)], .0013, 'steel', 6, bake='V')
    lathe('lanternHolder', [(0, .060), (.006, .058), (.0105, .050), (.0165, .044), (.0175, .040), (.0175, .004), (.0160, 0), (0, 0)], 'black', (c.x, c.y, top - .028), 20, bake='V')


# ---------------------------------------------------------------- reading corner

def lamp(solid):
    """Floor lamp between the door and the window."""
    c = Vector((-2.23, -1.78, 0))
    lathe('flBase', [(0, .030), (.022, .030), (.060, .0285), (.112, .0225), (.132, .0165), (.141, .0105), (.143, .006), (.141, .002), (.136, 0), (0, 0)], 'walnut', c, 64, bake='V')
    lathe('flCollar', [(.0088, .062), (.0120, .060), (.0135, .054), (.0125, .046), (.0165, .040), (.0230, .034), (.0245, .0305), (.0245, .0285)], 'brass', c, 30, bake='V')
    tube('flStem', [(c.x, c.y, .03), (c.x, c.y, .40), (c.x, c.y, .80)], .0082, 'brass', 16, bake='V')
    lathe('flJoint', [(.0082, 0), (.0105, .001), (.0115, .005), (.0105, .0085), (.0112, .010), (.0112, .018), (.0100, .0195), (.0080, .020)], 'brass', c + Vector((0, 0, .790)), 24, bake='V')
    tube('flStem', [(c.x, c.y, .80), (c.x, c.y, 1.10), (c.x, c.y, 1.352)], .0074, 'brass', 16, bake='V')
    lathe('flSocket', [(.0074, 0), (.0135, .002), (.0165, .007), (.0170, .012), (.0150, .015), (.0155, .040), (.0140, .044), (0, .044)], 'brass', c + Vector((0, 0, 1.334)), 24, bake='V')
    lathe('flBulb', [(0, 1.374), (.0135, 1.376), (.0140, 1.384), (.0215, 1.398), (.0300, 1.416), (.0290, 1.436), (.019, 1.454), (0, 1.461)], 'shade', c, 24, bake='N', live='bulbFloor')
    # Harp and spider carry the shade; the finial screws it down
    for s in (-1, 1):
        tube('flHarp', curve([(c.x + s * .014, c.y, 1.350), (c.x + s * .046, c.y, 1.385), (c.x + s * .056, c.y, 1.440), (c.x + s * .040, c.y, 1.520), (c.x, c.y, 1.566)], 16), .0017, 'brass', 7, bake='V')
    for k in range(3):
        a = k * 2.094 + .3
        tube('flArm', [(c.x, c.y, 1.568), (c.x + .06 * math.cos(a), c.y + .06 * math.sin(a), 1.568), (c.x + .1495 * math.cos(a), c.y + .1495 * math.sin(a), 1.580)], .0019, 'brass', 7, bake='V')
    lathe('flFinial', [(0, .030), (.0040, .0285), (.0068, .0235), (.0060, .0180), (.0030, .0145), (.0062, .0120), (.0090, .0080), (.0082, .0040), (.0110, .0015), (.0110, 0)], 'brass', c + Vector((0, 0, 1.567)), 22, bake='V')
    shade_('flShade', c, .2135, .1490, 1.320, 1.585, 78, .0036, rows=10)
    for z0, r_ in ((1.3215, .2165), (1.5838, .1512)):
        tube('flTrim', [(r_ * math.cos(a), r_ * math.sin(a), z0) for a in [2 * math.pi * i / 44 for i in range(45)]], .0030, 'mustard', 5, c, caps=False, bake='V')
    # Pull chain: beads, then a turned drop
    p = c + Vector((.050, .060, 0)); n = 26; bm = bmesh.new()
    for i in range(n):
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.0021, matrix=T(p + Vector((0, 0, 1.392 - i * .0072))))
    make('flChain', bm, 'brass', bake='V', smooth=80)
    tube('flChainW', [(c.x + .013, c.y + .013, 1.378), (p.x, p.y, 1.392), (p.x, p.y, 1.202)], .0006, 'brass', 4, bake='V')
    lathe('flPull', [(0, .026), (.0028, .025), (.0032, .021), (.0055, .016), (.0066, .009), (.0050, .002), (0, 0)], 'walnut', p + Vector((0, 0, 1.180)), 16, bake='V')
    # Flex along the skirting, with a foot switch
    tube('flFlex', curve([(c.x - .02, c.y + .135, .010), (c.x - .06, c.y + .19, .0035), (c.x - .10, c.y + .30, .0035), (c.x - .165, c.y + .48, .0035), (c.x - .20, c.y + .62, .0035), (c.x - .215, c.y + .74, .0035)], 30), .0030, 'cloth', 7, bake='V', tint='#6b4a33')
    lib.floorLamp = c + Vector((0, 0, 1.43))
    solid('floorLamp', c.x - .14, c.x + .14, c.y - .14, c.y + .14, 0, 1.6)


def side_table(solid):
    """Round table with a deck of cards, a book and a mug."""
    from room import P
    t, h = Vector((-1.98, -1.36, 0)), .50
    lathe('rtTop', [(0, h - .0235), (.140, h - .0235), (.158, h - .0215), (.172, h - .0165), (.1790, h - .0095), (.1800, h - .0055), (.1785, h - .0018), (.1750, h), (0, h)], 'honey', t, 72, bake='V')
    lathe('rtBoss', [(0, 0), (.108, 0), (.112, .003), (.112, .018), (0, .018)], 'honey', t + Vector((0, 0, h - .0412)), 40, bake='V')
    for k in range(3):
        a = k * 2.094 + .5; d = Vector((math.cos(a), math.sin(a), 0))
        tube('rtLeg', [t + d * q[0] + Vector((0, 0, q[1])) for q in ((.082, h - .025), (.088, h - .08), (.103, .33), (.124, .16), (.146, .012), (.1475, 0))], lambda q: .0128 + .0028 * math.sin(math.pi * min(1, q * 1.5)) - .0052 * q, 'honey', 14, bake='V')
        # The leg comes right through the top and is wedged
        lathe('rtTenon', [(0, .0005), (.0098, .0004), (.0100, 0)], 'honey', t + d * .080 + Vector((0, 0, h)), 18, bake='V', tint='#c79a74')
        box('rtWedge', (.0185, .0028, .0004), t + d * .080 + Vector((0, 0, h + .0006)), 'walnut', 0, 1, (0, 0, a + 1.57), bake='V')
        b0 = d * .098; b1 = Vector((math.cos(a + 2.094), math.sin(a + 2.094), 0)) * .098
    solid('sideTable', t.x - .17, t.x + .17, t.y - .17, t.y + .17, 0, h)
    old_book(T(t + Vector((-.055, .050, h + .0004))) @ R(1.05), .024, .200, .138, '#5b7467', 21, 'spine6', ('#e8dab6', '#a5482f'))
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
    blob('yarn', c, (r * .95,) * 3, 'knit' if 0 else 'cloth', seg=16, rings=10, lump=0, tint=tint)
    for i in range(7):
        ax = Vector((q.gauss(0, 1), q.gauss(0, 1), q.gauss(0, 1))).normalized(); u = ax.orthogonal().normalized(); v = ax.cross(u); off = q.uniform(-.55, .55)
        rr = math.sqrt(1 - off * off) * r
        for w in (0,):
            tube('yarnWrap', [c + ax * off * r + (u * math.cos(a) + v * math.sin(a)) * rr * 1.0 for a in [2 * math.pi * k / 16 for k in range(17)]], .0036, 'cloth', 4, bake='V', tint=tint, caps=False)


def basket(solid):
    """Lidded wicker basket for wool. The lid lifts; there is a half-finished ball or two inside."""
    c = Vector((-2.02, -.545, 0)); STRAW = '#c99a5e'
    pr = [(.128 + .034 * math.sin(math.pi * min(1, (j / 23) * .86 + .06)), .012 + j * .0108) for j in range(24)]
    weave('basket', pr, 'cloth', c, 28, STRAW, 2)
    bm = bmesh.new(); g = [[bm.verts.new(((q[0] - .005) * math.cos(a), (q[0] - .005) * math.sin(a), q[1])) for a in [2 * math.pi * i / 36 for i in range(36)]] for q in pr[::3] + pr[-1:]]
    for j in range(len(g) - 1):
        for i in range(36):
            bm.faces.new((g[j + 1][i], g[j + 1][(i + 1) % 36], g[j][(i + 1) % 36], g[j][i]))
    bm.faces.new(g[0]); bm.normal_update()
    make('basketIn', bm, 'cotton', c, recalc=False, bake='V', smooth=70, tint='#e6d8bc')
    braid('basketRim', pr[-1][0], pr[-1][1] + .006, c, 'cloth', STRAW); braid('basketFoot', pr[0][0] + .002, .0072, c, 'cloth', '#a87a46')
    z = pr[-1][1]
    for a, tone in ((.6, '#d9a441'), (2.7, '#2f7d80'), (4.6, '#c2603a')):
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
    tube('basketLoop', curve([(-.020, 0, .022), (-.017, 0, .044), (0, 0, .054), (.017, 0, .044), (.020, 0, .022)], 16), .0052, 'cloth', 8, lc, bake='V', tint='#8a5a34', **L)
    pivot('mvBasketLid', lc)
    solid('basket', c.x - .16, c.x + .16, c.y - .16, c.y + .16, 0, z + .04)


def floor_cushion(solid):
    """A tufted floor cushion under the window end of the rug, with a wool blanket folded in four on top."""
    c = Vector((-1.67, -.235, 0)); M = T(c) @ R(.30); w, h = .46, .118; n = 26; r = random.Random(8)
    tuft = [(sx * .150, sy * .150) for sx in (-1, 0, 1) for sy in (-1, 0, 1) if abs(sx) + abs(sy) != 1]
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); G = {}
    def surf(u, v, s):
        e = (max(0, 1 - abs(u) ** 3.6) * max(0, 1 - abs(v) ** 3.6)) ** .46; x, y = u * w / 2, v * w / 2
        pull = 1 - .035 * (1 - e); d = sum(math.exp(-((x - a) ** 2 + (y - b) ** 2) / .0011) for a, b in tuft)
        wr = .004 * noise.noise(Vector((x * 26, y * 26, s))) * e + .0035 * math.sin(40 * (abs(u) - abs(v)) + 3 * u) * max(0, abs(u) + abs(v) - 1.2)
        side = .012 * (1 - e)
        z = h / 2 + s * (h / 2 * (.38 + .62 * e) + wr - (.024 * d if s > 0 else 0)) - (.006 if s < 0 else 0) * e * 0
        return Vector((x * pull * (1 + side), y * pull * (1 + side), max(.0015, z)))
    for s in (1, -1):
        g = [[bm.verts.new(surf(i / n * 2 - 1, j / n * 2 - 1, s)) for i in range(n + 1)] for j in range(n + 1)]; G[s] = g
        if s > 0:
            for j in range(n):
                for i in range(n):
                    f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
                    for lp in f.loops:
                        lp[l].uv = (lp.vert.co.x * 1.2, lp.vert.co.y * 1.2)
    edge = [(i, 0) for i in range(n)] + [(n, j) for j in range(n)] + [(i, n) for i in range(n, 0, -1)] + [(0, j) for j in range(n, 0, -1)]
    # The side band bulges between two piped seams
    m = len(edge); mids = []
    for q in (.33, .67):
        row = []
        for i, j in edge:
            a, b = G[1][j][i].co, G[-1][j][i].co; p = a.lerp(b, q); o = Vector((p.x, p.y, 0)).normalized() * (.013 + .003 * math.sin(i * 1.1 + j * .9)); row.append(bm.verts.new(p + o))
        mids.append(row)
    cols = [[G[1][j][i] for i, j in edge], *mids, [G[-1][j][i] for i, j in edge]]
    for A, B in zip(cols, cols[1:]):
        for i in range(m):
            f = bm.faces.new((A[(i + 1) % m], A[i], B[i], B[(i + 1) % m]))
            for lp in f.loops:
                lp[l].uv = ((lp.vert.co.x + lp.vert.co.y) * 1.2, lp.vert.co.z * 1.2)
    bm.normal_update(); ring = {s: [tuple(G[s][j][i].co) for i, j in edge] + [tuple(G[s][0][0].co)] for s in (1, -1)}
    make('floorCushion', bm, 'cloth', parent=M, uv=None, recalc=False, bake='V', smooth=60, tint='#2e7476')
    for s in (1, -1):
        tube('floorCushionPipe', [Vector(p) + Vector((0, 0, .002 if s > 0 else .0030)) for p in ring[s]], .0042, 'cloth', 6, parent=M, bake='V', tint='#d9a441', caps=False)
    for a, b in tuft:
        lathe('tuftBtn', [(0, .0045), (.0055, .0038), (.0085, .0010), (.0088, -.002)], 'cloth', (a * .985, b * .985, surf(a / w * 2, b / w * 2, 1).z + .0005), 14, parent=M, bake='V', tint='#d9a441')
    solid('floorCushion', c.x - .25, c.x + .25, c.y - .25, c.y + .25, 0, .22)
    # Blanket: one length of cloth folded back and forth, seen as a stack of soft bends
    B = M @ T((.012, -.006, surf(.3, .3, 1).z - .004)) @ R(-.13); th, ln, dp = .0135, .30, .245; path = []; lay = 5
    for q in range(lay):
        z = .005 + q * th * 1.10; d = 1 if q % 2 == 0 else -1; e = r.uniform(-.010, .010); L2 = ln / 2 + e
        xs = [-d * (L2 - .012), -d * L2 * .5, 0, d * L2 * .5, d * (L2 - .012)] if q else [-d * (L2 - .03), 0, d * L2 * .5, d * (L2 - .012)]
        path += [(x, z + .0022 * math.sin(x * 21 + q * 2)) for x in xs]
        if q < lay - 1:
            for a in (-.5, 0, .5):
                path.append((d * (L2 - .012 + .012 * math.cos(a * math.pi)), z + th * .55 + th * .62 * math.sin(a * math.pi)))
    cv = curve([(x, 0, z) for x, z in path], 84); m = 10; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); run = [0]
    for a, b in zip(cv, cv[1:]):
        run.append(run[-1] + (b - a).length)
    A_, B_ = [], []
    for i, p in enumerate(cv):
        t = (cv[min(i + 1, len(cv) - 1)] - cv[max(0, i - 1)]).normalized(); nn = Vector((-t.z, 0, t.x)); ra, rb = [], []
        for j in range(m + 1):
            v = j / m * 2 - 1; y = v * dp / 2 * (1 + .012 * math.sin(run[i] * 9)) + .004 * math.sin(run[i] * 13); dz = .0030 * noise.noise(Vector((p.x * 14, y * 14, 3))) + .0016 * math.sin(y * 34 + 2) - .0065 * abs(v) ** 6 * (p.z / .07); hw = th * .43 * (1 - .22 * abs(v) ** 10)
            ra.append(bm.verts.new(p + nn * hw + Vector((0, y, dz)))); rb.append(bm.verts.new(p - nn * hw + Vector((0, y, dz))))
        A_.append(ra); B_.append(rb)
    band = []
    def q4(vs, uv, k):
        f = bm.faces.new(vs)
        for lp, u in zip(f.loops, uv):
            lp[l].uv = u
        band.append(k)
    for i in range(len(cv) - 1):
        s = run[i] / run[-1]; k = 1 if s > .86 and s < .885 or .90 < s < .955 or .97 < s < .985 else 0
        for j in range(m):
            uv = [(run[i], j / m * dp), (run[i + 1], j / m * dp), (run[i + 1], (j + 1) / m * dp), (run[i], (j + 1) / m * dp)]
            q4((A_[i][j], A_[i + 1][j], A_[i + 1][j + 1], A_[i][j + 1]), uv, k); q4((B_[i][j + 1], B_[i + 1][j + 1], B_[i + 1][j], B_[i][j]), uv[::-1], k)
        for j, fl in ((0, 0), (m, 1)):
            vs = (B_[i][j], B_[i + 1][j], A_[i + 1][j], A_[i][j]); uv = [(run[i], 0), (run[i + 1], 0), (run[i + 1], th), (run[i], th)]
            q4(vs[::-1] if fl else vs, uv[::-1] if fl else uv, k)
    for i in (0, len(cv) - 1):
        for j in range(m):
            vs = (A_[i][j], A_[i][j + 1], B_[i][j + 1], B_[i][j]); q4(vs if i == 0 else vs[::-1], [(0, 0), (.01, 0), (.01, .01), (0, .01)], 0)
    bm.normal_update(); o = make('blanket', bm, 'rug', parent=B, uv=None, recalc=False, bake='V', smooth=55)
    c0, c1 = np.array(lin('#dcc7a0')), np.array(lin('#b9552f')); C = np.ones((len(band) * 4, 4), np.float32); C[:, :3] = np.repeat(np.where(np.array(band)[:, None] > 0, c1, c0), 4, 0); o.data.color_attributes['col'].data.foreach_set('color', C.ravel())
    # Twisted fringe on the loose end
    e = cv[-1]; d = 1 if lay % 2 else -1
    for i in range(20):
        y = (i + .5) / 20 * dp - dp / 2; a = r.uniform(-.25, .25); g_ = r.uniform(.026, .036)
        tube('blanketFringe', [e + Vector((0, y, 0)), e + Vector((d * .014, y + a * .008, -.001)), e + Vector((d * g_, y + a * g_, -.0125 - r.uniform(0, .004)))], lambda q: .0024 - .0008 * q, 'rug', 4, parent=B, bake='V', tint='#dcc7a0')


# ---------------------------------------------------------------- soft toy

def bear(M):
    """An old bear with a darned side and one ear from another coat. Sits facing local -y; its seat is the origin."""
    FUR, PALE, k = '#b27a45', '#e6cfa6', dict(live='mvTeddy')
    parts = []
    def fur(name, c, r, tint=FUR, **q):
        o = blob(name, c, r, 'rug', M, tint=tint, **{**k, **q}); parts.append((o, tint)); return o
    fur('bearBody', (0, .004, .080), (.063, .054, .083), seg=24, rings=16, lump=.05, seed=1, shape=lambda p: (p.x * (1.08 - .16 * p.z), p.y * (1.05 - .18 * p.z), p.z))
    fur('bearHead', (0, -.004, .200), (.062, .056, .054), seg=24, rings=15, lump=.035, seed=2, shape=lambda p: (p.x * (1 - .06 * p.z), p.y, p.z))
    fur('bearMuz', (0, -.050, .188), (.0275, .021, .0210), PALE, seg=16, rings=10, lump=.02, seed=3)
    for s in (-1, 1):
        fur('bearEar', (s * .0465, .004, .2425), (.0215, .0100, .0205), FUR if s < 0 else '#6f8f86', rot=(0, s * .45, 0), seg=16, rings=9, seed=4, shape=lambda p: (p.x, p.y + .5 * (p.x ** 2 + p.z ** 2) * -1 + .4, p.z))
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
    box('bearPatch', (.030, .0024, .030), (0, 0, 0), 'cloth', .0010, 2, parent=q, bake='V', tint='#b9402c', **k)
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
    bm.normal_update(); make('bearScarf', bm, 'knit', parent=M, uv=None, bake='V', smooth=80, **k)
    blob('bearKnot', (-.022, -.0470, .1420), (.0120, .0095, .0125), 'knit', M, seg=12, rings=8, lump=.1, **k)
    for s, ln, dx in ((0, .060, -.004), (1, .046, .012)):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); pts = [((-.022 + dx * t * 1.4), -.0500 - .0085 * math.sin(math.pi * min(1, t * 1.1)) - s * .003 - .004 * t, .1400 - ln * t) for t in [i / 7 for i in range(8)]]
        rr = [[bm.verts.new((p[0] + sx * (.0085 + .003 * i / 7), p[1] + sy * .0022 + .0016 * abs(sx), p[2])) for sx, sy in ((-1, -1), (0, -1.25), (1, -1), (1, 1), (0, 1), (-1, 1))] for i, p in enumerate(pts)]
        for i in range(7):
            for j in range(6):
                f = bm.faces.new((rr[i][j], rr[i][(j + 1) % 6], rr[i + 1][(j + 1) % 6], rr[i + 1][j]))
                for lp, (u, v) in zip(f.loops, ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))):
                    lp[l].uv = (u * .010, v * ln / 7)
        bm.faces.new(rr[-1]); bm.normal_update(); make('bearTail', bm, 'knit', parent=M, uv=None, bake='V', smooth=60, **k)
        for i in range(5):
            p = Vector((pts[-1][0] + (i - 2) * .0046, pts[-1][1], pts[-1][2])); tube('bearFringe', [p, p + Vector((0, -.001, -.010))], .0012, 'knit', 4, parent=M, bake='V', tint='#e6f0ee', **k)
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
    # The bear sits on whatever the bedding came to under it, leaning back on the far pillow
    B = np.load(os.path.dirname(os.path.abspath(__file__)) + '/bedding.npz'); x, y = 2.035, 1.455
    z = max(np.percentile(q[:, 2], 85) for q in (v[(np.hypot(v[:, 0] - x, v[:, 1] - y) < .07)] for v in (B['duvet_v'], B['turn_v'])) if len(q))
    bear(T((x, y, float(z) - .004)) @ R(-.42) @ R(-.20, 'X'))
