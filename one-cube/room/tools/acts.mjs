// Pictures of things in the middle of being used, through the real page and its own camera.
//   NODE_GL=... node tools/acts.mjs OUTDIR [name[@seconds[+seconds]],...] [WxH]     needs: npm run build first
// Without names it goes through every counted thing. "@.4+.9" draws it .4 s after the use and again .9 s after that.
import { mkdirSync } from 'node:fs'
import { COUNTED } from '../src/toys.js'
import { pick } from '../src/walk.js'
import { closeUp } from '../src/places.js'
import { settle } from '../src/views.js'
import { open } from '../test/page.mjs'
const [out = 'build/acts', names, size = '800x500'] = process.argv.slice(2), [W, H] = size.split('x').map(Number), list = names ? names.split(',') : COUNTED.map(c => c.name + '@.6'); mkdirSync(out, { recursive: true })
const p = await open({ W, H, max: 4000, hash: '?quality=high&scale=1#walk' }), o = p.one, { step } = p; if (!o) { console.log(p.errors.map(String)); process.exit(1) } await step(1)
// Somewhere you can stand from which this is the first thing you would touch; the nearest view of it that is not too close
function stand(t) {
  const w = o.walker, c = t.min.map((m, i) => (m + t.max[i]) / 2), big = Math.hypot(...t.max.map((m, i) => m - t.min[i])); let best = null
  for (let x = -2.2; x < 2.3; x += .15) for (let z = -1.85; z < 1.9; z += .15) { if (w.hits([x, .001, z])) continue; const v = [c[0] - x, c[1] - 1.6, c[2] - z], l = Math.hypot(...v), score = Math.abs(l - Math.max(1.0, big * 1.6)); if (l < 2.55 && (!best || score < best.score) && pick([x, 1.6, z], v.map(q => q / l), o.eng.things, o.eng.solids, 2.7)?.thing === t) best = { score, x, z, v, l } }
  if (!best) return false; w.halt(); w.p = [best.x, 0, best.z]; w.yaw = Math.atan2(-best.v[0], -best.v[2]); w.pitch = Math.asin(best.v[1] / best.l); return true
}
for (const item of list) {
  const [name, times = '.6'] = item.split('@'), t = o.eng.things.find(t => t.name === name); if (!t) { console.log(name, 'is not there'); continue }
  if (o.seat) o.stand(); p.d.querySelector('[data-go=walk]').click(); await step(1.2); const from = stand(t); await step(.2)
  const lean = t.near && o.eng.toys.places[t.near]; o.use(t); let n = 0
  for (const s of times.split('+')) {
    await step(+s, 30); if (!o.seat && !o.holding) { const at = lean || closeUp({ min: t.min, max: t.max }, o.eng.solids, { least: .3 }); if (at && !t.lamp) { const c = o.eng.cam, k = {}; k.p = c.position; k.q = c.quaternion; settle(at, W / H, null, k); c.fov = k.fov * 1.25; c.clearViewOffset() } }
    await p.draw().png().toFile(`${out}/${name.replace(':', '-')}${n++ || ''}.png`)
  }
  console.log(name, from ? '' : 'cannot be reached on foot', '|', p.$('say').textContent, '|', o.seat)
  if (p.d.querySelector('dialog[open]')) p.d.querySelector('dialog[open]').close(); if (o.holding) o.letGo(true); p.$('use').click(); p.$('tidy').click(); p.$('things').close(); await step(1)
}
if (p.errors.length) console.log(p.errors.map(String)); process.exit(0)
