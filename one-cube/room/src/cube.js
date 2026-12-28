// The cube itself: 54 stickers, turns, preview and undo. No drawing in here, so it can be tested alone.
export const FACES = ['Right', 'Top', 'Front', 'Left', 'Bottom', 'Back'],
  KEYS = 'RUFLDB'
export const COLORS = ['#e92722', '#fffef9', '#00b56a', '#ff7011', '#ffdb16', '#176aed']
export const COLOR_NAMES = ['red', 'white', 'green', 'orange', 'yellow', 'blue']
export const AXIS = [
  [1, 0, 0],
  [0, 1, 0],
  [0, 0, 1],
  [-1, 0, 0],
  [0, -1, 0],
  [0, 0, -1]
]
export const RIGHT = [AXIS[5], AXIS[0], AXIS[0], AXIS[2], AXIS[0], AXIS[3]]
export const UP = [AXIS[1], AXIS[5], AXIS[1], AXIS[1], AXIS[2], AXIS[1]]
const START = ['U', 'R', "F'", 'D', 'B', "R'"]
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const add = (...a) => a.reduce((s, b) => s.map((x, i) => x + b[i])),
  mul = (a, k) => a.map(x => x * k)
export function rot(p, n, a) {
  const [x, y, z] = p,
    [i, j, k] = n,
    c = Math.cos(a)
  return add(mul(p, c), mul([j * z - k * y, k * x - i * z, i * y - j * x], Math.sin(a)), mul(n, dot(p, n) * (1 - c)))
}
export const inverse = m => (m.length > 1 ? m[0] : m + "'")
export const angleOf = m => ((m.length > 1 ? 1 : -1) * Math.PI) / 2
export const axisOf = m => AXIS[KEYS.indexOf(m[0])]

export class Cube {
  constructor() {
    this.restart()
  }
  solve() {
    this.stickers = []
    this.turns = []
    this.preview = ''
    AXIS.forEach((n, f) => {
      for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) this.stickers.push({ n, p: add(n, mul(RIGHT[f], x), mul(UP[f], y)), f })
    })
  }
  restart() {
    this.solve()
    for (const m of START) this.apply(m, 'start')
  }
  scramble(rnd = Math.random) {
    this.solve()
    let last = -1
    for (let i = 0; i < 12; i++) {
      let k
      do k = Math.floor(rnd() * 6)
      while (k === last)
      last = k
      this.apply(KEYS[k] + (rnd() < 0.5 ? "'" : ''), 'start')
    }
  }
  turn(m) {
    const n = axisOf(m),
      r = v => rot(v, n, angleOf(m)).map(Math.round)
    for (const s of this.stickers)
      if (dot(s.p, n) === 1) {
        s.p = r(s.p)
        s.n = r(s.n)
      }
  }
  apply(m, user) {
    this.turn(m)
    this.turns.push({ m, user })
  }
  // One turn at a time can be previewed. Trying another replaces it; keeping it makes room for the next.
  tryMove(m) {
    if (this.preview === m) return false
    if (this.preview) this.discard()
    this.apply(m, 'preview')
    this.preview = m
    return true
  }
  keep() {
    const m = this.preview
    this.preview = ''
    if (m) this.turns.at(-1).user = 'kept'
    return m
  }
  discard() {
    if (!this.preview) return ''
    const m = this.preview
    this.turn(inverse(m))
    this.turns.pop()
    this.preview = ''
    return m
  }
  undo() {
    if (this.preview) return this.discard()
    const t = this.turns.pop()
    if (t) this.turn(inverse(t.m))
    return t ? t.m : ''
  }
  // A solved cube may be held any way round: each side only has to be one colour
  get solved() {
    return AXIS.every((_, f) => new Set(this.face(f)).size === 1)
  }
  // Colours of one side, reading order, as seen from outside
  face(f) {
    const c = []
    for (const s of this.stickers) if (dot(s.n, AXIS[f]) === 1) c[4 + dot(s.p, RIGHT[f]) - 3 * dot(s.p, UP[f])] = s.f
    return c
  }
  // The same 54 slots the modelled desk cube uses: side by side, reading order
  slots() {
    return AXIS.flatMap((_, f) => this.face(f))
  }
  proposal() {
    const previous = this.turns.slice(0, -1).map(t => t.m),
      data = { version: 1, position: previous, move: this.preview },
      json = JSON.stringify(data, null, 2)
    const repo = 'https://github.com/peterish8/peterish8/',
      title = `Cube: ${this.preview} after ${previous.length} turn${previous.length === 1 ? '' : 's'}`
    return {
      title,
      json,
      issue:
        repo + 'issues/new?' + new URLSearchParams({ title, body: 'Proposed move from the One Cube demo.\n\n```json\n' + json + '\n```' }),
      pr: repo + 'new/main?' + new URLSearchParams({ filename: `moves/proposal-${Date.now()}.json`, value: json })
    }
  }
}
