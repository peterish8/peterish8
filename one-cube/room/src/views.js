// Where the camera stands in each view, for any window size. No DOM, so frames can be checked without a browser.
import { Euler, Matrix4, Spherical, Vector3 } from 'three'
const look = new Matrix4(),
  UP = new Vector3(0, 1, 0),
  rad = Math.PI / 180,
  euler = new Euler(0, 0, 0, 'YXZ'),
  clamp = (v, a, b) => Math.max(a, Math.min(b, v))
export const HOME = { yaw: 0, pitch: 0, fov: 1 }
const V = new Vector3(),
  K = new Vector3()
// Four places to stand in Room view: eye, what it looks at, how wide, and how far the picture slides down as in a
// shift lens, so that upright things stay upright. `tall` slides further, or its top would be all ceiling. `tall` is for upright phones, where less fits side by side
export const VIEWS = [
  {
    id: 'bed',
    name: 'Bed',
    p: [-1.34, 1.36, 1.8],
    t: [0.36, 0, -2.1],
    fov: 56,
    slide: 0.085,
    tall: { p: [-0.56, 1.4, 1.74], t: [0.98, 0, -2.1], fov: 56, slide: 0.175 }
  },
  {
    id: 'desk',
    name: 'Desk',
    p: [0.05, 1.42, 0.72],
    t: [-1.62, 0, -2.0],
    fov: 54,
    slide: 0.08,
    tall: { p: [-0.62, 1.42, 0.95], t: [-1.4, 0, -2.1], fov: 54, slide: 0.185 }
  },
  {
    id: 'shelves',
    name: 'Shelves',
    p: [0.38, 1.45, -1.5],
    t: [1.13, 0, 2.1],
    fov: 47,
    slide: 0.095,
    tall: { p: [0.98, 1.42, -1.5], t: [1.42, 0, 2.1], fov: 52, slide: 0.17 }
  },
  // Square to the wall and from well back, so the pictures keep their shape
  {
    id: 'gallery',
    name: 'Posters',
    p: [-0.75, 1.64, -0.18],
    t: [2.5, 0, -0.42],
    fov: 34,
    slide: -0.065,
    tall: { p: [-1.35, 1.56, -0.05], t: [2.5, 0, -0.47], fov: 43, slide: 0.115 }
  }
]
export function cameraFor(
  view,
  { w, h, panel, box, par = { x: 0, y: 0 }, zoom = 1, orbit = HOME, walker, calm, seat, turn, near, spot },
  o
) {
  const a = w / h
  o.ox = o.oy = 0
  if (view === 'cube') {
    const c = box.getCenter(new Vector3()),
      tall = a < 1 || w <= 720
    // The part of the window the panel leaves free
    const free = tall ? { x: 0, y: 52, w, h: Math.max(160, panel.top - 60) } : { x: 0, y: 40, w: Math.max(260, panel.left - 6), h: h - 100 }
    // The browser is for reading, so the tube fills the space; the cube leaves some of the desk in the picture
    const d = 0.92,
      need =
        Math.min(
          free.w / (near ? (tall ? 0.315 : 0.355) : tall ? 0.43 : 0.72),
          free.h / (near ? (tall ? 0.27 : 0.272) : tall ? 0.45 : 0.54)
        ) * zoom,
      tan = h / need / 2 / d
    o.fov = Math.min(74, (2 * Math.atan(tan)) / rad)
    const dir = new Vector3(0.115 + par.x * 0.035, 0.1 - par.y * 0.02, 0.985).normalize()
    c.y -= near ? 0 : tall ? 0.005 : 0.03
    o.p.copy(c).addScaledVector(dir, d)
    look.lookAt(o.p, c, UP)
    o.q.setFromRotationMatrix(look)
    o.ox = w / 2 - (free.x + free.w / 2)
    o.oy = h / 2 - (free.y + free.h / 2)
  } else if (view === 'room') {
    const v = VIEWS.find(v => v.id === spot) || VIEWS[0],
      T = v.tall,
      k = clamp((1.25 - a) / 0.6, 0, 1),
      P = V.fromArray(v.p).lerp(K.fromArray(T.p), k)
    o.p.copy(P)
    K.fromArray(v.t).lerp(new Vector3().fromArray(T.t), k)
    K.y = P.y
    look.lookAt(P, K, UP)
    o.q.setFromRotationMatrix(look)
    euler.setFromQuaternion(o.q)
    o.oy = h * (v.slide + (T.slide - v.slide) * k) * clamp(1 - Math.abs(orbit.pitch) * 2.5, 0, 1)
    // Dragging turns your head where you stand; the pointer only shifts your weight a little
    euler.x = clamp(euler.x + orbit.pitch, -1.2, 1.1)
    euler.y += orbit.yaw
    o.q.setFromEuler(euler)
    if (!calm) o.p.add(K.set(par.x * 0.05, -par.y * 0.025, 0).applyQuaternion(o.q))
    // Wide windows keep the height of the picture, narrow ones keep as much of its width as looks natural
    const tan = Math.tan(((v.fov + (T.fov - v.fov) * k) * rad) / 2) * Math.max(1, Math.min(1.6 / a, 1.36)) * (a > 1.9 ? 0.92 : 1)
    o.fov = Math.min(84, ((2 * Math.atan(tan)) / rad) * orbit.fov)
  } else if (seat) {
    // A picture with a wall label moves aside for it. Upright, the label and the bar under it take the lower 330 points
    const low = seat.label && a < 1
    settle(seat, a, turn, o, low ? Math.max(0.3, (h - 380) / h) * 0.94 : 0.78)
    if (seat.label) {
      if (low) o.oy = 140
      else o.ox = -w * (h <= 520 ? 0.17 : 0.05)
    }
  } else {
    const e = walker.eye(calm)
    o.p.set(e.x, e.y, e.z)
    euler.set(walker.pitch, walker.yaw, 0)
    o.q.setFromEuler(euler)
    o.fov = a < 1 ? 76 : 66
    // Upright, a level look would fill the top of the picture with ceiling: slide it down, as the places in Room view do
    if (a < 1) o.oy = h * 0.13 * clamp((1 - a) / 0.35, 0, 1)
  }
  return o
}

// Seats and close-ups. A close-up stands back just far enough for the whole thing to fit the window
export function settle(s, a, turn, o, fit = 0.78) {
  let yaw = s.yaw,
    pitch = s.pitch
  if (s.eye) {
    o.p.set(...s.eye)
    o.fov = a < 1 ? Math.min(82, s.fov * 1.22) : s.fov
  } else {
    o.fov = a < 1 ? 58 : 46
    const t = Math.tan((o.fov * rad) / 2),
      d = Math.min(s.keep, Math.max(s.h / 2 / t / fit, s.w / 2 / t / a / 0.86)),
      n = new Vector3(...s.n).normalize()
    o.p.set(...s.c).addScaledVector(n, d)
    o.p.set(clamp(o.p.x, -2.42, 2.42), clamp(o.p.y, 0.3, 2.5), clamp(o.p.z, -2, 2))
    yaw = Math.atan2(n.x, n.z)
    pitch = -Math.asin(n.y)
    if (n.y > 0.9) yaw = 0
  }
  euler.set(pitch + (turn?.pitch || 0), yaw + (turn?.yaw || 0), 0)
  o.q.setFromEuler(euler)
}
