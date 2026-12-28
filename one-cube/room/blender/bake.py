"""Bake the room's light.

  python bake.py prep  WORK            model, join, unwrap
  python bake.py light WORK STATE SPP   one light group: a b desk bed ceiling floor strip fairy crt arcade
  python bake.py light WORK a SPP dense  only the light stored per vertex
  python bake.py light WORK guide 1    where texels are, needed once
  python bake.py probe WORK a|b|c|d SPP   one reflection panorama
  python bake.py export WORK OUT       denoise, quantize, write scene.bin and images

Light groups: a daylight with the blind up, b daylight with the blind down,
each practical lamp alone, the computer screen and the arcade cabinet. The page mixes them, so every switch in the room
changes real bounced light. Two atlases hold it (room, desk); dense props hold it per vertex.
"""
import sys, os, time, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Matrix, Vector
import lib, light

STAGE, WORK = sys.argv[1], sys.argv[2]
# Sharp sunlight needs the finest map. Lamps are softer, screens softer still
SIZE = {'A': dict(a=3072, d=1024), 'B': dict(d=512)}
FULL = {'A': 3072, 'B': 1024}
STATES = {'a': (1, (), 0, 0, 0), 'b': (1, (), 0, 0, 1), 'crt': (0, (), 1, 0, 0), 'arcade': (0, (), 0, 1, 0), 'guide': (0, (), 1, 0, 0),
          'c': (0, light.LAMPS, 0, 0, 0), 'd': (0, (), 1, 0, 0), **{k: (0, (k,), 0, 0, 0) for k in light.LAMPS}}


def size(k, st):
    return SIZE[k].get('d' if st in ('crt', 'arcade') else st, 2048 if k == 'A' else 1024)
T0 = time.time()


def say(*a):
    print(f'[{time.time() - T0:6.1f}]', *a, flush=True)


def ctx(active, objs):
    return bpy.context.temp_override(active_object=active, object=active, selected_objects=objs, selected_editable_objects=objs)


def outward(o):
    """A closed piece that is inside out looks right in a preview but is baked black, because light is gathered on its inside."""
    me = o.data; nl = len(me.loops)
    e = np.empty(nl, np.int32); me.loops.foreach_get('edge_index', e)
    if not nl or np.bincount(e, minlength=len(me.edges)).min() != 2:
        return
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    t = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', t)
    c = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', c); q = c.reshape(-1, 3)[t].reshape(-1, 3, 3); q = q - q.mean((0, 1))
    if np.einsum('ij,ij->i', q[:, 0], np.cross(q[:, 1], q[:, 2])).sum() * np.sign(o.matrix_world.determinant()) < 0:
        me.flip_normals(); lib.normals(me, 60); say('turned the right way out:', o.name)


def prep():
    import room
    solids = room.build()
    say('built', len(bpy.data.objects))
    extra = dict(solids=solids, lampHead=list(lib.lampHead) if hasattr(lib, 'lampHead') else None, lampAim=list(lib.lampAim) if hasattr(lib, 'lampAim') else None, lamp2=list(lib.lamp2), floorLamp=list(lib.floorLamp), fairyAt=[list(q) for q in lib.fairyAt],
                 pivots=lib.pivots)
    groups = {}
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            continue
        b = o.get('bake', 'A')
        if b == 'X':
            bpy.data.objects.remove(o); continue
        outward(o); me = o.data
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
        # Mouldings and boards bring their own unrolled strip; everything else is cut up automatically
        own = np.zeros(len(me.polygons), np.int32)
        if 'own' in me.attributes:
            me.attributes['own'].data.foreach_get('value', own)
        def pick(sel):
            bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.object.mode_set(mode='OBJECT')
            me.polygons.foreach_set('select', sel); me.update()
            bpy.ops.object.mode_set(mode='EDIT')
        pick(own == 0)
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        nl = len(me.loops)
        start = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', start)
        tot = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', tot)
        lf = np.repeat(np.arange(len(tot)), tot)
        getuv = lambda n: (lambda q: (me.uv_layers[n].data.foreach_get('uv', q), q.reshape(-1, 2))[1])(np.empty(nl * 2, np.float32))
        U = getuv('uv1')
        if own.any():
            U[own[lf] > 0] = getuv('uvL')[own[lf] > 0]; me.uv_layers['uv1'].data.foreach_set('uv', U.ravel())
        pick(own < 2)
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode='OBJECT')
        U = getuv('uv1')
        # Light on the ceiling is soft, so it can give up room to everything else
        soft = [i for i, m in enumerate(o.data.materials) if m.name == 'ceiling']
        mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
        U[np.isin(mi, soft)[lf]] *= .5
        me.uv_layers['uv1'].data.foreach_set('uv', U.ravel())
        pick(own < 2)
        bpy.ops.uv.pack_islands(margin_method='FRACTION', margin=2.6 / FULL[k], rotate=True, scale=True)
        bpy.ops.object.mode_set(mode='OBJECT')
        if (own == 2).any():
            # Cut ends read the strip they close
            U = getuv('uv1'); vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
            co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); P = np.round(co.reshape(-1, 3)[vi] * 5e3).astype(int)
            at = {tuple(P[l]): U[l] for l in np.nonzero(own[lf] == 1)[0]}
            miss = 0
            for l in np.nonzero(own[lf] == 2)[0]:
                q = at.get(tuple(P[l])); miss += q is None
                U[l] = q if q is not None else U[l - 1]
            # One corner that found the wrong strip would stretch the face right across the page and black out all it crosses
            wild = 0
            for i in np.nonzero(own == 2)[0]:
                l = np.arange(start[i], start[i] + tot[i]); far = np.abs(U[l] - np.median(U[l], 0)).max(1) > .02
                if far.any():
                    wild += 1; ok = l[~far]
                    for j in l[far]:
                        U[j] = U[ok[np.argmin(((co.reshape(-1, 3)[vi[ok]] - co.reshape(-1, 3)[vi[j]]) ** 2).sum(1))]] if len(ok) else U[l[0]]
            me.uv_layers['uv1'].data.foreach_set('uv', U.ravel()); say('ends', int((own == 2).sum()), 'missed', miss, 'put right', wild)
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
    lib.lamp2 = Vector(e['lamp2']); lib.floorLamp = Vector(e['floorLamp']); lib.fairyAt = [Vector(q) for q in e['fairyAt']]
    day, lamps, crt, arc, closed = STATES[st]
    room.pose_blinds(closed)
    light.setup(day, lamps, crt, arc, WORK + '/sky.hdr')
    if for_bake:
        flatten()
    if day and os.path.exists(WORK + '/city.npz'):
        import city; city.attach(WORK)
    for o in bpy.data.objects:
        if o.name in ('G_N_glass', 'G_N_card'):
            o.hide_render = True
        if o.name in ('G_V_cat', 'G_V_brand', 'G_N_fairy'):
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


def flatten():
    """Boards take their light as if they had no grooves."""
    me = bpy.data.objects['G_A'].data
    if 'flat' not in me.attributes:
        return
    nv, nl = len(me.vertices), len(me.loops)
    f = np.empty(nv * 3, np.float32); me.attributes['flat'].data.foreach_get('vector', f)
    c = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', c)
    n = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3)
    vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
    hit = np.abs(f.reshape(-1, 3)).sum(1) > 0
    me.vertices.foreach_set('co', c + f); me.update()
    tot = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', tot); lf = np.repeat(np.arange(len(tot)), tot)
    pn = np.empty(len(tot) * 3, np.float32); me.polygons.foreach_get('normal', pn); pn = pn.reshape(-1, 3)
    any_ = np.zeros(len(tot), bool); np.logical_or.at(any_, lf, hit[vi])
    n[any_[lf]] = pn[lf[any_[lf]]]
    me.normals_split_custom_set([Vector(q) for q in n]); me.update()


def pixels(im):
    q = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(q)
    return q.reshape(im.size[1], im.size[0], 4)[::-1, :, :3].copy()


def bake_light(st, spp):
    """st 'guide' bakes where each texel is and which way it faces, for the clean-up in export.py."""
    guide = st == 'guide'
    sc = open_scene(st, True)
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
        o.data.uv_layers.active = o.data.uv_layers['uv1']
        for n_ in sorted({size(k, s) for s in ('a', 'b', 'crt')}) if guide else (size(k, st),):
            im = bpy.data.images.new('lm', n_, n_, float_buffer=True, alpha=True); im.colorspace_settings.name = 'Non-Color'
            for m in o.data.materials:
                n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; n.name = 'BAKE'
                m.node_tree.nodes.active = n
            def shot(kind, s):
                sc.cycles.samples = s
                go(o, kind, 'IMAGE_TEXTURES')
                return pixels(im)
            if guide:
                p = shot('POSITION', 1)
                np.save(f'{WORK}/pos_{k}{n_}.npy', p); np.save(f'{WORK}/mask_{k}{n_}.npy', np.abs(p).sum(-1) > 0)
                np.save(f'{WORK}/nrm_{k}{n_}.npy', (shot('NORMAL', 1) * 2 - 1).astype(np.float16))
            else:
                np.save(f'{WORK}/lm_{k}_{st}.npy', shot('DIFFUSE', spp).astype(np.float16))
            for m in o.data.materials:
                m.node_tree.nodes.remove(m.node_tree.nodes['BAKE'])
            bpy.data.images.remove(im)
            say('atlas', k, st, n_)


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
        import export; export.run(WORK, sys.argv[3], size)
