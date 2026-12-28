"""Bake the room's light.

  python bake.py prep  WORK            model, join, unwrap
  python bake.py light WORK a|b|c|d SPP   one light group
  python bake.py light WORK a SPP dense  only the light stored per vertex
  python bake.py light WORK guide 1    where texels are, needed once
  python bake.py probe WORK a|b|c|d SPP   one reflection panorama
  python bake.py export WORK OUT       denoise, quantize, write scene.bin and images

Light groups: a daylight with the blind up, b daylight with the blind down,
c practical lamps, d the screen. The page mixes them, so every switch in the room
changes real bounced light. Two atlases hold it (room, desk); dense props hold it per vertex.
"""
import sys, os, time, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Matrix, Vector
import lib, light

STAGE, WORK = sys.argv[1], sys.argv[2]
SIZE = {'A': 2048, 'B': 1024}
STATES = {'a': (1, 0, 0, 0), 'b': (1, 0, 0, 1), 'c': (0, 1, 0, 0), 'd': (0, 0, 1, 0)}
T0 = time.time()


def say(*a):
    print(f'[{time.time() - T0:6.1f}]', *a, flush=True)


def ctx(active, objs):
    return bpy.context.temp_override(active_object=active, object=active, selected_objects=objs, selected_editable_objects=objs)


def prep():
    import room
    solids = room.build()
    say('built', len(bpy.data.objects))
    extra = dict(solids=solids, lampHead=list(lib.lampHead) if hasattr(lib, 'lampHead') else None, lampAim=list(lib.lampAim) if hasattr(lib, 'lampAim') else None, lamp2=list(lib.lamp2), live=[])
    groups = {}
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            continue
        b = o.get('bake', 'A')
        if b == 'X':
            bpy.data.objects.remove(o); continue
        me = o.data
        z = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', z)
        z = (z.reshape(-1, 3) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation))[:, 2]
        sw = np.zeros(len(z), np.float32)
        if 'sway' in o.keys():
            s = o['sway']
            sw = s * np.clip((z - o['sway0']) / .5, 0, 1.5) if 'sway0' in o.keys() else s * np.clip((o['swayTop'] - z) / .3, 0, 1.5) if 'swayTop' in o.keys() else s * np.clip((2.45 - z) / 2.4, 0, 1) ** 1.3
        a = me.attributes.new('sw', 'FLOAT', 'POINT'); a.data.foreach_set('value', sw.astype(np.float32))
        a = me.attributes.new('tag', 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.full(len(z), float(o.get('sticker', o.get('slat', -1))), np.float32))
        key = b
        if 'live' in o.keys():
            key = 'N_' + o['live'] if b == 'N' else 'V_' + o['live']
        elif 'sticker' in o.keys():
            key = 'V_sticker'
        if b == 'S':
            key = 'S'
        groups.setdefault(key, []).append(o)
    for k, os_ in groups.items():
        if k == 'S':
            for o in os_:
                o.name = 'S_' + str(o['slat'])
            continue
        o = os_[0]
        me = o.data
        if len(os_) > 1:
            with ctx(o, os_):
                bpy.ops.object.join()
        o.name = 'G_' + k
        o['bake'] = k
        for p in list(o.keys()):
            if p != 'bake' and p != 'live':
                del o[p]
        o.data.transform(o.matrix_world); o.matrix_world = Matrix()
        say(k, len(os_), 'parts', len(o.data.polygons), 'faces', len(o.data.materials), 'materials')
    for k in 'AB':
        o = bpy.data.objects['G_' + k]
        me = o.data
        uv = me.uv_layers.new(name='uv1'); me.uv_layers.active = uv
        bpy.context.view_layer.objects.active = o
        for q in bpy.context.view_layer.objects:
            q.select_set(q == o)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.uv.pack_islands(margin_method='FRACTION', margin=2.2 / SIZE[k], rotate=True, scale=True)
        bpy.ops.object.mode_set(mode='OBJECT')
        q = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['uv1'].data.foreach_get('uv', q); q = q.reshape(-1, 2)
        say('unwrapped', k, q.min(0), q.max(0))
    json.dump(extra, open(WORK + '/extra.json', 'w'))
    bpy.ops.wm.save_as_mainfile(filepath=WORK + '/bake.blend', compress=True)
    say('saved')


def open_scene(st, for_bake):
    import room
    bpy.ops.wm.open_mainfile(filepath=WORK + '/bake.blend')
    e = json.load(open(WORK + '/extra.json'))
    if e['lampHead']:
        lib.lampHead = Vector(e['lampHead']); lib.lampAim = e['lampAim']
    lib.lamp2 = Vector(e['lamp2'])
    day, lamps, crt, closed = STATES[st]
    room.pose_blinds(closed)
    light.setup(day, lamps, crt, WORK + '/sky.hdr')
    if day and os.path.exists(WORK + '/city.npz'):
        import city; city.attach(WORK)
    for o in bpy.data.objects:
        if o.name == 'G_N_glass':
            o.hide_render = True
        if o.name in ('G_V_cat', 'G_V_brand'):
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.max_bounces = 10; sc.cycles.diffuse_bounces = 8
    sc.cycles.sample_clamp_indirect = 5; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    if for_bake:
        # Fine relief is added live; metal gets a diffuse stand-in so occlusion can be read back
        for m in bpy.data.materials:
            if m.use_nodes:
                p = m.node_tree.nodes.get('Principled BSDF')
                if p:
                    for l in list(p.inputs['Normal'].links):
                        m.node_tree.links.remove(l)
                    for l in list(p.inputs['Metallic'].links):
                        m.node_tree.links.remove(l)
                    p.inputs['Metallic'].default_value = 0
    return sc


def pixels(im):
    q = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(q)
    return q.reshape(im.size[1], im.size[0], 4)[::-1, :, :3].copy()


def bake_light(st, spp):
    """st 'guide' bakes where each texel is and which way it faces, for the clean-up in export.py."""
    guide = st == 'guide'
    sc = open_scene('d' if guide else st, True)
    b = sc.render.bake
    b.use_pass_direct = b.use_pass_indirect = True; b.use_pass_color = False; b.margin = 0; b.use_clear = True
    out = {}
    def go(o, kind, target):
        bpy.context.view_layer.objects.active = o
        for q in bpy.context.view_layer.objects:
            q.select_set(q == o)
        bpy.ops.object.bake(type=kind, target=target, use_clear=True, margin=0)
    b.normal_space = 'OBJECT'
    vs = [] if guide else [o for o in bpy.data.objects if o.type == 'MESH' and (o.name.startswith('G_V') or o.name.startswith('S_'))]
    sc.cycles.samples = max(8, int(spp * 2.5))
    for o in vs:
        me = o.data
        a = me.color_attributes.new('lit', 'FLOAT_COLOR', 'CORNER'); me.color_attributes.active_color = a
        # New layers must not become the one the material reads
        go(o, 'DIFFUSE', 'VERTEX_COLORS')
        q = np.empty(len(me.loops) * 4, np.float32); me.color_attributes['lit'].data.foreach_get('color', q)
        out[o.name] = q.reshape(-1, 4)[:, :3].astype(np.float16)
    say('vertex light', len(vs))
    if not guide:
        np.savez(f'{WORK}/v_{st}.npz', **out)
    if sys.argv[-1] == 'dense':
        return
    for k in 'BA':
        o = bpy.data.objects['G_' + k]
        im = bpy.data.images.new('lm', SIZE[k], SIZE[k], float_buffer=True, alpha=True); im.colorspace_settings.name = 'Non-Color'
        o.data.uv_layers.active = o.data.uv_layers['uv1']
        for m in o.data.materials:
            n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; n.name = 'BAKE'
            m.node_tree.nodes.active = n
        def shot(kind, s):
            sc.cycles.samples = s
            go(o, kind, 'IMAGE_TEXTURES')
            return pixels(im)
        if guide:
            p = shot('POSITION', 1)
            np.save(f'{WORK}/pos_{k}.npy', p); np.save(f'{WORK}/mask_{k}.npy', np.abs(p).sum(-1) > 0)
            np.save(f'{WORK}/nrm_{k}.npy', (shot('NORMAL', 1) * 2 - 1).astype(np.float16))
        else:
            np.save(f'{WORK}/lm_{k}_{st}.npy', shot('DIFFUSE', spp).astype(np.float16))
        for m in o.data.materials:
            m.node_tree.nodes.remove(m.node_tree.nodes['BAKE'])
        say('atlas', k, st)


PROBE = (-.10, -.05, 1.35)


def probe(st, spp):
    sc = open_scene(st, False)
    c = bpy.data.objects.new('probe', bpy.data.cameras.new('probe')); sc.collection.objects.link(c); sc.camera = c
    c.location = PROBE; c.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
    c.data.type = 'PANO'
    c.data.panorama_type = 'EQUIRECTANGULAR'; c.data.clip_start = .02
    sc.render.resolution_x, sc.render.resolution_y = 1024, 512
    sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'Raw'
    # The chair and pouf would be smeared across every reflection, so leave them in: they are small
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '16'
    sc.render.filepath = f'{WORK}/probe_{st}.exr'
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath); im.colorspace_settings.name = 'Non-Color'
    q = np.empty(im.size[0] * im.size[1] * im.channels, np.float32); im.pixels.foreach_get(q)
    np.save(f'{WORK}/probe_{st}.npy', q.reshape(im.size[1], im.size[0], -1)[::-1, :, :3].astype(np.float16))
    say('probe', st)


if __name__ == '__main__':
    if STAGE == 'prep':
        prep()
    elif STAGE == 'light':
        bake_light(sys.argv[3], int(sys.argv[4]))
    elif STAGE == 'probe':
        probe(sys.argv[3], int(sys.argv[4]))
    else:
        import export; export.run(WORK, sys.argv[3], SIZE)
