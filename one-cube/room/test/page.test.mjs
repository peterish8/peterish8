// Runs the whole page, 3D included, in a simulated browser with a software graphics context (see page.mjs).
import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { COUNTED } from '../src/toys.js'
import { ROOM } from '../src/layout.js'
import { pick } from '../src/walk.js'
import { open, ready, wait } from './page.mjs'
const SHOTS = existsSync(new URL('../assets/still/still.json', import.meta.url))
const W = 320, H = 200, ALL = JSON.parse(readFileSync(new URL('../projects/projects.json', import.meta.url))), SHOWN = ALL.filter(p => !p.hold)

test('the page: cube, walk, picture, switches', { skip: !ready, timeout: 280000 }, async t => {
  const p = await open(), { $, d, key, ptr, step } = p, o = p.one
  assert.ok(o, p.errors.map(String).join('\n')); await step(1.5)
  await t.test('starts in the room with the picture gone, and four places to stand', async () => {
    assert.equal(d.body.dataset.view, 'room'); assert.equal(d.querySelectorAll('#faces button').length, 6); assert.equal($('load').getAttribute('aria-valuenow'), '9'); const spots = [...d.querySelectorAll('#spots div button')]; assert.equal(spots.length, 4); assert.equal(o.spot, 'bed')
    const at = () => o.eng.cam.position.toArray(), seen = [at()]; await step(2.5); seen[0] = at(); for (let i = 1; i < 4; i++) { d.querySelector('[data-step="1"]').click(); await step(2.2); assert.equal(spots[i].getAttribute('aria-current'), 'true'); assert.equal(d.querySelectorAll('#spots [aria-current]').length, 1); seen.push(at()) }
    for (let i = 0; i < 4; i++) for (let j = 0; j < i; j++) assert.ok(Math.hypot(...seen[i].map((x, k) => x - seen[j][k])) > .4, i + ' and ' + j)
    p.view.focus(); key('PageDown'); await step(2.2); assert.equal(o.spot, 'bed'); key('PageUp'); assert.equal(o.spot, 'gallery'); await step(2.2); $('reset').click(); await step(2.2); assert.equal(o.spot, 'bed'); at().forEach((x, i) => assert.ok(Math.abs(x - seen[0][i]) < .06))
    const q = o.eng.cam.quaternion.clone(); ptr('pointerdown', 160, 100); ptr('pointermove', 220, 100); await step(.1); ptr('pointerup', 220, 100); assert.ok(o.eng.cam.quaternion.angleTo(q) > .1, 'dragging looks around'); assert.equal(o.spot, 'bed')
  })
  await t.test('Escape stays in the room and says where to go; N and P go through what is in sight', async () => {
    p.view.focus(); key('Escape'); assert.equal(d.body.dataset.view, 'room'); key('Escape'); assert.equal(d.body.dataset.view, 'room'); assert.match($('say').textContent, /Room view.*Tab/)
    await step(1); const seen = []; for (let i = 0; i < 6; i++) { key('KeyN'); await step(.1); seen.push(o.aimed) } assert.equal(new Set(seen).size, 6); assert.ok($('tag').classList.contains('on')); assert.ok($('say').textContent.startsWith($('tag').querySelector('strong').textContent)); key('KeyP'); assert.equal(o.aimed, seen[4]); key('Escape'); assert.equal(o.aimed, null)
    d.querySelector('[data-go=cube]').click(); await step(1.2); p.view.focus(); key('Escape'); assert.equal(d.body.dataset.view, 'room', 'from the cube it steps back'); await step(1.5); assert.equal(d.querySelectorAll('[role=status], [aria-live]').length, 1)
  })
  await t.test('nothing covers its neighbours: the shelf lights, the blinds and the posters keep to themselves', () => {
    const T = o.eng.things, size = t => t.max.map((x, i) => x - t.min[i]); for (const t of T.filter(t => t.lamp === 'strip')) assert.ok(size(t)[1] < .06 && size(t)[2] < .2, size(t).join()); const s = T.find(t => t.name === 'solved'); if (s) for (const t of T.filter(t => t.lamp === 'strip')) assert.ok(t.min[1] >= s.max[1] || t.max[1] <= s.min[1] || t.min[0] >= s.max[0] || t.max[0] <= s.min[0], 'a strip over the poster')
    const b = T.find(t => t.name === 'blinds'); assert.ok(size(b)[1] < .3, 'only the bundle at the top'); o.eng.S.closed = 1; assert.ok(size(b)[1] > 1.3); o.eng.S.closed = 0
  })
  await t.test('a flick goes to the next place, a slow drag does not', async () => {
    const f = (type, x, t) => { const e = new p.w.PointerEvent(type, { clientX: x, clientY: 90, pointerId: 7, pointerType: 'touch', bubbles: true, cancelable: true }); Object.defineProperty(e, 'timeStamp', { value: t }); p.view.dispatchEvent(e) }
    f('pointerdown', 250, 1000); f('pointermove', 200, 1060); f('pointermove', 150, 1120); f('pointerup', 150, 1130); assert.equal(o.spot, 'desk'); await step(2.2); f('pointerdown', 100, 5000); f('pointermove', 200, 5600); f('pointerup', 200, 5800); assert.equal(o.spot, 'desk'); d.body.classList.remove('touch'); $('reset').click(); await step(2)
  })
  await t.test('the pointer resting on a thing shows its name and what it can do; two uses, two buttons, nothing opened by itself', async () => {
    const opened = []; p.w.open = (...a) => opened.push(a); const lamp = o.eng.things.find(t => t.name === 'lamp:floor'), rec = o.eng.things.find(t => t.name === 'record'); assert.equal(o.options(lamp).map(x => x.key).join(), 'E'); assert.equal(o.options(rec).map(x => x.key + ' ' + x.text).join(), 'E Play,F Look closer')
    let hit = null; for (let y = 20; y < H && !hit; y += 8) for (let x = 6; x < W && !hit; x += 8) { ptr('pointermove', x, y); if (o.aimed) hit = [x, y] } assert.ok(hit, 'nothing to point at'); await step(.1); assert.ok($('tag').classList.contains('on')); assert.ok($('tag').querySelector('strong').textContent); assert.ok($('tag').querySelectorAll('button').length >= 1); assert.deepEqual(opened, [])
    ptr('pointermove', 160, 2); await wait(300); assert.equal($('tag').classList.contains('on'), o.aimed !== null)
  })
  await t.test('a previewed turn survives a trip round the room', async () => {
    $('cw').click(); await step(.8); assert.equal(o.cube.preview, 'F'); const was = o.cube.slots().join()
    d.querySelector('[data-go=room]').click(); await step(1.2); d.querySelector('[data-go=walk]').click(); await step(1.2); d.querySelector('[data-go=cube]').click(); await step(1.2)
    assert.equal(o.cube.preview, 'F'); assert.equal(o.cube.slots().join(), was); assert.equal($('review').hidden, false)
    $('ccw').click(); await step(1.8); assert.equal(o.cube.preview, "F'"); $('drop').click(); await step(.8); assert.equal(o.cube.preview, '')
  })
  await t.test('the desk cube shows the same colours as the screen cube', () => { const s = o.eng.room.stickers.value.map(v => v.toArray().map(x => Math.round(x * 255)).join()); assert.equal(new Set(s).size, 6); assert.equal(s[4], '233,39,34') })
  await t.test('blinds, lamps and screen change the light', async () => {
    $('blinds').click(); $('lamps').click(); $('power').click(); await step(1.8)
    assert.deepEqual([o.eng.S.closed, o.eng.S.lamps, o.eng.S.screen], [1, 0, 0]); assert.equal($('panel').inert, true); assert.equal($('blinds').getAttribute('aria-pressed'), 'true')
    $('blinds').click(); $('lamps').click(); $('power').click(); await step(1.8); assert.deepEqual([o.eng.S.closed, o.eng.S.lamps, o.eng.S.screen].map(x => +x.toFixed(6)), [0, 1, 1])
  })
  await t.test('Projects opens the showcase and gives focus back', () => {
    $('projects').focus(); $('projects').click(); assert.ok($('showcase').hasAttribute('open')); assert.equal(d.activeElement.textContent, 'Close')
    assert.equal(d.querySelectorAll('.card').length, SHOWN.length); assert.equal(d.querySelectorAll('.card.on').length, 1); const names = [...d.querySelectorAll('#names button')]; names[2].click(); assert.equal(d.querySelector('.card.on').getAttribute('aria-label'), names[2].textContent); assert.equal(names[2].getAttribute('aria-current'), 'true')
    $('showcase').querySelector('[data-close]').click(); assert.equal(d.activeElement.id, 'projects')
  })
  await t.test('only public projects have links, and Allegra goes to its site', () => {
    const links = [...d.querySelectorAll('.card a')].map(a => a.href); assert.ok(links.includes('https://allegravibe.vercel.app/')); assert.equal(links.length, SHOWN.filter(p => p.status !== 'private').length); assert.ok(!links.some(l => !l.startsWith('https://'))); for (const x of ALL.filter(p => p.status === 'private')) assert.equal(d.querySelector(`#card-${x.id} a`), null)
    assert.equal(links.filter(l => l.includes('github.com')).length, 1)
  })
  await t.test('walking: move, let go, blur, refused mouse', async () => {
    d.querySelector('[data-go=walk]').click(); await step(1.2); assert.equal(d.activeElement.id, 'view')
    const a = o.walker.p.slice(); key('KeyW'); await step(.6); assert.ok(Math.hypot(o.walker.p[0] - a[0], o.walker.p[2] - a[2]) > .4)
    key('KeyW', true); await step(.6); const b = o.walker.p.join(); await step(.3); assert.equal(o.walker.p.join(), b)
    key('KeyS'); await step(.2); p.w.dispatchEvent(new p.w.Event('blur')); const c = o.walker.p.join(); await step(.4); assert.equal(o.walker.p.join(), c)
    const y = o.walker.yaw; ptr('pointerdown', 160, 100); ptr('pointermove', 200, 100); ptr('pointerup', 200, 100); assert.notEqual(o.walker.yaw, y); assert.match($('ask').textContent, /Drag to look/)
    key('KeyR'); await step(.1); assert.ok(Math.abs(o.walker.p[0] - .55) < 1e-6)
  })
  await t.test('the framed picture opens from close by, not from afar, and stops the walk', async () => {
    const face = (x, z) => { o.walker.p = [x, 0, z]; const dx = .14 - x, dz = -2.09 - z; o.walker.yaw = Math.atan2(-dx, -dz); o.walker.pitch = 0 }
    face(.14, 1.4); await step(.1); key('KeyE'); assert.equal($('showcase').hasAttribute('open'), false)
    face(.14, -.4); await step(.1); assert.match($('tag').textContent, /Selected work.*Open.*Look closer/); key('KeyF'); await step(1.2); assert.equal(o.seat, 'frame'); key('Escape'); await step(1); assert.equal(o.seat, ''); assert.equal(d.body.dataset.view, 'walk'); key('KeyW'); key('KeyE'); assert.ok($('showcase').hasAttribute('open'))
    const at = o.walker.p.join(); await step(.4); assert.equal(o.walker.p.join(), at); $('showcase').close(); assert.equal(d.activeElement.id, 'view'); await step(.3); assert.equal(o.walker.p.join(), at)
  })
  await t.test('C goes back to the cube', async () => { key('KeyC'); await step(1.2); assert.equal(d.body.dataset.view, 'cube') })
  await t.test('tabbing away then hiding the page stops everything held', async () => {
    d.querySelector('[data-go=walk]').click(); await step(1.1); key('KeyD'); await step(.2); Object.defineProperty(d, 'hidden', { value: true, configurable: true }); d.dispatchEvent(new p.w.Event('visibilitychange'))
    Object.defineProperty(d, 'hidden', { value: false, configurable: true }); const at = o.walker.p.join(); await step(.4); assert.equal(o.walker.p.join(), at)
  })
  await t.test('losing the graphics context says so and keeps the cube', () => { p.view.dispatchEvent(new p.w.Event('webglcontextlost', { cancelable: true })); assert.equal($('trouble').hidden, false); assert.match($('trouble').textContent, /Reload/) })
  await t.test('no errors along the way', () => assert.deepEqual(p.errors.map(String), []))
})
// Every counted object the model holds, used for real: once from the plain list, once by looking at it and pressing E
const present = o => COUNTED.filter(c => o.eng.things.some(t => t.name === c.name))
async function undo(p, c, was) {
  const o = p.one, { $, step, d, key } = p; if (c.back === 'time') await step(8)
  else if (c.back === 'leave') { if ($('photo').hasAttribute('open')) $('photo').querySelector('[data-close]').click(); if (o.seat) o.stand(); if (c.name === 'screen') d.querySelector('[data-go=walk]').click(); await step(1.2) }
  else if (c.back === 'tidy') { if (o.holding) { key('KeyE'); await step(1); assert.equal(o.holding, null) } $('use').click(); $('tidy').click(); $('things').close(); if (o.seat) o.stand(); await step(1.5) }
}
test('at least thirty things answer from the plain list, and go back', { skip: !ready, timeout: 900000 }, async t => {
  const p = await open(), { $, d, step } = p, o = p.one; await step(1.5); const list = present(o); t.diagnostic(`${list.length} of ${COUNTED.length} counted things are in this model`)
  assert.ok(list.length >= 30 || !o.eng.room.moves.mvMug, 'fewer than thirty') // A bake from before the moving pieces has only the first 21
  $('use').click(); const names = [...d.querySelectorAll('#list button')].map(b => b.dataset.name); assert.equal(new Set(names).size, names.length); for (const c of list) assert.ok(names.includes(c.name), c.name + ' is missing from the list'); $('things').close()
  for (const c of list) await t.test(c.title + ' ' + c.does, async () => {
    const read = () => c.name === 'screen' ? d.body.dataset.view : o.eng.toys.read(c.name); d.querySelector('[data-go=walk]').click(); await step(1); const was = read(), press = () => { $('use').click(); d.querySelector(`#list [data-name="${c.name}"]`).click(); if ($('things').hasAttribute('open')) $('things').close() }
    press(); await step(1.7); if (c.back === 'time') { press(); await step(.2) } assert.notEqual(read(), was, 'nothing changed'); assert.ok($('say').textContent || c.back === 'leave')
    if (c.back === 'again') { press(); await step(3) } else await undo(p, c, was); assert.equal(read(), was, 'did not go back')
  })
  assert.deepEqual(p.errors.map(String), [])
})
test('the same things answer to a look and the E key', { skip: !ready, timeout: 900000 }, async t => {
  const p = await open({ hash: '#walk' }), { d, key, step } = p, o = p.one, w = o.walker; await step(.3)
  // Somewhere to stand, and a way to look, from which this thing is the first you would touch
  const aim = name => {
    const t = o.eng.things.find(t => t.name === name); if (t) for (const eye of [1.6]) for (let r = 0; r < 700; r++) { const x = -2.2 + r % 28 * .16, z = -1.8 + (r / 28 | 0) * .15; if (w.hits([x, .001, z])) continue; for (let k = 0; k < 27; k++) { const g = [k % 3, (k / 3 | 0) % 3, k / 9 | 0], v = t.min.map((m, i) => (m + t.max[i]) / 2 + (g[i] - 1) * .4 * (t.max[i] - m) - [x, eye, z][i]), l = Math.hypot(...v); if (l < 2.55 && pick([x, eye, z], v.map(q => q / l), o.eng.things, o.eng.solids, 2.7)?.thing === t) { w.halt(); w.p = [x, 0, z]; w.yaw = Math.atan2(-v[0], -v[2]); w.pitch = Math.asin(v[1] / l); return true } } }
    return false
  }
  for (const c of present(o)) await t.test(c.title, async () => {
    const read = () => c.name === 'screen' ? d.body.dataset.view : o.eng.toys.read(c.name), was = read(); assert.ok(aim(c.name), 'cannot be reached from anywhere you can stand'); p.view.focus(); await step(.15); assert.equal(o.aimed, c.name); assert.ok(p.$('tag').textContent.length > 1); key('KeyE'); await step(c.back === 'time' ? .2 : 1.7)
    assert.notEqual(read(), was, 'nothing changed'); if (c.back === 'again') { if (o.seat) o.stand(); await step(.8); assert.ok(aim(c.name)); p.view.focus(); await step(.15); key('KeyE'); await step(3) } else await undo(p, c, was); assert.equal(read(), was, 'did not go back')
  })
  assert.deepEqual(p.errors.map(String), [])
})
test('the photo is a real picture of the view, and stays in the page', { skip: !ready, timeout: 200000 }, async () => {
  const p = await open(), o = p.one; await p.step(.5); p.$('use').click(); p.d.querySelector('#list [data-name=camera]').click(); await p.step(.2); assert.ok(p.$('photo').hasAttribute('open')); assert.equal(p.$('things').hasAttribute('open'), false)
  const px = p.ink(p.$('print')).getImageData(60, 60, 600, 600).data, tones = new Set(); for (let i = 0; i < px.length; i += 4004) tones.add(px[i] >> 3); assert.ok(tones.size > 8, 'only ' + tones.size + ' tones'); assert.match(p.$('save').href, /^blob:/); assert.equal(p.$('save').getAttribute('download'), 'one-cube-room.png')
  p.$('photo').querySelector('[data-close]').click(); await p.step(.1); assert.equal(o.eng.toys.read('camera'), 'false')
})
test('touch: two thumbs, cancel, tap', { skip: !ready, timeout: 200000 }, async () => {
  const p = await open({ touch: true, hash: '#walk' }), o = p.one, T = (id, o = {}) => ({ pointerId: id, pointerType: 'touch', ...o }); await p.step(.2)
  assert.ok(p.d.body.classList.contains('touch')); const a = o.walker.p.slice(), y = o.walker.yaw
  p.ptr('pointerdown', 40, 150, T(1)); p.ptr('pointerdown', 250, 100, T(2)); p.ptr('pointermove', 40, 90, T(1)); p.ptr('pointermove', 280, 100, T(2)); await p.step(.4)
  assert.ok(Math.hypot(o.walker.p[0] - a[0], o.walker.p[2] - a[2]) > .2); assert.notEqual(o.walker.yaw, y)
  p.ptr('pointercancel', 40, 90, T(1)); const b = o.walker.p.join(); await p.step(.3); assert.equal(o.walker.p.join(), b)
})
test('touch: a tap picks up, a tap throws, and the button puts it down', { skip: !ready, timeout: 200000 }, async t => {
  const p = await open({ touch: true, hash: '#walk' }), o = p.one, T = id => ({ pointerId: id, pointerType: 'touch' }), tap = async id => { p.ptr('pointerdown', 250, 100, T(id)); await p.step(.1); p.ptr('pointerup', 250, 100, T(id)); await p.step(.4) }; await p.step(.2)
  const b = o.eng.toys.play.bodies.loose; if (!b) return t.skip('no loose cube in this model')
  o.use(o.eng.things.find(x => x.name === 'loose')); await p.step(.5); assert.equal(o.holding, 'loose'); assert.equal(p.$('leave').firstElementChild.textContent, 'Put it down'); assert.match(p.$('ask').textContent, /Tap to throw/); await tap(4); assert.equal(o.holding, null); await p.step(4); assert.equal(o.eng.toys.read('loose'), 'moved')
  o.use(o.eng.things.find(x => x.name === 'loose')); await p.step(.4); p.$('leave').click(); assert.equal(o.holding, null); assert.equal(p.$('leave').firstElementChild.textContent, 'Step back'); assert.deepEqual(p.errors.map(String), [])
})
test('the browser on the computer', { skip: !ready, timeout: 280000 }, async t => {
  const p = await open({ hash: '#cube' }), { $, d, w, key, ptr, step } = p, o = p.one; assert.ok(o, p.errors.map(String).join('\n')); await step(1.5)
  const web = o.eng.desk.web, form = () => $('go').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true })), type = s => { $('addr').focus(); $('addr').value = s; $('addr').dispatchEvent(new w.Event('input', { bubbles: true })) }
  // Where a point of the tube's picture is in the window
  const spot = (x, y) => { const b = o.eng.live.crt.box, v = b.min.clone().set(b.min.x + (b.max.x - b.min.x) * x / 512, b.max.y - (b.max.y - b.min.y) * y / 386, (b.min.z + b.max.z) / 2).project(o.eng.cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H] }
  const tap = (x, y) => { const q = spot(x, y); ptr('pointerdown', ...q); ptr('pointerup', ...q) }
  const net = []; for (const k of ['fetch', 'open', 'XMLHttpRequest', 'WebSocket']) w[k] = function () { net.push(k) }
  await t.test('the cube is still what starts, and a tap on the tube switches program', async () => {
    assert.equal(o.eng.desk.on, false); assert.equal($('webPane').hidden, true); const y = o.eng.cam.fov; tap(140, 27); await step(1); assert.equal(o.eng.desk.on, true); assert.equal($('cubePane').hidden, true); assert.equal($('tabWeb').getAttribute('aria-selected'), 'true'); assert.ok(o.eng.cam.fov < y - 3, 'moves closer to read')
    tap(33, 27); await step(1); assert.equal(o.eng.desk.on, false); $('tabCube').focus(); key('ArrowRight'); assert.equal(o.eng.desk.on, true); assert.equal(d.activeElement.id, 'tabWeb'); await step(1)
  })
  await t.test('the link to the real site is always there', () => { const a = $('real'); assert.equal(a.href, 'https://www.prathick.pro/'); assert.equal(a.target, '_blank'); assert.equal(a.rel, 'noopener'); assert.equal(a.closest('[hidden]'), null) })
  await t.test('the shortcut on the tube opens the site, which scrolls every way', async () => {
    for (let i = 0; i < 100 && !web.pics[4]; i++) await wait(50); assert.ok(web.pics[4], 'pictures unpacked'); tap(256, 200); assert.equal(web.page, 'site'); await step(1.5); assert.match($('webNote').textContent, /is open/); assert.equal($('parts').hidden, false)
    const wheel = () => p.view.dispatchEvent(new w.WheelEvent('wheel', { deltaY: 200, bubbles: true, cancelable: true })); wheel(); await step(.8); assert.ok(web.at > 150); p.view.focus(); key('ArrowDown'); key('ArrowDown'); await step(1); assert.ok(web.at > 400); key('End'); await step(1.5); assert.equal(web.section, 4)
    d.querySelectorAll('#parts button')[2].click(); await step(1.5); assert.equal(web.section, 2); assert.equal(d.querySelectorAll('#parts [aria-pressed=true]').length, 1); const at = web.at, a = spot(250, 200), b = spot(250, 120); ptr('pointerdown', ...a); ptr('pointermove', ...b); ptr('pointerup', ...b); await step(1); assert.ok(web.at > at + 100, 'drag')
    tap(15 + 145 * .455, 55); await step(1.5); assert.equal(web.section, 1)
  })
  await t.test('typing does not walk, turn the cube or reach the page as anything but text', async () => {
    const at = o.walker.p.join(), yaw = o.eng.screen.yaw, bad = '<img src=x onerror=alert(1)>wasd'; type(bad); for (const k of ['KeyW', 'KeyA', 'KeyC', 'Space', 'ArrowLeft']) key(k); await step(.3)
    assert.equal(o.walker.p.join(), at); assert.equal(o.eng.screen.yaw, yaw); assert.equal(d.body.dataset.view, 'cube'); const n = d.querySelectorAll('*').length, html = d.body.innerHTML; form(); await step(.3)
    assert.equal(web.page, 'blocked'); assert.equal(d.querySelectorAll('*').length, n); assert.ok(!d.body.innerHTML.includes('onerror')); assert.ok(!html.includes('onerror')); assert.equal(d.activeElement.id, 'view'); assert.match($('webNote').textContent, /^Blocked/); assert.deepEqual(net, [])
  })
  await t.test('the game by keyboard: hop, tuck, crash, one key to go again', async () => {
    const at = o.walker.p.join(); key('Space'); assert.equal(web.mode, 'run'); await step(.1); assert.ok(web.game.y > 0); key('Space', true); key('ArrowDown'); assert.equal(web.keys.tuck, true); key('ArrowDown', true); assert.equal(web.keys.tuck, false); assert.equal(o.walker.p.join(), at)
    for (let i = 0; i < 60 && web.mode === 'run'; i++) await step(.25); assert.equal(web.mode, 'over'); assert.match($('webNote').textContent, /You bumped into .* Score \d+, best \d+\./); await step(.6); key('Space'); assert.equal(web.mode, 'run'); key('Space', true)
  })
  await t.test('looking away pauses it; Escape leaves the game, then the browser', async () => {
    w.dispatchEvent(new w.Event('blur')); assert.equal(web.mode, 'pause'); const x = web.game.dist; await step(.5); assert.equal(web.game.dist, x); $('hop').click(); assert.equal(web.mode, 'run'); await wait(200); $('projects').click(); await step(.1); assert.equal(web.mode, 'pause'); $('showcase').close(); p.view.focus()
    key('Escape'); assert.equal(web.mode, 'ready'); assert.equal(o.eng.desk.on, true); key('Escape'); assert.equal(o.eng.desk.on, false); assert.equal(d.body.dataset.view, 'cube'); $('cw').click(); await step(.8); assert.equal(o.cube.preview, 'F')
  })
  await t.test('a finger hops, a swipe down tucks', async () => {
    $('tabWeb').click(); await step(1); type('nowhere.example'); form(); await step(.2); const f = { pointerId: 5, pointerType: 'touch' }; ptr('pointerdown', 60, 90, f); assert.equal(web.mode, 'run'); assert.equal(web.keys.hop, true); ptr('pointerup', 60, 90, f); assert.equal(web.keys.hop, false); ptr('pointerdown', 60, 60, f); ptr('pointermove', 60, 95, f); assert.equal(web.keys.tuck, true); ptr('pointercancel', 60, 95, f); assert.equal(web.keys.tuck, false)
  })
  await t.test('no errors along the way', () => assert.deepEqual(p.errors.map(String), []))
})
test('reduced motion: views change at once and nothing moves on its own', { skip: !ready, timeout: 200000 }, async () => {
  const p = await open({ calm: true }), o = p.one; await p.step(.5); assert.equal(p.$('motion').getAttribute('aria-pressed'), 'false')
  let n = 0; const f = o.eng.frame; o.eng.frame = (...a) => { n++; return f(...a) }; await p.step(1); assert.equal(n, 0)
  p.$('cw').click(); await p.step(.1); assert.equal(o.cube.preview, 'F'); p.d.querySelector('[data-go=walk]').click(); await p.step(.1)
  const e = o.eng.cam.position.y; assert.ok(Math.abs(e - 1.6) < 1e-6); assert.equal(o.eng.room.shared.uSway.value, 0)
})
// ---------- Without 3D: the same room in pictures
const quiet = p => assert.deepEqual(p.errors.map(String).filter(e => !/creating WebGL/.test(e)), []), tour = async p => {
  const { $, d, w, key, step } = p, press = n => d.querySelector(`.marks [data-name="${n}"]`).dispatchEvent(new w.MouseEvent('click', { bubbles: true })), shown = () => d.querySelector('.stage img:last-of-type').getAttribute('src')
  assert.ok(d.body.classList.contains('still')); assert.equal(d.body.classList.contains('loading'), false); assert.equal(d.body.dataset.view, 'room'); assert.match($('trouble').textContent, /still pictures/); $('again').click(); assert.equal($('trouble').hidden, true)
  return { press, shown }
}
test('without 3D the single page is a tour too: the opening view, its posters, the projects and the computer', { skip: !ready || !SHOTS }, async () => {
  const p = await open({ gl: false }), { $, d, key, step } = p, { press } = await tour(p); assert.ok(d.querySelector('.marks [data-name=frame]')); assert.ok(d.querySelectorAll('.marks g').length > 4)
  press('frame'); assert.ok($('showcase').hasAttribute('open')); assert.equal(d.querySelectorAll('.card').length, SHOWN.length); $('showcase').close(); assert.equal(d.activeElement.id, 'album')
  const g = [...d.querySelectorAll('.marks g')].find(g => g.dataset.name.startsWith('piece:')); g.dispatchEvent(new p.w.MouseEvent('click', { bubbles: true })); for (let i = 0; i < 100 && !d.querySelector('#hang img'); i++) await wait(50); assert.equal($('plate').hidden, false); assert.equal(g.getAttribute('aria-label').split('.')[0], $('plate').querySelector('strong').textContent); assert.ok(d.querySelector('#hang img').getAttribute('src')); const first = $('plate').textContent; key('ArrowRight'); await wait(200); assert.notEqual($('plate').textContent, first); key('Escape'); assert.equal($('plate').hidden, true); assert.equal($('hang').hidden, true)
  press('screen'); assert.equal(d.body.dataset.view, 'cube'); assert.ok(d.querySelector('#glass #tube')); $('cw').click(); await step(1); assert.equal($('review').hidden, false); $('keep').click(); $('scramble').click(); await step(1)
  $('tabWeb').click(); $('addr').value = 'evil.com/prathick.pro'; $('go').dispatchEvent(new p.w.Event('submit', { cancelable: true })); assert.equal($('webTitle').textContent, 'Blocked'); await step(.5); key('Space'); await step(.3); assert.equal($('hop').textContent, 'Hop'); key('Escape'); key('Escape'); key('Escape'); assert.equal(d.body.dataset.view, 'room'); quiet(p)
})
test('?still shows the same with 3D at hand; a page without its pictures still has the cube and the projects', { skip: !ready || !SHOTS }, async () => {
  let p = await open({ hash: '?still' }); await tour(p); assert.equal(p.one, undefined); quiet(p)
  p = await open({ gl: false, seen: q => q.$('stills')?.remove() }); assert.ok(p.d.body.classList.contains('bare')); assert.equal(p.d.body.dataset.view, 'cube'); assert.ok(p.d.querySelector('#panel > #tube')); p.$('cw').click(); await p.step(1); assert.equal(p.$('review').hidden, false); p.$('projects').click(); assert.equal(p.d.querySelectorAll('.card').length, SHOWN.length); quiet(p)
})
test('losing the graphics for good turns the room into pictures and keeps the cube', { skip: !ready || !SHOTS, timeout: 200000 }, async () => {
  const p = await open(), { $, d, step } = p; await step(1); d.querySelector('[data-go=cube]').click(); await step(1); $('cw').click(); await step(1); $('keep').click(); const was = p.one.cube.slots().join(), cube = p.one.cube; d.querySelector('[data-go=walk]').click(); await step(1); p.view.dispatchEvent(new p.w.Event('webglcontextlost', { cancelable: true })); assert.match($('trouble').textContent, /Reload/); await wait(3800)
  assert.ok(d.body.classList.contains('still')); assert.equal(d.body.dataset.view, 'room'); assert.equal(cube.slots().join(), was); assert.match($('trouble').textContent, /3D stopped.*Try again/s); d.querySelector('[data-go=cube]').click(); $('ccw').click(); await step(1); assert.equal($('review').hidden, false); $('tabWeb').click(); await step(.5); $('tile').click(); await step(1); assert.equal($('webTitle').textContent, 'prathick.pro'); quiet(p)
})

// ---------- The wall and the web build. Both need their own files, made here from the same code
const need = f => new URL('../build/' + f, import.meta.url)
test('pictures on the wall: each can be looked at, one after another, and an official page opens only when asked', { skip: !ready, timeout: 280000 }, async t => {
  execFileSync(process.execPath, ['build.mjs', 'build/wall.html', '--gallery', 'test/gallery.json'], { cwd: new URL('..', import.meta.url) })
  const p = await open({ file: need('wall.html') }), o = p.one, { $, d, w, key, step } = p, opened = []; w.open = (...a) => opened.push([...a]); await step(3.5)
  const all = o.eng.things.filter(t => t.kind); assert.equal(all.length, 3); $('use').click(); assert.equal(d.querySelectorAll('#list [data-name^="piece:"]').length, 3)
  await t.test('Look closer stands square in front and shows the wall label', async () => {
    d.querySelector('#list [data-name="piece:test-moon"]').click(); assert.equal($('things').hasAttribute('open'), false); await step(1.6); assert.equal(o.seat, 'piece:test-moon'); assert.equal($('plate').hidden, false); assert.equal($('plate').querySelector('strong').textContent, 'Moon Over Mews'); assert.equal($('plate').querySelector('a').hidden, true)
    const c = o.eng.cam.position, g = all.find(t => t.name === o.seat).spot; assert.ok(Math.abs(c.y - g.c[1]) < .02 && Math.abs(c.z - g.c[2]) < .02 && c.x < g.c[0] - .4)
  })
  await t.test('the arrow keys go along the wall; the favourite has a link that opens by F or a click, in its own tab', async () => {
    const seen = new Set([o.seat]); for (let i = 0; i < 3; i++) { key('ArrowRight'); await step(1.2); seen.add(o.seat) } assert.equal(seen.size, 3); while (o.seat !== 'piece:test-favourite') { key('ArrowRight'); await step(1.2) }
    const a = $('plate').querySelector('a'); assert.equal(a.hidden, false); assert.equal(a.href, 'https://example.com/official'); assert.equal(a.target, '_blank'); assert.equal(a.rel, 'noopener'); assert.deepEqual(opened, []); key('KeyF'); assert.equal(opened.length, 1); assert.equal(opened[0].join(), 'https://example.com/official,_blank,noopener,noreferrer')
    const f = { pointerId: 9, pointerType: 'touch' }, here = o.seat; p.ptr('pointerdown', 60, 100, f); p.ptr('pointermove', 200, 100, f); p.ptr('pointerup', 200, 100, f); await step(1.2); assert.notEqual(o.seat, here, 'a swipe goes along too'); assert.ok(o.seat); d.body.classList.remove('touch'); p.view.focus()
    key('Escape'); await step(1.5); assert.equal(o.seat, ''); assert.equal($('plate').hidden, true); assert.equal(d.body.dataset.view, 'room', 'back to where you were')
  })
  await t.test('on the wall itself a favourite offers both uses', () => { const f = all.find(t => t.link), l = o.options(f); assert.equal(l.map(x => x.text).join(), 'Look closer,Open official page') })
  await t.test('a finger sees the two uses first, and the second tap acts; a lamp answers at once', async () => {
    d.querySelector('[data-go=walk]').click(); await step(1.2); const q = o.walker, tap = async () => { p.ptr('pointerdown', 240, 100, { pointerId: 3, pointerType: 'touch' }); await step(.05); p.ptr('pointerup', 240, 100, { pointerId: 3, pointerType: 'touch' }); await step(.1) }
    // Turn until the thing is under the finger, a little right of the middle
    const face = b => { const m = b.min.map((x, i) => (x + b.max[i]) / 2), dx = m[0] - q.p[0], dz = m[2] - q.p[2]; q.yaw = Math.atan2(-dx, -dz) + .46; q.pitch = Math.atan2(m[1] - 1.6, Math.hypot(dx, dz)) * .9 }
    const f = all.find(t => t.link); q.p = [.72, 0, -.9]; q.halt(); face(f); await step(.1); if (o.aimed === f.name) return t.skip('no room to tell them apart'); await tap(); assert.equal(o.aimed, f.name); assert.equal(o.seat, ''); assert.equal($('tag').querySelectorAll('button, a').length, 2); await tap(); await step(1); assert.equal(o.seat, f.name)
  })
  assert.deepEqual(p.errors.map(String), [])
})
