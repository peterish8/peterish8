"""Draws the pictures of the profile README and keeps its room block up to date.

  python profile/build.py --room PATH/one-cube/room --hero room.png [--frames DIR --fps 15] [--url https://...]

--room    the room's folder: fonts, projects.json and the project screens are read from it
--hero    the room, 1600x1000 (anything larger is scaled down)
--focus   where the phone crop looks, 0 left to 1 right (default .66); --lift moves the wide crop, 0 top to 1 bottom
--frames  optional folder of numbered frames of the same view; makes hero-loop.webp, under 6 MB. "--frames none" drops the loop
--url     the live address; written into README.md. Leave it out to keep the present one
--only    hero, type, cards, notes or links, to redraw just that part

Needs Pillow, numpy, WeasyPrint and PyMuPDF. Type is set by WeasyPrint and drawn as outlines, so no picture needs a font.
"""
import argparse, json, pathlib, re, warnings
warnings.filterwarnings('ignore')
import pymupdf as fitz, numpy as np
from PIL import Image, ImageDraw
from weasyprint import HTML

HERE = pathlib.Path(__file__).resolve().parent; README = HERE.parent / 'README.md'
ap = argparse.ArgumentParser()
ap.add_argument('--room', required=True); ap.add_argument('--hero'); ap.add_argument('--frames'); ap.add_argument('--fps', type=float, default=15)
ap.add_argument('--focus', type=float, default=.66); ap.add_argument('--lift', type=float, default=.45)
ap.add_argument('--url'); ap.add_argument('--only', default='')
a = ap.parse_args(); ROOM = pathlib.Path(a.room).resolve()
want = lambda k: not a.only or k in a.only.split(',')

INK, CHAR, CREAM, SAND, AMBER, ORANGE = '#1c1917', '#262321', '#f1e7d6', '#d6cab7', '#eaaf72', '#d2561e'
CSS = f"""
@font-face {{ font-family: Big; src: url({(ROOM / 'assets/big-shoulders.woff2').as_uri()}) }}
@font-face {{ font-family: Plex; src: url({(ROOM / 'assets/plex-sans.woff2').as_uri()}); font-weight: 100 700 }}
* {{ margin: 0; padding: 0; box-sizing: border-box }}
body {{ font: 400 28px/1.35 Plex; color: {CREAM} }}
.a {{ position: absolute; white-space: nowrap }}
.big {{ font-family: Big; font-weight: 400; line-height: 1 }}
"""

def page(html, w, h):
    pdf = HTML(string=f'<style>@page {{ size: {w}px {h}px; margin: 0 }}{CSS}</style>{html}').write_pdf()
    return fitz.open(stream=pdf, filetype='pdf')[0]

def layer(html, w, h):
    """HTML drawn to a transparent picture, one CSS pixel to one pixel."""
    p = page(html, w, h).get_pixmap(matrix=fitz.Matrix(4 / 3, 4 / 3), alpha=True)
    m = Image.frombytes('RGBa', (p.width, p.height), p.samples).convert('RGBA')
    return m if m.size == (w, h) else m.resize((w, h), Image.LANCZOS)

def outline(html, w, h, name, crop=True):
    """HTML drawn to an SVG whose letters are paths. It is trimmed to what is on it, or only at the sides."""
    p = page(html, w, h); s = p.get_svg_image(text_as_path=True); k = 4 / 3
    x0, y0, x1, y1 = (0, 0, w, h)
    if crop:
        x0, y0, x1, y1 = layer(html, w, h).getchannel('A').getbbox()
        if crop == 'sides': y0, y1 = 0, h
    body = s[s.index('>', s.index('<svg')) + 1:]
    head = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{x0/k:.2f} {y0/k:.2f} {(x1-x0)/k:.2f} {(y1-y0)/k:.2f}" width="{x1-x0}" height="{y1-y0}">'
    body = re.sub(r'\s+data-text="[^"]*"|\s+id="page\d+"', '', body); body = re.sub(r'\n\s*', '', body)
    (HERE / name).write_text(head + body)

def webp(im, name, q=84):
    im.save(HERE / name, 'WEBP', quality=q, method=6, alpha_quality=95); print(f'{name:22} {im.size[0]}x{im.size[1]} {(HERE / name).stat().st_size / 1024:.0f} kB')

def corners(im, r):
    m = Image.new('L', (im.width * 4, im.height * 4), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, m.width - 1, m.height - 1), r * 4, fill=255)
    im = im.convert('RGBA'); im.putalpha(m.resize(im.size, Image.LANCZOS)); return im

def cover(im, w, h, fx=.5, fy=.5):
    k = max(w / im.width, h / im.height); cw, ch = w / k, h / k; x, y = max(0, (im.width - cw) * fx), max(0, (im.height - ch) * fy)
    return im.resize((w, h), Image.LANCZOS, (x, y, min(im.width, x + cw), min(im.height, y + ch)))

ARROW = lambda c, s: f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="square"><path d="M4 12h15M13 5.5 19.5 12 13 18.5"/></svg>'
OUT = lambda c, s: f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="square"><path d="M8 5.5h10.5V16M18 6 6 18"/></svg>'

# ---------------------------------------------------------------- the screen

def screen(w, view, bar, wood, words):
    """Everything around the room: a thin black frame, and a walnut bar with the way in."""
    b = 16; vw, vh = w - 2 * b, view; h = vh + 2 * b + bar
    base = Image.new('RGB', (w, h), '#171514'); d = ImageDraw.Draw(base)
    d.rounded_rectangle((1, 1, w - 2, h + 40), 23, outline='#4a433d', width=2)
    base.paste(cover(Image.open(HERE / 'src' / wood).convert('RGB'), w, bar, .5, 0), (0, h - bar))
    d.rectangle((0, h - bar - 3, w, h - bar - 1), fill='#0c0b0a'); d.rectangle((0, h - bar, w, h - bar + 1), fill='#b98452')
    base.paste(layer(words, w, bar), (0, h - bar), layer(words, w, bar))
    return base, (b, b, vw, vh)

def button(x, y, w, h, size):
    return f'''<div class="a" style="left:{x}px;top:{y + 6}px;width:{w}px;height:{h}px;border-radius:14px;background:#120d0a"></div>
    <div class="a" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:14px;background:{CREAM};color:{INK};font:600 {size}px/{h}px Plex;padding-left:{round(h * .42)}px">Step inside
    <div class="a" style="right:{round(h * .13)}px;top:{round(h * .13)}px;width:{round(h * .74)}px;height:{round(h * .74)}px;border-radius:9px;background:{ORANGE}"><div class="a" style="left:{round(h * .16)}px;top:{round(h * .16)}px;line-height:0">{ARROW('#fff', round(h * .42))}</div></div></div>'''

def hero():
    room = Image.open(a.hero).convert('RGB')
    if room.width < 1600: print(f'note: {a.hero} is only {room.width} wide; 1600x1000 looks sharper')
    wide = f'''<div class="a big" style="left:44px;top:36px;font-size:80px">One Cube</div>
      <div class="a" style="left:46px;top:122px;font-size:32px;color:{SAND}">A room in 3D. Look around, walk about, use nearly everything.</div>''' + button(1200, 48, 388, 108, 44)
    tall = f'''<div class="a big" style="left:36px;top:30px;font-size:84px">One Cube</div>
      <div class="a" style="left:38px;top:122px;font-size:37px;line-height:46px;color:{SAND}">A room in 3D. Look around,<br>walk about, use nearly everything.</div>''' + button(36, 238, 760, 122, 52)
    base, (x, y, w, h) = screen(1632, 900, 204, 'plinth.webp', wide)
    def dressed(im):
        o = base.copy(); o.paste(cover(im, w, h, .5, a.lift), (x, y)); return corners(o, 24)
    webp(dressed(room), 'hero.webp', 82)
    t, (tx, ty, tw, th) = screen(832, 800, 396, 'plinth-tall.webp', tall); t.paste(cover(room, tw, th, a.focus, .5), (tx, ty)); webp(corners(t, 26), 'hero-tall.webp', 82)
    loop = HERE / 'hero-loop.webp'
    if a.frames == 'none': loop.unlink(missing_ok=True)
    elif a.frames:
        files = sorted((p for p in pathlib.Path(a.frames).iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp')), key=lambda p: [int(n) for n in re.findall(r'\d+', p.stem)] or [0])
        for size, q in ((1200, 76), (1200, 66), (1080, 62), (960, 58), (840, 50), (720, 42)):
            f = [(lambda o: o.resize((size, round(o.height * size / o.width)), Image.LANCZOS))(dressed(Image.open(p).convert('RGB'))) for p in files]
            f[0].save(loop, 'WEBP', save_all=True, append_images=f[1:], duration=round(1000 / a.fps), loop=0, quality=q, method=4, minimize_size=False)
            mb = loop.stat().st_size / 1e6; print(f'hero-loop.webp         {size} wide, {len(f)} frames, quality {q}: {mb:.2f} MB')
            if mb < 6: break
        else: raise SystemExit('The loop is still over 6 MB: use fewer frames.')

# ---------------------------------------------------------------- type, for light and dark pages

def type_():
    for theme, ink in (('light', '#221d19'), ('dark', '#f1e7d6')):
        outline(f'<div class="a big" style="left:20px;top:10px;font-size:260px;color:{ink}">PRATHICK DHANES</div>', 2000, 330, f'name-{theme}.svg')
        for key, words in HEADS.items():
            outline(f'<div class="a big" style="left:4px;top:1px;font-size:44px;color:{ink}">{words}</div>', 700, 50, f'{key}-{theme}.svg', 'sides')
    print('name and headings drawn')
HEADS = {'h-work': 'Selected work', 'h-reach': 'Say hello', 'h-year': 'A year of contributions'}

# ---------------------------------------------------------------- project cards

GAP = 8     # clear space at the sides of a card, so two of them stand apart
SHOW = ['allegra', 'cubify', 'rosit', 'interview', 'gavelogy', 'cineblock']
def balance(text, most=732):
    """The narrowest column that keeps the text on as few lines as it needs, so no word is left alone."""
    def tall(w): return layer(f'<div class="a" style="width:{w}px;white-space:normal;font-size:30px;line-height:40px">{text}</div>', 800, 200).getbbox()[3] // 40
    lines = tall(most); w = most
    while w > 520 and tall(w - 14) == lines: w -= 14
    return w

def cards():
    facts = {p['id']: p for p in json.loads((ROOM / 'projects/projects.json').read_text())}
    for i, key in enumerate(SHOW):
        p = facts[key]; assert not p.get('hold') and p['link'].startswith('https://')
        plate = Image.open(HERE / 'src' / f'bay{i + 1}.webp').convert('RGB'); side = 1 if i % 2 else -1; W, H = plate.size; low = 296
        s = 2.1 / 2.2; cx = W / 2 - side * .059 * s * 1005; hw = .288 * s * 1005; z = lambda v: round(H - (.30 + (v - .30) * s) * 1005)
        box = (round(cx - hw) - 2, z(.385) - 2, round(cx + hw) + 2, z(.025) + 2); bw, bh = box[2] - box[0], box[3] - box[1]
        pic = Image.open(ROOM / f'projects/{key}.webp').convert('RGB')
        if pic.width / pic.height > 1.8:                                            # wide art keeps its sides
            f = Image.new('RGB', (pic.width, round(pic.width / 1.6)), pic.getpixel((4, 4))); f.paste(pic, (0, (f.height - pic.height) // 2)); pic = f
        pic = cover(pic, bw, bh, .5, 0)
        shade = np.asarray(plate.crop(box), float) / 255; shade = np.clip(shade / np.percentile(shade, 80), 0, 1.12) ** .8
        shade = shade * .55 + shade.mean(2, keepdims=True) * .45
        art = np.asarray(pic, float) * shade + 7 * shade
        plate.paste(Image.fromarray(np.clip(art, 0, 255).astype('uint8')), box[:2])
        out = Image.new('RGB', (W, H + low), CHAR); out.paste(plate, (0, 0)); d = ImageDraw.Draw(out)
        d.rectangle((0, H, W, H + 1), fill='#120f0d'); d.rectangle((0, H + 2, W, H + 3), fill='#3d3834')
        host = re.sub(r'^https://(www\.)?|/$', '', p['link'])
        text = p['text'].replace('Top %', 'Top&nbsp;%'); room = balance(text)
        words = f'''<div class="a big" style="left:36px;top:28px;font-size:58px">{p['name']}</div>
          <div class="a" style="right:36px;top:46px;font-size:26px;color:{AMBER}">{KIND.get(key, p['kind'])}</div>
          <div class="a" style="left:37px;top:98px;width:{room}px;white-space:normal;font-size:30px;line-height:40px;color:{SAND}">{text}</div>
          <div class="a" style="left:37px;bottom:24px;font-size:27px;font-weight:600;line-height:30px;color:{CREAM}">{host} <span style="display:inline-block;margin-left:6px;vertical-align:-2px;line-height:0">{OUT(ORANGE2, 25)}</span></div>'''
        t = layer(words, W, low); out.paste(t, (0, H), t)
        d.rounded_rectangle((0, 0, W - 1, H + low - 1), 22, outline='#4a3b30', width=2)
        tile = Image.new('RGBA', (W + 2 * GAP, H + low + 24)); tile.paste(corners(out, 22), (GAP, 0)); webp(tile, f'work-{key}.webp', 82)
KIND = {'allegra': 'Music'}; ORANGE2 = '#f07a3c'

# ---------------------------------------------------------------- two index cards

NOW = [('Working on', 'React + TypeScript, UI components,<br>a poll app'), ('Open to', 'Frontend projects, SaaS ideas,<br>UI/UX MVPs'), ('Learning', 'Advanced JS, TS patterns,<br>clean React architecture'), ('Ask me about', 'React, UI systems, gamification')]
KIT = [('Frontend', 'HTML, CSS, JavaScript, TypeScript,<br>React, Next.js'), ('Backend', 'Node.js, Python'), ('Data', 'PostgreSQL, MySQL, Firebase'), ('Tools', 'Git, GitHub, Docker, Linux, Vercel')]
def notes():
    W, H, top = 804, 580, 28
    for name, title, rows, paper, edge, ink, soft, rule in (('now', 'Right now', NOW, '#efe6d6', '#cdbfa8', INK, '#9c3d10', '#d9ccb6'), ('kit', 'Toolbox', KIT, CHAR, '#4a3b30', CREAM, AMBER, '#403a35')):
        out = f'<div class="a" style="left:{GAP}px;top:{top}px;width:{W}px;height:{H}px;border-radius:22px;background:{paper};border:2px solid {edge}"></div><div class="a big" style="left:{GAP + 36}px;top:{top + 34}px;font-size:58px;color:{ink}">{title}</div>'
        for i, (k, v) in enumerate(rows):
            y = top + 116 + i * 120
            out += f'<div class="a" style="left:{GAP + 37}px;top:{y}px;width:{W - 74}px;height:2px;background:{rule}"></div><div class="a" style="left:{GAP + 37}px;top:{y + 20}px;font-size:27px;font-weight:600;color:{soft}">{k}</div><div class="a" style="left:{GAP + 270}px;top:{y + 18}px;font-size:30px;line-height:40px;color:{ink}">{v}</div>'
        outline(out, W + 2 * GAP, H + top + 12, f'{name}.svg', crop=False)
    print('index cards drawn')

# ---------------------------------------------------------------- the keys that lead elsewhere

KEYS = {'linkedin': ('LinkedIn', 'prats-dhans'), 'instagram': ('Instagram', 'yourboy_prats'), 'x': ('X', 'yourboy_prats'), 'pinterest': ('Pinterest', 'pratzyhere'), 'email': ('Email', 'Write to me')}
def links():
    for key, (name, sub) in KEYS.items():
        hot = key == 'email'; side, rim, top, ink, soft = ('#8f3710', '#a9430f', '#c14d18', '#ffffff', '#ffffff') if hot else ('#a89c86', '#cfc4b0', '#efe6d6', INK, '#5b5148')
        outline(f'''<div class="a" style="left:0;top:0;width:156px;height:70px;border-radius:12px;background:{side}"></div>
          <div class="a" style="left:0;top:0;width:156px;height:66px;border-radius:12px;background:{rim}"></div>
          <div class="a" style="left:5px;top:2px;width:146px;height:58px;border-radius:9px;background:{top}"></div>
          <div class="a big" style="left:17px;top:11px;font-size:23px;color:{ink}">{name}</div>
          <div class="a" style="left:17px;top:35px;font-size:13px;line-height:18px;color:{soft}">{sub}</div>''', 156, 70, f'key-{key}.svg', crop=False)
    print('keys drawn')

# ---------------------------------------------------------------- README

def readme():
    s = README.read_text(); m = re.search(r'<!-- room -->.*?<!-- /room -->', s, re.S)
    url = a.url or re.search(r'href="([^"]+)"', m[0])[1]; old = re.search(r'href="([^"]+)"', m[0])[1]
    alt = re.search(r'alt="([^"]*)"', m[0])[1]
    loop = (HERE / 'hero-loop.webp').exists()
    still = '\n  <source media="(prefers-reduced-motion: reduce)" srcset="profile/hero.webp">' if loop else ''
    block = f'''<!-- room -->
<a href="{url}"><picture>
  <source media="(max-width: 520px)" srcset="profile/hero-tall.webp">{still}
  <img align="top" width="100%" src="profile/hero{'-loop' if loop else ''}.webp" alt="{alt}"></picture></a>
<!-- /room -->'''
    README.write_text(s.replace(m[0], block).replace(old, url)); print('README points at', url)

if want('hero') and a.hero: hero()
if want('type'): type_()
if want('cards'): cards()
if want('notes'): notes()
if want('links'): links()
readme()
