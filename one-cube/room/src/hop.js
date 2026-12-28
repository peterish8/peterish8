// The game on the blocked page: a small cube runs along the edge of a desk. Rules only, no drawing and no page.
// One unit is the side of the cube. The same seed and the same keys always give the same run.
export const DT = 1 / 120,
  WIDTH = 12.6,
  AT = 2.2,
  SIDE = 9,
  FACES = 6
const G = 56,
  UP = 16.6,
  SHORT = 2.3,
  DROP = 3.2,
  BUFFER = 0.11,
  SLOW = 0.95
const V0 = 7,
  V1 = 11,
  RAMP = 55,
  INSET = 0.14
export const TUCKED = 0.52,
  AIR = (2 * UP) / G,
  PEAK = (UP * UP) / 2 / G

// What can stand on the desk: width, and the height it fills from lo to hi. Things that hang must be ducked
export const KINDS = {
  eraser: { w: 0.95, lo: 0, hi: 0.45 },
  book: { w: 1.7, lo: 0, hi: 0.5 },
  books: { w: 1.55, lo: 0, hi: 0.95 },
  mug: { w: 0.9, lo: 0, hi: 1 },
  pencils: { w: 0.8, lo: 0, hi: 1.7 },
  lamp: { w: 1.5, lo: 0.68, hi: 9 },
  plane: { w: 1.25, lo: 0.7, hi: 1.15 }
}
// [from how far into the ramp, how often, the things and where each starts]
const SETS = [
  [0, 3, [['eraser', 0]]],
  [0, 3, [['book', 0]]],
  [0, 3, [['mug', 0]]],
  [0.12, 3, [['books', 0]]],
  [0.18, 3, [['lamp', 0]]],
  [0.25, 3, [['pencils', 0]]],
  [0.3, 2, [['plane', 0]]],
  [
    0.5,
    2,
    [
      ['mug', 0],
      ['eraser', 1.05]
    ]
  ],
  [
    0.6,
    2,
    [
      ['book', 0],
      ['mug', 0.4, 0.5]
    ]
  ]
]
const mix = (a, b, k) => a + (b - a) * k

export class Hop {
  constructor(seed = 1) {
    this.best = 0
    this.start(seed)
  }
  start(seed) {
    this.s = ((seed >>> 0) % 2147483646) + 1
    Object.assign(this, {
      t: 0,
      dist: 0,
      y: 0,
      vy: 0,
      air: false,
      top: 1,
      tuck: false,
      quarter: 0,
      want: 0,
      was: false,
      things: [],
      bits: [],
      taken: 0,
      got: 0,
      faces: 0,
      solves: 0,
      slow: 0,
      over: false,
      hit: '',
      next: 0
    })
    this.next = 15 // the first thing comes in from beyond the right edge
    this.fill()
    return this
  }
  rnd() {
    return (this.s = (this.s * 48271) % 2147483647) / 2147483647
  }
  get ramp() {
    return 1 - Math.exp(-this.t / RAMP)
  }
  get speed() {
    return mix(V0, V1, this.ramp)
  }
  get score() {
    return Math.floor(this.dist) + this.taken * 10 + (this.solves * FACES + this.faces) * 100 + this.solves * 500
  }
  // How far round the cube has tumbled, in quarter turns: flat on take-off, flat again on landing
  get turned() {
    return this.quarter + (!this.air ? 0 : this.vy > 0 ? 0.5 * (1 - this.vy / UP) : 1 - 0.5 * Math.max(0, this.y / this.top))
  }
  get height() {
    return this.tuck ? TUCKED : 1
  }

  // Put things and stickers down a little ahead of the right edge
  fill() {
    while (this.next < this.dist + WIDTH + 5) {
      const k = this.ramp,
        v = this.speed,
        can = SETS.filter(s => s[0] <= k)
      let r = this.rnd() * can.reduce((a, s) => a + s[1], 0)
      const set = can.find(s => (r -= s[1]) < 0) || can[0],
        x = this.next,
        made = set[2].map(([kind, dx, on = 0]) => ({
          kind,
          x: x + dx,
          w: KINDS[kind].w,
          lo: KINDS[kind].lo + on,
          hi: KINDS[kind].hi + on,
          look: Math.floor(this.rnd() * 97)
        }))
      this.things.push(...made)
      const end = Math.max(...made.map(t => t.x + t.w)),
        mid = (x + end) / 2,
        hangs = made[0].lo > 0
      // Room to land and see the next thing, less of it as the run speeds up
      const gap = v * (AIR + mix(0.62, 0.3, k)) + this.rnd() * v * mix(0.7, 0.45, k),
        c = this.rnd()
      if (!hangs && c < 0.62)
        for (const d of [-0.11, 0, 0.11]) this.bits.push({ x: mid + d * v, y: PEAK - 0.5 * G * d * d + 0.5, on: true })
      else if (hangs && c < 0.5) for (const d of [-0.35, 0.35]) this.bits.push({ x: mid + d, y: 0.24, on: true })
      if (this.rnd() < 0.5) for (const d of [-0.5, 0.5]) this.bits.push({ x: end + gap / 2 + d, y: 0.5, on: true })
      this.next = end + gap
    }
  }
  // One tick. keys = { hop, tuck }, true while held. Returns what happened
  step(keys) {
    const out = []
    if (this.over) return out
    const h = this.slow > 0 ? DT * 0.45 : DT
    if (this.slow > 0) this.slow -= DT
    if (keys.hop && !this.was) this.want = BUFFER
    else if (this.want > 0) this.want -= DT
    this.was = !!keys.hop
    if (!this.air && this.want > 0) {
      this.air = true
      this.vy = UP
      this.want = 0
      out.push('hop')
    }
    this.tuck = !!keys.tuck && !this.air
    if (this.air) {
      this.vy -= G * h * (keys.tuck ? DROP : this.vy > 0 && !keys.hop ? SHORT : 1)
      this.y += this.vy * h
      if (this.vy > 0) this.top = Math.max(0.01, this.y)
      if (this.y <= 0) {
        this.y = 0
        this.vy = 0
        this.air = false
        this.quarter++
        out.push('land')
      }
    }
    this.t += h
    this.dist += this.speed * h
    this.fill()
    const a = this.dist + INSET,
      b = this.dist + 1 - INSET,
      lo = this.y + 0.04,
      hi = this.y + this.height - 0.1
    for (const t of this.things)
      if (t.x + 0.07 < b && t.x + t.w - 0.07 > a && t.lo + 0.03 < hi && t.hi - 0.07 > lo) {
        this.over = true
        this.hit = t.kind
        this.best = Math.max(this.best, this.score)
        out.push('bonk')
        return out
      }
    for (const c of this.bits)
      if (c.on && Math.abs(c.x - this.dist - 0.5) < 0.78 && c.y > this.y - 0.25 && c.y < this.y + this.height + 0.25) {
        c.on = false
        this.taken++
        this.got++
        out.push('sticker')
        if (this.got === SIDE) {
          this.got = 0
          this.faces++
          this.slow = SLOW
          out.push('face')
          if (this.faces === FACES) {
            this.faces = 0
            this.solves++
            out.push('solved')
          }
        }
      }
    while (this.things[0]?.x + this.things[0]?.w < this.dist - AT - 1) this.things.shift()
    while (this.bits[0]?.x < this.dist - AT - 1) this.bits.shift()
    return out
  }
}
