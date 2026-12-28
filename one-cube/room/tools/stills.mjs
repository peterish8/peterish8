// Pictures drawn once by the live renderer, for when there is no 3D to look at. Run it after every new bake or change of a camera, then build:
//   node pack.mjs && node tools/stills.mjs [scale] [only,these]
//   assets/poster.webp, assets/still/bed-tall.webp   the opening view: shown while the room loads, exactly as the page then opens
//   assets/still/*.webp                              the other places to stand and the computer, wide and upright, for browsers without 3D
//   assets/still/still.json                          what can be pressed in each of them: the corners of every frame, worked out from the model
//   assets/og.jpg                                    the picture for shared links
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { build } from 'esbuild'
import { start } from './shot.mjs'
const root = new URL('..', import.meta.url), sharp = createRequire((process.env.NODE_GL || root.pathname) + '/x.js')('sharp'), k = +process.argv[2] || 1.5, only = process.argv[3]?.split(','), f = new URL('build/views.node.mjs', root).pathname, json = new URL('assets/still/still.json', root), LIMIT = 200e3
mkdirSync(new URL('build/', root), { recursive: true }); mkdirSync(new URL('assets/still/', root), { recursive: true })
await build({ stdin: { contents: "export { cameraFor, VIEWS } from './src/views.js'; export { pieces, frames } from './src/places.js'; export { pick } from './src/walk.js'; export { Vector3, Quaternion } from 'three'", resolveDir: root.pathname }, bundle: true, format: 'esm', outfile: f, platform: 'node', logLevel: 'error' })
const V = await import(f), { Cube } = await import(new URL('src/cube.js', root)), list = p => JSON.parse(readFileSync(new URL(p, root))), notes = existsSync(json) ? list('assets/still/still.json') : {}
const ALT = { bed: 'The bed under a concrete wall with painted lettering, the desk with its computer at the left, posters at the right', desk: 'The desk between the window and the wall of shelves, with the city outside', shelves: 'Lit walnut shelves with project frames and a record player, beside the arcade cabinet', gallery: 'The wall of posters, records and small framed names', cube: 'The computer on the desk, close up' }
// Two shapes: most screens, and upright phones. The computer leaves some room round it, because its panel covers a part of the window
const every = [...V.VIEWS.map(v => v.id), 'cube'], jobs = [...every.map(n => [n, 1600, 1000]), ...every.map(n => [n + '-tall', 860, 1600])].concat([['og', 1200, 630]]).filter(j => !only || only.includes(j[0]))
let s = null, was = ''
for (const [name, w, h] of jobs) {
  const W = Math.round(w * k), H = Math.round(h * k), at = name.replace('-tall', ''), box = `${W}x${H}`; if (was !== box) { s?.gl.getExtension('STACKGL_destroy_context')?.destroy(); s = await start({ w: W, h: H }); was = box }
  const e = s.eng, cube = new Cube(), c = e.cam, tall = h > w; e.stick(cube); e.screen.draw(cube); e.screen.text(cube, 'Drag to look around', '0 turns'); e.size(W, H); e.T.uOn.value = 1
  const panel = tall ? { left: 0, top: h * .56 } : { left: w - 390, top: 100 }, o = V.cameraFor(at === 'cube' ? 'cube' : 'room', { w: tall ? 430 : w, h: tall ? 800 : h, calm: true, spot: at === 'og' ? 'bed' : at, box: e.live.crt.box, panel: tall ? { left: 0, top: 800 * .56 } : panel, zoom: at === 'cube' ? .92 : 1 }, { p: new V.Vector3(), q: new V.Quaternion() }), u = tall ? w / 430 * k : k
  c.position.copy(o.p); c.quaternion.copy(o.q); c.fov = o.fov; c.setViewOffset(W, H, o.ox * u, o.oy * u, W, H); e.frame(3.2)
  // Drawn larger and made smaller, which is all the smoothing a still needs
  const tmp = new URL('build/still.png', root).pathname, to = new URL(name === 'bed' ? 'assets/poster.webp' : name === 'og' ? 'assets/og.jpg' : `assets/still/${name}.webp`, root).pathname; await s.save(tmp)
  for (let q = name === 'og' ? 84 : 80; ; q -= 5) { const i = sharp(tmp).resize(w, h, { kernel: 'lanczos3' }); await (name === 'og' ? i.jpeg({ quality: q, mozjpeg: true }) : i.webp({ quality: q, effort: 6, smartSubsample: true })).toFile(to); if (statSync(to).size < LIMIT || q < 45) { console.log(to, Math.round(statSync(to).size / 1e3) + ' kB', 'quality ' + q); break } }
  if (name === 'og') continue
  // ---- Where things are in the picture
  c.updateMatrixWorld(); c.updateProjectionMatrix(); const flat = p => { const v = new V.Vector3(...p).project(c); return v.z > 1 ? null : [+((v.x + 1) / 2 * w).toFixed(1), +((1 - v.y) / 2 * h).toFixed(1)] }, eye = c.position.toArray(), marks = {}
  const J = list('gallery/gallery.json'), lo = e.room.shared.uLo.value.toArray(), hi = e.room.shared.uHi.value.toArray(), wall = V.pieces(J.pieces, e.solids), small = V.frames(e.live.logos, lo, hi, list('projects/projects.json').filter(p => !p.hold), e.solids), things = [...e.things.filter(t => !['frame', 'screen'].includes(t.name)), ...['frame', 'screen'].map(n => e.things.find(t => t.name === n)), ...wall, ...small]
  for (const t of at === 'cube' ? [] : things) {
    if (!/^(frame|screen|piece:|project:)/.test(t.name)) continue
    // The corners of the side that faces the room, in the order top left, top right, bottom right, bottom left as seen from there
    const m = t.min, x = t.max, side = /^piece/.test(t.name), q = side ? [[m[0], x[1], m[2]], [m[0], x[1], x[2]], [m[0], m[1], x[2]], [m[0], m[1], m[2]]] : /^project/.test(t.name) ? [[x[0], x[1], m[2]], [m[0], x[1], m[2]], [m[0], m[1], m[2]], [x[0], m[1], m[2]]] : [[m[0], x[1], x[2]], [x[0], x[1], x[2]], [x[0], m[1], x[2]], [m[0], m[1], x[2]]]
    let pts = q.map(flat); if (pts.some(p => !p)) continue
    // What the edge of the picture cuts may stay if most of it is there
    const sized = l => Math.abs(l.reduce((a, p, i) => { const n = l[(i + 1) % 4]; return a + p[0] * n[1] - n[0] * p[1] }, 0) / 2), full = sized(pts); pts = pts.map(p => [Math.min(w - 3, Math.max(3, p[0])), Math.min(h - 3, Math.max(3, p[1]))]); const area = sized(pts); if (area < full * .6) continue
    const mid = [0, 1, 2].map(i => q.reduce((a, p) => a + p[i], 0) / 4), d = mid.map((v, i) => v - eye[i]), l = Math.hypot(...d); if (area < 420) continue
    const hit = V.pick(eye, d.map(v => v / l), things, e.solids)?.thing; if (hit !== t && !(t.name === 'frame' && hit?.name === 'lamp:ceiling')) continue
    marks[t.name] = pts
  }
  const note = notes[name] = { w, h, alt: ALT[at], marks }
  if (at === 'cube') { // The corners of the glass
    const g = e.live.crt.geometry, P = g.attributes.position, U = g.attributes.uv, uv = e.live.crt.uv, best = [[0, 1], [1, 1], [1, 0], [0, 0]].map(() => [9, null]); for (let i = 0; i < P.count; i++) { const a = U.getX(i) * uv.x + uv.z, b = U.getY(i) * uv.y + uv.w; [[0, 1], [1, 1], [1, 0], [0, 0]].forEach(([x, y], j) => { const d = Math.hypot(a - x, b - y); if (d < best[j][0]) best[j] = [d, i] }) }
    note.glass = best.map(([, i]) => flat([P.getX(i), P.getY(i), P.getZ(i)].map((v, a) => lo[a] + (hi[a] - lo[a]) * v)))
  }
  console.log(name, Object.keys(marks).length, 'marks', note.glass ? 'glass ' + note.glass.join(' ') : ''); writeFileSync(json, JSON.stringify(notes))
}
process.exit(0)
