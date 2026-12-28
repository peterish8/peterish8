import { cameraFor, HOME } from './views.js'
import * as THREE from 'three'
import { makeEngine, unpack, TIERS } from './engine.js'
import { Cube, FACES, KEYS, COLORS, COLOR_NAMES, axisOf, angleOf, inverse } from './cube.js'
import { FRONT_ON, REST } from './screen.js'
import { makeWeb } from './web.js'
import { makePane } from './pane.js'
import { Walker, pick } from './walk.js'
import { Input } from './input.js'
import { ROOM, SPAWN } from './layout.js'
import { Sound } from './sound.js'
import { showcase } from './showcase.js'
import PROJECTS from '../projects/projects.json'

const $ = s => document.getElementById(s), body = document.body, canvas = $('view'), all = s => [...document.querySelectorAll(s)]
const cube = new Cube(), input = new Input(), sound = new Sound(), query = new URLSearchParams(location.search)
const wish = matchMedia('(prefers-reduced-motion:reduce)'), coarse = matchMedia('(pointer:coarse)')
let eng, walker, view = 'cube', calm = wish.matches, selected = 2, turning = null, dirty = 4, lost = false
let desk = null // the computer's browser, once the room is there
if (coarse.matches) body.classList.add('touch')
const me = $('me').querySelector('img'); me.onerror = () => { me.onerror = null; me.src = me.dataset.copy }
if (me.complete && !me.naturalWidth) me.onerror() // It may have failed before this ran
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
  d.onclose = () => { if (d.id === 'photo') filed(); (opener?.isConnected && opener !== body ? opener : canvas).focus({ preventScroll: true }); touch(); if (view === 'walk') askToLook() }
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
  if (what === 'lamps') { const v = $('lamps').getAttribute('aria-pressed') !== 'true', a = S.lamps; if (v && !Object.values(S.on).some(Boolean)) for (const k in S.on) S.on[k] = 1; pressed('lamps', v); tween('lamps', 320, k => { S.lamps = a + ((v ? 1 : 0) - a) * k }); sound.fx('click'); say(v ? 'Lamps on' : 'Lamps off') }
  if (what === 'power') { desk?.pause(); const v = $('power').getAttribute('aria-pressed') !== 'true', a = eng.T.uOn.value; pressed('power', v); $('panel').inert = !v; $('panel').style.opacity = v ? '' : .45; tween('power', v ? 1100 : 380, k => { eng.T.uOn.value = a + ((v ? 1 : 0) - a) * k; S.screen = Math.max(0, eng.T.uOn.value * 1.4 - .4) }); say(v ? 'Screen on' : 'Screen off') }
  touch()
}
for (const id of ['blinds', 'lamps', 'power']) $(id).onclick = () => toggle(id)
// One lamp. With everything off, it is the only one that comes on
function flipLamp(k) {
  const S = eng.S, off = $('lamps').getAttribute('aria-pressed') !== 'true'; if (off) for (const j in S.on) S.on[j] = 0
  const a = S.on[k], b = off || a < .5 ? 1 : 0; S.on[k] = b
  if (off) toggle('lamps'); else sound.fx('click')
  if (!Object.values(S.on).some(x => x > .5)) { toggle('lamps'); S.on[k] = 1 } else if (!off) tween('lamp' + k, 260, t => { S.on[k] = a + (b - a) * t })
  say(eng.things.find(t => t.lamp === k).title + (b ? ' on' : ' off')); touch()
}
$('sound').onclick = () => { const v = !sound.on; sound.mute(!v); pressed('sound', v); if (v && eng?.toys.s.play) sound.play(); say(v ? 'Sound on' : 'Sound off') }
const say = t => { $('say').textContent = t }
function setCalm(v) { calm = v; body.classList.toggle('calm', v); pressed('motion', !v); if (eng) { eng.T.uCalm.value = v ? 0 : 1; eng.room.shared.uSway.value = v ? 0 : 1 } touch() }
$('motion').onclick = () => setCalm(!calm); wish.addEventListener('change', () => setCalm(wish.matches)); setCalm(calm)
$('reset').onclick = () => { letGo(true); if (seat) stand(); if (view === 'walk') { walker.reset(); input.releaseAll(); say('Back at the start') } else if (view === 'room') { orbit = { ...HOME }; aimView() } else { aimCube(...REST); zoom = 1; aimView() } touch() }

// ---------- The computer's browser ----------
// Where the pointer meets the glass, in the tube's own units
const lit = () => $('power').getAttribute('aria-pressed') === 'true'
function glass(e) { if (!lit()) return null; ndc.set(e.clientX / size.w * 2 - 1, 1 - e.clientY / size.h * 2); ray.setFromCamera(ndc, eng.cam); return eng.screen.at(ray.ray, eng.live.crt.geometry, eng.room.shared.uLo.value, eng.room.shared.uHi.value) }
function startDesk(web, url, screen, changed) {
  web.calm = calm; web.touch = body.classList.contains('touch'); canvas.setAttribute('aria-describedby', 'help webHelp')
  $('reset').addEventListener('click', () => { if (view === 'cube' && desk.on) desk.home() }); for (const ev of ['blur', 'pagehide']) addEventListener(ev, () => desk.pause()); document.addEventListener('visibilitychange', () => desk.pause())
  body.classList.add('desk'); desk = makePane({ $, web, say, screen, changed, hear: n => sound.fx(n), isTouch: () => web.touch, picture: async i => { const im = new Image(); im.src = url(`p/site-${i}.webp`); await im.decode(); return im } }); if (eng) eng.desk = desk
}
// Without 3D the browser gets a small flat screen of its own in the panel
function flatDesk(url) {
  const cv = Object.assign(document.createElement('canvas'), { id: 'tube', width: 1024, height: 772, tabIndex: 0 }), c = cv.getContext('2d'); if (!c) return
  cv.setAttribute('role', 'application'); cv.setAttribute('aria-label', 'Browser screen'); cv.setAttribute('aria-describedby', 'webHelp'); c.scale(2, 2); $('webPane').prepend(cv)
  const web = makeWeb({ canvas: (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h }), seed: Date.now() }), at = e => { const r = cv.getBoundingClientRect(); return { x: (e.clientX - r.left) / r.width * 512, y: (e.clientY - r.top) / r.height * 386 } }
  let t0 = 0, y0 = null, far = false; const loop = t => { if (!desk.on) { t0 = 0; return } requestAnimationFrame(loop); const dt = t0 ? Math.min(.1, (t - t0) / 1000) : 0; t0 = t; if (!modal() && !document.hidden && web.update(dt)) web.paint(c) }
  startDesk(web, url, () => cv.focus({ preventScroll: true }), p => { if (p === 'web') requestAnimationFrame(loop) })
  cv.onpointerdown = e => { if (e.button > 0) return; cv.setPointerCapture(e.pointerId); web.touch = e.pointerType !== 'mouse'; y0 = e.clientY; far = false; desk.press(at(e), e.clientY) }
  cv.onpointermove = e => { if (y0 === null) { cv.style.cursor = desk.hover(at(e)) ? 'pointer' : ''; return } far ||= Math.abs(e.clientY - y0) > 6; desk.drag(at(e), e.clientY, far) }
  cv.onpointerup = e => { y0 = null; desk.lift(at(e), far, false) }; cv.onpointercancel = () => { y0 = null; desk.lift(null, far, true) }
  cv.addEventListener('wheel', e => { if (desk.wheel(e)) e.preventDefault() }, { passive: false }); cv.onkeydown = e => { if (e.ctrlKey || e.metaKey || e.altKey) return; const r = desk.key(e); if (r && r !== 'type') e.preventDefault() }
}

// ---------- Cameras ----------
// Moves start and stop without a jolt, and take longer the farther they go
const glide = t => t * t * t * (10 - 15 * t + 6 * t * t)
const pose = { p: new THREE.Vector3(), q: new THREE.Quaternion(), fov: 45, ox: 0, oy: 0 }, from = { p: new THREE.Vector3(), q: new THREE.Quaternion() }, to = { p: new THREE.Vector3(), q: new THREE.Quaternion() }
let orbit = { ...HOME }, zoom = 1, par = { x: 0, y: 0, tx: 0, ty: 0 }, moving = 0
const size = { w: 1, h: 1 }
const wanted = o => cameraFor(view, { ...size, panel: view === 'cube' ? $('panel').getBoundingClientRect() : null, box: eng.live.crt.box, par, zoom, orbit, walker, calm, seat, turn: seat?.free ? glance : null, near: desk?.on }, o)
function aimView() { touch() }
function depart(ms = 950) { from.p.copy(pose.p); from.q.copy(pose.q); from.fov = pose.fov; from.ox = pose.ox; from.oy = pose.oy; moving = calm ? 0 : 1; wanted(to); const far = from.p.distanceTo(to.p), turn = 2 * Math.acos(Math.min(1, Math.abs(from.q.dot(to.q)))); tween('view', ms * Math.max(.75, Math.min(1.5, .5 + far * .22 + turn * .28)), k => { moving = 1 - k }) }
// Sitting down, or leaning in to look at something. Moving, Esc or Step back gets you up again
let seat = null, seatName = '', glance = { yaw: 0, pitch: 0 }, heading = null
function settleAt(name) {
  if (seatName === name) return
  if (view !== 'walk') go('walk')
  if (document.pointerLockElement && !eng.toys.places[name].free) document.exitPointerLock()
  letGo(true); stopWalking(); if (seatName === 'arcade') eng.toys.act.arcade(false); seat = eng.toys.places[name]; seatName = eng.toys.s.seat = name; depart(name === 'arcade' ? 700 : 850); glance = { yaw: 0, pitch: 0 }; heading = null; body.classList.add('seated'); cue(null)
  if (name === 'arcade') { eng.toys.act.arcade(true); hint(body.classList.contains('touch') ? 'Drag anywhere to steer. Fence off the dark and keep clear of the teal shades.' : 'Arrow keys or W A S D steer. Fence off the dark and keep clear of the teal shades.') }
  else hint(body.classList.contains('touch') ? '' : seat.free ? 'Drag to look around. Move or press Esc to get up.' : name === 'cards' || name === 'timer' ? 'E uses it again. Move or press Esc to step back.' : 'Move or press Esc to step back.')
}
function stand() {
  if (!seat) return
  if (seatName === 'arcade') eng.toys.act.arcade(false); seat = null; seatName = eng.toys.s.seat = ''; depart(650); body.classList.remove('seated'); stopWalking(); hint(''); touch(); if (document.activeElement === $('leave') || document.activeElement === body) canvas.focus({ preventScroll: true })
}
$('leave').onclick = () => { if (holding()) letGo(true); else stand() }
function lookBy(dx, dy) { if (!seat) walker.look(dx, dy); else if (seat.free) { glance.yaw = Math.max(-1.5, Math.min(1.5, glance.yaw - dx)); glance.pitch = Math.max(-.9, Math.min(.8, glance.pitch - dy)) } }
function go(v) {
  if (v === view && v !== 'walk') return
  if (v !== 'walk') letGo(true)
  if (v !== 'walk' || view === 'walk') stand()
  if (view === 'walk' && document.pointerLockElement) document.exitPointerLock()
  stopWalking(); if (v === 'walk' && view !== 'walk') { walker.halt() }
  view = v; body.dataset.view = v; for (const b of all('[data-go]')) b.setAttribute('aria-pressed', b.dataset.go === v)
  if (!seat) depart(); cue(null); eng.hover.value = 0
  say({ cube: 'Cube view', room: 'Room view. Drag to look around.', walk: 'Walk view' }[v]); hint(v === 'room' ? 'Drag to look around. Tap the lamps, the record player, the arcade or anything else that looks useful.' : '')
  if (v === 'walk') { canvas.focus({ preventScroll: true }); askToLook() }
}
for (const b of all('[data-go]')) b.onclick = () => { if (b.dataset.go === 'cube') desk?.run('cube'); go(b.dataset.go); if (b.dataset.go === 'walk' && !coarse.matches) lock() }

// ---------- Walking ----------
let locked = false, dragLook = null, noLock = false, hadLock = false
const DRAGGING = 'Drag to look. W A S D or arrow keys to walk.'
function hint(t) { $('ask').textContent = t; $('ask').classList.toggle('on', !!t); clearTimeout(hint.t); if (t && !(view === 'walk' && t.startsWith('Click'))) hint.t = setTimeout(() => $('ask').classList.remove('on'), 6500) }
function askToLook() { if (view !== 'walk' || locked) return; hint(body.classList.contains('touch') ? 'Left thumb walks, right thumb looks. Tap things to use them.' : noLock ? DRAGGING : 'Click to look with the mouse. W A S D or arrow keys to walk, E to use things, Esc to let go.') }
function stopWalking() { input.releaseAll(); walker?.halt(); dragLook = null; $('stick').classList.remove('on'); canvas.classList.remove('held') }
// Some places (embedded previews, some browsers) refuse the mouse. Dragging works everywhere
function refuse() { if (hadLock) { askToLook(); return } if (!noLock) { noLock = true; if (view === 'walk') hint('The mouse can\'t be held here. ' + DRAGGING) } }
function lock() { if (noLock || modal() || locked || !canvas.requestPointerLock) { if (!canvas.requestPointerLock) refuse(); return } try { const r = canvas.requestPointerLock({ unadjustedMovement: false }); r?.catch?.(refuse) } catch { refuse() } }
document.addEventListener('pointerlockerror', refuse)
document.addEventListener('pointerlockchange', () => { locked = document.pointerLockElement === canvas; if (locked) { hadLock = true; hint('') } else if (view === 'walk') { stopWalking(); if (!modal()) askToLook() } })
document.addEventListener('mousemove', e => { if (locked && view === 'walk') { lookBy(Math.max(-90, Math.min(90, e.movementX)) * .0022, Math.max(-90, Math.min(90, e.movementY)) * .0022); touch() } })
for (const ev of ['blur', 'pagehide']) addEventListener(ev, stopWalking)
document.addEventListener('visibilitychange', () => { document.hidden ? sound.quiet() : sound.back(); stopWalking(); last = 0; touch() })
canvas.addEventListener('blur', () => { input.keys.clear(); walker?.halt() })

// ---------- Things you can use ----------
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(); let aimed = null
function under(x, y) { ndc.set(x / size.w * 2 - 1, 1 - y / size.h * 2); ray.setFromCamera(ndc, eng.cam); return pick(ray.ray.origin.toArray(), ray.ray.direction.toArray(), holding() ? eng.things.filter(t => t.name !== holding()) : eng.things, eng.solids, view === 'walk' ? 2.7 : Infinity)?.thing || null }
const text = t => typeof t.label === 'function' ? t.label() : t.label; let cueText = ''
function cue(t) {
  if (holding() && view === 'walk') t = THROW
  const w = t ? text(t) : ''; if (t === aimed && w === cueText) return
  aimed = t; cueText = w; eng.hover.value = t?.name === 'frame' ? 1 : 0; touch(); $('cross').classList.toggle('on', !!t); $('cue').classList.toggle('on', !!t); if (t) $('cue').innerHTML = (view === 'walk' && !body.classList.contains('touch') ? '<b>E</b>' : '') + w
}
const THROW = { name: 'throw', label: 'Throw' }, gaze = new THREE.Vector3(), holding = () => eng?.toys.play.held.name || null
const sight = () => { eng.cam.getWorldDirection(gaze); return { p: eng.cam.position.toArray(), f: gaze.toArray() } }, scene = () => ({ cam: sight(), walker: seat ? null : walker, view, calm })
// How loud something is from here, and how far to one side
function heard(at) { const p = eng.cam.position, e = eng.cam.matrixWorld.elements, d = [at[0] - p.x, at[1] - p.y, at[2] - p.z], l = Math.hypot(...d); return { gain: 1 / (1 + l * l * .10), pan: (d[0] * e[0] + d[1] * e[1] + d[2] * e[2]) / (l + .6) * .7 } }
function noise(name, at, gain = 1) { const h = at ? heard(at) : { gain: 1, pan: 0 }; sound.fx(name, { gain: gain * h.gain * 1.2, pan: h.pan }) }
// What a thing asks of the page after it was used
function told(r, t) {
  if (!r) return
  if (r.fx) noise(r.fx, r.at || t && t.min.map((x, i) => (x + t.max[i]) / 2), r.gain)
  if (r.music !== undefined) r.music ? sound.play() : sound.stop()
  if (r.side !== undefined) { sound.turnTo(r.side); if (r.side && !eng.toys.s.play) { eng.toys.act.record(); sound.play() } }
  if (r.wear) { const [what, on] = r.wear; body.classList.toggle('wear-' + what, on); if (what === 'phones') sound.ears(on) }
  if (r.blinds !== undefined) { const S = eng.S, a = S.closed, b = r.blinds; pressed('blinds', b === 1); tween('blinds', 1100, k => { S.closed = a + (b - a) * ease(k) }) }
  if (r.toggle) toggle(r.toggle)
  if (r.photo) snap = true
  if (r.hold) { body.classList.add('holding'); $('leave').textContent = 'Put it down'; hint(body.classList.contains('touch') ? 'Tap to throw it.' : 'Click or press E to throw it. Q puts it down.') }
  if (r.say) { say(r.say); if (!r.hold && t && (t.group !== 'Lights' || r.wear) || /^(The .* of|Stopped|Locked|Drawer open)/.test(r.say)) hint(r.say) }
  touch()
}
// Let go of what you carry: put it down, or throw it
function letGo(gently) { if (!holding()) return; const p = eng.toys.play, r = gently ? p.dropHeld(scene()) : p.throwHeld(scene()); body.classList.remove('holding'); $('leave').textContent = 'Step back'; hint(''); cue(null); told(r) }
function use(t) {
  if (!t) return
  if (t.carry && view !== 'walk') go('walk')
  if (t.carry && seat) stand()
  const n = t.name, acts = eng.toys.act
  if (n === 'frame') openDialog($('showcase'), canvas)
  else if (n === 'screen') { if ($('power').getAttribute('aria-pressed') !== 'true') toggle('power'); go('cube') }
  else if (n === 'cube') go('cube')
  else if (n === 'switch') toggle('lamps')
  else if (t.lamp) { flipLamp(t.lamp); if (t.lamp === 'ceiling') eng.toys.play.nudge?.(scene()) }
  else if (n === 'arcade') settleAt('arcade')
  else if (n === 'cards') { settleAt('cards'); told(acts.cards(), t) }
  else if (t.place && n !== 'timer') settleAt(t.place)
  else if (acts[n]) { told(acts[n](performance.now(), scene()), t); if (n === 'timer' && view !== 'walk') settleAt('timer') }
  else toggle(n)
}
// The one button you press on what is in front of you
const press1 = () => holding() ? letGo(false) : use(aimed)
// While you sit or look closely: use the thing in front of you again, or step back
const again = () => { if (seatName === 'cards' || seatName === 'timer') use(eng.things.find(t => t.name === seatName)); else if (seatName !== 'arcade') stand() }

// ---------- The same things as a plain list, for keyboards, screen readers and anyone in a hurry ----------
function listThings() {
  const box = $('list'), items = [...eng.things.filter(t => !t.twin), { name: 'power', title: 'Computer screen', label: 'Switch the screen', group: 'Lights', state: () => $('power').getAttribute('aria-pressed') === 'true' }], had = document.activeElement?.dataset?.name
  box.replaceChildren(...['Lights', 'Desk', 'Play', 'Room', 'Rest', 'Look closer'].filter(g => items.some(t => t.group === g)).map(g => {
    const s = document.createElement('section'), h = document.createElement('h3'), d = document.createElement('div'); h.textContent = g; s.append(h, d)
    for (const t of items.filter(t => t.group === g)) {
      const b = document.createElement('button'); b.dataset.name = t.name; b.textContent = t.title; b.title = text(t); if (t.state) b.setAttribute('aria-pressed', !!t.state())
      b.onclick = () => { if (t.place || t.carry || ['frame', 'screen', 'cube', 'camera'].includes(t.name)) { $('things').close(); canvas.focus({ preventScroll: true }); use(t) } else { t.name === 'power' ? toggle('power') : use(t); stir = performance.now() + 5000; listThings() } }
      d.append(b)
    }
    return s
  }))
  $('many').textContent = `${items.filter(t => t.group !== 'Look closer').length} things. Everything also works by clicking or tapping it in the room, and a reload puts it all back.`
  if (had) box.querySelector(`[data-name="${had}"]`)?.focus({ preventScroll: true })
}
$('use').onclick = e => { listThings(); openDialog($('things'), e.currentTarget) }
$('tidy').onclick = () => {
  const { toys, S } = eng, playing = toys.s.play; body.classList.remove('holding'); $('leave').textContent = 'Step back'; for (const r of toys.tidy()) told(r)
  if (playing) sound.stop(); sound.turnTo(0); for (const k in S.on) S.on[k] = 1; if ($('lamps').getAttribute('aria-pressed') !== 'true') toggle('lamps'); if ($('power').getAttribute('aria-pressed') !== 'true') toggle('power'); if (S.closed) told({ blinds: 0 })
  stir = performance.now() + 2000; listThings(); say('Everything is back in its place')
}
$('home').onclick = () => { $('things').close(); $('reset').click() }

// ---------- The instant camera: a picture of this very view. It stays in this window unless you save it ----------
let snap = false, print = ''
function develop() {
  const c = $('print'), k = c.getContext('2d'), v = renderer.domElement, s = Math.min(v.width, v.height) / eng.toys.play.zoom; c.width = 720; c.height = 860
  k.fillStyle = '#f5efe1'; k.fillRect(0, 0, 720, 860); k.imageSmoothingQuality = 'high'; k.drawImage(v, (v.width - s) / 2, (v.height - s) / 2, s, s, 40, 40, 640, 640)
  // A little fade in the blacks and corners, as instant film has
  k.fillStyle = 'rgba(255,214,160,.07)'; k.fillRect(40, 40, 640, 640); const g = k.createRadialGradient(360, 360, 260, 360, 360, 470); g.addColorStop(0, 'rgba(40,20,10,0)'); g.addColorStop(1, 'rgba(40,20,10,.34)'); k.fillStyle = g; k.fillRect(40, 40, 640, 640)
  k.fillStyle = '#5a4a3c'; k.font = '500 30px ibm-plex-sans, Arial, sans-serif'; k.textAlign = 'center'; k.fillText('One Cube', 360, 748); k.font = '400 22px ibm-plex-sans, Arial, sans-serif'; k.fillStyle = '#8a7763'; k.fillText(new Date().toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }), 360, 786)
  if (print) URL.revokeObjectURL(print); print = ''; $('save').removeAttribute('href')
  c.toBlob?.(b => { if (b) { print = URL.createObjectURL(b); $('save').href = print } }, 'image/png')
  if (!calm) { $('flash').classList.remove('on'); void $('flash').offsetWidth; $('flash').classList.add('on') }
  openDialog($('photo'), canvas)
}
function filed() { if (eng) eng.toys.s.photo = false; $('flash').classList.remove('on') }

// ---------- Pointer ----------
let held = null, pinch = null; const fingers = new Map()
canvas.addEventListener('pointerdown', e => {
  if (!eng || (e.button > 0)) return
  canvas.focus({ preventScroll: true }); const t = e.timeStamp
  if (e.pointerType === 'touch') body.classList.add('touch')
  if (view === 'walk') {
    if (e.pointerType === 'touch') { canvas.setPointerCapture(e.pointerId); const p = input.touchStart(e.pointerId, e.clientX, e.clientY, size.w, size.h, t, seatName === 'arcade'); if (p.steer) stick(e.clientX, e.clientY, 0, 0) }
    else if (locked) seat ? again() : press1()
    else { canvas.setPointerCapture(e.pointerId); dragLook = { x: e.clientX, y: e.clientY, moved: 0 } }
    return
  }
  try { canvas.setPointerCapture(e.pointerId) } catch {}
  fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size === 2) { const [a, b] = fingers.values(); pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), z: view === 'cube' ? zoom : orbit.fov }; held = null; desk?.lift(null, true, true); return }
  held = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, moved: false, on: view === 'cube' && !turning }; if (e.pointerType !== 'mouse') desk.web.touch = true; if (view === 'cube' && lit() && desk?.press(glass(e), e.clientY)) { held.on = false; held.desk = true; touch(); return } canvas.classList.add('held'); if (held.on) tweens.delete('aim')
})
canvas.addEventListener('pointermove', e => {
  if (!eng) return
  if (view === 'walk') {
    if (e.pointerType === 'touch') { const d = input.touchMove(e.pointerId, e.clientX, e.clientY); if (d) lookBy(d.dx * .0055, d.dy * .0055); const s = input.stick; if (s?.id === e.pointerId) stick(s.x0, s.z0 ?? s.y0, s.x, s.z) }
    else if (dragLook && !locked) { const dx = e.clientX - dragLook.x, dy = e.clientY - dragLook.y; dragLook.x = e.clientX; dragLook.y = e.clientY; dragLook.moved += Math.abs(dx) + Math.abs(dy); lookBy(-dx * .0042, -dy * .0042) }
    touch(); return
  }
  if (fingers.has(e.pointerId)) fingers.set(e.pointerId, [e.clientX, e.clientY])
  if (pinch && fingers.size === 2) { const [a, b] = fingers.values(), k = Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d; setZoom(view === 'cube' ? pinch.z * k : pinch.z / k); return }
  if (held) {
    const dx = e.clientX - held.x, dy = e.clientY - held.y; held.x = e.clientX; held.y = e.clientY; if (Math.hypot(e.clientX - held.x0, e.clientY - held.y0) > 6) held.moved = true
    if (held.desk) { desk.drag(glass(e), e.clientY, held.moved); touch(); return }
    if (!held.moved) return
    if (view === 'cube') { if (held.on && !eng.screen.flat) { eng.screen.yaw += dx / 105; eng.screen.pitch = Math.max(-1.57, Math.min(1.57, eng.screen.pitch + dy / 105)); drawScreen() } }
    else swing(-dx * .0042, -dy * .003)
    touch(); return
  }
  if (e.pointerType === 'mouse') {
    if (view === 'cube') { par.tx = e.clientX / size.w * 2 - 1; par.ty = e.clientY / size.h * 2 - 1; canvas.classList.toggle('point', !!desk?.hover(glass(e))) }
    else { const t = under(e.clientX, e.clientY); cue(t); canvas.classList.toggle('point', !!t); if (t) { $('cue').style.left = Math.max(90, Math.min(size.w - 90, e.clientX)) + 'px'; $('cue').style.top = Math.min(size.h - 130, e.clientY + 24) + 'px' } }
    touch()
  }
})
function press(x, y, mouse) {
  if (holding()) { letGo(false); return }
  const t = under(x, y)
  if (seat && !seat.free) { if (seatName !== 'arcade') t?.name === seatName || !t ? again() : stand(); return }
  if (t) use(t); else if (mouse && !seat) lock()
}
function release(e, cancelled) {
  if (!eng) return
  if (view === 'walk') {
    if (e.pointerType === 'touch') { const p = input.touches.get(e.pointerId), tap = input.touchEnd(e.pointerId, e.timeStamp, cancelled); if (!input.stick) { $('stick').classList.remove('on') } if (tap && p) press(p.x, p.y); if (!input.active) walker.halt() }
    else if (dragLook) { const still = dragLook.moved < 5; dragLook = null; if (still && !cancelled) press(e.clientX, e.clientY, true) }
    return
  }
  fingers.delete(e.pointerId); if (fingers.size < 2) pinch = null
  const h = held; held = null; canvas.classList.remove('held')
  if (h?.desk) { desk.lift(glass(e), h.moved, cancelled); touch(); return }
  if (h && !h.moved && !cancelled) { const t = under(e.clientX, e.clientY); if (view === 'room') use(t); else if (t?.name === 'screen' && $('power').getAttribute('aria-pressed') !== 'true') toggle('power') }
}
canvas.addEventListener('pointerup', e => release(e, false)); canvas.addEventListener('pointercancel', e => release(e, true)); canvas.addEventListener('lostpointercapture', e => { if (held || dragLook || input.touches.has(e.pointerId) || fingers.has(e.pointerId)) release(e, true) })
canvas.addEventListener('contextmenu', e => e.preventDefault())
canvas.addEventListener('wheel', e => { e.preventDefault(); if (!eng || view === 'walk') return; if (view === 'cube' && desk.wheel(e)) { touch(); return } const k = Math.exp(Math.max(-80, Math.min(80, e.deltaY)) * .0016); setZoom(view === 'cube' ? zoom / k : orbit.fov * k) }, { passive: false })
function setZoom(z) { if (view === 'cube') zoom = Math.max(.62, Math.min(1.75, z)); else orbit.fov = Math.max(.5, Math.min(1.15, z)); touch() }
function swing(y, p) { orbit.yaw = Math.max(-.62, Math.min(.42, orbit.yaw + y)); orbit.pitch = Math.max(-.42, Math.min(.20, orbit.pitch + p)); touch() }
function stick(x, y, sx, sz) { const s = $('stick'); s.classList.add('on'); s.style.left = x + 'px'; s.style.top = y + 'px'; s.firstElementChild.style.translate = `${sx * 40}px ${-sz * 40}px` }
const jump = $('jump'); jump.addEventListener('pointerdown', e => { e.preventDefault(); input.jumpHeld = true; touch() }); for (const n of ['pointerup', 'pointercancel', 'pointerleave', 'lostpointercapture']) jump.addEventListener(n, () => { input.jumpHeld = false })
jump.addEventListener('click', e => { if (!e.detail) { input.jumpHeld = true; setTimeout(() => { input.jumpHeld = false }, 80) } })

// ---------- Keyboard, while the room itself has focus ----------
canvas.addEventListener('keydown', e => {
  if (!eng || e.ctrlKey || e.metaKey || e.altKey || modal()) return
  const k = e.code, arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[k]; let did = true
  if (view === 'cube') { const r = desk?.key(e); if (r) { if (r !== 'type') e.preventDefault(); touch(); return } }
  if (view === 'walk') {
    if (seat && (k === 'Escape' || seatName === 'arcade' && k === 'KeyE')) stand()
    else if (input.key(k, true)) { }
    else if (k === 'KeyE' || k === 'Enter') { if (!e.repeat) seat && !seat.free ? again() : press1() }
    else if ((k === 'KeyQ' || k === 'Escape') && holding()) letGo(true)
    else if (k === 'KeyR') { letGo(true); stand(); walker.reset(); input.releaseAll() }
    else if (k === 'KeyC') go('cube')
    else did = false
  } else if (arrow) { if (view === 'cube') { tweens.delete('aim'); eng.screen.yaw += arrow[0] * .2; eng.screen.pitch = Math.max(-1.57, Math.min(1.57, eng.screen.pitch + arrow[1] * .2)); drawScreen() } else swing(arrow[0] * .08, arrow[1] * .06) }
  else if (k === 'Equal' || k === 'Minus') setZoom((view === 'cube') === (k === 'Equal') ? (view === 'cube' ? zoom : orbit.fov) * 1.1 : (view === 'cube' ? zoom : orbit.fov) / 1.1)
  else if (k === 'Escape' && view !== 'cube') go('cube')
  else did = false
  if (did) { e.preventDefault(); touch() }
})
addEventListener('keyup', e => { desk?.keyup(e); if (input.key(e.code, false)) touch() })

// ---------- Frame loop ----------
let stir = 0, renderer, tier, scale, last = 0, clock = 0, slow = 0, acc = 0, count = 0
const stats = { frames: 0, ms: 0, worst: 0, load: 0, tier: '', scale: 0 }; if (query.has('stats')) { const p = document.createElement('pre'); p.id = 'stats'; p.style.cssText = 'position:fixed;left:12px;top:62px;z-index:9;margin:0;pointer-events:none;max-height:none;font-size:12px'; body.append(p); stats.el = p }
function resize() { size.w = innerWidth; size.h = innerHeight; if (!eng) return; const d = Math.min(devicePixelRatio || 1, tier.dpr) * scale; renderer.setPixelRatio(1); renderer.setSize(Math.max(2, Math.round(size.w * d)), Math.max(2, Math.round(size.h * d)), false); eng.size(renderer.domElement.width, renderer.domElement.height); touch() }
function frame(now) {
  requestAnimationFrame(frame)
  if (lost || document.hidden || !eng) { last = 0; return }
  const raw = last ? (now - last) / 1000 : 1 / 60, dt = Math.min(raw, .1); last = now
  if (desk.web.calm !== calm) { desk.web.calm = calm; desk.web.dirty = true }
  if (modal() || view !== 'cube') desk.pause()
  if (modal()) { if (dirty <= 0) return }
  for (const [k, t] of [...tweens]) { t.t = Math.min(1, t.t + dt * 1000 / t.ms); if (t.t >= 1) tweens.delete(k); t.step(t.t); if (t.t >= 1) t.done?.(); touch() }
  if (view === 'walk' && !modal()) {
    const s = input.state(); if (seat && seatName !== 'arcade' && moving < .2 && (s.x || s.z || s.jump)) stand()
    if (s.turn && !(seat && !seat.free)) { lookBy(-s.turn * 1.9 * dt, 0); touch() }
    const p = walker.p.join(), y = walker.yaw; if (!seat) walker.update(dt, moving > .4 ? {} : s); if (p !== walker.p.join() || s.turn || walker.dip > .001) touch()
  }
  if (!modal() || now < stir && $('things').hasAttribute('open')) {
    heading = seatName === 'arcade' ? input.way(heading) : null
    const ev = eng.toys.update(dt, { calm, dir: heading, now, seen: view !== 'cube', cam: sight(), walker: seat ? null : walker, view, px: renderer.domElement.height }); if (ev && seatName === 'arcade') sound.fx(ev); if (eng.toys.busy) touch()
    const p = eng.toys.play; for (const e of p.queue.splice(0)) told(e); for (const k in p.levels) sound.bed(k, p.levels[k] * heard(p.spot(k)).gain)
  }
  if (!modal() && (view === 'cube' || desk.web.dirty || desk.web.page === 'site') && eng.screen.tick(dt)) touch()
  { const p = eng.cam.position, e = eng.cam.matrixWorld.elements, d = [.935 - p.x, .92 - p.y, 1.89 - p.z], l = Math.hypot(...d); sound.update(l, (d[0] * e[0] + d[1] * e[1] + d[2] * e[2]) / (l + .5)) }
  const pk = 1 - Math.exp(-5 * dt); if (view === 'cube' && !calm && Math.abs(par.tx - par.x) + Math.abs(par.ty - par.y) > .002) { par.x += (par.tx - par.x) * pk; par.y += (par.ty - par.y) * pk; touch() }
  // With motion off nothing moves by itself, so nothing needs drawing until something changes
  if (calm && dirty <= 0) return
  dirty--; if (!calm) clock += dt
  wanted(pose); if (moving > 0) { const k = glide(1 - moving); pose.p.lerpVectors(from.p, pose.p, k); pose.q.slerpQuaternions(from.q, pose.q.clone(), k); pose.fov = from.fov + (pose.fov - from.fov) * k; pose.ox = from.ox + (pose.ox - from.ox) * k; pose.oy = from.oy + (pose.oy - from.oy) * k }
  const c = eng.cam; c.position.copy(pose.p); c.quaternion.copy(pose.q); c.fov = pose.fov; const s = renderer.domElement.width / size.w; if (pose.ox || pose.oy) c.setViewOffset(size.w * s, size.h * s, pose.ox * s, pose.oy * s, size.w * s, size.h * s); else c.clearViewOffset()
  const info = eng.frame(clock)
  if (snap) { snap = false; try { develop() } catch (e) { console.error(e); filed(); hint('The photo did not come out here.') } }
  if (view === 'walk' && !modal()) { cue(moving > .05 || seat && !seat.free ? null : under(size.w / 2, size.h / 2)); $('cue').style.left = $('cue').style.top = '' }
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
  if (query.has('flat')) { flatDesk(url); return plain('Showing the simple version.') }
  const mem = navigator.deviceMemory || 8, name = query.get('quality') || (coarse.matches || mem <= 4 ? 'medium' : 'high'); tier = { ...(TIERS[name] || TIERS.high), name }; scale = +query.get('scale') || 1
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance' }) } catch { flatDesk(url); return plain('This browser can\'t draw 3D here, so this is the simple version. The cube and the projects still work.') }
  const logos = {}; await Promise.all([document.fonts.load('500 40px ibm-plex-sans').catch(() => { }), ...PROJECTS.filter(p => p.logo !== false).map(async p => { const i = new Image(); i.src = url(`p/${p.id}-logo.webp`); try { await i.decode(); logos[p.id] = i } catch { } })])
  const built = await makeEngine({ renderer, bytes: pack, tier, projects: PROJECTS, logos, canvas: (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h }), progress: k => { $('load').querySelector('i').style.scale = .15 + .75 * k + ' 1' },
    decode: async (b, max) => { const im = await createImageBitmap(new Blob([b], { type: 'image/webp' }), { ...(max ? { resizeWidth: max, resizeHeight: max, resizeQuality: 'high' } : {}), colorSpaceConversion: 'none', premultiplyAlpha: 'none' }); return new THREE.Texture(im) } })
  eng = built; walker = new Walker(ROOM, eng.solids, SPAWN)
  startDesk(eng.screen.web, url, () => canvas.focus({ preventScroll: true }), p => { eng.screen.run(p); zoom = 1; if (view === 'cube') depart(650); drawScreen() }); Object.assign(eng.things.find(t => t.name === 'screen'), { title: 'Computer, cube and browser', label: () => desk.on ? 'Use the browser' : 'Use the cube' }); setCalm(calm); resize(); sync(); wanted(pose)
  if (location.hash === '#room' || location.hash === '#walk') { go(location.hash.slice(1)); tweens.delete('view'); moving = 0 }
  // Draw once behind the loading picture so the first visible frame is complete
  eng.frame(0); stats.load = performance.now() - t0; body.classList.remove('loading'); if (!calm) { eng.T.uOn.value = 0; tween('power', 1300, k => { eng.T.uOn.value = k }) }
  window.oneCube = { stats, cube, eng, walker, sound, go, use, stand, letGo, get holding() { return holding() }, get aimed() { return aimed?.name || null }, get seat() { return seatName }, get view() { return view } }
  requestAnimationFrame(frame)
}
start().catch(e => { console.error(e); plain('The room didn\'t load, so this is the simple version. The cube and the projects still work.') })
