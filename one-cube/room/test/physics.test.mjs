import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { World, Body, STEP, block, bound, qaxis, unit, len, axes } from '../src/physics.js'
import { ROOM, colliders } from '../src/layout.js'
const room = { min: [-2.5, 0, -2.1], max: [2.5, 2.65, 2.1] }
const ball = o => ({ r: .11, mass: .43, bounce: .72, grip: .6, roll: .35, ...o }), box = o => ({ h: [.0285, .0285, .0285], mass: .08, bounce: .32, grip: .45, ...o })
const go = (w, b, v, s = [0, 0, 0]) => { b.v = v.slice(); b.w = s.slice(); b.wake(); return b }, rnd = seed => () => (seed = seed * 16807 % 2147483647) / 2147483647
const depth = (b, s) => { // how far the middle of the body is inside a box
  return Math.min(...[0, 1, 2].map(i => Math.min(b.p[i] - s.min[i], s.max[i] - b.p[i])))
}

test('a dropped ball bounces lower each time and ends asleep on the floor', () => {
  const w = new World(room, []), b = go(w, w.add(ball({ p: [0, 1.5, 0] })), [0, 0, 0]); let tops = [], up = 0, last = 0
  for (let i = 0; i < 240 * 14 && !b.asleep; i++) { w.step(STEP); if (last > 0 && b.v[1] <= 0) tops.push(b.p[1]); last = b.v[1]; up = Math.max(up, b.p[1]) }
  assert.ok(tops.length > 4); assert.ok(up <= 1.5 + 1e-6); for (let i = 1; i < tops.length; i++) assert.ok(tops[i] < tops[i - 1] + 1e-4, tops.join())
  assert.ok(b.asleep); assert.ok(Math.abs(b.p[1] - .11) < .002, String(b.p[1]))
})
test('free fall follows the exact arc, whatever the frame rate', () => {
  const ends = [24, 60, 144].map(fps => { const w = new World(room, []), b = go(w, w.add(ball({ p: [-1, 1, 0] })), [2, 2, 0]); for (let i = 0; i < fps / 2; i++) w.update(1 / fps); return b.p })
  for (const p of ends) { assert.ok(Math.abs(p[0]) < .03, p.join()); assert.ok(Math.abs(p[1] - (1 + 1 - 9.81 / 8)) < .03, p.join()) }
  const w = new World(room, []), b = go(w, w.add(ball({ p: [0, 1, 0] })), [0, 2, 0]), e = b.energy; for (let i = 0; i < 60; i++) w.step(STEP); assert.ok(Math.abs(b.energy - e) < 1e-9)
})
test('energy never grows: 60 throws of balls and boxes about a furnished room', () => {
  const r = rnd(11), solids = [{ name: 'table', min: [-1, .5, -1], max: [1, .6, 0] }, { name: 'post', min: [.6, 0, .6], max: [.8, 1.2, .8] }, { name: 'block', min: [-1.6, 0, .4], max: [-1, .4, 1] }]
  let worst = 0
  for (let k = 0; k < 60; k++) {
    const w = new World(room, solids), h = [.02 + r() * .1, .02 + r() * .05, .02 + r() * .12], b = w.add(k % 2 ? ball({ p: [0, 1.4, .3] }) : box({ p: [0, 1.4, .3], h, bounce: r() * .6, q: qaxis(unit([r(), r(), r() + .1]), r() * 6) }))
    go(w, b, [r() * 10 - 5, r() * 6 - 2, r() * 10 - 5], [r() * 30 - 15, r() * 30 - 15, r() * 30 - 15]); let e = b.energy
    for (let i = 0; i < 240 * 5 && !b.asleep; i++) { w.step(STEP); worst = Math.max(worst, (b.energy - e) / b.mass); e = b.energy }
  }
  // Pushing two touching things apart may lift one by a fraction of a millimetre
  assert.ok(worst < .01, 'worst single step ' + worst + ' J/kg')
})
test('nothing gets through anything, even thrown hard at a thin board', () => {
  const r = rnd(5), thin = [{ name: 'board', min: [.9, 0, -2.1], max: [.905, 2.65, 2.1] }]
  for (let k = 0; k < 80; k++) {
    const w = new World(room, thin), b = w.add(k % 2 ? ball({ r: .03 + r() * .08, p: [-1 + r(), .5 + r(), r() - .5] }) : box({ p: [-1 + r(), .5 + r(), r() - .5], q: qaxis(unit([r(), r(), 1]), r() * 6) }))
    go(w, b, [8 + r() * 30, r() * 6 - 3, r() * 6 - 3], [r() * 40, r() * 40, r() * 40])
    for (let i = 0; i < 240 * 2 && !b.asleep; i++) { w.step(STEP); assert.ok(b.p[0] < .9 + 1e-3, k + ' ' + b.p); assert.ok(b.p[1] > 0) }
  }
})
test('a cube lies flat on a table, a ball rolls to a stop, and both fall asleep', () => {
  const w = new World(room, [{ name: 'table', min: [-.5, .4, -.5], max: [.5, .5, .5] }]), c = go(w, w.add(box({ p: [0, .9, 0], q: qaxis(unit([1, .3, .2]), .7) })), [.2, 0, .1]), b = go(w, w.add(ball({ p: [1.5, .11, 1] })), [-1.2, 0, 0])
  for (let i = 0; i < 240 * 12 && w.awake; i++) w.step(STEP)
  assert.ok(c.asleep && b.asleep); assert.ok(Math.abs(c.p[1] - .5285) < .002, String(c.p[1])); assert.ok(Math.max(...axes(c.q).map(a => Math.abs(a[1]))) > .9995); assert.ok(b.p[0] < 1.2 && Math.abs(b.p[1] - .11) < .002)
  const at = c.p.join(); for (let i = 0; i < 500; i++) w.step(STEP); assert.equal(c.p.join(), at); assert.equal(w.awake, false)
})
test('three cubes stack and stay, and a hit wakes them', () => {
  const w = new World(room, []), s = [0, 1, 2].map(i => go(w, w.add(box({ p: [i * .003, .0285 + i * .0572, 0], bounce: .1 })), [0, 0, 0]))
  for (let i = 0; i < 240 * 6 && w.awake; i++) w.step(STEP)
  assert.ok(!w.awake); assert.ok(Math.abs(s[2].p[1] - .1425) < .004, String(s[2].p[1])); const b = go(w, w.add(ball({ p: [-1, .11, 0] })), [4, 0, 0]); for (let i = 0; i < 240; i++) w.step(STEP); assert.ok(len([s[0].p[0], 0, s[0].p[2]]) > .1); assert.ok(b.p[0] > -.6)
})
test('a rolling ball knocks another, and together they keep their momentum', () => {
  const w = new World(room, []), a = go(w, w.add(ball({ p: [-.5, 1.2, 0], roll: 0 })), [3, 0, 0]), b = go(w, w.add(ball({ p: [0, 1.2, 0], roll: 0 })), [0, 0, 0]); for (let i = 0; i < 60; i++) w.step(STEP)
  assert.ok(b.v[0] > 2); assert.ok(Math.abs(a.v[0] + b.v[0] - 3) < 1e-6)
})
test('friction makes a sliding ball roll', () => {
  const w = new World(room, []), b = go(w, w.add(ball({ p: [-2, .1095, 0], roll: 0 })), [2, 0, 0]); for (let i = 0; i < 240 * 1.2; i++) w.step(STEP); assert.ok(Math.abs(b.v[0] + b.w[2] * .11) < .02, b.v[0] + ' ' + b.w[2]); assert.ok(Math.abs(b.v[0] - 10 / 7) < .08, String(b.v[0]))
})
test('something moving by itself pushes what is in its way', () => {
  const w = new World(room, []), s = block({ name: 'skate', c: [-1, .06, 0], h: [.4, .05, .1], q: qaxis([0, 1, 0], .3) }); w.blocks.push(s); const b = w.add(box({ p: [-.3, .0285, .1] })); b.wake(); s.v = [1.5, 0, 0]
  for (let i = 0; i < 240 * .8; i++) { s.c = [s.c[0] + 1.5 * STEP, .06, 0]; bound(s); w.step(STEP) } assert.ok(len([b.p[0] + .3, 0, b.p[2] - .1]) > .12, b.p.join()); assert.ok(Math.abs((b.p[0] - s.c[0]) * Math.sin(.3) + (b.p[2]) * Math.cos(.3)) > .12)
})
test('settling at once ends at rest, clear of everything', () => {
  const w = new World(room, [{ name: 'table', min: [-1, .5, -1], max: [1, .6, 0] }]), b = go(w, w.add(ball({ p: [0, 1.5, 1] })), [1, 3, -4]); w.settle(); assert.ok(b.asleep); assert.ok(b.p[1] > .108)
})
const file = new URL('../baked/scene.json', import.meta.url)
test('the real room: 200 throws from the walkway all end asleep outside the furniture', { skip: !existsSync(file) }, () => {
  const solids = colliders(JSON.parse(readFileSync(file)).solids), r = rnd(3); let up = 0
  for (let k = 0; k < 200; k++) {
    const w = new World(ROOM, solids), p = [.3 + r() * .6, 1.2 + r() * .3, .3 + r() * .4]; if (solids.some(s => p.every((x, i) => x > s.min[i] - .12 && x < s.max[i] + .12))) continue
    const b = go(w, w.add(k % 2 ? ball({ p }) : box({ p })), [r() * 14 - 7, r() * 5 - 1, r() * 14 - 7], [r() * 20, r() * 20, r() * 20]); w.settle(20)
    for (const s of solids) assert.ok(depth(b, s) < b.inner * .2, k + ' in ' + s.name + ' ' + b.p); for (let i = 0; i < 3; i++) assert.ok(b.p[i] > ROOM.min[i] && b.p[i] < ROOM.max[i])
    if (b.p[1] > .3) up++
  }
  assert.ok(up > 0, 'some stay on top of things')
})
