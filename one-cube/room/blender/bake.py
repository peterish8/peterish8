"""Bake the room's light.

  python bake.py prep  WORK            model, join, unwrap
  python bake.py light WORK STATE SPP   one light group: a b desk bed ceiling floor strip halo crt arcade
  python bake.py light WORK a SPP dense  only the light stored per vertex
  python bake.py light WORK guide 1    where texels are, needed once
  python bake.py probe WORK a|b|c|d SPP   one reflection panorama
  python bake.py export WORK OUT       denoise, quantize, write scene.bin and images

Light groups: a daylight with the blind up, b daylight with the blind down,
each practical lamp alone, the computer screen and the arcade cabinet. The page mixes them, so every switch in the room
changes real bounced light. Two atlases hold it (room, desk); dense props hold it per vertex.
A group already baked for this model, these lamps and at least as many samples is skipped, so an interrupted run can
simply be started again. bake_all.py runs everything in order.

What moves: a drawer is baked closed, but the light on the drawer itself and what lies in it is taken with it open
(lib.openAt: tag -> how far it comes out). A piece that can leave its place throws no baked shadow; the page draws one
under it for as long as it is there (lib.free: tags).
"""
import sys, os, time, json, math, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector
import lib, light

STAGE, WORK = sys.argv[1], sys.argv[2]
# Sharp sunlight needs the finest map. Lamps are softer, screens softer still
SIZE = {'A': dict(a=3072, d=1024), 'B': dict(d=512)}
FULL = {'A': 3072, 'B': 1024}
STATES = {'a': (1, (), 0, 0, 0), 'b': (1, (), 0, 0, 1), 'crt': (0, (), 1, 0, 0), 'arcade': (0, (), 0, 1, 0), 'guide': (0, (), 1, 0, 0),
          'c': (0, light.LAMPS, 0, 0, 0), 'd': (0, (), 1, 0, 0), **{k: (0, (k,), 0, 0, 0) for k in light.LAMPS}}


QUICK = 2 if os.environ.get('BAKE_QUICK') else 1   # a rough look: every map half as wide


def size(k, st):
    return SIZE[k].get('d' if st in ('crt', 'arcade') else st, 2048 if k == 'A' else 1024) // QUICK


T0 = time.time()
OPEN = dict(mvDeskDrawer=(0, -.24, 0), mvDrawer=(0, -.185, 0), mvBin=(0, .24, 0))
FREE = ('mvPillow', 'mvLoose', 'mvBallKick', 'mvPlane', 'mvSkate', 'mvTeddy', 'mvHat', 'mvCap', 'mvGlasses', 'mvPhones')
LISTS = ('strips', 'halo', 'spots', 'globes')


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


def next_corner(start, tot):
    """For each corner of a mesh, the corner after it on the same face."""
    n = np.arange(start[-1] + tot[-1]) + 1; n[start + tot - 1] = start; return n


def islands(me, U, lf):
    """Which island of the page each face lies on."""
    nf, nl = len(me.polygons), len(lf)
    vi = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', vi)
    _, at = np.unique(np.concatenate([vi[:, None], np.round(U * 1e5).astype(np.int64)], 1), axis=0, return_inverse=True); at = at.ravel()
    lab = np.arange(nf)
    while True:     # faces that share a corner of the page belong together
        low = np.full(at.max() + 1, nf); np.minimum.at(low, at, lab[lf]); new = lab.copy(); np.minimum.at(new, lf, low[at]); new = new[new]
        if (new == lab).all():
            return lab
        lab = new


def weight(o, lab):
    """How much of the page each island gets, per face. What you look at closely and what is flat and wide, where every
    blotch shows, gets more; the ceiling and faces that look at the floor get less."""
    me = o.data; nf = len(lab)
    get = lambda n, k: (lambda q: (me.polygons.foreach_get(n, q), q.reshape(-1, k))[1])(np.empty(nf * k, np.float32))
    A, C, N = get('area', 1)[:, 0], get('center', 3), get('normal', 3)
    tot = np.bincount(lab, A, nf); mean = lambda q: np.stack([np.bincount(lab, q[:, i] * A, nf) for i in range(3)], 1) / np.maximum(tot, 1e-9)[:, None]
    c, n = mean(C), mean(N); w = np.ones(nf); wide = tot > .04
    w[wide & (n[:, 2] > .8) & (c[:, 2] < .03)] = 1.2                                        # floor
    w[wide & (n[:, 1] < -.8) & (c[:, 1] > 2) & (c[:, 0] > .5) & (c[:, 2] > .6)] = 1.4       # the painted concrete
    w[wide & (n[:, 0] < -.8) & (c[:, 0] > 2.42) & (c[:, 2] > .6)] = 1.25                    # the gallery wall
    w[(n[:, 2] < -.8) & (c[:, 2] > 2.5)] = .55; w[(n[:, 2] < -.8) & (c[:, 2] < .45)] = .5   # ceiling, undersides
    return w[lab]


def unlit(o, U, lab):
    """Faces nobody can see: a rough bake with the window and every lamp leaves their whole island black."""
    sc = bpy.context.scene; me = o.data; n = 1024
    im = bpy.data.images.new('rough', n, n, float_buffer=True, alpha=True); im.colorspace_settings.name = 'Non-Color'
    for m in me.materials:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = im; t.name = 'BAKE'; m.node_tree.nodes.active = t
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 6; b = sc.render.bake; b.use_pass_direct = b.use_pass_indirect = True; b.use_pass_color = False
    me.uv_layers.active = me.uv_layers['uv1']; bpy.context.view_layer.objects.active = o
    for q in bpy.context.view_layer.objects:
        q.select_set(q == o)
    bpy.ops.object.bake(type='DIFFUSE', target='IMAGE_TEXTURES', use_clear=True, margin=0)
    y = pixels(im).sum(-1)
    for m in me.materials:
        m.node_tree.nodes.remove(m.node_tree.nodes['BAKE'])
    bpy.data.images.remove(im)
    me.calc_loop_triangles(); nt = len(me.loop_triangles); t = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('loops', t); f = np.empty(nt, np.int32); me.loop_triangles.foreach_get('polygon_index', f)
    T, seen, r = U[t.reshape(-1, 3)], np.zeros(len(lab), np.int32), np.random.default_rng(1)
    for _ in range(96):
        a, c = r.random((2, nt)); flip = a + c > 1; a[flip], c[flip] = 1 - a[flip], 1 - c[flip]
        q = ((T[:, 0] + (T[:, 1] - T[:, 0]) * a[:, None] + (T[:, 2] - T[:, 0]) * c[:, None]) * n).astype(int).clip(0, n - 1)
        np.add.at(seen, lab[f], y[n - 1 - q[:, 1], q[:, 0]] > .012)
    return seen[lab] < 2


def fine(o, most=.09):
    """Cut long edges, so that light stored at the corners can change across a wide flat piece."""
    bm = bmesh.new(); bm.from_mesh(o.data); s = max(abs(q) for q in o.matrix_world.to_scale())
    for _ in range(6):
        e = [e for e in bm.edges if e.calc_length() * s > most]
        if not e:
            break
        bmesh.ops.subdivide_edges(bm, edges=e, cuts=1, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free(); lib.normals(o.data, 30)


def prep():
    import room
    solids = room.build()
    say('built', len(bpy.data.objects))
    plain = lambda q: [plain(e) for e in q] if hasattr(q, '__len__') else float(q)
    tags = {o['live'] for o in bpy.data.objects if 'live' in o.keys()}
    extra = dict(solids=solids, pivots=lib.pivots, **{k: plain(getattr(lib, k)) for k in ('lampHead', 'lampAim', 'floorLamp') if hasattr(lib, k)}, **{k: plain(getattr(lib, k)) for k in LISTS},
                 openAt={k: plain(v) for k, v in {**OPEN, **getattr(lib, 'openAt', {})}.items() if k in tags}, free=sorted(tags & {*FREE, *getattr(lib, 'free', ())}))
    say('lights', {k: len(extra[k]) for k in LISTS}, 'open', list(extra['openAt']), 'free', extra['free'])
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
        if o.get('live') in light.PICTURES:
            # Pictures painted by the page: lit like everything else, so cut fine enough to hold a gradient
            fine(o); key = 'V_' + o['live']
        elif 'live' in o.keys():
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
    json.dump(extra, open(WORK + '/extra.json', 'w'))
    wears = lambda me: (lambda q: (me.polygons.foreach_get('material_index', q), q)[1])(np.empty(len(me.polygons), np.int32))
    own_mats = {o.name: (list(o.data.materials), wears(o.data)) for o in bpy.data.objects if o.type == 'MESH' and 'live' in o.keys()}
    light.setup(sky=WORK + '/sky.hdr')     # for unlit(); what it paints over is put back below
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
        if k == 'A':
            U *= weight(o, islands(me, U, lf))[lf][:, None]; me.uv_layers['uv1'].data.foreach_set('uv', U.ravel())
        for again in (False, True) if k == 'A' else (False,):     # the computer has nothing to hide
            if again:
                # Room for what shows, taken from what nobody can see
                U = getuv('uv1'); lab = islands(me, U, lf); dark = unlit(o, U, lab); U[dark[lf]] *= .12; me.uv_layers['uv1'].data.foreach_set('uv', U.ravel()); say(f'{dark.mean():.0%} of the faces of', k, 'never see light')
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
        U = getuv('uv1'); n = next_corner(start, tot); area = np.bincount(lf, U[:, 0] * U[n, 1] - U[n, 0] * U[:, 1], len(tot)); real = np.empty(len(tot), np.float32); me.polygons.foreach_get('area', real)
        per = np.sqrt(np.abs(area) / 2 / np.maximum(real, 1e-12)) * FULL[k]; big = np.argsort(-real)[:12]
        say(f'unwrapped {k}: {np.abs(area[own < 2]).sum() / 2:.0%} of the page used, texels per metre:', {me.materials[me.polygons[i].material_index].name: round(float(per[i])) for i in big[::-1]})
    for n, (ms, which) in own_mats.items():
        me = bpy.data.objects[n].data; me.materials.clear()
        for m in ms:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', which)     # clearing the list makes every face forget which it wears
    bpy.ops.wm.save_as_mainfile(filepath=WORK + '/bake.blend', compress=True)
    say('saved')


def open_scene(st, for_bake):
    import room
    bpy.ops.wm.open_mainfile(filepath=WORK + '/bake.blend')
    e = json.load(open(WORK + '/extra.json'))
    for k in ('lampHead', 'floorLamp'):
        if k in e:
            setattr(lib, k, Vector(e[k]))
    if 'lampAim' in e:
        lib.lampAim = e['lampAim']
    for k in LISTS:
        setattr(lib, k, e[k])
    day, lamps, crt, arc, closed = STATES[st]
    room.pose_blinds(closed)
    light.setup(day, lamps, crt, arc, WORK + '/sky.hdr', closed)
    if for_bake:
        flatten()
    if day and os.path.exists(WORK + '/city.npz'):
        import city; city.attach(WORK)
    for o in bpy.data.objects:
        if o.name in ('G_N_glass', 'G_N_card'):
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


def key(st):
    """What this group's light depends on."""
    src = open(light.__file__).read(); e = json.load(open(WORK + '/extra.json'))
    return hashlib.sha1(repr([QUICK, os.stat(WORK + '/bake.blend').st_mtime_ns, src[:src.index('CAMS = ')] if st != 'guide' else '', {k: e.get(k) for k in LISTS + ('lampHead', 'lampAim', 'floorLamp')}]).encode()).hexdigest()


def done(st, spp, kind='light'):
    try:
        q = json.load(open(f'{WORK}/done_{kind}_{st}.json')); return q['key'] == key(st) and q['spp'] >= spp
    except (OSError, ValueError, KeyError):
        return False


def finish(st, spp, kind='light'):
    json.dump(dict(key=key(st), spp=spp, seconds=round(time.time() - T0)), open(f'{WORK}/done_{kind}_{st}.json', 'w'))


def bake_light(st, spp):
    """st 'guide' bakes where each texel is and which way it faces, for the clean-up in export.py."""
    guide = st == 'guide'
    sc = open_scene(st, True)
    e = json.load(open(WORK + '/extra.json')); free = {'G_V_' + t for t in e['free']}; opened = {'G_V_' + t: v for t, v in e['openAt'].items()}
    b = sc.render.bake
    b.use_pass_direct = b.use_pass_indirect = True; b.use_pass_color = False; b.margin = 0; b.use_clear = True
    out = {}

    def go(o, kind, target):
        bpy.context.view_layer.objects.active = o
        for q in bpy.context.view_layer.objects:
            q.select_set(q == o)
        bpy.ops.object.bake(type=kind, target=target, use_clear=True, margin=0)
    b.normal_space = 'OBJECT'
    # There but not there: a piece that can leave takes no light from its surroundings
    seen = lambda o, v: [setattr(o, k, v) for k in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission')]

    def vertices(objs):
        """Light at every corner; export.py takes the mean of those that share a vertex, about five. All in one mesh, because every bake loads the whole room again; taken apart afterwards."""
        if not objs:
            return
        names = [o.name for o in objs]
        for i, o in enumerate(objs):
            n = len(o.data.loops); q = np.empty(n * 2, np.int32); q[::2] = i; q[1::2] = np.arange(n)
            o.data.attributes.new('back', 'INT32_2D', 'CORNER').data.foreach_set('value', q)
        o = objs[0]
        if len(objs) > 1:
            with ctx(o, objs):
                bpy.ops.object.join()
        me = o.data; a = me.color_attributes.new('lit', 'FLOAT_COLOR', 'CORNER'); me.color_attributes.active_color = a
        sc.cycles.samples = max(4, round(spp * .8)); go(o, 'DIFFUSE', 'VERTEX_COLORS')
        nl = len(me.loops); q = np.empty(nl * 4, np.float32); me.color_attributes['lit'].data.foreach_get('color', q); q = q.reshape(-1, 4)[:, :3]
        back = np.empty(nl * 2, np.int32); me.attributes['back'].data.foreach_get('value', back); back = back.reshape(-1, 2)
        for i, n in enumerate(names):
            j = back[:, 0] == i; v = np.empty((j.sum(), 3), np.float16); v[back[j, 1]] = q[j]; out[n] = v
        say('light per vertex', len(names), 'pieces', nl, 'corners')
    vs = [] if guide else [o for o in bpy.data.objects if o.type == 'MESH' and (o.name.startswith('G_V') or o.name.startswith('S_'))]
    still, moved = [o for o in vs if o.name not in free and o.name not in opened], [o for o in vs if o.name in free or o.name in opened]
    for o in vs:
        if o.name in free:
            seen(o, False)
    vertices(still)
    for k in () if sys.argv[-1] == 'dense' else 'BA':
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
    if guide:
        return
    for o in moved:
        o.location = o.location + Vector(opened.get(o.name, (0, 0, 0))); seen(o, True)
    vertices(moved)
    np.savez(f'{WORK}/v_{st}.npz', **out)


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
    elif STAGE in ('light', 'probe'):
        st, spp = sys.argv[3], int(sys.argv[4])
        if done(st, spp, STAGE):
            say(STAGE, st, 'is there already')
        else:
            (bake_light if STAGE == 'light' else probe)(st, spp)
            if sys.argv[-1] != 'dense':
                finish(st, spp, STAGE)
    else:
        import export; export.run(WORK, sys.argv[3], size)
