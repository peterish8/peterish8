// The computer's screen for browsers without 3D: the same two programs, drawn flat. It answers to the same names as screen.js.
import { AXIS, RIGHT, UP, COLORS, FACES, dot, rot } from './cube.js'
import { makeWeb, menu, W, H } from './web.js'
const FONT = 'ibm-plex-sans, "IBM Plex Sans", Arial, sans-serif',
  FAR = 14.1,
  ZOOM = H / 2 / Math.tan((13 * Math.PI) / 180),
  LIGHT = [-0.42, 0.62, 0.66]
const add = (a, b, k = 1) => a.map((x, i) => x + b[i] * k),
  tone = (hex, k) => `rgb(${[1, 3, 5].map(i => Math.min(255, Math.round(parseInt(hex.slice(i, i + 2), 16) * k))).join()})`

export function makeTube(ctx, { canvas, seed, yaw, pitch, web = makeWeb({ canvas, seed }) }) {
  const at = p => {
    const k = ZOOM / (FAR - p[2])
    return [W / 2 + p[0] * k, H / 2 - p[1] * k]
  }
  function patch(mid, u, v, h, fill, round = 0) {
    ctx.beginPath()
    for (const [a, b] of [
      [-1, -1],
      [1, -1],
      [1, 1],
      [-1, 1]
    ])
      ctx.lineTo(...at(add(add(mid, u, a * h), v, b * h)))
    ctx.closePath()
    ctx.fillStyle = fill
    ctx.fill()
    if (round) {
      ctx.lineJoin = 'round'
      ctx.lineWidth = round
      ctx.strokeStyle = fill
      ctx.stroke()
    }
  }
  const api = {
    web,
    prog: 'cube',
    yaw,
    pitch,
    flat: false,
    beat: 0,
    draw(cube, turning) {
      if (api.prog !== 'cube') return
      const g = ctx.createRadialGradient(W * 0.5, H * 0.48, 10, W * 0.5, H * 0.48, W * 0.58)
      g.addColorStop(0, '#3f63f2')
      g.addColorStop(0.45, '#2a45cf')
      g.addColorStop(1, '#141f7c')
      ctx.fillStyle = g
      ctx.fillRect(0, 0, W, H)
      if (api.flat) return
      const s = ctx.createRadialGradient(0, 0, 0, 0, 0, 1)
      s.addColorStop(0, '#070b34a6')
      s.addColorStop(1, '#070b3400')
      ctx.save()
      ctx.translate(W / 2, H * 0.835)
      ctx.scale(118, 24)
      ctx.fillStyle = s
      ctx.beginPath()
      ctx.arc(0, 0, 1, 0, 7)
      ctx.fill()
      ctx.restore()
      const turned = v => rot(rot(v, AXIS[1], api.yaw), AXIS[0], api.pitch),
        look = new Map(cube.stickers.map(s => [s.p.join() + '|' + s.n.join(), s.f])),
        cubies = []
      for (let x = -1; x <= 1; x++)
        for (let y = -1; y <= 1; y++)
          for (let z = -1; z <= 1; z++) {
            const p = [x, y, z],
              on = turning && dot(p, turning.axis) === 1,
              go = v => turned(on ? rot(v, turning.axis, turning.angle) : v)
            cubies.push({ p, go, c: go(p) })
          }
      // Far ones first. Within one small cube only the sides that face you are drawn, so nothing can show through
      for (const { p, go, c } of cubies.sort((a, b) => a.c[2] - b.c[2]))
        AXIS.forEach((n, f) => {
          const N = go(n),
            side = add(c, N, 0.5)
          if (dot(N, [-side[0], -side[1], FAR - side[2]]) <= 0) return
          const u = go(RIGHT[f]),
            v = go(UP[f]),
            k = look.get(p.join() + '|' + n.join()),
            light = 0.6 + 0.46 * Math.max(0, dot(N, LIGHT))
          patch(side, u, v, 0.496, '#0b0c10', 1.5)
          if (k !== undefined) patch(add(side, N, 0.012), u, v, 0.385, tone(COLORS[k], light), 7)
        })
    },
    text(cube, caption, moves) {
      if (api.prog !== 'cube') return
      menu(ctx, 'cube', moves)
      ctx.textAlign = 'center'
      ctx.textBaseline = 'alphabetic'
      ctx.fillStyle = '#f4f7ff'
      ctx.font = `480 19px ${FONT}`
      ctx.fillText(caption, W / 2, H - 25)
      if (!api.flat) return
      const u = 26,
        g = 2.5,
        X = (W - 12 * u - 27) / 2,
        at = { 1: [1, 0], 3: [0, 1], 2: [1, 1], 0: [2, 1], 5: [3, 1], 4: [1, 2] }
      for (const f in at) {
        const [a, b] = at[f],
          x = X + a * (3 * u + 9),
          y = 66 + b * (3 * u + 8)
        cube.face(+f).forEach((k, i) => {
          ctx.fillStyle = COLORS[k]
          ctx.beginPath()
          ctx.roundRect(x + (i % 3) * u, y + Math.floor(i / 3) * u, u - g, u - g, 4.5)
          ctx.fill()
        })
        ctx.fillStyle = '#c9d7ff'
        ctx.font = `480 15px ${FONT}`
        if (b !== 1 || a !== 1) {
          ctx.textAlign = b === 1 ? 'center' : 'left'
          b === 1 ? ctx.fillText(FACES[f], x + 1.5 * u - 1, y - 7) : ctx.fillText(FACES[f], x + 3 * u + 7, y + 1.6 * u)
        }
      }
    },
    run(prog) {
      api.prog = prog
      if (prog === 'web') web.dirty = true
      else web.pause()
    },
    tick(dt) {
      if (api.prog !== 'web' || !web.update(dt)) return false
      web.paint(ctx)
      return true
    }
  }
  return api
}
