// Runs the whole page, 3D included, in a simulated browser with a software graphics context.
// Needs: npm run build first, and NODE_GL pointing at a folder with gl, sharp, @napi-rs/canvas and jsdom.
import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { COUNTED } from '../src/toys.js'
import { ROOM } from '../src/layout.js'
import { pick } from '../src/walk.js'
const html = new URL('../../preview.html', import.meta.url), ready = process.env.NODE_GL && existsSync(html)
const W = 320, H = 200, wait = ms => new Promise(r => setTimeout(r, ms))

let before = null // The last page: closed, and its graphics memory freed, before the next one opens
async function open({ gl = true, calm = false, touch = false, hash = '' } = {}) {
  before?.(); before = null; const need = createRequire(process.env.NODE_GL + '/x.js'), { JSDOM, VirtualConsole } = need('jsdom'), sharp = need('sharp'), { createCanvas, loadImage } = need('@napi-rs/canvas'), createGL = need('gl')
  const { shim } = await import('../tools/shot.mjs')
  const vc = new VirtualConsole(), errors = []; vc.on('jsdomError', e => errors.push(e.detail || e)); vc.on('error', (...a) => errors.push(a.join(' '))); vc.on('warn', (...a) => errors.push(a.join(' ')))
  const src = readFileSync(html, 'utf8'), code = src.slice(src.lastIndexOf('<script type="module">') + 22, src.lastIndexOf('</script>')), page = src.slice(0, src.lastIndexOf('<script type="module">')) + '</body></html>'
  const dom = new JSDOM(page, { url: 'https://room.test/' + hash, runScripts: 'outside-only', pretendToBeVisual: false, virtualConsole: vc }), w = dom.window, d = w.document
  Object.defineProperty(d, 'hidden', { value: false, configurable: true }); Object.defineProperty(w, 'innerWidth', { value: W, configurable: true }); Object.defineProperty(w, 'innerHeight', { value: H, configurable: true })
  const mq = {}; w.matchMedia = q => mq[q] ||= { matches: q.includes('reduced') ? calm : q.includes('coarse') ? touch : false, addEventListener(_, f) { this.f = f } }
  for (const k of ['DecompressionStream', 'Response', 'Blob', 'TextDecoder', 'structuredClone', 'Uint8Array', 'Uint16Array', 'Uint32Array', 'Int8Array', 'Float32Array', 'ArrayBuffer', 'DataView']) w[k] = globalThis[k]
  w.URL.createObjectURL = b => { const id = 'blob:' + Math.random(); blobs.set(id, b); return id }; const blobs = new Map()
  w.createImageBitmap = async b => { const { data, info } = await sharp(Buffer.from(await b.arrayBuffer())).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); return { width: info.width, height: info.height, pixels: data } }
  w.Image = class { set src(v) { this.u = v } async decode() { this.real = await loadImage(await sharp(Buffer.from(await blobs.get(this.u).arrayBuffer())).png().toBuffer()) } }
  d.fonts = { load: async () => [] }
  const P = w.HTMLCanvasElement.prototype, big = new Map()
  P.getContext = function (t) {
    if (this.id === 'view') { if (!gl) return null; if (!this.gl) { this.gl = createGL(W, H, { preserveDrawingBuffer: true }, { contextType: 'webgl2' }); shim(this.gl) } return t === 'webgl2' ? this.gl : null }
    if (!big.has(this)) { const c = createCanvas(this.width, this.height), x = c.getContext('2d'), di = x.drawImage.bind(x); x.drawImage = (i, ...a) => di(i.real || (i.gl ? seen(i.gl) : big.get(i)?.canvas) || i, ...a); big.set(this, x) } return big.get(this)
  }
  // The 3D canvas as a picture, for the instant camera
  const seen = g => { const px = new Uint8Array(W * H * 4), c = createCanvas(W, H), x = c.getContext('2d'), im = x.createImageData(W, H); g.bindFramebuffer(g.FRAMEBUFFER, null); g.readPixels(0, 0, W, H, g.RGBA, g.UNSIGNED_BYTE, px); for (let y = 0; y < H; y++) im.data.set(px.subarray((H - 1 - y) * W * 4, (H - y) * W * 4), y * W * 4); x.putImageData(im, 0, 0); return c }
  P.toBlob = function (f) { f(new Blob([big.get(this).canvas.toBuffer('image/png')])) }; w.URL.revokeObjectURL = id => blobs.delete(id)
  P.setPointerCapture = P.releasePointerCapture = () => { }
  w.HTMLElement.prototype.setPointerCapture = () => { }
  const D = w.HTMLDialogElement.prototype; D.showModal = function () { this.setAttribute('open', '') }; D.close = function () { if (this.hasAttribute('open')) { this.removeAttribute('open'); this.onclose?.() } }
  w.Element.prototype.getBoundingClientRect = function () { return this.id === 'panel' ? { left: 200, top: 20, right: 310, bottom: 180, width: 110, height: 160 } : { left: 0, top: 0, right: W, bottom: H, width: W, height: H } }
  // Time moves only when the test says so
  let now = 0, q = []; w.requestAnimationFrame = f => q.push(f); w.performance.now = () => now
  const step = async (secs, fps = 20) => { for (let i = 0; i < Math.round(secs * fps); i++) { now += 1000 / fps; const r = q; q = []; for (const f of r) f(now); await null } }
  w.eval('(async()=>{' + code + '\n})()')
  for (let i = 0; i < 600 && d.body.classList.contains('loading'); i++) await wait(50)
  // The first frame is drawn for real. After that only the camera is kept up to date, or each test second takes minutes
  if (w.oneCube) { const e = w.oneCube.eng; e.frame = () => { e.cam.updateProjectionMatrix(); e.cam.updateMatrixWorld(); return { calls: 0, tris: 0 } } }
  const $ = id => d.getElementById(id), view = $('view')
  const key = (c, up) => { const e = new w.KeyboardEvent(up ? 'keyup' : 'keydown', { code: c, key: c, bubbles: true, cancelable: true }); (d.activeElement || view).dispatchEvent(e); return e }
  const ptr = (type, x, y, o = {}) => view.dispatchEvent(new w.PointerEvent(type, { clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', bubbles: true, cancelable: true, ...o }))
  before = () => { q = []; view.gl?.getExtension('STACKGL_destroy_context')?.destroy(); big.clear(); blobs.clear(); delete w.oneCube; w.close() }
  return { w, d, $, view, key, ptr, step, errors, ink: c => big.get(c), get one() { return w.oneCube } }
}

test('the page: cube, walk, picture, switches', { skip: !ready, timeout: 280000 }, async t => {
  const p = await open(), { $, d, key, ptr, step } = p, o = p.one
  assert.ok(o, p.errors.map(String).join('\n')); await step(1.5)
  await t.test('starts at the cube with the picture gone', () => { assert.equal(d.body.dataset.view, 'cube'); assert.equal(d.querySelectorAll('#faces button').length, 6) })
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
    assert.equal(d.querySelectorAll('.card').length, 14); d.activeElement.click(); assert.equal(d.activeElement.id, 'projects')
  })
  await t.test('only public projects have links, and Allegra goes to its site', () => {
    const links = [...d.querySelectorAll('.card a')].map(a => a.href); assert.ok(links.includes('https://allegravibe.vercel.app/')); assert.equal(d.querySelectorAll('#closed a').length, 0); assert.equal(links.length, 11)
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
    face(.14, -.4); await step(.1); assert.match($('cue').textContent, /selected work/); key('KeyW'); key('KeyE'); assert.ok($('showcase').hasAttribute('open'))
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
    const read = () => c.name === 'screen' ? d.body.dataset.view : o.eng.toys.read(c.name), was = read(); assert.ok(aim(c.name), 'cannot be reached from anywhere you can stand'); p.view.focus(); await step(.15); assert.equal(o.aimed, c.name); assert.ok(p.$('cue').textContent.length > 1); key('KeyE'); await step(c.back === 'time' ? .2 : 1.7)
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
  o.use(o.eng.things.find(x => x.name === 'loose')); await p.step(.5); assert.equal(o.holding, 'loose'); assert.equal(p.$('leave').textContent, 'Put it down'); assert.match(p.$('ask').textContent, /Tap to throw/); await tap(4); assert.equal(o.holding, null); await p.step(4); assert.equal(o.eng.toys.read('loose'), 'moved')
  o.use(o.eng.things.find(x => x.name === 'loose')); await p.step(.4); p.$('leave').click(); assert.equal(o.holding, null); assert.equal(p.$('leave').textContent, 'Step back'); assert.deepEqual(p.errors.map(String), [])
})
test('the browser on the computer', { skip: !ready, timeout: 280000 }, async t => {
  const p = await open(), { $, d, w, key, ptr, step } = p, o = p.one; assert.ok(o, p.errors.map(String).join('\n')); await step(1.5)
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
test('without 3D the cube and projects still work', { skip: !ready }, async () => {
  const p = await open({ gl: false }); assert.ok(p.d.body.classList.contains('flat')); assert.equal(p.$('trouble').hidden, false)
  p.$('cw').click(); assert.equal(p.$('review').hidden, false); p.$('projects').click(); assert.equal(p.d.querySelectorAll('.card').length, 14); p.$('showcase').close()
  p.$('tabWeb').click(); assert.ok(p.$('tube')); p.$('addr').value = 'evil.com/prathick.pro'; p.$('go').dispatchEvent(new p.w.Event('submit', { cancelable: true })); assert.equal(p.$('webTitle').textContent, 'Blocked'); assert.equal(p.d.activeElement.id, 'tube'); await p.step(.5); p.key('Space'); await p.step(.3); assert.equal(p.$('hop').textContent, 'Hop'); assert.deepEqual(p.errors.map(String).filter(e => !/creating WebGL/.test(e)), [])
})
