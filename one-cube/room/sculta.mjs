// Workstation parts as Sculta solids. Millimetres, y up. Run: node sculta.mjs
import {exportMesh} from 'sculta-3d'
import fs from 'node:fs'
const parts = {
  case: 'box(372, 98, 400) | bevel(all, 7, segs=4)',
  caseFace: 'box(376, 101, 18) | bevel(all, 5, segs=4)',
  driveBay: 'box(150, 36, 8) | bevel(all, 2.5, segs=2)',
  driveFace: 'box(144, 31, 8) | bevel(all, 2, segs=3)',
  driveButton: 'box(16, 7, 7) | bevel(all, 1.6, segs=2)',
  cap: 'box(17, 9.5, 17) | bevel(all, 2.2, segs=2)',
  mouse: 'box(62, 34, 104) | bevel(all, 15, segs=6)',
  mouseButton: 'box(27, 8, 44) | bevel(all, 3.6, segs=3)',
}
const out = {}
for (const [name, expr] of Object.entries(parts)) {
  const obj = new TextDecoder().decode(await exportMesh('part = ' + expr, 'obj', {strict: true}))
  const v = [], a = []
  for (const line of obj.split('\n')) {
    const [op, ...r] = line.trim().split(/\s+/)
    if (op === 'v') v.push(...r.map(x => +Number(x).toFixed(4)))
    if (op === 'f') { const i = r.map(s => parseInt(s) - 1); for (let k = 2; k < i.length; k++) a.push(i[0], i[k - 1], i[k]) }
  }
  if (!a.length) throw Error(name)
  out[name] = {v, a}
  console.log(name, v.length / 3, 'vertices')
}
fs.mkdirSync('sculta', {recursive: true})
fs.writeFileSync('sculta/parts.json', JSON.stringify(out))
