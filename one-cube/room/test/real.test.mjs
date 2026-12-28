// Every thing that can be used, on the room as it was really exported to baked/: its label, where the camera goes, what moves and which way, and that it comes back.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { COUNTED } from '../src/toys.js'
import { pick, rayBox } from '../src/walk.js'
import { cameraFor, settle, VIEWS } from '../src/views.js'
import { open, ready } from './page.mjs'
import * as THREE from 'three'
const WALL = JSON.parse(readFileSync(new URL('../gallery/gallery.json', import.meta.url), 'utf8')).pieces.length
const inside = (p, s) => p.every((x, i) => x > s.min[i] && x < s.max[i]), mid = b => b.min.map((x, i) => (x + b.max[i]) / 2)
test('the exported room: every thing, picture and project frame', { skip: !ready, timeout: 900000 }, async t => {
  const p = await open({ hash: '?quality=low&scale=.2#walk' }), o = p.one; assert.ok(o, p.errors.map(String).join('\n')); const { step, $, d } = p, e = o.eng, T = e.things, by = n => T.find(t => t.name === n), P = e.toys.places, play = e.toys.play; await step(1)
  await t.test('every counted thing, every piece on the wall and 12 project frames are there, each with a label', () => {
    for (const c of COUNTED) assert.ok(by(c.name), c.name); assert.equal(T.filter(t => t.kind).length, WALL); assert.ok(T.filter(t => t.project).length >= 12)
    for (const t of T) { const l = o.options(t); assert.ok(t.title && l[0].text, t.name); assert.ok(l.length < 3); for (const x of l) assert.doesNotMatch(x.text, /undefined|NaN/); assert.ok(t.max.every((x, i) => x > t.min[i] && Number.isFinite(x)), t.name) }
  })
  await t.test('every close look stands inside the room, outside the furniture, with nothing between', () => {
    for (const [n, s] of Object.entries(P)) for (const a of [1.6, .46]) {
      const c = { p: new THREE.Vector3(), q: new THREE.Quaternion() }; settle(s, a, null, c); const at = c.p.toArray(); for (const q of e.solids) assert.ok(!inside(at, q) || s.eye, `${n} from inside ${q.name}`); if (s.eye || !s.c || n === 'arcade') continue
      const d = s.c.map((x, i) => x - at[i]), l = Math.hypot(...d); assert.ok(l > .15 && l < 4.5, n + ' from ' + l.toFixed(2)); const own = T.find(t => t.name === n || t.near === n || t.place === n)?.ignore || []
      for (const q of e.solids) if (!own.includes(q.name)) assert.ok(rayBox(at, d.map(x => x / l), q.min, q.max) > l - .06, `${n}: ${q.name} is in the way`)
      const f = new THREE.Vector3(0, 0, -1).applyQuaternion(c.q).toArray(); assert.ok(f.reduce((k, x, i) => k + x * d[i] / l, 0) > .93, n + ' is not in the middle')
    }
    assert.ok(P.timer.n[1] > .6, 'the timer is seen from above')
  })
  await t.test('the four places to stand are clear of the furniture, wide and upright', () => { for (const v of VIEWS) for (const [w, h] of [[1440, 900], [1280, 720], [390, 844], [360, 640]]) { const c = cameraFor('room', { w, h, calm: true, spot: v.id }, { p: new THREE.Vector3(), q: new THREE.Quaternion() }).p.toArray(); for (const q of e.solids) assert.ok(!inside(c, q), v.id + ' in ' + q.name); assert.ok(Math.abs(c[0]) < 2.4 && Math.abs(c[2]) < 2.05) } })
  // Where a piece has gone, in metres
  const gone = tag => { const c = play.part(tag).c, v = new THREE.Vector3(...c).applyMatrix4(e.room.moves[tag].value); return v.toArray().map((x, i) => x - c[i]) }
  const after = async (n, secs) => { o.use(by(n)); await step(secs) }
  await t.test('things slide the right way and far enough, and stay clear of what is round them', async () => {
    for (const [n, tag, axis, sign, least] of [['lp', 'mvLp', 2, -1, .15], ['bin', 'mvBin', 2, -1, .15], ['deskDrawer', 'mvDeskDrawer', 2, 1, .2], ['drawer', 'mvDrawer', 2, 1, .15], ['book', 'mvBookOut', 2, 1, .05]]) { await after(n, 2.5); const g = gone(tag); assert.ok(g[axis] * sign > least, `${n} went ${g.map(x => x.toFixed(3))}`); for (let i = 0; i < 3; i++) if (i !== axis) assert.ok(Math.abs(g[i]) < .035, `${n} went sideways ${g.map(x => x.toFixed(3))}`); await after(n, 3); assert.ok(Math.hypot(...gone(tag)) < .003, n + ' came back') }
  })
  await t.test('the plane rests on something, the rabbit stays over its hat', async () => {
    const b = play.part('mvPlane'), under = e.solids.filter(s => b.c[0] > s.min[0] - .05 && b.c[0] < s.max[0] + .05 && b.c[2] > s.min[2] - .05 && b.c[2] < s.max[2] + .05 && Math.abs(s.max[1] - b.min[1]) < .08); assert.ok(under.length, 'plane at ' + b.c)
    const h = play.part('mvHat'); o.use(by('hat')); await step(.9); const g = gone('mvBunny'); assert.ok(g[1] > .08 && Math.hypot(g[0], g[2]) < .03, String(g)); assert.ok(play.part('mvBunny').max[1] <= h.max[1] + .01, 'hidden at rest'); await step(4); assert.ok(Math.hypot(...gone('mvBunny')) < .003)
  })
  const list = [...T.filter(t => t.kind), ...T.filter(t => t.project)]
  await t.test('each picture: square in front of it, its own label, and back', async () => {
    d.querySelector('[data-go=room]').click(); await step(1.2)
    for (const t of list.filter(t => t.kind)) { o.use(t); await step(1.5); assert.equal(o.seat, t.name); assert.equal($('plate').querySelector('strong').textContent, t.title); const c = e.cam.position; assert.ok(Math.abs(c.z - t.spot.c[2]) < .02 && Math.abs(c.y - t.spot.c[1]) < .02 && c.x < 2.2, t.name + ' ' + c.toArray()); o.stand(); await step(.2); assert.equal(o.seat, ''); assert.equal($('plate').hidden, true) }
  })
  await t.test('each project frame opens its own project', () => { for (const t of list.filter(t => t.project)) { o.use(t); assert.ok($('showcase').hasAttribute('open')); assert.equal(d.querySelector('.card.on').id, 'card-' + t.project); $('showcase').close() } })
  await t.test('each picture and frame can be pointed at from one of the four places', () => {
    const missed = []; for (const t of [...list, by('frame'), by('screen')]) { let ok = 0; for (const v of VIEWS) { const c = cameraFor('room', { w: 1440, h: 900, calm: true, spot: v.id }, { p: new THREE.Vector3(), q: new THREE.Quaternion() }).p.toArray(), m = mid(t), l = Math.hypot(...m.map((x, i) => x - c[i])); if (pick(c, m.map((x, i) => (x - c[i]) / l), T, e.solids)?.thing === t) ok++ } if (!ok) missed.push(t.name) } assert.deepEqual(missed, [])
  })
  assert.deepEqual(p.errors.map(String), [])
})
