"""The pictures on the poster wall. Every one is an original design for a film, a tour or a story that does not exist.
   python blender/posters.py            draws them all into room/gallery/
   python blender/posters.py spy river  draws only those
The fonts are Inter, Caladea and FreeSerif where this was run; the finished pictures are in the repository, so nobody needs to run it again."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from artkit import *

OUT = os.environ.get('GALLERY', os.path.join(os.path.dirname(os.path.abspath(__file__)), '../gallery'))
P, Q = (1200, 1680), (1360, 1360)


# A rooftop, a pole and a low sun: somebody has to light it
def hero():
    a = Art(*P, NIGHT, 11); w, h = P
    a.a = a.ramp([(0, '#13202e'), (.35, '#23415a'), (.62, '#8c4a34'), (.80, '#c9622b'), (1, '#e0873c')], a.down(0, 1290))
    a.a += ((fbm(w, h, 300, 3, 4, .35) - .5) * .05)[..., None]
    # The sun is a lamp: glass, and a loop of filament
    cx, cy, R = 706, 588, 322
    a.put(np.clip(1.55 - a.far(cx, cy, R), 0, 1) ** 2 * (a.far(cx, cy, R) > .98), GLOW, .55, 'screen')
    sun = a.disc(cx, cy, R); a.put(sun, a.ramp([(0, '#f7d9a0'), (.55, '#f0a24c'), (1, '#dd6a26')], a.down(cy - R, cy + R)))
    q = np.linspace(0, 1, 220); coil = [(cx - 84 + 168 * t + 13 * math.sin(2 * math.pi * 8 * t), cy + 26 - 40 * math.sin(math.pi * t) + 21 * math.cos(2 * math.pi * 8 * t)) for t in q]
    fil = [coil, smooth([coil[0], (cx - 92, cy + 110), (cx - 62, cy + 210), (cx - 54, cy + R)]), smooth([coil[-1], (cx + 92, cy + 110), (cx + 62, cy + 210), (cx + 54, cy + R)])]
    a.put(a.blur(a.line(coil, w=30), 24) * sun, '#fff3d6', .9, 'screen'); a.put(a.line(*fil[1:], w=6), '#a8501f'); a.put(a.line(coil, w=8), '#fffaf0')
    # Three rows of roofs, each darker and closer
    r = np.random.default_rng(5)
    for k, (base, c, hi) in enumerate(((1010, '#7a3f33', 150), (1110, '#4a2f38', 210), (1235, '#262733', 250))):
        x, S = -20, []
        while x < w:
            bw = int(r.integers(60, 150)); t = base - int(r.integers(20, hi)); S.append([(x, h), (x, t), (x + bw, t), (x + bw, h)])
            z = r.random()
            if z < .3:   # water tank
                m = x + bw / 2; S += [rrect(m - 22, t - 62, m + 22, t - 18, 3), [(m - 27, t - 60), (m, t - 84), (m + 27, t - 60)], [(m - 18, t - 20), (m - 13, t - 20), (m - 13, t), (m - 18, t)], [(m + 13, t - 20), (m + 18, t - 20), (m + 18, t), (m + 13, t)]]
            elif z < .55:
                S.append([(x + 12, t), (x + 12, t - 30), (x + 34, t - 30), (x + 34, t)])
            elif z < .72:
                S.append([(x + bw * .5 - 2, t), (x + bw * .5 - 2, t - 90), (x + bw * .5 + 2, t - 90), (x + bw * .5 + 2, t)])
            x += bw + int(r.integers(-8, 10))
        a.put(a.poly(*S), a.ramp([(0, c), (1, mix(c, ORANGE, .28 - k * .08))], a.down(base - hi, h)))
        win = []
        for bx, *_ in [(s[0][0],) for s in S if len(s) == 4 and s[0][1] == h]:
            for i in range(6):
                for j in range(2 + k):
                    if r.random() < (.16 + .05 * k):
                        X, Y = bx + 14 + j * 24, base - 60 + i * 34; win.append([(X, Y), (X + 8, Y), (X + 8, Y + 13), (X, Y + 13)])
        a.put(a.poly(*win), '#f3b765', .8 if k else .4)
    # The roof underfoot
    roof = [(0, 1330), (640, 1300), (640, 1268), (668, 1268), (668, 1299), (w, 1322), (w, h), (0, h)]
    a.put(a.poly(roof), INK); a.put(a.line([(0, 1330), (640, 1300)], w=4), '#c9622b', .8)
    # The lamplighter: rolled sleeves, waistcoat, heavy boots, a flat bag. The pole ends in the light
    X, Y, f = 262, 1316, 4.7; U = lambda *p: [(X + u * f, Y - v * f) for u, v in p]
    hand0, hand1 = np.array(U((11, 66))[0]), np.array(U((19.5, 83))[0]); d = (hand1 - hand0) / math.dist(hand0, hand1); pole = [tuple(hand0 - d * 44), tuple(hand1 + d * 268)]; tip = pole[1]
    a.put(a.line(pole, w=8), INK); a.put(a.line([tip, (tip[0] + 16, tip[1] - 2), (tip[0] + 22, tip[1] - 22)], w=7), INK)
    coat = a.poly(U((-9, 80), (-10, 62), (-14, 42), (-27, 27), (-19, 24), (-9, 20), (-2, 27), (3, 22), (11, 24), (10, 44), (8.5, 62), (9, 80), (3, 83)), smooth(U((-10, 76), (-8, 82), (0, 84), (7, 82), (9, 77), (0, 74)), True))
    legs = a.line(U((-3, 46), (-8, 25), (-12, 3)), w=[52, 40, 29]) + a.line(U((3, 46), (9, 26), (11, 3)), w=[52, 40, 29]) + a.poly(smooth(U((-16, 0), (-16, 5), (-8, 6), (-4, 2), (-3, 0)), True), smooth(U((7, 0), (7, 6), (15, 6), (20, 2), (20, 0)), True))
    head = a.disc(*U((3.2, 91.5))[0], 5.5 * f, 6.4 * f) + a.poly(U((7.6, 94), (10.6, 90.8), (8.2, 89.6), (8.4, 87.4), (5, 85.4))) + a.line(U((1, 80), (2.2, 88)), w=26)
    cap = a.poly(smooth(U((-4.4, 94.5), (-4.6, 99), (1.5, 102), (8, 99.6), (14.4, 96.4), (13.6, 95), (8, 95.6), (2, 95.4)), True))
    arms = a.line(U((5, 78), (15.5, 74), (19.5, 83)), w=[31, 24, 17]) + a.line(U((-5, 77), (-1, 62), (11, 66)), w=[33, 26, 18]) + a.disc(*hand0, 10) + a.disc(*hand1, 10)
    fig = np.clip(coat + legs + head + cap + arms, 0, 1); a.put(fig, INK)
    a.put(np.clip(a.line(U((-1, 62), (11, 66)), w=[30, 20]) - 0, 0, 1), '#322c2c')
    scarf = np.clip(a.poly(smooth(U((7, 85.5), (0, 86.5), (-14, 90), (-26, 84), (-42, 90), (-41, 84), (-27, 77), (-14, 82), (-2, 78), (7, 80)), True)), 0, 1); a.put(scarf, ORANGE); a.put(scarf * a.dots(np.clip((Y - 80 * f - a.Y + 34) / -60 + .2, 0, .5), 7), EMBER)
    a.put(a.poly(turn(rrect(X - 82, Y - 248, X - 30, Y - 200, 7), 8, (X - 56, Y - 224))), '#4a3a30'); a.put(a.line([(X - 58, Y - 246), (X + 26, Y - 372)], w=6), '#4a3a30')
    # Light catching the edge that faces the sun
    edge = np.clip(fig - np.roll(np.roll(fig, -5, 1), 4, 0), 0, 1); a.put(edge, '#f3a259', .95)
    a.put(np.clip(1 - a.far(tip[0] + 22, tip[1] - 24, 96), 0, 1) ** 2, '#fff6dc', .95, 'screen')
    # Type
    a.put(a.text('THE', 74, 1420, 40, 'InterDisplay-Bold', 220), GLOW); a.put(a.text('OF NINTH STREET', w - 74, 1420, 40, 'InterDisplay-Bold', 220, 'r'), GLOW)
    H_ = 146; k = (w - 148) / measure('LAMPLIGHTER', H_, .46, .145, .06); a.put(a.worn(letters(a, 'LAMPLIGHTER', 74, 1444, H_, .46 * k, .145, .06 * k), .05), CREAM)
    a.put(a.text('Somebody has to switch the evening on.', 74, 1634, 30, 'InterDisplay-Medium'), '#a9b3b8'); a.put(a.text('A ONE CUBE PICTURE', w - 74, 1633, 21, 'InterDisplay-SemiBold', 120, 'r'), '#a9b3b8')
    return a.finish(.034)


# A stairwell seen from the top. Two people on it, and only one shadow agrees
def spy():
    a = Art(*P, ORANGE, 21); w, h = P
    cx, cy = 640, 720; n = 10
    a.a = a.ramp([(0, '#dd6325'), (1, '#c04815')], a.far(cx, cy, 1150))
    def sq(r, t):
        return [(cx + r * math.sqrt(2) * math.cos(math.radians(t + 45 + 90 * i)), cy + r * math.sqrt(2) * math.sin(math.radians(t + 45 + 90 * i))) for i in range(4)]
    R0 = 760; rs = [R0 * .735 ** i for i in range(n)]; ts = [i * 11 - 14 for i in range(n)]
    for i in range(n):
        o, q = sq(rs[i], ts[i]), sq(rs[i] * .80, ts[i] + 6.2)
        deep = i / (n - 1)
        # Four flights, each its own shade, as light falls from one side
        for s in range(4):
            j = (s + 1) % 4; base = [mix(CREAM, '#6d4a3a', deep), mix(ORANGE, INK, .25 + .6 * deep), mix('#33302f', INK, deep), mix('#c9b9a2', '#50382f', deep)][s]
            a.put(a.poly([o[s], o[j], q[j], q[s]]), base)
            m = 15; tr = []
            for t in range(m):
                f0, f1 = t / m, (t + .5) / m; L = lambda u, v, f: (u[0] + (v[0] - u[0]) * f, u[1] + (v[1] - u[1]) * f)
                tr.append([L(o[s], o[j], f0), L(o[s], o[j], f1), L(q[s], q[j], f1), L(q[s], q[j], f0)])
            a.put(a.poly(*tr), INK, .20 + .10 * (s % 2), 'mul' if s != 2 else 'normal'); a.put(a.poly(*[[p for p in T] for T in tr]), INK, .22)
        # Rail and its shade on the flight below
        q2 = sq(rs[i] * .795, ts[i] + 6.6); a.put(a.poly(q2) - a.poly(sq(rs[i] * .77, ts[i] + 6.9)), INK)
        if i < n - 1:
            a.put(np.clip(a.blur(a.poly(q2), 10 * (1 - deep) + 2) * a.poly(q2), 0, 1), mix('#241c1a', INK, deep), 1)
    a.put(a.poly(sq(rs[-1], ts[-1])), PALE); a.put(np.clip(1 - a.far(cx, cy, 250), 0, 1) ** 2, '#ffd9a8', .55, 'screen')
    # Two people, drawn flat like the stairs. One shadow falls the wrong way
    def runner(x, y, s, t, c, sh, L, flip=1, case=True):
        T = lambda *p: turn([(x + flip * u * s, y - v * s) for u, v in p], t, (x, y))
        shape = lambda T: np.clip(a.line(T((0, 46), (19, 40), (13, 12)), w=[15 * s, 12 * s, 7 * s]) + a.poly(T((10, 14), (10, 6), (27, 9), (26, 13))) + a.line(T((-3, 46), (-13, 24), (-37, 30)), w=[15 * s, 12 * s, 7 * s]) + a.poly(T((-35, 34), (-43, 33), (-45, 17), (-40, 16)))
            + a.poly(smooth(T((-12, 38), (-9, 60), (-2, 78), (11, 80), (17, 72), (10, 52), (9, 40), (-2, 42), (-20, 34)), True)) + a.line(T((10, 75), (21, 57), (34, 67)), w=[10 * s, 8 * s, 6 * s]) + a.line(T((2, 75), (-15, 63), (-23, 44)), w=[10 * s, 8 * s, 6 * s])
            + a.line(T((9, 78), (14, 87)), w=7 * s) + a.disc(*T((16, 92))[0], 8.6 * s) + (a.poly(T((-33, 45), (-13, 42), (-15, 27), (-35, 30))) if case else 0), 0, 1)
        S_ = lambda *p: turn([(x + flip * (u * s - v * s * L[0]), y - v * s * L[1]) for u, v in p], t, (x, y))
        a.put(shape(S_) * np.clip(1.1 - a.far(x, y, 230 * s) * .5, 0, 1), sh, .9); a.put(shape(T), c)
    runner(388, 1046, 1.35, 3, INK, '#1f1a19', (1.35, -.62)); runner(806, 352, .92, 187, PALE, '#0f0e0f', (1.1, -.5), -1, False)
    # Title block, set hard against the edge
    a.put(a.poly([(0, 1282), (w, 1282), (w, h), (0, h)]), CREAM)
    H_ = 176; k = (w - 140) / measure('DOUBLE BACK', H_, .46, .15, .055); g = .055 * k; W_ = .46 * k; a.put(a.worn(letters(a, 'DOUBLE', 70, 1330, H_, W_, .15, g), .05), INK); a.put(a.worn(letters(a, 'BACK', w - 70, 1330, H_, W_, .15, g, 'r'), .05), ORANGE)
    a.put(a.text('Eleven floors. One way down. Nobody is who went up.', 70, 1578, 31, 'InterDisplay-SemiBold'), INK)
    a.put(a.text('AN INVENTED THRILLER FROM ONE CUBE PICTURES', 70, 1624, 21, 'InterDisplay-SemiBold', 90), '#6b6058')
    return a.finish(.036)


# The beast is as tall as the weather, and curious about lanterns
def river():
    a = Art(*P, '#dfd2b8', 31); w, h = P
    a.a = a.ramp([(0, '#24445a'), (.30, '#5d7f80'), (.55, '#dcb27a'), (.70, '#efd6a6'), (1, '#efd6a6')], a.down(0, 1180))
    cx, cy = 600, 560; a.put(a.disc(cx, cy, 300), '#f6e6c2'); a.put(a.ring(cx, cy, 330, 3), '#f6e6c2', .5); a.put(a.ring(cx, cy, 372, 2), '#f6e6c2', .3)
    def ridge(y, amp, cell, seed, c, a_=1, trees=0):
        n = fbm(w, 8, cell, seed, 4)[4]; top = y - amp * n; m = np.clip(a.Y - top[None, :], 0, 1); a.put(m, c, a_)
        if trees:
            r = np.random.default_rng(seed); T = []
            for x in range(-10, w, 13):
                q = r.uniform(.6, 1.25) * trees; b = top[min(max(x, 0), w - 1)] + 8; T.append([(x - q * .26, b), (x, b - q), (x + q * .26, b)])
            a.put(a.poly(*T), c, a_)
    ridge(960, 190, 420, 5, '#a9a07c'); ridge(1030, 170, 330, 9, '#7d8f74', 1, 34); ridge(1110, 150, 300, 14, '#54745f', 1, 56)
    # Water
    a.put((a.Y > 1112) * 1., a.ramp([(0, '#e9cf9c'), (.35, '#7fa09a'), (1, '#1d3b49')], a.down(1112, h)))
    # Fenwalker: legs like tide posts, a back like a hill with its own small wood, a head that hangs low
    body = '#22382f'; rim = '#e8a256'
    legs = [[(352, 700), (300, 900), (330, 1010), (306, 1290)], [(470, 760), (452, 930), (474, 1040), (456, 1240)], [(790, 760), (812, 940), (786, 1050), (806, 1236)], [(902, 690), (946, 880), (914, 1020), (944, 1300)]]
    L = sum(a.line(smooth(p), w=[104, 66, 46, 40, 34, 40]) for p in legs)
    feet = a.poly(*[smooth([(x - 42, y + 2), (x - 22, y - 34), (x + 22, y - 34), (x + 42, y + 2), (x, y + 12)], True) for x, y in ((306, 1294), (456, 1244), (806, 1240), (944, 1304))])
    hill = a.poly(smooth([(262, 770), (236, 640), (318, 490), (470, 400), (640, 372), (806, 408), (938, 500), (1004, 640), (982, 780), (880, 842), (740, 812), (620, 836), (480, 812), (360, 846)], True))
    # Shaggy underside
    r = np.random.default_rng(8); sh = []
    for x in range(250, 912, 9):
        y = 770 + 46 * math.sin((x - 250) / 746 * math.pi) + 14 * math.sin(x / 33); q = r.uniform(30, 96); sh.append([(x - 9, y - 40), (x + 9, y - 40), (x + r.uniform(-8, 8), y + q)])
    neck = a.line(smooth([(860, 530), (1020, 588), (1102, 730), (1046, 872), (926, 926)]), w=[250, 170, 112, 92, 88])
    head = a.poly(smooth([(962, 880), (930, 866), (868, 884), (800, 930), (770, 968), (784, 992), (830, 990), (900, 984), (958, 966), (986, 920)], True))
    ear = a.poly(smooth([(968, 886), (1034, 908), (1066, 958), (1012, 948), (964, 924)], True))
    # Trees on its back
    T = []
    for x in range(330, 900, 26):
        y = 372 + 95 * ((x - 640) / 300) ** 2 + 26; q = r.uniform(60, 150) * (1 - .35 * abs(x - 620) / 300); T += [[(x - q * .23, y), (x, y - q), (x + q * .23, y)], [(x - q * .17, y - q * .42), (x, y - q * 1.12), (x + q * .17, y - q * .42)]]
    beast = np.clip(L + feet + hill + a.poly(*sh) + neck + head + ear + a.poly(*T), 0, 1)
    refl = np.zeros_like(beast); y0 = 1290
    k = np.arange(y0, h); src = np.clip(2 * y0 - k, 0, h - 1); refl[y0:] = beast[src]; wob = (np.sin(a.Y / 9) * (a.Y - y0) / 26).astype(int); refl = np.take_along_axis(refl, np.clip(a.X.astype(int) + wob, 0, w - 1), 1) * (a.Y > y0)
    a.put(refl * np.clip(np.sin(a.Y / 3.4) * 2 + .9, 0, 1) * np.clip(1.15 - (a.Y - y0) / 420, 0, 1), '#17303a', .8)
    a.put(beast, a.ramp([(0, '#3d5a43'), (.5, body), (1, '#1a2a2b')], a.down(300, 1250)))
    lit = np.clip(beast - np.roll(np.roll(beast, 6, 0), 3, 1), 0, 1); a.put(lit * (a.Y < 1000), rim, .9)
    # Moss: short strokes that follow the back
    ms = [];
    for _ in range(520):
        x = r.uniform(290, 960); y = r.uniform(430, 800); d = r.uniform(14, 40); s = (x - 620) / 700; ms.append([(x, y), (x + d * s + 2, y + d)])
    a.put(a.line(*ms, w=3) * hill, '#6f8b58', .55); a.put(a.line(*[[(x + 4, y + 7), (u + 4, v + 7)] for (x, y), (u, v) in ms[:240]], w=3) * hill, '#16241f', .7)
    a.put(a.disc(858, 926, 8), '#f8dd9b'); a.put(a.disc(860, 926, 3.4), INK); a.put(a.line(bez((786, 978), (820, 972), (850, 976), (872, 962)), w=3), '#101c1a')
    # Raft, its keeper and the light it came to see
    lx, ly = 640, 1010
    a.put(np.clip(1 - a.far(lx, ly, 250), 0, 1) ** 2.2, '#ffd58a', .85, 'screen')
    a.put(a.line([(560, 1206), (596, 1000), (lx, 966)], w=6), INK); a.put(a.line([(lx, 966), (lx, 988)], w=3), INK)
    a.put(a.poly(rrect(lx - 17, 988, lx + 17, 1030, 7)), '#fff0c4'); a.put(a.line([(lx - 19, 988), (lx + 19, 988)], [(lx - 19, 1031), (lx + 19, 1031)], w=5), INK)
    kid = np.clip(a.poly(smooth([(500, 1204), (498, 1146), (512, 1106), (534, 1096), (556, 1110), (570, 1204)], True), smooth([(506, 1092), (500, 1056), (524, 1026), (552, 1034), (566, 1064), (556, 1096), (532, 1106)], True), smooth([(506, 1050), (490, 1022), (512, 1014), (530, 1030)], True)) + a.line([(546, 1126), (574, 1116), (584, 1096)], w=13), 0, 1)
    a.put(kid, '#b5471b'); a.put(a.disc(545, 1072, 17, 20), '#f3d6a6'); a.put(a.discs([(543, 1070, 2.4), (554, 1070, 2.4)]), INK); a.put(np.clip(kid - np.roll(kid, -5, 1), 0, 1), '#ffc777', .9)
    logs = [rrect(440 + i * 4, 1196 + i * 13, 716 + i * 8, 1212 + i * 13, 8) for i in range(3)]; a.put(a.poly(*logs), INK); a.put(a.line(*[[(450 + i * 4, 1199 + i * 13), (706 + i * 8, 1199 + i * 13)] for i in range(3)], w=2.5), '#d99a56')
    for i in range(26):
        y = 1150 + i * 14 + r.uniform(-4, 4); q = r.uniform(30, 160) * (1 + i / 26); x = r.uniform(-60, w); a.put(a.line([(x, y), (x + q, y)], w=[0, 3, 0]), '#f3dba6' if i < 14 else '#4d7680', .6)
    for i in range(9):
        y = 1244 + i * 13; a.put(a.line([(lx - 60 + 7 * i, y), (lx + 60 - 5 * i, y)], w=[0, 5, 0]), '#ffd58a', .75 - i * .07)
    a.put(a.text('Beneath the', w / 2, 1462, 66, 'Caladea-Italic', 0, 'm'), PALE); a.put(a.worn(a.text('FENWALKER', w / 2, 1572, 128, 'Caladea-Bold', 60, 'm'), .05), PALE)
    a.put(a.text('Follow the water. Feed the lantern. Do not wake its trees.', w / 2, 1624, 25, 'Caladea-Italic', 20, 'm'), '#cfd3c0')
    return a.finish(.034)


# Five staves leave a projector and become its light
def orchestra():
    a = Art(*P, '#1f1e20', 41); w, h = P
    a.a = a.ramp([(0, '#232226'), (1, '#19181a')], a.down())
    ox, oy = 214, 1196; ang = [-73, -64.5, -56, -47.5, -39]; far = 1500
    end = lambda t, d=far: (ox + d * math.cos(math.radians(t)), oy + d * math.sin(math.radians(t)))
    beam = a.poly([(ox, oy), end(-73), end(-39)]); d = np.hypot(a.X - ox, a.Y - oy)
    a.put(beam, a.ramp([(0, '#e9b877'), (.35, '#a96a3a'), (1, '#4c3229')], d / 1300), .50 * np.clip(1.15 - d / 1350, 0, 1))
    a.put(a.dry(beam, -56, .55, 2, 120), '#f0c58c', .16 * np.clip(1.2 - d / 1300, 0, 1))
    for t in ang:
        a.put(a.poly([(ox, oy), (end(t)[0] - 3.2, end(t)[1] - 2), (end(t)[0] + 3.2, end(t)[1] + 2)]), CREAM)
    # Notes ride the staves and grow with distance
    def note(d, k, L, solid, c):
        t = ang[0] + 8.5 * k; x, y = end(t, d); s = d * .050; T = lambda p: turn([(x + u * s, y + v * s) for u, v in p], t, (x, y)); m = a.poly(T(turn(arc(0, 0, 1, 0, 360, 60, .70), -20)))
        if not solid:
            m = np.clip(m - a.poly(T(turn(arc(0, 0, .68, 0, 360, 60, .36), -38))), 0, 1)
        top = T([(.87, -L)])[0]; a.put(np.clip(m + a.line([T([(.87, -.2)])[0], top], w=s * .17, ends=False), 0, 1), c)
        return T, s
    for d_, k, len_, sol, c in ((390, 2, 2.9, True, CREAM), (800, 3.5, 3.0, True, CREAM), (985, 2.5, 3.0, False, ORANGE), (1130, 1.5, 2.8, True, CREAM), (1200, 3.0, 2.8, True, ORANGE)):
        note(d_, k, len_, sol, c)
    (A, s0), (B, s1) = note(560, 1.5, 2.9, True, ORANGE), note(690, 1.5, 2.6, True, ORANGE)
    p, q = A([(.79, -2.9)])[0], B([(.95, -2.6)])[0]; p2, q2 = A([(.79, -2.3)])[0], B([(.95, -2.1)])[0]; a.put(a.poly([p, q, q2, p2]), ORANGE)
    # The projector: two reels, one body, honest and small
    b = INK; lamp = '#cbbda6'
    a.put(a.disc(120, 1110, 74), lamp); a.put(a.disc(120, 1110, 66), '#2b2a2c'); a.put(a.disc(64 + 200, 1040 + 260, 60), lamp); a.put(a.disc(264, 1300, 53), '#2b2a2c')
    a.put(a.discs([(120 + 36 * math.cos(q), 1110 + 36 * math.sin(q), 14) for q in np.arange(5) * 1.2566]), lamp); a.put(a.discs([(264 + 28 * math.cos(q + .4), 1300 + 28 * math.sin(q + .4), 11) for q in np.arange(5) * 1.2566]), lamp)
    a.put(a.poly(rrect(74, 1178, 214, 1290, 14)), lamp); a.put(a.poly(turn(rrect(196, 1172, 246, 1216, 6), -56, (214, 1196))), CREAM); a.put(a.poly(rrect(92, 1200, 160, 1222, 4), rrect(92, 1236, 136, 1246, 4), rrect(92, 1256, 136, 1266, 4)), '#2b2a2c'); a.put(a.disc(184, 1252, 13), ORANGE)
    a.put(a.line([(110, 1290), (84, 1352)], [(196, 1290), (222, 1352)], [(150, 1290), (152, 1352)], w=9), lamp)
    a.put(a.poly([(78, 1352), (w - 78, 1352), (w - 78, 1354), (78, 1354)]), lamp, .8)
    a.put(a.text('Night Score', 74, 1472, 118, 'InterDisplay-Medium', -28), CREAM)
    a.put(a.text('An orchestra, a dark hall, and the films', 78, 1532, 32, 'InterDisplay-Regular'), '#b9ad9a'); a.put(a.text('you only half remember.', 78, 1574, 32, 'InterDisplay-Regular'), '#b9ad9a')
    a.put(a.text('Ninety players', w - 78, 1532, 32, 'InterDisplay-Regular', 0, 'r'), ORANGE); a.put(a.text('One projector', w - 78, 1574, 32, 'InterDisplay-Regular', 0, 'r'), ORANGE)
    return a.finish(.030)


def layer(a, iso, z, hgt, ang, col, side=1.5, body=INK, top=True, inset=.055, rad=.11, shade=(1, .80, .62), tiles=3):
    """One turned layer of a cube. col(face, i) gives a tile's colour; faces: 0 top, then the sides."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang)); R = lambda x, y: (x * c - y * s, x * s + y * c); u = 2 * side / tiles
    vx, vy = math.sin(iso.yaw), math.cos(iso.yaw)
    for f, (nx, ny) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
        n = R(nx, ny); d = n[0] * vx + n[1] * vy
        if d <= .02:
            continue
        tx, ty = -ny, nx
        def at(q, zz):
            x, y = nx * side + tx * q, ny * side + ty * q; return iso.p(*R(x, y), zz)
        a.put(a.poly([at(-side, z), at(side, z), at(side, z + hgt), at(-side, z + hgt)]), body)
        lit = shade[1] if n[0] * 1 - n[1] * .4 > 0 else shade[2]
        for i in range(tiles):
            q0 = -side + i * u; r_ = rrect(q0 + inset * u, z + inset * u, q0 + u - inset * u, z + hgt - inset * u, rad * u)
            a.put(a.poly([at(x, y) for x, y in r_]), mix(col(f + 1, i), '#5a3f30', (1 - lit) * .9))
    if top:
        a.put(a.poly([iso.p(*R(x, y), z + hgt) for x, y in ((-side, -side), (side, -side), (side, side), (-side, side))]), body)
        for i in range(tiles):
            for j in range(tiles):
                x0, y0 = -side + i * u, -side + j * u; c_ = col(0, i * tiles + j)
                if c_:
                    a.put(a.poly([iso.p(*R(x, y), z + hgt) for x, y in rrect(x0 + inset * u, y0 + inset * u, x0 + u - inset * u, y0 + u - inset * u, rad * u)]), c_)
    return R


# A town built on a cube, and the evening it was turned while a parcel was still out for delivery
def city():
    a = Art(*P, '#c94f1a', 51); w, h = P; r = np.random.default_rng(12)
    a.a = a.ramp([(0, '#dd6a28'), (.7, '#c64a17'), (1, '#9c3410')], a.down())
    a.put(a.disc(640, 560, 470), '#e88644', .55); a.put(a.dots(np.clip(1 - a.far(640, 560, 640), 0, 1) ** 1.2 * .5, 13, 20), '#f3b069', .5)
    iso = Iso(640, 1010, 186, 45, 32); wall = [CREAM, '#cdbfa8', '#36536a', '#3a3837', '#e0a35d']
    def block(z, ang, seed):
        q = np.random.default_rng(seed)
        R = layer(a, iso, z, 1, ang, lambda f, i: '#3a3536' if f else None, tiles=3)
        # Every tile of the old faces is a house front: windows, a few lit
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for nx, ny in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            n = R(nx, ny)
            if n[0] * math.sin(iso.yaw) + n[1] * math.cos(iso.yaw) <= .02:
                continue
            k = .92 if n[0] - n[1] * .4 > 0 else .66
            for i in range(3):
                x0 = -1.5 + i; c0 = wall[int(q.integers(0, 5))]; tx, ty = -ny, nx
                at = lambda u, v: iso.p(*R(nx * 1.5 + tx * u, ny * 1.5 + ty * u), v)
                a.put(a.poly([at(u, v) for u, v in rrect(x0 + .06, z + .06, x0 + .94, z + .94, .08)]), rgb(c0) * k)
                W, Lt = [], []
                for ix in range(4):
                    for iz in range(4):
                        u, v = x0 + .17 + ix * .185, z + .17 + iz * .19; (Lt if q.random() < .24 else W).append([at(*p) for p in ((u, v), (u + .11, v), (u + .11, v + .12), (u, v + .12))])
                dark = c0 in ('#3a3837', '#36536a'); a.put(a.poly(*W), '#22262b' if not dark else '#17191c', .85); a.put(a.poly(*Lt), '#ffd58c')
    block(0, 0, 3); block(1, 0, 8); block(2.0, 27, 14)
    # Rooftops on the turned layer
    c, s = math.cos(math.radians(27)), math.sin(math.radians(27)); R = lambda x, y: (x * c - y * s, x * s + y * c)
    a.put(a.poly([iso.p(*R(x, y), 3) for x, y in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5))]), '#4a4340')
    a.put(a.line(*[[iso.p(*R(q, -1.5), 3), iso.p(*R(q, 1.5), 3)] for q in (-.5, .5)], *[[iso.p(*R(-1.5, q), 3), iso.p(*R(1.5, q), 3)] for q in (-.5, .5)], w=26), '#2a2727')
    a.put(a.line(*[[iso.p(*R(q, -1.5 + t * .3), 3), iso.p(*R(q, -1.38 + t * .3), 3)] for q in (-.5, .5) for t in range(10)], w=3), '#d9b27a')
    B = []
    H = {(0, 0): 1.35, (1, 0): 2.0, (2, 0): 1.15, (0, 1): 1.0, (1, 1): 1.3, (2, 1): .85, (0, 2): .55, (1, 2): .62, (2, 2): .42}
    for (i, j), hh in H.items():
        x, y = i - 1, j - 1
        for dx, dy, f, g in ((-.17, -.16, 1, .19), (.18, .15, .72, .17), (.19, -.18, .55, .14), (-.18, .19, .42, .15)):
            B.append((x + dx, y + dy, g, hh * f))
    vx, vy = math.sin(iso.yaw), math.cos(iso.yaw); B.sort(key=lambda b: (lambda q: q[0] * vx + q[1] * vy)(R(b[0], b[1])))
    for k, (x, y, g, hh) in enumerate(B):
        c0 = [CREAM, '#36536a', '#d8762f', '#cdbfa8', '#3f3b3a', '#e0a35d'][(k * 5 + 2) % 6]
        for nx, ny in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            n = R(nx, ny)
            if n[0] * vx + n[1] * vy <= .02:
                continue
            kk = .95 if n[0] - n[1] * .4 > 0 else .62; tx, ty = -ny, nx; at = lambda u, v: iso.p(*R(x + nx * g + tx * u, y + ny * g + ty * u), 3 + v)
            a.put(a.poly([at(-g, 0), at(g, 0), at(g, hh), at(-g, hh)]), rgb(c0) * kk)
            W, Lt = [], []
            for u in np.arange(-g + .045, g - .05, .088):
                for v in np.arange(.09, hh - .08, .125):
                    (Lt if r.random() < .28 else W).append([at(*p) for p in ((u, v), (u + .045, v), (u + .045, v + .07), (u, v + .07))])
            a.put(a.poly(*W), '#1c2126', .7); a.put(a.poly(*Lt), '#ffdc98')
        a.put(a.poly([iso.p(*R(x + u, y + v), 3 + hh) for u, v in ((-g, -g), (g, -g), (g, g), (-g, g))]), np.clip(rgb(c0) * 1.12, 0, 1))
        if hh > 1.2:
            q = iso.p(*R(x, y), 3 + hh); a.put(a.line([q, (q[0], q[1] - 70)], w=4), INK); a.put(a.disc(q[0], q[1] - 72, 6), '#ffdc98')
    # The turn, drawn as speed
    for t, ww, al in ((1.86, 7, .9), (2.02, 4, .6), (2.16, 2.5, .4)):
        pts = [iso.p(t * 1.08 * math.cos(q), t * 1.08 * math.sin(q), 2.5) for q in np.linspace(.62, 1.42, 40)]; a.put(a.line(pts, w=[0, ww, ww]), CREAM, al)
        pts = [iso.p(t * 1.08 * math.cos(q), t * 1.08 * math.sin(q), 2.5) for q in np.linspace(-1.02, -.32, 40)]; a.put(a.line(pts, w=[0, ww, ww]), CREAM, al)
    # The courier: over the gap, parcel on the rack
    X, Y, k = 236, 372, 1.28; T = lambda pts: turn([(X + u * k, Y + v * k) for u, v in pts], -20, (X, Y))
    w1, w2 = T([(-46, 0)])[0], T([(50, 0)])[0]
    for q in (w1, w2):
        a.put(a.ring(*q, 31 * k, 8), INK); a.put(a.line(*[[q, (q[0] + 28 * k * math.cos(t), q[1] + 28 * k * math.sin(t))] for t in np.arange(6) * 1.047], w=1.6), INK)
    a.put(a.line(T([(-46, 0), (-6, -2), (34, -46), (-20, -46), (-46, 0)]), T([(-6, -2), (-20, -46), (-24, -58)]), T([(50, 0), (32, -58), (44, -70)]), w=8), INK)
    a.put(np.clip(a.line(T([(-22, -64), (12, -36), (-4, -2)]), w=[25, 19, 13]) + a.line(T([(-22, -62), (-4, -128)]), w=[29, 35]) + a.line(T([(0, -122), (24, -92), (44, -72)]), w=[17, 13, 12]) + a.line(T([(-22, -62), (2, -26), (-14, 8)]), w=[22, 17, 13]) + a.disc(*T([(8, -152)])[0], 21), 0, 1), '#20303d')
    a.put(a.poly(T(smooth([(-12, -154), (-4, -176), (22, -176), (32, -158), (10, -160)], True))), CREAM); a.put(a.poly(T(smooth([(-2, -132), (-50, -146), (-80, -126), (-124, -138), (-114, -120), (-74, -106), (-44, -126), (-4, -118)], True))), CREAM)
    a.put(a.poly(T(rrect(-86, -92, -34, -48, 4))), '#f3b45d'); a.put(a.line(T([(-60, -92), (-60, -48)]), T([(-86, -70), (-34, -70)]), w=4), EMBER)
    H_ = 178; k = (w - 140) / measure('TURNING CITY', H_, .42, .14, .055); a.put(a.worn(letters(a, 'TURNING CITY', 70, 1392, H_, .42 * k, .14, .055 * k), .05), CREAM)
    a.put(a.text('THE', 72, 1370, 34, 'InterDisplay-Bold', 220), '#ffdc98')
    a.put(a.text('One parcel. Nine streets. They keep moving.', 72, 1624, 32, 'InterDisplay-SemiBold'), '#ffdcae')
    return a.finish(.026)


# Pen, ink and too many doors
def doors():
    a = Art(*Q, '#e8dcc3', 61); w, h = Q; r = np.random.default_rng(4); ink = '#22262a'
    a.a *= (1 - .10 * fbm(w, h, 340, 2, 4))[..., None]
    a.put(a.disc(930, 470, 330) * (.75 + .25 * fbm(w, h, 60, 9)), '#8fa588', .75); a.put(a.disc(930, 470, 214), '#f3ead6')
    def pen(*paths, w=4, c=ink):
        out = []
        for p in paths:
            q = []
            for (x0, y0), (x1, y1) in zip(p, p[1:]):
                n = max(2, int(math.dist((x0, y0), (x1, y1)) / 16)); q += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
            q.append(p[-1]); j = np.cumsum(r.normal(0, .42, (len(q), 2)), 0); j -= np.linspace(0, 1, len(q))[:, None] * j[-1]
            out.append([(x + u, y + v) for (x, y), (u, v) in zip(q, j)])
        a.put(a.line(*out, w=w), c)
    def wash(p, c, al=1.):
        m = a.poly([(x + 3, y + 2) for x, y in p]); a.put(m * (.82 + .18 * fbm(w, h, 40, int(p[0][0]) + 3)), c, al)
    def hatch(p, step, ang, ww=2.2, al=.8):
        t = math.radians(ang); xs, ys = zip(*p); cx, cy = sum(xs) / len(xs), sum(ys) / len(ys); L = []
        for q in np.arange(-420, 420, step):
            L.append([(cx + q * math.cos(t) - 460 * math.sin(t), cy + q * math.sin(t) + 460 * math.cos(t)), (cx + q * math.cos(t) + 460 * math.sin(t), cy + q * math.sin(t) - 460 * math.cos(t))])
        a.put(a.line(*L, w=ww) * a.poly(p) * (fbm(w, h, 50, int(cx)) > .18), ink, al)
    # Hill
    hill = [(0, h)] + smooth([(-20, 1130), (260, 1070), (640, 1040), (1010, 1078), (1390, 1150)]) + [(w, h)]
    a.put(a.poly(hill), '#6f8a68'); wash(hill, '#6f8a68'); pen(smooth([(-20, 1130), (260, 1070), (640, 1040), (1010, 1078), (1390, 1150)]), w=5)
    # The house is five rooms stacked by somebody who was turning them at the time
    rooms = [(520, 1062, 360, 176, -2, '#f0e4cc'), (560, 886, 300, 166, 5, '#d9834f'), (500, 722, 330, 160, -6, '#f0e4cc'), (566, 560, 250, 158, 7, '#7e9aa8'), (520, 404, 210, 140, -5, '#f0e4cc')]
    box = lambda cx, by, bw, bh, t: turn([(cx - bw / 2, by), (cx + bw / 2, by), (cx + bw / 2, by - bh), (cx - bw / 2, by - bh)], t, (cx, by))
    for cx, by, bw, bh, t, c in rooms:
        p = box(cx, by, bw, bh, t); T = lambda q: turn([(cx + u, by + v) for u, v in q], t, (cx, by)); sd = T([(bw / 2, 0), (bw / 2 + 70, -26), (bw / 2 + 70, -bh - 12), (bw / 2, -bh)])
        wash(sd, mix(c, ink, .38)); hatch(sd, 11, 24 + t); pen(sd + sd[:1], w=4); wash(p, c); pen(p + p[:1], w=5); hatch(T([(bw / 2 - 46, 0), (bw / 2, 0), (bw / 2, -bh), (bw / 2 - 30, -bh)]), 13, 24, 1.8, .55)
        pen(T([(-bw / 2 - 10, -bh), (bw / 2 + 10, -bh)]), w=9)
    # Roof
    roof = turn([(394, 268), (650, 252), (548, 96)], -3, (520, 260)); side = turn([(650, 252), (704, 224), (548, 96)], -3, (520, 260)); wash(side, '#20262b'); wash(roof, '#3b4148'); pen(roof + roof[:1], w=5); hatch(roof, 15, -60, 2.4, .7)
    ch = turn(rrect(596, 90, 640, 176, 2), 8, (618, 170)); wash(ch, '#d9834f'); pen(ch + ch[:1], w=4)
    for i, q in enumerate(((628, 66, 13), (652, 40, 18), (690, 16, 22))):
        pen(arc(*q, 20, 320, 26), w=3)
    # Doors: upright, sideways, upside down, on the roof. One is right
    def door(x, y, s, t, c, knob=1, open_=False):
        T = lambda q: turn([(x + u * s, y + v * s) for u, v in q], t, (x, y)); f = T([(-24, 0), (-24, -66)] + arc(0, -66, 24, 180, 360, 18) + [(24, 0)])
        wash(f, c); pen(f + f[:1], w=4)
        if open_:
            o = T([(-24, 0), (-52, 12), (-52, -72), (-40, -92), (-24, -72)]); wash(o, '#8c3d17'); pen(o + o[:1], w=4)
        else:
            pen(T(rrect(-15, -58, 15, -38, 3)), T(rrect(-15, -30, 15, -8, 3)), w=2.4)
        a.put(a.disc(*T([(15 * knob, -34)])[0], 3.6 * s), ink if not open_ else '#ffe2a0'); return T
    blue, rust, gr, cr = '#5f8296', '#b9562a', '#5f7a58', '#f6ecd8'
    door(420, 1056, 1.25, -2, gr); door(540, 1052, 1.0, -2, blue, -1); door(640, 960, 1.0, 178, cr); door(470, 878, 1.1, 5, cr); door(566, 838, .92, 95, blue); door(662, 895, 1.08, 5, '#ffd98a', 1, True); door(400, 722, 1.1, -6, blue); door(500, 612, .95, 174, rust); door(610, 704, 1.15, -6, gr, -1)
    door(500, 548, 1.05, 7, rust); door(610, 480, .85, 97, cr); door(462, 398, 1.0, -5, gr); door(566, 390, 1.0, -5, blue, -1); door(470, 214, .72, -58, cr)
    # The right one: small, lit, half way up, with nobody's ladder against it
    a.put(np.clip(1 - a.far(664, 858, 130), 0, 1) ** 2, '#ffd27c', .7, 'screen')
    # Ladder
    l0, l1 = (872, 1072), (742, 742); d = np.array(l1) - np.array(l0); nrm = np.array([-d[1], d[0]]) / math.hypot(*d) * 17
    pen([tuple(l0 + nrm), tuple(l1 + nrm)], [tuple(l0 - nrm), tuple(l1 - nrm)], *[[tuple(l0 + d * f + nrm), tuple(l0 + d * f - nrm)] for f in np.linspace(.05, .95, 13)], w=5)
    # Somebody small, a lantern, and a dog that already knows
    X, Y = 978, 1092
    a.put(np.clip(1 - a.far(X + 58, Y - 74, 170), 0, 1) ** 2, '#ffcf73', .9, 'screen')
    coat = smooth([(X - 34, Y - 8), (X - 26, Y - 76), (X - 4, Y - 98), (X + 18, Y - 78), (X + 28, Y - 6)], True); wash(coat, '#d2561e'); pen(coat + coat[:1], w=4); pen([(X - 14, Y - 6), (X - 14, Y + 22), (X - 2, Y + 22)], [(X + 12, Y - 6), (X + 12, Y + 22), (X + 25, Y + 22)], w=6)
    hd = arc(X - 2, Y - 116, 25, 0, 360, 40); wash(hd, '#f3e4cb'); hair = smooth([(X - 28, Y - 104), (X - 34, Y - 136), (X - 4, Y - 152), (X + 24, Y - 132), (X + 4, Y - 126), (X - 14, Y - 118), (X - 20, Y - 98)], True); pen(hd, w=4); a.put(a.poly(hair), ink); a.put(a.discs([(X + 6, Y - 116, 2.8), (X + 17, Y - 116, 2.8)]), ink)
    pen([(X + 14, Y - 68), (X + 42, Y - 84), (X + 58, Y - 104)], w=8, c='#a6431a'); pen([(X + 58, Y - 106), (X + 58, Y - 92)], w=3); ln = rrect(X + 46, Y - 92, X + 70, Y - 58, 5); a.put(a.poly(ln), '#fff0bd'); pen(ln + ln[:1], w=3.5)
    D = smooth([(1094, 1112), (1088, 1072), (1104, 1050), (1142, 1050), (1160, 1022), (1182, 1016), (1196, 1034), (1180, 1052), (1172, 1112), (1160, 1112), (1152, 1082), (1116, 1084), (1108, 1112)], True); D = [(2 * 1140 - x, y + 4) for x, y in D]; a.put(a.poly(D), ink); pen(smooth([(1188, 1058), (1212, 1036), (1208, 1012)]), w=7)
    for _ in range(90):
        x = r.uniform(0, w); y = 1112 + r.uniform(0, 74) + 60 * abs(x - 660) / 660; pen([(x, y), (x + r.uniform(-4, 4), y - r.uniform(10, 24))], w=2.4)
    # Title in the hill
    a.put(a.text('THE HOUSE WITH THE', 80, 1246, 40, 'Caladea-Bold', 150), '#f5ecd8'); a.put(a.worn(a.text('Wrong Doors', 74, 1326, 98, 'Caladea-BoldItalic', -10), .04), '#f5ecd8')
    a.put(a.text('A puzzle in fourteen knocks', w - 80, 1322, 33, 'Caladea-Italic', 0, 'r'), '#22302a')
    return a.finish(.022)


# A tape, tucked in
def blankets():
    a = Art(*Q, '#6d8797', 71); w, h = Q; r = np.random.default_rng(3)
    a.a = a.ramp([(0, '#7d98a6'), (1, '#4f6b7c')], np.clip((a.X + a.Y) / 2700, 0, 1))
    # Sheet folds
    for i in range(16):
        x = r.uniform(-100, w); y = r.uniform(-60, 700); p = smooth([(x, y), (x + r.uniform(60, 180), y + r.uniform(40, 120)), (x + r.uniform(160, 420), y + r.uniform(80, 260))]); q = a.blur(a.line(p, w=[0, 26, 0]), 9); a.put(q, '#39525f', .35); a.put(np.roll(q, (-13, -9), (0, 1)), '#a9bfc8', .35)
    # Pillow
    pil = smooth([(228, 238), (420, 262), (680, 246), (940, 262), (1132, 236), (1118, 420), (1108, 560), (1140, 742), (930, 726), (680, 740), (420, 724), (224, 746), (250, 560), (240, 420)], True)
    m = a.poly(pil); a.put(np.roll(a.blur(m, 24), (26, 20), (0, 1)), '#22333e', .6); a.put(m, a.ramp([(0, '#f6eee0'), (1, '#d9cbb4')], a.down(230, 760)))
    a.put((a.blur(m, 26) < .82) * m, '#cbbba2', .35)
    for s in ([(250, 262), (330, 330), (392, 352)], [(1110, 262), (1040, 330), (980, 356)], [(250, 720), (330, 650), (380, 640)], [(1112, 716), (1040, 650), (990, 640)], [(300, 470), (360, 480), (396, 510)], [(1070, 480), (1010, 492), (980, 520)]):
        q = a.blur(a.line(smooth(s), w=[2, 16, 0]), 5); a.put(q, '#a8957c', .55); a.put(np.roll(q, -10, 0), '#fffaf0', .6)
    a.put(np.clip(a.line(pil + pil[:1], w=3.5), 0, 1), '#b9a78d')
    # The cassette
    X0, Y0, X1, Y1 = 366, 392, 994, 800; T = lambda p: turn(p, -5, (680, 600)); body = a.poly(T(rrect(X0, Y0, X1, Y1, 26)))
    a.put(np.roll(a.blur(body, 16), (18, 12), (0, 1)), '#6e5c48', .55); a.put(body, '#2b2a2c'); a.put(np.clip(body - np.roll(body, (5, 3), (0, 1)), 0, 1), '#77706a', .9)
    a.put(a.poly(T(rrect(X0 + 38, Y0 + 34, X1 - 38, Y1 - 88, 14))), '#f1e5cf')
    for i, c in enumerate((ORANGE, '#e39a4d', '#2f5d7c')):
        a.put(a.poly(T([(X0 + 38, Y0 + 210 + i * 26), (X1 - 38, Y0 + 210 + i * 26), (X1 - 38, Y0 + 231 + i * 26), (X0 + 38, Y0 + 231 + i * 26)])), c)
    a.put(a.poly(T(rrect(X0 + 118, Y0 + 116, X1 - 118, Y0 + 262, 73))), '#2b2a2c')
    for sx in (-1, 1):
        cx, cy = T([(680 + sx * 122, Y0 + 189)])[0]; a.put(a.disc(cx, cy, 52), '#f1e5cf'); a.put(a.discs([(cx + 40 * math.cos(t + .3), cy + 40 * math.sin(t + .3), 6.5) for t in np.arange(6) * 1.047]), '#2b2a2c')
        # Eyes shut
        a.put(a.line(turn(arc(cx, cy - 7, 23, 22, 158, 30), -5, (cx, cy)), w=7), '#2b2a2c'); a.put(a.line(*[turn([(cx + q * 14, cy + 13 - abs(q) * 3), (cx + q * 19, cy + 23 - abs(q) * 4)], -5, (cx, cy)) for q in (-1, 0, 1)], w=5), '#2b2a2c')
    a.put(a.poly(T(rrect(640, Y0 + 158, 720, Y0 + 220, 8))), '#6a3a22'); a.put(a.poly(T(rrect(656, Y0 + 158, 694, Y0 + 220, 4))), '#8a5230')
    a.put(a.line(T(arc(680, Y0 + 238, 13, 20, 160, 20)), w=5), '#f1e5cf')
    a.put(a.text('to fall asleep to, side B', *T([(X0 + 70, Y0 + 84)])[0], 38, 'Caladea-Italic', 0, 'l', -5), '#2b2a2c')
    a.put(a.discs(T([(X0 + 20, Y0 + 20), (X1 - 20, Y0 + 20)]) and [(*q, 6) for q in T([(X0 + 20, Y0 + 20), (X1 - 20, Y0 + 20)])]), '#77706a')
    # Blanket: ribbed knit, turned down at the top, a corner thrown back
    edge = smooth([(-40, 742), (200, 724), (440, 716), (700, 700), (960, 716), (1180, 690), (1400, 706)]); bl = edge + [(w + 40, h + 40), (-40, h + 40)]
    m = a.poly(bl); a.put(np.roll(a.blur(m, 20), -16, 0) * (1 - m), '#1c2830', .55)
    xs, ys = np.array(edge).T; top = np.interp(np.arange(w), xs, ys).astype(np.float32)[None, :]; v = a.Y - top + 10 * np.sin(a.X / 140); u = a.X + 14 * np.sin(a.Y / 160)
    stripe = a.ramp([(0, '#d2561e'), (.30, '#d2561e'), (.301, '#e9a45a'), (.36, '#e9a45a'), (.361, '#d2561e'), (.62, '#c44c18'), (.621, CREAM), (.70, CREAM), (.701, '#b9441a'), (1, '#a93c15')], np.clip(v / 640, 0, 1))
    # Stocking stitch: two leaning strands to every column
    cw, rh = 26, 21; q = (u / cw) % 1; side_ = np.where(q < .5, 1., -1.); t = ((v + side_ * (q % .5 - .25) * 2 * 15) / rh) % 1; e = np.abs((q % .5) - .25) * 4
    st = np.clip(1.15 - (np.abs(t - .5) * 2) ** 2.2 * .75 - e ** 2.4 * .7, 0, 1)
    a.put(m, stripe * (.50 + .56 * st)[..., None])
    for s in ([(180, 800), (260, 1000), (210, 1260)], [(560, 780), (520, 980), (600, 1200)], [(1010, 780), (1080, 980), (1040, 1300)], [(1290, 760), (1250, 960), (1300, 1200)]):
        g = a.blur(a.line(smooth(s), w=[0, 60, 0]), 22) * m; a.put(g, '#5a1c08', .5); a.put(np.roll(g, -46, 1) * m, '#ffb877', .28)
    hem = edge + [(x, y + 74 + 8 * math.sin(x / 90)) for x, y in edge[::-1]]; hm = a.poly(hem); a.put(np.roll(a.blur(hm, 9), 9, 0) * m * (1 - hm), '#4b1707', .7)
    rib = .5 + .5 * np.cos(u / 17 * math.pi); a.put(hm, a.ramp([(0, '#cdbfa6'), (1, '#f4ead6')], rib)); a.put(np.clip(hm - np.roll(hm, 4, 0), 0, 1), '#fffaf0', .8)
    # Words
    a.put(a.worn(a.text('the spare blankets', w / 2, 158, 126, 'InterDisplay-ExtraBold', -42, 'm'), .03), '#f6eee0')
    a.put(a.text('SONGS FOR LYING DOWN', 84, 1296, 33, 'InterDisplay-Bold', 90), '#fbeedb'); a.put(a.text('THE LIVING ROOM TOUR', w - 84, 1296, 33, 'InterDisplay-Bold', 90, 'r'), '#fbeedb')
    return a.finish(.020)


# From the air a full stadium is a record, and the floodlights are its arm
def stadium():
    a = Art(*Q, '#1c1b1d', 81); w, h = Q; r = np.random.default_rng(6)
    cx, cy = 640, 712; a.a = a.ramp([(0, '#2a2829'), (1, '#151416')], a.far(cx, cy, 980))
    a.put(a.disc(cx, cy, 566), '#121113'); a.put(a.ring(cx, cy, 566, 5), '#4a4745')
    P_, C_ = {}, {}
    k = 0
    for ring_ in range(34):
        R = 206 + ring_ * 10.2 + (ring_ // 8) * 7
        n = int(2 * math.pi * R / 10.4)
        for i in range(n):
            t = 2 * math.pi * i / n; g = (t * 180 / math.pi) % 22.5
            if min(g, 22.5 - g) * math.pi / 180 * R < 7:
                continue
            # A wave goes round the ground and it leaves a swirl
            z = .5 + .5 * math.cos(3 * t - R / 58); q = z ** 1.6 + r.normal(0, .10)
            c = '#f7e8c8' if q > .86 else '#f0a24c' if q > .62 else '#d2561e' if q > .36 else '#7d3517' if q > .14 else '#3b302c'
            s = 2.1 + 2.3 * max(0, min(1, q)); C_.setdefault(c, []).append((cx + R * math.cos(t) + r.normal(0, .5), cy + R * math.sin(t) + r.normal(0, .5), s))
    for c, L in C_.items():
        a.put(a.discs(L), c)
    glow = sum(a.discs(C_[c]) for c in ('#f7e8c8', '#f0a24c')); a.put(a.blur(np.clip(glow, 0, 1), 12), '#f08a3a', .55, 'screen')
    # The label is the stage
    a.put(a.disc(cx, cy, 182), ORANGE); a.put(a.ring(cx, cy, 170, 2.4), CREAM); a.put(a.disc(cx, cy, 13), '#121113')
    a.put(a.text('SIDE A', cx, cy - 94, 26, 'InterDisplay-Bold', 160, 'm'), CREAM); a.put(a.text('every seat', cx, cy - 40, 48, 'InterDisplay-ExtraBold', -20, 'm'), '#1c1b1d'); a.put(a.text('in the house', cx, cy + 66, 48, 'InterDisplay-ExtraBold', -20, 'm'), '#1c1b1d'); a.put(a.text('LOUD', cx, cy + 118, 26, 'InterDisplay-Bold', 160, 'm'), CREAM)
    # The arm: a lighting truss
    p0, p1 = np.array((1214., 236.)), np.array((872., 520.)); d = (p1 - p0) / math.dist(p0, p1); nn = np.array([-d[1], d[0]]) * 15; L = math.dist(p0, p1)
    a.put(np.roll(a.blur(a.line([p0, p1], w=44), 10), (22, 14), (0, 1)), '#000000', .6)
    N = 13; A = [tuple(p0 + d * L * i / N + nn) for i in range(N + 1)]; B = [tuple(p0 + d * L * i / N - nn) for i in range(N + 1)]
    a.put(a.line(A, B, *[[A[i], B[i + 1]] if i % 2 else [B[i], A[i + 1]] for i in range(N)], *[[A[i], B[i]] for i in range(N + 1)], w=5), CREAM)
    a.put(a.disc(*p0, 62), CREAM); a.put(a.disc(*p0, 40), '#1c1b1d'); a.put(a.disc(*p0, 15), ORANGE)
    hd = turn(rrect(p1[0] - 30, p1[1] - 46, p1[0] + 30, p1[1] + 46, 8), math.degrees(math.atan2(d[1], d[0])) + 90, tuple(p1)); a.put(a.poly(hd), CREAM)
    lamp = [tuple(p1 + d * 22 * (i - .5) * 1.6 + nn * j * .95) for i in range(2) for j in (-1, 0, 1)]; a.put(a.discs([(*q, 8) for q in lamp]), '#ffd58a'); a.put(np.clip(1 - a.far(p1[0] - 40, p1[1] + 40, 190), 0, 1) ** 2.2, '#ffd9a0', .7, 'screen')
    a.put(a.worn(letters(a, 'NINE BRIGHT ACRES', 62, 44, 88, .47, .15, .06), .04), CREAM)
    a.put(a.text('The Open Roof Tour', 62, 1306, 44, 'InterDisplay-Bold', -10), GLOW); a.put(a.text('Bring a light. Leave it on.', w - 62, 1306, 34, 'InterDisplay-Medium', 0, 'r'), '#a59a8b')
    return a.finish(.024)


# What a fast solver is told: watch the next pair, not this one
def ahead():
    a = Art(*Q, BLUE, 91); w, h = Q
    a.a = a.ramp([(0, '#24485f'), (1, '#3a6d8d')], a.down()); a.put(a.dots(np.clip(1.1 - a.far(700, 560, 780), 0, 1) * .34, 14, 30), '#5b8da8', .55)
    iso = Iso(680, 846, 146, 45, 33); cols = {0: CREAM, 1: ORANGE, 2: '#f0a24c'}
    r = np.random.default_rng(2)
    # Where the top has been
    R0 = lambda ang: (lambda x, y: (x * math.cos(math.radians(ang)) - y * math.sin(math.radians(ang)), x * math.sin(math.radians(ang)) + y * math.cos(math.radians(ang))))
    layer(a, iso, 0, 1, 0, lambda f, i: {1: ORANGE, 2: '#e9dfcf'}.get(f, INK)); layer(a, iso, 1, 1, 0, lambda f, i: {1: ORANGE, 2: '#e9dfcf'}.get(f, INK))
    for k, (ang, al) in enumerate(((4, .22), (13, .34), (23, .5))):
        z = 2 + .0; R = R0(ang)
        for zz in (2.0 + k * .10, 3.0 + k * .10):
            q = [iso.p(*R(x, y), zz + .0) for x, y in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5), (-1.5, -1.5))]; a.put(a.line(q, w=4), CREAM, al)
        a.put(a.line(*[[iso.p(*R(x, y), 2 + k * .1), iso.p(*R(x, y), 3 + k * .1)] for x, y in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5))], w=4), CREAM, al)
    S = [GREEN, ORANGE, GREEN, ORANGE, '#f0b04a', '#f0b04a', GREEN, '#f0b04a', ORANGE]; sd = [ORANGE, CREAM, '#f0b04a', CREAM, GREEN, CREAM, '#f0b04a', ORANGE, GREEN, CREAM, ORANGE, GREEN]
    layer(a, iso, 2.34, 1, 34, lambda f, i: S[i] if f == 0 else sd[(f * 3 + i) % 12])
    # The eye, one step in front of the hands
    ex, ey = 680, 192; eye = bez((ex - 170, ey), (ex - 90, ey - 98), (ex + 90, ey - 98), (ex + 170, ey), (ex + 90, ey + 98), (ex - 90, ey + 98), (ex - 170, ey)); a.put(a.poly(eye), CREAM); a.put(a.disc(ex + 26, ey, 64) * a.poly(eye), INK)
    iso2 = Iso(ex + 26, ey + 34, 15.5, 45, 35); layer(a, iso2, 0, 3, 0, lambda f, i: None or {1: ORANGE, 2: CREAM}.get(f, INK), body=ORANGE, inset=.02, tiles=1); a.put(a.poly([iso2.p(x, y, 3) for x, y in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5))]), '#f0b04a')
    a.put(a.line(eye, w=9), INK); a.put(a.line(*[[(ex + 200 * math.cos(math.radians(t)), ey + 128 * math.sin(math.radians(t))), (ex + 236 * math.cos(math.radians(t)), ey + 154 * math.sin(math.radians(t)))] for t in (-150, -120, -90, -60, -30)], w=8), CREAM)
    H_ = 218; k = (w - 132) / measure('LOOK AHEAD', H_, .47, .155, .055); a.put(a.worn(letters(a, 'LOOK', 66, 1062, H_, .47 * k, .155, .055 * k), .04), CREAM); a.put(a.worn(letters(a, 'AHEAD', w - 66, 1062, H_, .47 * k, .155, .055 * k, 'r'), .04), '#f0b04a')
    a.put(a.text('Your hands already know this one.', 66, 1326, 31, 'InterDisplay-SemiBold'), '#dbe6ea'); a.put(a.text('Watch the next.', w - 66, 1326, 31, 'InterDisplay-SemiBold', 0, 'r'), '#dbe6ea')
    return a.finish(.024)


# Small prints between the posters: shapes only
S_ = (360, 552)


def leaf():
    a = Art(*S_, CREAM, 101); w, h = S_
    a.put(a.disc(218, 196, 112), '#e2a36a'); stem = bez((176, 512), (170, 400), (196, 260), (180, 96)); a.put(a.line(stem, w=[7, 5, 3]), MOSS)
    for i, (t, sd) in enumerate(((.12, 1), (.22, -1), (.34, 1), (.46, -1), (.58, 1), (.70, -1), (.82, 1), (.93, -1))):
        x, y = stem[int(t * (len(stem) - 1))]; L = 128 * (1 - t * .55); g = math.radians(-32); u = np.array((sd * math.cos(g), math.sin(g))); n = np.array((-u[1], u[0])) * .30 * L; e = np.array((x, y)) + u * L; m1, m2 = np.array((x, y)) + u * L * .45 + n, np.array((x, y)) + u * L * .45 - n
        a.put(a.poly(bez((x, y), tuple(m1), tuple(m1 + u * L * .2), tuple(e), tuple(m2 + u * L * .2), tuple(m2), (x, y))), [GREEN, MOSS][i % 2]); a.put(a.line([(x, y), tuple(e - u * 10)], w=2), CREAM, .8)
    a.put(a.poly(turn(rrect(126, 470, 226, 540, 6), 0)), ORANGE); return a.finish(.024)


def net():
    # A cube laid flat, as steps
    a = Art(*S_, CHAR, 102); u = 92; x0, y0 = 42, 92
    for i, j, c in ((0, 0, CREAM), (0, 1, ORANGE), (1, 1, '#5f7d56'), (1, 2, GLOW), (2, 2, '#4d7d9c'), (2, 3, '#a8431b')):
        X, Y = x0 + i * u, y0 + j * u; q = u / 3
        for k in range(9):
            a.put(a.poly(rrect(X + k % 3 * q + 2.4, Y + k // 3 * q + 2.4, X + (k % 3 + 1) * q - 2.4, Y + (k // 3 + 1) * q - 2.4, 4)), c)
    return a.finish(.024)


def tide():
    a = Art(*S_, BLUE, 103); w, h = S_; a.put(a.disc(222, 176, 82), ORANGE)
    for i in range(9):
        y = 214 + i * 40; top = smooth([(x, y + (13 - i * .6) * math.sin(x / 46 + i * 1.3)) for x in range(-20, w + 40, 20)], n=6); a.put(a.poly(top + [(w + 40, h + 20), (-20, h + 20)]), [CREAM, '#6d98ad', '#28526d'][i % 3])
    return a.finish(.024)


def moon():
    a = Art(*S_, '#b9471a', 104); w, h = S_
    for i in range(5):
        cy = 92 + i * 92; c = a.disc(w / 2, cy, 36); k = i - 2; cut_ = 0 if k == 0 else a.disc(w / 2 + (1 if k < 0 else -1) * (62 - 22 * abs(k)), cy, 36)
        a.put(np.clip(c - cut_, 0, 1), CREAM); a.put(np.clip(c * cut_, 0, 1) if k else c * 0, '#8d3210')
    return a.finish(.024)


def sunday():
    a = Art(580, 800, '#e6d9c2', 105); w, h = 580, 800
    a.put(a.poly([(70, 740), (70, 420)] + arc(190, 420, 120, 180, 360, 40) + [(310, 740)]), CHAR); a.put(a.poly([(122, 740), (122, 430)] + arc(190, 430, 68, 180, 360, 40) + [(258, 740)]), ORANGE)
    a.put(a.disc(410, 220, 112), GLOW); a.put(a.poly(arc(410, 548, 106, 90, 270, 40) + [(516, 442), (516, 654)]), BLUE); a.put(a.dots(np.clip((a.X - 330) / 200, 0, .55), 11) * a.disc(410, 220, 112), ORANGE)
    a.put(a.poly([(330, 740), (330, 690), (516, 690), (516, 740)]), GREEN); a.put(a.line(*[[(90 + i * 34, 90), (90 + i * 34, 250)] for i in range(6)], w=9), CHAR)
    return a.finish(.022)


# The three on the picture ledge
def steps():
    a = Art(640, 472, '#ece1cd', 131); sq = lambda x, r, q: [(x + r * math.cos(math.radians(q + 45 + 90 * k)), 210 + r * math.sin(math.radians(q + 45 + 90 * k))) for k in range(4)]
    for i, (x, q) in enumerate(((140, 0), (320, 30), (500, 60))):
        a.put(a.poly(sq(x, 104, 0)), '#d9cbb2')
        for r, c in ((104, (ORANGE, INK, BLUE)[i]), (62, '#ece1cd'), (36, (INK, ORANGE, INK)[i])): a.put(a.poly(sq(x, r, q)), c)
        a.put(a.disc(x, 372, 7), ORANGE if i == 2 else INK)
    a.put(a.line([(140, 372), (490, 372)], w=3), INK); return a.finish(.018)


def rooms():
    a = Art(504, 504, INK, 132); q = 252
    for i, c in enumerate((ORANGE, CREAM, INK, '#e39a3c', INK, CREAM, ORANGE, INK, CREAM)):
        r, t = 208 * .8 ** i, math.radians(-7 * i); C, S = math.cos(t), math.sin(t); a.put(a.poly([(q + x * C - y * S, q + x * S + y * C) for x, y in rrect(-r, -r, r, r, r * .3)]), c)
    return a.finish(.018)


def lamp():
    a = Art(360, 500, '#23313c', 133); a.put(a.poly([(196, 176), (256, 214), (330, 428), (60, 428)]), '#e39a3c'); a.put(a.poly([(205, 190), (246, 216), (276, 428), (118, 428)]), '#f0bd69')
    a.put(a.poly([(0, 428), (360, 428), (360, 500), (0, 500)]), INK); a.put(np.clip(a.line([(66, 428), (104, 250), (214, 132)], w=9) + a.poly(rrect(28, 416, 112, 430, 5)), 0, 1), '#0f0e0e')
    a.put(np.clip(a.disc(104, 250, 12) + a.disc(215, 133, 11) + a.poly([(206, 124), (238, 138), (276, 226), (178, 172)], [(158, 402), (220, 402), (220, 414), (158, 414)]), 0, 1), ORANGE); a.put(a.poly([(150, 414), (228, 414), (228, 428), (150, 428)]), CREAM)
    a.put(a.disc(301, 65, 17) * (1 - a.disc(290, 58, 16)), CREAM); return a.finish(.018)


def label(k):
    """Paper in the middle of a record. The page shows only the circle."""
    a = Art(320, 320, (ORANGE, CREAM, '#5f7d56')[k], 110 + k); t = ('LOW TIDE', 'QUIET FLOORS', 'NINE BRIGHT ACRES')[k]; b = ('long drive home', 'music for landings', 'leave it on')[k]; ink = (INK, INK, '#f1e8d6')[k]
    if k == 0:
        a.put(a.poly([(0, 172), (320, 172), (320, 320), (0, 320)]), '#1f2c36'); a.put(a.disc(160, 172, 58) * (a.Y < 172), CREAM)
    elif k == 1:
        a.put(a.ring(160, 160, 138, 16), BLUE); a.put(a.ring(160, 160, 116, 5), ORANGE)
    else:
        a.put(a.poly(*[[(160, 160), (160 + 240 * math.cos(q), 160 + 240 * math.sin(q)), (160 + 240 * math.cos(q + .131), 160 + 240 * math.sin(q + .131))] for q in np.arange(24) * .2618]), '#4f6c47')
    y = (62, 118, 104)[k]; a.put(a.text(t, 160, y, (32, 26, 24)[k], 'InterDisplay-ExtraBold', 10, 'm'), ink); a.put(a.text(b, 160, (250, 222, 226)[k], 23, 'InterDisplay-Medium', 0, 'm'), CREAM if k == 0 else ink)
    a.put(a.disc(160, 160, 11), '#0c0c0d'); return a.finish(.018)


# Things Prats loves. Names only, one plain setting for all of them, nothing borrowed from the originals
NAMES = {'spiderverse': 'Spider-\nVerse', 'garfield': 'Andrew\nGarfield’s\nSpider-Man\nfilms', 'mission': 'Mission:\nImpossible', 'raya': 'Raya\nand the\nLast\nDragon', 'benedict': 'The\nMysterious\nBenedict\nSociety', 'olivia': 'Olivia\nRodrigo', 'taylor': 'Taylor\nSwift', 'anirudh': 'Anirudh'}


def card(k):
    n = list(NAMES).index(k); dark = k in ('garfield', 'raya', 'olivia', 'anirudh')
    a = Art(*S_, CHAR if dark else '#ece3d3', 120 + n)
    for i, t in enumerate(NAMES[k].split('\n')):
        a.put(a.text(t, 34, 82 + i * 56, 51, 'InterDisplay-Medium', -18), '#ece3d3' if dark else INK)
    return a.finish(.014, .03)


ALL = dict(orchestra=orchestra, doors=doors, river=river, stadium=stadium, spy=spy, ahead=ahead, blankets=blankets, hero=hero, city=city, leaf=leaf, net=net, tide=tide, moon=moon, sunday=sunday, steps=steps, rooms=rooms, lamp=lamp,
           **{f'label{k + 1}': (lambda k=k: label(k)) for k in range(3)}, **{k: (lambda k=k: card(k)) for k in NAMES})

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for n in sys.argv[1:] or ALL:
        im = ALL[n](); im = im.resize((im.width * 4 // 5, im.height * 4 // 5), Image.LANCZOS) if im.width > 1000 else im; im.save(f'{OUT}/{n}.webp', quality=88, method=6)
        print(n, im.size, os.path.getsize(f'{OUT}/{n}.webp') // 1000, 'kB', flush=True)
