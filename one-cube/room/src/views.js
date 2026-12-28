// Where the camera stands in each view, for any window size. No DOM, so frames can be checked without a browser.
import { Euler, Matrix4, Spherical, Vector3 } from 'three'
const look = new Matrix4(), UP = new Vector3(0, 1, 0), rad = Math.PI / 180, euler = new Euler(0, 0, 0, 'YXZ'), clamp = (v, a, b) => Math.max(a, Math.min(b, v))
export const HOME = { yaw: 0, pitch: 0, fov: 1 }
export function cameraFor(view, { w, h, panel, box, par = { x: 0, y: 0 }, zoom = 1, orbit = HOME, walker, calm, seat, turn, near }, o) {
  const a = w / h
  o.ox = o.oy = 0
  if (view === 'cube') {
    const c = box.getCenter(new Vector3()), tall = a < 1 || w <= 720
    // The part of the window the panel leaves free
    const free = tall ? { x: 0, y: 52, w, h: Math.max(160, panel.top - 60) } : { x: 0, y: 40, w: Math.max(260, panel.left - 6), h: h - 100 }
    // The browser is for reading, so the tube fills the space; the cube leaves some of the desk in the picture
    const d = .92, need = Math.min(free.w / (near ? tall ? .315 : .355 : tall ? .43 : .72), free.h / (near ? tall ? .27 : .272 : tall ? .45 : .54)) * zoom, tan = h / need / 2 / d
    o.fov = Math.min(74, 2 * Math.atan(tan) / rad)
    const dir = new Vector3(.115 + par.x * .035, .10 - par.y * .02, .985).normalize(); c.y -= near ? 0 : tall ? .005 : .03
    o.p.copy(c).addScaledVector(dir, d); look.lookAt(o.p, c, UP); o.q.setFromRotationMatrix(look)
    o.ox = w / 2 - (free.x + free.w / 2); o.oy = h / 2 - (free.y + free.h / 2)
  } else if (view === 'room') {
    const t = new Vector3(-.85, .90, -1.05), s = new Spherical().setFromVector3(new Vector3(2.05, 1.62, 1.80).sub(t))
    s.theta += orbit.yaw; s.phi = clamp(s.phi + orbit.pitch, .72, 1.52); o.p.setFromSpherical(s).add(t)
    // Stay inside the walls and above the furniture
    o.p.set(clamp(o.p.x, -2.1, 2.2), clamp(o.p.y, 1, 2.35), clamp(o.p.z, -1, 1.86))
    look.lookAt(o.p, t, UP); o.q.setFromRotationMatrix(look)
    o.fov = Math.min(80, 2 * Math.atan(Math.tan(26 * rad) * clamp(1.6 / a, 1, 1.75)) / rad) * orbit.fov
  } else if (seat) settle(seat, a, turn, o)
  else {
    const e = walker.eye(calm); o.p.set(e.x, e.y, e.z); euler.set(walker.pitch, walker.yaw, 0); o.q.setFromEuler(euler); o.fov = a < 1 ? 76 : 66
  }
  return o
}

// Seats and close-ups. A close-up stands back just far enough for the whole thing to fit the window
export function settle(s, a, turn, o) {
  let yaw = s.yaw, pitch = s.pitch
  if (s.eye) { o.p.set(...s.eye); o.fov = a < 1 ? Math.min(82, s.fov * 1.22) : s.fov }
  else {
    o.fov = a < 1 ? 58 : 46; const t = Math.tan(o.fov * rad / 2), d = Math.min(s.keep, Math.max(s.h / 2 / t / .78, s.w / 2 / t / a / .86)), n = new Vector3(...s.n).normalize()
    o.p.set(...s.c).addScaledVector(n, d); o.p.set(clamp(o.p.x, -2.42, 2.42), clamp(o.p.y, .3, 2.5), clamp(o.p.z, -2, 2)); yaw = Math.atan2(n.x, n.z); pitch = -Math.asin(n.y)
    if (n.y > .9) yaw = 0
  }
  euler.set(pitch + (turn?.pitch || 0), yaw + (turn?.yaw || 0), 0); o.q.setFromEuler(euler)
}
