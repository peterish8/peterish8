// The still that shows while the room loads (assets/poster.webp) and the picture for shared links (assets/og.jpg), from the live
// renderer at exactly the view the page opens with. Run it after every new bake, then build:   node pack.mjs && node tools/stills.mjs [scale]
import { mkdirSync } from 'node:fs'
import { createRequire } from 'node:module'
import { build } from 'esbuild'
import { start } from './shot.mjs'
const root = new URL('..', import.meta.url), sharp = createRequire((process.env.NODE_GL || root.pathname) + '/x.js')('sharp'), k = +process.argv[2] || 1.5, f = new URL('build/views.node.mjs', root).pathname
mkdirSync(new URL('build/', root), { recursive: true })
await build({ stdin: { contents: "export { cameraFor } from './src/views.js'; export { Vector3, Quaternion } from 'three'", resolveDir: root.pathname }, bundle: true, format: 'esm', outfile: f, platform: 'node', logLevel: 'error' })
const V = await import(f), { Cube } = await import(new URL('src/cube.js', root))
for (const [out, w, h] of [['poster.webp', 1600, 1000], ['og.jpg', 1200, 630]]) {
  // Drawn larger and made smaller, which is all the smoothing a still needs
  const W = Math.round(w * k), H = Math.round(h * k), s = await start({ w: W, h: H }), e = s.eng, cube = new Cube(), o = V.cameraFor('room', { w, h, calm: true, spot: 'bed' }, { p: new V.Vector3(), q: new V.Quaternion() }), c = e.cam
  e.stick(cube); e.screen.draw(cube); e.screen.text(cube, 'Drag to look around', '0 turns'); e.size(W, H); e.T.uOn.value = 1
  c.position.copy(o.p); c.quaternion.copy(o.q); c.fov = o.fov; c.setViewOffset(W, H, o.ox * k, o.oy * k, W, H); e.frame(3.2)
  const tmp = new URL('build/still.png', root).pathname, to = new URL('assets/' + out, root).pathname; await s.save(tmp); const i = sharp(tmp).resize(w, h, { kernel: 'lanczos3' }); await (out.endsWith('webp') ? i.webp({ quality: 74, effort: 6 }) : i.jpeg({ quality: 84, mozjpeg: true })).toFile(to); console.log(to, (await sharp(to).metadata()).size || '')
}
process.exit(0)
