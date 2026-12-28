"""The bedroom and workspace, modelled in code. x right, y towards the back wall, z up."""
import bpy, bmesh, math, json, os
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


def wall(name, pts, z0, z1, mat, normal, grain='x', **k):
    """Subdivided wall slab between two plan points."""
    (x0, y0), (x1, y1) = pts
    L = math.dist(*pts)
    nx, nz = max(1, round(L / .25)), max(1, round((z1 - z0) / .25))
    bm = bmesh.new()
    l = bm.loops.layers.uv.new('uv0')
    g = [[bm.verts.new((x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * i / nx, z0 + (z1 - z0) * j / nz)) for i in range(nx + 1)] for j in range(nz + 1)]
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (L * a / nx + x0 + y0, z0 + (z1 - z0) * b / nz)
    bm.normal_update()
    if next(iter(bm.faces)).normal.dot(Vector(normal)) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return make(name, bm, mat, uv=None, recalc=False, **k)


def architecture():
    # Floor and ceiling
    bm = grid(W + .1, D + .1, 20, 17)
    make('floor', bm, 'floor', uv=None, recalc=False)
    bm = grid(W, D, 10, 9)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    make('ceiling', bm, 'ceiling', (0, 0, H), uv=None, recalc=False)
    x, y = W / 2, D / 2
    DZ = .98                       # height of the panelled dado
    wall('wallBack', ((-x, y), (x, y)), DZ - .05, H, 'wall', (0, -1, 0))
    wall('wallRight', ((x, -y), (x, y)), DZ - .05, H, 'wall', (-1, 0, 0))
    wall('wallFront', ((-x, -y), (x, -y)), DZ - .05, H, 'wall', (0, 1, 0))
    # Window wall, four pieces round the opening
    n = (1, 0, 0)
    wall('wallL1', ((-x, -y), (-x, WY0)), DZ - .05, H, 'wall', n)
    wall('wallL2', ((-x, WY1), (-x, y)), DZ - .05, H, 'wall', n)
    wall('wallL3', ((-x, WY0), (-x, WY1)), WZ1, H, 'wall', n)

    # Tongue and groove panelling. The boards are real geometry, so grooves catch light
    # and are baked as if flat: the groove's own shade is a tint, sharper than any light map
    def boards(name, length, loc, rz, z1=DZ, skip=None):
        bm = bmesh.new(); u1 = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own')
        flat = bm.verts.layers.float_vector.new('flat'); shade = bm.verts.layers.float.new('shade')
        n = round(length / .115)
        w = length / n
        g, e, Z0 = .0012, .0052, .128
        M = Matrix.Rotation(rz, 4, 'Z')
        nz = max(1, round((z1 - Z0) / .22))
        last = None
        for i in range(n):
            cx = -length / 2 + (i + .5) * w
            if skip and skip[0] < cx < skip[1]:
                last = None; continue
            a, b = cx - w / 2, cx + w / 2
            prof = [(a, .001, .46), (a + g, .001, .50), (a + g + e * .55, .0075, .76), (a + g + e, .010, .96), (a + g + e + .010, .010, 1), (b - g - e - .010, .010, 1), (b - g - e, .010, .96), (b - g - e * .55, .0075, .76), (b - g, .001, .50), (b, .001, .46)]
            rows = []
            for p in prof:
                col = []
                for j in range(nz + 1):
                    v = bm.verts.new((p[0], -p[1], Z0 + (z1 - Z0) * j / nz)); v[flat] = M @ Vector((0, p[1] - .010, 0)); v[shade] = p[2]
                    col.append(v)
                rows.append(col)
            if last:
                rows[0] = last
            last = rows[-1]
            for q, r_ in zip(rows, rows[1:]):
                for j in range(nz):
                    f = bm.faces.new((q[j], r_[j], r_[j + 1], q[j + 1])); f[own] = 1
                    for lp in f.loops:
                        lp[u1].uv = (lp.vert.co.x, lp.vert.co.z)
        bm.normal_update()
        return make(name, bm, 'joinery', loc, (0, 0, rz), grain='z', smooth=50, recalc=False)
    cap = [(0, -.022), (-.012, -.022), (-.016, -.010), (-.030, -.004), (-.034, .006), (-.030, .016), (-.004, .020), (0, .020)]
    skirt = [(0, 0), (-.022, 0), (-.022, .105), (-.018, .118), (-.012, .124), (-.010, .136), (0, .140)]
    crown = [(0, 0), (-.075, 0), (-.072, -.012), (-.050, -.022), (-.030, -.044), (-.018, -.066), (-.010, -.078), (0, -.080)]
    door = (-1.92, -1.06)
    for nm, L, loc, rz, sk in (('back', W, (0, y, 0), 0, None), ('right', D, (x, 0, 0), -math.pi / 2, None), ('left', D, (-x, 0, 0), math.pi / 2, None), ('front', W, (0, -y, 0), math.pi, (-door[1] - .02, -door[0] + .02))):
        boards('dado_' + nm, L, loc, rz, WZ0 - .02 if nm == 'left' else DZ, sk)
        spans = [(-L / 2, L / 2)] if not sk else [(-L / 2, sk[0] - .06), (sk[1] + .06, L / 2)]
        rot = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(rz, 4, 'Z')
        for i, (a, b) in enumerate(spans):
            c = (a + b) / 2
            if nm != 'left':
                trim(f'cap_{nm}{i}', cap, b - a, 'joinery', (c, 0, DZ), parent=rot)
            trim(f'skirt_{nm}{i}', skirt, b - a, 'joinery', (c, 0, 0), parent=rot)
        trim(f'crown_{nm}', crown, L, 'joinery', (0, 0, H), parent=rot)
    # Dado cap and boards either side of the window
    for a, b in ((-y, WY0 - .07), (WY1 + .07, y)):
        trim('cap_left', cap, b - a, 'joinery', (-x, (a + b) / 2, DZ), (0, 0, math.pi / 2))
    wall('fillL', ((-x + .001, -y), (-x + .001, WY0)), WZ0 - .03, DZ, 'joinery', n)
    wall('fillR', ((-x + .001, WY1), (-x + .001, y)), WZ0 - .03, DZ, 'joinery', n)

    # Panelled door in the front wall
    cx, dw, dh = sum(door) / 2, door[1] - door[0], 2.06
    yy = -y
    box('doorLeaf', (dw + .02, .04, dh + .01), (cx, yy - .012, dh / 2 + .010), 'joinery', 0, grain='z')
    for s in (-1, 1):
        box('doorGap', (.0045, .004, dh), (cx + s * (dw / 2 - .0022), yy + .0068, dh / 2), 'black', 0, 1, bake='V')
    box('doorGap', (dw, .004, .0045), (cx, yy + .0068, dh - .0022), 'black', 0, 1, bake='V')
    box('doorGap', (dw, .006, .011), (cx, yy + .0062, .0055), 'black', 0, 1, bake='V')
    for z0, z1 in ((.22, .92), (1.06, 1.9)):
        for sx in (-1, 1):
            w_ = dw / 2 - .13
            box('doorPanel', (w_, .012, z1 - z0), (cx + sx * (w_ / 2 + .045), yy + .010, (z0 + z1) / 2), 'joinery', .009, 3, grain='z')
            for a, b, r in (((w_ + .03), .018, 0), ((w_ + .03), .018, 1)):
                pass
    arch = [(0, -.045), (-.016, -.045), (-.022, -.034), (-.022, .020), (-.014, .034), (-.010, .045), (0, .045)]
    trim('archTop', arch, dw + .18, 'joinery', (cx, yy, dh + .045), (0, 0, math.pi))
    for s in (-1, 1):
        trim('archSide', arch, dh, 'joinery', (cx + s * (dw / 2 + .045), yy, dh / 2), (0, math.pi / 2, math.pi) if s < 0 else (0, -math.pi / 2, math.pi), grain='z')
    lathe('knobRose', [(0, 0), (.026, 0), (.026, .004), (.022, .008), (0, .008)], 'brass', (cx + dw / 2 - .07, yy + .009, 1.0), 24, (-math.pi / 2, 0, 0), bake='V')
    lathe('knob', [(0, .062), (.016, .060), (.026, .050), (.028, .040), (.022, .028), (.011, .018), (.010, .004)], 'brass', (cx + dw / 2 - .07, yy + .009, 1.0), 24, (-math.pi / 2, 0, 0), bake='V', live='mvKnob')
    box('keyhole', (.004, .002, .012), (cx + dw / 2 - .07, yy + .010, .945), 'black', 0, 1, bake='V')
    for z_ in (.32, 1.05, 1.78):
        tube('hinge', [(cx - dw / 2 + .004, yy + .014, z_ - .045), (cx - dw / 2 + .004, yy + .014, z_ + .045)], .0062, 'brass', 10, bake='V')
    pivot('mvKnob', (cx + dw / 2 - .07, yy + .009, 1.0))

    # Window: reveal, stool, casing, fixed frame and two sashes with glazing bars
    t = .16
    X = -x
    bm = bmesh.new()
    def quad(a, b, c, d):
        bm.faces.new([bm.verts.new(v) for v in (a, b, c, d)])
    quad((X, WY0, WZ0), (X - t, WY0, WZ0), (X - t, WY0, WZ1), (X, WY0, WZ1))
    quad((X, WY1, WZ0), (X, WY1, WZ1), (X - t, WY1, WZ1), (X - t, WY1, WZ0))
    quad((X, WY0, WZ1), (X - t, WY0, WZ1), (X - t, WY1, WZ1), (X, WY1, WZ1))
    quad((X, WY0, WZ0), (X, WY1, WZ0), (X - t, WY1, WZ0), (X - t, WY0, WZ0))
    bm.normal_update()
    make('reveal', bm, 'joinery', recalc=False)
    wy, wh = (WY0 + WY1) / 2, WZ1 - WZ0
    wd = WY1 - WY0
    box('stool', (.235, wd + .20, .032), (X - .035, wy, WZ0 - .004), 'joinery', .009, 3, grain='y')
    box('apron', (.018, wd + .10, .075), (X + .009, wy, WZ0 - .058), 'joinery', .004, grain='y')
    R90 = math.pi / 2
    trim('caseTop', arch, wd + .18, 'joinery', (X, wy, WZ1 + .045), (0, 0, R90))
    box('caseCap', (.045, wd + .22, .022), (X + .02, wy, WZ1 + .098), 'joinery', .006, 3, grain='y')
    for s in (-1, 1):
        trim('caseSide', arch, wh + .01, 'joinery', (X, wy + s * (wd / 2 + .045), WZ0 + wh / 2 + .005), (0, s * R90, R90), grain='z')
    fx = X - t + .045
    for s in (-1, 1):
        box('jamb', (.07, .045, wh), (fx, wy + s * (wd / 2 - .022), WZ0 + wh / 2), 'joinery', .004, grain='z')
    box('head', (.066, wd - .089, .045), (fx, wy, WZ1 - .022), 'joinery', .004, grain='y')
    box('sillbar', (.066, wd - .089, .04), (fx, wy, WZ0 + .025), 'joinery', .004, grain='y')
    TR = WZ0 + wh * .70
    box('transom', (.075, wd - .090, .052), (fx, wy, TR), 'joinery', .005, grain='y')
    for k in (-1, 1):
        yy2 = wy + k * wd / 3 / 2
        box('mullion', (.069, .05, wh - .086), (fx, yy2, WZ0 + wh / 2), 'joinery', .005, grain='z')
    third = (wd - .045 * 2) / 3
    for i in range(3):
        c = wy + (i - 1) * third
        for z0, z1 in ((WZ0 + .045, TR - .026), (TR + .026, WZ1 - .045)):
            a = third - .046
            for s in (-1, 1):
                box('sash', (.04, .034, z1 - z0), (fx + .004, c + s * (a / 2 - .017), (z0 + z1) / 2), 'joinery', .006, grain='z')
                box('sash', (.038, a - .069, .034), (fx + .004, c, (z0 if s < 0 else z1) - s * .017), 'joinery', .006, grain='y')
    for i in (-1, 1):
        box('latch', (.014, .012, .07), (fx + .040, wy + i * (third / 2 + .03), WZ0 + .34), 'brass', .004, bake='V')
        box('latchArm', (.012, .014, .085), (fx + .052, wy + i * (third / 2 + .03), WZ0 + .31), 'brass', .005, rot=(.15, 0, 0), bake='V')
    # Curtain pole
    tube('pole', [(X + .115, WY0 - .52, WZ1 + .20), (X + .115, min(WY1 + .40, y - .03), WZ1 + .20)], .0135, 'brass', 16, bake='V')
    lathe('finial', [(0, -.05), (.016, -.045), (.026, -.024), (.024, -.006), (.014, .004), (.014, .014)], 'brass', (X + .115, WY0 - .53, WZ1 + .20), 24, (R90 * -1, 0, 0), bake='V')
    for yb in (WY0 - .16, WY1 + .20):
        tube('bracket', [(X, yb, WZ1 + .17), (X + .07, yb, WZ1 + .17), (X + .115, yb, WZ1 + .184)], .007, 'brass', 10, bake='V')

    # Cast iron radiator under the window
    ry0, n_ = .10, 13
    for i in range(n_):
        c = (X + .115, ry0 + i * .062, 0)
        pts = [(-.045, 0, .12), (-.050, 0, .22), (-.050, 0, .56), (-.030, 0, .635), (0, 0, .655), (.030, 0, .635), (.050, 0, .56), (.050, 0, .22), (.045, 0, .12), (0, 0, .10), (-.045, 0, .12)]
        tube('rad', curve(pts, 30), .0235, 'iron', 8, c, caps=False, bake='V')
        tube('rad', [(0, 0, .11), (0, 0, .25), (0, 0, .45), (0, 0, .645)], .017, 'iron', 8, c, caps=False, bake='V')
    for z in (.135, .60):
        tube('radPipe', [(X + .115, ry0 - .03, z), (X + .115, ry0 + n_ * .062 - .03, z)], .019, 'iron', 10, bake='V')
    for e in (0, n_ - 1):
        for dx in (-.045, .045):
            tube('radLeg', [(X + .115 + dx, ry0 + e * .062, .13), (X + .115 + dx * 1.15, ry0 + e * .062, .002)], .015, 'iron', 8, bake='V')
    tube('radFeed', curve([(X + .115, ry0 - .03, .135), (X + .115, ry0 - .10, .135), (X + .115, ry0 - .12, .09), (X + .115, ry0 - .12, .0)], 14), .010, 'brass', 10, bake='V')
    solid('radiator', X, X + .2, ry0 - .15, ry0 + n_ * .062, 0, .68)


def curtains():
    X = -W / 2 + .115
    top = WZ1 + .175
    for name, y0, y1, seed in (('curtainF', WY0 - .50, WY0 + .02, 1), ('curtainB', WY1 + .02, min(WY1 + .40, D / 2 - .05), 5)):
        ny, nz = 150, 44
        bm = bmesh.new()
        l = bm.loops.layers.uv.new('uv0')
        r = random.Random(seed)
        ph = [r.uniform(0, 6.28) for _ in range(6)]
        folds = (y1 - y0) / .074
        g = []
        for j in range(nz + 1):
            v = j / nz
            z = top - v * (top - .025)
            row = []
            for i in range(ny + 1):
                u = i / ny
                pinch = 1 - .10 * math.sin(math.pi * min(1, v * 1.4)) + .05 * v
                a = u * folds * 2 * math.pi + .55 * math.sin(v * 2.4 + ph[0]) * v + .35 * math.sin(u * 7 + v * 3 + ph[1]) * v
                amp = .024 + .020 * v + .007 * math.sin(u * 11 + ph[2]) * v
                x_ = amp * math.sin(a) + .010 * math.sin(2 * a + ph[3]) * v + .012 * v * math.sin(u * 4 + ph[4])
                y_ = y0 + (y1 - y0) * (.5 + (u - .5) * pinch) + .011 * math.cos(a) * (.4 + .6 * v)
                row.append(bm.verts.new((X + x_ + .012, y_, z - .006 * abs(math.sin(a * .5)) * (v < .02))))
            g.append(row)
        for j in range(nz):
            for i in range(ny):
                f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
                for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    lp[l].uv = (a / ny * (y1 - y0) * 1.9, -b / nz * top)
        bm.normal_update()
        make(name, bm, 'mustard', uv=None, recalc=False, bake='V', smooth=80, sway=.012)
        for k in range(8):
            yy = y0 + (k + .5) / 8 * (y1 - y0)
            lathe('ring', [(.021, -.003), (.024, 0), (.021, .003), (.018, 0)], 'brass', (X, yy, WZ1 + .198), 14, (math.pi / 2, 0, 0), closed=True, bake='V')
    solid('curtain', -W / 2, -W / 2 + .19, WY0 - .5, WY0 + .02, 0, 2.5)


def blinds():
    """Timber venetian blind. Slats are dynamic, so they are kept apart."""
    n = 27
    wd = WY1 - WY0 - .03
    X = -W / 2 - .035
    wy = (WY0 + WY1) / 2
    box('blindHead', (.055, wd + .01, .045), (X, wy, WZ1 - .024), 'honey', .004, grain='y')
    for i in range(n):
        slat_box(f'slat{i:02d}', (.050, wd, .0032), (X, wy, 0), .0012, 1, i)
    slat_box(f'slat{n}', (.052, wd, .016), (X, wy, 0), .004, 2, n)


def slat_box(name, size, loc, bevel, seg, i):
    """Cut along its length, because its light is stored per vertex."""
    bm = cube(*size, bevel, seg)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=22, use_grid_fill=True)
    make(name, bm, 'honey', loc, grain='y', bake='S', slat=i)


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


BOOKCOL = ['#a94a2f', '#c9a25a', '#1f4f58', '#5f7f7a', '#5a2f33', '#d08a3f', '#e5dcc6', '#2b3a4a', '#7a8c5a', '#c46b4a', '#335e63', '#d9c08a']


def book(t, h, d, k, m, bake='A'):
    """Spine faces -y. Cover boards overhang a separate page block."""
    c = BOOKCOL[k]
    make('bookPages', cube(t - .005, d - .006, h - .008, 0, off=(0, .001, h / 2)), 'paper', bake=bake, tint='#e8dcc0', parent=m, grain='z')
    bm = cube(t, .0028, h, .0012, 2, off=(0, -d / 2 + .0014, h / 2))
    make('bookBack', bm, 'cloth', bake=bake, tint=c, parent=m, grain='z')
    for s in (-1, 1):
        make('bookBoard', cube(.0024, d, h, .0009, 1, off=(s * (t / 2 - .0012), 0, h / 2)), 'cloth', bake=bake, tint=c, parent=m, grain='z')
    r = P[f'spine{k}']
    panel('bookSpine', t * .96, h * .985, 'print', (0, -d / 2 - .0004, h / 2), uv=r, parent=m, bake=bake)


def stack(x, y, z, n, seed, rz=0, bake='A', w=.145, h=.215):
    r = random.Random(seed)
    for i in range(n):
        t = r.uniform(.016, .034)
        s = r.uniform(.84, 1)
        m = Matrix.Translation((x, y, z + t / 2)) @ Matrix.Rotation(rz + r.uniform(-.22, .22), 4, 'Z') @ Matrix.Rotation(-math.pi / 2, 4, 'Y') @ Matrix.Translation((0, 0, -h * s / 2)) @ Matrix.Rotation(0, 4, 'Z')
        book(t, h * s, w * s, r.randrange(12), m, bake)
        z += t + .0008
    return z


def speedcube(x, y, z, s, rz, faces, name='cube', bake='V', tilt=(0, 0)):
    """27 rounded pieces with inset stickers. `faces` is 54 colour indexes or None for live."""
    M = Matrix.Translation((x, y, z)) @ Euler((tilt[0], tilt[1], rz)).to_matrix().to_4x4()
    c = s / 3
    bm = bmesh.new()
    for i in range(3):
        for j in range(3):
            for k in range(3):
                if (i, j, k) == (1, 1, 1):
                    continue
                q = cube(c * .985, c * .985, c * .985, c * .10, 2, ((i - 1) * c, (j - 1) * c, (k - 1) * c))
                me = bpy.data.meshes.new('t'); q.to_mesh(me); q.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bm.normal_update()
    make(name + 'Body', bm, 'absDark', bake=bake, parent=M, recalc=False)
    ax = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0), (0, -1, 0)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1))]
    for f, (n, u, v) in enumerate(ax):
        n, u, v = Vector(n), Vector(u), Vector(v)
        for a in range(3):
            for b in range(3):
                bm = bmesh.new()
                pts = rrect(c * .86, c * .86, c * .13, 3)
                ctr = n * (s / 2 - .0002) + u * (a - 1) * c + v * (b - 1) * c
                top = [bm.verts.new(ctr + u * p[0] * .97 + v * p[1] * .97 + n * c * .028) for p in pts]
                bot = [bm.verts.new(ctr + u * p[0] + v * p[1] - n * c * .01) for p in pts]
                bm.faces.new(top)
                for i in range(len(pts)):
                    j = (i + 1) % len(pts)
                    bm.faces.new((bot[i], bot[j], top[j], top[i]))
                bm.normal_update()
                i = f * 9 + (2 - b) * 3 + a
                live = faces is None
                make(name + 'Tile', bm, 'gloss', bake=bake, parent=M, smooth=30, tint=CUBEC[faces[i]] if not live else '#ffffff', **({'sticker': i} if live else {}))


CUBEC = ['#e92722', '#fffef9', '#00b56a', '#ff7011', '#ffdb16', '#176aed']


def desk():
    x0, x1, y0, y1 = -2.24, -.46, 1.36, 2.075
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    box('deskTop', (w, d, .034), (cx, cy, DESK - .017), 'honey', .006, 3, uvscale=1)
    box('deskApron', (w - .16, .02, .085), (cx, y0 + .06, DESK - .076), 'honey', .003)
    box('deskApronB', (w - .16, .02, .085), (cx, y1 - .05, DESK - .076), 'honey', .003)
    for sx in (x0 + .07, x1 - .07):
        box('deskSide', (.02, d - .14, .085), (sx, cy, DESK - .076), 'honey', .003, grain='y')
        for sy in (y0 + .07, y1 - .06):
            bm = cube(.052, .052, DESK - .034, .005, 2, (0, 0, (DESK - .034) / 2))
            for v in bm.verts:
                k = 1 - .38 * max(0, 1 - v.co.z / .55)
                v.co.x *= k; v.co.y *= k
            make('deskLeg', bm, 'honey', (sx, sy, 0), grain='z')
    # Drawer pedestal, painted teal
    px, pw = x1 - .31, .40
    box('pedestal', (pw, d - .12, .56), (px, cy + .01, .375), 'teal', .004, grain='z')
    for i in range(3):
        z = .195 + i * .176
        box('drawer', (pw - .022, .018, .166), (px, y0 + .061, z), 'teal', .004, 3)
        lathe('pull', [(0, .026), (.010, .025), (.015, .020), (.014, .013), (.006, .008), (.007, 0)], 'brass', (px, y0 + .052, z + .01), 20, (math.pi / 2, 0, 0), bake='V')
    solid('desk', x0, x1, y0, y1, .64, DESK)
    solid('pedestal', px - pw / 2, px + pw / 2, y0 + .05, y1, 0, .65)
    solid('deskLegs', x0 + .03, x0 + .12, y0 + .03, y1, 0, .65)


def computer():
    """One workstation: Sculta parts for case, drives, keys and mouse, a lofted CRT shell."""
    S = json.load(open(HERE + '/../sculta/parts.json'))

    def part(id, mat, loc, scale=(1, 1, 1), rot=(0, 0, 0), M=None, tint=None, bake='B', **k):
        v, a = S[id]['v'], S[id]['a']
        bm = bmesh.new()
        # Sculta exports in millimetres with y up.
        vs = [bm.verts.new((v[i] * scale[0] / 1000, -v[i + 2] * scale[2] / 1000, v[i + 1] * scale[1] / 1000)) for i in range(0, len(v), 3)]
        for i in range(0, len(a), 3):
            try:
                bm.faces.new((vs[a[i]], vs[a[i + 1]], vs[a[i + 2]]))
            except ValueError:
                pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.dissolve_limit(bm, angle_limit=.02, verts=bm.verts, edges=bm.edges)
        bm.normal_update()
        return make(id, bm, mat, loc, rot, parent=M, tint=tint, bake=bake, **k)

    M = Matrix.Translation((-1.33, 1.755, DESK)) @ Matrix.Rotation(math.radians(9), 4, 'Z')
    lib.comp = M
    # Desktop case
    part('case', 'abs', (0, 0, .062), M=M)
    part('caseFace', 'absLight', (0, -.196, .062), M=M)
    for sx in (-.17, .17):
        for sy in (-.15, .15):
            box('foot', (.034, .034, .014), (sx, sy, .007), 'black', .004, parent=M, bake='V')
    for i in range(22):
        box('slot', (.0034, .004, .040), (-.172 + i * .0078, -.2085, .066), 'black', .0012, 1, parent=M, bake='V')
    part('driveBay', 'absDark', (.105, -.206, .082), M=M)
    part('driveFace', 'abs', (.105, -.2095, .082), M=M)
    box('driveSlot', (.100, .003, .0045), (.105, -.2145, .088), 'black', .001, 1, parent=M, bake='V')
    part('driveButton', 'absGrey', (.150, -.2135, .073), M=M, bake='V')
    part('driveFace', 'abs', (.105, -.2065, .038), scale=(1, .62, 1), M=M)
    box('powerRocker', (.026, .008, .014), (.150, -.211, .038), 'red', .002, 2, parent=M, bake='V')
    panel('caseBadge', .034, .017, 'print', (-.155, -.2068, .101), uv=P['cube5'], parent=M, bake='V')

    # Swivel foot
    lathe('swivel', [(0, 0), (.125, 0), (.130, .004), (.128, .010), (.105, .016), (.072, .020), (.060, .030), (0, .030)], 'abs', (0, .02, .1115), 48, parent=M, bake='V')
    # CRT housing, tapering to the tube neck, tilted back a touch
    T = M @ Matrix.Translation((0, 0, .306)) @ Matrix.Rotation(math.radians(-4), 4, 'X')
    lib.tubeM = T
    f = -.185
    loft('crtShell', [(f + .022, .398, .350, .030, 0), (f + .050, .404, .356, .034, 0), (f + .150, .400, .350, .036, 0), (f + .162, .392, .342, .036, 0), (f + .172, .386, .334, .036, 0), (f + .245, .352, .300, .040, -.004), (f + .320, .296, .250, .044, -.010), (f + .365, .250, .215, .046, -.014), (f + .374, .238, .203, .044, -.014), (f + .374, .18, .15, .03, -.014)], 'abs', (0, 0, 0), n=10, parent=T, bake='B', cap=(False, True))
    # Front moulding: outer lip, fall to the tube, then the dark gasket
    loft('crtFront', [(f + .026, .394, .346, .030, 0), (f + .010, .400, .352, .032, 0), (f + .002, .394, .346, .032, 0), (f, .386, .338, .030, 0), (f, .340, .270, .026, .018), (f + .003, .334, .264, .024, .018), (f + .020, .310, .238, .022, .018), (f + .024, .304, .232, .020, .018)], 'absLight', (0, 0, 0), n=10, parent=T, bake='B', cap=(False, False))
    loft('crtGasket', [(f + .0235, .306, .234, .020, .018), (f + .027, .296, .224, .018, .018), (f + .036, .290, .218, .016, .018), (f + .040, .20, .13, .01, .018)], 'black', (0, 0, 0), n=10, parent=T, bake='V', cap=(False, False))
    # The tube face: a real bulged surface
    w, h = .292, .220
    panel('crt', w, h, 'black', (0, f + .036, .018), nx=28, ny=22, bend=lambda u, v: -.0115 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2), parent=T, bake='N', live='crt', smooth=60)
    # Cooling ribs on the shoulders and top
    for s in (-1, 1):
        for i in range(13):
            y_ = f + .045 + i * .0078
            box('rib', (.006, .0034, .20), (s * .2005, y_, .02), 'abs', .0014, 1, parent=T, bake='V')
    for i in range(24):
        box('vent', (.0042, .070, .003), (-.115 + i * .010, f + .100, .1768), 'black', .001, 1, parent=T, bake='V')
    # Chin: controls, LED, brand plate, the cat
    z = -.1345
    for i in range(16):
        box('grille', (.0026, .003, .020), (-.160 + i * .0052, f + .0002, z), 'black', .001, 1, parent=T, bake='V')
    for i in range(3):
        lathe('dial', [(0, .009), (.0070, .009), (.0084, .0075), (.0088, 0)], 'absGrey', (.050 + i * .026, f + .001, z), 24, (math.pi / 2, 0, 0), parent=T, bake='V')
        box('dialMark', (.0012, .0012, .006), (.050 + i * .026, f - .0082, z + .003), 'absLight', 0, 1, parent=T, bake='V')
    box('crtPower', (.026, .010, .017), (.152, f - .002, z), 'absLight', .003, 3, parent=T, bake='V', live='power')
    lathe('led', [(0, .0035), (.0022, .003), (.0032, .0012), (.0034, 0)], 'gloss', (.128, f + .001, z), 16, (math.pi / 2, 0, 0), parent=T, bake='N', live='led')
    panel('decal', .040, .0325, 'print', (-.050, f - .0006, z + .001), uv=(0, 0, 1, 1), parent=T, bake='V', live='cat')
    panel('plate', .040, .014, 'print', (.004, f - .0005, z), uv=(0, 0, 1, 1), parent=T, bake='V', live='brand')
    # Two notes on the housing edge
    for i, (nx_, nz_, a, k) in enumerate(((-.222, .100, .10, 2), (.222, .045, -.12, 3))):
        panel('sticky', .062, .062, 'print', (nx_, f - .003, nz_), (0.04, a, a * 1.2), uv=P[f'note{k}'], nx=6, ny=6, bend=lambda u, v: -.012 * (1 - v) ** 2, parent=T, bake='V')

    # Keyboard. Sculta wedge and caps
    K = M @ Matrix.Translation((-.015, -.325, .0)) @ Matrix.Rotation(math.radians(-1.5), 4, 'Z')
    lib.kb = K
    loft('kbCase', [(-.082, .418, .016, .007, .010), (-.084, .424, .012, .006, .010), (.074, .424, .024, .008, .016), (.078, .418, .020, .008, .016)], 'abs', (0, 0, 0), parent=K, bake='B')
    tilt = math.radians(4.6)
    pitch = .0193
    rows = [([1] * 13, .0), ([1] * 13 + [1.0], .0), ([1.5] + [1] * 12 + [.5], 0), ([1.75] + [1] * 11 + [1.25], 0), ([2.25] + [1] * 10 + [1.75], 0), ([1.25, 1.25, 1.25, 5.5, 1.25, 1.25, 2.25], 0)]
    for r, (ws, _) in enumerate(rows):
        y_ = .056 - r * pitch - (.004 if r else 0)
        xx = -.200
        scale = .280 / (sum(ws) * pitch)
        for i, u in enumerate(ws):
            wk = u * pitch * scale
            dark = r == 0 or i == 0 or i == len(ws) - 1 or (r == 5 and i != 3)
            z_ = .0185 + (y_ + .082) * math.tan(tilt)
            part('cap', 'absGrey' if dark else 'absLight', (xx + wk / 2, y_, z_), scale=((wk * 1000 - 1.6) / 17, 1, 1), rot=(tilt, 0, 0), M=K, bake='V', tint='#b9b2a4' if dark else None, smooth=30)
            xx += wk
        for i in range(5):
            if r == 0 and i == 4:
                continue
            xk = .092 + i * .0195 + (.008 if i > 1 else 0) * 0
            z_ = .0185 + (y_ + .082) * math.tan(tilt)
            part('cap', 'absGrey' if i == 4 or r < 1 else 'absLight', (xk + .010, y_, z_), rot=(tilt, 0, 0), M=K, bake='V', tint='#b9b2a4' if i == 4 or r < 1 else None, smooth=30)
    # Cable from keyboard to case, and mouse
    tube('kbCable', curve([(-.10, .078, .012), (-.12, .10, .010), (-.17, .115, .006), (-.235, .15, .005), (-.250, .25, .005), (-.235, .40, .005), (-.16, .54, .02)], 40), .0024, 'absGrey', 8, parent=K, bake='V')
    MM = M @ Matrix.Translation((.292, -.330, 0)) @ Matrix.Rotation(math.radians(-8), 4, 'Z')
    box('pad', (.215, .185, .0035), (0, .005, .0018), 'knit', .0015, 2, parent=MM, bake='B', tint='#7fb0ae')
    part('mouse', 'absLight', (0, 0, .020), M=MM, bake='V')
    for s in (-1, 1):
        part('mouseButton', 'abs', (s * .0155, .030, .0325), M=MM, rot=(-.10, 0, 0), bake='V')
    tube('mouseCable', curve([(0, .05, .015), (.005, .08, .008), (.03, .14, .005), (.02, .24, .005), (-.05, .33, .005), (-.10, .45, .01)], 36), .0022, 'absGrey', 8, parent=MM, bake='V')
    solid('computer', -1.56, -1.10, 1.50, 2.0, DESK, 1.25)


def props():
    T = DESK
    # Mug
    lathe('mug', [(0, .004), (.034, .004), (.037, .008), (.0395, .020), (.0405, .088), (.0415, .092), (.0400, .0935), (.0375, .092), (.0365, .086), (.0360, .022), (.030, .012), (0, .011)], 'ceramicW', (-.80, 1.60, T), 40, bake='V')
    tube('mugHandle', curve([(.038, 0, .076), (.058, 0, .078), (.068, 0, .058), (.062, 0, .034), (.040, 0, .024)], 22), .0052, 'ceramicW', 10, (-.80, 1.60, T), (0, 0, -.6), bake='V')
    lathe('coffee', [(0, .080), (.0366, .080)], 'coffee', (-.80, 1.60, T), 32, bake='V')
    lathe('coaster', [(0, 0), (.050, 0), (.050, .005), (.048, .006), (0, .006)], 'walnut', (-.80, 1.60, T - .0002), 32, bake='V')
    # Pen pot
    c = (-.60, 1.95, T)
    lathe('potCup', [(0, .003), (.036, .003), (.038, .006), (.038, .098), (.0365, .100), (.035, .098), (.035, .010), (0, .009)], 'teal', c, 36, bake='V')
    r = random.Random(3)
    for i, col in enumerate(['#d8653a', '#e6b84a', '#22363d', '#e9e2d2', '#3f8a86', '#c0392b']):
        a, t = i / 6 * 6.28, .13
        bx, by = .022 * math.cos(a), .022 * math.sin(a)
        L = r.uniform(.150, .182)
        dx, dy = t * math.cos(a) * L, t * math.sin(a) * L
        tube('pen', [(bx * .3, by * .3, .012), (bx * .3 + dx, by * .3 + dy, L), (bx * .3 + dx * 1.01, by * .3 + dy * 1.01, L + .001)], .0036, 'gloss', 8, c, bake='V', tint=col)
        tube('penTip', [(bx * .3 + dx * 1.01, by * .3 + dy * 1.01, L + .001), (bx * .3 + dx * 1.1, by * .3 + dy * 1.1, L + .016)], lambda t: .0034 * (1 - t) + .0007, 'paper', 8, c, bake='V', tint='#caa06c' if i % 2 else col)
    # Open notebook with a pen across it
    N = Matrix.Translation((-.78, 1.47, T)) @ Matrix.Rotation(.16, 4, 'Z')
    N = Matrix.Translation((-1.92, 1.52, T)) @ Matrix.Rotation(-.20, 4, 'Z')
    box('nbCover', (.300, .212, .003), (0, 0, .0016), 'cloth', .001, 1, parent=N, tint='#7b3b2a', bake='B')
    for s, k in ((-1, 'pageL'), (1, 'pageR')):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
        n = 12; u0, v0, u1, v1 = P[k]
        pr = lambda t: .004 + .0085 * math.sin(math.pi * min(1, t * 1.12 + .02)) ** .8 * (1 - .45 * t)
        g = [[bm.verts.new((s * t * .143, y, pr(t))) for t in [i / n for i in range(n + 1)]] for y in (-.101, .101)]
        for i in range(n):
            f = bm.faces.new((g[0][i], g[0][i + 1], g[1][i + 1], g[1][i]) if s > 0 else (g[0][i + 1], g[0][i], g[1][i], g[1][i + 1]))
            for lp in f.loops:
                t = abs(lp.vert.co.x) / .143; b = (lp.vert.co.y + .101) / .202
                lp[l].uv = (u0 + (u1 - u0) * (t if s > 0 else 1 - t), v0 + (v1 - v0) * b)
        for side, y in ((0, -.101), (1, .101)):
            lo = [bm.verts.new((g[side][i].co.x, y, .003)) for i in range(n + 1)]
            for i in range(n):
                f = bm.faces.new((lo[i], lo[i + 1], g[side][i + 1], g[side][i]))
                for lp in f.loops: lp[l].uv = (WHITE[0] + .004, WHITE[1] + .004)
        bm.normal_update()
        make('page', bm, 'print', parent=N, uv=None, bake='V')
    tube('fountain', [(-.02, -.05, .0175), (.03, .02, .0185), (.075, .083, .0165)], lambda t: .0044 if .08 < t < .9 else .0032, 'gloss', 12, parent=N, bake='V', tint='#17343a')
    # Loose sheets and a magazine
    for i, (k, x, y, a, w, h) in enumerate((('sketch', -.60, 1.485, .32, .105, .14), ('magazine', -2.10, 1.80, .10, .125, .16))):
        box('sheet', (w, h, .0007 if k != 'magazine' else .005), (x, y, T + .0006 + i * .0004 + (.002 if k == 'magazine' else 0)), 'paper', 0, rot=(0, 0, a), bake='B')
        m = Matrix.Translation((x, y, T + .0013 + i * .0004 + (.0042 if k == 'magazine' else 0))) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(-math.pi / 2, 4, 'X')
        panel('sheetP', w, h, 'print', (0, 0, 0), uv=P[k], parent=m, bake='B')
    # The physical cube mirrors the one on the screen
    speedcube(-.945, 1.80, T + .0287, .057, math.radians(24), None, 'deskCube')
    # Small digital clock: a tribute to Clockit
    C = Matrix.Translation((-.685, 1.80, T)) @ Matrix.Rotation(math.radians(-14), 4, 'Z')
    loft('clockBody', [(-.034, .150, .066, .014, .037), (-.037, .154, .070, .016, .037), (.030, .154, .070, .016, .037), (.034, .146, .062, .014, .037)], 'walnut', (0, 0, 0), parent=C, bake='B')
    loft('clockFace', [(-.0370, .138, .054, .009, .037), (-.0385, .136, .052, .009, .037)], 'black', (0, 0, 0), parent=C, bake='V', cap=(True, False))
    panel('clock', .130, .046, 'black', (0, -.0389, .037), parent=C, bake='N', live='clock')
    # Desk lamp and plant come from assets(); a short stack of books under the plant
    z = stack(-.565, 1.735, T, 0, 4)
    # Wall shelf
    sx, sz = -1.33, 1.66
    y = D / 2
    box('shelf', (1.30, .20, .028), (sx, y - .102, sz), 'honey', .005, 3)
    for s in (-1, 1):
        b = bmesh.new()
        prof = [(0, 0), (-.165, 0), (-.165, -.018), (-.120, -.030), (-.060, -.062), (-.034, -.110), (-.022, -.150), (0, -.150)]
        rail('shelfBracket', prof, .026, 'honey', (sx + s * .47, y - .001, sz - .014))
    # Photos, notes and prints on the wall
    for i, (k, x, z, a, w, h) in enumerate((('photo0', -1.90, 1.42, -.10, .095, .114), ('photo1', -1.79, 1.30, .07, .095, .114), ('photo2', -.86, 1.40, .05, .095, .114), ('photo3', -.74, 1.31, -.09, .095, .114), ('note0', -.92, 1.265, -.05, .074, .074), ('note4', -1.92, 1.265, .06, .074, .074), ('note5', -.62, 1.44, .08, .074, .074), ('sketch', -.60, 1.235, -.03, .105, .14))):
        nt = k.startswith('note')
        panel('pin', w, h, 'print', (x, y - .003 - (.0015 if nt else 0), z), (0, a, 0), uv=P[k], nx=5, ny=5, bend=(lambda u, v: -.010 * (1 - v) ** 2) if nt else (lambda u, v: -.004 * (2 * u - 1) ** 2 * (1 - v)), bake='V')
        if not nt:
            lathe('tack', [(0, .009), (.0042, .008), (.0046, .005), (.002, .003), (.002, 0)], 'gloss', (x, y - .002, z + h / 2 - .010), 12, (math.pi / 2, 0, 0), bake='V', tint=['#d8452e', '#e0a03a', '#2f8287'][i % 3])

    # The showcase: a glazed teak frame with a brass picture light. `art` is painted live
    fx, fz, fw, fh = .14, 1.60, .66, .84
    prof = [(0, -.035), (-.026, -.035), (-.034, -.028), (-.034, -.018), (-.024, .002), (-.022, .022), (-.012, .030), (-.010, .034), (0, .034)]
    # Mitred moulding
    bm = bmesh.new()
    cor = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    rings = [[bm.verts.new((c[0] * (fw / 2 - p[1]), p[0], c[1] * (fh / 2 - p[1]))) for p in [(q[0], q[1]) for q in prof]] for c in cor]
    for i in range(4):
        A, B = rings[i], rings[(i + 1) % 4]
        for j in range(len(prof) - 1):
            bm.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
    bm.normal_update()
    make('frame', bm, 'walnut', (fx, y - .004, fz), smooth=30)
    w2, h2 = fw - .066, fh - .066
    panel('art', w2, h2, 'print', (fx, y - .013, fz), bake='N', live='art')
    panel('artGlass', w2, h2, 'print', (fx, y - .0165, fz), bake='N', live='glass')
    tube('picArm', curve([(fx, y - .004, fz + fh / 2 + .02), (fx, y - .05, fz + fh / 2 + .045), (fx, y - .12, fz + fh / 2 + .062), (fx, y - .155, fz + fh / 2 + .045)], 18), .0055, 'brass', 10, bake='V')
    tube('picShade', [(fx - .15, y - .160, fz + fh / 2 + .040), (fx + .15, y - .160, fz + fh / 2 + .040)], .017, 'brass', 20, bake='V')
    tube('picBulb', [(fx - .135, y - .157, fz + fh / 2 + .0285), (fx + .135, y - .157, fz + fh / 2 + .0285)], .0085, 'shade', 10, bake='N', live='bulbPic')

    # Posters
    def poster(name, k, loc, rz, w, h, col='absDark'):
        M = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, 'Z')
        for s in (-1, 1):
            box('pf', (.018, .016, h + .036), (s * (w / 2 + .009), -.008, 0), col, .002, 1, parent=M, grain='z')
            box('pf', (w + .036, .016, .018), (0, -.008, s * (h / 2 + .009)), col, .002, 1, parent=M)
        panel(name, w, h, 'print', (0, -.007, 0), uv=P[k], parent=M)
    poster('posterCity', 'posterCity', (W / 2, .55, 1.62), -math.pi / 2, .50, .675, 'oak')
    poster('posterCube', 'posterCube', (W / 2, -.28, 1.62), -math.pi / 2, .50, .675, 'oak')
    # Chalkboard list and calendar by the door
    poster('board', 'board', (.835, -D / 2, 1.62), math.pi, .44, .44, 'honey')
    panel('calendar', .22, .29, 'print', (W / 2 - .004, -.93, 1.60), (0, .01, -math.pi / 2), uv=P['calendar'], nx=4, ny=4, bend=lambda u, v: -.008 * (1 - v) ** 2)
    # Stars over the bed, cut from thin ply
    r = random.Random(6)
    for x, z, s in ((1.12, 2.22, .085), (1.38, 1.98, .05), (1.62, 2.25, .06), (1.95, 2.05, .09), (2.22, 2.24, .045), (1.72, 1.83, .035), (.98, 1.90, .035), (2.30, 1.80, .05), (1.26, 1.70, .03)):
        bm = bmesh.new()
        a0 = r.uniform(-.3, .3)
        pts = [(s * (1 if i % 2 == 0 else .46) * math.sin(a0 + i * math.pi / 5), s * (1 if i % 2 == 0 else .46) * math.cos(a0 + i * math.pi / 5)) for i in range(10)]
        fr = [bm.verts.new((p[0], -.008, p[1])) for p in pts]; bk = [bm.verts.new((p[0], 0, p[1])) for p in pts]
        c = bm.verts.new((0, -.0125, 0))
        for i in range(10):
            j = (i + 1) % 10
            bm.faces.new((fr[i], fr[j], c)); bm.faces.new((bk[i], bk[j], fr[j], fr[i]))
        bm.normal_update()
        make('star', bm, 'joinery', (x, y - .001, z), smooth=5, bake='V', tint='#fff1cf')


def chair():
    """Spindle-back chair pulled out from the desk, with a linen seat pad."""
    M = Matrix.Translation((-.70, .93, 0)) @ Matrix.Rotation(math.radians(148), 4, 'Z')
    s = .455
    bm = bmesh.new()
    pts = rrect(.44, .42, .10, 8)
    top = [bm.verts.new((p[0], p[1], s)) for p in pts]; mid = [bm.verts.new((p[0] * 1.02, p[1] * 1.02, s - .012)) for p in pts]; bot = [bm.verts.new((p[0] * .93, p[1] * .93, s - .034)) for p in pts]
    bm.faces.new(top); bm.faces.new(bot[::-1])
    for A, B in ((top, mid), (mid, bot)):
        for i in range(len(pts)):
            j = (i + 1) % len(pts); bm.faces.new((B[i], B[j], A[j], A[i]))
    bm.normal_update()
    make('seat', bm, 'walnut', parent=M, smooth=50)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = Vector((sx * .155, sy * .145, s - .03)); b = Vector((sx * .215, sy * .205, .002))
            tube('leg', [a.lerp(b, t) for t in (0, .15, .35, .6, .85, 1)], lambda t: .012 + .007 * math.sin(math.pi * min(1, t * 1.25)) , 'walnut', 12, parent=M, bake='V')
        tube('stretch', [Vector((sx * .187, -.176, .20)), Vector((sx * .187, 0, .205)), Vector((sx * .187, .176, .20))], lambda t: .008 + .004 * math.sin(math.pi * t), 'walnut', 10, parent=M, bake='V')
    tube('stretchX', [Vector((-.187, 0, .205)), Vector((0, 0, .207)), Vector((.187, 0, .205))], lambda t: .008 + .004 * math.sin(math.pi * t), 'walnut', 10, parent=M, bake='V')
    rail_ = curve([(-.205, .165, s + .30), (-.17, .225, s + .375), (0, .262, s + .400), (.17, .225, s + .375), (.205, .165, s + .30)], 26)
    tube('hoop', rail_, .0135, 'walnut', 12, parent=M, bake='V')
    for sx in (-1, 1):
        tube('post', [Vector((sx * .185, .155, s - .01)), Vector((sx * .198, .163, s + .15)), Vector((sx * .205, .166, s + .305))], .011, 'walnut', 12, parent=M, bake='V')
    for i in range(6):
        u = (i + .5) / 6
        q = rail_[round((.20 + .60 * u) * 26)]
        tube('spindle', [Vector((-.145 + .29 * u, .165 + .02 * math.sin(math.pi * u), s - .005)), (Vector((-.145 + .29 * u, .18, s)) + q) / 2 + Vector((0, 0, 0)), q], lambda t: .0055 + .003 * math.sin(math.pi * t), 'walnut', 8, parent=M, bake='V')
    # Pad: a puffed cushion
    bm = grid(.40, .38, 28, 26)
    for v in bm.verts:
        u, w = v.co.x / .20, v.co.y / .19
        e = max(0, 1 - abs(u) ** 3.2) ** .5 * max(0, 1 - abs(w) ** 3.2) ** .5
        d = min((v.co.x - a) ** 2 + (v.co.y - b) ** 2 for a in (-.08, .08) for b in (-.075, .075)) ** .5
        v.co.z = .040 * e * (1 - .55 * math.exp(-(d / .022) ** 2))
        k = 1 - .05 * (1 - e); v.co.x *= k; v.co.y *= k
    bm.normal_update()
    make('seatPad', bm, 'cloth', (0, -.005, s + .001), parent=M, uv=None, recalc=False, bake='V', tint='#2f7d80', smooth=80)
    solid('chair', -.94, -.46, .69, 1.17, 0, .47)
    solid('chairBack', -.90, -.50, .69, .82, .47, .88)


def rug():
    w, d = 2.35, 1.504
    u0, v0, u1, v1 = P['rug']
    bm = grid(w, d, 60, 40)
    l = bm.loops.layers.uv['uv0']
    for v in bm.verts:
        e = min(w / 2 - abs(v.co.x), d / 2 - abs(v.co.y))
        v.co.z = .0015 + .0095 * min(1, e / .012) + .0016 * math.sin(v.co.x * 5 + 1) * math.sin(v.co.y * 4)
        if v.co.x > .95 and v.co.y < -.45:
            q = min(1, max(0, (v.co.x - .95) / .2) * max(0, (-v.co.y - .45) / .28)); v.co.z += .018 * q * q
    for f in bm.faces:
        for lp in f.loops:
            lp[l].uv = (u0 + (u1 - u0) * (lp.vert.co.x / w + .5), v0 + (v1 - v0) * (lp.vert.co.y / d + .5))
    M = Matrix.Translation((.12, -.52, 0)) @ Matrix.Rotation(math.radians(-4), 4, 'Z')
    make('rug', bm, 'printRug', parent=M, uv=None, recalc=False, smooth=60)
    bm = bmesh.new()
    r = random.Random(8)
    for s in (-1, 1):
        for i in range(110):
            y = -d / 2 + (i + .5) / 110 * d
            a = r.uniform(-.4, .4); L = r.uniform(.045, .062)
            p = Vector((s * w / 2, y, .006)); q = p + Vector((s * L * math.cos(a), L * math.sin(a), -.0045)); t = Vector((0, .0032, 0))
            bm.faces.new([bm.verts.new(v) for v in ((p - t, q - t * 1.6, q + t * 1.6, p + t) if s > 0 else (p + t, q + t * 1.6, q - t * 1.6, p - t))])
    bm.normal_update()
    make('fringe', bm, 'cloth', parent=M, bake='V', tint='#eadfc6', recalc=False)


def bed():
    x0, x1, yh, yf = 1.24, 2.34, 2.06, .06
    cx, w = (x0 + x1) / 2, x1 - x0
    cy, L = (yh + yf) / 2, yh - yf
    def board(name, y, hside, hmid):
        n = 30
        bm = bmesh.new()
        lo, hi = [], []
        for i in range(n + 1):
            u = i / n * 2 - 1
            z = hside + (hmid - hside) * (math.cos(math.pi * u) * .5 + .5)
            lo.append((u * (w / 2 - .02), .16)); hi.append((u * (w / 2 - .02), z))
        for s in (0, 1):
            pass
        F = [[bm.verts.new((p[0], dy, p[1])) for p in row] for dy in (-.016, .016) for row in (lo, hi)]
        for i in range(n):
            bm.faces.new((F[0][i], F[0][i + 1], F[1][i + 1], F[1][i]))
            bm.faces.new((F[2][i + 1], F[2][i], F[3][i], F[3][i + 1]))
            bm.faces.new((F[1][i], F[1][i + 1], F[3][i + 1], F[3][i]))
        bm.normal_update()
        make(name, bm, 'honey', (cx, y, 0), grain='x', smooth=30)
        cap = [Vector((p[0], 0, p[1] + .004)) for p in hi]
        tube(name + 'Cap', cap, .020, 'honey', 10, (cx, y, 0), bake='V')
        for s in (-1, 1):
            box(name + 'Post', (.062, .062, hside + .02), (cx + s * w / 2, y, (hside + .02) / 2), 'honey', .006, 3, grain='z')
            lathe(name + 'Ball', [(.030, 0), (.033, .004), (.022, .010), (.018, .018), (.030, .032), (.034, .048), (.028, .066), (.012, .078), (0, .080)], 'honey', (cx + s * w / 2, y, hside + .018), 28, bake='V')
    board('head', yh - .015, .84, 1.06)
    board('footB', yf, .50, .62)
    for s in (-1, 1):
        box('sideRail', (.028, L - .05, .16), (cx + s * (w / 2 - .004), cy, .30), 'honey', .004, 2, grain='y')
    # Mattress with piped edge
    mz = .30
    bm = cube(w - .07, L - .09, .20, .045, 5, (0, 0, mz + .10))
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=10, use_grid_fill=True)
    make('mattress', bm, 'cotton', (cx, cy, 0), uv='box')
    solid('bed', x0 - .03, x1 + .1, yf - .03, yh + .04, 0, .60)
    solid('bedHead', x0 - .03, x1 + .1, yh - .06, yh + .04, 0, 1.1)
    return cx, cy, w, L, mz + .20, yh, yf


def cloth_bed(b):
    """Pillows, duvet, turned edge and throw."""
    cx, cy, w, L, z, yh, yf = b
    sc = bpy.context.scene
    col = []
    def collider(name, bm, loc, rot=(0, 0, 0)):
        o = make(name, bm, 'cotton', loc, rot, bake='X')
        m = o.modifiers.new('c', 'COLLISION')
        o.collision.thickness_outer = .006; o.collision.cloth_friction = 12
        col.append(o)
        return o
    matt = collider('colM', cube(w - .06, L - .08, .22, .05, 4, (0, 0, z - .11)), (cx, cy, 0))
    fr = collider('colF', cube(w + .02, .04, .62, .01, 2, (0, 0, .31)), (cx, yf, 0))
    hd = collider('colH', cube(w + .02, .04, 1.1, .01, 2, (0, 0, .55)), (cx, yh - .012, 0))
    # Pillows: inflated and creased by hand, then used as colliders
    pil = []
    r = random.Random(4)
    for i, (px, py, rz, tilt, tint, mat) in enumerate(((cx - .235, yh - .235, .05, .50, '#efe7d6', 'cotton'), (cx + .255, yh - .225, -.06, .46, '#efe7d6', 'cotton'), (cx + .01, yh - .40, .10, .66, None, 'knitWarm'))):
        pw, ph, t = (.50, .36, .085) if i < 2 else (.36, .32, .075)
        bm = bmesh.new()
        n, m = 40, 30
        l = bm.loops.layers.uv.new('uv0')
        def surf(u, v, s):
            e = (max(0, 1 - abs(u) ** 2.6) * max(0, 1 - abs(v) ** 2.6)) ** .55
            pull = 1 - .07 * (1 - abs(u) ** 2) * abs(v) ** 2, 1 - .09 * (1 - abs(v) ** 2) * abs(u) ** 2
            cr = .010 * math.sin(7 * u + 3 * v + i) * math.sin(5 * v - 2 * u) * e + .006 * math.sin(17 * u * abs(v) + 9 * v) * (abs(u) ** 2 + abs(v) ** 2) * e
            return Vector((u * pw / 2 * pull[1], v * ph / 2 * pull[0], s * (t * e + cr)))
        for s in (1, -1):
            g = [[bm.verts.new(surf(a / n * 2 - 1, b_ / m * 2 - 1, s)) for a in range(n + 1)] for b_ in range(m + 1)]
            for b_ in range(m):
                for a in range(n):
                    vs = (g[b_][a], g[b_][a + 1], g[b_ + 1][a + 1], g[b_ + 1][a])
                    f = bm.faces.new(vs if s > 0 else vs[::-1])
                    for lp in f.loops:
                        lp[l].uv = (lp.vert.co.x, lp.vert.co.y)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0008)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bm.calc_volume(signed=True) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
        ob = make('pillow', bm, mat, (px, py, z + .075 + ph * .5 * math.sin(tilt) * .72), (tilt, 0, rz), uv=None, bake='V', tint=tint, smooth=80)
        pil.append(ob)
    for ob in pil[2:]:
        ob.modifiers.new('c', 'COLLISION'); ob.collision.thickness_outer = .008
    # Duvet and throw follow the mattress as a developable drape: flat over the top,
    # round the edge, then hanging in gathers. Creases are laid as tapered strokes.
    def field(seed, n, long, wide, amp, spread):
        q = random.Random(seed)
        st = [(q.uniform(-.8, .8), q.uniform(-.8, .8), q.gauss(0, spread), q.uniform(.5, 1) * long, q.uniform(.7, 1.4) * wide, q.uniform(.4, 1) * amp, q.uniform(-1.5, 1.5)) for _ in range(n)]
        def f(X, Y):
            h = 0
            for x, y, a, ln, wd, am, bend in st:
                dx, dy = X - x, Y - y
                p = dx * math.cos(a) + dy * math.sin(a)
                t = -dx * math.sin(a) + dy * math.cos(a) - bend * p * p
                e = (p / ln) ** 2 * 4 + (t / wd) ** 2
                if e < 9:
                    h += am * (math.exp(-e) - .45 * math.exp(-((p / ln) ** 2 * 4 + ((t - wd * 1.5) / wd) ** 2)))
            return h
        return f
    edge = cx - w / 2 + .012
    def drape(X, y, h, lift, hang, seed, floor=.075):
        """X is distance across the cloth from the bed's right side; returns a point lifted by h along the normal."""
        R = .055 + lift
        flat = cx + w / 2 - .03 - edge - R
        top = z + lift
        if X < flat:
            return Vector((cx + w / 2 - .03 - X, y, top + h)), 0
        a = (X - flat) / R
        if a < math.pi / 2:
            return Vector((edge + R - (R + h) * math.sin(a), y, top - R + (R + h) * math.cos(a))), a / 3
        d = X - flat - R * math.pi / 2
        k = min(1, d / .20)
        g = .024 * k * (math.sin(y * 19 + seed) + .55 * math.sin(y * 33 + seed * 2.1 + d * 3) + .3 * math.sin(y * 57 + d * 7))
        return Vector((edge - h * (1 - k * .4) - .012 * k - max(-.018, g) - .02 * k, y + .012 * k * math.sin(y * 19 + seed + 1.3), top - R - d)), 1
    def cloth_sheet(name, mat, width, y0, y1, nx, ny, lift, thick, height, uvf, seed, skew=0, tint=None):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
        g = []
        for j in range(ny + 1):
            row = []
            for i in range(nx + 1):
                X = i / nx * width; Y = y0 + (y1 - y0) * j / ny + skew * (X - width / 2)
                h = height(X, Y, i / nx, j / ny)
                p, k = drape(X + .010 * math.sin(Y * 9 + seed), Y, h, lift, 0, seed)
                row.append(bm.verts.new(p))
            g.append(row)
        for j in range(ny):
            for i in range(nx):
                f = bm.faces.new((g[j][i + 1], g[j][i], g[j + 1][i], g[j + 1][i + 1]))
                for lp, (a, c) in zip(f.loops, ((i + 1, j), (i, j), (i, j + 1), (i + 1, j + 1))):
                    lp[l].uv = uvf(a / nx * width, c / ny * (y1 - y0))
        bm.normal_update()
        o = make(name, bm, mat, uv=None, recalc=False, bake='V', smooth=80, tint=tint)
        m = o.modifiers.new('sol', 'SOLIDIFY'); m.thickness = thick; m.offset = -1; m.use_rim = True
        apply(o); paint(o.data, tint); normals(o.data, 80)
        return o
    u0, v0, u1, v1 = P['duvet']
    k = (u1 - u0) / 1.78
    crease, small = field(5, 30, .34, .022, .017, .8), field(9, 70, .15, .011, .007, 1.4)
    dy0, dy1 = yf + .055, yh - .50
    def puff(X, Y, a, b_):
        rim = min(1, min(a, 1 - a, b_, 1 - b_) * 14)
        q = (abs(math.sin(math.pi * a * 5)) * abs(math.sin(math.pi * b_ * 4.5))) ** .4
        x_, y_ = X - .8, Y - (dy0 + dy1) / 2
        return .012 + rim * (.020 * q + crease(x_, y_) + small(x_, y_)) + .010 * math.sin(X * 5 + 1) * math.sin(Y * 4.3 + .6)
    cloth_sheet('duvet', 'printCloth', 1.46, dy0, dy1, 132, 120, .012, .020, puff, lambda a, c: (u0 + a * k, v0 + c * k), .7)
    # The top edge is turned back, showing the plain underside
    def turn(X, Y, a, b_):
        x_, y_ = X - .8, Y - dy1
        return .046 + .014 * math.sin(math.pi * min(1, b_ * 1.0)) + .012 * math.sin(X * 7 + .4) * b_ + crease(x_, y_ + .3) * .8 + small(x_ + .2, y_) * .8
    cloth_sheet('duvetTurn', 'cotton', 1.45, dy1 - .24, dy1 + .012, 120, 24, .012, .014, turn, lambda a, c: (a, c), .7, tint='#e9c9a0')
    # Knitted throw across the foot, a little askew, with a fringe
    c2, s2 = field(21, 13, .30, .026, .016, .5), field(23, 26, .16, .013, .007, 1.2)
    ty = yf + .20
    def heavy(X, Y, a, b_):
        base = puff(X, Y, min(.95, X / 1.46), min(.95, max(.05, (Y - dy0) / (dy1 - dy0))))
        return .006 + base + .5 * (abs(c2(X - .8, Y - ty - .25)) + abs(s2(X - .8, Y - ty - .25)))
    cloth_sheet('throw', 'knit', 1.40, ty, ty + .52, 110, 50, .024, .010, heavy, lambda a, c: (a, c), .7, skew=.09)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    q = random.Random(31)
    for i in range(46):
        c = (i + .5) / 46
        X = 1.395; Y = ty + .52 * c + .09 * (X - .70)
        p, _ = drape(X + .010 * math.sin(Y * 9 + .7), Y, heavy(X, Y, 1, c), .024, 0, .7)
        ln = q.uniform(.055, .075); sx, sy = q.uniform(-.006, .010), q.uniform(-.012, .012)
        rings = []
        for t in range(4):
            f_ = t / 3; r_ = .0036 * (1 - .35 * f_)
            c_ = p + Vector((sx * f_ * f_ + .003, sy * f_ * f_, -ln * f_ + .006))
            rings.append([bm.verts.new(c_ + Vector((r_ * math.cos(a_), r_ * math.sin(a_), 0))) for a_ in (0, 1.257, 2.513, 3.77, 5.027)])
        for A, B in zip(rings, rings[1:]):
            for j in range(5):
                f = bm.faces.new((A[j], A[(j + 1) % 5], B[(j + 1) % 5], B[j]))
                for lp in f.loops:
                    lp[l].uv = (lp.vert.co.y * 4, lp.vert.co.z)
    make('throwFringe', bm, 'knit', uv=None, bake='V')
    for o in pil:
        for m in list(o.modifiers):
            o.modifiers.remove(m)
    for o in col:
        bpy.data.objects.remove(o)


def bedside():
    x, y, w, d, h = .90, 1.86, .44, .38, .54
    box('nsTop', (w + .03, d + .02, .024), (x, y, h - .012), 'honey', .006, 3)
    for s in (-1, 1):
        box('nsBody', (.020, d - .03, .20), (x + s * (w / 2 - .020), y + .005, h - .124), 'honey', .002, grain='y')
    box('nsBody', (w - .04, .014, .20), (x, y + d / 2 - .012, h - .124), 'honey', .002)
    for z_ in (h - .220, h - .030):
        box('nsBody', (w - .04, d - .03, .012), (x, y + .005, z_), 'honey', .002)
    # The drawer slides out as one piece
    dz, dy = h - .124, y - d / 2 + .010
    box('nsDrawer', (w - .066, .016, .152), (x, dy, dz), 'honey', .004, 3, bake='V', live='mvDrawer')
    for s in (-1, 1):
        box('nsDrS', (.010, .27, .095), (x + s * (w / 2 - .042), dy + .143, dz - .014), 'oak', .001, 1, bake='V', live='mvDrawer', grain='y')
    box('nsDrB', (w - .084, .010, .095), (x, dy + .275, dz - .014), 'oak', .001, 1, bake='V', live='mvDrawer')
    box('nsDrF', (w - .084, .27, .006), (x, dy + .143, dz - .060), 'oak', 0, bake='V', live='mvDrawer', grain='y')
    lathe('nsKnob', [(0, .030), (.012, .029), (.018, .022), (.016, .013), (.007, .008), (.008, 0)], 'red', (x, dy - .006, dz), 22, (math.pi / 2, 0, 0), bake='V', live='mvDrawer')
    # In it: a notebook, spare lubricated springs in a tin, and two little cubes
    pivot('mvDrawer', (x, dy, dz))
    q = Matrix.Translation((x - .075, dy + .12, dz - .0555)) @ Matrix.Rotation(.12, 4, 'Z')
    box('nsNote', (.125, .175, .014), (0, 0, .007), 'cloth', .003, 2, parent=q, bake='V', live='mvDrawer', tint='#1f5d66')
    box('nsBand', (.006, .176, .0148), (.046, 0, .007), 'cloth', 0, 1, parent=q, bake='V', live='mvDrawer', tint='#d8653a')
    lathe('nsTin', [(0, .030), (.030, .030), (.034, .028), (.034, 0), (0, 0)], 'steel', (x + .10, dy + .19, dz - .057), 32, bake='V', live='mvDrawer')
    box('nsShelf', (w - .05, d - .05, .016), (x, y, .13), 'honey', .003)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box('nsLeg', (.036, .036, h - .024), (x + sx * (w / 2 - .022), y + sy * (d / 2 - .022), (h - .024) / 2), 'honey', .004, grain='z')
    solid('bedside', x - w / 2 - .02, x + w / 2 + .02, y - d / 2 - .02, D / 2, 0, h)
    stack(x - .02, y, .139, 3, 11, .1)
    # Table lamp: turned ceramic base, pleated linen shade
    c = (x + .07, y + .05, h)
    lathe('tlBase', [(0, 0), (.058, 0), (.062, .004), (.060, .012), (.044, .020), (.034, .034), (.040, .058), (.056, .088), (.062, .115), (.054, .145), (.032, .168), (.016, .180), (.014, .192), (.018, .196), (.016, .202), (0, .202)], 'ceramic', c, 44, bake='V')
    tube('tlStem', [(c[0], c[1], h + .20), (c[0], c[1], h + .30)], .005, 'brass', 10, bake='V')
    n, seg = 10, 120
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    g = []
    for j in range(n + 1):
        t = j / n
        g.append([bm.verts.new(((.122 - .052 * t + .0022 * (1 if i % 2 else -1)) * math.cos(2 * math.pi * i / seg), (.122 - .052 * t + .0022 * (1 if i % 2 else -1)) * math.sin(2 * math.pi * i / seg), .215 + .155 * t)) for i in range(seg)])
    for j in range(n):
        for i in range(seg):
            q = (i + 1) % seg
            f = bm.faces.new((g[j][i], g[j][q], g[j + 1][q], g[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (a / seg * .6, b / n * .16)
    bm.normal_update()
    make('tlShade', bm, 'shade', c, uv=None, recalc=False, bake='V', smooth=20, live='shade')
    for z_, r_ in ((.215, .1235), (.370, .0705)):
        tube('tlTrim', [(r_ * math.cos(a), r_ * math.sin(a), z_) for a in [2 * math.pi * i / 48 for i in range(49)]], .0022, 'mustard', 6, c, caps=False, bake='V')
    lathe('tlBulb', [(0, .245), (.016, .250), (.026, .270), (.024, .295), (.012, .310), (0, .312)], 'shade', c, 20, bake='N', live='bulbBed')
    lib.lamp2 = Vector((c[0], c[1], h + .285))
    # A small alarm clock with twin bells
    a = Matrix.Translation((x - .125, y - .075, h)) @ Matrix.Rotation(.35, 4, 'Z')
    lathe('alarm', [(0, .020), (.040, .020), (.046, .014), (.046, -.012), (.042, -.018), (0, -.018)], 'red', (0, 0, .058), 32, (math.pi / 2, 0, 0), parent=a, bake='V')
    lathe('alarmFace', [(0, .0212), (.037, .0212)], 'paper', (0, 0, .058), 32, (math.pi / 2, 0, 0), parent=a, bake='V', tint='#f4eedd')
    for i in range(12):
        t = i / 12 * 2 * math.pi
        box('tick', (.0016, .001, .006 if i % 3 == 0 else .0035), (.031 * math.sin(t), -.0218, .058 + .031 * math.cos(t)), 'black', 0, 1, (0, t, 0), parent=a, bake='V')
    for t, L in ((2.05, .017), (5.25, .025)):
        box('hand', (.0018, .001, L), (L / 2 * math.sin(t), -.0225, .058 + L / 2 * math.cos(t)), 'black', 0, 1, (0, t, 0), parent=a, bake='V')
    for s in (-1, 1):
        lathe('bell', [(0, .018), (.009, .016), (.015, .009), (.017, 0)], 'brass', (s * .024, 0, .100), 18, (0, s * .45, 0), parent=a, bake='V')
        tube('alarmLeg', [(s * .026, 0, .022), (s * .036, -.004, .002)], .0035, 'brass', 8, parent=a, bake='V')
    tube('alarmTop', curve([(-.020, 0, .112), (0, 0, .134), (.020, 0, .112)], 12), .0022, 'brass', 8, parent=a, bake='V')


def storage():
    """Low cube shelf on the front wall with records, bins and a turntable."""
    x0, y0 = .62, -D / 2 + .03
    n, c, d = 4, .37, .36
    w = n * c + .024
    cx = x0 + w / 2
    cy = y0 + d / 2
    z0, h = .04, .37
    zt = z0 + 2 * h + .024
    box('stTop', (w + .02, d + .01, .024), (cx, cy, zt), 'walnut', .003)
    box('stBase', (w, d, .022), (cx, cy, z0 + .011), 'walnut', .003)
    box('stMid', (w - .03, d - .01, .018), (cx, cy, z0 + h + .012), 'walnut', .002)
    box('stBack', (w - .01, .008, 2 * h), (cx, y0 + .004, z0 + h), 'walnut', 0)
    box('stPlinth', (w - .08, d - .06, z0), (cx, cy - .01, z0 / 2), 'black', 0)
    for i in range(n + 1):
        box('stSide', (.022 if i in (0, n) else .018, d, 2 * h), (x0 + .012 + i * c, cy, z0 + h + .012), 'walnut', .002, grain='z')
    r = random.Random(2)
    def cell(i, j):
        return x0 + .012 + (i + .5) * c, z0 + .022 + j * (h + .003)
    # Records
    for i, j in ((0, 0), (1, 0), (3, 1)):
        x, z = cell(i, j)
        xx = x - c / 2 + .016
        while xx < x + c / 2 - .05:
            t = r.uniform(.0035, .006)
            col = r.choice(BOOKCOL)
            box('lp', (t, .30, .305), (xx + t / 2, cy - .005 + r.uniform(-.008, .008), z + .1535), 'paper', 0, rot=(0, r.uniform(0, .02), 0), tint=col, grain='z')
            xx += t + .0006
    for k, (i, j) in enumerate(((2, 0),)):
        x, z = cell(i, j)
        box('bin', (.31, .30, .27), (x, cy + .005, z + .137), 'cloth', .010, 3, tint='#2f7d80')
        box('binTag', (.06, .003, .04), (x, cy + .157, z + .16), 'oak', .001, 1)
    x, z = cell(0, 1)
    box('bin', (.31, .30, .27), (x, cy + .005, z + .137), 'cloth', .010, 3, tint='#d08a2c')
    box('binTag', (.06, .003, .04), (x, cy + .157, z + .16), 'oak', .001, 1)
    x, z = cell(1, 1)
    M = Matrix.Translation((x + .15, cy + .03, z)) @ Matrix.Rotation(math.pi, 4, 'Z')
    books(0, 0, 0, 8, seed=21) if 0 else None
    cxx = 0
    for q in range(8):
        t = r.uniform(.018, .038); hh = r.uniform(.17, .25)
        book(t, hh, .16, r.randrange(12), M @ Matrix.Translation((cxx + t / 2, 0, 0))); cxx += t + .001
    x, z = cell(2, 1)
    stack(x - .05, cy, z + .001, 4, 31, .1)
    speedcube(x + .10, cy + .05, z + .029, .057, .5, [r.randrange(6) for _ in range(54)], 'cubeB')
    # Turntable
    T = Matrix.Translation((x0 + .36, cy, zt + .012))
    box('ttPlinth', (.43, .33, .075), (0, 0, .050), 'walnut', .008, 3, parent=T)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lathe('ttFoot', [(0, 0), (.018, 0), (.020, .004), (.017, .014), (0, .014)], 'black', (sx * .17, sy * .12, 0), 16, parent=T, bake='V')
    lathe('platter', [(0, 0), (.145, 0), (.148, .003), (.148, .015), (.145, .018), (0, .018)], 'steel', (-.045, 0, .088), 56, parent=T, bake='V', live='mvPlatter')
    prof = [(0, .0025), (.050, .0025), (.052, .0022)]
    rr = .056
    while rr < .145:
        prof += [(rr, .0026), (rr + .0024, .0019)]; rr += .0048
    prof += [(.1475, .0022), (.1495, .0012), (.1495, 0)]
    lathe('record', prof, 'absDark', (-.045, 0, .1062), 64, parent=T, bake='V', smooth=20, live='mvPlatter')
    lathe('label', [(0, 0), (.049, 0)], 'paper', (-.045, 0, .1090), 32, parent=T, bake='V', tint='#d8653a', live='mvPlatter')
    for k in range(3):
        q = k * 2.094
        box('labelMark', (.018, .0052, .0004), (-.045 + .031 * math.cos(q), .031 * math.sin(q), .1093), 'paper', 0, rot=(0, 0, q), parent=T, bake='V', tint=('#f4e6c4', '#1f4f58', '#f0b84a')[k], live='mvPlatter')
    lathe('spindle', [(0, .012), (.003, .011), (.0035, 0)], 'steel', (-.045, 0, .108), 10, parent=T, bake='V')
    lathe('armBase', [(0, .036), (.016, .036), (.018, .032), (.020, .006), (.026, 0)], 'steel', (.160, .105, .087), 24, parent=T, bake='V')
    pivot('mvArm', T @ Vector((.160, .105, .128))); pivot('mvPlatter', T @ Vector((-.045, 0, .1)))
    tube('arm', curve([(.160, .150, .126), (.160, .105, .128), (.162, -.02, .124), (.158, -.075, .118), (.140, -.110, .1155)], 24), .0042, 'steel', 10, parent=T, bake='V', live='mvArm')
    lathe('armWeight', [(0, .012), (.012, .011), (.013, -.011), (0, -.012)], 'steel', (.160, .150, .126), 20, (math.pi / 2, 0, 0), parent=T, bake='V', live='mvArm')
    box('cart', (.017, .032, .009), (.133, -.121, .1145), 'black', .002, 1, (0, 0, -.60), parent=T, bake='V', live='mvArm')
    lathe('ttBtn', [(0, .005), (.010, .005), (.012, .003), (.012, 0)], 'steel', (.178, -.135, .0875), 20, parent=T, bake='V')
    lathe('ttLed', [(0, .002), (.003, .0015), (.0035, 0)], 'gloss', (.150, -.142, .0875), 12, parent=T, bake='N', live='ttled')
    # Bookshelf speaker
    for sx in (.88, 1.22):
        S = Matrix.Translation((x0 + sx, cy, zt + .012)) @ Matrix.Rotation(math.pi, 4, 'Z')
        box('spk', (.165, .20, .27), (0, 0, .135), 'walnut', .005, 2, parent=S, grain='z')
        box('spkF', (.150, .006, .255), (0, -.101, .135), 'absDark', .003, 2, parent=S)
        lathe('woofer', [(0, .004), (.012, .005), (.020, -.002), (.046, .010), (.054, .013), (.058, .011), (.062, .008), (.064, .002)], 'absGrey', (0, -.104, .095), 36, (math.pi / 2, 0, 0), parent=S, bake='V', tint='#4a4844')
        lathe('tweeter', [(0, .008), (.008, .007), (.013, .003), (.022, .005), (.026, .001)], 'absGrey', (0, -.104, .205), 28, (math.pi / 2, 0, 0), parent=S, bake='V', tint='#4a4844')
    solid('storage', x0 - .01, x0 + w + .01, -D / 2, y0 + d, 0, zt + .01)
    solid('hifi', x0 + .1, x0 + 1.32, -D / 2, y0 + d - .02, zt, zt + .28)
    # Crate of cubes on the floor
    K = Matrix.Translation((1.40, -.98, 0)) @ Matrix.Rotation(.42, 4, 'Z')
    cw, cd, ch = .40, .29, .19
    for s in (-1, 1):
        box('crate', (cw, .012, ch), (0, s * (cd / 2 - .006), ch / 2 + .006), 'red', .002, 1, parent=K)
        box('crate', (.012, cd - .024, ch), (s * (cw / 2 - .006), 0, ch / 2 + .006), 'red', .002, 1, parent=K)
    box('crateF', (cw, cd, .010), (0, 0, .006), 'red', .001, 1, parent=K)
    solid('crate', 1.17, 1.63, -1.19, -.77, 0, .20)
    q = random.Random(5)
    for i, (x, y, z, s) in enumerate(((-.12, -.06, .045, .057), (-.04, .05, .046, .057), (.05, -.05, .044, .057), (.13, .05, .046, .057), (-.13, .06, .050, .062), (.12, -.07, .045, .057), (0, 0, .108, .057), (.08, .02, .112, .057), (-.075, -.01, .110, .057))):
        p = K @ Vector((x, y, z))
        speedcube(p.x, p.y, p.z, s, q.uniform(0, 1.5), [q.randrange(6) for _ in range(54)], f'cr{i}', tilt=(q.uniform(-.3, .3) * (z > .1), q.uniform(-.3, .3) * (z > .1)))
    speedcube(1.02, -1.06, .0405, .057, .8, [q.randrange(6) for _ in range(54)], 'loose')


def pouf():
    r, h = .25, .33
    prof = [(0, 0), (r * .72, 0), (r * .93, .035), (r * 1.02, .11), (r * 1.03, .18), (r * .95, .26), (r * .72, .315), (r * .40, .334), (r * .12, .330), (0, .322)]
    lathe('pouf', prof, 'knitWarm', (-1.35, -.75, 0), 56, bake='V', smooth=80, tint='#f0a86a')
    solid('pouf', -1.60, -1.10, -1.0, -.50, 0, .32)


def pendant():
    c = (.55, -.25, H)
    lathe('rose', [(0, 0), (.055, 0), (.055, -.008), (.040, -.020), (.012, -.028), (0, -.028)], 'joinery', c, 32, bake='V')
    tube('flex', [(c[0], c[1], H - .02), (c[0], c[1], H - .26)], .003, 'mustard', 8, bake='V')
    # Paper lantern with ribs
    n, R = 34, .19
    prof = []
    for i in range(n + 1):
        a = math.pi * (.06 + .88 * i / n)
        q = R * math.sin(a) ** .92 * (1 + (.010 if i % 2 else -.004))
        prof.append((q, -R * math.cos(a)))
    lathe('lantern', prof, 'paper', (c[0], c[1], H - .43), 56, bake='V', smooth=14, tint='#f3ead6')


def plants():
    # Tall snake plant by the window
    c = Vector((-2.13, -1.02, 0))
    lathe('bigPot', [(0, .004), (.115, .004), (.122, .010), (.150, .26), (.156, .268), (.156, .290), (.148, .292), (.140, .286), (.135, .262), (0, .255)], 'ceramic', c, 48, bake='V')
    lathe('bigSoil', [(0, .262), (.139, .258)], 'soil', c, 30, bake='V')
    r = random.Random(12)
    for i in range(17):
        a = r.uniform(0, 6.28); rr = .085 * math.sqrt(r.random())
        L = r.uniform(.42, .86); w = r.uniform(.052, .074)
        lean = r.uniform(.04, .24)
        n = 14
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
        tw = r.uniform(-.7, .7); rows = []
        for k in range(n + 1):
            t = k / n
            hw = w / 2 * (.62 + .38 * math.sin(math.pi * min(1, t * 1.15))) * (1 - t ** 5) ** .8 + .0006
            ang = a + math.pi / 2 + tw * t
            ctr = Vector((rr * math.cos(a) + lean * L * t * t * math.cos(a), rr * math.sin(a) + lean * L * t * t * math.sin(a), .25 + L * t))
            side = Vector((math.cos(ang), math.sin(ang), 0)); nn = Vector((-math.sin(ang), math.cos(ang), 0))
            rows.append([bm.verts.new(ctr + side * s * hw + nn * (abs(s) ** 2) * hw * .38) for s in (-1, -.72, 0, .72, 1)])
        cl = bm.loops.layers.color if 0 else None
        for k in range(n):
            for s in range(4):
                f = bm.faces.new((rows[k][s], rows[k][s + 1], rows[k + 1][s + 1], rows[k + 1][s]))
                for lp, (q, b) in zip(f.loops, ((s, k), (s + 1, k), (s + 1, k + 1), (s, k + 1))):
                    lp[l].uv = (q * .02, b / n * L)
        bm.normal_update()
        o = make('snake', bm, 'leaf', c, uv=None, recalc=False, bake='V', smooth=70, sway=.006, sway0=.30)
        me = o.data
        col = me.color_attributes['col']
        edge, mid, dark = lin('#c2b35a'), lin('#4c7a4e'), lin('#27493a')
        for p in me.polygons:
            s = p.index % 4; k = p.index // 4
            for li, (q, b) in zip(p.loop_indices, ((s, k), (s + 1, k), (s + 1, k + 1), (s, k + 1))):
                if q in (0, 4) or s in (0, 3) and q in (0, 4):
                    cc = edge
                else:
                    f = .5 + .5 * math.sin(b * 2.4 + i * 1.7 + q * .9)
                    cc = [mid[z] * f + dark[z] * (1 - f) for z in range(3)]
                col.data[li].color = (*cc, 1)
    solid('plant', c.x - .16, c.x + .16, c.y - .16, c.y + .16, 0, .9)
    # Pothos trailing from the wall shelf
    c = Vector((-.83, D / 2 - .105, 1.674))
    lathe('hangPot', [(0, .003), (.050, .003), (.055, .008), (.066, .098), (.070, .102), (.070, .112), (.064, .113), (.060, .098), (0, .094)], 'terracotta', c, 36, bake='V')
    lathe('hangSoil', [(0, .098), (.061, .096)], 'soil', c, 24, bake='V')
    r = random.Random(3)
    for v in range(11):
        a = r.uniform(-2.9, -.2) if v < 8 else r.uniform(0, 6.28)
        L = r.uniform(.16, .52) if v < 8 else .10
        dx, dy = math.cos(a), math.sin(a)
        pts = [c + Vector((dx * .02, dy * .02, .10)), c + Vector((dx * .062, dy * .055, .140)), c + Vector((dx * .098, dy * .078, .10)), c + Vector((dx * .112 + r.uniform(-.02, .02), dy * .085, .10 - L * .5)), c + Vector((dx * .118 + r.uniform(-.05, .05), dy * .086, .10 - L))]
        for q in pts:
            q.y = min(q.y, D / 2 - .012)
        cv = curve(pts, 26)
        tube('vine', cv, .0016, 'leaf', 6, bake='V', tint='#5d7f3f', sway=.004, swayTop=c.z + .1)
        nl = max(3, int(L / .042) + 2)
        for i in range(nl):
            p = cv[int((i + .8) / nl * 25)]
            s = r.uniform(.030, .050)
            yaw = r.uniform(0, 6.28) if i < 2 else math.atan2(dy, dx) + r.uniform(-1.3, 1.3) - math.pi / 2
            m = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(r.uniform(-1.0, -.35), 4, 'X') @ Matrix.Rotation(r.uniform(-.4, .4), 4, 'Y')
            leaf('pothos', s * 1.35, s, 'leaf', m, r.choice(GREENS + ['#8aa653']), .8, .22, 5, sway=.004, swayTop=c.z + .1)
    # Succulent on the desk
    c = Vector((-.515, 1.66, DESK))
    c = Vector((-1.745, 1.93, DESK))
    lathe('sucPot', [(0, .003), (.040, .003), (.043, .006), (.050, .070), (.050, .076), (.046, .077), (.043, .070), (0, .066)], 'ceramicW', c, 36, bake='V')
    lathe('sucSoil', [(0, .069), (.0435, .068)], 'soil', c, 20, bake='V')
    for ring, (n, el, L) in enumerate(((9, .30, .058), (8, .62, .052), (6, .95, .044), (4, 1.25, .034))):
        for i in range(n):
            m = Matrix.Translation(c + Vector((0, 0, .072 + ring * .004))) @ Matrix.Rotation(2 * math.pi * (i + ring * .5) / n, 4, 'Z') @ Matrix.Rotation(el, 4, 'X')
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=7, radius=1)
            for v in bm.verts:
                t = v.co.y * .5 + .5
                v.co = Vector((v.co.x * .0125 * (.55 + .75 * math.sin(math.pi * min(1, t * .8 + .12))) * (1 - .75 * max(0, t - .72) / .28), t * L, v.co.z * .0052 + .010 * t * t))
            bm.normal_update()
            make('succ', bm, 'leaf', parent=m, bake='V', tint=['#6f9a72', '#7ba67b', '#8bb286', '#9bbf8e'][ring], smooth=80)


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
    lamp = load('desk_lamp_arm_01')
    zs = [(o.matrix_world @ v.co).z for o in lamp for v in o.data.vertices]
    sc = .52 / (max(zs) - min(zs))
    lib.lampM = Matrix.Translation((-2.02, 1.93, DESK - min(zs) * sc)) @ Matrix.Rotation(math.radians(-38), 4, 'Z') @ Matrix.Scale(sc, 4)
    bring(lamp, lib.lampM, 'phLamp', lambda n: .42, 'lamp')
    plant = load('potted_plant_01')
    zs = [(o.matrix_world @ v.co).z for o in plant for v in o.data.vertices]
    sc = .40 / (max(zs) - min(zs))
    M = Matrix.Translation((.735, D / 2 - .10, 0))
    M = Matrix.Translation((2.02, -D / 2 + .22, .825 - min(zs) * sc)) @ Matrix.Rotation(.6, 4, 'Z') @ Matrix.Scale(sc, 4)
    M = Matrix.Translation((x_plant := 1.99, -D / 2 + .21, .816 - min(zs) * sc)) @ Matrix.Rotation(.6, 4, 'Z') @ Matrix.Scale(sc, 4)
    def ratio(n):
        nv = len(bpy.data.objects[n].data.polygons)
        return min(1, {'pebbles': 1500, 'pot': 1800, 'leaves': 9000, 'stem': 1200}[[k for k in ('pebbles', 'pot', 'leaves', 'stem') if k in n.replace('potted', '')][0]] / nv)
    bring(plant, M, 'phPlant', ratio, 'plant', sway=.004, sway0=.95)
    bk = load('book_encyclopedia_set_01')
    bk.sort(key=lambda o: o.name)
    for o in bk[13:]:
        bpy.data.objects.remove(o)
    bk = bk[:13]
    M = Matrix.Translation((-1.90, D / 2 - .012, 1.6742)) @ Matrix.Scale(.86, 4)
    lo = min((o.matrix_world @ v.co).y for o in bk for v in o.data.vertices); hi = max((o.matrix_world @ v.co).y for o in bk for v in o.data.vertices)
    M = Matrix.Translation((-1.90, D / 2 - .100 - (lo + hi) / 2 * .86, 1.6742)) @ Matrix.Scale(.86, 4)
    bring(bk, M, 'phBooks', lambda n: .16, 'books')


def build(cloth=True, ext=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lib.pivots.clear()
    lib.rnd.seed(12)
    architecture(); curtains(); blinds(); desk(); computer(); props(); chair(); rug()
    b = bed()
    if cloth:
        cloth_bed(b)
    bedside(); storage(); pouf(); pendant(); plants()
    import extras; extras.build(solid)
    if ext:
        assets()
    # Books and objects on the wall shelf, right of the encyclopedias
    r = random.Random(17)
    z = 1.6742
    M = Matrix.Translation((-1.30, D / 2 - .098, z))
    x = 0
    for q in range(7):
        t = r.uniform(.018, .036); h = r.uniform(.17, .235)
        book(t, h, .15, [2, 5, 7, 0, 10, 1, 6][q], M @ Matrix.Translation((x + t / 2, 0, 0))); x += t + .001
    zz = stack(-.985 - .02, D / 2 - .10, z, 2, 9, .05, w=.13, h=.17)
    speedcube(-1.0, D / 2 - .105, zz + .0287, .057, .35, [1] * 0 + [i // 9 for i in range(54)], 'cubeSolved')
    solid('wall', 0, 0, 0, 0, 0, 0)
    solids.pop()
    shell()
    pose_blinds(0)
    return solids
