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
d.rectangle([0, 0, 384, 40], fill='#1f6f73')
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
im, d = new(256, 72, '#e9e1cf')
for x in range(0, 1024, 64): d.polygon([(x, 288), (x + 32, 232), (x + 64, 288)], fill='#1f6f73'); d.polygon([(x, 0), (x + 32, 56), (x + 64, 0)], fill='#d95f2b')
d.text((512, 146), 'drink some water', font=ft('BoldItalic', 78), fill=INK, anchor='mm')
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
# Pocket notebook cover, drawer label, tape measure, business envelope, ruler, eraser sleeve
im, d = new(60, 24, '#f2e9d2'); d.text((120, 50), 'bits', font=ft('SemiBoldItalic', 66), fill='#26364f', anchor='mm'); put('bits', done(im), 860, 390)
im, d = new(60, 24, '#f2e9d2'); d.text((120, 50), 'paper', font=ft('SemiBoldItalic', 60), fill='#26364f', anchor='mm'); put('paperTag', done(im), 860, 418)
im, d = new(60, 24, '#f2e9d2'); d.text((120, 50), 'cables', font=ft('SemiBoldItalic', 58), fill='#26364f', anchor='mm'); put('cablesTag', done(im), 860, 446)
im, d = new(300, 28, '#e5c98f')
for k in range(151):
    x = 8 + k * 7.9; d.line([(x, 0), (x, 52 if k % 10 == 0 else 40 if k % 5 == 0 else 26)], fill='#2a2520', width=2)
    if k % 10 == 0 and k: d.text((x, 80), str(k // 10), font=ft('Medium', 34), fill='#2a2520', anchor='mm')
put('ruler', done(im), 0, 470)
im, d = new(60, 28, '#2c5aa0'); d.rectangle([0, 38, 240, 74], fill='#f3ead8'); d.text((120, 56), 'SOFT', font=ft('Black', 34), fill='#2c5aa0', anchor='mm'); put('eraser', done(im), 310, 470)
im, d = new(150, 100, '#efe6d2'); d.rectangle([0, 0, 600, 24], fill='#d95f2b')
for k in range(4): d.line([(210, 170 + k * 44), (210 + [260, 300, 220, 150][k], 170 + k * 44)], fill='#3a4660', width=7)
d.rectangle([500, 50, 570, 136], fill='#1f6f73'); d.ellipse([516, 68, 554, 106], fill='#f0c05a'); d.arc([430, 40, 540, 150], 0, 360, fill='#5b5b66', width=4)
put('envelope', done(im), 0, 504)
put('blankLight', Image.new('RGB', (20, 20), '#ece3d0'), 990, 392); put('white3', Image.new('RGB', (20, 20), '#ffffff'), 990, 420); put('dark3', Image.new('RGB', (20, 20), '#17191a'), 990, 448)
# Compass print on the mouse mat: turned contour lines
im, d = new(236, 100, '#2b5f66')
for k in range(26):
    P = [(x, 40 + k * 17 + 22 * math.sin(x / 120 + k * .33) + 12 * math.sin(x / 47 + k)) for x in range(0, 948, 8)]
    d.line(P, fill='#3b7a80' if k % 5 else '#d99a3a', width=5)
put('mat', done(im), 160, 504)

# ---------- The desk top: 1.78 m by .715 m of use. It multiplies the oak
W, H = 1024, 412; k = 2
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
v -= .05 * np.clip((wy - 2.03) / .045, 0, 1) ** 2
rgb = np.stack([v, v, v], -1)
stain = Image.new('L', (W * k, H * k), 0); d = ImageDraw.Draw(stain)
def cup(cx, cy, r, a0, a1, w, s):
    # A cup leaves a thin dark line and a paler inside; it is never complete
    q = Image.new('L', stain.size, 0); e = ImageDraw.Draw(q); c = to(cx, cy); r *= px
    e.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], a0, a1, fill=int(255 * s), width=w)
    n = np.clip(1 + .45 * cloud(18, int(abs(cx * 1000)) % 97), .15, 1.6)
    return np.asarray(q.filter(ImageFilter.GaussianBlur(1.0))).astype(float) / 255 * n
m = cup(-.728, 1.562, .0365, 20, 312, 4, .60) + cup(-.842, 1.688, .0370, 150, 420, 3, .34) + cup(-.700, 1.640, .0362, 200, 330, 3, .30) + cup(-2.17, 1.60, .040, -60, 170, 3, .26)
rgb *= 1 - m[..., None] * np.array([.42, .58, .75])
# Drips and an ink spot
for cx, cy, r, s in ((-.735, 1.505, .0035, .5), (-.752, 1.492, .0018, .5), (-1.69, 1.40, .0022, .95), (-1.684, 1.394, .0010, .9), (-1.20, 1.90, .006, .2)):
    rgb *= 1 - s * np.exp(-(((wx - cx) ** 2 + (wy - cy) ** 2) / r ** 2) ** 2)[..., None] * np.array([.8, .75, .6])
# Scratches: a few long, many short, mostly along the way things are dragged
sc = Image.new('L', stain.size, 128); d = ImageDraw.Draw(sc)
for i in range(150):
    long = i < 16
    cx, cy = R.uniform(-2.2, -.5), R.uniform(1.37, 2.0) if i % 3 else R.uniform(1.365, 1.60)
    L = R.uniform(.08, .26) if long else R.uniform(.008, .05); a = R.gauss(.15, .5) if i % 4 else R.uniform(0, 3.14)
    b = R.uniform(-.08, .08); pts = [to(cx + L * (t - .5) * math.cos(a) - b * L * t * t * math.sin(a), cy + L * (t - .5) * math.sin(a) + b * L * t * t * math.cos(a)) for t in [q / 8 for q in range(9)]]
    d.line(pts, fill=128 + int(R.choice([-1, 1, 1]) * R.uniform(18, 60)), width=2 if long or i % 7 == 0 else 1)
rgb *= (1 + (np.asarray(sc.filter(ImageFilter.GaussianBlur(.6))).astype(float) - 128) / 128 * .42)[..., None]
for i in range(60):       # dents
    cx, cy, r = R.uniform(-2.2, -.5), R.uniform(1.37, 2.0), R.uniform(.0008, .0022)
    q = to(cx, cy); rr = int(r * px * 3) + 2; a0, a1, b0, b1 = max(0, int(q[1]) - rr), int(q[1]) + rr, max(0, int(q[0]) - rr), int(q[0]) + rr
    rgb[a0:a1, b0:b1] *= (1 - R.uniform(.1, .3) * np.exp(-(((x - q[0]) ** 2 + (y - q[1]) ** 2) / (r * px) ** 2)))[a0:a1, b0:b1, None]
im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype('uint8')).resize((W, H), Image.LANCZOS)
put('desk', im, 0, 612)
sheet.save(f'{out}/printsDesk.png'); sheet.save(f'{out}/printsDesk.webp', quality=90, method=6)
json.dump(rects, open(f'{out}/printsDesk.json', 'w'), indent=0)
import os
print(os.path.getsize(f'{out}/printsDesk.webp') // 1000, 'kB')
