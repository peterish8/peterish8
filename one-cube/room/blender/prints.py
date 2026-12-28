"""Printed matter for the room: notes, posters, book pages, cube stickers, rug and duvet.

All artwork is original and drawn here. Writes prints.png/.webp plus prints.json,
which maps each name to a UV rectangle (u0, v0, u1, v1), v up.
Run: python prints.py OUTDIR
"""
import sys, json, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

out = sys.argv[1]
S = 2048
atlas = Image.new('RGB', (S, S), '#e9e0cf')
rects = {}
R = random.Random(4)
F = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
M = '/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf'
SER = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
ft = lambda n, s: ImageFont.truetype(F % n if '/' not in n else n, s)
INK, TEAL, SUN, CREAM, MUST, SKY = '#1d2b30', '#1f6f73', '#d95f2b', '#f3ead8', '#e0a03a', '#8fc4c0'
CUBE = ['#e92722', '#fffef9', '#00b56a', '#ff7011', '#ffdb16', '#176aed']


def put(name, im, x, y):
    atlas.paste(im, (x, y))
    w, h = im.size
    e = .75
    rects[name] = [(x + e) / S, 1 - (y + h - e) / S, (x + w - e) / S, 1 - (y + e) / S]


def new(w, h, c):
    im = Image.new('RGB', (w * 2, h * 2), c)
    return im, ImageDraw.Draw(im)


def done(im):
    return im.resize((im.width // 2, im.height // 2), Image.LANCZOS)


# A sunset over a city, screen-print style
im, d = new(400, 540, CREAM)
d.rectangle([40, 40, 760, 850], fill='#f0b35e')
for i, c in enumerate(['#eea04c', '#e98a3f', '#e27336', '#d75c2e']):
    d.rectangle([40, 330 + i * 110, 760, 850], fill=c)
d.ellipse([250, 250, 550, 550], fill='#fbe3ae')
x = 40
while x < 760:
    w = R.randint(38, 92); h = R.randint(120, 330)
    x2 = min(x + w, 760)
    d.rectangle([x, 850 - h, x2, 850], fill='#24535a')
    for wy in range(850 - h + 18, 836, 26):
        for wx in range(x + 9, x2 - 12, 18):
            if R.random() < .34:
                d.rectangle([wx, wy, wx + 7, wy + 11], fill='#f7cf7e')
    x += w + R.randint(0, 5)
d.text((40, 900), 'GOLDEN HOUR', font=ft('ExtraBold', 74), fill=INK)
d.text((44, 992), 'the city, every evening', font=ft('Regular', 30), fill=INK)
put('posterCity', done(im), 0, 0)

# Six-colour cube study
im, d = new(400, 540, '#123c42')
cx, cy, s = 400, 470, 92
ex, ey, ez = (s * .866, s * .5), (-s * .866, s * .5), (0, -s)
pt = lambda a, b, c: (cx + a * ex[0] + b * ey[0] + c * ez[0], cy + a * ex[1] + b * ey[1] + c * ez[1])
q = lambda P, c: d.polygon(P, fill=c, outline='#0b2529', width=9)
o = 1.5
for i in range(3):
    for j in range(3):
        a, b = i - o, j - o
        q([pt(a, b, o), pt(a + 1, b, o), pt(a + 1, b + 1, o), pt(a, b + 1, o)], CUBE[1])
        q([pt(a, o, b), pt(a + 1, o, b), pt(a + 1, o, b + 1), pt(a, o, b + 1)], CUBE[2])
        q([pt(o, a, b), pt(o, a + 1, b), pt(o, a + 1, b + 1), pt(o, a, b + 1)], CUBE[0])
d.text((400, 870), 'ONE CUBE', font=ft('Black', 88), fill=CREAM, anchor='mm')
d.text((400, 952), '43,252,003,274,489,856,000 ways to be wrong', font=ft('Medium', 28), fill=SKY, anchor='mm')
put('posterCube', done(im), 400, 0)

# Interface sketch on squared paper
im, d = new(300, 400, '#f6f1e4')
for i in range(0, 800, 24):
    d.line([(0, i), (600, i)], fill='#cfdcda', width=1); d.line([(i, 0), (i, 800)], fill='#cfdcda', width=1)
for k, xx in enumerate((60, 330)):
    d.rounded_rectangle([xx, 90, xx + 210, 510], 28, outline=INK, width=5)
    d.rounded_rectangle([xx + 20, 130, xx + 190, 220], 12, outline=INK, width=4)
    for r in range(4):
        d.line([(xx + 24, 260 + r * 36), (xx + (180 if r % 2 else 140), 260 + r * 36)], fill=INK, width=5)
    d.ellipse([xx + 85, 430, xx + 125, 470], outline=SUN, width=6)
d.line([(272, 300), (324, 300)], fill=SUN, width=5); d.polygon([(330, 300), (312, 288), (312, 312)], fill=SUN)
d.text((60, 560), 'flow v3', font=ft('SemiBoldItalic', 44), fill=TEAL)
d.text((60, 624), 'one thumb, no dead ends', font=ft('Italic', 34), fill=INK)
put('sketch', done(im), 800, 0)

# Printed code
im, d = new(300, 400, '#fbf8f0')
code = ['const cube = solved()', 'for (const m of moves) {', '  cube.turn(m)', '  if (cube.solved) break', '}', '', '// keep it small', 'export function turn(s, n) {', '  return s.map(p =>', '    dot(p, n) === 1', '      ? rot(p, n, 90)', '      : p)', '}', '', 'render(cube)', 'requestAnimationFrame(loop)']
for i, t in enumerate(code):
    d.text((44, 60 + i * 42), t, font=ft(M, 29), fill=TEAL if t.startswith(('const', 'for', 'export')) else ('#8a7f6c' if '//' in t else INK))
put('code', done(im), 1100, 0)

# Open notebook, left and right page
for k, n in enumerate(('pageL', 'pageR')):
    im, d = new(270, 370, '#f4ecdb')
    for y in range(90, 700, 34):
        d.line([(34, y), (506, y)], fill='#d5cdb8', width=2)
        if R.random() < .82:
            x = 40
            while x < R.randint(300, 490):
                w = R.randint(16, 64)
                pts = [(x + t, y - 9 + 7 * math.sin(t * .7 + y) * R.uniform(.4, 1)) for t in range(0, w, 4)]
                d.line(pts, fill='#26364f', width=3)
                x += w + 14
    if k:
        d.rectangle([60, 430, 460, 660], fill='#f4ecdb')
        for i in range(3):
            for j in range(3):
                d.rectangle([150 + i * 66, 440 + j * 66, 210 + i * 66, 500 + j * 66], outline='#26364f', width=4)
    put(n, done(im), 1400 + k * 270, 0)

# Sticky notes
notes = [('ship it,\nthen fix it', '#f3cf55'), ('call\nhome', '#f0a35c'), ('R U R\' U\'', '#8fd0c6'), ('less,\nbut better', '#f3cf55'), ('sleep!!', '#ef8f7a'), ('60 fps\nor bust', '#8fd0c6')]
for i, (t, c) in enumerate(notes):
    im, d = new(128, 128, c)
    d.multiline_text((128, 132), t, font=ft('SemiBoldItalic', 44 if '\n' in t else 50), fill='#2a2c2b', anchor='mm', align='center', spacing=10)
    put(f'note{i}', done(im), 800 + i * 130, 402)

# Instant photos: small painted scenes, no real people
def photo(kind):
    im, d = new(150, 180, '#f5f1e8')
    a = Image.new('RGB', (264, 264))
    p = np.zeros((264, 264, 3))
    t = np.linspace(0, 1, 264)[:, None, None]
    pal = {'sea': ('#f3b46c', '#e98a5b', '#2d6f79'), 'hill': ('#a9d3d6', '#f2e3bf', '#3f6b45'), 'night': ('#101d3a', '#33406b', '#12151f'), 'sun': ('#f7d58b', '#ee8f4d', '#7d3f35')}[kind]
    c = [np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) for h in pal]
    p[:] = c[0] * (1 - t) + c[1] * t
    a = Image.fromarray(p.astype('uint8')); dd = ImageDraw.Draw(a)
    if kind == 'sea':
        dd.rectangle([0, 160, 264, 264], fill=pal[2]); dd.ellipse([150, 96, 210, 156], fill='#fff0c9')
        for y in range(166, 264, 9):
            dd.line([(180 - (y - 160) * .6 - 20, y), (180 + (y - 160) * .6 + 20, y)], fill='#f0b98a', width=3)
    elif kind == 'hill':
        for i, k in enumerate(('#7ea58a', '#577f5c', '#3f6b45')):
            dd.polygon([(0, 264)] + [(x, 150 + i * 34 + 22 * math.sin(x / (34 + 9 * i) + i * 2)) for x in range(0, 270, 6)] + [(264, 264)], fill=k)
    elif kind == 'night':
        for _ in range(60):
            x, y = R.randint(0, 263), R.randint(0, 170); dd.point((x, y), fill='#ffffff')
        for x in range(0, 264, 30):
            h = R.randint(50, 130); dd.rectangle([x, 264 - h, x + 27, 264], fill='#0b0e18')
            for y in range(264 - h + 8, 258, 14):
                if R.random() < .5: dd.rectangle([x + 6, y, x + 11, y + 6], fill='#f5c66f')
    else:
        dd.ellipse([82, 60, 182, 160], fill='#fff3cf'); dd.polygon([(0, 264), (0, 210), (90, 150), (160, 220), (264, 170), (264, 264)], fill=pal[2])
    a = a.filter(ImageFilter.GaussianBlur(1.1))
    im.paste(a, (18, 18))
    return done(im)
for i, k in enumerate(('sea', 'hill', 'night', 'sun')):
    put(f'photo{i}', photo(k), 1594 + i * 113 if i > 3 else 800 + i * 152, 532)

# Record sleeves for the low shelf
for i in range(6):
    im, d = new(150, 150, ['#c9552e', '#1f6f73', '#e4b04a', '#27323f', '#dccfb4', '#8a3b34'][i])
    c = ['#f3ddb4', '#f1c27a', '#7c2f24', '#e98a4b', '#1f6f73', '#f0a35c'][i]
    if i % 3 == 0:
        for r in range(130, 10, -26): d.ellipse([150 - r, 150 - r, 150 + r, 150 + r], outline=c, width=9)
    elif i % 3 == 1:
        for x in range(0, 300, 40): d.polygon([(x, 300), (x + 40, 300), (x + 40, 300 - x * .8), (x, 300 - x * .8 + 30)], fill=c)
    else:
        for x in range(3):
            for y in range(3): d.pieslice([30 + x * 82, 30 + y * 82, 106 + x * 82, 106 + y * 82], (x + y) * 90, (x + y) * 90 + 180, fill=c)
    put(f'sleeve{i}', done(im), 1410 + (i % 4) * 152, 532 + (i // 4) * 152)

# Book spines
cols = ['#a94a2f', '#c9a25a', '#1f4f58', '#5f7f7a', '#5a2f33', '#d08a3f', '#e5dcc6', '#2b3a4a', '#7a8c5a', '#c46b4a', '#335e63', '#d9c08a']
for i, c in enumerate(cols):
    im, d = new(56, 330, c)
    k = '#f0e2bd' if sum(int(c[j:j + 2], 16) for j in (1, 3, 5)) < 420 else '#33302a'
    d.rectangle([0, 34, 112, 40], fill=k); d.rectangle([0, 620, 112, 626], fill=k)
    if i % 2: d.rectangle([0, 60, 112, 66], fill=k)
    t = ['Light', 'Interfaces', 'Cities', 'Type & Grid', 'Algorithms', 'Motion', 'Objects', 'Systems', 'Botany', 'Colour', 'Signals', 'Craft'][i]
    b = Image.new('L', (420, 90), 0); ImageDraw.Draw(b).text((210, 45), t, font=ft(SER if i % 3 == 0 else 'Bold', 54), fill=255, anchor='mm')
    b = b.rotate(-90, expand=True)
    im.paste(Image.new('RGB', b.size, k), (11, 110), b)
    put(f'spine{i}', done(im), 800 + i * 58, 716)

# Star map, chalkboard and calendar
im, d = new(330, 330, '#26343a')
for _ in range(500):
    x, y = R.randint(0, 659), R.randint(0, 659); g = R.randint(48, 66); d.point((x, y), fill=(g, g + 8, g + 10))
d.text((40, 36), 'today', font=ft('BoldItalic', 60), fill='#e8efe8')
for i, t in enumerate(('polish the turn', 'fix the scanner', 'walk outside', 'learn one more alg')):
    d.rounded_rectangle([44, 150 + i * 92, 84, 190 + i * 92], 6, outline='#dfe7e0', width=5)
    if i < 2: d.line([(50, 170 + i * 92), (62, 184 + i * 92), (92, 142 + i * 92)], fill='#f0b35e', width=7)
    d.text((112, 146 + i * 92), t, font=ft('MediumItalic', 42), fill='#dfe7e0')
im = im.filter(ImageFilter.GaussianBlur(.8))
put('board', done(im), 0, 545)

im, d = new(250, 330, '#f5efe2')
d.rectangle([0, 0, 500, 150], fill=SUN); d.text((250, 78), 'DECEMBER', font=ft('Black', 72), fill=CREAM, anchor='mm')
for i in range(31):
    c, r = (i + 1) % 7, (i + 1) // 7
    d.text((52 + c * 66, 210 + r * 78), str(i + 1), font=ft('SemiBold', 34), fill=SUN if c == 6 else INK, anchor='mm')
put('calendar', done(im), 332, 545)

# Magazine cover
im, d = new(210, 270, '#e9e1cd')
d.rectangle([0, 0, 420, 540], fill='#d8653a'); d.ellipse([60, 170, 360, 470], fill='#f3cf8a'); d.rectangle([60, 320, 360, 480], fill='#d8653a')
for i in range(5): d.rectangle([60, 330 + i * 26, 360, 340 + i * 26], fill='#f3cf8a')
d.text((210, 80), 'form', font=ft('Black', 130), fill=CREAM, anchor='mm')
put('magazine', done(im), 584, 545)

# Six flat sticker colours, for the physical cubes
for i, c in enumerate(CUBE):
    put(f'cube{i}', Image.new('RGB', (24, 24), c), 0 + i * 26, 880)
put('white', Image.new('RGB', (24, 24), '#ffffff'), 160, 880)

# Rug: concentric stepped motif in teal, cream and rust. Tufted edges, not vector clean
im, d = new(1000, 640, '#22575b')
W, H = im.size
for i, (g, c) in enumerate(((56, '#efe3c8'), (76, '#22575b'), (150, '#c8643a'), (168, '#efe3c8'), (186, '#2f7a7b'))):
    d.rectangle([g, g, W - g, H - g], fill=c)
for x in range(0, W, 80):
    for y0, s in ((96, 1), (H - 96, -1)):
        d.polygon([(x + 12, y0), (x + 68, y0), (x + 40, y0 + 44 * s)], fill='#e0a03a')
cx = [W * .25, W * .5, W * .75]
for k, x0 in enumerate(cx):
    for i, c in enumerate(('#efe3c8', '#c8643a', '#1c4d52', '#e0a03a', '#efe3c8')):
        r = 330 - i * 66
        P = []
        n = 6
        for sx, sy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            tx, ty = -sy, sx
            for j in range(n):
                f = j / n
                P += [(x0 + (sx * (1 - f) + tx * f) * r * .74, H / 2 + (sy * (1 - f) + ty * f) * r), (x0 + (sx * (1 - f - 1 / n) + tx * f) * r * .74, H / 2 + (sy * (1 - f - 1 / n) + ty * f) * r)]
        d.polygon(P, fill=c)
im = done(im)
a = np.asarray(im).astype(float)
g = np.random.default_rng(3)
n = np.asarray(Image.fromarray((g.random((640, 1000)) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))).astype(float)
n = (n - n.mean()) / n.std()
jx = np.clip(np.arange(1000)[None] + np.rint(n * 1.0).astype(int), 0, 999); jy = np.clip(np.arange(640)[:, None] + np.rint(np.roll(n, 9, 1) * 1.0).astype(int), 0, 639)
a = a[jy, jx] * (1 + .045 * n[..., None])
put('rug', Image.fromarray(np.clip(a, 0, 255).astype('uint8')), 0, 1070)

# Duvet: loose hand-cut leaves and small cubes on warm white. Repeats across and down
im, d = new(1000, 1000, '#efe7d6')
g = random.Random(9)
spots = []
for _ in range(4000):
    x, y = g.uniform(0, 2000), g.uniform(0, 2000)
    if all(min(abs(x - a), 2000 - abs(x - a)) ** 2 + min(abs(y - b), 2000 - abs(y - b)) ** 2 > 205 ** 2 for a, b in spots): spots.append((x, y))
for x, y in spots:
    kind = g.random(); a = g.uniform(0, 6.28); c = g.choice(['#2f7a7b', '#2f7a7b', '#cf6d3c', '#e0a848', '#7fa79a', '#1d4f55'])
    for ox in (-2000, 0, 2000):
        for oy in (-2000, 0, 2000):
            X, Y = x + ox, y + oy
            if not (-200 < X < 2200 and -200 < Y < 2200): continue
            rot = lambda u, v: (X + u * math.cos(a) - v * math.sin(a), Y + u * math.sin(a) + v * math.cos(a))
            if kind < .66:
                d.line([rot(-85, 0), rot(80, 0)], fill=c, width=6)
                for i in range(-3, 4):
                    for s in (-1, 1):
                        L = 52 - abs(i) * 7; bx = i * 22
                        d.polygon([rot(bx, 0), rot(bx + L * .35, s * L * .5), rot(bx + L * .8, s * L), rot(bx + L * .62, s * L * .42)], fill=c)
            else:
                for k, f in enumerate(((1, 0), (0, 1), (-.7, -.7))):
                    pass
                r = 46
                h = [(r * math.cos(math.radians(60 * i - 30) + a * .1), r * math.sin(math.radians(60 * i - 30) + a * .1)) for i in range(6)]
                P = [(X + u, Y + v) for u, v in h]
                d.polygon([P[5], P[0], (X, Y), P[4]], fill='#e6b256'); d.polygon([P[0], P[1], P[2], (X, Y)], fill='#cf6d3c'); d.polygon([(X, Y), P[2], P[3], P[4]], fill='#2f7a7b')
put('duvet', done(im), 1024, 1048)

atlas.save(f'{out}/prints.png')
atlas.save(f'{out}/prints.webp', quality=90, method=6)
json.dump(rects, open(f'{out}/prints.json', 'w'), indent=0)
