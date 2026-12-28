"""The cloth solver in drape.c, built on first use with the system's C compiler (only bed_sim.py and far_cloth.py need it)."""
import ctypes as c, os, subprocess, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); lib_ = None


def solver():
    global lib_
    if lib_ is None:
        so = os.path.join(tempfile.mkdtemp(), 'drape.so'); subprocess.run(['cc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', HERE + '/drape.c', '-o', so, '-lm'], check=True); lib_ = c.CDLL(so)
    return lib_


def edges(F):
    """Sides of the quads, their diagonals, and the reach across each inner side, which is what resists bending."""
    F = np.asarray(F); a = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]); a = a[a[:, 0] != a[:, 1]]
    far = {}; bend = []
    for q in F.tolist():
        for i in range(4):
            k = (min(q[i], q[(i + 1) % 4]), max(q[i], q[(i + 1) % 4])); o = (q[(i + 3) % 4], q[(i + 2) % 4], q[i] == k[0])
            if k in far:
                p = far[k]
                for m in (0, 1):
                    bend.append((p[m], o[m if p[2] == o[2] else 1 - m]))
            else:
                far[k] = o
    side = np.array(list(far)); return side, np.concatenate([F[:, [0, 2]], F[:, [1, 3]]]), np.unique(np.sort(np.array(bend), 1), axis=0)


def edges3(F):
    """The same for triangles."""
    far, bend = {}, []
    for q in np.asarray(F).tolist():
        for i in range(3):
            a, b, o = q[i], q[(i + 1) % 3], q[(i + 2) % 3]; k = (min(a, b), max(a, b))
            if k in far:
                bend.append((far[k], o))
            else:
                far[k] = o
    return np.array(list(far)), np.zeros((0, 2), int), np.array(bend)


def drape(X, F, rest, boxes=(), on=None, still=None, pairs=None, pattern=None, seconds=2.4, dt=1 / 480, gravity=9.8, air=2., rub=.5, press=0., thick=.006, own=.016, ownrub=.3,
          grow=(1, 0), stretch=2e-7, shear=4e-6, bend=3e-5, calm=.75, mass=None, quads=None, more=None):
    """X points, F quads, rest(a, b) the pattern's distance between two arrays of points. on: triangles (n, 3, 3) of what it lies on, facing out."""
    F = np.asarray(F); s, d, b = edges(F) if F.shape[1] == 4 else edges3(F)
    if F.shape[1] == 3:
        F = F[:, [0, 1, 2, 2]]
    d = d[d[:, 0] != d[:, 1]]; b = b[b[:, 0] != b[:, 1]]; E = np.concatenate([s, d, b]); R = rest(E[:, 0], E[:, 1]); C = np.concatenate([np.full(len(s), stretch), np.full(len(d), shear), np.full(len(b), bend)])
    if more is not None:
        E, R, C = np.concatenate([E, more[0]]), np.concatenate([R, more[1]]), np.concatenate([C, more[2]])
    o = np.random.default_rng(1).permutation(len(E)); E, R, C = E[o], R[o], C[o]
    X = np.ascontiguousarray(X, np.float64).copy(); n = len(X); w = np.ones(n) if mass is None else 1 / np.asarray(mass, float)
    if still is not None:
        w[still] = 0
    pt = np.ascontiguousarray(pattern if pattern is not None else np.zeros((n, 4)), np.float64); Q = np.ascontiguousarray(F if quads is None else quads, np.int32); pr = pairs or (np.zeros((0, 2)), np.zeros(0), np.zeros(0))
    tv = np.ascontiguousarray(on if on is not None else np.zeros((0, 3, 3)), np.float64); bx = np.ascontiguousarray(np.array(boxes, float).reshape(-1, 7))
    P = np.array([dt, seconds / dt, gravity, air, rub, press, thick, own if pattern is not None else 0, ownrub, grow[0], grow[1] / dt, calm], float)
    i32, f64 = lambda a: np.ascontiguousarray(a, np.int32).ctypes.data_as(c.c_void_p), lambda a: np.ascontiguousarray(a, np.float64).ctypes.data_as(c.c_void_p); hold = [np.ascontiguousarray(a, t) for a, t in ((E, np.int32), (R, float), (C, float), (Q, np.int32), (pr[0], np.int32), (pr[1], float), (pr[2], float))]; p = [a.ctypes.data_as(c.c_void_p) for a in hold]
    solver().drape(n, X.ctypes.data_as(c.c_void_p), w.ctypes.data_as(c.c_void_p), len(E), p[0], p[1], p[2], len(Q), p[3], len(pr[0]), p[4], p[5], p[6], len(bx), bx.ctypes.data_as(c.c_void_p), len(tv), tv.ctypes.data_as(c.c_void_p), pt.ctypes.data_as(c.c_void_p), P.ctypes.data_as(c.c_void_p))
    return X


def box(x0, x1, y0, y1, z0, z1, r=.01):
    return ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2, r)
