// Keyboard, mouse and touch for walking. Everything that is held can be let go of at once.
const MOVE = { KeyW: [0, 1], KeyS: [0, -1], KeyA: [-1, 0], KeyD: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] },
  TURN = { ArrowLeft: 1, ArrowRight: -1 }
const REACH = 56

export class Input {
  constructor() {
    this.keys = new Set()
    this.touches = new Map()
    this.stick = null
    this.jumpHeld = false
  }
  releaseAll() {
    this.keys.clear()
    this.touches.clear()
    this.stick = null
    this.jumpHeld = false
  }
  key(code, down) {
    if (!(code in MOVE) && !(code in TURN) && !/^Shift|^Space$/.test(code)) return false
    down ? this.keys.add(code) : this.keys.delete(code)
    return true
  }
  // A finger on the lower left steers; any other finger looks. Each is followed on its own.
  touchStart(id, x, y, w, h, t, any) {
    const steer = !this.stick && (any || (x < w * 0.45 && y > h * 0.3))
    const p = { x, y, x0: x, y0: y, t, steer, moved: false }
    this.touches.set(id, p)
    if (steer) this.stick = { id, x0: x, y0: y, x: 0, z: 0 }
    return p
  }
  touchMove(id, x, y) {
    const p = this.touches.get(id)
    if (!p) return null
    const dx = x - p.x,
      dy = y - p.y
    p.x = x
    p.y = y
    if (Math.hypot(x - p.x0, y - p.y0) > 9) p.moved = true
    if (p.steer) {
      if (!p.moved) return null
      const sx = (x - p.x0) / REACH,
        sy = (y - p.y0) / REACH,
        l = Math.hypot(sx, sy),
        k = l > 1 ? 1 / l : 1
      Object.assign(this.stick, { x: sx * k, z: -sy * k })
      return null
    }
    return p.moved ? { dx, dy } : null
  }
  // Returns true when it was a tap
  touchEnd(id, t, cancelled) {
    const p = this.touches.get(id)
    if (!p) return false
    this.touches.delete(id)
    if (this.stick?.id === id) this.stick = null
    return !cancelled && !p.moved && t - p.t < 350
  }
  state() {
    let x = 0,
      z = 0,
      turn = 0
    for (const k of this.keys) {
      if (MOVE[k]) {
        x += MOVE[k][0]
        z += MOVE[k][1]
      }
      if (TURN[k]) turn += TURN[k]
    }
    x = Math.max(-1, Math.min(1, x))
    z = Math.max(-1, Math.min(1, z))
    if (this.stick) {
      x += this.stick.x
      z += this.stick.z
    }
    const far = this.stick && Math.hypot(this.stick.x, this.stick.z) > 0.96
    return {
      x,
      z,
      turn,
      sprint: this.keys.has('ShiftLeft') || this.keys.has('ShiftRight') || !!far,
      jump: this.keys.has('Space') || this.jumpHeld
    }
  }
  // One of four ways, for the arcade stick. Held both ways at once, the newer turn wins
  way(was) {
    const { x, z, turn } = this.state(),
      h = Math.max(-1, Math.min(1, x - turn)),
      a = Math.abs(h),
      b = Math.abs(z)
    if (Math.max(a, b) < 0.35) return null
    const flat = a === b ? was === 'u' || was === 'd' : a > b
    return flat ? (h > 0 ? 'r' : 'l') : z > 0 ? 'u' : 'd'
  }
  get active() {
    const s = this.state()
    return !!(s.x || s.z || s.turn || s.jump)
  }
}
