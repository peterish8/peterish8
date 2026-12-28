"""Hangs the cloth of the far side with Blender's solver and keeps the settled shapes.

The room build only reads far_cloth.npz, so it stays quick. Run this again after changing a pattern:
    python far_cloth.py [jacket,tote,silk]
Patterns are flat, in metres, y up from the hem, and stay the UV of the cloth, so seams, pockets and buttons
can be laid out on the pattern and land on the folds. Room axes: the front wall is y = 0 here, y out of it.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = HERE + '/far_cloth.npz'; sys.path.insert(0, HERE)


def fill(outline, step, seed=1):
    """Even triangles inside an outline. Returns points and triangles; the first points are the outline."""
    rng = np.random.default_rng(seed)
    P = [np.array(p) for p in outline]; edge = []
    for a, b in zip(P, P[1:] + P[:1]):
        n = max(1, round(np.linalg.norm(b - a) / step))
        edge += [a + (b - a) * i / n for i in range(n)]
    E = np.array(edge); lo, hi = E.min(0), E.max(0); pts = []; h = step * .866
    nxt = np.roll(E, -1, 0)
    for j in range(int((hi[1] - lo[1]) / h) + 1):
        for i in range(int((hi[0] - lo[0]) / step) + 2):
            p = np.array([lo[0] + (i + .5 * (j % 2)) * step, lo[1] + j * h]) + rng.uniform(-.08, .08, 2) * step
            t = np.clip(((p - E) * (nxt - E)).sum(1) / np.maximum(((nxt - E) ** 2).sum(1), 1e-12), 0, 1)
            if np.linalg.norm(p - (E + (nxt - E) * t[:, None]), axis=1).min() < step * .62:
                continue
            c = (E[:, 1] > p[1]) != (nxt[:, 1] > p[1])
            if (c & (p[0] < (nxt[:, 0] - E[:, 0]) * (p[1] - E[:, 1]) / np.where(c, nxt[:, 1] - E[:, 1], 1) + E[:, 0])).sum() % 2:
                pts.append(p)
    V = [Vector(p) for p in E] + [Vector(p) for p in pts]
    v, _, f, *_ = delaunay_2d_cdt(V, [], [list(range(len(E)))], 1, 1e-6)
    return np.array([list(p) for p in v]), [list(q) for q in f], len(E)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def solid(cx, cy, cz, sx, sy, sz, bev=.004, fr=8, thick=.004):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    if bev: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=2, profile=.5, affect='EDGES')
    me = bpy.data.meshes.new('c'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('c', me); o.location = (cx, cy, cz); bpy.context.scene.collection.objects.link(o)
    o.modifiers.new('c', 'COLLISION'); o.collision.thickness_outer = thick; o.collision.cloth_friction = fr; o.collision.damping = .8
    return o


def ball(c, r, thick=.004):
    me = bpy.data.meshes.new('b'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    for v in bm.verts: v.co = Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
    bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('b', me); o.location = c; bpy.context.scene.collection.objects.link(o)
    o.modifiers.new('c', 'COLLISION'); o.collision.thickness_outer = thick
    return o


def settle(V, F, pins, frames, stiff=None, mass=.3, bend=1.2, tension=30, own=.004, damp=1.5, quality=8, pressure=0, name='cloth', rub=8, sew=(), stiffer=40):
    """Run the solver. pins: indexes held still."""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in V], [tuple(q) for q in sew], F); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('cl', 'CLOTH'); s = m.settings; k = m.collision_settings
    s.quality = quality; s.mass = mass; s.air_damping = damp
    s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = tension * .4; s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = 12; s.shear_damping = 8; s.bending_damping = .8
    if pins:
        g = o.vertex_groups.new(name='pin'); g.add(list(pins), 1, 'ADD'); s.vertex_group_mass = 'pin'; s.pin_stiffness = 2
    if stiff:
        g = o.vertex_groups.new(name='stiff')
        for i, w in stiff.items(): g.add([i], w, 'REPLACE')
        s.vertex_group_bending = 'stiff'; s.bending_stiffness_max = bend * stiffer
    if sew:
        s.use_sewing_springs = True; s.sewing_force_max = 6
    if pressure:
        s.use_pressure = True; s.uniform_pressure_force = pressure
    k.use_collision = True; k.distance_min = .003; k.friction = rub; k.collision_quality = 4
    k.use_self_collision = own > 0; k.self_distance_min = own or .003; k.self_friction = 6
    m.point_cache.frame_end = frames + 2
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = frames + 2
    for f in range(1, frames + 1):
        sc.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    R = np.empty(len(V) * 3, np.float32); e.vertices.foreach_get('co', R)
    return R.reshape(-1, 3)


# ---- The jacket: an unlined canvas chore coat, two fronts and a back, hung by its loop
J = dict(neck=.082, sh=(.232, .672), cuff=((.560, .235), (.452, .150)), pit=(.278, .430), hem=(.290, 0), top=.720, drop=.10, bdrop=.020, lap=.022)


BEND = 1.2e-6


def jacket(step=.0118):
    reset()
    j = J; side = [(j['hem'][0], 0), j['pit'], j['cuff'][1], j['cuff'][0], j['sh'], (j['neck'], j['top'])]
    arc = lambda x0, z0, x1, z1, n: [(x1 + (x0 - x1) * math.cos(a), z0 + (z1 - z0) * math.sin(a)) for a in [math.pi / 2 * i / n for i in range(1, n)]]
    # Half fronts run past the middle by the lap; the back is one piece
    front = [(-j['lap'], 0)] + side + arc(j['neck'], j['top'], -j['lap'], j['top'] - j['drop'], 6) + [(-j['lap'], j['top'] - j['drop'])]
    nb = arc(j['neck'], j['top'], 0, j['top'] - j['bdrop'], 5) + [(0, j['top'] - j['bdrop'])]
    back = side + nb + [(-x, z) for x, z in nb[:-1][::-1]] + [(-x, z) for x, z in side[::-1]]
    fp, ff, fe = fill(front, step, 1); bp, bf, be = fill(back, step, 2)
    # Seams are where a front outline point sits on a back outline point
    onside = lambda p: any(np.linalg.norm(np.cross(np.append(np.array(b) - a, 0), np.append(p - a, 0))) / np.linalg.norm(np.array(b) - a) < 1e-5 and -1e-6 <= np.dot(p - a, np.array(b) - a) <= np.dot(np.array(b) - a, np.array(b) - a) + 1e-6
                           for a, b in (tuple(map(np.array, s)) for s in ((side[0], side[1]), (side[1], side[2]), (side[3], side[4]), (side[4], side[5]))))
    def lift(p):
        """How far a flat piece starts from the seam plane: a softly filled coat."""
        return .016 + .030 * max(0, 1 - (abs(p[0]) / .30) ** 2)
    UV, V, piece, F = [], [], [], []
    def add(P, E, tris, sgn, mir, k):
        idx = []
        for i, p in enumerate(P):
            q = (p[0] * mir, p[1])
            seam = i < E and onside(p if mir > 0 else p)
            if seam and k:
                d = np.linalg.norm(np.array(UV[:nback]) - q, axis=1); b = int(d.argmin())
                if d[b] < 1e-4: idx.append(b); continue
            y = 0 if seam else sgn * lift(p) + (.006 * k if sgn > 0 and p[0] < .03 else 0)
            idx.append(len(V)); V.append((q[0], .062 + y, q[1])); UV.append(q); piece.append(k)
        for t in tris:
            t = [idx[i] for i in t]; F.append(t[::-1] if (mir < 0) != (sgn < 0) else t)
        return idx
    # seam test for the back's left half needs the mirrored point
    os_ = onside; onside = lambda p: os_(np.array([abs(p[0]), p[1]]))
    add(bp, be, bf, -1, 1, 0); nback = len(V)
    R = add(fp, fe, ff, 1, 1, 1); L = add(fp, fe, ff, 1, -1, 2)
    # The neckline, from one front edge round the back to the other. The collar is laid on it afterwards
    neckline = lambda idx, keep: [i for i in idx if keep(UV[i])]
    nk = lambda p, z0: abs(p[0]) <= j['neck'] + 1e-6 and p[1] >= z0 - 1e-6
    ell = lambda p, z0, xc: abs(((p[0] - xc) / (j['neck'] - xc)) ** 2 + ((p[1] - j['top']) / (j['top'] - z0)) ** 2 - 1) < .02
    fr = sorted({i for i in R[:fe] if nk(UV[i], j['top'] - j['drop']) and ell(UV[i], j['top'] - j['drop'], -j['lap']) and UV[i][0] >= .012}, key=lambda i: UV[i][0])
    fl = sorted({i for i in L[:fe] if nk(UV[i], j['top'] - j['drop']) and ell((-UV[i][0], UV[i][1]), j['top'] - j['drop'], -j['lap']) and UV[i][0] <= -.012}, key=lambda i: UV[i][0])
    bk = sorted({i for i in range(be) if nk(UV[i], j['top'] - j['bdrop']) and ell((abs(UV[i][0]), UV[i][1]), j['top'] - j['bdrop'], 0)}, key=lambda i: -UV[i][0])
    ring = fr + [i for i in bk if i not in fr and i not in fl] + sorted(fl, key=lambda i: -UV[i][0])
    # Lift so the back of the neck sits under the peg
    hang = [i for i in bk if abs(UV[i][0]) < .046]
    zc = j['top'] - j['bdrop']
    V = [(x, y, z - zc) for x, y, z in V]
    # Bring the loop's ends together under the peg, let the arms fall forward a little, and do up two buttons
    from drape import drape, box
    P, uv, pc = np.array(V), np.array(UV, float), np.array(piece); P[:, 1] += .004; T = np.array(tris(F)['tri'])
    near = lambda idx, x, z: min(idx, key=lambda i: math.dist(UV[i], (x, z)))
    sew = np.array([(near(L, x, z + e), near(R, x, z + e)) for z in (.30, .42) for x in (-.012, .012) for e in (-.012, .012)])
    seg = [tuple(np.array(q, float) for q in s) for s in ((side[0], side[1]), (side[1], side[2]), (side[3], side[4]), (side[4], side[5]))]; q = np.abs(uv * [1, 0]) + uv * [0, 1]
    edge = np.min([np.linalg.norm(q - (a + (b - a) * np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)[:, None]), axis=1) for a, b in seg], 0)
    rng = np.random.default_rng(3); P[:, 1] += .004 * np.sin(P[:, 0] * 21 + P[:, 2] * 9 + 1) * (edge > .01)
    print('jacket', len(P), 'points', len(T), 'triangles', 'loop', hang, flush=True)
    # The yoke is two layers of canvas quilted together: it keeps the shoulders of the coat
    yoke = np.flatnonzero((uv[:, 1] > .56) & (np.abs(uv[:, 0]) < .235)); a, b = rng.choice(yoke, (2, 9000)); ok = (pc[a] == pc[b]) & (np.linalg.norm(uv[a] - uv[b], axis=1) > .05); held = np.stack([a[ok], b[ok]], 1); far = np.linalg.norm(uv[a[ok]] - uv[b[ok]], axis=1) * .90
    # Canvas does not crease finer than a thumb: threads that run on a few centimetres hold it out
    long = []
    for i in range(len(P)):
        d = np.linalg.norm(uv - uv[i], axis=1); c = np.flatnonzero((pc == pc[i]) & (d > .036) & (d < .056)); long += [(i, j) for j in c[rng.permutation(len(c))[:7]]]
    long = np.array(long); more = (np.concatenate([sew, held, long]), np.r_[np.full(len(sew), .004), far, np.linalg.norm(uv[long[:, 0]] - uv[long[:, 1]], axis=1)], np.r_[np.full(len(sew), 1e-7), np.full(len(held), 6e-4), np.full(len(long), 5e-4)])
    wall = [box(-1, 1, -.3, 0, -2, 1, 0), box(-.35, .35, -.1, .020, -.030, .055, .004)]
    r = drape(P, T, lambda a, b: np.linalg.norm(uv[a] - uv[b], axis=1), wall, still=hang, pattern=np.column_stack([uv, pc, edge]), more=more,
              seconds=2.6, own=.0095, ownrub=.4, thick=.003, rub=.5, air=2.5, stretch=1.5e-7, bend=BEND, calm=.6)
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); m = np.bincount(E.ravel(), minlength=len(r))[:, None]; r = r.copy()
    for k in (.5, -.52) * 5:        # press out what is left of the solver's own grain, keeping the size of the folds
        t = np.zeros_like(r); np.add.at(t, E[:, 0], r[E[:, 1]]); np.add.at(t, E[:, 1], r[E[:, 0]]); r += k * (t / m - r)
    # Seams and borders run smoothly: they are three layers thick
    K, n_ = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0, return_counts=True); K = K[(n_ == 1) | ((edge[K] < 1e-4).all(1))]; m = np.bincount(K.ravel(), minlength=len(r))[:, None]
    for _ in range(5):
        t = np.zeros_like(r); np.add.at(t, K[:, 0], r[K[:, 1]]); np.add.at(t, K[:, 1], r[K[:, 0]]); r = np.where(m == 2, .5 * r + .5 * t / np.maximum(m, 1), r)
    r = r.astype(np.float32)
    return dict(co=r, uv=np.array(UV, np.float32), piece=np.array(piece, np.int8), **tris(F), hang=np.array(hang), neck=np.array(ring))


def tris(F):
    T = [[q[0], q[i], q[i + 1]] for q in F for i in range(1, len(q) - 1)]
    return dict(tri=np.array(T, np.int32))


# ---- The tote: two panels sewn on three sides, two straps meeting on the peg, a few things inside
def tote(step=.0125):
    reset()
    w, h = .30, .34
    nx, ny = round(w / step), round(h / step)
    V, UV, piece, F = [], [], [], []
    at = {}
    for s in (0, 1):
        for i in range(nx + 1):
            for k in range(ny + 1):
                rim = i in (0, nx) or k == 0
                if s and rim: at[s, i, k] = at[0, i, k]; continue
                u, v = i / nx, k / ny; y = 0 if rim else (1 if s else -1) * .016 * (1 - (2 * u - 1) ** 4) * (.4 + .6 * min(1, (1 - v) * 3 + .4))
                at[s, i, k] = len(V); V.append(((u - .5) * w, .055 + y, -.42 - (1 - v) * h)); UV.append((u, v)); piece.append(s)
        for i in range(nx):
            for k in range(ny):
                q = [at[s, i, k], at[s, i + 1, k], at[s, i + 1, k + 1], at[s, i, k + 1]]; F.append(q[::-1] if s else q)
    pins = []
    # Straps, three points wide, from the hem of each panel up over the peg
    m = 34
    for s in (0, 1):
        cols = [(round(nx * .24), 1), (round(nx * .76), -1)]
        rows = []
        for t in range(m + 1):
            a = t / m; ang = math.pi * a
            x = -math.cos(ang) * .078 * (1 - .0 * math.sin(ang)); z = -.42 + math.sin(ang) ** .8 * .37
            x = -.078 * math.copysign(abs(math.cos(ang)) ** .75, math.cos(ang))
            tn = Vector((math.sin(ang), 0, math.cos(ang) * 1.2)).normalized(); sd = Vector((-tn.z, 0, tn.x)) if 1 else None
            row = []
            for b in (-1, 0, 1):
                if t in (0, m):
                    row.append(at[s, (cols[0] if t == 0 else cols[1])[0] + (b if t == 0 else -b), ny]); continue
                p = Vector((x, .055 + (.010 if s else -.010) * (1 - math.sin(ang) * .5), z)) + sd * b * step
                row.append(len(V)); V.append(tuple(p)); UV.append((2 + (b + 1) * step, a * .74)); piece.append(2 + s)
            rows.append(row)
            if abs(t - m / 2) <= 1: pins += row
        for a, b in zip(rows, rows[1:]):
            for q in range(2): F.append([a[q], a[q + 1], b[q + 1], b[q]] if s else [a[q], b[q], b[q + 1], a[q + 1]])
    P = np.array(V)
    # The middle of each strap lies folded over the peg
    for i in pins:
        P[i] = (P[i][0] * .35, .050 + (P[i][1] - .055) * .8 + (P[i][2] + .05) * .3, -.004 + abs(P[i][0]) * -.1 + (piece[i] - 2) * .003)
    solid(0, -.02, -.4, 1.4, .04, 1.4, 0); solid(0, .017, -.722, 1.2, .034, .044)
    print('tote', len(P), 'points', flush=True)
    r = settle(P, F, pins, 100, None, mass=.32, bend=1.4, tension=45, own=.004, damp=2.0, pressure=.30)
    return dict(co=r, uv=np.array(UV, np.float32), piece=np.array(piece, np.int8), **tris(F))


# ---- A silk square over the front edge of the storage. y = 0 is the edge, z = 0 its top
def silk(n=42, w=.30):
    reset()
    V, UV, F = [], [], []
    for i in range(n + 1):
        for k in range(n + 1):
            u, v = i / n - .5, k / n - .5; a = .92
            x, y = (u * math.cos(a) - v * math.sin(a)) * w, (u * math.sin(a) + v * math.cos(a)) * w
            r = math.hypot(x, y)
            V.append((x * .93, y * .96 + .012, .010 + .010 * (1 + math.sin(x * 62 + y * 14)) * (.4 + .6 * min(1, max(0, .10 - y) / .1)))); UV.append((i / n, k / n))
    for i in range(n):
        for k in range(n):
            a = i * (n + 1) + k; F.append([a, a + n + 1, a + n + 2, a + 1])
    solid(0, -.20, -.02, 1, .40, .04, .003, 60, .002)
    solid(0, -.022, -.45, 1, .04, .80, .003, 8, .002)
    hold = [i for i, p in enumerate(V) if p[1] < -.150]
    r = settle(np.array(V), F, hold, 80, None, mass=.10, bend=.05, tension=12, own=.0025, damp=2.0, rub=60)
    return dict(co=r, uv=np.array(UV, np.float32), **tris(F))


if __name__ == '__main__':
    import time
    D = dict(np.load(OUT)) if os.path.exists(OUT) else {}
    for n in (sys.argv[1] if len(sys.argv) > 1 else 'jacket,tote,silk').split(','):
        t = time.time(); r = globals()[n]()
        D = {k: v for k, v in D.items() if not k.startswith(n + '_')}
        for k, v in r.items():
            D[f'{n}_{k}'] = v.astype(np.float16) if k == 'uv' else v
        print(n, round(time.time() - t, 1), 's', r['co'].min(0), r['co'].max(0), len(r['tri']), 'triangles', flush=True)
        np.savez_compressed(OUT, **D)
    print(os.path.getsize(OUT) // 1000, 'kB')
