"""The hero of the desk: a slightly yellowed desktop computer of the late 1980s.

The case stands in its own space `M`: x right, -y towards the chair, z up from the desk top. The monitor has another, `T`,
tilted back a touch, whose front face is at y = f. The page draws the screen, the light, the cat and the name plate, so
those keep their tags, places and sizes.
"""
import bpy, bmesh, math, json
from mathutils import Vector, Matrix, noise
from lib import *
import lib
from shapes import *

Q = json.load(open(TEX + '/printsDesk.json'))
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
f = -.185                      # front of the monitor, in its own space


def carved(name, bm, cuts, mat, M, seed=0, amount=1.0, bake='B', axis=(0, 1, 0), at=(0, 0, 0), depth=.01, tint=None, hide=None, grid=0, **k):
    """hide(centre, normal) picks faces nobody can see, which would only waste light map."""
    body, inner = carve(bm, cuts)
    if hide:
        bmesh.ops.delete(body, geom=[q for q in body.faces if hide(q.calc_center_median(), q.normal)], context='FACES')
    if grid:        # small enough to hold its light per corner: slivers of a big face with holes would smear it
        for ax in (0, 2):
            lo, hi = min(v.co[ax] for v in body.verts), max(v.co[ax] for v in body.verts); m = max(1, round((hi - lo) / grid)); n = Vector((ax == 0, 0, ax == 2))
            for i in range(1, m):
                bmesh.ops.bisect_plane(body, geom=body.verts[:] + body.edges[:] + body.faces[:], plane_co=n * (lo + (hi - lo) * i / m), plane_no=n, dist=1e-5)
        body.normal_update()
    o = make(name, body, mat, parent=M, bake=bake, recalc=False, **k)
    if tint is None:
        tone(o, aged(seed, amount=amount))
    else:
        tone(o, lambda c, n: lin(tint))
    i = make(name + 'In', inner, mat, parent=M, bake='V', smooth=20, recalc=False)
    tone(i, axis if callable(axis) else pit(axis, at, depth))
    return o


def case(M):
    # Lower tray, a dark body that shows only in the seams, the cover, then the front moulding
    o = make('caseTray', skin(along_y([(y, .372, .0125, .003, .01825) for y in (-.1865, -.09, 0, .1, .196)], 3, 2)), 'abs', parent=M, bake='V'); tone(o, aged(1, '#f3e8d2', '#e6d6b2'))
    make('caseDark', cube(.366, .378, .088, 0, off=(0, .002, .064)), 'black', parent=M, bake='V')
    secs = [(y, .376, .0865, .0045, .0690) for y in (-.1850, -.11, -.03, .05, .13, .195)]
    cuts = []
    for s in (-1, 1):
        for i in range(12):
            cuts.append(side(s, s * .188, .060 + i * .0092, .066, .0040, .044, 0, .008, .0007))
    # Badge, vents, drive bays and the lights on the front
    zc = .062
    carved('case', skin(along_y(secs, 4, 8)), cuts, 'abs', M, 2, axis=lambda c, n: mix(lin('#a4967b'), (.004, .004, .005), max(0, min(1, (.188 - abs(c.x)) / .008)) ** .45), hide=lambda c, n: abs(n.y) > .9, smooth=30)
    b = [(-.1838, .371, .0975, .006, zc), (-.1846, .3755, .1010, .007, zc), (-.2030, .3765, .1012, .0075, zc), (-.2056, .3740, .0988, .007, zc), (-.2070, .3690, .0938, .006, zc)]
    fy = -.2070
    cuts = [front(-.094 + s * .0405, fy, .0305 + i * .0068, .0755, .0031, 0, .007, .0006) for s in (-1, 1) for i in range(8)]
    bay = [(.1010, .0838), (.1010, .0410)]
    cuts += [front(x, fy, z, .1490, .0408, .0016, .014, .0009) for x, z in bay]
    cuts += [front(-.1450, fy, .0975, .0610, .0156, .0012, .0012, .0005), front(-.0560, fy, .0975, .0052, .0052, .0024, .003, .0004, 3), front(-.0400, fy, .0975, .0052, .0052, .0024, .003, .0004, 3)]
    cuts += [slab((.170, .0016, .0009), (-.094, fy, .0868))]
    carved('caseFace', skin(along_y(b, 5, 10)), cuts, 'absLight', M, 3, at=(0, fy, 0), depth=.0075, hide=lambda c, n: n.y > .5, smooth=30)
    for x, c in ((-.0560, '#7ee08a'), (-.0400, '#d98a2b')):
        lathe('caseLed', [(0, .0026), (.0014, .0022), (.0022, .0008), (.0023, 0)], 'gloss', (x, fy + .0024, .0975), 12, (math.pi / 2, 0, 0), parent=M, bake='V', tint=c)
    P1 = M @ Matrix.Translation((-.1450, fy + .0004, .0975)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    label('caseBadge', .0596, .0149, Q['badge'], P1)
    # Upper drive: a small-disk drive in a wide adapter. The disk is half in
    x, z = bay[0]; dy = fy - .0014
    face = skin(along_y([(dy + .118, .1462, .0378, .0012, z, x), (dy + .0012, .1462, .0378, .0012, z, x), (dy, .1440, .0356, .0010, z, x)], 2))
    sx, sz = x - .004, z + .0050
    carved('driveA', face, [front(sx, dy, sz, .0956, .0052, 0, .108, .0008), front(sx, dy, sz - .0010, .0300, .0118, .0035, .0038, .0014, 3), front(sx + .0330, dy, sz - .0135, .0195, .0082, .001, .006, .0006), front(sx - .0370, dy, sz - .0135, .0066, .0030, 0, .002, .0003)],
           'abs', M, 5, .5, 'V', grid=.012, at=(0, dy, 0), depth=.012, hide=lambda c, n: c.y > dy + .004, smooth=30)
    make('driveButton', cube(.0176, .0080, .0064, .0010, 2, (sx + .0330, dy + .0020, sz - .0135)), 'absGrey', parent=M, bake='V', tint='#e8e0d0')
    make('driveLed', cube(.0058, .0020, .0024, .0005, 1, (sx - .0370, dy + .0012, sz - .0135)), 'gloss', parent=M, bake='V', tint='#c8872c')
    disk(M @ Matrix.Translation((sx, dy + .0020, sz)), '#e0a33a', 'disk0', live='mvDisk')
    lib.pivot('mvDisk', M @ Vector((sx, dy + .0020, sz)))
    lib.diskIn = M.to_3x3() @ Y
    # Lower drive: wide, black, with a lever across the slot
    x, z = bay[1]
    face = skin(along_y([(dy + .030, .1462, .0378, .0012, z, x), (dy + .0012, .1462, .0378, .0012, z, x), (dy, .1440, .0356, .0010, z, x)], 2))
    carved('driveB', face, [front(x, dy, z + .0030, .1340, .0040, 0, .020, .0012), front(x, dy, z + .0030, .0330, .0150, .004, .006, .0014, 3), front(x - .0610, dy, z - .0120, .0070, .0030, 0, .002, .0003)] + [slab((.040, .0012, .0008), (x + .046, dy, z - .0095 - i * .0022)) for i in range(4)],
           'absDark', M, bake='V', grid=.012, tint='#ffffff', at=(0, dy, 0), depth=.012, hide=lambda c, n: c.y > dy + .004, smooth=30)
    make('driveBLed', cube(.0060, .0020, .0024, .0005, 1, (x - .0610, dy + .0012, z - .0120)), 'gloss', parent=M, bake='V', tint='#8d1f16')
    make('driveLever', skin([[Vector((x - .004 + p[0], dy - .0045 - .0016 * (abs(p[1]) > .5e-2), z + .0030 + p[1])) for p in rrect(.0125 - 2 * g, .0215 - 2 * g, .0022, 3)] for g in (0,)] + [[Vector((x - .004 + p[0], dy + .004, z + .0030 + p[1])) for p in rrect(.0125, .0215, .0022, 3)]]), 'absGrey', parent=M, bake='V', tint='#6f6a62', smooth=30)
    # Mains switch on the right cheek, seen from the chair's right
    make('switchFrame', cube(.0040, .036, .054, .0012, 2, (.1890, .165, .070)), 'absDark', parent=M, bake='V')
    m = M @ Matrix.Translation((.1915, .165, .070)) @ Matrix.Rotation(.16, 4, 'Y')
    make('switchPaddle', cube(.0075, .026, .040, .0016, 2), 'red', parent=m, bake='V')
    for s in (-1, 1):
        for y in (-.150, .020, .178):
            screw((s * .1860, y, .0186), (s, 0, 0), .0030, M, turn=y * 37 + s)
        for y in (-.150, .150):
            lathe('foot', [(0, .0135), (.0145, .0135), (.0150, .0115), (.0165, .0010), (.0155, 0), (0, 0)], 'black', (s * .158, y, 0), 18, parent=M, bake='V')
    # Raised pad the monitor stands on
    o = make('casePad', skin(along_z([(.1115, .272, .262, .020, .02), (.1130, .270, .260, .020, .02), (.1138, .266, .256, .018, .02)], 5, 4)), 'abs', parent=M, bake='V'); tone(o, aged(4))


def disk(M, tint, art, **k):
    """A 90 mm floppy, label end towards -y, slid out by half of its 94 mm. Origin: middle of its thickness, at the drive's mouth."""
    k = dict(bake='V', **k); w, d, t = .0900, .0940, .0033
    M = M @ Matrix.Translation((0, d / 2 - .0470, 0))
    P = [(-w / 2 + .0012, -d / 2), (w / 2 - .0012, -d / 2), (w / 2, -d / 2 + .0012), (w / 2, d / 2 - .0048), (w / 2 - .0048, d / 2), (-w / 2 + .0012, d / 2), (-w / 2, d / 2 - .0012), (-w / 2, -d / 2 + .0012)]
    R = [[Vector((p[0] * s, p[1] * s, z)) for p in P] for z, s in ((-t / 2, .992), (-t / 2 + .0005, 1), (t / 2 - .0005, 1), (t / 2, .992))]
    body, inner = carve(skin(R), [above(s * .0400, -d / 2 + .0055, t / 2, .0036, .0040, 0, .004, .0003) for s in (-1, 1)] + [slab((.0720, .0500, .0008), (0, -d / 2 + .0280, t / 2))])
    make('disk', body, 'absGrey', parent=M, tint=tint, smooth=30, recalc=False, **k); make('diskIn', inner, 'absGrey', parent=M, tint=tint, smooth=20, recalc=False, **k)
    label('diskLabel', .0700, .0480, Q[art], M @ Matrix.Translation((0, -d / 2 + .0272, t / 2 - .0002)), **{a: b for a, b in k.items() if a != 'bake'})
    make('diskShutter', cube(.0480, .0330, t + .0005, .0002, 1, (-.004, d / 2 - .0164, 0)), 'steel', parent=M, **k)
    make('diskWindow', cube(.0110, .0250, t + .0007, 0, 1, (.008, d / 2 - .0170, 0)), 'black', parent=M, **k)


def monitor(M):
    lathe('swivel', [(0, .001), (.118, .001), (.124, .003), (.1255, .0075), (.122, .0115), (.106, .0145), (.104, .0150), (.100, .0142), (.084, .0170), (.078, .0220), (.076, .030), (0, .030)], 'abs', (0, .02, .1115), 56, parent=M, bake='V', tint='#f2e2ba')
    T = M @ Matrix.Translation((0, 0, .306)) @ Matrix.Rotation(math.radians(-4), 4, 'X')
    lib.tubeM = T
    # Rear housing: shoulders, then the taper to the neck. Louvres are cut into the cheeks and top
    secs = [(f + .0425, .396, .348, .030), (f + .0432, .400, .352, .032), (f + .080, .402, .354, .034), (f + .150, .400, .350, .036), (f + .156, .396, .346, .036), (f + .158, .388, .338, .036), (f + .172, .386, .334, .036), (f + .245, .352, .300, .040, -.004), (f + .320, .296, .250, .044, -.010), (f + .365, .250, .215, .046, -.014), (f + .374, .238, .203, .044, -.014)]
    cuts = []
    for s in (-1, 1):
        for k, z0 in enumerate((.075, -.045)):
            cuts += [side(s, s * .2008, f + .060 + i * .0082, z0, .0042, .088, 0, .009, .0008) for i in range(11)]
    for k in (-1, 1):
        cuts += [above(k * .012 + k * i * .0098, f + .100, .1766, .0044, .070, 0, .009, .0008) for i in range(12)]
    dusty, dark = lin('#b3a486'), (.004, .004, .005)
    def inside(c, n):
        d = max(.2005 - abs(c.x), 0) if abs(c.z) < .13 else max(.1762 - c.z, 0)
        return mix(dusty, dark, (d / .009) ** .4)
    carved('crtShell', skin(along_y(secs, 8, 5)), cuts, 'abs', T, 7, 1.15, axis=inside, hide=lambda c, n: n.y < -.9 or n.y > .9 and c.y > f + .36, smooth=40)
    facing(make('crtSeam', skin(along_y([(f + .030, .386, .338, .026), (f + .055, .386, .338, .026)], 6), (False, False)), 'black', parent=T, bake='V'), lambda c, n: c.x * n.x + c.z * n.z)
    # Front moulding, one closed ring: outer edge, flat face, fall to the tube, back again
    R = along_y([(f + .0410, .3965, .3485, .030), (f + .0402, .4000, .3520, .032), (f + .014, .4030, .3550, .034), (f + .0060, .4015, .3535, .034), (f + .0018, .3965, .3485, .033), (f, .3890, .3410, .030),
                 (f, .3430, .2730, .027, .018), (f + .0016, .3386, .2686, .025, .018), (f + .0200, .3120, .2400, .021, .018), (f + .0235, .3060, .2340, .020, .018), (f + .0410, .3060, .2340, .020, .018)], 10, 7)
    z = -.1345
    cuts = [front(-.160 + i * .0052, f, z, .0027, .0215, 0, .006, .0005) for i in range(16)]
    cuts += [front(.152, f, z, .0274, .0184, .0034, .010, .0007, 3), front(.128, f, z, .0082, .0082, .0039, .003, .0006, 3)]
    cuts += [slab((.44, .0018, .0010), (0, f, -.1155))]
    carved('crtFront', skin(R, loop=True), cuts, 'absLight', T, 11, .9, at=(0, f, 0), depth=.007, hide=lambda c, n: n.y > .7 or max(abs(c.x), abs(c.z - .018) * 1.3) < .16 and c.y > f + .022, smooth=40)
    loft('crtGasket', [(f + .0225, .3075, .2355, .020, .018), (f + .0262, .2985, .2265, .018, .018), (f + .036, .290, .218, .016, .018), (f + .040, .20, .13, .01, .018)], 'black', (0, 0, 0), n=10, parent=T, bake='V', cap=(False, False))
    w, h = .292, .220
    panel('crt', w, h, 'black', (0, f + .036, .018), nx=28, ny=22, bend=lambda u, v: -.0115 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2), parent=T, bake='N', live='crt', smooth=60)
    # Knurled dials with a pointer, each in a shallow dish
    for i in range(3):
        x = .050 + i * .026; n = 40
        rings = [[Vector(((r + (kn if j % 2 else 0)) * math.cos(6.2832 * j / n), yy, (r + (kn if j % 2 else 0)) * math.sin(6.2832 * j / n))) for j in range(n)] for r, yy, kn in ((.0092, .0012, 0), (.0092, -.0010, 0), (.0076, -.0018, .0005), (.0074, -.0088, .0005), (.0064, -.0100, 0))]
        m = T @ Matrix.Translation((x, f, z)) @ Matrix.Rotation((-.5, .35, .1)[i], 4, 'Y')
        make('dial', dome(rings, (0, -.0100, 0)), 'absGrey', parent=m, bake='V', smooth=30, tint='#b8b0a2')
        make('dialMark', cube(.0010, .0008, .0052, 0, 1, (0, -.0102, .0036)), 'absLight', parent=m, bake='V')
        P1 = T @ Matrix.Translation((x, f - .0002, z + .0139)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
        label('dialIcon', .0062, .0062, Q[f'dial{i}'], P1, tint='#fbf4e4')
    box('crtPower', (.026, .010, .017), (.152, f - .002, z), 'absLight', .003, 3, parent=T, bake='V', live='power', tint='#fbf4e4')
    lathe('led', [(0, .0035), (.0022, .003), (.0032, .0012), (.0034, 0)], 'gloss', (.128, f + .001, z), 16, (math.pi / 2, 0, 0), parent=T, bake='N', live='led')
    panel('decal', .040, .0325, 'print', (-.050, f - .0006, z + .001), uv=(0, 0, 1, 1), parent=T, bake='V', live='cat')
    panel('plate', .040, .014, 'print', (.004, f - .0005, z), uv=(0, 0, 1, 1), parent=T, bake='V', live='brand')


ROWS = [  # width in key units, name of the cap's print
    [(1, 'Esc'), (-1, ''), (1, 'F1'), (1, 'F2'), (1, 'F3'), (1, 'F4'), (-.5, ''), (1, 'F5'), (1, 'F6'), (1, 'F7'), (1, 'F8'), (-.5, ''), (1, 'F9'), (1, 'F10'), (1, 'F11'), (1, 'F12')],
    [(1, 'k`~')] + [(1, f'k{a}{b}') for a, b in zip('1234567890-=', '!@#$%^&*()_+')] + [(2, 'Back\nSpace')],
    [(1.5, 'Tab')] + [(1, c) for c in 'QWERTYUIOP'] + [(1, 'k[{'), (1, 'k]}'), (1.5, 'k\\|')],
    [(1.75, 'Caps\nLock'), (1, 'A'), (1, 'S'), (1, 'D'), (1, 'home:F'), (1, 'G'), (1, 'H'), (1, 'home:J'), (1, 'K'), (1, 'L'), (1, 'k;:'), (1, 'k\'"'), (2.25, 'Enter')],
    [(2.25, 'Shift')] + [(1, c) for c in 'ZXCVBNM'] + [(1, 'k,<'), (1, 'k.>'), (1, 'k/?'), (2.75, 'Shift')],
    [(1.5, 'Ctrl'), (1.25, 'Fn'), (1.25, 'Alt'), (7, 'space'), (1.25, 'Alt'), (1.25, 'Fn'), (1.5, 'Ctrl')]]
PAD = [(0, 1, 1, 1, 'Num\nLock'), (1, 1, 1, 1, 'K/'), (2, 1, 1, 1, 'K*'), (3, 1, 1, 1, 'K-'), (0, 2, 1, 1, 'k7Home'), (1, 2, 1, 1, 'k8↑'), (2, 2, 1, 1, 'k9PgUp'), (3, 2, 1, 2, 'K+'), (0, 3, 1, 1, 'k4←'), (1, 3, 1, 1, 'N5'), (2, 3, 1, 1, 'k6→'),
       (0, 4, 1, 1, 'k1End'), (1, 4, 1, 1, 'k2↓'), (2, 4, 1, 1, 'k3PgDn'), (3, 4, 1, 2, 'KEnter'), (0, 5, 2, 1, 'k0Ins'), (2, 5, 1, 1, 'k.Del')]
GREY = {'Esc', 'Tab', 'Caps\nLock', 'Enter', 'Shift', 'Ctrl', 'Alt', 'Fn', 'Back\nSpace', 'Num\nLock'}
U = .01905


def keycap(w, d, art, M, h, lean, r):
    """One sculpted cap: straight skirt, dished top. The print sits at the top left of the cap whatever its width."""
    u0, v0, u1, v1 = Q[art]
    W0, D0 = w * U - .0009, d * U - .0009
    W1, D1 = W0 - .0056, D0 - .0046
    n = 2; oy = .0006
    ring = lambda w_, d_, r_, z, y=0: [Vector((p[0], p[1] + y, z)) for p in rrect(w_, d_, r_, n)]
    wide = w > 4
    dish = lambda p: (.0004 if wide else -.0009) * (1 - min(1, ((p.y - oy) if wide else p.x) ** 2 / ((D1 if wide else W1) / 2) ** 2))
    R = [ring(W0, D0, .0010, 0), ring(W0 - .0012, D0 - .0009, .0014, h * .45, oy * .5), ring(W1 + .0008, D1 + .0008, .0024, h - .0009, oy), ring(W1 - .0006, D1 - .0006, .0022, h, oy), ring(W1 * .62, D1 * .62, .0020, h, oy)]
    for p in R[3] + R[4]:
        p.z += dish(p)
    bm = dome(R, (0, oy, h + dish(Vector((0, oy, 0)))))
    l = bm.loops.layers.uv.new('uv0'); k = .0135
    for q in bm.faces:
        top = q.normal.z > .8
        for lp in q.loops:
            c = lp.vert.co
            if top:
                a, b = (c.x + W1 / 2) / k, (D1 / 2 + oy - c.y) / k
                a, b = max(.03, min(.97, a)), max(.03, min(.97, b))
            else:
                a, b = .90, .60 + .3 * (c.z / h)
            lp[l].uv = (u0 + (u1 - u0) * a, v1 - (v1 - v0) * b)
    m = M @ Matrix.Rotation(lean + r.gauss(0, .006), 4, 'X') @ Matrix.Rotation(r.gauss(0, .005), 4, 'Y') @ Matrix.Rotation(r.gauss(0, .003), 4, 'Z')
    o = make('cap', bm, 'keycap', parent=m, uv=None, bake='V', smooth=42)
    s = .90 - abs(r.gauss(0, .035)); y = s * (1 - abs(r.gauss(.07, .05)))
    tone(o, lambda c, nn: tuple(q * (.70 + .30 * min(1, c.z / h * 1.6)) for q in (s, s * .985, y)))


def keyboard(M):
    K = M @ Matrix.Translation((-.013, -.308, 0)) @ Matrix.Rotation(math.radians(-6), 4, 'Z')
    lib.kb = K
    a = math.radians(5.2); L, W = .1420, .4090
    t = K @ Matrix.Translation((0, -.0680, .0135)) @ Matrix.Rotation(a, 4, 'X')   # the sloping top: origin at its front edge
    # Two mouldings with a seam between them
    def shell(name, prof, mat, inset, cuts, seed):
        # prof is (depth, height) round the section; both ends are rounded off by stepping in
        R = []
        cy, cz = sum(p[0] for p in prof) / len(prof), sum(p[1] for p in prof) / len(prof)
        for x, g in ((-W / 2, .0030), (-W / 2 + .0006, .0014), (-W / 2 + .0024, 0), (-.13, 0), (-.065, 0), (0, 0), (.065, 0), (.13, 0), (W / 2 - .0024, 0), (W / 2 - .0006, .0014), (W / 2, .0030)):
            R.append([Vector((x, p[0] + (g if p[0] < cy else -g), p[1] + (g if p[1] < cz else -g) * .6)) for p in prof])
        inv = K.inverted() @ t
        if cuts:
            for c in cuts:
                for v in c.verts:
                    v.co = inv @ v.co
            top = inv @ Vector((0, 0, 0)); nn = -(inv.to_3x3() @ Z)
            carved(name, skin(R), cuts, mat, K, seed, .9, at=top, axis=lambda c, n: mix(lin('#cdbf9f'), lin('#4b4338') if n.z > .5 else lin('#2a251f'), max(0, min(1, (c - top).dot(nn) / .0085))), hide=lambda c, n: n.z < -.8, smooth=30)
        else:
            tone(make(name, skin(R), mat, parent=K, bake='V', smooth=30), aged(seed, '#efe4cd', '#e3d3ae'))
    ta = math.tan(a); zt = lambda y: .0135 + (y + .0680) * ta
    x0 = -19.4 * U / 2; y1 = .0085
    row = lambda r: y1 + (5 - r) * U + (.0055 if r == 0 else 0) + U / 2
    m = .0011
    mid = (row(5) - U / 2 + row(1) + U / 2) / 2
    cuts = [above(x0 + 7.5 * U, mid, 0, 15 * U + 2 * m, 5 * U + 2 * m, .0012, .0098, .0010), above(x0 + 17.4 * U, mid, 0, 4 * U + 2 * m, 5 * U + 2 * m, .0012, .0098, .0010)]
    for g0, g1 in ((0, 1), (2, 6), (6.5, 10.5), (11, 15)):
        cuts.append(above(x0 + (g0 + g1) / 2 * U, row(0), 0, (g1 - g0) * U + 2 * m, U + 2 * m, .0012, .0098, .0010))
    cuts += [above(x0 + (16.15 + i * 1.18) * U, row(0) - .0018, 0, .0062, .0026, 0, .0015, .0003) for i in range(3)]
    y_ = lambda q: -.0680 + q
    shell('kbTop', [(y_(0), .0082), (y_(-.0014), .0098), (y_(-.0006), .0122), (y_(.0020), zt(-.0660)), (y_(.0700), zt(.0020)), (y_(L - .0030), zt(y_(L - .0030))), (y_(L), zt(y_(L)) - .0030), (y_(L), .0082)], 'abs', 0, cuts, 21)
    shell('kbBase', [(y_(.0010), .0016), (y_(-.0004), .0030), (y_(-.0002), .0072), (y_(L - .0008), .0072), (y_(L - .0008), .0030), (y_(L - .0030), .0016)], 'abs', 0, None, 22)
    make('kbSeam', cube(W - .008, L - .006, .006, 0, off=(0, y_(L / 2), .0078)), 'black', parent=K, bake='V')
    for s in (-1, 1):
        make('kbFoot', cube(.030, .010, .0022, .0006, 1, (s * .17, y_(.012), .0009)), 'black', parent=K, bake='V'); make('kbFoot', cube(.030, .010, .0022, .0006, 1, (s * .17, y_(L - .012), .0009)), 'black', parent=K, bake='V')
    # Caps: each row leans its own way
    r = random.Random(3)
    lean = [.16, .13, .06, 0, -.07, -.10]; high = [.0118, .0118, .0108, .0102, .0104, .0104]
    for i, keys in enumerate(ROWS):
        x = 0
        for w, n in keys:
            if w < 0:
                x -= w; continue
            keycap(w, 1, n, t @ Matrix.Translation((x0 + (x + w / 2) * U, row(i), -.0048)), high[i], lean[i], r); x += w
    for c, i, w, d, n in PAD:
        keycap(w, d, n, t @ Matrix.Translation((x0 + (15.4 + c + w / 2) * U, row(i) - (d - 1) * U / 2, -.0048)), high[i], lean[i] if d == 1 else 0, r)
    for i in range(3):
        make('kbLed', cube(.0056, .0021, .0014, .0004, 1, (x0 + (16.15 + i * 1.18) * U, row(0) - .0018, -.0004)), 'gloss', parent=t, bake='V', tint='#79d98a' if i == 0 else '#50604f')
    label('kbLocks', .0600, .0100, Q['locks'], t @ Matrix.Translation((x0 + 17.33 * U, row(0) + .0062, .00015)), tint='#fff6e2')
    # Lead: a plug-in boot, a coil that has been stretched, then a plain run round the back
    p0 = K @ Vector((-.150, y_(L) - .001, .0125))
    w = M.to_3x3()
    at = lambda x, y, z: M @ Vector((x, y, z))
    path = curve([p0, K @ Vector((-.152, y_(L) + .016, .0125)), at(-.214, -.196, .0100), at(-.2215, -.130, .0078), at(-.2150, -.040, .0078), at(-.2190, .060, .0078), at(-.2120, .145, .0078), at(-.186, .212, .010), at(-.120, .250, .012)], 220)
    turned('kbBoot', K @ Vector((-.150, y_(L) - .002, .0125)), K @ Vector((-.151, y_(L) + .015, .0125)), [(0, .0046), (.15, .0046), (.2, .0038), (.35, .0042), (.4, .0036), (.55, .0040), (.6, .0033), (.75, .0036), (1, .0024)], 'absGrey', 10)
    coil, c0, c1 = [], 60, 172
    turns, per = 25, 9
    for i in range(turns * per + 1):
        q = c0 + (c1 - c0) * i / (turns * per); j = min(int(q), 219); p = path[j].lerp(path[j + 1], q - j)
        d = (path[j + 1] - path[j]).normalized(); s = d.cross(Z).normalized(); ph = 6.2832 * i / per
        e = min(1, i / per * .8, (turns * per - i) / per * .8); rr = .0056 * max(.05, e)
        coil.append(p + s * math.cos(ph) * rr + Z * math.sin(ph) * rr)
    lead = [q for i, q in enumerate(path[:c0]) if i % 4 == 0] + coil + [q for i, q in enumerate(path[c1 + 1:]) if i % 5 == 0]
    tube('kbCable', lead, .0019, 'absGrey', 5, bake='V', tint='#e9dfcc', smooth=80)


def mouse(M):
    MM = M @ Matrix.Translation((.318, -.330, 0)) @ Matrix.Rotation(math.radians(-8), 4, 'Z')
    # Mat: rubber foam under printed cloth, rounded corners, one of them lifting
    Rm = lambda z, g: [Vector((p[0], p[1] + .004, z)) for p in ring_pts(.236, .200, .014, 4, 0, -g)]
    make('matBase', skin([Rm(.0002, .0004), Rm(.0008, 0), Rm(.0026, 0)]), 'black', parent=MM, bake='V')
    bm = grid(.2352, .1992, 16, 14); l = bm.loops.layers.uv['uv0']; u0, v0, u1, v1 = Q['mat']
    for v in bm.verts:
        a, b = max(abs(v.co.x) - (.1176 - .0136), 0), max(abs(v.co.y) - (.0996 - .0136), 0)
        g = math.hypot(a, b)
        if a > 0 and b > 0 and g > .0136:
            k = .0136 / g; v.co.x = math.copysign(.1176 - .0136 + a * k, v.co.x); v.co.y = math.copysign(.0996 - .0136 + b * k, v.co.y)
    for q in bm.faces:
        for lp in q.loops:
            lp[l].uv = (u0 + (u1 - u0) * (lp.vert.co.x / .2352 + .5), v0 + (v1 - v0) * (lp.vert.co.y / .1992 * .84 + .5))
    make('mat', bm, 'printDesk', (0, .004, .0030), parent=MM, uv=None, recalc=False, bake='B', smooth=80)
    # Mouse: boxy, two long buttons, a seam all round
    m = MM @ Matrix.Translation((.004, -.006, .0036)) @ Matrix.Rotation(-.10, 4, 'Z')
    top = lambda p: (.0315 - .0115 * max(0, (p.y + .012) / .064) ** 1.7 - .0085 * max(0, -(p.y + .012) / .040) ** 2.2 - .0030 * (p.x / .03) ** 2)
    def ring(k, g, flat=None):
        q = [Vector((p[0], p[1], 0)) for p in ring_pts(.0600, .1040, .0130, 4, 3, -g)]
        for p in q:
            p.z = flat if flat is not None else top(p) * k
        return q
    R = [ring(0, .0030, .0008), ring(0, .0010, .0018), ring(0, .0002, .0060), ring(0, 0, .0112), ring(0, .0009, .0116), ring(0, .0009, .0124), ring(0, 0, .0128), ring(.76, .0006), ring(.88, .0026), ring(.955, .0062), ring(.99, .0110), ring(1, .0175), ring(1.002, .0225), ring(1.002, .0270)]
    c = slab((.0011, .0500, .02), (0, .0360, .0330), rot=Matrix.Rotation(-.18, 4, 'X')); d = slab((.07, .0011, .02), (0, .0110, .0375))
    body, inner = carve(dome(R, (0, -.006, .0315)), [c, d])
    tone(make('mouse', body, 'absLight', parent=m, bake='V', smooth=50, recalc=False), aged(31, amount=.8)); make('mouseIn', inner, 'black', parent=m, bake='V', recalc=False)
    for s in (-1, 1):
        make('mouseSkid', cube(.012, .006, .0012, .0004, 1, (s * .016, -.036, .0006)), 'absGrey', parent=m, bake='V')
    turned('mouseBoot', m @ Vector((0, .0500, .0100)), m @ Vector((0, .0640, .0085)), [(0, .0036), (.25, .0036), (.3, .0029), (.5, .0033), (.55, .0027), (.75, .0030), (1, .0021)], 'absGrey', 10)
    I = M.inverted() @ m
    pts = [I @ Vector((0, .062, .0088)), I @ Vector((.003, .084, .0052)), Vector((.350, -.180, .0021)), Vector((.330, -.110, .0021)), Vector((.268, -.050, .0021)), Vector((.262, .020, .0021)), Vector((.290, .085, .0021)), Vector((.262, .160, .0021)), Vector((.215, .205, .006)), Vector((.150, .235, .02))]
    tube('mouseCable', curve(pts, 60), .0019, 'absGrey', 6, parent=M, bake='V', tint='#e9dfcc')


def leads(M):
    """Power, screen and earth leads leave the back of the case and drop through a grommet in the desk."""
    from room import DESK
    g = Vector((-1.085, 1.985, DESK)); lib.grommet = g
    o = lathe('grommet', [(.0225, -.030), (.0225, .0004), (.0236, .0018), (.0290, .0020), (.0306, .0010), (.0308, 0)], 'absDark', g, 28, bake='V'); facing(o, lambda c, n: n.z)
    for i, (y, z, r, dx) in enumerate(((.200, .050, .0040, -.008), (.200, .085, .0033, .006), (.200, .034, .0027, .000))):
        a = M @ Vector((.150 - i * .022, y - .004, z)); b = M @ Vector((.150 - i * .022, y + .022, z - .004))
        h = g + Vector((dx, .006 * (i - 1), 0))
        w = M @ Vector((.205, y + .030, .020 + i * .006))
        tube('lead', curve([a, b, w, h + Vector((-.034 + i * .006, .012, .030)), h + Vector((-.004, 0, .010)), h + Vector((0, 0, -.03)), h + Vector((.006 * i - .01, -.004, -.15)), h + Vector((.020 + .018 * i, .004, -.34)), h + Vector((.026 - .03 * i, .012, -.56)), h + Vector((-.02 - .05 * i, -.03 - .02 * i, -.735 + r)), h + Vector((-.10, -.07 + .03 * i, -.741 + r)), h + Vector((-.150 - .020 * i, -.02 + .02 * i, -.728)), Vector((-1.2985 + (.0, -.052 * 2, .052)[i] + .061, 2.022, .062)) if i < 2 else h + Vector((-.170, .026, -.728))], 70), r, 'black' if i != 1 else 'absGrey', 7, bake='V')
        make('plugBody', cube(.030 - i * .004, .030, .018 - i * .002, .004, 2, (.150 - i * .022, y + .004, z)), 'black', parent=M, bake='V')
    # Velcro tie round the bundle under the desk, and a power strip on the floor
    t = g + Vector((-.002, -.002, -.150))
    tube('tie', [t + Vector((.0105 * math.cos(q), .0085 * math.sin(q), .002 * math.sin(q * .5))) for q in [6.2832 * i / 12 for i in range(13)]], .0034, 'cloth', 5, bake='V', tint='#d2561e', caps=False)
    s = Matrix.Translation((-1.30, 2.02, 0)) @ Matrix.Rotation(.03, 4, 'Z')
    make('strip', cube(.27, .052, .036, .006, 2, (0, 0, .019)), 'ceramicW', parent=s, bake='V')
    for i in range(4):
        lathe('socket', [(0, -.004), (.0165, -.004), (.0170, .0004), (.0190, .0006), (.0192, 0)], 'absGrey', (-.095 + i * .052, 0, .0372), 16, parent=s, bake='V', tint='#d8d0c0')
        if i in (1, 3):
            make('plug', skin(along_z([(.033, .030, .030, .013), (.058, .028, .028, .012), (.064, .018, .018, .008)], 4)), 'absDark', (-.095 + i * .052, 0, 0), parent=s, bake='V', smooth=50)
    make('stripSwitch', cube(.014, .022, .005, .001, 1, (.118, 0, .0385)), 'red', parent=s, bake='V')


def build():
    from room import DESK, solid
    M = Matrix.Translation((-1.33, 1.755, DESK)) @ Matrix.Rotation(math.radians(9), 4, 'Z')
    lib.comp = M
    case(M); monitor(M); keyboard(M); mouse(M); leads(M)
    for i, (nx_, nz_, a, k) in enumerate(((-.222, .100, .10, 0), (.222, .045, -.12, 2))):
        panel('sticky', .062, .062, 'printDesk', (nx_, f - .003, nz_), (0.04, a, a * 1.2), uv=Q[f'pin{k}'], nx=6, ny=6, bend=lambda u, v: -.012 * (1 - v) ** 2, parent=lib.tubeM, bake='V')
    solid('computer', -1.56, -1.10, 1.50, 2.0, DESK, 1.25)
