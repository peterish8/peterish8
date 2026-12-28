// Pieces for the front unit as Sculta solids. Millimetres, z up. Run from room/: node sculta/unit.mjs
import {exportMesh} from 'sculta-3d'
import fs from 'node:fs'
const parts = {
  // A jointed wooden cat, seen from its side: +x is forward
  catBody: 'part = extrude2d([(-46,0),(-50,22),(-44,58),(-26,96),(2,124),(20,126),(29,112),(32,84),(27,50),(18,20),(16,0)], d0=-24, d1=24, plane="xz") | bevel(all, 6, segs=3)',
  catHaunch: 'part = cyl(31, 13, segs=28, axis=y) | bevel(all, 3, segs=2) | cut(cyl(3.6, 40, segs=12, axis=y))',
  catFoot: 'part = box(54, 13, 15) | bevel(all, 5, segs=3)',
  catLeg: 'part = extrude2d([(-9,0),(20,0),(23,6),(20,13),(10,15),(8,88),(0,97),(-8,92),(-11,60)], d0=-6.5, d1=6.5, plane="xz") | bevel(all, 2.6, segs=2)',
  catHead: 'part = extrude2d([(-35,-4),(-26,-25),(26,-25),(35,-4),(36,26),(33,66),(12,37),(-12,37),(-33,66),(-36,26)], d0=-23, d1=23, plane="yz") | bevel(all, 4.5, segs=2) | cut(box(60, 90, 60), at=(-34,0,68), rot=(0,-38,0))',
  catSnout: 'part = box(16, 30, 18) | bevel(all, 6.5, segs=3)',
  catTail: 'part = cyl(9.5, 26, segs=12) | bevel(all, 4, segs=2)',
  // A cube with a ball scooped out of a corner, stacked and turned
  bite: 'part = box(70, 70, 70) | bevel(all, 3, segs=2) | cut(sphere(33, segs=36), at=[(35,-35,35)])',
  biteB: 'part = box(70, 70, 70) | bevel(all, 3, segs=2) | cut(cyl(20, 90, segs=36, axis=y))',
  // The little square pulls: a chamfered cap on a set-back foot
  pull: 'part = box(30, 7, 30) | bevel(all, 1.4, segs=1) | add(box(20, 12, 20), at=(0,-7,0))',
}
const out = {}
for (const [name, code] of Object.entries(parts)) {
  const obj = new TextDecoder().decode(await exportMesh(code, 'obj', {strict: true})), v = [], a = []
  for (const line of obj.split('\n')) {
    const [op, ...r] = line.trim().split(/\s+/)
    if (op === 'v') v.push(...r.map(x => +Number(x).toFixed(3)))
    if (op === 'f') { const i = r.map(s => parseInt(s) - 1); for (let k = 2; k < i.length; k++) a.push(i[0], i[k - 1], i[k]) }
  }
  if (!a.length) throw Error(name)
  out[name] = {v, a}; const s = [0, 1, 2].map(k => { const q = v.filter((_, i) => i % 3 === k); return [Math.min(...q), Math.max(...q)].map(x => x.toFixed(1)).join('..') })
  console.log(name, v.length / 3, 'vertices', a.length / 3, 'triangles', s.join('  '))
}
fs.writeFileSync('sculta/unit.json', JSON.stringify(out))
