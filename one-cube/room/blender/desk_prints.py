"""Printed matter for the desk corner: keycap legends, small labels, and the wear in the desk top.

All artwork is original and drawn here. Writes printsDesk.png/.webp plus printsDesk.json (name -> u0, v0, u1, v1, v up).
Run: python desk_prints.py OUTDIR
"""
import sys, json, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

out, S = sys.argv[1], 1024
F = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
ft = lambda n, s: ImageFont.truetype(F % n, s)
sheet, rects, R = Image.new('RGB', (S, S), '#ece3d0'), {}, random.Random(8)
INK = '#2b2a27'


def put(name, im, x, y, e=.75):
    sheet.paste(im, (x, y)); w, h = im.size
    rects[name] = [(x + e) / S, 1 - (y + h - e) / S, (x + w - e) / S, 1 - (y + e) / S]


def new(w, h, c):
    im = Image.new('RGB', (w * 4, h * 4), c); return im, ImageDraw.Draw(im)


def done(im):
    return im.resize((im.width // 4, im.height // 4), Image.LANCZOS)


# ---------- Keycaps: 64 pixels to 13.5 mm. Light keys first, then the grey ones, so colours never bleed
LIGHT = [('`', '~')] + list(zip('1234567890-=', '!@#$%^&*()_+')) + [c for c in 'QWERTYUIOPASDFGHJKLZXCVBNM'] + [('[', '{'), (']', '}'), ('\\', '|'), (';', ':'), ("'", '"'), (',', '<'), ('.', '>'), ('/', '?')] + \
    [('7', 'Home'), ('8', '↑'), ('9', 'PgUp'), ('4', '←'), 'N5', ('6', '→'), ('1', 'End'), ('2', '↓'), ('3', 'PgDn'), ('0', 'Ins'), ('.', 'Del'), 'space', 'home:F', 'home:J']
DARK = ['Esc'] + [f'F{i}' for i in range(1, 13)] + ['Back\nSpace', 'Tab', 'Caps\nLock', 'Enter', 'Shift', 'Ctrl', 'Alt', 'Num\nLock', 'K/', 'K*', 'K-', 'K+', 'KEnter', 'Fn', 'blank']
g = np.random.default_rng(5)


def cap(key, dark):
    im, d = new(64, 64, '#958d7f' if dark else '#ece3d0')
    ink = '#1f1e1c' if dark else INK
    name = key if isinstance(key, str) else 'k' + key[0] + key[1]
    k = key
    if isinstance(k, tuple):
        a, b = k
        if len(b) > 1 or b in '↑←→↓':
            d.text((26, 20), a, font=ft('Medium', 92), fill=ink); d.text((28, 160), b, font=ft('Medium', 62 if len(b) > 1 else 84), fill=ink)
        else:
            d.text((30, 14), b, font=ft('Medium', 86), fill=ink); d.text((30, 122), a, font=ft('Medium', 92), fill=ink)
    elif k in ('space', 'blank'):
        pass
    elif k.startswith('home:'):
        d.text((30, 14), k[5:], font=ft('Medium', 112), fill=ink)
    elif k == 'N5':
        d.text((26, 20), '5', font=ft('Medium', 92), fill=ink)
    elif k.startswith('K') and len(k) > 1:
        d.text((26, 10), {'KEnter': 'Enter'}.get(k, k[1:]), font=ft('Medium', 56 if k == 'KEnter' else 110), fill=ink)
    elif len(k) == 1:
        d.text((30, 14), k, font=ft('Medium', 112), fill=ink)
    else:
        d.multiline_text((24, 28), k, font=ft('Medium', 62 if len(k) < 4 else 54), fill=ink, spacing=6)
    a = np.asarray(im.resize((128, 128), Image.LANCZOS)).astype(float)
    bg = np.array(Image.new('RGB', (1, 1), '#958d7f' if dark else '#ece3d0'))[0, 0].astype(float)
    # Fingers rub the print away and leave the edges grubby
    n = np.asarray(Image.fromarray((g.random((128, 128)) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(2.2))).astype(float); n = (n - n.mean()) / n.std()
    worn = {'E': .55, 'A': .6, 'S': .5, 'N': .5, 'R': .35, 'home:F': .3, 'home:J': .3, 'Ctrl': .4, 'Shift': .3, 'O': .3, 'T': .3}.get(k if isinstance(k, str) else '', .12)
    keep = np.clip(1.2 - worn + n * .35, 1 - worn * 1.25, 1)[..., None]
    a = bg + (a - bg) * keep
    y, x = np.mgrid[0:128, 0:128] / 127 * 2 - 1
    e = np.clip(np.maximum(abs(x), abs(y)) - .72, 0, 1) / .28
    a *= (1 - .10 * e ** 1.5 + .012 * n)[..., None]
    a[..., 2] *= 1 - .05 * e
    return name, Image.fromarray(np.clip(a, 0, 255).astype('uint8')).resize((64, 64), Image.LANCZOS)


i = 0
for keys, dark in ((LIGHT, False), (DARK, True)):
    for k in keys:
        n, im = cap(k, dark); put(n, im, i % 16 * 64, i // 16 * 64, 1.5); i += 1
assert i <= 96, i

# ---------- Small print
def hand(d, x, y, t, s, c='#26364f', f='SemiBoldItalic'):
    d.multiline_text((x, y), t, font=ft(f, s), fill=c, spacing=8)

im, d = new(96, 68, '#f5efdf')
d.rectangle([0, 0, 384, 40], fill='#c8552f')
for y in (110, 160, 210): d.line([(20, y), (364, y)], fill='#c9bfa8', width=3)
hand(d, 28, 56, 'algorithms', 46); hand(d, 28, 112, 'copy 2 of 3', 38)
put('disk0', done(im), 0, 390)
im, d = new(96, 68, '#f5efdf')
d.rectangle([0, 0, 384, 40], fill='#2f3b45')
for y in (110, 160, 210): d.line([(20, y), (364, y)], fill='#c9bfa8', width=3)
hand(d, 28, 56, 'fonts + icons', 44); hand(d, 28, 112, 'keep!!', 44, '#b5402a')
put('disk1', done(im), 100, 390)
# Badge on the case: brushed plate
im, d = new(120, 30, '#b9b4a8')
for y in range(0, 120, 3): d.line([(0, y), (480, y)], fill=R.choice(['#bdb8ac', '#b2ada1', '#c4bfb3', '#a9a498']), width=3)
d.rectangle([0, 0, 118, 120], fill='#8d2f20')
for a in range(3):
    for b in range(3): d.rounded_rectangle([20 + a * 28, 18 + b * 28, 42 + a * 28, 40 + b * 28], 4, fill=['#f0c05a', '#f3ead8', '#2f8287'][(a + 2 * b) % 3])
d.text((140, 60), 'series 54', font=ft('BoldItalic', 66), fill='#232322', anchor='lm')
put('badge', done(im), 200, 390)
# Lights on the keyboard, marks under the dials
im, d = new(120, 20, '#d9cdb4')
for k, t in enumerate(('Num', 'Caps', 'Scroll')): d.text((80 + k * 160, 42), t, font=ft('Medium', 40), fill='#3a372f', anchor='mm')
put('locks', done(im), 200, 424)
for k in range(3):
    im, d = new(20, 20, '#ece3d0'); c = '#4a463d'
    if k == 0:
        d.ellipse([28, 28, 52, 52], outline=c, width=6)
        for a in range(8): d.line([(40 + 20 * math.cos(a * .785), 40 + 20 * math.sin(a * .785)), (40 + 31 * math.cos(a * .785), 40 + 31 * math.sin(a * .785))], fill=c, width=6)
    elif k == 1: d.ellipse([14, 14, 66, 66], outline=c, width=6); d.pieslice([14, 14, 66, 66], 90, 270, fill=c)
    else: d.line([(40, 12), (40, 68)], fill=c, width=6); d.polygon([(24, 28), (56, 28), (40, 8)], fill=c); d.polygon([(24, 52), (56, 52), (40, 72)], fill=c)
    put(f'dial{k}', done(im), 324 + k * 24, 390)
# Bottle: a wrap-round band
im, d = new(256, 72, '#d2561e')
for x in range(-64, 1024, 96): d.polygon([(x, 288), (x + 130, 0), (x + 162, 0), (x + 32, 288)], fill='#e9dfcf')
d.rounded_rectangle([318, 60, 706, 228], 18, fill='#d2561e')
d.text((512, 146), 'refill', font=ft('BlackItalic', 118), fill='#e9dfcf', anchor='mm')
put('bottle', done(im), 400, 390)
# Cube lubricant: a tiny bottle's label
im, d = new(96, 60, '#f3ead8')
d.rectangle([0, 0, 384, 74], fill='#176aed'); d.text((192, 38), 'GLIDE', font=ft('BlackItalic', 60), fill='#ffffff', anchor='mm')
d.text((192, 126), 'cube lubricant', font=ft('SemiBold', 42), fill=INK, anchor='mm'); d.text((192, 186), '10 ml', font=ft('Medium', 40), fill=INK, anchor='mm')
put('lube', done(im), 660, 390)
# Sticky pad, top sheet
im, d = new(96, 96, '#f3cf55')
hand(d, 36, 40, 'fix cube\ntimer\nbuy lube\nwater plant', 56, '#33383a'); d.line([(30, 214), (300, 206)], fill='#b5402a', width=9)
put('pad', done(im), 760, 390)
# Ruler, eraser sleeve, envelope
im, d = new(300, 28, '#e5c98f')
for k in range(151):
    x = 8 + k * 7.9; d.line([(x, 0), (x, 52 if k % 10 == 0 else 40 if k % 5 == 0 else 26)], fill='#2a2520', width=2)
    if k % 10 == 0 and k: d.text((x, 80), str(k // 10), font=ft('Medium', 34), fill='#2a2520', anchor='mm')
put('ruler', done(im), 0, 470)
im, d = new(60, 28, '#2c5aa0'); d.rectangle([0, 38, 240, 74], fill='#f3ead8'); d.text((120, 56), 'SOFT', font=ft('Black', 34), fill='#2c5aa0', anchor='mm'); put('eraser', done(im), 310, 470)
im, d = new(150, 100, '#efe6d2'); d.rectangle([0, 0, 600, 24], fill='#d2561e')
for k in range(4): d.line([(210, 170 + k * 44), (210 + [260, 300, 220, 150][k], 170 + k * 44)], fill='#3a4660', width=7)
d.rectangle([500, 50, 570, 136], fill='#2f5d7c'); d.ellipse([516, 68, 554, 106], fill='#f0c05a'); d.arc([430, 40, 540, 150], 0, 360, fill='#5b5b66', width=4)
put('envelope', done(im), 0, 504)
put('blankLight', Image.new('RGB', (20, 20), '#ece3d0'), 990, 392); put('white3', Image.new('RGB', (20, 20), '#ffffff'), 990, 420); put('dark3', Image.new('RGB', (20, 20), '#17191a'), 990, 448)
# Mouse mat: contour lines round two hills
im, d = new(236, 100, '#262524')
a_ = np.mgrid[0:100, 0:236].astype(float); hill = 1.3 * np.exp(-(((a_[1] - 170) / 62) ** 2 + ((a_[0] - 34) / 44) ** 2)) + .9 * np.exp(-(((a_[1] - 48) / 50) ** 2 + ((a_[0] - 76) / 36) ** 2))
big = np.asarray(Image.fromarray((hill * 100).astype('float32')).resize((944, 400), Image.BICUBIC)); q = big / 8.2; line = np.abs(q - np.round(q)); g_ = np.hypot(*np.gradient(q)) + 1e-4
on = np.clip(1.9 - line / g_, 0, 1); lead = np.round(q) % 5 == 3
c_ = np.where(lead[..., None], np.array([210, 86, 30.]), np.array([92, 88, 84.])); base = np.array([38, 37, 36.])
im = Image.fromarray((base + (c_ - base) * on[..., None]).astype('uint8'))
put('mat', done(im), 160, 504)

# ---------- Pinned to the boards: notes, instant photos, two cards and a plan. Every picture is made up here
def note(k, t, c, x, ink='#2a2624', s=58, y=504):
    im, d = new(64, 64, c); d.multiline_text((128, 136), t, font=ft('SemiBoldItalic', s), fill=ink, anchor='mm', align='center', spacing=10); put(k, done(im), x, y)
note('pin0', "R U R'\nU'", '#e9dfcf', 400, s=74); note('pin1', 'ship it,\nthen\nfix it', '#e2a24c', 468); note('pin2', 'less,\nbut\nbetter', '#d9622c', 536, '#fbf1e2'); note('pin3', 'call\nhome', '#e9dfcf', 604, s=72)
note('pin4', 'ask\nwhy\ntwice', '#cdbfa6', 872, y=612)
def photo(k, fn, x, y):
    im, d = new(76, 92, '#f1ebdf'); q = Image.new('RGB', (264, 264)); fn(q, ImageDraw.Draw(q)); im.paste(q, (20, 20)); put(k, done(im), x, y)
def sky(d, a, b):
    a, b = [np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) for h in (a, b)]
    for y in range(264): d.line([(0, y), (264, y)], fill=tuple(int(v) for v in a + (b - a) * y / 264))
def night(q, d):
    sky(d, '#141a28', '#c4602c'); r = random.Random(2); x = 0
    while x < 264:
        w, h = r.randint(26, 52), r.randint(60, 150); d.rectangle([x, 264 - h, x + w, 264], fill='#14100f')
        for a in range(x + 6, x + w - 6, 11):
            for b in range(264 - h + 8, 258, 13):
                if r.random() < .42: d.rectangle([a, b, a + 5, b + 6], fill=r.choice(['#f3b45c', '#e58d3c', '#f8dba0']))
        x += w + r.randint(0, 3)
def road(q, d):
    sky(d, '#e9a35a', '#f2d2a0'); d.ellipse([150, 60, 204, 114], fill='#fff1cf'); d.polygon([(0, 150), (70, 96), (130, 142), (200, 104), (264, 150), (264, 264), (0, 264)], fill='#6b4a3a')
    d.polygon([(0, 172), (264, 160), (264, 264), (0, 264)], fill='#39302b'); d.polygon([(122, 166), (134, 166), (214, 264), (60, 264)], fill='#5e5650')
    for i in range(4): d.polygon([(127, 176 + i * 22 + i * i * 2), (130, 176 + i * 22 + i * i * 2), (132 + i, 186 + i * 24 + i * i * 2), (125 - i, 186 + i * 24 + i * i * 2)], fill='#f3e4c4')
def sea(q, d):
    sky(d, '#2f5d7c', '#e6c79a'); d.rectangle([0, 140, 264, 264], fill='#24465c'); r = random.Random(5)
    for i in range(60): y = r.randint(144, 260); x = r.gauss(150, 20 + (y - 140) * .5); d.line([(x, y), (x + r.randint(8, 34), y)], fill=r.choice(['#e9c794', '#4f7a92', '#f4e3bf']), width=2)
    d.ellipse([134, 104, 170, 140], fill='#ffe9bd'); d.polygon([(40, 146), (92, 146), (82, 160), (50, 160)], fill='#171616'); d.polygon([(66, 144), (66, 78), (100, 138)], fill='#e9dfcf')
photo('snap0', night, 676, 504); photo('snap1', road, 756, 504); photo('snap2', sea, 836, 504)
# Two cards: a turned square on orange, and a cube net
im, d = new(76, 100, '#d2561e')
for i in range(9):
    s, a = 128 - i * 14, .20 * i; d.polygon([(152 + s * math.cos(a + j * math.pi / 2 + .785), 166 + s * math.sin(a + j * math.pi / 2 + .785)) for j in range(4)], fill=['#e9dfcf', '#2b2a2b', '#d2561e'][i % 3])
d.text((152, 352), 'KEEP TURNING', font=ft('Black', 33), fill='#e9dfcf', anchor='mm'); put('card0', done(im), 916, 504)
im, d = new(112, 84, '#efe7d8')
for fx, fy_, c in ((1, 0, '#e9dfcf'), (0, 1, '#d2561e'), (1, 1, '#2f5d7c'), (2, 1, '#8a3a1c'), (3, 1, '#3f6b4a'), (1, 2, '#e2a24c')):
    for i in range(3):
        for j in range(3): x, y = 30 + fx * 98 + i * 31, 22 + fy_ * 98 + j * 31; d.rounded_rectangle([x, y, x + 27, y + 27], 5, fill=c, outline='#2b2a2b', width=2)
d.text((330, 60), 'net', font=ft('SemiBoldItalic', 40), fill='#5b524a', anchor='mm'); put('card1', done(im), 636, 612)
im, d = new(112, 84, '#e8dfce')            # plan of a small shelf, in pencil
for a, b in (((60, 60), (390, 60)), ((60, 60), (60, 270)), ((390, 60), (390, 270)), ((60, 270), (390, 270)), ((60, 130), (390, 130)), ((60, 200), (390, 200)), ((230, 130), (230, 200)), ((60, 34), (390, 34))): d.line([a, b], fill='#4c4743', width=5)
for x in (60, 390): d.line([(x, 24), (x, 46)], fill='#b5532a', width=5)
d.text((225, 34), ' 1820 ', font=ft('Medium', 34), fill='#b5532a', anchor='mm'); d.text((150, 304), 'amber, 2700 K', font=ft('SemiBoldItalic', 38), fill='#4c4743', anchor='mm'); put('plan', done(im), 756, 612)
# End of the desk slab: staves glued up, each with its own rings
W_, H_ = 600, 48; y, x = np.mgrid[0:H_ * 2, 0:W_ * 2]; px_ = W_ * 2 / .72; q = np.zeros((H_ * 2, W_ * 2, 3)); k = np.random.default_rng(12); x0_ = 0
while x0_ < W_ * 2:
    w_ = int(k.uniform(.075, .115) * px_); m_ = (x >= x0_) & (x < x0_ + w_); cx_, cy_ = x0_ + w_ * k.uniform(-.2, 1.2), k.choice([-1, 1]) * k.uniform(30, 190); rr = np.hypot(x - cx_, y - cy_ + H_)
    ph = (rr / k.uniform(6.5, 9.5)) % 1; t_ = .80 + k.normal(0, .035) - .22 * ph ** 2.2 - .05 * (np.sin(np.arctan2(y - cy_ + H_, x - cx_) * 260) > .82); s_ = np.minimum(x - x0_, x0_ + w_ - x)
    t_ = t_ * (1 - .45 * np.exp(-s_ / 1.3)); q[m_] = (t_[..., None] * np.array([176, 124, 76.]))[m_]; x0_ += w_
q *= (1 + .05 * k.standard_normal(q.shape[:2]))[..., None]
put('endgrain', Image.fromarray(np.clip(q, 0, 255).astype('uint8')).resize((W_, H_), Image.LANCZOS), 0, 616)
# Book spines, twelve cloth colours. They lie on their side here
SP = [('#b4491c', '#f0dfc0', 'Light', 0), ('#c9b79a', '#2b2a2b', 'Interfaces', 1), ('#2c4f68', '#e9dfcf', 'Cities', 1), ('#6d665d', '#efe6d6', 'Type & Grid', 0), ('#4b2f22', '#e0a860', 'Algorithms', 1), ('#d9782e', '#2b2a2b', 'Motion', 1),
      ('#e6dcc9', '#2b2a2b', 'Objects', 0), ('#2b2a2b', '#d2561e', 'Systems', 1), ('#5d6248', '#efe6d6', 'Botany', 1), ('#8c3216', '#f0dfc0', 'Colour', 0), ('#3a3837', '#c9b79a', 'Signals', 1), ('#a98a5e', '#2b2a2b', 'Craft', 1)]
for i, (c, ink, t, bold) in enumerate(SP):
    im, d = new(216, 24, c)
    for x in (26, 40, 822, 836): d.line([(x, 0), (x, 96)], fill=ink, width=5 if x in (26, 836) else 2)
    d.text((90 if i % 3 else 432, 48), t, font=ft('Bold' if bold else 'SemiBoldItalic', 60), fill=ink, anchor='lm' if i % 3 else 'mm')
    if i % 3: d.text((790, 48), '354'[i % 3] * (i % 2 + 1), font=ft('Medium', 40), fill=ink, anchor='rm')
    put(f'spine{i}', done(im), 804, 704 + i * 26)

# ---------- The desk top: 1.78 m by .715 m of use. It multiplies the oak
W, H = 800, 322; k = 2
px = W * k / 1.78
X0, Y1 = -2.24, 2.075
to = lambda x, y: ((x - X0) * px, (Y1 - y) * px)
rs = np.random.default_rng(3)


def cloud(s, seed):
    q = Image.fromarray((np.random.default_rng(seed).random((max(2, int(H * k / s)), max(2, int(W * k / s)))) * 255).astype('uint8')).resize((W * k, H * k), Image.BICUBIC)
    q = np.asarray(q).astype(float); return (q - q.mean()) / q.std()


y, x = np.mgrid[0:H * k, 0:W * k]; wx, wy = X0 + x / px, Y1 - y / px
v = .905 + .020 * cloud(260, 1) + .012 * cloud(70, 2)
# Sun has bleached the end by the window; forearms have rubbed the front pale
v += .035 * np.clip((-1.75 - wx) / .5, 0, 1)
v += .045 * np.exp(-((wx + 1.28) / .34) ** 2 - ((wy - 1.37) / .055) ** 2) * (1 + .4 * cloud(40, 4))
# Dirt keeps to the back and round the feet of things
v -= .02 * np.clip((wy - 2.03) / .045, 0, 1) ** 2
rgb = np.stack([v, v, v], -1)
stain = Image.new('L', (W * k, H * k), 0); d = ImageDraw.Draw(stain)
def cup(cx, cy, r, a0, a1, w, s):
    # A cup leaves a thin dark line and a paler inside; it is never complete
    q = Image.new('L', stain.size, 0); e = ImageDraw.Draw(q); c = to(cx, cy); r *= px
    e.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], a0, a1, fill=int(255 * s), width=w)
    n = np.clip(1 + .45 * cloud(18, int(abs(cx * 1000)) % 97), .15, 1.6)
    return np.asarray(q.filter(ImageFilter.GaussianBlur(1.0))).astype(float) / 255 * n
m = cup(-.728, 1.562, .0365, 20, 290, 3, .42)
rgb *= 1 - m[..., None] * np.array([.42, .58, .75])
# Drips and an ink spot
for cx, cy, r, s in ((-1.69, 1.40, .0022, .6),):
    rgb *= 1 - s * np.exp(-(((wx - cx) ** 2 + (wy - cy) ** 2) / r ** 2) ** 2)[..., None] * np.array([.8, .75, .6])
# Scratches: a few long, many short, mostly along the way things are dragged
sc = Image.new('L', stain.size, 128); d = ImageDraw.Draw(sc)
for i in range(70):
    long = i < 7
    cx, cy = R.uniform(-2.2, -.5), R.uniform(1.37, 2.0) if i % 3 else R.uniform(1.365, 1.60)
    L = R.uniform(.08, .26) if long else R.uniform(.008, .05); a = R.gauss(.15, .5) if i % 4 else R.uniform(0, 3.14)
    b = R.uniform(-.08, .08); pts = [to(cx + L * (t - .5) * math.cos(a) - b * L * t * t * math.sin(a), cy + L * (t - .5) * math.sin(a) + b * L * t * t * math.cos(a)) for t in [q / 8 for q in range(9)]]
    d.line(pts, fill=128 + int(R.choice([-1, 1, 1]) * R.uniform(18, 60)), width=2 if long or i % 7 == 0 else 1)
rgb *= (1 + (np.asarray(sc.filter(ImageFilter.GaussianBlur(.6))).astype(float) - 128) / 128 * .42)[..., None]
for i in range(24):       # dents
    cx, cy, r = R.uniform(-2.2, -.5), R.uniform(1.37, 2.0), R.uniform(.0008, .0022)
    q = to(cx, cy); rr = int(r * px * 3) + 2; a0, a1, b0, b1 = max(0, int(q[1]) - rr), int(q[1]) + rr, max(0, int(q[0]) - rr), int(q[0]) + rr
    rgb[a0:a1, b0:b1] *= (1 - R.uniform(.1, .3) * np.exp(-(((x - q[0]) ** 2 + (y - q[1]) ** 2) / (r * px) ** 2)))[a0:a1, b0:b1, None]
im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype('uint8')).resize((W, H), Image.LANCZOS)
put('desk', im, 0, 702)
sheet.save(f'{out}/printsDesk.png'); sheet.save(f'{out}/printsDesk.webp', quality=90, method=6)
json.dump(rects, open(f'{out}/printsDesk.json', 'w'), indent=0)
import os
print(os.path.getsize(f'{out}/printsDesk.webp') // 1000, 'kB')
