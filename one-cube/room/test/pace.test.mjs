// The step-down when frames take too long.
import test from 'node:test'
import assert from 'node:assert/strict'
import { makePace } from '../src/pace.js'
// A made-up machine: frame time falls with the picture's area and with each level given up
const machine = (full, fixed = 4, floor = 16.7) => ({ scale: 1, level: 0, ms() { return Math.max(floor, fixed + (full - fixed) * this.scale ** 2 * [1, .85, .65][this.level]) } })
const run = (m, frames, pace = makePace()) => { let changes = 0; for (let i = 0; i < frames; i++) { const s = pace.frame(m.ms()); if (s) { Object.assign(m, s); changes++ } } return { pace, changes } }

test('a fast machine keeps everything', () => { const m = machine(9), { changes } = run(m, 5000); assert.equal(changes, 0); assert.equal(m.scale, 1) })
test('a slow one steps down until it is smooth, and stays there', () => {
  const m = machine(60), { changes } = run(m, 1500); assert.ok(m.ms() < 24, m.ms() + ' ms'); assert.ok(changes <= 4)
  const { changes: later } = run(m, 20000, makePace()); assert.ok(later <= 1)
})
test('it does not swing up and down for ever', () => { const m = machine(27), { changes } = run(m, 60000); assert.ok(changes <= 9, changes + ' changes'); assert.ok(m.ms() < 24) })
test('it gives detail back when the load goes away', () => { const m = machine(40), pace = makePace(); run(m, 1000, pace); assert.ok(m.scale < 1); const n = machine(8); Object.assign(n, { scale: m.scale, level: m.level }); run(n, 12000, pace); assert.ok(n.scale > m.scale) })
test('one hitch, a hidden tab and nonsense change nothing', () => { const p = makePace(); for (let i = 0; i < 400; i++) assert.equal(p.frame(i % 50 === 7 ? 180 : i % 90 === 3 ? 4000 : i % 70 === 1 ? NaN : 16.7), null) })
test('a very slow machine takes big steps and ends at the bottom', () => { const m = machine(200, 60), { pace } = run(m, 400); assert.equal(pace.step, 5); assert.equal(m.scale, .5); assert.equal(m.level, 2) })
