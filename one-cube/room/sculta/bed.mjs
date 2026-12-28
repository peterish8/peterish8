// Hard parts of the bed corner as Sculta solids. Millimetres, z up. Run: node sculta/bed.mjs
import { exportMesh } from 'sculta-3d'
import fs from 'node:fs'
const parts = {
  // Drawer front of the bedside: a slab with a finger slot cut through its top edge, every edge eased
  drawerFront: 'box(382, 19, 267) | cut(box(74, 48, 40) | bevel(vertical, 17, segs=4) | rot(90, 0, 0) | move(0, 0, 133.5)) | bevel(sharp, 1.4, segs=1)',
  // Coach bolt: a hexagon with its corners turned off, on a flat washer
  coachBolt: 'cyl(9.4, 7.5, segs=6) | intersect(cone(13.2, 7.6, 7.5, segs=24))',
}
const out = {}
for (const [name, expr] of Object.entries(parts)) {
  const obj = new TextDecoder().decode(await exportMesh('part = ' + expr, 'obj', { strict: true })), v = [], a = []
  for (const line of obj.split('\n')) {
    const [op, ...r] = line.trim().split(/\s+/)
    if (op === 'v') v.push(r.map(x => +Number(x).toFixed(3)))
    if (op === 'f') { const i = r.map(s => parseInt(s) - 1); for (let k = 2; k < i.length; k++) a.push([i[0], i[k - 1], i[k]]) }
  }
  if (!a.length) throw Error(name)
  out[name] = { v, a }; console.log(name, v.length, 'points', a.length, 'triangles')
}
fs.writeFileSync(new URL('./bed.json', import.meta.url), JSON.stringify(out))
