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
    'sRug': ((.75, -1.95, .75), (1.12, -1.15, .02), 50),
    'sRad': ((-1.75, -.35, .55), (-2.42, .10, .16), 46),
    'sDoor': ((-.95, -1.35, 1.18), (-1.25, -2.1, 1.0), 44),
    'sSash': ((-1.55, .75, 1.55), (-2.65, 1.35, 1.35), 48),
    'sCurtain': ((-1.75, -1.05, .70), (-2.45, -.55, .30), 50),
    'sBlind': ((-1.75, .95, 1.95), (-2.55, 1.25, 2.22), 46),
}


def aces(a, exposure=1.0):
    """The ACES fit used by three.js ACESFilmicToneMapping, so previews match the live page."""
    import numpy as np
    a = a * exposure / .6
    m1 = np.array([[.59719, .35458, .04823], [.07600, .90834, .01566], [.02840, .13383, .83777]])
    m2 = np.array([[1.60475, -.53108, -.07367], [-.10208, 1.10813, -.00605], [-.00327, -.07276, 1.07602]])
    v = a @ m1.T
    v = (v * (v + .0245786) - .000090537) / (v * (.983729 * v + .4329510) + .238081)
    v = np.clip(v @ m2.T, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)


def render(name, path, spp=48, w=960, h=540, exposure=1.0):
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
    Image.fromarray((aces(q, exposure) * 255).astype('uint8')).save(path)
