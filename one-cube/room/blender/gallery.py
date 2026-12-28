"""The poster wall: frames, boards, records, two shelves and a picture ledge on the right wall, x = 2.5.
What hangs where, and which part of the sheet each picture shows, is in room/gallery/gallery.json. The page draws the
picture faces itself (bake 'N', live 'gallery'); everything here is what holds them."""
import json, math, os, random, shutil
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from lib import *
import lib

DIR = os.path.join(HERE, '../gallery')
X = 2.5                 # the wall
TURN = Matrix.Rotation(-math.pi / 2, 4, 'Z')   # local x runs to the right as you look at the wall, local -y towards you
WOOD = {'walnut': ('walnut', None), 'black': ('satin', '#1b1a1a'), 'cream': ('satin', '#e4d9c6')}
LIP = .0115             # width of a frame's face


def at(y, z, out=0):
    return Matrix.Translation((X - out, y, z)) @ TURN


def frame(name, w, h, kind, M, deep=.021, lip=LIP, seed=0):
    """Four mitred lengths of moulding. Grain follows each length; the corners are real joints, so they catch a hairline."""
    mat, tint = WOOD[kind]; r = random.Random(seed)
    # (in from the outer edge, out from the wall). The wall side is open: nobody can see it
    prof = [(0, .003), (0, deep - .0016), (.0005, deep - .0005), (.0016, deep), (lip - .0014, deep), (lip - .0004, deep - .0005), (lip, deep - .0016), (lip, deep - .0085)]
    run = [0]
    for a, b in zip(prof, prof[1:]):
        run.append(run[-1] + math.dist(a, b))
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    for s in range(4):
        L, R_ = (w, h) if s % 2 == 0 else (h, w); n = max(2, round(L / .07)); ou, ov = r.random() * 3, r.random() * 3; shade_ = .0002 * r.random()
        c, sn = ((1, 0), (0, 1), (-1, 0), (0, -1))[s]
        g = []
        for i in range(n + 1):
            row = []
            for a, d in prof:
                x = (-L / 2 + a) + (L - 2 * a) * i / n; z = -R_ / 2 + a
                row.append((bm.verts.new((x * c - z * sn, -d - shade_ * (a > 0), x * sn + z * c)), x))
            g.append(row)
        for i in range(n):
            for j in range(len(prof) - 1):
                q = (g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]); f = bm.faces.new([v for v, _ in q])
                for lp, (_, x), k in zip(f.loops, q, (j, j, j + 1, j + 1)):
                    lp[l].uv = (x + ou, run[k] + ov)
    bm.normal_update()
    # Outer sides look away from the middle of the frame
    f0 = max(bm.faces, key=lambda f: abs(f.normal.y) * f.calc_area())
    if f0.normal.y > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return make(name, bm, mat, uv=None, recalc=False, bake='V', tint=tint, parent=M, smooth=34)


def face(p, w, h, M, out, ring=0):
    """One picture. ring: a circle with that many corners, for a record's label."""
    x, y, pw, ph = p['rect']; AW, AH = SHEET
    U = lambda u, v: ((x + pw * u) / AW, 1 - (y + ph * (1 - v)) / AH)
    if not ring:
        a, b = U(0, 0), U(1, 1); return panel('art_' + p['id'], w, h, 'gallery', (0, -out, 0), uv=(*a, *b), bake='N', live='gallery', parent=M)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); V = [(math.cos(2 * math.pi * i / ring) * w / 2, math.sin(2 * math.pi * i / ring) * w / 2) for i in range(ring)]
    f = bm.faces.new([bm.verts.new((a, -out, b)) for a, b in V])
    for lp, (a, b) in zip(f.loops, V):
        lp[l].uv = U(.5 + a / w, .5 + b / w)
    bm.normal_update()
    if f.normal.y > 0:
        bmesh.ops.reverse_faces(bm, faces=[f])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return make('art_' + p['id'], bm, 'gallery', uv=None, recalc=False, bake='N', live='gallery', parent=M)


def framed(p, w, h, M, seed):
    frame('gFrame', w, h, p['frame'], M, .021 if w > .2 else .017, LIP if w > .2 else .0085, seed)
    lip, deep = (LIP, .021) if w > .2 else (.0085, .017)
    # The print lies against the back of the lip
    face(p, w - 2 * lip + .003, h - 2 * lip + .003, M, deep - .0062)


def board(p, w, h, M, edge):
    """A print glued to a 9 mm board that stands off the wall on a batten, so it throws its own shadow."""
    bm = cube(w, .009, h, .0009, 1, (0, -.0165, 0))
    big = [e for e in bm.edges if e.calc_length() > .1]; bmesh.ops.subdivide_edges(bm, edges=big, cuts=4, use_grid_fill=True)
    # The front lies under the print
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y < -.99], context='FACES')
    make('gBoard', bm, 'paper', bake='V', tint=edge, parent=M, recalc=False)
    make('gBatten', cube(w * .7, .012, h * .7, 0, 1, (0, -.006, 0)), 'black', bake='V', parent=M)
    face(p, w - .0018, h - .0018, M, .0210)


def record(p, M, seed):
    """Vinyl on a peg. A raised bead at the rim, a fine step between tracks and a run-out in the middle."""
    r = random.Random(seed); R = .151
    prof = [(R, .0104), (R - .0004, .0120), (R - .0030, .0124), (R - .0050, .0118)]; x = R - .0050
    for i in range(4):
        x2 = x - r.uniform(.017, .024); prof += [(x2, .0118), (x2 - .0006, .0115), (x2 - .0014, .0118)]; x = x2 - .0014
    prof += [(.0575, .0118), (.0525, .0123), (.0495, .0123)]
    N = M @ Matrix.Rotation(math.pi / 2, 4, 'X')
    o = lathe('gVinyl', prof, 'satin', (0, 0, 0), 48, bake='V', tint='#5a5654', parent=N, smooth=40)
    # Grooves throw light back in two narrow fans. The page cannot work that out per groove, so it is laid into the tint
    c = np.array(M.translation); t0 = math.radians(38) + r.uniform(-.15, .15)

    def fans(P):
        d = P - c; t = np.arctan2(d[:, 2], -d[:, 1]); R_ = np.hypot(d[:, 1], d[:, 2])
        return .045 + (R_ > .056) * (.55 * np.abs(np.cos(t - t0)) ** 34 + .10 * np.abs(np.cos(t - t0)) ** 5)
    room.tone(o, fans)
    # A flat disc would mirror the window like a plate. Each track leans its normals inwards or outwards
    # like one side of a groove, so a light shows on it only as a short arc
    me = o.data; nn = [Vector(q.vector) for q in me.corner_normals]
    for f in me.polygons:
        q = [math.hypot(*me.vertices[v].co.xy) for v in f.vertices]
        if max(q) - min(q) > .012 and min(q) > .055:
            lean = (.34, -.27, .40, -.31)[round(max(q) * 1000) % 4]
            for l, v in zip(f.loop_indices, f.vertices):
                e = me.vertices[v].co.xy.normalized() * lean; nn[l] = Vector((e.x, e.y, 1)).normalized()
    me.normals_split_custom_set(nn)
    face(p, .1000, .1000, M, .01235, 44)
    lathe('gPeg', [(.016, 0), (.016, .0112), (0, .0112)], 'black', (0, 0, 0), 14, bake='V', parent=N)
    lathe('gPin', [(.0052, .0120), (.0052, .0150), (.0040, .0162), (0, .0166)], 'brass', (0, 0, 0), 14, bake='V', parent=N)


def shelf(u, z, w, mat, tint=None, d=.118, t=.021):
    """z: top of the board. Hidden fixing, so it floats a hair off the wall."""
    return bar('gShelf', (d, w, t), (X - d / 2 - .0015, u, z - t / 2), WOOD[mat][0], .05, .0016, 2, bake='V', tint=tint, grain='y')


def bar(name, size, loc, mat, step, bevel, seg, **k):
    bm = cube(*size, bevel, seg)
    for ax in (0, 1):
        n = round(size[ax] / (step if ax else .03)) - 1
        es = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co)[ax]) > size[ax] * .6]
        if n > 0:
            bmesh.ops.subdivide_edges(bm, edges=es, cuts=n, use_grid_fill=True)
    return make(name, bm, mat, loc, **k)


def heart(L, w, M, tint, curl, seed):
    """A pothos leaf: heart shaped, folded a little on its rib, tip hanging."""
    r = random.Random(seed); bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); n = 6; rows = []
    for i in range(n + 1):
        t = i / n; hw = w * .5 * (1.02 * math.sin(math.pi * min(1, .16 + .84 * t)) ** .62) * (1 - .42 * t ** 2) if i < n else 0
        a = curl * t; y, z = L * t, -L * (1 - math.cos(a)) / max(curl, .01) * .8; back = .10 * L * (1 - t) ** 3
        rows.append([bm.verts.new((s * hw, y - (back if s else 0), z + abs(s) * hw * .26 - (.0006 if s else 0) + r.uniform(-.0005, .0005))) for s in (-1, -.55, 0, .55, 1)] if i < n else [bm.verts.new((0, y, z))])
    for i in range(n):
        for s in range(4):
            q = (rows[i][s], rows[i][s + 1], rows[i + 1][s + 1], rows[i + 1][s]) if i < n - 1 else (rows[i][s], rows[i][s + 1], rows[n][0])
            f = bm.faces.new(q)
            for lp in f.loops:
                lp[l].uv = (lp.vert.co.x, lp.vert.co.y)
    bm.normal_update(); return make('gLeaf', bm, 'leaf', uv=None, recalc=False, bake='V', tint=tint, smooth=75, parent=M)


def plant(y, z):
    """A small pothos in a black pot, trailing over the edge of the shelf."""
    r = random.Random(23); x = X - .060; c = (x, y, z)
    lathe('gPot', [(0, .0005), (.030, .0005), (.0325, .002), (.0400, .058), (.0408, .0625), (.0398, .0650), (.0378, .0645), (.0368, .0600), (.0355, .054)], 'ceramic', c, 28, bake='V', tint='#4a4644')
    lathe('gSoil', [(.0357, .0545), (.018, .0565), (0, .0570)], 'soil', c, 16, bake='V')
    G = ['#5d7f45', '#4d713d', '#6f934f', '#7d9d58', '#466a3a']
    top = Vector((x, y, z + .056)); k = 0
    # (towards the room, along the wall, how far it hangs)
    vines = [(-.074, .052, -.20), (-.078, .016, -.285), (-.070, -.030, -.155), (-.072, .078, -.10), (-.030, -.062, .035), (-.026, .034, .070), (-.052, -.004, .058), (.006, -.022, .080), (-.045, -.050, -.04)]
    for i, (ax, ay, dz) in enumerate(vines):
        if dz > 0:
            pts = [top + Vector((ax * .2, ay * .2, 0)), top + Vector((ax * .6, ay * .6, dz * .8)), top + Vector((ax, ay, dz))]
        else:
            pts = [top + Vector((ax * .25, ay * .3, 0)), top + Vector((ax * .72, ay * .75, .022)), top + Vector((ax, ay, -.012)), top + Vector((ax * 1.02 + r.uniform(-.006, .006), ay * 1.05, -.045 + dz * .45)), top + Vector((ax * .98, ay + r.uniform(-.018, .018), dz))]
        C = curve(pts, 16); tube('gVine', C, .0011, 'leaf', 5, bake='V', tint='#6b7a45')
        L_ = 0; step = .031 if dz < 0 else .05; side = 1
        for a, b in zip(C, C[1:]):
            L_ += (b - a).length
            last = b is C[-1]
            if L_ < step and not last:
                continue
            L_ = 0; side = -side; k += 1; s = r.uniform(.034, .050) * (.72 if last and dz < 0 else 1)
            t = (b - a).normalized(); over = b.z < z - .015 or b.x < X - .118
            # Leaves turn their faces to the room and hang from short stalks
            yaw = math.radians(r.uniform(-38, 38) + side * 48) + math.pi / 2; dip = math.radians(r.uniform(-62, -30) if over else r.uniform(-28, 10))
            m = Matrix.Translation(b) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(dip, 4, 'X') @ Matrix.Rotation(math.radians(r.uniform(-22, 22)), 4, 'Y')
            q = m @ Vector((0, .010, 0))
            if q.x > X - .006 or (m @ Vector((0, s, 0))).x > X - .006:
                m = Matrix.Translation(b) @ Matrix.Rotation(math.radians(r.uniform(50, 130)), 4, 'Z') @ Matrix.Rotation(dip, 4, 'X')
            tube('gStalk', [b, b + (q - b) * .5 + Vector((0, 0, .0015)), q], .0007, 'leaf', 4, bake='V', tint='#7d8c4e', caps=False)
            heart(s, s * .82, m @ Matrix.Translation((0, .010, 0)), G[r.randrange(5)], r.uniform(.5, 1.1), k)


def build(solid):
    global SHEET, room
    import room
    J = json.load(open(DIR + '/gallery.json')); SHEET = J['atlas']['size']; sheet = os.path.join(DIR, J['atlas']['file'])
    # The sheet lives with its pictures, not with the baked textures
    im = bpy.data.images.load(sheet); im.name = 'printsGallery.png'
    try:
        shutil.copy(sheet, f'{lib.TEX}/printsGallery.webp')
    except OSError:
        pass
    r = random.Random(41)
    for i, p in enumerate(J['pieces']):
        w, h = p['size']; y, z = -p['centre'][2], p['centre'][1]
        # Hung by hand: a quarter of a degree out at most, and leaning on its lower edge
        M = at(y, z) @ Matrix.Rotation(math.radians(r.uniform(-.22, .22)), 4, 'Y')
        if p.get('lean'):
            continue
        if p['frame'] == 'record':
            record(p, M @ Matrix.Rotation(r.uniform(-.25, .25), 4, 'Y'), i)
        elif p['frame'] == 'board':
            board(p, w, h, M, '#2a2829' if p['id'] == 'stadium' else '#e9dfcd')
        else:
            framed(p, w, h, M @ Matrix.Rotation(math.radians(r.uniform(.05, .30)), 4, 'X'), i)
    # One long picture ledge under it all, over the length of the bed: three prints lean on it, with a cube and a few books between them
    z0 = 1.0; ya, yb = 1.50, -.40; L = ya - yb; ym = (ya + yb) / 2; d = .112
    bar('gLedge', (d, L, .020), (X - d / 2 - .001, ym, z0 - .010), 'walnut', .06, .0016, 2, bake='V', grain='y')
    bar('gLedge', (.012, L, .034), (X - d - .0068, ym, z0 - .003), 'walnut', .06, .0014, 2, bake='V', grain='y')
    for i, p in enumerate(q for q in J['pieces'] if q.get('ledge')):
        # The back of its lower edge stands on the board, its upper edge touches the wall
        w, h = p['size']; a = math.radians((9, 7.5, 8)[i])
        framed(p, w, h, Matrix.Translation((X - .002 - h * math.sin(a), -p['centre'][2], z0 + .0004)) @ TURN @ Matrix.Rotation(math.radians((.8, -1.0, .6)[i]), 4, 'Z') @ Matrix.Rotation(-a, 4, 'X') @ Matrix.Translation((0, .003, h / 2)), 80 + i)
    room.speedcube(X - .058, 1.105, z0 + .0287, .057, .38, [(i // 9 + 1) % 6 for i in range(54)], 'cubeLedge')
    room.stack(X - .058, .80, z0 + .0002, 3, 12, math.pi / 2, 'V', .094, .172)
    q = random.Random(9); y = -.075
    for i, k in enumerate((7, 0, 6, 11)):
        t = (.024, .031, .019, .027)[i]; tilt = 0 if i < 3 else -.13; y -= .012 * (i == 3)
        room.book(t, (.192, .178, .205, .184)[i], .098, k, Matrix.Translation((X - .060 - q.uniform(0, .004), y - t / 2, z0 + .0004 + .5 * t * abs(math.sin(tilt)))) @ Matrix.Rotation(-math.pi / 2, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'Y'), 'V'); y -= t + .0012
    box('gBlock', (.048, .048, .048), (X - .060, -.292, z0 + .0242), 'walnut', .003, 2, (0, 0, .30), bake='V', tint='#c8b8a6'); box('gBlock', (.034, .034, .034), (X - .058, -.290, z0 + .0654), 'satin', .003, 2, (0, 0, -.25), bake='V', tint='#c8551f')
    # Black shelf, high: a print leaning, a cube beside it
    z1 = 2.425 - .319; y1 = 1.62 - 1.045 - .17
    shelf(y1, z1, .34, 'black', '#1d1c1c')
    p = next(q for q in J['pieces'] if q.get('lean')); w, h = p['size']; a = math.radians(9.5); y = -p['centre'][2]
    # Its lower edge stands on the shelf, its upper edge touches the wall
    M = Matrix.Translation((X - .021 - h * math.sin(a), y, z1 + .0004)) @ TURN @ Matrix.Rotation(math.radians(-1.2), 4, 'Z') @ Matrix.Rotation(-a, 4, 'X') @ Matrix.Translation((0, .018, h / 2))
    framed(p, w, h, M, 77)
    col = [0] * 9 + [1] * 9 + [2] * 9 + [3] * 9 + [4] * 9 + [5] * 9; q = random.Random(5); q.shuffle(col)
    room.speedcube(X - .062, y1 - .117, z1 + .0287, .057, .52, col, 'cubeWall')
    # Walnut shelf, low: the plant and a solved cube
    z2 = 2.425 - 1.030; y2 = 1.62 - .71 - .15
    shelf(y2, z2, .30, 'walnut')
    plant(y2 + .068, z2)
    room.speedcube(X - .060, y2 - .088, z2 + .0262, .052, -.33, [(i // 9 + 3) % 6 for i in range(54)], 'cubeWall2')
