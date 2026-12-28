// First-person movement in the spirit of block games: an upright box that slides along
// whatever it touches. Pure maths, no DOM, so it is tested without a browser.
// Axes are three.js: x right, y up, z towards the front wall.
export const BODY = { half: 0.21, tall: 1.72, eye: 1.6 }
const WALK = 1.75,
  SPRINT = 2.9,
  AIR = 0.35,
  ACCEL = 14,
  STOP = 16,
  GRAVITY = 9.8,
  JUMP = 2.75,
  STEP = 1 / 120
const EPS = 1e-4

export class Walker {
  // room: {min:[x,y,z], max:[x,y,z]}; solids: list of the same shape
  constructor(room, solids, spawn) {
    Object.assign(this, { room, solids, spawn })
    this.reset()
  }
  reset() {
    this.p = [this.spawn.x, 0, this.spawn.z]
    this.v = [0, 0, 0]
    this.yaw = this.spawn.yaw
    this.pitch = this.spawn.pitch || 0
    this.grounded = true
    this.stride = 0
    this.dip = 0
  }
  halt() {
    this.v[0] = this.v[2] = 0
  }
  look(dx, dy) {
    this.yaw = wrap(this.yaw - dx)
    this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch - dy))
  }
  hits(p) {
    const h = BODY.half - EPS // sweep leaves the same margin
    return this.solids.find(
      s =>
        p[0] + h > s.min[0] &&
        p[0] - h < s.max[0] &&
        p[2] + h > s.min[2] &&
        p[2] - h < s.max[2] &&
        p[1] + BODY.tall > s.min[1] &&
        p[1] < s.max[1]
    )
  }
  // input: {x: strafe -1..1, z: forward -1..1, sprint, jump}
  update(dt, input) {
    // Long frames (a background tab, a hitch) are capped, never replayed as a leap
    dt = Math.max(0, Math.min(dt, 0.1))
    const n = Math.ceil(dt / STEP)
    for (let i = 0; i < n; i++) this.tick(dt / n, input)
  }
  tick(dt, { x = 0, z = 0, sprint = false, jump = false }) {
    // A stick can ask for less than full speed; two keys together never ask for more
    const len = Math.hypot(x, z),
      k = len > 1 ? 1 / len : 1
    x *= k
    z *= k
    const speed = sprint && z > 0 ? SPRINT : WALK,
      s = Math.sin(this.yaw),
      c = Math.cos(this.yaw)
    const wx = (x * c - z * s) * speed,
      wz = (-x * s - z * c) * speed
    const rate = (len > 0 ? ACCEL : STOP) * (this.grounded ? 1 : AIR) * dt,
      f = 1 - Math.exp(-rate)
    this.v[0] += (wx - this.v[0]) * f
    this.v[2] += (wz - this.v[2]) * f
    if (!len && Math.hypot(this.v[0], this.v[2]) < 0.02) this.v[0] = this.v[2] = 0
    if (jump && this.grounded) {
      this.v[1] = JUMP
      this.grounded = false
    }
    this.v[1] -= GRAVITY * dt
    const bx = this.p[0],
      bz = this.p[2]
    for (const a of [1, 0, 2]) this.sweep(a, this.v[a] * dt)
    if (this.grounded) this.stride += Math.hypot(this.p[0] - bx, this.p[2] - bz)
    this.dip += (0 - this.dip) * (1 - Math.exp(-9 * dt))
  }
  // One axis at a time: hitting a wall keeps the motion along it
  sweep(a, d) {
    if (!d) {
      if (a === 1) this.grounded = false
      return
    }
    const q = this.p.slice()
    q[a] += d
    const lo = a === 1 ? 0 : BODY.half,
      hi = a === 1 ? BODY.tall : BODY.half
    let stop = false
    if (q[a] - lo < this.room.min[a]) {
      q[a] = this.room.min[a] + lo
      stop = true
    }
    if (q[a] + hi > this.room.max[a]) {
      q[a] = this.room.max[a] - hi
      stop = true
    }
    for (const s of this.solids) {
      let over = true
      for (let i = 0; i < 3 && over; i++) {
        const l = i === 1 ? 0 : BODY.half,
          h = i === 1 ? BODY.tall : BODY.half
        if (q[i] + h <= s.min[i] + EPS || q[i] - l >= s.max[i] - EPS) over = false
      }
      if (!over) continue
      q[a] = d > 0 ? s.min[a] - hi : s.max[a] + lo
      stop = true
    }
    if (a === 1) {
      const landed = stop && d < 0
      if (landed && !this.grounded && this.v[1] < -1) this.dip = Math.min(0.09, -this.v[1] * 0.022)
      this.grounded = landed
    }
    if (stop) this.v[a] = 0
    this.p = q
  }
  get speed() {
    return Math.hypot(this.v[0], this.v[2])
  }
  // Camera height, with a small stride unless motion is reduced
  eye(calm) {
    const k = calm ? 0 : Math.min(1, this.speed / WALK) * (this.grounded ? 1 : 0),
      t = (this.stride * Math.PI) / 0.72
    return {
      x: this.p[0] + Math.cos(this.yaw) * Math.sin(t) * 0.009 * k,
      y: this.p[1] + BODY.eye - Math.abs(Math.sin(t)) * 0.018 * k - (calm ? 0 : this.dip),
      z: this.p[2] - Math.sin(this.yaw) * Math.sin(t) * 0.009 * k
    }
  }
}
export const wrap = a => Math.atan2(Math.sin(a), Math.cos(a))

// Distance along a ray to a box, or Infinity
export function rayBox(o, d, min, max) {
  let t0 = 0,
    t1 = Infinity
  for (let i = 0; i < 3; i++) {
    if (Math.abs(d[i]) < 1e-9) {
      if (o[i] < min[i] || o[i] > max[i]) return Infinity
      continue
    }
    let a = (min[i] - o[i]) / d[i],
      b = (max[i] - o[i]) / d[i]
    if (a > b) [a, b] = [b, a]
    t0 = Math.max(t0, a)
    t1 = Math.min(t1, b)
    if (t0 > t1) return Infinity
  }
  return t0
}
// The nearest thing you could reach out and touch. Furniture in the way blocks it.
export function pick(o, d, things, solids, reach = Infinity) {
  let best = null,
    dist = Infinity
  // A small part on a bigger thing (the ring on the camera) wins when you point right at it
  const inside = (a, b) => a.min.every((x, i) => x >= b.min[i] - 0.01 && a.max[i] <= b.max[i] + 0.01)
  for (const t of things) {
    const k = rayBox(o, d, t.min, t.max)
    if (k < Infinity && ((k < dist && !(best && inside(best, t))) || (best && k < dist + 1 && best !== t && inside(t, best)))) {
      dist = k
      best = t
    }
  }
  if (!best || dist > reach) return null
  for (const s of solids) if (!best.ignore?.includes(s.name) && rayBox(o, d, s.min, s.max) < dist - 0.01) return null
  return { thing: best, dist }
}
