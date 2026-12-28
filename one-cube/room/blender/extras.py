"""The far half of the room: the reading corner by the window, the door side, and the right wall.

Things that move or change at run time carry live='mv...' (moved as one piece) or bake='N' (drawn live).
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler
from lib import *
import lib

W, D, H = 5.0, 4.2, 2.65
FRONT = -D / 2


def cube_n(n, M, s, seed, solved=False, bake='V'):
    """An n by n puzzle: one dark body with raised tiles, light enough to have several."""
    from room import CUBEC
    r = random.Random(seed)
    make('cubeBody', cube(s * .985, s * .985, s * .985, s * .035, 2), 'absDark', bake=bake, parent=M)
    c = s / n
    ax = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1))]
    by = {}
    for f, (a, u, v) in enumerate(ax):
        a, u, v = Vector(a), Vector(u), Vector(v)
        for i in range(n):
            for j in range(n):
                k = f if solved else r.randrange(6)
                bm = by.setdefault(k, bmesh.new())
                p = [a * (s / 2 + .0006) + u * ((i + .5) * c - s / 2 + q[0]) + v * ((j + .5) * c - s / 2 + q[1]) for q in rrect(c * .86, c * .86, c * .13, 2)]
                bm.faces.new([bm.verts.new(q) for q in p])
    for k, bm in by.items():
        bm.normal_update()
        make('cubeTiles', bm, 'gloss', bake=bake, parent=M, tint=CUBEC[k], recalc=False)


def frame(name, k, loc, rz, w, h, mat='oak', prn='print2', mount=0.0):
    from room import P
    M = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, 'Z')
    for s in (-1, 1):
        box('pf', (.020, .020, h + .040), (s * (w / 2 + .010), -.010, 0), mat, .003, 2, parent=M, grain='z')
        box('pf', (w + .040, .020, .020), (0, -.010, s * (h / 2 + .010)), mat, .003, 2, parent=M)
    panel(name, w, h, prn, (0, -.008, 0), uv=P[k], parent=M)


def shade(c, r0, r1, z0, z1, seg=96, pleat=.0022):
    n = 12
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    g = [[bm.verts.new(((r0 + (r1 - r0) * j / n + pleat * (1 if i % 2 else -1)) * math.cos(2 * math.pi * i / seg), (r0 + (r1 - r0) * j / n + pleat * (1 if i % 2 else -1)) * math.sin(2 * math.pi * i / seg), z0 + (z1 - z0) * j / n)) for i in range(seg)] for j in range(n + 1)]
    for j in range(n):
        for i in range(seg):
            q = (i + 1) % seg
            f = bm.faces.new((g[j][i], g[j][q], g[j + 1][q], g[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (a / seg * 6.28 * r0, b / n * (z1 - z0))
    bm.normal_update()
    make('flShade', bm, 'shade', c, uv=None, recalc=False, bake='V', smooth=20 if pleat else 60, live='shade')
    for z_, r_ in ((z0, r0 + .0015), (z1, r1 + .0015)):
        tube('flTrim', [(r_ * math.cos(a), r_ * math.sin(a), z_) for a in [2 * math.pi * i / 48 for i in range(49)]], .0025, 'mustard', 6, c, caps=False, bake='V')


def reading_corner(solid):
    # Floor lamp between the door and the window
    c = Vector((-2.23, -1.78, 0))
    lathe('flBase', [(0, .026), (.030, .026), (.120, .020), (.138, .014), (.142, .006), (.140, 0), (0, 0)], 'walnut', c, 56, bake='V')
    tube('flStem', [(c.x, c.y, .02), (c.x, c.y, .6), (c.x, c.y, 1.1), (c.x, c.y, 1.60)], .0085, 'brass', 14, bake='V')
    lathe('flCollar', [(.0085, 0), (.020, .003), (.022, .014), (.016, .026), (.0085, .030)], 'brass', c + Vector((0, 0, .024)), 24, bake='V')
    lathe('flFinial', [(0, .022), (.006, .018), (.008, .010), (.004, .002), (.010, 0)], 'brass', c + Vector((0, 0, 1.60)), 18, bake='V')
    shade(c, .215, .150, 1.32, 1.585, 110, .0016)
    for k in range(3):
        a = k * 2.094
        tube('flArm', [(c.x, c.y, 1.578), (c.x + .15 * math.cos(a), c.y + .15 * math.sin(a), 1.578)], .0022, 'brass', 6, bake='V')
    lathe('flBulb', [(0, 1.375), (.018, 1.380), (.031, 1.405), (.029, 1.438), (.014, 1.460), (0, 1.462)], 'shade', c, 22, bake='N', live='bulbFloor')
    tube('flChain', [(c.x + .05, c.y + .06, 1.40), (c.x + .05, c.y + .06, 1.20)], .0011, 'brass', 6, bake='V')
    lathe('flPull', [(0, .02), (.005, .016), (.006, .006), (0, 0)], 'brass', c + Vector((.05, .06, 1.182)), 12, bake='V')
    lib.floorLamp = c + Vector((0, 0, 1.43))
    solid('floorLamp', c.x - .14, c.x + .14, c.y - .14, c.y + .14, 0, 1.6)
    # Round side table with a deck of cards, a book and a mug
    t, h = Vector((-1.98, -1.36, 0)), .50
    lathe('rtTop', [(0, h - .022), (.150, h - .022), (.176, h - .016), (.180, h - .008), (.178, h - .001), (.172, h), (0, h)], 'honey', t, 64, bake='V')
    for k in range(3):
        a = k * 2.094 + .5
        d = Vector((math.cos(a), math.sin(a), 0))
        tube('rtLeg', [t + d * .085 + Vector((0, 0, h - .02)), t + d * .115 + Vector((0, 0, .25)), t + d * .150 + Vector((0, 0, .001))], lambda q: .0135 - .004 * q, 'honey', 12, bake='V')
    solid('sideTable', t.x - .17, t.x + .17, t.y - .17, t.y + .17, 0, h)
    m = Matrix.Translation(t + Vector((-.055, .05, h + .012))) @ Matrix.Rotation(.5, 4, 'Z') @ Matrix.Rotation(-math.pi / 2, 4, 'Y') @ Matrix.Translation((0, 0, -.10))
    from room import book, P
    book(.024, .20, .14, 4, m, 'V')
    m = Matrix.Translation(t + Vector((.075, -.045, h))) @ Matrix.Rotation(-.35, 4, 'Z')
    box('deck', (.0630, .0880, .0150), (0, 0, .0076), 'paper', .0008, 1, parent=m, bake='V', tint='#efe6d4')
    for i, a in enumerate((.95, .70, .42)):
        q = m @ Matrix.Translation((-.030, -.030, .0004 + .0005 * i)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((-.012, .085, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
        panel('fan', .063, .088, 'print2', (0, 0, 0), uv=P['cardBack'], parent=q, bake='V')
    q = m @ Matrix.Translation((0, 0, .0156)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
    panel('card', .063, .088, 'print2', (0, 0, 0), parent=q, bake='N', live='card')
    c = t + Vector((.03, .10, h))
    lathe('mug2', [(0, .004), (.030, .004), (.034, .010), (.038, .030), (.0385, .078), (.0395, .082), (.0380, .083), (.0355, .080), (.0345, .030), (.028, .014), (0, .012)], 'terracotta', c, 36, bake='V')
    tube('mug2H', curve([(.036, 0, .068), (.055, 0, .068), (.061, 0, .048), (.054, 0, .028), (.037, 0, .022)], 18), .0050, 'terracotta', 10, c, (0, 0, 2.2), bake='V')
    # Two prints on the window wall
    frame('moves', 'moves', (-W / 2, -1.60, 1.66), math.pi / 2, .42, .56, 'oak')
    frame('botanic', 'botanic', (-W / 2, -1.13, 1.74), math.pi / 2, .27, .36, 'walnut')
    # A folded blanket and a magazine by the pouf
    m = Matrix.Translation((-1.70, -.42, 0)) @ Matrix.Rotation(.35, 4, 'Z')
    for i, tint in enumerate(('#d9c7a2', '#d9c7a2', '#c98f5a')):
        box('blanket', (.30 - .012 * i, .40 - .014 * i, .034), (.004 * i, -.003 * i, .018 + i * .034), 'cloth', .015, 4, parent=m, bake='V', tint=tint)


def garment(solid):
    """Hook rail beside the door: a jacket, a tote, and shoes under them."""
    from room import P
    y, z = FRONT, 1.70
    box('hookRail', (.62, .018, .085), (-.55, y + .010, z), 'honey', .004, 2)
    xs = (-.79, -.625, -.48, -.342)
    for x in xs:
        tube('peg', [(x, y + .018, z - .008), (x, y + .055, z + .004), (x, y + .085, z + .016)], lambda t: .0075 + .003 * (t > .8), 'walnut', 12, bake='V')
        lathe('pegEnd', [(0, .006), (.010, .004), (.0125, 0), (.010, -.005), (0, -.007)], 'walnut', (x, y + .087, z + .017), 16, (-1.2, 0, 0), bake='V')
    # Jacket: a flattened tube that hangs in soft vertical folds from one hook
    r = random.Random(4)
    n, m = 96, 40
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    ph = [r.uniform(0, 6.28) for _ in range(8)]
    rows = []
    L = .74
    for j in range(m + 1):
        v = j / m
        wide = .035 + .165 * min(1, (v / .16)) ** .62 + .030 * v
        deep = .020 + .046 * min(1, v / .25) + .012 * math.sin(v * 3)
        row = []
        for i in range(n):
            a = 2 * math.pi * i / n
            fold = .0085 * min(1, v * 3) * math.sin(a * 9 + ph[0] + 1.7 * math.sin(v * 3 + ph[1])) + .005 * v * math.sin(a * 17 + ph[2] + v * 2)
            ca, sa = math.cos(a), math.sin(a)
            x = (wide + fold) * math.copysign(abs(ca) ** .80, ca)
            yy = (deep + fold * .9) * math.copysign(abs(sa) ** .80, sa)
            z_ = -v * L - .012 * abs(ca) * (v < .3) - .010 * v * math.sin(a * 2 + ph[3])
            row.append(bm.verts.new((x + .010 * v * math.sin(v * 4), yy + deep * .9, z_)))
        rows.append(row)
    for j in range(m):
        for i in range(n):
            q = (i + 1) % n
            f = bm.faces.new((rows[j][q], rows[j][i], rows[j + 1][i], rows[j + 1][q]))
            for lp, (a, b) in zip(f.loops, ((i + 1, j), (i, j), (i, j + 1), (i + 1, j + 1))):
                lp[l].uv = (a / n * .8, -b / m * L)
    bm.normal_update()
    J = Matrix.Translation((-.625, y + .022, z + .010)) @ Matrix.Scale(.88, 4)
    make('jacket', bm, 'denim', parent=J, uv=None, recalc=False, bake='V', smooth=80)
    for s in (-1, 1):
        pts = [(s * .105, .050, -.062), (s * .160, .056, -.105), (s * .194, .062, -.20), (s * .212, .066, -.36), (s * .206, .074, -.50), (s * .200, .078, -.60)]
        cv = curve(pts, 22)
        tube('sleeve', cv, lambda t: (.050 - .012 * t) * min(1, .55 + 4 * t) + .0035 * math.sin(t * 34 + s) + .002 * math.sin(t * 61), 'denim', 18, parent=J, bake='V', smooth=80)
        lathe('cuff', [(.034, 0), (.0405, .001), (.0415, .014), (.0410, .034), (.036, .036)], 'denim', (s * .200, .0785, -.622), 22, parent=J, bake='V', tint='#c9d2d6')
    # Placket, buttons, pockets, collar
    box('placket', (.030, .004, .60), (.010, .1360, -.42), 'denim', .0015, 1, (-.045, 0, 0), parent=J, bake='V', tint='#d5dde0')
    for k in range(6):
        lathe('button', [(0, .003), (.006, .0028), (.0072, .001), (.0072, 0)], 'brass', (.010, .1365 + .0045 * k * .2, -.17 - k * .098), 14, (-math.pi / 2, 0, 0), parent=J, bake='V')
    for s in (-1, 1):
        box('pocket', (.085, .006, .090), (s * .085 + .008, .124, -.275), 'denim', .003, 2, (-.05, 0, s * -.22), parent=J, bake='V', tint='#d5dde0')
        bm = bmesh.new()
        g = [[bm.verts.new((s * (.012 + .070 * u), .030 + .070 * (1 - u) ** .6 + .008 * w, -.020 - .055 * w - .035 * u * (1 - w))) for w in (0, .5, 1)] for u in [k / 8 for k in range(9)]]
        for a in range(8):
            for b in range(2):
                bm.faces.new((g[a][b], g[a + 1][b], g[a + 1][b + 1], g[a][b + 1]) if s > 0 else (g[a][b], g[a][b + 1], g[a + 1][b + 1], g[a + 1][b]))
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.005)
        bm.normal_update()
        make('collar', bm, 'denim', parent=J, bake='V', smooth=60, tint='#dfe5e7')
    # Tote
    T = Matrix.Translation((-.345, y + .050, z - .50))
    n, m = 26, 26
    for side in (1, -1):
        def bend(u, v, side=side):
            e = (1 - abs(2 * u - 1) ** 3) * (1 - abs(2 * v - 1) ** 4)
            return -side * (.004 + .026 * e + .004 * math.sin(u * 17 + v * 4) * e + .003 * math.sin(v * 21 + u * 3) * e)
        panel('tote', .30, .34, 'print2', (0, 0, 0), (0, 0, math.pi if side > 0 else 0), uv=P['tote'] if side > 0 else P['white2'], nx=n, ny=m, bend=lambda u, v: bend(u, v) * (1 if side > 0 else 1), parent=T, bake='V', smooth=80) if side > 0 else None
    for k in (0, 1):
        off = .010 * k
        tube('strap', curve([(-.075, .006 + off, .165), (-.055, .018 + off, .30), (-.012, .030 + off, .468), (.006, .034 + off, .478), (.024, .030 + off, .465), (.066, .018 + off, .30), (.078, .006 + off, .165)], 34), .0065, 'cloth', 8, parent=T, bake='V', tint='#ddcfb2')
    # Sneakers, side by side
    def shoe(M, tint):
        L_, secs = .275, []
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
        N = 22; rows = []
        for j in range(27):
            t = j / 26
            w = .036 + .014 * math.sin(math.pi * min(1, t * .95 + .08)) + .006 * (t > .55) * math.sin(math.pi * (t - .55) / .45)
            w *= (1 - max(0, (t - .86) / .14) ** 2.2 * .72) * (1 - max(0, (.07 - t) / .07) ** 2 * .45)
            top = .088 - .040 * max(0, min(1, (t - .30) / .42)) ** 1.1 - .018 * max(0, (t - .80) / .20) ** 2
            row = []
            for i in range(N):
                a = math.pi * i / (N - 1)
                x = w * math.copysign(abs(math.cos(a)) ** .72, math.cos(a)); z_ = .026 + (top - .026) * math.sin(a) ** .62
                row.append(bm.verts.new((x, (t - .5) * L_, z_)))
            rows.append(row)
        for j in range(26):
            for i in range(N - 1):
                if 3 <= j <= 9 and 8 <= i <= 12:
                    continue
                f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                for lp in f.loops: lp[l].uv = (lp.vert.co.x + lp.vert.co.z, lp.vert.co.y)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.004)
        bm.normal_update()
        make('shoe', bm, 'cloth', parent=M, uv=None, bake='V', smooth=70, tint=tint)
        ring = lambda k: [Vector((v.x * k, v.y * (1 + (k - 1) * .5), 0)) for v in outline]
        outline = [Vector((rw, (t - .5) * L_, 0)) for t, rw in [(j / 26, (.036 + .014 * math.sin(math.pi * min(1, j / 26 * .95 + .08)) + .006 * (j / 26 > .55) * math.sin(math.pi * (j / 26 - .55) / .45)) * (1 - max(0, (j / 26 - .86) / .14) ** 2.2 * .72) * (1 - max(0, (.07 - j / 26) / .07) ** 2 * .45)) for j in range(27)]]
        outline = outline + [Vector((-v.x, v.y, 0)) for v in outline[::-1]]
        bm = bmesh.new()
        rr = [[bm.verts.new((v.x, v.y, z_)) for v in ring(k)] for k, z_ in ((1.02, 0), (1.10, .004), (1.10, .026), (1.05, .031), (.98, .031))]
        n_ = len(outline)
        for a, b in zip(rr, rr[1:]):
            for i in range(n_):
                j = (i + 1) % n_
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(rr[0][::-1])
        bm.normal_update()
        make('sole', bm, 'absLight', parent=M, bake='V', smooth=50)
        for k in range(5):
            t = .44 + k * .062
            zt = .089 - .040 * max(0, min(1, (t - .30) / .42)) ** 1.1
            tube('lace', [(-.017, (t - .5) * L_ - .003, zt - .003), (0, (t - .5) * L_, zt + .0022), (.017, (t - .5) * L_ + .003, zt - .003)], .0022, 'absLight', 6, parent=M, bake='V')
    for x, a in ((-.70, 3.02), (-.585, 3.22)):
        shoe(Matrix.Translation((x, y + .20, 0)) @ Matrix.Rotation(a + math.pi, 4, 'Z'), '#b9502d')
    # Skateboard standing on its tail
    S = Matrix.Translation((-.345, y + .135, .012)) @ Matrix.Rotation(math.radians(11), 4, 'X') @ Matrix.Rotation(math.radians(3), 4, 'Y')
    n, m = 40, 10
    def deck(z0, flip, mat, uvr, **k):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
        for j in range(n + 1):
            t = j / n; s = t * 2 - 1
            hw = .101 * (1 - max(0, abs(s) - .62) ** 2.6 * 11.2) ** .5 if abs(s) > .62 else .101
            hw = max(.004, hw)
            kick = .055 * max(0, (abs(s) - .60) / .40) ** 1.35
            g.append([bm.verts.new((hw * (2 * i / m - 1), -kick - .010 * (1 - (2 * i / m - 1) ** 2) * 0 + .004 * (2 * i / m - 1) ** 2 + z0, t * .80)) for i in range(m + 1)])
        for j in range(n):
            for i in range(m):
                vs = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])
                f = bm.faces.new(vs[::-1] if flip else vs)
                for lp in f.loops:
                    u, v = lp.vert.co.x / .202 + .5, lp.vert.co.z / .80
                    lp[l].uv = (uvr[0] + (uvr[2] - uvr[0]) * v, uvr[1] + (uvr[3] - uvr[1]) * u) if uvr else (lp.vert.co.x, lp.vert.co.z)
        bm.normal_update()
        make('deckS', bm, mat, parent=S, uv=None, recalc=False, bake='V', smooth=50, **k)
    deck(.0055, True, 'print2', P['skate']); deck(-.0055, False, 'absDark', None)
    edge = [Vector(((.101 if abs(t * 2 - 1) <= .62 else max(.004, .101 * max(0, 1 - (abs(t * 2 - 1) - .62) ** 2.6 * 11.2) ** .5)) * s_, -.055 * max(0, (abs(t * 2 - 1) - .60) / .40) ** 1.35 + .004, t * .80)) for s_, ts in ((1, range(0, 41)), (-1, range(40, -1, -1))) for t in [q / 40 for q in ts]]
    tube('deckEdge', edge + [edge[0]], .0058, 'honey', 6, parent=S, caps=False, bake='V')
    for z_ in (.185, .615):
        box('truck', (.062, .014, .085), (0, .014, z_), 'steel', .004, 2, parent=S, bake='V')
        tube('axle', [(-.108, .043, z_), (.108, .043, z_)], .0058, 'steel', 10, parent=S, bake='V')
        box('hanger', (.105, .026, .026), (0, .034, z_), 'steel', .008, 3, parent=S, bake='V')
        for s_ in (-1, 1):
            lathe('wheel', [(0, -.016), (.012, -.016), (.022, -.014), (.0265, -.009), (.0265, .009), (.022, .014), (.012, .016), (0, .016)], 'absLight', (s_ * .092, .043, z_), 28, (0, math.pi / 2, 0), parent=S, bake='V', tint='#f1c777')
    solid('skateboard', -.45, -.24, y, y + .30, 0, .80)
    solid('shoes', -.76, -.52, y, y + .35, 0, .10)


def arcade(solid):
    """Upright cabinet running a small game. The screen and marquee are drawn live."""
    from room import P
    w, x0 = .60, .10
    # Side outline, (depth from the wall, height)
    pr = [(0, 0), (.64, 0), (.66, .02), (.66, .80), (.74, .90), (.735, .955), (.60, 1.005), (.445, 1.36), (.56, 1.43), (.575, 1.45), (.575, 1.64), (.555, 1.66), (0, 1.66)]
    M = Matrix.Translation((x0, FRONT + .025, 0))
    for s in (-1, 1):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
        t = .018
        a = [bm.verts.new((s * (w / 2), p[0], p[1])) for p in pr]; b = [bm.verts.new((s * (w / 2 - t), p[0], p[1])) for p in pr]
        fa = bm.faces.new(a if s > 0 else a[::-1]); bm.faces.new(b[::-1] if s > 0 else b)
        for i in range(len(pr)):
            j = (i + 1) % len(pr)
            bm.faces.new((a[j], a[i], b[i], b[j]) if s > 0 else (a[i], a[j], b[j], b[i]))
        u0, v0, u1, v1 = P['sideart']
        for f in bm.faces:
            for lp in f.loops:
                q = lp.vert.co
                lp[l].uv = (u0 + (u1 - u0) * (q.y / .75 if s > 0 else 1 - q.y / .75), v0 + (v1 - v0) * (q.z / 1.67)) if f is fa else ((P['dark2'][0] + P['dark2'][2]) / 2, (P['dark2'][1] + P['dark2'][3]) / 2)
        bm.normal_update()
        make('arcSide', bm, 'print2', parent=M, uv=None, recalc=False, smooth=30)
        tube('tmold', [Vector((s * (w / 2 - .009), p[0], p[1])) for p in pr[1:]], .0098, 'gloss', 8, parent=M, bake='V', tint='#e0a03a', smooth=60)
    iw = w - .036
    def plate(name, a, b, mat, out, th=.012, tint=None, bake='A', ww=iw, bev=.002):
        """A board across the cabinet between two outline points."""
        a, b = Vector((0, *a)), Vector((0, *b)); d = b - a; L = d.length
        o = Vector((0, *out)); o = (o - d.normalized() * o.dot(d.normalized())).normalized()
        bm = cube(ww, L, th, bev, 1)
        R = Matrix.Translation(M @ ((a + b) / 2 - o * th / 2)) @ Matrix.Rotation(math.atan2(d.z, d.y), 4, 'X')
        return make(name, bm, mat, parent=R, bake=bake, tint=tint)
    plate('arcFront', (.645, .02), (.645, .80), 'absDark', (1, 0))
    plate('arcTop', (0, 1.645), (.56, 1.645), 'absDark', (0, 1))
    plate('arcLip', (.645, .795), (.725, .895), 'absDark', (1, -0.8))
    plate('arcPanel', (.725, .930), (.590, .985), 'absDark', (0.38, 0.93))
    plate('arcEdge', (.728, .893), (.728, .932), 'absDark', (1, 0))
    plate('arcSpeaker', (.45, 1.368), (.555, 1.432), 'absDark', (0.5, -0.85))
    plate('arcBezel', (.585, .990), (.440, 1.362), 'black', (0.93, 0.36), .010, bev=0)
    # Back of the hood and floor of the recess
    # Marquee
    R = M @ Matrix.Translation((0, .565, 1.545)) @ Matrix.Rotation(math.pi, 4, 'Z')
    panel('marquee', iw, .165, 'print2', (0, 0, 0), uv=P['marquee'], parent=R, bake='N', live='marquee')
    for z_ in (1.455, 1.635):
        box('mqTrim', (iw, .012, .014), (0, .568, z_), 'steel', .002, 1, parent=M, bake='V')
    # Screen, laid back in the bezel
    a, b = Vector((0, .585, .990)), Vector((0, .440, 1.362)); d = (b - a).normalized(); nrm = Vector((0, d.z, -d.y))
    def axes(X, Y, Z, at):
        q = Matrix((X, Y, Z)).transposed().to_4x4(); q.translation = at
        return M @ q
    X = Vector((-1, 0, 0))
    R = axes(X, d.cross(X), d, a.lerp(b, .5) + nrm * .001)
    panel('arcade', .43, .3225, 'black', (0, 0, 0), nx=18, ny=14, bend=lambda u, v: -.008 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2), parent=R, bake='N', live='arcade', smooth=60)
    for s in (-1, 1):
        box('bz', (.016, .010, .345), (s * .2235, -.003, 0), 'absDark', .003, 2, parent=R, bake='V')
        box('bz', (.463, .010, .014), (0, -.003, s * .168), 'absDark', .003, 2, parent=R, bake='V')
    # Controls
    a, b = Vector((0, .725, .930)), Vector((0, .590, .985)); d = (b - a).normalized()
    R = axes(X, d, X.cross(d), a.lerp(b, .5))
    pivot('mvStick', R @ Vector((.13, 0, 0)))
    lathe('stickPlate', [(0, .0025), (.034, .0025), (.036, .001), (.036, 0)], 'steel', (.13, 0, 0), 30, parent=R, bake='V')
    tube('stickRod', [(.13, 0, 0), (.13, 0, .055)], .0045, 'steel', 10, parent=R, bake='V', live='mvStick')
    lathe('stickBall', [(0, .034), (.010, .032), (.0165, .024), (.0175, .016), (.0145, .006), (.006, 0), (0, 0)], 'gloss', (.13, 0, .050), 24, parent=R, bake='V', tint='#d23a22', live='mvStick')
    for x, y_, c in ((-.05, -.008, '#e0a03a'), (-.11, .008, '#2f8f8a'), (-.17, .004, '#d95f2b')):
        lathe('btn', [(0, .009), (.010, .0095), (.0135, .008), (.0145, .004), (.018, .0035), (.019, 0)], 'gloss', (x, y_, 0), 26, parent=R, bake='V', tint=c)
    # Coin door and card of instructions
    box('coinDoor', (.20, .010, .27), (0, .652, .36), 'absGrey', .004, 2, parent=M, bake='A', tint='#55524c')
    for s in (-1, 1):
        box('coinSlot', (.050, .010, .070), (s * .045, .660, .42), 'red', .004, 2, parent=M, bake='V')
        box('coinGap', (.004, .004, .026), (s * .045, .6655, .43), 'black', 0, 1, parent=M, bake='V')
    lathe('coinLock', [(0, .006), (.009, .006), (.010, 0)], 'steel', (0, .657, .29), 18, (-math.pi / 2, 0, 0), parent=M, bake='V')
    R = M @ Matrix.Translation((0, .660, .70)) @ Matrix.Rotation(math.pi, 4, 'Z')
    panel('howto', .15, .10, 'print2', (0, 0, 0), uv=P['howto'], parent=R, bake='V')
    # Vent of the speaker
    a, b = Vector((0, .45, 1.368)), Vector((0, .555, 1.432))
    for i in range(9):
        p = a.lerp(b, .5) + Vector(((i - 4) * .024, 0, -.0135))
        box('arcVent', (.012, .055, .002), p, 'black', 0, 1, (math.atan2(b.z - a.z, b.y - a.y), 0, 0), parent=M, bake='V')
    solid('arcade', x0 - w / 2, x0 + w / 2, FRONT, FRONT + .70, 0, 1.68)
    solid('arcadePanel', x0 - w / 2, x0 + w / 2, FRONT, FRONT + .77, .78, 1.0)


def shelf_of_cubes():
    """Wall shelf over the records with a small collection of puzzles."""
    y, z, x0, x1 = FRONT, 1.50, 1.26, 2.30
    box('cubeShelf', (x1 - x0, .15, .024), ((x0 + x1) / 2, y + .076, z), 'honey', .004, 3)
    for x in (x0 + .12, x1 - .12):
        box('cubeBr', (.022, .11, .022), (x, y + .055, z - .023), 'brass', .003, 2, bake='V')
        box('cubeBr', (.022, .012, .085), (x, y + .006, z - .054), 'brass', .003, 2, bake='V')
    top = z + .012
    at = lambda x, dy, s, a: Matrix.Translation((x, y + .078 + dy, top + s / 2 + .0008)) @ Matrix.Rotation(a, 4, 'Z')
    cube_n(2, at(1.345, .004, .050, .5), .050, 3)
    cube_n(3, at(1.445, -.004, .057, -.35), .057, 5)
    cube_n(4, at(1.560, .002, .061, .22), .061, 6)
    cube_n(5, at(1.690, 0, .064, -.5), .064, 8, True)
    # Pyramid
    from room import CUBEC
    s = .098; hgt = s * math.sqrt(2 / 3)
    M = Matrix.Translation((1.825, y + .076, top + .001)) @ Matrix.Rotation(.4, 4, 'Z')
    base = [Vector((s / math.sqrt(3) * math.cos(a), s / math.sqrt(3) * math.sin(a), 0)) for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)]; tip = Vector((0, 0, hgt))
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in base] + [bm.verts.new(tip)]
    for f in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)): bm.faces.new([vs[i] for i in f])
    bm.normal_update(); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.0025, segments=2, profile=.5, affect='EDGES')
    make('pyra', bm, 'absDark', parent=M, bake='V')
    r = random.Random(9)
    for fi, f in enumerate(((0, 1, 3), (1, 2, 3), (2, 0, 3))):
        A, B, C = [([*base, tip])[i] for i in f]; n = (B - A).cross(C - A).normalized(); ctr = (A + B + C) / 3
        if n.dot(ctr - Vector((0, 0, hgt / 4))) < 0: n = -n
        for i in range(3):
            for j in range(3 - i):
                for up in (0, 1):
                    if up and i + j > 1: continue
                    q = [(i, j), (i + 1, j), (i, j + 1)] if not up else [(i + 1, j + 1), (i, j + 1), (i + 1, j)]
                    P3 = [A + (B - A) * (a / 3) + (C - A) * (b / 3) for a, b in q]; m = sum(P3, Vector()) / 3
                    P3 = [ctr + ((m + (p - m) * .80) - ctr) * .93 + n * .0009 for p in P3]
                    bm = bmesh.new(); face = bm.faces.new([bm.verts.new(p) for p in P3]); face.normal_update()
                    if face.normal.dot(n) < 0: face.normal_flip()
                    make('pyraT', bm, 'gloss', parent=M, bake='V', recalc=False, tint=[CUBEC[2], CUBEC[0], CUBEC[5]][fi] if r.random() < .55 else CUBEC[r.choice((0, 2, 4, 5))])
    # Timer: two pads and a display
    T = Matrix.Translation((2.045, y + .085, top + .001)) @ Matrix.Rotation(math.pi - .12, 4, 'Z') @ Matrix.Rotation(.55, 4, 'X')
    box('timer', (.215, .020, .072), (0, 0, .040), 'absDark', .009, 3, parent=T, bake='V')
    panel('timerLcd', .078, .030, 'black', (0, -.0104, .046), parent=T, bake='N', live='timer')
    for s in (-1, 1):
        box('timerPad', (.052, .004, .046), (s * .072, -.0104, .040), 'gloss', .003, 2, parent=T, bake='V', tint='#d95f2b')


def door_side(solid):
    # Light switch by the door
    x, z, y = -.925, 1.14, FRONT
    box('swPlate', (.078, .007, .118), (x, y + .0045, z), 'absLight', .003, 3)
    box('swRocker', (.030, .008, .056), (x, y + .0095, z), 'abs', .003, 3, bake='V', live='mvSwitch')
    pivot('mvSwitch', (x, y + .0095, z))
    for s in (-1, 1):
        lathe('swScrew', [(0, .0012), (.0028, .001), (.003, 0)], 'brass', (x, y + .008, z + s * .044), 12, (-math.pi / 2, 0, 0), bake='V')
    # Sockets
    for px, py, rz in ((-.215 + .72, y, 0), (W / 2, -1.02, math.pi / 2)):
        M = Matrix.Translation((px, py, .27)) @ Matrix.Rotation(rz, 4, 'Z')
        box('socket', (.078, .007, .118), (0, .0045 if not rz else .0125, 0), 'absLight', .003, 3, parent=M)
    # Door mat
    M = Matrix.Translation((-1.49, y + .36, 0)) @ Matrix.Rotation(.03, 4, 'Z')
    box('mat', (.66, .40, .012), (0, 0, .006), 'rug', .005, 2, parent=M, tint='#8a6a48')
    for s in (-1, 1):
        box('matBand', (.66, .030, .0126), (0, s * .15, .0064), 'rug', .004, 1, parent=M, tint='#2b3b3c')
    # Camera on a tripod, pointed at the desk
    c = Vector((2.10, -1.22, 0)); hd = 1.27
    for k in range(3):
        a = k * 2.094 + .35
        d = Vector((math.cos(a), math.sin(a), 0))
        p0, p1 = c + d * .032 + Vector((0, 0, 1.03)), c + d * .30 + Vector((0, 0, .012))
        tube('triLeg', [p0, p0.lerp(p1, .52)], .0125, 'absDark', 10, bake='V')
        tube('triLeg2', [p0.lerp(p1, .50), p1], .0088, 'absGrey', 10, bake='V', tint='#6d6a64')
        lathe('triFoot', [(0, .012), (.013, .010), (.014, .002), (.012, -.010), (0, -.012)], 'black', p1, 14, bake='V')
        lathe('triClamp', [(.012, -.018), (.0155, -.016), (.0155, .016), (.012, .018)], 'black', p0.lerp(p1, .51), 14, bake='V')
        tube('triBrace', [c + Vector((0, 0, .60)), p0.lerp(p1, .42)], .0045, 'absGrey', 8, bake='V', tint='#6d6a64')
    tube('triCol', [c + Vector((0, 0, .58)), c + Vector((0, 0, 1.17))], .013, 'absDark', 14, bake='V')
    lathe('triCrown', [(0, -.03), (.030, -.028), (.036, -.010), (.036, .012), (.026, .024), (0, .026)], 'black', c + Vector((0, 0, 1.035)), 28, bake='V')
    C = Matrix.Translation(c + Vector((0, 0, hd))) @ Matrix.Rotation(math.atan2(-1.6, 3.2 * -1) + math.pi / 2 + math.pi + math.radians(-52), 4, 'Z')
    # Aim it across the room at the desk
    to = Vector((-1.33, 1.70, 1.0)) - (c + Vector((0, 0, hd)))
    C = Matrix.Translation(c + Vector((0, 0, hd))) @ Matrix.Rotation(math.atan2(to.y, to.x) + math.pi / 2, 4, 'Z') @ Matrix.Rotation(-.06, 4, 'X')
    box('panHead', (.050, .060, .062), (0, 0, -.077), 'black', .006, 2, parent=C, bake='V')
    tube('panArm', [(0, .03, -.070), (.03, .13, -.105), (.05, .24, -.145)], lambda t: .0055 if t < .62 else .0095, 'absDark', 10, parent=C, bake='V')
    box('quick', (.056, .056, .012), (0, 0, -.040), 'absGrey', .002, 1, parent=C, bake='V')
    box('camBody', (.128, .056, .074), (0, .006, .004), 'absDark', .010, 3, parent=C, bake='V')
    box('camGrip', (.030, .050, .070), (-.058, -.018, .002), 'black', .010, 3, parent=C, bake='V')
    box('camHump', (.044, .050, .024), (.004, .004, .048), 'absDark', .008, 3, parent=C, bake='V')
    lathe('camLens', [(0, .006), (.024, .008), (.0285, .012), (.0300, .082), (.0310, .086), (.0310, .100), (.0275, .101), (.0265, .092), (.020, .084), (0, .080)][::1], 'black', (.008, -.020, .002), 40, (math.pi / 2, 0, 0), parent=C, bake='V')
    for k, yy in enumerate((.034, .058)):
        lathe('lensRing', [(.0296, 0), (.0318, .001), (.0318, .013), (.0296, .014)], 'absGrey' if k else 'absDark', (.008, -.020 - yy, .002), 40, (math.pi / 2, 0, 0), parent=C, bake='V')
    lathe('lensGlass', [(0, .0905), (.012, .0895), (.0262, .0850)], 'gloss', (.008, -.020, .002), 32, (math.pi / 2, 0, 0), parent=C, bake='V', tint='#141c2a')
    lathe('camDial', [(0, .008), (.0095, .008), (.0105, .006), (.0105, 0)], 'absGrey', (-.046, .006, .040), 22, parent=C, bake='V')
    lathe('camRec', [(0, .003), (.0028, .0026), (.0036, 0)], 'gloss', (-.030, -.0215, .034), 14, (math.pi / 2, 0, 0), parent=C, bake='N', live='rec')
    tube('camStrap', curve([(-.064, .010, .030), (-.090, .030, -.04), (-.070, .050, -.17), (.010, .062, -.215), (.070, .052, -.15), (.088, .030, -.03), (.064, .010, .030)], 40), .0042, 'cloth', 8, parent=C, bake='V', tint='#c9702f')
    solid('tripod', c.x - .20, c.x + .20, c.y - .20, c.y + .20, 0, 1.40)


def fairy():
    """A string of warm bulbs over the bed."""
    lib.fairyAt = []
    pts = []
    ztop, sag = 2.42, .115
    y = D / 2 - .020; x = W / 2 - .020
    anchors = [(0.62, y), (1.24, y), (1.86, y), (x - .01, y - .01), (x, 1.46), (x, .84), (x, .22)]
    wire = []
    for a, b in zip(anchors, anchors[1:]):
        for i in range(12):
            t = i / 12
            wire.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, ztop - sag * 4 * t * (1 - t)))
    wire.append((*anchors[-1], ztop))
    tube('fairyWire', wire, .0016, 'absDark', 6, bake='V', tint='#4d5b44')
    for a in anchors:
        lathe('fairyPin', [(0, .008), (.004, .007), (.005, 0)], 'brass', (a[0], a[1], ztop), 10, bake='V')
    for i in range(3, len(wire) - 1, 3):
        p = wire[i]
        lathe('fairyCap', [(0, 0), (.0045, 0), (.0050, -.010), (.0042, -.013), (0, -.013)], 'absDark', (p[0], p[1], p[2] - .001), 10, bake='V', tint='#4d5b44')
        lathe('fairyBulb', [(0, -.013), (.0045, -.014), (.0085, -.024), (.0080, -.033), (.0035, -.041), (0, -.042)], 'shade', p, 12, bake='N', live='fairy')
        lib.fairyAt.append(Vector((p[0] - (.012 if p[1] < y - .02 else 0), p[1] - (.012 if p[1] >= y - .02 else 0), p[2] - .028)))


def sleeves():
    """Three record sleeves on the wall over the cube shelf."""
    for k, x in enumerate((1.40, 1.78, 2.16)):
        frame('sleeve', f'sleeve{k}', (x, FRONT, 2.02), math.pi, .27, .27, 'oak')


def build(solid):
    sleeves()
    reading_corner(solid); garment(solid); arcade(solid); shelf_of_cubes(); door_side(solid); fairy()
