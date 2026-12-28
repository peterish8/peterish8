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
    # Printed title wraps the rounded back
    u0, v0, u1, v1 = P[f'spine{k}']
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); q = [(x * 1.004, y - .0003) for x, y in out[4:9]][::-1]; ln = 4
    g = [[bm.verts.new((x, y, h * (.0075 + .985 * i / n))) for x, y in q] for i in range(n + 1)]
    for i in range(n):
        for a in range(ln):
            f = bm.faces.new((g[i][a], g[i][a + 1], g[i + 1][a + 1], g[i + 1][a]))
            for lp, (e, j) in zip(f.loops, ((a, i), (a + 1, i), (a + 1, i + 1), (a, i + 1))):
                lp[l].uv = (u0 + (u1 - u0) * (q[e][0] / t / 1.004 + .5), v0 + (v1 - v0) * j / n)
    bm.normal_update()
    make('bookSpine', bm, 'print', parent=m, uv=None, recalc=False, bake=bake, smooth=60, **kw)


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
    from shapes import skin, along_y, along_z, carve, above, front, tone, mix, label, screw, turned
    D3 = json.load(open(TEX + '/printsDesk.json'))
    x0, x1, y0, y1 = -2.24, -.46, 1.36, 2.075
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    # Top: rounded edges, a real hole for the cables. Its own print carries rings, scratches and rubbed varnish
    T = .034
    ring = lambda z, g, r: [Vector((cx + p[0], cy + p[1], DESK + z)) for p in rrect(w - 2 * g, d - 2 * g, r, 3)]
    bm = skin([ring(-T, .004, .004), ring(-T + .0015, .0012, .006), ring(-T + .005, 0, .007), ring(-.0075, 0, .007), ring(-.0032, .0010, .0065), ring(-.0010, .0030, .006), ring(0, .0070, .005)])
    bm, hole_ = carve(bm, [above(-1.085, 1.985, DESK, .044, .044, .0215, .05, .0004, 5)])
    u0, v0, u1, v1 = D3['desk']; l = bm.loops.layers.uv.new('uv0'); k = (u1 - u0) / 1.78
    for f in bm.faces:
        for lp in f.loops:
            c = lp.vert.co; n = f.normal; drop = DESK - c.z
            # The grain runs over the edge and down the front, staying inside its own part of the sheet
            y = c.y + (drop if n.y < -.3 else -drop if n.y > .3 else 0); x = c.x + (drop if n.x < -.3 else -drop if n.x > .3 else 0)
            lp[l].uv = (u0 + (min(max(x, x0 + .004), x1 - .004) - x0) * k, v1 - (y1 - min(max(y, y0 + .004), y1 - .004)) * k)
    make('deskTop', bm, 'deskTop', uv=None, smooth=50, recalc=False)
    make('deskHole', hole_, 'oak', bake='V', recalc=False)
    px, pw = x1 - .31, .40
    xa, xb = x0 + .08, px - pw / 2
    box('deskApron', (xb - xa, .02, .085), ((xa + xb) / 2, y0 + .06, DESK - .076), 'honey', .003)
    box('deskApronB', (w - .16, .02, .085), (cx, y1 - .05, DESK - .076), 'honey', .003)
    for sx in (x0 + .07, x1 - .07):
        box('deskSide', (.02, d - .14, .085), (sx, cy, DESK - .076), 'honey', .003, grain='y')
        for sy in (y0 + .07, y1 - .06):
            bm = cube(.052, .052, DESK - .034, .005, 2, (0, 0, (DESK - .034) / 2))
            for v in bm.verts:
                k = 1 - .38 * max(0, 1 - v.co.z / .55)
                v.co.x *= k; v.co.y *= k
            make('deskLeg', bm, 'honey', (sx, sy, 0), grain='z')
            # Pegs through the joint
            if sy < cy:
                for z in (.690, .650):
                    lathe('peg', [(0, .0006), (.0040, .0004), (.0044, 0)], 'walnut', (sx, sy - .026, z), 10, (math.pi / 2, 0, 0), bake='V')
    # Pedestal: a painted carcass on a plinth, with three drawers that really have gaps, rails and runners behind them
    fy, by, zb, zt = y0 + .052, y1 - .062, .078, DESK - .034
    py, dep = (fy + by) / 2, by - fy
    for s in (-1, 1):
        box('pedSide', (.018, dep, zt - zb), (px + s * (pw / 2 - .009), py, (zb + zt) / 2), 'teal', .0022, grain='z')
    box('pedBack', (pw - .036, .010, zt - zb), (px, by - .006, (zb + zt) / 2), 'teal', 0, grain='z', bake='V')
    box('pedFloor', (pw - .036, dep - .012, .018), (px, py, zb + .009), 'teal', .001, bake='V')
    box('plinth', (pw - .05, dep - .06, zb), (px, py + .012, zb / 2), 'absDark', .002, 1)
    rails = [zt - .010, zt - .010 - .158, zt - .010 - .158 - .206]
    for z in rails:
        box('pedRail', (pw - .036, .045, .016), (px, fy + .0235, z), 'teal', .0014, 1)
    spans = [(rails[1] + .008, rails[0] - .008), (rails[2] + .008, rails[1] - .008), (zb + .018, rails[2] - .008)]
    fw, g = pw - .036 - .006, .003
    for i, (a, b) in enumerate(spans):
        o = dict(bake='V', live='mvDeskDrawer') if i == 0 else {}
        z, h = (a + b) / 2, b - a - 2 * g
        yo = fy - .0014 - i * .0007
        # Front with a shallow sunk panel
        R = [(yo + .018, fw, h, .001), (yo + .0022, fw, h, .001), (yo + .0006, fw - .0016, h - .0016, .0012), (yo, fw - .0044, h - .0044, .002), (yo, fw - .042, h - .042, .002), (yo + .0030, fw - .049, h - .049, .002), (yo + .0030, fw - .30, h * .25, .001)]
        q = make('drawer', skin(along_y(R, 3, 6)), 'teal', (px + (.0006, -.0008, .0004)[i], 0, z), rot=(0, (.0012, -.0015, .0008)[i], 0), smooth=30, **o)
        if i:
            box('drawerGap', (fw + .004, .004, b - a - .001), (px, fy + .030, z), 'black', 0, 1, bake='V')
        o = dict(bake='V', **({'live': 'mvDeskDrawer'} if i == 0 else {}))
        # Pressed brass cup pull with two screws, and a card in a holder
        N = 14
        cup = lambda r, y, dz: [Vector((r * 1.0 * math.cos(math.pi * j / N), y, r * .52 * math.sin(math.pi * j / N) + dz)) for j in range(N + 1)]
        bm = bmesh.new(); prof = [(.0330, yo + .0030, 0), (.0325, yo + .0012, 0), (.0285, yo - .0004, -.0004), (.0275, yo - .0100, -.0008), (.0240, yo - .0190, -.0016), (.0160, yo - .0235, -.0026), (.0050, yo - .0245, -.0034)]
        g_ = [[bm.verts.new(p) for p in cup(*q_)] for q_ in prof]
        for A, B in zip(g_, g_[1:]):
            for j in range(N):
                bm.faces.new((A[j], A[j + 1], B[j + 1], B[j]))
        bm.normal_update()
        so = make('cupPull', bm, 'brass', (px, 0, z - .012), smooth=60, **o)
        sm = so.modifiers.new('s', 'SOLIDIFY'); sm.thickness = .0011; sm.offset = 0; apply(so); paint(so.data, None); normals(so.data, 60)
        H = Matrix.Translation((px, yo + .0028, z + .034)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
        label('drawerCard', .046, .0184, D3[('bits', 'paperTag', 'cablesTag')[i]], H @ Matrix.Translation((.0006, 0, .0004)), **{a_: b_ for a_, b_ in o.items() if a_ != 'bake'})
        for sx_, sz_, ox, oz in ((.054, .0036, 0, .0106), (.054, .0036, 0, -.0106), (.0036, .0212, .0252, 0), (.0036, .0212, -.0252, 0)):
            make('cardFrame', cube(sx_, sz_, .0016, .0005, 1, (ox, oz, .0008)), 'brass', parent=H, **o)
    lib.pivot('mvDeskDrawer', (px, fy, sum(spans[0]) / 2))
    # Inside of the top drawer: dovetailed oak box, worn bottom, and what ends up in a top drawer
    k = dict(bake='V', live='mvDeskDrawer'); a, b = spans[0]
    dz, dh, dl, dw = a + .010, .100, .440, pw - .036 - .022
    yf = fy + .016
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
    solid('deskLegs', x0 + .03, x0 + .12, y0 + .03, y1, 0, .65)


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
    """Spindle-back chair pulled out from the desk: turned legs, a scooped seat, a bent hoop and a tied cushion."""
    from shapes import turned, dome, tone, mix, skin
    M = Matrix.Translation((-.70, .93, 0)) @ Matrix.Rotation(math.radians(148), 4, 'Z')
    s = .455
    # Seat: thick, rounded under, scooped on top, higher at the front middle
    scoop = lambda x, y: -.012 * max(0, 1 - ((x / .17) ** 2 + ((y - .02) / .15) ** 2)) ** .7 + .003 * max(0, -y / .21) * (1 - min(1, abs(x) / .06))
    ring = lambda k, g, z, top=0: [Vector((p[0] * k, p[1] * k, z + (scoop(p[0] * k, p[1] * k) if top else 0))) for p in rrect(.448 - 2 * g, .428 - 2 * g, .10, 8)]
    bm = dome([ring(1, .034, s - .034), ring(1, .014, s - .031), ring(1, .002, s - .020), ring(1, 0, s - .012), ring(1, .0015, s - .005), ring(1, .006, s - .0008, 1), ring(1, .012, s, 1), ring(.82, .010, s, 1), ring(.64, .010, s, 1), ring(.44, .008, s, 1), ring(.22, .004, s, 1)], (0, 0, s + scoop(0, 0)))
    o = make('seat', bm, 'walnut', parent=M, smooth=60, bake='V', grain='y')
    # Varnish has gone from the front edge
    tone(o, lambda c, n: (1, 1, 1) if c.z < s - .03 else mix((.86, .86, .86), (1, 1, 1), max(0, min(1, (-c.y - .12) / .08))))
    bead = lambda t, r, d, w=.010: [(t - w, r), (t - w * .7, r + d * .7), (t, r + d), (t + w * .7, r + d * .7), (t + w, r)]
    leg = [(0, .0125), (.10, .0135)] + bead(.17, .0125, .0055) + [(.215, .0110), (.26, .0145), (.36, .0185), (.46, .0190), (.54, .0165)] + bead(.60, .0150, .0050) + [(.66, .0150), (.78, .0130), (.90, .0108), (.965, .0098), (.985, .0106), (1, .0098)]
    feet = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = Vector((sx * .155, sy * .145, s - .024)); b = Vector((sx * .215, sy * .205, .003)); feet[sx, sy] = (a, b)
            turned('leg', a, b, leg, 'walnut', 12, parent=M)
            turned('glide', b + Vector((0, 0, .002)), b - Vector((0, 0, .003)), [(0, .0085), (1, .0080)], 'steel', 10, parent=M)
    at = lambda k, t: feet[k][0].lerp(feet[k][1], t)
    bar = [(0, .0070), (.06, .0074), (.28, .0100), (.42, .0112), (.455, .0112), (.47, .0132), (.5, .0140), (.53, .0132), (.545, .0112), (.58, .0112), (.72, .0100), (.94, .0074), (1, .0070)]
    for sx in (-1, 1):
        turned('stretch', at((sx, -1), .60), at((sx, 1), .60), bar, 'walnut', 10, parent=M)
    turned('stretchX', (at((-1, -1), .60) + at((-1, 1), .60)) / 2, (at((1, -1), .60) + at((1, 1), .60)) / 2, bar, 'walnut', 10, parent=M)
    # Hoop, let into the seat behind the outer spindles
    rail_ = curve([(-.196, .150, s - .012), (-.207, .162, s + .12), (-.206, .172, s + .27), (-.160, .222, s + .372), (0, .258, s + .402), (.160, .222, s + .372), (.206, .172, s + .27), (.207, .162, s + .12), (.196, .150, s - .012)], 44)
    tube('hoop', rail_, lambda t: .0122 + .0020 * math.sin(math.pi * t), 'walnut', 10, parent=M, bake='V')
    spin = [(0, .0052), (.03, .0058), (.22, .0080), (.285, .0088), (.295, .0106), (.31, .0112), (.325, .0106), (.335, .0088), (.42, .0078), (.70, .0062), (1, .0048)]
    for i in range(7):
        u = i / 6 * 2 - 1
        a = Vector((u * .140, .166 - .010 * u * u, s - .010)); q = min(rail_, key=lambda p: abs(p.x - u * .163) + (p.z < s + .3) * 9)
        turned('spindle', a, q, spin, 'walnut', 8, parent=M)
        if abs(u) < .9:       # the tenon end shows on top of the hoop
            lathe('tenon', [(0, .0010), (.0038, .0006), (.0042, 0)], 'oak', q + Vector((0, .004, .0126)), 8, (-.35, 0, 0), parent=M, bake='V')
    # Cushion: two puffed faces, piped seam, four buttons, tied to the back
    C = M @ Matrix.Translation((.004, -.006, s - .002)) @ Matrix.Rotation(.05, 4, 'Z')
    ex = lambda u, w: max(0, 1 - abs(u) ** 3.4) ** .55 * max(0, 1 - abs(w) ** 3.4) ** .55
    bt = [(a_, b_) for a_ in (-.075, .075) for b_ in (-.070, .070)]
    def face(sgn, nx, ny):
        bm = grid(.394, .374, nx, ny)
        for v in bm.verts:
            u, w = v.co.x / .197, v.co.y / .187; e = ex(u, w)
            t = sum(math.exp(-((v.co.x - a_) ** 2 + (v.co.y - b_) ** 2) / .030 ** 2) for a_, b_ in bt)
            pucker = .0022 * math.sin(math.atan2(w, u) * 34) * (1 - e) * (abs(u) > .5 or abs(w) > .5) + .0016 * math.sin(v.co.x * 90 + v.co.y * 40) * math.sin(v.co.y * 70) * e
            sq = 1 - .12 * max(0, abs(u) + abs(w) - 1.25)      # corners pull in
            sag = 1 - .30 * math.exp(-(v.co.x ** 2 + (v.co.y - .01) ** 2) / .010)
            v.co.z = .016 + (sgn * (.030 * e * (1 - .62 * min(1, t)) * sag + pucker) if sgn > 0 else -.014 * e)
            v.co.x *= sq; v.co.y *= sq
        if sgn < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update(); return bm
    o = make('seatPad', face(1, 30, 28), 'cloth', parent=C, uv=None, recalc=False, bake='V', tint='#2f7d80', smooth=80)
    A, B = lin('#2f7d80'), lin('#5f9c97')
    tone(o, lambda c, n: mix(A, B, .75 * math.exp(-(c.x ** 2 + c.y ** 2) / .014)))      # sat pale in the middle
    make('seatPadB', face(-1, 12, 12), 'cloth', parent=C, uv=None, recalc=False, bake='V', tint='#2f7d80', smooth=80)
    rim, full = rrect(.394, .374, .012, 2), []
    for a_, b_ in zip(rim, rim[1:] + rim[:1]):
        m_ = max(1, round(math.dist(a_, b_) / .035))
        for i in range(m_):
            x, y = a_[0] + (b_[0] - a_[0]) * i / m_, a_[1] + (b_[1] - a_[1]) * i / m_
            sq = 1 - .12 * max(0, abs(x) / .197 + abs(y) / .187 - 1.25); full.append(Vector((x * sq, y * sq, .016)))
    tube('piping', full + full[:1], .0042, 'cloth', 6, parent=C, bake='V', tint='#d99a3a', caps=False)
    for a_, b_ in bt:
        lathe('tuft', [(0, .0036), (.006, .0030), (.0088, .0008), (.0092, -.002)], 'cloth', (a_, b_, .0275), 12, parent=C, bake='V', tint='#d99a3a')
    for sx in (-1, 1):
        c0 = Vector((sx * .178, .172, .016)); post = Vector((sx * .204, .160, .034))
        k = dict(parent=C, bake='V', tint='#d99a3a', smooth=80)
        tube('tie', curve([c0, c0 + Vector((sx * .020, .010, .012)), post + Vector((sx * .014, .004, .004)), post + Vector((sx * .006, -.016, .004)), post + Vector((-sx * .012, -.012, .002))], 12), .0024, 'cloth', 5, **k)
        kn = post + Vector((-sx * .002, -.018, .002))
        for a_ in (-1, 1):
            tube('bow', curve([kn, kn + Vector((a_ * .020, -.010, .012)), kn + Vector((a_ * .034, -.008, .002)), kn + Vector((a_ * .022, -.004, -.008)), kn], 12), .0022, 'cloth', 5, **k)
            tube('bowEnd', curve([kn, kn + Vector((a_ * .010, -.012, -.010)), kn + Vector((a_ * .016, -.014, -.034 - .008 * a_ * sx))], 8), .0022, 'cloth', 5, **k)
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
    # The model comes with a clamp, which has nothing to grip here. Its post stands in a weighted base instead
    for o in lamp:
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < DESK + .0535], context='VERTS')
        bm.to_mesh(o.data); bm.free(); normals(o.data, 50)
    c = Vector((-2.0265, 1.9215, DESK))
    lathe('lampBase', [(0, .0012), (.0730, .0012), (.0760, .0022), (.0778, .0060), (.0770, .0110), (.0735, .0142), (.0600, .0168), (.0300, .0192), (.0190, .0212), (.0160, .0260), (.0152, .0320), (.0152, .0500), (.0162, .0510), (.0162, .0560), (.0145, .0572), (0, .0572)], 'gloss', c, 48, bake='V', tint='#e0531f', smooth=45)
    lathe('lampFelt', [(0, .0012), (.0715, .0012), (.0715, 0), (0, 0)], 'black', c, 24, bake='V')
    lathe('lampScrew', [(0, .0110), (.0052, .0106), (.0060, .0090), (.0060, .0020), (.0040, 0)], 'steel', c + Vector((.0145, -.004, .041)), 14, (math.pi / 2, 0, 1.2), bake='V')
    tube('lampLead', curve([c + Vector((-.060, .045, .008)), c + Vector((-.085, .065, .0026)), c + Vector((-.060, .110, .0026)), c + Vector((-.020, .146, .0030)), c + Vector((-.015, .162, -.012)), c + Vector((-.015, .163, -.200))], 24), .0022, 'black', 6, bake='V')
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
    import desk_extra; desk_extra.build(solid)
    if ext:
        assets()
    # Books and objects on the wall shelf, right of the encyclopedias
    r = random.Random(17)
    z = 1.6742
    M = Matrix.Translation((-1.30, D / 2 - .098, z))
    x = 0
    for q in range(7):
        t = r.uniform(.018, .036); h = r.uniform(.17, .235)
        m = M @ Matrix.Translation((x + t / 2, (0, .004, -.003, .002, 0, .006, -.002)[q], 0))
        if q == 3:
            # This one comes off the shelf
            book(t, h, .15, 0, m, 'V', live='mvBookOut'); lib.pivot('mvBookOut', m @ Vector((0, -.075, 0)))
        else:
            if q == 6:        # the last one leans on its neighbour
                a = .13; x += min(last, h * math.cos(a)) * math.tan(a)
                m = M @ Matrix.Translation((x + t / 2, 0, t / 2 * math.sin(a))) @ Matrix.Rotation(-a, 4, 'Y')
            book(t, h, .15, [2, 5, 7, 0, 10, 1, 6][q], m)
        x += t + .0012; last = h
    zz = stack(-.985 - .02, D / 2 - .10, z, 2, 12, .05, w=.13, h=.17)
    speedcube(-1.0, D / 2 - .105, zz + .0287, .057, .35, [1] * 0 + [i // 9 for i in range(54)], 'cubeSolved')
    solid('wall', 0, 0, 0, 0, 0, 0)
    solids.pop()
    shell()
    pose_blinds(0)
    return solids
