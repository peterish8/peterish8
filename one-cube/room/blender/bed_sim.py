"""Bedding, simulated once and stored in bedding.npz, which room.py reads. Run again only when the bed changes size.

  python bed_sim.py [pillows|duvet|sheet|throw ...]     redo some pieces, or all of them

Every piece is a real two-sided or single sheet of cloth dropped on the bed: the pillows and the duvet are sewn from two
layers and blown up from inside, so seams pucker and folds find their own place.
"""
import bpy, bmesh, numpy as np, math, os, sys, time, random
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('BED_OUT', HERE + '/bedding.npz')
X0, X1, YH, YF, Z = 1.24, 2.34, 2.06, .06, .50     # bed sides, head, foot, top of the mattress
CX = (X0 + X1) / 2
PR = float(os.environ.get('PR', 8))


def mesh(name, v, f):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f]); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def block(name, x0, x1, y0, y1, z0, z1, bevel=.01, seg=3, cuts=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=.5, affect='EDGES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def solid(o, thick=.004, friction=20, inner=.05):
    o.modifiers.new('c', 'COLLISION'); c = o.collision
    c.thickness_outer = thick; c.thickness_inner = inner; c.cloth_friction = friction; c.damping = .6; c.use_culling = False
    return o


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene; s.frame_start = 1; s.frame_end = 400; s.render.fps = 25
    solid(block('mattress', X0 + .035, X1 - .035, YF + .045, YH - .045, Z - .30, Z, .045, 5), .003)
    solid(block('rails', X0 - .012, X1 + .012, YF + .01, YH - .01, .22, .378, .004, 1), .003)
    solid(block('foot', X0 + .03, X1 - .03, YF - .016, YF + .017, .0, .56, .010, 2), .003)
    solid(block('head', X0, X1, YH - .032, YH + .03, .0, 1.05, .004, 1), .003)
    solid(block('posts', X0 - .031, X0 + .031, YF - .031, YF + .031, 0, .58, .006, 1), .003)
    solid(block('floor', -3, 3, -3, 3, -.1, .002, 0), .003)


def drop(o, frames, mass=.15, tension=15, shear=5, bend=.5, pressure=0, quality=8, self_=.004, damp=5, air=1, shrink=0, gravity=1, on=None, structural=True, pins=None, fric=8, dist=.004, after=None):
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; c = m.collision_settings
    s.quality = quality; s.mass = mass; s.air_damping = air
    s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = shear; s.bending_stiffness = bend; s.bending_model = 'ANGULAR'
    s.tension_damping = s.compression_damping = s.shear_damping = damp; s.bending_damping = .5
    s.effector_weights.gravity = gravity; s.shrink_min = shrink
    if pressure:
        s.use_pressure = True; s.uniform_pressure_force = pressure
    c.use_collision = True; c.distance_min = dist; c.collision_quality = 4
    c.use_self_collision = self_ > 0; c.self_distance_min = max(self_, .001); c.self_friction = fric
    if pins is not None:
        g = o.vertex_groups.new(name='pin')
        for i, w in enumerate(pins):
            if w > 0:
                g.add([i], float(w), 'REPLACE')
        s.vertex_group_mass = 'pin'
    m.point_cache.frame_start = 1; m.point_cache.frame_end = frames + 5
    sc = bpy.context.scene; t = time.time()
    for f in range(1, frames + 1):
        sc.frame_set(f)
        if on:
            on(f, s)
        if f % 20 == 0:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); q = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get('co', q); q = q.reshape(-1, 3); print(o.name, f, round(time.time() - t, 1), 's', q.min(0).round(2), q.max(0).round(2), flush=True)
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg)
    v = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    o.modifiers.clear()
    o.data.vertices.foreach_set('co', v.ravel()); o.data.update()
    sc.frame_set(1)
    return v


def bag(nx, ny, place, stitched=lambda i, j: False, edge=True):
    """Two layers of cloth sewn together round the edge and wherever `stitched` says. Returns verts, quads, side, uv index."""
    idx, V, S, G = {}, [], [], []
    for s in (0, 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                sewn = i in (0, nx) or j in (0, ny) or stitched(i, j)
                if s and sewn:
                    idx[s, i, j] = idx[0, i, j]; continue
                idx[s, i, j] = len(V); V.append(place(i / nx, j / ny, 0 if sewn else (1 if s == 0 else -1))); G.append((i, j)); S.append(s)
    F, FS, FU = [], [], []
    for s in (0, 1):
        for j in range(ny):
            for i in range(nx):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if s:
                    c = c[::-1]
                F.append([idx[s, a, b] for a, b in c]); FS.append(s); FU.append(c)
    return np.array(V), np.array(F), np.array(FS), np.array(FU, float)


def wedge():
    """A pillow holds itself up against the headboard; a slope under it stands in for its filling."""
    v = [(x, y, z) for x in (X0 + .06, X1 - .06) for y, z in ((YH - .03, Z - .05), (YH - .33, Z - .05), (YH - .33, Z + .003), (YH - .04, Z + .155))]
    return solid(mesh('wedge', v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]), .004, 60)


def pillows(D):
    reset(); wedge()
    for k, (px, py, rz, w, h, tilt, seed) in enumerate(((CX - .258, YH - .245, .05, .53, .42, .60, 1), (CX + .262, YH - .235, -.05, .53, .42, .62, 5))):
        M = Matrix.Translation((px, py, Z + .19)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'X')
        V, F, S, U = bag(46, 36, lambda u, v, s: M @ Vector(((u - .5) * w, (v - .5) * h, s * .02 + .002 * math.sin(u * 13 + seed) * math.sin(v * 11))))
        o = mesh(f'pillow{k}', V, F)
        # The first has been slept on: a ball presses a hollow into it
        ball = None
        if k == 0:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=.12); ball = bpy.context.object; solid(ball, .004)
            c = M @ Vector((.03, .03, 0)); n = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
            for f, q in ((1, .50), (60, .50), (100, .135), (150, .135)):
                ball.location = c + n * q + Vector((0, 0, -.06)); ball.keyframe_insert('location', frame=f)
        v = drop(o, 130, mass=.02, tension=30, shear=16, bend=.25, pressure=PR, quality=7, shrink=-.03, self_=0, fric=4)
        D[f'pillow{k}_v'], D[f'pillow{k}_f'], D[f'pillow{k}_u'] = v, F, U * np.array([w / 46, h / 36])
        if ball:
            bpy.data.objects.remove(ball)
        bpy.data.objects.remove(o)
        print('pillow', k, v.min(0), v.max(0))
    return D


def cushion(D):
    reset(); put(D, 'pillow0', thick=.006); put(D, 'pillow1', thick=.006); put(D, 'duvet', thick=.006); put(D, 'turn', thick=.006)
    w = .37; M = Matrix.Translation((CX - .10, YH - .50, Z + .29)) @ Matrix.Rotation(.10, 4, 'Z') @ Matrix.Rotation(1.12, 4, 'X') @ Matrix.Rotation(.09, 4, 'Z')
    V, F, S, U = bag(32, 32, lambda u, v, s: M @ Vector(((u - .5) * w, (v - .5) * w, s * .02)))
    o = mesh('cushion', V, F)
    v = drop(o, 110, mass=.03, tension=30, shear=18, bend=.4, pressure=16, quality=7, shrink=-.02, self_=0, fric=30, damp=8)
    D['cushion_v'], D['cushion_f'], D['cushion_u'] = v, F, U * w / 32


def put(D, name, o=None, thick=.004):
    """A finished piece, standing still for the next one to lie on. Of the duvet only the upper layer matters."""
    f = D[name + '_f'] if name != 'duvet' else D['duvet_f'][D['duvet_s'] == 0][:, ::-1]
    return solid(mesh(name, D[name + '_v'], f), thick, 25)


def sheet(nx, ny, place):
    V = np.array([place(i / nx, j / ny) for j in range(ny + 1) for i in range(nx + 1)])
    F = np.array([(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)])
    U = np.array([((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for j in range(ny) for i in range(nx)], float)
    return V, F, U


def under(D):
    """The flat sheet's loose corner, pulled out from under the duvet by the foot."""
    reset()
    w, h, nx, ny = .52, .46, 40, 36
    V, F, U = sheet(nx, ny, lambda u, v: Vector((1.50 - u * w, .135 + v * h - .05 * u * v, Z + .02 + .004 * math.sin(v * 19 + u * 5))))
    o = mesh('under', V, F)
    pins = [1 if i % (nx + 1) < 7 else 0 for i in range(len(V))]
    v = drop(o, 110, mass=.02, tension=20, shear=6, bend=.06, quality=6, self_=.004, pins=pins, air=1.5)
    D['under_v'], D['under_f'], D['under_u'] = v, F, U * np.array([w / nx, h / ny])


NX, NY = 90, 84                 # cloth cells across and along
TIES = [(i * 15 + (7 if j % 2 else 0), j * 12) for j in range(1, 7) for i in range(1, 6 if j % 2 else 6)]     # the filling is tied down at points


def duvet(D):
    reset(); put(D, 'under', thick=.003); solid(block('wall', 2.488, 2.6, -1, 2.2, 0, 2, 0), .002)
    w, h = 1.51, 1.55
    r = random.Random(3); ph = [r.uniform(0, 6.28) for _ in range(8)]
    def place(u, v, s):
        x = X1 + .100 - u * w + .008 * math.sin(v * 9 + ph[0])
        y = YF + .064 + v * h * .985 + .012 * math.sin(u * 7 + ph[1])
        z = Z + .070 + s * .010 + .016 * math.sin(v * 13 + 5 * u + ph[2]) + .010 * math.sin(v * 21 - 9 * u + ph[3]) + .012 * math.sin(u * 15 + 5 * v + ph[4])
        return Vector((x, y, z))
    ties = set(TIES)
    V, F, S, U = bag(NX, NY, place, lambda i, j: (i, j) in ties)
    o = mesh('duvet', V, F)
    # The cloth is cut a little larger than it lies, so it has something to fold with
    v = drop(o, int(os.environ.get('DF', 110)), mass=.022, tension=22, shear=9, bend=float(os.environ.get('DB', 1.5)), pressure=float(os.environ.get('DP', 5)), quality=6, shrink=-.05, self_=0, fric=5, damp=6, air=1.5)
    D['duvet_v'], D['duvet_f'], D['duvet_s'], D['duvet_u'] = v, F, S, U * np.array([w / NX, h / NY])


def ease(v, nx, ny, i0, j1, rounds=90):
    """Let a knot of cloth go: even out the corner of a sheet beyond column i0 and below row j1, leaving the rest alone."""
    G = v.reshape(ny + 1, nx + 1, 3).copy(); j, i = np.mgrid[0:ny + 1, 0:nx + 1]
    w = (np.clip((i - i0) / 5, 0, 1) * np.clip((j1 - j) / 5, 0, 1))[..., None]
    for _ in range(rounds):
        P = np.pad(G, ((1, 1), (1, 1), (0, 0)), 'edge'); G += (( P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 4 - G) * w * .8
    return G.reshape(-1, 3)


def turn(D):
    """The top sheet comes out from under the duvet and folds back over it. It starts laid along the duvet's own surface."""
    reset(); put(D, 'under', thick=.003)
    f = D['duvet_f'][D['duvet_s'] == 0][:, ::-1]; f = f[D['duvet_v'][f][:, :, 1].max(1) > 1.0]; dv = D['duvet_v'][D['duvet_f'][D['duvet_s'] == 0]].reshape(-1, 3)
    solid(mesh('duvet', D['duvet_v'], f), .004, 40); solid(block('wall', 2.488, 2.6, -1, 2.2, 0, 2, 0), .002)
    # Where the duvet's head end is, and how high it stands, at each place across the bed
    xs = np.linspace(X0 - .02, X1 + .08, 40); hd, hi = [], []
    for x in xs:
        q = dv[(abs(dv[:, 0] - min(max(x, X0 + .10), X1 - .06)) < .05) & (dv[:, 2] > Z - .02)]
        hd.append(q[:, 1].max()); hi.append(np.percentile(q[q[:, 1] > q[:, 1].max() - .30][:, 2], 98))
    sm = lambda a: np.convolve(np.pad(a, 4, 'edge'), np.ones(9) / 9, 'valid'); hd, hi = sm(np.array(hd)), sm(np.array(hi))
    nx, ny, w = 100, 34, 1.42; pts = [(-.03, -1), (.018, -1), (.050, .0), (.030, 1), (-.05, 1), (-.26, 1)]
    at = np.interp(np.linspace(0, 1, ny + 1), [0, .12, .28, .42, .58, 1], range(6))
    def place(u, v):
        x = X1 + .075 - u * w; i = at[min(ny, round(v * ny))]; a, t = int(min(4, i)), i - int(min(4, i)); dy, k = pts[a][0] + (pts[a + 1][0] - pts[a][0]) * t, pts[a][1] + (pts[a + 1][1] - pts[a][1]) * t
        y0, top = np.interp(x, xs, hd), np.interp(x, xs, hi) + .022; lo = Z + .008; c, h = (top + lo) / 2, (top - lo) / 2
        return Vector((x, y0 + dy + .010 * math.sin(u * 8 + 1) * v, c + h * k + .005 * math.sin(u * 37 + v * 9)))
    V, F, U = sheet(nx, ny, place)
    o = mesh('turn', V, F)
    ln = np.linalg.norm(np.diff(V.reshape(ny + 1, nx + 1, 3)[:, nx // 2], axis=0), axis=1); g = np.r_[0, np.cumsum(ln)]
    pins = [1 if i // (nx + 1) < 5 and 1.28 < V[i][0] < 2.30 else 0 for i in range(len(V))]
    v = drop(o, 80, mass=.02, tension=20, shear=5, bend=.12, quality=7, self_=0, pins=pins, air=2, damp=6)
    row = np.array([[u[1] for u in q] for q in U]).astype(int)
    D['turn_v'], D['turn_f'], D['turn_u'] = ease(v, nx, ny, 73, 15), F, np.stack([U[..., 0] * w / nx, g[row]], -1)


def throw(D):
    reset(); put(D, 'under', thick=.003)
    # Only the part of the duvet it can touch
    f = D['duvet_f'][D['duvet_s'] == 0][:, ::-1]; f = f[D['duvet_v'][f][:, :, 1].min(1) < 1.05]
    solid(mesh('duvet', D['duvet_v'], f), .005, 40)
    nx, ny, w, h = 72, 34, 1.50, .66
    top = np.percentile(D['duvet_v'][:, 2], 99.8)
    def place(u, v):
        x, y = X1 + .03 - u * w * .97, YF + .11 + v * h * .92 + .13 * (u - .35)
        return Vector((x, y, top + .030 + .010 * math.sin(v * 15 + u * 6) + .010 * math.sin(u * 14 - v * 4)))
    V, F, U = sheet(nx, ny, place)
    o = mesh('throw', V, F)
    v = drop(o, 90, mass=.05, tension=16, shear=3, bend=.8, quality=6, self_=0, dist=.007, air=2, damp=6, shrink=-.03)
    print('throw', v.min(0), v.max(0))
    D['throw_v'], D['throw_f'], D['throw_u'] = v, F, U * np.array([w / nx, h / ny])


PIECES = dict(pillows=pillows, under=under, duvet=duvet, turn=turn, cushion=cushion, throw=throw)
if __name__ == '__main__':
    D = dict(np.load(OUT)) if os.path.exists(OUT) else {}
    for k in sys.argv[1:] or PIECES:
        PIECES[k](D)
        np.savez_compressed(OUT, **{a: (b.astype(np.float32) if b.dtype.kind == 'f' else b.astype(np.int32)) for a, b in D.items()})
