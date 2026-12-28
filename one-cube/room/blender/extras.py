"""The far half of the room: the reading corner by the window, the door side, and the right wall.

Things that move or change at run time carry live='mv...' (moved as one piece) or bake='N' (drawn live).
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler
from lib import *
import lib

W, D, H = 5.0, 4.2, 2.65
FRONT = -D / 2


def cube_n(n, M, s, seed, solved=False, bake='V', turn=0, fine=True, **k):
    """An n by n puzzle of rounded pieces with coloured caps. turn leaves the top layer part way round."""
    from room import CUBEC
    r = random.Random(seed); c = s / n; h = (n - 1) / 2; dark = bmesh.new()
    spin = lambda i: Matrix.Rotation(turn if i == n - 1 else 0, 4, 'Z')
    for i in range(n):
        for j in range(n):
            for l_ in range(n):
                if 0 < i < n - 1 and 0 < j < n - 1 and 0 < l_ < n - 1: continue
                p = Vector(((i - h) * c, (j - h) * c, (l_ - h) * c)); q = cube(c * .982, c * .982, c * .982, c * (.13 if fine else .10), 1, off=p)
                # Drop what only its neighbours see
                at = (i, j, l_); out = lambda f: any((f.normal[a] > .3 and (at[a] == n - 1 or turn and a == 2 and l_ == n - 2)) or (f.normal[a] < -.3 and (at[a] == 0 or turn and a == 2 and l_ == n - 1)) for a in range(3))
                hid = [f for f in q.faces if not out(f)]
                bmesh.ops.delete(q, geom=hid, context='FACES'); q.transform(spin(l_))
                me = bpy.data.meshes.new('t'); q.to_mesh(me); q.free(); dark.from_mesh(me); bpy.data.meshes.remove(me)
    dark.normal_update(); make('cubeBody', dark, 'absDark', bake=bake, parent=M, recalc=False, smooth=60, **k)
    ax = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), ((0, 0, -1), (0, 1, 0), (1, 0, 0))]
    by = {}
    for f, (a, u, v) in enumerate(ax):
        if f == 5 and not fine: continue
        a, u, v = Vector(a), Vector(u), Vector(v)
        for i in range(n):
            for j in range(n):
                bm = by.setdefault(f if solved else r.randrange(6), bmesh.new()); o = a * (s / 2) + u * ((i + .5) * c - s / 2) + v * ((j + .5) * c - s / 2)
                l_ = n - 1 if f == 1 else 0 if f == 5 else j; R = spin(l_); ring = lambda w, e: [bm.verts.new(R @ (o + u * q[0] + v * q[1] + a * e)) for q in rrect(c * w, c * w, c * .15, 2 if n < 4 else 1)]
                if fine:
                    A, B = ring(.88, -.0002), ring(.80, .0007); bm.faces.new(B)
                    for q in range(len(A)): bm.faces.new((A[q], A[(q + 1) % len(A)], B[(q + 1) % len(A)], B[q]))
                else: bm.faces.new(ring(.87, .0005))
    for q, bm in by.items():
        bm.normal_update(); make('cubeTiles', bm, 'gloss', bake=bake, parent=M, tint=CUBEC[q], recalc=False, smooth=60, **k)


def frame(name, k, loc, rz, w, h, mat='oak', prn='print2', mount=0.0):
    """A picture frame: a stepped moulding with mitred corners, the print set back behind its lip."""
    from room import P
    M = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(math.radians(random.Random(k).uniform(-.55, .55)), 4, 'Y')
    prof = [(-.004, -.005), (-.004, -.0175), (.001, -.0205), (.012, -.0225), (.0185, -.0205), (.0195, -.017), (.0195, 0)]   # out from the picture's edge, depth
    for rot, a, b in ((0, w, h), (math.pi / 2, h, w), (math.pi, w, h), (-math.pi / 2, h, w)):
        bm = bmesh.new(); n = max(2, round(a / .09)); g = []
        for i in range(n + 1):
            u = 2 * i / n - 1; g.append([bm.verts.new((u * (a / 2 + q[0]), q[1], b / 2 + q[0])) for q in prof])
        for i in range(n):
            for j in range(len(prof) - 1): bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
        bm.normal_update(); make('pf', bm, mat, parent=M @ Matrix.Rotation(rot, 4, 'Y'), bake='V', smooth=30)
    panel(name, w, h, prn, (0, -.006, 0), uv=P[k], parent=M)


def reading_corner(solid):
    import bed_extra as q
    q.lamp(solid); q.side_table(solid); q.basket(solid); q.floor_cushion(solid)


def garment(solid):
    """Hook rail beside the door. What hangs on it is in far_extra.py."""
    y, z = FRONT, 1.70
    from far_extra import block, screw
    block('hookRail', (.70, .018, .088), (-.5925, y + .010, z), 'walnut', .05, .0045, 2, bake='A', tint='#d6bba6')
    for x in (-.895, -.7675, -.4375, -.29):
        screw(Matrix.Translation((x, y + .0193, z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'), .0042, 'absDark')
    for i, x in enumerate((-.850, -.668, -.512, -.355)):
        M = Matrix.Translation((x, y + .019, z - .004)) @ Matrix.Rotation(-math.pi / 2 + .17, 4, 'X')
        lathe('peg', [(.0150, 0), (.0150, .003), (.0118, .0055), (.0085, .010), (.0074, .022), (.0074, .040), (.0084, .052), (.0112, .060), (.0126, .0655), (.0120, .0710), (.0085, .0745), (0, .0755)], 'absDark', (0, 0, 0), 20, parent=M, bake='V', tint='#ffffff')


def arcade(solid):
    """Upright cabinet running a small game. The screen and marquee are drawn live."""
    from room import P
    from far_extra import block, screw, chip, ribbon, Quads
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
        tube('tmold', [Vector((s * (w / 2 - .009), p[0], p[1])) for p in pr[1:]], .0098, 'gloss', 8, parent=M, bake='V', tint='#17171a', smooth=60)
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
    d_pan = (Vector((0, .590, .985)) - Vector((0, .725, .930))).length - .004
    pivot('mvStick', R @ Vector((.13, 0, 0)))
    lathe('stickPlate', [(0, .0030), (.030, .0030), (.0335, .0024), (.0345, .0008), (.0345, 0)], 'steel', (.13, 0, 0), 36, parent=R, bake='V')
    lathe('stickBoot', [(.0050, .0125), (.0085, .0105), (.0105, .0070), (.0150, .0055), (.0165, .0030)], 'black', (.13, 0, 0), 20, parent=R, bake='V', live='mvStick')
    tube('stickRod', [(.13, 0, 0), (.13, 0, .055)], .0045, 'steel', 10, parent=R, bake='V', live='mvStick')
    lathe('stickBall', [(0, .034), (.010, .032), (.0165, .024), (.0175, .016), (.0145, .006), (.006, 0), (0, 0)], 'gloss', (.13, 0, .050), 24, parent=R, bake='V', tint='#d2561e', live='mvStick')
    for x, y_, c in ((-.05, 0, '#d2561e'), (-.11, 0, '#efe4cd'), (-.17, 0, '#d2561e')):
        lathe('btnRim', [(.0128, .0034), (.0142, .0052), (.0165, .0050), (.0186, .0026), (.0190, 0)], 'gloss', (x, y_, 0), 26, parent=R, bake='V', tint=c, smooth=60)
        lathe('btn', [(0, .0068), (.0060, .0072), (.0108, .0084), (.0122, .0078), (.0126, .0060), (.0126, .0030)], 'gloss', (x, y_, 0), 24, parent=R, bake='V', tint=c, smooth=60)
    # The printed overlay, worn through to black under the palms, with its fixing bolts
    q = Quads(); q.sheet((-iw / 2, -d_pan / 2, .0004), (iw, 0, 0), (0, d_pan, 0), P['cpanel'], 24, 7); q.done('cpanel', 'print2', parent=R, smooth=40)
    for sx in (-1, 1):
        for sy in (-1, 1): screw(R @ Matrix.Translation((sx * (iw / 2 - .016), sy * (d_pan / 2 - .014), .0004)), .0052, 'absDark')
    # Front is towards the room: a frame that turns a face to it
    F = lambda x, z, y=.6452: M @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
    # Kick plate, scuffed by years of shoes
    q = Quads(); q.sheet((iw / 2 - .002, .6457, .022), (-iw + .004, 0, 0), (0, 0, .216), P['kick'], 16, 7); q.done('kick', 'print2', parent=M, smooth=20)
    block('kickBar', (iw - .004, .0016, .020), (0, .6462, .247), 'steel', .05, .0006, parent=M, tint='#8f8d88')
    for i in range(7): screw(F(-.255 + i * .085, .247, .6470), .0030)
    # Coin door: a pressed steel frame, two slots with lit return buttons, a lock, and the cup below
    block('coinFrame', (.236, .006, .306), (0, .6480, .420), 'absGrey', .035, .0025, 2, parent=M, tint='#4a4844')
    block('coinDoor', (.206, .006, .276), (0, .6530, .420), 'absGrey', .030, .0028, 2, parent=M, tint='#6b675f')
    for sx in (-1, 1):
        for z_ in (.284, .556): screw(F(sx * .1105, z_, .6512), .0036)
        tube('coinHinge', [(-.1050, .6545, .420 + sx * .085 - .022), (-.1050, .6545, .420 + sx * .085 + .022)], .0042, 'steel', 8, parent=M, bake='V')
        c = sx * .047
        block('coinPlate', (.062, .004, .112), (c, .6572, .470), 'steel', .03, .0014, parent=M)
        block('coinBtnRim', (.040, .006, .046), (c, .6595, .448), 'absDark', .03, .0018, parent=M); block('coinBtn', (.031, .008, .037), (c, .6612, .448), 'gloss', .02, .0024, 2, parent=M, tint='#c22f1b')
        panel('coinTxt', .040, .0125, 'print2', (c, .6596, .5155), (0, 0, math.pi), uv=P['coinPlate'], parent=M, bake='V')
        block('coinLip', (.012, .005, .034), (c, .6600, .4905), 'steel', .02, .0012, parent=M); box('coinGap', (.0030, .0008, .026), (c, .6627, .4905), 'black', 0, 1, parent=M, bake='V')
    for r_, h_, mt in ((.0125, .0032, 'steel'), (.0085, .0052, 'brass')): lathe('coinLock', [(0, h_), (r_ * .86, h_), (r_, h_ - .001), (r_, 0)], mt, (0, 0, 0), 20, parent=F(.080, .385, .6558), bake='V')
    box('coinKey', (.0016, .0010, .0085), (.080, .6614, .385), 'black', 0, 1, (0, .5, 0), parent=M, bake='V')
    block('cupRim', (.084, .006, .052), (-.030, .6578, .330), 'steel', .03, .0016, parent=M); block('cupHole', (.070, .0010, .038), (-.030, .6612, .329), 'black', .03, 0, parent=M); block('cupFlap', (.068, .0022, .034), (-.030, .6602, .3315), 'absDark', .03, .0006, rot=(.16, 0, 0), parent=M)
    R = M @ Matrix.Translation((0, .6466, .70)) @ Matrix.Rotation(math.pi, 4, 'Z')
    panel('howto', .15, .10, 'print2', (0, 0, 0), uv=P['howto'], nx=4, ny=3, parent=R, bake='V')
    for sx in (-1, 1): block('howtoRail', (.154, .003, .005), (0, .6475, .70 + sx * .0525), 'steel', .04, .0008, parent=M)
    # Speaker: a field of drilled holes over a dark cloth, either side of a badge
    a, b = Vector((0, .45, 1.368)), Vector((0, .555, 1.432)); d = (b - a).normalized(); dn = Vector((0, d.z, -d.y))
    Sp = axes(X, X.cross(dn) * -1, dn, a.lerp(b, .5) + dn * .0003)
    hol = bmesh.new()
    for s in (-1, 1):
        for i in range(9):
            for j in range(5):
                x, y_ = s * .115 + (i - 4) * .0125 + (.00625 if j % 2 else 0), (j - 2) * .0110
                if ((x - s * .115 - .003) / .060) ** 2 + (y_ / .027) ** 2 < 1: hol.faces.new([hol.verts.new((x + .0037 * math.cos(t), y_ + .0037 * math.sin(t), 0)) for t in [2 * math.pi * k / 9 for k in range(9)]])
    hol.normal_update(); make('arcHoles', hol, 'black', parent=Sp, recalc=False, bake='V')
    for x in (-.255, -.03, .03, .255): screw(Sp @ Matrix.Translation((x, 0, .0002)), .0036)
    # Glass over the tube: its polished edge and the clips that hold it
    a, b = Vector((0, .585, .990)), Vector((0, .440, 1.362)); d = (b - a).normalized(); nrm = Vector((0, d.z, -d.y)); G = axes(X, d.cross(X), d, a.lerp(b, .5) + nrm * .0010)
    for s in (-1, 1):
        block('glassEdge', (.0022, .0046, .374), (s * .2755, -.0024, 0), 'gloss', .04, .0006, parent=G, tint='#4a4c4c'); block('glassTop', (.553, .0046, .0022), (0, -.0024, s * .1860), 'gloss', .05, .0006, parent=G, tint='#4a4c4c')
        for z_ in (-.12, .12):
            block('glassClip', (.016, .0030, .024), (s * .2715, -.0062, z_), 'steel', .02, .0008, parent=G); screw(G @ Matrix.Translation((s * .2735, -.0078, z_)) @ Matrix.Rotation(math.pi / 2, 4, 'X'), .0030)
    # Carriage bolts through the sides, knocks in the edge trim, feet
    for s in (-1, 1):
        for y_, z_ in ((.10, .20), (.52, .20), (.10, .74), (.56, .74), (.10, 1.50), (.44, 1.52)):
            lathe('sideBolt', [(0, .0036), (.0040, .0030), (.0072, .0012), (.0080, 0)], 'steel', (0, 0, 0), 14, parent=M @ Matrix.Translation((s * (w / 2 + .0001), y_, z_)) @ Matrix.Rotation(s * math.pi / 2, 4, 'Y'), bake='V')
    # Power: out of the back, and through a hole in the side of the unit next to it
    tube('arcCord', curve([(w / 2 - .06, .012, .105), (w / 2 + .012, .010, .070), (w / 2 + .026, .034, .030), (w / 2 + .040, .060, .050), (w / 2 + .053, .075, .070)], 20), .0036, 'gloss', 8, parent=M, bake='V', tint='#17171a', smooth=80)
    solid('arcade', x0 - w / 2, x0 + w / 2, FRONT, FRONT + .70, 0, 1.645)
    solid('arcadePanel', x0 - w / 2, x0 + w / 2, FRONT, FRONT + .77, .78, 1.0)


def door_side(solid):
    # Light switch by the door
    x, z, y = -.925, 1.14, FRONT
    box('swPlate', (.078, .007, .118), (x, y + .0045, z), 'absDark', .003, 3)
    box('swRocker', (.030, .008, .056), (x, y + .0095, z), 'absDark', .003, 3, bake='V', live='mvSwitch', tint='#ffffff')
    pivot('mvSwitch', (x, y + .0095, z))
    for s in (-1, 1):
        lathe('swScrew', [(0, .0012), (.0028, .001), (.003, 0)], 'black', (x, y + .008, z + s * .044), 12, (-math.pi / 2, 0, 0), bake='V')
    # Socket: three round holes and a rocker
    M = Matrix.Translation((W / 2, -1.02, .27)) @ Matrix.Rotation(math.pi / 2, 4, 'Z') @ Matrix.Translation((0, -.009, 0))
    box('socket', (.078, .007, .118), (0, .0125, 0), 'absDark', .003, 3, parent=M)
    F = M @ Matrix.Translation((0, .0162, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
    lathe('sockRing', [(.0225, 0), (.0225, .0008), (.0215, .0008), (.0210, -.0002)], 'absDark', (0, .020, 0), 28, parent=F, bake='V', tint='#ffffff')
    for hx, hy, hr in ((0, .008, .0036), (-.0095, .025, .0028), (.0095, .025, .0028)): lathe('sockHole', [(0, .0004), (hr, .0004)], 'black', (hx, hy, 0), 12, parent=F, bake='V')
    box('sockRocker', (.016, .024, .0040), (0, -.036, .0012), 'absDark', .0012, 1, (.10, 0, 0), parent=F, bake='V')
    for s in (-1, 1): lathe('sockScrew', [(0, .0010), (.0026, .0008), (.0030, 0)], 'steel', (s * .0315, 0, 0), 10, parent=F, bake='V')
    # Door mat
    M = Matrix.Translation((-1.49, y + .36, 0)) @ Matrix.Rotation(.03, 4, 'Z')
    box('mat', (.66, .40, .012), (0, 0, .006), 'rug', .005, 2, parent=M, tint='#6f5a45')
    for s in (-1, 1):
        box('matBand', (.66, .030, .0126), (0, s * .15, .0064), 'rug', .004, 1, parent=M, tint='#2b2a2b')
    # Camera on a tripod, pointed at the desk
    c = Vector((2.15, -.44, 0)); hd = 1.27
    from far_extra import camera, tripod
    # Aim it across the room at the desk
    to = Vector((-1.33, 1.70, 1.0)) - (c + Vector((0, 0, hd)))
    C = Matrix.Translation(c + Vector((0, 0, hd))) @ Matrix.Rotation(math.atan2(to.y, to.x) + math.pi / 2, 4, 'Z') @ Matrix.Rotation(-.06, 4, 'X')
    camera(C); tripod(c, C)
    solid('tripod', c.x - .20, c.x + .20, c.y - .20, c.y + .20, 0, 1.40)


def build(solid):
    reading_corner(solid); garment(solid); arcade(solid); door_side(solid)
