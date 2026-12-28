"""Modelling helpers. Metres, Z up. Every object carries:
  uv0   material UV in metres (the material divides by its tile size)
  col   per-corner tint that multiplies the texture
  bake  'A' room lightmap, 'B' desk lightmap, 'V' light stored per vertex
"""
import bpy, bmesh, math, random, json, os
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
MATS = json.load(open(HERE + '/../materials.json'))
TEX = os.environ.get('ROOM_TEX', os.path.join(os.path.dirname(os.path.abspath(__file__)), '../build/tex'))
rnd = random.Random(12)
pivots = {}   # where each moving piece turns: tag -> point in the room


# Where light comes from, for light.py: LED lines ((from), (to), (facing)), spots ((at), (aim)), globes (x, y, z, radius)
strips, halo, spots, globes = [], [], [], []


def pivot(tag, at):
    """Pieces made with live='mvSomething' move as one rigid body in the page, about this point."""
    pivots[tag] = [float(q) for q in at]


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def image(name, colour):
    key = name + '.png'
    im = bpy.data.images.get(key) or bpy.data.images.load(f'{TEX}/{key}')
    im.name = key
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return im


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    d = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    p = N['Principled BSDF']
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'uv0'
    mp = N.new('ShaderNodeMapping')
    s = 1 / d['tile'] if 'tile' in d else 1
    mp.inputs['Scale'].default_value = (s, s, 1)
    L.new(uv.outputs[0], mp.inputs[0])
    tint = N.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1
    vc = N.new('ShaderNodeVertexColor'); vc.layer_name = 'col'
    base = N.new('ShaderNodeMix'); base.data_type = 'RGBA'; base.blend_type = 'MULTIPLY'; base.inputs[0].default_value = 1
    t = N.new('ShaderNodeTexImage')
    if 'tex' in d:
        t.image = image(d['tex'] + '_c', True)
    else:
        t.image = image(d['atlas'], True)
    L.new(mp.outputs[0], t.inputs[0])
    L.new(t.outputs[0], tint.inputs[6]); tint.inputs[7].default_value = (*lin(d['tint']), 1)
    L.new(tint.outputs[2], base.inputs[6]); L.new(vc.outputs[0], base.inputs[7])
    L.new(base.outputs[2], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = d['rough']
    if 'tex' in d:
        n = N.new('ShaderNodeTexImage'); n.image = image(d['tex'] + '_n', False)
        L.new(mp.outputs[0], n.inputs[0])
        sep = N.new('ShaderNodeSeparateColor'); L.new(n.outputs[0], sep.inputs[0])
        com = N.new('ShaderNodeCombineColor'); com.inputs[2].default_value = 1
        L.new(sep.outputs[0], com.inputs[0]); L.new(sep.outputs[1], com.inputs[1])
        nm = N.new('ShaderNodeNormalMap'); nm.uv_map = 'uv0'; nm.inputs[0].default_value = d.get('relief', .5)
        L.new(com.outputs[0], nm.inputs[1]); L.new(nm.outputs[0], p.inputs['Normal'])
        mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = d['rough']
        L.new(sep.outputs[2], mu.inputs[0]); L.new(mu.outputs[0], p.inputs['Roughness'])
    if d.get('full'):
        # A print that carries wear over another surface: the page multiplies the two, so the bake must as well
        dm = N.new('ShaderNodeMapping'); dm.inputs['Scale'].default_value = (d['detailScale'],) * 2 + (1,); L.new(uv.outputs[0], dm.inputs[0])
        dt = N.new('ShaderNodeTexImage'); dt.image = image(d['detail'] + '_c', True); L.new(dm.outputs[0], dt.inputs[0])
        dx = N.new('ShaderNodeMix'); dx.data_type = 'RGBA'; dx.blend_type = 'MULTIPLY'; dx.inputs[0].default_value = 1
        L.new(base.outputs[2], dx.inputs[6]); L.new(dt.outputs[0], dx.inputs[7]); L.new(dx.outputs[2], p.inputs['Base Color'])
        dn = N.new('ShaderNodeTexImage'); dn.image = image(d['detail'] + '_n', False); L.new(dm.outputs[0], dn.inputs[0])
        sep = N.new('ShaderNodeSeparateColor'); L.new(dn.outputs[0], sep.inputs[0])
        com = N.new('ShaderNodeCombineColor'); com.inputs[2].default_value = 1; L.new(sep.outputs[0], com.inputs[0]); L.new(sep.outputs[1], com.inputs[1])
        nm = N.new('ShaderNodeNormalMap'); nm.uv_map = 'uv0'; nm.inputs[0].default_value = d.get('relief', .5); L.new(com.outputs[0], nm.inputs[1]); L.new(nm.outputs[0], p.inputs['Normal'])
        mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = d['rough']; L.new(sep.outputs[2], mu.inputs[0]); L.new(mu.outputs[0], p.inputs['Roughness'])
    p.inputs['Metallic'].default_value = d.get('metal', 0)
    p.inputs['Coat Weight'].default_value = d.get('coat', 0)
    p.inputs['Coat Roughness'].default_value = .18
    if d.get('thin'):
        # Cloth and leaves pass some light through.
        tr = N.new('ShaderNodeBsdfTranslucent'); L.new(base.outputs[2], tr.inputs[0])
        mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = d['thin']
        L.new(p.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], N['Material Output'].inputs[0])
    return m


def make(name, bm, mat, loc=(0, 0, 0), rot=(0, 0, 0), bake='A', tint=None, uv='box', grain='x', smooth=38, parent=None, **props):
    me = bpy.data.meshes.new(name)
    if uv == 'box':
        box_uv(bm, grain)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces) if props.pop('recalc', True) else None
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = Matrix.LocRotScale(Vector(loc), Euler(rot), None)
    if parent is not None:
        ob.matrix_world = parent @ ob.matrix_world
    me.materials.append(material(mat))
    paint(me, tint)
    if 'shade' in me.attributes:
        import numpy as np
        q = np.empty(len(me.vertices), np.float32); me.attributes['shade'].data.foreach_get('value', q)
        i = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', i)
        c = np.ones((len(i), 4), np.float32); c[:, :3] = q[i][:, None]
        me.color_attributes['col'].data.foreach_set('color', c.ravel()); me.attributes.remove(me.attributes['shade'])
    normals(me, smooth)
    ob['bake'] = bake
    for k, v in props.items():
        ob[k] = v
    return ob


def paint(me, tint):
    a = me.color_attributes.get('col') or me.color_attributes.new('col', 'BYTE_COLOR', 'CORNER')
    c = (1, 1, 1, 1) if tint is None else (*(lin(tint) if isinstance(tint, str) else tint), 1)
    a.data.foreach_set('color', list(c) * len(a.data))


def normals(me, angle):
    """Face-area weighted normals, so flat faces stay flat beside a small bevel."""
    me.shade_smooth()
    me.update()
    nf = len(me.polygons)
    fn = [p.normal.copy() for p in me.polygons]
    fa = [p.area for p in me.polygons]
    by = [[] for _ in me.vertices]
    for p in me.polygons:
        for v in p.vertices:
            by[v].append(p.index)
    cs = math.cos(math.radians(angle))
    res = [None] * len(me.loops)
    for p in me.polygons:
        n0 = fn[p.index]
        for li in p.loop_indices:
            s = Vector((0, 0, 0))
            for f in by[me.loops[li].vertex_index]:
                if fn[f].dot(n0) > cs:
                    s += fn[f] * fa[f]
            res[li] = s.normalized() if s.length > 1e-12 else n0
    me.normals_split_custom_set(res)


def box_uv(bm, grain='x', off=None):
    l = bm.loops.layers.uv.get('uv0') or bm.loops.layers.uv.new('uv0')
    ox, oy = off or (rnd.random() * 3, rnd.random() * 3)
    g = 'xyz'.index(grain)
    for f in bm.faces:
        a = max(range(3), key=lambda i: abs(f.normal[i]))
        ax = [i for i in range(3) if i != a]
        if g in ax:
            u, v = g, [i for i in ax if i != g][0]
        else:
            u, v = ax
        for lp in f.loops:
            c = lp.vert.co
            lp[l].uv = (c[u] + ox + c[a] * .13, c[v] + oy)


def cube(sx, sy, sz, bevel=.003, seg=2, off=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + off[0], v.co.y * sy + off[1], v.co.z * sz + off[2]))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, sx * .48, sy * .48, sz * .48), segments=seg, profile=.5, affect='EDGES')
    bm.normal_update()
    return bm


def box(name, size, loc, mat, bevel=.003, seg=2, rot=(0, 0, 0), **k):
    return make(name, cube(*size, bevel, seg), mat, loc, rot, **k)


def rail(name, prof, length, mat, loc, rot=(0, 0, 0), **k):
    """Extrude a (depth, height) profile along x."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, p[0], p[1])) for p in prof] for x in (-length / 2, length / 2)]
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
    bm.faces.new(rows[0]); bm.faces.new(rows[1][::-1])
    bm.normal_update()
    return make(name, bm, mat, loc, rot, **k)


def trim(name, prof, length, mat, loc, rot=(0, 0, 0), ends=(0, 1), **k):
    """Moulding fixed to a wall: an open profile, unrolled into one clean strip of the light map."""
    pr = []
    for a, b in zip(prof, prof[1:]):
        n = max(1, math.ceil(math.dist(a, b) / .03))
        pr += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    pr.append(prof[-1])
    run = [0]
    for a, b in zip(pr, pr[1:]):
        run.append(run[-1] + math.dist(a, b))
    m = max(1, round(length / .25))
    bm = bmesh.new(); u1 = bm.loops.layers.uv.new('uvL'); own = bm.faces.layers.int.new('own')
    g = [[bm.verts.new((-length / 2 + length * i / m, q[0], q[1])) for q in pr] for i in range(m + 1)]
    for i in range(m):
        for j in range(len(pr) - 1):
            f = bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1])); f[own] = 1
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[u1].uv = (length * a / m, run[b])
    # The cut ends take the light of the strip they close
    for e, i in ((0, 0), (1, m)):
        if e in ends:
            f = bm.faces.new([bm.verts.new(v.co) for v in (g[i] if e else g[i][::-1])]); f[own] = 2
            for lp, j in zip(f.loops, range(len(pr)) if e else range(len(pr) - 1, -1, -1)):
                lp[u1].uv = (length * (.02 if not e else .98), run[j])
    bm.normal_update()
    if sum((f.normal.y * f.calc_area() for f in bm.faces if f[own] == 1)) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return make(name, bm, mat, loc, rot, recalc=False, **k)


def lathe(name, prof, mat, loc, seg=40, rot=(0, 0, 0), closed=False, **k):
    bm = bmesh.new()
    l = bm.loops.layers.uv.new('uv0')
    rings = []
    for r, z in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    run = 0
    for a in range(len(rings) - (0 if closed else 1)):
        A, B = rings[a], rings[(a + 1) % len(rings)]
        pa, pb = prof[a], prof[(a + 1) % len(prof)]
        d = math.dist(pa, pb)
        rm = max(pa[0], pb[0])
        for i in range(seg):
            j = (i + 1) % seg
            vs = []
            for v, u, w in ((A[i % len(A)], i, 0), (A[j % len(A)], i + 1, 0), (B[j % len(B)], i + 1, 1), (B[i % len(B)], i, 1)):
                if v not in [q[0] for q in vs]:
                    vs.append((v, u, w))
            if len(vs) < 3:
                continue
            f = bm.faces.new([q[0] for q in vs])
            for lp, q in zip(f.loops, vs):
                lp[l].uv = (q[1] / seg * 2 * math.pi * rm, run + q[2] * d)
        run += d
    bm.normal_update()
    return make(name, bm, mat, loc, rot, uv=None, **k)


def tube(name, pts, r, mat, seg=10, loc=(0, 0, 0), rot=(0, 0, 0), caps=True, **k):
    bm = bmesh.new()
    l = bm.loops.layers.uv.new('uv0')
    pts = [Vector(p) for p in pts]
    up = Vector((0, 0, 1))
    rings, run, length = [], 0, [0]
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if i == 0:
            up = t.orthogonal().normalized()
        up = (up - t * up.dot(t)).normalized()
        s = t.cross(up)
        rr = r(i / (len(pts) - 1)) if callable(r) else r
        rings.append([bm.verts.new(p + (up * math.cos(a) + s * math.sin(a)) * rr) for a in [2 * math.pi * j / seg for j in range(seg)]])
        if i:
            run += (p - pts[i - 1]).length
            length.append(run)
    rr = r(0) if callable(r) else r
    for i in range(len(rings) - 1):
        for j in range(seg):
            q = (j + 1) % seg
            f = bm.faces.new((rings[i][j], rings[i][q], rings[i + 1][q], rings[i + 1][j]))
            for lp, (u, v) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                lp[l].uv = (length[u], v / seg * 2 * math.pi * rr)
    if caps:
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bm.normal_update()
    return make(name, bm, mat, loc, rot, uv=None, **k)


def curve(pts, n=24):
    """Catmull-Rom through pts."""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    res = []
    segs = len(P) - 3
    for i in range(n + 1):
        t = i / n * segs
        k = min(int(t), segs - 1)
        t -= k
        a, b, c, d = P[k:k + 4]
        res.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return res


def rrect(w, h, r, n=8):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def loft(name, secs, mat, loc, rot=(0, 0, 0), n=8, cap=(True, True), **k):
    """Rounded-rectangle sections along y: (y, width, height, radius, z offset)."""
    bm = bmesh.new()
    rings = [[bm.verts.new((p[0], s[0], p[1] + s[4])) for p in rrect(s[1], s[2], s[3], n)] for s in secs]
    m = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap[0]:
        bm.faces.new(rings[0])
    if cap[1]:
        bm.faces.new(rings[-1][::-1])
    bm.normal_update()
    return make(name, bm, mat, loc, rot, **k)


def panel(name, w, h, mat, loc, rot=(0, 0, 0), uv=(0, 0, 1, 1), nx=1, ny=1, bend=None, **k):
    """A quad facing -y. uv is a rect in the atlas."""
    bm = bmesh.new()
    l = bm.loops.layers.uv.new('uv0')
    g = [[bm.verts.new(((i / nx - .5) * w, bend(i / nx, j / ny) if bend else 0, (j / ny - .5) * h)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[l].uv = (uv[0] + (uv[2] - uv[0]) * a / nx, uv[1] + (uv[3] - uv[1]) * b / ny)
    bm.normal_update()
    return make(name, bm, mat, loc, rot, uv=None, recalc=False, **k)


def grid(w, d, nx, ny, z=0):
    bm = bmesh.new()
    g = [[bm.verts.new(((i / nx - .5) * w, (j / ny - .5) * d, z)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    l = bm.loops.layers.uv.new('uv0')
    for f in bm.faces:
        for lp in f.loops:
            lp[l].uv = (lp.vert.co.x, lp.vert.co.y)
    bm.normal_update()
    return bm


def apply(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    ob.data = me
    return ob
