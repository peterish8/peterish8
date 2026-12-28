"""The far side up close: what hangs and stands by the door, the records and hi-fi, the camera, and the magic table.

Everything that people can pick up is a rigid piece: bake='V', live='mv...' and a pivot. Those are listed at the end.
"""
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector, Matrix, Euler, noise
from lib import *
import lib

W, D, H = 5.0, 4.2, 2.65
FRONT = -D / 2
TOP = .816                     # top of the storage
V3 = Vector
T_ = lambda *p: Matrix.Translation(p)
R_ = lambda a, ax: Matrix.Rotation(a, 4, ax)


# ---------- Small modelling helpers ----------
def cuts(bm, step):
    """Split long faces, so light stored at vertices has somewhere to live."""
    for a in range(3):
        c = [v.co[a] for v in bm.verts]; lo, hi = min(c), max(c); n = int(round((hi - lo) / step))
        no = V3((0, 0, 0)); no[a] = 1
        for i in range(1, n):
            p = V3((0, 0, 0)); p[a] = lo + (hi - lo) * i / n
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p, plane_no=no)
    bm.normal_update()
    return bm


def block(name, size, loc, mat, step=.08, bev=.0015, seg=1, rot=(0, 0, 0), **k):
    k.setdefault('bake', 'V')
    o = make(name, cuts(cube(*size, bev, seg), step), mat, loc, rot, **k)
    if mat == 'steel':          # brushed lines at the scale of a small part
        for q in o.data.uv_layers['uv0'].data: q.uv = (q.uv[0] * .6, q.uv[1] * 3.4)
    return o


def recolour(o, f):
    """Multiply each corner's tint by f(place, normal): dirt, rubbing, dye. Places are in the room."""
    me = o.data; M = o.matrix_world; col = me.color_attributes['col'].data
    c = [f(M @ v.co, v.normal) for v in me.vertices]
    for l in me.loops:
        a = col[l.index].color; b = c[l.vertex_index]
        b = b if isinstance(b, (tuple, list)) else (b, b, b)
        col[l.index].color = (a[0] * b[0], a[1] * b[1], a[2] * b[2], 1)
    return o


class Quads:
    """Loose faces gathered into one piece, each with its own picture and colour."""
    def __init__(self):
        self.f = []
    def add(self, pts, uv, col=(1, 1, 1)):
        self.f.append((pts, uv, lin(col) if isinstance(col, str) else col))
    def sheet(self, o, u, v, rect, nu, nv, col=(1, 1, 1)):
        """A flat grid from corner o along u and v."""
        o, u, v = V3(o), V3(u), V3(v)
        for i in range(nu):
            for j in range(nv):
                q = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                self.add([o + u * a / nu + v * b / nv for a, b in q], [(rect[0] + (rect[2] - rect[0]) * a / nu, rect[1] + (rect[3] - rect[1]) * b / nv) for a, b in q], col)
    def done(self, name, mat, **k):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); cols = []
        for pts, uv, c in self.f:
            f = bm.faces.new([bm.verts.new(p) for p in pts])
            for lp, t in zip(f.loops, uv): lp[l].uv = t; cols += [*c, 1]
        bm.normal_update(); k.setdefault('bake', 'V')
        o = make(name, bm, mat, uv=None, recalc=False, **k)
        o.data.color_attributes['col'].data.foreach_set('color', cols)
        return o


def blob(name, parts, mat, res=.006, **k):
    """Soft bodies melted together: (centre, radii, turn)."""
    mb = bpy.data.metaballs.new('mb'); mb.resolution = mb.render_resolution = res; mb.threshold = .12
    for c, r, *rot in parts:
        e = mb.elements.new(); e.type = 'ELLIPSOID'; e.co = c; m = 1.40
        e.radius = 1; e.size_x, e.size_y, e.size_z = [q * m for q in r]; e.stiffness = 1.9
        if rot: e.rotation = Euler(rot[0]).to_quaternion()
    o = bpy.data.objects.new('mb', mb); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.objects.remove(o); bpy.data.metaballs.remove(mb); bpy.data.meshes.remove(me)
    bm.normal_update(); k.setdefault('bake', 'V')
    return make(name, bm, mat, smooth=180, **k)


def chip(name, M, r, mat, seed, tint=None, n=9, squash=1, **k):
    """A flake of missing paint: a ragged patch a hair above the surface, facing -y of M."""
    q = random.Random(seed); bm = bmesh.new()
    bm.faces.new([bm.verts.new((r * q.uniform(.55, 1.1) * math.cos(a), -.0004, r * squash * q.uniform(.55, 1.1) * math.sin(a))) for a in [2 * math.pi * i / n for i in range(n)]])
    bm.normal_update(); k.setdefault('bake', 'V')
    return make(name, bm, mat, parent=M, tint=tint, recalc=False, **k)


def opened(*a, **k):
    """A turned shape seen from inside or in front: it keeps the side its profile was drawn on."""
    return lathe(*a, recalc=False, **k)


def screw(M, r=.0035, mat='steel', **k):
    k.setdefault('bake', 'V')
    lathe('screw', [(0, .0006), (r * .8, .0006), (r, 0)], mat, (0, 0, 0), 10, parent=M, **k)
    box('screwSlot', (r * 1.5, r * .24, .0003), (0, 0, .00075), 'black', 0, 1, (0, 0, (M.translation.x * 91 + M.translation.z * 37) % 3), parent=M, **k)


def holed(name, w, h, hw, hh, t, mat, M, uv=None, hz=0, seg=32, rings=3, tint=None, **k):
    """A board in the xz plane with a rounded slot through it."""
    a_ = [2 * math.pi * (i + .5) / seg for i in range(seg)]
    def rect(a):
        c, s = math.cos(a), math.sin(a); q = min(w / 2 / max(abs(c), 1e-9), h / 2 / max(abs(s), 1e-9)); return V3((c * q, 0, s * q))
    hole = rrect(hw, hh, min(hw, hh) / 2 - 1e-4, 12)
    def slot(a):
        c = V3((math.cos(a), 0, math.sin(a)))
        return max((V3((p[0], 0, p[1])) for p in hole), key=lambda p: p.normalized().dot(c)) + V3((0, 0, hz))
    out = [rect(a) for a in a_]
    # Snap the nearest ray to each corner, so the board keeps its square corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            q = V3((sx * w / 2, 0, sz * h / 2)); i = min(range(seg), key=lambda i: (out[i] - q).length); out[i] = q
    inn = [slot(a) for a in a_]
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    def ring(f, y): return [bm.verts.new(out[i].lerp(inn[i], f) + V3((0, y, 0))) for i in range(seg)]
    loops = [ring(j / rings, -t / 2) for j in range(rings + 1)] + [ring(1 - j / rings, t / 2) for j in range(rings + 1)]
    for a, b in zip(loops, loops[1:] + loops[:1]):
        for i in range(seg):
            j = (i + 1) % seg; bm.faces.new((a[i], a[j], b[j], b[i]))
    for f in bm.faces:
        for lp in f.loops:
            c = lp.vert.co
            lp[l].uv = (uv[0] + (uv[2] - uv[0]) * (c.x / w + .5), uv[1] + (uv[3] - uv[1]) * (c.z / h + .5)) if uv else (c.x, c.z)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:]); k.setdefault('bake', 'V')
    return make(name, bm, mat, parent=M, uv=None, tint=tint, **k)


def along(x, z=None, at=(0, 0, 0)):
    """A frame at a point whose z axis is the given direction."""
    n = V3(x).normalized(); q = n.to_track_quat('Z', 'Y').to_matrix().to_4x4(); q.translation = at
    return q


def ribbon(name, pts, side, mat, uv=None, tile=1, weave=2.2, **k):
    """A flat strip along pts. side gives the half width vector at each point. uv repeats every `tile` steps."""
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); run = 0
    for i in range(len(pts) - 1):
        a, b, sa, sb = V3(pts[i]), V3(pts[i + 1]), V3(side[i]), V3(side[i + 1]); d = (b - a).length
        f = bm.faces.new([bm.verts.new(p) for p in (a - sa, b - sb, b + sb, a + sa)])
        if uv:
            u0, u1 = (i % tile) / tile, (i % tile + 1) / tile; q = [(uv[0] + (uv[2] - uv[0]) * a_, uv[1] + (uv[3] - uv[1]) * b_) for a_, b_ in ((u0, 0), (u1, 0), (u1, 1), (u0, 1))]
        else:
            q = [(run * weave, 0), ((run + d) * weave, 0), ((run + d) * weave, sb.length * 2 * weave), (run * weave, sa.length * 2 * weave)]
        for lp, t in zip(f.loops, q): lp[l].uv = t
        run += d
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.normal_update(); k.setdefault('bake', 'V')
    return make(name, bm, mat, uv=None, recalc=False, smooth=80, **k)


# ---------- Cloth that hangs ----------
CLOTH = None


def cloth(name, k):
    global CLOTH
    if CLOTH is None:
        CLOTH = dict(np.load(os.path.dirname(os.path.abspath(__file__)) + '/far_cloth.npz'))
    return CLOTH[f'{name}_{k}']


class Garment:
    """A settled cloth and its flat pattern: put things on the pattern, and they land on the folds."""
    def __init__(self, name, at):
        self.co = cloth(name, 'co').astype(float) + np.array(at); self.uv = cloth(name, 'uv').astype(float)
        self.piece, self.tri = cloth(name, 'piece'), cloth(name, 'tri'); self.tp = self.piece[self.tri].max(1)
        # The solver leaves a little jitter along the threads; ease it out, but hold the borders
        E = np.sort(np.concatenate([self.tri[:, [0, 1]], self.tri[:, [1, 2]], self.tri[:, [2, 0]]]), 1); E, cnt = np.unique(E, axis=0, return_counts=True)
        deg = np.bincount(E.ravel(), minlength=len(self.co))[:, None]; hold = np.zeros(len(self.co), bool); hold[E[cnt == 1].ravel()] = True
        for _ in range(2):
            t = np.stack([np.bincount(E[:, 0], self.co[E[:, 1], i], len(self.co)) + np.bincount(E[:, 1], self.co[E[:, 0], i], len(self.co)) for i in range(3)], 1) / np.maximum(deg, 1)
            self.co = np.where(hold[:, None], self.co, self.co * .45 + t * .55)
        self.find = {}
        a, b, c = (self.co[self.tri[:, i]] for i in range(3)); self.fn = np.cross(b - a, c - a)
        if self.fn[self.tp == 1][:, 1].sum() < 0:      # the front looks into the room
            self.tri, self.fn = self.tri[:, ::-1], -self.fn
    def part(self, k):
        if k not in self.find:
            T = self.tri[self.tp == k]; n = np.zeros_like(self.co)
            for i in range(3): np.add.at(n, T[:, i], self.fn[self.tp == k])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            a, b, c = (self.uv[T[:, i]] for i in range(3))
            self.find[k] = (T, n, a, b, c, (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))
        return self.find[k]
    def at(self, k, p, off=0.0):
        """Pattern point to room: place and outward direction."""
        T, n, a, b, c, d = self.part(k); p = np.array(p, float)
        w1 = ((p[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (p[1] - a[:, 1])) / d
        w2 = ((b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (p[0] - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
        m = np.minimum(np.minimum(w1, w2), 1 - w1 - w2); i = int(np.argmax(m)); w = np.array([1 - w1[i] - w2[i], w1[i], w2[i]])
        q, nn = w @ self.co[T[i]], w @ n[T[i]]; nn = V3(nn).normalized()
        return V3(q) + nn * off, nn
    def mesh(self, name, ks, mat, thick=0, weave=1, **k):
        T = self.tri[np.isin(self.tp, ks)]; use, inv = np.unique(T, return_inverse=True); inv = inv.reshape(-1, 3)
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); vs = [bm.verts.new(p) for p in self.co[use]]; uv = self.uv[use]
        for t in inv:
            f = bm.faces.new([vs[i] for i in t])
            for lp, i in zip(f.loops, t): lp[l].uv = uv[i] * weave
        bm.normal_update()
        o = make(name, bm, mat, uv=None, recalc=False, bake='V', smooth=80, **k)
        if thick:
            t = o.data.color_attributes['col'].data[0].color[:3]
            m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = thick; m.offset = 0; apply(o); paint(o.data, t); normals(o.data, 80)
        return o
    def lining(self, keep, mat, off=.0016, weave=1, **k):
        """The inside of the cloth, where it can be seen: its own surface, so it holds its own light."""
        n = np.zeros_like(self.co)
        for i in range(3): np.add.at(n, self.tri[:, i], self.fn)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); P = self.co - n * off
        T = self.tri[[bool(keep(self.tp[j], *self.uv[t].mean(0))) for j, t in enumerate(self.tri)]]; use, inv = np.unique(T, return_inverse=True); inv = inv.reshape(-1, 3)
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); vs = [bm.verts.new(p) for p in P[use]]; uv = self.uv[use]
        for t in inv:
            f = bm.faces.new([vs[i] for i in t[::-1]])
            for lp, i in zip(f.loops, t[::-1]): lp[l].uv = uv[i] * weave
        bm.normal_update(); return make('lining', bm, mat, uv=None, recalc=False, bake='V', smooth=80, **k)
    def patch(self, name, k, o, u, v, nu, nv, h, mat, shape=None, **kw):
        """A pocket or flap: a piece sewn on flat, its edges turned under. shape bends the pattern."""
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); o, u, v = (np.array(q, float) for q in (o, u, v)); g = []
        for j in range(-1, nv + 2):
            row = []
            for i in range(-1, nu + 2):
                a, b = min(max(i, 0), nu) / nu, min(max(j, 0), nv) / nv
                p = shape(a, b) if shape else (a, b); q = o + u * p[0] + v * p[1]; rim = i in (-1, nu + 1) or j in (-1, nv + 1)
                w, n = self.at(k, q, -.0004 if rim else h); vt = bm.verts.new(w); row.append((vt, q))
            g.append(row)
        for a, b in zip(g, g[1:]):
            for i in range(nu + 2):
                q = [a[i], a[i + 1], b[i + 1], b[i]]; f = bm.faces.new([x[0] for x in q])
                for lp, x in zip(f.loops, q): lp[l].uv = x[1] * 3.4
        bm.normal_update(); mid = self.at(k, o + u * .5 + v * .5)[1]
        if sum(f.normal.dot(mid) * f.calc_area() for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        return make(name, bm, mat, uv=None, recalc=False, bake='V', smooth=70, **kw)
    def seam(self, k, path, w, off, mat='print2', uv=None, step=.0125, tile=8, **kw):
        """A line of stitching along a path on the pattern."""
        P = [np.array(p, float) for p in path]; L = [np.linalg.norm(b - a) for a, b in zip(P, P[1:])]; n = max(1, round(sum(L) / step)); pts, sd = [], []
        for i in range(n + 1):
            s = sum(L) * i / n; j = 0
            while j < len(L) - 1 and s > L[j]: s -= L[j]; j += 1
            d = (P[j + 1] - P[j]) / L[j]; q = P[j] + d * min(s, L[j]); e = np.array([-d[1], d[0]]) * w / 2
            a, b = self.at(k, q - e, off)[0], self.at(k, q + e, off)[0]; pts.append((a + b) / 2); sd.append((b - a) / 2)
        n0 = self.at(k, P[0])[1]
        if (V3(pts[1]) - pts[0]).cross(sd[0]).dot(n0) < 0: sd = [-q for q in sd]
        ribbon('seam', pts, sd, mat, uv, tile, **kw)
    def hem(self, k, path, w, t, mat, **kw):
        """A turned edge along a border: gives the cloth its thickness where it ends. w points into the cloth."""
        P = [np.array(p, float) for p in path]; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); rows = []
        n = max(2, round(sum(np.linalg.norm(b - a) for a, b in zip(P, P[1:])) / .016)); L = [np.linalg.norm(b - a) for a, b in zip(P, P[1:])]
        for i in range(n + 1):
            s = sum(L) * i / n; j = 0
            while j < len(L) - 1 and s > L[j]: s -= L[j]; j += 1
            q = P[j] + (P[j + 1] - P[j]) / L[j] * min(s, L[j]); w_ = np.array(w, float); e = w_ / np.linalg.norm(w_) * .0015
            rows.append([bm.verts.new(self.at(k, p, h)[0]) for p, h in ((q + w_, .0002), (q + w_, t), (q + w_ * .5, t), (q + e, t), (q, 0), (q + e, -t), (q + w_, -t))])
        run = [0, .001, .012, .024, .026, .028, .05]
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            for j in range(6):
                f = bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
                for lp, (x, y) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))): lp[l].uv = (x * .054, run[y] * 3.4)
        bm.normal_update(); mid = self.at(k, P[0] + np.array(w) * .5)[1]
        if sum(f.normal.dot(mid) for f in list(bm.faces)[1:3]) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        make('hem', bm, mat, uv=None, recalc=False, bake='V', smooth=70, **kw)


def jacket(x, zpeg):
    from room import P
    G = Garment('jacket', (x, FRONT, zpeg - .056)); C, DK, CORD = '#b98a50', '#a87a43', '#5d3822'
    # Sun has taken the shoulders a shade paler, hands have darkened the pockets and the front edge
    o = G.mesh('jacket', (0, 1, 2), 'cloth', weave=3.4, tint=C)
    n_ = lambda p, s: noise.noise(V3((p.x, p.y, p.z)) * s)
    recolour(o, lambda p, n: .90 + .10 * max(0, n.z) + .07 * n_(p, 9) + .05 * n_(p, 34))
    collar(G, CORD)
    # The back seen through the open front
    G.lining(lambda k, a, b: b > .22 and abs(a) < (.17 if k == 0 else .085), 'cloth', weave=3.4, tint='#8d6c40')
    ST, TH = P['stitch'], '#94703f'
    for s, k in ((1, 1), (-1, 2)):
        m = lambda q: [(s * a, b) for a, b in q]
        G.hem(k, m([(-.0215, .002), (-.0215, .612)]), (s * .024, 0), .0016, 'cloth', tint=DK)
        G.hem(k, m([(-.0215, .001), (.288, .001)]), (0, .022), .0013, 'cloth', tint=DK)
        G.hem(k, m([(.558, .233), (.4535, .152)]), (-s * .0235, .0305), .0014, 'cloth', tint=DK)
        for q in ([(.232, .670), (.250, .600), (.264, .520), (.277, .434)], [(.225, .600), (.10, .600), (.016, .600)]):
            G.seam(k, m(q), .0085, .0021, uv=ST, tint=TH)
        G.seam(k, m([(-.004, .010), (-.004, .605)]), .0075, .0024, uv=ST, tint=TH)
        # Hand pocket with its flap, and a pen pocket on one side only
        for (x0, z0, pw, ph) in ((.052, .062, .165, .185),) + (((.070, .420, .115, .125),) if k == 2 else ()):
            G.patch('pocket', k, (s * x0, z0), (s * pw, 0), (0, ph), 12 if pw > .15 else 8, 12 if ph > .15 else 9, .0036, 'cloth', lambda a, b: (a, b), tint=C)
            i = .006
            G.seam(k, m([(x0 + i, z0 + ph - .02), (x0 + i, z0 + i), (x0 + pw - i, z0 + i), (x0 + pw - i, z0 + ph - .02)]), .0075, .0044, uv=ST, tint=TH)
            fh = .062 if pw > .15 else .046
            G.patch('flap', k, (s * (x0 - .003), z0 + ph - fh + .012), (s * (pw + .006), 0), (0, fh), 12 if pw > .15 else 8, 4, .0072, 'cloth', lambda a, b: (a, b - (1 - b) * .20 * (1 - abs(2 * a - 1))), tint=DK)
            G.seam(k, m([(x0 + i, z0 + ph + .004), (x0 + pw - i, z0 + ph + .004)]), .0075, .0082, uv=ST, tint=TH)
            if k == 2: button(*G.at(k, (s * (x0 + pw / 2), z0 + ph - fh + .016), .0074), .0072)
    for z in (.06, .18, .30, .42, .54):
        button(*G.at(2, (0, z), .0020), .0095)
        q, n = G.at(1, (.002, z), .0022)
        if z not in (.30, .42): block('buttonhole', (.020, .0025, .0006), (0, 0, 0), 'cloth', 1, 0, parent=along(n, at=q), tint='#6b4a26')
    h = cloth('jacket', 'hang'); a, b = V3(G.co[h[0]]), V3(G.co[h[-1]])
    if a.x > b.x: a, b = b, a
    top = V3((x, FRONT + .046, zpeg + .0010))
    pts = curve([a + V3((0, .002, -.004)), a.lerp(top, .55) + V3((-.004, 0, 0)), top + V3((-.005, 0, -.003)), top + V3((0, 0, .001)), top + V3((.005, 0, -.003)), b.lerp(top, .55) + V3((.004, 0, 0)), b + V3((0, .002, -.004))], 22)
    tube('hangLoop', pts, .0019, 'cloth', 6, bake='V', tint='#3d2616', smooth=80)


def collar(G, tint):
    """A corduroy collar rolled over the neckline and lying on the shoulders."""
    nk = [int(i) for i in cloth('jacket', 'neck')]; m = len(nk); top = .720; rows = []
    for a, i in enumerate(nk):
        p = G.uv[i]; f = abs(2 * a / (m - 1) - 1); k = int(G.piece[i]); q = p - np.array([0, top + .012]); q = q / np.linalg.norm(q)
        if k == 0 and f > .5: k = 1 if p[0] > 0 else 2      # shoulder ends belong to both
        # Points of the collar swing out towards the shoulders
        s = math.copysign(1, p[0]); q = q + np.array([s * .55, .25]) * max(0, f - .55) / .45; q = q / np.linalg.norm(q)
        w = .050 + .020 * max(0, (f - .6) / .4) ** 1.2
        P0, N = G.at(k, p); P1, N1 = G.at(k, p + q * .018); U = (P0 - P1).normalized()
        e = .0045 + .0055 * max(0, 1 - f / .5); r = [P0 - N * e - U * .012, P0 - N * e + U * .004, P0 + U * .017 - N * e * .5, P0 + U * .0215 + N * .0060, P0 + U * .0190 + N * .0112, P0 + U * .0100 + N * .0145]
        r += [G.at(k, p + q * w * t, h)[0] for t, h in ((.10, .0150), (.30, .0125), (.52, .0105), (.76, .0092), (1, .0086))]; rows.append(r)
    A = np.array([[list(q) for q in r] for r in rows])
    for _ in range(3): A[1:-1] = (A[:-2] + 2 * A[1:-1] + A[2:]) / 4
    # Twice as many points along it as the neckline has
    A = np.stack([A[0]] + [x for i in range(m - 1) for x in ((A[i] + A[i + 1]) / 2, A[i + 1])]); run = np.concatenate([[0], np.cumsum(np.linalg.norm(A[1:, 7] - A[:-1, 7], axis=1))])
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = [[bm.verts.new(q) for q in r] for r in A]; wd = [0, .016, .028, .033, .039, .048, .058, .069, .08, .093, .105]
    for i in range(len(g) - 1):
        for j in range(10):
            f = bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
            for lp, (x, y) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): lp[l].uv = (run[x] * 2, wd[y] * 2)
    bm.normal_update()
    if sum((f.normal.y for f in bm.faces if f.verts[0].index % 1 == 0 and f.calc_center_median().y > FRONT + .07)) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    o = make('collar', bm, 'cloth', uv=None, recalc=False, bake='V', smooth=80, tint=tint)
    d = o.modifiers.new('s', 'SOLIDIFY'); d.thickness = .0034; d.offset = 0; apply(o); paint(o.data, tint); normals(o.data, 70)
    # Wales of the corduroy, as a faint stripe along the collar
    recolour(o, lambda p, n: .92 + .14 * noise.noise(p * 30))


def button(p, n, r):
    M = along(n, at=p)
    lathe('button', [(0, .0014), (r * .62, .0014), (r * .74, .0026), (r * .92, .0026), (r, .0014), (r, -.0004)], 'gloss', (0, 0, 0), 16, parent=M, bake='V', tint='#4a2f1b')
    for a in (0, 1.571): box('thread', (r * .7, .0008, .0008), (0, 0, .0018), 'cloth', 0, 1, (0, 0, a + .7), parent=M, bake='V', tint='#d8b273')


def tote(x, zpeg):
    from room import P
    G = Garment('tote', (x, FRONT, zpeg + .0015)); u0, v0, u1, v1 = P['tote']
    G.uv = np.where(G.piece[:, None] < 2, np.stack([1 - G.uv[:, 0], G.uv[:, 1]], 1), G.uv)
    f = G.mesh('tote', (1,), 'print2', smooth_=0); l = f.data.uv_layers['uv0'].data
    for q in l: q.uv = (u0 + (u1 - u0) * q.uv[0], v0 + (v1 - v0) * q.uv[1])
    n_ = lambda p, s: noise.noise(p * s)
    recolour(f, lambda p, n: (.93 + .07 * n_(p, 12), .92 + .07 * n_(p, 12), .89 + .08 * n_(p, 12)))
    b = G.mesh('toteBack', (0,), 'cloth', weave=.7, tint='#e2d5b9')
    G.lining(lambda k, a, b: k < 2 and b > .55, 'cloth', .0008, .7, tint='#cdbf9f')
    s = G.mesh('toteStrap', (2, 3), 'cloth', .0022, 2.2, tint='#d9c9a6')
    # Boxes of stitching where the straps are sewn on, and a turned top edge
    for u in (.24, .76):
        a = [(u - .04, .885), (u + .04, .885), (u + .04, .965), (u - .04, .965), (u - .04, .885)]
        G.seam(1, a, .012, .0010, uv=P['stitch'], tint='#efe3c8', step=.02)
    G.seam(1, [(.02, .93), (.98, .93)], .014, .0007, uv=P['stitch'], tint='#efe3c8', step=.05)
    # What is in it: a folded paper and the neck of a flask
    c = V3(G.at(1, (.40, .99))[0]).lerp(V3(G.at(0, (.60, .99))[0]), .5)
    M = T_(c.x + .035, c.y + .001, c.z - .16) @ R_(.10, 'Y')
    tube('totePaper', [(0, 0, 0), (0, 0, .12), (0, 0, .215)], .0125, 'paper', 14, parent=M, bake='V', tint='#e9e0ca')
    lathe('totePaperIn', [(.0125, 0), (.0105, .0002), (.0100, -.003), (.0075, -.002), (.0070, -.004), (0, -.004)], 'paper', (0, 0, .2153), 14, parent=M, bake='V', tint='#b9ad92')


def cap(x, zpeg):
    """A six-panel cap on its peg: crown to the room, brim hanging down."""
    from room import P
    k = dict(live='mvCap', bake='V'); C, B = '#b4512b', '#8f3d20'
    a, b, h = .080, .094, .112
    A = T_(x, FRONT + .0275, zpeg - .074) @ R_(math.radians(-6), 'X') @ R_(.05, 'Y') @ Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # own axes: x side, y back of the cap (up), z crown top (out)
    def dome(t, q, off=0, plain=False):
        """t round from the back, q from the rim to the button."""
        e = q * math.pi / 2; r = math.cos(e) ** .82; s = math.sin(e) ** .92
        d = .0045 * noise.noise(V3((math.cos(t) * 2, math.sin(t) * 2, q * 2.5 + 4))) * (1 - q) + .0035 * noise.noise(V3((math.cos(t) * 4 + 7, math.sin(t) * 4, q * 5)))
        seam = .0016 * math.exp(-((((t / (math.pi / 3) + .5) % 1) - .5) / .035) ** 2) * (1 - q ** 6)
        if plain: d = seam = 0
        k_ = 1 + (d - seam + off) / .085
        # The front panels stand a little taller than the back
        return V3((a * r * math.sin(t) * k_, b * r * math.cos(t) * k_, (h * s + off * .6 + d) * (1 - .07 * math.cos(t) * (1 - q))))
    n, m = 60, 12
    for off, tint in ((0, C), (-.0022, '#3a2a20')):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = [[bm.verts.new(dome(2 * math.pi * i / n, j / m * .985, off)) for i in range(n)] for j in range(m + 1)]
        for j in range(m):
            for i in range(n):
                t = 2 * math.pi * (i + .5) / n; t = min(t, 2 * math.pi - t)
                if j < 4 and abs(t) < .42 * math.sqrt(1 - (j / 4) ** 2 + 1e-9): continue      # the gap over the strap
                q = (i + 1) % n; f = bm.faces.new((g[j][i], g[j + 1][i], g[j + 1][q], g[j][q]) if off == 0 else (g[j][i], g[j][q], g[j + 1][q], g[j + 1][i]))
                for lp, (u, v) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)) if off == 0 else ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): lp[l].uv = (u / n * 1.5, v / m * .40)
        bm.normal_update(); make('cap', bm, 'cloth', parent=A, uv=None, recalc=False, smooth=60, tint=tint, **k)
    for i in range(6):
        t = (i + .0) * math.pi / 3
        pts = [dome(t, q / 14 * .97, .0008) for q in range(4 if i == 0 else 0, 15)]
        sd = V3((math.cos(t), -math.sin(t), 0)) * .0045
        ribbon('capSeam', pts, [sd] * len(pts), 'print2', P['stitch'], 8, parent=A, tint='#a04a2a', **k)
        opened('capEye', [(.0042, 0), (.0038, .0008), (.0018, .0002)], 'cloth', (0, 0, 0), 10, parent=A @ along(dome(t + .52, .62) - V3((0, 0, .02)), at=dome(t + .52, .62, .0006)), tint=B, **k)
    lathe('capButton', [(0, .0055), (.005, .0048), (.0082, .002), (.0085, -.002)], 'cloth', (0, 0, h - .0008), 16, parent=A, tint=B, **k)
    # Sweatband rolled over the rim, the strap and its slider
    rim = [dome(2 * math.pi * i / 60, 0, -.0004) for i in range(5, 56)]
    tube('capRim', rim, .0020, 'cloth', 6, parent=A, tint=B, caps=False, smooth=80, **k)
    st = [dome(a_, .03, .0004) for a_ in [-.52 + 1.04 * i / 10 for i in range(11)]]
    ribbon('capStrap', st, [V3((0, .000, .0075))] * 11, 'cloth', parent=A, tint=B, **k)
    box('capSlider', (.016, .003, .019), st[4] + V3((0, .001, 0)), 'brass', .0008, 1, (0, 0, .15), parent=A, **k)
    # Brim: a stiff curve, two layers with rows of stitching
    nb, mb = 26, 7
    def brim(u, v, off=0):
        t = math.pi + (u - .5) * 2.15; e = dome(t, 0); s = 1 - abs(2 * u - 1) ** 2.4
        L = .070 * s ** .55 * v; d = V3((math.sin(t) * .42, -1, 0)).normalized()
        x_ = e.x + d.x * L
        return V3((x_, e.y + d.y * L, e.z - .003 - 3.0 * x_ * x_ * v ** .6 + .010 * v * (1 - v * .4) + off))
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); gs = []
    for off in (.0012, -.0014):
        gs.append([[bm.verts.new(brim(i / nb, j / mb, off)) for i in range(nb + 1)] for j in range(mb + 1)])
    for w, g in enumerate(gs):
        for j in range(mb):
            for i in range(nb):
                q = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]); f = bm.faces.new(q if w else q[::-1])
                for lp in f.loops: lp[l].uv = (lp.vert.co.x * 2.6, lp.vert.co.y * 2.6)
    ring = lambda g: [g[j][0] for j in range(mb + 1)] + [g[mb][i] for i in range(1, nb)] + [g[j][nb] for j in range(mb, -1, -1)]
    for (p, q), (r, s) in zip(zip(ring(gs[0]), ring(gs[0])[1:]), zip(ring(gs[1]), ring(gs[1])[1:])):
        try: bm.faces.new((p, r, s, q))
        except ValueError: pass
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:]); make('capBrim', bm, 'cloth', parent=A, uv=None, smooth=50, tint=C, **k)
    for v in (.30, .50, .70, .90):
        pts = [brim(.06 + .88 * i / 24, v, .0018) for i in range(25)]
        ribbon('capRow', pts, [(brim(.06 + .88 * i / 24, v + .06, .0018) - brim(.06 + .88 * i / 24, v - .02, .0018)).normalized() * .0022 for i in range(25)], 'print2', P['stitch'], 6, parent=A, tint='#a04a2a', **k)
    # A sewn patch on the front
    u0, v0, u1, v1 = P['patch']; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    g = [[bm.verts.new(dome(math.pi + (i / 6 - .5) * .72, .17 + .26 * j / 4, .0034, True)) for i in range(7)] for j in range(5)]
    for j in range(4):
        for i in range(6):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            for lp, (p, q) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): lp[l].uv = (u1 + (u0 - u1) * p / 6, v0 + (v1 - v0) * q / 4)
    bm.normal_update()
    if next(iter(bm.faces)).normal.z < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    make('capPatch', bm, 'print2', parent=A, uv=None, recalc=False, smooth=80, **k)
    pivot('mvCap', (x, FRONT + .050, zpeg))


# ---------- On the floor by the door ----------
def shoe(M, side, seed, C='#a8432a'):
    """A canvas low-top. +y is the toe. side +1 for the left foot."""
    from room import P
    k = dict(parent=M, bake='V'); L = .282; r = random.Random(seed)
    def half(t):
        w = .0325 + .0120 * math.sin(math.pi * min(1, max(0, t * .98 + .06))) ** 1.4 + .0095 * math.exp(-((t - .70) / .20) ** 2)
        e = (1 - abs(2 * t - 1) ** (6.5 if t < .5 else 7.5)) ** .5
        return w * e
    mid = lambda t: side * (.0055 * math.sin(math.pi * t) - .013 * max(0, t - .55) ** 1.3 * 2)
    def top(t):
        pts = [(0, .092), (.06, .090), (.22, .074), (.34, .077), (.44, .095), (.56, .085), (.70, .066), (.82, .0545), (.92, .049), (1, .040)]
        for (a, x), (b, y) in zip(pts, pts[1:]):
            if t <= b: q = (t - a) / (b - a); q = q * q * (3 - 2 * q); return x + (y - x) * q
        return pts[-1][1]
    def gap(t):
        """Half width of the opening at the top."""
        if t < .06: return .5 * half(t)
        if t < .42: return .74 * half(t) - .0 * t
        if t < .47: q = (t - .42) / .05; return (.74 * half(t)) * (1 - q) + .0095 * q
        if t < .665: return .0095 - .0025 * (t - .47) / .195
        return 0
    def sec(t, a, off=0, z0=.022):
        """a from 0 (left, by the sole) to 1 (left lip) on side -1, mirrored on +1."""
        w = half(t) + off; H_ = top(t) + off; s = 1 if a >= 0 else -1; a = abs(a); g = gap(t)
        lim = math.pi / 2 if g <= 0 else math.acos(min(1, (g / max(w, 1e-6))) ** (1 / .74))
        e = a * lim; cr = .0016 * math.exp(-((t - .72) / .012) ** 2) * math.sin(e) - .0013 * math.exp(-((t - .69) / .014) ** 2) * math.sin(e) + .0014 * math.exp(-((t - .755) / .010) ** 2) * math.sin(e)
        n = .0010 * noise.noise(V3((t * 14, a * 3, seed + s)))
        return V3((mid(t) + s * (w + n) * math.cos(e) ** .74, (t - .5) * (L + 2 * off), z0 + (H_ - z0) * math.sin(e) ** (.80 if t < .45 else .70) + (cr + n) * (t > .4)))
    ts = [0, .004, .016, .040, .08, .13, .18, .24, .30, .36, .415, .45, .47, .505, .54, .575, .61, .645, .665, .69, .71, .73, .755, .78, .81, .85, .89, .925, .955, .978, .991, .9975, 1]
    m = 9
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    for s in (-1, 1):
        g = [[bm.verts.new(sec(min(max(t, .0004), .9996), s * j / m)) for j in range(m + 1)] for t in ts]
        for i in range(len(ts) - 1):
            for j in range(m):
                q = (g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]); f = bm.faces.new(q if s > 0 else q[::-1])
                for lp in f.loops: lp[l].uv = (lp.vert.co.y * 2.4, (lp.vert.co.z + abs(lp.vert.co.x)) * 2.4)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.00005); bm.normal_update()
    o = make('shoe', bm, 'cloth', uv=None, recalc=False, smooth=60, tint=C, **k)
    md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .0032; md.offset = -1; apply(o); paint(o.data, C); normals(o.data, 60)
    recolour(o, lambda p, n: .86 + .16 * noise.noise(p * 26) + (.10 if n.z > .6 else 0))
    # Tongue, pulled a little to one side
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = []
    for i in range(13):
        q = i / 12; t = .685 - .30 * q; hgt = top(max(t, .455)) - .0045 + (.028 * max(0, (q - .74) / .26) ** 1.2); w = .015 + .013 * q; sh = side * .004 * q * q
        g.append([bm.verts.new((mid(t) + sh + w * u, (t - .5) * L - .010 * max(0, q - .75), hgt - .0095 * u * u - .0005 * i % 2)) for u in (-1, -.55, 0, .55, 1)])
    for a, b in zip(g, g[1:]):
        for i in range(4): bm.faces.new((a[i + 1], a[i], b[i], b[i + 1]))
    bm.normal_update(); o = make('tongue', bm, 'cloth', recalc=False, smooth=80, tint=C, **k)
    md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .004; apply(o); paint(o.data, C); normals(o.data, 60)
    # Insole
    bm = bmesh.new(); c = [bm.verts.new((mid(t) + s * half(t) * .93, (t - .5) * L * .985, .026)) for s, tt in ((1, ts[2:-3]), (-1, ts[2:-3][::-1])) for t in tt]; bm.faces.new(c)
    bm.normal_update(); make('insole', bm, 'cloth', tint='#cbb58d', **k)
    # Rubber: toe cap, foxing band with a painted line, and the tread
    out = [(t, 1) for t in ts] + [(t, -1) for t in ts[::-1][1:-1]]
    def ring(k_, z): return [V3((mid(t) + s * (half(t) + k_ * (.35 + .65 * min(1, half(t) / .02))), (t - .5) * (L + 2 * k_), z)) for t, s in out]
    def band(rows, tint, mat='absLight', name='sole', cap_=True):
        bm = bmesh.new(); rr = [[bm.verts.new(p) for p in ring(a, z)] for a, z in rows]; n = len(rr[0])
        for a, b in zip(rr, rr[1:]):
            for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        if cap_: bm.faces.new(rr[0][::-1])
        bm.normal_update(); o = make(name, bm, mat, smooth=45, tint=tint, **k); return o
    o = band([(.0005, .0004), (.0035, .0010), (.0050, .0035), (.0052, .0185), (.0048, .0275), (.0036, .0300), (.0005, .0302)], '#efe4cd')
    z0 = M.translation.z; recolour(o, lambda p, n: .72 + .28 * min(1, max(0, (p.z - z0) / .024)) + .10 * noise.noise(p * 60))
    band([(.0053, .0205), (.0058, .0208), (.0058, .0228), (.0053, .0231)], '#a8432a', 'gloss', 'foxLine', False)
    bm = bmesh.new(); tc = [.775, .79, .81, .84, .87, .90, .93, .957, .978, .991, .9975, .9998]
    g = [[bm.verts.new(sec(t, s * j / 7, .0019 if i else .0002)) for s, jj in ((1, range(0, 8)), (-1, range(6, -1, -1))) for j in jj] for i, t in enumerate(tc)]
    for a, b in zip(g, g[1:]):
        for i in range(14): bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    bm.faces.new(g[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.00005); bm.normal_update()
    o = make('toeCap', bm, 'absLight', smooth=60, tint='#efe4cd', **k); recolour(o, lambda p, n: .90 + .13 * noise.noise(p * 48))
    # Heel strip, side stitching, a sewn badge
    pts = [sec(.0004, 1 * j / 8, .0006) for j in range(9)]
    ribbon('heelTape', [V3((mid(0), p.y - .0012, p.z)) for p in pts], [V3((.007, 0, 0))] * 9, 'cloth', tint='#efe4cd', **k)
    for s in (-1, 1):
        q = [(.47, .93), (.44, .70), (.42, .45), (.415, .12)]
        a = [sec(t, s * j, .0008) for t, j in q]; a = curve(a, 9)
        ribbon('shoeSt', a, [V3((0, .0036, 0))] * len(a), 'print2', P['stitch'], 6, tint=C, **k)
    # Eyelets and laces
    row = [.485, .521, .557, .593, .629, .660]; ey = {}
    for s in (-1, 1):
        for i, t in enumerate(row):
            p, q = sec(t, s * .86, .0006), sec(t, s * .74, .0006); d = V3((s * .25, 0, 1)); d = (q - p).cross(V3((0, 1, 0))) * -s; d = d if d.z > 0 else -d
            opened('eyelet', [(.0036, .0004), (.0024, .0012), (.0016, .0002)], 'steel', (0, 0, 0), 9, parent=M @ along(d, at=p), bake='V'); ey[s, i] = p + d.normalized() * .0014
    lace = lambda pts, n=8, **q: tube('lace', curve(pts, n), .0021, 'cloth', 5, tint='#f3ead6', smooth=80, **k)
    up = V3((0, 0, .0045))
    lace([ey[-1, 5], (ey[-1, 5] + ey[1, 5]) / 2 + up * .6, ey[1, 5]], 5)
    for i in range(5):
        for s in (-1, 1):
            a, b = ey[s, i + 1], ey[-s, i]; lace([a, a.lerp(b, .5) + up * (1.05 if s > 0 else .55), b], 6)
    c = (ey[-1, 0] + ey[1, 0]) / 2 + V3((0, -.002, .007))
    for s in (-1, 1):
        lace([ey[s, 0], (ey[s, 0] + c) / 2 + V3((0, 0, .002)), c], 4)
        lace([c, c + V3((s * .020, -.010, .010)), c + V3((s * .042, -.016 + r.uniform(-.006, .006), -.004)), c + V3((s * .034, .004, -.006)), c + V3((0, .001, .001))], 14)
        e = c + V3((s * r.uniform(.016, .026), .040, -.018))
        lace([c, c + V3((s * .012, .014, .005)), e, V3((e.x + s * .024, e.y + .020, .050))], 10)
    lathe('knot', [(0, .003), (.004, .002), (.0045, -.002), (0, -.004)], 'cloth', c, 8, tint='#f3ead6', **k)


def skateboard(x):
    """Leaning on its tail against the panelling, its picture side out."""
    from room import P
    k = dict(bake='V', live='mvSkate'); L = .80
    S = T_(x, FRONT + .229, .0118) @ R_(math.radians(11), 'X') @ R_(math.radians(2.5), 'Y')
    N = 44; m = 12
    def hw(t):
        s = abs(t * 2 - 1); return .101 if s <= .70 else max(.0, .101 * max(0, 1 - ((s - .70) / .30) ** 2.5) ** .5)
    ts = sorted({*[i / N for i in range(N + 1)], .004, .012, .988, .996})
    def at(t, v, off):
        s = abs(t * 2 - 1); kick = .055 * max(0, (s - .60) / .40) ** 1.35
        return V3((hw(t) * v, -kick - .0045 * (1 - v * v) + .0045 + off, t * L))
    def deck(off, flip, mat, rect, **q):
        bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); g = [[bm.verts.new(at(t, 2 * i / m - 1, off)) for i in range(m + 1)] for t in ts]
        for j in range(len(ts) - 1):
            for i in range(m):
                vs = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]); f = bm.faces.new(vs[::-1] if flip else vs)
                for lp in f.loops:
                    c = lp.vert.co; lp[l].uv = (rect[0] + (rect[2] - rect[0]) * c.z / L, rect[1] + (rect[3] - rect[1]) * (c.x / .202 + .5)) if rect else (c.x, c.z)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
        bm.normal_update(); return make('deckS', bm, mat, parent=S, uv=None, recalc=False, smooth=50, **q, **k)
    IS = S.inverted()
    # Slides have rubbed the middle and the nose of the picture down to the wood
    def worn(p, n):
        q = IS @ p; e = noise.noise(V3((q.x * 9, q.z * 40, 2))) + .6 * noise.noise(V3((q.x * 30, q.z * 95, 5)))
        a = math.exp(-((q.z - .40) / .10) ** 2) * .9 + math.exp(-((q.z - .10) / .05) ** 2) + math.exp(-((q.z - .71) / .05) ** 2) * .8
        c = .45 * max(0, min(1, (a + e * .9 - .75) * 2.2)); return tuple(1 - c * w for w in (.10, .34, .52))
    recolour(deck(.0056, True, 'print2', P['skate']), worn)
    q = random.Random(9); bm = bmesh.new()
    for i in range(64):
        z = q.choice((q.gauss(.40, .055), q.gauss(.40, .055), q.gauss(.085, .022), q.gauss(.725, .02))); z = min(.77, max(.03, z)); a0 = q.uniform(-.9, .7); a1 = min(.92, a0 + q.uniform(.08, .7)); sl = q.gauss(0, .010); wd = q.uniform(.00025, .0011)
        p = [at((z + sl * f) / L, a0 + (a1 - a0) * f, .0060) for f in (0, .33, .66, 1)]
        for (a, b), (u, v) in zip(zip(p, p[1:]), ((.2, 1), (1, .8), (.8, .1))): bm.faces.new([bm.verts.new(x) for x in (a - V3((0, 0, wd * u)), b - V3((0, 0, wd * v)), b + V3((0, 0, wd * v)), a + V3((0, 0, wd * u)))][::-1])
    bm.normal_update(); make('slide', bm, 'gloss', parent=S, recalc=False, tint='#dcb57f', **k)
    def grit(p, n):
        q = IS @ p; a = math.exp(-((q.z - .66) / .09) ** 2 - (q.x / .08) ** 2) + math.exp(-((q.z - .12) / .07) ** 2 - (q.x / .08) ** 2); return 1 + .9 * a + .3 * noise.noise(q * 20)
    recolour(deck(-.0056, False, 'rug', None, tint='#1b1b1c'), grit)
    # Seven plies round the edge
    el = [(t, 1) for t in ts] + [(t, -1) for t in ts[::-1]]; u0, v0, u1, v1 = P['ply']
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    ed = [[at(t, s, o) + V3((s * b if hw(t) > .02 else 0, 0, (b if t > .5 else -b) if hw(t) < .06 else 0)) for t, s in el] for o, b in ((-.0056, 0), (-.0036, .0012), (.0036, .0012), (.0056, 0))]
    for j in range(3):
        for i in range(len(el)):
            q = (i + 1) % len(el); pts = [ed[j][i], ed[j][q], ed[j + 1][q], ed[j + 1][i]]
            if (pts[0] - pts[1]).length < 1e-5: continue
            f = bm.faces.new([bm.verts.new(p) for p in pts])
            for lp, (a, b) in zip(f.loops, ((0, j), (1, j), (1, j + 1), (0, j + 1))): lp[l].uv = (u0 + (u1 - u0) * a, v0 + (v1 - v0) * (0, .2, .8, 1)[b])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); make('deckPly', bm, 'print2', parent=S, uv=None, smooth=70, **k)
    pivot('mvSkate', S @ V3((0, .0056, L / 2)))
    n = 0
    for z_, f in ((.185, 1), (.615, -1)):
        B = S @ T_(0, .0056, z_)
        block('truckPad', (.056, .0030, .082), (0, .0015, 0), 'black', .05, .0008, parent=B, **k)
        block('truckBase', (.054, .0060, .080), (0, .0060, 0), 'steel', .04, .0016, parent=B, **k)
        for sx in (-1, 1):
            for sz in (-1, 1):
                lathe('nut', [(0, .0052), (.0020, .0052), (.0022, .0044), (.0044, .0044), (.0044, 0)], 'steel', (sx * .0205, .0090, sz * .032), 6, (-math.pi / 2, 0, 0), parent=B, **k)
                lathe('bolt', [(0, .0002), (.0040, .0001), (.0046, -.0002)], 'black' if (sx, sz) != (1, 1) else 'brass', (sx * .0205, -.0116, sz * .032), 9, (math.pi / 2, 0, 0), parent=B, **k)
        # Kingpin between two bushings, then the hanger and its axle
        Q = B @ T_(0, .010, f * .012) @ R_(f * math.radians(28), 'X')
        lathe('bushing', [(0, .001), (.0125, .001), (.0135, .004), (.0125, .0105), (.0085, .0110), (.0085, .0170), (.0125, .0172), (.0130, .021), (.0110, .026), (.0060, .0262), (.0060, .031), (0, .031)], 'gloss', (0, 0, 0), 14, (-math.pi / 2, 0, 0), parent=Q, tint='#c9553a', **k)
        lathe('kingNut', [(0, .037), (.0042, .037), (.0050, .035), (.0072, .034), (.0072, .0275), (0, .0275)], 'steel', (0, 0, 0), 6, (-math.pi / 2, 0, 0), parent=Q, **k)
        for s in (-1, 1):
            tube('hanger', [(0, .024, f * .004), (s * .022, .031, f * .002), (s * .050, .0375, 0), (s * .066, .0375, 0)], lambda q: .0135 - .0060 * q ** .7, 'steel', 10, parent=B, smooth=60, **k)
        tube('pivotArm', [(0, .026, f * .002), (0, .017, -f * .020), (0, .009, -f * .029)], lambda q: .0085 - .004 * q, 'steel', 8, parent=B, **k)
        tube('axle', [(-.1085, .0375, 0), (.1085, .0375, 0)], .0040, 'steel', 8, parent=B, **k)
        for s in (-1, 1):
            c = (s * .0885, .0375, 0); K = dict(bake='V', live=f'mvSkateW{n}')
            lathe('wheel', [(.0118, -.0130), (.0150, -.0150), (.0205, -.0158), (.0252, -.0120), (.0265, -.0060), (.0266, .0060), (.0252, .0120), (.0205, .0158), (.0150, .0150), (.0118, .0130)], 'gloss', c, 28, (0, math.pi / 2, 0), parent=B, tint='#eadcc0', **K)
            o = lathe('bearing', [(.0044, -.0132), (.0062, -.0126), (.0064, -.0120), (.0102, -.0120), (.0104, -.0126), (.0119, -.0130), (.0119, .0130), (.0104, .0126), (.0102, .0120), (.0064, .0120), (.0062, .0126), (.0044, .0132)], 'steel', c, 14, (0, math.pi / 2, 0), parent=B, **K)
            for q in (-1, 1): opened('shield', [(.0103, .0123), (.0063, .0123)], 'gloss', c, 14, (0, q * math.pi / 2, 0), parent=B, tint='#a5402a', **K)
            for q in range(2): chip('wheelMark', B @ T_(*c) @ R_(q * 2.2 + n, 'X') @ T_(0, -.02668, 0), .0045, 'gloss', n * 3 + q, '#8d7f66', live=f'mvSkateW{n}')
            lathe('axleNut', [(0, .0055), (.0034, .0055), (.0055, .0045), (.0055, 0)], 'steel', (s * .1045, .0375, 0), 6, (0, s * math.pi / 2, 0), parent=B, **k)
            pivot(f'mvSkateW{n}', B @ V3(c)); n += 1
    return S


def football(c, r, live='mvBallKick'):
    """Twenty hexagons and twelve pentagons, sewn. The pattern is a pinwheel of three colours."""
    g = (1 + 5 ** .5) / 2; ico = [V3(p).normalized() for p in ((0, 1, g), (0, -1, g), (0, 1, -g), (0, -1, -g), (1, g, 0), (-1, g, 0), (1, -g, 0), (-1, -g, 0), (g, 0, 1), (-g, 0, 1), (g, 0, -1), (-g, 0, -1))]
    nb = {i: [j for j in range(12) if j != i and ico[i].dot(ico[j]) > .4] for i in range(12)}; panels = []
    for i in range(12):
        n = ico[i]; u = (ico[nb[i][0]] - n * n.dot(ico[nb[i][0]])).normalized(); v = n.cross(u); js = sorted(nb[i], key=lambda j: math.atan2(ico[j].dot(v), ico[j].dot(u)))
        panels.append(([n.lerp(ico[j], 1 / 3) for j in js], 0 if i % 2 else 3))
        for a, b in zip(js, js[1:] + js[:1]):
            if i < a and i < b: panels.append(([p.lerp(q, f) for p, q in ((n, ico[a]), (ico[a], ico[b]), (ico[b], n)) for f in (1 / 3, 2 / 3)], 1 if (i * 7 + a * 3 + b) % 5 else 2))
    by = {}
    for pts, c_ in panels:
        n = sum(pts, V3()).normalized(); m = len(pts); s = 3
        if (pts[1] - pts[0]).cross(pts[2] - pts[1]).dot(n) < 0: pts = pts[::-1]
        ctr = sum(pts, V3()) / m; rim = [pts[i].lerp(pts[(i + 1) % m], q / s) for i in range(m) for q in range(s)]
        bm = by.setdefault(c_, bmesh.new()); rows = []
        for f, d in ((1.0, -.022), (.955, -.004), (.80, .004), (.42, .006)):
            rows.append([bm.verts.new((ctr.lerp(p, f)).normalized() * r * (1 + d)) for p in rim])
        o = bm.verts.new(n * r * 1.006)
        for a, b in zip(rows, rows[1:]):
            for i in range(m * s): q = (i + 1) % (m * s); bm.faces.new((a[i], a[q], b[q], b[i]))
        for i in range(m * s): bm.faces.new((rows[-1][i], rows[-1][(i + 1) % (m * s)], o))
    M = T_(*c) @ Euler((.5, .3, .9)).to_matrix().to_4x4()
    for c_, bm in by.items():
        bm.normal_update()
        o = make('football', bm, 'gloss', parent=M, recalc=False, bake='V', live=live, smooth=60, tint=('#23797d', '#eee2c8', '#d2632f', '#e0a03a')[c_])
        recolour(o, lambda p, n: .86 + .20 * noise.noise((p - V3(c)) * 24))
    pivot(live, c)


# ---------- Records ----------
LPCOL = ['#f4ecdc', '#ece0c6', '#d9a441', '#c9552e', '#2f7a7b', '#8fb3a8', '#e9e2d2', '#a63c28', '#31454f', '#cdb98f', '#e08b4a', '#5f7d6a', '#f0dcae', '#74343a', '#3c3b3a', '#d7d2c6']


def spines(cells, y1, r, P):
    """Records on edge. cells: (x from, x to, floor, slack at the end). Each has its own thickness, depth and lean."""
    q, s = Quads(), Quads()
    for x0, x1, z, slack in cells:
        x = x0; lean = 0; n = 0
        while x < x1 - .006:
            t = r.choice((.0028, .0032, .0036, .0036, .0042, .0062)); h = .3135 + r.uniform(-.0015, .0012); d = .30; n += 1
            left = x1 - x; lean = max(0, min(.30, (slack - left) * 1.6 + .02)) if slack and left < slack else r.uniform(0, .006)
            if left < .01 and not slack: break
            push = abs(r.gauss(0, .0035)) + (.012 if r.random() < .06 else 0); c = r.choice(LPCOL)
            R = T_(x + h * math.sin(lean) * 0 + t, y1 - push, z) @ R_(-lean, 'Y')   # turns about its lower right corner
            a = [R @ V3(p) for p in ((0, 0, 0), (-t, 0, 0), (-t, 0, h), (0, 0, h), (0, -d, 0), (-t, -d, 0), (-t, -d, h), (0, -d, h))]
            k = P[f'lp{r.randrange(14)}']; k = k if r.random() < .8 else (k[2], k[1], k[0], k[3])
            q.sheet(a[0], a[1] - a[0], a[3] - a[0], k, 1, 4, c)
            W_ = P['white2']; w = ((W_[0] + W_[2]) / 2, (W_[1] + W_[3]) / 2) * 2
            for o, u, v, nu, nv, f in ((a[3], a[2] - a[3], a[7] - a[3], 1, 3, .8), (a[4], a[0] - a[4], a[7] - a[4], 3, 3, 1), (a[1], a[5] - a[1], a[2] - a[1], 3, 3, 1)):
                if n > 1 and u.length > .1 and abs(u.x) < .01 and not slack: nu = nv = 1
                q.sheet(o, u, v, w, nu, nv, [z_ * f for z_ in lin(c)])
            x += t * 1.03 + (r.uniform(0, .0012))
    return q.done('lpSpines', 'print2', smooth=20)


def sleeve(M, art, P, w=.3145, t=.0038, back='#d9cbb0', art2=None, **k):
    """One sleeve facing +y, its lower edge on z = 0."""
    W_ = P['white2']; u = ((W_[0] + W_[2]) / 2, (W_[1] + W_[3]) / 2) * 2; q = Quads(); a = w / 2
    q.sheet((a, t / 2, 0), (-w, 0, 0), (0, 0, w), P[art], 4, 4)
    q.sheet((-a, -t / 2, 0), (w, 0, 0), (0, 0, w), P[art2] if art2 else u, 4, 4, '#ffffff' if art2 else back)
    q.sheet((a, t / 2, w), (-w, 0, 0), (0, -t, 0), u, 5, 1, back); q.sheet((a, -t / 2, 0), (0, t, 0), (0, 0, w), u, 1, 4, back); q.sheet((-a, t / 2, 0), (0, -t, 0), (0, 0, w), u, 1, 4, back)
    q.sheet((-a, t / 2, 0), (w, 0, 0), (0, -t, 0), u, 2, 1, back)
    q.done('sleeve', 'print2', parent=M, smooth=20, **k)


def record_crate(c, turn, solid):
    """A slatted crate of records to flip through. The third one along can be pulled up."""
    from room import P
    w, d, h = .372, .315, .262; K = T_(*c) @ R_(turn, 'Z'); r = random.Random(6)
    wood = lambda: r.choice(('#f3dcb8', '#e4c497', '#d9b483', '#eed2a6'))
    for sx in (-1, 1):
        holed('crateEnd', d - .004, h, .105, .030, .012, 'honey', K @ T_(sx * (w / 2 - .006), 0, h / 2) @ R_(math.pi / 2, 'Z'), hz=.070, tint=wood())
        for sy in (-1, 1): block('cratePost', (.020, .020, h - .006), (sx * (w / 2 - .022), sy * (d / 2 - .012), h / 2 + .002), 'honey', .09, .001, parent=K, tint=wood(), grain='z')
    for sy in (-1, 1):
        for i in range(3):
            z = .040 + i * .0875
            block('crateSlat', (w + .001, .009, .072), (0, sy * (d / 2 + .0035), z + r.uniform(-.001, .001)), 'honey', .06, .0016, rot=(0, r.uniform(-.003, .003), 0), parent=K, tint=wood())
            for sx in (-1, 1):
                for e in (-.018, .018): lathe('nail', [(0, .0006), (.0022, .0005), (.0026, 0)], 'steel', (sx * (w / 2 - .020 + .5 * e * .3), sy * (d / 2 + .008), z + e), 8, (-sy * math.pi / 2, 0, 0), parent=K, bake='V')
    for i in range(4): block('crateFloor', (w - .024, .066, .008), (0, -.111 + i * .074, .008), 'honey', .09, .001, parent=K, tint=wood())
    # A stamped number, half rubbed away
    arts = ['sleeve1', 'sleeve0', 'sleeve2', 'magazine']
    y = d / 2 - .020; i = 0
    while y > -d / 2 + .040:
        f = max(0, (y + d / 2) / d); lean = -.10 - .06 * f; t = r.uniform(.0036, .0048)
        if i == 2:
            M = K @ T_(r.uniform(-.004, .004), y, .0125) @ R_(-lean, 'X') @ T_(0, 0, .010)
            sleeve(M, 'lpArt', P, t=.0046, live='mvLp')
            # The black edge of the record itself, slipped a finger out of the top
            pts = [(.151 * math.sin(a), 0, .1705 + .151 * math.cos(a)) for a in [(-.42 + .84 * j / 16) for j in range(17)]]
            bm = bmesh.new(); vs = [[bm.verts.new((p[0], s * .0010, p[2])) for p in pts] + [bm.verts.new((pts[-1][0], s * .0010, .300)), bm.verts.new((pts[0][0], s * .0010, .300))] for s in (1, -1)]
            bm.faces.new(vs[0]); bm.faces.new(vs[1][::-1])
            for a in range(16): bm.faces.new((vs[0][a], vs[1][a], vs[1][a + 1], vs[0][a + 1]))
            bm.normal_update(); make('lpEdge', bm, 'gloss', parent=M, bake='V', tint='#101012', live='mvLp', smooth=30)
            pivot('mvLp', M @ V3((0, 0, .157))); lib.lpUp = (M.to_3x3() @ V3((0, 0, 1)))
        else:
            M = K @ T_(r.uniform(-.008, .008), y, .0125) @ R_(-lean + r.uniform(-.008, .008), 'X')
            if i < 5 and arts[i % 4] != 'magazine': sleeve(M, arts[i % 4], P, t=t, back=r.choice(LPCOL))
            else: block('lpFlat', (.3145, t, .3145), (0, 0, .1572), 'paper', .16, 0, parent=M, tint=r.choice(LPCOL), grain='z')
        y -= t + r.uniform(.0014, .0036) + (.006 if i in (1, 2) else 0); i += 1
    solid('recordCrate', c[0] - .20, c[0] + .20, c[1] - .175, c[1] + .175, 0, .33)


# ---------- The storage and what is in it ----------
def fabric_bin(M, w, d, h, tint, tagRect=None, **k):
    """An open bin of stiff felted cloth: soft walls, a rolled hem, a ring to pull it by."""
    k.setdefault('bake', 'V'); n = 10; o = rrect(w, d, .022, n); s = len(o); r = random.Random(int(w * 1e4 + len(tint))); t = .0045
    def pt(i, z, inn):
        x, y = o[i]; a = 1 - (.0045 + t) * 2 / w if inn else 1; f = z / h; b = math.sin(math.pi * min(1, f * 1.05)) * .0045
        q = V3((x, y, 0)); e = V3((x / (w / 2), y / (d / 2), 0)); e = V3((abs(e.x) ** 6 * math.copysign(1, x), abs(e.y) ** 6 * math.copysign(1, y), 0))
        return V3((x * a, y * (1 - (.0045 + t) * 2 / d if inn else 1), z)) + e * (b + .0022 * noise.noise(V3((x * 12, y * 12, z * 9)))) * (.6 if inn else 1)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    # Straight runs of the outline need points too
    oo = []
    for i in range(s):
        a, b = V3((*o[i], 0)), V3((*o[(i + 1) % s], 0)); m = max(1, round((b - a).length / .045)); oo += [tuple((a + (b - a) * j / m).xy) for j in range(m)]
    o = oo; s = len(o)
    zs = [.0006, .006] + [h * i / 5 for i in range(1, 6)]
    out = [[bm.verts.new(pt(i, z, False)) for i in range(s)] for z in zs]
    top = [[bm.verts.new(pt(i, h, False).lerp(pt(i, h, True), f) + V3((0, 0, .0022 * math.sin(math.pi * f)))) for i in range(s)] for f in (.3, .7)]
    inn = [[bm.verts.new(pt(i, z, True)) for i in range(s)] for z in zs[::-1][:-1]]
    rows = out + top + inn; rr = [bm.verts.new(V3((*[c * .5 for c in o[i]], .0062))) for i in range(s)]; ru = [0]
    for a, b in zip(rows, rows[1:]):
        for i in range(s):
            q = (i + 1) % s; f = bm.faces.new((a[i], a[q], b[q], b[i]))
            for lp in f.loops: c = lp.vert.co; lp[l].uv = ((c.x + c.y) * 1.7, c.z * 1.7)
    for i in range(s):
        q = (i + 1) % s; f = bm.faces.new((inn[-1][i], inn[-1][q], rr[q], rr[i]))
        for lp in f.loops: lp[l].uv = lp.vert.co.xy
    f = bm.faces.new(rr)
    for lp in f.loops: lp[l].uv = lp.vert.co.xy
    bm.normal_update(); o_ = make('bin', bm, 'cloth', parent=M, uv=None, recalc=False, smooth=60, tint=tint, **k)
    recolour(o_, lambda p, nn: .93 + .12 * noise.noise(p * 18))
    # Stitched hem, a leather tab with a brass ring
    from room import P
    pts = [pt(i, h - .012, False) for i in range(s)]; pts.append(pts[0]); N_ = [V3((p.x, p.y, 0)).normalized() for p in pts]
    ribbon('binStitch', [p + V3((e.x, e.y, 0)) * .0006 for p, e in zip(pts, N_)], [V3((0, 0, .0045))] * len(pts), 'print2', P['stitch'], 4, parent=M, tint=tint, **k)
    y = pt(0, h * .68, False).y; y = max(pt(i, h * .68, False).y for i in range(s))
    block('binTab', (.030, .0030, .046), (0, y + .0012, h * .68), 'cloth', .04, .001, parent=M, tint='#5d3822', **k)
    tube('binRing', [(.015 * math.sin(a), y + .0055 + .004 * (1 - math.cos(a)) / 2, h * .68 - .020 - .014 * (1 - math.cos(a)) + .003) for a in [2 * math.pi * i / 18 for i in range(19)]], .0017, 'brass', 7, caps=False, parent=M, **k)
    for e in (-.012, .014): lathe('binRivet', [(0, .0014), (.0028, .001), (.0032, 0)], 'brass', (0, y + .0027, h * .68 + e), 10, (-math.pi / 2, 0, 0), parent=M, **k)


def coil(name, c, r0, r, turns, M, mat, tint, seed=0, rot=(0, 0, 0), **k):
    q = random.Random(seed); pts = []
    for i in range(turns * 18 + 1):
        a = 2 * math.pi * i / 18; t = i / 18; w = r0 + r * 1.6 * math.sin(t * 2.4 + seed); pts.append(V3((w * math.cos(a), w * math.sin(a) * .82, r * 1.7 * (t * .55) + .002 * math.sin(a * 2 + t))))
    tube(name, pts, r, mat, 6, c, rot, parent=M, tint=tint, smooth=80, **k)


def in_storage(cell, cy, c, d, h, solid):
    """What the shelves hold. cell(i, j) gives the middle of a pigeonhole and its floor."""
    from room import P, book, stack
    from extras import cube_n
    r = random.Random(23); y1 = cy + d / 2 - .022
    w0, w1 = [cell(i, 0)[0] - c / 2 + .0105 for i in range(4)], [cell(i, 0)[0] + c / 2 - .0105 for i in range(4)]
    z0, z1 = cell(0, 0)[1], cell(0, 1)[1]
    spines([(w0[0], w1[0], z0, 0), (w0[1], w1[1] - .075, z0, .055), (w0[3], w1[3] - .012, z1, .035)], y1, r, P)
    # One left half out, as if someone had been called away
    sleeve(T_(w1[1] - .040, y1 - .010, z0 + .0012) @ R_(math.radians(-90 + 4), 'Z') @ R_(-.05, 'X'), 'sleeve2', P, back='#e6d9bf', art2='sleeve0')
    # Bins: the mustard one slides out
    M = T_(cell(0, 1)[0] + .002, cy + .006, z1 + .0006) @ R_(.008, 'Z'); k = dict(live='mvBin', bake='V'); w, dd, hh = .318, .312, .235
    fabric_bin(M, w, dd, hh, '#cf8a2e', **k)
    pivot('mvBin', M @ V3((0, 0, 0)))
    coil('binCable', (-.070, .060, .012), .052, .0034, 7, M, 'gloss', '#1b1c1f', 2, **k); coil('binCable2', (.075, -.070, .012), .042, .0026, 6, M, 'gloss', '#e6ddc9', 5, **k)
    block('binBox', (.105, .080, .115), (-.085, -.085, .0645), 'paper', .06, .001, rot=(0, 0, .22), parent=M, tint='#2f7a7b', **k)
    panel('binLabel', .070, .070, 'print2', (-.085 - .0405 * math.sin(.22), -.085 + .0408 * math.cos(.22), .066), (0, 0, math.pi + .22), uv=P['label1'], parent=M, **k)
    ball_ = [(0, .033)] + [(.033 * math.sin(a), .033 * math.cos(a)) for a in [math.pi * i / 10 for i in range(1, 10)]] + [(0, -.033)]
    lathe('binBall', ball_, 'rug', (.078, .075, .046), 20, (.4, .2, 0), parent=M, tint='#c8cf4a', smooth=80, **k)
    cube_n(3, M @ T_(.010, .010, .0355) @ R_(.7, 'Z'), .057, 41, fine=False, **k)
    tube('binPen', [(.02, -.12, .012), (.10, .02, .085)], .0042, 'gloss', 8, parent=M, tint='#1f6f73', **k)
    fabric_bin(T_(cell(2, 0)[0] - .004, cy + .004, z0 + .0006) @ R_(-.02, 'Z'), .312, .31, .24, '#2f7d80')
    # Boxed games and rolled prints in the last one
    x = cell(3, 0)[0]
    for i, (bw, bd, bh, c0, c1, a) in enumerate(((.290, .285, .052, '#1f4f58', '#e0a03a', .02), (.262, .262, .044, '#c9552e', '#f0e2c4', -.05), (.225, .225, .060, '#e6d8b6', '#1f6f73', .06))):
        z = z0 + .001 + (0, .0535, .0990)[i]; M = T_(x - .012, cy - .004, z) @ R_(a, 'Z')
        block('gameTray', (bw - .004, bd - .004, bh * .55), (0, 0, bh * .275), 'paper', .10, .001, parent=M, tint='#e9dfc8'); block('gameLid', (bw, bd, bh * .72), (0, 0, bh * .64), 'paper', .10, .0014, parent=M, tint=c0)
        block('gameBand', (bw * .34, .0008, bh * .34), (-bw * .22, bd / 2 + .0003, bh * .66), 'paper', .10, 0, parent=M, tint=c1)
        for j in range(3): block('gameDot', (.010, .0008, .010), (bw * .20 + j * .018, bd / 2 + .0003, bh * .66), 'paper', 1, 0, rot=(0, .785 * (j % 2), 0), parent=M, tint=c1)
    for i, (q, ln) in enumerate(((.020, .32), (.016, .30))):
        M = T_(x + .080 + i * .040, cy + .150 - i * .02, z0 + .1592 + q) @ R_(math.pi / 2, 'X')
        lathe('rolled', [(q * .72, 0), (q, 0), (q, ln * .33), (q, ln * .66), (q, ln), (q * .72, ln)], 'paper', (0, 0, 0), 18, parent=M, bake='V', tint=('#eee4cf', '#d7c7a4')[i])
        opened('rolledIn', [(0, .06), (q * .70, .06), (q * .72, 0)], 'paper', (0, 0, 0), 14, parent=M, bake='V', tint='#8f8063')
        tube('band', [((q + .0008) * math.cos(a), (q + .0008) * math.sin(a), .035) for a in [2 * math.pi * j / 18 for j in range(19)]], .0012, 'gloss', 5, caps=False, parent=M, bake='V', tint='#c9552e')
    # Books, the last one leaning
    M = T_(cell(1, 1)[0] + .166, cy + .055, z1) @ R_(math.pi, 'Z'); q = random.Random(2); x = 0
    for i in range(9):
        t, hh = q.uniform(.018, .038), q.uniform(.17, .25)
        if i == 8: t, hh = .022, .20; book(t, hh, .16, 5, M @ T_(x + .052, 0, .0025) @ R_(-.24, 'Y')); break
        book(t, hh, .16, q.randrange(12), M @ T_(x + t / 2, q.uniform(-.004, .004), 0)); x += t + .001
    x, z = cell(2, 1)
    zt = stack(x - .055, cy + .02, z + .001, 4, 31, .1)
    cube_n(4, T_(x + .105, cy + .075, z + .0315) @ R_(.5, 'Z'), .061, 12, turn=.35)
    lathe('jar', [(0, .001), (.030, .001), (.033, .004), (.033, .072), (.029, .080), (.029, .086), (0, .086)], 'gloss', (x + .110, cy - .055, z), 24, bake='V', tint='#7d8f86')
    lathe('jarLid', [(.0305, .078), (.0315, .079), (.0315, .092), (.029, .0945), (0, .0945)], 'brass', (x + .110, cy - .055, z), 24, bake='V')
    cube_n(2, T_(x - .062, cy + .03, zt + .0255) @ R_(.3, 'Z'), .050, 14)


# ---------- The hi-fi ----------
def turntable(T):
    """Belt drive on a walnut plinth, arm on the right, controls at the front. T has its front at -y."""
    from room import P
    block('ttPlinth', (.43, .33, .066), (0, 0, .054), 'walnut', .055, .007, 3, parent=T)
    block('ttDeck', (.418, .318, .0024), (0, 0, .0876), 'absDark', .04, .001, parent=T, tint='#c9c5bd')
    for sx in (-1, 1):
        for sy in (-1, 1): lathe('ttFoot', [(0, 0), (.019, 0), (.021, .004), (.021, .009), (.016, .012), (.016, .022), (0, .022)], 'black', (sx * .17, sy * .12, 0), 18, parent=T, bake='V')
    # Platter with its strobe dots, a felt mat, the record
    c = V3((-.045, 0, 0)); K = dict(parent=T, bake='V', live='mvPlatter')
    lathe('platter', [(0, .0900), (.150, .0900), (.1545, .0912), (.1555, .0925), (.1555, .1015), (.1545, .1030), (.1490, .1042), (0, .1042)], 'steel', c, 72, **K)
    s = 65; pts = [c + V3((.15575 * math.cos(2 * math.pi * i / s), .15575 * math.sin(2 * math.pi * i / s), .0970)) for i in range(s + 1)]
    ribbon('strobe', pts, [V3((0, 0, .0040))] * (s + 1), 'print2', P['strobe'], 13, **K)
    lathe('slipmat', [(0, .1056), (.1520, .1056), (.1532, .1050), (.1530, .1042)], 'cloth', c, 60, tint='#23494d', **K)
    prof = [(.0495, .0024), (.0520, .0016), (.0545, .0024)]; rr = .0580; g = random.Random(3)
    while rr < .1440:
        gap = g.random() < .13; prof += [(rr, .0026), (rr + .0020, .0020 if not gap else .0012)]; rr += .0040 if not gap else .0056
    prof += [(.1465, .0024), (.1488, .0020), (.1497, .0010), (.1494, 0)]
    lathe('record', [(0, .0024)] + prof, 'gloss', c + V3((0, 0, .1056)), 72, smooth=20, tint='#0d0d0f', **K)
    u0, v0, u1, v1 = P['lpLabel']; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); a_ = [2 * math.pi * i / 36 for i in range(36)]
    rings = [[bm.verts.new((q * math.cos(a), q * math.sin(a), .1082)) for a in a_] for q in (.0490, .0250, .0036)]
    for A, B in zip(rings, rings[1:]):
        for i in range(36):
            f = bm.faces.new((A[i], A[(i + 1) % 36], B[(i + 1) % 36], B[i]))
            for lp in f.loops: q = lp.vert.co / .0504; lp[l].uv = ((u0 + u1) / 2 + (u1 - u0) / 2 * q.x, (v0 + v1) / 2 + (v1 - v0) / 2 * q.y)
    bm.normal_update(); make('label', bm, 'print2', c, uv=None, recalc=False, **K)
    lathe('spindle', [(0, .0125), (.0020, .0118), (.0034, .0095), (.0036, 0)], 'steel', c + V3((0, 0, .106)), 12, parent=T, bake='V')
    # Arm: a pillar with a gimbal, the counterweight behind, an S-shaped tube, and a headshell with a finger lift
    p = V3((.160, .105, 0)); k = dict(parent=T, bake='V'); A = dict(parent=T, bake='V', live='mvArm')
    lathe('armBase', [(0, .0135), (.0270, .0135), (.0285, .0115), (.0290, .003), (.0290, 0)], 'steel', p + V3((0, 0, .0888)), 36, **k)
    lathe('armPillar', [(.0110, .013), (.0110, .024), (.0135, .025), (.0135, .030), (0, .030)], 'steel', p + V3((0, 0, .0888)), 24, **k)
    for s in (-1, 1): box('gimbal', (.0040, .012, .020), p + V3((s * .0125, 0, .1290)), 'steel', .001, 1, **A)
    tube('gimbalPin', [p + V3((-.0165, 0, .1290)), p + V3((.0165, 0, .1290))], .0026, 'steel', 8, **A)
    box('gimbalBlock', (.017, .020, .012), p + V3((0, 0, .1280)), 'absDark', .002, 2, **A)
    tube('arm', curve([(.1605, .098, .1285), (.1615, .050, .1275), (.1660, .012, .1255), (.1640, -.035, .1235), (.1500, -.070, .1215), (.1420, -.0920, .1200)], 26), .0039, 'steel', 10, **A)
    tube('armStub', [(.1600, .112, .1288), (.1596, .158, .1293)], .0044, 'steel', 9, **A)
    lathe('armWeight', [(.0050, -.0190), (.0125, -.0186), (.0140, -.0170), (.0140, -.0060), (.0148, -.0050), (.0148, .0110), (.0140, .0120), (.0050, .0124)], 'steel', (.1597, .150, .1292), 28, (math.pi / 2, 0, 0), **A)
    for i in range(18): a = 2 * math.pi * i / 18; box('weightTick', (.0007, .0014, .0010), (.1597 + .0149 * math.sin(a), .1552, .1292 + .0149 * math.cos(a)), 'black', 0, 1, (0, a, 0), **A)
    Hs = T_(.1330, -.1210, .1165) @ R_(-.42, 'Z'); q = dict(parent=T @ Hs, bake='V', live='mvArm')
    lathe('shellNut', [(.0040, 0), (.0058, .001), (.0058, .008), (.0040, .009)], 'steel', (0, .036, .0020), 14, (math.pi / 2, 0, 0), **q)
    block('headshell', (.0175, .040, .0028), (0, .006, .0028), 'steel', .02, .0010, **q); box('cart', (.0165, .018, .0095), (0, .000, -.0032), 'gloss', .0012, 1, tint='#c9552e', **q); box('stylus', (.0085, .010, .0035), (0, -.0105, -.0052), 'gloss', .0008, 1, tint='#efe6d2', **q)
    tube('needle', [(0, -.0125, -.0058), (0, -.0142, -.0082)], .0005, 'steel', 5, **q); tube('lift', curve([(.0085, .002, .003), (.0150, -.002, .0038), (.0225, -.008, .0075)], 7), .0011, 'steel', 6, **q)
    for i, c_ in enumerate(('#c9552e', '#e9e2d2', '#2f7a7b', '#1a1a1a')): tube('cartWire', curve([(-.005 + i * .0034, .0085, -.0025), (-.0045 + i * .0030, .016, -.0045), (-.003 + i * .002, .025, -.0005)], 6), .00045, 'gloss', 4, tint=c_, **q)
    # Rest, lift lever, anti-skate dial, buttons, pitch slider, strobe lamp
    lathe('restPost', [(0, .0265), (.0030, .0265), (.0034, .025), (.0034, .003), (.0065, .002), (.0065, 0)], 'steel', (.1655, .020, .0888), 12, **k); tube('restHook', [(.1580, .020, .1135), (.1605, .020, .1165), (.1655, .020, .1165), (.1705, .020, .1165), (.1725, .020, .1195)], .0018, 'absDark', 6, **k)
    lathe('skate', [(0, .013), (.0085, .013), (.0092, .012), (.0092, .001), (.0105, 0)], 'steel', (.1960, .066, .0888), 18, **k); box('skateMark', (.0010, .007, .0006), (.1960, .0695, .1021), 'black', 0, 1, **k)
    tube('lever', [(.1910, .110, .0890), (.1930, .096, .1010), (.1940, .076, .1060)], lambda t: .0022 + .0014 * (t > .8), 'steel', 7, **k)
    lathe('ttBtn', [(0, .0052), (.0165, .0052), (.0180, .0038), (.0180, 0)], 'steel', (-.180, -.134, .0888), 28, **k); opened('ttRing', [(.0208, .0006), (.0192, .0006)], 'black', (-.180, -.134, .0888), 28, **k)
    for i in range(2): box('ttSpeed', (.017, .0085, .0040), (-.140 + i * .021, -.139, .0905), 'steel', .0010, 1, **k)
    box('ttSlot', (.0032, .072, .0008), (.193, -.095, .0891), 'black', .0003, 1, **k); box('ttPitch', (.0135, .0075, .0065), (.193, -.092, .0925), 'steel', .0012, 1, **k); box('ttPitchL', (.0135, .0008, .0004), (.193, -.092, .0960), 'black', 0, 1, **k)
    for i in range(9): box('ttTick', (.0036 if i % 4 else .0060, .0006, .0003), (.203, -.127 + i * .008, .0890), 'paper', 0, 1, **k)
    lathe('ttStrobe', [(0, .0165), (.0062, .0160), (.0080, .0140), (.0080, 0)], 'steel', (-.196, -.098, .0888), 16, **k)
    lathe('ttLed', [(0, .002), (.003, .0015), (.0035, 0)], 'gloss', (-.152, -.150, .0888), 12, parent=T, bake='N', live='ttled')
    # The dust cover is off. Its hinges are still up
    for s in (-1, 1):
        block('hinge', (.034, .010, .034), (s * .135, .1690, .066), 'absDark', .03, .0015, **k); tube('hingePin', [(s * .135 - .016, .1700, .087), (s * .135 + .016, .1700, .087)], .0048, 'steel', 10, **k)
        block('hingeArm', (.026, .0035, .036), (s * .135, .1765, .105), 'absDark', .03, .0010, rot=(-.20, 0, 0), **k)
    pivot('mvArm', T @ V3((.160, .105, .128))); pivot('mvPlatter', T @ V3((-.045, 0, .1)))


def speaker(S, seed):
    """Two-way box. Front is -y of S; it stands on z = 0."""
    w, d, h = .165, .20, .27; k = dict(parent=S, bake='V'); r = random.Random(seed)
    block('spk', (w, d, h - .006), (0, 0, h / 2 + .003), 'walnut', .05, .0040, 2, parent=S, grain='z')
    for sx in (-1, 1):
        for sy in (-1, 1): lathe('spkFoot', [(0, 0), (.0085, 0), (.0095, .0030), (.0095, .0065), (0, .0065)], 'black', (sx * .066, sy * .082, 0), 12, **k)
    y = -d / 2; F = lambda x, z, o=0: S @ T_(x, y - o, z) @ R_(math.pi / 2, 'X')
    # Baffle, set back from the cabinet's edge
    block('spkBaffle', (w - .016, .003, h - .022), (0, y - .0008, h / 2 + .003), 'absDark', .03, .0012, parent=S)
    zw, zt = .096, .204
    opened('wFrame', [(.0665, .0012), (.0680, .0030), (.0665, .0046), (.0610, .0050), (.0590, .0030)], 'steel', (0, 0, 0), 44, parent=F(0, zw, .0023), bake='V', tint='#6e6d6b')
    opened('wRoll', [(.0600, .0026), (.0585, .0060), (.0555, .0078), (.0520, .0070), (.0498, .0036), (.0488, .0008)], 'black', (0, 0, 0), 40, parent=F(0, zw, .0023), bake='V', smooth=80, tint='#ffffff')
    o = opened('wCone', [(.0496, .0014), (.0440, -.0034), (.0360, -.0096), (.0270, -.0160), (.0185, -.0212)], 'paper', (0, 0, 0), 40, parent=F(0, zw, .0023), bake='V', smooth=80, tint='#4a443b')
    lathe('wDust', [(.0205, -.0200), (.0190, -.0168), (.0140, -.0122), (.0070, -.0098), (0, -.0090)], 'cloth', (0, 0, 0), 26, parent=F(0, zw, .0023), bake='V', smooth=80, tint='#2a2826')
    opened('wWell', [(.0590, .0032), (.0590, -.0004), (.0490, -.0004)], 'black', (0, 0, 0), 40, parent=F(0, zw, .0023), bake='V')
    for i in range(6): a = math.pi / 6 + i * math.pi / 3; screw(F(.0638 * math.cos(a), zw + .0638 * math.sin(a), .0072), .0028)
    opened('tPlate', [(.0365, 0), (.0365, .0020), (.0350, .0036), (.0225, .0034), (.0195, .0008)], 'absDark', (0, 0, 0), 36, parent=F(0, zt, .0023), bake='V', tint='#ffffff')
    opened('tDome', [(.0195, .0008), (.0160, .0002), (.0140, .0030), (.0100, .0062), (.0050, .0080), (0, .0086)], 'gloss', (0, 0, 0), 28, parent=F(0, zt, .0023), bake='V', smooth=80, tint='#201d1a')
    for i in range(3): a = math.pi / 2 + i * 2.094; screw(F(.0292 * math.cos(a), zt + .0292 * math.sin(a), .0060), .0022)
    lathe('spkBadge', [(0, .0012), (.0052, .0012), (.0058, .0004), (.0058, 0)], 'brass', (0, 0, 0), 20, parent=F(.052, .249, .0023), bake='V')
    for x_, z_ in ((-1, .262), (1, .262), (-1, .016), (1, .016)): opened('grillePin', [(.0036, .0002), (.0030, .0016), (.0016, .0004)], 'black', (0, 0, 0), 9, parent=F(x_ * .068, z_ - .004, .0023), bake='V')
    # Terminals and cable at the back
    for s in (-1, 1): lathe('term', [(0, .014), (.0045, .014), (.0052, .012), (.0052, .002), (.0040, 0)], 'gloss', (0, 0, 0), 12, parent=S @ T_(s * .012, d / 2, .070) @ R_(-math.pi / 2, 'X'), bake='V', tint='#c43a24' if s > 0 else '#1a1a1c')


def hifi(x0, cy, zt):
    from room import P
    turntable(T_(x0 + .36, cy, zt) @ R_(math.pi, 'Z'))
    s1, s2 = 1.306, 1.798
    speaker(T_(s1, cy - .040, zt) @ R_(math.pi - .045, 'Z'), 1); speaker(T_(s2, cy - .036, zt) @ R_(math.pi + .07, 'Z'), 2)
    # Speaker wire along the wall to the back of the deck
    b = FRONT + .038
    for i, s in enumerate((s1, s2)):
        for q in (0, 1):
            a = V3((s - .012 + q * .024, cy - .150, zt + .070)); e = V3((x0 + .30 + i * .03 + q * .004, cy - .172, zt + .040)); y = b + .006 * i + q * .0033
            tube('spkWire', curve([a, a + V3((0, -.010, -.010)), (a.x - .02, y, zt + .006), (a.x - .07, y - .002, zt + .0022), ((a.x + e.x) / 2, y + .004 * math.sin(i + 1), zt + .0022), (e.x + .06, y, zt + .0022), (e.x + .015, y - .002, zt + .012), e], 34), .0016, 'gloss', 6, bake='V', tint=('#7d2a1b', '#17171a')[q], smooth=80)


def painted_board(M, w, h, t, rect, seed, P):
    """A painted plank in the xz plane, worn to the pine along its edges."""
    r = random.Random(seed); q = Quads(); W_ = P['white2']; u = ((W_[0] + W_[2]) / 2, (W_[1] + W_[3]) / 2) * 2; nu, nv = max(2, round(w / .05)), max(2, round(h / .05))
    q.sheet((-w / 2, -t / 2, -h / 2), (w, 0, 0), (0, 0, h), rect, nu, nv); q.sheet((w / 2, t / 2, -h / 2), (-w, 0, 0), (0, 0, h), rect, nu, nv)
    for o, a, b, n in (((-w / 2, -t / 2, h / 2), (w, 0, 0), (0, t, 0), nu * 2), ((w / 2, t / 2, -h / 2), (0, 0, h), (0, -t, 0), nv * 2), ((-w / 2, -t / 2, -h / 2), (0, 0, h), (0, t, 0), nv * 2)):
        for i in range(n):
            o_, a_ = V3(o) + V3(a) * i / n, V3(a) / n; q.sheet(o_, a_, b, u, 1, 1, r.choice(('#c29562', '#a8693f', '#93301f', '#a03624')))
    q.done('crateSide', 'print2', parent=M, smooth=20)


def cube_crate(solid):
    """The red crate of scrambled cubes, and the one that got away."""
    from room import P
    from extras import cube_n
    K = T_(1.40, -.98, 0) @ R_(.42, 'Z'); cw, cd, ch = .40, .29, .19; t = .012
    for s in (-1, 1):
        painted_board(K @ T_(0, s * (cd / 2 - t / 2), ch / 2 + .004), cw, ch, t, P['crate'] if s > 0 else [P['crate'][2], P['crate'][1], P['crate'][0], P['crate'][3]], 3 + s, P)
        holed('crateEnd', cd - 2 * t, ch, .100, .030, t, 'print2', K @ T_(s * (cw / 2 - t / 2), 0, ch / 2 + .004) @ R_(math.pi / 2 * s, 'Z'), uv=P['crate'], hz=.042)
        for sx in (-1, 1):
            for z in (.030, .095, .165): screw(K @ T_(sx * (cw / 2 - t / 2), s * (cd / 2 + .0002), z) @ R_(-s * math.pi / 2, 'X'), .0034, 'brass')
        block('crateFoot', (cw - .02, .020, .008), (0, s * (cd / 2 - .030), .004), 'honey', .08, .001, parent=K)
    block('crateF', (cw - 2 * t, cd - 2 * t, .006), (0, 0, .011), 'honey', .06, 0, parent=K)
    solid('crate', 1.17, 1.63, -1.19, -.77, 0, .20)
    q = random.Random(5)
    for i, (x, y, z, s) in enumerate(((-.135, -.075, .043, .057), (-.050, .070, .043, .057), (.045, -.080, .043, .057), (.135, .065, .043, .057), (-.140, .055, .0455, .062), (.135, -.060, .043, .057), (.030, .040, .043, .057), (-.050, -.020, .043, .057), (.005, -.010, .103, .057), (.095, .012, .102, .057), (-.095, .020, .104, .057), (-.075, -.070, .101, .057))):
        up = z > .1; M = K @ T_(x, y, z) @ Euler((q.uniform(-.28, .28) * up, q.uniform(-.28, .28) * up, q.uniform(0, 1.5))).to_matrix().to_4x4()
        cube_n(3, M, s, 60 + i, fine=up)
    c = (1.02, -1.06, .0415); cube_n(3, T_(*c) @ R_(.8, 'Z'), .057, 91, turn=0, live='mvLoose'); pivot('mvLoose', c)


# ---------- Magic ----------
def magic(solid):
    from room import P
    c = V3((1.548, FRONT + .218, TOP)); tilt = T_(*c) @ R_(.35, 'Z')
    k = dict(parent=tilt, bake='V', live='mvHat'); ey = .90; SILK = '#1d1b20'
    def oval(o):
        """Hats are longer than they are wide, and the brim curls up at the sides."""
        for v in o.data.vertices:
            rr = math.hypot(v.co.x, v.co.y); b = max(0, rr - .084) / .045
            v.co.z += -.018 * b ** 1.3 * (v.co.x / max(rr, 1e-6)) ** 4 + .005 * b * (v.co.y / max(rr, 1e-6)) ** 2; v.co.y *= 1 / ey if 0 else 1; v.co.x *= ey
        normals(o.data, 50); return o
    # Upside down on its crown, open to the room. A slight waist, a stiff brim, a lining of dark red
    hh = .156
    oval(opened('hat', [(0, .0004), (.078, .0004), (.0835, .0018), (.0850, .0060), (.0842, .020), (.0815, .045), (.0795, .075), (.0790, .105), (.0800, .130), (.0835, .148), (.0880, .1545), (.1000, .1572), (.1160, .1572), (.1275, .1562)], 'cloth', (0, 0, 0), 60, smooth=60, tint=SILK, **k))
    oval(opened('hatIn', [(.1275, .1602), (.1160, .1606), (.1000, .1606), (.0880, .1590), (.0800, .1540), (.0768, .146)], 'cloth', (0, 0, 0), 60, smooth=60, tint=SILK, **k))
    o = oval(opened('hatLining', [(.0768, .1462), (.0756, .120), (.0752, .095), (.0758, .060), (.0775, .030), (.0785, .012), (.0740, .006), (0, .006)], 'gloss', (0, 0, 0), 48, smooth=60, tint='#7e1d1c', **k))
    oval(lathe('hatEdge', [(.1268, .1560), (.1290, .1568), (.1298, .1582), (.1290, .1598), (.1268, .1604)], 'gloss', (0, 0, 0), 60, smooth=80, tint='#2a272e', **k))
    oval(opened('hatBand', [(.0795, .108), (.0803, .1085), (.0818, .134), (.0838, .1455), (.0836, .1465), (.0828, .1462)], 'gloss', (0, 0, 0), 60, smooth=60, tint='#c9762a', **k))
    oval(opened('hatSweat', [(.0768, .1470), (.0754, .1465), (.0748, .1275), (.0766, .128)], 'absDark', (0, 0, 0), 48, smooth=60, tint='#ffffff', **k))
    pivot('mvHat', c)
    # The rabbit, crouched at the bottom until it is called. It looks into the room
    B = T_(c.x, c.y, TOP + .0075) @ R_(.12, 'Z'); K = dict(parent=B, bake='V', live='mvBunny')
    fur = [((0, -.004, .024), (.040, .038, .030)), ((0, .003, .046), (.030, .029, .024)), ((0, .006, .074), (.0275, .029, .0245)), ((-.0115, .0275, .066), (.0145, .0130, .0120)), ((.0115, .0275, .066), (.0145, .0130, .0120)), ((0, .031, .0735), (.0095, .0095, .0085)),
           ((-.0235, .034, .040), (.0095, .0130, .0085)), ((.0235, .034, .040), (.0095, .0130, .0085)), ((-.025, .018, .035), (.0105, .015, .011)), ((.025, .018, .035), (.0105, .015, .011))]
    CR, CA = lin('#efe4d0'), lin('#b57a45')
    o = blob('bunny', fur, 'cotton', .0050, **K); IB = B.inverted()
    def coat(p, n):
        q = IB @ p; a = max(0, min(1, (.020 - (q - V3((.019, .018, .083))).length) / .006));  f = .95 + .07 * noise.noise(q * 90)
        return tuple((x + (y - x) * a) * f for x, y in zip(CR, CA))
    recolour(o, coat)
    for q in o.data.uv_layers['uv0'].data: q.uv = q.uv * 1.8
    def onto(a, d):
        """Where a line from a along d meets the fur."""
        ok, p, n, _ = body.ray_cast(V3(a), V3(d).normalized()); return p, n
    body = o
    for s in (-1, 1):
        # Ears: a cupped leaf, warm inside
        n = 12; bm = bmesh.new(); g = []
        for i in range(n + 1):
            t = i / n; w = .0115 * math.sin(math.pi * min(1, .16 + .84 * t) ** .9) ** .75 * (1 if t < 1 else 0) + .0004; ctr = V3((s * (.011 + .012 * t + .004 * t * t), -.004 - .012 * t * t * (1.6 if s > 0 else .7), .088 + .058 * t))
            g.append([bm.verts.new(ctr + V3((w * u, -.0050 * (1 - u * u) + .0015, 0))) for u in (-1, -.6, 0, .6, 1)])
        for a, b in zip(g, g[1:]):
            for i in range(4): bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
        bm.normal_update(); o = make('bunnyEar', bm, 'cotton', smooth=80, recalc=False, **K); m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = .0030; m.offset = 0; apply(o); paint(o.data, None); normals(o.data, 80)
        recolour(o, lambda p, n: tuple(x * (.95 + .14 * noise.noise(p * 120)) for x in (lin('#dd9f88') if (IB.to_3x3() @ n).y > .35 and abs((IB @ p).x - s * .019) < .0085 else (CA if s > 0 else CR))))
        e, n = onto((s * .060, .055, .0850), (-s * .060, -.047, -.0050)); E = B @ along(n, at=e - n * .0006)
        lathe('bunnyEye', [(0, .0046), (.0024, .0040), (.0042, .0020), (.0048, -.0010)], 'gloss', (0, 0, 0), 14, smooth=80, tint='#120d0b', **{**K, 'parent': E})
        lathe('bunnyGlint', [(0, .0002), (.0009, 0)], 'paper', (.0012, .0016, .0043), 8, **{**K, 'parent': E})
        for i in range(3):
            a = onto((s * .0135, .09, .0668 + .0015 * (1 - i)), (0, -1, 0))[0]; tube('whisker', [a, a + V3((s * .012, .004, .001 - .002 * i)), a + V3((s * .027, .002, .003 - .005 * i))], .00022, 'paper', 4, **K)
        for i in (-1, 1): box('toe', (.0006, .0060, .0040), (s * .0235 + i * .0030, .0452, .0395), 'rug', 0, 1, tint='#b08d72', **K)
    lathe('bunnyNose', [(0, .0028), (.0024, .0023), (.0036, .0004), (.0032, -.001)], 'gloss', (0, 0, 0), 12, tint='#c9776a', **{**K, 'parent': B @ along(V3((0, 1, .35)), at=onto((0, .09, .0775), (0, -1, 0))[0])})
    for s in (-1, 1): tube('bunnyMouth', curve([onto((x_, .09, z_), (0, -1, 0))[0] + V3((0, .0003, 0)) for x_, z_ in ((0, .0750), (0, .0715), (s * .0035, .0697), (s * .0064, .0706))], 7), .00045, 'gloss', 4, tint='#7a4b3e', **K)
    pivot('mvBunny', (c.x, c.y, TOP + .0075))
    # Wand, lying along the front edge
    M = T_(1.348, FRONT + .378, TOP + .0064) @ R_(-.10, 'Z') @ R_(math.pi / 2, 'Y'); K = dict(parent=M, bake='V', live='mvWandM'); L = .30
    lathe('wand', [(.0060, -L / 2 + .034 + (L - .068) * i / 7) for i in range(8)], 'gloss', (0, 0, 0), 16, tint='#141316', **K)
    for s in (-1, 1): lathe('wandTip', [(.0063, 0), (.0064, .001), (.0064, .017), (.0064, .0325), (.0056, .0340), (0, .0342)], 'gloss', (0, 0, s * (L / 2 - .034)), 16, (0 if s > 0 else math.pi, 0, 0), tint='#efe4cc', **K)
    pivot('mvWandM', M @ V3((0, 0, 0)))
    # A deck fanned by one hand, and four coins
    M = T_(1.812, FRONT + .380, TOP + .0006); n = 17
    for i in range(n):
        a = .80 - 1.60 * i / (n - 1); q = M @ R_(math.pi + a + .02 * math.sin(i * 5), 'Z') @ T_(0, .052, .0003 + i * .00042) @ R_(-math.pi / 2, 'X')
        f = ('face0', 'face1', 'face2', 'face3')[i % 4]
        o = panel('fanCard', .060, .084, 'print2', (0, 0, 0), uv=P[f], nx=2, ny=3, parent=q, bake='V')
        bm = bmesh.new(); vs = [bm.verts.new((x, 0, z)) for x, z in ((-.030, -.042), (.030, -.042), (.030, .042), (-.030, .042))]; v2 = [bm.verts.new((v.co.x, .0004, v.co.z)) for v in vs]
        for a_ in range(4): bm.faces.new((vs[a_], v2[a_], v2[(a_ + 1) % 4], vs[(a_ + 1) % 4]))
        bm.normal_update(); make('fanEdge', bm, 'paper', parent=q, bake='V', tint='#d9cfba')
    coin = [(0, .0011), (.0085, .0011), (.0092, .0015), (.0100, .0011), (.0108, .0011), (.0114, .0020), (.0124, .0020), (.0128, .0014), (.0128, .0002), (.0122, 0)]
    for i, (x, y, z, m, t) in enumerate(((1.232, .318, 0, 'brass', 0), (1.2335, .3165, .0021, 'steel', 0), (1.262, .331, 0, 'brass', 0), (1.6480, .352, 0, 'steel', 0))):
        lathe('coin', coin, m, (x, FRONT + y, TOP + z), 26, (t, 0, i), bake='V', smooth=25)
        for j in range(3): box('coinMark', (.0046, .0046, .0004), (x + .0036 * math.cos(j * 2.094 + i), FRONT + y + .0036 * math.sin(j * 2.094 + i), TOP + z + .0012), m, 0, 1, (0, 0, j * 2.094 + i), bake='V')


def silk():
    """A silk square dropped over the front edge."""
    co = cloth('silk', 'co').astype(float); uv = cloth('silk', 'uv').astype(float); T = cloth('silk', 'tri')
    # Silk is thinner than the solver's cloth: ease out the smallest lumps, keep it off the wood
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); deg = np.bincount(E.ravel(), minlength=len(co))[:, None]
    for _ in range(1):
        s = np.zeros_like(co)
        for i in range(3): s[:, i] = np.bincount(E[:, 0], co[E[:, 1], i], len(co)) + np.bincount(E[:, 1], co[E[:, 0], i], len(co))
        co = co * .4 + s / deg * .6
    hang = co[:, 1] > .002; co[~hang, 2] = np.maximum(co[~hang, 2], .0016); co *= .64; co += np.array((1.618, FRONT + .3965, TOP + .0004))
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0'); vs = [bm.verts.new(p) for p in co]
    for t in T:
        f = bm.faces.new([vs[i] for i in t])
        for lp, i in zip(f.loops, t): lp[l].uv = uv[i] * 1.5
    bm.normal_update(); C, B_ = '#d8952c', '#f0dcae'; o = make('silk', bm, 'cotton', uv=None, recalc=False, bake='V', smooth=180, tint=C)
    c = o.data.color_attributes['col'].data; A, B = lin(C), lin(B_)
    for li, lp in enumerate(o.data.loops): q = uv[lp.vertex_index]; e = min(q[0], q[1], 1 - q[0], 1 - q[1]); c[li].color = (*(B if .04 < e < .09 else A), 1)


def plane(at, turn, live='mvPlane'):
    """A folded dart, 24 cm. Two wings over a keel, each fold two sheets thick."""
    M = T_(*at) @ R_(turn, 'Z') @ R_(.05, 'X'); L, w, h = .245, .074, .036; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    def tri(*p, n=4):
        p = [V3(q) for q in p]
        for i in range(n):
            for j in range(n - i):
                for up in (0, 1):
                    if up and i + j > n - 2: continue
                    q = [(i, j), (i + 1, j), (i, j + 1)] if not up else [(i + 1, j + 1), (i, j + 1), (i + 1, j)]
                    f = bm.faces.new([bm.verts.new(p[0] + (p[1] - p[0]) * a / n + (p[2] - p[0]) * b / n) for a, b in q])
                    for lp in f.loops: lp[l].uv = (lp.vert.co.y, lp.vert.co.x + lp.vert.co.z)
    # Nose at +y. The dart rests on its keel and one wing tip
    nose = V3((0, L / 2, .010)); tail = -L / 2
    for s in (-1, 1):
        rt, kt, wt = V3((s * .0022, tail, h)), V3((s * .0004, tail, 0)), V3((s * w, tail + .004, h + .006 - .010 * (s > 0))); nk = V3((s * .0002, L / 2 - .012, .004))
        tri(nose, rt, wt); tri(nose + V3((0, 0, .0004)), rt.lerp(wt, .02) + V3((0, .002, .0009)), rt.lerp(wt, .52) + V3((0, .004, .0011)))
        tri(nose, nk, rt); tri(nk, kt, rt)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.normal_update()
    o = make('paperPlane', bm, 'paper', parent=M, uv=None, bake='V', live=live, smooth=12, recalc=False, tint='#f3ecdc')
    m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = .0006; m.offset = 0; m.use_rim = True; apply(o); paint(o.data, '#f3ecdc'); normals(o.data, 12)
    pivot(live, M @ V3((0, 0, .02)))


# ---------- The camera ----------
def camera(C):
    """A small mirrorless on the tripod head. Lens looks along -y of C."""
    from room import P
    k = dict(parent=C, bake='V'); AX = (.008, -.020, .002)
    block('camLow', (.124, .036, .050), (.001, .008, -.006), 'black', .03, .006, 3, **k)
    block('camTop', (.126, .038, .022), (.001, .008, .028), 'steel', .03, .005, 2, tint='#5a5b5e', **k)
    block('camHide', (.110, .0388, .040), (.005, .008, -.006), 'absDark', .02, .002, **k)
    loft('camGrip', [(-.0265, .012, .050, .005, 0), (-.0240, .020, .060, .008, 0), (-.0160, .026, .066, .009, 0), (.0100, .027, .068, .009, 0)], 'absDark', (-.0500, 0, -.001), n=4, smooth=60, **k)
    loft('camHump', [(-.0170, .026, .012, .004, .004), (-.0150, .036, .018, .006, .006), (.0100, .040, .020, .006, .007), (.0290, .034, .018, .005, .006)], 'steel', (.008, .002, .040), n=3, smooth=50, tint='#5a5b5e', **k)
    block('eyecup', (.030, .010, .019), (.008, .0345, .044), 'black', .03, .004, 2, **k); block('camScreen', (.076, .004, .050), (-.004, .0285, -.006), 'gloss', .03, .0015, tint='#17191d', **k)
    for s in (-1, 1): block('shoeRail', (.0030, .017, .0024), (.008 + s * .0085, .004, .0579), 'steel', .02, .0004, **k)
    block('shoePlate', (.0190, .017, .0008), (.008, .004, .0567), 'steel', .02, 0, **k)
    def knurl(name, r, h, at, mat='steel', n=36, rot=(0, 0, 0), d=.0004, **q):
        o = lathe(name, [(0, h), (r * .82, h), (r * .95, h * .93), (r, h * .80), (r, h * .12), (r * .95, 0)], mat, at, n, rot, smooth=20, **{**k, **q})
        for v in o.data.vertices:
            if math.hypot(v.co.x, v.co.y) > r * .97 and round(math.atan2(v.co.y, v.co.x) / 2 / math.pi * n) % 2: v.co.x *= 1 - d / r; v.co.y *= 1 - d / r
        normals(o.data, 20); return o
    knurl('camDial', .0105, .0085, (-.0200, .008, .0390)); u0, v0, u1, v1 = P['dial']; bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    f = bm.faces.new([bm.verts.new((.0086 * math.cos(a), .0086 * math.sin(a), 0)) for a in [2 * math.pi * i / 20 for i in range(20)]])
    for lp in f.loops: q = lp.vert.co / .0088; lp[l].uv = ((u0 + u1) / 2 + (u1 - u0) / 2 * q.x, (v0 + v1) / 2 + (v1 - v0) / 2 * q.y)
    bm.normal_update(); make('dialFace', bm, 'print2', (-.0200, .008, .0477), uv=None, recalc=False, **k)
    knurl('camDial2', .0080, .0060, (-.0435, .014, .0390), n=30); knurl('camDial3', .0085, .0055, (.0480, .008, .0390), n=30)
    lathe('shutter', [(0, .0062), (.0042, .0058), (.0052, .0046), (.0052, .0020), (.0078, .0016), (.0082, 0)], 'steel', (-.0500, -.0100, .0385), 18, (.16, 0, 0), **k)
    lathe('camRec', [(0, .003), (.0028, .0026), (.0036, 0)], 'gloss', (-.030, -.0125, .034), 14, (math.pi / 2, 0, 0), parent=C, bake='N', live='rec')
    # Lens: mount, body, a ribbed focus ring that turns, scale, deep glass in several shells
    R = (math.pi / 2, 0, 0); ax = V3((.008, -.011, -.002)); z = lambda p: p
    lathe('camMount', [(.0350, 0), (.0350, .0030), (.0330, .0040), (.0300, .0040)], 'steel', ax, 48, R, **k)
    lathe('camLens', [(.0300, .003), (.0315, .005), (.0318, .0180), (.0300, .0190), (.0300, .0390), (.0312, .0400), (.0312, .0560), (.0318, .0570), (.0318, .0660), (.0300, .0670), (.0288, .0665), (.0282, .0600), (.0262, .0590), (.0258, .0520), (.0235, .0510), (.0225, .0440)], 'absDark', ax, 56, R, smooth=30, tint='#ffffff', **k)
    q = dict(parent=C, bake='V', live='mvLens'); n = 72
    o = lathe('lensRing', [(.0302, .0196), (.0322, .0200), (.0330, .0210), (.0330, .0374), (.0322, .0384), (.0302, .0388)], 'black', ax, n, R, smooth=25, **q)
    for v in o.data.vertices:
        a = round(math.atan2(v.co.y, v.co.x) / 2 / math.pi * n) % 4
        if math.hypot(v.co.x, v.co.y) > .0325 and a in (2, 3): v.co.x *= .966; v.co.y *= .966
    normals(o.data, 25)
    box('lensDot', (.0022, .0100, .0006), ax + V3((0, -.029, .0331)), 'gloss', 0, 1, tint='#e0a03a', **q)
    s = 40; pts = [ax + V3((.03136 * math.sin(2 * math.pi * i / s), -.0480, .03136 * math.cos(2 * math.pi * i / s))) for i in range(s + 1)]
    ribbon('lensScale', pts, [V3((0, .0062, 0))] * (s + 1), 'print2', P['lens'], 20, **k)
    opened('lensGlass', [(.0230, .0512), (.0160, .0538), (.0080, .0555), (0, .0560)], 'gloss', ax, 40, R, smooth=80, tint='#1c1426', **k)
    opened('lensGlow', [(.0135, .0551), (.0120, .0556), (.0085, .0562)], 'gloss', ax + V3((0, .0002, 0)), 40, R, smooth=80, tint='#3a2a5e', **k)
    opened('lensRim', [(.0312, .0668), (.0300, .0674), (.0265, .0672)], 'steel', ax, 48, R, tint='#4c4d50', **k)
    pivot('mvLens', C @ (ax + V3((0, -.029, 0)))); lib.lensAxis = C.to_3x3() @ V3((0, -1, 0))
    # Strap: flat webbing on two rings, hanging in a loop
    for s in (-1, 1): tube('strapRing', [(s * (.0665 + .0050 * (1 - math.cos(a))), .008, .0300 + .0055 * math.sin(a)) for a in [2 * math.pi * i / 12 for i in range(13)]], .0009, 'steel', 6, caps=False, **k)
    pts = curve([(-.0730, .008, .026), (-.0790, .022, -.020), (-.0690, .044, -.100), (-.0350, .056, -.178), (.0130, .056, -.206), (.0530, .050, -.170), (.0770, .036, -.090), (.0830, .020, -.015), (.0745, .008, .026)], 44); sd = []
    for i in range(45):
        t = i / 44; tn = (pts[min(44, i + 1)] - pts[max(0, i - 1)]).normalized(); tw = 1.15 * math.sin(math.pi * t * 1.6 + .5); n = V3((-math.cos(math.pi * t) * math.cos(tw), -.25 - abs(math.sin(tw)), .4 - math.sin(math.pi * t))).normalized(); a = tn.cross(n).normalized(); sd.append(a * (.0052 if 3 < i < 41 else .0036))
    nm = [(pts[min(44, i + 1)] - pts[max(0, i - 1)]).normalized().cross(sd[i].normalized()) for i in range(45)]
    for w in (1, -1):
        face = lambda h: [p + n * w * h for p, n in zip(pts, nm)]
        ribbon('camStrap', face(.0006), [q * w for q in sd], 'cloth', tint='#c9702f', **k)
        for a, b in ((0, 7), (37, 44)): ribbon('strapEnd', face(.0013)[a:b + 1], [q * 1.12 * w for q in sd[a:b + 1]], 'absDark', tint='#ffffff', **k)


def tripod(c, C):
    k = dict(bake='V')
    for i in range(3):
        a = i * 2.094 + .35; d = V3((math.cos(a), math.sin(a), 0)); p0, p1 = c + d * .034 + V3((0, 0, 1.030)), c + d * .30 + V3((0, 0, .010)); at = p0.lerp
        tube('triLeg', [at(p1, q) for q in (0, .1, .2, .3, .40)], .0135, 'absDark', 12, tint='#ffffff', **k); tube('triLeg2', [at(p1, q) for q in (.38, .5, .6, .70)], .0108, 'steel', 12, tint='#77787a', **k); tube('triLeg3', [at(p1, q) for q in (.68, .8, .9, .985)], .0082, 'steel', 10, tint='#8b8c8e', **k)
        ax = (p1 - p0).normalized()
        for q, r in ((.40, .0162), (.70, .0134)):
            M = along(ax, at=at(p1, q)); lathe('triLock', [(r * .82, -.020), (r, -.018), (r, .012), (r * .86, .016)], 'black', (0, 0, 0), 14, parent=M, **k); block('triFlip', (.010, .006, .030), (0, r + .002, -.002), 'absGrey', .03, .0015, parent=M, tint='#8b867c', **k); tube('flipPin', [(-.008, r - .001, .010), (.008, r - .001, .010)], .0018, 'steel', 6, parent=M, **k)
        # Foam grip on one leg
        if i == 0: lathe('triFoam', [(.0136, 0), (.0170, .004), (.0172, .06), (.0172, .12), (.0170, .176), (.0136, .180)], 'black', (0, 0, 0), 16, parent=along(ax, at=at(p1, .10)), **k)
        opened('triFoot', [(0, -.010), (.0115, -.009), (.0140, -.004), (.0135, .008), (.0105, .013), (.0080, .0145)], 'black', p1, 16, **k)
        block('triHinge', (.026, .034, .034), c + d * .030 + V3((0, 0, 1.034)), 'absDark', .03, .004, 2, (0, 0, a), tint='#ffffff', **k); lathe('triBolt', [(0, .003), (.0050, .003), (.0055, 0)], 'steel', c + d * .034 + V3((-math.sin(a), math.cos(a), 0)) * .017 + V3((0, 0, 1.034)), 6, (-math.pi / 2, 0, a), **k)
        tube('triBrace', [c + V3((0, 0, .62)), p0.lerp(p1, .39) - d * .004], .0042, 'steel', 7, tint='#77787a', **k)
    tube('triCol', [c + V3((0, 0, z)) for z in (.58, .75, .90, 1.02, 1.10, 1.186)], .0130, 'steel', 16, tint='#8b8c8e', **k)
    lathe('triHub', [(0, -.012), (.0170, -.010), (.0180, 0), (.0180, .016), (.013, .018)], 'black', c + V3((0, 0, .612)), 16, **k)
    lathe('triCrown', [(.0130, -.034), (.0260, -.030), (.0320, -.012), (.0320, .014), (.0250, .026), (.0190, .030), (.0190, .042), (.0130, .044)], 'black', c + V3((0, 0, 1.035)), 28, **k)
    # Crank that lifts the column
    M = T_(c.x, c.y, 1.050) @ R_(.9, 'Z'); tube('crank', curve([(.018, 0, 0), (.034, 0, 0), (.038, 0, -.008), (.040, 0, -.040)], 10), .0030, 'steel', 7, parent=M, **k); lathe('crankKnob', [(0, .009), (.0060, .008), (.0066, 0), (.0060, -.008), (0, -.009)], 'black', (.046, 0, -.040), 14, (0, math.pi / 2, 0), parent=M, **k)
    # Pan head
    k['parent'] = C
    lathe('panBase', [(0, -.100), (.0230, -.099), (.0255, -.096), (.0255, -.084), (.0220, -.081), (0, -.081)], 'absDark', (0, 0, 0), 28, tint='#ffffff', **k)
    loft('panHead', [(-.024, .030, .030, .008, 0), (-.018, .040, .040, .010, 0), (.018, .040, .040, .010, 0), (.024, .030, .030, .008, 0)], 'absDark', (0, 0, -.064), n=4, smooth=50, tint='#ffffff', **k)
    for s in (-1, 1): lathe('panKnob', [(0, .020), (.0095, .019), (.0110, .016), (.0110, .004), (.0060, 0)], 'black', (s * .020, 0, -.064), 12, (0, s * math.pi / 2, 0), smooth=20, **k)
    block('quick', (.052, .054, .010), (.004, 0, -.0385), 'steel', .03, .002, tint='#77787a', **k); block('quickPad', (.044, .046, .0030), (.004, 0, -.0322), 'black', .03, .0006, **k); block('quickLever', (.007, .030, .006), (.034, .006, -.0400), 'absGrey', .02, .0015, tint='#c9552e', **k)
    A = curve([(0, .022, -.066), (.022, .100, -.094), (.040, .165, -.122)], 8); tube('panArm', A, .0045, 'steel', 9, tint='#8b8c8e', **k)
    e = (A[-1] - A[-2]).normalized(); g = [A[-1] + e * q for q in (-.006, 0, .02, .04, .06, .08, .094, .098)]; tube('panGrip', g, lambda t: (.0070, .0100, .0092, .0096, .0092, .0098, .0094, .0060)[round(t * 7)], 'black', 12, smooth=60, **k)


def build(solid):
    y, z = FRONT, 1.70
    peg = lambda x: z + .0115                      # top of a peg where a loop rests
    cap(-.850, peg(0)); jacket(-.668, peg(0)); tote(-.355, peg(0))
    for i, (x, dy, a, lift) in enumerate(((-.735, .215, .20, 0), (-.612, .235, -.13, 0))):
        shoe(T_(x, y + dy, .0002) @ R_(a, 'Z'), 1 if i else -1, 5 + i)
    skateboard(-.345)
    solid('skateboard', -.46, -.23, y, y + .30, 0, .80); solid('shoes', -.80, -.55, y, y + .39, 0, .10)
    football((.80, -1.425, .0955), .095)
    record_crate((1.588, -1.520, 0), .06, solid)
    magic(solid); silk()
    # Top of the first speaker: where the paper plane came down
    plane((1.316, FRONT + .180, TOP + .2712), 2.25)
