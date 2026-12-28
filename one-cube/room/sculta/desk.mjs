// Hard, rounded parts of the desk nook as Sculta solids. Millimetres, z up. Run: node sculta/desk.mjs [preview folder]
import { exportMesh, renderPng } from 'sculta-3d'
import fs from 'node:fs'
const parts = {
  // Three open cubes, each turned on from the last and melted into the next: the small sculpture on the shelf
  turning: `
def frame(s, h) = box(s, s, s) | bevel(all, s*0.13, segs=3) | cut(cyl(h, s*2, segs=28)) | cut(cyl(h, s*2, segs=28, axis=x)) | cut(cyl(h, s*2, segs=28, axis=y))
_a = frame(74, 25) | move(0, 0, 37)
_b = frame(62, 21) | rot(0, 0, 27) | move(2, 0, 101)
_c = frame(50, 17) | rot(0, 0, 54) | move(5, 1, 153)
part = _a | smooth_add(_b, 7) | smooth_add(_c, 6) | decimate(0.14)`,
  // Spun shade of the arm lamp: thin wall, rolled lip, neck, and a ring of slots that let the heat out
  shade: `
part = revolve([(61,0),(62.6,1.2),(62.4,3),(58,17),(49,36),(38,50),(28.5,57),(23.5,63),(22.5,72),(22.5,92),(20,96),(9,97.5),(9,95.5),(18.5,94.5),(20.6,91),(20.6,72),(21.6,62),(27,55.4),(36.6,48.6),(47.4,35),(56.2,16.4),(60.4,3),(61,0)], segs=44)
  | cut(box(16, 3.2, 13) | bevel(vertical, 1.4, segs=2) | move(23, 0, 81), at=[(0,0,0)])
  | cut(box(16, 3.2, 13) | rot(0,0,45) | move(16.3, 16.3, 81)) | cut(box(16, 3.2, 13) | rot(0,0,90) | move(0, 23, 81)) | cut(box(16, 3.2, 13) | rot(0,0,135) | move(-16.3, 16.3, 81))
  | cut(box(16, 3.2, 13) | move(-23, 0, 81)) | cut(box(16, 3.2, 13) | rot(0,0,45) | move(-16.3, -16.3, 81)) | cut(box(16, 3.2, 13) | rot(0,0,90) | move(0, -23, 81)) | cut(box(16, 3.2, 13) | rot(0,0,135) | move(16.3, -16.3, 81))`,
  // Cheek plate of a lamp joint: a rounded triangle with three bores
  cheek: `
part = extrude2d(offset2d([(-15,-9),(15,-9),(0,17)], 7, join="round", segs=8), -1.1, 1.1) | bevel(outer_rim, 0.5)`,
  // Folded steel pull that hooks over the top edge of a drawer front
  pull: `
part = extrude2d(fillet2d([(2,0),(2,2.4),(-19,2.4),(-19,-16),(-16.6,-16),(-16.6,0)], 0.9, segs=3), -59, 59) | rot(90, 0, 90)`,
  // End frame of the desk: square tube, mitred and ground flush
  frame: `
part = box(46, 600, 687) | bevel(vertical, 4, segs=2) | cut(box(80, 508, 595))`,
  // Housing of the picture light: a half round trough with closed ends
  trough: `
part = cyl(17, 330, segs=32, axis=x) | cut(cyl(14.8, 324, segs=32, axis=x)) | cut(box(400, 40, 24) | move(0, 0, -17))`,
}
const out = {}, shots = process.argv[2]
for (const [name, code] of Object.entries(parts)) {
  const obj = new TextDecoder().decode(await exportMesh(code, 'obj', { strict: true })), v = [], f = []
  for (const line of obj.split('\n')) {
    const [op, ...r] = line.trim().split(/\s+/)
    if (op === 'v') v.push(...r.slice(0, 3).map(x => +Number(x).toFixed(2)))
    if (op === 'f') f.push(r.map(s => parseInt(s) - 1))
  }
  if (!f.length) throw Error(name)
  out[name] = { v, f }
  console.log(name, v.length / 3, 'vertices', f.reduce((a, q) => a + q.length - 2, 0), 'triangles')
  if (shots) fs.writeFileSync(`${shots}/${name}.png`, await renderPng(code, 512))
}
fs.writeFileSync(new URL('desk.json', import.meta.url), JSON.stringify(out))
