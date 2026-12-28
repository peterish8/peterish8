"""The bedroom and workspace, modelled in code. x right, y towards the back wall, z up."""
import bpy, bmesh, math, json, os
import numpy as np
from mathutils import Vector, Matrix, Euler
from lib import *
import lib

P = json.load(open(TEX + '/prints.json'))
W, D, H = 5.0, 4.2, 2.65          # room
WY0, WY1, WZ0, WZ1 = -0.35, 1.65, 0.88, 2.30   # window opening, in the left wall
DESK = .745
WHITE = tuple(P['white'])
solids = []                        # collision boxes: name, min, max


def solid(name, x0, x1, y0, y1, z0, z1, **k):
    solids.append(dict(name=name, min=[x0, y0, z0], max=[x1, y1, z1], **k))


def wob(P, f, seed):
    """Slow, even noise over the room, about -1..1. f is waves per metre."""
    k = np.random.default_rng(seed); a = 0
    for i in range(6):
        d = k.normal(size=3); d = d / np.linalg.norm(d) * f * k.uniform(.6, 1.6)
        a = a + np.sin(6.283 * (P @ d) + k.uniform(0, 6.28))
    return a / 2.6


def tone(ob, fn):
    """Dirt, sun-fade and wear: multiply the tint by fn(points in the room), one value or rgb per corner."""
    me = ob.data
    c = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', c)
    M = np.array(ob.matrix_world); P = c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi)
    a = me.color_attributes['col'].data
    q = np.empty(len(vi) * 4, np.float32); a.foreach_get('color', q); q = q.reshape(-1, 4)
    m = np.asarray(fn(P)); q[:, :3] = np.clip(q[:, :3] * (m[:, None] if m.ndim == 1 else m)[vi], 0, 1)
    a.foreach_set('color', q.ravel()); return ob


def bar(name, size, loc, mat, step=.10, bevel=.002, seg=1, **k):
    """A long box cut along its length, for pieces whose light is stored per vertex."""
    bm = cube(*size, bevel, seg)
    L = max(size); n = round(L / step) - 1
    if n > 0:
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > L * .6], cuts=n, use_grid_fill=True)
    return make(name, bm, mat, loc, **k)


def surround(name, y0, y1, z0, z1, prof, mat, x=0, step=.12, jitter=0, seed=0, closed=True, **k):
    """A mitred frame round an opening in a wall that faces x. prof is (inset from the opening, x)."""
    r_ = random.Random(seed)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    ny, nz = max(1, round((y1 - y0) / step)), max(1, round((z1 - z0) / step))
    cols = [(0, i / ny) for i in range(ny)] + [(1, i / nz) for i in range(nz)] + [(2, i / ny) for i in range(ny)] + [(3, i / nz) for i in range(nz)]
    def at(side, t, d):
        a, b, c, e = y0 + d, y1 - d, z0 + d, z1 - d
        return [(a + (b - a) * t, c), (b, c + (e - c) * t), (b - (b - a) * t, e), (a, e - (e - c) * t)][side]
    rows = []
    for q, (d, x_) in enumerate(prof):
        row = []
        for sd, t in cols:
            u = at(sd, t, d + (r_.uniform(-jitter, jitter) if q == len(prof) - 1 else 0)); row.append(bm.verts.new((x + x_, u[0], u[1])))
        rows.append(row)
    n = len(cols); run = [0]
    for a, b in zip(prof, prof[1:] + prof[:1]):
        run.append(run[-1] + math.dist(a, b))
    for q in range(len(prof) - (0 if closed else 1)):
        A, B = rows[q], rows[(q + 1) % len(prof)]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((A[i], A[j], B[j], B[i]))
            L = y1 - y0 if cols[i][0] % 2 == 0 else z1 - z0
            ua, ub = cols[i][1] * L, (cols[j][1] or 1) * L
            for lp, u in zip(f.loops, ((ua, run[q]), (ub, run[q]), (ub, run[q + 1]), (ua, run[q + 1]))):
                lp[l].uv = (u[0] + cols[i][0] * .37 + seed * .21, u[1] + cols[i][0] * .11 + seed * .13)
    bm.normal_update()
    if not closed and sum(f.normal.x * f.calc_area() for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return make(name, bm, mat, uv=None, recalc=closed, **k)


def architecture():
    from shell_extra import architecture as b
    b(solid)


def curtains():
    from shell_extra import curtain
    curtain(solid)


def blinds():
    from shell_extra import blinds as b
    b()


def slat_box(name, size, loc, bevel, seg, i):
    """Cut along its length, because its light is stored per vertex."""
    bm = cube(*size, bevel, seg)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=22, use_grid_fill=True)
    # Timber slats are never dead straight, and no two are the same colour
    r_ = random.Random(100 + i); b = r_.uniform(-.0011, .0011) if i < 27 else 0; t = r_.uniform(-.0008, .0008) if i < 27 else 0
    for v in bm.verts:
        q = v.co.y / size[1] * 2
        v.co.z += b * (1 - q * q) + t * q
    c = r_.uniform(.80, 1)
    make(name, bm, 'walnut', loc, grain='y', bake='S', slat=i, tint=(c, c * r_.uniform(.97, 1), c * r_.uniform(.93, 1)))


def shell():
    """Masonry behind the finishes. Never drawn: it only stops daylight leaking through joints in the bake."""
    a, b, c = W / 2 + .19, D / 2 + .19, H + .12
    y0, y1, z0, z1 = WY0 - .004, WY1 + .004, WZ0 - .004, WZ1 + .004
    bm = bmesh.new()
    def q(*v):
        bm.faces.new([bm.verts.new(p) for p in v])
    q((a, -b, -.12), (a, b, -.12), (a, b, c), (a, -b, c))
    for y in (-b, b):
        q((-a, y, -.12), (a, y, -.12), (a, y, c), (-a, y, c))
    for z in (-.12, c):
        q((-a, -b, z), (a, -b, z), (a, b, z), (-a, b, z))
    for u0, u1, w0, w1 in ((-b, y0, -.12, c), (y1, b, -.12, c), (y0, y1, -.12, z0), (y0, y1, z1, c)):
        q((-a, u0, w0), (-a, u1, w0), (-a, u1, w1), (-a, u0, w1))
    # Close the slot between masonry and reveal
    for p, r in (((y0, z0), (y1, z0)), ((y1, z0), (y1, z1)), ((y1, z1), (y0, z1)), ((y0, z1), (y0, z0))):
        q((-a, *p), (-a, *r), (-W / 2 - .02, *r), (-W / 2 - .02, *p))
    make('shell', bm, 'ceiling', bake='H')


def pose_blinds(closed):
    """Same formula as src/room.js, so baked light and live geometry agree."""
    for o in bpy.data.objects:
        if 'slat' in o.keys():
            i, n = o['slat'], 27
            up = WZ1 - .052 - i * .0048 - (.004 if i == n else 0)
            dn = WZ1 - .075 - i * ((WZ1 - WZ0 - .125) / n) - (.004 if i == n else 0)
            o.location.z = up + (dn - up) * closed
            o.rotation_euler = (0, (math.radians(-62) if i < n else 0) * closed, 0)


def leaf(name, L, w, mat, m, tint, curl=.5, fold=.25, n=7, **k):
    bm = bmesh.new()
    l = bm.loops.layers.uv.new('uv0')
    rows = []
    for i in range(n + 1):
        t = i / n
        hw = w * .5 * (math.sin(math.pi * min(1, t * .96 + .04)) ** .75) * (1 - .28 * t)
        a = curl * t
        y, z = L * (math.sin(a) / max(curl, 1e-3) if curl else t), L * ((1 - math.cos(a)) / max(curl, 1e-3) if curl else 0)
        rows.append([bm.verts.new((s * hw, y, -z + abs(s) * hw * fold)) for s in (-1, 0, 1)])
    for i in range(n):
        for s in range(2):
            f = bm.faces.new((rows[i][s], rows[i][s + 1], rows[i + 1][s + 1], rows[i + 1][s]))
            for lp, (a, b) in zip(f.loops, ((s, i), (s + 1, i), (s + 1, i + 1), (s, i + 1))):
                lp[l].uv = ((a - 1) * w * .5, b / n * L)
    bm.normal_update()
    return make(name, bm, mat, uv=None, recalc=False, bake='V', tint=tint, smooth=70, parent=m, **k)


GREENS = ['#4f7a3e', '#3f6b3b', '#5f8a45', '#345c37', '#6f9650']


def books(x, y, z, n, rz=0, seed=1, depth=.15, lean=True, idx=None, along=None):
    r = random.Random(seed)
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, 'Z')
    cx = 0
    for i in range(n):
        t = r.uniform(.018, .042); h = r.uniform(.17, .245); d = depth * r.uniform(.82, 1)
        k = (idx or range(12))[r.randrange(len(idx or range(12)))]
        a = 0
        if lean and i == n - 1:
            a = -.22; cx += .035
        m = M @ Matrix.Translation((cx + t / 2, 0, 0)) @ Matrix.Rotation(a, 4, 'Y')
        book(t, h, d, k, m)
        cx += t + .0012
    return cx


BOOKCOL = ['#b4491c', '#c9b79a', '#2c4f68', '#6d665d', '#4b2f22', '#d9782e', '#e6dcc9', '#2b2a2b', '#5d6248', '#8c3216', '#3a3837', '#a98a5e']        # as in desk_prints.py


def book(t, h, d, k, m, bake='A', **kw):
    """Spine faces -y. One cover folded round the pages: boards, a pressed hinge and a rounded back."""
    c = BOOKCOL[k]; b = .0024; r = min(.0045, t * .16)
    y0, y1 = -d / 2, d / 2
    out = [(t / 2, y1), (t / 2, y0 + .0125), (t / 2 - .0009, y0 + .0095), (t / 2 - .0002, y0 + .0065)] + [((t / 2) * math.sin(a), y0 + r - r * math.cos(a)) for a in [math.radians(q) for q in (72, 40, 0, -40, -72)]] + [(-t / 2 + .0002, y0 + .0065), (-t / 2 + .0009, y0 + .0095), (-t / 2, y0 + .0125), (-t / 2, y1)]
    inn = [(-t / 2 + b, y1), (-t / 2 + b, y0 + .0075), (t / 2 - b, y0 + .0075), (t / 2 - b, y1)]
    n = 6 if bake == 'V' else 1
    bm = bmesh.new()
    R = [[bm.verts.new((x, y, h * i / n)) for x, y in out + inn] for i in range(n + 1)]
    L = len(out) + len(inn)
    for A, B in zip(R, R[1:]):
        for i in range(L):
            j = (i + 1) % L; bm.faces.new((A[i], A[j], B[j], B[i]))
    # Ends as strips, so nothing concave has to be cut up later
    for q, flip in ((R[0], 1), (R[-1], 0)):
        o_, i_ = q[:len(out)], q[len(out):]
        for F in ([*o_[3:10], i_[1], i_[2]], [*o_[:4], i_[2], i_[3]], [*o_[9:], i_[0], i_[1]]):
            bm.faces.new(F[::-1] if flip else F)
    make('bookCover', bm, 'cloth', bake=bake, tint=c, parent=m, grain='z', smooth=50, **kw)
    # Pages sit back from the boards; the fore-edge is hollow
    pt = t - 2 * b - .0004; z0, z1 = .0032, h - .0032
    P_ = [(-pt / 2, y0 + .0075), (-pt / 2, y1 - .0035), (-pt / 4, y1 - .0052), (pt / 4, y1 - .0052), (pt / 2, y1 - .0035), (pt / 2, y0 + .0075)]
    bm = bmesh.new(); A, B = [[bm.verts.new((x, y, z)) for x, y in P_] for z in (z0, z1)]
    for i in range(6):
        j = (i + 1) % 6; bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(A[::-1]); bm.faces.new(B)
    make('bookPages', bm, 'paper', bake=bake, tint='#e3d5b4', parent=m, grain='z', **kw)
    # Printed title wraps the rounded back. In the sheet the spines lie on their side
    u0, v0, u1, v1 = json.load(open(TEX + '/printsDesk.json'))[f'spine{k}']
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); q = [(x * 1.004, y - .0003) for x, y in out[4:9]][::-1]; ln = 4
    g = [[bm.verts.new((x, y, h * (.0075 + .985 * i / n))) for x, y in q] for i in range(n + 1)]
    for i in range(n):
        for a in range(ln):
            f = bm.faces.new((g[i][a], g[i][a + 1], g[i + 1][a + 1], g[i + 1][a]))
            for lp, (e, j) in zip(f.loops, ((a, i), (a + 1, i), (a + 1, i + 1), (a, i + 1))):
                lp[l].uv = (u1 - (u1 - u0) * j / n, v0 + (v1 - v0) * (q[e][0] / t / 1.004 + .5))
    bm.normal_update()
    make('bookSpine', bm, 'printDesk', parent=m, uv=None, recalc=False, bake=bake, smooth=60, **kw)


def stack(x, y, z, n, seed, rz=0, bake='A', w=.145, h=.215):
    r = random.Random(seed)
    for i in range(n):
        t = r.uniform(.016, .034)
        s = r.uniform(.84, 1)
        m = Matrix.Translation((x, y, z + t / 2)) @ Matrix.Rotation(rz + r.uniform(-.22, .22), 4, 'Z') @ Matrix.Rotation(-math.pi / 2, 4, 'Y') @ Matrix.Translation((0, 0, -h * s / 2)) @ Matrix.Rotation(0, 4, 'Z')
        book(t, h * s, w * s, r.randrange(12), m, bake)
        z += t + .0008
    return z


def speedcube(x, y, z, s, rz, faces, name='cube', bake='V', tilt=(0, 0), fine=None, twist=None):
    """26 rounded pieces round a core, with inset tiles. `faces` is 54 colour indexes or None for live.
    The top and bottom layers are never quite square to the middle one. Only the cube on the desk is seen from close by."""
    M = Matrix.Translation((x, y, z)) @ Euler((tilt[0], tilt[1], rz)).to_matrix().to_4x4()
    c = s / 3
    fine = faces is None if fine is None else fine
    if twist is None:
        q = random.Random(name); twist = (q.uniform(-.06, .06), 0, q.uniform(-.06, .06))
    turn = [Matrix.Rotation(a, 4, 'Z') for a in twist]
    bm = cube(s * .90, s * .90, s * .90, 0)
    for i in range(3):
        for j in range(3):
            for k in range(3):
                if (i, j, k) == (1, 1, 1):
                    continue
                q = cube(c * .972, c * .972, c * .972, c * (.13 if fine else .10), 2 if fine else 1, ((i - 1) * c, (j - 1) * c, (k - 1) * c))
                q.transform(turn[k])
                me = bpy.data.meshes.new('t'); q.to_mesh(me); q.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bm.normal_update()
    make(name + 'Body', bm, 'absDark', bake=bake, parent=M, recalc=False)
    ax = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0), (0, -1, 0)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1))]
    same = {}
    for f, (n, u, v) in enumerate(ax):
        n, u, v = Vector(n), Vector(u), Vector(v)
        for a in range(3):
            for b in range(3):
                i = f * 9 + (2 - b) * 3 + a
                live = faces is None
                bm = bmesh.new() if live else same.setdefault(faces[i], bmesh.new())
                at = n + u * (a - 1) + v * (b - 1); T_ = turn[round(at.z) + 1]
                ctr = n * (s / 2 - c * .014) + u * (a - 1) * c + v * (b - 1) * c
                lay = [(.88, -.010, .15), (.88, .012, .15), (.835, .030, .13)] if fine else [(.87, -.010, .13), (.845, .024, .12)]
                R = [[bm.verts.new(T_ @ (ctr + u * p[0] + v * p[1] + n * c * h)) for p in rrect(c * w, c * w, c * r, 4 if fine else 1)] for w, h, r in lay]
                for A, B in zip(R, R[1:]):
                    for q in range(len(A)):
                        p = (q + 1) % len(A)
                        bm.faces.new((A[q], A[p], B[p], B[q]))
                bm.faces.new(R[-1])
                if live:
                    bm.normal_update()
                    make(name + 'Tile', bm, 'gloss', bake=bake, parent=M, smooth=50, tint='#ffffff', sticker=i)
    for k, bm in same.items():
        bm.normal_update()
        make(name + 'Tile', bm, 'gloss', bake=bake, parent=M, smooth=30, tint=CUBEC[k])


CUBEC = ['#e92722', '#fffef9', '#00b56a', '#ff7011', '#ffdb16', '#176aed']


def desk():
    """A thick slab of glued-up timber on a black steel frame and a charcoal pedestal with walnut fronts."""
    from shapes import skin, along_y, carve, above, sculpted
    D3 = json.load(open(TEX + '/printsDesk.json'))
    x0, x1, y0, y1 = -2.24, -.46, 1.36, 2.075
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    # Top: square edges, just eased. A real hole for the cables. Its own print carries the few marks of use
    T = .058
    ring = lambda z, g, r: [Vector((cx + p[0], cy + p[1], DESK + z)) for p in rrect(w - 2 * g, d - 2 * g, r, 2)]
    bm = skin([ring(-T, .0026, .003), ring(-T + .0026, 0, .004), ring(-.0030, 0, .004), ring(-.0009, .0009, .0036), ring(0, .0034, .003)])
    bm, hole_ = carve(bm, [above(-1.085, 1.985, DESK, .044, .044, .0215, .07, .0004, 5)])
    u0, v0, u1, v1 = D3['desk']; l = bm.loops.layers.uv.new('uv0'); k = (u1 - u0) / 1.78
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.x) > .99], context='FACES')
    for f in bm.faces:
        for lp in f.loops:
            c = lp.vert.co; n = f.normal; drop = DESK - c.z
            # The grain runs over the edge and down the front, staying inside its own part of the sheet
            y = c.y + (drop if n.y < -.3 else -drop if n.y > .3 else 0)
            lp[l].uv = (u0 + (min(max(c.x, x0 + .004), x1 - .004) - x0) * k, v1 - (y1 - min(max(y, y0 + .004), y1 - .004)) * k)
    make('deskTop', bm, 'deskTop', uv=None, smooth=50, recalc=False)
    make('deskHole', hole_, 'oak', bake='V', recalc=False)
    for s in (-1, 1):         # sawn ends show how it was glued up
        panel('deskEnd', d - .008, T - .0056, 'printDesk', (cx + s * w / 2, cy, DESK - T / 2 - .0002), (0, 0, s * math.pi / 2), uv=D3['endgrain'], nx=10, bake='V', tint='#fff4e2')
    # A check at the right end, kept from running by a walnut key; another key at the left
    for x, y, a in ((-.532, 1.668, .04), (-.590, 1.672, -.05), (-2.168, 1.640, .03)):
        M = Matrix.Translation((x, y, DESK + .0002)) @ Matrix.Rotation(a, 4, 'Z')
        bm = bmesh.new(); h_, q_, e_ = .034, .0065, .0165
        bm.faces.new([bm.verts.new((p[0], p[1], 0)) for p in ((-e_, -h_), (e_, -h_), (q_, 0), (e_, h_), (-e_, h_), (-q_, 0))]); make('deskKey', bm, 'walnut', parent=M, bake='V', recalc=False, grain='y', tint='#a88c78')
    P_ = [(x1 - .004, .0016), (-.500, .0014), (-.548, .0011), (-.600, .0008), (-.660, .0005), (-.725, .0001)]; r = random.Random(3); bm = bmesh.new()
    y_ = [1.670 + r.uniform(-.0016, .0016) for _ in P_]; A = [bm.verts.new((p[0], q - p[1], 0)) for p, q in zip(P_, y_)]; B = [bm.verts.new((p[0], q + p[1], 0)) for p, q in zip(P_, y_)]
    for i in range(len(P_) - 1): bm.faces.new((A[i + 1], A[i], B[i], B[i + 1]))
    make('deskCheck', bm, 'black', (0, 0, DESK + .0001), bake='V', recalc=False)
    # Steel: an end frame on the left, a stretcher at the back
    sx = x0 + .105
    sculpted('deskFrame', 'frame', 'blackSteel', loc=(sx, cy, (DESK - T) / 2), smooth=30)
    for sy in (-1, 1):
        lathe('deskFoot', [(0, .0004), (.0150, .0004), (.0155, .0030), (0, .0030)], 'black', (sx, cy + sy * .26, 0), 16, bake='V')
    px, pw = x1 - .31, .40
    box('deskRail', (px - pw / 2 - sx - .022, .024, .046), ((px - pw / 2 + sx + .022) / 2, y1 - .062, DESK - T - .024), 'blackSteel', .002, 1)
    for x in (-1.93, -1.52, -1.16):         # clips hold the lamp's and the fan's flex to it
        box('flexClip', (.012, .036, .0022), (x, y1 - .036, DESK - T - .0500 - .014), 'blackSteel', .0006, 1, bake='V'); box('flexClip', (.012, .0022, .030), (x, y1 - .0510, DESK - T - .0560), 'blackSteel', .0006, 1, bake='V')
    # Pedestal: a painted carcass on a plinth, with three drawers that really have gaps, rails and runners behind them
    fy, by, zb, zt = y0 + .052, y1 - .062, .060, DESK - T
    py, dep = (fy + by) / 2, by - fy
    for s in (-1, 1):
        box('pedSide', (.020, dep, zt - zb), (px + s * (pw / 2 - .010), py, (zb + zt) / 2), 'deskPaint', .0012, grain='z')
    box('pedBack', (pw - .040, .010, zt - zb), (px, by - .006, (zb + zt) / 2), 'deskPaint', 0, grain='z', bake='V')
    box('pedFloor', (pw - .040, dep - .012, .020), (px, py, zb + .010), 'deskPaint', .001, bake='V')
    box('plinth', (pw - .05, dep - .06, zb), (px, py + .012, zb / 2), 'absDark', .002, 1)
    rails = [zt - .010, zt - .010 - .146, zt - .010 - .146 - .196]
    for z in rails:
        box('pedRail', (pw - .040, .045, .016), (px, fy + .0245, z), 'deskPaint', .0010, 1)
    spans = [(rails[1] + .008, rails[0] - .008), (rails[2] + .008, rails[1] - .008), (zb + .020, rails[2] - .008)]
    fw, g = pw - .040 - .006, .003
    for i, (a, b) in enumerate(spans):
        z, h = (a + b) / 2, b - a - 2 * g
        yo = fy - .0014 - i * .0006
        o = dict(bake='V', live='mvDeskDrawer') if i == 0 else {}
        # One wide board of walnut runs down all three fronts, so the figure carries across the gaps
        bm = cube(fw, .020, h, .0014, 2)
        if i == 0: bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .2], cuts=7, use_grid_fill=True)
        lib.box_uv(bm, 'x', (.31, .12 + z)); make('drawer', bm, 'walnut', (px + (.0006, -.0008, .0004)[i], yo + .010, z), (0, (.0010, -.0012, .0008)[i], 0), uv=None, smooth=30, tint='#e6d6cc', **o)
        if i:
            box('drawerGap', (fw + .004, .004, b - a - .001), (px, fy + .030, z), 'black', 0, 1, bake='V')
        o = dict(bake='V', **({'live': 'mvDeskDrawer'} if i == 0 else {}))
        sculpted('drawerPull', 'pull', 'blackSteel', loc=(px, yo, z + h / 2 + .0001), smooth=30, **o)
    lib.pivot('mvDeskDrawer', (px, fy, sum(spans[0]) / 2))
    # Inside of the top drawer: oak box, worn bottom, and what ends up in a top drawer
    k = dict(bake='V', live='mvDeskDrawer'); a, b = spans[0]
    dz, dh, dl, dw = a + .010, .094, .440, pw - .040 - .022
    yf = fy + .018
    for s in (-1, 1):
        bm = cube(.011, dl, dh, .0012, 1); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .2], cuts=8, use_grid_fill=True)
        make('ddSide', bm, 'oak', (px + s * (dw / 2 - .0055), yf + dl / 2, dz + dh / 2), grain='y', **k)
    make('ddBack', cube(dw - .022, .010, dh - .012, .001, 1), 'oak', (px, yf + dl - .006, dz + dh / 2 - .004), **k)
    bm = grid(dw - .022, dl - .012, 8, 12)
    make('ddFloor', bm, 'oak', (px, yf + dl / 2 - .004, dz + .010), uv='box', recalc=False, tint='#f3e2c6', **k)
    from desk_extra import drawer_things
    drawer_things(px, yf, dz + .0102, dw - .022, k)
    solid('desk', x0, x1, y0, y1, .64, DESK)
    solid('pedestal', px - pw / 2, px + pw / 2, y0 + .05, y1, 0, .65)
    solid('deskLegs', sx - .03, sx + .03, cy - .30, cy + .30, 0, .65)


def computer():
    import computer as c; c.build()


def props():
    T = DESK
    # The physical cube mirrors the one on the screen
    speedcube(-.945, 1.80, T + .0287, .057, math.radians(24), None, 'deskCube', twist=(.035, 0, -.055))
    # Small digital clock: a tribute to Clockit
    C = Matrix.Translation((-.685, 1.80, T)) @ Matrix.Rotation(math.radians(-14), 4, 'Z')
    loft('clockBody', [(-.0310, .1440, .0600, .013, .0375), (-.0345, .1500, .0660, .0140, .0375), (-.0365, .1540, .0700, .016, .0375), (.030, .154, .070, .016, .0375), (.034, .146, .062, .014, .0375)], 'walnut', (0, 0, 0), parent=C, bake='B')
    loft('clockFace', [(-.0300, .1420, .0580, .012, .0375), (-.0370, .1400, .0560, .011, .0375), (-.0384, .1370, .0530, .0095, .0375)], 'black', (0, 0, 0), parent=C, bake='V', cap=(True, True))
    for s in (-1, 1):
        lathe('clockFoot', [(0, .0030), (.0060, .0030), (.0070, .0010), (.0066, 0), (0, 0)], 'black', (s * .055, .018, 0), 12, parent=C, bake='V'); lathe('clockFoot', [(0, .0030), (.0060, .0030), (.0070, .0010), (.0066, 0), (0, 0)], 'black', (s * .055, -.020, 0), 12, parent=C, bake='V')
    for i in range(3):
        lathe('clockBtn', [(0, .0018), (.0052, .0016), (.0060, .0006), (.0062, -.002)], 'brass', (.022 + i * .017, .004, .0725), 14, parent=C, bake='V')
    panel('clock', .130, .046, 'black', (0, -.0389, .037), parent=C, bake='N', live='clock')
    import desk_extra; desk_extra.on_desk()
    import nook; nook.build()
    # The showcase: a slim black frame, glazed, with a black light over it. `art` is painted live
    from shapes import sculpted, tone as tint
    y = D / 2; fx, fz, w2, h2 = .14, 1.60, .594, .774
    prof = [(0, .0145), (-.034, .0145), (-.0362, .0125), (-.0365, .0100), (-.0365, .0015), (-.0350, 0), (-.0180, -.0004), (-.0110, -.0030), (-.0090, -.0040)]        # depth, distance out from the picture
    bm = bmesh.new()
    rings = [[bm.verts.new((c[0] * (w2 / 2 + p[1]), p[0], c[1] * (h2 / 2 + p[1]))) for p in prof] for c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        A, B = rings[i], rings[(i + 1) % 4]
        for j in range(len(prof) - 1):
            bm.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
    bm.normal_update()
    make('frame', bm, 'blackSteel', (fx, y - .001, fz), smooth=30)
    panel('art', w2, h2, 'print', (fx, y - .013, fz), bake='N', live='art')
    panel('artGlass', w2, h2, 'print', (fx, y - .0165, fz), bake='N', live='glass')
    lz = fz + .42; ly = y - .160
    lathe('picRose', [(0, .0085), (.0200, .0085), (.0235, .0070), (.0240, .0040), (.0240, 0)], 'blackSteel', (fx, y, lz + .040), 28, (math.pi / 2, 0, 0), bake='V')
    tube('picArm', curve([(fx, y - .006, lz + .040), (fx, y - .060, lz + .052), (fx, y - .125, lz + .064), (fx, ly, lz + .049)], 16), .0048, 'blackSteel', 10, bake='V')
    o = sculpted('picShade', 'trough', 'iron', loc=(fx, ly, lz + .0345), rot=(.14, 0, 0), bake='V', smooth=40)
    tint(o, lambda c, n: lin('#f2e6cf') if c.y * n.y + c.z * n.z < 0 and abs(c.x) < .1625 else lin('#1b1a19'))
    tube('picBulb', [(fx - .135, y - .157, lz + .0285), (fx + .135, y - .157, lz + .0285)], .0070, 'shade', 10, bake='N', live='bulbPic')

    # Posters
    def poster(name, k, loc, rz, w, h, col='absDark'):
        M = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, 'Z')
        for s in (-1, 1):
            box('pf', (.018, .016, h + .036), (s * (w / 2 + .009), -.008, 0), col, .002, 1, parent=M, grain='z')
            box('pf', (w + .036, .016, .018), (0, -.008, s * (h / 2 + .009)), col, .002, 1, parent=M)
        panel(name, w, h, 'print', (0, -.007, 0), uv=P[k], parent=M)


def chair():
    """Bent walnut ply on a black steel frame, with a buttoned-down wool pad."""
    from shapes import turned, tone, mix, screw
    M = Matrix.Translation((-.70, .93, 0)) @ Matrix.Rotation(math.radians(148), 4, 'Z')
    s = .447
    def ply(name, at, nx, ny, t, **k):
        """A veneered shell: two faces and an edge that shows its layers. at(u, v) -> point, u and v from -1 to 1."""
        P_ = [[at(-1 + 2 * i / nx, -1 + 2 * j / ny) for i in range(nx + 1)] for j in range(ny + 1)]
        N_ = [[((P_[j][min(i + 1, nx)] - P_[j][max(i - 1, 0)]).cross(P_[min(j + 1, ny)][i] - P_[max(j - 1, 0)][i])).normalized() for i in range(nx + 1)] for j in range(ny + 1)]
        for sg in (1, -1):
            bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g_ = [[bm.verts.new(P_[j][i] + N_[j][i] * t / 2 * sg) for i in range(nx + 1)] for j in range(ny + 1)]
            for j in range(ny):
                for i in range(nx):
                    q = (g_[j][i], g_[j][i + 1], g_[j + 1][i + 1], g_[j + 1][i]); f = bm.faces.new(q if sg > 0 else q[::-1])
                    for lp in f.loops:
                        a, b = next((a, b) for b in (j, j + 1) for a in (i, i + 1) if g_[b][a] is lp.vert); lp[l].uv = (.21 + .20 * (2 * b / ny), .30 + .22 * (2 * a / nx))
            bm.normal_update(); make(name, bm, 'walnut', parent=M, uv=None, recalc=False, bake='V', smooth=60, **k)
        loop = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
        for a, b, tint in ((.5, .30, '#7d5a3e'), (.30, .10, '#e2c39a'), (.10, -.10, '#8a6547'), (-.10, -.30, '#e2c39a'), (-.30, -.5, '#7d5a3e')):
            bm = bmesh.new(); A, B = [[bm.verts.new(P_[j][i] + N_[j][i] * t * q) for i, j in loop] for q in (a, b)]
            for i in range(len(loop)): j = (i + 1) % len(loop); bm.faces.new((B[i], B[j], A[j], A[i]))
            bm.normal_update()
            c0 = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
            if sum((f.calc_center_median() - c0).dot(f.normal) for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            make(name + 'Edge', bm, 'oak', parent=M, bake='V', recalc=False, smooth=60, tint=tint)
    def soft(u, v, w, h, e=5.0):
        """A square with soft corners: u, v from -1 to 1."""
        k_ = (abs(u) ** e + abs(v) ** e) ** (1 / e) if u or v else 1; m_ = max(abs(u), abs(v)); f = m_ / k_ if k_ else 1
        return u * f * w / 2, v * f * h / 2
    def seat(u, v):
        x, y = soft(u, v, .438, .425); b = y / .2125
        return Vector((x, y, s + .016 * (x / .219) ** 2 * (1 - .4 * abs(b)) - .030 * max(0, -b - .55) ** 2 / .20 + .022 * max(0, b - .5) ** 2 / .25 - .006))
    ply('seat', seat, 16, 16, .0115)
    lean = .20
    def back(u, v):
        x, z = soft(u, v, .400, .205, 4.0); y = .245 - .060 * (x / .200) ** 2 + math.tan(lean) * z + .010 * (z / .1025) ** 2
        return Vector((x, y, .750 + z))
    ply('backrest', back, 16, 8, .0105)
    # Frame: each side is one bent rod for the back leg and back, one for the front leg and seat rail
    for sx in (-1, 1):
        rear = curve([(sx * .208, .262, .004), (sx * .200, .232, .14), (sx * .190, .196, .30), (sx * .184, .176, .41), (sx * .180, .172, .50), (sx * .170, .1880, .62), (sx * .1580, .2115, .700), (sx * .1555, .2220, .750), (sx * .1540, .2345, .800), (sx * .1535, .2400, .8200)], 28)
        tube('frameRod', rear, .0090, 'blackSteel', 10, parent=M, bake='V')
        fr = curve([(sx * .205, -.205, .004), (sx * .198, -.188, .15), (sx * .190, -.170, .32), (sx * .186, -.158, .396), (sx * .185, -.140, .4185), (sx * .184, -.110, .4250), (sx * .184, .040, .4250), (sx * .184, .172, .4250)], 24)
        tube('frameRod', fr, .0090, 'blackSteel', 10, parent=M, bake='V')
        for p in (rear[0], fr[0]):
            p = Vector(p); lathe('glide', [(0, 0), (.0100, 0), (.0118, .0020), (.0118, .0200), (.0100, .0225), (0, .0225)], 'absDark', (p.x, p.y, 0), 14, parent=M, bake='V')
        for z in (.700, .800):         # bolts through the back
            y = back(sx * .78, (z - .75) / .1025).y; screw((sx * .156, y - .0058, z), (0, -1, .2), .0052, M, turn=z * 9, mat='blackSteel')
    for y, z, w in ((-.120, .4245, .184), (.120, .4245, .184)):
        turned('frameBar', (-w, y, z), (w, y, z), [(0, .0075), (1, .0075)], 'blackSteel', 10, parent=M)
    # Seat pad: thick wool felt over foam, with a stitched edge
    C = M @ Matrix.Translation((.003, .002, s + .0010)) @ Matrix.Rotation(.045, 4, 'Z')
    ex = lambda u, w: max(0, 1 - abs(u) ** 5) ** .5 * max(0, 1 - abs(w) ** 5) ** .5
    lie = lambda x, y: seat(max(-1, min(1, x / .219)), max(-1, min(1, y / .2125))).z - s + .0062
    bt = [(a_, b_) for a_ in (-.070, .070) for b_ in (-.066, .066)]
    def face(sgn, nx, ny):
        bm = grid(2, 2, nx, ny)
        for v in bm.verts:
            u, w = v.co.x, v.co.y; e = ex(u, w); x, y = soft(u, w, .372, .362, 6.0)
            t = sum(math.exp(-((x - a_) ** 2 + (y - b_) ** 2) / .026 ** 2) for a_, b_ in bt); sag = 1 - .22 * math.exp(-(x * x + (y - .01) ** 2) / .012)
            v.co = Vector((x, y, lie(x, y) + (.0125 + .0240 * e * (1 - .55 * min(1, t)) * sag + .0010 * math.sin(x * 80 + y * 50) * math.sin(y * 64) * e if sgn > 0 else .0125 - .0120 * min(1, e * 1.6))))
        if sgn < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update(); l = bm.loops.layers.uv['uv0']
        for f in bm.faces:
            for lp in f.loops: lp[l].uv = (lp.vert.co.x, lp.vert.co.y)
        return bm
    o = make('seatPad', face(1, 28, 26), 'cloth', parent=C, uv=None, recalc=False, bake='V', smooth=80)
    A, B = lin('#c04a17'), lin('#cf6430')
    tone(o, lambda c, n: mix(A, B, .6 * math.exp(-(c.x ** 2 + c.y ** 2) / .014)))      # sat a little paler in the middle
    make('seatPadB', face(-1, 12, 12), 'cloth', parent=C, uv=None, recalc=False, bake='V', tint='#a5400f', smooth=80)
    full = [Vector((*soft(u, w, .374, .364, 6.0), 0)) for u, w in [(-1 + i / 10, -1) for i in range(20)] + [(1, -1 + i / 10) for i in range(20)] + [(1 - i / 10, 1) for i in range(20)] + [(-1, 1 - i / 10) for i in range(20)]]
    for p in full: p.z = lie(p.x, p.y) + .0125
    tube('piping', full + full[:1], .0034, 'cloth', 6, parent=C, bake='V', tint='#33302e', caps=False)
    for a_, b_ in bt:
        lathe('tuft', [(0, .0036), (.006, .0030), (.0088, .0008), (.0092, -.002)], 'cloth', (a_, b_, lie(a_, b_) + .0232), 12, parent=C, bake='V', tint='#33302e')
    solid('chair', -.94, -.46, .69, 1.17, 0, .47)
    solid('chairBack', -.90, -.50, .69, .82, .47, .88)


def rug():
    from shell_extra import rug as b
    b()


def bed():
    from bed_extra import bed as b
    b(solid)


def cloth_bed(b=None):
    from bed_extra import bedding
    bedding()


def bedside():
    from bed_extra import bedside as b
    b(solid)


def storage():
    """The fitted unit on the front wall."""
    import unit
    unit.build(solid)


def pouf():
    from bed_extra import pouf as b
    b(solid)


def pendant():
    from bed_extra import pendant as b
    b()


def plants():
    from bed_extra import snake_plant, pothos, succulent, potted
    snake_plant(solid); pothos(); succulent(); potted(solid)


def asset(path, keep=lambda n: True):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before and o.type == 'MESH' and keep(o.name)]


def assets():
    """CC0 Poly Haven models already in the repository, reduced for the web."""
    S = HERE + '/../../source/'
    import shutil, tempfile
    tmp = tempfile.mkdtemp()
    def load(n):
        shutil.copy(S + n + '.json', f'{tmp}/{n}.gltf')
        return asset(f'{tmp}/{n}.gltf')
    def bring(obs, M, name, ratio, matmap, **k):
        for o in obs:
            if ratio(o.name) < 1:
                m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio(o.name)
                apply(o)
            me = o.data
            me.transform(M @ o.matrix_world); o.matrix_world = Matrix()
            me.uv_layers[0].name = 'uv0'
            for u in list(me.uv_layers)[1:]:
                me.uv_layers.remove(u)
            paint(me, None); normals(me, 50)
            o.name = name; o['bake'] = 'V'; o['ph'] = matmap
            for a, b in k.items():
                o[a] = b
    plant = load('potted_plant_01')
    zs = [(o.matrix_world @ v.co).z for o in plant for v in o.data.vertices]
    sc = .335 / (max(zs) - min(zs))
    M = Matrix.Translation((1.135, -D / 2 + .150, .80 - min(zs) * sc)) @ Matrix.Rotation(.6, 4, 'Z') @ Matrix.Scale(sc, 4)
    def ratio(n):
        nv = len(bpy.data.objects[n].data.polygons)
        return min(1, {'pebbles': 1500, 'pot': 1800, 'leaves': 9000, 'stem': 1200}[[k for k in ('pebbles', 'pot', 'leaves', 'stem') if k in n.replace('potted', '')][0]] / nv)
    bring(plant, M, 'phPlant', ratio, 'plant', sway=.004, sway0=.95)
    bk = load('book_encyclopedia_set_01')
    bk.sort(key=lambda o: o.name)
    for o in bk[13:]:
        bpy.data.objects.remove(o)
    bk = bk[:13]
    # A set in walnut-brown cloth fills the left bay of the lower shelf
    import nook
    lo, hi = [[f((o.matrix_world @ v.co)[i] for o in bk for v in o.data.vertices) for i in range(3)] for f in (min, max)]; k = .86
    M = Matrix.Translation((nook.S0 + .018 - lo[0] * k, D / 2 - .118 - (lo[1] + hi[1]) / 2 * k, nook.TOP[0] - lo[2] * k)) @ Matrix.Scale(k, 4)
    bring(bk, M, 'phBooks', lambda n: .16, 'books')


def build(cloth=True, ext=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for q in (lib.pivots, lib.strips, lib.halo, lib.spots, lib.globes):
        q.clear()
    lib.rnd.seed(12)
    architecture(); curtains(); blinds(); desk(); computer(); props(); chair(); rug()
    b = bed()
    if cloth:
        cloth_bed(b)
    bedside(); storage(); pouf(); pendant(); plants()
    import extras; extras.build(solid)
    import far_extra; far_extra.build(solid)
    import desk_extra; desk_extra.build(solid)
    import bed_extra; bed_extra.build(solid)
    import gallery; gallery.build(solid)
    if ext:
        assets()
    import nook; nook.dress()
    solid('wall', 0, 0, 0, 0, 0, 0)
    solids.pop()
    shell()
    pose_blinds(0)
    return solids
