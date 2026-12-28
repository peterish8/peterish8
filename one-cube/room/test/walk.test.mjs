import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { Walker, BODY, pick, rayBox } from '../src/walk.js'
const room = { min: [-2.5, 0, -2.1], max: [2.5, 2.65, 2.1] }, spawn = { x: 0, z: 0, yaw: 0 }
const run = (w, secs, fps, input) => { for (let i = 0; i < secs * fps; i++) w.update(1 / fps, input) }

test('speed does not depend on frame rate', () => {
  const at = [24, 30, 60, 144, 240].map(fps => { const w = new Walker(room, [], spawn); run(w, 1, fps, { z: 1 }); return -w.p[2] })
  assert.ok(Math.max(...at) - Math.min(...at) < .03, at.join())
})
test('diagonals are no faster than straight lines', () => {
  const a = new Walker(room, [], spawn), b = new Walker(room, [], spawn)
  run(a, .7, 60, { z: 1 }); run(b, .7, 60, { z: 1, x: 1 })
  assert.ok(Math.abs(Math.hypot(a.p[0], a.p[2]) - Math.hypot(b.p[0], b.p[2])) < 1e-6)
})
test('forward follows the view, strafe is to its right', () => {
  const w = new Walker(room, [], { ...spawn, yaw: Math.PI / 2 }); run(w, .5, 60, { z: 1 }); assert.ok(w.p[0] < -.4 && Math.abs(w.p[2]) < 1e-6)
  const s = new Walker(room, [], spawn); run(s, .5, 60, { x: 1 }); assert.ok(s.p[0] > .4 && Math.abs(s.p[2]) < 1e-6)
})
test('walls and furniture stop the body, and it slides along them', () => {
  const w = new Walker(room, [{ name: 'desk', min: [-2.5, 0, -2], max: [2.5, .75, -1] }], spawn)
  run(w, 3, 60, { z: 1, x: .3 })
  assert.ok(w.p[2] >= -1 + BODY.half - 1e-3); assert.ok(w.p[0] > .5)
  run(w, 6, 60, { x: 1 }); assert.ok(Math.abs(w.p[0] - (2.5 - BODY.half)) < 1e-3)
})
test('a stalled tab does not throw you across the room', () => {
  const w = new Walker(room, [], spawn); run(w, .5, 60, { z: 1 }); const was = w.p[2]
  w.update(30, { z: 1 }); assert.ok(was - w.p[2] < .4)
})
test('letting go stops quickly, halt stops at once', () => {
  const w = new Walker(room, [], spawn); run(w, .6, 60, { z: 1 }); const z = w.p[2]
  run(w, .5, 60, {}); assert.equal(w.speed, 0); assert.ok(z - w.p[2] < .2)
  run(w, .3, 60, { x: 1 }); w.halt(); assert.equal(w.speed, 0)
})
test('jumping lands again, and onto low things', () => {
  const w = new Walker(room, [{ name: 'pouf', min: [-.5, 0, -1.4], max: [.5, .32, -.6] }], spawn)
  let top = 0
  for (let i = 0; i < 90; i++) { w.update(1 / 60, { z: 1, jump: i === 10 }); top = Math.max(top, w.p[1]) }
  assert.ok(top > .34 && top < .5, String(top))
  const g = new Walker(room, [], spawn); g.update(1 / 60, { jump: true }); run(g, 1.2, 60, {}); assert.equal(g.p[1], 0); assert.ok(g.grounded)
})
test('looking up and down is limited', () => {
  const w = new Walker(room, [], spawn); w.look(0, 9); assert.equal(w.pitch, -1.45); w.look(0, -99); assert.equal(w.pitch, 1.45)
})
test('things behind furniture or out of reach cannot be used', () => {
  const frame = { name: 'frame', min: [-.3, 1.2, -2.1], max: [.3, 2, -2.05] }, box = { name: 'wardrobe', min: [-1, 0, -1.5], max: [1, 2.4, -1] }
  const o = [0, 1.6, 0], d = [0, 0, -1]
  assert.equal(pick(o, d, [frame], [], 2.6).thing, frame)
  assert.equal(pick(o, d, [frame], [box], 2.6), null)
  assert.equal(pick([0, 1.6, 1], d, [frame], [], 2.6), null)
  assert.equal(rayBox(o, [0, 1, 0], frame.min, frame.max), Infinity)
  // A part set into something bigger wins when you point at it, whichever is listed first
  const knob = { name: 'knob', min: [-.05, 1.55, -2.09], max: [.05, 1.65, -2.06] }; for (const l of [[frame, knob], [knob, frame]]) { assert.equal(pick(o, d, l, [], 2.6).thing, knob); assert.equal(pick(o, [.1, 0, -.99], l, [], 2.6).thing, frame) }
})
const file = new URL('../baked/scene.json', import.meta.url)
test('the real room: spawn is free, and no walk from it ends inside furniture', { skip: !existsSync(file) }, async () => {
  const { colliders, SPAWN, ROOM } = await import('../src/layout.js')
  const solids = colliders(JSON.parse(readFileSync(file)).solids), w = new Walker(ROOM, solids, SPAWN)
  assert.equal(w.hits(w.p), undefined)
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647
  const seen = new Set()
  for (let i = 0; i < 6000; i++) {
    const inp = { x: Math.round(rnd() * 2 - 1), z: rnd() < .75 ? 1 : 0, sprint: rnd() < .4, jump: rnd() < .15 }
    w.look((rnd() - .5) * 2, 0)
    for (let k = 0; k < 12; k++) w.update(1 / 45, inp)
    assert.equal(w.hits([w.p[0], w.p[1] + .001, w.p[2]]), undefined, JSON.stringify(w.p))
    for (const a of [0, 2]) assert.ok(w.p[a] - BODY.half >= ROOM.min[a] - 1e-3 && w.p[a] + BODY.half <= ROOM.max[a] + 1e-3)
    seen.add(Math.round(w.p[0] * 2) + ',' + Math.round(w.p[2] * 2))
  }
  assert.ok(seen.size > 30, 'reaches most of the floor: ' + seen.size)
})
