"""The desk nook: reclaimed boards, two fitted walnut shelves with amber light under them, what stands on them, and the black arm lamp."""
import bpy, bmesh, math, json, random
from mathutils import Vector, Matrix
from lib import *
import lib
from shapes import *

Q = json.load(open(TEX + '/printsDesk.json'))
Tz = Matrix.Translation
TAU = math.tau
YB = 2.1                                   # the wall
FACE = YB - .0205                          # the face of the boards, give or take a saw's width
X0, X1 = -2.5, -.44                        # the nook ends at the walnut upright
S0, S1 = -2.32, -.50                       # the shelves
TOP = (1.640, 2.055)                       # what things on the shelves stand on
rot = lambda a, ax='Z': Matrix.Rotation(a, 4, ax)

ROWS = [128, 104, 148, 120, 160, 112, 132, 120]        # textures.py: BOARDS
at_ = lambda i: sum(ROWS[:i])
MM = 1.2 / 1024
# Courses from the desk up: height, then (from x, to x, kind of timber, where along it the board was cut)
COURSES = [
    (.1406, [(X0, -1.62, 3, .10), (-1.62, X1, 7, .45)]),
    (.1730, [(X0, -1.93, 2, .70), (-1.93, -.92, 4, .15), (-.92, X1, 2, .05)]),
    (.1500, [(X0, -2.06, 2, .92), (-2.06, -1.139, 4, .55), (-1.139, X1, 0, .0)]),
    (.1218, [(X0, -1.42, 5, .30), (-1.42, X1, 1, .10)]),
    (.1406, [(X0, -1.84, 7, .05), (-1.84, -.86, 6, .035), (-.86, X1, 3, .62)]),
    (.1730, [(X0, -1.31, 4, .55), (-1.31, X1, 2, .30)]),
    (.1406, [(X0, -2.02, 3, .40), (-2.02, -.98, 7, .75), (-.98, X1, 3, .0)]),
    (.1218, [(X0, -1.55, 1, .45), (-1.55, X1, 5, .05)]),
    (.1730, [(X0, -1.80, 2, .15), (-1.80, X1, 4, .35)]),
    (.1406, [(X0, -1.27, 7, .20), (-1.27, X1, 3, .85)]),
    (.1860, [(X0, -1.70, 4, .0), (-1.70, -.80, 4, .25), (-.80, X1, 4, .95)])]


def boards():
    """Each board is its own piece: a hair proud or shy of its neighbours, with edges that were never quite straight."""
    r = random.Random(5); z = .745
    bm = bmesh.new(); uv, uL, own = bm.loops.layers.uv.new('uv0'), bm.loops.layers.uv.new('uvL'), bm.faces.layers.int.new('own'); shade = bm.verts.layers.float.new('shade')
    nails = []
    for c, (h, row) in enumerate(COURSES):
        z1 = min(z + h, 2.4205); lay = 3 * c * .25
        for x0, x1, b, u0 in row:
            g0, g1 = r.uniform(.0004, .0014), r.uniform(.0004, .0014)
            a, e = x0 + (g0 if x0 > X0 else 0), x1 - (g1 if x1 < X1 else 0)
            y = FACE + r.uniform(-.0016, .0022); tip = r.uniform(-.0009, .0009); f, d = .0016, YB - .004
            lo, hi = z + r.uniform(.0003, .0011), z1 - r.uniform(.0003, .0011)
            spare = ROWS[b] * MM - (z1 - z); v0 = at_(b) * MM + spare * r.uniform(.25, .75); up = b in (0, 6) or r.random() < .5
            n = max(2, round((e - a) / .16)); t = r.uniform(.82, 1.0) if b in (0, 6) else r.uniform(.74, 1.0)
            prof = [(0, d), (0, y + f), (f, y), (.5, y), (1 - f, y), (1, y + f), (1, d)]          # run up the board: part of its height, depth
            run = [0]; H = hi - lo
            zz = [lo, lo, lo + f * 1.3, (lo + hi) / 2, hi - f * 1.3, hi, hi]
            for i in range(6): run.append(run[-1] + math.dist((zz[i], prof[i][1]), (zz[i + 1], prof[i + 1][1])))
            cols = []
            wl, wh = r.uniform(0, 9), r.uniform(0, 9)
            for i in range(n + 1):
                x = a + (e - a) * i / n; k_ = Vector((x * 3.1, c * 7.3, 0))
                dl, dh = .0011 * noise.noise(k_ + Vector((wl, 0, 0))), .0011 * noise.noise(k_ + Vector((wh, 5, 0)))
                col = []
                for j in range(7):
                    q = bm.verts.new((x, prof[j][1] + tip * (i / n - .5) * 2 * (j not in (0, 6)), zz[j] + (dl if j < 3 else dh if j > 3 else 0))); q[shade] = t; col.append(q)
                cols.append(col)
            for i in range(n):
                for j in range(6):
                    q = bm.faces.new((cols[i][j], cols[i + 1][j], cols[i + 1][j + 1], cols[i][j + 1])); q[own] = 1
                    for lp, (p, s) in zip(q.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                        x = lp.vert.co.x; w = min(max(zz[s] - z, .0004), z1 - z - .0004) + (0 if 0 < s < 6 else (.012 if s == 0 else -.012))
                        lp[uv].uv = (x - x0 + u0, 1.2 - (v0 + ((z1 - z) - w if up else w))); lp[uL].uv = (x, lay + run[s])
            for col, s_ in ((cols[0], 1), (cols[-1], -1)):
                q = bm.faces.new([bm.verts.new(v.co) for v in col[::s_]]); q[own] = 2
                for v in q.verts: v[shade] = t * .7
                for lp, s in zip(q.loops, range(7)[::s_]): lp[uv].uv = (.02 * (s % 3) + u0, 1.2 - v0 - .01 * s); lp[uL].uv = (col[0].co.x, lay + run[s])
            for x in [a + r.uniform(.022, .034), e - r.uniform(.022, .034)] + ([(a + e) / 2 + r.uniform(-.04, .04)] if e - a > .85 else []):
                for w in (.26, .74): nails.append((x + r.uniform(-.004, .004), y - .0002, lo + H * w + r.uniform(-.006, .006)))
        z = z1
    bm.normal_update()
    make('boards', bm, 'reclaim', uv=None, recalc=False, smooth=30)
    bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in ((X0, YB - .0035, .742), (X1, YB - .0035, .742), (X1, YB - .0035, 2.42), (X0, YB - .0035, 2.42))]); make('boardsBack', bm, 'black', bake='V', recalc=False)
    # Round-headed black screws, driven by hand
    bm = bmesh.new()
    for x, y, zc in nails:
        R = [[bm.verts.new((x + q * math.cos(TAU * i / 7), y - d, zc + q * math.sin(TAU * i / 7))) for i in range(7)] for q, d in ((.0036, 0), (.0031, .0013), (.0014, .0019))]
        for A, B in zip(R, R[1:]):
            for i in range(7): bm.faces.new((A[i], A[(i + 1) % 7], B[(i + 1) % 7], B[i]))
        bm.faces.new(R[-1])
    bm.normal_update(); make('boardScrew', bm, 'blackSteel', bake='V', smooth=60)


def led(x0, x1, z):
    """A black channel let in under a shelf, near the back, with a frosted cover. It faces down and a little to the boards."""
    y = FACE - .046
    bar_(((x0 + x1) / 2, y, z - .0030), (x1 - x0, .020, .0062), 'blackSteel')
    panel('ledStrip', x1 - x0 - .012, .0110, 'black', ((x0 + x1) / 2, y + .0005, z - .0064), (math.radians(-90), 0, 0), nx=4, bake='N', live='ledStrip')
    lib.strips.append(((x0 + .006, y, z - .0070), (x1 - .006, y, z - .0070), (0, .34, -.94)))


def bar_(at, size, mat, step=.10, **k):
    from room import bar
    return bar('nookBar', size, at, mat, step, .0010, bake='V', **k)


def shelves():
    y0, y1 = YB - .240, FACE + .001; th = .040; cx, L = (S0 + S1) / 2, S1 - S0
    for z in TOP:
        make('nookShelf', cube(L, y1 - y0, th, .0022, 2), 'walnut', (cx, (y0 + y1) / 2, z - th / 2))
    for x in (-1.72, -.84):
        make('nookDivide', cube(.022, y1 - y0 - .012, TOP[1] - th - TOP[0], .0012, 1), 'walnut', (x, (y0 + y1) / 2 + .006, (TOP[0] + TOP[1] - th) / 2), grain='z')
    led(S0 + .015, S1 - .015, TOP[0] - th)
    for a, b in ((S0 + .015, -1.734), (-1.706, -.854), (-.826, S1 - .015)): led(a, b, TOP[1] - th)
    # Steel brackets under the lower shelf, let into the boards
    for x in (-2.16, -1.33, -.66):
        for size, at in (((.030, .150, .005), (0, FACE - .076, TOP[0] - th - .0024)), ((.030, .005, .085), (0, FACE - .0024, TOP[0] - th - .0440))):
            make('bracket', cube(*size, .0008, 1), 'blackSteel', (x + at[0], at[1], at[2]), bake='V')
        for dz in (.030, .066): screw((x, FACE - .0048, TOP[0] - th - dz), (0, -1, 0), .0034, turn=x * 9 + dz * 40, mat='blackSteel')


def row(x, z, spec, y=YB - .108, live=None, lean=0):
    """Books side by side: (thickness, height, colour, depth). Backs line up only roughly."""
    from room import book
    r = random.Random(round(x * 100))
    for i, (t, h, c, d) in enumerate(spec):
        a = lean if i == len(spec) - 1 else 0
        if a: x += h * math.sin(a) * .98
        m = Tz((x + t / 2, y - (.165 - d) / 2 + r.uniform(-.004, .004) + (.165 - d), z + (t / 2 * math.sin(a) if a else 0))) @ rot(-a, 'Y')
        if i == live:
            book(t, h, d, c, m, 'V', live='mvBookOut'); lib.pivot('mvBookOut', m @ Vector((0, -d / 2, 0)))
        else:
            book(t, h, d, c, m)
        x += t + .0011
    return x


def dress():
    from room import stack, speedcube
    from extras import cube_n
    z, y = TOP[0], YB - .115
    # Lower shelf. The encyclopedias fill the left bay (room.assets); vines hang in front of the right one
    x = row(-1.700, z, [(.030, .236, 0, .160), (.022, .208, 7, .150), (.034, .222, 6, .160), (.019, .190, 5, .140), (.027, .228, 2, .155), (.024, .214, 4, .150), (.018, .182, 11, .135)], live=3, lean=.20)
    make('sculptBase', cube(.094, .094, .020, .0016, 2, (0, 0, .010)), 'walnut', (-1.300, y - .010, z), (0, 0, .22), bake='V', tint='#8d7667')
    o = sculpted('sculpture', 'turning', 'iron', 1.0, parent=Tz((-1.300, y - .010, z + .0195)) @ rot(.22), bake='V', smooth=48)
    tone(o, lambda c, n: lin('#fffaf0'))
    zz = stack(-1.075, y, z, 3, 6, .06, w=.140, h=.200)
    speedcube(-1.085, y - .004, zz + .0287, .057, .35, [i // 9 for i in range(54)], 'cubeSolved')
    cube_n(4, Tz((-.925, y - .030, z + .0313)) @ rot(-.42), .061, 6)
    row(-.826, z, [(.032, .240, 9, .160), (.021, .205, 6, .150), (.026, .222, 3, .150), (.017, .196, 7, .140)], lean=.12)
    cube_n(2, Tz((-.590, y - .035, z + .0263)) @ rot(.30), .050, 3)
    # Upper shelf: things that are not needed every day. Its right end is kept for the trailing plant
    z = TOP[1]
    for x, w, c, a in ((-2.185, .230, '#3b3938', .015), (-1.935, .230, '#4a4643', -.02)):      # felted boxes with a leather tab
        M = Tz((x, y + .004, z)) @ rot(a); h = .150
        make('felt', cube(w, .180, h, .006, 2, (0, 0, h / 2)), 'cloth', parent=M, tint=c, bake='V'); make('feltLid', cube(w + .006, .186, .040, .006, 2, (0, 0, h - .012)), 'cloth', parent=M, tint=c, bake='V')
        make('feltTab', cube(.022, .0022, .052, .0008, 1, (0, -.0940, h - .024)), 'cloth', parent=M, tint='#a5552a', bake='V'); lathe('feltRivet', [(0, .0020), (.0034, .0014), (.0040, 0)], 'brass', (0, -.0950, h - .008), 10, (math.pi / 2, 0, 0), parent=M, bake='V')
    row(-1.785, z, [(.034, .240, 8, .160), (.026, .214, 9, .150), (.021, .232, 10, .155), (.030, .205, 1, .150), (.018, .226, 7, .145), (.024, .198, 0, .150)], lean=.16)
    zz = stack(-1.400, y, z, 2, 15, -.05, w=.150, h=.215)
    pot(Vector((-1.395, y, zz)), 1.0)
    # A card in a thin frame, leaning on the boards
    F = Tz((-1.115, FACE - .036, z + .1045)) @ rot(-.20, 'X') @ rot(-.05); w_, h_ = .150, .197
    for s in (-1, 1):
        make('leanFrame', cube(.009, .014, h_ + .018, .0010, 1, (s * (w_ / 2 + .0045), 0, 0)), 'blackSteel', parent=F, bake='V'); make('leanFrame', cube(w_, .0138, .009, .0010, 1, (0, 0, s * (h_ / 2 + .0045))), 'blackSteel', parent=F, bake='V')
    panel('leanPrint', w_, h_, 'printDesk', (0, -.0030, 0), uv=Q['card0'], nx=3, ny=4, parent=F, bake='V')
    grass(Vector((-.910, y, z)))


def pot(c, s):
    """Black burnished pot with a lid."""
    lathe('pot', [(q * s, w * s) for q, w in ((0, .002), (.030, .002), (.033, .004), (.048, .022), (.060, .048), (.062, .066), (.055, .086), (.040, .100), (.034, .104), (.0335, .108), (.037, .111), (.0365, .114), (.026, .120), (.012, .1235), (.0055, .1245), (.0050, .128), (.0085, .131), (.0090, .135), (.006, .1385), (0, .1395))], 'gloss', c, 36, bake='V', tint='#1d1b1a')


def grass(v):
    """Stoneware vase with dried grasses."""
    lathe('vase', [(0, .002), (.024, .002), (.027, .004), (.041, .030), (.046, .054), (.042, .078), (.025, .102), (.0140, .118), (.0128, .140), (.0160, .150), (.0152, .1510), (.0118, .148), (.0100, .134), (0, .128)], 'ceramicW', v, 36, bake='V', tint='#d9cbb2')
    r = random.Random(7)
    for i in range(8):
        a, L, lean_ = r.uniform(0, TAU), r.uniform(.13, .21), r.uniform(.15, .46)
        p = [v + Vector((math.cos(a) * lean_ * L * t * t, min(math.sin(a) * lean_ * L * t * t, .05), .130 + L * t)) for t in (0, .3, .6, .85, 1)]
        tube('stem', p, lambda t: .0009 - .0003 * t, 'leaf', 4, bake='V', tint='#c8a870')
        d = (p[-1] - p[-2]).normalized(); q0 = p[-1]
        for j in range(9):            # seed heads
            b = r.uniform(0, TAU); o = d.orthogonal().normalized(); o = Matrix.Rotation(b, 3, d) @ o; c0 = q0 + d * (.0050 * j - .014)
            bm = dome([[c0 + (d * .5 + o).normalized() * s_ + w_ for w_ in (o.cross(d) * k_, d * k_ * .6, -o.cross(d) * k_)] for s_, k_ in ((.001, .0008), (.0060, .0021), (.0105, .0013))], c0 + (d * .5 + o).normalized() * .0150)
            make('seed', bm, 'leaf', bake='V', tint=r.choice(['#d9bd86', '#cbab72', '#e6cf9f']), smooth=80)


def pins():
    """On the boards: what is being worked on, and a few things worth keeping. Nothing hangs quite straight."""
    y = FACE - .0030
    P_ = [  # print, x, z, turn, width, height, how it is held
        ('snap0', -2.225, 1.405, -.07, .083, .100, 'tack'), ('snap1', -2.115, 1.352, .05, .083, .100, 'tack'), ('pin4', -2.205, 1.270, .04, .072, .072, None), ('card1', -2.010, 1.475, -.02, .124, .093, 'tape'),
        ('snap2', -.925, 1.288, .06, .083, .100, 'tack'), ('plan', -.770, 1.292, -.03, .140, .105, 'tape'), ('pin1', -1.030, 1.302, -.05, .072, .072, None), ('pin3', -.575, 1.345, .07, .072, .072, None)]
    r = random.Random(3)
    for k, x, z, a, w, h, hold in P_:
        nt = k.startswith('pin'); lift = r.uniform(.007, .012)
        panel('pin', w, h, 'printDesk', (x, y - (.0010 if nt else 0), z), (0, a, 0), uv=Q[k], nx=4, ny=5, bend=(lambda u, v: -lift * (1 - v) ** 2) if nt else (lambda u, v: -.0045 * (2 * u - 1) ** 2 * (1 - v) - .002 * (1 - v)), bake='V')
        U = Tz((x, y, z)) @ rot(a, 'Y')
        if hold == 'tack':
            c = r.choice(['#d2561e', '#171616', '#e9dfcf']); lathe('tack', [(0, .0105), (.0040, .0100), (.0046, .0086), (.0034, .0062), (.0030, .0036), (.0052, .0022), (.0054, .0010), (.0040, .0004)], 'gloss', (r.uniform(-.004, .004), -.0004, h / 2 - .009), 12, (math.pi / 2, 0, 0), parent=U, bake='V', tint=c)
        elif hold == 'tape':
            for s in (-1, 1): make('tape', cube(.030, .0004, .013, 0, 1), 'paper', parent=U @ Tz((s * w * .40, -.0008, h / 2 - .001)) @ rot(-s * .35 + r.uniform(-.1, .1), 'Y'), bake='V', tint='#2a2827')


def rail_tools():
    """A black rail under the shelf. Things that are used, on hooks bent from wire."""
    z, y, a, b = 1.548, FACE - .040, -1.030, -.700
    turned('toolRail', (a, y, z), (b, y, z), [(0, .0048), (.004, .0056), (.996, .0056), (1, .0048)], 'blackSteel', 12)
    for x in (a + .030, b - .030):
        turned('toolPost', (x, y, z), (x, FACE - .003, z), [(0, .0040), (1, .0040)], 'blackSteel', 10); turned('toolRose', (x, FACE - .005, z), (x, FACE, z), [(0, .0100), (.4, .0115), (1, .0115)], 'blackSteel', 16)
    def hook(x, t=0):
        P_ = [Vector((x, y + .0066 * math.sin(q), z + .0066 * math.cos(q))) for q in (2.2, 1.4, .6, -.2, -1.0, -1.8)] + [Vector((x, y - .0050, z - .022)), Vector((x, y - .0030, z - .034)), Vector((x, y - .0090, z - .0395)), Vector((x, y - .0150, z - .034))]
        tube('hook', curve(P_, 16), .0012, 'steel', 5, bake='V'); return Tz((x, y - .0085, z - .0385)) @ rot(t, 'Y')
    # Two rolls of tape, seen edge on to the room
    M = hook(-.985, .02) @ Tz((0, 0, -.0255))
    lathe('roll', [(.0285, -.006), (.0390, -.006), (.0394, -.0055), (.0394, .0055), (.0390, .006), (.0285, .006)], 'gloss', (0, 0, 0), 30, (math.pi / 2, 0, 0), closed=True, parent=M, bake='V', tint='#d2561e'); lathe('rollCore', [(.0262, -.0063), (.0286, -.0063), (.0286, .0063), (.0262, .0063)], 'paper', (0, 0, 0), 26, (math.pi / 2, 0, 0), closed=True, parent=M, bake='V', tint='#b08a5c')
    # A lead wound up and tied
    M = hook(-.905, -.06); r = random.Random(8)
    for i in range(4):
        w, h = r.uniform(.026, .030), r.uniform(.052, .058)
        tube('coil', [Vector((w * math.sin(q) * (1 - .25 * math.cos(q)), -.004 + .0042 * i + .002 * math.sin(q * 2 + i), -h + (h + .001) * math.cos(q) + .0010 * i)) for q in [TAU * j / 22 for j in range(23)]], .0021, 'absDark', 5, parent=M, bake='V', caps=False, smooth=80)
    tube('coilTie', [Vector((.0105 * math.cos(q), .0022 + .0125 * math.sin(q), -.092 + .001 * math.sin(q))) for q in [TAU * j / 12 for j in range(13)]], .0034, 'cloth', 5, parent=M @ Tz((0, 0, -.017)), bake='V', tint='#d2561e', caps=False)
    # Side cutters
    M = hook(-.828, .05) @ Tz((.0135, 0, -.010))
    for s in (-1, 1):
        tube('cutGrip', curve([(s * .0050, 0, -.076), (s * .0135, 0, -.058), (s * .0165, 0, -.030), (s * .0135, 0, -.004), (s * .0110, 0, .012)], 12), lambda t: .0052 + .0012 * math.sin(math.pi * t), 'gloss', 8, parent=M, bake='V', tint='#c9471b')
        make('cutJaw', skin([[Vector((s * p[0], p[1], p[2])) for p in ((0, -.004, z_), (w, -.004, z_), (w, .004, z_), (0, .004, z_))] for z_, w in ((-.080, .0085), (-.092, .0105), (-.104, .0085), (-.116, .0012))]), 'steel', parent=M, bake='V')
    lathe('cutPin', [(0, .0052), (.0036, .0050), (.0042, .0040)], 'steel', (0, 0, -.090), 12, (math.pi / 2, 0, 0), parent=M, bake='V')
    # A flat brush
    M = hook(-.752, -.03)
    R = [[Vector((p[0], p[1], z_)) for p in rrect(w, t, min(w, t) * .45, 3)] for z_, w, t in ((.006, .010, .006), (.001, .018, .0085), (-.030, .0150, .0095), (-.060, .0170, .0095), (-.078, .0300, .0100), (-.086, .0320, .0100))]
    make('brushHandle', skin(R), 'oak', parent=M, bake='V', smooth=60, grain='z', tint='#e6c9a0')
    make('brushFerrule', cube(.0335, .0112, .024, .0010, 1, (0, 0, -.097)), 'steel', parent=M, bake='V'); make('brushHair', skin([[Vector((p[0], p[1], z_)) for p in rrect(w, t, .002, 2)] for z_, w, t in ((-.108, .0315, .0095), (-.130, .0325, .0085), (-.146, .0300, .0040))]), 'cloth', parent=M, bake='V', tint='#3a2b20')


def flex(p, i):
    """From the back edge of the desk a flex drops behind the slab, runs along the steel stretcher and ends in the strip on the floor."""
    q = Tz((-1.30, 2.02, 0)) @ rot(.03) @ Vector((-.095 + i * .052, 0, .060)); y = 2.046 + .005 * (i > 0); s = .006 * i
    tube('flex', curve([p, p + Vector((.002, .0004, -.040)), Vector((p.x + .020, y, .648)), Vector((p.x + .130, y, .634 - s)), Vector((-1.62, y, .618 - 2 * s)), Vector((-1.30, y, .632 - s)), Vector((-1.17 + s, y, .610)), Vector((-1.135 + s, y - .004, .500)), Vector((-1.150, 2.030, .300)), Vector((-1.205 - 3 * s, 1.990, .150)), q + Vector((.030, -.012, .062)), q + Vector((.003, -.001, .030)), q], 56), .0021, 'black', 6, bake='V', smooth=80)
    make('plug', skin(along_z([(.033, .030, .030, .013), (.058, .028, .028, .012), (.064, .018, .018, .008)], 4)), 'absDark', (q.x, q.y, 0), bake='V', smooth=50)


def lamp():
    """Black arm lamp on a weighted foot. The bulb sits where the light has always come from (lib.lampHead)."""
    from room import DESK
    c = Vector((-2.0265, 1.9215, DESK)); H = Vector((-1.80, 1.76, 1.16)); lib.lampHead, lib.lampAim = H, (0, 0, 0)
    d = Vector((H.x - c.x, H.y - c.y, 0)); far = d.length; d.normalize(); n = d.cross(Vector((0, 0, 1)))         # the plane the arms move in
    at = lambda s, z, o=0: Vector((c.x, c.y, 0)) + d * s + n * o + Vector((0, 0, z))
    lathe('lampBase', [(0, .0012), (.0730, .0012), (.0762, .0024), (.0770, .0060), (.0770, .0150), (.0755, .0172), (.0730, .0180), (.0200, .0186), (.0170, .0200), (.0140, .0240), (.0128, .0300), (.0128, .0560), (.0118, .0575), (0, .0575)], 'blackSteel', c, 48, bake='V', smooth=45)
    lathe('lampFelt', [(0, .0012), (.0715, .0012), (.0715, 0), (0, 0)], 'black', c, 24, bake='V')
    S, E, J = (0, DESK + .076), (-.128, DESK + .372), (far - .0290, 1.2435)
    def rods(A, B, gap):
        v = Vector((B[0] - A[0], B[1] - A[1])); L = v.length; v.normalize(); w = Vector((-v.y, v.x))
        for g in (-gap, gap):
            a, b = at(A[0] + w.x * g, A[1] + w.y * g), at(B[0] + w.x * g, B[1] + w.y * g); turned('lampRod', a, b, [(0, .0036), (.5, .0036), (1, .0036)], 'blackSteel', 8)
        return v, w, L
    def joint(p, ang, s=1.0):
        for o in (-1, 1):
            m = Matrix.Translation(at(p[0], p[1], o * .0082)) @ Matrix((d, Vector((0, 0, 1)), n * -1)).transposed().to_4x4() @ rot(ang)
            sculpted('lampCheek', 'cheek', 'blackSteel', s, parent=m, bake='V', smooth=30)
            for q in ((-.0125, -.007), (.0125, -.007), (0, .014)):
                a = m @ Vector((q[0] * s, q[1] * s, -o * .0008)); turned('lampBolt', a, a + n * o * .0042, [(0, .0044), (.7, .0044), (1, .0034)], 'steel', 6)
    turned('lampSwivel', c + Vector((0, 0, .056)), c + Vector((0, 0, .068)), [(0, .0100), (.2, .0112), (.8, .0112), (1, .0090)], 'steel', 16)
    v1, w1, L1 = rods(S, E, .0085); v2, w2, L2 = rods(E, J, .0085)
    joint(S, 0, .92); joint(E, math.pi / 2 + .5, 1.0); joint(J, math.pi * .78, .74)
    # Springs: two on each arm, hooked to a pin
    for A, v, w, L, k0, k1 in ((S, v1, w1, L1, .10, .52), (E, v2, w2, L2, .08, .40)):
        for o in (-1, 1):
            P_, turns, per = [], 15, 7
            for i in range(turns * per + 1):
                t = i / (turns * per); s_ = L * (k0 + (k1 - k0) * t); e = min(1, t * 14, (1 - t) * 14); q = TAU * i / per; rr = .0046 * max(.12, e)
                P_.append(at(A[0] + v.x * s_ + w.x * rr * math.cos(q), A[1] + v.y * s_ + w.y * rr * math.cos(q), o * (.0125) + rr * math.sin(q)))
            tube('lampSpring', P_, .0009, 'steel', 3, bake='V', smooth=80, tint='#a8a49c')
        for k_ in (k0, k1):
            a = at(A[0] + v.x * L * k_, A[1] + v.y * L * k_); turned('lampPin', a - n * .0165, a + n * .0165, [(0, .0017), (1, .0017)], 'steel', 6)
            x = [at(A[0] + v.x * L * k_ + w.x * g, A[1] + v.y * L * k_ + w.y * g) for g in (-.0085, .0085)]; turned('lampLug', x[0], x[1], [(0, .0030), (1, .0030)], 'blackSteel', 6)
    # Shade: leans back to the arm by a few degrees. Black outside, warm white inside
    tilt = .20; M = Matrix.Translation(Vector((H.x, H.y, H.z - .032))) @ Matrix.Rotation(-tilt, 4, n)
    if (M.to_3x3() @ Vector((0, 0, 1))).dot(d) > 0: M = Matrix.Translation(Vector((H.x, H.y, H.z - .032))) @ Matrix.Rotation(tilt, 4, n)
    o = sculpted('lampShade', 'shade', 'iron', parent=M, bake='V', smooth=40)
    tone(o, lambda p, q: lin('#f2e6cf') if p.x * q.x + p.y * q.y < -1e-5 or (q.z < -.5 and p.z > .06) else lin('#131211'))
    lathe('lampBulb', [(0, -.0255), (.0110, -.0240), (.0195, -.0170), (.0225, -.0060), (.0215, .0040), (.0150, .0170), (.0125, .0260), (.0125, .0400)], 'ceramicW', (0, 0, .0660), 20, parent=M, bake='V', tint='#fff1d8')
    top = M @ Vector((0, 0, .0960)); a = at(*J)
    turned('lampStem', top, top + (M.to_3x3() @ Vector((0, 0, 1))) * .010, [(0, .0100), (.6, .0100), (1, .0070)], 'steel', 14); turned('lampNeck', top + (M.to_3x3() @ Vector((0, 0, 1))) * .008, a, [(0, .0050), (1, .0050)], 'blackSteel', 8)
    # The flex runs loose along the arms, tied once, and drops behind the desk
    mid = lambda A, B, t, o: at(A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, o)
    tube('lampLead', curve([M @ Vector((.006, .004, .0970)), top + Vector((0, 0, .026)) + n * .012, mid(E, J, .80, .015), mid(E, J, .45, .014) - Vector((0, 0, .016)), mid(E, J, .10, .016) + Vector((0, 0, .004)), at(E[0] - .030, E[1] + .020, .016), at(E[0] - .040, E[1] - .040, .014), mid(S, E, .62, .017) - d * .022, mid(S, E, .22, .015) - d * .014, c + Vector((-.026, .018, .060)), c + Vector((-.070, .060, .0200)), c + Vector((-.092, .086, .0026)), c + Vector((-.070, .128, .0026)), c + Vector((-.052, .1530, .0015)), c + Vector((-.050, .1558, -.030))], 68), .0021, 'black', 6, bake='V', smooth=80)
    flex(c + Vector((-.050, .1558, -.030)), 0)


def build():
    boards(); shelves(); pins(); rail_tools(); lamp()
