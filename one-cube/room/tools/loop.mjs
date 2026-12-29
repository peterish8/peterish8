// Frames for a short loop that ends where it starts: the room at dusk, then its lamps come on one after another.
//   node tools/loop.mjs OUTDIR [frames] [from] [to] [1200x750]
import { mkdirSync } from 'node:fs'
import { build } from 'esbuild'
import { start } from './shot.mjs'
const [dir, frames = 48, from = 0, to = 1e9, size = '1200x750'] = process.argv.slice(2),
  root = new URL('..', import.meta.url),
  [w, h] = size.split('x').map(Number),
  n = +frames,
  f = new URL(`build/loop${from}.node.mjs`, root).pathname
mkdirSync(dir, { recursive: true })
await build({
  stdin: { contents: "export { cameraFor } from './src/views.js'; export { Vector3, Quaternion } from 'three'", resolveDir: root.pathname },
  bundle: true,
  format: 'esm',
  outfile: f,
  platform: 'node',
  logLevel: 'error'
})
const V = await import(f),
  { Cube } = await import(new URL('src/cube.js', root)),
  s = await start({ w, h, tier: 'high' }),
  e = s.eng,
  c = e.cam,
  cube = new Cube(),
  ease = x => ((x = Math.max(0, Math.min(1, x))), x * x * (3 - 2 * x)),
  // When each lamp comes on, as a share of the loop
  ON = { strip: 0.1, desk: 0.17, halo: 0.24, bed: 0.32, floor: 0.38, ceiling: 0.42 }
e.stick(cube)
e.screen.draw(cube)
e.screen.text(cube, 'Drag to look around', '0 turns')
e.size(w, h)
e.T.uOn.value = 1
for (let i = +from; i < Math.min(n, +to); i++) {
  const t = i / n,
    a = t * 2 * Math.PI
  for (const k in ON) e.S.on[k] = Math.max(0.0001, ease((t - ON[k]) / 0.07) * (1 - ease((t - 0.86) / 0.12)))
  const o = V.cameraFor('room', { w, h, spot: 'bed', calm: true, par: { x: 0, y: 0 } }, { p: new V.Vector3(), q: new V.Quaternion() })
  c.position.copy(o.p)
  c.position.x += 0.07 * Math.sin(a)
  c.position.z -= 0.05 * (1 - Math.cos(a))
  c.quaternion.copy(o.q)
  c.fov = o.fov
  c.setViewOffset(w, h, o.ox, o.oy, w, h)
  // Frames far apart in time settle the eye at once, so every picture is exposed as it would be after a moment
  if (i === +from) e.frame(91 + i * 9)
  e.frame(100 + i * 9)
  await s.save(`${dir}/${String(i).padStart(3, '0')}.png`)
}
process.exit(0)
