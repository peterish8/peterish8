"""The neighbourhood outside the window.

Every building is real geometry with a painted facade. The nearest row uses the CC0
Poly Haven apartment kit, assembled storey by storey on one structure, with its detail
baked down onto simple walls. Sunlight, sky light and haze are baked into one atlas,
because the city never changes and is only seen through one window.

python city.py OUTDIR [samples]   ->  city.npz (mesh) and city.npy (linear colour atlas)
"""
import sys, os, math, random, json, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sky as SKY

GROUND = -17.0
EYE = np.array([-1.6, .4, 1.6])
S = 2048
R = random.Random(21)
patches = []          # dict(o, u, v, n, px, paint)
glowing = []


def lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def patch(o, u, v, paint, q=1.0, cap=900):
    """Rectangle o + s*u + t*v, seen from the side u x v."""
    o, u, v = map(lambda a: np.array(a, float), (o, u, v))
    n = np.cross(u, v); n /= np.linalg.norm(n)
    c = o + u / 2 + v / 2
    to = EYE - c
    dist = np.linalg.norm(to)
    if n @ to < 0:
        return None
    face = max(.22, abs(n @ to) / dist)
    k = 620 / max(dist, 9) * q
    w = int(np.clip(np.linalg.norm(u) * k * (1 if face > .5 else .75), 4, cap)); h = int(np.clip(np.linalg.norm(v) * k * (1 if face > .5 else .75), 4, cap))
    patches.append(dict(o=o, u=u, v=v, n=n, w=w, h=h, paint=paint, dist=dist))
    return patches[-1]


def flat(col, dirt=.10):
    def f(w, h, W, H, seed):
        r = np.random.default_rng(seed)
        a = np.ones((h, w, 3)) * lin(col)
        n = np.asarray(Image.fromarray((r.random((max(2, h // 9 + 2), max(2, w // 9 + 2))) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)) / 255 - .5
        return a * (1 + dirt * 2 * n + r.normal(0, .02, (h, w)))[..., None], np.zeros((h, w, 3)), None
    return f


def facade(col, floor=3.1, bay=2.7, win=(.52, .52), style=0, trim='#d9cdb8', lit=.22, glassy=False, ground=False):
    """Paints albedo, emission and a glass mask at the patch's own resolution, 3x oversampled."""
    def f(w, h, W, H, seed):
        r = random.Random(seed)
        k = 3
        im = Image.new('RGB', (w * k, h * k), col); d = ImageDraw.Draw(im)
        em = Image.new('RGB', im.size, 0); e = ImageDraw.Draw(em)
        gl = Image.new('L', im.size, 0); g = ImageDraw.Draw(gl)
        sx, sy = w * k / W, h * k / H
        X = lambda x: x * sx
        Y = lambda y: h * k - y * sy
        box = lambda D, x0, y0, x1, y1, c: D.rectangle([X(x0), Y(y1), max(X(x1), X(x0) + 1), max(Y(y0), Y(y1) + 1)], fill=c)
        nf = max(1, int(H / floor)); nb = max(1, round(W / bay)); b = W / nb
        top = H - nf * floor
        dark = tuple(int(c * .70) for c in Image.new('RGB', (1, 1), col).getpixel((0, 0)))
        shade = tuple(int(c * .86) for c in Image.new('RGB', (1, 1), col).getpixel((0, 0)))
        warm = ['#ffc56e', '#ffb557', '#ffd596', '#fff0cf', '#f7a94e']
        pattern = [r.random() for _ in range(nb)]
        for j in range(nf):
            y = j * floor
            if style in (0, 2):
                box(d, 0, y - .10, W, y + .10, trim if style == 0 else shade)
            for i in range(nb):
                x = (i + .5) * b
                ww, wh = b * win[0], floor * win[1]
                if style == 1 and pattern[i] < .35:
                    ww *= 1.45
                if ground and j == 0:
                    sh = r.random() < .7
                    box(d, x - b * .43, .15, x + b * .43, 2.55, '#3a3f42' if sh else '#5b4a3c')
                    if sh and r.random() < .75:
                        box(e, x - b * .40, .3, x + b * .40, 2.2, r.choice(warm))
                    box(d, x - b * .46, 2.55, x + b * .46, 3.0, r.choice(['#a03c2c', '#2f6a6c', '#c58a34', '#39465a']))
                    continue
                y0 = y + (floor - wh) * .48
                if style != 3:
                    box(d, x - ww / 2 - .10, y0 - .10, x + ww / 2 + .10, y0 + wh + .10, trim)
                    box(d, x - ww / 2 - .18, y0 - .20, x + ww / 2 + .18, y0 - .08, trim)
                sky_ = r.uniform(.75, 1.15)
                box(d, x - ww / 2, y0, x + ww / 2, y0 + wh, '#20282e')
                box(g, x - ww / 2, y0, x + ww / 2, y0 + wh, int(200 * sky_))
                on = r.random() < lit
                if on:
                    c = r.choice(warm)
                    fr = r.uniform(.45, 1)
                    box(e, x - ww / 2, y0, x + ww / 2, y0 + wh * fr, c)
                    box(g, x - ww / 2, y0, x + ww / 2, y0 + wh, 40)
                    if r.random() < .5:
                        box(e, x - ww / 2, y0, x - ww / 2 + ww * .24, y0 + wh, '#a8692f')
                elif r.random() < .42:
                    c = r.choice(['#cbbfa8', '#a99b86', '#7f8f90', '#b98f6a'])
                    fr = r.uniform(.25, .9)
                    box(d, x - ww / 2, y0 + wh * (1 - fr), x + ww / 2, y0 + wh, c)
                    box(g, x - ww / 2, y0 + wh * (1 - fr), x + ww / 2, y0 + wh, 60)
                if style != 3:
                    for q in ((0,) if ww < 1.7 else (-.17, .17)):
                        box(d, x + ww * q - .035, y0, x + ww * q + .035, y0 + wh, trim)
                        box(e, x + ww * q - .035, y0, x + ww * q + .035, y0 + wh, 0); box(g, x + ww * q - .035, y0, x + ww * q + .035, y0 + wh, 0)
                    box(d, x - ww / 2, y0 + wh * .62, x + ww / 2, y0 + wh * .62 + .06, trim); box(g, x - ww / 2, y0 + wh * .62, x + ww / 2, y0 + wh * .62 + .06, 0); box(e, x - ww / 2, y0 + wh * .62, x + ww / 2, y0 + wh * .62 + .06, 0)
                if style != 3 and r.random() < .16:
                    box(d, x + ww * .1, y0 - .72, x + ww * .1 + .75, y0 - .22, '#cfcabf'); box(d, x + ww * .1 + .1, y0 - .62, x + ww * .1 + .5, y0 - .32, '#6b6a66')
            if style == 1:
                box(d, 0, y - .16, W, y + .05, trim); box(d, 0, y + .05, W, y + .95, shade)
                for i in range(int(W / .22)):
                    box(d, i * .22, y + .10, i * .22 + .05, y + .90, dark)
            if style == 3:
                box(d, 0, y - .28, W, y + .28, col); box(g, 0, y - .28, W, y + .28, 0); box(e, 0, y - .28, W, y + .28, 0)
        # Streaks and grime under ledges
        a = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255
        a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
        q = np.random.default_rng(seed)
        n1 = np.asarray(Image.fromarray((q.random((max(2, h // 40 + 2), max(2, w // 5 + 2))) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)) / 255 - .5
        n2 = np.asarray(Image.fromarray((q.random((max(2, h // 14 + 2), max(2, w // 14 + 2))) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)) / 255 - .5
        a = a * (1 + .30 * n1 + .22 * n2)[..., None]
        E_ = (np.asarray(em.resize((w, h), Image.LANCZOS)).astype(float) / 255) ** 2.2 * (2.3 if not glassy else 1.6)
        G = np.asarray(gl.resize((w, h), Image.LANCZOS)).astype(float) / 255
        return np.clip(a, .004, .9), E_, G
    return f


def cuboid(x0, x1, y0, y1, z0, z1, side, top=None, q=1.0, front=None):
    """Visible faces only: +x, whichever of +-y faces us, and the top."""
    patch((x1, y0, z0), (0, y1 - y0, 0), (0, 0, z1 - z0), front or side, q)
    patch((x1, y1, z0), (x0 - x1, 0, 0), (0, 0, z1 - z0), side, q * .8)
    patch((x0, y0, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), side, q * .8)
    patch((x0, y0, z1), (x1 - x0, 0, 0), (0, y1 - y0, 0), top or side, q * .8)


def cylinder(cx, cy, z0, z1, r, col, n=12, q=1):
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (cx + r * math.cos(a), cy + r * math.sin(a)); p1 = (cx + r * math.cos(b), cy + r * math.sin(b))
        patch((*p0, z0), (p1[0] - p0[0], p1[1] - p0[1], 0), (0, 0, z1 - z0), flat(col, .05), q * .4)
    s = r * 1.42
    patch((cx - s / 2, cy - s / 2, z1), (s, 0, 0), (0, s, 0), flat(col, .05), q * .4)


def roof(x0, x1, y0, y1, z, wallc, dist, rich=True):
    """Parapet, terrace and clutter."""
    p, t = .95, .22
    fl = flat(R.choice(['#9a8f80', '#8c8a84', '#a4806a', '#7f827e']), .22)
    patch((x0 + t, y0 + t, z), (x1 - x0 - 2 * t, 0, 0), (0, y1 - y0 - 2 * t, 0), fl)
    w = flat(wallc, .12)
    for a in ((x0, x0 + t, y0, y1), (x1 - t, x1, y0, y1), (x0, x1, y0, y0 + t), (x0, x1, y1 - t, y1)):
        cuboid(*a, z - .05, z + p, w, q=.7)
    if not rich:
        return
    w_, d_ = x1 - x0, y1 - y0
    # Stair head
    sx, sy = x0 + w_ * R.uniform(.12, .4), y0 + d_ * R.uniform(.15, .65)
    cuboid(sx, sx + 3.2, sy, sy + 3.6, z, z + 2.6, flat(wallc, .15)); cuboid(sx - .2, sx + 3.4, sy - .2, sy + 3.8, z + 2.6, z + 2.78, flat('#8b8378', .1))
    # Water tanks on stands
    for _ in range(R.randint(1, 3)):
        tx, ty = x0 + w_ * R.uniform(.2, .85), y0 + d_ * R.uniform(.12, .88)
        c = R.choice(['#1c1e20', '#1c1e20', '#d8d4c8', '#2a5d86'])
        for a, b in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)):
            cuboid(tx + a - .05, tx + a + .05, ty + b - .05, ty + b + .05, z, z + 1.3, flat('#5d5a55'), q=.4)
        cuboid(tx - .75, tx + .75, ty - .75, ty + .75, z + 1.3, z + 1.42, flat('#6b675f'), q=.5)
        cylinder(tx, ty, z + 1.42, z + 2.7, .66, c); cylinder(tx, ty, z + 2.7, z + 2.9, .40, c, 10)
    for _ in range(R.randint(2, 5)):
        ax, ay = x0 + w_ * R.uniform(.1, .9), y0 + d_ * R.uniform(.1, .9)
        cuboid(ax, ax + .55, ay, ay + 1.05, z, z + .85, flat('#c9c5ba', .1), q=.6)
    # Antenna mast
    ax, ay = sx + 1.6, sy + 1.8
    cuboid(ax - .03, ax + .03, ay - .03, ay + .03, z + 2.7, z + 5.6, flat('#4a4744'), q=.35)
    for k in range(4):
        cuboid(ax - .02, ax + .02, ay - .7 + k * .06, ay + .7 - k * .06, z + 4.5 + k * .3, z + 4.54 + k * .3, flat('#4a4744'), q=.35)
    if dist < 60:
        # Washing on a line
        lx = x1 - w_ * .25
        for k in range(R.randint(4, 7)):
            yy = y0 + d_ * .2 + k * .85
            if yy < y1 - 1:
                patch((lx, yy, z + .95), (.03, .62, 0), (.05, 0, .85), flat(R.choice(['#d9d2c2', '#c4583a', '#3f8a8c', '#e0b04c', '#8d9fb3']), .1))
        cuboid(lx - .02, lx + .02, y0 + d_ * .16, y0 + d_ * .2 + 6, z + 1.80, z + 1.83, flat('#2f2f2f'), q=.3)


WALLS = ['#c8a27c', '#b77a56', '#d8c3a0', '#a9705a', '#c9b9a2', '#9aa39c', '#d3a866', '#bf8a70', '#a8b0ac', '#e0d2b8', '#8f7565']
near = []


def layout():
    # Street
    patch((-21, -70, GROUND), (15.4, 0, 0), (0, 150, 0), flat('#4c4a48', .2), .5)
    patch((-21.0, -70, GROUND + .12), (2.6, 0, 0), (0, 150, 0), flat('#8d857b', .2), .5)
    patch((-420, -420, GROUND - .3), (400, 0, 0), (0, 840, 0), flat('#5c564e', .3), .5, 300)
    # Near row: five plots along the street, built from the kit
    y = -27.0
    for nb, fl, col in ((5, 4, '#c79a78'), (4, 3, '#d6c09c'), (6, 4, '#b4806a'), (4, 4, '#c9b99f'), (5, 3, '#bd927a')):
        w = nb * 3.0
        x1 = -21.0 - R.uniform(0, .8)
        near.append(dict(x1=x1, y0=y, bays=nb, floors=fl, col=col))
        z1 = GROUND + .75 + .5 + fl * 3.0 + .8
        x0 = x1 - R.uniform(10, 13)
        # Side and rear walls, plain render
        for p in (dict(o=(x1, y + w, GROUND), u=(x0 - x1, 0, 0)), dict(o=(x0, y, GROUND), u=(x1 - x0, 0, 0))):
            patch(p['o'], p['u'], (0, 0, z1 - GROUND), facade(col, 3.0, 4.2, (.30, .42), 0, lit=.25), .8)
        f = patch((x1, y, GROUND), (0, w, 0), (0, 0, z1 - GROUND), flat(col), 1.12, 760)
        if f:
            f['near'] = len(near) - 1
        roof(x0, x1, y, y + w, z1, col, 24)
        y += w + R.choice([0, 0, 2.6])
    # Blocks behind, rising away from the sun's path
    sun = math.atan2(SKY.TO_SUN[1], -SKY.TO_SUN[0])
    placed = []
    for ring, (d0, d1, n, lo, hi) in enumerate(((40, 72, 30, 9, 21), (76, 150, 58, 12, 36), (155, 330, 95, 14, 60), (340, 900, 130, 20, 105))):
        for _ in range(n * 6):
            if n == 0:
                break
            az = R.uniform(-1.22, 1.22); D = R.uniform(d0, d1)
            cx, cy = -D * math.cos(az), D * math.sin(az)
            w, dp = R.uniform(9, 19) * (1 + ring * .22), R.uniform(9, 16) * (1 + ring * .22)
            rad = max(w, dp) * .62
            if cx > -38 or any((cx - a) ** 2 + (cy - b) ** 2 < (rad + c) ** 2 * .86 for a, b, c in placed):
                continue
            hgt = R.uniform(lo, hi) * (1 if ring < 2 else R.choice([.6, .8, 1, 1.3]))
            z1 = GROUND + hgt
            # Keep the sun clear
            away = abs(az - sun)
            # Low enough that the sky shows from the back of the room, with a few towers to break the line
            tall_ = ring >= 2 and away > .22 and R.random() < .09
            lim = math.tan(math.radians(8.5 if tall_ else 3.6 if away < .30 else 4.2 + 3 * min(1, max(0, az)))) * D + 1.6
            z1 = min(z1, lim)
            if z1 < GROUND + 5:
                continue
            placed.append((cx, cy, rad)); n -= 1
            tower = ring >= 2 and hgt > 34
            col = R.choice(['#7d8f98', '#93a0a3', '#a79f95', '#6f7f8c']) if tower and R.random() < .75 else R.choice(WALLS)
            st = 3 if tower and R.random() < .7 else R.choice([0, 1, 0, 2])
            fa = facade(col, 3.1 if st != 3 else 3.5, R.uniform(2.3, 3.3) if st != 3 else 1.7, (.50, .50) if st != 3 else (.92, .86), st, lit=.24 if ring < 2 else .34, glassy=st == 3, ground=ring == 0)
            x0, x1, y0, y1 = cx - dp / 2, cx + dp / 2, cy - w / 2, cy + w / 2
            nf = max(1, int((z1 - GROUND) / 3.1)); z1 = GROUND + nf * 3.1 + .3
            cuboid(x0, x1, y0, y1, GROUND, z1, fa, flat('#8f867b', .2))
            if ring < 2:
                roof(x0, x1, y0, y1, z1, col, D, rich=ring == 0 or R.random() < .55)
                cuboid(x0 - .25, x1 + .25, y0 - .25, y1 + .25, z1 - .28, z1 - .02, flat('#cfc3ae', .1), q=.6)
            elif R.random() < .6:
                q = R.uniform(.2, .45)
                cuboid(cx - dp * q, cx + dp * q * .6, cy - w * q, cy + w * q * .8, z1, z1 + R.uniform(2.5, 6), flat(col, .1))
                if tower and R.random() < .5:
                    cuboid(cx - .25, cx + .25, cy - .25, cy + .25, z1 + 3, z1 + R.uniform(9, 17), flat('#5d5d60'), q=.6)
    # Street lamps and poles with wires are thin boxes near us
    for yy in (-24, -10, 4, 18, 32):
        cuboid(-18.6, -18.48, yy - .06, yy + .06, GROUND, GROUND + 7.2, flat('#3c3d3f'), q=.6)
        cuboid(-18.6, -16.9, yy - .05, yy + .05, GROUND + 7.1, GROUND + 7.2, flat('#3c3d3f'), q=.6)


def pack():
    """Shelf packing; shrinks everything together until it fits."""
    scale = 1.0
    while True:
        x = y = sh = 0
        ok = True
        for p in sorted(patches, key=lambda p: -p['h']):
            w, h = max(4, int(p['w'] * scale)), max(4, int(p['h'] * scale))
            if x + w + 2 > S:
                x, y, sh = 0, y + sh, 0
            if y + h + 2 > S:
                ok = False
                break
            p['x'], p['y'], p['W'], p['H'] = x + 1, y + 1, w, h
            x += w + 2; sh = max(sh, h + 2)
        if ok:
            return scale
        scale *= .97


def paint_atlas():
    A, E, G = np.zeros((S, S, 3)), np.zeros((S, S, 3)), np.zeros((S, S))
    for i, p in enumerate(patches):
        a, e, g = p['paint'](p['W'], p['H'], np.linalg.norm(p['u']), np.linalg.norm(p['v']), i * 7 + 3)
        for D, v in ((A, a), (E, e)):
            v = np.pad(v, ((1, 1), (1, 1), (0, 0)), 'edge')
            D[p['y'] - 1:p['y'] + p['H'] + 1, p['x'] - 1:p['x'] + p['W'] + 1] = v
        if g is not None:
            G[p['y'] - 1:p['y'] + p['H'] + 1, p['x'] - 1:p['x'] + p['W'] + 1] = np.pad(g, 1, 'edge')
    return A, E, G


def world_map():
    """Position and normal of every texel, for reflections and haze."""
    P, N = np.zeros((S, S, 3)), np.zeros((S, S, 3)); M = np.zeros((S, S), bool)
    for p in patches:
        yy, xx = np.mgrid[-1:p['H'] + 1, -1:p['W'] + 1]
        s, t = (xx + .5) / p['W'], 1 - (yy + .5) / p['H']
        ys, xs = slice(p['y'] - 1, p['y'] + p['H'] + 1), slice(p['x'] - 1, p['x'] + p['W'] + 1)
        P[ys, xs] = p['o'] + s[..., None] * p['u'] + t[..., None] * p['v']
        N[ys, xs] = p['n']; M[ys, xs] = True
    return P, N, M


def main(out, spp):
    import bpy, bmesh
    from mathutils import Vector, Matrix
    import light
    t0 = time.time()
    layout()
    sc_ = pack()
    print(len(patches), 'patches, scale', round(sc_, 3))
    A, E, G = paint_atlas()
    P, N, M = world_map()
    print('painted', round(time.time() - t0, 1))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    def img(name, a):
        im = bpy.data.images.new(name, S, S, float_buffer=True, alpha=False); im.colorspace_settings.name = 'Non-Color'
        b = np.ones((S, S, 4), np.float32); b[..., :3] = a[::-1]; im.pixels.foreach_set(b.ravel()); im.update()
        return im
    iA = img('A', A)
    me = bpy.data.meshes.new('city')
    V, F, UV = [], [], []
    for p in patches:
        i = len(V)
        V += [p['o'], p['o'] + p['u'], p['o'] + p['u'] + p['v'], p['o'] + p['v']]
        F.append((i, i + 1, i + 2, i + 3))
        u0, u1 = p['x'] / S, (p['x'] + p['W']) / S; v0, v1 = 1 - (p['y'] + p['H']) / S, 1 - p['y'] / S
        UV += [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    me.from_pydata([tuple(v) for v in V], [], F)
    l = me.uv_layers.new(name='uv')
    l.data.foreach_set('uv', np.array(UV, np.float32).ravel())
    ob = bpy.data.objects.new('city', me); bpy.context.scene.collection.objects.link(ob)
    target = bpy.data.images.new('bake', S, S, float_buffer=True, alpha=False); target.colorspace_settings.name = 'Non-Color'
    m = bpy.data.materials.new('m'); m.use_nodes = True; me.materials.append(m)
    n, L = m.node_tree.nodes, m.node_tree.links
    ti = n.new('ShaderNodeTexImage'); ti.image = iA; L.new(ti.outputs[0], n['Principled BSDF'].inputs['Base Color'])
    n['Principled BSDF'].inputs['Roughness'].default_value = 1; n['Principled BSDF'].inputs['Specular IOR Level'].default_value = .1
    tb = n.new('ShaderNodeTexImage'); tb.image = target; n.active = tb
    lib = __import__('lib'); lib.lamp2 = Vector((0, 0, 0))
    light.setup(1, 0, 0, sky=out + '/sky.hdr')
    for o in [o for o in bpy.data.objects if o.name == 'portal']:
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = spp; sc.cycles.max_bounces = 3; sc.render.bake.margin = 2
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT', 'COLOR'})
    print('baked walls', round(time.time() - t0, 1))
    buf = np.empty(S * S * 4, np.float32); target.pixels.foreach_get(buf)
    B = buf.reshape(S, S, 4)[::-1, :, :3].astype(float).copy()

    # Nearest row: the kit, one bay and storey at a time
    import shutil, tempfile
    tmp = tempfile.mkdtemp(); shutil.copy(HERE + '/../../source/modular_urban_apartments_facade.json', tmp + '/kit.gltf')
    bpy.ops.import_scene.gltf(filepath=tmp + '/kit.gltf')
    kit = {o.name: o for o in bpy.data.objects if o.type == 'MESH' and o is not ob}
    for o in kit.values():
        o.hide_render = True
    mats = {}
    def put(name, y, z, x, tint):
        o = kit[name]
        c = bpy.data.objects.new('n', o.data.copy()); sc.collection.objects.link(c)
        # Kit faces -y; ours faces +x
        c.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
        for i, mt in enumerate(c.data.materials):
            if 'plaster' in mt.name or 'trim' in mt.name:
                key = (mt.name, tint if 'plaster' in mt.name else '')
                if key not in mats:
                    q = mt.copy(); mats[key] = q
                    p = q.node_tree.nodes['Principled BSDF']; ln = p.inputs['Base Color'].links[0]; src = ln.from_socket
                    mx = q.node_tree.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
                    base = lin('#b27a5d')
                    k = lin(tint) / base if 'plaster' in mt.name else np.array([3.4, 3.0, 2.5])
                    mx.inputs[7].default_value = (*k, 1)
                    q.node_tree.links.new(src, mx.inputs[6]); q.node_tree.links.new(mx.outputs[2], p.inputs['Base Color'])
                c.data.materials[i] = mats[key]
            if 'glass' in mt.name:
                key = 'glass' + str(R.random() < .3)
                if key not in mats:
                    q = bpy.data.materials.new(key); q.use_nodes = True; p = q.node_tree.nodes['Principled BSDF']
                    p.inputs['Base Color'].default_value = (.02, .025, .03, 1); p.inputs['Roughness'].default_value = .06
                    if key.endswith('True'):
                        p.inputs['Emission Color'].default_value = (1, .55, .2, 1); p.inputs['Emission Strength'].default_value = 1.5
                    mats[key] = q
                c.data.materials[i] = mats[key]
    ob.hide_render = False
    KW = [('window_centered_large_01', 'wall_window_centered_large_01'), ('window_centered_double_01', 'wall_window_centered_double_01'), ('window_centered_small_01', 'wall_window_centered_small_01'), ('window_centered_large_02', 'wall_window_centered_large_02'), ('window_centered_small_02', 'wall_window_centered_small_02')]
    for bd in near:
        x = bd['x1'] + .30
        col = [R.randrange(5) for _ in range(bd['bays'])]
        door = R.randrange(bd['bays'])
        for b in range(bd['bays']):
            y = bd['y0'] + b * 3.0
            z = GROUND
            put('base_standard_01', y, z, x, bd['col']); z += .75
            dd = b == door
            put('dado_door_centered_large_01' if dd else 'dado_standard_standard_01', y, z, x, bd['col']); z += .5
            for f_ in range(bd['floors']):
                if f_ == 0 and dd:
                    put('door_centered_large_01', y, z, x, bd['col']); put('wall_door_centered_large_01', y, z, x, bd['col'])
                else:
                    w, wl = KW[(col[b] if f_ < 2 else (col[b] + 3) % 5) % 5]
                    put(w, y, z, x, bd['col']); put(wl, y, z, x, bd['col'])
                z += 3.0
            put('cornice_standard_standard_01', y, z, x, bd['col']); put('crown_standard_standard_01', y, z + .2, x, bd['col'])
    # Photograph each kit facade square-on and lay it into its patch
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    sc.cycles.samples = max(32, spp // 2); sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'Raw'
    sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '32'
    for p in patches:
        if 'near' not in p:
            continue
        w, h = np.linalg.norm(p['u']), np.linalg.norm(p['v'])
        c = p['o'] + p['u'] / 2 + p['v'] / 2
        cam.location = (c[0] + 6, c[1], c[2]); cam.data.ortho_scale = max(w, h); cam.data.clip_end = 12
        sc.render.resolution_x, sc.render.resolution_y = p['W'], p['H']
        # Non-square texels
        ax, ay = p['W'] / w, p['H'] / h
        sc.render.pixel_aspect_x, sc.render.pixel_aspect_y = (1, max(1, ax / ay)) if ax > ay else (max(1, ay / ax), 1)
        cam.data.sensor_fit = 'HORIZONTAL'; cam.data.ortho_scale = w * 1.0
        path = f'{out}/near.exr'; sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(path); W_, H_ = im.size; q = np.empty(W_ * H_ * im.channels, np.float32); im.pixels.foreach_get(q)
        q = q.reshape(H_, W_, im.channels)[::-1, :, :3]; bpy.data.images.remove(im)
        B[p['y'] - 1:p['y'] + p['H'] + 1, p['x'] - 1:p['x'] + p['W'] + 1] = np.pad(q, ((1, 1), (1, 1), (0, 0)), 'edge')
        E[p['y'] - 1:p['y'] + p['H'] + 1, p['x'] - 1:p['x'] + p['W'] + 1] = 0
        G[p['y'] - 1:p['y'] + p['H'] + 1, p['x'] - 1:p['x'] + p['W'] + 1] = 0
    print('kit facades', round(time.time() - t0, 1))
    # Glass mirrors the sky behind us; haze swallows distance
    V_ = P - EYE; D = np.linalg.norm(V_, axis=-1); V_ = V_ / np.maximum(D, 1e-6)[..., None]
    Rv = V_ - 2 * (V_ * N).sum(-1)[..., None] * N
    up = Rv.copy(); up[..., 2] = np.abs(up[..., 2]) + .03; up /= np.maximum(np.linalg.norm(up, axis=-1), 1e-6)[..., None]
    fres = .10 + .75 * (1 - np.abs((V_ * N).sum(-1))) ** 3
    C = B * (1 - .8 * G[..., None]) + SKY.clear(up) * (G * fres)[..., None] + E * .85
    ext = 1 - np.exp(-np.maximum(D - 15, 0) / 270)
    low = np.exp(-np.maximum(P[..., 2] - GROUND, 0) / 26)
    ext = np.clip(ext * (.80 + .38 * low), 0, .985)
    C = C * (1 - ext)[..., None] + SKY.haze(V_) * ext[..., None]
    C[~M] = 0
    np.save(out + '/city.npy', C.astype(np.float32))
    np.savez(out + '/city.npz', v=np.array(V, np.float32), uv=np.array(UV, np.float32))
    Image.fromarray((SKY.tonemap(C, .7) * 255).astype('uint8')).save(out + '/city.png')
    print('done', round(time.time() - t0, 1), 's', len(F) * 2, 'triangles')


def attach(out):
    """Add the finished city to a Blender scene as an emissive mesh."""
    import bpy
    z = np.load(out + '/city.npz'); C = np.load(out + '/city.npy')
    n = len(z['v'])
    me = bpy.data.meshes.new('cityMesh'); me.from_pydata([tuple(map(float, v)) for v in z['v']], [], [(i, i + 1, i + 2, i + 3) for i in range(0, n, 4)])
    l = me.uv_layers.new(name='uv'); l.data.foreach_set('uv', z['uv'].ravel())
    ob = bpy.data.objects.new('cityMesh', me); ob['bake'] = 'X'; bpy.context.scene.collection.objects.link(ob)
    im = bpy.data.images.new('cityTex', C.shape[1], C.shape[0], float_buffer=True, alpha=False); im.colorspace_settings.name = 'Non-Color'
    b = np.ones((*C.shape[:2], 4), np.float32); b[..., :3] = C[::-1]; im.pixels.foreach_set(b.ravel()); im.update()
    m = bpy.data.materials.new('cityMat'); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    t = N.new('ShaderNodeTexImage'); t.image = im; e = N.new('ShaderNodeEmission'); o = N.new('ShaderNodeOutputMaterial')
    L.new(t.outputs[0], e.inputs[0]); L.new(e.outputs[0], o.inputs[0]); me.materials.append(m)
    # Its light is already baked, so the sun must pass through it
    ob.visible_shadow = False
    return ob


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 48)
