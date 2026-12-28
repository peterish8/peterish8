import test from 'node:test'
import assert from 'node:assert/strict'
import { Input } from '../src/input.js'
test('keys add up, cancel out and let go', () => {
  const i = new Input(); i.key('KeyW', true); i.key('KeyD', true); assert.deepEqual([i.state().x, i.state().z], [1, 1])
  i.key('KeyS', true); assert.equal(i.state().z, 0); i.key('KeyS', false); i.key('ArrowUp', true); assert.equal(i.state().z, 1)
  assert.equal(i.key('KeyP', true), false); i.releaseAll(); assert.equal(i.active, false)
})
test('two fingers steer and look at the same time', () => {
  const i = new Input(); i.touchStart(1, 60, 600, 390, 800, 0); i.touchStart(2, 300, 400, 390, 800, 0)
  i.touchMove(1, 60, 572); const l = i.touchMove(2, 330, 400); assert.equal(l.dx, 30); assert.ok(i.state().z > .4 && i.state().z < .6)
  i.touchMove(1, 60, 300); assert.ok(Math.abs(i.state().z - 1) < 1e-9); assert.equal(i.state().sprint, true)
  i.touchEnd(1, 900); assert.equal(i.active, false); assert.equal(i.touchMove(2, 340, 400).dx, 10)
})
test('a cancelled touch stops at once and is not a tap; a short still touch is', () => {
  const i = new Input(); i.touchStart(5, 50, 700, 390, 800, 0); i.touchMove(5, 90, 700); assert.ok(i.active)
  assert.equal(i.touchEnd(5, 100, true), false); assert.equal(i.active, false)
  i.touchStart(6, 300, 300, 390, 800, 0); assert.equal(i.touchEnd(6, 120), true)
  i.touchStart(7, 300, 300, 390, 800, 0); assert.equal(i.touchEnd(7, 900), false)
})
test('a second finger on the left does not steal the stick', () => {
  const i = new Input(); i.touchStart(1, 60, 600, 390, 800, 0); i.touchStart(2, 80, 620, 390, 800, 0)
  i.touchMove(1, 60, 540); i.touchEnd(2, 900); assert.ok(i.state().z > .9)
})
