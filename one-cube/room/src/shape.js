// Reads a moving piece's own shape from its points: which way it is long, thin or round, and how big it is that way.
// The model is free to place and turn things; the page works out the rest. Pure maths, no drawing.
import { add, cross, dot, len, mul, sub, unit } from './physics.js'

// Main directions of a cloud of points, longest first, by turning the spread matrix until it is diagonal
export function spread(pts) {
  const n = pts.length || 1,
    c = mul(
      pts.reduce((s, p) => add(s, p), [0, 0, 0]),
      1 / n
    ),
    M = [
      [0, 0, 0],
      [0, 0, 0],
      [0, 0, 0]
    ],
    V = [
      [1, 0, 0],
      [0, 1, 0],
      [0, 0, 1]
    ]
  for (const p of pts) {
    const d = sub(p, c)
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) M[i][j] += (d[i] * d[j]) / n
  }
  for (let k = 0; k < 24; k++)
    for (const [p, q] of [
      [0, 1],
      [0, 2],
      [1, 2]
    ]) {
      if (Math.abs(M[p][q]) < 1e-16) continue
      const a = 0.5 * Math.atan2(2 * M[p][q], M[p][p] - M[q][q]),
        s = Math.sin(a),
        o = Math.cos(a)
      for (let i = 0; i < 3; i++) {
        const x = M[i][p],
          y = M[i][q]
        M[i][p] = o * x + s * y
        M[i][q] = o * y - s * x
      }
      for (let i = 0; i < 3; i++) {
        const x = M[p][i],
          y = M[q][i]
        M[p][i] = o * x + s * y
        M[q][i] = o * y - s * x
        const u = V[p][i],
          v = V[q][i]
        V[p][i] = o * u + s * v
        V[q][i] = o * v - s * u
      }
    }
  const l = [0, 1, 2].map(i => ({ size: Math.sqrt(Math.max(0, M[i][i])), dir: unit(V[i]) })).sort((a, b) => b.size - a.size)
  return { c, long: l[0].dir, mid: l[1].dir, thin: l[2].dir, sizes: l.map(x => x.size) }
}
// The direction a round thing turns about: the one whose size is unlike the other two
export function axle(pts) {
  const s = spread(pts),
    [a, b, c] = s.sizes
  return a - b > b - c ? s.long : s.thin
}
// How far the points reach along three square directions: the middle and the half sizes
export function fit(pts, R) {
  const lo = [Infinity, Infinity, Infinity],
    hi = [-Infinity, -Infinity, -Infinity]
  for (const p of pts)
    for (let i = 0; i < 3; i++) {
      const x = dot(p, R[i])
      if (x < lo[i]) lo[i] = x
      if (x > hi[i]) hi[i] = x
    }
  const m = lo.map((x, i) => (x + hi[i]) / 2)
  return { c: add(add(mul(R[0], m[0]), R[1], m[1]), R[2], m[2]), h: lo.map((x, i) => Math.max(0.001, (hi[i] - x) / 2)) }
}
// Upright things turned about the vertical: the turn that gives the smallest footprint
export function upright(pts) {
  const flat = pts.length > 900 ? pts.filter((_, i) => i % Math.ceil(pts.length / 900) === 0) : pts
  let best = Infinity,
    at = 0
  const area = a => {
    const R = turned(a),
      f = fit(flat, R)
    return f.h[0] * f.h[2]
  }
  for (let d = 0; d < 90; d += 1.5) {
    const a = (d * Math.PI) / 180,
      k = area(a)
    if (k < best - 1e-9) {
      best = k
      at = a
    }
  }
  for (let s = 0.012; s > 2e-4; s /= 2)
    for (const d of [s, -s]) {
      const k = area(at + d)
      if (k < best) {
        best = k
        at += d
      }
    }
  return turned(at)
}
const turned = a => {
  const c = Math.cos(a),
    s = Math.sin(a)
  return [
    [c, 0, -s],
    [0, 1, 0],
    [s, 0, c]
  ]
}
// Three square directions from a main one and a rough second
export const frame = (l, n) => {
  const x = unit(l),
    y = unit(add(n, x, -dot(n, x)))
  return [x, y, cross(x, y)]
}
export function toQuat(R) {
  // rows are where x, y and z end up
  const [[a, b, c], [d, e, f], [g, h, i]] = R,
    t = a + e + i
  if (t > 0) {
    const s = Math.sqrt(t + 1) * 2
    return [(f - h) / s, (g - c) / s, (b - d) / s, s / 4]
  }
  if (a > e && a > i) {
    const s = Math.sqrt(1 + a - e - i) * 2
    return [s / 4, (b + d) / s, (g + c) / s, (f - h) / s]
  }
  if (e > i) {
    const s = Math.sqrt(1 + e - a - i) * 2
    return [(b + d) / s, s / 4, (f + h) / s, (g - c) / s]
  }
  const s = Math.sqrt(1 + i - a - e) * 2
  return [(g + c) / s, (f + h) / s, s / 4, (b - d) / s]
}
export const conj = q => [-q[0], -q[1], -q[2], q[3]]
export function slerp(a, b, t) {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]
  if (d < 0) {
    b = b.map(x => -x)
    d = -d
  }
  let u = 1 - t,
    v = t
  if (d < 0.9995) {
    const o = Math.acos(d),
      s = Math.sin(o)
    u = Math.sin(o * u) / s
    v = Math.sin(o * v) / s
  }
  const q = a.map((x, i) => x * u + b[i] * v),
    l = Math.hypot(...q)
  return q.map(x => x / l)
}
// The way out into the room from the wall something stands at
export function outward(c, room) {
  const l = [
    [c[0] - room.min[0], [1, 0, 0]],
    [room.max[0] - c[0], [-1, 0, 0]],
    [c[2] - room.min[2], [0, 0, 1]],
    [room.max[2] - c[2], [0, 0, -1]]
  ]
  return l.sort((a, b) => a[0] - b[0])[0][1]
}
// A spring that behaves the same at any frame rate. hz: how quick; damp: 1 settles without passing the mark
export class Spring {
  constructor(x = 0, hz = 3, damp = 1) {
    this.x = this.to = x
    this.v = 0
    this.hz = hz
    this.damp = damp
  }
  step(dt, calm) {
    if (calm) {
      this.x = this.to
      this.v = 0
      return this.x
    }
    const w = this.hz * 6.28318,
      n = Math.max(1, Math.ceil(dt * 480)),
      h = dt / n
    for (let i = 0; i < n; i++) {
      const f = 1 + 2 * h * this.damp * w,
        d = 1 / (f + h * h * w * w),
        x = this.x
      this.x = (f * x + h * this.v + h * h * w * w * this.to) * d
      this.v = (this.v + h * w * w * (this.to - x)) * d
    }
    if (Math.abs(this.x - this.to) < 2e-4 && Math.abs(this.v) < 2e-3) {
      this.x = this.to
      this.v = 0
    }
    return this.x
  }
  get still() {
    return this.x === this.to && !this.v
  }
}
export { len }
// A plain body that throws the same soft shadow as a cloud of points: three square directions R, the middle c, the half sizes
// h longest first, how round its outline is (round) and its edges are (soft). A ball comes out round in both, a cube in neither
export function shapeOf(pts) {
  const s = spread(pts),
    R = [s.long, s.mid, cross(s.long, s.mid)],
    f = fit(pts, R),
    h = f.h
  const order = [0, 1, 2].sort((a, b) => h[b] - h[a]),
    [x, y, z] = order.map(i => h[i]),
    axes = order.map(i => R[i]),
    local = pts.map(p => axes.map(a => dot(a, sub(p, f.c))))
  // Where the points reach at the corners: 1 on an ellipse or a ball, 1.41 in the corner of a square, 1.73 in that of a cube
  const reach = of => {
    const l = local.map(of).sort((a, b) => a - b)
    return l[Math.floor(l.length * 0.97)] || 1
  }
  const flat = reach(p => Math.hypot(p[0] / x, p[1] / y)),
    all = reach(p => Math.hypot(p[0] / x, p[1] / y, p[2] / z)),
    k = (v, a, b) => Math.max(0, Math.min(1, (b - v) / (b - a)))
  const round = y * (0.15 + 0.85 * k(flat, 1.06, 1.38)),
    soft = Math.min(round, z * (0.25 + 0.75 * k(all, 1.12, 1.62)))
  return { R: axes, c: f.c, h: [x, y, z], round, soft }
}
