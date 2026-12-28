// The page undoes exactly what blender/export.py does to the vertex data.
import test from 'node:test'
import assert from 'node:assert/strict'
import { build } from 'esbuild'
const out = await build({ stdin: { contents: "export { undelta } from './src/room.js'", resolveDir: new URL('..', import.meta.url).pathname }, bundle: true, format: 'esm', write: false, platform: 'node', loader: { '.json': 'json' }, logLevel: 'error' })
const { undelta } = await import('data:text/javascript;base64,' + Buffer.from(out.outputFiles[0].text).toString('base64'))

test('steps in byte planes come back as the numbers they were', () => {
  let s = 7; const rnd = n => (s = s * 16807 % 2147483647) % n
  const S = { p: [2, 4, 3], n: [1, 4, 3], u: [2, 2, 2], c: [1, 4, 4], l: [2, 2, 2], x: [1, 4, 4] }, raw = new Uint8Array(4096), r16 = new Uint16Array(raw.buffer), r32 = new Uint32Array(raw.buffer), groups = []
  let o = 0
  for (const [nv, ni, i16] of [[9, 30, true], [5, 12, false]]) {
    const g = { nv, ni, i16, idx: o }; let top = 0
    for (let i = 0; i < ni; i++) { const v = top < nv && (i < 3 || rnd(3) === 0) ? top++ : rnd(top); i16 ? r16[(o >> 1) + i] = v : r32[(o >> 2) + i] = v } o += ni * (i16 ? 2 : 4) + 3 & ~3
    for (const [k, [size, per, use]] of Object.entries(S)) { if (k === 'l' && !i16) continue; g[k] = o; for (let v = 0; v < nv; v++) for (let c = 0; c < use; c++) size === 1 ? raw[o + v * per + c] = rnd(256) : r16[(o >> 1) + v * per + c] = rnd(65536); o += nv * per * size + 3 & ~3 }
    groups.push(g)
  }
  const rest = o; for (let i = 0; i < 20; i++) raw[o++] = rnd(256)
  const src = [], step = (list, k, [size, per, use], b) => { for (const g of list) for (let c = 0; c < use; c++) { let was = 0; for (let v = 0; v < g.nv; v++) { const x = size === 1 ? raw[g[k] + v * per + c] : r16[(g[k] >> 1) + v * per + c]; let d = x - was; was = x; if (size === 2) { d = (d + 32768 & 65535) - 32768; d = d << 1 ^ d >> 31 } src.push(d >> 8 * b & 255) } } }
  for (const [k, spec] of Object.entries(S)) for (let b = 0; b < spec[0]; b++) step(groups.filter(g => g[k] !== undefined), k, spec, b)
  for (let b = 0; b < 3; b++) for (const g of groups) { let top = 0; for (let i = 0; i < g.ni; i++) { const v = g.i16 ? r16[(g.idx >> 1) + i] : r32[(g.idx >> 2) + i]; src.push(top - v >> 8 * b & 255); top = Math.max(top, v + 1) } }
  const back = undelta(Uint8Array.from([...src, ...raw.subarray(rest, o)]), { raw: o, rest, groups })
  assert.deepEqual([...back], [...raw.subarray(0, o)])
})
