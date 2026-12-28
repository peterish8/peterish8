// A small rigid-body solver: balls and boxes against the room's collision boxes and each other.
// Fixed steps, sequential impulses, a swept test for fast things, and sleep. Pure maths, no DOM, no drawing.
// Units are metres, kilograms and seconds; axes are three.js (y up).
export const STEP = 1 / 240
const G = 9.81,
  SLOP = 0.0006,
  PUSH = 0.35,
  TURNS = 14,
  VMAX = 14,
  WMAX = 60,
  REST_V = 0.045,
  REST_W = 0.35,
  REST_T = 0.45,
  LIVELY = 0.3

export const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k],
  sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k]
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len = a => Math.hypot(a[0], a[1], a[2])
export const unit = a => {
  const l = len(a) || 1
  return [a[0] / l, a[1] / l, a[2] / l]
}
export const qmul = (a, b) => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]
]
export const qnorm = q => {
  const l = Math.hypot(...q) || 1
  return q.map(x => x / l)
}
export const qaxis = (n, a) => {
  const s = Math.sin(a / 2)
  return [n[0] * s, n[1] * s, n[2] * s, Math.cos(a / 2)]
}
// The three directions of a turned box, as rows
export function axes([x, y, z, w]) {
  return [
    [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)],
    [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)],
    [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]
  ]
}
export const qrot = (q, v) => {
  const R = axes(q)
  return add(add(mul(R[0], v[0]), R[1], v[1]), R[2], v[2])
}
const FLAT = [
    [1, 0, 0],
    [0, 1, 0],
    [0, 0, 1]
  ],
  clamp = (x, a, b) => (x < a ? a : x > b ? b : x)

// shape: { r } for a ball or { h: [x, y, z] } half sizes for a box
export class Body {
  constructor({
    name = '',
    r = 0,
    h = null,
    mass = 0.1,
    p = [0, 0, 0],
    q = [0, 0, 0, 1],
    bounce = 0.3,
    grip = 0.5,
    roll = 0,
    air = 0,
    spin = 0,
    onHit = null
  }) {
    Object.assign(this, {
      name,
      r,
      h,
      p: p.slice(),
      q: q.slice(),
      v: [0, 0, 0],
      w: [0, 0, 0],
      im: 1 / mass,
      mass,
      bounce,
      grip,
      roll,
      air,
      spin,
      onHit,
      asleep: true,
      still: 0,
      touching: false,
      held: false
    })
    const I = r ? Array(3).fill(0.4 * mass * r * r) : [0, 1, 2].map(i => (mass / 3) * (h[(i + 1) % 3] ** 2 + h[(i + 2) % 3] ** 2))
    this.I = I
    this.ii = I.map(x => 1 / x)
    this.reach = r || Math.hypot(...h)
    this.inner = r || Math.min(...h)
    this.frame()
  }
  frame() {
    this.R = axes(this.q)
  }
  // Inverse inertia times a vector, in room axes
  turnBy(t) {
    if (this.r) return mul(t, this.ii[0])
    const R = this.R
    return add(add(mul(R[0], dot(R[0], t) * this.ii[0]), R[1], dot(R[1], t) * this.ii[1]), R[2], dot(R[2], t) * this.ii[2])
  }
  spinOf(w) {
    if (this.r) return mul(w, this.I[0])
    const R = this.R
    return add(add(mul(R[0], dot(R[0], w) * this.I[0]), R[1], dot(R[1], w) * this.I[1]), R[2], dot(R[2], w) * this.I[2])
  }
  at(x) {
    return add(this.v, cross(this.w, sub(x, this.p)))
  }
  hit(x, j) {
    this.v = add(this.v, j, this.im)
    this.w = add(this.w, this.turnBy(cross(sub(x, this.p), j)))
  }
  wake() {
    this.asleep = false
    this.still = 0
  }
  get motion() {
    return 0.5 * this.mass * dot(this.v, this.v) + 0.5 * dot(this.w, this.spinOf(this.w))
  }
  get energy() {
    return this.motion + this.mass * G * this.p[1]
  }
}
// Something that does not give way. It may be turned, and it may move by itself (the skateboard)
export const block = ({ name = '', min, max, c, h, q }) => {
  const b = {
    name,
    c: c || min.map((x, i) => (x + max[i]) / 2),
    h: h || min.map((x, i) => (max[i] - x) / 2),
    R: q ? axes(q) : FLAT,
    v: [0, 0, 0],
    w: [0, 0, 0]
  }
  return bound(b)
}
export const bound = b => {
  const e = [0, 1, 2].map(i => Math.abs(b.R[0][i]) * b.h[0] + Math.abs(b.R[1][i]) * b.h[1] + Math.abs(b.R[2][i]) * b.h[2])
  b.lo = sub(b.c, e)
  b.hi = add(b.c, e)
  return b
}

export class World {
  // room: { min, max } seen from inside; solids: boxes { name, min, max }
  constructor(room, solids) {
    this.room = room
    this.blocks = solids.map(block)
    this.bodies = []
    this.acc = 0
  }
  add(b) {
    const x = b instanceof Body ? b : new Body(b)
    this.bodies.push(x)
    return x
  }
  get awake() {
    return this.bodies.some(b => !b.asleep && !b.held)
  }
  // Long frames are capped, never replayed as a leap
  update(dt) {
    this.acc += clamp(dt, 0, 0.1)
    let n = 0
    while (this.acc >= STEP) {
      this.acc -= STEP
      if (this.awake) {
        this.step(STEP)
        n++
      }
    }
    return n
  }
  // Run on until everything lies still, for people who asked for no motion
  settle(limit = 12) {
    for (let t = 0; t < limit && this.awake; t += STEP) this.step(STEP)
    for (const b of this.bodies) if (!b.held) sleep(b)
    this.acc = 0
  }

  step(dt) {
    const live = this.bodies.filter(b => !b.asleep && !b.held)
    for (const b of live) {
      b.free = !b.touching
      b.touching = false
      b.v0 = b.v
      b.w0 = b.w
      b.v = [b.v[0], b.v[1] - G * dt, b.v[2]]
      if (b.air) b.v = mul(b.v, Math.exp(-b.air * dt))
      if (b.spin) b.w = mul(b.w, Math.exp(-b.spin * dt))
      const s = len(b.v),
        t = len(b.w)
      if (s > VMAX) b.v = mul(b.v, VMAX / s)
      if (t > WMAX) b.w = mul(b.w, WMAX / t)
    }
    const C = this.contacts(live)
    solve(C, live)
    for (const b of live) {
      // Falling freely, the half step of gravity makes the arc exact
      let d = mul(b.v, dt)
      if (b.free && !b.touching) d[1] += 0.5 * G * dt * dt
      b.p = this.sweep(b, d)
      b.y1 = b.p[1]
      const e = b.motion
      const a = len(b.w) * dt
      if (a > 1e-9) {
        const L = b.spinOf(b.w),
          k = 0.5 * dt
        b.q = qnorm(add4(b.q, qmul([b.w[0], b.w[1], b.w[2], 0], b.q), k))
        b.frame()
        // Spin keeps its momentum as the box turns, and may never gain by it
        if (!b.r) {
          b.w = b.turnBy(L)
          const f = b.motion
          if (f > e) {
            const own = 0.5 * b.mass * dot(b.v, b.v)
            b.w = mul(b.w, Math.sqrt(Math.max(0, (e - own) / Math.max(f - own, 1e-12))))
          }
        }
      }
    }
    for (const c of C) {
      const d = c.d - SLOP
      if (d <= 0) continue
      const k = Math.min(PUSH * d, 0.0006) / c.share / (c.a.im + (c.b?.im || 0))
      c.a.p = add(c.a.p, c.n, k * c.a.im)
      if (c.b?.im && !c.b.held) c.b.p = add(c.b.p, c.n, -k * c.b.im)
    }
    // Being pushed clear can lift something. It pays for that height out of its motion
    for (const b of live)
      if (b.touching) {
        const up = b.p[1] - (b.y1 ?? b.p[1])
        if (up > 0) {
          const m = b.motion,
            k = Math.sqrt(Math.max(0, 1 - (b.mass * G * up) / Math.max(m, 1e-12)))
          b.v = mul(b.v, k)
          b.w = mul(b.w, k)
        }
      }
    for (const b of live) {
      if (b.touching && b.roll) {
        const k = Math.exp(-b.roll * dt)
        b.w = mul(b.w, k)
        b.v = [b.v[0] * k, b.v[1], b.v[2] * k]
      }
      if (b.touching && len(b.v) < REST_V && len(b.w) < REST_W / Math.max(0.4, b.reach * 6)) {
        b.still += dt
        if (b.still > REST_T) sleep(b)
      } else b.still = 0
    }
  }

  // Never step through a thin thing: stop where the path first meets it
  sweep(b, d) {
    const l = len(d)
    if (l < b.inner * 0.4) return add(b.p, d)
    let t = 1
    const m = b.inner * 0.6
    for (const s of this.blocks) {
      if (b.p.some((x, i) => Math.min(x, x + d[i]) > s.hi[i] + m || Math.max(x, x + d[i]) < s.lo[i] - m)) continue
      const o = s.R.map(r => dot(r, sub(b.p, s.c))),
        e = s.R.map(r => dot(r, d))
      let a = 0,
        z = 1,
        ok = true
      for (let i = 0; i < 3 && ok; i++) {
        const h = s.h[i] + m
        if (Math.abs(e[i]) < 1e-12) {
          ok = Math.abs(o[i]) < h
          continue
        }
        let u = (-h - o[i]) / e[i],
          v = (h - o[i]) / e[i]
        if (u > v) [u, v] = [v, u]
        a = Math.max(a, u)
        z = Math.min(z, v)
        ok = a <= z
      }
      if (ok && a > 0 && a < t) t = a
    }
    return add(b.p, d, t)
  }

  contacts(live) {
    const C = [],
      push = (a, b, list) => {
        if (!list.length) return
        for (const [x, n, d] of list) C.push({ a, b, x, n, d, share: list.length, jn: 0, jt: [0, 0, 0] })
      }
    for (const b of live) {
      const walls = []
      for (let i = 0; i < 3; i++)
        for (const s of [1, -1]) {
          const w = s > 0 ? this.room.min[i] : this.room.max[i]
          if (s * (b.p[i] - w) > b.reach) continue
          const n = [0, 0, 0]
          n[i] = s
          if (b.r) {
            const d = b.r - s * (b.p[i] - w)
            if (d > 0) push(b, null, [[add(b.p, n, -b.r), n, d]])
          } else {
            const l = []
            for (let k = 0; k < 8; k++) {
              const x = corner(b, k),
                d = s * (w - x[i])
              if (d > 0) l.push([x, n, d])
            }
            push(b, null, l)
          }
        }
      for (const s of this.blocks) {
        if (b.p.some((x, i) => x + b.reach < s.lo[i] || x - b.reach > s.hi[i])) continue
        push(b, s, b.r ? ballBox(b.p, b.r, s.c, s.h, s.R) : boxBox(b.p, b.h, b.R, s.c, s.h, s.R))
      }
      for (const o of this.bodies) {
        if (o === b || o.held || (!o.asleep && o.id < b.id)) continue
        const g = sub(b.p, o.p)
        if (dot(g, g) > (b.reach + o.reach) ** 2) continue
        const l =
          b.r && o.r
            ? ballBall(b, o)
            : b.r
              ? ballBox(b.p, b.r, o.p, o.h, o.R)
              : o.r
                ? ballBox(o.p, o.r, b.p, b.h, b.R).map(([x, n, d]) => [x, mul(n, -1), d])
                : boxBox(b.p, b.h, b.R, o.p, o.h, o.R)
        if (l.length && o.asleep && len(sub(b.v0, o.v)) > 0.12) {
          o.wake()
          o.v0 = o.v
          o.w0 = o.w
          o.free = false
          live.push(o)
        }
        push(b, o, l)
      }
    }
    return C
  }
}
let ids = 0
Object.defineProperty(Body.prototype, 'id', {
  get() {
    return (this._id ||= ++ids)
  }
})
const sleep = b => {
  b.asleep = true
  b.v = [0, 0, 0]
  b.w = [0, 0, 0]
  b.still = 0
}
const add4 = (a, b, k) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k, a[3] + b[3] * k]
const corner = (b, k) =>
  add(add(add(b.p, b.R[0], k & 1 ? b.h[0] : -b.h[0]), b.R[1], k & 2 ? b.h[1] : -b.h[1]), b.R[2], k & 4 ? b.h[2] : -b.h[2])
const speed = (b, x) => (!b ? [0, 0, 0] : b.at ? b.at(x) : add(b.v, cross(b.w, sub(x, b.c)))),
  heavy = b => !b || !b.im || b.asleep

function solve(C, live) {
  if (!C.length) return
  const was = new Map(live.map(b => [b, b.motion]))
  let moved = false
  for (const c of C) {
    const { a, b, x, n } = c,
      fixed = heavy(b)
    c.fixed = fixed
    a.touching = true
    if (!fixed) b.touching = true
    if (b && !b.im && dot(b.v, b.v) + dot(b.w, b.w) > 1e-8) moved = true
    const eff = m => {
      let k = a.im + dot(m, cross(a.turnBy(cross(sub(x, a.p), m)), sub(x, a.p)))
      if (!fixed) k += b.im + dot(m, cross(b.turnBy(cross(sub(x, b.p), m)), sub(x, b.p)))
      return 1 / k
    }
    c.mn = eff(n)
    c.eff = eff
    // Speed of approach before gravity had its say, so a ball at rest stays at rest
    const before = sub(add(a.v0, cross(a.w0, sub(x, a.p))), fixed ? speed(b?.im ? null : b, x) : add(b.v0, cross(b.w0, sub(x, b.p)))),
      vn = dot(before, n),
      e = b?.bounce !== undefined ? Math.max(a.bounce, b.bounce) : a.bounce
    c.want = vn < -LIVELY ? -e * vn : 0
    c.mu = b?.grip !== undefined ? Math.sqrt(a.grip * b.grip) : a.grip
    c.vn = vn
  }
  for (let i = 0; i < TURNS; i++)
    for (const c of C) {
      const { a, b, x, n, fixed } = c,
        other = fixed ? (b?.im ? [0, 0, 0] : speed(b, x)) : b.at(x)
      let dv = sub(a.at(x), other),
        j = Math.max(0, c.jn + (c.want - dot(dv, n)) * c.mn),
        k = j - c.jn
      c.jn = j
      if (k) {
        a.hit(x, mul(n, k))
        if (!fixed) b.hit(x, mul(n, -k))
      }
      dv = sub(a.at(x), fixed ? other : b.at(x))
      const t = add(dv, n, -dot(dv, n)),
        l = len(t)
      if (l < 1e-7) continue
      const u = mul(t, 1 / l),
        want = add(c.jt, u, -l * c.eff(u)),
        lim = c.mu * c.jn,
        m = len(want),
        jt = m > lim ? mul(want, lim / (m || 1)) : want,
        dj = sub(jt, c.jt)
      c.jt = jt
      a.hit(x, dj)
      if (!fixed) b.hit(x, mul(dj, -1))
    }
  // Bounces and friction together can round up by a hair. Energy may be lost here, never made
  if (!moved) {
    let e0 = 0,
      e1 = 0
    for (const b of live)
      if (b.touching) {
        e0 += was.get(b) ?? 0
        e1 += b.motion
      }
    if (e1 > e0 && e1 > 0) {
      const k = Math.sqrt(e0 / e1)
      for (const b of live)
        if (b.touching) {
          b.v = mul(b.v, k)
          b.w = mul(b.w, k)
        }
    }
  }
  const told = new Set()
  for (const c of C)
    if (c.vn < -LIVELY)
      for (const [q, o] of [
        [c.a, c.b],
        [c.fixed ? null : c.b, c.a]
      ])
        if (q?.onHit && !told.has(q)) {
          told.add(q)
          q.onHit(-c.vn, o, c.x)
        }
}

function ballBall(a, b) {
  const d = sub(a.p, b.p),
    l = len(d),
    g = a.r + b.r - l
  if (g <= 0) return []
  const n = l > 1e-6 ? mul(d, 1 / l) : [0, 1, 0]
  return [[add(b.p, n, b.r), n, g]]
}
function ballBox(p, r, c, h, R) {
  const d = sub(p, c),
    o = R.map(k => dot(k, d)),
    q = o.map((x, i) => clamp(x, -h[i], h[i])),
    g = sub(o, q),
    l = len(g)
  if (l > r) return []
  let n, depth
  if (l > 1e-7) {
    n = mul(g, 1 / l)
    depth = r - l
  } else {
    let i = 0,
      m = Infinity
    for (let k = 0; k < 3; k++)
      if (h[k] - Math.abs(o[k]) < m) {
        m = h[k] - Math.abs(o[k])
        i = k
      }
    n = [0, 0, 0]
    n[i] = o[i] < 0 ? -1 : 1
    q[i] = n[i] * h[i]
    depth = r + m
  }
  const out = v => add(add(mul(R[0], v[0]), R[1], v[1]), R[2], v[2])
  return [[add(c, out(q)), out(n), depth]]
}
// Two turned boxes: the least overlapping direction, then up to eight points where the faces meet. The normal points at a
function boxBox(pa, ha, A, pb, hb, B) {
  const d = sub(pb, pa),
    size = (h, R, n) => Math.abs(dot(R[0], n)) * h[0] + Math.abs(dot(R[1], n)) * h[1] + Math.abs(dot(R[2], n)) * h[2]
  let best = Infinity,
    pickd = null
  const tryAxis = (n, kind, i, j, bias) => {
    const g = size(ha, A, n) + size(hb, B, n) - Math.abs(dot(d, n))
    if (g <= 0) return false
    if (g * bias < best) {
      best = g * bias
      pickd = { n: dot(d, n) < 0 ? mul(n, -1) : n, kind, i, j, g }
    }
    return true
  }
  for (let i = 0; i < 3; i++) if (!tryAxis(A[i], 'a', i, 0, 1) || !tryAxis(B[i], 'b', i, 0, 1.0001)) return []
  for (let i = 0; i < 3; i++)
    for (let j = 0; j < 3; j++) {
      const n = cross(A[i], B[j]),
        l = len(n)
      if (l < 1e-4) continue
      if (!tryAxis(mul(n, 1 / l), 'e', i, j, 1.08)) return []
    }
  const { n, kind, i, j, g } = pickd,
    back = mul(n, -1) // n points from a to b
  if (kind === 'e') {
    const mid = (p, h, R, s, k) => {
      let x = p
      for (let m = 0; m < 3; m++) if (m !== k) x = add(x, R[m], dot(R[m], s) > 0 ? h[m] : -h[m])
      return x
    }
    const x = mid(pa, ha, A, n, i),
      y = mid(pb, hb, B, back, j),
      u = A[i],
      v = B[j],
      w = sub(x, y),
      b = dot(u, v),
      D = 1 - b * b,
      s = (b * dot(v, w) - dot(u, w)) / D,
      t = (dot(v, w) - b * dot(u, w)) / D
    return [[mul(add(add(x, u, clamp(s, -ha[i], ha[i])), add(y, v, clamp(t, -hb[j], hb[j]))), 0.5), back, g]]
  }
  // Clip the facing side of one box to the sides of the other
  const [P, H, R, Q, K, S, f] = kind === 'a' ? [pa, ha, A, pb, hb, B, n] : [pb, hb, B, pa, ha, A, back]
  let m = 0
  for (let k = 1; k < 3; k++) if (Math.abs(dot(S[k], f)) > Math.abs(dot(S[m], f))) m = k
  const c = add(Q, S[m], dot(S[m], f) < 0 ? K[m] : -K[m]),
    e = S[(m + 1) % 3],
    o = S[(m + 2) % 3],
    he = K[(m + 1) % 3],
    ho = K[(m + 2) % 3]
  let poly = [
    [1, 1],
    [-1, 1],
    [-1, -1],
    [1, -1]
  ].map(([x, y]) => add(add(c, e, x * he), o, y * ho))
  for (const k of [(i + 1) % 3, (i + 2) % 3])
    for (const s of [1, -1]) {
      const dist = x => s * dot(R[k], sub(x, P)) - H[k],
        next = []
      poly.forEach((x, q) => {
        const y = poly[(q + 1) % poly.length],
          u = dist(x),
          v = dist(y)
        if (u <= 0) next.push(x)
        if (u * v < 0) next.push(add(x, sub(y, x), u / (u - v)))
      })
      poly = next
    }
  return poly.map(x => [x, back, H[i] - dot(f, sub(x, P))]).filter(x => x[2] > 0)
}
