"""Lighting shared by previews and bakes. One sun, one sky, practical lamps, the CRT."""
import bpy, math, os
from mathutils import Vector, Matrix
import lib

SUN_EL, SUN_AZ = math.radians(18.5), math.radians(17)
# Direction the light travels: in through the left wall, drifting to the back wall
SUN_DIR = Vector((math.cos(SUN_EL) * math.cos(SUN_AZ), math.cos(SUN_EL) * math.sin(SUN_AZ), -math.sin(SUN_EL)))


def emit(name, colour, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    e = N.new('ShaderNodeEmission'); e.inputs[0].default_value = (*colour, 1); e.inputs[1].default_value = strength
    o = N.new('ShaderNodeOutputMaterial'); L.new(e.outputs[0], o.inputs[0])
    return m


def swap(tag, mat):
    for o in bpy.data.objects:
        if o.get('live') == tag:
            o.data.materials.clear(); o.data.materials.append(mat)


def add(kind, name, loc, energy, colour, **k):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = colour
    for a, b in k.items():
        setattr(d, a, b)
    o = bpy.data.objects.new(name, d); o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


LANTERN = (.55, -.25, 2.22)
# Every practical has its own switch, so each is baked alone
LAMPS = ('desk', 'bed', 'ceiling', 'floor', 'strip', 'fairy')
WARM, TEAL = (1, .62, .32), (.10, .78, .80)


def setup(day=1, lamps=LAMPS, crt=1, arcade=1, sky=None):
    sc = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']:
        bpy.data.objects.remove(o)
    w = bpy.data.worlds.get('sky') or bpy.data.worlds.new('sky')
    sc.world = w; w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    N.clear()
    bg = N.new('ShaderNodeBackground'); out = N.new('ShaderNodeOutputWorld'); L.new(bg.outputs[0], out.inputs[0])
    if sky and os.path.exists(sky):
        t = N.new('ShaderNodeTexEnvironment'); t.image = bpy.data.images.load(sky, check_existing=True); L.new(t.outputs[0], bg.inputs[0])
    else:
        bg.inputs[0].default_value = (1, .62, .38, 1)
    bg.inputs[1].default_value = 1.0 * day
    if day:
        s = add('SUN', 'sun', (0, 0, 5), 17.0 * day, (1, .66, .36), angle=math.radians(1.1))
        s.rotation_mode = 'QUATERNION'; s.rotation_quaternion = SUN_DIR.to_track_quat('-Z', 'Y')
        # Portal, so sky light through the window converges quickly
        p = add('AREA', 'portal', (-2.62, .65, 1.59), 1, (1, 1, 1), shape='RECTANGLE', size=1.42, size_y=2.0)
        p.data.cycles.is_portal = True
        p.rotation_euler = (0, -math.pi / 2, 0)
        # Extra sky fill through the opening. A camera sees a brighter room than the
        # sky alone would give; this is the one lighting cheat in the bake.
        q = add('AREA', 'skyFill', (-2.56, .65, 1.60), 62 * day, (.74, .88, 1.0), shape='RECTANGLE', size=1.36, size_y=1.94)
        q.rotation_euler = (0, -math.pi / 2, 0)
    warm = WARM
    if 'desk' in lamps:
        # A spot from the shade of the arm lamp
        head = lib.lampHead if hasattr(lib, 'lampHead') else Vector((-1.80, 1.76, 1.16))
        a = add('SPOT', 'deskLamp', head, 13, warm, spot_size=math.radians(118), spot_blend=.55, shadow_soft_size=.025)
        a.rotation_euler = lib.lampAim if hasattr(lib, 'lampAim') else (0, 0, 0)
    if 'bed' in lamps:
        add('POINT', 'tableLamp', lib.lamp2, 7.5, warm, shadow_soft_size=.028)
    if 'ceiling' in lamps:
        # The paper lantern, turned low, and the light over the picture. The light is just larger than the paper,
        # so the paper throws no shadow; export.py gives the lantern itself its glow
        add('POINT', 'lantern', LANTERN, 7.0, (1, .66, .38), shadow_soft_size=.20)
        add('AREA', 'picLight', (.14, 2.1 - .157, 1.60 + .42 + .024), 1.5, (1, .74, .46), shape='RECTANGLE', size=.27, size_y=.012).rotation_euler = (math.radians(28), 0, 0)
    if 'floor' in lamps:
        add('POINT', 'floorLamp', lib.floorLamp, 11, warm, shadow_soft_size=.032)
    if 'strip' in lamps:
        # Teal strip under the wall shelf
        add('AREA', 'strip', (-1.33, 2.1 - .045, 1.640), 5.2, TEAL, shape='RECTANGLE', size=1.22, size_y=.014).rotation_euler = (math.radians(-12), 0, 0)
    if 'fairy' in lamps:
        for q in lib.fairyAt:
            add('POINT', 'fairy', q, .13, (1, .60, .28), shadow_soft_size=.009)
    for tag, k, w in (('bulbBed', 'bed', 14), ('bulbPic', 'ceiling', 14), ('bulbFloor', 'floor', 14), ('fairy', 'fairy', 0)):
        swap(tag, emit('e' + tag, warm, w * (k in lamps)))
    swap('crt', emit('eCrt', (.10, .22, .95), 2.6 * crt))
    swap('led', emit('eLed', (.2, 1, .7), 3 * crt))
    swap('clock', emit('eClock', (.2, .75, .72), .5 * max(len(lamps) > 0, crt)))
    # The arcade is baked in white and coloured by the game while it runs
    swap('arcade', emit('eArcade', (1, 1, 1), 2.2 * arcade)); swap('marquee', emit('eMarquee', (1, 1, 1), 1.6 * arcade))
    for tag in ('timer', 'rec', 'ttled'):
        swap(tag, emit('eOff', (0, 0, 0), 0))
    for tag in ('glass',):
        for o in bpy.data.objects:
            if o.get('live') == tag:
                o.hide_render = True


def camera(name, loc, target, fov):
    name = 'cam_' + name
    c = bpy.data.objects.get(name) or bpy.data.objects.new(name, bpy.data.cameras.new(name))
    if c.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(c)
    c.location = loc
    c.rotation_mode = 'QUATERNION'
    c.rotation_quaternion = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y')
    c.data.sensor_fit = 'VERTICAL'; c.data.angle_y = math.radians(fov); c.data.clip_start = .02
    return c


CAMS = {
    'room': ((2.05, -1.80, 1.62), (-.85, 1.05, .90), 52),
    'desk': ((-.62, .42, 1.42), (-1.38, 1.80, 1.02), 46),
    'crt': ((-1.22, .86, 1.12), (-1.34, 1.75, 1.03), 40),
    'bed': ((.1, -.4, 1.5), (1.75, 1.35, .55), 58),
    'back': ((-1.7, 1.1, 1.6), (.7, -1.6, .75), 66),
    'win': ((-.4, -.2, 1.6), (-2.6, .75, 1.45), 60),
    'door': ((.2, .6, 1.55), (-1.75, -2.1, 1.0), 62),
    'front': ((-.2, .9, 1.5), (.35, -2.1, 1.0), 66),
    'hifi': ((.9, .3, 1.5), (1.5, -2.1, .95), 62),
    'arc': ((.1, -.45, 1.45), (.1, -1.8, 1.15), 50),
    'hooks': ((-.5, -.7, 1.45), (-.55, -2.1, 1.25), 55),
    'read': ((-.9, -.4, 1.35), (-2.2, -1.6, .95), 62),
    'right': ((.2, -.9, 1.5), (2.5, -.75, 1.1), 62),
    'nite': ((.35, .75, 1.15), (.95, 1.86, .55), 46),
    'frame': ((.3, .55, 1.6), (.14, 2.1, 1.58), 46),
    'sFloor': ((-.62, -.05, .62), (-.95, .85, .0), 50),
    'sSkirt': ((-.10, 1.45, .40), (.10, 2.1, .10), 46),
    'sSill': ((-1.92, .10, 1.22), (-2.62, .34, .96), 48),
    'sRug': ((-1.25, .95, .62), (-.88, .20, .02), 48),
    'sRad': ((-1.75, -.35, .55), (-2.42, .10, .16), 46),
    'sDoor': ((-.95, -1.35, 1.18), (-1.25, -2.1, 1.0), 44),
    'sSash': ((-1.55, .75, 1.55), (-2.65, 1.35, 1.35), 48),
    'sCurtain': ((-1.35, -.30, .95), (-2.42, -.62, .55), 52),
    'sBlind': ((-1.75, .95, 1.95), (-2.55, 1.25, 2.22), 46),
    'farCoat': ((-.45, -1.35, 1.55), (-.70, -2.05, 1.42), 46),
    'farDoorFloor': ((-.42, -1.15, .75), (-.52, -2.05, .22), 48),
    'farPanel': ((.05, -.95, 1.30), (.08, -1.45, .98), 46),
    'farCoin': ((.05, -.70, .62), (.10, -1.42, .40), 46),
    'farDeck': ((1.05, -1.25, 1.32), (1.02, -1.92, .88), 50),
    'farMagic': ((1.60, -1.22, 1.30), (1.60, -1.92, .90), 50),
    'farShelf': ((1.30, -.75, .80), (1.32, -2.0, .42), 58),
    'farCamera': ((1.72, -.95, 1.52), (2.10, -1.22, 1.27), 22),
    'bedFront': ((.68, -1.3, 1.5), (1.72, 1.1, .45), 46),
    'bedSide': ((.35, -.15, .95), (1.45, .65, .38), 46),
    'pillows': ((.85, .95, 1.15), (1.8, 1.75, .62), 42),
    'niteTop': ((.65, 1.2, 1.05), (.93, 1.86, .60), 36),
    'nook': ((-.75, -.25, 1.15), (-1.85, -.65, .15), 50),
    'pothos': ((-.75, 1.1, 1.55), (-.82, 2.0, 1.45), 46),
    'glass': ((-2.24, .45, 1.6), (-21, 1.5, -2.6), 62),
    'outside': ((-1.2, .1, 1.6), (-21, 6.5, -.6), 48),
}


def film(a, exposure=None):
    """The page's camera (src/post.js and the metering in src/engine.js), so previews can be judged as the page will show them."""
    import numpy as np
    lum = np.array([.2126, .7152, .0722])
    if exposure is None:
        exposure = np.clip((.23 / 2 ** np.log2(np.maximum(a @ lum, 1e-4)).mean()) ** .62, .62, 2.6)
    m1 = np.array([[.842479062253094, .0784335999999992, .0792237451477643], [.0423282422610123, .878468636469772, .0791661274605434], [.0423756549057051, .0784336, .879142973793104]])
    m2 = np.array([[1.19687900512017, -.0980208811401368, -.0990297440797205], [-.0528968517574562, 1.15190312990417, -.0989611768448433], [-.0529716355144438, -.0980434501171241, 1.15107367264116]])
    x = np.clip((np.log2(np.maximum(a * exposure @ m1.T, 1e-10)) + 12.47393) / 16.5, 0, 1)
    x = np.maximum(15.5 * x ** 6 - 40.14 * x ** 5 + 31.96 * x ** 4 - 6.868 * x ** 3 + .4298 * x ** 2 + .1191 * x - .00232, 0) ** 1.42
    m = (x @ lum)[..., None]
    return np.clip((m + (x - m) * 1.10) @ m2.T, 0, 1)


def render(name, path, spp=48, w=960, h=540, exposure=None):
    import numpy as np
    from PIL import Image
    sc = bpy.context.scene
    sc.camera = camera(name, *CAMS[name])
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = spp
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 8; sc.cycles.diffuse_bounces = 6
    sc.cycles.sample_clamp_indirect = 6
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.view_settings.view_transform = 'Raw'
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '16'
    exr = path.replace('.png', '.exr'); sc.render.filepath = exr
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(exr); im.colorspace_settings.name = 'Non-Color'
    W, H = im.size; q = np.empty(W * H * im.channels, np.float32); im.pixels.foreach_get(q); bpy.data.images.remove(im)
    q = q.reshape(H, W, -1)[::-1, :, :3].astype(float)
    Image.fromarray((film(q, exposure) * 255).astype('uint8')).save(path)
