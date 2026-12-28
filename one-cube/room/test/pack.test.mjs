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

// Numbers that live both in the model's scripts and in the page
const { readFileSync } = await import('node:fs'), read = f => readFileSync(new URL('../' + f, import.meta.url), 'utf8'), light = read('blender/light.py')
test('the page and the bake agree on the lamps, the sun and the film', () => {
  const list = t => [...t.matchAll(/'(\w+)'/g)].map(m => m[1])
  assert.deepEqual(list(/LAMPS = \[(.*?)\]/.exec(read('src/room.js'))[1]), list(/^LAMPS = \((.*?)\)/m.exec(light)[1]))
  const sun = /SUN_EL, SUN_AZ = math.radians\(([\d.]+)\), math.radians\(([\d.]+)\)/.exec(light), page = /e = \(?([\d.]+) \* Math.PI\)? \/ 180,\s*a = \(?([\d.]+) \*/.exec(read('src/layout.js')); assert.deepEqual([sun[1], sun[2]], [page[1], page[2]])
  const post = read('src/post.js'), num = (t, r) => +r.exec(t)[1]
  assert.equal(num(post, /LOOK_P: '([\d.]+)'/), num(light, /\.00232, 0\) \*\* ([\d.]+)/)); assert.equal(num(post, /LOOK_S: '([\d.]+)'/), num(light, /\(x - m\) \* ([\d.]+)/)); assert.equal(num(post, /KEEP: '([\d.]+)'/), num(light, /\(h - o\) \* ([\d.]+)/))
  assert.deepEqual(/WHITE = \[(.*?)\]/.exec(post)[1].split(',').map(Number), /WHITE = \((.*?)\)/.exec(light)[1].split(',').map(Number))
  const eng = read('src/engine.js'); assert.equal(num(eng, /KEY = ([\d.]+)/), num(light, /np\.clip\(\(([\d.]+) \/ 2/))
})
test('highlights use the watts and colours of the bake', () => {
  const src = read('src/room.js'), colour = n => new RegExp(`\\b${n}\\b[^=]*= `).test(light), row = k => JSON.parse('[' + new RegExp(`${k}: \\[([^\\]]+), \\[([^\\]]+)\\]`).exec(src).slice(1).join(',').replace(/(^|[^\d])\./g, '$10.') + ']')
  assert.ok(colour('BULB')); const names = ['LED', 'GLOBE', 'BULB', 'SPOT'], cols = Object.fromEntries([.../\nLED, GLOBE, BULB, SPOT = (.*)/.exec(light)[1].matchAll(/\(([^)]+)\)/g)].map((m, i) => [names[i], m[1].split(',').map(Number)]))
  for (const [k, c] of [['desk', 'BULB'], ['bed', 'GLOBE'], ['ceiling', 'SPOT'], ['floor', 'BULB']]) assert.deepEqual(row(k).slice(1), cols[c], k)
  const w = r => +r.exec(light)[1]
  assert.equal(row('desk')[0], w(/'deskLamp', .*?\), (\d+), BULB/)); assert.equal(row('bed')[0], w(/'globe', \(x, y, z\), ([\d.]+)/)); assert.equal(row('floor')[0], w(/'floorLamp', .*?\), ([\d.]+), BULB/))
  const beams = [...light.matchAll(/\((\d+), (\d+)\)/g)].map(m => m.slice(1).map(Number)); assert.equal(row('ceiling')[0], beams[0][1] + beams[1][1])
})
test('a spot spreads its light in the page as in the bake', () => {
  const beams = [...light.matchAll(/\((\d+), (\d+)\)/g)].slice(0, 2).map(m => m.slice(1).map(Number)), src = read('src/surface.js')
  const page = [...src.matchAll(/(\d+)\. \* smoothstep\((\.\d+), 1\., c\)/g)].map(m => [Math.round(2 * Math.acos(+m[2]) * 180 / Math.PI), +m[1]]); assert.deepEqual(page, beams)
})
