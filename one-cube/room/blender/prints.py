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

# ---------- Second sheet: things on the window side and by the door ----------
S2 = 1024
sheet = Image.new('RGB', (S2, S2), '#e9e0cf')


def put2(name, im, x, y):
    sheet.paste(im, (x, y))
    w, h = im.size
    e = .75
    rects[name] = [(x + e) / S2, 1 - (y + h - e) / S2, (x + w - e) / S2, 1 - (y + e) / S2]


# The four-move loop every cuber's hands know, as a diagram
im, d = new(400, 533, '#efe6d2')
d.text((52, 44), 'R U R′ U′', font=ft('Black', 104), fill=INK)
d.text((56, 170), 'four turns, six times, back to the start', font=ft('Medium', 33), fill=TEAL)
for k, mv in enumerate(("R", "U", "R′", "U′")):
    ox, oy = 60 + (k % 2) * 356, 250 + (k // 2) * 384
    c = 88
    for i in range(3):
        for j in range(3):
            hot = (j == 2) if k % 2 == 0 else (i == 0)
            d.rounded_rectangle([ox + j * c, oy + i * c, ox + j * c + c - 9, oy + i * c + c - 9], 13, fill=[SUN, TEAL, '#c98a2b', '#2b4a57'][k] if hot else '#dccfb2')
    ar = '#fff7e4'
    if k % 2 == 0:
        x = ox + 2 * c + 39; y0, y1 = oy + 30, oy + 3 * c - 44
        d.line([(x, y0), (x, y1)], fill=ar, width=11); t = y0 if k == 0 else y1; s = -1 if k == 0 else 1
        d.polygon([(x - 26, t), (x + 26, t), (x, t + 32 * s)], fill=ar)
    else:
        y = oy + 39; x0, x1 = ox + 34, ox + 3 * c - 44
        d.line([(x0, y), (x1, y)], fill=ar, width=11); t = x0 if k == 1 else x1; s = -1 if k == 1 else 1
        d.polygon([(t, y - 26), (t, y + 26), (t + 32 * s, y)], fill=ar)
    d.text((ox + 128, oy + 3 * c + 34), mv, font=ft('Bold', 46), fill=INK, anchor='mm')
put2('moves', done(im), 0, 0)

# A botanical study
im, d = new(330, 440, '#f3ecdc')
stem = [(330 + 26 * math.sin(t * 3.1), 760 - 640 * t) for t in [i / 40 for i in range(41)]]
d.line(stem, fill='#3f5b41', width=9)
for i in range(4, 39, 4):
    for s in (-1, 1):
        x, y = stem[i]; L = 205 * (1 - .55 * i / 40); a = math.radians(38 + i * .7)
        ax_, ay_ = s * math.cos(a), -math.sin(a); nx_, ny_ = -ay_, ax_
        P_ = [(x + ax_ * L * t + nx_ * w * L * .19 * math.sin(math.pi * t) ** .8, y + ay_ * L * t + ny_ * w * L * .19 * math.sin(math.pi * t) ** .8) for w, ts in ((1, range(0, 21)), (-1, range(20, -1, -1))) for t in [q / 20 for q in ts]]
        d.polygon(P_, fill=['#56775a', '#7c9a72', '#3f6350', '#a7ad72'][(i // 4 + (s > 0)) % 4])
        d.line([(x, y), (x + ax_ * L * .94, y + ay_ * L * .94)], fill='#e9e3cb', width=3)
d.text((330, 826), 'zamioculcas', font=ft('Italic', 38), fill=INK, anchor='mm')
put2('botanic', done(im), 404, 0)

# Tote bag, record label, playing cards
im, d = new(240, 240, '#e8dcc2')
r = 128
h = [(240 + r * math.cos(math.radians(60 * i - 30)), 214 + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
d.polygon([h[5], h[0], (240, 214), h[4]], fill='#e0a03a'); d.polygon([h[0], h[1], h[2], (240, 214)], fill=SUN); d.polygon([(240, 214), h[2], h[3], h[4]], fill=TEAL)
d.text((240, 404), 'one cube', font=ft('Bold', 62), fill=INK, anchor='mm')
put2('tote', done(im), 738, 0)
im, d = new(126, 176, '#f7f1e3')
d.rounded_rectangle([16, 16, 236, 336], 16, fill='#b5402a')
for i in range(5):
    for j in range(7):
        x, y = 42 + i * 42, 50 + j * 42
        d.polygon([(x, y - 17), (x + 17, y), (x, y + 17), (x - 17, y)], fill='#f0c987' if (i + j) % 2 else '#f7f1e3')
put2('cardBack', done(im), 738, 244)

# Arcade cabinet. An original game and mark
im, d = new(512, 150, '#14222f')
for i in range(9):
    d.line([(0, 300 - i * i * 3.2), (1024, 300 - i * i * 3.2)], fill='#1f5d66', width=3)
for i in range(-14, 15):
    d.line([(512 + i * 30, 120), (512 + i * 150, 300)], fill='#1f5d66', width=3)
d.text((520, 132), 'CLAIM', font=ft('BlackItalic', 212), fill='#b5402a', anchor='mm')
d.text((512, 124), 'CLAIM', font=ft('BlackItalic', 212), fill='#ffd98a', anchor='mm')
put2('marquee', done(im), 0, 540)
im, d = new(230, 300, '#1e4b52')
for i, c in enumerate(('#e0a03a', '#d95f2b', '#8f2f22')):
    d.polygon([(0, 600 - i * 74), (460, 170 - i * 74), (460, 244 - i * 74), (0, 674 - i * 74)], fill=c)
for a, b, s in ((92, 96, 62), (196, 150, 40), (330, 470, 54)):
    d.rectangle([a, b, a + s, b + s], fill='#efe3c8')
put2('sideart', done(im), 516, 540)
im, d = new(150, 100, '#101416')
d.rounded_rectangle([20, 18, 280, 182], 12, outline='#c9c2b2', width=4)
d.text((150, 66), 'ARROWS MOVE', font=ft('Bold', 32), fill='#f0e6cf', anchor='mm'); d.text((150, 126), 'fence off the dark', font=ft('Medium', 28), fill='#8fd0c6', anchor='mm')
put2('howto', done(im), 750, 540)

# Skateboard underside, along its length
im, d = new(512, 132, '#d95f2b')
d.rectangle([0, 0, 1024, 264], fill='#e98b3e'); d.ellipse([330, -60, 700, 310], fill='#ffd98a')
for i in range(7): d.rectangle([0, 150 + i * 18, 1024, 157 + i * 18], fill='#1f4f58')
for x in range(0, 1024, 58): d.polygon([(x, 264), (x + 29, 196 - (x * 7 % 40)), (x + 58, 264)], fill='#16363d')
put2('skate', done(im), 0, 696)

# Shoe box, headphones box and a cereal of small labels
im, d = new(150, 150, '#2f7a7b')
d.rectangle([0, 0, 300, 90], fill='#efe3c8'); d.text((150, 46), 'cables', font=ft('BoldItalic', 58), fill=INK, anchor='mm')
put2('label1', done(im), 750, 646)
im, d = new(150, 90, '#efe3c8')
d.text((150, 88), 'odds & ends', font=ft('BoldItalic', 42), fill=INK, anchor='mm')
put2('label2', done(im), 750, 800)
# Record sleeves: three small abstract pieces
im, d = new(180, 180, '#12333a')
for i in range(9): d.ellipse([180 - 20 * i, 180 - 20 * i, 180 + 20 * i, 180 + 20 * i], outline=['#e0a03a', '#d95f2b', '#efe3c8'][i % 3], width=7)
d.rectangle([0, 180, 360, 360], fill='#12333a')
for i in range(6): d.line([(0, 200 + i * 26), (360, 200 + i * 26)], fill='#2f8f8a', width=8 - i)
put2('sleeve0', done(im), 0, 840)
im, d = new(180, 180, '#efe3c8')
for i in range(5):
    for j in range(5):
        x, y, c = 36 + i * 60, 36 + j * 60, ['#b5402a', '#12333a', '#e0a03a', '#2f8f8a'][(i * 3 + j * 2) % 4]
        d.pieslice([x - 28, y - 28, x + 28, y + 28], 90 * ((i + j) % 4), 90 * ((i + j) % 4) + 180, fill=c)
put2('sleeve1', done(im), 184, 840)
im, d = new(180, 180, '#d95f2b')
for i in range(8): d.polygon([(0, 360 - i * 44), (360, 250 - i * 44), (360, 272 - i * 44), (0, 382 - i * 44)], fill=['#12333a', '#efe3c8'][i % 2])
d.ellipse([110, 60, 250, 200], fill='#ffd98a')
put2('sleeve2', done(im), 368, 840)
put2('white2', Image.new('RGB', (24, 24), '#ffffff'), 1000, 1000)
put2('dark2', Image.new('RGB', (24, 24), '#14181a'), 970, 1000)

# ---------- Added for the far side. Own random numbers, so nothing above moves ----------
Q = random.Random(77)
NR = np.random.default_rng(77)


def cloud(w, h, r, seed=0):
    """Soft noise, 0 to 1."""
    g = np.random.default_rng(seed)
    a = np.asarray(Image.fromarray((g.random((h, w)) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(r))).astype(float)
    return np.clip((a - a.mean()) / (a.std() + 1e-6) * .22 + .5, 0, 1)


def mixin(im, colour, k):
    a = np.asarray(im).astype(float); c = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], float)
    return Image.fromarray(np.clip(a + (c - a) * np.clip(k, 0, 1)[..., None], 0, 255).astype('uint8'))


def suit(d, x, y, r, k, c, flip=False):
    f = -1 if flip else 1
    if k == 'd': d.polygon([(x, y - r), (x + r * .74, y), (x, y + r), (x - r * .74, y)], fill=c)
    elif k == 'c':
        for a, b in ((0, -.42), (-.46, .18), (.46, .18)): d.ellipse([x + (a - .44) * r, y + (b * f - .44) * r, x + (a + .44) * r, y + (b * f + .44) * r], fill=c)
        d.polygon([(x, y), (x - .3 * r, y + r * f), (x + .3 * r, y + r * f)], fill=c)
    else:
        t = 1 if (k == 'h') != flip else -1
        for a in (-.45, .45): d.ellipse([x + (a - .5) * r, y + (-.38 * t - .5) * r, x + (a + .5) * r, y + (-.38 * t + .5) * r], fill=c)
        d.polygon([(x - .93 * r, y - .20 * t * r), (x + .93 * r, y - .20 * t * r), (x, y + .95 * t * r)], fill=c)
        if k == 's': d.polygon([(x, y), (x - .3 * r, y + r * f), (x + .3 * r, y + r * f)], fill=c)


# Four card faces for the fan
for n, (rank, k) in enumerate((('A', 's'), ('7', 'h'), ('4', 'c'), ('9', 'd'))):
    im, d = new(62, 86, '#f6f0e2'); c = '#a8301f' if k in 'hd' else '#1b2328'
    pts = {'A': [(62, 86)], '7': [(40, 36), (84, 36), (62, 60), (40, 86), (84, 86), (40, 136), (84, 136)], '4': [(40, 40), (84, 40), (40, 132), (84, 132)], '9': [(40, 32), (84, 32), (40, 68), (84, 68), (62, 86), (40, 104), (84, 104), (40, 140), (84, 140)]}[rank]
    for x, y in pts: suit(d, x, y, 34 if rank == 'A' else 12, k, c, y > 90)
    for a in (0, 1):
        t = Image.new('RGB', (26, 48), '#f6f0e2'); e = ImageDraw.Draw(t); e.text((13, 14), rank, font=ft('SemiBold', 24), fill=c, anchor='mm'); suit(e, 13, 36, 9, k, c)
        im.paste(t.rotate(180) if a else t, (95, 121) if a else (3, 3))
    put2(f'face{n}', done(im), 868 + (n % 2) * 64, 244 + (n // 2) * 88)

# Spines of the records: pale stock, so a tint gives each its own colour. Small type, rubbed ends
WORDS = ['LOW TIDE', 'NIGHT BUS', 'TIN ROOF', 'SLOW CLOCKS', 'NINE SUNS', 'PAPER KITES', 'STATIC GARDEN', 'WARM MACHINE', 'SIDE STREETS', 'GLASS MILK', 'LATE TRAIN', 'HOLLOW BELL', 'AMBER ROOM', 'FIELD TAPES']
for i in range(14):
    im, d = new(8, 344, '#f2ece0'); dark = i % 4 != 3
    k = ['#2b2a28', '#6d2a1c', '#1d4a50', '#3b3327'][i % 4]
    if i % 5 == 1: d.rectangle([0, 0, 16, 30 + i * 9], fill='#c9bfae')
    if i % 5 == 3: d.rectangle([0, 640 - i * 11, 16, 688], fill='#a99f90')
    b = Image.new('L', (420, 14), 0); e = ImageDraw.Draw(b); e.text((0, 7), WORDS[i], font=ft('SemiBold', 12), fill=255, anchor='lm'); e.text((300, 7), f'ONE {100 + i * 17}', font=ft('Medium', 10), fill=255, anchor='lm')
    b = b.rotate(-90, expand=True); im.paste(Image.new('RGB', b.size, k), (1, 40 + (i * 53) % 210), b)
    a = np.asarray(done(im)).astype(float); t = np.linspace(0, 1, 344)
    rub = np.maximum(np.exp(-t / .012), np.exp(-(1 - t) / .012))[:, None] * .5 + (cloud(8, 344, 1.4, 50 + i) > .80) * .35
    put2(f'lp{i}', mixin(Image.fromarray(a.astype('uint8')), '#d9cdb6', rub), 905 + i * 8 + (i // 14), 542)

# A sleeve worth pulling out: tide lines under a low moon. A ring shows where the record has rubbed
im, d = new(176, 176, '#16323c')
for y in range(352):
    t = y / 352; d.line([(0, y), (352, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip((20, 52, 66), (214, 96, 52))))
d.ellipse([222, 92, 296, 166], fill='#ffe0a0')
for i in range(11):
    pts = [(x, 190 + i * 16 + (5 + i) * math.sin(x / (34 + i * 3) + i * 1.3)) for x in range(-10, 370, 6)]
    d.polygon(pts + [(370, 360), (-10, 360)], fill=['#0f3038', '#1c5058', '#123a42', '#24666a'][i % 4])
    d.line(pts, fill='#f3cf8a' if i in (0, 3) else '#3b8a88', width=3)
d.text((24, 22), 'LOW TIDE', font=ft('ExtraBold', 42), fill='#f6e9cc'); d.text((26, 72), 'seven slow pieces for a window', font=ft('Medium', 15), fill='#f6e9cc')
a = done(im); yy, xx = np.mgrid[0:176, 0:176]; rr = np.hypot(xx - 88, yy - 88)
put2('lpArt', mixin(a, '#d8cdb8', np.exp(-((rr - 82) / 1.6) ** 2) * .38 * cloud(176, 176, 5, 3) + (np.minimum(np.minimum(xx, 175 - xx), np.minimum(yy, 175 - yy)) < 1.6 + 2.2 * (cloud(176, 176, 3, 4) > .66)) * .55), 554, 844)

# Control panel of the arcade: a printed overlay, worn through to black where the hands go
im, d = new(330, 86, '#15282f')
for i, c in enumerate(('#8f2f22', '#d95f2b', '#e0a03a')):
    d.polygon([(660 - x, y - i * 14) for x, y in ((0, 172), (240, 172), (330, 118), (660, 118), (660, 130), (334, 130), (244, 184), (0, 184))], fill=c)
SX, SY = 330 + .13 / .564 * 660, 86
BX = [330 - b / .564 * 660 for b in (.17, .11, .05)]
d.ellipse([SX - 66, SY - 66, SX + 66, SY + 66], outline='#efe3c8', width=4)
for a in range(4):
    x, y = SX + 78 * math.cos(a * math.pi / 2), SY + 76 * math.sin(a * math.pi / 2); c_, s_ = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
    if 6 < y < 166: d.polygon([(x + 9 * c_, y + 9 * s_), (x - 7 * s_, y + 7 * c_), (x + 7 * s_, y - 7 * c_)], fill='#efe3c8')
for x, t in zip(BX, ('START', 'FAST', 'START')):
    d.ellipse([x - 32, SY - 32, x + 32, SY + 32], outline='#efe3c8', width=3)
d.text((BX[1], 22), 'ONE BUTTON IS ENOUGH', font=ft('BoldItalic', 17), fill='#efe3c8', anchor='mm')
a = done(im); yy, xx = np.mgrid[0:86, 0:330]; sx, sy, bx = SX / 2, SY / 2, [b / 2 for b in BX]
n1, n2 = cloud(330, 86, 2.2, 5), cloud(330, 86, .9, 6)
wear = np.exp(-(np.hypot(xx - sx + 8, yy - sy - 12) / 27) ** 2) * 1.05 + sum(np.exp(-(np.hypot(xx - b, yy - sy - 5) / 13) ** 2) for b in bx) * .75 + np.exp(-(np.hypot((xx - 175) / 2.4, yy - 84) / 14) ** 2) * .9
k = np.clip((wear + (n1 - .5) * 1.3 + (n2 - .5) * .6 - .55) * 5, 0, 1)
a = mixin(a, '#1b1a19', k); a = mixin(a, '#8f8a80', np.clip((n2 - .80) * 5, 0, 1) * .30 * (k < .5))
d = ImageDraw.Draw(a)
for _ in range(40):
    x, y, t, L = Q.uniform(0, 330), Q.uniform(30, 86), Q.uniform(-.5, .5), Q.uniform(3, 12); d.line([(x, y), (x + L * math.cos(t), y + L * math.sin(t))], fill='#33464c' if Q.random() < .6 else '#5a6a6c', width=1)
put2('cpanel', a, 404, 446)

# The kick plate under the coin door: years of shoes
im = Image.new('RGB', (284, 110), '#141414'); d = ImageDraw.Draw(im)
for _ in range(170):
    x = Q.gauss(142, 62); y = 110 - abs(Q.gauss(0, 34)); t = Q.uniform(-.55, .55); L = Q.uniform(4, 26); g = Q.randint(34, 78)
    d.line([(x, y), (x + L * math.cos(t), y + L * math.sin(t))], fill=(g, g - 2, g - 6), width=1 if Q.random() < .8 else 2)
im = im.filter(ImageFilter.GaussianBlur(.5)); yy, xx = np.mgrid[0:110, 0:284]
dust = np.clip((yy / 110) ** 2.2 * .42 * (.45 + cloud(284, 110, 7, 8)) + np.clip(cloud(284, 110, 3, 9) - .72, 0, 1) * .5 * (yy / 110), 0, 1)
put2('kick', mixin(im, '#6b5f50', dust * np.clip((yy / 110) * 3, 0, 1)), 738, 450 - 26 + 4)

# Small strips: twin stitching, strobe dots, lens scale, record label, coin plate, camera top, sneaker patch, straps
im, d = new(148, 9, '#f4f0e8')
for x in range(0, 296, 10): d.line([(x, 4), (x + 6, 4)], fill='#b98a4a', width=3); d.line([(x + 3, 13), (x + 9, 13)], fill='#b98a4a', width=3)
put2('stitch', done(im), 752, 894)
im, d = new(148, 9, '#8a8c8d')
for x in range(0, 350, 7):
    d.rectangle([x, 1, x + 3, 5], fill='#1c1d1e'); d.rectangle([(x * 6 // 7), 9, (x * 6 // 7) + 3, 15], fill='#1c1d1e')
put2('strobe', done(im), 752, 906)
im, d = new(148, 12, '#131416')
for i, t in enumerate(('0.4', '0.5', '0.7', '1', '1.5', '3', 'm', '1.2', '1.6', '2.3', '3.3')): d.text((14 + i * 27, 12), t, font=ft('SemiBold', 14), fill='#e9e4d8' if i < 7 else '#e0a03a', anchor='mm')
put2('lens', done(im), 752, 918)
im, d = new(76, 76, '#d8653a')
d.ellipse([0, 0, 152, 152], fill='#d8653a'); d.ellipse([10, 10, 142, 142], outline='#f3ddb4', width=2)
d.rectangle([24, 90, 128, 92], fill='#f3ddb4')
d.text((76, 38), 'LOW TIDE', font=ft('ExtraBold', 19), fill='#f7ecd2', anchor='mm'); d.text((36, 70), 'A', font=ft('Black', 26), fill='#1f4f58', anchor='mm'); d.text((118, 70), '33', font=ft('Bold', 18), fill='#f7ecd2', anchor='mm')
for i in range(4): d.text((76, 102 + i * 9), ('1  first light', '2  window seat', '3  small hours', '4  salt air')[i], font=ft('Medium', 8), fill='#f7ecd2', anchor='mm')
put2('lpLabel', done(im), 752, 934)
im, d = new(60, 18, '#d8d2c2')
d.rectangle([2, 2, 118, 34], outline='#5b554a', width=2); d.text((60, 18), '1 PLAY  1 COIN', font=ft('Bold', 14), fill='#a8301f', anchor='mm')
put2('coinPlate', done(im), 832, 934)
im, d = new(34, 34, '#26272a')
d.ellipse([1, 1, 67, 67], fill='#26272a')
for i, t in enumerate(('A', 'M', 'S', 'P', '1', '2')):
    q_ = i * math.pi / 3; d.text((34 + 23 * math.cos(q_), 34 + 23 * math.sin(q_)), t, font=ft('Bold', 15), fill='#e9e4d8', anchor='mm')
put2('dial', done(im), 832, 956)
im, d = new(34, 22, '#efe6d2')
d.rounded_rectangle([3, 3, 65, 41], 8, outline='#1f6f73', width=4); d.text((34, 22), 'one', font=ft('BlackItalic', 22), fill='#d95f2b', anchor='mm')
put2('patch', done(im), 870, 956)
# Seven plies of maple, one dyed
im, d = new(60, 12, '#c99a62')
for i, c in enumerate(('#c99a62', '#a8743f', '#c9543a', '#b98850', '#d2a66e', '#2f7a7b', '#b17d47')): d.rectangle([0, int(i * 24 / 7), 120, int((i + 1) * 24 / 7)], fill=c)
put2('ply', done(im), 832, 996)

# Painted crate side: red paint rubbed off to the pine at the rims and the hand hole
im = Image.new('RGB', (118, 100), '#a8301f'); yy, xx = np.mgrid[0:100, 0:118]
im = mixin(im, '#7d2014', cloud(118, 100, 9, 21) * .55); im = mixin(im, '#c4523a', np.clip(cloud(118, 100, 5, 22) - .6, 0, 1) * .9)
e = np.minimum(np.minimum(yy, 99 - yy) * 1.0, np.minimum(xx, 117 - xx) * 1.0)
k = np.clip((np.exp(-e / 3.4) * 1.1 + (cloud(118, 100, 2.4, 23) - .5) * .9 + (cloud(118, 100, .8, 24) - .5) * .5 - .62) * 6, 0, 1)
im = mixin(im, '#b98b57', k); d = ImageDraw.Draw(im)
for _ in range(26):
    x, y, t, L = Q.uniform(4, 112), Q.uniform(4, 96), Q.gauss(0, .5), Q.uniform(4, 20); d.line([(x, y), (x + L * math.cos(t), y + L * math.sin(t))], fill=Q.choice(['#c98f62', '#8c2a1b', '#6f1d12']), width=1)
put2('crate', im, 904, 892)
sheet.save(f'{out}/prints2.png')
sheet.save(f'{out}/prints2.webp', quality=90, method=6)
json.dump(rects, open(f'{out}/prints.json', 'w'), indent=0)
