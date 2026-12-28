// The poster wall's list agrees with its pictures, its sheet and the wall it hangs on.
import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { read, stamp } from '../tools/gallery.mjs'
const J = read(), P = J.pieces, [W, H] = J.atlas.size

test('every piece has its picture, and the sheet was made from them', () => {
  for (const p of P) assert.ok(existsSync(new URL('../gallery/' + p.file, import.meta.url)), p.file)
  assert.equal(new Set(P.map(p => p.id)).size, P.length)
  assert.equal(stamp(J), J.atlas.made, 'a picture changed after atlas.webp was made: npm run gallery')
})
test('places on the sheet stay inside it and leave room between them', () => {
  for (const p of P) { const [x, y, w, h] = p.rect; assert.ok(x >= 4 && y >= 4 && x + w + 4 <= W && y + h + 4 <= H, p.id) }
  for (const a of P) for (const b of P) if (a.id < b.id) assert.ok(a.rect[0] + a.rect[2] + 8 <= b.rect[0] || b.rect[0] + b.rect[2] + 8 <= a.rect[0] || a.rect[1] + a.rect[3] + 8 <= b.rect[1] || b.rect[1] + b.rect[3] + 8 <= a.rect[1], a.id + ' ' + b.id)
})
test('nothing on the wall overlaps, and gaps are even', () => {
  const box = p => [p.centre[2] - p.size[0] / 2, p.centre[1] - p.size[1] / 2, p.centre[2] + p.size[0] / 2, p.centre[1] + p.size[1] / 2]
  for (const p of P) { const b = box(p); assert.ok(b[0] >= -1.95 && b[2] <= 1.10 && b[1] >= (p.ledge ? .99 : 1.18) && b[3] <= 2.44, p.id) }
  for (const a of P) for (const b of P) if (a.id < b.id) { const [q, r] = [box(a), box(b)], gap = Math.max(r[0] - q[2], q[0] - r[2], r[1] - q[3], q[1] - r[3]); assert.ok(gap > .029, `${a.id} ${b.id} ${gap}`) }
})
test('favourites link to https pages with a label, nothing else links anywhere', () => {
  assert.equal(P.filter(p => p.kind === 'favourite').length, 8)
  for (const p of P) { assert.ok(p.alt && p.title, p.id); if (p.kind !== 'favourite') assert.equal(p.link, null); else if (p.link) { assert.match(p.link, /^https:\/\//); assert.ok(p.linkLabel) } }
})
