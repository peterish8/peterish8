// Where things are and where you stand to look at them, read from the model instead of written down, so furniture may move.
// Pure maths, no drawing. Axes are three.js: x right, y up, z towards the front wall.
import { ROOM } from './layout.js'
import { rayBox } from './walk.js'
import { outward } from './shape.js'

export const box = (min, max) => ({ min: [...min], max: [...max] }),
  mid = b => b.min.map((x, i) => (x + b.max[i]) / 2),
  grow = (b, x, y = x, z = x) => ({ min: [b.min[0] - x, b.min[1] - y, b.min[2] - z], max: [b.max[0] + x, b.max[1] + y, b.max[2] + z] })
export const about = (c, x, y, z) => grow({ min: c, max: c }, x, y, z),
  size = b => b.max.map((x, i) => x - b.min[i])
export const touches = (a, b, k = 0.02) => a.min.every((x, i) => x - k < b.max[i] && a.max[i] + k > b.min[i])
const unit = v => {
  const l = Math.hypot(...v) || 1
  return v.map(x => x / l)
}

// Stand square in front of something: c its middle, n the way it faces, w and h what has to fit, keep the farthest to stand back
export const square = (c, n, w, h, keep = 9) => ({ c, n: unit(n), w, h, keep })
// Look closer at any object: from the side it faces, a little from above, wherever the view of it is clear
export function closeUp(b, solids, { least = 0.2, tilt = 0.28, turn = 0 } = {}) {
  const c = mid(b),
    s = size(b),
    o = outward(c, ROOM),
    w = Math.max(least, Math.hypot(s[0], s[2]) * 0.9),
    h = Math.max(least, s[1]),
    far = Math.max(h / 0.66, w / 0.9) + 0.12
  // What it stands on or in may wrap round it a little
  const near = solids.filter(q => touches(b, q)),
    slack = Math.hypot(...s) / 2 + 0.12
  let best = null
  search: for (const y of [tilt, tilt * 2.2, 0.02, tilt * 3.4])
    for (const a of [0, 0.45, -0.45, 0.9, -0.9, 1.4, -1.4].map(a => a + turn)) {
      const n = unit([o[0] * Math.cos(a) - o[2] * Math.sin(a), y, o[0] * Math.sin(a) + o[2] * Math.cos(a)]),
        e = c.map((x, i) => x + n[i] * far)
      if (e.some((x, i) => x < ROOM.min[i] + 0.06 || x > ROOM.max[i] - 0.06)) continue
      if (
        solids.some(
          q =>
            rayBox(
              e,
              n.map(x => -x),
              q.min,
              q.max
            ) <
            far - (near.includes(q) ? slack : 0.02)
        )
      )
        continue
      best = n
      break search
    }
  return best && square(c, best, w, h, far * 1.5)
}
// One mesh may hold several separate parts, like every shelf light in the room. Neighbouring points belong together
export function islands(pts, cell = 0.22) {
  const cells = new Map()
  for (const p of pts) {
    const k = p.map(x => Math.floor(x / cell)).join()
    ;(cells.get(k) || cells.set(k, []).get(k)).push(p)
  }
  const out = []
  for (const k0 of [...cells.keys()]) {
    if (!cells.has(k0)) continue
    const todo = [k0],
      min = [9, 9, 9],
      max = [-9, -9, -9]
    let l = cells.get(k0)
    cells.delete(k0)
    todo[0] = [k0, l]
    while (todo.length) {
      const [k, ps] = todo.pop(),
        [x, y, z] = k.split(',').map(Number)
      for (const p of ps)
        for (let i = 0; i < 3; i++) {
          min[i] = Math.min(min[i], p[i])
          max[i] = Math.max(max[i], p[i])
        }
      for (let a = -1; a < 2; a++)
        for (let b = -1; b < 2; b++)
          for (let c = -1; c < 2; c++) {
            const n = [x + a, y + b, z + c].join()
            l = cells.get(n)
            if (l) {
              cells.delete(n)
              todo.push([n, l])
            }
          }
    }
    out.push({ min, max })
  }
  return out.sort((a, b) => a.min[0] - b.min[0])
}

// Seats you can turn your head in. Each needs its piece of furniture
export function seats(solids) {
  const s = n => solids.find(q => q.name === n),
    out = {},
    chair = s('chair'),
    pouf = s('pouf'),
    bed = s('bed'),
    head = s('bedHead')
  if (chair) {
    const c = mid(chair)
    out.chair = { eye: [c[0] - 0.28, 1.18, c[2] + 0.19], yaw: 0.33, pitch: -0.13, fov: 62, free: 1 }
  }
  if (pouf) {
    const c = mid(pouf)
    out.pouf = { eye: [c[0], pouf.max[1] + 0.67, c[2]], yaw: 1.15, pitch: 0.1, fov: 68, free: 1 }
  }
  // Head at the headboard, looking down the bed at the shelves and up at the posters
  if (bed) {
    const c = mid(bed),
      z = (head ? head.max[2] : bed.min[2]) + 0.62
    out.bed = { eye: [c[0], bed.max[1] + 0.34, z], yaw: 2.86, pitch: 0.13, fov: 74, free: 1 }
  }
  return out
}

// ---- Pictures on the wall. gallery.json says what hangs where; every entry becomes a thing you can look at closely
const num = v => Array.isArray(v) && v.every(Number.isFinite)
export function pieces(list, solids) {
  const out = []
  for (const p of Array.isArray(list) ? list : list?.pieces || []) {
    const c = p.centre || p.center,
      f = p.facing,
      s = p.size
    if (!p.id || !num(c) || c.length < 3 || !num(f) || !num(s)) continue
    const n = unit(f),
      [w, h] = s,
      flat = Math.abs(n[0]) > Math.abs(n[2]) ? [0.02, h / 2, w / 2] : [w / 2, h / 2, 0.02],
      b = about(c, ...flat),
      link = /^https:\/\/[^\s"<>]+$/.test(p.link || '') ? p.link : ''
    out.push({
      name: 'piece:' + p.id,
      title: p.title,
      label: 'Look closer',
      group: 'On the wall',
      kind: p.kind,
      size: s,
      about: p.description || p.alt || '',
      link,
      linkLabel: link ? 'Open official page' : '',
      where: link ? p.linkLabel || new URL(link).host : '',
      spot: { ...square(c, n, Math.max(w, 0.24), Math.max(h, 0.24)), label: 1 },
      ...b,
      ignore: solids.filter(q => touches(b, q)).map(q => q.name)
    })
  }
  return out
}
// The small frames, one for each project. They are one mesh that wears one sheet of pictures, 4 across and 3 down, in the
// order of the project list: the part of the sheet a triangle shows says which project's frame it belongs to
export function frames(mesh, lo, hi, projects, solids, [cols, rows] = [4, 3]) {
  const g = mesh?.geometry,
    P = g?.attributes?.position,
    U = g?.attributes?.uv,
    X = g?.index
  if (!P || !U) return []
  const at = mesh.uv || { x: 1, y: 1, z: 0, w: 0 },
    cells = [],
    n = X ? X.count : P.count
  for (let i = 0; i < n; i += 3) {
    const v = [0, 1, 2].map(k => (X ? X.getX(i + k) : i + k)),
      u = v.reduce((t, k) => t + U.getX(k) * at.x + at.z, 0) / 3,
      h = v.reduce((t, k) => t + U.getY(k) * at.y + at.w, 0) / 3,
      c = Math.floor(u * cols) + cols * Math.floor((1 - h) * rows),
      b = (cells[c] ||= { min: [9, 9, 9], max: [-9, -9, -9] })
    for (const k of v)
      [P.getX(k), P.getY(k), P.getZ(k)].forEach((x, a) => {
        const w = lo[a] + (hi[a] - lo[a]) * x
        b.min[a] = Math.min(b.min[a], w)
        b.max[a] = Math.max(b.max[a], w)
      })
  }
  return projects.flatMap((p, i) => {
    if (!cells[i]) return []
    const b = grow(cells[i], 0.014)
    return [
      {
        name: 'project:' + p.id,
        title: p.name,
        label: 'Look closer',
        group: 'Projects',
        project: p.id,
        ...b,
        ignore: solids.filter(q => touches(b, q)).map(q => q.name)
      }
    ]
  })
}
