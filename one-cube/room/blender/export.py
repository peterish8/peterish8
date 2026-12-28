"""Turn the baked scene into compact buffers and images for the page."""
import bpy, numpy as np, json, os, time, gzip, hashlib, tempfile
from PIL import Image
import lib, light, clean

K, RANGE = 160.0, 16.0   # dark walls need fine steps near black
T0 = time.time()


def say(*a):
    print(f'[{time.time() - T0:6.1f}]', *a, flush=True)


def enc(L, rng=RANGE):
    """Log-encode linear light into bytes. The shader inverts it."""
    return np.clip(np.log2(1 + np.maximum(L, 0) * K) / np.log2(1 + rng * K) * 255 + .5, 0, 255).astype(np.uint8)


DIM, SHUT = 1.5, 3.0   # lamps and screens, and daylight behind the blinds, are faint: stored this much brighter, or their dark steps show


def shift(a, dy, dx):
    r = np.zeros_like(a)
    H, W = a.shape[:2]
    y0, y1, x0, x1 = max(0, dy), min(H, H + dy), max(0, dx), min(W, W + dx)
    r[y0:y1, x0:x1] = a[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
    return r


LUM = np.array([.2126, .7152, .0722], np.float32)
AROUND = ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1))


def chroma(C, y=None):
    """Colour with its brightness taken out, so one map can serve every lamp."""
    y = C @ LUM if y is None else y
    c = C / np.maximum(y, 1e-6)[..., None]
    base = np.array(light.BULB, np.float32); base = base / (base @ LUM)
    k = np.clip(y / .002, 0, 1)[..., None]
    return np.clip(np.sqrt(np.clip(c * k + base * (1 - k), 0, 4) / 4) * 255 + .5, 0, 255).astype(np.uint8)


def fill(L, mask):
    """Push light into the gutters, then a pull-push so empty texels compress well."""
    L, m = L.copy(), mask.copy()
    for _ in range(4):
        num, den = np.zeros_like(L), np.zeros(m.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            sm = shift(m, dy, dx)
            num += shift(L, dy, dx) * sm[..., None]; den += sm
        g = ~m & (den > 0)
        L[g] = (num / np.maximum(den, 1)[..., None])[g]; m = m | g
    lv = [(L * m[..., None], m.astype(np.float32))]
    while lv[-1][0].shape[0] % 2 == 0:
        a, b = lv[-1]
        h = a.shape[0] // 2
        lv.append((a.reshape(h, 2, h, 2, 3).sum((1, 3)), b.reshape(h, 2, h, 2).sum((1, 3))))
    a, b = lv[-1]
    up = np.where(b[..., None] > 0, a / np.maximum(b, 1e-6)[..., None], a.sum((0, 1)) / max(b.sum(), 1e-6)).astype(np.float32)
    for a, b in reversed(lv[:-1]):
        up = up.repeat(2, 0).repeat(2, 1)
        up = np.where(b[..., None] > 0, a / np.maximum(b, 1e-6)[..., None], up)
    return np.where(m[..., None], L, up)


def tidy(work, k, st, n, veil):
    """tidy_, remembered: denoising takes minutes and rarely changes when only the model or its materials did."""
    src = [f'{work}/{q}' for q in (f'lm_{k}_{st}.npy', f'nrm_{k}{n}.npy', f'mask_{k}{n}.npy')]
    key = hashlib.sha1(repr([(os.path.realpath(q), os.stat(q).st_mtime_ns, os.stat(q).st_size) for q in src] + [np.round(veil, 4).tolist()]).encode()).hexdigest()[:16]
    at = os.path.join(tempfile.gettempdir(), f'onecube_{os.getuid()}'); os.makedirs(at, exist_ok=True); at += f'/{key}.npy'
    if os.path.exists(at):
        L = np.load(at).astype(np.float32)
    else:
        L = tidy_(work, k, st, n, veil); np.save(at, L.astype(np.float16))
    mask = np.load(f'{work}/mask_{k}{n}.npy')
    return fill(ease(L, mask, np.load(f'{work}/pos_{k}{n}.npy', mmap_mode='r'), np.load(f'{work}/nrm_{k}{n}.npy', mmap_mode='r'), .035 if st == 'a' else .06), mask)


def ease(L, mask, pos, nrm, reach):
    """Frames, edges and mouldings are a few texels wide: too thin for the denoiser, so they stay blotchy.
    Average them along their length instead, only with texels near them in the room that face the same way."""
    def grow(a, r):
        c = np.pad(np.cumsum(np.cumsum(a.astype(np.int32), 0), 1), ((r + 1, r), (r + 1, r)), 'edge'); c[:r + 1] = 0; c[:, :r + 1] = 0
        d = 2 * r + 1
        return c[d:, d:] - c[:-d, d:] - c[d:, :-d] + c[:-d, :-d]
    R = 4
    wide = grow(grow(mask, R) == (2 * R + 1) ** 2, R) > 0
    # Bevels lie against a wide face in the same patch: they have few neighbours that face their way
    H = mask.shape[0]; n8 = np.asarray(nrm, np.float32); step = np.zeros_like(mask)
    for dy, dx in ((0, 1), (1, 0)):
        d = mask & shift(mask, dy, dx) & ((n8 * shift(n8, dy, dx)).sum(-1) < .92); step |= d | shift(d, -dy, -dx)
    y, x = np.nonzero(mask & wide & (grow(step, 2) > 0)); few = np.zeros(len(y), np.int32)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            yy, xx = (y + dy).clip(0, H - 1), (x + dx).clip(0, H - 1); few += mask[yy, xx] & ((n8[y, x] * n8[yy, xx]).sum(1) > .92)
    wide[y[few < 11], x[few < 11]] = False
    y, x = np.nonzero(mask & ~wide)
    at = np.full(mask.shape, -1, np.int32); at[y, x] = np.arange(len(y))
    P, N = pos[y, x].astype(np.float32), nrm[y, x].astype(np.float32); v = L[y, x]; v = v / (1 + v.max(1, keepdims=True))
    for step in (1, 3, 9, 2):
        num, den = v.copy(), np.ones(len(y), np.float32)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dy or dx:
                    yy, xx = y + dy * step, x + dx * step; ok = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < H)
                    j = np.where(ok, at[yy.clip(0, H - 1), xx.clip(0, H - 1)], -1); i = np.nonzero(j >= 0)[0]; j = j[i]
                    w = np.maximum((N[i] * N[j]).sum(1), 0) ** 16 * np.exp(-((P[i] - P[j]) ** 2).sum(1) / (2 * reach * reach))
                    num[i] += v[j] * w[:, None]; den[i] += w
        v = num / den[:, None]
    L = L.copy(); L[y, x] = v / np.maximum(1 - v.max(1, keepdims=True), .02)
    return L


def tidy_(work, k, st, n, veil):
    """One light group of one atlas, cleaned."""
    L = np.load(f'{work}/lm_{k}_{st}.npy').astype(np.float32)
    pos, nrm, mask = np.load(f'{work}/pos_{k}{n}.npy'), np.load(f'{work}/nrm_{k}{n}.npy').astype(np.float32), np.load(f'{work}/mask_{k}{n}.npy')
    L[~np.isfinite(L)] = 0
    # A single texel many times brighter than all but two of its neighbours is a stray path, not light: the denoiser would melt
    # it into a glowing spot. Ordinary grain must stay as it is, or the denoiser takes what is left of it for a pattern. Thin lines of sun between the slats are real, so the blinds-down picture is left alone
    if st != 'b':
        y = L @ LUM; near = np.stack([np.where(shift(mask, dy, dx) & ((shift(nrm, dy, dx) * nrm).sum(-1) > .8), shift(y, dy, dx), 0) for dy, dx in AROUND]); near.partition(5, axis=0)
        cap = near[5] * 10 + .03; L *= np.where(mask & (y > cap), cap / np.maximum(y, 1e-9), 1)[..., None]
    # The outermost texel of each face is sampled right on an edge, often from inside the neighbour. Take the next one in
    ring = np.zeros_like(mask)
    for dy, dx in AROUND:
        ring |= mask & ~shift(mask, dy, dx)
    core = mask & ~ring
    num, den = np.zeros_like(L), np.zeros(mask.shape, np.float32)
    for dy, dx in AROUND:
        sm = shift(core, dy, dx) * np.maximum((shift(nrm, dy, dx) * nrm).sum(-1), 0) ** 8
        num += shift(L, dy, dx) * sm[..., None]; den += sm
    g = ring & (den > .2)
    L[g] = (num / np.maximum(den, 1e-6)[..., None])[g]
    # Stick-on badges are drawn as see-through pictures, so the shade they cast on the case is healed over
    hid = np.zeros_like(mask)
    for lo, hi in veil if k == 'B' else ():
        hid |= mask & ((pos > lo) & (pos < hi)).all(-1)
    if hid.any():
        m = mask & ~hid
        while (hid & ~m).any():
            num, den = np.zeros_like(L), np.zeros(m.shape, np.float32)
            for dy, dx in AROUND[:4]:
                sm = shift(m, dy, dx); num += shift(L, dy, dx) * sm[..., None]; den += sm
            g = hid & ~m & (den > 0)
            if not g.any():
                break
            L[g] = (num / np.maximum(den, 1)[..., None])[g]; m |= g
        L[hid & ~m] = 0
    return fill(clean.oidn(fill(L, mask), nrm * mask[..., None]), mask)


def half(a):
    n = a.shape[0] // 2
    return a.reshape(n, 2, n, 2, *a.shape[2:]).mean((1, 3))


def gray(L, p, q):
    """One lamp to a picture: WebP blurs colours into each other, so three lamps in one picture would come out in blocks."""
    save(enc(L * DIM), p, q)


def save(a, p, q):
    Image.fromarray(a).save(p, quality=q, method=6, use_sharp_yuv=a.ndim == 3)
    say(p.split('/')[-1], a.shape[0], os.path.getsize(p) // 1000, 'kB')


def atlases(work, out, size, veil):
    tint = {}
    for q in os.listdir(out):
        if q.startswith('lm'):
            os.remove(f'{out}/{q}')
    for k in 'AB':
        save(enc(tidy(work, k, 'a', size(k, 'a'), veil)), f'{out}/lm{k}_a.webp', 90)
        save(enc(tidy(work, k, 'b', size(k, 'b'), veil) * SHUT), f'{out}/lm{k}_b.webp', 90)
        Y, C = {}, 0
        for st in light.LAMPS:
            L = tidy(work, k, st, size(k, st), veil); Y[st] = L @ LUM
            C = C + L
        for i, st in enumerate(light.LAMPS):
            gray(Y[st], f"{out}/lm{k}_{'pq'[i // 3]}{i % 3}.webp", 88)
        save(chroma(half(C)), f'{out}/lm{k}_h.webp', 88)
        D = [tidy(work, k, st, size(k, st), veil) for st in ('crt', 'arcade')]
        if k == 'A':
            c = D[0].reshape(-1, 3).mean(0); tint['crt'] = [float(x) for x in c / (c @ LUM)]
        for i in (0, 1):
            gray(D[i] @ LUM, f'{out}/lm{k}_d{i}.webp', 86)
    return tint


# Vertex data as the page stores it: bytes per number, numbers per vertex, numbers worth coding (the rest is padding)
STREAMS = dict(p=(2, 4, 3), n=(1, 4, 3), u=(2, 2, 2), c=(1, 4, 4), l=(2, 2, 2), x=(1, 4, 4), y=(1, 4, 4), z=(1, 4, 4), s=(1, 4, 3), t=(1, 4, 3))


def planes(groups, raw, rest):
    """Neighbouring vertices differ little, so each number is stored as the step from the vertex before it, low bytes
    apart from high bytes, one kind of number after another. gzip then finds half as much to write. undelta() in room.js undoes it."""
    out = []
    for k, (size_, per, use) in STREAMS.items():
        part = [[] for _ in range(size_)]
        for g in groups:
            if k in g:
                a = np.frombuffer(raw, np.uint8 if size_ == 1 else np.uint16, g['nv'] * per, g[k]).reshape(-1, per)[:, :use].astype(np.int32)
                d = np.diff(a, axis=0, prepend=0)
                if size_ == 2:
                    d = (d + 32768 & 65535) - 32768; d = d << 1 ^ d >> 31
                for b in range(size_):
                    part[b].append((d.T >> 8 * b & 255).astype(np.uint8).tobytes())
        out += [b''.join(q) for q in part]
    # Corners mostly repeat a recent vertex: store how far back from the newest one
    part = [[], [], []]
    for g in groups:
        i = np.frombuffer(raw, np.uint16 if g['i16'] else np.uint32, g['ni'], g['idx']).astype(np.int64)
        z = np.concatenate([[0], np.maximum.accumulate(i)[:-1] + 1]) - i
        assert z.min() >= 0 and z.max() < 1 << 24
        for b in range(3):
            part[b].append((z >> 8 * b & 255).astype(np.uint8).tobytes())
    return b''.join(out + [b''.join(q) for q in part]) + raw[rest:]


def levels(work, size):
    """How bright a lit surface usually is in each group [day, blinds down, lamps, screens], and each lamp's part of the lamplight."""
    y = {}
    for st in ('a', 'b', *light.LAMPS, 'crt'):
        q = np.minimum(np.nan_to_num(np.load(f'{work}/lm_A_{st}.npy').astype(np.float32) @ LUM), 2); q = q[np.load(f"{work}/mask_A{size('A', st)}.npy")]; y[st] = float(q[q > .004].sum() / len(q))
    lit = float((np.load(f'{work}/lm_A_a.npy').astype(np.float32)[np.load(f"{work}/mask_A{size('A', 'a')}.npy")] @ LUM > .004).mean()); all_ = sum(y[k] for k in light.LAMPS)
    return [1.25 * v / max(lit, .1) for v in (y['a'], y['b'], all_, y['crt'])], [y[k] / max(all_, 1e-6) for k in light.LAMPS]


VOL = (14, 8, 12)   # cells along three.js x, y, z


def volume(P, N, L, lo, hi):
    """A coarse grid of the light that reaches surfaces facing each of six ways, for things that are moved.
    P, N: samples in three.js axes. L: {state: rgb per sample}. Sunlit samples are left out; the page adds the sun itself."""
    h = .1
    n = np.ceil((hi - lo) / h).astype(int)
    c = np.clip(((P - lo) / h).astype(int), 0, n - 1); flat = np.ravel_multi_index(c.T, n)
    seen = sum(v @ LUM for v in L.values()) > .012
    vals = np.concatenate([L['a'], L['b'], np.stack([L[s] @ LUM for s in light.LAMPS], 1), sum(L[s] for s in light.LAMPS), np.stack([L['crt'] @ LUM, L['arcade'] @ LUM], 1)], 1)
    ok = seen & (L['a'] @ LUM < 1.6)

    def blur(a, sig):
        for ax in range(3):
            i = np.arange(a.shape[ax]); a = np.moveaxis(np.tensordot(np.exp(-.5 * ((i[:, None] - i) * h / sig) ** 2), a, (1, ax)), 0, ax)
        return a
    pick = [np.clip(((np.arange(m) + .5) / m * n[i]).astype(int), 0, n[i] - 1) for i, m in enumerate(VOL)]
    out = np.zeros((*VOL, 6, vals.shape[1]), np.float32)
    for ax in range(6):
        w = np.maximum(N[:, ax // 2] * (1 - 2 * (ax % 2)), 0) ** 2 * ok
        S = np.stack([np.bincount(flat, w, n.prod())] + [np.bincount(flat, w * vals[:, q], n.prod()) for q in range(vals.shape[1])], -1).reshape(*n, -1)
        S = sum(blur(S, s) * f for s, f in ((.22, 1), (.5, .03), (1.4, .001)))[np.ix_(*pick)]
        out[..., ax, :] = S[..., 1:] / np.maximum(S[..., :1], 1e-9)
    lum6, warm = out[..., 6:12], out[..., 12:15]
    return np.concatenate([enc(out[..., :3]), enc(out[..., 3:6] * SHUT), enc(lum6 * DIM), chroma(warm), enc(out[..., 15:17] * DIM)], -1)


def linear(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def fold(names, count):
    """Paints that differ only in colour become one draw call: the difference goes into the colour of each vertex.
    Returns (name to draw it with, shared colour or None, which materials)."""
    out = []
    for i in sorted(range(len(names)), key=lambda i: -count[i]):
        n = names[i]; d = lib.MATS.get(n)
        if not d or 'tex' not in d or 'detail' in d or 'tile' not in d or d.get('mirror') or n == 'floor' or not count[i]:
            out.append(((i,), [i])); continue
        two = bool(d.get('thin')) or any(q in n for q in ('leaf', 'shade', 'paper', 'print'))
        same, soft = (d['tex'], d.get('coat', 0) > 0, d.get('coatRough'), d.get('metal', 0), d.get('sheen'), two), (d['rough'], d.get('relief', 0), d.get('coat', 0))
        for k, ids in out:
            if len(k) == 2 and k[0] == same and all(abs(x - y) <= z for x, y, z in zip(soft, k[1], (.2, .3, .1))):
                ids.append(i); break
        else:
            out.append(((same, soft), [i]))
    res = []
    for _, ids in out:
        lead = max(ids, key=lambda i: count[i]); tint = None
        if len(ids) > 1:
            tint = np.maximum(np.max([lib.lin(lib.MATS[names[i]]['tint']) for i in ids], 0), 1e-4)
        res.append((names[lead], tint, ids))
    return res


def arr(col, name, n, t=np.float32):
    a = np.empty(n, t); col.foreach_get(name, a); return a


def run(work, out, size):
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=work + '/bake.blend')
    extra = json.load(open(work + '/extra.json'))
    states = ['a', 'b', *light.LAMPS, 'crt', 'arcade']
    vl = {s: np.load(f'{work}/v_{s}.npz') for s in states}
    blob, groups = [], []
    off = 0

    def put(a):
        nonlocal off
        b = a.tobytes(); b += b'\0' * (-len(b) % 4)
        o = off; blob.append(b); off += len(b)
        return o
    LO, HI = np.array([-3.0, -3.0, -.1]), np.array([3.0, 3.0, 2.9])
    LO3, HI3 = np.array([LO[0], LO[2], -HI[1]]), np.array([HI[0], HI[2], -LO[1]])
    tv = tt = 0
    objs = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: o.name)
    slats = [o for o in objs if o.name.startswith('S_')]
    ph, pool = {}, []

    def slim(g, mask, lit):
        """Slivers thinner than a texel have no light of their own: they borrow from the face beside them."""
        N = mask.shape[0]
        q = g['uv1'][g['tri']] * N
        e = [np.linalg.norm(q[:, i] - q[:, (i + 1) % 3], axis=1) for i in range(3)]
        a = np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1]))
        thin = (a / np.maximum(np.max(e, 0), 1e-6) < .8) & (g['own'] == 0)
        c = q.mean(1).astype(int).clip(0, N - 1)
        thin |= ~mask[N - 1 - c[:, 1], c[:, 0]] & (g['own'] == 0)
        uv, vi, tri = g['uv1'].copy(), g['vi'], g['tri']
        # Strips a few texels wide read their light near the middle. Seen edge-on, a whole strip fits in one pixel
        # and would otherwise flicker between its lit and its hidden side
        h = a / np.maximum(np.max(e, 0), 1e-6)
        strip = np.nonzero((N > 1024) & (g['own'] == 0) & ~thin & (h < 3.2) & (np.max(e, 0) > 3 * h))[0]
        k = np.argmax(np.stack(e, 1), 1)[strip]; T = q[strip]; r_ = np.arange(len(strip))
        d = T[r_, (k + 1) % 3] - T[r_, k]; d = np.stack([-d[:, 1], d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True)
        t = (T * d[:, None]).sum(-1); mid = (t.min(1) + t.max(1)) / 2
        uv[tri[strip].ravel()] = ((T - (.85 * (t - mid[:, None]))[..., None] * d[:, None]) / N).reshape(-1, 2)
        P3 = g['p'][g['tri']]; k3 = np.max(e, 0) / np.maximum(np.max([np.linalg.norm(P3[:, i] - P3[:, (i + 1) % 3], axis=1) for i in range(3)], 0), 1e-9)
        per = float(np.median(k3[~thin]))   # texels per metre
        todo, total = np.nonzero(thin)[0], int(thin.sum())
        good = {}
        for t in np.nonzero(~thin)[0]:
            for l in tri[t]:
                good.setdefault(vi[l], []).append(l)
        # Work outwards from well-lit faces, one row of slivers at a time
        dim, loose = True, False
        for _ in range(30):
            left, fresh = [], []
            for t in todo:
                L = tri[t]
                n = g['n'][L].mean(0)
                cand = [m for l in L for m in good.get(vi[l], ())]
                if not cand:
                    left.append(t); continue
                # An edge belongs to the face you can see, not to one hidden behind it
                xy = (uv[cand] * N).astype(int).clip(0, N - 1)
                b = lit[N - 1 - xy[:, 1], xy[:, 0]]
                # Let light from visible faces spread first; hidden faces only fill what nothing else reaches
                if dim and b.max() < .04:
                    left.append(t); continue
                best = max((float(g['n'][m] @ n) + .6 * float(b[i] / max(b.max(), 1e-6)), m) for i, m in enumerate(cand))
                ref, at = uv[best[1]], g['p'][best[1]]
                near, got = {}, {}
                for l in L:
                    for m in good.get(vi[l], ()):
                        # Only corners on the same face as the best match, or the light would smear across the page
                        # As far apart there as they are in the room
                        far = np.linalg.norm(g['p'][m] - at) * per
                        miss = abs(np.linalg.norm(uv[m] - ref) * N - far)
                        if miss < 3 + .045 * far and miss < got.get(l, 9):
                            near[l] = uv[m].copy(); got[l] = miss
                # A corner with no match takes the one beside it, never one at the far end of the strip
                far = [min(((g['p'][l] - g['p'][k]) ** 2).sum() for k in near) for l in L if l not in near]
                if far and max(far) > max(.0009, 1.1 * min(((g['p'][L[i]] - g['p'][L[i - 1]]) ** 2).sum() for i in range(3))) and not loose:
                    left.append(t); continue
                for l in L:
                    if l not in near:
                        near[l] = min((float(((g['p'][l] - g['p'][k]) ** 2).sum()), k) for k in near if k != l)[1]
                        near[l] = near[near[l]] if not isinstance(near[l], np.ndarray) else near[l]
                fresh.append((L, near))
            for L, near in fresh:
                for l in L:
                    uv[l] = near[l]
            for L, near in fresh:
                for l in L:
                    good.setdefault(vi[l], []).append(l)
            todo = left
            if not fresh:
                if loose:
                    break
                dim, loose = False, not dim
        g['uv1'] = uv
        say('slivers', total, 'of', len(tri), 'left', len(todo))

    def gather(o):
        me = o.data
        me.calc_loop_triangles()
        nt, nl = len(me.loop_triangles), len(me.loops)
        g = dict(tri=arr(me.loop_triangles, 'loops', nt * 3, np.int32).reshape(-1, 3), mat=arr(me.loop_triangles, 'material_index', nt, np.int32),
                 vi=arr(me.loops, 'vertex_index', nl, np.int32), n=arr(me.corner_normals, 'vector', nl * 3).reshape(-1, 3), uv=arr(me.uv_layers['uv0'].data, 'uv', nl * 2).reshape(-1, 2),
                 col=arr(me.color_attributes['col'].data, 'color_srgb', nl * 4).reshape(-1, 4))
        co = arr(me.vertices, 'co', len(me.vertices) * 3).reshape(-1, 3)
        g['p'] = co[g['vi']]
        g['sw'] = arr(me.attributes['sw'].data, 'value', len(co))[g['vi']]
        g['tag'] = arr(me.attributes['tag'].data, 'value', len(co))[g['vi']]
        if 'uv1' in me.uv_layers:
            g['uv1'] = arr(me.uv_layers['uv1'].data, 'uv', nl * 2).reshape(-1, 2)
            k = o.name[-1]
            n_ = size(k, 'a')
            msk = np.load(f'{work}/mask_{k}{n_}.npy').astype(np.float32)
            i = np.arange(n_) * size(k, 'bed') // n_
            lit = (np.load(f'{work}/lm_{k}_a.npy').astype(np.float32).mean(-1) + sum(np.load(f'{work}/lm_{k}_{s}.npy').astype(np.float32).mean(-1) for s in light.LAMPS)[i][:, i]) * msk
            g['own'] = np.zeros(nt, np.int32)
            if 'own' in me.attributes:
                g['own'] = arr(me.attributes['own'].data, 'value', len(me.polygons), np.int32)[arr(me.loop_triangles, 'polygon_index', nt, np.int32)]
            box = lambda a: sum(shift(a, y, x) for y in range(-2, 3) for x in range(-2, 3))
            slim(g, msk > 0, box(np.minimum(lit, 4)) / np.maximum(box(msk), 1))
        if o.name in vl[states[0]]:
            key = np.concatenate([g['vi'][:, None], np.round(g['n'] * 6).astype(np.int32)], 1)
            _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
            c = np.bincount(inv).astype(np.float32)
            a, b = inv[g['tri'][:, [0, 1, 2]].ravel()], inv[g['tri'][:, [1, 2, 0]].ravel()]; a, b = np.concatenate([a, b]), np.concatenate([b, a])
            L_ = {}
            for s in states:
                L = np.clip(np.nan_to_num(vl[s][o.name].astype(np.float32)), 0, 30)
                L_[s] = np.stack([np.bincount(inv, L[:, i]) / c for i in range(3)], 1)
            # Corners sunk into a neighbouring piece (a strand under a strand, a leg in its foot) are black and would drag
            # the visible part of the face down with them. They take the light of the corners round them, a little dimmed
            buried = sum(L @ LUM for L in L_.values()) < .004
            for _ in range(4):
                live = ~buried; n = np.bincount(a, live[b], len(c)); new = buried & (n > 0)
                for L in L_.values():
                    L[new] = .8 * np.stack([np.bincount(a, L[b, i] * live[b], len(c)) for i in range(3)], 1)[new] / n[new, None]
                buried = buried & ~new
            w = np.bincount(a, minlength=len(c)) + 2.5
            for s, L in L_.items():
                turns = 1 if s == 'a' else 5 if s != 'b' else 4
                # A gentle pass along the surface evens out sampling grain. The dim groups need more. On roots, so a bright
                # spot does not spread; not on logarithms, which would turn grain into darkness
                L = np.sqrt(L)
                for _ in range(turns):
                    L = np.stack([(np.bincount(a, L[b, i], len(L)) + 2.5 * L[:, i]) / w for i in range(3)], 1)
                g['l' + s] = (L ** 2)[inv]
        return g

    def emit(kind, name, g, tris, tint=None):
        """One draw call, or four where one material is scattered over the whole room, so what is behind you is skipped."""
        c = g['p'][tris].mean(1)
        if kind == 'V' and len(tris) > 9000 and np.ptp(c[:, 0]) > 2 and np.ptp(c[:, 1]) > 1.5:
            q = (c[:, 0] > 0) * 2 + (c[:, 1] > 0); n = np.bincount(q, minlength=4); q[n[q] < 1500] = np.argmax(n)
            for i in range(4):
                if (q == i).any():
                    emit_(kind, name, g, tris[q == i], tint)
        else:
            emit_(kind, name, g, tris, tint)

    def emit_(kind, name, g, tris, tint=None):
        nonlocal tv, tt
        li = tris.ravel()
        cols = []
        # three.js axes from here on: x, z, -y
        q = g['p'][li]
        p = np.round((np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1) - LO3) / (HI3 - LO3) * 65535).astype(np.uint16)
        n = g['n'][li]; n = np.round(np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1) * 127).astype(np.int8)
        d = {} if kind.startswith('N_') or kind[2:] in light.PICTURES else lib.MATS.get(name, {})   # pictures keep the part of the sheet they show
        uv = g['uv'][li] / d.get('tile', 1)
        # Bring each triangle's tile close to the origin, keeping neighbours joined where they already are
        if 'tile' in d:
            uv = uv - np.floor(uv.min(0))
        us, uo = np.maximum(np.ptp(uv, 0), 1e-6), uv.min(0)
        # An eighth of a texel is fine enough; the bits below that only cost bytes
        step = np.exp2(16 - np.clip(np.ceil(np.log2(us * 8192)), 9, 16))
        uvq = np.clip(np.round((uv - uo) / us * 65535 / step) * step, 0, 65535).astype(np.uint16)
        c = np.round(np.clip(g['col'][li], 0, 1) * 255).astype(np.uint8)
        c[:, 3] = np.where(g['tag'][li] >= 0, g['tag'][li], 255).astype(np.uint8)
        parts = [('p', np.concatenate([p, np.zeros((len(p), 1), np.uint16)], 1)), ('n', np.concatenate([n, np.zeros((len(n), 1), np.int8)], 1)), ('u', uvq), ('c', c)]
        if 'uv1' in g:
            parts.append(('l', np.round(np.clip(g['uv1'][li], 0, 1) * 65535).astype(np.uint16)))
        if 'la' in g:
            z = np.zeros((len(li), 3), np.float32)
            G_ = {k: g['l' + k][li] if 'l' + k in g else z for k in states}
            Y = {k: G_[k] @ LUM for k in states}
            sw = np.clip(g['sw'][li] / .02 * 255, 0, 255).astype(np.uint8)
            pack4 = lambda rgb, w: np.concatenate([rgb, w[:, None]], 1)
            o0 = np.zeros(len(li), np.uint8)
            parts += [('x', pack4(enc(G_['a']), sw)), ('y', pack4(enc(G_['b'] * SHUT), enc(Y['crt'] * DIM))), ('z', pack4(chroma(sum(G_[k] for k in light.LAMPS)), enc(Y['arcade'] * DIM))),
                      ('s', pack4(enc(np.stack([Y[k] for k in light.LAMPS[:3]], 1) * DIM), o0)), ('t', pack4(enc(np.stack([Y[k] for k in light.LAMPS[3:]], 1) * DIM), o0))]
        raw = np.concatenate([a.view(np.uint8).reshape(len(li), -1) for _, a in parts], 1)
        v = np.ascontiguousarray(raw).view(np.dtype((np.void, raw.shape[1]))).ravel()
        _, first, inv = np.unique(v, return_index=True, return_inverse=True)
        # Keep first-seen order so neighbouring vertices stay together
        o_ = np.argsort(first); rank = np.empty_like(o_); rank[o_] = np.arange(len(o_)); first = first[o_]; idx = rank[inv.ravel()]
        it = np.uint16 if len(first) < 65536 else np.uint32
        rec = dict(kind=kind, mat=name, nv=len(first), ni=len(idx), i16=it is np.uint16, uvs=[float(x) for x in us], uvo=[float(x) for x in uo], idx=put(idx.astype(it)))
        if tint is not None:
            rec['tint'] = [float(x) for x in tint]
        for k, a in parts:
            rec[k] = put(np.ascontiguousarray(a[first]))
        q = g['p'][li]; rec['box'] = [[float(q[:, 0].min()), float(q[:, 2].min()), float(-q[:, 1].max())], [float(q[:, 0].max()), float(q[:, 2].max()), float(-q[:, 1].min())]]
        groups.append(rec); tv += len(first); tt += len(idx) // 3

    for o in objs:
        if not o.name.startswith('G_') or o['bake'] == 'H':
            continue
        g = gather(o)
        if 'la' in g:
            pool.append({k: g[k] for k in ['p', 'n'] + ['l' + s for s in states]})
        kind = o['bake']
        names = [m.name for m in o.data.materials]; alone = {n: (n, None, [i]) for i, n in enumerate(names)}
        for name, tint, ids in (fold(names, np.bincount(g['mat'], minlength=len(names))) if kind in ('A', 'V') else [(names[0], None, list(range(len(names))))] if kind.startswith('N_') else alone.values()):     # a live piece is one mesh, whatever it was made with
            t = g['tri'][np.isin(g['mat'], ids)]
            if len(t):
                if tint is not None:
                    for i in ids:
                        li = g['tri'][g['mat'] == i].ravel(); g['uv'][li] *= lib.MATS[name]['tile'] / lib.MATS[names[i]]['tile']; g['col'][li, :3] = srgb(linear(g['col'][li, :3]) * np.array(lib.lin(lib.MATS[names[i]]['tint'])) / tint)
                emit(kind, name, g, t, tint)
            m = o.data.materials[ids[0]]
            if len(t) and m.name not in lib.MATS and m.use_nodes:
                ph[m.name] = m
    # The blind: every slat in its own space, tagged with its number, lit in both poses
    gs = [gather(o) for o in slats]
    base = 0
    for g in gs:
        g['tri'] = g['tri'] + base; base += len(g['p'])
    G = {k: np.concatenate([g[k] for g in gs]) for k in gs[0]}
    loc = slats[0].location
    G['p'] = G['p'] + np.array([loc.x, loc.y, 0], np.float32)
    emit('S', slats[0].data.materials[0].name, G, G['tri'])
    say(len(groups), 'draw groups', tv, 'vertices', tt, 'triangles', off / 1e6, 'MB')

    # Live panels (the clock, the tube) take their light from the baked wall around them, or from what they lie on
    near, walls = {}, {}
    for s in states:
        n_ = size('A', s); pos, nrm, mask = [np.load(f'{work}/{q}_A{n_}.npy', mmap_mode='r') for q in ('pos', 'nrm', 'mask')]
        m = mask & (nrm[..., 1] < -.8); walls[s] = pos[m], np.load(f'{work}/lm_A_{s}.npy')[m].astype(np.float32)
    for r in groups:
        if r['kind'].startswith('N_'):
            lo, hi = np.array(r['box'][0]), np.array(r['box'][1])
            lo, hi = np.array([lo[0], -hi[2], lo[1]]), np.array([hi[0], -lo[2], hi[1]])
            val = {}
            for s, (P, L) in walls.items():
                m = (np.maximum(np.maximum(lo - P, P - hi), 0) ** 2).sum(-1) < .0625
                if m.sum() < 20:
                    break
                # The wall that shows, not the part hidden behind the thing itself
                q = L[m]; y = q.mean(-1); val[s] = np.median(q[y >= np.percentile(y, 40)], 0)
            if len(val) == len(states):
                near[r['kind'][2:]] = [[float(x) for x in v] for v in (val['a'], val['b'], sum(val[s] for s in light.LAMPS), val['crt'])]
    card = bpy.data.objects.get('G_N_card')
    if card:
        c = np.mean([list(v.co) for v in card.data.vertices], 0)
        o = max((o for o in objs if o.name == 'G_V'), key=lambda o: 1); g = gather(o); i = (np.linalg.norm(g['p'] - c, axis=1) < .11) & (g['n'][:, 2] > .8)
        near['card'] = [[float(x) for x in np.median(v[i], 0)] for v in (g['la'], g['lb'], sum(g['l' + s] for s in light.LAMPS), g['lcrt'])]
    # City and sky
    z = np.load(work + '/city.npz'); v = z['v']
    v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32)
    city = dict(nv=len(v), p=put(v), u=put(np.round(np.clip(z['uv'], 0, 1) * 65535).astype(np.uint16)))
    Image.fromarray(enc(np.load(work + '/city.npy'))).save(out + '/city.webp', quality=88, method=6)
    S = np.load(work + '/sky.npy')
    H, W_ = S.shape[:2]
    # u = .5 looks along -x, straight out of the window: keep that half
    Image.fromarray(enc(S[:, W_ // 4:W_ * 3 // 4])).save(out + '/sky.webp', quality=88, method=6)
    for s in 'abcd':
        p = f'{work}/probe_{s}.npy'
        if os.path.exists(p):
            im = Image.fromarray(enc(np.load(p).astype(np.float32)))
            if s == 'd':
                im = im.resize((512, 256))
            im.save(f'{out}/probe_{s}.webp', quality=86, method=6)
    # Poly Haven surfaces: colour, and normal.xy + roughness in one image
    phm = {}
    for name, m in ph.items():
        T = {}
        P = m.node_tree.nodes['Principled BSDF']
        def find(sock, seen=0):
            for l in sock.links:
                n = l.from_node
                if n.type == 'TEX_IMAGE':
                    return n.image
                for s in n.inputs:
                    r = find(s)
                    if r:
                        return r
        for k, s in (('c', 'Base Color'), ('n', 'Normal'), ('r', 'Roughness'), ('a', 'Alpha')):
            im = find(P.inputs[s])
            if im:
                q = np.empty(im.size[0] * im.size[1] * im.channels, np.float32); im.pixels.foreach_get(q); q = q.reshape(im.size[1], im.size[0], -1)[::-1]
                q = q[..., 3:] .repeat(3, 2) if k == 'a' and q.shape[2] == 4 else q[..., :3]
                T[k] = Image.fromarray((np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)).resize((512, 512), Image.LANCZOS)
        al = P.inputs['Alpha'].links
        key = name.split('.')[0]
        if al and 'a' in T:
            T['c'].putalpha(T['a'].convert('L'))
        T['c'].save(f'{out}/{key}_c.webp', quality=84, method=6)
        n = np.array(T['n']).copy(); n[..., 2] = np.array(T['r'])[..., 1]
        Image.fromarray(n).save(f'{out}/{key}_n.webp', quality=84, method=6)
        phm[name] = dict(key=key, alpha=bool(al), metal=not P.inputs['Metallic'].links and P.inputs['Metallic'].default_value or 0)
    # The surface pictures the page needs
    import shutil
    os.makedirs(out + '/tex', exist_ok=True)
    for n in {t for d in lib.MATS.values() for t in ([d['tex'] + '_c', d['tex'] + '_n'] if 'tex' in d else []) + ([d['atlas']] if 'atlas' in d else []) + ([d['detail'] + '_c', d['detail'] + '_n'] if 'detail' in d else [])}:
        shutil.copy(f'{lib.TEX}/{n}.webp', f'{out}/tex/{n}.webp')
    veil = []
    for n in ('G_V_cat', 'G_V_brand'):
        c = arr(bpy.data.objects[n].data.vertices, 'co', 12).reshape(-1, 3)
        veil.append((c.min(0) - .004, c.max(0) + .004))
    flip = lambda v: [v[0], v[2], -v[1]]
    pivots = {k: flip(v) for k, v in extra['pivots'].items()}
    # Where the lamps are, for highlights and for the way relief is lit
    ends = lambda q: [flip(q[0]), flip(q[1])]
    lamps = dict(desk=flip(extra.get('lampHead', (-1.80, 1.76, 1.16))), floor=flip(extra.get('floorLamp', (-2.23, -1.78, 1.43))), globes=[flip(q) + [q[3]] for q in extra['globes']],
                 spots=[flip(q[0]) + flip(q[1]) for q in extra['spots']], lines=[ends(q) for q in extra['strips']], halo=[ends(q) for q in extra['halo']])
    ref, share = levels(work, size)
    tint = atlases(work, out, size, veil)
    raw = b''.join(blob)
    say('light for moved things')
    P, N, Ls = [], [], {s: [] for s in states}
    for g in [G] + pool:
        i = np.arange(0, len(g['p']), 3); P.append(g['p'][i]); N.append(g['n'][i])
        for s in states:
            Ls[s].append(g['l' + s][i])
    m_ = np.load(f'{work}/mask_A1024.npy'); at = np.argwhere(m_)[::5]
    P.append(np.load(f'{work}/pos_A1024.npy')[at[:, 0], at[:, 1]]); N.append(np.load(f'{work}/nrm_A1024.npy')[at[:, 0], at[:, 1]])
    for s in states:
        n_ = size('A', s); q = np.load(f'{work}/lm_A_{s}.npy').astype(np.float32); e = at * n_ // 1024
        Ls[s].append(np.nan_to_num(q[e[:, 0], e[:, 1]]))
    turn = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32)
    vlo, vhi = np.array([-2.5, 0, -2.1]), np.array([2.5, 2.65, 2.1])
    vol = volume(turn(np.concatenate(P)), turn(np.concatenate(N)), {s: np.concatenate(v) for s, v in Ls.items()}, vlo, vhi)
    vat = len(raw); raw += vol.tobytes()
    meta = dict(lo=[float(LO[0]), float(LO[2]), float(-HI[1])], hi=[float(HI[0]), float(HI[2]), float(-LO[1])], k=K, range=RANGE, faint=[1 / DIM, 1 / SHUT], groups=groups, city=city, solids=extra['solids'], near=near, ph=phm, tris=tt, verts=tv,
                tint=tint, pivots=pivots, free=extra['free'], lamps=lamps, ref=ref, share=share, raw=len(raw), rest=city['p'], vol=dict(at=vat, n=VOL, per=vol.shape[-1], lo=vlo.tolist(), hi=vhi.tolist()))
    open(out + '/scene.bin.gz', 'wb').write(gzip.compress(planes(groups, raw, city['p']), 9))
    json.dump(meta, open(out + '/scene.json', 'w'), separators=(',', ':'))
    say('geometry', len(raw) / 1e6, 'MB raw', os.path.getsize(out + '/scene.bin.gz') / 1e6, 'MB gzipped')
