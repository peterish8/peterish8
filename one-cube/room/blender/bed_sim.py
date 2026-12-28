"""Bedding, simulated once and stored in bedding.npz, which room.py reads. Run again only when the bed changes size.

  python bed_sim.py [panels|pillows|cream|dark|front|cushions|throw|seat ...]     redo some pieces, or all of them

Every piece is real cloth, let go by the solver in drape.c: the pillows, the duvets and the floor cushion are sewn from two
layers and filled, and the headboard's panels are held at their seams, so seams pucker and folds find their own place.
"""
import bpy, bmesh, numpy as np, math, os, sys, time, random
from mathutils import Vector, Matrix, Euler, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drape import drape, box

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('BED_OUT', HERE + '/bedding.npz')
X0, X1, YF, YH = .98, 2.42, .0, 2.04            # the platform: sides, foot, back of the headboard
ZD, Z = .295, .50                               # top of the platform's deck, top of the mattress
MX0, MX1, MY0, MY1 = 1.075, 2.365, .105, 1.900  # the mattress
YB, ZB = 1.975, 1.10                            # the headboard's backing board: its front face, its top


def bag(nx, ny, place, stitched=lambda i, j: False, edge=True):
    """Two layers of cloth sewn together round the edge and wherever `stitched` says. Returns verts, quads, side, uv index."""
    idx, V, S, G = {}, [], [], []
    for s in (0, 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                sewn = i in (0, nx) or j in (0, ny) or stitched(i, j)
                if s and sewn:
                    idx[s, i, j] = idx[0, i, j]; continue
                idx[s, i, j] = len(V); V.append(place(i / nx, j / ny, 0 if sewn else (1 if s == 0 else -1))); G.append((i, j)); S.append(s)
    F, FS, FU = [], [], []
    for s in (0, 1):
        for j in range(ny):
            for i in range(nx):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if s:
                    c = c[::-1]
                F.append([idx[s, a, b] for a, b in c]); FS.append(s); FU.append(c)
    G = np.array([(s_, *g) for s_, g in zip(S, G)])
    return np.array(V, float), np.array(F), np.array(FS), np.array(FU, float), G


def sheet(nx, ny, place):
    V = np.array([place(i / nx, j / ny) for j in range(ny + 1) for i in range(nx + 1)])
    F = np.array([(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)])
    U = np.array([((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for j in range(ny) for i in range(nx)], float)
    return V, F, U


def settle(v, F, rounds=14, limit=.0042):
    """Let go of knots: where the solver has crushed cloth into creases sharper than cloth can hold, relax it. The rest stays."""
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0); n = np.bincount(e.ravel(), minlength=len(v))[:, None]
    def mean(a):
        q = np.zeros_like(a); np.add.at(q, e[:, 0], a[e[:, 1]]); np.add.at(q, e[:, 1], a[e[:, 0]]); return q / np.maximum(n, 1)
    v = v.copy()
    for _ in range(rounds):
        d = mean(v) - v; k = np.linalg.norm(d, axis=1, keepdims=True); w = mean(mean(np.clip((k - limit) / limit, 0, 1))); w[n[:, 0] < 4] *= .25; v += d * w * .8
    return v


def keep(D, name, v, F, U, S=None):
    D[name + '_v'], D[name + '_f'], D[name + '_u'] = v, F, U
    if S is not None:
        D[name + '_s'] = S
    print(name, len(F), v.min(0).round(3), v.max(0).round(3), flush=True)


# ---------------------------------------------------------------- the headboard

COLS, ROWS = 3, ((.300, .690), (.690, ZB))
PANEL = [(30, 16), (40, 36)]                    # cells across and up, lower and upper row


def panels(D):
    """Upholstery held at its seams, with more cloth than the frame needs: it bellies out and puckers where it is sewn."""
    w = (X1 - X0) / COLS
    for r, (z0, z1) in enumerate(ROWS):
        nx, ny = PANEL[r]
        for c in range(COLS):
            x0 = X0 + c * w; q = random.Random(c * 7 + r); ph = [q.uniform(0, 6.28) for _ in range(6)]
            def place(u, v):
                e = min(u * w, (1 - u) * w, v * (z1 - z0), (1 - v) * (z1 - z0))
                y = YB - .006 - .062 * min(1, e / .075) ** .55 - (.004 * math.sin(u * 17 + 5 * v + ph[0]) + .003 * math.sin(v * 23 - 7 * u + ph[1])) * min(1, e * 30)
                return Vector((x0 + u * w, y, z0 + v * (z1 - z0)))
            V, F, U = sheet(nx, ny, place); V = np.array([list(p) for p in V]); k = np.array([w / nx, (z1 - z0) / ny]); j, i = np.divmod(np.arange(len(V)), nx + 1); uv = np.stack([i, j], 1) * k
            still = (i == 0) | (i == nx) | (j == 0) | (j == ny); n = np.cross(V[F[0, 2]] - V[F[0, 0]], V[F[0, 3]] - V[F[0, 1]])
            v = drape(V, F, lambda a, b: np.hypot(*(uv[a] - uv[b]).T) * 1.085, [box(X0 - .2, X1 + .2, YB, YB + .2, 0, 1.4, 0)], still=still, press=26, gravity=9.8, thick=.002, bend=6e-6, stretch=4e-7, seconds=1.2, calm=.6, quads=F if n[1] < 0 else F[:, ::-1])
            keep(D, f'panel{r}{c}', v, F, U * k)


# ---------------------------------------------------------------- pillows and cushions

PIL = (44, 34)


def pillow(D, name, at, size, rot, seed, on=(), fat=.17, n=PIL, wedge=None, **k):
    """One stuffed bag, let go where it is told."""
    M = Matrix.Translation(at) @ Euler(rot, 'XYZ').to_matrix().to_4x4(); w, h = size; r = random.Random(seed); ph = [r.uniform(0, 6.28) for _ in range(4)]
    B = bag(*n, lambda u, v, s: M @ Vector(((u - .5) * w * .97, (v - .5) * h * .97, s * .024 + .004 * math.sin(u * 13 + ph[0]) * math.sin(v * 11 + ph[1]) + .003 * math.sin(u * 7 - v * 16 + ph[2]))))
    T = onto(D, on); T = [] if T is None else [T]
    if wedge:      # a slope stands in for the filling that lets a pillow hold itself up: foot (y, z), depth, height
        y, z, d, g = wedge; q = Matrix.Translation((at[0], y, 0)) @ Matrix.Rotation(rot[2], 4, 'Z'); a, b, c, d = (list(q @ Vector(p)) for p in ((-w * .55, 0, z), (w * .55, 0, z), (w * .55, d, z + g), (-w * .55, d, z + g))); T.append(np.array([(a, b, c), (a, c, d)], float))
    a = dict(press=34, tight=1.015, rub=1.5, bend=6e-6, stretch=4e-7, seconds=1.6, calm=.6, thick=.004, own=.012); a.update(k)
    full = lambda u, v: fat * (1 + .10 * math.sin(u * 5 + ph[0]) * math.sin(v * 4 + ph[1]))
    stuffed(D, name, *B, size, n, full, on=np.concatenate(T) if T else None, soft=min(size) * .42, **a)


def pillows(D):
    k = dict(wedge=(YB - .33, Z, .27, .34), tight=1.03, gravity=5, air=14, rub=5, seconds=1.1)
    pillow(D, 'pillowA', (MX0 + .325, YB - .245, Z + .24), (.66, .45), (.95, 0, .05), 1, fat=.19, **k)
    pillow(D, 'pillowB', (MX1 - .315, YB - .235, Z + .24), (.66, .45), (1.0, .03, -.04), 5, fat=.19, **k)


def pillow_c(D):
    """The cream one has slid down in front, over the folded cover."""
    pillow(D, 'pillowC', (MX1 - .37, 1.36, Z + .30), (.62, .42), (.78, .03, -.10), 8, ('dark',), fat=.17, rub=3, wedge=(1.36, Z + .06, .24, .22))


def cushions(D):
    k = dict(n=(32, 32), rub=5, gravity=5, air=16, seconds=.9)       # stopped as they come to lean, before they can slide
    pillow(D, 'cushion', (MX0 + .44, 1.37, Z + .285), (.44, .44), (1.08, .06, .14), 3, ('dark',), fat=.17, wedge=(1.37, Z + .055, .20, .40), **k)
    pillow(D, 'patch', (MX1 - .60, 1.14, Z + .28), (.40, .40), (1.02, -.10, -.20), 6, ('dark',), fat=.16, wedge=(1.14, Z + .06, .20, .36), **k)


# ---------------------------------------------------------------- the two duvets

# Both are stuffed bags. The cloth is a little longer than the filling, so it lies in soft folds between plump places
CREAM_, DARK_ = (1.89, 1.36), (2.04, 1.64)      # width across the bed, length along it
NC, ND = (105, 76), (118, 95)


BED = [box(MX0, MX1, MY0, MY1, Z - .24, Z, .045), box(X0, X1, YF - .012, YH, 0, .301, .008), box(X0 - .01, X1 + .01, YB - .055, YH, 0, ZB, .03), box(2.49, 3, -2, 3, -1, 3, 0), box(-3, 3, -3, 3, -1, 0, 0)]


def onto(D, names, cell=.012):
    """Triangles of finished pieces for the next one to lie on: only what can be seen from above, so nothing is caught between layers."""
    r = []
    for q in names:
        v, f = D[q + '_v'], D[q + '_f']; r += [v[f[:, [0, 1, 2]]], v[f[:, [0, 2, 3]]]]
    if not r:
        return None
    T = np.concatenate(r).astype(float); c = T.mean(1); g = np.floor(c[:, :2] / cell).astype(int); g -= g.min(0) - 1; top = np.full(g.max(0) + 2, -9.)
    np.maximum.at(top, tuple(g.T), c[:, 2]); q = top.copy()
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            q = np.maximum(q, np.roll(top, (i, j), (0, 1)))
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    return T[(c[:, 2] > q[tuple(g.T)] - .010 - .02 * (1 - n[:, 2])) & (n[:, 2] > -.1)]


def stuffed(D, name, V, F, S, U, G, size, n, fill, on=None, boxes=BED, soft=.10, press=14, tight=1.0, **k):
    """Let a stuffed bag go. fill(u, v): how far apart its two sides may stand."""
    nx, ny = n; w, h = size; c = np.array([w / nx, h / ny]); f = F[S == 0]; q = F[S == 1]
    if ((V[f].mean((0, 1)) - V[q].mean((0, 1))) * np.cross(V[f[:, 2]] - V[f[:, 0]], V[f[:, 3]] - V[f[:, 1]]).sum(0)).sum() < 0:     # faces look outwards
        F, U = F[:, ::-1], U[:, ::-1]
    uv = G[:, 1:] * c; i, j = G[:, 1], G[:, 2]
    e = np.minimum(np.minimum(i, nx - i) * c[0], np.minimum(j, ny - j) * c[1]); pat = np.stack([uv[:, 0], uv[:, 1], G[:, 0], e], 1)
    rest = lambda a, b: np.hypot(*(uv[a] - uv[b]).T) * tight
    top = {(a, b): q for q, (s, a, b) in enumerate(G) if not s}; pr = np.array([(top[a, b], q) for q, (s, a, b) in enumerate(G) if s]); q = pr[:, 0]
    t = np.array([fill(a, b) for a, b in G[q, 1:] / np.array([nx, ny])]) * np.minimum(1, (e[q] / soft) * (2 - np.minimum(1, e[q] / soft))) ** .5
    v = drape(V, F, rest, boxes, on, pairs=(pr, t * .0, np.maximum(t, .004)), pattern=pat, press=press, **k)
    keep(D, name, settle(v, F), F, U * c, S)


def folds(x, y, seed, runs):
    """How far slept-under cloth stands off flat: long soft folds, sharper on top than below. runs: (angle, wavelength, height)."""
    z = 0
    for i, (a, l, h) in enumerate(runs):
        t = (x * math.cos(a) + y * math.sin(a)) / l * math.pi + 1.5 * noise.noise(Vector((x * 1.9, y * 1.9, seed + i * 3))); z += h * (1 - 2 * abs(math.sin(t)) ** .8) * (.55 + .9 * noise.noise(Vector((x * 1.6 + 5, y * 1.6, seed + i * 5 + 1))))
    return z


def duvet(D, name, size, n, line, on=(), fill=.05, seed=1, runs=(), quilt=None, squeeze=.90, **k):
    """A stuffed cover laid along a line (y, z) from its first edge to its last, a little crowded, and let go."""
    w, h = size; nx, ny = n; L = np.array(line, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    at = lambda t: np.array([np.interp(t * d[-1], d, L[:, 0]), np.interp(t * d[-1], d, L[:, 1])]); ph = seed * 1.7
    def place(u, v, s):
        p = at(v); t = at(min(1, v + .02)) - at(max(0, v - .02)); t /= np.linalg.norm(t); x = MX1 + .055 - u * w * squeeze
        q = s * .012 + folds(x, v * d[-1], seed, runs)
        return Vector((x + .025 * math.sin(6 * v + ph) * u, p[0] - t[1] * q + .05 * (u - .5) * (1 - v), p[1] + t[0] * q))
    def f(u, v):
        t = fill * (1 + .45 * noise.noise(Vector((u * 4.5, v * 4.5, seed + 3))))
        if quilt:       # sewn through in a grid, so the down stands in soft boxes
            e = min(abs((u * quilt[0] + .5) % 1 - .5) * w / quilt[0], abs((v * quilt[1] + .5) % 1 - .5) * h / quilt[1]); t = min(t, .002 + t * min(1, e / .13) ** .8)
        return t
    stuffed(D, name, *bag(nx, ny, place), size, n, f, onto(D, on), **k)


def cream(D):
    """The cream one is bunched over the lower half and bulges past the end of the mattress."""
    z = Z + .11; duvet(D, 'cream', CREAM_, NC, [(YF + .005, z - .09), (.13, z), (1.02, z)], fill=.10, seed=2, runs=((1.05, .26, .055), (.45, .15, .020)), squeeze=.82, rub=2, press=8, bend=4e-6, seconds=1.8, calm=.6)


def dark(D):
    """The charcoal one has been thrown back: it lies across the bed and its head end is folded over, reverse side up."""
    z = float(np.percentile(D['cream_v'][:, 2], 99)) + .06; r = .045; y1 = 1.36
    fold = [(y1 + r * math.sin(a), z + r - r * math.cos(a)) for a in np.linspace(0, math.pi, 9)]
    duvet(D, 'dark', DARK_, ND, [(.40, z)] + fold + [(y1 - .32, z + 2 * r + .01)], ('cream',), fill=.095, seed=5, runs=((1.15, .25, .066), (.15, .19, .034), (2.0, .11, .012)), quilt=(5, 4), squeeze=.80, rub=2.2, press=11, bend=3e-6, seconds=1.8, calm=.6)


THROW, NT = (.88, 1.46), (60, 100)


def throw(D):
    """Heavy knit, thrown over the foot corner. It was gathered in the hand, so it lies in deep pleats and hangs past the deck."""
    nx, ny = NT; w, h = THROW; tri = onto(D, ('cream', 'dark')); top = tri[..., 2].max(); M = Matrix.Translation((1.355, .36, top + .06)) @ Matrix.Rotation(-.86, 4, 'Z')
    def place(u, v):
        a = 5 * math.pi * u + .9 * math.sin(3.1 * v + .4) + 1.2 * noise.noise(Vector((u * 2, v * 2.4, 3))); q = .56 + .24 * v
        return M @ Vector(((u - .5) * w * q + .02 * math.sin(2 * a), (v - .5) * h * .97, .060 * math.sin(a) * (1.1 - .4 * v) + .015 * math.sin(v * 15 - 4 * u)))
    V, F, U = sheet(nx, ny, place); V = np.array([list(p) for p in V]); c = np.array([w / nx, h / ny]); j, i = np.divmod(np.arange(len(V)), nx + 1); uv = np.stack([i, j], 1) * c
    v = drape(V, F, lambda a, b: np.hypot(*(uv[a] - uv[b]).T), BED, tri, pattern=np.concatenate([uv, np.zeros((len(uv), 1)), np.full((len(uv), 1), 9.)], 1), rub=1.3, own=.0145, ownrub=.6, thick=.008, bend=2.5e-6, shear=2e-5, seconds=1.8, calm=.6, air=3)
    keep(D, 'throw', v, F, U * c)


# ---------------------------------------------------------------- the cushion on the floor

NS = 54; TUFT = (18, 36)


def seat(D):
    """A big tufted floor cushion: the two sides are tied together at four points."""
    w = .78; ties = {(a, b) for a in TUFT for b in TUFT}; tie = lambda u, v: min(math.hypot(u * NS - a, v * NS - b) for a, b in ties)
    def place(u, v, s):
        e = min(u, 1 - u, v, 1 - v); return Vector(((u - .5) * w, (v - .5) * w, .10 + s * .055 * min(1, e / .12) ** .7 * min(1, .1 + tie(u, v) / 7) + .004 * noise.noise(Vector((u * 9, v * 9, 1)))))
    stuffed(D, 'seat', *bag(NS, NS, place, lambda i, j: (i, j) in ties), (w, w), (NS, NS), lambda u, v: .17 * min(1, .1 + tie(u, v) / 9), boxes=BED[-1:], press=26, tight=1.03, bend=6e-6, own=.012, rub=1.2, seconds=1.4, calm=.6)


# ---------------------------------------------------------------- for curtain_sim.py: Blender's own solver

def mesh(name, v, f):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f]); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def block(name, x0, x1, y0, y1, z0, z1, bevel=.01, seg=3, cuts=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=.5, affect='EDGES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def solid(o, thick=.004, friction=20, inner=.05):
    o.modifiers.new('c', 'COLLISION'); c = o.collision
    c.thickness_outer = thick; c.thickness_inner = inner; c.cloth_friction = friction; c.damping = .6; c.use_culling = False
    return o


def drop(o, frames, mass=.15, tension=15, shear=5, bend=.5, pressure=0, quality=8, self_=.004, damp=5, air=1, shrink=0, gravity=1, on=None, pins=None, fric=8, dist=.004):
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; c = m.collision_settings
    s.quality = quality; s.mass = mass; s.air_damping = air
    s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = shear; s.bending_stiffness = bend; s.bending_model = 'ANGULAR'
    s.tension_damping = s.compression_damping = s.shear_damping = damp; s.bending_damping = .5
    s.effector_weights.gravity = gravity; s.shrink_min = shrink
    if pressure:
        s.use_pressure = True; s.uniform_pressure_force = pressure
    c.use_collision = True; c.distance_min = dist; c.collision_quality = 4
    c.use_self_collision = self_ > 0; c.self_distance_min = max(self_, .001); c.self_friction = fric
    if pins is not None:
        g = o.vertex_groups.new(name='pin')
        for i, w in enumerate(pins):
            if w > 0:
                g.add([i], float(w), 'REPLACE')
        s.vertex_group_mass = 'pin'
    m.point_cache.frame_start = 1; m.point_cache.frame_end = frames + 5
    sc = bpy.context.scene; t = time.time()
    for f in range(1, frames + 1):
        sc.frame_set(f)
        if on:
            on(f, s)
        if f % 20 == 0:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); q = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get('co', q); q = q.reshape(-1, 3); print(o.name, f, round(time.time() - t, 1), 's', q.min(0).round(2), q.max(0).round(2), flush=True)
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg)
    v = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    o.modifiers.clear()
    o.data.vertices.foreach_set('co', v.ravel()); o.data.update()
    sc.frame_set(1)
    return v


PIECES = dict(panels=panels, pillows=pillows, cream=cream, dark=dark, front=pillow_c, cushions=cushions, throw=throw, seat=seat)
if __name__ == '__main__':
    D = {a: b for a, b in np.load(OUT).items()} if os.path.exists(OUT) else {}
    for k in sys.argv[1:] or PIECES:
        PIECES[k](D)
        np.savez_compressed(OUT, **{a: (np.round(b, 4).astype(np.float32) if b.dtype.kind == 'f' else b.astype(np.int32)) for a, b in D.items()})
