import * as THREE from 'three'
import { makeEngine, unpack, TIERS } from './engine.js'
import { Cube, FACES, KEYS, COLORS, COLOR_NAMES, axisOf, angleOf, inverse } from './cube.js'
import { FRONT_ON, REST } from './screen.js'
import { Walker, pick } from './walk.js'
import { Input } from './input.js'
import { ROOM, SPAWN } from './layout.js'
import { showcase } from './showcase.js'
import PROJECTS from '../projects/projects.json'

const $ = s => document.getElementById(s), body = document.body, canvas = $('view'), all = s => [...document.querySelectorAll(s)]
const cube = new Cube(), input = new Input(), query = new URLSearchParams(location.search)
const wish = matchMedia('(prefers-reduced-motion:reduce)'), coarse = matchMedia('(pointer:coarse)')
let eng, walker, view = 'cube', calm = wish.matches, selected = 2, turning = null, dirty = 4, lost = false
if (coarse.matches) body.classList.add('touch')
const me = $('me').querySelector('img'); me.onerror = () => { me.onerror = null; me.src = me.dataset.copy }
const pretty = m => m.replace("'", '′'), touch = () => { dirty = Math.max(dirty, 3) }

// ---------- Cube controls. These work with or without 3D ----------
const mini = f => '<span class="mini">' + cube.face(f).map(i => `<i style="background:${COLORS[i]}"></i>`).join('') + '</span>'
for (const f of [2, 0, 1, 5, 3, 4]) { const b = document.createElement('button'); b.dataset.f = f; b.onclick = () => choose(f); $('faces').append(b) }
function sync(note) {
  for (const b of all('#faces button')) { const f = +b.dataset.f; b.innerHTML = mini(f) + FACES[f]; b.setAttribute('aria-label', `${FACES[f]} side: ${cube.face(f).map(i => COLOR_NAMES[i]).join(', ')}`); b.setAttribute('aria-pressed', f === selected) }
  $('face').textContent = FACES[selected] + ' face'; $('review').hidden = !cube.preview; $('undo').disabled = !cube.turns.length || !!cube.preview
  const kept = cube.turns.slice(0, cube.preview ? -1 : undefined).slice(-7); $('trail').innerHTML = kept.map(t => `<code>${pretty(t.m)}</code>`).join('') + (cube.preview ? `<code class="now">${pretty(cube.preview)}</code>` : '') || '<span class="tag">none</span>'
  $('note').textContent = note || (cube.solved ? 'Solved. Scramble it to start again.' : cube.preview ? 'This turn is a preview. Look at any side, then keep it or undo it.' : 'Pick a side, then turn it. Drag the cube on the screen to look around it.')
  drawScreen()
}
function caption() { const s = eng.screen; return turning ? 'Turning ' + pretty(turning.m) : cube.preview ? `Preview ${pretty(cube.preview)}` : s.flat ? 'All six sides' : 'Drag to look around' }
function drawScreen() { if (!eng) return; eng.stick(cube); eng.screen.draw(cube, turning && { axis: axisOf(turning.m), angle: turning.angle }); eng.screen.text(cube, caption(), `${cube.turns.length} turns`); touch() }
function choose(f) { selected = f; flat(false); aimCube(...FRONT_ON[f]); sync() }
const ease = t => t * t * (3 - 2 * t), tweens = new Map()
function tween(key, ms, step, done) { if (calm || !eng) { tweens.delete(key); step(1); done?.(); touch(); return } tweens.set(key, { t: 0, ms, step, done }) }
function aimCube(y, p) { if (!eng) return; const s = eng.screen, y0 = s.yaw, p0 = s.pitch, dy = Math.atan2(Math.sin(y - y0), Math.cos(y - y0)); tween('aim', 380, k => { s.yaw = y0 + dy * ease(k); s.pitch = p0 + (p - p0) * ease(k); drawScreen() }) }
function flat(v) { $('flat').setAttribute('aria-pressed', v); if (eng && eng.screen.flat !== v) { eng.screen.flat = v; drawScreen() } }
// Show a turn happening, then settle the state
function spin(m, after) {
  flat(false); turning = { m, angle: 0 }
  tween('turn', 480, k => { turning.angle = angleOf(m) * ease(k); eng && (eng.screen.beat = Math.sin(Math.PI * k), drawScreen()) }, () => { turning = null; after(); sync() })
}
function turn(rev) {
  if (turning) return
  const m = KEYS[selected] + (rev ? "'" : '')
  if (cube.preview === m) { $('note').textContent = 'That turn is already previewed. Keep it to turn again.'; return }
  if (eng && !facing()) aimCube(...FRONT_ON[selected].map((a, i) => a + [-.5, .42][i] * (selected === 1 || selected === 4 ? .6 : 1)))
  if (cube.preview) { const was = cube.preview; spin(inverse(was), () => { cube.discard(); queueMicrotask(() => turn(rev)) }); return }
  spin(m, () => cube.tryMove(m))
}
function facing() { const s = eng.screen, a = axisOf(KEYS[selected]), c = Math.cos(s.yaw), n = Math.sin(s.yaw), z = -n * a[0] + c * a[2]; return Math.sin(s.pitch) * a[1] + Math.cos(s.pitch) * z > .15 }
function back(fromPreview) {
  if (turning || !cube.turns.length) return
  const m = cube.turns.at(-1).m, focus = document.activeElement === $('drop')
  spin(inverse(m), () => { cube.undo(); if (focus) queueMicrotask(() => $('cw').focus({ preventScroll: true })) })
}
$('cw').onclick = () => turn(false); $('ccw').onclick = () => turn(true)
$('keep').onclick = () => { if (turning) return; const m = cube.keep(); sync(`Kept ${pretty(m)}.`); $('cw').focus({ preventScroll: true }) }
$('drop').onclick = () => back(true); $('undo').onclick = () => back(false)
$('scramble').onclick = () => { if (turning) return; cube.scramble(); aimCube(...REST); sync('Scrambled with 12 turns.') }
$('restart').onclick = () => { if (turning) return; cube.restart(); selected = 2; aimCube(...REST); sync('Back to the starting position.') }
$('flat').onclick = () => flat($('flat').getAttribute('aria-pressed') !== 'true')

// ---------- Dialogs ----------
let opener
function openDialog(d, from) { opener = from || document.activeElement; stopWalking(); if (document.pointerLockElement) document.exitPointerLock(); d.showModal(); d.scrollTop = 0; d.querySelector('[data-close]').focus({ preventScroll: true }) }
for (const d of all('dialog')) {
  d.querySelector('[data-close]').onclick = () => d.close()
  d.onclick = e => { if (e.target === d) { const r = d.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) d.close() } }
  d.onclose = () => { (opener?.isConnected && opener !== body ? opener : canvas).focus({ preventScroll: true }); touch(); if (view === 'walk') askToLook() }
}
const modal = () => !!document.querySelector('dialog[open]')
$('projects').onclick = e => openDialog($('showcase'), e.currentTarget)
$('propose').onclick = e => {
  if (!cube.preview || turning) return
  const p = cube.proposal(); $('propName').textContent = p.title; $('json').textContent = p.json; $('issue').href = p.issue; $('pr').href = p.pr; $('copy').textContent = 'Copy the move'; openDialog($('proposal'), e.currentTarget)
}
$('copy').onclick = async () => { try { await navigator.clipboard.writeText($('json').textContent); $('copy').textContent = 'Copied' } catch { const r = document.createRange(); r.selectNodeContents($('json')); getSelection().removeAllRanges(); getSelection().addRange(r); $('copy').textContent = 'Selected, copy it now' } }

// ---------- Room switches ----------
const pressed = (id, v) => $(id).setAttribute('aria-pressed', v)
function toggle(what) {
  if (!eng) return
  const S = eng.S
  if (what === 'blinds') { const v = $('blinds').getAttribute('aria-pressed') !== 'true', a = S.closed; pressed('blinds', v); tween('blinds', 1500, k => { S.closed = a + ((v ? 1 : 0) - a) * ease(k) }); say(v ? 'Blinds down' : 'Blinds up') }
  if (what === 'lamps') { const v = $('lamps').getAttribute('aria-pressed') !== 'true', a = S.lamps; pressed('lamps', v); tween('lamps', 320, k => { S.lamps = a + ((v ? 1 : 0) - a) * k }); say(v ? 'Lamps on' : 'Lamps off') }
  if (what === 'power') { const v = $('power').getAttribute('aria-pressed') !== 'true', a = eng.T.uOn.value; pressed('power', v); $('panel').inert = !v; $('panel').style.opacity = v ? '' : .45; tween('power', v ? 1100 : 380, k => { eng.T.uOn.value = a + ((v ? 1 : 0) - a) * k; S.screen = Math.max(0, eng.T.uOn.value * 1.4 - .4) }); say(v ? 'Screen on' : 'Screen off') }
  touch()
}
for (const id of ['blinds', 'lamps', 'power']) $(id).onclick = () => toggle(id)
const say = t => { $('say').textContent = t }
function setCalm(v) { calm = v; pressed('motion', !v); if (eng) { eng.T.uCalm.value = v ? 0 : 1; eng.room.shared.uSway.value = v ? 0 : 1 } touch() }
$('motion').onclick = () => setCalm(!calm); wish.addEventListener('change', () => setCalm(wish.matches)); setCalm(calm)
$('reset').onclick = () => { if (view === 'walk') { walker.reset(); input.releaseAll(); say('Back at the start') } else if (view === 'room') { orbit = { ...HOME }; aimView() } else { aimCube(...REST); zoom = 1; aimView() } touch() }

// ---------- Cameras ----------
const pose = { p: new THREE.Vector3(), q: new THREE.Quaternion(), fov: 45, ox: 0, oy: 0 }, from = { p: new THREE.Vector3(), q: new THREE.Quaternion() }, to = { p: new THREE.Vector3(), q: new THREE.Quaternion() }
const HOME = { yaw: 0, pitch: 0, fov: 1 }; let orbit = { ...HOME }, zoom = 1, par = { x: 0, y: 0, tx: 0, ty: 0 }, moving = 0
const look = new THREE.Matrix4(), UPV = new THREE.Vector3(0, 1, 0), rad = Math.PI / 180, size = { w: 1, h: 1 }
const euler = new THREE.Euler(0, 0, 0, 'YXZ')
function wanted(o) {
  const { w, h } = size, a = w / h
  o.ox = o.oy = 0
  if (view === 'cube') {
    const b = eng.live.crt.box, c = b.getCenter(new THREE.Vector3()), tall = a < 1 || w <= 720, r = $('panel').getBoundingClientRect()
    // The part of the window the panel leaves free
    const free = tall ? { x: 0, y: 52, w, h: Math.max(160, r.top - 60) } : { x: 0, y: 40, w: Math.max(260, r.left - 6), h: h - 100 }
    const d = .92, need = Math.min(free.w / (tall ? .47 : .80), free.h / (tall ? .49 : .60)) * zoom, tan = h / need / 2 / d
    o.fov = Math.min(74, 2 * Math.atan(tan) / rad)
    const dir = new THREE.Vector3(.115 + par.x * .035, .10 - par.y * .02, .985).normalize(); c.y -= tall ? .005 : .03
    o.p.copy(c).addScaledVector(dir, d); look.lookAt(o.p, c, UPV); o.q.setFromRotationMatrix(look)
    o.ox = w / 2 - (free.x + free.w / 2); o.oy = h / 2 - (free.y + free.h / 2)
  } else if (view === 'room') {
    const t = new THREE.Vector3(-.85, .90, -1.05), base = new THREE.Vector3(2.05, 1.62, 1.80).sub(t), s = new THREE.Spherical().setFromVector3(base)
    s.theta += orbit.yaw; s.phi = Math.max(.72, Math.min(1.52, s.phi + orbit.pitch)); o.p.setFromSpherical(s).add(t)
    // Stay inside the walls and above the furniture
    o.p.x = Math.max(-2.1, Math.min(2.2, o.p.x)); o.p.z = Math.max(-1.0, Math.min(1.86, o.p.z)); o.p.y = Math.max(1.0, Math.min(2.35, o.p.y))
    look.lookAt(o.p, t, UPV); o.q.setFromRotationMatrix(look)
    o.fov = Math.min(80, 2 * Math.atan(Math.tan(26 * rad) * Math.max(1, Math.min(1.75, 1.6 / a))) / rad) * orbit.fov
  } else {
    const e = walker.eye(calm); o.p.set(e.x, e.y, e.z); euler.set(walker.pitch, walker.yaw, 0); o.q.setFromEuler(euler); o.fov = a < 1 ? 76 : 66
  }
}
function aimView() { touch() }
function go(v) {
  if (v === view && v !== 'walk') return
  from.p.copy(pose.p); from.q.copy(pose.q); from.fov = pose.fov; from.ox = pose.ox; from.oy = pose.oy
  if (view === 'walk' && document.pointerLockElement) document.exitPointerLock()
  stopWalking(); if (v === 'walk' && view !== 'walk') { walker.halt() }
  view = v; body.dataset.view = v; for (const b of all('[data-go]')) b.setAttribute('aria-pressed', b.dataset.go === v)
  moving = 0; tween('view', 950, k => { moving = 1 - k }); cue(null); eng.hover.value = 0
  say({ cube: 'Cube view', room: 'Room view. Drag to look around.', walk: 'Walk view' }[v]); hint(v === 'room' ? 'Drag to look around. Tap the picture, the lamps or the blinds.' : '')
  if (v === 'walk') { canvas.focus({ preventScroll: true }); askToLook() }
}
for (const b of all('[data-go]')) b.onclick = () => { go(b.dataset.go); if (b.dataset.go === 'walk' && !coarse.matches) lock() }

// ---------- Walking ----------
let locked = false, dragLook = null, noLock = false
const DRAGGING = 'Drag to look. W A S D or arrow keys to walk.'
function hint(t) { $('ask').textContent = t; $('ask').classList.toggle('on', !!t); clearTimeout(hint.t); if (t && !(view === 'walk' && t.startsWith('Click'))) hint.t = setTimeout(() => $('ask').classList.remove('on'), 6500) }
function askToLook() { if (view !== 'walk' || locked) return; hint(body.classList.contains('touch') ? 'Left thumb walks, right thumb looks. Tap things to use them.' : noLock ? DRAGGING : 'Click to look with the mouse. W A S D or arrow keys to walk, Esc to let go.') }
function stopWalking() { input.releaseAll(); walker?.halt(); dragLook = null; $('stick').classList.remove('on'); canvas.classList.remove('held') }
// Some places (embedded previews, some browsers) refuse the mouse. Dragging works everywhere
function refuse() { if (!noLock) { noLock = true; if (view === 'walk') hint('The mouse can\'t be held here. ' + DRAGGING) } }
function lock() { if (noLock || modal() || locked || !canvas.requestPointerLock) { if (!canvas.requestPointerLock) refuse(); return } try { const r = canvas.requestPointerLock({ unadjustedMovement: false }); r?.catch?.(e => { if (e?.name !== 'InvalidStateError' || !lock.tried) { lock.tried = true } refuse() }) } catch { refuse() } }
document.addEventListener('pointerlockerror', refuse)
document.addEventListener('pointerlockchange', () => { locked = document.pointerLockElement === canvas; if (locked) hint(''); else if (view === 'walk') { stopWalking(); if (!modal()) askToLook() } })
document.addEventListener('mousemove', e => { if (locked && view === 'walk') { walker.look(Math.max(-90, Math.min(90, e.movementX)) * .0022, Math.max(-90, Math.min(90, e.movementY)) * .0022); touch() } })
for (const ev of ['blur', 'pagehide']) addEventListener(ev, stopWalking)
document.addEventListener('visibilitychange', () => { stopWalking(); last = 0; touch() })
canvas.addEventListener('blur', () => { input.keys.clear(); walker?.halt() })

// ---------- Things you can use ----------
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(); let aimed = null
function under(x, y) { ndc.set(x / size.w * 2 - 1, 1 - y / size.h * 2); ray.setFromCamera(ndc, eng.cam); return pick(ray.ray.origin.toArray(), ray.ray.direction.toArray(), eng.things, eng.solids, view === 'walk' ? 2.7 : Infinity)?.thing || null }
function cue(t) { if (t === aimed) return; aimed = t; eng.hover.value = t?.name === 'frame' ? 1 : 0; touch(); $('cross').classList.toggle('on', !!t); $('cue').classList.toggle('on', !!t); if (t) $('cue').innerHTML = (view === 'walk' && !body.classList.contains('touch') ? '<b>E</b>' : '') + t.label }
function use(t) {
  if (!t) return
  if (t.name === 'frame') openDialog($('showcase'), canvas)
  else if (t.name === 'screen') { if ($('power').getAttribute('aria-pressed') !== 'true') toggle('power'); go('cube') }
  else if (t.name === 'cube') { go('cube') }
  else toggle(t.name)
}

// ---------- Pointer ----------
let held = null, pinch = null; const fingers = new Map()
canvas.addEventListener('pointerdown', e => {
  if (!eng || (e.button > 0)) return
  canvas.focus({ preventScroll: true }); const t = e.timeStamp
  if (e.pointerType === 'touch') body.classList.add('touch')
  if (view === 'walk') {
    if (e.pointerType === 'touch') { canvas.setPointerCapture(e.pointerId); const p = input.touchStart(e.pointerId, e.clientX, e.clientY, size.w, size.h, t); if (p.steer) stick(e.clientX, e.clientY, 0, 0) }
    else if (locked) use(aimed)
    else { canvas.setPointerCapture(e.pointerId); dragLook = { x: e.clientX, y: e.clientY, moved: 0 } }
    return
  }
  try { canvas.setPointerCapture(e.pointerId) } catch {}
  fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size === 2) { const [a, b] = fingers.values(); pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), z: view === 'cube' ? zoom : orbit.fov }; held = null; return }
  held = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, moved: false, on: view === 'cube' && under(e.clientX, e.clientY)?.name === 'screen' }; canvas.classList.add('held'); if (held.on) tweens.delete('aim')
})
canvas.addEventListener('pointermove', e => {
  if (!eng) return
  if (view === 'walk') {
    if (e.pointerType === 'touch') { const d = input.touchMove(e.pointerId, e.clientX, e.clientY); if (d) walker.look(d.dx * .0055, d.dy * .0055); const s = input.stick; if (s?.id === e.pointerId) stick(s.x0, s.z0 ?? s.y0, s.x, s.z) }
    else if (dragLook && !locked) { const dx = e.clientX - dragLook.x, dy = e.clientY - dragLook.y; dragLook.x = e.clientX; dragLook.y = e.clientY; dragLook.moved += Math.abs(dx) + Math.abs(dy); walker.look(-dx * .0042, -dy * .0042) }
    touch(); return
  }
  if (fingers.has(e.pointerId)) fingers.set(e.pointerId, [e.clientX, e.clientY])
  if (pinch && fingers.size === 2) { const [a, b] = fingers.values(), k = Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d; setZoom(view === 'cube' ? pinch.z * k : pinch.z / k); return }
  if (held) {
    const dx = e.clientX - held.x, dy = e.clientY - held.y; held.x = e.clientX; held.y = e.clientY; if (Math.hypot(e.clientX - held.x0, e.clientY - held.y0) > 6) held.moved = true
    if (!held.moved) return
    if (view === 'cube') { if (held.on && !eng.screen.flat) { eng.screen.yaw += dx / 105; eng.screen.pitch = Math.max(-1.57, Math.min(1.57, eng.screen.pitch + dy / 105)); drawScreen() } }
    else swing(-dx * .0042, -dy * .003)
    touch(); return
  }
  if (e.pointerType === 'mouse') {
    if (view === 'cube') { par.tx = e.clientX / size.w * 2 - 1; par.ty = e.clientY / size.h * 2 - 1; canvas.classList.toggle('point', false) }
    else { const t = under(e.clientX, e.clientY); cue(t); canvas.classList.toggle('point', !!t); if (t) { $('cue').style.left = Math.max(90, Math.min(size.w - 90, e.clientX)) + 'px'; $('cue').style.top = Math.min(size.h - 130, e.clientY + 24) + 'px' } }
    touch()
  }
})
function release(e, cancelled) {
  if (!eng) return
  if (view === 'walk') {
    if (e.pointerType === 'touch') { const p = input.touches.get(e.pointerId), tap = input.touchEnd(e.pointerId, e.timeStamp, cancelled); if (!input.stick) { $('stick').classList.remove('on') } if (tap && p) use(under(p.x, p.y)); if (!input.active) walker.halt() }
    else if (dragLook) { const still = dragLook.moved < 5; dragLook = null; if (still && !cancelled) { const t = under(e.clientX, e.clientY); if (t) use(t); else lock() } }
    return
  }
  fingers.delete(e.pointerId); if (fingers.size < 2) pinch = null
  const h = held; held = null; canvas.classList.remove('held')
  if (h && !h.moved && !cancelled) { const t = under(e.clientX, e.clientY); if (view === 'room') use(t); else if (t?.name === 'screen' && $('power').getAttribute('aria-pressed') !== 'true') toggle('power') }
}
canvas.addEventListener('pointerup', e => release(e, false)); canvas.addEventListener('pointercancel', e => release(e, true)); canvas.addEventListener('lostpointercapture', e => { if (held || dragLook || input.touches.has(e.pointerId) || fingers.has(e.pointerId)) release(e, true) })
canvas.addEventListener('contextmenu', e => e.preventDefault())
canvas.addEventListener('wheel', e => { e.preventDefault(); if (!eng || view === 'walk') return; const k = Math.exp(Math.max(-80, Math.min(80, e.deltaY)) * .0016); setZoom(view === 'cube' ? zoom / k : orbit.fov * k) }, { passive: false })
function setZoom(z) { if (view === 'cube') zoom = Math.max(.62, Math.min(1.75, z)); else orbit.fov = Math.max(.5, Math.min(1.15, z)); touch() }
function swing(y, p) { orbit.yaw = Math.max(-.62, Math.min(.42, orbit.yaw + y)); orbit.pitch = Math.max(-.42, Math.min(.20, orbit.pitch + p)); touch() }
function stick(x, y, sx, sz) { const s = $('stick'); s.classList.add('on'); s.style.left = x + 'px'; s.style.top = y + 'px'; s.firstElementChild.style.translate = `${sx * 40}px ${-sz * 40}px` }
const jump = $('jump'); jump.addEventListener('pointerdown', e => { e.preventDefault(); input.jumpHeld = true; touch() }); for (const n of ['pointerup', 'pointercancel', 'pointerleave', 'lostpointercapture']) jump.addEventListener(n, () => { input.jumpHeld = false })
jump.addEventListener('click', e => { if (!e.detail) { input.jumpHeld = true; setTimeout(() => { input.jumpHeld = false }, 80) } })

// ---------- Keyboard, while the room itself has focus ----------
canvas.addEventListener('keydown', e => {
  if (!eng || e.ctrlKey || e.metaKey || e.altKey || modal()) return
  const k = e.code, arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[k]; let did = true
  if (view === 'walk') {
    if (input.key(k, true)) { }
    else if (k === 'KeyE' || k === 'Enter') { if (!e.repeat) use(aimed) }
    else if (k === 'KeyR') { walker.reset(); input.releaseAll() }
    else if (k === 'KeyC') go('cube')
    else did = false
  } else if (arrow) { if (view === 'cube') { tweens.delete('aim'); eng.screen.yaw += arrow[0] * .2; eng.screen.pitch = Math.max(-1.57, Math.min(1.57, eng.screen.pitch + arrow[1] * .2)); drawScreen() } else swing(arrow[0] * .08, arrow[1] * .06) }
  else if (k === 'Equal' || k === 'Minus') setZoom((view === 'cube') === (k === 'Equal') ? (view === 'cube' ? zoom : orbit.fov) * 1.1 : (view === 'cube' ? zoom : orbit.fov) / 1.1)
  else if (k === 'Escape' && view !== 'cube') go('cube')
  else did = false
  if (did) { e.preventDefault(); touch() }
})
addEventListener('keyup', e => { if (input.key(e.code, false)) touch() })

// ---------- Frame loop ----------
let renderer, tier, scale, last = 0, clock = 0, slow = 0, acc = 0, count = 0
const stats = { frames: 0, ms: 0, worst: 0, load: 0, tier: '', scale: 0 }; if (query.has('stats')) { const p = document.createElement('pre'); p.id = 'stats'; p.style.cssText = 'position:fixed;left:12px;top:62px;z-index:9;margin:0;pointer-events:none;max-height:none;font-size:12px'; body.append(p); stats.el = p }
function resize() { size.w = innerWidth; size.h = innerHeight; if (!eng) return; const d = Math.min(devicePixelRatio || 1, tier.dpr) * scale; renderer.setPixelRatio(1); renderer.setSize(Math.max(2, Math.round(size.w * d)), Math.max(2, Math.round(size.h * d)), false); eng.size(renderer.domElement.width, renderer.domElement.height); touch() }
function frame(now) {
  requestAnimationFrame(frame)
  if (lost || document.hidden || !eng) { last = 0; return }
  const raw = last ? (now - last) / 1000 : 1 / 60, dt = Math.min(raw, .1); last = now
  if (modal()) { if (dirty <= 0) return }
  for (const [k, t] of [...tweens]) { t.t = Math.min(1, t.t + dt * 1000 / t.ms); if (t.t >= 1) tweens.delete(k); t.step(t.t); if (t.t >= 1) t.done?.(); touch() }
  if (view === 'walk' && !modal()) {
    const s = input.state(); if (s.turn) { walker.look(-s.turn * 1.9 * dt, 0) }
    const p = walker.p.join(), y = walker.yaw; walker.update(dt, moving > .4 ? {} : s); if (p !== walker.p.join() || s.turn || walker.dip > .001) touch()
  }
  const pk = 1 - Math.exp(-5 * dt); if (view === 'cube' && !calm && Math.abs(par.tx - par.x) + Math.abs(par.ty - par.y) > .002) { par.x += (par.tx - par.x) * pk; par.y += (par.ty - par.y) * pk; touch() }
  // With motion off nothing moves by itself, so nothing needs drawing until something changes
  if (calm && dirty <= 0) return
  dirty--; if (!calm) clock += dt
  wanted(pose); if (moving > 0) { const k = 1 - Math.pow(moving, 3); pose.p.lerpVectors(from.p, pose.p, k); pose.q.slerpQuaternions(from.q, pose.q.clone(), k); pose.fov = from.fov + (pose.fov - from.fov) * k; pose.ox = from.ox + (pose.ox - from.ox) * k; pose.oy = from.oy + (pose.oy - from.oy) * k }
  const c = eng.cam; c.position.copy(pose.p); c.quaternion.copy(pose.q); c.fov = pose.fov; const s = renderer.domElement.width / size.w; if (pose.ox || pose.oy) c.setViewOffset(size.w * s, size.h * s, pose.ox * s, pose.oy * s, size.w * s, size.h * s); else c.clearViewOffset()
  const info = eng.frame(clock)
  if (view === 'walk' && !modal()) { cue(moving ? null : under(size.w / 2, size.h / 2)); $('cue').style.left = $('cue').style.top = '' }
  // Give up resolution, then light shafts, before giving up smoothness
  if (raw < .25) { acc += raw; count++; stats.worst = Math.max(stats.worst, raw * 1000) }
  if (count >= 45) { const ms = acc / count * 1000; stats.ms = ms; if (stats.el) stats.el.textContent = `${ms.toFixed(1)} ms  worst ${stats.worst.toFixed(0)} ms\n${renderer.domElement.width} x ${renderer.domElement.height}  scale ${scale.toFixed(2)}  ${tier.name}\n${info.calls} draws  ${(info.tris / 1000).toFixed(0)}k triangles\nloaded in ${(stats.load / 1000).toFixed(1)} s`; stats.worst = acc = count = 0
    if (!query.has('scale')) { if (ms > 24 && scale > .5) { scale = Math.max(.5, scale * (ms > 45 ? .7 : .85)); slow++; resize() } else if (ms < 11 && scale < 1 && slow < 3) { scale = Math.min(1, scale * 1.12); resize() } } }
}
addEventListener('resize', resize)

// ---------- Start ----------
function trouble(t) { $('trouble').hidden = false; $('trouble').firstElementChild.textContent = t }
$('again').onclick = () => location.reload()
function plain(why) { body.classList.remove('loading'); body.classList.add('flat'); view = 'cube'; body.dataset.view = 'cube'; eng = null; sync(); trouble(why); $('note').textContent = 'Pick a side, then turn it. The six pictures above show every side.' }
canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); lost = true; stopWalking(); trouble('The graphics stopped. Your cube is still here. Reload to bring the room back.') })
canvas.addEventListener('webglcontextrestored', () => location.reload())
async function start() {
  sync(); size.w = innerWidth; size.h = innerHeight
  const t0 = performance.now(), text = $('pack').textContent; $('pack').textContent = ''
  await new Promise(r => setTimeout(r, 30))
  const raw = atob(text), bytes = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
  const pack = await unpack(bytes), urls = {}, url = k => urls[k] ||= URL.createObjectURL(new Blob([pack.file(k)], { type: 'image/webp' }))
  showcase(PROJECTS, url)
  if (query.has('flat')) return plain('Showing the simple version.')
  const mem = navigator.deviceMemory || 8, name = query.get('quality') || (coarse.matches || mem <= 4 ? 'medium' : 'high'); tier = { ...(TIERS[name] || TIERS.high), name }; scale = +query.get('scale') || 1
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance' }) } catch { return plain('This browser can\'t draw 3D here, so this is the simple version. The cube and the projects still work.') }
  const logos = {}; await Promise.all([document.fonts.load('500 40px ibm-plex-sans').catch(() => { }), ...PROJECTS.filter(p => p.logo !== false).map(async p => { const i = new Image(); i.src = url(`p/${p.id}-logo.webp`); try { await i.decode(); logos[p.id] = i } catch { } })])
  const built = await makeEngine({ renderer, bytes: pack, tier, projects: PROJECTS, logos, canvas: (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h }), progress: k => { $('load').querySelector('i').style.scale = .15 + .75 * k + ' 1' },
    decode: async b => { const im = await createImageBitmap(new Blob([b], { type: 'image/webp' }), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }); return new THREE.Texture(im) } })
  eng = built; walker = new Walker(ROOM, eng.solids, SPAWN); setCalm(calm); resize(); sync(); wanted(pose)
  if (location.hash === '#room' || location.hash === '#walk') { go(location.hash.slice(1)); tweens.delete('view'); moving = 0 }
  // Draw once behind the loading picture so the first visible frame is complete
  eng.frame(0); stats.load = performance.now() - t0; body.classList.remove('loading'); if (!calm) { eng.T.uOn.value = 0; tween('power', 1300, k => { eng.T.uOn.value = k }) }
  window.oneCube = { stats, cube, eng, walker, go, get view() { return view } }
  requestAnimationFrame(frame)
}
start().catch(e => { console.error(e); plain('The room didn\'t load, so this is the simple version. The cube and the projects still work.') })
