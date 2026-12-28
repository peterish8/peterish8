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


# Every lamp has its own switch, so each is baked alone. They are as bright here as the page shows them
LAMPS = ('desk', 'bed', 'ceiling', 'floor', 'strip', 'halo')
# How a camera set for this room sees 2400 K tape, 2700 K globes and bulbs, and spots
LED, GLOBE, BULB, SPOT = (1, .50, .17), (1, .66, .36), (1, .62, .32), (1, .70, .42)
GLOW_LED = (1, .43, .11)   # the tape round the concrete is a deeper amber than the shelves'
TAPE, HALO, PIC = 13, 30, (.14, 1.943, 2.044)   # watts per metre, watts per metre, the bulb of the picture light


def line(name, p, q, n, watts, colour):
    """LED tape between two points, facing n, behind a milky cover: most of its light goes straight ahead."""
    p, q, n = Vector(p), Vector(q), Vector(n).normalized(); x = q - p; long = x.length; x.normalize()
    n = (n - x * n.dot(x)).normalized()
    o = add('AREA', name, (p + q) / 2 + n * .004, watts * long, colour, shape='RECTANGLE', size=long, size_y=.010, spread=math.radians(150))
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Matrix((x, -n.cross(x), -n)).transposed().to_quaternion()


def setup(day=1, lamps=LAMPS, crt=1, arcade=1, sky=None, shut=0):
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
        s = add('SUN', 'sun', (0, 0, 5), 12.5 * day, (1, .66, .36), angle=math.radians(1.1))
        s.rotation_mode = 'QUATERNION'; s.rotation_quaternion = SUN_DIR.to_track_quat('-Z', 'Y')
        # Portal, so sky light through the window converges quickly
        p = add('AREA', 'portal', (-2.62, .65, 1.59), 1, (1, 1, 1), shape='RECTANGLE', size=1.42, size_y=2.0)
        p.data.cycles.is_portal = True
        p.rotation_euler = (0, -math.pi / 2, 0)
        # Extra sky fill through the opening. A camera sees a brighter room than the
        # sky alone would give; this is the one lighting cheat in the bake.
        # It starts just inside the wall: any nearer the glass it would burn the edges of the window's own frame.
        # With the blind down (shut) it has to come from behind the slats
        q = add('AREA', 'skyFill', (-2.56 if shut else -2.485, .65, 1.60), 32 * day, (.74, .88, 1.0), shape='RECTANGLE', size=1.36, size_y=1.94)
        q.rotation_euler = (0, -math.pi / 2, 0)
    if 'desk' in lamps:
        # A spot from the shade of the arm lamp
        a = add('SPOT', 'deskLamp', getattr(lib, 'lampHead', Vector((-1.80, 1.76, 1.16))), 70, BULB, spot_size=math.radians(118), spot_blend=.55, shadow_soft_size=.025)
        a.rotation_euler = getattr(lib, 'lampAim', (0, 0, 0))
    if 'bed' in lamps:
        for x, y, z, r in lib.globes:
            add('POINT', 'globe', (x, y, z), 17, GLOBE, shadow_soft_size=r)
    if 'ceiling' in lamps:
        # Each spot is a tight beam inside a wide faint one, as the lens of a real one gives
        for at, d in lib.spots:
            d = Vector(d).normalized()
            for deg, watts in ((44, 110), (110, 44)):
                o = add('SPOT', 'spot', Vector(at) + d * .012, watts, SPOT, spot_size=math.radians(deg), spot_blend=1, shadow_soft_size=.018)
                o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('-Z', 'Y')
        add('AREA', 'picLight', PIC, 10, SPOT, shape='RECTANGLE', size=.27, size_y=.012).rotation_euler = (math.radians(28), 0, 0)
    if 'floor' in lamps:
        add('POINT', 'floorLamp', getattr(lib, 'floorLamp', Vector((-2.23, -1.78, 1.43))), 42, BULB, shadow_soft_size=.032)
    if 'strip' in lamps:
        for q in lib.strips:
            line('strip', *q, TAPE, LED)
    if 'halo' in lamps:
        for q in lib.halo:
            line('halo', *q, HALO, GLOW_LED)
    # What glows is seen and mirrored; the light itself comes from the lamps above, which it must not block
    for tag, k, w, c in (('globe', 'bed', 5, GLOBE), ('bulbPic', 'ceiling', 30, SPOT), ('spotGlow', 'ceiling', 30, SPOT), ('bulbFloor', 'floor', 30, BULB), ('ledStrip', 'strip', 12, LED), ('ledHalo', 'halo', 12, GLOW_LED)):
        swap(tag, emit('e' + tag, c, w * (k in lamps)))
    for o in bpy.data.objects:
        if o.get('live') in GLOW:
            o.visible_shadow = o.visible_diffuse = False
    swap('crt', emit('eCrt', (.10, .22, .95), 2.6 * crt))
    swap('led', emit('eLed', (.2, 1, .7), 3 * crt))
    swap('clock', emit('eClock', (.2, .75, .72), .5 * max(len(lamps) > 0, crt)))
    # The arcade is baked in white and coloured by the game while it runs
    swap('arcade', emit('eArcade', (1, 1, 1), 2.2 * arcade)); swap('marquee', emit('eMarquee', (1, 1, 1), 1.6 * arcade))
    for tag in ('timer', 'rec', 'ttled'):
        swap(tag, emit('eOff', (0, 0, 0), 0))
    for o in bpy.data.objects:
        if o.get('live') == 'glass':
            o.hide_render = True


PICTURES = ('art', 'logos', 'gallery')     # painted by the page, lit like everything else
GLOW = ('globe', 'bulbPic', 'spotGlow', 'bulbFloor', 'bulbBed', 'ledStrip', 'ledHalo')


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
    'deskWall': ((-1.42, -.35, 1.45), (-1.40, 2.1, 1.42), 50),
    'deskChair': ((.25, .15, 1.15), (-.70, 1.0, .45), 44),
    'deskShelf': ((-1.35, .75, 1.62), (-1.35, 2.1, 1.80), 52),
    'wall': ((.42, .405, 1.80), (2.5, .405, 1.80), 44),
    'wallA': ((1.62, 1.12, 1.72), (2.5, .78, 1.62), 44),
    'wallB': ((1.72, .10, 2.02), (2.5, .30, 1.96), 44),
    'wallC': ((1.60, -.75, 1.80), (2.5, -.34, 1.88), 46),
    'unit': ((1.42, .55, 1.42), (1.42, -2.1, 1.24), 52),
    'unitDoor': ((.95, -.85, 1.72), (.80, -2.0, 1.50), 50),
    'unitEnd': ((1.75, -.80, 1.66), (2.10, -2.0, 1.45), 56),
    'unitDeck': ((1.75, -1.15, 1.30), (2.05, -1.95, .88), 48),
    'unitCubes': ((.80, -1.25, 1.12), (.72, -1.95, .88), 42),
    'unitBase': ((1.9, -.75, 1.05), (1.85, -1.75, .45), 60),
    'loft': ((.02, -1.30, 1.42), (1.62, 1.40, .72), 54),
    'bedCorner': ((.42, -.62, .78), (1.22, .55, .30), 44),
    'readNook': ((-.35, -.35, 1.30), (-1.95, -1.25, .55), 54),
    'surfWindow': ((-.55, -.25, 1.55), (-2.6, 1.15, 1.50), 56),
    'surfFloor': ((1.6, -1.75, 1.60), (-.9, .55, .0), 54),
    'surfHalo': ((-.55, -.10, 1.55), (.95, 2.1, 1.85), 46),
    'surfBed': ((-1.35, -1.55, 1.62), (1.15, 1.15, 1.02), 52),
    'surfRail': ((.55, -.55, 1.45), (2.3, .75, 2.10), 60),
    'liveBed': ((-.98, -1.24, 1.38), (.92, 2.1, 1.38), 57),
    'liveBedIn': ((-.98, -1.24, 1.38), (1.68, 1.02, .50), 32),
    'hooksAll': ((-.35, -.75, 1.30), (-.60, -2.05, 1.22), 58),
    'football': ((.95, -.95, .62), (.735, -1.575, .09), 26),
    'throwNear': ((.55, -.62, 1.25), (1.45, .30, .52), 44),
    'duvetNear': ((.72, .55, 1.25), (1.80, 1.10, .60), 50),
    'shelfFloor': ((.10, -.62, .95), (-.40, -1.95, .35), 60),
}


WHITE = (.90, 1.02, 1.26)   # a camera set between the lamps and the evening sky: whites stay warm, orange does not turn red


def film(a, exposure=None):
    """The page's camera (src/post.js and the metering in src/engine.js), so previews can be judged as the page will show them."""
    import numpy as np
    lum = np.array([.2126, .7152, .0722])
    if exposure is None:
        exposure = np.clip((.26 / 2 ** np.log2(np.maximum(a @ lum, 1e-4)).mean()) ** .62, .62, 2.9)
    m1 = np.array([[.842479062253094, .0784335999999992, .0792237451477643], [.0423282422610123, .878468636469772, .0791661274605434], [.0423756549057051, .0784336, .879142973793104]])
    m2 = np.array([[1.19687900512017, -.0980208811401368, -.0990297440797205], [-.0528968517574562, 1.15190312990417, -.0989611768448433], [-.0529716355144438, -.0980434501171241, 1.15107367264116]])
    x = np.clip((np.log2(np.maximum(a * np.array(WHITE) * exposure @ m1.T, 1e-10)) + 12.47393) / 16.5, 0, 1)
    x = np.maximum(15.5 * x ** 6 - 40.14 * x ** 5 + 31.96 * x ** 4 - 6.868 * x ** 3 + .4298 * x ** 2 + .1191 * x - .00232, 0) ** 1.46
    m = (x @ lum)[..., None]
    o = np.clip((m + (x - m) * 1.27) @ m2.T, 0, 1); y = (o @ lum)[..., None]
    h = np.maximum(a * np.array(WHITE), 0); h = (h / np.maximum(h.max(-1, keepdims=True), 1e-9)) ** (1 / 2.2); h *= y / np.maximum((h @ lum)[..., None], 1e-6)
    h = y + (h - y) * np.clip((1 - y) / np.maximum(h.max(-1, keepdims=True) - y, 1e-6), 0, 1)
    return o + (h - o) * .38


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
