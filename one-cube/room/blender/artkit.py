"""A small print shop for posters.py: shapes as anti-aliased masks, flat inks, paper, grain and a condensed alphabet.
Only Pillow and numpy. Sizes are pixels of the finished picture; every mask is drawn twice as large and reduced."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

SS = 2
INK = '#1b1a1c'; CHAR = '#2b2a2b'; ASH = '#4a4745'; CREAM = '#e9dfcf'; PALE = '#f4ecdf'; ORANGE = '#d2561e'; EMBER = '#a83c14'; GLOW = '#f0a24c'
BLUE = '#2f5d7c'; NIGHT = '#16293a'; GREEN = '#4d6b45'; MOSS = '#2f4733'; STONE = '#8d8277'
FONTS = ['/usr/share/fonts/opentype/inter', '/usr/share/fonts/truetype/crosextra', '/usr/share/fonts/truetype/freefont', '/usr/share/fonts/truetype/liberation']


def rgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255 if isinstance(c, str) else np.asarray(c, np.float32)


def mix(a, b, t):
    return rgb(a) * (1 - t) + rgb(b) * t


def font(name, size):
    for d in FONTS:
        for e in ('.otf', '.ttf'):
            if os.path.exists(f'{d}/{name}{e}'):
                return ImageFont.truetype(f'{d}/{name}{e}', int(round(size * SS)))
    raise OSError(name)


def bez(*p, n=28):
    """Points along a chain of cubic curves: start, then two handles and an end for each piece."""
    out = [p[0]]
    for i in range(1, len(p), 3):
        a, b, c, d = np.array(out[-1], float), np.array(p[i], float), np.array(p[i + 1], float), np.array(p[i + 2], float)
        for t in np.linspace(0, 1, n + 1)[1:]:
            out.append(tuple(a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + d * t ** 3))
    return out


def smooth(pts, closed=False, n=14):
    """A flowing line through the points."""
    P = [np.array(p, float) for p in pts]
    P = [P[-1]] + P + P[:2] if closed else [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    if not closed:
        out.append(tuple(P[-2]))
    return out


def arc(cx, cy, r, a0, a1, n=48, ry=None):
    return [(cx + r * math.cos(math.radians(a)), cy + (ry or r) * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]


def turn(pts, a, about=(0, 0)):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [(about[0] + (x - about[0]) * c - (y - about[1]) * s, about[1] + (x - about[0]) * s + (y - about[1]) * c) for x, y in pts]


def rrect(x0, y0, x1, y1, r):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    return arc(x1 - r, y0 + r, r, -90, 0, 14) + arc(x1 - r, y1 - r, r, 0, 90, 14) + arc(x0 + r, y1 - r, r, 90, 180, 14) + arc(x0 + r, y0 + r, r, 180, 270, 14)


def fbm(w, h, cell, seed, octaves=4, stretch=1):
    """Soft noise, 0 to 1."""
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp = tot = 0
    for o in range(octaves):
        cw, ch = max(2, int(w / cell * stretch * 2 ** o) + 2), max(2, int(h / cell * 2 ** o) + 2)
        if cw > w or ch > h:
            break
        a = Image.fromarray((r.random((ch, cw)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += np.asarray(a, np.float32) / 255 * .5 ** o; tot += .5 ** o
    out /= tot
    lo, hi = np.percentile(out, (1, 99)); return np.clip((out - lo) / (hi - lo), 0, 1)


class Art:
    def __init__(self, w, h, paper=CREAM, seed=1):
        self.w, self.h, self.seed = w, h, seed
        self.a = np.empty((h, w, 3), np.float32); self.a[:] = rgb(paper)
        self.Y, self.X = np.mgrid[0:h, 0:w].astype(np.float32)

    # masks
    def _new(self):
        im = Image.new('L', (self.w * SS, self.h * SS), 0); return im, ImageDraw.Draw(im)

    def _done(self, im):
        return np.asarray(im.resize((self.w, self.h), Image.BOX), np.float32) / 255

    def poly(self, *shapes, cut=()):
        im, d = self._new()
        for p in shapes:
            if len(p) > 2:
                d.polygon([(x * SS, y * SS) for x, y in p], fill=255)
        for p in cut:
            d.polygon([(x * SS, y * SS) for x, y in p], fill=0)
        return self._done(im)

    def disc(self, cx, cy, r, ry=None):
        im, d = self._new(); ry = ry or r
        d.ellipse([(cx - r) * SS, (cy - ry) * SS, (cx + r) * SS, (cy + ry) * SS], fill=255); return self._done(im)

    def discs(self, L):
        im, d = self._new()
        for cx, cy, r in L:
            d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=255)
        return self._done(im)

    def ring(self, cx, cy, r, w):
        return np.clip(self.disc(cx, cy, r + w / 2) - self.disc(cx, cy, r - w / 2), 0, 1)

    def line(self, *paths, w=4, ends=True):
        """Width may be a number or a list that runs along the path, for brush strokes."""
        im, d = self._new()
        for p in paths:
            q = np.array(p, float) * SS; n = len(q)
            W = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(w)), w) * SS if hasattr(w, '__len__') else np.full(n, w * SS, float)
            for i in range(n - 1):
                v = q[i + 1] - q[i]; L = math.hypot(*v)
                if L < 1e-6:
                    continue
                m = np.array([-v[1], v[0]]) / L
                d.polygon([tuple(q[i] + m * W[i] / 2), tuple(q[i + 1] + m * W[i + 1] / 2), tuple(q[i + 1] - m * W[i + 1] / 2), tuple(q[i] - m * W[i] / 2)], fill=255)
            for i in range(0 if ends else 1, n if ends else n - 1):
                r = W[i] / 2; d.ellipse([q[i][0] - r, q[i][1] - r, q[i][0] + r, q[i][1] + r], fill=255)
        return self._done(im)

    def text(self, s, x, y, size, face='InterDisplay-Bold', track=0, anchor='l', angle=0, sx=1.0):
        """y is the baseline. track in thousandths of the size. sx squeezes or widens, for small amounts only."""
        f = font(face, size); tr = track / 1000 * size * SS
        ws = [f.getlength(c) for c in s]
        # Kerning from the font, pair by pair
        k = [f.getlength(a + b) - f.getlength(a) - f.getlength(b) for a, b in zip(s, s[1:])] + [0]
        tot = sum(ws) + sum(k) + tr * (len(s) - 1)
        x0 = x * SS - {'l': 0, 'm': tot * sx / 2, 'r': tot * sx}[anchor]
        im, d = self._new()
        if angle or sx != 1:
            t = Image.new('L', (int(tot) + size * SS, int(size * SS * 2.2)), 0); e = ImageDraw.Draw(t); q = size * SS * .5; base = size * SS * 1.4
            for c, w, kk in zip(s, ws, k):
                e.text((q, base), c, font=f, fill=255, anchor='ls'); q += w + kk + tr
            if sx != 1:
                t = t.resize((int(t.width * sx), t.height), Image.LANCZOS)
            off = {'l': size * SS * .5 * sx, 'm': (size * SS * .5 + tot / 2) * sx, 'r': (size * SS * .5 + tot) * sx}[anchor]
            c_, s_ = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            # output -> input
            X, Y = x * SS, y * SS
            t = t.transform(im.size, Image.AFFINE, (c_, s_, off - c_ * X - s_ * Y, -s_, c_, base + s_ * X - c_ * Y), Image.BICUBIC)
            return self._done(t)
        for c, w, kk in zip(s, ws, k):
            d.text((x0, y * SS), c, font=f, fill=255, anchor='ls'); x0 += w + kk + tr
        return self._done(im)

    def width(self, s, size, face='InterDisplay-Bold', track=0):
        return font(face, size).getlength(s) / SS + track / 1000 * size * (len(s) - 1)

    # inks
    def put(self, m, c, a=1.0, mode='normal'):
        k = (m * a)[..., None]; c = rgb(c) if isinstance(c, str) or np.ndim(c) == 1 else c
        if mode == 'mul':
            c = self.a * c
        elif mode == 'screen':
            c = 1 - (1 - self.a) * (1 - c)
        elif mode == 'add':
            self.a = self.a + c * k; return self
        self.a = self.a * (1 - k) + c * k; return self

    def ramp(self, stops, t):
        """Colours by a 0..1 field: [(at, colour), ...]"""
        x = [s[0] for s in stops]; C = np.array([rgb(s[1]) for s in stops])
        return np.stack([np.interp(t, x, C[:, i]) for i in range(3)], -1).astype(np.float32)

    def down(self, y0=0, y1=None):
        return np.clip((self.Y - y0) / ((y1 or self.h) - y0), 0, 1)

    def far(self, cx, cy, r):
        return np.hypot(self.X - cx, self.Y - cy) / r

    def blur(self, m, r):
        return np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

    def worn(self, m, amount=.12, cell=5, seed=0):
        """Ink that did not take everywhere: pinholes and slightly eaten edges."""
        n = fbm(self.w, self.h, cell, self.seed * 91 + seed, 3)
        soft = self.blur(m, 1.6)
        big = fbm(self.w, self.h, 170, self.seed * 37 + seed, 3)
        hole = np.clip((n - (1.02 - amount * (.35 + big))) * 9, 0, 1)
        return np.clip((soft - .5 + (n - .5) * .22) * 2.6 + .5, 0, 1) * (1 - hole)

    def dry(self, m, angle=0, amount=.5, seed=0, cell=60):
        """Dry brush: long streaks where paper shows."""
        r = np.random.default_rng(self.seed * 7 + seed); t = math.radians(angle); u = self.X * -math.sin(t) + self.Y * math.cos(t); v = self.X * math.cos(t) + self.Y * math.sin(t)
        N = 2048; s = r.random(N).astype(np.float32); s = np.convolve(np.r_[s, s, s], [.25, .5, .25], 'same')[N:2 * N]
        n = s[(u * .55).astype(int) % N] * .65 + fbm(self.w, self.h, cell, self.seed + seed + 5, 3) * .35 + .10 * np.sin(v / 90 + 9 * s[(u * .1).astype(int) % N])
        return m * np.clip((n - amount * .62) * 7, 0, 1)

    def dots(self, t, pitch=9, angle=22, soft=.8):
        """Halftone of a 0..1 field."""
        a = math.radians(angle); u = (self.X * math.cos(a) + self.Y * math.sin(a)) / pitch; v = (-self.X * math.sin(a) + self.Y * math.cos(a)) / pitch
        d = np.hypot(u - np.round(u), v - np.round(v)) * pitch; r = np.sqrt(np.clip(t, 0, 1) / math.pi) * pitch * 1.12
        return np.clip((r - d) / soft + .5, 0, 1) * (t > .004)

    def finish(self, grain=.030, tone=.05, rub=0):
        """Paper tooth, a little unevenness, and the ink sitting in it."""
        r = np.random.default_rng(self.seed + 400)
        g = r.normal(0, 1, (self.h, self.w)).astype(np.float32); g = (g + np.roll(g, 1, 0) + np.roll(g, 1, 1) + np.roll(g, (1, 1), (0, 1))) / 2 * .8 + g * .3; g /= g.std()
        lum = self.a @ np.array([.3, .59, .11], np.float32); k = grain * (.45 + .55 * np.sin(np.clip(lum, 0, 1) * math.pi))
        big = fbm(self.w, self.h, 420, self.seed + 60, 3) - .5
        a = self.a * (1 + tone * big)[..., None] + (g * k)[..., None]
        # Ink black is never quite black on paper
        a = .020 + a * .965
        return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))


# A condensed alphabet drawn with one stroke width. Every letter is a set of centre lines in its own box
def glyph(c, w, h, s, r=None):
    """Returns (width, [paths], [cuts]). s: stroke. Round letters bend with radius r."""
    L, T, B, M = s / 2, s / 2, h - s / 2, h * .5; R = w - s / 2; r = min(r if r is not None else (w - s) * .5, (w - s) / 2)
    e = s   # diagonals run past the box and are cut flat by it
    def box_(x0, y0, x1, y1, open_=None):
        return arc(x1 - r, y0 + r, r, -90, 0, 12) + arc(x1 - r, y1 - r, r, 0, 90, 12) + arc(x0 + r, y1 - r, r, 90, 180, 12) + arc(x0 + r, y0 + r, r, 180, 270, 12) + [(x1 - r, y0)]
    q = r * .92; k = .47 * h
    def bowl(y0, y1):
        rr = min(q, (y1 - y0) / 2); return [(L, y0)] + arc(R - rr, y0 + rr, rr, -90, 0, 12) + arc(R - rr, y1 - rr, rr, 0, 90, 12) + [(L, y1)]
    P = {
        'A': (w, [[(L, h + e)] + arc(L + r, T + r, r, 180, 270, 12) + arc(R - r, T + r, r, -90, 0, 12) + [(R, h + e)], [(L, h * .62), (R, h * .62)]]),
        'B': (w, [[(L, -e), (L, h + e)], bowl(T, k), bowl(k, B)]),
        'C': (w, [[(R, h * .34)] + arc(R - r, T + r, r, 0, -90, 12) + arc(L + r, T + r, r, 270, 180, 12) + arc(L + r, B - r, r, 180, 90, 12) + arc(R - r, B - r, r, 90, 0, 12) + [(R, h * .66)]]),
        'D': (w, [[(L, -e), (L, h + e)], bowl(T, B)]),
        'E': (w * .86, [[(L, -e), (L, h + e)], [(L, T), (w, T)], [(L, k), (w * .78, k)], [(L, B), (w, B)]]),
        'F': (w * .84, [[(L, -e), (L, h + e)], [(L, T), (w, T)], [(L, k), (w * .76, k)]]),
        'G': (w, [[(R, h * .32)] + arc(R - r, T + r, r, 0, -90, 12) + arc(L + r, T + r, r, 270, 180, 12) + arc(L + r, B - r, r, 180, 90, 12) + arc(R - r, B - r, r, 90, 0, 12) + [(R, h * .52), (w * .5, h * .52)]]),
        'H': (w, [[(L, -e), (L, h + e)], [(R, -e), (R, h + e)], [(L, k), (R, k)]]),
        'I': (s, [[(L, -e), (L, h + e)]]),
        'J': (w * .9, [[(w * .9 - L, -e)] + arc(w * .9 - L - r * .85, B - r * .85, r * .85, 0, 90, 12) + arc(L + r * .85, B - r * .85, r * .85, 90, 180, 12) + [(L, h * .66)]]),
        'K': (w * 1.02, [[(L, -e), (L, h + e)], [(R + s * .35, -e * .9), (L + s * .02, h * .60)], [(L + s * .95, h * .36), (R + s * .45, h + e * .9)]]),
        'L': (w * .82, [[(L, -e), (L, h + e)], [(L, B), (w, B)]]),
        'M': (w * 1.32, [[(L, -e), (L, h + e)], [(w * 1.32 - L, -e), (w * 1.32 - L, h + e)], [(L, -e * .4), (w * .66, h * .72), (w * 1.32 - L, -e * .4)]]),
        'N': (w * 1.04, [[(L, -e), (L, h + e)], [(w * 1.04 - L, -e), (w * 1.04 - L, h + e)], [(L, -e * .2), (w * 1.04 - L, h + e * .2)]]),
        'O': (w, [box_(L, T, R, B)]), '0': (w, [box_(L, T, R, B)]),
        'P': (w, [[(L, -e), (L, h + e)], bowl(T, h * .56)]),
        'Q': (w, [box_(L, T, R, B), [(w * .52, h * .74), (w * .98, h + s * .2)]]),
        'R': (w, [[(L, -e), (L, h + e)], bowl(T, h * .54), [(w * .48, h * .54), (R + s * .02, h * .72), (R, h + e)]]),
        'S': (w, [[(R, h * .30)] + arc(R - r, T + r, r, 0, -90, 12) + arc(L + r, T + r, r, 270, 180, 12) + bez((L, max(T + r, h * .27)), (L, h * .47), (R, h * .53), (R, min(B - r, h * .73)), n=20) + arc(R - r, B - r, r, 0, 90, 12) + arc(L + r, B - r, r, 90, 180, 12) + [(L, h * .70)]]),
        'T': (w * .92, [[(w * .46, 0), (w * .46, h + e)], [(-e, T), (w, T)]]),
        'U': (w, [[(L, -e)] + arc(L + r, B - r, r, 180, 90, 12) + arc(R - r, B - r, r, 90, 0, 12) + [(R, -e)]]),
        'V': (w * 1.02, [[(L * .85, -e), (w * .51, h - s * .1), (w * 1.02 - L * .85, -e)]]),
        'W': (w * 1.5, [[(L * .85, -e), (w * .42, h - s * .1), (w * .75, h * .16), (w * 1.08, h - s * .1), (w * 1.5 - L * .85, -e)]]),
        'X': (w * 1.04, [[(L * .7, -e), (w * 1.04 - L * .7, h + e)], [(w * 1.04 - L * .7, -e), (L * .7, h + e)]]),
        'Y': (w * 1.0, [[(L * .7, -e), (w * .5, h * .54), (w - L * .7, -e)], [(w * .5, h * .5), (w * .5, h + e)]]),
        'Z': (w * .92, [[(0, T), (w, T)], [(w * .92 - L * .9, s * .5), (L * .9, h - s * .5)], [(0, B), (w, B)]]),
        '1': (w * .62, [[(w * .62 - L, -e), (w * .62 - L, h + e)], [(w * .62 - L, s * .4), (0, h * .24)]]),
        '4': (w, [[(R - s * .4, -e), (R - s * .4, h + e)], [(R - s * .4, -e * .2), (L * .9, h * .68), (w, h * .68)]]),
        '3': (w, [[(L, h * .28)] + arc(L + r, T + r, r, 180, 270, 12) + arc(R - r, T + r, r, -90, 0, 12) + [(R, h * .4), (w * .55, k), (R, h * .56)] + arc(R - r, B - r, r, 0, 90, 12) + arc(L + r, B - r, r, 90, 180, 12) + [(L, h * .72)]]),
        '5': (w, [[(w, T), (L, T), (L, h * .45)] + arc(R - q, h * .42 + q, q, -90, 0, 12) + arc(R - r, B - r, r, 0, 90, 12) + arc(L + r, B - r, r, 90, 180, 12) + [(L, h * .72)]]),
        '7': (w * .92, [[(0, T), (w * .92 - L * .8, T), (w * .3, h + e)]]),
        '-': (w * .6, [[(0, h * .5), (w * .6, h * .5)]]), '.': (s, [[(0, h - s / 2), (s, h - s / 2)]]), "'": (s * .8, [[(s * .4, 0), (s * .4, h * .26)]]), ' ': (w * .42, []),
    }
    return P[c]


def letters(art, s, x, y, h, w=.42, stroke=.13, gap=.055, anchor='l', r=None, shear=0):
    """Text in the condensed alphabet: y is the top, h the height in pixels; w, stroke, gap are parts of h."""
    W, S, G = w * h, stroke * h, gap * h; gl = [glyph(c, W, h, S, None if r is None else r * h) for c in s]
    # Open shapes sit closer
    kern = {'LT': .16, 'LY': .14, 'TA': .10, 'AT': .10, 'AV': .0, 'TO': .03, 'RT': .02, 'FA': .06, 'LO': .02, 'KE': .0, 'YA': .08}
    adv = [g[0] + G - kern.get(s[i:i + 2], 0) * h * .8 for i, g in enumerate(gl)]; tot = sum(adv) - G
    x -= {'l': 0, 'm': tot / 2, 'r': tot}[anchor]
    big = Image.new('L', (art.w * SS, art.h * SS), 0)
    for (gw, paths), a in zip(gl, adv):
        pw, ph = int(math.ceil(gw * SS)), int(round(h * SS))
        im = Image.new('L', (pw + 2, ph), 0); d = ImageDraw.Draw(im)
        for p in paths:
            q = np.array([a_ for i, a_ in enumerate(p) if not i or math.dist(a_, p[i - 1]) > 1e-3], float) * SS; ws = S * SS
            for i in range(len(q) - 1):
                v = q[i + 1] - q[i]; n = math.hypot(*v)
                if n < 1e-6:
                    continue
                m = np.array([-v[1], v[0]]) / n * ws / 2
                d.polygon([tuple(q[i] + m), tuple(q[i + 1] + m), tuple(q[i + 1] - m), tuple(q[i] - m)], fill=255)
                if i:
                    # Sharp corners keep a point, bends are filled
                    u = q[i] - q[i - 1]; u /= max(math.hypot(*u), 1e-6); v = v / n; cr = u[0] * v[1] - u[1] * v[0]; dt = u @ v
                    if dt < .9 and dt > -.97:
                        sgn = -1 if cr > 0 else 1; n1, n2 = np.array([-u[1], u[0]]) * sgn, np.array([-v[1], v[0]]) * sgn; b = n1 + n2; b = b / (b @ b) * 2
                        lim = b if math.hypot(*b) < 2.6 else b / math.hypot(*b) * 2.6
                        d.polygon([tuple(q[i]), tuple(q[i] + n1 * ws / 2), tuple(q[i] + lim * ws / 2), tuple(q[i] + n2 * ws / 2)], fill=255)
                    else:
                        d.ellipse([q[i][0] - ws / 2, q[i][1] - ws / 2, q[i][0] + ws / 2, q[i][1] + ws / 2], fill=255)
        px, py = int(round(x * SS)), int(round(y * SS))
        cur = big.crop((px, py, px + im.width, py + im.height)); big.paste(ImageChops.lighter(cur, im), (px, py)); x += a
    if shear:
        big = big.transform(big.size, Image.AFFINE, (1, shear, -shear * (y + h) * SS, 0, 1, 0), Image.BICUBIC)
    m = art._done(big); return m


def measure(s, h, w=.42, stroke=.13, gap=.055):
    return sum(glyph(c, w * h, h, stroke * h)[0] + gap * h for c in s) - gap * h


class Iso:
    """Boxes in three dimensions, seen from above at an angle, as flat faces: far ones first."""
    def __init__(self, cx, cy, s, yaw=45, tilt=30):
        self.cx, self.cy, self.s, self.t = cx, cy, s, math.radians(tilt); self.yaw = math.radians(yaw); self.faces = []

    def p(self, x, y, z):
        a = x * math.cos(self.yaw) - y * math.sin(self.yaw); b = x * math.sin(self.yaw) + y * math.cos(self.yaw)
        return (self.cx + a * self.s, self.cy + b * self.s * math.sin(self.t) - z * self.s * math.cos(self.t))

    def depth(self, x, y, z):
        b = x * math.sin(self.yaw) + y * math.cos(self.yaw); return b * math.cos(self.t) + z * math.sin(self.t)
