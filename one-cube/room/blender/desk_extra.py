"""What people leave on a desk: mug, notebook and pen, headphones, fan, cradle, tools and crumbs.

Pieces tagged mv... are moved by the page as one rigid body about the point given to lib.pivot.
"""
import bpy, bmesh, math, json, random
from mathutils import Vector, Matrix, Euler
from lib import *
import lib
from shapes import *

Q = json.load(open(TEX + '/printsDesk.json'))
Tz = Matrix.Translation
TAU = math.tau


def rot(a, ax='Z'):
    return Matrix.Rotation(a, 4, ax)


def mug(at, a):
    """Stoneware: a bare clay foot, glaze that stops short of it, and a pulled handle."""
    k = dict(bake='V', live='mvMug'); M = Tz(at) @ rot(a)
    lathe('mugFoot', [(0, .0062), (.0290, .0062), (.0300, .0060), (.0312, .0062), (.0330, .0060), (.0352, .0075), (.0368, .0100), (.0385, .0185)], 'terracotta', (0, 0, 0), 40, parent=M, tint='#e9c39a', **k)
    o = lathe('mug', [(.0383, .0180), (.0392, .0184), (.0396, .0200), (.0402, .035), (.0408, .060), (.0410, .088), (.0412, .0955), (.0404, .0982), (.0388, .0984), (.0376, .0965), (.0370, .090), (.0366, .060), (.0360, .030), (.0310, .014), (0, .013)], 'ceramicW', (0, 0, 0), 48, parent=M, **k)
    A, B, C = lin('#ffffff'), lin('#c9a77c'), lin('#dfe9e4')
    tone(o, lambda c, n: mix(B, A, (c.z - .018) / .012) if c.z < .04 else mix(A, B, max(0, c.z - .0945) / .004 * .7) if c.z > .0945 else mix(A, C, .5 + .5 * noise.noise(c * 60)))
    # Handle: flattened, thicker where it joins
    p = curve([(.0385, 0, .0820), (.0520, 0, .0860), (.0660, 0, .0760), (.0665, 0, .0560), (.0540, 0, .0370), (.0392, 0, .0320)], 20)
    R = []
    for i, c in enumerate(p):
        d = (p[min(i + 1, 20)] - p[max(i - 1, 0)]).normalized(); s = Vector((0, 1, 0)); u = d.cross(s); t = i / 20; f = 1 + .55 * max(abs(t - .5) * 2 - .75, 0) / .25
        R.append([c + s * math.cos(TAU * j / 12) * .0075 * f + u * math.sin(TAU * j / 12) * .0042 * f for j in range(12)])
    make('mugHandle', skin(R), 'ceramicW', parent=M, smooth=70, **k)
    o = lathe('coffee', [(.0369, .0835), (.0364, .0822), (.0350, .0818), (.020, .0817), (0, .0817)], 'coffee', (0, 0, 0), 32, parent=M, tint='#ffffff', **k)
    lib.pivot('mvMug', at)
    # Cork coaster with a pressed ring
    lathe('coaster', [(0, .0044), (.0380, .0044), (.0400, .0038), (.0420, .0044), (.0480, .0046), (.0500, .0034), (.0500, .0010), (.0490, 0), (0, 0)], 'paper', at - Vector((0, 0, .0052)), 40, bake='V', tint='#a9794c')


def pots(c):
    lathe('potCup', [(0, .003), (.036, .003), (.038, .006), (.0385, .050), (.0385, .0975), (.0375, .1000), (.0355, .0995), (.0350, .095), (.035, .010), (0, .009)], 'teal', c, 36, bake='V')
    r = random.Random(3)
    cols = ['#d8653a', '#e6b84a', '#22363d', '#3f8a86', '#c0392b']
    for i, col in enumerate(cols):       # hexagonal pencils: painted, sharpened, lead
        a = i / 5 * TAU + .4; L = r.uniform(.150, .180); foot = Vector((-.024 * math.cos(a), -.024 * math.sin(a), .0105)); top = Vector((.0325 * math.cos(a), .0325 * math.sin(a), .099)); d = (top - foot).normalized(); e = foot + d * L
        k = dict(parent=Tz(c), bake='V')
        turned('pencil', foot, e, [(0, .0036), (1, .0036)], 'gloss', 6, tint=col, parent=Tz(c)).data
        turned('pencilWood', e, e + d * .015, [(0, .0036), (.02, .0034), (1, .0010)], 'oak', 8, tint='#ffe9c4', parent=Tz(c))
        turned('pencilLead', e + d * .015, e + d * .020, [(0, .0010), (1, .0002)], 'black', 6, parent=Tz(c))
    # Scissors, handles up, and a steel rule
    S = Tz(c + Vector((.006, .004, .012))) @ rot(.5) @ rot(-.10, 'Y')
    for s in (-1, 1):
        make('blade', cube(.0085, .0016, .110, .0004, 1, (s * .003, s * .0009, .055)), 'steel', parent=S @ rot(s * .05, 'Y'), bake='V')
        lp = [Vector((s * .0165 + .0125 * math.cos(TAU * i / 18), s * .0009, .136 + .0195 * math.sin(TAU * i / 18))) for i in range(19)]
        tube('scissorLoop', lp, .0030, 'gloss', 7, parent=S @ rot(s * .05, 'Y'), bake='V', tint='#d8502c', caps=False)
        tube('scissorArm', [Vector((s * .002, s * .0009, .105)), Vector((s * .006, s * .0009, .122))], .0036, 'gloss', 7, parent=S @ rot(s * .05, 'Y'), bake='V', tint='#d8502c')


def notebook(N):
    """Lies open: cloth boards, two swelling blocks of pages, a ribbon. A pen rests in the fold."""
    from room import P, WHITE
    box('nbCover', (.300, .212, .0026), (0, 0, .0014), 'cloth', .001, 1, parent=N, tint='#7b3b2a', bake='V')
    pr = lambda t: .0035 + .0095 * math.sin(math.pi * min(1, t * 1.10 + .02)) ** .75 * (1 - .40 * t)
    for s, k in ((-1, 'pageL'), (1, 'pageR')):
        for layer in range(3):      # a few leaves show at the edges
            wd, y1, dz = .1430 - layer * .0011, .1010 - layer * .0004, -layer * .0016
            bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); n = 14; m = 4 if layer == 0 else 1; u0, v0, u1, v1 = P[k]
            z = lambda t, y: max(.0032, pr(t) + dz + (.0050 * max(0, t - .72) ** 2 / .08 * max(0, (y / y1 - .2)) if layer == 0 and s > 0 else 0))
            g = [[bm.verts.new((s * i / n * wd, -y1 + 2 * y1 * j / m, z(i / n, -y1 + 2 * y1 * j / m))) for i in range(n + 1)] for j in range(m + 1)]
            for j in range(m):
                for i in range(n):
                    q = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]); f = bm.faces.new(q if s > 0 else q[::-1])
                    for lp in f.loops:
                        t = abs(lp.vert.co.x) / wd; b = (lp.vert.co.y + y1) / (2 * y1)
                        lp[l].uv = (u0 + (u1 - u0) * (t if s > 0 else 1 - t), v0 + (v1 - v0) * b) if layer == 0 else (WHITE[0] + .004, WHITE[1] + .004)
            if layer == 2:
                for y in (-y1, y1):
                    hi = [bm.verts.new((s * i / n * wd, y, z(i / n, y))) for i in range(n + 1)]; lo = [bm.verts.new((s * i / n * wd, y, .0027)) for i in range(n + 1)]
                    for i in range(n):
                        f = bm.faces.new((lo[i], lo[i + 1], hi[i + 1], hi[i]))
                        for lp in f.loops: lp[l].uv = (WHITE[0] + .004, WHITE[1] + .004)
            bm.normal_update(); make('page', bm, 'print', parent=N, uv=None, bake='V', recalc=layer == 2, smooth=60, tint=None if layer == 0 else '#efe3c9')
    tube('ribbon', curve([(.001, .100, .0036), (.004, .1085, .0050), (.010, .118, .0012), (.022, .134, .0008), (.020, .150, .0008)], 14), .0014, 'cloth', 5, parent=N, bake='V', tint='#d99a3a')
    # Fountain pen
    a, b = Vector((-.022, -.052, .0195)), Vector((.066, .066, .0178)); k = dict(live='mvPen', parent=N)
    L = (b - a).length; d = (b - a).normalized()
    turned('pen', a, a + d * .078, [(0, .0034), (.03, .0045), (.10, .0050), (.75, .0056), (1, .0056)], 'gloss', 16, tint='#17343a', **k)
    turned('penRing', a + d * .078, a + d * .0835, [(0, .0060), (.1, .0063), (.35, .0063), (.4, .0059), (.6, .0059), (.65, .0063), (.9, .0063), (1, .0060)], 'brass', 16, **k)
    turned('penCap', a + d * .0835, a + d * .138, [(0, .0061), (.6, .0061), (.9, .0055), (.98, .0046), (1, .0032)], 'gloss', 16, tint='#17343a', **k)
    turned('penTip', a + d * .138, a + d * .1395, [(0, .0028), (1, .0020)], 'brass', 10, **k)
    s = d.cross(Vector((0, 0, 1))).normalized(); up = (s.cross(d) * .8 + s * .6).normalized()
    tube('penClip', [a + d * .1350 + up * .0050, a + d * .1335 + up * .0082, a + d * .110 + up * .0080, a + d * .1000 + up * .0074, a + d * .0975 + up * .0070, a + d * .0955 + up * .0076], lambda t: .0010 + .0006 * (t > .75), 'brass', 6, bake='V', **k)
    lib.pivot('mvPen', N @ ((a + b) / 2))


def small_things(T):
    """Between the big things: phone, magazine, pencil and shavings, sticky pad, cube oil and a driver, a loose disk."""
    from room import P
    import computer
    flat = lambda x, y, a, z=0: Tz((x, y, T + z)) @ rot(a)
    # Magazine with a phone face down half on it
    m = flat(-1.650, 1.492, -.13)
    R = [[Vector((p[0], p[1], z)) for p in rrect(.127, .163, .001, 1)] for z in (.0002, .0040)]
    make('magazine', skin(R), 'paper', parent=m, bake='V'); label('magazineP', .1262, .1622, P['magazine'], m, 'print', .0046, 4, 6, lambda u, v: .0030 * max(0, u - .7) ** 2 * (1 - v) * 10 - .0004)
    m = flat(-1.612, 1.440, .28, .0050) @ rot(.030, 'Y')
    ring = lambda g, z: [Vector((p[0], p[1], z)) for p in ring_pts(.0720, .1480, .0110, 5, 0, -g)]
    make('phoneRim', skin([ring(.0012, .0004), ring(.0002, .0012), ring(0, .0022), ring(0, .0060), ring(.0002, .0069), ring(.0008, .0075)]), 'steel', parent=m, bake='V', tint='#8f979c', smooth=40)
    make('phoneBack', skin([ring(.0008, .0074), ring(.0014, .0078)]), 'gloss', parent=m, bake='V', tint='#33484d', smooth=30)
    c = m @ Tz((-.0185, .0560, .0078))
    make('phoneCams', skin([[Vector((p[0], p[1], z)) for p in ring_pts(.0300, .0300, .0080, 4, 0, -g)] for g, z in ((0, -.0004), (0, .0012), (.0006, .0017))]), 'gloss', parent=c, bake='V', tint='#2a3b3f', smooth=40)
    for x, y in ((-.0068, .0068), (-.0068, -.0068), (.0070, 0)):
        lathe('phoneLens', [(.0056, 0), (.0056, .0022), (.0050, .0028), (.0045, .0026)], 'steel', (x, y, .0010), 16, parent=c, bake='V'); lathe('phoneGlass', [(0, .0030), (.0020, .0029), (.0046, .0026)], 'gloss', (x, y, .0010), 16, parent=c, bake='V', tint='#101418')
    # Sketch, a pencil across it, a rubber, and what the sharpener left
    s = flat(-.605, 1.490, .32)
    for i, a in enumerate((.10, 0)):
        q = s @ rot(a) @ Tz((.004 * i, .003 * i, 0))
        if i == 0: label('sheet', .148, .200, Q['white3'], q, 'printDesk', .0004, 3, 4, lambda u, v: .004 * max(0, u - .75) ** 2 * 16 * v, tint='#f4ecdc')
        else: label('sheetP', .105, .140, P['sketch'], q, 'print', .0010, 4, 5, lambda u, v: .006 * max(0, .25 - u) ** 2 * 16 * (1 - v))
    p = flat(-.592, 1.512, 1.05, .0048)
    pa, pb = Vector((-.066, 0, 0)), Vector((.066, 0, 0)); k = dict(parent=p)
    turned('pencil', pa + Vector((.017, 0, 0)), pb, [(0, .0037), (1, .0037)], 'gloss', 6, tint='#e0a033', **k)
    turned('pencilWood', pa + Vector((.017, 0, 0)), pa + Vector((.0025, 0, -.0006)), [(0, .0037), (.03, .0034), (1, .0009)], 'oak', 8, tint='#ffe9c4', **k); turned('pencilLead', pa + Vector((.0025, 0, -.0006)), pa + Vector((-.001, 0, -.0008)), [(0, .0009), (1, .0003)], 'black', 6, **k)
    turned('ferrule', pb, pb + Vector((.011, 0, 0)), [(0, .0038), (.2, .0040), (.25, .0037), (.4, .0040), (.45, .0037), (.6, .0040), (.65, .0037), (1, .0039)], 'brass', 12, **k); turned('pencilRubber', pb + Vector((.011, 0, 0)), pb + Vector((.018, 0, 0)), [(0, .0036), (.8, .0036), (1, .0028)], 'absLight', 10, tint='#e79a8d', **k)
    e = flat(-.690, 1.470, -.55)
    make('eraser', cube(.044, .019, .0110, .0028, 2, (.004, 0, .0056)), 'absLight', parent=e, bake='V', tint='#fbf7ee')
    make('eraserSleeve', cube(.0285, .0197, .0118, .0008, 1, (-.0045, 0, .0059)), 'gloss', parent=e, bake='V', tint='#2c5aa0', smooth=20); label('eraserP', .0270, .0126, Q['eraser'], e @ Tz((-.0045, 0, .01195)))
    r = random.Random(4)
    for i in range(7):            # shavings curl as they come off
        a0, x, y = r.uniform(0, TAU), -.655 + r.gauss(0, .016), 1.432 + r.gauss(0, .010)
        n = r.randint(7, 11); R0, tw = r.uniform(.0032, .0050), r.uniform(.5, .75); g = []
        for j in range(n):
            a = a0 + j * tw; q = 1 + .10 * j / n
            g.append([Vector((R0 * q * math.cos(a), R0 * q * math.sin(a), 0)), Vector((R0 * q * 1.5 * math.cos(a), R0 * q * 1.5 * math.sin(a), .0052)), Vector((R0 * q * 1.62 * math.cos(a), R0 * q * 1.62 * math.sin(a), .0060))])
        for o_, (a, b), col in ((0, (0, 1), '#ffe9c4'), (1, (1, 2), '#e0a033')):
            bm = bmesh.new(); V_ = [[bm.verts.new(v) for v in row] for row in g]
            for A, B in zip(V_, V_[1:]):
                bm.faces.new((A[a], B[a], B[b], A[b]))
            for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
            make('shaving', bm, 'leaf' if 0 else 'paper', parent=Tz((x, y, T + .0004)) @ rot(r.uniform(-.5, .5), 'X') @ rot(r.uniform(-.2, .2), 'Y'), bake='V', recalc=False, tint=col, smooth=60)
    for i in range(16):
        x, y = -.672 + r.gauss(0, .024), 1.452 + r.gauss(0, .014); g = r.uniform(.0005, .0012)
        make('crumb', cube(g * 2.4, g, g, 0, 1, (0, 0, g / 2)), 'absGrey', (x, y, T), (0, 0, r.uniform(0, 3)), bake='V', tint=r.choice(['#e8ded0', '#6a645c', '#caa06c']))
    # Sticky pad
    p = flat(-.905, 1.672, .22)
    bm = cube(.0745, .0745, .0085, 0, 1, (0, 0, .0043)); make('padBlock', bm, 'paper', parent=p, bake='V', tint='#e6c04a')
    label('padTop', .0745, .0745, Q['pad'], p, 'printDesk', .0088, 5, 6, lambda u, v: .0075 * max(0, .55 - v) ** 2 * 2.2)
    # Cube oil, its cap off beside it, a small screwdriver
    b = flat(-.838, 1.752, .5)
    lathe('oil', [(0, 0), (.0095, 0), (.0108, .0012), (.0110, .0300), (.0100, .0335), (.0052, .0362), (.0048, .0400), (.0050, .0402), (.0036, .0416), (.0016, .0520), (.0009, .0524), (0, .0522)], 'gloss', (0, 0, 0), 24, parent=b, bake='V', tint='#f1ead9')
    wrap(b, .0111, .0050, .0285, Q['lube'], 1.75 * math.pi, 20)
    lathe('oilCap', [(0, 0), (.0056, 0), (.0056, .0100), (.0044, .0118), (.0022, .0170), (0, .0174)], 'gloss', (-.816, 1.725, T + .0052), 14, (math.pi / 2, 0, .8), bake='V', tint='#176aed')
    d = flat(-.875, 1.728, -2.55, .0068); fl = 18
    prof = [(-.030, .0040), (-.0288, .0062), (-.020, .0068), (-.012, .0050), (-.0080, .0050), (.004, .0066), (.016, .0066), (.020, .0046), (.0215, .0030)]
    make('driver', skin([[Vector((x_, r_ * (1 - .10 * (i % 3 == 0) * (.004 < r_ and x_ > -.006)) * math.cos(TAU * i / fl), r_ * (1 - .10 * (i % 3 == 0) * (x_ > -.006)) * math.sin(TAU * i / fl))) for i in range(fl)] for x_, r_ in prof]), 'gloss', parent=d, bake='V', tint='#c8402a', smooth=40)
    turned('driverShaft', (.0215, 0, 0), (.073, 0, -.0052), [(0, .0017), (.95, .0017), (1, .0008)], 'steel', 10, parent=d)
    # A second disk, waiting
    computer.disk(flat(-1.052, 1.652, .42, .0018) @ Tz((0, 0, 0)), '#3b4650', 'disk1')
    # Steel bottle with a painted body
    b = flat(-.520, 1.835, 2.75)
    lathe('bottleFoot', [(0, .0006), (.0300, .0006), (.0325, .0020), (.0330, .0110)], 'steel', (0, 0, 0), 36, parent=b, bake='V')
    o = lathe('bottle', [(.0330, .0110), (.0340, .0118), (.0342, .040), (.0342, .080), (.0342, .115), (.0342, .1420), (.0325, .1540), (.0270, .1640), (.0222, .1690), (.0212, .1720)], 'gloss', (0, 0, 0), 40, parent=b, bake='V', tint='#24595c')
    lathe('bottleNeck', [(.0212, .1715), (.0216, .1722), (.0216, .1760), (.0205, .1768)], 'steel', (0, 0, 0), 32, parent=b, bake='V')
    kn = [[Vector(((r_ + .0006 * (i % 2) * (z_ > .178 and z_ < .200)) * math.cos(TAU * i / 48), (r_ + .0006 * (i % 2) * (z_ > .178 and z_ < .200)) * math.sin(TAU * i / 48), z_)) for i in range(48)] for r_, z_ in ((.0205, .1764), (.0226, .1772), (.0230, .1800), (.0230, .1985), (.0218, .2010), (.0190, .2018))]
    make('bottleCap', dome(kn, (0, 0, .2018)), 'absDark', parent=b, bake='V', smooth=40)
    tube('bottleLoop', curve([(-.017, 0, .200), (-.0165, 0, .2125), (0, 0, .2190), (.0165, 0, .2125), (.017, 0, .200)], 16), .0027, 'absDark', 8, parent=b, bake='V')
    wrap(b, .0344, .060, .112, Q['bottle'], TAU, 40)


def wrap(M, r, z0, z1, uv, arc, n):
    """A label round a cylinder."""
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    g = [[bm.verts.new((r * math.cos(arc * i / n), r * math.sin(arc * i / n), z)) for i in range(n + 1)] for z in (z0, z1)]
    for i in range(n):
        f = bm.faces.new((g[0][i], g[0][i + 1], g[1][i + 1], g[1][i]))
        for lp, (a, b) in zip(f.loops, ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))):
            lp[l].uv = (uv[0] + (uv[2] - uv[0]) * a / n, uv[1] + (uv[3] - uv[1]) * b)
    bm.normal_update(); make('wrap', bm, 'printDesk', parent=M, uv=None, recalc=False, bake='V', smooth=80)


def cradle(M):
    """Newton's cradle. Balls hang by two threads from the rails, so they swing along x of M only."""
    make('crBase', skin(along_z([(.0010, .128, .096, .006), (.0022, .130, .098, .007), (.0120, .130, .098, .007), (.0142, .127, .095, .006), (.0148, .122, .090, .004)], 3)), 'walnut', parent=M, bake='V', smooth=40, tint='#8a7468')
    for sx in (-1, 1):
        for sy in (-1, 1): lathe('crFoot', [(0, .0012), (.006, .0012), (.006, 0), (0, 0)], 'black', (sx * .052, sy * .037, 0), 10, parent=M, bake='V')
    h, yr = .128, .036
    for s in (-1, 1):
        q = []
        for (x, z) in ((-.054, .014), (-.054, .040), (-.054, .080), (-.054, h - .010), (-.0515, h - .003), (-.045, h), (-.022, h), (0, h), (.022, h), (.045, h), (.0515, h - .003), (.054, h - .010), (.054, .080), (.054, .040), (.054, .014)):
            q.append((x, s * yr, z))
        tube('crRail', q, .0023, 'chrome', 10, parent=M, bake='V')
        for x in (-.054, .054):
            lathe('crCollar', [(.0023, .0050), (.0044, .0044), (.0050, .0010), (.0050, 0)], 'chrome', (x, s * yr, .0148), 14, parent=M, bake='V')
    R, zb = .0088, .046
    for i in range(5):
        k = dict(live=f'mvBall{i}', parent=M); x = (i - 2) * (2 * R + .00015)
        ball('crBall', R, (x, 0, zb), 'chrome', 20, 14, **k)
        turned('crEye', (x, 0, zb + R - .0005), (x, 0, zb + R + .0022), [(0, .0014), (1, .0011)], 'chrome', 6, **k)
        for s in (-1, 1):
            turned('crThread', (x, 0, zb + R + .0016), (x, s * yr, h - .0020), [(0, .00042), (.5, .00042), (1, .00042)], 'absLight', 4, **k)
            turned('crLoop', (x - .0011, s * yr, h), (x + .0011, s * yr, h), [(0, .0029), (1, .0029)], 'absLight', 8, **k)
        lib.pivot(f'mvBall{i}', M @ Vector((x, 0, h)))
    lib.cradleAxis = M.to_3x3() @ Vector((0, 1, 0))


def fan(M, turn, tip):
    """A small oscillating fan in cream enamel. The head (cage, motor) turns on the stem; the blades turn in the head."""
    from room import P
    cream, dark = dict(tint='#e4efe6'), dict(tint='#3a3f40')
    lathe('fanBase', [(0, .0010), (.0560, .0010), (.0600, .0024), (.0612, .0060), (.0600, .0105), (.0500, .0165), (.0330, .0215), (.0190, .0270), (.0130, .0350), (.0115, .0450), (.0108, .0800)], 'ceramicW', (0, 0, 0), 44, parent=M, bake='V', **cream)
    lathe('fanFoot', [(0, .0012), (.0540, .0012), (.0540, 0), (0, 0)], 'black', (0, 0, 0), 24, parent=M, bake='V')
    for i in range(3):
        a = -1.57 + (i - 1) * .32
        make('fanKey', cube(.0085, .0110, .0048, .0010, 1), 'absLight' if i else 'red', (.0445 * math.cos(a), .0445 * math.sin(a), .0205), (.30, 0, a + 1.57), parent=M, bake='V')
    hz = .150
    lathe('fanCollar', [(.0108, .0790), (.0140, .0800), (.0145, .0830), (.0145, .0905), (.0125, .0930), (0, .0932)], 'chrome', (0, 0, 0), 24, parent=M, bake='V')
    H = M @ Tz((0, 0, hz)) @ rot(turn) @ rot(tip, 'X')          # front of the head faces -y of H
    k = dict(live='mvFan')
    lib.pivot('mvFan', M @ Vector((0, 0, .0930)))
    # Yoke, motor, oscillating knob
    turned('fanNeck', M @ Vector((0, 0, .0925)), H @ Vector((0, .020, -.016)), [(0, .0095), (.3, .0085), (1, .0095)], 'ceramicW', 14, **cream, **k)
    R = [[Vector((r_ * math.cos(TAU * i / 28), y, r_ * math.sin(TAU * i / 28) * .96)) for i in range(28)] for y, r_ in ((-.0120, .0240), (-.0110, .0262), (.0060, .0268), (.0240, .0258), (.0390, .0215), (.0480, .0140))]
    make('fanMotor', dome(R, (0, .0510, 0)), 'ceramicW', parent=H, bake='V', smooth=50, **cream, **k)
    for i in range(5):
        make('fanVent', cube(.0230, .0026, .0014, 0, 1, (0, .0470 - i * .0001, -.0070 + i * .0036)), 'black', parent=H, bake='V', **k)
    turned('fanKnob', H @ Vector((0, .024, .0250)), H @ Vector((0, .024, .0370)), [(0, .0030), (.45, .0030), (.5, .0052), (.95, .0052), (1, .0042)], 'chrome', 12, **k)
    # Cage: a rim, two inner hoops each side, and wires that bulge front and back
    Rc, yc = .0790, -.030
    hoop = lambda r_, y, t, m, n=40, s=6: tube('fanHoop', [Vector((r_ * math.cos(TAU * i / n), y, r_ * math.sin(TAU * i / n))) for i in range(n + 1)], t, m, s, parent=H, bake='V', caps=False, **k)
    hoop(Rc, yc, .0024, 'chrome', 48, 7)
    prof_f = lambda q: yc - .0235 * (1 - q ** 3.2); prof_b = lambda q: yc + .0225 * (1 - q ** 3.2)
    hoop(Rc * .62, prof_f(.62) + .0010, .0009, 'chrome', 32, 4); hoop(Rc * .62, prof_b(.62) - .0010, .0009, 'chrome', 32, 4)
    W = 30
    for side_, pr in ((-1, prof_f), (1, prof_b)):
        for i in range(W):
            a0 = TAU * i / W
            tube('fanWire', [Vector((Rc * q * math.cos(a0 + side_ * .16 * (1 - q)), pr(q), Rc * q * math.sin(a0 + side_ * .16 * (1 - q)))) for q in (.20, .42, .64, .82, .93, 1)], .00085, 'chrome', 4, parent=H, bake='V', caps=False, **k)
    b = [[Vector((r_ * math.cos(TAU * i / 24), y, r_ * math.sin(TAU * i / 24))) for i in range(24)] for y, r_ in ((yc - .0215, .0168), (yc - .0240, .0168), (yc - .0256, .0150))]
    make('fanBadge', dome(b, (0, yc - .0262, 0)), 'red', parent=H, bake='V', smooth=50, **k)
    lathe('fanCap', [(0, .0020), (.0060, .0014), (.0070, 0)], 'chrome', (0, yc - .0256, 0), 16, (math.pi / 2, 0, 0), parent=H, bake='V', **k)
    # Blades: four pitched, rounded paddles on a hub
    kb = dict(live='mvFanBlade', parent=H, bake='V')
    turned('fanHub', (0, yc + .0110, 0), (0, yc - .0110, 0), [(0, .0125), (.8, .0125), (.95, .0100), (1, .0050)], 'absDark', 18, live='mvFanBlade', parent=H)
    turned('fanAxle', (0, -.0110, 0), (0, yc + .0110, 0), [(0, .0030), (1, .0030)], 'steel', 8, live='mvFanBlade', parent=H)
    for j in range(4):
        n, m = 7, 6; bm = bmesh.new(); g = []
        for i in range(n + 1):
            t = i / n; r_ = .0105 + .0585 * t
            hw = .5 * (.42 + .62 * math.sin(math.pi * min(1, .18 + .62 * t))) * (1 - max(0, t - .72) ** 2 * 7.5)
            row = []
            for q in range(m + 1):
                u = q / m * 2 - 1; a = j * TAU / 4 + u * hw + .20 * t
                row.append(bm.verts.new((r_ * math.cos(a), yc + u * .0095 * (1 - .35 * t) + .0022 * u * u, r_ * math.sin(a))))
            g.append(row)
        for A, B in zip(g, g[1:]):
            for q in range(m): bm.faces.new((A[q], A[q + 1], B[q + 1], B[q]))
        bm.normal_update()
        o = make('fanBlade', bm, 'gloss', smooth=80, tint='#2f8287', **kb); q = o.modifiers.new('s', 'SOLIDIFY'); q.thickness = .0012; q.offset = 0; apply(o); paint(o.data, '#2f8287'); normals(o.data, 60)
    lib.pivot('mvFanBlade', H @ Vector((0, yc, 0))); lib.fanAxis = H.to_3x3() @ Vector((0, -1, 0))
    tube('fanLead', curve([M @ Vector((.012, .058, .006)), M @ Vector((.030, .085, .0026)), M @ Vector((.012, .150, .0024)), M @ Vector((.060, .215, .0024)), M @ Vector((.040, .280, .0030)), M @ Vector((.040, .310, -.02)), M @ Vector((.042, .315, -.20))], 30), .0021, 'absGrey', 6, bake='V', tint='#e9dfcc')


def headphones(M):
    """Over-ear headphones hung on a wooden stand."""
    make('hsBase', skin(along_z([(.0010, .118, .088, .040), (.0024, .120, .090, .042), (.0120, .120, .090, .042), (.0142, .116, .086, .040)], 6)), 'walnut', parent=M, bake='V', smooth=40)
    lathe('hsPad', [(0, .0010), (.030, .0010), (.030, 0), (0, 0)], 'black', (0, 0, 0), 16, parent=M, bake='V')
    top = .232
    turned('hsPost', M @ Vector((0, .012, .013)), M @ Vector((0, .012, top - .006)), [(0, .0125), (.03, .0100), (.2, .0085), (.8, .0085), (.97, .0100), (1, .0120)], 'walnut', 16)
    b = [[Vector((x, .0 + .024 * math.cos(a) + .004, top - .010 + .013 * math.sin(a))) for a in [math.pi * i / 10 for i in range(11)]] for x in (-.022, -.0205, .0205, .022)]
    for i in (0, 3):
        for p in b[i]: p.y = .004 + (p.y - .004) * .95; p.z = top - .010 + (p.z - top + .010) * .92
    make('hsArm', skin(b), 'walnut', parent=M, bake='V', smooth=40)
    k = dict(live='mvPhones', bake='V'); H = M @ Tz((0, .004, top + .0035)) @ rot(.03, 'Y')
    lib.pivot('mvPhones', H @ Vector((0, 0, 0)))
    # Band: leather over, cushion under, in a flattened arch
    arch = lambda t, g: Vector(((.078 + g) * math.sin(t), 0, -.083 + (.0835 + g) * math.cos(t) if abs(t) < math.pi / 2 else -.083 - (abs(t) - math.pi / 2) * .078))
    n = 26; ts = [(-1.62 + 3.24 * i / n) for i in range(n + 1)]
    def strip(name, g0, g1, hw, t0, mat, tint):
        R = []
        for t in ts:
            if abs(t) > t0: continue
            e = 1 if t0 > 1.5 else max(.25, 1 - (abs(t) / t0) ** 6)
            c, o_ = arch(t, g0), arch(t, g0 + (g1 - g0) * e)
            u = (o_ - c); R.append([c + Vector((0, s * hw * w_, 0)) + u * h for s, w_, h in ((-1, .86, 0), (-1, 1, .30), (-1, 1, .62), (-1, .80, .95), (0, 0, 1.08), (1, .80, .95), (1, 1, .62), (1, 1, .30), (1, .86, 0))])
        make(name, skin(R), mat, parent=H, smooth=60, tint=tint, **k)
    strip('hpBand', .0012, .0052, .0150, 1.63, 'absDark', '#ffffff'); strip('hpCushion', .0010, -.0068, .0130, .78, 'absLight', '#96603c')
    for s in (-1, 1):
        E = H @ Tz((s * .0790, 0, -.0880)) @ rot(-s * .10, 'Y')
        make('hpSlide', cube(.0030, .0120, .0440, .0008, 1, (s * .0036, 0, -.004)), 'steel', parent=E, **k)
        make('hpFork', skin([[c + Vector((0, 0, 0)) + d for d in (Vector((-.0018, 0, 0)), Vector((0, .0, .0026)), Vector((.0018, 0, 0)), Vector((0, 0, -.0026)))] for c in [Vector((s * .0060, .0385 * math.sin(a), -.0560 + .0385 * math.cos(a))) for a in [-1.75 + 3.5 * i / 16 for i in range(17)]]]), 'steel', parent=E, smooth=30, **k)
        # Cup: oval, dished outside with a thin ring, a padded ring inside
        C = E @ Tz((0, 0, -.0560)) @ rot(s * math.pi / 2, 'Y')       # z of C points away from the head
        oval = lambda r_, z, q=1.16: [Vector((r_ * q * math.cos(TAU * i / 28), r_ * math.sin(TAU * i / 28), z)) for i in range(28)]
        make('hpCup', dome([oval(.0300, -.0110), oval(.0335, -.0090), oval(.0345, -.0020), oval(.0330, .0045), oval(.0290, .0088), oval(.0262, .0098), oval(.0252, .0092), oval(.0240, .0092), oval(.0100, .0100)], (0, 0, .0102)), 'absLight', parent=C, smooth=40, tint='#f3ead8', **k)
        make('hpRing', skin([oval(.0266, .0100), oval(.0262, .0106), oval(.0254, .0104), oval(.0252, .0094)], (False, False)), 'brass', parent=C, smooth=50, recalc=False, **k)
        pad = [oval(.0238 + .0088 + .0088 * math.cos(a), -.0195 + .0095 * math.sin(a) * (1.0), 1.14) for a in [TAU * i / 10 for i in range(10)]]
        make('hpPad', skin(pad, loop=True), 'absLight', parent=C, smooth=80, tint='#96603c', **k)
        make('hpMesh', skin([oval(.0245, -.0150), oval(.0245, -.0144)]), 'black', parent=C, **k)


def drawer_things(px, yf, z, w, k):
    """In the top drawer: things you go looking for. k carries the tag, so all of it moves with the drawer."""
    at = lambda x, y, a, h=0: Tz((px + x, yf + y, z + h)) @ rot(a)
    kk = {a: b for a, b in k.items() if a != 'bake'}
    m = at(-.085, .115, .08)          # envelopes
    for i in range(3):
        q = m @ rot((.05, -.03, .02)[i]); make('ddEnv', cube(.150, .100, .0016, 0, 1, (0, 0, .001 + i * .0019)), 'paper', parent=q, tint='#e9dec7', **k)
    label('ddEnvP', .150, .100, Q['envelope'], m @ rot(.02) @ Tz((0, 0, .0060)), **kk)
    m = at(.020, .235, 1.20)          # wooden rule, notebook
    make('ddRule', cube(.170, .0150, .0026, .0004, 1, (0, 0, .0013)), 'oak', parent=m, **k); label('ddRuleP', .168, .0148, Q['ruler'], m @ Tz((0, 0, .0028)), **kk)
    m = at(.105, .110, -.10)
    make('ddBook', cube(.090, .140, .0110, .0020, 2, (0, 0, .0056)), 'cloth', parent=m, tint='#c96a2c', **k); make('ddBand', cube(.0050, .1410, .0117, 0, 1, (.034, 0, .0057)), 'cloth', parent=m, tint='#2a2c2b', **k)
    # Tape, batteries, a spare cube, clips, a tape measure
    m = at(.110, .245, .3)
    for r0, r1, h, mat, t in ((.0330, .0260, .0180, 'gloss', '#d8c79c'), (.0262, .0240, .0185, 'absGrey', '#e6dcc8')):
        lathe('ddTape', [(r1, 0), (r0, 0), (r0, h), (r1, h)], mat, (0, 0, .0002), 28, closed=True, parent=m, tint=t, **k)
    for i in range(3):
        q = at(-.030 + i * .0165, .290 + .004 * i, 1.57 + .1 * i, .0072)
        turned('ddCell', q @ Vector((-.0245, 0, 0)), q @ Vector((.0110, 0, 0)), [(0, .0066), (.02, .0071), (.98, .0071), (1, .0068)], 'gloss', 14, tint='#2b2d30', **kk); turned('ddCellTop', q @ Vector((.0110, 0, 0)), q @ Vector((.0245, 0, 0)), [(0, .0071), (.88, .0071), (.90, .0062), (.905, .0026), (1, .0024)], 'brass', 14, **kk)
    M = at(-.105, .270, .6, .0230)
    from extras import cube_n
    n0 = set(bpy.data.objects); cube_n(2, M, .046, 4)
    for o in set(bpy.data.objects) - n0: o['live'] = k['live']
    r = random.Random(9)
    for i in range(7):
        q = at(.045 + r.gauss(0, .014), .335 + r.gauss(0, .014), r.uniform(0, 6), .0012); a, b = .0040, .0135
        tube('ddClip', [q @ Vector(p) for p in ((-b, a, 0), (b * .7, a, 0), (b, 0, 0), (b * .7, -a, 0), (-b * .8, -a, 0), (-b * 1.05, -a * .1, .0003), (-b * .8, a * .62, .0006), (b * .5, a * .62, .0006))], .0006, 'steel', 4, **k)


def shelf_bits():
    """On and under the wall shelf: the light strip's channel, a small camera, a stone and a card."""
    from room import D, P
    y = D / 2; z = 1.6742
    make('stripRail', cube(1.24, .017, .0048, .0010, 1), 'steel', (-1.33, y - .045, 1.6434), bake='V')
    for s in (-1, 1): make('stripEnd', cube(.006, .019, .0056, .0010, 1), 'absLight', (-1.33 + s * .622, y - .045, 1.6430), bake='V')
    for s in (-1, 1): screw((-1.33 + s * .47, y - .0235, 1.6460 - .118), (0, -1, 0), .0036, turn=s, mat='brass')


    # In the gap: a bud vase with dried grass, and a small print leaning on the wall
    v = Vector((-1.415, y - .088, z))
    lathe('vase', [(0, .002), (.018, .002), (.021, .004), (.030, .022), (.034, .040), (.031, .058), (.018, .076), (.0100, .088), (.0092, .104), (.0118, .112), (.0112, .1128), (.0085, .110), (.0072, .100), (0, .095)], 'ceramic', v, 32, bake='V', tint='#e8c8a0')
    r = random.Random(7)
    for i in range(7):
        a, L, lean_ = r.uniform(0, TAU), r.uniform(.12, .20), r.uniform(.15, .42)
        p = [v + Vector((math.cos(a) * lean_ * L * t * t, min(math.sin(a) * lean_ * L * t * t, .07), .098 + L * t)) for t in (0, .3, .6, .85, 1)]
        tube('stem', p, lambda t: .0009 - .0003 * t, 'leaf', 4, bake='V', tint='#c8a870')
        d = (p[-1] - p[-2]).normalized(); q0 = p[-1]
        for j in range(9):            # seed heads
            b = r.uniform(0, TAU); o = d.orthogonal().normalized(); o = Matrix.Rotation(b, 3, d) @ o; c0 = q0 + d * (.0045 * j - .012)
            bm = dome([[c0 + (d * .5 + o).normalized() * s_ + w_ for w_ in (o.cross(d) * k_, d * k_ * .6, -o.cross(d) * k_)] for s_, k_ in ((.001, .0008), (.0055, .0019), (.0095, .0012))], c0 + (d * .5 + o).normalized() * .0135)
            make('seed', bm, 'leaf', bake='V', tint=r.choice(['#d9bd86', '#cbab72', '#e6cf9f']), smooth=80)
    F = Tz((-1.525, y - .026, z + .0785)) @ rot(-.10, 'X') @ rot(.04)
    w_, h_ = .085, .108
    for s in (-1, 1):
        make('smallFrame', cube(.0110, .0130, h_ + .022, .0014, 1, (s * (w_ / 2 + .0055), 0, 0)), 'oak', parent=F, bake='V', grain='z'); make('smallFrame', cube(w_ + .001, .0126, .0110, .0014, 1, (0, 0, s * (h_ / 2 + .0055))), 'oak', parent=F, bake='V')
    panel('smallPrint', w_, h_, 'print2', (0, -.0030, 0), uv=P['botanic'], nx=3, ny=3, parent=F, bake='V')
    # Bent steel bookend
    make('bookend', cube(.0016, .090, .110, .0004, 1, (0, 0, .055)), 'absDark', (-1.3035, y - .098, z), bake='V')


def on_desk():
    from room import DESK
    T = DESK
    mug(Vector((-.785, 1.606, T + .0052)), -.65)
    pots(Vector((-.600, 1.950, T)))
    notebook(Tz((-1.92, 1.52, T)) @ rot(-.20))
    small_things(T)
    cradle(Tz((-1.668, 1.735, T)) @ rot(.16))
    fan(Tz((-2.130, 1.760, T)) @ rot(.52), .22, .10)
    headphones(Tz((-.905, 1.968, T)) @ rot(-.18))


def worn_paint():
    """Knocks along the edges of the painted pedestal, where shoes and the chair catch it, show the wood."""
    r = random.Random(14)
    px, x0, x1, fy = -.77, -.97, -.57, 1.412
    # f is the carcass, 2 and 3 are the lower drawers. The top one moves, so it carries none
    spots = [(x0 + .0015, .30, 'f'), (x0 + .003, .115, 'f'), (x1 - .002, .52, 'f'), (x1 - .003, .16, 'f'), (x1 - .002, .135, 'f'), (px - .160, .1010, 3), (px + .06, .3245, 3), (px + .150, .5330, 2), (px - .1765, .47, 2), (px - .1765, .20, 3), (px + .10, .1010, 3), (px + .1765, .43, 2)]
    for x, z, k in spots:
        y = fy - {'f': .0004, 2: .0017, 3: .0024}[k]; a = r.uniform(0, 3); w, h = r.uniform(.002, .006), r.uniform(.003, .010)
        if k != 'f' and abs(x - px) < .17: w, h = h, w * .6
        P_ = [(x + w * r.uniform(.5, 1) * math.cos(TAU * i / 9), y, z + h * r.uniform(.5, 1) * math.sin(TAU * i / 9)) for i in range(9)]
        bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in P_][::1]); bm.normal_update()
        if bm.faces[:][0].normal.y > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        make('chip', bm, 'oak', bake='V', recalc=False, tint=r.choice(['#fff0d8', '#e8d2b0']), grain='z')


def bin_():
    """Waste basket under the desk, with yesterday's ideas in it."""
    c = Vector((-1.985, 1.80, 0))
    lathe('binBody', [(0, .004), (.098, .004), (.101, 0), (.104, .004), (.106, .020), (.128, .270), (.1320, .275), (.1330, .280), (.1310, .284), (.1265, .281), (.1040, .022), (0, .018)], 'absDark', c, 40, bake='V', tint='#ffffff', smooth=40)
    r = random.Random(23)
    for i, (x, y, z, s) in enumerate(((-.040, -.030, .185, .050), (.045, -.020, .190, .047), (.004, .050, .192, .052), (.010, -.010, .245, .046), (.075, .030, .235, .034))):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3 if i != 9 else 2, radius=1)
        for v in bm.verts:
            n = noise.noise(v.co * 1.7 + Vector((i * 9, 0, 0))); m = noise.noise(v.co * 3.7 + Vector((0, i * 7, 0)))
            v.co *= s * (1 + .42 * (1 - abs(n) * 3.2) * .5 + .28 * abs(m))
        bm.normal_update(); make('paperBall', bm, 'paper', c + Vector((x, y, z)), bake='V', smooth=16, tint=('#f3ecdc', '#f1e2bd', '#efe9de', '#f6efe0', '#f3cf55')[i])


def build(solid):
    worn_paint(); bin_()
    shelf_bits()
