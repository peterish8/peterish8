// Several views in several states with one start, for comparing before and after.
//   node tools/look.mjs OUTDIR "bed,desk:closed,bed:off,cam/unit,walk:x:z:yaw:pitch" [1440x900] [tier]
//   A view is a place in Room view, cam/<name> from blender/light.py, or walk. Behind it any of: closed (blinds down), off (lamps off), dark (screens off), only=halo+strip (these lamps alone), halo=2.5 (that lamp so many times as bright)
//   ONLY_LINEAR=1 also writes the picture before exposure as 32-bit floats
import { build } from 'esbuild'
import { start, aim } from './shot.mjs'
const [dir, list, size = '1440x900', tier = 'high'] = process.argv.slice(2), root = new URL('..', import.meta.url), f = new URL('build/look.node.mjs', root).pathname, [w, h] = size.split('x').map(Number)
await build({ stdin: { contents: "export { cameraFor } from './src/views.js'; export { Vector3, Quaternion, Euler } from 'three'", resolveDir: root.pathname }, bundle: true, format: 'esm', outfile: f, platform: 'node', logLevel: 'error' })
const V = await import(f), { Cube } = await import(new URL('src/cube.js', root)), t0 = Date.now(), s = await start({ w, h, tier }), e = s.eng, cube = new Cube(), c = e.cam
console.log('loaded', Date.now() - t0, 'ms'); e.stick(cube); e.screen.draw(cube); e.screen.text(cube, 'Drag to turn', '0 moves'); e.size(w, h)
let time = 3.2
for (const item of list.split(',')) {
  const [name, ...rest] = item.split(':'), walk = name === 'walk', opt = walk ? rest.slice(4) : rest, only = opt.find(o => o.startsWith('only='))?.slice(5).split('+')
  Object.assign(e.S, { closed: +opt.includes('closed'), lamps: +!opt.includes('off'), screen: +!opt.includes('dark'), arcade: +!opt.includes('dark') }); e.T.uOn.value = e.S.screen; for (const k in e.S.on) e.S.on[k] = (only ? +only.includes(k) : 1) * +(opt.concat((process.env.GAIN || '').split(',')).find(o => o.startsWith(k + '='))?.split('=')[1] || 1)
  c.clearViewOffset()
  if (walk) { const [x, z, yaw, pitch] = rest.map(Number); c.position.set(x, 1.62, z); c.quaternion.setFromEuler(new V.Euler(pitch || 0, yaw, 0, 'YXZ')); c.fov = 66 }
  else if (name.startsWith('cam/')) aim(e, name.slice(4))
  else { const o = V.cameraFor('room', { w, h, spot: name, calm: true }, { p: new V.Vector3(), q: new V.Quaternion() }); c.position.copy(o.p); c.quaternion.copy(o.q); c.fov = o.fov; if (o.ox || o.oy) c.setViewOffset(w, h, o.ox, o.oy, w, h) }
  e.frame(time += 9); await new Promise(r => setTimeout(r, 30)); const t = Date.now(), st = e.frame(time += .9), out = `${dir}/${item.replace(/[/:=+]/g, '-')}.png`; await s.save(out); if (process.env.ONLY_LINEAR) s.linear(out.replace('.png', '.f32'))
  console.log(item, JSON.stringify(st), Date.now() - t, 'ms, exposure', e.T.uEye.value.toFixed(2), 'gl error', s.gl.getError())
}
process.exit(0)
