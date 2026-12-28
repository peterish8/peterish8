import test from 'node:test'
import assert from 'node:assert/strict'
import { Claim, GW, GH, HELD, OPEN, TRAIL } from '../src/claim.js'
import { Input } from '../src/input.js'
const still = g => { g.foes = [{ x: 5, y: 5, vx: 0, vy: 0 }]; g.rand = () => .5; return g }, go = (g, d, n) => { let e; for (let i = 0; i < n; i++) e = g.step(d, 0) || e; return e }

test('fencing off a corner claims the side the shade is not on', () => {
  const g = still(new Claim()); g.x = GW - 11; g.y = GH - 1; const was = g.claimed
  assert.equal(go(g, 'u', 1), 'out'); assert.equal(g.at(g.x, g.y), TRAIL); go(g, 'u', 9); assert.equal(go(g, 'r', 10), 'claim')
  assert.ok(g.claimed > was); assert.equal(g.at(GW - 5, GH - 4), HELD); assert.equal(g.at(10, 10), OPEN); assert.equal(g.trail.length, 0); assert.ok(g.score > 0)
})
test('a shade that touches the line costs a life and clears it', () => {
  const g = still(new Claim()); g.x = 20; g.y = GH - 1; go(g, 'u', 8); g.foes[0] = { x: 20, y: GH - 5, vx: 0, vy: 0 }
  assert.equal(g.step(null, 0), 'hurt'); assert.equal(g.lives, 2); assert.equal(g.g.includes(TRAIL), false); assert.equal(g.at(g.x, g.y), HELD)
})
test('three lives, then the game is over until it is started again', () => {
  const g = still(new Claim()); for (let i = 0; i < 3; i++) { g.x = 20; g.y = GH - 1; go(g, 'u', 4); g.foes[0] = { x: 20, y: GH - 3, vx: 0, vy: 0 }; g.step(null, 0) }
  assert.equal(g.over, true); assert.equal(g.update(1, 'u'), null); g.start(); assert.equal(g.lives, 3)
})
test('claiming most of the board wins the level', () => {
  const g = still(new Claim()); g.x = 12; g.y = GH - 1; assert.equal(go(g, 'u', GH), 'level'); assert.ok(g.claimed >= .72); g.update(2, null); assert.equal(g.level, 2); assert.equal(g.foes.length, 2)
})
test('it can play itself for ten minutes without leaving the board', () => {
  const g = new Claim(3); for (let i = 0; i < 36000; i++) { g.demo(1 / 60); assert.ok(g.x >= 0 && g.x < GW && g.y >= 0 && g.y < GH); for (const f of g.foes) assert.ok(f.x > -1 && f.x < GW && f.y > -1 && f.y < GH) }
  assert.ok(g.best > 0)
})
test('the arcade stick has four ways and the newer turn wins', () => {
  const i = new Input(); assert.equal(i.way(null), null); i.key('ArrowLeft', true); assert.equal(i.way(null), 'l'); i.key('KeyW', true); assert.equal(i.way('l'), 'u'); assert.equal(i.way('u'), 'l'); i.releaseAll()
  i.touchStart(1, 300, 20, 390, 844, 0, true); i.touchMove(1, 300, 60); assert.equal(i.way(null), 'd')
})
