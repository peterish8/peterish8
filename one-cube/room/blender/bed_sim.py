"""Bedding, simulated once and stored in bedding.npz, which room.py reads. Run again only when the bed changes size.

  python bed_sim.py [panels|pillows|cream|dark|lip|front|cushions|throw|seat ...]     redo some pieces, or all of them

Every piece is real cloth: the headboard's panels, the pillows, the duvets and the floor cushion are sewn from two layers
(or held at their seams) and blown up from inside, so seams pucker and folds find their own place.
"""
import bpy, bmesh, numpy as np, math, os, sys, time, random
from mathutils import Vector, Matrix, Euler, noise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('BED_OUT', HERE + '/bedding.npz')
X0, X1, YF, YH = .98, 2.42, .0, 2.04            # the platform: sides, foot, back of the headboard
ZD, Z = .295, .50                               # top of the platform's deck, top of the mattress
MX0, MX1, MY0, MY1 = 1.075, 2.365, .105, 1.900  # the mattress
YB, ZB = 1.975, 1.10                            # the headboard's backing board: its front face, its top
CX = (MX0 + MX1) / 2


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


def reset(head=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene; s.frame_start = 1; s.frame_end = 400; s.render.fps = 25
    if head:
        solid(block('mattress', MX0, MX1, MY0, MY1, Z - .24, Z, .045, 5), .003)
        solid(block('deck', X0, X1, YF, YH, .10, ZD, .008, 2), .003)
        solid(block('head', X0 - .01, X1 + .01, YB - .055, YH, .0, ZB, .03, 3), .003)
        solid(block('wall', 2.492, 2.6, -1, 2.2, 0, 2, 0), .002)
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


def put(D, name, thick=.004, near=None, grip=25):
    """A finished piece, standing still for the next one to lie on. Of a bag only its outer layer matters."""
    f = D[name + '_f']
    if near is not None:
        f = f[near(D[name + '_v'][f].mean(1))]
    return solid(mesh(name, D[name + '_v'], f), thick, grip)


def sheet(nx, ny, place):
    V = np.array([place(i / nx, j / ny) for j in range(ny + 1) for i in range(nx + 1)])
    F = np.array([(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)])
    U = np.array([((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for j in range(ny) for i in range(nx)], float)
    return V, F, U


def settle(v, F, rounds=14, limit=.0042):
    """Let go of knots: where the solver has crushed cloth into creases sharper than cloth can hold, relax it. The rest stays."""
    e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0); n = np.bincount(e.ravel(), minlength=len(v))[:, None]
    def mean(a):
        q = np.zeros_like(a); np.add.at(q, e[:, 0], a[e[:, 1]]); np.add.at(q, e[:, 1], a[e[:, 0]]); return q / np.maximum(n, 1)
    v = v.copy()
    for _ in range(rounds):
        d = mean(v) - v; k = np.linalg.norm(d, axis=1, keepdims=True); w = mean(mean(np.clip((k - limit) / limit, 0, 1))); w[n[:, 0] < 4] *= .25; v += d * w * .8
    return v


def keep(D, name, v, F, U, S=None):
    if not name.startswith(('panel', 'throw', 'seat')):
        v = settle(v, F)
    D[name + '_v'], D[name + '_f'], D[name + '_u'] = v, F, U
    if S is not None:
        D[name + '_s'] = S
    print(name, len(F), v.min(0).round(3), v.max(0).round(3), flush=True)


# ---------------------------------------------------------------- the headboard

COLS, ROWS = 3, ((.300, .690), (.690, ZB))
PANEL = [(30, 14), (42, 34)]                    # cells across and up, lower and upper row


def panels(D):
    """Upholstery held at its seams, with more cloth than the frame needs: it bellies out and puckers where it is sewn."""
    w = (X1 - X0) / COLS
    for r, (z0, z1) in enumerate(ROWS):
        nx, ny = PANEL[r]
        for c in range(COLS):
            reset(False); solid(block('board', X0 - .2, X1 + .2, YB, YB + .1, 0, 1.4, 0), .002)
            x0 = X0 + c * w; q = random.Random(c * 7 + r); ph = [q.uniform(0, 6.28) for _ in range(6)]
            def place(u, v):
                e = min(u, 1 - u, v, 1 - v)
                y = YB - .006 - .050 * min(1, e / .16) ** .6 - .004 * math.sin(u * 17 + 5 * v + ph[0]) * min(1, e * 8) - .003 * math.sin(v * 23 - 7 * u + ph[1]) * min(1, e * 8)
                return Vector((x0 + u * w, y, z0 + v * (z1 - z0)))
            V, F, U = sheet(nx, ny, place)
            pins = [1 if i % (nx + 1) in (0, nx) or i // (nx + 1) in (0, ny) else 0 for i in range(len(V))]
            o = mesh('panel', V, F)
            # Filling that has slid down a little: more weight, and more give in the lower half
            v = drop(o, 70, mass=.09, tension=28, shear=14, bend=.35, pressure=30, quality=9, self_=0, pins=pins, damp=8, air=2, shrink=-.105, gravity=1)
            keep(D, f'panel{r}{c}', v, F, U * np.array([w / nx, (z1 - z0) / ny]))


# ---------------------------------------------------------------- pillows and cushions

PIL = (44, 34)


def pillow(D, name, at, size, rot, seed, seen=(), frames=120, pressure=7, dent=None, n=PIL, wedge=True, shrink=-.035, mass=.022, bend=.22):
    """One stuffed bag, dropped where it is told."""
    reset()
    for q in seen:
        put(D, q, .005)
    if wedge:      # a slope stands in for the filling that lets a pillow hold itself up
        x0, x1 = at[0] - size[0] * .40, at[0] + size[0] * .40; y = YB - .06
        v = [(x, a, b) for x in (x0, x1) for a, b in ((y, Z - .05), (y - wedge[0], Z - .05), (y - wedge[0], Z + .004), (y, Z + wedge[1]))]
        solid(mesh('wedge', v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]), .004, 60)
    M = Matrix.Translation(at) @ Euler(rot, 'XYZ').to_matrix().to_4x4(); w, h = size; nx, ny = n; r = random.Random(seed); ph = [r.uniform(0, 6.28) for _ in range(4)]
    V, F, S, U = bag(nx, ny, lambda u, v, s: M @ Vector(((u - .5) * w, (v - .5) * h, s * .024 + .004 * math.sin(u * 13 + ph[0]) * math.sin(v * 11 + ph[1]) + .003 * math.sin(u * 7 - v * 16 + ph[2]))))
    o = mesh(name, V, F); ball = None
    if dent:
        # Slept on: a ball presses a hollow into it and goes away
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=.13); ball = bpy.context.object; solid(ball, .004)
        c = M @ Vector((dent[0], dent[1], 0)); u = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
        for f, q in ((1, .55), (40, .55), (75, dent[2]), (90, dent[2]), (105, .55), (150, .55)):
            ball.location = c + u * q; ball.keyframe_insert('location', frame=f)
    v = drop(o, frames, mass=mass, tension=26, shear=14, bend=bend, pressure=pressure, quality=7, shrink=shrink, self_=0, fric=8, damp=6)
    keep(D, name, v, F, U * np.array([w / nx, h / ny]), S)


def pillows(D):
    k = dict(wedge=(.30, .27))
    pillow(D, 'pillowA', (MX0 + .325, YB - .235, Z + .24), (.64, .43), (.92, 0, .05), 1, **k)
    pillow(D, 'pillowB', (MX1 - .315, YB - .225, Z + .24), (.64, .43), (.98, .03, -.04), 5, **k)

def pillow_c(D):
    """The cream one has slid down in front, over the folded cover."""
    pillow(D, 'pillowC', (MX1 - .37, YB - .72, Z + .33), (.62, .42), (.48, .03, -.16), 8, ('pillowA', 'pillowB', 'dark', 'lip'), wedge=None, pressure=6)


def cushions(D):
    s = ('pillowA', 'pillowB', 'pillowC', 'dark', 'lip'); n = (30, 30)
    pillow(D, 'cushion', (MX0 + .40, YB - .66, Z + .27), (.43, .43), (1.02, .03, .20), 3, s, wedge=None, n=n, pressure=9, shrink=-.02, bend=.35, frames=110)
    pillow(D, 'patch', (MX1 - .60, YB - .86, Z + .36), (.38, .38), (.88, -.05, -.20), 6, s + ('cushion',), wedge=None, n=n, pressure=9, shrink=-.02, bend=.35, frames=110)


# ---------------------------------------------------------------- the two duvets

NC, ND = (96, 78), (90, 50)


def rumple(co, seed, scale=1.0):
    """How far cloth that has been slept under stands off flat: long soft folds that lean one way, and shorter ones across them."""
    x, y = co; a = noise.noise(Vector((x * 1.7, y * 1.7, seed))) * 2.4; b = noise.noise(Vector((x * 2.6 + 9, y * 2.6, seed + 4)))
    f = lambda t: 1 - 2 * abs(math.sin(t)) ** .8           # sharper on top than below, as folds are
    return scale * (.050 * f(7.5 * (y + .45 * x) + a * 1.6) * (.60 + .8 * b) + .016 * f(14 * (x - .30 * y) + a * 2.2 + 1) * (.6 - b) + .008 * noise.noise(Vector((x * 6, y * 6, seed + 2))))


def cream(D):
    """The cream one covers the lower half, hangs over the open side and spills on to the deck at the foot."""
    reset(); w, h = 1.80, 1.40; nx, ny = NC
    def place(u, v):
        x, y = MX1 + .070 - u * 1.44 - .05 * u * (1 - v) * math.sin(v * 5), YF + .000 + v * h * .88 + .10 * (u - .5) * (v - .2)
        return Vector((x, y, Z + .110 + rumple((x, y), 2.0)))
    V, F, U = sheet(nx, ny, place)
    v = drop(mesh('cream', V, F), 100, mass=.05, tension=18, shear=5, bend=3.5, quality=6, shrink=-.09, self_=0, dist=.010, fric=5, damp=5, air=1.2)
    keep(D, 'cream', v, F, U * np.array([w / nx, h / ny]))


def dark(D):
    """The charcoal one has been thrown back and lies in long folds across the bed, one corner down the open side."""
    reset(); put(D, 'cream', .008, grip=70)
    w, h = 1.80, .90; nx, ny = ND; top = np.percentile(D['cream_v'][:, 2], 99.5)
    def place(u, v):
        x = MX1 + .070 - u * (1.39 + .15 * v * v); y = .30 + v * h * .90 + .17 * (1 - u) + .03 * math.sin(u * 6 + 1)
        q = noise.noise(Vector((x * 1.5, y * 1.5, 7)))
        return Vector((x, y, top + .100 + (.036 + .022 * math.sin(3 * x + 1)) * math.sin(14 * (y + .30 * x) + 2.2 * q) + .012 * math.sin(11 * (x - .5 * y) + 3 * q) + .012 * noise.noise(Vector((x * 4, y * 4, 3)))))
    V, F, U = sheet(nx, ny, place)
    v = drop(mesh('dark', V, F), 90, mass=.05, tension=18, shear=6, bend=4.5, quality=6, shrink=-.13, self_=0, dist=.010, fric=5, damp=5, air=1.2)
    keep(D, 'dark', v, F, U * np.array([w / nx, h / ny]))


def lip(D):
    """Its head end is folded back over it, reverse side up. The fold is the edge both pieces share."""
    reset(); put(D, 'cream', .006); put(D, 'dark', .010)
    nx, ny = ND[0], 22; h = .36; E = D['dark_v'].reshape(ND[1] + 1, nx + 1, 3); q = E.reshape(-1, 3); edge = E[-1]
    def place(u, v):
        i = round(u * nx); p = edge[i]; t = v * h; r = .024
        if t < math.pi * r:
            a = t / r; y, z = p[1] + math.sin(a) * r, p[2] + (1 - math.cos(a)) * r
        else:
            y, z = p[1] - (t - math.pi * r), p[2] + 2 * r
        near = q[np.abs(q[:, 0] - p[0]) + np.abs(q[:, 1] - y) < .05]; z = max(z, (near[:, 2].max() if len(near) else 0) + .018) if t > .05 else z
        return Vector((p[0] + .03 * v * math.sin(u * 5), y, z + .010 * math.sin(u * 23 + v * 4) * v))
    V, F, U = sheet(nx, ny, place)
    v = drop(mesh('lip', V, F), 60, mass=.06, tension=18, shear=6, bend=3, quality=6, shrink=-.01, self_=0, dist=.010, fric=8, damp=6, air=1.2, pins=[1 if i <= nx else 0 for i in range(len(V))])
    keep(D, 'lip', v, F, U * np.array([1.80 / nx, h / ny]))


def throw(D):
    """Heavy wool over the foot corner, hanging past the deck."""
    reset(); put(D, 'cream', .006); put(D, 'dark', .006); put(D, 'lip', .006)
    nx, ny, w, h = 36, 44, .78, .98; top = max(np.percentile(D['cream_v'][:, 2], 99.5), .6)
    M = Matrix.Translation((1.31, .27, top + .07)) @ Matrix.Rotation(.80, 4, 'Z')
    V, F, U = sheet(nx, ny, lambda u, v: M @ Vector(((u - .5) * w * .96, (v - .5) * h, .045 * math.sin(u * 13 + 4 * v) + .020 * math.sin(v * 12 - 5 * u))))
    v = drop(mesh('throw', V, F), 90, mass=.07, tension=16, shear=3, bend=1.6, quality=6, self_=0, dist=.008, air=2, damp=6)
    keep(D, 'throw', v, F, U * np.array([w / nx, h / ny]))


# ---------------------------------------------------------------- the cushion on the floor

NS = 54; TUFT = (18, 36)


def seat(D):
    """A big tufted floor cushion: the two sides are tied together at four points."""
    reset(False); w = .78; ties = {(a, b) for a in TUFT for b in TUFT}
    def place(u, v, s):
        e = min(u, 1 - u, v, 1 - v); d = min(math.hypot(u * NS - a, v * NS - b) for a, b in ties)
        return Vector(((u - .5) * w, (v - .5) * w, .10 + s * .055 * min(1, e / .12) ** .7 * min(1, .1 + d / 7) + .004 * noise.noise(Vector((u * 9, v * 9, 1)))))
    V, F, S, U = bag(NS, NS, place, lambda i, j: (i, j) in ties)
    v = drop(mesh('seat', V, F), 90, mass=.05, tension=26, shear=12, bend=.45, pressure=22, quality=8, shrink=-.045, self_=0, fric=10, damp=7)
    keep(D, 'seat', v, F, U * w / NS, S)


PIECES = dict(panels=panels, pillows=pillows, cream=cream, dark=dark, lip=lip, front=pillow_c, cushions=cushions, throw=throw, seat=seat)
if __name__ == '__main__':
    D = {a: b for a, b in np.load(OUT).items()} if os.path.exists(OUT) else {}
    for k in sys.argv[1:] or PIECES:
        PIECES[k](D)
        np.savez_compressed(OUT, **{a: (b.astype(np.float32) if b.dtype.kind == 'f' else b.astype(np.int32)) for a, b in D.items()})
