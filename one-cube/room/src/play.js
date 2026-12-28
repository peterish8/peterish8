// The moving things in the room: what each does, and how it moves. Each piece hides itself when the model lacks it.
// Drawing and motion only. The page decides about keys, dialogs and sound; it gets those back as plain requests.
// Nothing here is ever stored: a reload puts everything back.
import * as THREE from 'three'
import { ROOM } from './layout.js'
import { AXIS, Cube, KEYS } from './cube.js'
import { World, block, bound, add, sub, mul, dot, cross, len, unit, qmul, qnorm, qaxis, qrot, axes } from './physics.js'
import { spread, axle, fit, upright, frame, toQuat, conj, slerp, outward, Spring } from './shape.js'

const Y = [0, 1, 0], DOWN = [0, -1, 0], ONE = [0, 0, 0, 1], TAU = 6.28318, G = 9.81
const smooth = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * t * (10 - 15 * t + 6 * t * t), clamp = (x, a, b) => x < a ? a : x > b ? b : x, mix = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k)

export function makePlay({ room, live, liveMat, meta, S, T }) {
  const { shared, moves, scene } = room, lo = shared.uLo.value.toArray(), hi = shared.uHi.value.toArray(), m4 = new THREE.Matrix4(), q4 = new THREE.Quaternion(), v3 = new THREE.Vector3(), k3 = new THREE.Vector3()
  const queue = [], levels = { city: 0, fan: 0, ring: 0, roll: 0 }, things = [], act = {}, steps = [], reads = {}, homes = [], air = { window: 0, fan: 0 }, now = {}, api_ = { zoom: 1 }
  const has = (...t) => t.every(k => moves[k] || live[k]), tell = e => queue.push(e)

  // ---- Reading the pieces
  const cache = {}
  function part(tag) {
    if (cache[tag]) return cache[tag]
    const pts = [], meshes = scene.children.filter(m => m.name?.split(':')[0].slice(2) === tag); if (live[tag]?.geometry && !meshes.length) meshes.push({ geometry: live[tag].geometry })
    for (const m of meshes) { const a = m.geometry?.attributes?.position; if (!a) continue; const s = a.normalized ? 65535 : 1, n = a.itemSize; for (let i = 0; i < a.count; i++) { const p = [a.array[i * n] / s, a.array[i * n + 1] / s, a.array[i * n + 2] / s]; pts.push(s > 1 ? p.map((x, j) => lo[j] + (hi[j] - lo[j]) * x) : p) } }
    const b = live[tag]?.box, min = b ? b.min.toArray() : fit(pts, AXIS.slice(0, 3)).c, max = b ? b.max.toArray() : min
    if (!pts.length) for (let i = 0; i < 8; i++) pts.push([i & 1 ? max[0] : min[0], i & 2 ? max[1] : min[1], i & 4 ? max[2] : min[2]])
    const c = min.map((x, i) => (x + max[i]) / 2)
    return cache[tag] = { tag, meshes, pts, min, max, c, size: max.map((x, i) => x - min[i]), at: meta.pivots[tag] || c, get spread() { return this._s ||= spread(pts) } }
  }
  const join = (...tags) => { const l = tags.filter(t => has(t)).map(part); return { min: [0, 1, 2].map(i => Math.min(...l.map(p => p.min[i]))), max: [0, 1, 2].map(i => Math.max(...l.map(p => p.max[i]))) } }
  // Place a piece: turned by q about its own point, moved by d, sized by s. `on` carries it along with another piece
  const place = (tag, { at = part(tag).at, q = ONE, d = [0, 0, 0], s = [1, 1, 1], on = null } = {}) => {
    const u = moves[tag]; if (!u) return null
    u.value.compose(v3.set(at[0] + d[0], at[1] + d[1], at[2] + d[2]), q4.set(...q), k3.set(...s)).multiply(m4.makeTranslation(-at[0], -at[1], -at[2])); if (on) u.value.premultiply(on)
    return u.value
  }

  // The way a square thing slides out: its own straight edge that points most into the room, and how deep it is that way
  const slide = tag => { const p = part(tag), o = outward(p.c, ROOM), R = upright(p.pts), d = [R[0], R[2], mul(R[0], -1), mul(R[2], -1)].sort((a, b) => dot(b, o) - dot(a, o))[0]; return { p, o: d, deep: 2 * fit(p.pts, frame(d, Y)).h[0] } }

  // ---- Sparks and steam: one small pool of points
  const MAX = 240, P = { p: new Float32Array(MAX * 3), c: new Float32Array(MAX * 4), v: new Float32Array(MAX * 3), a: new Float32Array(MAX * 3), n: 0, next: 0 }
  const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.BufferAttribute(P.p, 3)); pg.setAttribute('tone', new THREE.BufferAttribute(P.c, 4))
  const dust = new THREE.Points(pg, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uPx: { value: 700 } },
    vertexShader: 'precision highp float; in vec3 position; in vec4 tone; uniform mat4 viewMatrix, projectionMatrix; uniform float uPx; out vec3 c; void main(){ vec4 e = viewMatrix * vec4(position, 1.); c = tone.rgb; gl_Position = projectionMatrix * e; gl_PointSize = tone.a > 0. ? clamp(uPx * tone.a / max(-e.z, .05), 1.5, 90.) : 0.; if (tone.a <= 0.) gl_Position = vec4(2., 2., 2., 1.); }',
    fragmentShader: 'precision highp float; in vec3 c; out vec4 o; void main(){ vec2 p = gl_PointCoord * 2. - 1.; float k = max(0., 1. - dot(p, p)); o = vec4(c * k * k, 1.); }' }))
  dust.name = 'sparks'; dust.frustumCulled = false; dust.matrixAutoUpdate = false; dust.renderOrder = 7; dust.visible = false; scene.add?.(dust)
  // a: age, life, kind (0 spark, 1 steam)
  function emit(kind, p, v, life) { const i = P.next++ % MAX; P.p.set(p, i * 3); P.v.set(v, i * 3); P.a.set([0, life, kind], i * 3); P.n = 1 }
  const spill = () => Math.random() * 2 - 1
  function motes(dt) {
    if (!P.n) { dust.visible = false; return }
    let any = 0
    for (let i = 0; i < MAX; i++) {
      const j = i * 3, l = P.a[j + 1]; if (!l) continue
      const t = P.a[j] += dt; if (t >= l) { P.a[j + 1] = 0; P.c[i * 4 + 3] = 0; continue }
      any = 1; const k = t / l, steam = P.a[j + 2]
      if (steam) { P.v[j] += spill() * dt * .25; P.v[j + 2] += spill() * dt * .25; const b = .022 * Math.sin(Math.PI * k) ** 1.5; P.c.set([b, b * .95, b * .88, .012 + .030 * k], i * 4) }
      else { P.v[j + 1] -= 1.6 * dt; const g = Math.exp(-1.8 * dt); for (let q = 0; q < 3; q++) P.v[j + q] *= g; const w = i * .618 % 1, b = (1 - k) ** 1.5 * (1.1 + 1.6 * w) * (.65 + .35 * Math.sin(t * 38 + i * 2.4)); P.c.set([b, b * (.56 - .22 * k), b * (.17 - .13 * k), (.0024 + .0042 * w * w) * (1 - .4 * k)], i * 4) }
      for (let q = 0; q < 3; q++) P.p[j + q] += P.v[j + q] * dt
    }
    P.n = any; dust.visible = !!any; pg.attributes.position.needsUpdate = pg.attributes.tone.needsUpdate = true
  }

  // ---- Registering a thing. `use` changes state and answers with a sound and a sentence
  const solids = room.solids || [], near = (a, b, k = .02) => a.min.every((x, i) => x - k < b.max[i] && a.max[i] + k > b.min[i])
  function toy(name, tags, o) {
    if (!has(...tags)) return
    const b = o.box || join(...tags), k = o.grow ?? .012, t = { name, title: o.title, group: o.group || 'Play', label: o.label, state: o.state, min: b.min.map(x => x - k), max: b.max.map(x => x + k), carry: o.carry }
    t.ignore = [...solids.filter(s => near(t, s)).map(s => s.name), ...(o.ignore || [])]
    things.push(t); act[name] = o.use; reads[name] = o.read; if (o.step) steps.push(o.step); if (o.home) homes.push(o.home); if (o.busy) busy.push(o.busy); return t
  }
  const busy = []
  // Most things go one way and back again, on a spring
  function swing(name, tags, { hz = 2.2, damp = 1, pose, on, off, ...o }) {
    if (!has(...tags)) return
    const s = new Spring(0, hz, damp); let open = false, was = NaN
    const set = v => { open = v; s.to = +v }
    toy(name, tags, { state: () => open, read: () => open, home: () => set(false), busy: () => !s.still, ...o, use: c => { set(!open); return { ...(open ? on : off || on), ...o.also?.(open, c) } }, step(dt, c) { s.step(dt, c.calm); if (s.x !== was || o.always) { was = s.x; pose(s.x, c, dt) } } })
    return s
  }

  // ---- Window, radiator, blinds
  if (has('mvSash')) {
    const p = part('mvSash'), a = p.at, z = p.max[2] - p.min[2], y = p.max[1] - p.min[1], side = Math.min(Math.abs(a[2] - p.min[2]), Math.abs(a[2] - p.max[2])) < z * .15, top = Math.min(Math.abs(a[1] - p.min[1]), Math.abs(a[1] - p.max[1])) < y * .15
    const swingIt = (ax, k) => { const at = s => add(a, qrot(qaxis(ax, k * s), sub(p.c, a)))[0]; return qaxis(ax, k * (at(1) < at(-1) ? 1 : -1)) } // opens away from the room
    const full = side ? 1.15 : top ? .62 : 0
    const sash = swing('sash', ['mvSash'], { title: 'Window', group: 'Room', hz: .75, label: () => sash.to ? 'Close the window' : 'Open the window', on: { fx: 'sash', say: 'The window is open. You can hear the street.' }, off: { fx: 'sash', say: 'Window closed' },
      pose: x => full ? place('mvSash', { q: swingIt(side ? Y : [0, 0, 1], full * x) }) : place('mvSash', { d: [0, y * .82 * x, 0] }) })
    steps.push(() => { levels.city = Math.max(0, sash.x); air.window = Math.max(0, sash.x) })
  }
  if (has('mvValve')) {
    let warm = 0
    const v = swing('valve', ['mvValve'], { title: 'Radiator valve', group: 'Room', grow: .02, hz: .9, label: () => v.to ? 'Turn the radiator off' : 'Turn the radiator on', on: { fx: 'valve', say: 'The radiator ticks as it warms up' }, off: { fx: 'valve', say: 'Radiator off' },
      pose: x => place('mvValve', { q: qaxis(Y, -4.4 * x) }) })
    // Metal ticks while it warms, quickly at first
    steps.push((dt, c) => { if (!v.to) { warm = 0; return } warm += dt; if (warm < 14 && !c.calm && Math.random() < dt * 3.2 * Math.exp(-warm / 6)) tell({ fx: 'tick', gain: .25 + Math.random() * .3, at: part('mvValve').c }) })
  }
  if (has('mvWand')) {
    let was = 0; const w = swing('wand', ['mvWand'], { title: 'Blinds wand', group: 'Lights', grow: .02, hz: 1.1, label: () => w.to ? 'Twist the blinds back' : 'Twist the blinds half shut', on: { fx: 'wand', say: 'Blinds half shut' }, off: { fx: 'wand', say: 'Blinds back as they were' },
      also: open => { if (open) { was = S.closed > .5 ? 1 : 0; return { blinds: .5 } } return { blinds: was } }, pose: x => place('mvWand', { q: qaxis(Y, x * TAU * 1.5) }) })
  }

  // ---- On the desk
  if (has('mvDeskDrawer')) { const { o, deep } = slide('mvDeskDrawer'), l = Math.min(.24, .62 * deep); const d = swing('deskDrawer', ['mvDeskDrawer'], { title: 'Desk drawer', group: 'Desk', hz: 1.3, label: () => d.to ? 'Close the drawer' : 'Open the drawer', on: { fx: 'drawer', say: 'Desk drawer open' }, off: { fx: 'drawer', say: 'Desk drawer closed' }, pose: x => place('mvDeskDrawer', { d: mul(o, l * x) }) }) }
  if (has('mvFanBlade')) {
    const ax = axle(part('mvFanBlade').pts), spin = new Spring(0, .35); let on = false, a = 0, t = 0
    toy('fan', ['mvFanBlade'], { box: join('mvFan', 'mvFanBlade'), title: 'Desk fan', group: 'Desk', label: () => on ? 'Switch the fan off' : 'Switch the fan on', state: () => on, read: () => on, home: () => { on = false; spin.to = spin.x = spin.v = a = t = 0; place('mvFan'); place('mvFanBlade') }, busy: () => on || !spin.still,
      use: () => { on = !on; spin.to = +on; return { fx: 'click', say: on ? 'The fan turns. Leaves and curtains stir.' : 'Fan off' } },
      step(dt, c) {
        spin.step(dt, c.calm); levels.fan = air.fan = spin.x; if (!spin.x && !t || c.calm) return
        a = (a + dt * 34 * spin.x) % TAU; if (on) t += dt * spin.x; const head = has('mvFan') ? place('mvFan', { q: qaxis(Y, .46 * Math.sin(t * .9)) }) : null; place('mvFanBlade', { q: qaxis(ax, a), on: head })
      } })
  }
  cradle(); alarm()
  if (has('mvMug')) {
    const p = part('mvMug'), top = add(p.c, [0, p.size[1] * .3, 0]); let t = 1, sips = 0, due = 0
    toy('mug', ['mvMug'], { title: 'Mug', group: 'Desk', label: 'Take a sip', state: () => t < 1, read: () => t < 1, home: () => { t = 1; place('mvMug') }, busy: () => t < 1, use: c => { t = c.calm ? 1 : 0; sips++; if (c.calm) return { fx: 'sip', say: 'A sip. Still warm.' }; return { fx: 'lift', say: ['A sip. Still warm.', 'Another sip', 'Nearly finished'][Math.min(2, sips - 1)] } },
      step(dt, c) {
        if (!c.calm) { due += dt * (t < 1 ? 14 : 3.2); while (due > 1) { due--; emit(1, add(now.mug || top, [spill() * .014, 0, spill() * .014]), [spill() * .008, .05 + Math.random() * .03, spill() * .008], 1.8 + Math.random()) } }
        if (t >= 1) return
        const b = t; t = Math.min(1, t + dt / 2.6); if (b < .42 && t >= .42) tell({ fx: 'sip', at: p.c }); if (b < .97 && t >= .97) tell({ fx: 'clink', gain: .5, at: p.c })
        const up = smooth(t / .36) - smooth((t - .62) / .36), tilt = smooth((t - .34) / .1) - smooth((t - .56) / .1), f = c.cam.f, close = len(sub(c.cam.p, p.c)) < 1.6, to = close ? add(add(c.cam.p, f, .30), Y, -.15) : add(p.c, [0, .16, 0])
        place('mvMug', { at: p.c, d: mul(sub(to, p.c), up), q: qaxis(unit(cross(f, Y)), .75 * tilt) }); now.mug = t < 1 ? add(top, sub(to, p.c), up) : null
      } })
  }
  if (has('mvBookOut')) { const { p, o, deep } = slide('mvBookOut'), side = cross(Y, o), l = .62 * deep; const b = swing('book', ['mvBookOut'], { title: 'Loose book', group: 'Desk', hz: 1.5, label: () => b.to ? 'Push the book back' : 'Pull the book out', on: { fx: 'book', say: 'A book slides out of the row' }, off: { fx: 'bookIn', say: 'Book back in its place' }, pose: x => place('mvBookOut', { at: add(p.c, o, -.3 * l), d: mul(o, l * x), q: qaxis(side, .16 * smooth((x - .4) / .6)) }) }) }
// The disk waits half out of its slot. Push it in and the drive reads it
  if (has('mvDisk')) { const { o, deep } = slide('mvDisk'), l = .44 * deep; const d = swing('disk', ['mvDisk'], { title: 'Floppy disk', group: 'Desk', grow: .012, hz: 2.4, label: () => d.to ? 'Eject the disk' : 'Push the disk in', on: { fx: 'floppy', say: 'The drive grinds and reads the disk' }, off: { fx: 'eject', say: 'The disk pops out' }, pose: x => place('mvDisk', { d: mul(o, -l * x) }) }) }
  if (has('mvPen')) {
    const p = part('mvPen'); let t = 1, dir = 1
    toy('pen', ['mvPen'], { title: 'Pen', group: 'Desk', grow: .02, label: 'Spin the pen', state: () => t < 1, read: () => t < 1, home: () => { t = 1; place('mvPen') }, busy: () => t < 1, use: c => { t = c.calm ? 1 : 0; dir = -dir; return { fx: 'pen', say: 'The pen spins and comes to rest where it was' } },
      step(dt) { if (t >= 1) return; t = Math.min(1, t + dt / 2.8); place('mvPen', { at: p.c, d: [0, .007 * smooth(t * 8) * smooth((1 - t) * 5), 0], q: qaxis(Y, dir * TAU * 5 * (1 - (1 - t) ** 3)) }) } })
  }
  // ---- Things you put on
  const worn = (name, tag, o) => {
    if (!has(tag)) return
    const p = part(tag), s = new Spring(0, 1.1); let on = false
    toy(name, [tag], { ...o, label: () => on ? o.off[0] : o.on[0], state: () => on, read: () => on, home: () => { on = false; s.to = 0; return { wear: [name, false] } }, busy: () => !s.still,
      use: () => { on = !on; s.to = +on; return { fx: on ? 'puton' : 'putoff', say: on ? o.on[1] : o.off[1], wear: [name, on] } },
      step(dt, c) { if (s.still && s.x === s.drawn) return; const x = s.step(dt, c.calm), k = 1 - smooth((x - .72) / .26); s.drawn = x; place(tag, { at: p.c, d: add(mul(sub(add(c.cam.p, c.cam.f, .16), p.c), smooth(x)), Y, .12 * Math.sin(Math.PI * clamp(x, 0, 1))), s: [k, k, k].map(v => Math.max(v, 1e-4)) }) } })
  }
  worn('phones', 'mvPhones', { title: 'Headphones', group: 'Desk', on: ['Put the headphones on', 'Headphones on. The room goes quiet and the music comes close.'], off: ['Take the headphones off', 'Headphones off'] })
  worn('glasses', 'mvGlasses', { title: 'Reading glasses', group: 'Room', on: ['Put the glasses on', 'Glasses on. The edges of the room soften.'], off: ['Take the glasses off', 'Glasses off'] })
  worn('cap', 'mvCap', { title: 'Cap', group: 'Room', on: ['Try the cap on', 'The cap fits. You can see its brim.'], off: ['Hang the cap up', 'Cap back in its place'] })

  // ---- Soft things: they give and spring back about the point they rest on
  const soft = (name, tag, o) => {
    if (!has(tag)) return
    const p = part(tag), s = new Spring(0, o.hz, .16), foot = [p.c[0], p.min[1], p.c[2]]
    toy(name, [tag], { ...o, state: undefined, read: () => !s.still, home: () => { s.x = s.to = s.v = 0 }, busy: () => !s.still, use: c => { if (!c.calm) s.v = o.kick; return { fx: o.fx, say: o.say } },
      step(dt, c) { if (s.still) return; const x = s.step(dt, c.calm); place(tag, { at: foot, s: [1 + x * .5, 1 - x, 1 + x * .5], q: o.nod ? qaxis([0, 0, 1], x * o.nod) : ONE }) } })
  }
  soft('teddy', 'mvTeddy', { title: 'Teddy bear', group: 'Room', label: 'Squeeze the bear', fx: 'squeak', say: 'Squeak', hz: 3.2, kick: 5, nod: .12 })
  rabbit(); wand()
  if (has('mvBin')) { const { o, deep } = slide('mvBin'), l = Math.min(.26, .72 * deep); const b = swing('bin', ['mvBin'], { title: 'Storage bin', group: 'Room', hz: 1.1, label: () => b.to ? 'Push the bin back' : 'Slide the bin out', on: { fx: 'bin', say: 'The bin slides out' }, off: { fx: 'bin', say: 'Bin back under the shelf' }, pose: x => place('mvBin', { d: mul(o, l * x) }) }) }
  if (has('mvLp')) {
    const p = part('mvLp'), n = p.spread.thin, up = unit(add(Y, n, -n[1])), h = fit(p.pts, frame(up, n)).h[0]
    const r = swing('lp', ['mvLp'], { title: 'Other record', group: 'Play', hz: 1.2, label: () => r.to ? 'Go back to the first record' : 'Pull this record up', on: { fx: 'sleeve', say: 'A second record. The music changes to it.', side: 1 }, off: { fx: 'sleeve', say: 'Back to the first record', side: 0 }, pose: x => place('mvLp', { d: mul(up, 1.05 * h * x) }) })
  }
  // The ring on the camera's lens: turned in, photos come out closer
  if (has('mvLens')) { const ax = axle(part('mvLens').pts); const r = swing('lens', ['mvLens'], { title: 'Camera lens ring', group: 'Room', grow: .004, hz: 1.6, label: () => r.to ? 'Zoom the camera out' : 'Zoom the camera in', on: { fx: 'knob', say: 'Zoomed in. The next photo comes out closer.' }, off: { fx: 'knob', say: 'Zoomed out again' }, pose: x => { api_.zoom = 1 + .8 * x; place('mvLens', { q: qaxis(ax, 1.35 * x) }) } }) }
  // The basket's lid lifts off and leans back
  if (has('mvBasketLid')) { const p = part('mvBasketLid'), o = outward(p.c, ROOM), b = swing('basket', ['mvBasketLid'], { title: 'Wool basket', group: 'Room', hz: 1.2, label: () => b.to ? 'Put the lid back' : 'Lift the lid', on: { fx: 'wicker', say: 'Three balls of wool and a pair of needles' }, off: { fx: 'wicker', say: 'Lid back on' }, pose: x => { const r = Math.abs(dot(p.size, o)) / 2, e = add([p.c[0], p.min[1], p.c[2]], o, -r); place('mvBasketLid', { at: e, d: mul(Y, .012 * Math.sin(Math.PI * clamp(x, 0, 1))), q: qaxis(cross(o, Y), 1.45 * x) }) } }) }
  lava()

  // ---- Things that obey gravity
  // A rug lies on the floor and has a little height of its own
  const mats = scene.children.filter(m => /rug/i.test(m.name || '') && m.geometry?.boundingBox).map(m => m.geometry.boundingBox), rugs = mats.map(b => ({ name: 'rug', min: [b.min.x, -.2, b.min.z], max: [b.max.x, Math.min(.03, b.max.y), b.max.z] })), under = (x, z) => rugs.reduce((h, r) => x > r.min[0] && x < r.max[0] && z > r.min[2] && z < r.max[2] ? Math.max(h, r.max[1]) : h, 0)
  const world = new World(ROOM, [...solids, ...rugs]), bodies = {}, held = { name: null, t: 0, p: null, v: [0, 0, 0], yaw: 0 }
  function loose(name, tag, { R, ball = 0, ...o }) {
    const p = part(tag), f = ball ? { c: p.c, h: null } : fit(p.pts, R), q0 = ball ? ONE : toQuat(R), b = world.add({ name, p: f.c, q: q0, h: f.h?.map(x => Math.max(x, o.least || .004)), r: ball, ...o })
    Object.assign(b, { tag, home: f.c.slice(), q0, back: conj(q0), drawn: false, size: b.reach })
    b.put = () => { b.p = b.home.slice(); b.q = b.q0.slice(); b.v = [0, 0, 0]; b.w = [0, 0, 0]; b.frame(); b.asleep = true; b.held = false; b.fly = null; b.drawn = false; b.moved = false }
    b.show = (x = [1, 1, 1]) => place(tag, { at: b.home, d: sub(b.p, b.home), q: qnorm(qmul(b.q, b.back)), s: x })
    homes.push(b.put); return bodies[name] = b
  }
  const away = b => len(sub(b.p, b.home)) > .02
  const carry = (name, tag, o, body) => { const b = loose(name, tag, body); b.toss = o.toss; b.spinUp = o.spin; b.t = toy(name, [tag], { group: 'Play', carry: true, title: o.title, label: o.label, read: () => held.name === name ? 'held' : away(b) ? 'moved' : 'home', state: undefined, use: () => grab(name, o) }); b.said = o; return b }
  function grab(name, o) { const b = bodies[name]; if (held.name) drop(); b.held = true; b.fly = null; b.moved = true; Object.assign(held, { name, p: b.p.slice(), t: 0 }); o.taken?.(b); return { fx: o.pick || 'puton', say: o.say, hold: name } }

  if (has('mvLoose')) {
    const R = upright(part('mvLoose').pts), c = part('mvLoose').c, cube = new Cube(), h = fit(part('mvLoose').pts, R).h[1], own = tiles('mvLoose', R, c, h); let turns = 0
    const paint = own ? () => own(cube) : () => { }, twist = () => { cube.turn(KEYS[Math.floor(Math.random() * 6)] + (Math.random() < .5 ? "'" : '')); turns++; paint() }
    const b = carry('loose', 'mvLoose', { title: 'Loose speedcube', label: 'Pick up the cube', say: 'You are holding a speedcube. Throw it and it scrambles.', toss: 4.6, spin: 14, taken: () => { if (!turns) { cube.scramble(); turns++; paint() } } }, { R, mass: .08, bounce: .34, grip: .42, spin: .4, onHit: (v, o, x) => { tell({ fx: 'clack', gain: clamp(v / 4, .08, 1), at: x }); if (v > 1.1) { twist(); tell({ fx: 'twist', gain: .5, at: x }) } } })
    b.scramble = () => { cube.scramble(); turns++; paint() }; b.look = () => cube.slots().join('')
  }
  if (has('mvBallKick')) {
    const p = part('mvBallKick'), b = loose('ball', 'mvBallKick', { ball: Math.max(...p.size) / 2, mass: .42, bounce: .70, grip: .6, roll: .30, spin: .1, onHit: (v, o, x) => tell({ fx: 'bounce', gain: clamp(v / 5, .05, 1), at: x }) })
    b.t = toy('ball', ['mvBallKick'], { title: 'Football', label: 'Kick the ball', read: () => !b.asleep ? 'rolling' : away(b) ? 'moved' : 'home', use: c => { let d = sub(b.p, c.cam.p); d[1] = 0; if (c.view !== 'walk' || len(d) < .05 || len(d) > 2.8) d = [.55 - b.p[0], 0, .3 - b.p[2]]; d = unit(d); kick(b, d, 3.6, 1.5); return { fx: 'kick', say: 'The ball rolls and bounces off the furniture' } } })
  }
  const kick = (b, d, v, up) => { b.v = [d[0] * v, up, d[2] * v]; b.wake(); b.moved = true }
  if (has('mvPillow')) {
    const s = part('mvPillow').spread, b = carry('pillow', 'mvPillow', { title: 'Pillow', label: 'Pick up the pillow', pick: 'soft', say: 'You are holding a pillow. Throw it somewhere soft.', toss: 4.0, spin: 3 }, { R: frame(s.long, s.thin), mass: .5, bounce: 0, grip: .9, air: .5, spin: 2.2, onHit: (v, o, x) => { tell({ fx: 'soft', gain: clamp(v / 3, .1, 1), at: x }); b.squash.v += Math.min(6, v * 1.6) } })
    b.squash = new Spring(0, 2.6, .35); b.t.group = 'Rest'
  }
  plane(); board()

  // The cube's stickers wear a real cube's colours: find which of the 54 places each point belongs to
  function tiles(tag, R, c, h) {
    const list = [], P3 = [...R.map(r => r), ...R.map(r => mul(r, -1))]
    for (const m of part(tag).meshes) {
      const a = m.geometry?.attributes?.position, k = m.geometry?.attributes?.col; if (!a || !k || /absDark/.test(m.name)) continue
      for (let i = 0; i < a.count; i++) {
        const w = [0, 1, 2].map(j => lo[j] + (hi[j] - lo[j]) * a.array[i * a.itemSize + j] / 65535), l = R.map(r => dot(r, sub(w, c)) / h), n = l.map(Math.abs), f = n.indexOf(Math.max(...n)); if (n[f] < .97) continue
        const g = l.map((x, j) => j === f ? Math.sign(x) : clamp(Math.round(x * 1.5), -1, 1)); list.push({ k, i, id: g.join() + '|' + f })
      }
    }
    if (!list.length) return null
    const rgb = [[233, 39, 34], [255, 254, 249], [0, 181, 106], [255, 112, 17], [255, 219, 22], [23, 106, 237]]
    return cube => { const at = {}; for (const s of cube.stickers) at[s.p.join() + '|' + s.n.findIndex(x => x)] = s.f; for (const { k, i, id } of list) { const c = rgb[at[id]]; if (c) k.array.set(c, i * k.itemSize) } for (const k of new Set(list.map(x => x.k))) k.needsUpdate = true }
  }

  // ---- Five steel balls on strings. Real pendulums that pass their speed along when they meet
  function cradle() {
    const tags = [0, 1, 2, 3, 4].map(i => 'mvBall' + i); if (!has(...tags)) return
    const p = tags.map(part), row = unit(sub(p[4].at, p[0].at)), ax = cross(DOWN, row), r = fit(p[2].pts, frame(row, Y)).h[0], L = Math.max(.03, p[0].at[1] - p[0].min[1] - r), gap = p.slice(1).map((q, i) => dot(sub(q.at, p[i].at), row))
    const a = [0, 0, 0, 0, 0], w = [0, 0, 0, 0, 0]; let on = false, n = 1, quiet = 0
    const calmDown = () => { on = false; a.fill(0); w.fill(0); tags.forEach(t => place(t)) }
    toy('cradle', tags, { title: "Newton's cradle", group: 'Desk', label: () => on ? 'Hold the balls still' : 'Lift a ball and let go', state: () => on, read: () => on, home: calmDown, busy: () => on,
      use: c => { if (on) { calmDown(); return { fx: 'clink', say: 'The balls hang still' } } on = true; quiet = 0; for (let i = 0; i < n; i++) a[i] = -.60; const k = n; n = n % 2 + 1; if (c.calm) { a.fill(0) } return { fx: 'clink', say: k > 1 ? 'Two balls swing in, two swing out' : 'One ball swings in, one swings out' } },
      step(dt, c) {
        if (!on || c.calm) return
        const N = Math.max(1, Math.ceil(dt * 960)), h = dt / N; let knock = 0
        for (let k = 0; k < N; k++) {
          for (let i = 0; i < 5; i++) { w[i] -= G / L * Math.sin(a[i]) * h / 2; a[i] += w[i] * h; w[i] -= G / L * Math.sin(a[i]) * h / 2 + .045 * w[i] * h }
          for (let pass = 0; pass < 4; pass++) for (let i = 0; i < 4; i++) {
            const over = L * (Math.sin(a[i]) - Math.sin(a[i + 1])); if (over < -1e-6) continue
            const v = w[i] - w[i + 1]; if (v > 0) { const e = .988, s = w[i] + w[i + 1]; w[i] = (s - e * v) / 2; w[i + 1] = (s + e * v) / 2; knock = Math.max(knock, v) }
            if (over > 0) { a[i] -= over / L / 2; a[i + 1] += over / L / 2 }
          }
        }
        if (knock > .5) tell({ fx: 'steel', gain: clamp(knock / 9, .05, .9), at: p[2].c })
        const E = a.reduce((s, x, i) => s + G / L * (1 - Math.cos(x)) + w[i] * w[i] / 2, 0); quiet = E < .05 ? quiet + dt : 0; if (quiet > 1.5) calmDown(); else tags.forEach((t, i) => place(t, { q: qaxis(ax, a[i]) }))
      } })
    api_.cradle = { a, w, L, gap, energy: () => a.reduce((s, x, i) => s + G * L * (1 - Math.cos(x)) + .5 * (L * w[i]) ** 2, 0) }
  }

  // ---- The alarm clock keeps real time, and rings
  function alarm() {
    if (!has('mvAlarm')) return
    const p = part('mvAlarm'), hands = ['mvHour', 'mvMinute'].filter(t => has(t)), c0 = p.c; let ring = 0, shown = ''
    const n = hands.length ? (() => { const d = spread(hands.flatMap(t => part(t).pts)).thin; return dot(d, sub([0, 1.2, 0], c0)) < 0 ? mul(d, -1) : d })() : outward(c0, ROOM), up = unit(add(Y, n, -n[1])), right = cross(up, n)
    const rest = Object.fromEntries(hands.map(t => { const q = part(t), l = q.spread.long, d = dot(l, sub(q.c, q.at)) < 0 ? mul(l, -1) : l; return [t, Math.atan2(dot(d, right), dot(d, up))] }))
    const show = on => { const d = new Date(), m = d.getMinutes() + d.getSeconds() / 60, H = d.getHours() % 12 + m / 60; for (const t of hands) place(t, { q: qaxis(n, -((t === 'mvHour' ? H / 12 : m / 60) * TAU - rest[t])), on }) }
    toy('alarm', ['mvAlarm'], { box: join('mvAlarm', ...hands), title: 'Alarm clock', group: 'Room', label: () => ring > 0 ? 'Stop the alarm' : 'Ring the alarm', state: () => ring > 0, read: () => ring > 0, home: () => { ring = 0; shown = '' }, busy: () => ring > 0,
      use: () => { ring = ring > 0 ? 0 : 5; const d = new Date(); return { fx: ring ? 'wind' : 'click', say: ring ? 'The alarm rings and hops about' : `Quiet. It is ${d.getHours() % 12 || 12}:${String(d.getMinutes()).padStart(2, '0')}.` } },
      step(dt, c) {
        const was = ring; ring = Math.max(0, ring - dt); levels.ring = +(ring > 0); const key = Math.floor(Date.now() / 4000) + '|' + (ring > 0)
        if (!ring && !was && key === shown) return
        shown = key; const t = ring * 24, hop = ring > 0 && !c.calm ? 1 : 0, M = place('mvAlarm', { at: [c0[0], p.min[1], c0[2]], d: [0, .006 * hop * Math.abs(Math.sin(t * 1.7)), 0], q: qmul(qaxis(n, .07 * hop * Math.sin(t * 1.7)), qaxis(Y, .05 * hop * Math.sin(t * .61))) }); show(M)
      } })
    api_.clock = { up, right, at: hands.length ? part(hands[hands.length - 1]).at : c0 }
  }

  // ---- A rabbit in a hat
  function rabbit() {
    if (!has('mvBunny')) return
    const p = part('mvBunny'), hat = has('mvHat') ? part('mvHat') : p, h = p.size[1] * .92; let t = 1; const L = 3.6
    toy('hat', ['mvBunny'], { box: join('mvHat', 'mvBunny'), title: 'Top hat', group: 'Play', label: 'Tap the hat', state: () => t < 1, read: () => t < 1, home: () => { t = 1; place('mvBunny'); place('mvHat') }, busy: () => t < 1,
      use: c => { if (t < 1) return { say: 'The rabbit is already up' }; t = 0; api_.rabbitCalm = c.calm; return { fx: 'magic', say: 'A rabbit looks out of the hat, then hides again' } },
      step(dt, c) {
        if (t >= 1) return
        if (!t && !c.calm) for (let i = 0; i < 36; i++) { const a = Math.random() * TAU, r = .5 + Math.random() * .5; emit(0, [hat.c[0], hat.max[1], hat.c[2]], [Math.cos(a) * r * .5, .7 + Math.random() * .9, Math.sin(a) * r * .5], .7 + Math.random() * .7) }
        t = Math.min(1, t + dt / L); if (c.calm) { place('mvBunny', { d: [0, t < 1 ? h : 0, 0] }); return }
        // Up with a little overshoot, a look each way, and down fast
        const u = t * L, up = u < .5 ? smooth(u / .5) * 1.06 : u < .7 ? 1.06 - .06 * smooth((u - .5) / .2) : 1 - smooth((u - 3.05) / .3), look = Math.sin(clamp((u - .9) / 1.7, 0, 1) * TAU) * .6, sniff = u > .7 && u < 3 ? .012 * Math.abs(Math.sin(u * 9)) : 0
        place('mvBunny', { at: p.c, d: [0, h * up + sniff * h, 0], q: qaxis(Y, look), s: [1 - .06 * Math.sin(up * Math.PI), 1, 1 - .06 * Math.sin(up * Math.PI)] })
        const k = Math.exp(-u * 3) * Math.sin(u * 26) * .10; place('mvHat', { at: [hat.c[0], hat.min[1], hat.c[2]], q: qaxis([0, 0, 1], k) })
      } })
  }

  // ---- The magic wand draws a loop in the air, and the lamps answer
  function wand() {
    if (!has('mvWandM')) return
    const p = part('mvWandM'), l = p.spread.long, e = Math.max(...p.pts.map(q => Math.abs(dot(sub(q, p.c), l)))), tip = add(p.c, l, (l[1] < 0 ? -1 : 1) * e); let t = 1, due = 0, done = true, lit = false
    toy('magic', ['mvWandM'], { title: 'Magic wand', group: 'Play', grow: .02, label: () => S.lamps > .5 ? 'Wave the lamps out' : 'Wave the lamps on', state: () => t < 1, read: () => lit, home: () => { t = 1; place('mvWandM') }, busy: () => t < 1,
      use: c => { lit = !lit; if (c.calm) return { fx: 'magic', toggle: 'lamps', say: 'The lamps answer the wand' }; if (t < 1) { lit = !lit; return {} } t = 0; done = false; return { fx: 'whoosh', say: 'The lamps answer the wand' } },
      step(dt) {
        if (t >= 1) return; t = Math.min(1, t + dt / 1.7); const up = smooth(t / .25) - smooth((t - .75) / .25), a = smooth((t - .15) / .55) * TAU * 1.25, d = [.10 * Math.sin(a) * up, .24 * up + .08 * (1 - Math.cos(a)) * up, .06 * Math.sin(a * 2) * up], want = qmul(qaxis([0, 0, 1], .5 * Math.sin(a) * up), qaxis([1, 0, 0], .5 * Math.cos(a) * up))
        place('mvWandM', { at: p.c, d, q: want }); const x = add(add(p.c, d), qrot(want, sub(tip, p.c)))
        due += dt * 90 * up; while (due > 1) { due--; emit(0, x, [spill() * .3, .15 + spill() * .3, spill() * .3], .5 + Math.random() * .7) }
        if (!done && t > .62) { done = true; for (let i = 0; i < 50; i++) { const v = unit([spill(), spill() + .3, spill()]); emit(0, x, mul(v, .8 + Math.random() * 1.2), .6 + Math.random() * .8) } tell({ fx: 'magic', at: p.c }); tell({ toggle: 'lamps' }) }
      } })
  }

  // ---- Lava lamp: soft wax blobs, traced through the glass
  function lava() {
    if (!live.lava?.geometry) return
    const b = live.lava.box, c = b.getCenter(new THREE.Vector3()), r = Math.min(b.max.x - b.min.x, b.max.z - b.min.z) / 2, h = (b.max.y - b.min.y) / 2, heat = { value: 0 }, flow = { value: 0 }, s = new Spring(1, .5); let on = true, ft = 40; s.to = 1
    liveMat('lava', `uniform vec3 uC; uniform vec2 uS; uniform float uHeat, uFlow, uEye;
      // The glass narrows towards its neck
      float neck(float y){ return y > -.3 ? 1. - .47 * pow((y + .3) / 1.3, 1.7) : 1. - .23 * (y + .3) * (y + .3) / .49; }
      float wax(vec3 p){ p.xz /= neck(p.y); float f = .085 / (dot(p - vec3(0., -1.12, 0.), (p - vec3(0., -1.12, 0.)) * vec3(.9, 5., .9)) + .03); for (int i = 0; i < 6; i++) { float k = float(i), s = .13 + .05 * fract(k * .37), y = sin(uFlow * s + k * 2.4) * .92; float q = .24 + .16 * fract(k * .618); vec3 d = p - vec3(.34 * sin(k * 2.1 + uFlow * .07), y, .34 * cos(k * 3.3 + uFlow * .05)); d.y *= uS.y / uS.x * (.86 + .14 * cos(uFlow * s + k * 2.4)); f += q * q / (dot(d, d) + .012); } return f; }
      void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP), D = -V; vec3 s = vec3(uS.x, uS.y, uS.x), p = (vP - uC) / s, d = D / s; float l = length(d); d /= l;
        float t = 0., hit = 0., g = 0.; vec3 q = p; for (int i = 0; i < 26; i++) { q = p + d * t; float k = neck(q.y); if (dot(q.xz, q.xz) > 1.06 * k * k && t > .1 || abs(q.y) > 1.02) break; float f = wax(q); g += f * .02; if (f > 1.) { hit = 1.; break; } t += clamp((1. - f) * .16, .03, .16); }
        vec3 liquid = mix(vec3(.62, .055, .010), vec3(.60, .13, .018), .5 + .5 * p.y) * (.55 + .5 * smoothstep(1., -1., p.y)) * 1.1, wx = vec3(0.);
        if (hit > .5) { vec2 e = vec2(.04, 0.); vec3 n = -normalize(vec3(wax(q + e.xyy) - wax(q - e.xyy), wax(q + e.yxy) - wax(q - e.yxy), wax(q + e.yyx) - wax(q - e.yyx)) + 1e-5); float under = .5 - .5 * n.y, rim = pow(1. - max(dot(n, -normalize(d)), 0.), 2.); wx = mix(vec3(.95, .10, .012), vec3(2.1, .62, .09), under * smoothstep(1.1, -1., q.y) + .25 * rim); }
        vec3 lit = mix(liquid * (.42 + g * .5), wx, hit) * uHeat, cold = mix(vec3(.17, .022, .006), vec3(.30, .06, .018), hit) * here(); float f = fres(N, V);
        o = vec4((lit * 1.25 / uEye + cold) * (1. - f) + env(reflect(-V, N), .08) * f, 1.); }`, { uC: { value: c }, uS: { value: new THREE.Vector2(r, h) }, uHeat: heat, uFlow: flow, uEye: T.uEye })
    toy('lava', ['lava'], { title: 'Lava lamp', group: 'Lights', label: () => on ? 'Turn off the lava lamp' : 'Turn on the lava lamp', state: () => on, read: () => on, home: () => { on = true; s.to = 1 }, busy: () => !s.still, use: () => { on = !on; s.to = +on; return { fx: 'click', say: on ? 'Lava lamp on' : 'Lava lamp off' } },
      step(dt, c) { heat.value = s.step(dt, c.calm); if (!c.calm) ft += dt * (.15 + .85 * s.x); flow.value = ft } })
  }

  // ---- A paper plane: lift, drag and gravity, then it lands like any light thing
  function plane() {
    if (!has('mvPlane')) return
    const p = part('mvPlane'), s = p.spread, n = s.thin[1] < 0 ? mul(s.thin, -1) : s.thin, wide = k => { const l = p.pts.filter(q => dot(sub(q, p.c), s.long) * k > s.sizes[0] * .9), m = l.map(q => dot(sub(q, p.c), s.mid)); return l.length ? Math.max(...m) - Math.min(...m) : 0 }
    const nose = wide(1) <= wide(-1) ? s.long : mul(s.long, -1), R = frame(nose, n)
    const b = carry('plane', 'mvPlane', { title: 'Paper plane', label: 'Pick up the paper plane', pick: 'paper', say: 'You are holding a paper plane. Throw it a little upwards.', toss: 4.4 }, { R, mass: .006, least: .006, bounce: .05, grip: .35, air: 2.6, spin: 5, onHit: (v, o, x) => tell({ fx: 'paper', gain: clamp(v / 2, .05, .6), at: x }) })
    b.launch = (d, v) => { b.fly = { v, yaw: Math.atan2(-d[0], -d[2]), pitch: Math.asin(clamp(d[1], -1, 1)) + .06, curl: spill() * .30, t: 0 }; b.asleep = true; b.held = false; tell({ fx: 'whoosh', gain: .5, at: b.p }) }
    const VT = 2.5, KL = G / VT ** 2, KD = KL / 5.5 // flies level at 2.5 m/s and loses a metre in five and a half
    b.glide = dt => {
      const f = b.fly, N = Math.max(1, Math.ceil(dt * 240)), h = dt / N
      for (let i = 0; i < N; i++) {
        f.t += h; f.v = Math.max(.7, f.v - (G * Math.sin(f.pitch) + KD * f.v * f.v) * h); f.pitch = clamp(f.pitch + (KL * f.v * f.v - G * Math.cos(f.pitch)) / f.v * h, -1.25, 1.1); f.pitch *= Math.exp(-.7 * h); f.yaw += f.curl * h
        const c = Math.cos(f.pitch), d = [-Math.sin(f.yaw) * c, Math.sin(f.pitch), -Math.cos(f.yaw) * c], to = add(b.p, d, f.v * h), tip = add(to, d, b.h[0] * .8)
        const side = add([0, Math.cos(f.pitch), 0], [Math.sin(f.yaw), 0, Math.cos(f.yaw)], Math.sin(f.pitch)), bank = -f.curl * .9; b.q = toQuat(frame(d, qrot(qaxis(d, bank), side))); b.frame()
        const floor = under(to[0], to[2]) + b.h[1], wall = tip.some((x, k) => k !== 1 && (x < ROOM.min[k] || x > ROOM.max[k])) || tip[1] > ROOM.max[1], hit = wall || world.blocks.some(s => s.name !== 'rug' && s !== skate && tip.every((x, k) => x > s.lo[k] && x < s.hi[k]))
        if (hit || to[1] < floor || f.t > 14) { b.fly = null; b.v = hit ? add(mul(d, -.18 * f.v), Y, -.1) : [d[0] * f.v * .8, 0, d[2] * f.v * .8]; b.w = hit ? [spill() * 3, spill() * 2, spill() * 3] : [0, 0, 0]; if (!hit) b.p[1] = Math.max(b.p[1], floor); b.wake(); tell({ fx: 'paper', gain: hit ? .8 : .35, at: b.p }); return }
        b.p = to
      }
    }
  }

  // ---- The skateboard: taken from the wall, set on its wheels, then pushed
  var skate
  function board() {
    if (!has('mvSkate')) return
    const p = part('mvSkate'), wheels = [0, 1, 2, 3].map(i => 'mvSkateW' + i).filter(t => has(t)), all = [p, ...wheels.map(part)], pts = all.flatMap(q => q.pts), s = p.spread, wc = wheels.length ? mul(wheels.reduce((v, t) => add(v, part(t).c), [0, 0, 0]), 1 / wheels.length) : null
    let n = s.thin; if (wc ? dot(n, sub(p.c, wc)) < 0 : n[1] < -.2) n = mul(n, -1)
    let l = s.long
    if (wheels.length === 4) { // The wheels say exactly how the board lies
      const w = wheels.map(t => part(t).c), mate = [1, 2, 3].sort((a, b) => len(sub(w[a], w[0])) - len(sub(w[b], w[0])))[0], rest = [1, 2, 3].filter(i => i !== mate); l = unit(sub(add(w[rest[0]], w[rest[1]]), add(w[0], w[mate]))); const m = unit(cross(l, sub(w[mate], w[0]))); n = dot(m, n) < 0 ? mul(m, -1) : m
    }
    const R0 = frame(l, n), f0 = fit(pts, R0), q0 = conj(toQuat(R0)), flat0 = n[1] > .8, radius = wheels.length ? Math.max(...part(wheels[0]).size) / 2 : .026, axleDir = R0[2], own = solids.find(s => /^skate/.test(s.name))
    const L = f0.h[0], W = f0.h[2], H = f0.h[1], inside = [ROOM.min[0], ROOM.max[0], ROOM.min[2], ROOM.max[2]]
    // The board seen from above against boxes low enough to stop it
    const low = solids.filter(s => s.min[1] < .13 && s !== own && s.max[1] > .035)
    const clear = (x, z, a) => { const c = Math.cos(a), k = Math.sin(a), d = [c, -k], e = [k, c], ex = Math.abs(c) * L + Math.abs(k) * W, ez = Math.abs(k) * L + Math.abs(c) * W; if (x - ex < inside[0] || x + ex > inside[1] || z - ez < inside[2] || z + ez > inside[3]) return false
      return !low.some(s => { const hx = (s.max[0] - s.min[0]) / 2, hz = (s.max[2] - s.min[2]) / 2, dx = x - (s.max[0] + s.min[0]) / 2, dz = z - (s.max[2] + s.min[2]) / 2; if (Math.abs(dx) > ex + hx || Math.abs(dz) > ez + hz) return false; return Math.abs(dx * d[0] + dz * d[1]) < L + Math.abs(d[0]) * hx + Math.abs(d[1]) * hz && Math.abs(dx * e[0] + dz * e[1]) < W + Math.abs(e[0]) * hx + Math.abs(e[1]) * hz }) }
    const run = (x, z, a) => { let l = 0; while (l < 4 && clear(x + Math.cos(a) * l, z - Math.sin(a) * l, a)) l += .05; return l }
    // Where to set it down: near where it stood, pointing down the longest clear run
    let spot = null; const seek = () => { let best = -1; if (flat0) { const d = R0[0]; spot = { x: f0.c[0], z: f0.c[2], a: Math.atan2(-d[2], d[0]) }; return } for (let r = .2; r < 1.6; r += .15) for (let i = 0; i < 12; i++) { const x = f0.c[0] + Math.cos(i / 12 * TAU) * r, z = f0.c[2] + Math.sin(i / 12 * TAU) * r; for (let j = 0; j < 12; j++) { const a = j / 12 * Math.PI; if (!clear(x, z, a)) continue; const l = Math.max(run(x, z, a), run(x, z, a + Math.PI)) - r * .9; if (l > best) { best = l; spot = { x, z, a } } } } if (!spot) spot = { x: f0.c[0], z: f0.c[2], a: 0 } }
    const st = { mode: 'rest', t: 0, x: 0, z: 0, a: 0, v: 0, roll: 0, gone: 0 }
    skate = block({ name: 'skate', c: f0.c.slice(), h: [L, H, W], q: toQuat(R0) }); world.blocks.push(skate)
    const ownBlock = world.blocks.find(b => b.name === own?.name)
    const poseOn = () => ({ c: [st.x, under(st.x, st.z) + H, st.z], q: toQuat([[Math.cos(st.a), 0, -Math.sin(st.a)], Y, [Math.sin(st.a), 0, Math.cos(st.a)]]) })
    const draw = (c, q) => { const M = place('mvSkate', { at: f0.c, d: sub(c, f0.c), q: qnorm(qmul(q, q0)) }); for (const t of wheels) place(t, { at: part(t).c, q: qaxis(axleDir, st.roll), on: M }); skate.c = c; skate.R = axes(q); bound(skate) }
    const take = on => { for (const [l, x] of [[solids, own], [world.blocks, ownBlock]]) { if (!x) continue; const i = l.indexOf(x); if (on && i >= 0) l.splice(i, 1); if (!on && i < 0) l.push(x) } }
    const push = v => { let d = st.a, l = run(st.x, st.z, st.a + (v < 0 ? Math.PI : 0)); if (l < .25) { const o = run(st.x, st.z, st.a + (v < 0 ? 0 : Math.PI)); if (o > l) v = -v } st.v = v }
    const t = toy('skate', ['mvSkate'], { box: join('mvSkate', ...wheels), title: 'Skateboard', label: () => st.mode === 'rest' && !flat0 ? 'Set the skateboard down' : 'Push the skateboard', read: () => st.mode === 'rest' ? 'home' : st.v ? 'rolling' : 'floor ' + st.x.toFixed(2) + ' ' + st.z.toFixed(2), busy: () => st.mode === 'lay' || !!st.v,
      home: () => { Object.assign(st, { mode: 'rest', v: 0, roll: 0 }); take(false); draw(f0.c, toQuat(R0)); track() },
      use: c => {
        if (st.mode === 'rest') { seek(); Object.assign(st, { x: spot.x, z: spot.z, a: spot.a, t: 0, v: 0 }); take(true); st.mode = flat0 ? 'floor' : 'lay'; if (!flat0) return { fx: 'puton', say: 'The skateboard is on its wheels. Use it again to push it.' } }
        const f = c.cam.f, along = f[0] * Math.cos(st.a) - f[2] * Math.sin(st.a); push(c.view === 'walk' && along < 0 ? -2.3 : 2.3); return { fx: 'roll', say: 'The skateboard rolls off across the floor' }
      },
      step(dt, c) {
        if (st.mode === 'lay') { st.t = c.calm ? 1 : Math.min(1, st.t + dt / .95); const e = poseOn(), k = smooth(st.t); draw(add(mix(f0.c, e.c, k), Y, .14 * Math.sin(Math.PI * k)), slerp(toQuat(R0), e.q, k)); if (st.t >= 1) { st.mode = 'floor'; tell({ fx: 'clack', gain: .7, at: e.c }) } track(); return }
        // Walking into it sends it off too
        if (st.mode !== 'rest' && c.walker && c.view === 'walk') { const w = c.walker, dx = st.x - w.p[0], dz = st.z - w.p[2], v = w.v[0] * Math.cos(st.a) - w.v[2] * Math.sin(st.a), l = Math.abs(dx * Math.cos(st.a) - dz * Math.sin(st.a)), o = Math.abs(dx * Math.sin(st.a) + dz * Math.cos(st.a)); if (w.p[1] < .1 && l < L + .16 && o < W + .14 && Math.abs(v) > .35 && Math.abs(st.v) < Math.abs(v) && (dx * Math.cos(st.a) - dz * Math.sin(st.a)) * v > 0) { if (!st.v) tell({ fx: 'roll', gain: .6, at: skate.c }); st.v = v * 1.25 } }
        levels.roll = st.v ? Math.min(1, Math.abs(st.v) / 2) : 0; if (!st.v) return
        let left = c.calm ? 12 : dt
        while (left > 0 && st.v) { const h = Math.min(1 / 120, left); left -= h; const v = st.v, k = Math.abs(v), nx = st.x + Math.cos(st.a) * v * h, nz = st.z - Math.sin(st.a) * v * h; if (!clear(nx, nz, st.a)) { tell({ fx: 'thud', gain: clamp(k / 2.5, .1, 1), at: skate.c }); st.v = k < .35 ? 0 : -v * .28; continue } st.x = nx; st.z = nz; st.roll -= v * h / radius; const s = k - (.32 + .12 * k) * h; st.v = s <= 0 ? 0 : Math.sign(v) * s }
        st.roll %= TAU; skate.v = c.calm ? [0, 0, 0] : [Math.cos(st.a) * st.v, 0, -Math.sin(st.a) * st.v]; const e = poseOn(); draw(e.c, e.q); track(); for (const b of world.bodies) if (!b.held && len(sub(b.p, skate.c)) < L + b.reach) b.wake()
      } })
    const track = () => { t.min = skate.lo.map(x => x - .02); t.max = skate.hi.map(x => x + .02); t.ignore = solids.filter(s => near(t, s)).map(s => s.name) }
    api_.skate = st
  }

  // ---- Carrying, throwing, kicking
  function drop(ctx) { return release(ctx, true) }
  function release(ctx, gently) {
    const b = bodies[held.name]; if (!b) return null
    held.name = null; b.held = false; const f = ctx?.cam.f || [0, 0, -1], walk = ctx?.walker ? [ctx.walker.v[0], 0, ctx.walker.v[2]] : [0, 0, 0]
    b.p = free(b, ctx?.cam.p || b.p, b.p); b.frame()
    if (gently) { b.v = add(walk, f, .3); b.w = [0, 0, 0]; b.wake(); return { say: 'You let it go' } }
    if (b.launch) { b.launch(f, b.toss); if (ctx?.calm) while (b.fly) b.glide(.1); return { say: 'The plane glides off and lands' } }
    b.v = add(add(mul(f, b.toss), Y, .9), walk); const r = unit(cross(f, Y)), k = b.spinUp || 4; b.w = [r[0] * -k + spill() * k * .4, spill() * k * .4, r[2] * -k + spill() * k * .4]; b.scramble?.(); b.wake()
    return { fx: 'whoosh', say: held.said || 'Thrown' }
  }
  // Never let go of something inside a wall or a cupboard: pull it back towards the eye
  function free(b, eye, p) {
    const bad = x => x.some((v, i) => v - b.inner < ROOM.min[i] + .002 || v + b.inner > ROOM.max[i] - .002) || world.blocks.some(s => x.every((v, i) => v > s.lo[i] - b.reach * .8 && v < s.hi[i] + b.reach * .8))
    for (let k = 0; k < 8; k++) { const x = mix(p, eye, k / 8); if (!bad(x)) return x } return eye.slice()
  }
  function carryOn(dt, c) {
    const b = bodies[held.name]; if (!b) return
    const f = c.cam.f, r = unit(cross(f, Y)), u = cross(r, f), far = .34 + b.reach * 1.5, want = free(b, c.cam.p, add(add(add(c.cam.p, f, far), r, .10 + b.reach * .55), u, -.13 - b.reach * .45))
    held.t = Math.min(1, held.t + dt / .45); const k = c.calm ? 1 : 1 - Math.exp(-dt * (7 + 26 * held.t)); b.p = add(b.p, sub(want, b.p), k)
    const yaw = Math.atan2(-f[0], -f[2]), q = b.launch ? toQuat(frame(add(f, Y, .12), u)) : qmul(qaxis(Y, yaw + .5), qaxis([1, 0, 0], .35)); b.q = slerp(b.q, q, k); b.frame(); b.show(); follow(b)
  }
  const follow = b => { const r = b.r || b.reach * .75; b.t.min = b.p.map(x => x - r - .01); b.t.max = b.p.map(x => x + r + .01); b.t.ignore = solids.filter(s => near(b.t, s)).map(s => s.name) }
  for (const b of Object.values(bodies)) { b.rest = [b.t.min, b.t.max, b.t.ignore]; const put = b.put; b.put = () => { put(); [b.t.min, b.t.max, b.t.ignore] = b.rest; place(b.tag) }; homes[homes.indexOf(put)] = b.put }

  function roam(dt, c) {
    carryOn(dt, c)
    if (c.view === 'walk' && c.walker) for (const b of world.bodies) if (!b.held && !b.fly) {
      const w = c.walker, d = [b.p[0] - w.p[0], 0, b.p[2] - w.p[2]], l = len(d), s = Math.hypot(w.v[0], w.v[2]), out = b.r || b.inner
      if (l < .19 + out && b.p[1] < w.p[1] + .7 && b.p[1] > w.p[1] - .1 && s > .25 && (d[0] * w.v[0] + d[2] * w.v[2]) > 0) { const n = l > .01 ? mul(d, 1 / l) : unit([w.v[0], 0, w.v[2]]), k = b.r ? 1.7 : 1.15; if (Math.hypot(b.v[0], b.v[2]) < s) { b.v = [n[0] * s * k, b.r ? .5 * s : .3, n[2] * s * k]; b.wake(); b.moved = true; tell({ fx: b.r ? 'kick' : 'soft', gain: clamp(s / 3, .15, .8), at: b.p }) } }
    }
    if (c.calm) world.settle(); else world.update(dt)
    for (const b of world.bodies) {
      if (b.fly) { if (c.calm) while (b.fly) b.glide(.1); else b.glide(dt); b.show(); follow(b); continue }
      if (b.held) continue
      const sq = b.squash; if (sq && !sq.still) sq.step(dt, c.calm)
      if (b.asleep && b.drawn && (!sq || sq.still)) continue
      if (!b.moved && b.asleep) continue
      b.drawn = b.asleep; const x = sq ? clamp(sq.x, -.2, .4) : 0; b.show(sq ? [1 + x * .15, 1 - x * .5, 1 + x * .15] : undefined); follow(b)
    }
  }

  // ---- The lantern hangs on its cord and swings when you touch it
  if (has('mvLantern')) { const s = new Spring(0, .55, .09); let ax = [0, 0, 1]; busy.push(() => !s.still); homes.push(() => { s.x = s.v = 0 }); api_.nudge = c => { if (c.calm) return; const f = c.cam.f, d = unit([f[0] || .01, 0, f[2]]); ax = cross(DOWN, d); s.v += .75 }; steps.push((dt, c) => { if (s.still) return; place('mvLantern', { q: qaxis(ax, s.step(dt, c.calm)) }) }) }

  // ---- Air: the fan and the open window stir the curtains and leaves
  const api = Object.assign(api_, {
    part, things, act, queue, levels, world, bodies, held, dust,
    read: n => reads[n]?.(), get busy() { return !!held.name || !!P.n || world.awake || Object.values(bodies).some(b => b.fly || b.squash && !b.squash.still) || busy.some(f => f()) },
    throwHeld: c => release(c, false), dropHeld: c => release(c, true),
    // Put every single thing back where the room had it
    tidy() { const out = []; if (held.name) { bodies[held.name].held = false; held.name = null } for (const f of homes) { const r = f(); if (r) out.push(r) } queue.length = 0; return out },
    // Where the sounds that go on come from
    spot: k => ({ city: [-2.5, 1.6, -.65], fan: has('mvFanBlade') && part('mvFanBlade').c, ring: has('mvAlarm') && part('mvAlarm').c, roll: skate?.c })[k] || [0, 1, 0],
    sway: () => 1 + 1.5 * air.fan + 1.1 * air.window,
    update(dt, c) { if (c.px) dust.material.uniforms.uPx.value = c.px * 1.6; for (const f of steps) f(dt, c); roam(dt, c); motes(dt) }
  })
  return api
}
