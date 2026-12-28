"""The fitted walnut unit on the front wall, and the collection that lives in it.

One unit, x .45 to 2.48: drawers, doors and two record cubbies below a counter at .80; open bays above with a wide one
in the middle for the poster, and the hi-fi at the gallery end. Every shelf carries a hidden LED line (lib.strips).
Seen from the room, high x is on the left. Twelve small frames hang and stand in the bays: the page draws their
pictures from the project list on the piece 'logos' (FRAMES says where each cell is).
"""
import bpy, bmesh, math, os, json, random
from mathutils import Vector, Matrix, Euler, noise
from lib import *
import lib
from far_extra import V3, T_, R_, block, recolour, Quads, opened, screw, along, ribbon, coil, fabric_bin, turntable, speaker, spines, sleeve

FRONT = -2.1
X0, X1, T = .45, 2.48, .028                    # outside of the unit, thickness of a board
V1, V2 = 1.020, 1.734                          # middles of the two uprights
TOP, HEAD = .80, 2.42                          # counter, and the top of the unit
YB, YS, YC = FRONT + .018, FRONT + .29, FRONT + .394   # face of the back panels, front of the shelves, nose of the counter
YF = FRONT + .388                              # face of the doors and drawers
SHELVES = (1.200, 1.530, 1.860, 2.160)         # top faces, the same line through the whole unit
A0, A1, C0, C1 = X0 + T, V1 - T / 2, V2 + T / 2, X1 - T     # clear widths of the bays beside the poster
WAL = '#cdc6ba'
SOLIDS = json.load(open(os.path.dirname(os.path.abspath(__file__)) + '/../sculta/unit.json'))
CHAR, INKY, CREAM, ORANGE = '#3a3735', '#2b2a2b', '#e9dfcf', '#d2561e'
LEAF = {'a': (.10, .31, 1), 'b': (.62, .02, -1), 'c': (.33, .78, 1), 'h': (.20, .55, 1)}   # where each bay's veneer was cut: slide along and across the log, and which way it opens
FRAMES = []                                    # (cell, centre, facing)


# ---------- Boards ----------
def board(name, x0, x1, y0, y1, z0, z1, grain='z', leaf='a', tint=1.0, hide='', bev=.0012, mat='walnut', bake='A', slide=0):
    """A veneered board by its edges. The grain is cut from one sheet per bay, so it runs on from drawer to door.
    hide: faces nobody can see are left out ('-y' and so on)."""
    bm = cube(x1 - x0, y1 - y0, z1 - z0, bev, 1, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    out = [(1 if h[0] == '+' else -1, 'xyz'.index(h[1])) for h in hide.split()]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if any(f.normal[a] * s > .99 for s, a in out)], context='FACES')
    l = bm.loops.layers.uv.new('uv0'); g = 'xyz'.index(grain); ou, ov, m = LEAF[leaf]
    for f in bm.faces:
        a = max(range(3), key=lambda i: abs(f.normal[i])); ax = [i for i in range(3) if i != a]
        u, v = (g, [i for i in ax if i != g][0]) if g in ax else ax
        for lp in f.loops:
            c = lp.vert.co; lp[l].uv = (c[u] + ou + slide + c[a] * .13, m * c[v] + ov)
    t = [q * tint for q in lin(WAL)] if mat == 'walnut' else tint
    return make(name, bm, mat, uv=None, recalc=False, bake=bake, tint=t)


def led(x0, x1, z, y=YB + .046):
    """An LED line let into the underside of a board: a slim channel with a milky cover."""
    n = max(2, round((x1 - x0) / .2)); L = x1 - x0 - .012; c = (x0 + x1) / 2
    for s in (-1, 1): block('ledLip', (L, .0022, .0030), (c, y + s * .0062, z - .0012), 'absDark', .25, 0, tint='#ffffff')
    block('ledLine', (L - .002, .0100, .0016), (c, y, z - .0010), 'shade', .25, 0, bake='N', live='ledStrip')
    lib.strips.append(((x0 + .008, y, z - .004), (x1 - .008, y, z - .004), (0, -.22, -.975)))


def part(name, M, mat, tint=None, grain='z', s=.001, smooth=32, **k):
    """A Sculta solid (sculta/unit.mjs)."""
    d = SOLIDS[name]; bm = bmesh.new(); vs = [bm.verts.new((d['v'][i] * s, d['v'][i + 1] * s, d['v'][i + 2] * s)) for i in range(0, len(d['v']), 3)]
    for i in range(0, len(d['a']), 3):
        try: bm.faces.new((vs[d['a'][i]], vs[d['a'][i + 1]], vs[d['a'][i + 2]]))
        except ValueError: pass
    bm.normal_update(); k.setdefault('bake', 'V')
    return make(name, bm, mat, parent=M, tint=tint, grain=grain, smooth=smooth, **k)


def pull(x, z, y=YF):
    part('pull', T_(x, y + .0128, z), 'absDark', '#ffffff')


def carcass(solid):
    r = random.Random(8); v = lambda: r.uniform(.955, 1.03); g = .0015
    # Below: carcass, a set-back plinth, and the dark behind the gaps
    board('uBaseSide', X0, X0 + .019, FRONT, YF - .0195, .0, TOP - T, 'z', 'a', .96, '-y +x +z -z')
    board('uPlinth', X0 + .019, X1, YF - .075, YF - .057, 0, .072, 'x', 'h', INKY, '-y -z +x -x', 0, 'absDark')
    board('uVoid', X0 + .012, C0 - .02, YF - .026, YF - .0195, .06, TOP - T, 'x', 'h', '#ffffff', '-y +z +x -x', 0, 'black')
    board('uVoid', C0 - .02, X1, YF - .026, YF - .0195, .06, .386, 'x', 'h', '#ffffff', '-y +x -x +z', 0, 'black')
    board('uCounter', X0 - .001, X1 + .019, FRONT + .001, YC, TOP - T, TOP, 'x', 'h', 1.0, '-y +x', .0016)
    fr = lambda x0, x1, z0, z1, leaf: board('uFront', x0 + g, x1 - g, YF - .019, YF, z0 + g, z1 - g, 'z', leaf, v(), '-y', .0010)
    zt, zd = TOP - T - .0035, .572
    fr(X0, V1, zd, zt, 'a'); pull((X0 + V1) / 2, (zd + zt) / 2); fr(X0, V1, .074, zd, 'a'); pull(X0 + .066, zd - .060)
    m = (V1 + V2) / 2
    for x0, x1, s in ((V1, m, 1), (m, V2, -1)):
        fr(x0, x1, zd, zt, 'b'); pull((x0 + x1) / 2, (zd + zt) / 2); fr(x0, x1, .074, zd, 'b'); pull(m - s * .052, zd - .060)
    fr(V2, X1, .074, .386, 'c')
    for x in (V2 + (X1 - V2) * .22, V2 + (X1 - V2) * .78): pull(x, .300)
    # Two open cubbies for records
    t, zf = .018, .404; cm = (V2 + X1) / 2
    for x, h in ((V2, '-y -x -z +z'), (cm - t / 2, '-y -z +z'), (X1 - t, '-y +x -z +z')): board('uCubSide', x, x + t, YB - .01, YF, zf - .001, TOP - T + .001, 'z', 'c', v(), h)
    board('uCubFloor', V2, X1, YB - .01, YF, zf - t, zf, 'x', 'c', v(), '-y -x +x -z')
    board('uCubBack', V2 + t, X1 - t, YB - .002, YB, zf, TOP - T, 'z', 'c', .80, '-y -x +x -z +z', 0)
    CUB = ((V2 + t, cm - t / 2), (cm + t / 2, X1 - t))
    for a, b in CUB: led(a, b, TOP - T, YF - .040)
    # Above: uprights, backs, shelves
    board('uSide', X0, A0, FRONT, YS, TOP, HEAD, 'z', 'a', .98, '-y -z +z')
    board('uSide', V1 - T / 2, V1 + T / 2, YB - .001, YS, TOP, HEAD, 'z', 'b', v(), '-y -z +z')
    board('uSide', V2 - T / 2, C0, YB - .001, YS, SHELVES[0] - T, HEAD, 'z', 'c', v(), '-y +z')
    board('uSide', C1, X1, YB - .001, YS, TOP, HEAD, 'z', 'c', v(), '-y -z +z +x')
    zi = HEAD - T
    board('uBack', A0, A1, YB - .002, YB, TOP, zi, 'z', 'a', .93, '-y -x +x -z +z', 0, slide=.37)
    board('uBack', V1 + T / 2, C0 - T / 2, YB - .002, YB, TOP, SHELVES[3] - T, 'z', 'b', .95, '-y -x +x -z +z', 0, slide=.37)
    board('uBack', C0 - T / 2, C1, YB - .002, YB, TOP, zi, 'z', 'c', .93, '-y -x +x -z +z', 0, slide=.37)
    for x0, x1, leaf in ((A0, A1, 'a'), (C0, C1, 'c')):
        for q in SHELVES:
            low = leaf == 'c' and q == SHELVES[0]
            board('uShelf', x0 - (T if low else 0), x1, YB - .001, YS - .002, q - T, q, 'x', 'h', v(), '-y +x' if low else '-y -x +x', slide=q * .7); led(x0, x1, q - T)
        board('uShelf', x0, x1, YB - .001, YS - .002, zi, HEAD, 'x', 'h', v(), '-y -x +x +z'); led(x0, x1, zi)
    # A pair of flap doors closes the head of the middle bay
    x0, x1, z = V1 + T / 2, V2 - T / 2, SHELVES[3]
    board('uShelf', x0, x1, YB - .001, YS - .002, z - T, z, 'x', 'b', v(), '-y -x +x'); led(x0, x1, z - T)
    board('uVoid', x0, x1, YS - .030, YS - .0245, z, HEAD, 'x', 'h', '#ffffff', '-y -x +x -z +z', 0, 'black')
    for a, b in ((x0, m), (m, x1)):
        board('uFront', a + g, b - g, YS - .024, YS - .002, z + .0025, HEAD - .001, 'z', 'b', v(), '-y'); pull((a + b) / 2, z + .036, YS - .002)
    # Scribed in: a recessed charcoal strip meets the ceiling border and the side wall
    board('uScribe', X0 + .012, X1 + .02, FRONT + .150, FRONT + .1945, HEAD - .002, 2.5805, 'x', 'h', CHAR, '-y -z +z +x', 0, 'joinery')
    board('uScribe', X0 + .012, X0 + .030, FRONT, FRONT + .1945, HEAD - .002, 2.5805, 'x', 'h', CHAR, '-y -z +z +x', 0, 'joinery')
    board('uScribe', X1, X1 + .02, FRONT, YS - .016, 0, HEAD, 'z', 'h', CHAR, '-y -z +z +x', 0, 'joinery')
    solid('storage', X0, X1 + .02, FRONT, YC, 0, TOP); solid('shelves', X0, X1 + .02, FRONT, YS, SHELVES[0] - T, HEAD)
    return CUB


# ---------- Pictures ----------
def small_frame(q, i, x, z, hung=False, turn=0.0, y=None, s=.158):
    """A black box frame. Its picture is one cell of the page's atlas; q collects them all."""
    if hung: M = T_(x, YB + .0002, z + s / 2) @ R_(turn, 'Y') @ R_(math.pi, 'Z')
    else: M = T_(x, (y or YB + .130), z + .0004) @ R_(math.pi + turn, 'Z') @ R_(math.radians(-8.5), 'X') @ T_(0, 0, s / 2)
    prof = [(0, 0), (0, -.0170), (-.0012, -.0182), (-.0118, -.0182), (-.0130, -.0170), (-.0130, -.0110)]     # in from the outer edge, depth
    bm = bmesh.new(); h = s / 2
    R = [[bm.verts.new((sx * (h + d), y_, sz * (h + d))) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for d, y_ in prof]
    for a, b in zip(R, R[1:]):
        for j in range(4): bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bm.faces.new(R[0][::-1]); bm.normal_update()
    make('logoFrame', bm, 'absDark', parent=M, bake='V', smooth=20, recalc=False, tint='#ffffff')
    if not hung:       # the leg it leans on
        a = M @ V3((0, 0, h * .45)); b = V3((a.x + .062 * math.sin(turn), a.y - .062 * math.cos(turn), z + .001)); d = (b - a)
        block('frameLeg', (.034, .0022, d.length), (0, 0, d.length / 2), 'absDark', .2, 0, parent=T_(*a) @ (d.to_track_quat('Z', 'Y').to_matrix().to_4x4()), tint='#ffffff')
    c, r = i % 4, i // 4; uv = (c / 4, 1 - (r + 1) / 3, (c + 1) / 4, 1 - r / 3); w = s - .026
    o, u, v = M @ V3((-w / 2, -.0112, -w / 2)), M.to_3x3() @ V3((w, 0, 0)), M.to_3x3() @ V3((0, 0, w))
    q.sheet(o, u, v, uv, 1, 1); FRAMES.append((i, tuple(round(p, 3) for p in o + (u + v) / 2), tuple(round(p, 3) for p in M.to_3x3() @ V3((0, -1, 0)))))


def poster(cx, cz, w=.620, h=.930):
    """The big one: a thin black frame, standing off the panel by a finger."""
    from room import P
    M = T_(cx, YB, cz) @ R_(math.pi, 'Z')
    for s in (-1, 1):
        block('bigFrame', (.012, .030, h + .024), (s * (w / 2 + .006), -.0165, 0), 'absDark', .12, .001, parent=M, tint='#ffffff'); block('bigFrame', (w, .030, .012), (0, -.0165, s * (h / 2 + .006)), 'absDark', .12, .001, parent=M, tint='#ffffff')
    panel('solved', w, h, 'printUnit', (0, -.0265, 0), uv=P['solved'], nx=2, ny=3, parent=M)


# ---------- The collection ----------
def tiled(M, polys, name='tile', **k):
    """Flat coloured tiles from (points, colour), grouped by colour."""
    by = {}
    for pts, c in polys:
        bm = by.setdefault(c, bmesh.new()); bm.faces.new([bm.verts.new(p) for p in pts])
    for c, bm in by.items():
        bm.normal_update(); make(name, bm, 'gloss', parent=M, bake='V', tint=c, recalc=False, smooth=20, **k)


def dodecahedron(M, r):
    """Twelve faces of eleven tiles. r is the distance from the middle to a face; it rests on one."""
    g = (1 + 5 ** .5) / 2; N = [V3(p).normalized() for p in ((0, 1, g), (0, -1, g), (0, 1, -g), (0, -1, -g), (1, g, 0), (-1, g, 0), (1, -g, 0), (-1, -g, 0), (g, 0, 1), (-g, 0, 1), (g, 0, -1), (-g, 0, -1))]
    near = lambda a, b: a != b and N[a].dot(N[b]) > .4
    M = M @ T_(0, 0, r) @ N[3].rotation_difference(V3((0, 0, -1))).to_matrix().to_4x4()
    pt = {}; body = bmesh.new(); polys = []; q = random.Random(4)
    cols = ['#fffef9', '#d23a22', '#176aed', '#ffdb16', '#00a35a', '#ff7011', '#8a3ec0', '#8f8a83', '#f3b8c8', '#7fc7e8', '#e8d9a8', '#6fbf3a']
    for a in range(12):
        for b in range(a):
            for c in range(b):
                if near(a, b) and near(b, c) and near(a, c): s = N[a] + N[b] + N[c]; pt[frozenset((a, b, c))] = s * r / s.dot(N[a])
    vs = {k: body.verts.new(p) for k, p in pt.items()}
    for a in range(12):
        n = N[a]; u = n.orthogonal().normalized(); v = n.cross(u)
        ks = sorted((k for k in pt if a in k), key=lambda k: math.atan2((pt[k]).dot(v), pt[k].dot(u))); body.faces.new([vs[k] for k in ks])
        P5 = [V3((pt[k].dot(u), pt[k].dot(v), 0)) for k in ks]
        E = [((P5[(i + 1) % 5] - P5[i]).normalized(), P5[i]) for i in range(5)]; dist = lambda p, i: (V3((-E[i][0].y, E[i][0].x, 0))).dot(p - E[i][1])
        ap = dist(V3((0, 0, 0)), 0); t = .56 * ap
        def clip(poly, i, inside):
            out = []; f = lambda p: (t - dist(p, i)) if inside else (dist(p, i) - t)
            for p, q_ in zip(poly, poly[1:] + poly[:1]):
                fp, fq = f(p), f(q_)
                if fp >= 0: out.append(p)
                if fp * fq < 0: out.append(p.lerp(q_, fp / (fp - fq)))
            return out
        cells = [[None] * 5] + [[i] for i in range(5)] + [[i, (i + 1) % 5] for i in range(5)]
        for j, on in enumerate(cells):
            poly = P5
            for i in range(5): poly = clip(poly, i, j > 0 and i in on) if poly else poly
            if len(poly) < 3: continue
            c = sum(poly, V3((0, 0, 0))) / len(poly); col = cols[a] if q.random() < .30 or j == 0 else q.choice(cols)
            polys.append(([n * (r + .0004) + u * w.x + v * w.y for w in (c + (p - c) * (.90 if j else .92) for p in poly)], col))
    body.normal_update(); bmesh.ops.bevel(body, geom=body.edges[:], offset=.0012, segments=1, affect='EDGES')
    make('dodeca', body, 'absDark', parent=M, bake='V', smooth=20); tiled(M, polys, 'dodecaT')


def pyramid(M, s=.098):
    from room import CUBEC
    hgt = s * math.sqrt(2 / 3); base = [V3((s / math.sqrt(3) * math.cos(a), s / math.sqrt(3) * math.sin(a), 0)) for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)]; tip = V3((0, 0, hgt))
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in base] + [bm.verts.new(tip)]
    for f in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)): bm.faces.new([vs[i] for i in f])
    bm.normal_update(); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.0025, segments=2, profile=.5, affect='EDGES')
    make('pyra', bm, 'absDark', parent=M, bake='V'); r = random.Random(9); polys = []
    for fi, f in enumerate(((0, 1, 3), (1, 2, 3), (2, 0, 3))):
        A, B, C = [([*base, tip])[i] for i in f]; n = (B - A).cross(C - A).normalized(); ctr = (A + B + C) / 3
        for i in range(3):
            for j in range(3 - i):
                for up in (0, 1):
                    if up and i + j > 1: continue
                    q = [(i, j), (i + 1, j), (i, j + 1)] if not up else [(i + 1, j + 1), (i, j + 1), (i + 1, j)]
                    P3 = [A + (B - A) * (a / 3) + (C - A) * (b / 3) for a, b in q]; m = sum(P3, V3()) / 3
                    P3 = [ctr + ((m + (p - m) * .80) - ctr) * .93 + n * .0009 for p in P3]
                    if (P3[1] - P3[0]).cross(P3[2] - P3[0]).dot(n) < 0: P3 = P3[::-1]
                    polys.append((P3, '%d' % ([2, 0, 5][fi] if r.random() < .55 else r.choice((0, 2, 4, 5)))))
    for c in {c for _, c in polys}: tiled(M, [(p, CUBEC[int(c)]) for p, k in polys if k == c], 'pyraT')


AXES = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), ((0, 0, -1), (0, 1, 0), (1, 0, 0))]


def cubies(M, c, items):
    """Loose pieces of a puzzle: (place, turn, faces that carry a colour)."""
    from room import CUBEC
    dark = bmesh.new(); polys = []
    for p, rot, faces in items:
        L = T_(*p) @ Euler(rot).to_matrix().to_4x4(); q = cube(c * .97, c * .97, c * .97, c * .13, 1); q.transform(L)
        me = bpy.data.meshes.new('t'); q.to_mesh(me); q.free(); dark.from_mesh(me); bpy.data.meshes.remove(me)
        for f, col in faces.items():
            a, u, v = (V3(w) for w in AXES[f]); polys.append(([L @ (a * (c * .4865) + u * w[0] + v * w[1]) for w in rrect(c * .84, c * .84, c * .15, 1)], col))
    dark.normal_update(); make('cubieBody', dark, 'absDark', parent=M, bake='V', recalc=False, smooth=50)
    for k in {k for _, k in polys}: tiled(M, [(p, CUBEC[k]) for p, q in polys if q == k], 'cubieT')


def unfinished(M):
    """A cube being put back together on a felt mat: two layers in, the rest lying about, the driver to hand."""
    c = .0192; items = []; r = random.Random(12)
    block('mat', (.225, .150, .0026), (0, 0, .0013), 'rug', .06, .001, parent=M, tint='#4a4744')
    A = T_(-.045, -.012, .0028) @ R_(.45, 'Z')
    for i in range(3):
        for j in range(3):
            for k in range(3):
                if i == j == 1 and k < 2 or k == 2 and (i, j) not in ((1, 1), (0, 1), (0, 0)) or (i, j, k) == (2, 0, 1): continue
                f = {q: col for q, on, col in ((0, i == 2, 0), (3, i == 0, 3), (1, k == 2, 1), (4, j == 2, 5), (2, j == 0, 2)) if on}
                p = A @ V3(((i - 1) * c, (j - 1) * c, (k + .5) * c)); items.append((p, (0, 0, .45), f))
    spots = ((.032, .036, 0), (.058, .030, 0), (.070, -.004, .8), (.034, -.030, 0), (.052, -.044, 0), (.092, .046, 0), (.088, -.046, 0))
    for n, (x, y, up) in enumerate(spots):
        two = n % 3; e = {1: 1, 0: r.choice((0, 2, 5))} | ({2: r.choice((3, 5, 4))} if two else {})
        items.append((V3((x, y, .0028 + c * .485)), (r.choice((0, math.pi / 2)), 0, r.uniform(0, 1.5)), e))
    cubies(M, c, items)
    # Springs and screws in a bottle cap, and a small driver
    lathe('capDish', [(0, .0010), (.0125, .0010), (.0138, .0020), (.0140, .0068), (.0146, .0070), (.0150, .0062), (.0150, 0)], 'steel', (.002, .056, .0026), 22, parent=M, bake='V', smooth=50)
    for i in range(4): a = i * 1.7; tube('tinyScrew', [(.002 + .006 * math.cos(a), .056 + .006 * math.sin(a), .0046), (.002 - .004 * math.cos(a + .6), .056 - .004 * math.sin(a + .6), .0050 + .001 * i)], .0010, 'steel', 5, parent=M, bake='V')
    D = M @ T_(.030, -.062, .0082) @ R_(.10, 'Z') @ R_(math.pi / 2, 'Y')
    lathe('driver', [(0, -.050), (.0040, -.0495), (.0052, -.046), (.0052, -.012), (.0040, -.007), (.0044, -.001), (.0030, .001), (.0013, .002), (.0013, .046), (.0007, .049), (0, .049)], 'gloss', (0, 0, 0), 12, parent=D, bake='V', tint=ORANGE)


def wood_cube(M, s=.176):
    """A display cube of 26 oiled blocks, one layer on its way round."""
    c = s / 3; bm = {'walnut': bmesh.new(), 'oak': bmesh.new()}; r = random.Random(3)
    for i in range(3):
        for j in range(3):
            for k in range(3):
                if i == j == k == 1: continue
                q = cube(c * .985, c * .985, c * .985, .0026, 1, ((i - 1) * c, (j - 1) * c, (k + .5) * c)); q.transform(R_(.34 if k == 2 else 0, 'Z'))
                if k: bmesh.ops.delete(q, geom=[f for f in q.faces if f.normal.z < -.9 and k == 1], context='FACES')
                me = bpy.data.meshes.new('t'); q.to_mesh(me); q.free(); bm['walnut' if (i + j + k) % 2 else 'oak'].from_mesh(me); bpy.data.meshes.remove(me)
    for m, b in bm.items(): b.normal_update(); make('woodCube', b, m, parent=M, bake='V', grain='x', smooth=30, recalc=False, tint={'walnut': '#c4a48c', 'oak': '#f0cfa6'}[m])


def cat(M):
    """A jointed wooden cat, sitting: the one on the computer's badge, in oak and walnut with steel pins. +x is forward."""
    O, W = '#eec89a', '#c4a48c'; m = lambda x, y, z: T_(x / 1000, y / 1000, z / 1000)
    part('catBody', M @ m(0, 0, 0), 'oak', O)
    for s in (-1, 1):
        part('catFoot', M @ m(-18, s * 31, 7.6), 'walnut', W, 'x'); part('catHaunch', M @ m(-22, s * 31.2, 33), 'walnut', W)
        part('catLeg', M @ m(20, s * 31, .2) @ R_(s * .02, 'X'), 'oak', O)
        for x, z in ((-22, 33), (20.5, 87)): lathe('catPin', [(0, .0016), (.0030, .0013), (.0038, 0)], 'steel', (0, 0, 0), 10, parent=M @ m(x, s * 37.6, z) @ R_(-s * math.pi / 2, 'X'), bake='V')
    H = M @ m(16, 0, 151) @ R_(-.26, 'Z') @ R_(.05, 'X')
    lathe('catNeck', [(.012, -.030), (.012, -.018)], 'absDark', (0, 0, 0), 14, parent=H, bake='V'); part('catHead', H, 'oak', O); part('catSnout', H @ m(18.5, 0, -10.5), 'oak', '#fff0d8', 'x')
    for s in (-1, 1):
        for r_, h_, mt in ((.0062, .0008, 'brass'), (.0036, .0016, 'gloss')): lathe('catEye', [(0, h_), (r_ * .8, h_ * .9), (r_, 0)], mt, (0, 0, 0), 14, parent=H @ m(23, s * 14.5, 8) @ R_(math.pi / 2, 'Y'), bake='V', tint='#141210' if mt == 'gloss' else None)
    part('catSnout', H @ m(26, 0, -5.5) @ Matrix.Diagonal((.34, .30, .34, 1)), 'absDark', '#ffffff')
    pts = curve([(-.050, 0, .0098), (-.078, .012, .0098), (-.090, .040, .0098), (-.074, .068, .0098), (-.044, .080, .0098), (-.016, .079, .0098)], 60); run = 0; at = .013
    for a, b in zip(pts, pts[1:]):
        run += (b - a).length
        if run >= at: d = (b - a).normalized(); part('catTail', M @ T_(*b) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((.92, .92, .92, 1)), 'oak' if at > .13 else 'walnut', O if at > .13 else W); at += .0252


def bites(M):
    """Four turned cubes balanced on each other, each with a ball or a bar taken out of it."""
    z = 0
    for n, s, a, mat, tint in (('bite', 1.0, .30, 'ceramicW', CHAR), ('biteB', .86, -.42, 'walnut', '#c4a48c'), ('bite', .72, .95, 'ceramicW', '#f4ead8'), ('biteB', .46, .2, 'ceramicW', '#dc5a22')):
        part(n, M @ T_(.0012 * n.count('B'), 0, z + .035 * s) @ R_(a, 'Z'), mat, tint, 'z', .001 * s, 25); z += .0701 * s


def vase(M, prof, tint, seg=36):
    n = curve([(q[0], 0, q[1]) for q in prof], 22); o = [(max(p.x, 0), p.z) for p in n]
    lathe('vase', [(0, 0), (o[0][0] - .002, 0)] + o + [(o[-1][0] - .0035, o[-1][1] + .0008), (o[-1][0] - .0050, o[-1][1] - .003), (o[-1][0] - .0040, o[-1][1] - .030), (0, o[-1][1] - .034)], 'ceramicW', (0, 0, 0), seg, parent=M, bake='V', smooth=70, tint=tint)


def lid_box(M, w, d, h, tint, tag):
    """A card box with a shallow lid and a label in a steel holder."""
    from room import P
    block('boxBody', (w - .004, d - .004, h - .002), (0, 0, h / 2 - .001), 'paper', .07, .0012, parent=M, tint=tint); block('boxLid', (w, d, .040), (0, 0, h - .020), 'paper', .07, .0014, parent=M, tint=tint)
    y = -d / 2 + .0016
    panel('boxTag', .064, .0243, 'printUnit', (0, y - .0012, h * .36), uv=P[tag], parent=M, bake='V')
    for s in (-1, 1): block('boxTagRim', (.070, .0016, .0024), (0, y - .0012, h * .36 + s * .0132), 'steel', .05, 0, parent=M); block('boxTagRim', (.0024, .0016, .0264), (s * .0338, y - .0012, h * .36), 'steel', .05, 0, parent=M)


def trailing(M):
    """A pothos on the top shelf by the door side: its vines come over the edge and down past the shelves."""
    from bed_extra import heart, soil, look
    c = M.translation; r = random.Random(29)
    vase(M, [(.034, 0), (.046, .006), (.0560, .040), (.0575, .078), (.0570, .092)], '#d9cfbe', 36); soil(c, .0520, .076, 6, 30, .005)
    edge = YS + .026; keep = lambda x: max(x, A0 + .014)      # inside the upright until they are past its front
    for v, (dx, L, dr) in enumerate(((-.092, .56, .003), (-.070, .88, -.002), (-.056, .33, .003), (-.034, .20, .004), (.012, .07, .008), (.050, .10, .020), (.095, .05, .02))):
        P_ = [c + V3((dx * .4, .010, .078)), c + V3((dx * .7, .040, .112 + r.uniform(0, .01))), V3((keep(c.x + dx * .9), c.y + .078, c.z + .088)), V3((keep(c.x + dx), edge - .010, c.z + .030)), V3((c.x + dx, edge + .010, c.z - .040))]
        k = max(1, round(L / .11)); P_ += [V3((c.x + dx + dr * q + r.uniform(-.012, .012), edge + .010 + r.uniform(-.004, .008), c.z - .035 - L * q / k)) for q in range(1, k + 1)]
        nodes = max(4, round((L + .14) / .050)); cv = curve(P_, nodes * 3); sw = dict(sway=.004, swayTop=c.z)
        tube('vineU', cv, lambda t: .0020 - .0009 * t, 'leaf', 5, bake='V', tint='#6f8a42', smooth=80, **sw)
        for i in range(1, nodes + 1):
            j = min(i * 3, len(cv) - 1); p = cv[j]; f = i / nodes; side = 1 if (i + v) % 2 else -1; s = (.060 - .028 * f) * r.uniform(.85, 1.15); hang = p.z < c.z + .04
            d = V3((side * r.uniform(.5, 1), r.uniform(.25, .7), r.uniform(.05, .5))).normalized() if hang else V3((side * .7, .4, .8)).normalized(); tip = p + d * r.uniform(.020, .034)
            if hang: tip.y = max(tip.y, edge + .012)
            tube('petioleU', [p, p.lerp(tip, .5) + V3((0, 0, .003)), tip], .0010, 'leaf', 4, bake='V', tint='#86a04c', caps=False, **sw)
            fwd = V3((side * r.uniform(.15, .7), r.uniform(.10, .40), -1)) if hang else V3((side * .6, .7, -.1)); face = V3((.25 * side + r.uniform(-.3, .3), 1, .30)) if hang else V3((side * .2, .3, 1))
            heart('pothosU', s * 1.16, s, look(tip, fwd, face.normalized()), r.choice(('#3f7238', '#4a7f3d', '#376536', '#558a42')), '#b9c766', r, r.uniform(.25, .7), r.uniform(.15, .42), **sw)


def timer(M):
    """The solve timer: a slab with two hand rests and a display between them. +y of M is away from the hands."""
    from room import P
    w, d = .270, .0905
    block('timer', (w, d, .020), (0, 0, .0102), 'absDark', .04, .0055, 3, parent=M, tint='#ffffff')
    panel('timerTop', w - .010, d - .008, 'printUnit', (0, 0, .02025), (-math.pi / 2, 0, 0), uv=P['timerTop'], nx=6, ny=3, parent=M, bake='V')
    block('timerRim', (.092, .042, .0050), (0, -.002, .0220), 'black', .03, .0015, parent=M)
    panel('timerLcd', .078, .030, 'black', (0, -.002, .02462), (-math.pi / 2, 0, 0), parent=M, bake='N', live='timer')
    for s in (-1, 1): lathe('timerBtn', [(0, .0030), (.0042, .0028), (.0050, .0014), (.0050, 0)], 'gloss', (s * .014, -.0325, .0202), 14, parent=M, bake='V', tint=CREAM if s < 0 else ORANGE)


def hifi(CUB):
    from room import P
    z = TOP; turntable(T_(2.062, FRONT + .216, z) @ R_(math.pi, 'Z'))
    for i, (x, a) in enumerate(((1.754, .05), (2.363, -.045))): speaker(T_(x, FRONT + .168, z) @ R_(math.pi + a, 'Z'), i)
    y = FRONT + .040
    for i, (x, e) in enumerate(((1.754, 1.90), (2.363, 2.22))):
        for q in (0, 1):
            s = 1 if e > x else -1
            tube('spkWire', curve([(x - .012 + q * .024, FRONT + .056, z + .070), (x - .012 + q * .024, FRONT + .046, z + .045), (x + s * .03, y - .006, z + .006 + q * .003), ((x + e) / 2, y - .010, z + .0042 + q * .0030), (e, y - .004, z + .004 + q * .003), (e + s * .01, FRONT + .050, z + .030)], 22), .0016, 'gloss', 5, bake='V', tint=('#8d3a18', '#17171a')[q], smooth=80)
    # Records in both cubbies. One is halfway out: that is the other side of the music
    r = random.Random(23); zf = .4045; y1 = YF - .034; a, b = CUB
    spines([(b[0] + .001, b[1] - .001, zf, 0), (a[0] + .118, a[1] - .001, zf, 0), (a[0] + .001, a[0] + .083, zf, 0)], y1, r, P)
    M = T_(a[0] + .101, y1 - .102, zf + .0004) @ R_(-math.pi / 2 - .012, 'Z') @ R_(-.012, 'X')
    sleeve(M, 'lpArt', P, t=.0046, art2='lpB', mat='printUnit', live='mvLp'); lathe('lpEdge', [(0, .0010), (.150, .0010), (.1507, 0), (.150, -.0010), (0, -.0010)], 'gloss', (-.0052, 0, .1572), 40, (math.pi / 2, 0, 0), parent=M, bake='V', live='mvLp', smooth=30, tint='#101012')
    pivot('mvLp', M @ V3((0, 0, .1572)))


def bin_(M):
    """The box that slides out, with what gets lost: leads, a ball, a cube."""
    from room import P
    from extras import cube_n
    k = dict(live='mvBin', bake='V')
    fabric_bin(M, .262, .252, .150, '#57534f', **k); pivot('mvBin', M @ V3((0, 0, 0)))
    coil('binCable', (-.050, .045, .012), .046, .0034, 6, M, 'gloss', '#1b1c1f', 2, **k); coil('binCable2', (.060, -.055, .012), .038, .0026, 5, M, 'gloss', '#e6ddc9', 5, **k)
    block('binBox', (.080, .060, .070), (-.070, -.070, .0420), 'paper', .06, .001, rot=(0, 0, .22), parent=M, tint=ORANGE, **k)
    lathe('binBall', [(0, .033)] + [(.033 * math.sin(a), .033 * math.cos(a)) for a in [math.pi * i / 10 for i in range(1, 10)]] + [(0, -.033)], 'rug', (.062, .055, .046), 18, (.4, .2, 0), parent=M, tint='#c8cf4a', smooth=80, **k)
    cube_n(3, M @ T_(.005, .000, .0355) @ R_(.7, 'Z'), .057, 41, fine=False, **k)


def upright(x, z, n, seed, picks, y=YB + .105):
    """Books on edge, running towards the door."""
    from room import book
    M = T_(x, y, z) @ R_(math.pi, 'Z'); q = random.Random(seed); u = 0
    for i in range(n):
        t, h = q.uniform(.018, .034), q.uniform(.165, .212); last = i == n - 1
        if last: t, h = .024, .186; u += h * math.sin(.15) * .98
        book(t, h, .150, picks[i % len(picks)], M @ T_(u + t / 2, q.uniform(-.004, .004), .0002 + (t / 2 * math.sin(.15) if last else 0)) @ R_(-.15 if last else 0, 'Y'), 'V'); u += t + .001


def flat(x, y, z, picks, a, seed=1):
    """Books lying down. Returns the height of the top one."""
    from room import book
    q = random.Random(seed)
    for k in picks:
        t, h, w = q.uniform(.017, .028), q.uniform(.175, .205), q.uniform(.130, .148)
        book(t, h, w, k, T_(x, y, z + t / 2 + .0003) @ R_(a + q.uniform(-.10, .10), 'Z') @ R_(-math.pi / 2, 'Y') @ T_(0, 0, -h / 2), 'V'); z += t + .0006
    return z


def collection():
    from extras import cube_n
    q = Quads(); f = lambda i, x, z, **k: small_frame(q, i, x, z, **k); s1, s2, s3, s4 = (s + .0003 for s in SHELVES); turned = lambda x, y, z, a: T_(x, FRONT + y, z) @ R_(a, 'Z')
    FRAMES.clear()
    # Gallery side, from the eye line out: two pots between two pictures
    f(0, 2.340, s2, turn=.10); f(1, 1.862, s2, turn=-.14)
    vase(turned(2.130, .150, s2, 0), [(.036, 0), (.046, .010), (.0625, .045), (.0600, .080), (.0350, .106), (.0240, .118), (.0290, .132)], '#3a3633'); vase(turned(2.010, .195, s2, 0), [(.024, 0), (.032, .006), (.0410, .030), (.0385, .054), (.0260, .069), (.0220, .078), (.0240, .084)], '#4a4541', 32)
    f(3, 2.352, s1, turn=.07); f(4, 2.150, s1, turn=-.04); f(5, 1.942, s1, turn=-.10, y=YB + .118)
    cube_n(4, turned(1.810, .165, s1 + .0315, .42), .061, 6, turn=.35)
    bites(turned(2.316, .150, s3, .2)); f(7, 2.105, s3, turn=.05); f(8, 1.895, s3 + .056, hung=True)
    lid_box(T_(2.300, FRONT + .150, s4) @ R_(math.pi - .03, 'Z'), .250, .205, .150, '#4b4744', 'tag0'); lid_box(T_(2.296, FRONT + .148, s4 + .1505) @ R_(math.pi + .07, 'Z'), .175, .135, .070, ORANGE, 'tag2')
    upright(2.110, s4, 9, 3, (7, 6, 0, 1, 4, 6, 7, 5, 0))
    # Door side: the puzzles on the eye line
    f(2, .918, s2, turn=.10, y=YB + .100)
    dodecahedron(turned(.790, .185, s2, .5), .0365); cube_n(5, turned(.682, .150, s2 + .0335, -.45), .066, 8, True); pyramid(turned(.562, .175, s2, .4))
    bin_(turned(.628, .160, s1, .02)); f(6, .888, s1, turn=.08)
    f(9, .912, s3, turn=.06); f(10, .612, s3, turn=-.10)
    z = flat(.764, FRONT + .150, s3, (6, 7), math.pi / 2 + .1, 4); cube_n(2, turned(.768, .165, z + .0255, .3), .050, 3)
    wood_cube(turned(.868, .152, s4, -.22)); trailing(turned(.542, .172, s4, 0))
    # The counter: where cubes are solved, and a cat that watches
    f(11, .600, 1.004 - .079 + .055, hung=True)
    timer(turned(.700, .315, TOP, .06) @ R_(math.pi, 'Z')); unfinished(turned(.612, .160, TOP, -.10)); cat(turned(.905, .165, TOP + .0002, math.radians(62)))
    c = (1.578, FRONT + .318, TOP + .0292); cube_n(3, T_(*c) @ R_(.5, 'Z'), .057, 91, live='mvLoose'); pivot('mvLoose', c)
    q.done('logos', 'paper', bake='N', live='logos', smooth=10)
    FRAMES.sort()


def build(solid):
    CUB = carcass(solid)
    poster((V1 + V2) / 2, 1.585)
    collection(); hifi(CUB)
    solid('hifi', 1.845, 2.45, FRONT, YC, TOP, TOP + .14); solid('speakers', 1.665, 1.845, FRONT, FRONT + .272, TOP, TOP + .275)
