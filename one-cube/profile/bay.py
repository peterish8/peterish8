"""Renders the empty walnut shelf bays and the walnut plinth that build.py dresses.
Only needed when the wood itself should change; the results are kept in profile/src/.

  python bay.py --tex TEXTURES --out profile/src [--only bay1,plinth] [--samples 160]

Needs Blender as a Python module (bpy). TEXTURES is the folder that
one-cube/room/blender/textures.py writes (walnut_c.png, walnut_n.png, oak_c.png, oak_n.png).
"""
import argparse, math, os, bpy
from mathutils import Euler

ap = argparse.ArgumentParser()
ap.add_argument('--tex', required=True); ap.add_argument('--out', required=True)
ap.add_argument('--only', default=''); ap.add_argument('--samples', type=int, default=160)
a = ap.parse_args()

W, H, D = .80, .47, .25          # one bay, metres
PIC = (.576, .36)                # the print inside the frame, 16:10
PX = 1005                        # pixels per metre: a bay is 804 wide

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1]

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'; s.cycles.samples = a.samples; s.cycles.use_denoising = True
    s.render.threads_mode = 'FIXED'; s.render.threads = 3
    s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'
    s.world = bpy.data.worlds.new('w'); s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[0].default_value = lin('#8a93a8')
    s.world.node_tree.nodes['Background'].inputs[1].default_value = .10
    return s

def mat(name, color='#ffffff', rough=.6, tex=None, tile=.95, glow=0, coat=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = lin(color); b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = coat
    if glow:
        b.inputs['Emission Color'].default_value = lin(color); b.inputs['Emission Strength'].default_value = glow
    if tex:
        co = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); l.new(co.outputs['UV'], mp.inputs[0])
        mp.inputs['Scale'].default_value = (1 / tile, 1 / tile, 1)
        c = n.new('ShaderNodeTexImage'); c.image = bpy.data.images.load(os.path.join(a.tex, tex + '_c.png')); l.new(mp.outputs[0], c.inputs[0])
        t = n.new('ShaderNodeMix'); t.data_type = 'RGBA'; t.blend_type = 'MULTIPLY'; t.inputs[0].default_value = 1
        l.new(c.outputs[0], t.inputs[6]); t.inputs[7].default_value = lin(color); l.new(t.outputs[2], b.inputs['Base Color'])
        q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(os.path.join(a.tex, tex + '_n.png')); q.image.colorspace_settings.name = 'Non-Color'
        l.new(mp.outputs[0], q.inputs[0]); nm = n.new('ShaderNodeNormalMap'); nm.inputs[0].default_value = .5
        l.new(q.outputs[0], nm.inputs[1]); l.new(nm.outputs[0], b.inputs['Normal'])
    return m

def box(size, at, m, bevel=.0015, rot=(0, 0, 0), grain='x', shift=0.):
    """A bevelled box whose wood runs along `grain`, at true size."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=rot); o = bpy.context.object
    o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    uv = o.data.uv_layers.active.data
    for p in o.data.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i])); g = 'xyz'.index(grain)
        if g == ax: g = (ax + 1) % 3
        c = 3 - ax - g
        for i in p.loop_indices:
            v = o.data.vertices[o.data.loops[i].vertex_index].co
            uv[i].uv = (v[c] + shift + ax * .31, v[g] + shift * 1.7) if WOOD_V else (v[g] + shift * 1.7, v[c] + shift + ax * .31)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 3
    o.data.materials.append(m)
    return o
WOOD_V = False    # the walnut map's grain runs across the picture

def lathe(profile, at, m):
    n = 64; v = []; f = []
    for r, z in profile: v += [(r * math.cos(t * math.tau / n), r * math.sin(t * math.tau / n), z) for t in range(n)]
    for i in range(len(profile) - 1): f += [(i * n + t, i * n + (t + 1) % n, (i + 1) * n + (t + 1) % n, (i + 1) * n + t) for t in range(n)]
    me = bpy.data.meshes.new('l'); me.from_pydata(v, [], f); me.shade_smooth(); o = bpy.data.objects.new('l', me)
    bpy.context.collection.objects.link(o); o.location = at; o.modifiers.new('s', 'SUBSURF').render_levels = 2; o.data.materials.append(m)

def light(size, at, rot, power, color):
    l = bpy.data.lights.new('l', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = power; l.color = lin(color)[:3]
    o = bpy.data.objects.new('l', l); bpy.context.collection.objects.link(o); o.location = at; o.rotation_euler = rot
    o.visible_camera = o.visible_glossy = False

def puzzle(at, turn, s=.066, seed=3):
    import random; rnd = random.Random(seed)
    body = mat('body', '#0c0c0d', .45); col = [mat('c%d' % i, h, .32, coat=.3) for i, h in enumerate(['#f1ece2', '#f0b81c', '#d2561e', '#b3201f', '#1f8a4c', '#1f55a8'])]
    e = Euler((0, 0, turn)); u = s / 3
    for x in range(3):
        for y in range(3):
            for z in range(3):
                p = [(x - 1) * u, (y - 1) * u, (z - 1) * u + s / 2]
                q = e.to_matrix() @ __import__('mathutils').Vector(p)
                box((u * .985,) * 3, (at[0] + q[0], at[1] + q[1], at[2] + q[2]), body, u * .1, (0, 0, turn))
                for ax, v in enumerate((x, y, z)):
                    if v == 1: continue
                    d = [0, 0, 0]; d[ax] = (v - 1) * u * .5; sz = [u * .84] * 3; sz[ax] = .0012
                    q = e.to_matrix() @ __import__('mathutils').Vector([p[i] + d[i] for i in range(3)])
                    box(sz, (at[0] + q[0], at[1] + q[1], at[2] + q[2]), rnd.choice(col), .0005, (0, 0, turn))

def book(at, size, color, turn):
    box(size, at, mat('cloth', color, .8), .002, (0, 0, turn))
    box((size[0] * .97, size[1] * 1.004, size[2] * .74), (at[0] + .003, at[1], at[2]), mat('leaf', '#d9ceb8', .9), 0, (0, 0, turn))

def checker(at, s, turn):
    dark, pale = mat('w', '#b9a08c', .5, 'walnut'), mat('o', '#e8c39a', .5, 'oak'); u = s / 3
    for x in range(3):
        for y in range(3):
            for z in range(3):
                q = Euler((0, 0, turn)).to_matrix() @ __import__('mathutils').Vector(((x - 1) * u, (y - 1) * u, 0))
                box((u * .99,) * 3, (at[0] + q[0], at[1] + q[1], at[2] + u * (z + .5)), dark if (x + y + z) % 2 else pale, .0012, (0, 0, turn), 'z', x * .13 + y * .29 + z * .41)

def camera(w, h, z):
    s = bpy.context.scene; c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); bpy.context.collection.objects.link(o)
    dist = 2.1; o.location = (0, -dist, z); o.rotation_euler = (math.pi / 2, 0, 0); s.camera = o
    c.sensor_width = 36; c.sensor_fit = 'HORIZONTAL'; c.lens = 36 * dist / w; c.shift_y = (h / 2 - z) / w     # upright lines stay upright
    s.render.resolution_x, s.render.resolution_y = round(w * PX), round(h * PX)

def bay(side, prop):
    """A bay with its frame pushed to one side and one thing beside it. y = 0 is the front edge."""
    s = reset(); wood = mat('walnut', '#c3c4c2', .5, 'walnut', coat=.1); T = .018
    box((W + .2, T, H + .2), (0, D + T / 2, H / 2), wood, 0, grain='z', shift=prop * .37)
    for x in (-1, 1): box((T, D, H + .1), (x * (W / 2 - T / 2 + .001), D / 2, H / 2), wood, .001, grain='z', shift=.2 + prop * .1)
    box((W - 2 * T + .004, D, .02), (0, D / 2 + .001, .002), wood, .0015, shift=.4 + prop * .21)                                  # shelf, top at .012
    box((W - 2 * T + .004, D, .022), (0, D / 2 + .001, H + .004), wood, .0015, shift=.7 + prop * .17)                              # the shelf above
    box((W - .06, .008, .006), (0, .030, H - .010), mat('led', '#ffcb92', glow=7)).visible_glossy = False
    light((W - .06, .012), (0, .034, H - .016), (math.radians(24), 0, 0), 4.6, '#ffc590')                          # amber, thrown back and down
    light((1.4, .9), (-.7, -1.5, 1.2), (math.radians(55), 0, math.radians(-25)), 34, '#ffeedd')                     # the room in front
    base = .012; fw, fh = PIC[0] + .026, PIC[1] + .026; fx = -side * (W / 2 - T - fw / 2 - .022); fy = .10
    black = mat('frame', '#151413', .42)
    for dx in (-1, 1): box((.013, .024, fh), (fx + dx * (fw / 2 - .0065), fy, base + fh / 2), black, .001)
    for dz in (-1, 1): box((fw, .0238, .013), (fx, fy, base + fh / 2 + dz * (fh / 2 - .0065)), black, .001)
    box((PIC[0] + .004, .004, PIC[1] + .004), (fx, fy + .002, base + fh / 2), mat('print', '#ffffff', .55), 0)
    px = side * (W / 2 - T - .076)
    if prop == 0: puzzle((px, .085, base), .55)
    if prop == 1:
        book((px, .10, base + .0125), (.115, .15, .025), '#d2561e', .06); book((px - .004, .10, base + .0345), (.105, .14, .019), '#e2d6c0', -.05)
        puzzle((px, .09, base + .044), .35, .05, 8)
    if prop == 2: lathe([(0, 0), (.03, 0), (.034, .003), (.056, .035), (.058, .058), (.04, .088), (.017, .1), (.0165, .118), (.021, .124), (.018, .123), (.013, .11), (.013, .09)], (px, .1, base), mat('pot', '#2a2726', .5, coat=.3))
    if prop == 3: checker((px, .10, base), .096, .5)
    if prop == 4: lathe([(0, 0), (.022, 0), (.03, .004), (.042, .06), (.036, .11), (.02, .14), (.016, .165), (.02, .172), (.017, .171), (.012, .16), (.012, .14)], (px, .11, base), mat('pot', '#d8ccb6', .62)); puzzle((px + .012, .035, base), .8, .034, 5)
    if prop == 5:
        for i, (h, t, c) in enumerate([(.2, .024, '#2f5d7c'), (.215, .02, '#e2d6c0'), (.19, .026, '#d2561e'), (.21, .018, '#2b2a2b'), (.2, .022, '#8a3c1c')]):
            x = px - .048 + [0, .024, .046, .070, .091][i]
            box((t, .14, h), (x, .11, base + h / 2), mat('spine', c, .75), .0025)
            box((t * 1.01, .001, .004), (x, .0398, base + h * .8), mat('band', '#e9c88f', .5), 0)
    camera(W, H, .30)

def plinth(w, h):
    """A walnut face under a lit edge, for the bar below the screen."""
    reset(); wood = mat('walnut', '#b4b4b2', .5, 'walnut', coat=.15)
    box((w + .3, .02, h + .2), (0, .01, h / 2), wood, 0, shift=.23)
    light((w, .02), (0, -.05, h + .06), (math.radians(12), 0, 0), 1.9 * w, '#ffc590')
    light((w * 1.2, .8), (0, -1.6, .8), (math.radians(68), 0, 0), 15 * w, '#ffeedd')
    camera(w, h, h / 2)

JOBS = {'bay%d' % (i + 1): (lambda i=i: bay(1 if i % 2 else -1, i)) for i in range(6)}
JOBS['plinth'] = lambda: plinth(1.66, .21)
JOBS['plinth-tall'] = lambda: plinth(.80, .33)
for k, f in JOBS.items():
    if a.only and k not in a.only.split(','): continue
    f(); s = bpy.context.scene; s.render.image_settings.file_format = 'PNG'; s.render.filepath = os.path.join(os.path.abspath(a.out), k + '.png')
    bpy.ops.render.render(write_still=True); print('rendered', k)
