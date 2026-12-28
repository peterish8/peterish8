"""The room itself: walls, floor, ceiling, the concrete feature wall, window, door, blind, curtain, radiator and rug.
Large planes are laid out as single clean charts of the light map ('own' = 1, 'uvL' in metres), so nothing blotchy can show on them."""
import bpy, bmesh, math, random, json, os
import numpy as np
from mathutils import Vector, Matrix
from lib import *
import lib
from room import W, D, H, WY0, WY1, WZ0, WZ1, wob, tone, bar, surround, slat_box, leaf

X0, X1, Y0, Y1 = -W / 2, W / 2, -D / 2, D / 2
BORDER, DROP = .20, .07                         # the dropped edge of the ceiling
DOOR = (-1.92, -1.06, 2.06)                     # its two sides and its height
PANEL = dict(x=.52, z=2.44, t=.05)              # the concrete: left edge, top, how far it stands off the wall
SOLID = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../sculta/shell.json')))


def steps(a, b, step, *cuts):
    """a..b divided no wider than step, with a line at each of cuts."""
    q = sorted({round(v, 5) for v in (a, b, *cuts) if a - 1e-6 <= v <= b + 1e-6}); o = []
    for p, r in zip(q, q[1:]):
        n = max(1, math.ceil((r - p) / step - 1e-6)); o += [p + (r - p) * i / n for i in range(n)]
    return o + [q[-1]]


def plane(name, at, eu, ev, U, V, mat, holes=(), uv=None, turn=False, **k):
    """A flat sheet: point (u, v) lies at `at` + eu u + ev v and the sheet looks along eu x ev. holes are (u0, u1, v0, v1)."""
    at, eu, ev = Vector(at), Vector(eu), Vector(ev)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); lu = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own'); at_ = {}
    def vert(i, j):
        if (i, j) not in at_:
            at_[i, j] = bm.verts.new(at + eu * U[i] + ev * V[j])
        return at_[i, j]
    uv = uv or ((lambda u, v: (v, u)) if turn else (lambda u, v: (u, v)))
    for i in range(len(U) - 1):
        for j in range(len(V) - 1):
            a, b = (U[i] + U[i + 1]) / 2, (V[j] + V[j + 1]) / 2
            if any(h[0] < a < h[1] and h[2] < b < h[3] for h in holes):
                continue
            f = bm.faces.new((vert(i, j), vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1))); f[own] = 1
            for lp, (p, q) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = uv(U[p], V[q]); lp[lu].uv = (U[p], V[q])
    bm.normal_update()
    return make(name, bm, mat, uv=None, recalc=False, **k)


def sculpted(name, part, mat, M, **k):
    """A solid from sculta-shell.mjs, in millimetres, set down by M."""
    bm = bmesh.new(); q = SOLID[part]; v = [bm.verts.new(Vector(p) * .001) for p in q['v']]
    for f in q['f']:
        if len(set(f)) > 2:
            try: bm.faces.new([v[i] for i in f])
            except ValueError: pass
    bm.normal_update()
    return make(name, bm, mat, parent=M, smooth=42, **k)


def facing_room(y_, x_=0, z_=0):
    """Axes for things fixed to the front wall: their z points into the room, their y up."""
    return Matrix.Translation((x_, y_, z_)) @ Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


# ---------------------------------------------------------------- floor
def floor():
    """Honed limestone, laid tile by tile. The texture holds four tiles; each one laid here is turned or mirrored so that no neighbours match."""
    r = random.Random(41); T = .90
    xs = [X0 - .02] + [i * T for i in range(-2, 3)] + [X1 + .02]; ys = [Y0 - .02] + [(j - 1.5) * T for j in range(4)] + [Y1 + .02]
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); lu = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own'); col = bm.loops.layers.float_color.new('lay'); at, laid = {}, {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            near = [laid[k] for k in ((i - 1, j), (i, j - 1), (i - 1, j - 1), (i - 1, j + 1)) if k in laid]
            while True:
                q = (r.choice((0, 1, 1, 2, 3, 3)), r.randrange(4), r.random() < .5)
                if all(q[0] != n[0] for n in near[:2]) and q not in near:
                    break
            laid[i, j] = q; cell, turn, flip = q; g = 1 + r.gauss(0, .030); sh = (min(1, .93 * g), min(1, .93 * g * (1 + r.gauss(0, .006))), min(1, .93 * g * (1 + r.gauss(0, .012))))
            # A cut tile keeps its corner in the room's grid
            ox = xs[i] if i else xs[1] - T; oy = ys[j] if j else ys[1] - T
            U, V = steps(xs[i], xs[i + 1], .31), steps(ys[j], ys[j + 1], .31)
            for a in range(len(U) - 1):
                for b in range(len(V) - 1):
                    c = [(U[a], V[b]), (U[a + 1], V[b]), (U[a + 1], V[b + 1]), (U[a], V[b + 1])]
                    for p in c:
                        k = (round(p[0], 4), round(p[1], 4))
                        if k not in at: at[k] = bm.verts.new((*p, 0))
                    f = bm.faces.new([at[round(p[0], 4), round(p[1], 4)] for p in c]); f[own] = 1
                    for lp, p in zip(f.loops, c):
                        s, t = (p[0] - ox) / T, (p[1] - oy) / T
                        for _ in range(turn): s, t = t, 1 - s
                        if flip: s = 1 - s
                        lp[l].uv = ((cell % 2 + s) * T, (cell // 2 + t) * T); lp[lu].uv = p; lp[col] = (*sh, 1)
    bm.normal_update()
    me = make('floor', bm, 'floor', uv=None, recalc=False).data; q = np.empty(len(me.loops) * 4, np.float32); me.color_attributes['lay'].data.foreach_get('color', q)
    me.color_attributes['col'].data.foreach_set('color', q); me.color_attributes.remove(me.color_attributes['lay'])


# ---------------------------------------------------------------- walls
def walls():
    """Warm charcoal limewash, rubbed smooth. The slow drift of tone over a whole wall is here: a whisper, so that it never looks like dirt."""
    def drift(P):
        a = .5 + .5 * np.clip(.62 * wob(P, .42, 21) + .38 * wob(P, 1.05, 22), -1, 1)
        return .955 + .045 * a
    st = .24; p = PANEL
    U, V = steps(X0, X1, st, p['x'] + .10, X1 - .10), steps(0, H, st, p['z'] - .10)
    tone(plane('wallBack', (0, Y1, 0), (1, 0, 0), (0, 0, 1), U, V, 'wall', [(p['x'] + .10, X1 - .10, 0, p['z'] - .10)]), drift)       # not where the concrete hides it
    tone(plane('wallRight', (X1, 0, 0), (0, -1, 0), (0, 0, 1), steps(-Y1, -Y0, st), steps(0, H, st), 'wall'), drift)
    tone(plane('wallFront', (0, Y0, 0), (-1, 0, 0), (0, 0, 1), steps(-X1, -X0, st, -DOOR[1] + .01, -DOOR[0] - .01, 2.03), steps(0, H, st, 2.05), 'wall', [(-DOOR[1] + .01, -DOOR[0] - .01, 0, 2.05), (2.03, 2.5, 0, 9)]), drift)
    tone(plane('wallLeft', (X0, 0, 0), (0, 1, 0), (0, 0, 1), steps(Y0, Y1, st, -.91, WY0, WY1), steps(0, H, st, WZ0, WZ1), 'wall', [(WY0, WY1, WZ0, WZ1), (Y0, -.91, 0, 9)]), drift)
    # A slim skirting, painted in with the walls
    prof = [(-.0125, 0), (-.0125, .0655), (-.0118, .0682), (-.0100, .0695), (0, .0695)]
    for nm, a, b, loc, rz in (('back0', X0, -.44, (0, Y1), 0), ('back1', -.30, p['x'], (0, Y1), 0), ('right', Y0, Y1 - p['t'], (X1, 0), -math.pi / 2), ('left', -.90, Y1, (X0, 0), math.pi / 2), ('front', DOOR[1] + .062, .45, (0, Y0), math.pi)):
        c = (a + b) / 2; at = (c, loc[1], 0) if loc[0] == 0 else (loc[0], c, 0)
        trim('skirt_' + nm, prof, b - a, 'charcoal', at, (0, 0, rz))


def slats():
    """Walnut battens on black felt behind the reading corner, turning the corner to the door."""
    r = random.Random(64); top = H - DROP; pitch, w, t = .0440, .0290, .0190; e = .0028
    zs = steps(0, top, .215)
    def batten(M, z0=0):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); ou, ov = r.random() * 3, r.random() * 3
        pr = [(-w / 2, 0), (-w / 2, t - e), (-w / 2 + e, t), (w / 2 - e, t), (w / 2, t - e), (w / 2, 0)]; run = [0]
        for a, b in zip(pr, pr[1:]): run.append(run[-1] + math.dist(a, b))
        g = [[bm.verts.new((a, -b, z)) for a, b in pr] for z in zs]
        for i in range(len(zs) - 1):
            for j in range(5):
                f = bm.faces.new((g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]))
                for lp, (p, q) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))): lp[l].uv = (zs[p] + ou, run[q] + ov)
        bm.normal_update(); k = r.uniform(.78, 1)
        make('batten', bm, 'walnut', parent=M, uv=None, recalc=False, smooth=20, bake='V', tint=(k, k * r.uniform(.96, 1), k * r.uniform(.92, 1)))
    n = int((-.90 - Y0 - .018) / pitch)
    for i in range(n):
        batten(Matrix.Translation((X0 + .003, Y0 + .030 + i * pitch, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z'))
    m = int((DOOR[0] - .066 - X0 - .03) / pitch)
    for i in range(m):
        batten(Matrix.Translation((X0 + .046 + i * pitch, Y0 + .003, 0)) @ Matrix.Rotation(math.pi, 4, 'Z'))
    plane('felt', (X0 + .002, 0, 0), (0, 1, 0), (0, 0, 1), steps(Y0, -.905, .11), steps(0, top, .43), 'absDark', bake='V', tint='#8a8a8a')
    plane('felt', (0, Y0 + .002, 0), (-1, 0, 0), (0, 0, 1), steps(-DOOR[0] + .062, -X0, .11), steps(0, top, .43), 'absDark', bake='V', tint='#8a8a8a')
    # A closing strip where the battens stop
    bar('battenEnd', (.024, .012, top), (X0 + .012, Y0 + .030 + n * pitch - .004, top / 2), 'charcoal', .22, .0015, 1, bake='V', grain='z')


# ---------------------------------------------------------------- ceiling
SLOTS = ((-1.5, 1.7, .95), (-1.5, 1.7, -.70))
SPOTS = ((-1.10, .95, (-.05, .52, -.86)), (.14, .95, (0, .62, -.80)), (1.42, .95, (.05, .60, -.80)), (-1.10, -.70, (-.50, -.38, -.80)), (.10, -.70, (-.05, .20, -.98)), (1.42, -.70, (.05, -.60, -.80)))

WASH = dict(x=1.88, y=(-.76, -.04, .68, 1.40), aim=1.74)      # the rail in front of the poster wall: how far out, where its heads sit, how low they look


def ceiling():
    """A pale field inside a dropped charcoal border, with two black slots for the spots."""
    z = H - DROP; bx, by = X1 - BORDER, Y1 - BORDER; sw = .070
    cut = [(a, b, -y - sw, -y + sw) for a, b, y in SLOTS]
    U = steps(-bx - .01, bx + .01, .30, *[q for a, b, _ in SLOTS for q in (a, b)]); V = steps(-by - .01, by + .01, .30, *[q for c in cut for q in c[2:]])
    tone(plane('ceiling', (0, 0, H), (1, 0, 0), (0, -1, 0), U, V, 'ceiling', cut), lambda P: 1 - .018 * (1 + wob(P, .5, 3)))
    U, V = steps(X0, X1, .30, -bx, bx), steps(Y0, Y1, .30, -by, by)
    plane('border', (0, 0, z), (1, 0, 0), (0, -1, 0), U, V, 'charcoal', [(-bx, bx, -by, by)])
    for nm, at, eu, L in (('back', (0, by, z), (1, 0, 0), bx), ('front', (0, -by, z), (-1, 0, 0), bx), ('right', (bx, 0, z), (0, -1, 0), by), ('left', (-bx, 0, z), (0, 1, 0), by)):
        plane('fascia_' + nm, at, eu, (0, 0, 1), steps(-L, L, .12), [0, DROP / 2, DROP], 'charcoal', bake='V')      # too low for the light map: a row of its texels would straddle the edge
    dp = .088
    for a, b, y in SLOTS:
        # The box above the ceiling, open below, with a thin black edge laid on the plaster
        k = dict(mat='steelBlack', bake='V'); S_ = steps(a, b, .16)
        plane('slotTop', (0, y, H + dp), (1, 0, 0), (0, -1, 0), S_, [-sw, sw], **k)
        plane('slotSide', (0, y + sw, H), (1, 0, 0), (0, 0, 1), S_, [0, dp], **k); plane('slotSide', (0, y - sw, H), (-1, 0, 0), (0, 0, 1), [-q for q in reversed(S_)], [0, dp], **k)
        plane('slotEnd', (b, y, H), (0, -1, 0), (0, 0, 1), [-sw, sw], [0, dp], **k); plane('slotEnd', (a, y, H), (0, 1, 0), (0, 0, 1), [-sw, sw], [0, dp], **k)
        for s in (-1, 1):
            bar('slotEdge', (b - a + .020, .010, .0030), ((a + b) / 2, y + s * (sw + .005), H - .0014), 'steelBlack', .20, .0008, 1, bake='V'); box('slotEdge', (.010, 2 * sw, .0030), ((a + b) / 2 + s * ((b - a) / 2 + .005), y, H - .0014), 'steelBlack', .0008, 1, bake='V')
        bar('slotRail', (b - a - .04, .020, .010), ((a + b) / 2, y, H + dp - .006), 'steelBlack', .16, .002, 1, bake='V')
    for x, y, d in SPOTS: can(Vector((x, y, H + .012)), Vector(d), H + .082)
    wash()


def can(c, d, top, k=1.0):
    """A turned black can on a yoke: ring, baffle, deep-set lens, swung to what it lights. The yoke hangs from top."""
    d = d.normalized(); M = Matrix.Translation(c) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((k, k, k, 1))
    lathe('spotCan', [(0, -.034), (.022, -.034), (.0295, -.031), (.0330, -.026), (.0335, .0320), (.0325, .0350), (.0300, .0355), (.0282, .0345), (.0262, .0200), (.0250, .0196), (.0236, .0110)], 'steelBlack', (0, 0, 0), 28, parent=M, bake='V')
    lathe('spotLens', [(0, .0140), (.0120, .0132), (.0238, .0108)], 'absLight', (0, 0, 0), 22, parent=M, bake='N', live='spotGlow')
    side = d.cross(Vector((0, 0, 1))); side = side.normalized() if side.length > .05 else Vector((1, 0, 0)); u = lambda a, z: c + side * a * k + Vector((0, 0, z * (top - c.z)))
    up = curve([u(.0355, 0), u(.0385, .457), u(.024, .943), u(0, 1), u(-.024, .943), u(-.0385, .457), u(-.0355, 0)], 16)
    tube('spotYoke', up, .0030, 'steelBlack', 6, bake='V', smooth=75)
    for s in (-1, 1): tube('spotPin', [c + side * s * .0325 * k, c + side * s * .0425 * k], .0052, 'steelBlack', 10, bake='V', smooth=60)
    lib.spots.append((tuple(c + d * .0375 * k), tuple(d)))


def wash():
    """A slim black rail on the ceiling along the poster wall. Its small heads lean over and wash the pictures from top to bottom."""
    x, a, b, t = WASH['x'], WASH['y'][0] - .26, WASH['y'][-1] + .26, .022; mid, L = (a + b) / 2, b - a
    bar('washRail', (.030, L, t), (x, mid, H - t / 2 - .0002), 'steelBlack', .16, .0015, 1, bake='V', grain='y')
    for s in (-1, 1): bar('washLip', (.0035, L - .03, .0024), (x + s * .0085, mid, H - t - .0010), 'steelBlack', .16, .0004, 1, bake='V', grain='y')      # the two lips of the open track
    for y in (a, b): box('washEnd', (.0325, .012, t + .002), (x, y, H - t / 2 - .0012), 'steelBlack', .002, 1, bake='V')
    for y in WASH['y']:
        box('washFoot', (.024, .062, .014), (x, y, H - t - .0078), 'steelBlack', .002, 2, bake='V'); tube('washStem', [(x, y, H - t - .012), (x, y, H - t - .030)], .0050, 'steelBlack', 10, bake='V', smooth=60)
        c = Vector((x, y, H - t - .092)); can(c, Vector((X1 - .02, y, WASH['aim'])) - c, H - t - .028, .84)


# ---------------------------------------------------------------- the concrete
LINE = .011                                     # how much of the LED profile shows beside the concrete


def concrete():
    """One cast panel, 50 mm proud, with the LED profile standing out behind its left and top edges. The light map sees it flat; tie holes are real."""
    xl, zt, t = PANEL['x'], PANEL['z'], PANEL['t']; y = Y1 - t; r = .0055; zb = round(zt - 1.98, 5)          # the painting reaches from zt down to zb
    ties = [(xl + a, zt - b) for a in (.33, .99, 1.65) for b in (.31, 1.30)] + [(xl + .33, .15)]
    q = .032                                                       # half the square that each tie hole sits in
    X = steps(xl + r, X1, .20, *[v for a, _ in ties for v in (a - q, a + q)]); Z = steps(0, zt - r, .20, zb, *[v for _, b in ties for v in (b - q, b + q)])
    art = lambda x, z: ((x - xl) / 1.98, (z - zb) / 1.98); raw = lambda x, z: (x - xl, z - zb)
    # The edge: a small round, then 24 mm of return, then nothing: the slot
    ring = [(0, 0)] + [(r * math.sin(a), r * (1 - math.cos(a))) for a in (math.pi / 8, math.pi / 4, 3 * math.pi / 8, math.pi / 2)] + [(r, .024)]
    run = [0]
    for a, b in zip(ring, ring[1:]): run.append(run[-1] + math.dist(a, b))
    for name, mat, uv, lo, hi in (('concrete', 'graffiti', art, zb, 9), ('concreteLow', 'concrete', raw, 0, zb)):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); lu = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own'); sh = bm.verts.layers.float.new('shade'); at = {}
        def vert(x, z, d=0, s=1):
            k = (round(x, 5), round(z, 5), round(d, 5))
            if k not in at: at[k] = bm.verts.new((x, y + d, z)); at[k][sh] = s
            return at[k]
        def quad(P, L=None, A=None):
            f = bm.faces.new([vert(*p) for p in P]); f[own] = 1
            for lp, p, m, a in zip(f.loops, P, L or P, A or P): lp[lu].uv = m[:2]; lp[l].uv = uv(*a[:2])
        Zs = [z for z in Z if lo - 1e-6 <= z <= hi]
        for a, b in zip(X, X[1:]):
            for c, d in zip(Zs, Zs[1:]):
                h = [v for v in ties if a < v[0] < b and c < v[1] < d]
                if not h:
                    quad([(a, c), (b, c), (b, d), (a, d)]); continue
                # A tie hole: the mark of its cone, then the plug set back inside it
                hx, hz = h[0]; n = 24; ang = [math.pi / 4 + 2 * math.pi * i / n for i in range(n)]
                rows = [[(hx + rr * math.cos(a_), hz + rr * math.sin(a_), dd, s_) for a_ in ang] for rr, dd, s_ in ((.0165, 0, .97), (.0150, .0009, .80), (.0128, .0135, .42), (.0090, .0138, .38))]
                # Four pieces, one to a side, so that the flat round the hole stays joined to the wall
                for i, (p0, p1) in enumerate((((b, d), (a, d)), ((a, d), (a, c)), ((a, c), (b, c)), ((b, c), (b, d)))):
                    quad([p0, p1] + [rows[0][(6 * i + m) % n] for m in range(6, -1, -1)])
                for A, B in zip(rows, rows[1:]):
                    for i in range(n):
                        j = (i + 1) % n; quad([A[i], A[j], B[j], B[i]][::-1])
                f = bm.faces.new([vert(*p) for p in rows[-1]]); f[own] = 1
                for lp in f.loops: p = lp.vert.co; lp[lu].uv = (p.x, p.z); lp[l].uv = uv(p.x, p.z)
        for (o0, d0), (o1, d1), s0, s1 in zip(ring, ring[1:], run, run[1:]):
            # Left return, mitred into the top one
            zz = lambda z, o: z + o if abs(z - (zt - r)) < 1e-6 else z
            for c, d in zip(Zs, Zs[1:]):
                quad([(xl + r - o1, zz(c, o1), d1), (xl + r - o0, zz(c, o0), d0), (xl + r - o0, zz(d, o0), d0), (xl + r - o1, zz(d, o1), d1)], [(xl + r - s1, zz(c, 0)), (xl + r - s0, zz(c, 0)), (xl + r - s0, d), (xl + r - s1, d)], [(xl + s1, c), (xl + s0, c), (xl + s0, d), (xl + s1, d)])
            if hi > 5:
                xx = lambda x, o: x - o if abs(x - (xl + r)) < 1e-6 else x
                for a, b in zip(X, X[1:]):
                    quad([(xx(a, o0), zt - r + o0, d0), (xx(b, o0), zt - r + o0, d0), (xx(b, o1), zt - r + o1, d1), (xx(a, o1), zt - r + o1, d1)], [(a, zt - r + s0), (b, zt - r + s0), (b, zt - r + s1), (a, zt - r + s1)], [(a, zt - s0 - .002), (b, zt - s0 - .002), (b, zt - s1 - .002), (a, zt - s1 - .002)])
        bm.normal_update(); bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.normal.y > .02 or (abs(f.normal.y) <= .02 and (f.normal.x > .5 or f.normal.z < -.5))])
        make(name, bm, mat, uv=None, recalc=False, smooth=50)
    # The light: a milky profile let in behind the edge. A finger's breadth of it stands out past the concrete, so the line itself is
    # seen from the front, and its side washes the wall
    w, yf = LINE, Y1 - .0420; k = dict(bake='N', live='ledHalo'); bm = bmesh.new(); r_ = .0035
    pr = [(-.012, 0), (w - r_, 0), (w - r_ * .3, r_ * .3), (w, r_), (w, .0415)]                          # (out past the edge, back towards the wall)
    P = [[(xl - o, yf + d, 0) for o, d in pr], [(xl - o, yf + d, zt + o) for o, d in pr], [(X1, yf + d, zt + o) for o, d in pr]]
    for A, B, n in ((P[0], P[1], 8), (P[1], P[2], 7)):
        g = [[bm.verts.new(Vector(a).lerp(Vector(b), i / n)) for a, b in zip(A, B)] for i in range(n + 1)]
        for p, q in zip(g, g[1:]):
            for i in range(len(pr) - 1): bm.faces.new((p[i], q[i], q[i + 1], p[i + 1]))
    bm.normal_update()
    if sum(f.normal.y * f.calc_area() for f in bm.faces) > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    make('haloLine', bm, 'absLight', recalc=False, smooth=60, **k)
    ye = Y1 - .016
    lib.halo.append(((xl - w - .002, ye, .02), (xl - w - .002, ye, zt + w), (-1, .25, 0))); lib.halo.append(((xl - w, ye, zt + w + .002), (X1 - .01, ye, zt + w + .002), (0, .25, 1)))


def upright(solid):
    """The walnut upright that ends the desk nook: two boards and a shadow line between them."""
    a, b, d, top = -.44, -.30, .262, H - DROP
    for x0, x1, dd in ((a, a + .0275, d), (b - .0275, b, d), (a + .0275, b - .0275, d - .008)):
        bm = cube(x1 - x0, dd, top, .0022 if dd == d else .0008, 2 if dd == d else 1)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 2], cuts=9, use_grid_fill=True)
        make('upright', bm, 'walnut', ((x0 + x1) / 2, Y1 - dd / 2, top / 2), grain='z', tint=(.93, .93, .93) if dd == d else (.80, .79, .78))
    solid('upright', a, b, Y1 - d, Y1, 0, top)


# ---------------------------------------------------------------- door
def door():
    """A flush walnut door in a flat charcoal lining, with a black lever."""
    a, b, h = DOOR; cx, w = (a + b) / 2, b - a; fy = Y0 + .014
    g = .0030; e = .0016                                        # the gap round the leaf, and its eased edge
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); lu = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own'); sh = bm.verts.layers.float.new('shade'); at = {}
    X, Z = steps(a + g + e, b - g - e, .15), steps(.008 + e, h - g - e, .17)
    X, Z = [X[0] - e] + X + [X[-1] + e], [Z[0] - e] + Z + [Z[-1] + e]
    def vert(i, j):
        if (i, j) not in at:
            rim = i in (0, len(X) - 1) or j in (0, len(Z) - 1); v = at[i, j] = bm.verts.new((X[i], fy - (e if rim else 0), Z[j])); v[sh] = .55 if rim else 1
        return at[i, j]
    for i in range(len(X) - 1):
        for j in range(len(Z) - 1):
            f = bm.faces.new((vert(i + 1, j), vert(i, j), vert(i, j + 1), vert(i + 1, j + 1))); f[own] = 1
            for lp, (p, q) in zip(f.loops, ((i + 1, j), (i, j), (i, j + 1), (i + 1, j + 1))): lp[l].uv = (Z[q] * .92 + .13, X[p] * 1.0 + 3.02); lp[lu].uv = (X[p], Z[q])
    bm.normal_update()
    make('doorLeaf', bm, 'walnut', uv=None, recalc=False, smooth=50)
    plane('doorRebate', (0, Y0 + .001, 0), (-1, 0, 0), (0, 0, 1), [-b - .002, -b + .02, -a - .02, -a + .002], [0, .03, h - .02, h + .002], 'steelBlack', [(-b + .02, -a - .02, .03, h - .02)], bake='V')
    bar('threshold', (w - .002, .070, .0070), (cx, Y0 + .037, .0036), 'bronze', .12, .0030, 2, bake='V')
    # Lining: square, flat, mitred at the head
    lw, lt = .060, .024; pr = [(0, -lw / 2), (-lt + .002, -lw / 2), (-lt, -lw / 2 + .002), (-lt, lw / 2 - .002), (-lt + .002, lw / 2), (0, lw / 2)]
    trim('liningTop', pr, w + 2 * lw, 'charcoal', (cx, Y0, h + lw / 2), (0, 0, math.pi))
    for s in (-1, 1):
        trim('liningSide', pr, h, 'charcoal', (cx + s * (w + lw) / 2, Y0, h / 2), (0, math.pi / 2, math.pi) if s < 0 else (0, -math.pi / 2, math.pi), ends=())
    # Lever on a round rose; the thumb turn of a bathroom lock would be wrong here, so a plain key plate below
    kx, kz = b - .066, 1.0; M = facing_room(fy, kx, kz)
    lathe('leverRose', [(.0095, .0090), (.0235, .0090), (.0256, .0080), (.0262, .0060), (.0262, 0)], 'steelBlack', (0, 0, 0), 40, parent=M, bake='V')
    sculpted('lever', 'lever', 'steelBlack', M @ Matrix.Translation((0, 0, .028)) @ Matrix.Rotation(math.pi, 4, 'Z'), bake='V', live='mvKnob'); lib.pivot('mvKnob', (kx, fy, kz))
    N_ = facing_room(fy, kx, kz - .085)
    lathe('keyRose', [(0, .0052), (.0205, .0052), (.0230, .0040), (.0236, .0020), (.0236, 0)], 'steelBlack', (0, 0, 0), 36, parent=N_, bake='V')
    lathe('keyDrum', [(0, .0068), (.0078, .0068), (.0084, .0062), (.0084, .0050)], 'steel', (0, 0, 0), 20, parent=N_, bake='V', tint='#9a9a9a'); box('keySlot', (.0016, .0085, .0006), (0, 0, .0070), 'black', 0, 1, parent=N_, bake='V')
    # Two slim hinges, and a stop on the floor
    for z in (.30, 1.78):
        tube('hinge', [(a + .0010, fy + .0045, z - .050), (a + .0010, fy + .0045, z + .050)], .0062, 'steelBlack', 12, bake='V', smooth=60)
        for q in (-.017, .017): tube('hingeGap', [(a + .0010, fy + .0045, z + q - .0005), (a + .0010, fy + .0045, z + q + .0005)], .0064, 'black', 12, bake='V', smooth=60)
    lathe('doorStop', [(0, .036), (.0120, .036), (.0150, .034), (.0155, .024), (.0135, .022), (.0135, .008), (.0190, .006), (.0200, .002), (.0200, 0)], 'steelBlack', (-1.10, Y0 + .30, 0), 24, bake='V')


# ---------------------------------------------------------------- window
def window():
    """Six casements in a dark bronze frame. The lower right one opens (mvSash)."""
    x = X1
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
    make('reveal', bm, 'charcoal', recalc=False)
    wy, wh = (WY0 + WY1) / 2, WZ1 - WZ0
    wd = WY1 - WY0
    # Sill board and a square casing, mitred at the corners
    bm = cube(.222, wd + .18, .030, .0035, 3)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 1], cuts=15, use_grid_fill=True)
    make('stool', bm, 'charcoal', (X - .043, wy, WZ0 - .003), grain='y')
    cw, ct = .066, .020; pr = [(0, -cw / 2), (-ct + .002, -cw / 2), (-ct, -cw / 2 + .002), (-ct, cw / 2 - .002), (-ct + .002, cw / 2), (0, cw / 2)]
    trim('caseTop', pr, wd + 2 * cw, 'charcoal', (X, wy, WZ1 + cw / 2), (0, 0, math.pi / 2)); trim('caseFoot', pr, wd + 2 * cw, 'charcoal', (X, wy, WZ0 - .018 - cw / 2), (0, 0, math.pi / 2))
    for s in (-1, 1):
        trim('caseSide', pr, wh - .012, 'charcoal', (X, wy + s * (wd + cw) / 2, WZ0 + wh / 2 + .006), (0, s * math.pi / 2, math.pi / 2), ends=())
    fx = X - t + .045
    # The bars keep their light at their corners: their eased edges are narrower than a texel of the light map and came out as dashes
    k = dict(bake='V')
    for s in (-1, 1):
        bar('jamb', (.07, .045, wh), (fx, wy + s * (wd / 2 - .022), WZ0 + wh / 2), 'bronze', .07, .003, 2, grain='z', **k)
    bar('head', (.066, wd - .089, .045), (fx, wy, WZ1 - .022), 'bronze', .07, .003, 2, grain='y', **k)
    bar('sillbar', (.066, wd - .089, .04), (fx, wy, WZ0 + .025), 'bronze', .07, .003, 2, grain='y', **k)
    TR = WZ0 + wh * .70
    bar('transom', (.075, wd - .090, .052), (fx, wy, TR), 'bronze', .07, .004, 2, grain='y', **k)
    for s in (-1, 1):
        bar('mullion', (.069, .05, wh - .080), (fx, wy + s * wd / 6, WZ0 + wh / 2), 'bronze', .07, .004, 2, grain='z', **k)
    # A stone sill outside, seen when the casement is open
    bar('stoneSill', (.20, wd + .16, .06), (X - t - .055, wy, WZ0 - .034), 'concrete', .2, .006, 2, bake='V')
    # Casement section: square shoulders, an ovolo towards the room, and a fillet of putty outside
    sec = [(.0030, .0200), (.0250, .0200), (.0262, .0192), (.0268, .0180), (.0298, .0168), (.0322, .0142), (.0336, .0108), (.0340, .0070), (.0340, .0026), (.0330, .0010), (.0272, -.0150), (.0250, -.0200), (.0030, -.0200), (.0015, -.0185), (.0015, .0185)]
    bead = [(-.004, .0100), (.0100, .0100), (.0112, .0112), (.0112, .0165), (.0095, .0205), (.0060, .0225), (-.004, .0225)]
    sx = fx - .012
    cols = [(WY0 + .0445, wy - wd / 6 - .025), (wy - wd / 6 + .025, wy + wd / 6 - .025), (wy + wd / 6 + .025, WY1 - .0445)]
    n_ = 0
    for i, (ya, yb) in enumerate(cols):
        for j, (za, zb) in enumerate(((WZ0 + .045, TR - .026), (TR + .026, WZ1 - .0445))):
            n_ += 1
            k = dict(bake='V', live='mvSash') if (i, j) == (2, 0) else dict(bake='V')
            surround('sash', ya, yb, za, zb, sec, 'bronze', sx, .11, seed=n_, **k)
            # A black gasket holds the pane. (The green edge of the glass is a hair wide: from the room it only ever showed as dashes)
            surround('gasket', ya, yb, za, zb, [(.0334, .0036), (.0378, .0028)], 'steelBlack', sx, .11, 0, n_, False, **k)
            surround('bead', ya, yb, za, zb, bead, 'bronze', sx, .14, seed=n_ + 7, bake='V')
            # A slim black handle on the side casements, a peg stay along the bottom rail
            face = sx + .0200
            if i != 1 and j == 0:
                h_ = (ya + .0172) if i == 2 else (yb - .0172); zh = za + (zb - za) * .46
                box('gripPlate', (.0034, .0190, .0620), (face + .0015, h_, zh), 'steelBlack', .0015, 2, **k)
                sculpted('grip', 'grip', 'steelBlack', Matrix.Translation((face + .012, h_, zh + .006)) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))), **k)
            L = .24 if j == 0 else .17
            hs = -1 if i != 0 else 1                       # the stay hangs from the free end
            yb0 = (ya + .075 if hs < 0 else yb - .075); zt = za + .0170
            bar('stay', (.0026, L, .0105), (face + .0185, yb0 - hs * L / 2, zt), 'steelBlack', .06, .0008, 1, **k)
            box('stayFoot', (.0190, .0140, .0100), (face + .0090, yb0 + hs * .002, zt), 'steelBlack', .002, 1, **k)
            for q in range(5):
                lathe('stayHole', [(0, .0002), (.0024, .0001)], 'black', (face + .0199, yb0 - hs * (.07 + q * (L - .10) / 4), zt), 8, (0, math.pi / 2, 0), **k)
            tube('stayPeg', [(face + .0185, yb0 - hs * (.07 + (L - .10) / 4 * 2), za - .001), (face + .0185, yb0 - hs * (.07 + (L - .10) / 4 * 2), zt + .012)], .0026, 'steelBlack', 8, smooth=75, bake='V')
    pivot('mvSash', (sx - .020, cols[2][1] - .0015, (WZ0 + TR) / 2))
    # The opening casement hangs on two hinges outside
    for z_ in (WZ0 + .20, TR - .18):
        tube('sashPin', [(sx - .022, cols[2][1] - .0010, z_ - .035), (sx - .022, cols[2][1] - .0010, z_ + .035)], .0045, 'steelBlack', 8, smooth=75, bake='V')
    sill_things(X)


def sill_things(X):
    """Two finds on the window sill, clear of the blind: a succulent in a cast pot, a brown bottle with a dried stem."""
    top = WZ0 + .0121; r_ = random.Random(77)
    c = Vector((X + .034, WY0 + .40, top))
    lathe('sillPot', [(0, 0), (.0300, 0), (.0315, .0015), (.0325, .0560), (.0315, .0580), (.0290, .0580), (.0280, .0565), (.0278, .0490), (0, .0490)], 'concrete', c, 36, bake='V')
    lathe('sillSoil', [(0, .0525), (.0284, .0505)], 'soil', c, 20, bake='V')
    for ring, (n, el, L) in enumerate(((8, .12, .034), (8, .48, .031), (6, .85, .026), (4, 1.20, .019))):
        for i in range(n):
            m = Matrix.Translation(c + Vector((0, 0, .056 + ring * .002))) @ Matrix.Rotation(2 * math.pi * (i + ring * .5) / n + r_.uniform(-.12, .12), 4, 'Z') @ Matrix.Rotation(el + r_.uniform(-.08, .08), 4, 'X')
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=7, v_segments=6, radius=1); L_ = L * r_.uniform(.9, 1.1)
            for v in bm.verts:
                t = v.co.y * .5 + .5
                v.co = Vector((v.co.x * .0088 * (.35 + 1.05 * math.sin(math.pi * min(1, t * .70 + .10))) * (1 - .85 * max(0, t - .80) / .20), t * L_, v.co.z * .0038 + .012 * t * t))
            bm.normal_update()
            o = make('succ', bm, 'leaf', parent=m, bake='V', smooth=80, tint=['#6f8a5e', '#7a966a', '#88a478', '#99b38a'][ring]); q = o.data.color_attributes['col'].data
            for lp in o.data.loops:
                if o.data.vertices[lp.vertex_index].co.y > L_ * .86: q[lp.index].color = (*lin('#b0705a'), 1)         # tips reddened by the sun
    b = Vector((X + .034, WY1 - .37, top))
    lathe('bottle', [(0, .003), (.018, .0015), (.0235, 0), (.0262, .0040), (.0268, .012), (.0268, .070), (.0255, .080), (.0190, .091), (.0125, .100), (.0105, .110), (.0102, .134), (.0125, .1355), (.0128, .1420), (.0112, .1440), (.0088, .1435), (.0082, .134), (.0082, .110)], 'gloss', b, 36, bake='V', tint='#4a2512')
    stem = curve([b + Vector((0, 0, .02)), b + Vector((.004, .002, .14)), b + Vector((.010, .018, .235)), b + Vector((.006, .050, .315))], 22)
    tube('stem', stem, .0011, 'leaf', 5, bake='V', tint='#a88a55', sway=.003, sway0=1.02)
    for i in range(9, 23):
        for s in (-1, 1):
            m = Matrix.Translation(stem[i]) @ Matrix.Rotation(s * 1.2 + r_.uniform(-.5, .5) + i, 4, 'Z') @ Matrix.Rotation(r_.uniform(.5, 1.0), 4, 'X')
            leaf('dry', r_.uniform(.012, .020), .0065, 'leaf', m, r_.choice(['#b79a62', '#a5814c', '#c7ad78']), .5, .3, 2, sway=.003, sway0=1.02)


def radiator(solid):
    """Column radiator under the window, painted in with the wall. Its valve turns (mvValve)."""
    X = X0
    ry0, n_ = .10, 13
    for i in range(n_):
        c = (X + .115, ry0 + i * .062, 0)
        pts = [(-.045, 0, .12), (-.050, 0, .22), (-.050, 0, .56), (-.030, 0, .635), (0, 0, .655), (.030, 0, .635), (.050, 0, .56), (.050, 0, .22), (.045, 0, .12), (0, 0, .10), (-.045, 0, .12)]
        tube('rad', curve(pts, 30), .0235, 'radiator', 8, c, caps=False, bake='V', smooth=60)
        tube('rad', [(0, 0, .11), (0, 0, .25), (0, 0, .45), (0, 0, .645)], .017, 'radiator', 8, c, caps=False, bake='V', smooth=60)
    for z in (.135, .60):
        tube('radPipe', [(X + .115, ry0 - .03, z), (X + .115, ry0 + n_ * .062 - .03, z)], .019, 'radiator', 10, bake='V')
    for e in (0, n_ - 1):
        for dx in (-.045, .045):
            tube('radLeg', [(X + .115 + dx, ry0 + e * .062, .13), (X + .115 + dx * 1.15, ry0 + e * .062, .002)], .015, 'radiator', 8, bake='V', smooth=60)
    # Plumbing: an angle valve with a turned hand wheel at one end, a capped lockshield at the other, both pipes into the skirting
    rx = X + .115
    ends_ = (ry0 - .030, ry0 + n_ * .062 - .030)
    for e, s in zip(ends_, (-1, 1)):
        v = e + s * .062
        tube('radTail', [(rx, e - s * .004, .135), (rx, v, .135)], .0105, 'steelBlack', 12, bake='V')
        lathe('radNut', [(.0105, -.011), (.0175, -.010), (.0185, -.008), (.0185, .008), (.0175, .010), (.0105, .011)], 'steelBlack', (rx, e + s * .024, .135), 6, (math.pi / 2, 0, 0), bake='V', smooth=20)
        lathe('valveBody', [(.0085, -.050), (.0150, -.049), (.0160, -.034), (.0130, -.030), (.0150, -.016), (.0170, 0), (.0150, .015), (.0125, .019), (.0125, .028), (.0100, .030), (0, .030)], 'steelBlack', (rx, v, .135), 20, bake='V')
        pipe = curve([(rx, v, .087), (rx, v, .070), (rx - .008, v, .058), (rx - .030, v, .0555), (X + .012, v, .0555)], 14)
        tube('radPipe', pipe, .0076, 'steelBlack', 10, caps=False, bake='V')
        # The pipe leaves through the skirting, behind a collar
        lathe('pipeCollar', [(.0080, 0), (.0185, 0), (.0182, .0014), (.0130, .0040), (.0080, .0046)], 'steelBlack', (X + .0125, v, .0555), 24, (0, math.pi / 2, 0), closed=True, bake='V')
    vz, vy = .135 + .028, ends_[0] - .062
    lathe('valveSpindle', [(.0045, 0), (.0045, .012)], 'steelBlack', (rx, vy, vz), 10, bake='V')
    # Scalloped wheel
    bm = bmesh.new(); rings = []
    for rr, zz, k in ((.0070, .000, 0), (.0150, .000, 0), (.0205, .003, .6), (.0225, .009, 1), (.0222, .019, 1), (.0195, .0245, .7), (.0125, .0270, 0), (.0060, .0262, 0)):
        rings.append([bm.verts.new(((rr + .0016 * k * math.cos(8 * a)) * math.cos(a), (rr + .0016 * k * math.cos(8 * a)) * math.sin(a), zz)) for a in [2 * math.pi * i / 40 for i in range(40)]])
    for a, b in zip(rings, rings[1:]):
        for i in range(40):
            j = (i + 1) % 40; bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    make('valveWheel', bm, 'absDark', (rx, vy, vz + .008), bake='V', live='mvValve', smooth=50)
    lathe('valveCap', [(0, .0012), (.0044, .0008), (.0050, -.0006)], 'steelBlack', (rx, vy, vz + .0345), 14, bake='V', live='mvValve')
    box('valveMark', (.0085, .0014, .0006), (rx + .0145, vy, vz + .0352), 'absLight', 0, 1, (0, .12, 0), bake='V', live='mvValve')
    pivot('mvValve', (rx, vy, vz + .008))
    lathe('lockCap', [(.0125, 0), (.0135, .002), (.0125, .026), (.0110, .029), (0, .030)], 'absDark', (rx, ends_[1] + .062, vz), 20, bake='V')
    # Bleed screw in the top of the last section
    lathe('bleed', [(.0085, 0), (.0085, .0050), (.0070, .0065), (.0042, .0065), (.0042, .0100), (0, .0100)], 'steelBlack', (rx, ends_[1] + .018, .600), 14, (-math.pi / 2, 0, 0), bake='V')
    box('bleedKey', (.0040, .0040, .0040), (rx, ends_[1] + .0290, .600), 'steelBlack', .0004, 1, bake='V')
    solid('radiator', X, X + .2, ry0 - .13, ry0 + n_ * .062 + .06, 0, .68)


def blinds():
    """Timber venetian blind. Slats are dynamic, so they are kept apart."""
    n = 27
    wd = WY1 - WY0 - .03
    X = -W / 2 - .035
    wy = (WY0 + WY1) / 2
    # Head rail behind a plain walnut pelmet
    bar('blindHead', (.046, wd - .006, .040), (X - .004, wy, WZ1 - .0215), 'walnut', .1, .002, 1, grain='y', bake='V', tint='#8c8078')
    val = [(0, -.0265), (-.0095, -.0265), (-.0110, -.0250), (-.0110, .0245), (-.0095, .0260), (0, .0260)]
    trim('valance', val, wd + .008, 'walnut', (X + .0195, wy, WZ1 - .0275), (0, 0, math.pi / 2))
    for i in range(n):
        slat_box(f'slat{i:02d}', (.050, wd, .0032), (X, wy, 0), .0012, 1, i)
    slat_box(f'slat{n}', (.052, wd, .016), (X, wy, 0), .004, 2, n)
    # Ladder tapes and lift cords ride on the bottom rail. With the blind up they run on out of sight behind the lintel
    zs = [.007 + .070 * i for i in range(20)]
    for yb in (-.80, -.27, .27, .80):
        for sx, w_ in ((.0168, .0060), (-.0168, .0060)):
            bm = bmesh.new()
            g = [[bm.verts.new((sx + dx, yb + dy * w_, z)) for dx, dy in ((-.0004, -1), (.0006, -1), (.0006, 1), (-.0004, 1))] for z in zs]
            for a, b in zip(g, g[1:]):
                for i in range(4):
                    bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
            make('tape', bm, 'walnut', (X, wy, 0), grain='z', bake='S', slat=n, tint='#6f625a')
        lathe('cordEnd', [(0, -.0135), (.0052, -.0125), (.0060, -.0085), (.0040, -.0075)], 'walnut', (X, wy, 0), 12, bake='S', slat=n).data.transform(Matrix.Translation((0, yb, 0)))
    # Lift cords hang down one side and end in turned acorns; the tilt wand hangs at the other
    cx_ = X + .0315
    for i, (dy, L) in enumerate(((0, .86), (.011, .80))):
        p = [(cx_, WY0 + .155 + dy, WZ1 - .052), (cx_ + .0006, WY0 + .155 + dy * .7, WZ1 - .35), (cx_, WY0 + .155 + dy * (1 + .4 * i), WZ1 - .052 - L)]
        tube('liftCord', curve(p, 9), .0011, 'cloth', 5, smooth=75, tint='#4a443f', bake='V', sway=.004, swayTop=WZ1 - .06)
        lathe('acorn', [(0, .0310), (.0024, .0300), (.0050, .0270), (.0046, .0235), (.0078, .0205), (.0088, .0140), (.0076, .0060), (.0036, .0008), (0, 0)], 'walnut', (cx_, WY0 + .155 + dy * (1 + .4 * i), WZ1 - .052 - L - .026), 16, bake='V', sway=.004, swayTop=WZ1 - .06)
    wx, wy_, wz = X + .0330, WY1 - .165, WZ1 - .058
    tube('wandEye', curve([(X + .022, wy_, wz + .012), (wx - .002, wy_, wz + .012), (wx + .003, wy_, wz + .006), (wx, wy_, wz - .002), (wx - .004, wy_, wz + .003)], 12), .0011, 'steelBlack', 6, smooth=75, bake='V')
    k = dict(bake='V', live='mvWand')
    tube('wandHook', curve([(wx, wy_, wz + .002), (wx + .003, wy_, wz - .005), (wx, wy_, wz - .014)], 6), .0011, 'steelBlack', 6, **k)
    lathe('wandCap', [(0, 0), (.0040, -.0010), (.0050, -.0040), (.0050, -.0160), (.0046, -.0170)], 'steelBlack', (wx, wy_, wz - .012), 12, **k)
    tube('wand', [(wx, wy_, wz - .026 - .056 * i) for i in range(10)], .0046, 'walnut', 6, smooth=25, **k)
    lathe('wandTip', [(.0046, .004), (.0066, 0), (.0072, -.012), (.0062, -.034), (.0040, -.040), (0, -.041)], 'walnut', (wx, wy_, wz - .026 - .504), 16, **k)
    pivot('mvWand', (wx, wy_, wz))


# ---------------------------------------------------------------- cloth
def curtain(solid):
    """One curtain of heavy charcoal linen, drawn back to the front side of the window. It hangs in deep waves from a black track under the
    ceiling's border and just breaks on the floor."""
    X, zt = X0 + .108, H - DROP
    # Track: a black channel, its slot, end stops, and the gliders the tape hangs from
    ta, tb = WY0 - .62, WY1 + .30
    for dx, w, h, dz in ((-.0095, .003, .019, .0095), (.0095, .003, .019, .0095), (0, .022, .003, .0015), (-.0060, .006, .002, .018), (.0060, .006, .002, .018)):
        bar('track', (w, tb - ta, h), (X + dx, (ta + tb) / 2, zt - dz), 'steelBlack', .24, .0004, 1, bake='V', grain='y')
    for y in (ta, tb): box('trackEnd', (.0230, .004, .0205), (X, y, zt - .0100), 'steelBlack', .0008, 1, bake='V')
    # The cloth was hung in curtain_sim.py. Here it gets its tape, its deep hem, turned-back sides and gliders
    q = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'curtain.npz')); g = q['v'].astype(float); wide, long_ = float(q['wide']), float(q['long']); nz, n = g.shape[0] - 1, g.shape[1] - 1
    keep = [0, 1, 3] + list(range(5, nz - 9, 3)) + [nz - 8, nz - 6, nz - 5, nz - 4, nz - 2, nz - 1, nz]; zv = long_ * (1 - np.array(keep) / nz)
    sh = np.ones((len(keep), n + 1)); g = g[keep]
    for a, k, dent in ((1, .92, .0012), (2, .74, -.0010)): sh[a] = k; g[a, :, 0] += dent                              # the tape and its stitching
    h = len(keep) - 6; sh[h] = .78; g[h, :, 0] -= .0012; sh[h + 1:] = .95; g[h + 1:, :, 0] += .0010                        # the hem, two layers deep
    sh *= .90 + .10 * np.clip((g[:, :, 0] - g[:, :, 0].mean(1, keepdims=True)) / .04, -1, 1); sh[:, :4] *= .94; sh[:, -4:] *= .94
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); sl = bm.verts.layers.float.new('shade'); V = [[bm.verts.new(p) for p in row] for row in g]
    for row, a in zip(V, sh):
        for v_, b in zip(row, a): v_[sl] = float(b)
    def quad(vs, uv):
        f = bm.faces.new(vs)
        for lp, t in zip(f.loops, uv): lp[l].uv = t
    for j in range(len(keep) - 1):
        for i in range(n): quad((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]), ((i / n * wide, zv[j]), ((i + 1) / n * wide, zv[j]), ((i + 1) / n * wide, zv[j + 1]), (i / n * wide, zv[j + 1])))
    for e, d in ((0, 1), (n, -1)):
        t_ = g[:, e + d * 2] - g[:, e]; t_ /= np.linalg.norm(t_, axis=1, keepdims=True); o = np.stack([-t_[:, 1], t_[:, 0], t_[:, 2] * 0], 1) * d; o *= -np.sign(o[:, :1] + 1e-9)     # along the cloth, and out of its back
        cols = [[V[j][e] for j in range(len(keep))]]
        for a, b in ((-.0010, .0016), (.0010, .0038), (.020, .0034)):
            row = [bm.verts.new(g[j, e] + t_[j] * a + o[j] * b) for j in range(len(keep))]; cols.append(row)
            for v_ in row: v_[sl] = .85
        for m, (a, b) in enumerate(zip(cols, cols[1:])):
            for j in range(len(keep) - 1):
                f = (a[j], b[j], b[j + 1], a[j + 1]) if d < 0 else (b[j], a[j], a[j + 1], b[j + 1]); quad(f, tuple((m * .006 + .003 * (k in (1, 2)), zv[j + (k > 1)]) for k in range(4)))
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:]); bm.normal_update(); make('curtainF', bm, 'shadeLinen', uv=None, recalc=False, bake='V', smooth=80, sway=.012)
    top = [i for i in range(1, n) if (g[0, i, 0] - g[0, i - 1, 0]) * (g[0, i + 1, 0] - g[0, i, 0]) <= 0]
    for i in top:
        p = g[0, i]; tube('glider', [(X, p[1], zt - .017), (X, p[1], zt - .022), (p[0], p[1], zt - .027)], .0017, 'steelBlack', 5, smooth=75, bake='V')
    solid('curtain', X0, X0 + .17, -.92, -.32, 0, 2.5)


RUG = Matrix.Translation((-.05, -.45, 0)) @ Matrix.Rotation(math.radians(-1.1), 4, 'Z')


def rug():
    """Deep wool pile, 2.9 x 2.0 m, partly under the foot of the bed. Soft rolled edges, slow waves, loose tufts all round."""
    w, d, TH = 2.9, 2.0, .0165; v0 = 1 - 706 / 1024
    uv = lambda x, y: (min(.9985, max(.0015, x / w + .5)), v0 + (1 - v0) * min(.998, max(.002, y / d + .5)))
    edge = lambda x, y: min(w / 2 - abs(x), d / 2 - abs(y))
    r = random.Random(8)
    def out(x, y):
        """No rug is cut dead straight."""
        return x + .0045 * math.sin(y * 3.1 + 1) * (abs(x) / (w / 2)) ** 6 + .0020 * math.sin(y * 17) * (abs(x) / (w / 2)) ** 20, y + .0050 * math.sin(x * 2.3 + .4) * (abs(y) / (d / 2)) ** 6 + .0020 * math.sin(x * 15) * (abs(y) / (d / 2)) ** 20
    def top(x, y):
        e = max(0, edge(x, y)); k = 1 - (1 - min(1, e / .022)) ** 2; free = min(1, e / .12)
        wave = .0016 * math.sin(x * 4.3 + 1) * math.sin(y * 3.7 + .4) + .0012 * math.sin(x * 9.1 + y * 6.2) + .0028 * math.exp(-((x + .42 - .12 * math.sin(y * 2.2)) / .085) ** 2) * math.exp(-((y - .55) / .38) ** 2)
        return TH * (.16 + .84 * math.sqrt(max(0, k))) + (wave + .0012) * free
    def axis(L, st):
        a = [-L / 2 + q for q in (0, .0022, .0070, .0140, .0240, .050)]; m = steps(-L / 2 + .09, L / 2 - .09, st); return a + m + [-q for q in reversed(a)]
    xs, ys = axis(w, .062), axis(d, .062)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); lu = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own')
    V = [[bm.verts.new((*out(x, y), top(x, y))) for y in ys] for x in xs]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            k = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)); f = bm.faces.new([V[a][b] for a, b in k]); f[own] = 1
            for lp, (a, b) in zip(f.loops, k): lp[l].uv = uv(xs[a], ys[b]); lp[lu].uv = (xs[a], ys[b])
    bm.normal_update()
    o = make('rug', bm, 'rugArt', parent=RUG, uv=None, recalc=False, smooth=70)
    tone(o, lambda P: 1 - .035 * (1 + wob(P * np.array([1, 1, 0]), .8, 91)))
    # Tufts that lean out over the edge, each the colour of the print beside it
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); sl = bm.verts.layers.float.new('shade')
    for ax, L, half in ((0, w, d / 2), (1, d, w / 2)):
        for s in (-1, 1):
            for i in range(int(L / .0088)):
                t = -L / 2 + (i + r.random()) * .0088; q = half - r.uniform(.001, .008)
                p = Vector((t, s * q)) if ax == 0 else Vector((s * q, t)); n_ = Vector((r.gauss(0, .45), s)) if ax == 0 else Vector((s, r.gauss(0, .45))); n_.normalize(); side = Vector((-n_.y, n_.x))
                px, py = out(*p); ln = r.uniform(.007, .0155); h = r.uniform(.003, .010); rr = r.uniform(.0017, .0028); c = uv(*p); k_ = r.uniform(.72, 1)
                rings = []
                for f, z, k in ((0, h, 1), (.55, h * 1.05 + .0008, 1.05), (1, max(.0012, h * .35), .40)):
                    m = Vector((px, py)) + n_ * ln * f; rings.append([bm.verts.new((m.x + side.x * rr * k * math.cos(a), m.y + side.y * rr * k * math.cos(a), max(.0004, z + rr * k * math.sin(a)))) for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)])
                    for v in rings[-1]: v[sl] = k_ * (.86 + .14 * f)
                for a, b in zip(rings, rings[1:]):
                    for j in range(3):
                        f = bm.faces.new((a[j], b[j], b[(j + 1) % 3], a[(j + 1) % 3]))
                        for lp, (du, dv) in zip(f.loops, ((0, 0), (.004, 0), (.004, .001), (0, .001))): lp[l].uv = (c[0] + du, c[1] + dv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    make('tufts', bm, 'rugArt', parent=RUG, uv=None, recalc=False, smooth=75, bake='V')


def architecture(solid):
    floor(); walls(); slats(); ceiling(); concrete(); upright(solid); door(); window(); radiator(solid)
