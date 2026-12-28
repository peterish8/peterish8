"""Shapes shared by the desk corner: skins over rings, holes cut with a chamfered lip, turned wood, and ageing."""
import bpy, bmesh, math, json, os
from mathutils import Vector, Matrix, noise
from lib import make, normals, lin, rrect, curve, rnd, HERE


def ring_pts(w, h, r, n=4, m=0, off=0):
    """Rounded rectangle, grown by `off`, with m extra points along each straight side."""
    p = rrect(w + 2 * off, h + 2 * off, max(r + off, 1e-4), n)
    if not m:
        return p
    q = []
    for i, a in enumerate(p):
        q.append(a)
        if i % (n + 1) == n:
            b = p[(i + 1) % len(p)]
            q += [(a[0] + (b[0] - a[0]) * k / (m + 1), a[1] + (b[1] - a[1]) * k / (m + 1)) for k in range(1, m + 1)]
    return q


def skin(rings, caps=(True, True), loop=False):
    """Skin over rings of equal length. loop joins the last ring to the first."""
    bm = bmesh.new()
    R = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(R[0])
    for a, b in zip(R, R[1:] + (R[:1] if loop else [])):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps[0] and not loop:
        bm.faces.new(R[0][::-1])
    if caps[1] and not loop:
        bm.faces.new(R[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


def dome(rings, tip):
    """Open skin closed at the end by a fan to one point."""
    bm = skin(rings, (True, False)); bm.verts.ensure_lookup_table()
    n = len(rings[0]); last = bm.verts[len(rings) * n - n:len(rings) * n]
    c = bm.verts.new(tip)
    for i in range(n):
        bm.faces.new((last[i], last[(i + 1) % n], c))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
    return bm


def along_y(secs, n=8, m=0):
    """Rings for lofts along y: (y, width, height, radius, z offset, x offset)."""
    return [[Vector((p[0] + (s[5] if len(s) > 5 else 0), s[0], p[1] + (s[4] if len(s) > 4 else 0))) for p in ring_pts(s[1], s[2], s[3], n, m)] for s in secs]


def along_z(secs, n=6, m=0):
    """Rings for lofts along z: (z, width, depth, radius, y offset)."""
    return [[Vector((p[0], p[1] + (s[4] if len(s) > 4 else 0), s[0])) for p in ring_pts(s[1], s[2], s[3], n, m)] for s in secs]


def hole(at, u, v, w, h, r=0, depth=.006, lip=.0006, n=2):
    """A cutter for carve(): an opening at a point of a surface, spanned by u and v, with a chamfered lip.
    Its lip keeps the body's material; walls are 1, the floor is 2."""
    at, u, v = Vector(at), Vector(u).normalized(), Vector(v).normalized()
    d = u.cross(v)           # into the body
    o = (lambda g: ring_pts(w, h, r, n, 0, g)) if r else (lambda g: [(s * (w / 2 + g), t * (h / 2 + g)) for s, t in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
    R = [[at + u * p[0] + v * p[1] + d * z for p in o(g)] for z, g in ((-.004, lip), (0, lip), (lip, 0), (depth, 0))]
    bm = skin(R)
    for f in bm.faces:
        c = (f.calc_center_median() - at).dot(d)
        f.material_index = 2 if c > depth - 1e-6 else 1 if c > lip * 1.01 else 0
    return bm


AX, AY, AZ = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def front(x, y, z, w, h, r=0, depth=.006, lip=.0006, n=2):
    """A hole in something facing the chair."""
    return hole((x, y, z), AZ, AX, h, w, r, depth, lip, n)


def side(s, x, y, z, w, h, r=0, depth=.006, lip=.0006, n=2):
    """A hole in a cheek: w along y, h up. s is the side."""
    return hole((x, y, z), *((AY, AZ, w, h) if s < 0 else (AZ, AY, h, w)), r, depth, lip, n)


def above(x, y, z, w, h, r=0, depth=.006, lip=.0006, n=2):
    return hole((x, y, z), AY, AX, h, w, r, depth, lip, n)


def slab(size, at, rot=None):
    """A plain box cutter, dark all round."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    M = Matrix.Translation(at) @ (rot or Matrix())
    for q in bm.verts:
        q.co = M @ Vector([q.co[i] * size[i] for i in range(3)])
    for f in bm.faces:
        f.material_index = 1
    bm.normal_update()
    return bm


def carve(bm, cutters):
    """Cut holes out of a closed body. Returns the body and the inside of the holes, apart."""
    def ob(name, b):
        me = bpy.data.meshes.new(name); b.to_mesh(me); b.free()
        for i in range(3):
            me.materials.append(bpy.data.materials.get(f'cut{i}') or bpy.data.materials.new(f'cut{i}'))
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
    all_ = bmesh.new()
    for c in cutters:
        me = bpy.data.meshes.new('t'); c.to_mesh(me); c.free(); all_.from_mesh(me); bpy.data.meshes.remove(me)
    a, b = ob('carveA', bm), ob('carveB', all_)
    m = a.modifiers.new('b', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = b; m.solver = 'EXACT'; m.material_mode = 'INDEX'; m.use_self = True   # cutters may overlap
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(dg), depsgraph=dg)
    body, inner = bmesh.new(), bmesh.new()
    for t, keep in ((body, lambda i: i == 0), (inner, lambda i: i > 0)):
        t.from_mesh(me)
        bmesh.ops.delete(t, geom=[f for f in t.faces if not keep(f.material_index)], context='FACES')
        t.normal_update()
    for o in (a, b):
        q = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(q)
    bpy.data.meshes.remove(me)
    for f in body.faces:
        f.material_index = 0
    return body, inner


def tone(o, fn):
    """Per-corner colour from the position and normal in the piece's own space."""
    me = o.data
    a = me.color_attributes['col'].data
    for p in me.polygons:
        for li in p.loop_indices:
            c = fn(me.vertices[me.loops[li].vertex_index].co, p.normal)
            a[li].color = (*c, 1)
    return o


def facing(o, want):
    """An open piece has no outside to work out, so say which way it faces: want(centre, normal) sums above zero."""
    me = o.data
    if sum(want(p.center, p.normal) * p.area for p in me.polygons) < 0:
        me.flip_normals(); normals(me, 60)
    return o


def mix(a, b, t):
    t = max(0, min(1, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def aged(seed=0, light='#fffaf0', dark='#f1dfba', amount=1.0):
    """Old ABS yellows unevenly: more on top and on the sunny left side, less where hands and labels kept it covered."""
    A, B = lin(light), lin(dark)
    def f(c, n):
        k = .30 + .30 * max(0, n.z) + .20 * max(0, -n.x) + .45 * noise.noise(Vector((c.x * 7 + seed, c.y * 7, c.z * 7)))
        return mix(A, B, k * amount)
    return f


def pit(axis, at, depth, top='#9c8f78', dust='#b6a88c'):
    """Inside of a hole: dusty near the opening, dark further in. axis points into the body."""
    axis, at = Vector(axis), Vector(at); T, D = lin(top), lin(dust)
    def f(c, n):
        k = max(0, min(1, (c - at).dot(axis) / depth))
        return mix(D if n.z > .5 else T, (.004, .004, .005), k ** .45)
    return f


def turned(name, a, b, prof, mat, seg=12, sub=1, **k):
    """Turned wood between two points: prof is (0..1 along, radius)."""
    a, b = Vector(a), Vector(b); d = (b - a); L = d.length; d.normalize()
    s = d.orthogonal().normalized(); t = d.cross(s)
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    R = [[bm.verts.new(a + d * (L * z) + (s * math.cos(2 * math.pi * i / seg) + t * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)] for z, r in prof]
    for q, (A, B) in enumerate(zip(R, R[1:])):
        for i in range(seg):
            j = (i + 1) % seg
            f = bm.faces.new((A[i], A[j], B[j], B[i]))
            for lp, (u, v) in zip(f.loops, ((q, i), (q, i + 1), (q + 1, i + 1), (q + 1, i))):
                lp[l].uv = (prof[u][0] * L, v / seg * 6.283 * .012)
    bm.faces.new(R[0][::-1]); bm.faces.new(R[-1]); bm.normal_update()
    return make(name, bm, mat, uv=None, bake='V', smooth=50, **k)


def ball(name, r, at, mat, u=16, v=12, squash=1, **k):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    for q in bm.verts:
        q.co.z *= squash
    bm.normal_update()
    return make(name, bm, mat, at, bake='V', smooth=80, **k)


def screw(at, n, r=.0032, M=None, mat='steel', turn=0, **k):
    """Pan-head screw with a cross slot."""
    n = Vector(n).normalized(); q = n.to_track_quat('Z', 'Y').to_matrix().to_4x4(); m = (M or Matrix()) @ Matrix.Translation(at) @ q @ Matrix.Rotation(turn, 4, 'Z')
    p = [(r, 0), (r, r * .28), (r * .72, r * .55), (r * .5, r * .60)]
    bm = dome([[Vector((a * math.cos(2 * math.pi * i / 12), a * math.sin(2 * math.pi * i / 12), z)) for i in range(12)] for a, z in p], (0, 0, r * .62))
    make('screw', bm, mat, parent=m, bake='V', smooth=60, **k)
    for a in (0, math.pi / 2):
        s = slab((r * 1.15, r * .22, r * .05), (0, 0, r * .62), Matrix.Rotation(a, 4, 'Z'))
        for f in s.faces:
            f.material_index = 0
        make('screwSlot', s, 'black', parent=m, bake='V', **k)


def label(name, w, h, uv, parent, mat='printDesk', z=0, nx=1, ny=1, bend=None, bake='V', **k):
    """A flat print facing +z."""
    bm = bmesh.new(); l = bm.loops.layers.uv.new('uv0')
    g = [[bm.verts.new(((i / nx - .5) * w, (j / ny - .5) * h, z + (bend(i / nx, j / ny) if bend else 0))) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (uv[0] + (uv[2] - uv[0]) * a / nx, uv[1] + (uv[3] - uv[1]) * b / ny)
    bm.normal_update()
    return make(name, bm, mat, parent=parent, uv=None, recalc=False, bake=bake, **k)


_solids = {}


def sculpted(name, key, mat, scale=1, **k):
    """A solid made by sculta/desk.mjs, in millimetres there and metres here."""
    if not _solids:
        _solids.update(json.load(open(os.path.join(HERE, '../sculta/desk.json'))))
    q = _solids[key]; bm = bmesh.new()
    V = [bm.verts.new(Vector(q['v'][i:i + 3]) * .001 * scale) for i in range(0, len(q['v']), 3)]
    for f in q['f']:
        if len(set(f)) > 2 and not bm.faces.get([V[i] for i in f]):
            bm.faces.new([V[i] for i in f])
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5); bm.normal_update()
    return make(name, bm, mat, **k)
