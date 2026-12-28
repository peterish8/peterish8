// The browser on the desk computer. It knows one site, and shows it as pictures; it never asks the network for anything.
// Drawing and rules only: what the visitor types stays text, and the page around it decides about keys and focus.
import { Hop, DT, WIDTH, AT, KINDS, SIDE, FACES } from './hop.js'
export const HOME = 'https://www.prathick.pro/',
  SITE = 'prathick.pro'
export const SECTIONS = ['Home', 'Work', 'Journey', 'Off screen', 'Say hello']
const FONT = 'ibm-plex-sans, "IBM Plex Sans", Arial, sans-serif'

// ---------- The address ----------
// The whole text has to be the one site: an optional http(s)://, an optional www., the name, then nothing or a path.
// It is a list of one, not a list of bad ones, so look-alikes, other schemes, ports and user@ parts all fail
const ONLY = /^(?:https?:\/\/)?(?:www\.)?prathick\.pro(?:[/?#][\x21-\x5b\x5d-\x7e]*)?$/i
export function allowed(text) {
  const t = String(text)
  if (t.length > 300) return false
  const bare = t.replace(/[ \t\r\n\u00a0]+/g, '')
  return /^[\x21-\x7e]+$/.test(bare) && ONLY.test(bare)
}
// Typed text, fit to be drawn: one short line with nothing invisible or direction-changing in it
export function tidy(text, max = 40) {
  const c = [
    ...String(text)
      .slice(0, 400)
      .replace(/\s+/g, ' ')
      .replace(/[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{M}]/gu, '')
      .trim()
  ]
  return c.length > max ? c.slice(0, max - 1).join('') + '…' : c.join('')
}

// ---------- The screen, in its own units: 512 across, 386 down. Glass covers the outer edge, so nothing sits there ----------
export const W = 512,
  H = 386,
  SAFE = { x: 15, y: 13, w: 482, h: 360 }
const BAR = 33,
  PAGE = { x: SAFE.x, y: SAFE.y + BAR, w: SAFE.w, h: H - SAFE.y - BAR - 11 }
const INK = '#2a211a',
  SOFT = '#7a6a57',
  CREAM = '#f6ecd7',
  EDGE = '#d9c6a4',
  TEAL = '#2f5d7c',
  RUST = '#d4582a',
  GOLD = '#e8a63c'
export const STICKERS = ['#00a75f', '#e92722', '#ffdb16', '#ff7011', '#2f7df6', '#fffef9']
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)),
  ease = t => t * t * (3 - 2 * t)
const font = (c, size, w = 500) => {
  c.font = `${w} ${size}px ${FONT}`
}
const box = (c, x, y, w, h, r, fill) => {
  c.beginPath()
  c.roundRect(x, y, w, h, r)
  if (fill) {
    c.fillStyle = fill
    c.fill()
  }
}
const poly = (c, p, fill) => {
  c.beginPath()
  for (let i = 0; i < p.length; i += 2) c.lineTo(p[i], p[i + 1])
  c.closePath()
  c.fillStyle = fill
  c.fill()
}
const words = (c, t, x, y, size, color, w = 500, align = 'left') => {
  font(c, size, w)
  c.fillStyle = color
  c.textAlign = align
  c.textBaseline = 'middle'
  c.fillText(t, x, y)
}
function cubeIcon(c, x, y, s, tone = ['#ffb454', '#e0632b', '#5a4f47']) {
  const a = s * 0.5,
    b = s * 0.27
  poly(c, [x, y - 2 * b, x + a, y - b, x, y, x - a, y - b], tone[0])
  poly(c, [x - a, y - b + 1.5, x - 1, y + 1.2, x - 1, y + 2 * b + 0.8, x - a, y + b], tone[1])
  poly(c, [x + 1, y + 1.2, x + a, y - b + 1.5, x + a, y + b, x + 1, y + 2 * b + 0.8], tone[2])
}
function globe(c, x, y, r, color, w = 1.7) {
  c.strokeStyle = color
  c.lineWidth = w
  c.beginPath()
  c.arc(x, y, r, 0, 7)
  c.moveTo(x + r * 0.45, y)
  c.ellipse(x, y, r * 0.45, r, 0, 0, 7)
  c.moveTo(x - r, y)
  c.lineTo(x + r, y)
  c.stroke()
}

// The two programs, always at the top left of the tube
const PROG = { cube: [SAFE.x + 2, SAFE.y + 1, 0], web: [0, SAFE.y + 1, 0] }
export function menu(c, prog, right = '') {
  const wide = prog === 'cube',
    y = SAFE.y + 1,
    h = 27
  let x = SAFE.x + 2
  for (const k of ['cube', 'web']) {
    const on = k === prog,
      w = wide ? (k === 'cube' ? 70 : 94) : 32
    box(c, x, y, w, h, 7, on ? (wide ? '#f6ecd7' : '#fffaf0') : wide ? '#ffffff24' : '#e2d2b4')
    PROG[k] = [x, y, w]
    const g = on ? INK : wide ? '#f3f6ff' : SOFT
    k === 'cube' ? cubeIcon(c, x + 16, y + 13, 17) : globe(c, x + 16, y + 13.5, 7.5, on ? TEAL : g)
    if (wide) words(c, k === 'cube' ? 'Cube' : 'Browser', x + 29, y + 14.5, 15, g, 550)
    x += w + 5
  }
  if (right) words(c, right, SAFE.x + SAFE.w - 6, y + 14.5, 15, '#dbe5ff', 500, 'right')
}
// Which program button is under a point; fingers are wider than the picture of a button
export const inMenu = (x, y) =>
  y > SAFE.y + 36 ? null : ['cube', 'web'].find(k => x > PROG[k][0] - 3 && x < PROG[k][0] + PROG[k][2] + 3) || null

// ---------- The program ----------
const S = PAGE.w / 1060,
  HEAD = 40,
  BODY = 720,
  VIEW = PAGE.h / S - HEAD,
  LAST = BODY * SECTIONS.length - VIEW
export function makeWeb({ canvas, scale = 2, seed = 1 }) {
  let on = () => {}
  const make = (w, h) => {
    const v = canvas(Math.round(w * scale), Math.round(h * scale)),
      c = v.getContext('2d')
    c.scale(scale, scale)
    return [v, c]
  }
  const game = new Hop(seed),
    keys = { hop: false, tuck: false },
    bits = [],
    play = PAGE,
    U = play.w / WIDTH,
    GROUND = play.y + play.h - 46
  let art = null,
    acc = 0,
    since = 0,
    squash = 0,
    shake = 0,
    flip = 0,
    rest = 0,
    pop = [],
    tucked = 0,
    crumbs = null,
    runs = 0
  const px = x => play.x + (x - game.dist + AT) * U,
    py = y => GROUND - y * U
  const b = {
    page: 'new',
    mode: 'ready',
    touch: false,
    typed: '',
    bad: '',
    focus: false,
    calm: false,
    over: null,
    pics: [],
    failed: false,
    at: 0,
    goal: 0,
    load: 0,
    dirty: true,
    game,
    keys,
    // Returns 'open', 'blocked' or 'empty'
    go(text) {
      if (!tidy(text)) return 'empty'
      if (allowed(text)) {
        b.visit()
        return 'open'
      }
      b.bad = tidy(text, 34)
      b.page = 'blocked'
      b.typed = b.bad
      ready()
      on('blocked')
      return 'blocked'
    },
    visit() {
      b.page = 'site'
      b.typed = 'www.' + SITE
      b.at = b.goal = 0
      b.load = 0
      b.dirty = true
      let_go()
      on('open')
    },
    home() {
      b.page = 'new'
      b.typed = ''
      b.dirty = true
      let_go()
      on('new')
    },
    get section() {
      return clamp(Math.round(b.goal / BODY), 0, SECTIONS.length - 1)
    },
    show(i) {
      move(clamp(i, 0, SECTIONS.length - 1) * BODY)
    },
    by(d) {
      move(b.goal + d)
    },
    slide(d) {
      move(b.at + d)
      b.at = b.goal
    },
    listen(f) {
      on = f
    },
    get playing() {
      return b.page === 'blocked' && b.mode === 'run'
    },
    hop(down) {
      if (b.page !== 'blocked') return
      if (down && b.mode !== 'run') {
        if (b.mode === 'over' && rest < 0.4) return
        begin()
        return
      }
      keys.hop = down
    },
    tuck(down) {
      keys.tuck = down && b.playing
    },
    again() {
      if (b.page === 'blocked' && (b.mode !== 'over' || rest >= 0.4)) begin()
    },
    // Out of the game but still on the page. False when there was nothing to leave
    leave() {
      if (b.page !== 'blocked' || b.mode === 'ready') return false
      ready()
      return true
    },
    pause() {
      let_go()
      if (b.mode === 'run') {
        b.mode = 'pause'
        b.dirty = true
        on('pause')
      }
    },
    hit,
    paint,
    update
  }
  const let_go = () => {
    keys.hop = keys.tuck = false
  }
  function move(y) {
    b.goal = clamp(y, 0, LAST)
    if (b.calm) b.at = b.goal
    b.dirty = true
    on('scroll')
  }
  function ready() {
    let_go()
    b.mode = 'ready'
    since = 0
    bits.length = 0
    pop = []
    crumbs = null
    squash = shake = flip = 0
    const best = game.best
    game.start(seed)
    game.best = best
    b.dirty = true
  }
  function begin() {
    if (b.mode === 'pause') {
      b.mode = 'run'
      b.dirty = true
      on('run')
      return
    }
    if (b.mode === 'over' || runs) game.start(seed + ++runs * 7919)
    else runs = 1
    b.mode = 'run'
    acc = 0
    bits.length = 0
    pop = []
    crumbs = null
    flip = 0
    keys.hop = true
    b.dirty = true
    on('run')
  }

  // Moves whatever is moving. True when the tube has to be drawn again
  function update(dt) {
    since += dt
    rest += dt
    let busy = b.dirty
    if (b.focus && !b.calm && Math.floor(since * 1.9) !== Math.floor((since - dt) * 1.9)) busy = true
    if (b.page === 'site') {
      if (b.load < 1 && (b.pics[0] || b.failed)) {
        b.load = Math.min(1, b.calm ? 1 : b.load + dt / 0.75)
        busy = true
        if (b.load === 1) on('loaded')
      }
      if (Math.abs(b.goal - b.at) > 0.4) {
        b.at += (b.goal - b.at) * (1 - Math.exp(-9 * dt))
        busy = true
      } else if (b.at !== b.goal) {
        b.at = b.goal
        busy = true
      }
    }
    if (b.page === 'blocked') {
      if (b.mode === 'run') {
        acc = Math.min(acc + dt, 0.1)
        while (acc >= DT && b.mode === 'run') {
          acc -= DT
          for (const e of game.step(keys)) happen(e)
        }
        busy = true
      } else if (b.mode !== 'pause' && !b.calm) busy = true
      const h = game.slow > 0 ? dt * 0.45 : dt
      squash *= Math.exp(-11 * h)
      shake = Math.max(0, shake - dt * 4)
      tucked += ((game.tuck ? 1 : 0) - tucked) * (1 - Math.exp(-30 * dt))
      if (flip > 0) flip = Math.max(0, flip - dt / 0.95)
      for (const p of bits) {
        p.t += h
        p.x += p.vx * h
        p.y += p.vy * h
        p.vy -= 30 * h
      }
      while (bits[0]?.t > 0.7) bits.shift()
      for (const p of pop) p.t += dt
      pop = pop.filter(p => p.t < (p.big ? 1.5 : 1))
      if (crumbs)
        for (const p of crumbs) {
          p.vy -= 40 * dt
          p.x += p.vx * dt
          p.y += p.vy * dt
          p.a += p.s * dt
          if (p.y < 0.14) {
            p.y = 0.14
            p.vy *= -0.35
            p.vx *= 0.6
            p.s *= 0.5
          }
        }
    }
    return busy
  }
  const puff = (n, x, y, color, up = 3) => {
    for (let i = 0; i < n; i++)
      bits.push({ x, y, vx: (Math.random() - 0.5) * 7 + 3, vy: Math.random() * up + 1, t: 0, r: 1.5 + Math.random() * 2.5, color })
  }
  function happen(e) {
    const x = game.dist + 0.5,
      c = STICKERS[game.faces]
    if (e === 'hop') {
      squash = -0.22
      if (!b.calm) puff(3, x - 0.5, 0.1, '#fff3dc', 2)
    }
    if (e === 'land') {
      squash = 0.26
      if (!b.calm) puff(4, x, 0.08, '#fff3dc', 2)
    }
    if (e === 'sticker') {
      pop = pop.filter(p => p.big)
      pop.push({ y: game.y + 1.5, t: 0, say: '+10' })
      if (!b.calm) puff(4, x, game.y + 0.5, c, 5)
    }
    if (e === 'face') {
      pop = [{ y: 3, t: 0, say: 'Face done +100', big: true }]
      flip = 1
      if (!b.calm) puff(16, x, game.y + 0.5, STICKERS[(game.faces + 5) % 6], 9)
    }
    if (e === 'solved') pop = [{ y: 3, t: 0, say: 'Solved! +500', big: true }]
    if (e === 'bonk') {
      b.mode = 'over'
      rest = 0
      shake = b.calm ? 0 : 1
      let_go()
      crumbs = b.calm
        ? null
        : Array.from({ length: Math.max(3, game.got) }, (_, i) => ({
            x: x + 0.2 * ((i % 3) - 1),
            y: game.y + 0.3 + 0.25 * Math.floor(i / 3),
            vx: (Math.random() - 0.7) * 9,
            vy: 6 + Math.random() * 8,
            a: 0,
            s: (Math.random() - 0.5) * 20,
            color: STICKERS[game.faces]
          }))
      on('over')
    }
    on(e)
  }

  // ---------- Drawing ----------
  function paint(c) {
    b.dirty = false
    c.save()
    c.clearRect(0, 0, W, H)
    c.textBaseline = 'middle'
    c.lineCap = c.lineJoin = 'round'
    c.fillStyle = '#e9dabd'
    c.fillRect(0, 0, W, H)
    c.save()
    c.beginPath()
    c.rect(PAGE.x - 15, PAGE.y, W, H)
    c.clip()
    ;({ new: fresh, site, blocked })[b.page](c)
    c.restore()
    c.fillStyle = '#b79f76'
    c.fillRect(0, PAGE.y - 1, W, 1)
    menu(c, 'web')
    address(c)
    c.restore()
  }
  const PILL = { x: SAFE.x + 80, y: SAFE.y + 1, w: SAFE.w - 116, h: 27 },
    PLUS = { x: SAFE.x + SAFE.w - 31, y: SAFE.y + 1, w: 29, h: 27 }
  function address(c) {
    const p = PILL,
      wrong = b.page === 'blocked' && !b.focus
    box(c, p.x, p.y, p.w, p.h, 13.5, '#fffaf0')
    c.lineWidth = b.focus ? 2 : 1.2
    c.strokeStyle = b.focus ? TEAL : b.over === 'address' ? SOFT : EDGE
    c.stroke()
    const ok = b.page === 'site'
    if (wrong) {
      c.strokeStyle = RUST
      c.lineWidth = 2.4
      c.beginPath()
      c.arc(p.x + 16, p.y + 13.5, 6, 0, 7)
      c.moveTo(p.x + 11.8, p.y + 9.3)
      c.lineTo(p.x + 20.2, p.y + 17.7)
      c.stroke()
    } else if (ok) cubeIcon(c, p.x + 16, p.y + 13, 14)
    else globe(c, p.x + 16, p.y + 13.5, 6, SOFT, 1.5)
    font(c, 16.5, 480)
    const room = p.w - 46
    let t = b.typed,
      cut = false
    while (t && c.measureText((cut ? '…' : '') + t).width > room) {
      t = b.focus ? [...t].slice(1).join('') : [...t].slice(0, -1).join('')
      cut = true
    }
    const line = cut ? (b.focus ? '…' + t : t + '…') : t
    if (line) words(c, line, p.x + 30, p.y + 14.8, 16.5, wrong ? '#a33d17' : INK, 480)
    else if (!b.focus) words(c, 'Type an address', p.x + 30, p.y + 14.8, 16.5, '#978772', 420)
    if (b.focus && (b.calm || Math.floor(since * 1.9) % 2 === 0)) {
      font(c, 16.5, 480)
      c.fillStyle = TEAL
      c.fillRect(p.x + 31 + c.measureText(line).width, p.y + 6, 2, 16)
    }
    const q = PLUS
    box(c, q.x, q.y, q.w, q.h, 7, b.over === 'home' ? '#fffaf0' : '#e2d2b4')
    c.strokeStyle = INK
    c.lineWidth = 2
    c.beginPath()
    c.moveTo(q.x + 14.5, q.y + 8)
    c.lineTo(q.x + 14.5, q.y + 19)
    c.moveTo(q.x + 9, q.y + 13.5)
    c.lineTo(q.x + 20, q.y + 13.5)
    c.stroke()
    if (b.page === 'site' && b.load < 1) {
      c.fillStyle = TEAL
      c.fillRect(PAGE.x - 15, PAGE.y - 3, W * ease(b.load), 3)
    }
  }

  const TILE = { x: W / 2 - 92, y: PAGE.y + 74, w: 184, h: 164 }
  function fresh(c) {
    const g = c.createLinearGradient(0, PAGE.y, 0, H)
    g.addColorStop(0, '#2b8a8b')
    g.addColorStop(1, '#14595f')
    c.fillStyle = g
    c.fillRect(0, PAGE.y, W, H)
    // Wallpaper: the room's cube, very quietly
    for (let r = 0; r < 6; r++)
      for (let k = 0; k < 10; k++) cubeIcon(c, k * 58 + (r % 2 ? 29 : 0), PAGE.y + 26 + r * 60, 26, ['#ffffff12', '#0000000d', '#ffffff08'])
    words(c, 'New tab', W / 2, PAGE.y + 40, 27, '#fff6e2', 550, 'center')
    const t = TILE,
      up = b.over === 'tile'
    c.fillStyle = '#0a2e3255'
    box(c, t.x + 3, t.y + 6, t.w, t.h, 14)
    c.fill()
    box(c, t.x, t.y - (up ? 2 : 0), t.w, t.h, 14, up ? '#fffdf6' : CREAM)
    const y = t.y - (up ? 2 : 0),
      im = b.pics[0]
    c.save()
    box(c, t.x + 9, y + 9, t.w - 18, 110, 8)
    c.clip()
    if (im) {
      c.imageSmoothingQuality = 'high'
      c.drawImage(im, 0, 40, 1060, 702, t.x + 9, y + 9, t.w - 18, 110)
    } else {
      c.fillStyle = '#58b5ea'
      c.fill()
      cubeIcon(c, W / 2, y + 64, 44)
    }
    c.restore()
    words(c, SITE, W / 2, y + 142, 21, INK, 600, 'center')
    words(c, 'The one site this computer opens.', W / 2, PAGE.y + 264, 16, '#d6ece4', 450, 'center')
  }

  function site(c) {
    const im = b.pics
    c.fillStyle = CREAM
    c.fillRect(0, PAGE.y, W, H)
    c.imageSmoothingQuality = 'high'
    if (!im[0]) {
      words(
        c,
        b.failed ? 'The picture didn’t load. The real site still opens.' : 'Opening prathick.pro',
        W / 2,
        PAGE.y + 150,
        18,
        SOFT,
        500,
        'center'
      )
      return
    }
    c.save()
    c.translate(PAGE.x, PAGE.y)
    c.scale(S, S)
    const k = b.load
    c.beginPath()
    c.rect(0, 0, 1060, PAGE.h / S)
    if (k < 1) {
      // Arrives in bands: coarse first, sharp just behind
      const all = PAGE.h / S,
        lead = (Math.ceil(clamp((k - 0.12) / 0.6, 0, 1) * 14) / 14) * all,
        sharp = (Math.ceil(clamp((k - 0.34) / 0.62, 0, 1) * 14) / 14) * all,
        [tiny, t] = coarse(im[0])
      c.save()
      c.beginPath()
      c.rect(0, 0, 1060, lead)
      c.clip()
      c.imageSmoothingEnabled = false
      c.drawImage(tiny, 0, 0, t.w, t.h, 0, 0, 1060, 760)
      c.restore()
      c.imageSmoothingEnabled = true
      c.beginPath()
      c.rect(0, 0, 1060, sharp)
    }
    c.clip()
    // The bar and the dock stay put on the real page, so the sections slide between them
    const first = clamp(Math.floor(b.at / BODY), 0, 4),
      part = b.at / BODY - first
    for (let i = first; i < 5 && i * BODY - b.at < VIEW; i++) {
      const y = HEAD + i * BODY - b.at,
        p = im[i]
      if (!p) {
        c.fillStyle = '#cfe3ea'
        c.fillRect(0, y, 1060, BODY + 1)
        continue
      }
      c.drawImage(p, 0, HEAD, 1060, BODY, 0, y, 1060, BODY + 1)
      c.save()
      c.beginPath()
      c.rect(222, y + 638, 616, 83)
      c.clip()
      c.translate(0, y + 638)
      c.scale(1, -1.98)
      c.drawImage(p, 222, 636, 616, 42, 222, -42, 616, 42)
      c.restore()
    }
    const near = ease(clamp((part - 0.35) / 0.3, 0, 1)),
      low = VIEW + HEAD - 74 - 12
    for (const [i, a] of near < 1
      ? [
          [first, 1],
          [first + 1, near]
        ]
      : [[first + 1, 1]]) {
      const p = im[Math.min(i, 4)]
      if (!p || !a) continue
      c.globalAlpha = a
      c.drawImage(p, 0, 0, 1060, HEAD, 0, 0, 1060, HEAD)
      c.save()
      c.beginPath()
      c.roundRect(237, low + 6, 586, 64, 24)
      c.clip()
      c.drawImage(p, 237, 686, 586, 64, 237, low + 6, 586, 64)
      c.restore()
      c.globalAlpha = 1
    }
    c.restore()
    const h = (PAGE.h * VIEW) / (BODY * 5),
      y = PAGE.y + 3 + ((PAGE.h - 6 - h) * b.at) / LAST
    box(c, PAGE.x + PAGE.w + 2, y, 5, h, 2.5, '#8f7a58')
  }
  let small
  const coarse = im => {
    if (!small) {
      const v = canvas(66, 48),
        x = v.getContext('2d')
      x.imageSmoothingQuality = 'high'
      x.drawImage(im, 0, 0, 66, 48)
      small = [v, { w: 66, h: 48 }]
    }
    return small
  }

  // ---------- The game ----------
  function blocked(c) {
    art ||= backdrop()
    const t = game.dist,
      night = Math.min(1, (game.solves * FACES + game.faces) / 9),
      [wall, desk, w] = art,
      still = b.calm
    c.save()
    if (shake > 0) c.translate(Math.sin(since * 90) * 3.5 * shake * shake, Math.cos(since * 71) * 2.5 * shake * shake)
    const tile = (im, y, h, off) => {
      for (let x = -(off % w); x < W; x += w) c.drawImage(im, x, y, w + 0.5, h)
    }
    tile(wall, PAGE.y - 6, GROUND - PAGE.y + 8, t * U * 0.16)
    if (night) {
      c.fillStyle = `rgba(18,20,58,${0.42 * night})`
      c.fillRect(0, PAGE.y - 6, W, GROUND - PAGE.y + 6)
    }
    tile(desk, GROUND, H - GROUND + 6, t * U)
    if (night) {
      c.fillStyle = `rgba(24,14,44,${0.3 * night})`
      c.fillRect(0, GROUND, W, H)
    }
    for (const q of game.bits)
      if (q.on) {
        const x = px(q.x)
        if (x < W + 20)
          sticker(c, x, py(q.y) + (still ? 0 : Math.sin(since * 4 + q.x * 2) * 1.6), 12.5, STICKERS[game.faces], 0.12 * Math.sin(q.x * 3))
      }
    for (const q of game.things) {
      const x = px(q.x)
      if (x < W + 60) thing(c, q, x)
    }
    for (const p of bits) {
      c.globalAlpha = clamp(1.4 - p.t * 2, 0, 1)
      c.fillStyle = p.color
      c.beginPath()
      c.arc(px(p.x), py(p.y), p.r, 0, 7)
      c.fill()
    }
    c.globalAlpha = 1
    hero(c)
    if (crumbs) for (const p of crumbs) sticker(c, px(p.x), py(p.y), 9, p.color, p.a)
    for (const p of pop) {
      c.globalAlpha = clamp(((p.big ? 1.5 : 1) - p.t) * 2, 0, 1)
      label(c, p.say, p.big ? W / 2 : px(game.dist + 0.5), py(p.y) - (still ? 10 : p.t * 22), p.big ? 25 : 17)
    }
    c.globalAlpha = 1
    c.restore()
    b.mode === 'ready' ? notice(c) : hud(c)
  }
  const label = (c, s, x, y, size, align = 'center') => {
    font(c, size, 650)
    c.textAlign = align
    c.lineWidth = size * 0.28
    c.strokeStyle = '#1d1a24cc'
    c.strokeText(s, x, y)
    c.fillStyle = '#fff8e8'
    c.fillText(s, x, y)
  }
  function hero(c) {
    const over = b.mode === 'over',
      idle = b.mode === 'ready' && !b.calm,
      beat = idle ? since % 1.9 : 9,
      lift = beat < 0.55 ? 4 * PK * (beat / 0.55) * (1 - beat / 0.55) : 0,
      y = game.y + lift,
      x = px(game.dist + 0.5)
    const shade = clamp(1 - y / 4, 0.25, 1)
    c.fillStyle = `rgba(20,8,4,${0.45 * shade})`
    c.beginPath()
    c.ellipse(x, GROUND + 3, U * (0.35 + 0.28 * shade), 4 * shade, 0, 0, 7)
    c.fill()
    const q = idle ? (beat < 0.55 ? ease(beat / 0.55) : 0) : game.turned,
      st = clamp(squash, -0.3, 0.3),
      land = idle && beat > 0.55 && beat < 0.8 ? 0.2 * (1 - (beat - 0.55) / 0.25) : 0,
      sy = (1 - st - land) * (1 - 0.48 * tucked),
      sx = (1 + (st + land) * 0.7) * (1 + 0.22 * tucked)
    const half = (Math.abs(Math.cos((q * Math.PI) / 2)) + Math.abs(Math.sin((q * Math.PI) / 2))) / 2 // keep the lowest corner off the desk
    c.save()
    c.translate(x, py(y))
    c.scale(sx, sy)
    c.translate(0, -U * (y > 0.02 ? Math.min(half, 0.5 + y) : 0.5))
    if (over) c.rotate(-0.16)
    // A finished face turns away and the next one comes round
    const turn = flip > 0 && flip < 0.55 ? Math.cos((1 - flip / 0.55) * Math.PI) : 1,
      done = flip > 0.27
    c.save()
    c.scale(b.calm ? 1 : Math.max(0.06, Math.abs(turn)), 1)
    c.rotate(((q % 4) * Math.PI) / 2)
    const s = U,
      e = s / 2
    box(c, -e, -e, s, s, s * 0.17, '#14141b')
    c.strokeStyle = '#fff7e4'
    c.lineWidth = 1.6
    c.stroke()
    const g = s * 0.275,
      n = done ? SIDE : game.got,
      col = STICKERS[done ? (game.faces + 5) % 6 : game.faces]
    for (let i = 0; i < 9; i++) {
      const a = ((i % 3) - 1) * g * 1.06,
        d = (Math.floor(i / 3) - 1) * g * 1.06
      box(c, a - g * 0.44, d - g * 0.44, g * 0.88, g * 0.88, g * 0.2, i < n && !(over && crumbs) ? col : '#3a3b47')
    }
    c.restore()
    // Eyes stay upright and look where it is going
    const blink = !b.calm && since % 3.4 < 0.12,
      ex = U * 0.1,
      ey = -U * 0.08,
      eh = over ? 0 : blink ? 1.2 : U * 0.25
    for (const d of [0, U * 0.24])
      if (over) {
        c.strokeStyle = '#fff'
        c.lineWidth = 2.4
        c.beginPath()
        c.moveTo(ex + d - 3, ey - 3)
        c.lineTo(ex + d + 3, ey + 3)
        c.moveTo(ex + d + 3, ey - 3)
        c.lineTo(ex + d - 3, ey + 3)
        c.stroke()
      } else {
        box(c, ex + d - 3.6, ey - eh / 2 - 0.6, 7.2, eh + 1.2, 3.6, '#14141b')
        box(c, ex + d - 2.7, ey - eh / 2, 5.4, eh, 2.7, '#ffffff')
      }
    c.restore()
  }
  const PK = 1.15
  function sticker(c, x, y, s, color, a = 0) {
    c.save()
    c.translate(x, y)
    c.rotate(a)
    box(c, -s / 2 - 1.8, -s / 2 - 1.8, s + 3.6, s + 3.6, 4.4, '#17161dcc')
    box(c, -s / 2, -s / 2, s, s, 3, color)
    c.fillStyle = '#ffffff66'
    c.fillRect(-s / 2 + 2, -s / 2 + 1.6, s - 4, 1.6)
    c.restore()
  }
  function thing(c, q, x) {
    const w = q.w * U,
      top = py(q.hi),
      low = py(q.lo),
      h = low - top,
      L = q.look,
      line = '#1d1512'
    if (q.lo < 0.6) {
      c.fillStyle = '#14080455'
      c.beginPath()
      c.ellipse(x + w / 2 + 3, low + 3, w * 0.56, 3.5, 0, 0, 7)
      c.fill()
    }
    c.lineWidth = 1.6
    c.strokeStyle = line
    if (q.kind === 'eraser') {
      box(c, x, top, w, h, 3, '#f39a94')
      c.stroke()
      box(c, x + w * 0.34, top, w * 0.66, h, [0, 3, 3, 0], '#2f6fb0')
      c.stroke()
      c.fillStyle = '#fff'
      c.fillRect(x + w * 0.42, top + h * 0.38, w * 0.5, h * 0.24)
    } else if (q.kind === 'book' || q.kind === 'books') {
      const n = q.kind === 'book' ? 1 : 2,
        t = h / n
      for (let i = 0; i < n; i++) {
        const y = low - (i + 1) * t,
          o = n > 1 ? (i ? 4 : 0) : 0,
          ww = w - (n > 1 ? 4 : 0),
          col = [RUST, TEAL, GOLD, '#7a4a8a', '#c94f5e'][(L + i * 2) % 5]
        box(c, x + o, y, ww, t, [5, 2, 2, 5], col)
        c.stroke()
        box(c, x + o + 9, y + 3.2, ww - 9, t - 6.4, 0, '#f7ecd2')
        c.fillStyle = '#cdbb94'
        c.fillRect(x + o + 9, y + t * 0.42, ww - 10, 1)
        c.fillRect(x + o + 9, y + t * 0.62, ww - 10, 1)
        c.fillStyle = '#ffffff55'
        c.fillRect(x + o + 3, y + 3, 2, t - 6)
      }
    } else if (q.kind === 'mug') {
      const m = w * 0.74,
        col = ['#f7ead0', '#e8773c', '#57b0a8'][L % 3]
      c.lineWidth = 6.5
      c.strokeStyle = line
      c.beginPath()
      c.arc(x + m, top + h * 0.48, h * 0.23, -1.35, 1.35)
      c.stroke()
      c.lineWidth = 3.4
      c.strokeStyle = col
      c.stroke()
      c.lineWidth = 1.6
      c.strokeStyle = line
      box(c, x, top, m, h, [3, 3, 8, 8], col)
      c.stroke()
      c.fillStyle = L % 3 ? '#fff4de' : RUST
      c.fillRect(x + 1, top + h * 0.56, m - 2, h * 0.17)
      c.fillStyle = '#5a3018'
      c.beginPath()
      c.ellipse(x + m / 2, top + 2.4, m / 2 - 3, 2, 0, 0, 7)
      c.fill()
      if (!b.calm) {
        c.strokeStyle = '#ffffff88'
        c.lineWidth = 2
        for (const d of [0.32, 0.62]) {
          c.beginPath()
          for (let i = 0; i < 6; i++) c.lineTo(x + m * d + Math.sin(since * 3 + i * 1.1 + d * 9) * 2.2, top - 5 - i * 3)
          c.stroke()
        }
      }
    } else if (q.kind === 'pencils') {
      const pot = low - h * 0.52
      for (const [d, up, col, lean] of [
        [0.22, 0.86, GOLD, -0.1],
        [0.5, 1, RUST, 0.02],
        [0.78, 0.8, '#3f8fd6', 0.11]
      ]) {
        const hh = h * up
        c.save()
        c.translate(x + w * d, low)
        c.rotate(lean)
        box(c, -3.4, -hh + 8, 6.8, hh - 8, 0, col)
        c.stroke()
        poly(c, [-3.4, -hh + 8, 3.4, -hh + 8, 0, -hh], '#f3d9b0')
        c.stroke()
        c.fillStyle = line
        c.fillRect(-1, -hh + 1, 2, 2.6)
        c.restore()
      }
      box(c, x, pot, w, low - pot, [2, 2, 5, 5], '#e9dcc0')
      c.stroke()
      c.fillStyle = TEAL
      c.fillRect(x + 1, pot + 7, w - 2, 6)
    } else if (q.kind === 'lamp') {
      const m = x + w / 2
      c.lineWidth = 7
      c.strokeStyle = line
      c.beginPath()
      c.moveTo(m, low - 40)
      c.lineTo(m + 26, PAGE.y - 14)
      c.stroke()
      c.lineWidth = 4
      c.strokeStyle = '#d5501d'
      c.stroke()
      const g = c.createLinearGradient(0, low, 0, GROUND)
      g.addColorStop(0, '#ffe39a99')
      g.addColorStop(1, '#ffe39a14')
      poly(c, [x + 5, low, x + w - 5, low, x + w + 9, GROUND, x - 9, GROUND], g)
      c.lineWidth = 1.6
      c.strokeStyle = line
      poly(c, [x + w * 0.34, low - 42, x + w * 0.66, low - 42, x + w, low - 5, x, low - 5], '#ec6a2c')
      c.stroke()
      poly(c, [x + w * 0.38, low - 39, x + w * 0.46, low - 39, x + w * 0.24, low - 8, x + w * 0.1, low - 8], '#ffffff44')
      box(c, x, low - 6, w, 6, 2, '#fff0b8')
      c.stroke()
      box(c, m - 8, low - 50, 16, 10, 3, '#b8431a')
      c.stroke()
    } else {
      const y = top + h * 0.5 + (b.calm ? 0 : Math.sin(since * 5 + L) * 1.5)
      c.lineWidth = 1.6
      poly(c, [x, y + 1, x + w, y - h * 0.55, x + w * 0.72, y + h * 0.1], '#fffaf0')
      c.stroke()
      poly(c, [x, y + 1, x + w * 0.72, y + h * 0.1, x + w * 0.62, y + h * 0.55], '#cdbfa5')
      c.stroke()
      poly(c, [x, y + 1, x + w, y - h * 0.55, x + w * 0.86, y + h * 0.42, x + w * 0.66, y + h * 0.16], '#f1e4c8')
      c.stroke()
    }
  }
  function hud(c) {
    const y = PAGE.y + 21
    label(c, String(game.score), PAGE.x + 8, y + 1, 26, 'left')
    if (game.best) label(c, 'Best ' + game.best, PAGE.x + PAGE.w - 8, y, 18, 'right')
    // Six small faces: the ones already done, then the one being filled
    const s = 17,
      x0 = W / 2 - (FACES * (s + 5) - 5) / 2
    for (let i = 0; i < FACES; i++) {
      const x = x0 + i * (s + 5),
        here = i === game.faces
      box(c, x - 1.5, y - s / 2 - 1.5, s + 3, s + 3, 4.5, here ? '#fff8e8' : '#1d1a24b0')
      if (i < game.faces) box(c, x, y - s / 2, s, s, 3, STICKERS[i])
      else if (here)
        for (let k = 0; k < SIDE; k++)
          box(
            c,
            x + 0.8 + (k % 3) * 5.4,
            y - s / 2 + 0.8 + Math.floor(k / 3) * 5.4,
            4.6,
            4.6,
            1,
            k < game.got ? (STICKERS[i] === '#fffef9' ? '#8c8778' : STICKERS[i]) : '#d8ccb4'
          )
    }
    if (b.mode === 'over')
      card(
        c,
        104,
        'You bumped into ' + NAMES[game.hit] + '.',
        `Score ${game.score}`,
        b.touch ? 'Tap to go again' : 'Space or tap to go again'
      )
    if (b.mode === 'pause') card(c, 78, 'Paused', '', b.touch ? 'Tap to go on' : 'Space or tap to go on')
  }
  function card(c, h, a, big, small) {
    const w = 330,
      x = W / 2 - w / 2,
      y = PAGE.y + 50
    c.fillStyle = '#1a0f0a55'
    box(c, x + 3, y + 6, w, h, 14)
    c.fill()
    box(c, x, y, w, h, 14, CREAM)
    let q = y + 24
    words(c, a, W / 2, q, 18, INK, 550, 'center')
    if (big) {
      q += 28
      words(c, big, W / 2, q, 25, RUST, 650, 'center')
    }
    words(c, small, W / 2, y + h - 21, 16.5, TEAL, 600, 'center')
  }
  function notice(c) {
    const w = 440,
      h = 116,
      x = W / 2 - w / 2,
      y = PAGE.y + 16
    c.fillStyle = '#1a0f0a55'
    box(c, x + 3, y + 6, w, h, 14)
    c.fill()
    box(c, x, y, w, h, 14, CREAM)
    words(c, `Only ${SITE} opens`, W / 2, y + 27, 25, INK, 650, 'center')
    words(c, 'on this computer', W / 2, y + 53, 25, INK, 650, 'center')
    font(c, 17, 480)
    let t = b.bad
    while (t.length > 1 && c.measureText(t + '… stays shut.').width > w - 40) t = [...t].slice(0, -1).join('')
    words(c, (t === b.bad ? t : t.replace(/…?$/, '…')) + ' stays shut.', W / 2, y + 86, 17, '#a33d17', 480, 'center')
    label(c, b.touch ? 'Tap to hop, swipe down to tuck' : 'Space to hop, Down to tuck', W / 2, y + h + 27, 18)
    if (game.best) label(c, 'Best ' + game.best, PAGE.x + PAGE.w - 8, GROUND - 16, 17, 'right')
  }
  // The wall behind and the desk below, drawn once and slid along
  function backdrop() {
    const w = 620,
      wh = GROUND - PAGE.y + 8,
      dh = H - GROUND + 6,
      [wall, c] = make(w, wh),
      [desk, d] = make(w, dh)
    let r = 11
    const rnd = () => (r = (r * 48271) % 2147483647) / 2147483647
    let g = c.createLinearGradient(0, 0, 0, wh)
    g.addColorStop(0, '#1d6468')
    g.addColorStop(0.7, '#2b7f80')
    c.fillStyle = g
    c.fillRect(0, 0, w, wh)
    const rail = wh - 74
    c.fillStyle = '#cdbb99'
    c.fillRect(0, rail, w, 80)
    for (let x = 0; x < w; x += 31) {
      c.fillStyle = '#b39f7b'
      c.fillRect(x, rail, 1.6, 80)
      c.fillStyle = '#dccbaa'
      c.fillRect(x + 1.6, rail, 1.4, 80)
    }
    c.fillStyle = '#e0d0b0'
    c.fillRect(0, rail - 7, w, 8)
    c.fillStyle = '#9d8a68'
    c.fillRect(0, rail + 1, w, 2)
    // A window with the evening in it
    const wx = 60,
      wy = 34,
      ww = 190,
      hh = rail - 60
    box(c, wx - 9, wy - 9, ww + 18, hh + 18, 3, '#d8c8a8')
    g = c.createLinearGradient(0, wy, 0, wy + hh)
    g.addColorStop(0, '#6f7fb4')
    g.addColorStop(0.5, '#e39a7c')
    g.addColorStop(1, '#f6c479')
    c.fillStyle = g
    c.fillRect(wx, wy, ww, hh)
    c.fillStyle = '#ffe9b0'
    c.beginPath()
    c.arc(wx + 128, wy + hh * 0.64, 13, 0, 7)
    c.fill()
    c.save()
    c.beginPath()
    c.rect(wx, wy, ww, hh)
    c.clip()
    for (let x = wx; x < wx + ww;) {
      const bw = 11 + rnd() * 17,
        bh = 14 + rnd() * 34
      c.fillStyle = rnd() < 0.5 ? '#6b4d6d' : '#7d5872'
      c.fillRect(x, wy + hh - bh, bw, bh)
      c.fillStyle = '#f9cf84'
      for (let k = 0; k < 4; k++) if (rnd() < 0.6) c.fillRect(x + 3 + rnd() * (bw - 7), wy + hh - bh + 5 + rnd() * (bh - 9), 2.4, 2.8)
      x += bw + 1
    }
    c.restore()
    c.fillStyle = '#d8c8a8'
    c.fillRect(wx + ww / 2 - 3, wy, 6, hh)
    c.fillRect(wx, wy + hh * 0.36, ww, 5)
    // Pinned pictures and notes
    const pin = (x, y, a, col, body) => {
      c.save()
      c.translate(x, y)
      c.rotate(a)
      c.fillStyle = '#0f3a3d55'
      c.fillRect(-15, -15, 34, 36)
      c.fillStyle = col
      c.fillRect(-17, -18, 34, 36)
      body?.()
      c.restore()
    }
    for (const [x, y, a, s, e] of [
      [312, 60, -0.08, '#e2a46a', '#6f7f8a'],
      [362, 84, 0.06, '#7fb0b8', '#4f7a55'],
      [588, 58, 0.05, '#b48aa0', '#5a4a6a']
    ])
      pin(x, y, a, '#d9ceb8', () => {
        c.fillStyle = s
        c.fillRect(-13, -14, 26, 23)
        poly(c, [-13, 9, -3, -4, 3, 3, 8, -2, 13, 9], e)
      })
    pin(420, 62, -0.05, '#c9ae58')
    pin(540, 92, 0.07, '#bb7f70')
    c.strokeStyle = '#17494c'
    c.lineWidth = 1.6
    c.beginPath()
    for (let x = 0; x <= w; x += 5) c.lineTo(x, 12 + 7 * Math.sin((x / w) * Math.PI * 8))
    c.stroke()
    for (let x = 12; x < w; x += 31) {
      const y = 17 + 7 * Math.sin((x / w) * Math.PI * 8)
      c.fillStyle = '#ffd98a33'
      c.beginPath()
      c.arc(x, y, 7, 0, 7)
      c.fill()
      c.fillStyle = '#ffe2a0'
      c.beginPath()
      c.arc(x, y, 2.6, 0, 7)
      c.fill()
    }
    c.fillStyle = '#2a4a4a38'
    c.fillRect(0, 0, w, wh)
    g = d.createLinearGradient(0, 0, 0, dh)
    g.addColorStop(0, '#b5713a')
    g.addColorStop(0.42, '#96562a')
    g.addColorStop(0.43, '#5f3218')
    g.addColorStop(1, '#3a1d0e')
    d.fillStyle = g
    d.fillRect(0, 0, w, dh)
    d.fillStyle = '#e0a263'
    d.fillRect(0, 0, w, 2.4)
    for (let i = 0; i < 90; i++) {
      const y = 4 + rnd() * (dh - 6),
        l = 30 + rnd() * 110,
        x = rnd() * (w - l)
      d.fillStyle = rnd() < 0.5 ? '#3a1a0a30' : '#ffcf9022'
      d.fillRect(x, y, l, 0.9 + rnd())
    }
    for (let i = 0; i < 6; i++) {
      d.fillStyle = '#2a120822'
      d.beginPath()
      d.ellipse(rnd() * (w - 60) + 30, 12 + rnd() * 6, 9, 2.4, 0, 0, 7)
      d.fill()
    }
    return [wall, desk, w]
  }

  // What is under a point on the tube
  function hit(x, y) {
    const inside = (r, k = 0) => x > r.x - k && x < r.x + r.w + k && y > r.y - k && y < r.y + r.h + k,
      m = inMenu(x, y)
    if (m) return m
    if (inside(PLUS, 5)) return 'home'
    if (inside(PILL, 5)) return 'address'
    return b.page === 'new' ? (inside(TILE) ? 'tile' : null) : b.page === 'site' ? 'page' : 'game'
  }
  return b
}
export const NAMES = {
  eraser: 'an eraser',
  book: 'a book',
  books: 'some books',
  mug: 'a mug',
  pencils: 'the pencils',
  lamp: 'the lamp',
  plane: 'a paper plane'
}
