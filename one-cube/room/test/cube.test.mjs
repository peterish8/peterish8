import test from 'node:test'
import assert from 'node:assert/strict'
import { Cube, KEYS, inverse } from '../src/cube.js'
const snap = c => c.slots().join('')

test('a solved cube has nine of each colour, one per side', () => {
  const c = new Cube(); c.solve()
  assert.equal(c.solved, true)
  assert.deepEqual(c.slots(), Array.from({ length: 54 }, (_, i) => Math.floor(i / 9)))
})
test('four turns of any side, or a turn and its reverse, change nothing', () => {
  for (const k of KEYS) for (const m of [k, k + "'"]) {
    const c = new Cube(), was = snap(c)
    for (let i = 0; i < 4; i++) c.turn(m)
    assert.equal(snap(c), was)
    c.turn(m); assert.notEqual(snap(c), was); c.turn(inverse(m)); assert.equal(snap(c), was)
  }
})
test("R U R' U' repeats after six rounds", () => {
  const c = new Cube(); c.solve()
  for (let i = 0; i < 6; i++) { for (const m of ['R', 'U', "R'", "U'"]) c.turn(m); assert.equal(c.solved, i === 5) }
})
test('clockwise means clockwise as seen from outside that side', () => {
  const c = new Cube(); c.solve(); c.turn('F')
  // Front clockwise: white from the top lands on the left column of the right side
  assert.deepEqual([0, 3, 6].map(i => c.face(0)[i]), [1, 1, 1])
})
test('a preview can be undone, replaced or kept', () => {
  const c = new Cube(), was = snap(c), n = c.turns.length
  assert.equal(c.tryMove('R'), true); assert.equal(c.tryMove('R'), false)
  assert.equal(c.turns.length, n + 1)
  c.tryMove("R'"); assert.equal(c.turns.length, n + 1); assert.equal(c.preview, "R'")
  c.discard(); assert.equal(snap(c), was); assert.equal(c.turns.length, n)
  c.tryMove('U'); c.keep(); assert.equal(c.preview, ''); assert.equal(c.turns.length, n + 1)
  c.undo(); assert.equal(snap(c), was)
})
test('undoing everything after a restart returns to a solved cube', () => {
  const c = new Cube(); while (c.turns.length) c.undo()
  assert.equal(c.solved, true); assert.equal(c.undo(), '')
})
test('a scramble keeps nine of each colour', () => {
  const c = new Cube(); c.scramble()
  for (let f = 0; f < 6; f++) assert.equal(c.slots().filter(x => x === f).length, 9)
})
test('a proposal names the move and carries the position', () => {
  const c = new Cube(); c.tryMove("F'")
  const p = c.proposal(), d = JSON.parse(p.json)
  assert.equal(d.move, "F'"); assert.equal(d.position.length, c.turns.length - 1)
  assert.match(p.issue, /^https:\/\/github\.com\/peterish8\/peterish8\/issues\/new\?/)
  assert.match(p.pr, /filename=moves%2Fproposal-\d+\.json/)
})
