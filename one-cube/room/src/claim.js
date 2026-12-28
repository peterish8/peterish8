// CLAIM, the game in the arcade cabinet. Fence off the dark to uncover the evening behind it.
// Pure rules, no drawing and no DOM, so they are tested on their own.
export const GW = 64,
  GH = 48,
  OPEN = 0,
  HELD = 1,
  TRAIL = 2,
  GOAL = 0.72
const DIRS = { l: [-1, 0], r: [1, 0], u: [0, -1], d: [0, 1] }

export class Claim {
  constructor(seed = 7) {
    this.seed = seed
    this.best = 0
    this.start()
  }
  rand() {
    return (this.seed = (this.seed * 16807) % 2147483647) / 2147483647
  }
  start() {
    this.level = 1
    this.lives = 3
    this.score = 0
    this.over = false
    this.board()
  }
  board() {
    this.g = new Uint8Array(GW * GH)
    for (let y = 0; y < GH; y++) for (let x = 0; x < GW; x++) if (!x || !y || x === GW - 1 || y === GH - 1) this.g[y * GW + x] = HELD
    this.total = (GW - 2) * (GH - 2)
    this.x = GW >> 1
    this.y = GH - 1
    this.dir = null
    this.trail = []
    this.flash = 0
    this.won = 0
    this.foes = Array.from({ length: Math.min(4, this.level) }, () => {
      const a = this.rand() * 6.283,
        s = 11 + 2 * this.level
      return { x: 12 + this.rand() * 40, y: 8 + this.rand() * 24, vx: Math.cos(a) * s, vy: Math.sin(a) * s }
    })
    this.acc = 0
  }
  at(x, y) {
    return x < 0 || y < 0 || x >= GW || y >= GH ? HELD : this.g[y * GW + x]
  }
  get claimed() {
    let n = 0
    for (let y = 1; y < GH - 1; y++) for (let x = 1; x < GW - 1; x++) n += this.g[y * GW + x] === HELD
    return n / this.total
  }
  // dir: 'l' 'r' 'u' 'd' or null. Returns what happened, for sounds
  update(dt, dir) {
    if (this.over) return null
    if (this.won > 0) {
      this.won -= dt
      if (this.won <= 0) {
        this.level++
        this.board()
      }
      return null
    }
    this.flash = Math.max(0, this.flash - dt)
    let ev = null
    this.acc += Math.min(dt, 0.1)
    while (this.acc >= 1 / 26) {
      this.acc -= 1 / 26
      ev = this.step(dir, 1 / 26) || ev
      if (this.over || this.won > 0) break
    }
    return ev
  }
  step(dir, dt) {
    let ev = null
    if (dir) {
      const [dx, dy] = DIRS[dir],
        x = this.x + dx,
        y = this.y + dy
      if (x >= 0 && y >= 0 && x < GW && y < GH) {
        const c = this.at(x, y),
          drawing = this.at(this.x, this.y) === TRAIL
        if (c === TRAIL) {
          if (this.trail.at(-2) !== y * GW + x) return this.hurt()
        } // straight back is ignored, crossing your own line hurts
        else {
          this.x = x
          this.y = y
          if (c === OPEN) {
            this.g[y * GW + x] = TRAIL
            this.trail.push(y * GW + x)
            if (!drawing) ev = 'out'
          } else if (this.trail.length) {
            ev = this.close()
          }
        }
      }
    }
    for (const f of this.foes) {
      const nx = f.x + f.vx * dt,
        ny = f.y + f.vy * dt
      if (this.at(Math.round(nx), Math.round(f.y)) === HELD) f.vx = -f.vx
      else f.x = nx
      if (this.at(Math.round(f.x), Math.round(ny)) === HELD) f.vy = -f.vy
      else f.y = ny
      if (this.rand() < 0.012) {
        const a = (this.rand() - 0.5) * 1.2,
          c = Math.cos(a),
          s = Math.sin(a),
          v = f.vx
        f.vx = c * v - s * f.vy
        f.vy = s * v + c * f.vy
      }
      if (this.at(Math.round(f.x), Math.round(f.y)) === TRAIL) return this.hurt()
    }
    return ev
  }
  hurt() {
    for (const i of this.trail) this.g[i] = OPEN
    this.trail = []
    this.lives--
    this.flash = 0.5
    this.dir = null
    // Back to the nearest fence
    let best = 1e9,
      bx = this.x,
      by = this.y
    for (let y = 0; y < GH; y++)
      for (let x = 0; x < GW; x++)
        if (this.g[y * GW + x] === HELD) {
          const d = Math.abs(x - this.x) + Math.abs(y - this.y)
          if (d < best) {
            best = d
            bx = x
            by = y
          }
        }
    this.x = bx
    this.y = by
    if (this.lives <= 0) {
      this.over = true
      this.best = Math.max(this.best, this.score)
      return 'over'
    }
    return 'hurt'
  }
  close() {
    for (const i of this.trail) this.g[i] = HELD
    let won = this.trail.length
    this.trail = []
    // Whatever no shade can reach is yours
    const seen = new Uint8Array(GW * GH),
      q = this.foes.map(f => Math.round(f.y) * GW + Math.round(f.x)).filter(i => this.g[i] === OPEN)
    for (const i of q) seen[i] = 1
    while (q.length) {
      const i = q.pop()
      for (const d of [1, -1, GW, -GW])
        if (!seen[i + d] && this.g[i + d] === OPEN) {
          seen[i + d] = 1
          q.push(i + d)
        }
    }
    for (let i = 0; i < seen.length; i++)
      if (this.g[i] === OPEN && !seen[i]) {
        this.g[i] = HELD
        won++
      }
    this.score += won * this.level
    this.best = Math.max(this.best, this.score)
    if (this.claimed >= GOAL) {
      this.won = 1.8
      this.score += 500 * this.level
      this.best = Math.max(this.best, this.score)
      return 'level'
    }
    return 'claim'
  }
  // Plays by itself while nobody is at the cabinet
  demo(dt) {
    if (this.over) this.start()
    this.t = (this.t || 0) - dt
    if (this.t <= 0 || !this.go) {
      const out = this.at(this.x, this.y) === TRAIL,
        opts = 'lrud'.split('').filter(k => {
          const [dx, dy] = DIRS[k],
            x = this.x + dx,
            y = this.y + dy
          return x >= 0 && y >= 0 && x < GW && y < GH && this.at(x, y) !== TRAIL
        })
      const turn = opts.filter(k => !this.go || (DIRS[k][0] === 0) !== (DIRS[this.go][0] === 0))
      this.go = (turn.length ? turn : opts)[Math.floor(this.rand() * (turn.length || opts.length))] || null
      this.t = out ? 0.16 + this.rand() * 0.35 : 0.12 + this.rand() * 0.5
    }
    return this.update(dt, this.go)
  }
}
