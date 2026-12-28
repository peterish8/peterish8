// Door furniture and other blended hard parts of the shell as Sculta solids. Millimetres. Run: node sculta-shell.mjs
import { exportMesh } from 'sculta-3d'
import fs from 'node:fs'
const parts = {
  // A flat bar that grows out of its round neck: z along the neck, the bar towards -x
  lever: 'cyl(8.6, 44, segs=24) | smooth_add(box(136, 19, 10.5, at=(-58, 0, 20)) | bevel(all, 4.6, segs=3), 9)',
  // Handle of the casement: a boss with a short tapered grip hanging down
  grip: 'cyl(9, 20, segs=20) | smooth_add(box(15, 98, 9, at=(0, -42, 9)) | bevel(all, 3.8, segs=2), 7)',
}
const out = {}
for (const [name, expr] of Object.entries(parts)) {
  const obj = new TextDecoder().decode(await exportMesh('part = ' + expr, 'obj', { strict: true })), v = [], f = []
  for (const line of obj.split('\n')) {
    const [op, ...r] = line.trim().split(/\s+/)
    if (op === 'v') v.push(r.map(x => +Number(x).toFixed(3)))
    if (op === 'f') f.push(r.map(s => parseInt(s) - 1))
  }
  if (!f.length) throw Error(name)
  out[name] = { v, f }; console.log(name, v.length, 'points', f.length, 'faces')
}
fs.writeFileSync(new URL('sculta/shell.json', import.meta.url), JSON.stringify(out))
