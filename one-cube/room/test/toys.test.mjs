import test from 'node:test'
import assert from 'node:assert/strict'
import * as THREE from 'three'
import { COUNTED } from '../src/toys.js'
import { SOUNDS } from '../src/sound.js'
import { ROOM, SPAWN } from '../src/layout.js'
import { Walker, pick } from '../src/walk.js'
import { fake, LIT, PIECES } from './fake.mjs'
import { closeUp, frames, islands, pieces } from '../src/places.js'

const cam = (p = [.55, 1.6, .75], f = [0, -.2, -.98]) => ({ p, f }), ctx = (o = {}) => ({ cam: cam(), view: 'walk', walker: null, calm: false, list: false, ...o })
const run = (F, secs, o = {}, fps = 60) => { const said = []; for (let i = 0; i < Math.round(secs * fps); i++) { F.toys.update(1 / fps, { dir: null, now: i * 1000 / fps, seen: false, ...ctx(o) }); said.push(...F.toys.play.queue.splice(0)) } return said }
const at = (F, tag) => F.moves[tag].value.elements.map(x => +x.toFixed(5)).join(), IDLE = new THREE.Matrix4().elements.join()
const NEW = COUNTED.filter(c => c.needs.length)

test('the list names more than thirty separate things, each once, and says how each goes back', () => {
  assert.ok(COUNTED.length >= 40, String(COUNTED.length)); assert.equal(new Set(COUNTED.map(c => c.name)).size, COUNTED.length); for (const c of COUNTED) { assert.ok(c.title && c.does); assert.match(c.back, /^(again|time|leave|tidy)$/) }
  const F = fake(); for (const c of COUNTED) if (c.name !== 'blinds' && c.name !== 'screen') { const t = F.toys.things.find(t => t.name === c.name); assert.ok(t, c.name); assert.ok(typeof t.label === 'function' ? t.label() : t.label); assert.ok(t.title); assert.notEqual(F.toys.read(c.name), 'undefined', c.name) }
  for (const t of F.toys.things) assert.ok(t.plain || t.twin || COUNTED.some(c => c.name === t.name), t.name + ' is not counted')
})
for (const calm of [false, true]) test(`every moving piece answers, and goes back${calm ? ', with motion off' : ''}`, () => {
  for (const c of NEW) {
    const F = fake(), { toys } = F, o = { calm }; run(F, .1, o); const was = toys.read(c.name), tags = c.needs.filter(t => F.moves[t]), rest = tags.map(t => at(F, t))
    const r = toys.act[c.name](0, ctx(o)); assert.ok(r.fx ? SOUNDS.includes(r.fx) : true, c.name + ' ' + r.fx); assert.ok(r.say, c.name + ' says nothing')
    const lampsAsked = r.toggle === 'lamps'; for (const e of run(F, .35, o)) if (e.fx) assert.ok(SOUNDS.includes(e.fx), e.fx)
    if (!calm || c.back !== 'time') assert.notEqual(toys.read(c.name), was, c.name + ' did not change'); if (!calm && tags.length) assert.ok(tags.some((t, i) => at(F, t) !== rest[i]), c.name + ' did not move')
    if (c.back === 'again') { run(F, 2.5, o); toys.act[c.name](0, ctx(o)); run(F, 9, o) } else if (c.back === 'time') run(F, 7, o); else { if (r.hold) { toys.play.throwHeld(ctx(o)); run(F, 6, o); assert.equal(toys.read(c.name), 'moved', c.name) } else run(F, 9, o); toys.tidy(); run(F, .3, o) }
    assert.equal(toys.read(c.name), was, c.name + ' did not go back'); if (c.name !== 'fan') tags.forEach((t, i) => { const a = F.moves[t].value.elements, d = Math.max(...a.map((x, k) => Math.abs(x - +rest[i].split(',')[k]))); assert.ok(d < .02, `${c.name} ${t} off by ${d}`) })
    if (calm && c.name === 'magic') assert.ok(lampsAsked)
  }
})
test('a missing piece takes only its own thing away', () => {
  const count = F => F.toys.things.filter(t => !t.twin).length, all = count(fake())
  for (const c of NEW) { const F = fake({ without: c.needs }); run(F, .3); assert.ok(!F.toys.things.some(t => t.name === c.name), c.name); assert.equal(count(F), all - 1, c.name) }
  const bare = fake({ only: [] }); run(bare, 1); assert.ok(bare.toys.things.length > 20); bare.toys.tidy()
  for (const t of ['mvSkateW0', 'mvHat', 'mvFan', 'mvHour']) { const F = fake({ without: [t] }); for (const n of ['skate', 'hat', 'fan', 'alarm']) F.toys.act[n](0, ctx()); run(F, 1) }
})
test('each thing can be pointed at from somewhere you can stand', () => {
  const F = fake(), things = F.toys.things, w = new Walker(ROOM, F.room.solids, SPAWN), missed = []
  for (const c of NEW) {
    const t = things.find(t => t.name === c.name), m = t.min.map((x, i) => (x + t.max[i]) / 2); let ok = false
    for (let x = -2.2; x < 2.3 && !ok; x += .15) for (let z = -1.8; z < 1.9 && !ok; z += .15) { if (w.hits([x, .001, z])) continue; const o = [x, 1.6, z]; for (let k = 0; k < 27 && !ok; k++) { const g = [k % 3, (k / 3 | 0) % 3, k / 9 | 0], d = m.map((q, i) => q + (g[i] - 1) * .4 * (t.max[i] - t.min[i]) - o[i]), l = Math.hypot(...d); if (l < 2.6) ok = pick(o, d.map(q => q / l), things, F.room.solids, 2.7)?.thing === t } }
    if (!ok) missed.push(c.name)
  }
  assert.deepEqual(missed, [])
})
test("Newton's cradle: one in, one out, and it only ever loses energy", () => {
  const F = fake(), k = F.toys.play.cradle; F.toys.act.cradle(0, ctx()); let e = Infinity, right = 0, mid = 0, clicks = 0
  for (let i = 0; i < 60 * 3; i++) { clicks += run(F, 1 / 60).filter(q => q.fx === 'steel').length; const E = k.energy(); assert.ok(E <= e + 1e-4, i + ' ' + (E - e)); e = E; right = Math.max(right, k.a[4]); mid = Math.max(mid, Math.abs(k.a[2])) }
  assert.ok(right > .5, 'last ball swings out ' + right); assert.ok(mid < .2, 'middle stays ' + mid); assert.ok(clicks > 4)
})
test('swings look the same at 30, 60 and 144 frames a second', () => {
  const ends = [30, 60, 144].map(fps => { const F = fake(); F.toys.act.bin(0, ctx()); run(F, .3, {}, fps); return F.moves.mvBin.value.elements[14] }); assert.ok(Math.max(...ends) - Math.min(...ends) < .004, ends.join())
})
test('the alarm clock hands show the real time', () => {
  const F = fake(); run(F, .1); const d = new Date(), m = d.getMinutes() + d.getSeconds() / 60, { up, right, at } = F.toys.play.clock; let far = 0, a = 0
  for (const q of F.room.scene.children) if (q.name.startsWith('V_mvMinute:')) { const p = q.geometry.attributes.position; for (let i = 0; i < p.count; i++) { const v = new THREE.Vector3(-3 + p.getX(i) * 6, -.1 + p.getY(i) * 3, -3 + p.getZ(i) * 6).applyMatrix4(F.moves.mvMinute.value).toArray().map((x, k) => x - at[k]), x = v[0] * right[0] + v[1] * right[1] + v[2] * right[2], y = v[0] * up[0] + v[1] * up[1] + v[2] * up[2]; if (Math.hypot(x, y) > far) { far = Math.hypot(x, y); a = Math.atan2(x, y) } } }
  const off = a - m / 60 * 6.28318; assert.ok(Math.abs(Math.atan2(Math.sin(off), Math.cos(off))) < .14, a + ' ' + m)
})
test('the skateboard stands on its wheels, rolls, stops short of the furniture and never leaves the room', () => {
  for (let k = 0; k < 6; k++) {
    const F = fake(), st = F.toys.play.skate; F.toys.act.skate(0, ctx()); run(F, 1.2); const low = Math.min(...[0, 1, 2, 3].map(i => { const p = PIECES['mvSkateW' + i], b = new THREE.Box3().setFromCenterAndSize(new THREE.Vector3(...p.c), new THREE.Vector3(...p.s)).applyMatrix4(F.moves['mvSkateW' + i].value); return b.min.y })); assert.ok(Math.abs(low) < .03, 'wheels at ' + low)
    const x = st.x, z = st.z; for (let i = 0; i <= k; i++) { F.toys.act.skate(0, ctx({ view: 'room' })); run(F, 9) } assert.ok(st.v === 0); if (!k) assert.ok(Math.hypot(st.x - x, st.z - z) > .5, 'rolled ' + Math.hypot(st.x - x, st.z - z))
    const b = F.toys.play.world.blocks.find(b => b.name === 'skate'); for (const i of [0, 2]) assert.ok(b.lo[i] > ROOM.min[i] - .001 && b.hi[i] < ROOM.max[i] + .001)
  }
})
test('a ball that you walk into rolls away in front of you', () => {
  const F = fake(), b = F.toys.play.bodies.ball, p = b.p.slice(); let far = 0, w
  for (let a = 0; a < 6.28 && !w; a += .2) { const s = { x: p[0] + Math.sin(a) * .7, z: p[2] + Math.cos(a) * .7, yaw: a }, q = new Walker(ROOM, F.room.solids, s); if (!q.hits([s.x, .001, s.z])) w = q }
  for (let i = 0; i < 90; i++) { far = Math.max(far, Math.hypot(b.p[0] - p[0], b.p[2] - p[2])); w.update(1 / 60, { z: 1 }); F.toys.update(1 / 60, { dir: null, now: 0, seen: false, ...ctx({ walker: w }) }) } assert.ok(far > .3, String(far))
})
test('carry: it follows the view, is thrown forward, and never ends up inside furniture or a wall', () => {
  for (const [p, f] of [[[.55, 1.6, .75], [0, -.2, -.98]], [[2.2, 1.6, .3], [1, 0, 0]], [[-.5, 1.6, -1.1], [-.6, -.5, -.6]]]) for (const n of ['loose', 'pillow']) {
    const F = fake(), l = Math.hypot(...f), o = { cam: cam(p, f.map(x => x / l)) }; F.toys.act[n](0, ctx(o)); run(F, 1, o); const b = F.toys.play.bodies[n]; assert.equal(F.toys.read(n), 'held'); assert.ok(Math.hypot(...b.p.map((x, i) => x - p[i])) < 1.4); F.toys.play.throwHeld(ctx(o)); run(F, 8, o); assert.ok(b.asleep, n + ' still moving'); for (let i = 0; i < 3; i++) assert.ok(b.p[i] > ROOM.min[i] && b.p[i] < ROOM.max[i], n + b.p)
    for (const s of F.room.solids) assert.ok(!b.p.every((x, i) => x > s.min[i] + .01 && x < s.max[i] - .01), n + ' in ' + s.name)
  }
})
test('a thrown cube shows a real scramble: nine stickers of each colour', () => {
  const F = fake(), b = F.toys.play.bodies.loose, was = b.look(); F.toys.act.loose(0, ctx()); assert.notEqual(b.look(), was); run(F, .5); F.toys.play.throwHeld(ctx()); run(F, 5); for (let f = 0; f < 6; f++) assert.equal([...b.look()].filter(x => +x === f).length, 9)
  const seen = new Set(); for (const m of F.room.scene.children) if (m.name.startsWith('V_mvLoose:')) { const c = m.geometry.attributes.col.array; for (let i = 0; i < c.length; i += 4) seen.add(c.slice(i, i + 3).join()) } assert.ok(seen.size >= 6 && seen.size <= 7, [...seen].join(' '))
})
test('the paper plane glides across the room before it lands', () => {
  let far = 0; for (let k = 0; k < 8; k++) { const F = fake(), o = { cam: cam([1.0, 1.6, .75], [-.96, .1, -.2]) }; F.toys.act.plane(0, ctx(o)); run(F, .6, o); const b = F.toys.play.bodies.plane, x = b.p.slice(); F.toys.play.throwHeld(ctx(o)); let t = 0; while (b.fly && t < 10) { run(F, .1, o); t += .1 } run(F, 6, o); assert.ok(b.asleep); far = Math.max(far, Math.hypot(b.p[0] - x[0], b.p[2] - x[2])); for (let i = 0; i < 3; i++) assert.ok(b.p[i] > ROOM.min[i] - .01 && b.p[i] < ROOM.max[i] + .01) } assert.ok(far > 1.8, String(far))
})
test('motion off: nothing keeps moving by itself, and thrown things land at once', () => {
  const F = fake(), o = { calm: true }; for (const c of NEW) { const r = F.toys.act[c.name](0, ctx(o)); if (r.hold) F.toys.play.throwHeld(ctx(o)) } run(F, .1, o); const all = () => Object.keys(F.moves).filter(t => !/Alarm|Hour|Minute/.test(t)).map(t => at(F, t)).join('|'), a = all(); run(F, 1, o); assert.equal(all(), a); assert.equal(F.room.shared.uSway.value, 0)
})
test('tidy puts every piece back exactly', () => {
  const F = fake(); run(F, .05); const all = () => Object.keys(F.moves).filter(t => !/Alarm|Hour|Minute/.test(t)).map(t => at(F, t)), a = all(); for (const c of NEW) { const r = F.toys.act[c.name](0, ctx()); if (r.hold) F.toys.play.throwHeld(ctx()) } run(F, 2); F.toys.tidy(); run(F, 6); const b = all(); a.forEach((x, i) => { const p = x.split(','), q = b[i].split(','); assert.ok(p.every((v, k) => Math.abs(v - q[k]) < .002), Object.keys(F.moves)[i] + '\n' + x + '\n' + b[i]) })
})
test('the needle comes down on the outer groove, whichever side the arm is on', () => {
  const F = fake(), C = F.toys.play.part('mvPlatter').at, pts = F.toys.play.part('mvArm').pts, A = F.toys.play.part('mvArm').at, tip = pts.reduce((b, p) => Math.hypot(p[0] - A[0], p[2] - A[2]) > Math.hypot(b[0] - A[0], b[2] - A[2]) ? p : b), r = () => { const v = new THREE.Vector3(...tip).applyMatrix4(F.moves.mvArm.value); return Math.hypot(v.x - C[0], v.z - C[2]) }
  run(F, .1); const rest = r(); F.toys.act.record(); run(F, 2); assert.ok(Math.abs(r() - .142) < .003, String(r())); assert.ok(rest > .15, 'rests clear of the record ' + rest); F.toys.act.record(); run(F, 2); assert.ok(Math.abs(r() - rest) < .001)
})
test('every box and every place to stand comes from the model: move a piece and they follow, take it away and they go', () => {
  const a = fake({ model: null }), by = (F, n) => F.toys.things.find(t => t.name === n), mid = b => b.min.map((x, i) => (x + b.max[i]) / 2)
  for (const [tag, name, place] of [['timer', 'timer', 'timer'], ['card', 'cards', 'cards'], ['arcade', null, 'arcade'], ['globe', 'lamp:bed'], ['ledHalo', 'lamp:halo', 'wall']]) {
    const was = LIT[tag].c; LIT[tag].c = was.map((x, i) => x + [-.05, .04, 0][i]); const b = fake({ model: null }); LIT[tag].c = was; const c = fake({ model: null, without: [tag] })
    if (name) { const p = mid(by(a, name)), q = mid(by(b, name)); assert.ok(Math.abs(q[0] - p[0] + .05) < .011 && q[1] > p[1], name); assert.equal(by(c, name), undefined, name + ' without its piece') }
    if (place) { assert.ok(Math.abs(b.toys.places[place].c[0] - a.toys.places[place].c[0] + .05) < .011, place); assert.equal(c.toys.places[place], undefined) }
  }
})
test('one mesh with several strips of light becomes several things to point at', () => {
  const line = (x0, x1, y, z) => Array.from({ length: 40 }, (_, i) => [x0 + (x1 - x0) * i / 39, y, z]), l = islands([...line(-2.3, -.5, 1.6, -1.95), ...line(-2.3, -.5, 2.02, -1.95), ...line(.5, 2.4, 1.2, 1.9)]); assert.equal(l.length, 3); assert.ok(l.every(b => b.max[0] - b.min[0] > 1.7 && b.max[1] - b.min[1] < .01))
})
test('a close look is always from inside the room with nothing in the way', () => {
  const F = fake(); let n = 0; for (const t of F.toys.things) if (t.near) { const p = F.toys.places[t.near]; assert.ok(p, t.name); n++; const far = Math.max(p.h / .66, p.w / .9), e = p.c.map((x, i) => x + p.n[i] * far); for (let i = 0; i < 3; i++) assert.ok(e[i] > ROOM.min[i] && e[i] < ROOM.max[i], t.name + ' ' + e); for (const s of F.room.solids) assert.ok(!e.every((x, i) => x > s.min[i] && x < s.max[i]), t.name + ' inside ' + s.name) } assert.ok(n >= 7, 'only ' + n)
  assert.equal(closeUp({ min: [0, 1, 0], max: [.1, 1.1, .1] }, [{ name: 'box', min: [-2, 0, -2], max: [2, 2.6, 2] }]), null)
})
test('the wall list: good entries become things, broken ones and unsafe links are left out', () => {
  const good = { id: 'a', title: 'A', kind: 'poster', centre: [2.48, 1.8, -1], facing: [-1, 0, 0], size: [.4, .6], description: 'One line.' }, l = pieces([good, { ...good, id: 'b', link: 'javascript:alert(1)' }, { ...good, id: 'c', link: 'https://example.com/x', linkLabel: 'Open it' }, { ...good, id: 'd', centre: 'here' }, { title: 'no id' }], [{ name: 'bed', min: [1, 0, -2], max: [2.45, .6, 0] }])
  assert.deepEqual(l.map(t => t.name), ['piece:a', 'piece:b', 'piece:c']); assert.equal(l[1].link, ''); assert.equal(l[2].linkLabel, 'Open official page'); assert.equal(l[2].where, 'Open it'); assert.deepEqual(l[0].spot.n.map(x => x + 0), [-1, 0, 0]); assert.ok(l[0].max[0] - l[0].min[0] < .05 && Math.abs(l[0].max[2] - l[0].min[2] - .4) < 1e-9); for (const none of [undefined, null, [], {}]) assert.deepEqual(pieces(none, []), [])
})
test('each small frame is matched to its project by the part of the picture sheet it shows', () => {
  const P = [], U = [], where = i => [.6 + i * .13, 1.3, 1.9]; for (const i of [5, 0, 11, 2]) { const [x, y, z] = where(i), c = i % 4, r = i >> 2, q = [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]; for (const [a, b] of q) { P.push(((x + a * .1) + 3) / 6, ((y + b * .1) + .1) / 3, (z + 3) / 6); U.push((c + a) / 4, 1 - (r + 1 - b) / 3) } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(P), 3)); g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(U), 2)); const list = Array.from({ length: 12 }, (_, i) => ({ id: 'p' + i, name: 'P' + i })), l = frames({ geometry: g }, [-3, -.1, -3], [3, 2.9, 3], list, [])
  assert.deepEqual(l.map(t => t.project), ['p0', 'p2', 'p5', 'p11']); for (const t of l) assert.ok(Math.abs((t.min[0] + t.max[0]) / 2 - where(+t.project.slice(1))[0] - .05) < .001, t.project); assert.deepEqual(frames(undefined, [], [], list, []), [])
})
