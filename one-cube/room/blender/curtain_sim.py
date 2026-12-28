"""The curtain, hung once and stored in curtain.npz, which shell_extra.curtain() reads. Run again only when the window or the track moves.

  python curtain_sim.py [OUT.npz]

A length of heavy linen hangs from its tape in even waves; further down each fold is given a width and a lean of its own. Then
gravity takes over: the cloth is a touch too long, so it settles, leans on the sill and just breaks on the floor.
"""
import bpy, numpy as np, math, os, sys
from bed_sim import mesh, block, solid, drop

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)) + '/curtain.npz'
X, TOP, Y0, Y1 = -2.392, 2.556, -.900, -.365      # track, top of the tape, and the space the drawn curtain takes
WIDE, LONG, NF, NX, NZ = 1.27, 2.562, 6, 132, 96


def wave(y0, y1, amp, k):
    """NX + 1 points, evenly spaced along a wavy line from y0 to y1."""
    t = np.linspace(0, 1, 4000); e = np.concatenate([[0], np.cumsum(k)]) / k.sum(); ph = np.interp(t, e, np.arange(NF + 1))
    p = np.stack([X + amp * np.sin(2 * np.pi * ph), y0 + (y1 - y0) * t], 1); s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    return np.stack([np.interp(np.linspace(0, s[-1], NX + 1), s, p[:, i]) for i in (0, 1)], 1), s[-1]


def fit(y0, y1, k):
    """The depth of wave that uses up the whole width of the cloth."""
    a, b = 0, .2
    for _ in range(40):
        m = (a + b) / 2; a, b = (m, b) if wave(y0, y1, m, k)[1] < WIDE else (a, m)
    return wave(y0, y1, a, k)[0]


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.frame_start = 1; s.frame_end = 400; s.render.fps = 25
    solid(block('floor', -3, 0, -3, 3, -.1, 0, 0), .002, 30); solid(block('wall', -2.6, -2.4995, -3, 3, 0, 3, 0), .002)
    solid(block('stool', -2.55, -2.432, -.44, 2, .862, .892, .004, 2), .002, 10); solid(block('case', -2.55, -2.480, -.416, 2, .80, 2.37, .003, 1), .002, 10)
    solid(block('stop', -2.5, -2.2, -1.1, -.918, 0, 2.6, .004, 2), .002, 4)
    r = np.random.default_rng(3); k0, k1, k2 = r.uniform(.90, 1.10, NF), r.uniform(.52, 1.55, NF), r.uniform(.55, 1.50, NF); t = np.linspace(0, 1, NZ + 1); V = []
    for q in t:
        a = min(1, q / .5); b = max(0, (q - .4) / .6); k = k0 * (1 - a) + (k1 * (1 - b) + k2 * b) * a
        p = fit(Y0 + .010 * a * math.sin(5 * q), Y1 + .035 * q + .006 * math.sin(7 * q), k)
        u = np.linspace(0, 1, NX + 1); p[:, 0] += .010 * a * np.sin(4.1 * u + 2.6 * q + 1); p[:, 1] += .010 * a * np.sin(9 * u + 3.3 * q)
        V.append(np.concatenate([p, np.full((NX + 1, 1), max(TOP - LONG * q, .004 + .004 * (1 - q)))], 1))
    va = np.concatenate(V); f = [[j * (NX + 1) + i, j * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i] for j in range(NZ) for i in range(NX)]
    o = mesh('curtain', va, f)
    pins = np.zeros(len(va)); pins[:NX + 1] = 1; pins[NX + 1:2 * (NX + 1)] = .9
    def on(fr, c): c.air_damping = 1 if fr < 60 else 4
    v = drop(o, int(os.environ.get('FRAMES', 120)), mass=.42, tension=40, shear=12, bend=1.6, quality=6, self_=.004, damp=8, dist=.004, pins=pins, fric=10, on=on)
    v = v.reshape(NZ + 1, NX + 1, 3)
    for _ in range(3):                                          # the weave would not hold creases this small
        q = v.copy(); q[1:-1] = (v[:-2] + 2 * v[1:-1] + v[2:]) / 4; v = q.copy(); v[:, 1:-1] = (q[:, :-2] + 2 * q[:, 1:-1] + q[:, 2:]) / 4
    np.savez_compressed(OUT, v=v.astype(np.float32), wide=WIDE, long=LONG); print(v.min((0, 1)), v.max((0, 1)))
