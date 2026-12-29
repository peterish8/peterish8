// Draws what the page itself would show in each view and window size, without a browser.
//   node tools/views.mjs OUTDIR cube,room,walk 1440x900,390x844 [closed lamps screen scale program]
//   A view is cube, room, room@desk (bed, desk, shelves, gallery) or walk:x:z:yaw:pitch
//   program: cube, or a browser page: new, site, site3, blocked, run
import { readFileSync } from 'node:fs'
import { start, pictures } from './shot.mjs'
import { build } from 'esbuild'
const [dir = '.', views = 'cube,room,walk', sizes = '1440x900,390x844', closed = 0, lamps = 1, screen = 1, scale = .5, prog = 'cube'] = process.argv.slice(2), root = new URL('..', import.meta.url)
const f = new URL('build/views.node.mjs', root).pathname
await build({ stdin: { contents: "export { cameraFor } from './src/views.js'; export { Walker } from './src/walk.js'; export { ROOM, SPAWN } from './src/layout.js'; export { Vector3, Quaternion } from 'three'", resolveDir: root.pathname }, bundle: true, format: 'esm', outfile: f, platform: 'node', logLevel: 'error' })
const V = await import(f), { Cube } = await import(new URL('src/cube.js', root)), k = +scale
for (const z of sizes.split(',')) {
  const [w, h] = z.split('x').map(Number), W = Math.round(w * k), H = Math.round(h * k), s = await start({ w: W, h: H, tier: w < 800 ? 'medium' : 'high' }), e = s.eng, cube = new Cube()
  e.stick(cube); e.screen.draw(cube); e.screen.text(cube, 'Drag to turn', '0 moves'); e.size(W, H); Object.assign(e.S, { closed: +closed, lamps: +lamps, screen: +screen }); e.T.uOn.value = +screen
  // The panel as style.css lays it out: at the right on wide windows, along the bottom on phones
  const panel = w <= 720 || w < h ? { left: 0, top: h - 56 - (prog === 'cube' ? 300 : 270) } : { left: w - 348, top: 120 }
  if (prog !== 'cube') {
    const b = e.screen.web; b.pics = await pictures(); e.screen.run('web')
    if (prog.startsWith('site')) { b.visit(); for (let i = 0; i < 40; i++) b.update(.05); b.show(+prog[4] - 1 || 0) } else if (prog !== 'new') b.go('https://example.com')
    if (prog === 'run') { b.hop(true); for (let i = 0; i < 80; i++) { b.hop(i > 60); b.update(.02) } }
    for (let i = 0; i < 40; i++) if (prog !== 'run') b.update(.05); b.dirty = true; e.screen.tick(0)
  }
  const walker = new V.Walker(V.ROOM, e.solids, V.SPAWN)
  for (const view of views.split(',')) {
    const [head, x, zz, yaw, pitch] = view.split(':'), [name, spot] = head.split('@'); if (x) Object.assign(walker, { p: [+x, 0, +zz], yaw: +yaw, pitch: +pitch || 0 })
    const o = V.cameraFor(name, { w, h, panel, box: e.live.crt.box, walker, spot, calm: true, near: prog !== 'cube' }, { p: new V.Vector3(), q: new V.Quaternion() }), c = e.cam
    c.position.copy(o.p); c.quaternion.copy(o.q); c.fov = o.fov; o.ox || o.oy ? c.setViewOffset(W, H, o.ox * k, o.oy * k, W, H) : c.clearViewOffset()
    e.frame(3.2) // the tube's brightness follows the eye of the frame before
    const st = e.frame(3.2), out = `${dir}/${name}${spot ? '-' + spot : ''}${x ? '-' + x + '_' + zz + '_' + yaw : ''}-${z}${prog === 'cube' ? '' : '-' + prog}.png`; await s.save(out); console.log(out, st, 'gl error', s.gl.getError())
  }
}
process.exit(0)
