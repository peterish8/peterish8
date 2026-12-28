import test from 'node:test'
import assert from 'node:assert/strict'
import { Hop, DT, AIR, PEAK, KINDS, TUCKED, WIDTH, AT } from '../src/hop.js'

// Plays by looking at what is coming, and is late or early by `off` seconds
function bot(g, off = 0) {
  const v = g.speed, a = g.things.find(t => t.x + t.w - .07 > g.dist + .14 - .001); if (!a) return {}
  if (a.lo > 0 && a.lo < .8) return { tuck: a.x - g.dist - 1 < v * (.12 - off) }
  // Things standing together are cleared in one hop
  const end = Math.max(...g.things.filter(t => t.x < a.x + a.w + 1.2 && t.x >= a.x).map(t => t.x + t.w)), mid = (a.x + end) / 2 - g.dist - .5
  return { hop: g.air ? g.vy > 0 : mid <= v * (AIR / 2 - off) }
}
const play = (seed, secs, off) => { const g = new Hop(seed); for (let i = 0; i < secs / DT && !g.over; i++) g.step(bot(g, off)); return g }

test('a careful player can go on for ten minutes, whatever the seed', () => {
  for (let s = 1; s <= 12; s++) { const g = play(s * 7919, 600); assert.equal(g.over, false, `seed ${s}: ${g.hit} at ${g.t.toFixed(1)} s`); assert.ok(g.solves > 3) }
})
test('being a little early or late is forgiven', () => {
  for (const off of [-.045, .045]) for (let s = 1; s <= 8; s++) { const g = play(s * 104729, 300, off); assert.equal(g.over, false, `off ${off} seed ${s}: ${g.hit} at ${g.t.toFixed(1)} s`) }
})
test('doing nothing ends the run soon, but not before the first thing can be seen', () => {
  for (let s = 1; s < 40; s++) { const g = new Hop(s); while (!g.over) g.step({}); assert.ok(g.t > 1.4 && g.t < 8, String(g.t)); assert.ok(KINDS[g.hit]); assert.equal(g.best, g.score); assert.deepEqual(g.step({ hop: true }), []) }
})
test('the same seed and keys give the same run, another seed another run', () => {
  const f = s => { const g = play(s, 90); return JSON.stringify([g.score, g.things, g.bits, g.y, g.dist]) }
  assert.equal(f(5), f(5)); assert.notEqual(f(5), f(6))
})
test('a tap hops low, holding hops high, Down brings the cube back sooner', () => {
  const fly = f => { const g = new Hop(1); g.things = []; g.next = 1e9; let top = 0, n = 0; do { g.step(f(n++, g)); top = Math.max(top, g.y) } while (g.air); return [top, n * DT] }
  const low = fly(n => ({ hop: n < 3 })), high = fly(() => ({ hop: true })), drop = fly(n => ({ hop: n < 30, tuck: n > 30 }))
  assert.ok(low[0] > .9 && low[0] < 1.4, String(low)); assert.ok(Math.abs(high[0] - PEAK) < .12); assert.ok(drop[1] < high[1] - .1); assert.ok(high[0] > KINDS.pencils.hi + .5)
})
test('each hop is a quarter turn that ends flat, and holding the key does not hop again', () => {
  const g = new Hop(1); g.things = []; g.next = 1e9; let last = 0, hops = 0
  for (let i = 0; i < 400; i++) { hops += g.step({ hop: true }).includes('hop'); assert.ok(g.turned >= last - 1e-9 && g.turned - last < .08, `jump from ${last} to ${g.turned}`); last = g.turned }
  assert.equal(hops, 1); assert.equal(g.turned, 1)
})
test('a hop pressed just before landing still counts', () => {
  const g = new Hop(1); g.things = []; g.next = 1e9; g.step({ hop: true }); while (!(g.vy < 0 && g.y < .25)) g.step({}); let n = 0
  g.step({ hop: true }); for (let i = 0; i < 20; i++) n += g.step({ hop: true }).includes('hop'); assert.equal(n, 1)
})
test('hanging things need a tuck, and touching the edge of something is not a crash', () => {
  const near = (kind, keys, x = 0) => { const g = new Hop(1); g.bits = []; g.next = 1e9; g.things = [{ kind, x: g.dist + 3 + x, ...KINDS[kind] }]; for (let i = 0; i < 120 && !g.over; i++) g.step(keys); return g.over }
  assert.equal(near('lamp', {}), true); assert.equal(near('lamp', { tuck: true }), false); assert.equal(near('plane', { tuck: true }), false); assert.equal(near('eraser', { tuck: true }), true); assert.ok(TUCKED - .1 < KINDS.lamp.lo)
})
test('nine stickers finish a face: bonus, slow motion, and six faces solve the cube', () => {
  const g = new Hop(1); g.things = []; g.next = 1e9; const ev = []
  for (let n = 0; n < 54; n++) { g.bits = [{ x: g.dist + .55, y: .5, on: true }]; const was = g.score; const e = g.step({}); ev.push(...e); assert.ok(g.score >= was + (e.includes('solved') ? 610 : e.includes('face') ? 110 : 10)); if (e.includes('face')) assert.ok(g.slow > 0) }
  assert.deepEqual([ev.filter(e => e === 'face').length, ev.filter(e => e === 'solved').length, g.faces, g.solves, g.got], [6, 1, 0, 1, 0])
  const v = g.speed, a = g.dist; g.step({}); assert.ok(g.dist - a < v * DT * .5)
})
test('it speeds up, then stops speeding up, and always shows what is coming for most of a second', () => {
  const g = new Hop(3), a = g.speed; g.t = 60; const b = g.speed; g.t = 3600; assert.ok(b > a + 2 && g.speed <= 11.001); assert.ok((WIDTH - AT - 1) / g.speed > .8)
})
test('things never overlap the room left to land in', () => {
  for (let s = 1; s < 9; s++) { const g = play(s, 200); for (let i = 1; i < g.things.length; i++) { const d = g.things[i].x - g.things[i - 1].x - g.things[i - 1].w; assert.ok(d < .5 || d > g.speed * AIR * .9, String(d)) } }
})
