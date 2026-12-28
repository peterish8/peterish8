import { cameraFor, HOME, VIEWS } from './views.js'
import * as THREE from 'three'
import { makeEngine, unpack, TIERS } from './engine.js'
import { makePace } from './pace.js'
import { Cube, FACES, KEYS, COLOR_NAMES, axisOf, angleOf, inverse } from './cube.js'
import { FRONT_ON, REST } from './screen.js'
import { makeWeb } from './web.js'
import { makePane } from './pane.js'
import { Walker, pick } from './walk.js'
import { Input } from './input.js'
import { ROOM, SPAWN } from './layout.js'
import { Sound } from './sound.js'
import { showcase } from './showcase.js'
import { pieces, frames, square } from './places.js'
import { makeAlbum } from './still.js'
import { makeTube } from './tube.js'
import PROJECTS from '../projects/projects.json'
import GALLERY from 'gallery'

const $ = s => document.getElementById(s),
  body = document.body,
  canvas = $('view'),
  all = s => [...document.querySelectorAll(s)]
const cube = new Cube(),
  input = new Input(),
  sound = new Sound(),
  query = new URLSearchParams(location.search)
const wish = matchMedia('(prefers-reduced-motion:reduce)'),
  coarse = matchMedia('(pointer:coarse)')
let eng,
  walker,
  view = 'room',
  calm = wish.matches,
  selected = 2,
  turning = null,
  dirty = 4,
  lost = false
let desk = null,
  album = null,
  tv = null // the computer's browser; and without 3D, the pictures and the flat screen that stand in for the room
const tube = () => (eng ? eng.screen : tv),
  ground = () => (album ? album.root : canvas),
  here = () => (eng ? eng.things : album?.list || [])
if (coarse.matches) body.classList.add('touch')
const pretty = m => m.replace("'", '′'),
  touch = () => {
    dirty = Math.max(dirty, 3)
  }

// ---------- Cube controls. These work with or without 3D ----------
const mini = f =>
  '<span class="mini">' +
  cube
    .face(f)
    .map(i => `<i class="c${i}"></i>`)
    .join('') +
  '</span>'
for (const f of [2, 0, 1, 5, 3, 4]) {
  const b = document.createElement('button')
  b.dataset.f = f
  b.onclick = () => choose(f)
  $('faces').append(b)
}
function sync(note) {
  for (const b of all('#faces button')) {
    const f = +b.dataset.f
    b.innerHTML = mini(f) + FACES[f]
    b.setAttribute(
      'aria-label',
      `${FACES[f]} side: ${cube
        .face(f)
        .map(i => COLOR_NAMES[i])
        .join(', ')}`
    )
    b.setAttribute('aria-pressed', f === selected)
  }
  $('face').textContent = FACES[selected] + ' face'
  $('review').hidden = !cube.preview
  $('cw').classList.toggle('go', !cube.preview)
  $('keep').classList.toggle('go', !!cube.preview) // one main step at a time
  $('undo').disabled = !cube.turns.length || !!cube.preview
  const kept = cube.turns.slice(0, cube.preview ? -1 : undefined).slice(-7)
  $('trail').innerHTML =
    kept.map(t => `<code>${pretty(t.m)}</code>`).join('') + (cube.preview ? `<code class="now">${pretty(cube.preview)}</code>` : '') ||
    'None yet'
  const words =
    note ||
    (cube.solved
      ? 'Solved. Scramble it to start again.'
      : cube.preview
        ? 'This turn is a preview. Look at any side, then keep it or undo it.'
        : 'Pick a side, then turn it. Drag the cube on the screen to look around it.')
  if (words !== $('note').textContent) {
    $('note').textContent = words
    if (view === 'cube') say(words)
  } // one line speaks for the whole page
  drawScreen()
}
function caption() {
  const s = tube()
  return turning
    ? 'Turning ' + pretty(turning.m)
    : cube.preview
      ? `Preview ${pretty(cube.preview)}`
      : s.flat
        ? 'All six sides'
        : 'Drag to look around'
}
function drawScreen() {
  const s = tube()
  if (!s) return
  eng?.stick(cube)
  s.draw(cube, turning && { axis: axisOf(turning.m), angle: turning.angle })
  s.text(cube, caption(), `${cube.turns.length} turns`)
  touch()
}
function choose(f) {
  selected = f
  flat(false)
  aimCube(...FRONT_ON[f])
  sync()
}
const ease = t => t * t * (3 - 2 * t),
  tweens = new Map()
function tween(key, ms, step, done) {
  if (calm || !tube()) {
    tweens.delete(key)
    step(1)
    done?.()
    touch()
    return
  }
  tweens.set(key, { t: 0, ms, step, done })
  if (!eng) idle()
}
function run(dt) {
  for (const [k, t] of [...tweens]) {
    t.t = Math.min(1, t.t + (dt * 1000) / t.ms)
    if (t.t >= 1) tweens.delete(k)
    t.step(t.t)
    if (t.t >= 1) t.done?.()
    touch()
  }
}
// Without the room there is no frame loop, so this one runs only while something on the flat screen moves
let idling = false
function idle() {
  if (idling) return
  idling = true
  let t0 = 0
  const loop = t => {
    const dt = t0 ? Math.min(0.1, (t - t0) / 1000) : 0
    t0 = t
    run(dt)
    if (view !== 'cube' || modal()) desk?.pause()
    if (!modal() && !document.hidden) tv.tick(dt)
    if (tweens.size || (desk?.on && view === 'cube')) requestAnimationFrame(loop)
    else idling = false
  }
  requestAnimationFrame(loop)
}
function aimCube(y, p) {
  const s = tube()
  if (!s) return
  const y0 = s.yaw,
    p0 = s.pitch,
    dy = Math.atan2(Math.sin(y - y0), Math.cos(y - y0))
  tween('aim', 380, k => {
    s.yaw = y0 + dy * ease(k)
    s.pitch = p0 + (p - p0) * ease(k)
    drawScreen()
  })
}
function flat(v) {
  $('flat').setAttribute('aria-pressed', v)
  const s = tube()
  if (s && s.flat !== v) {
    s.flat = v
    drawScreen()
  }
}
// Show a turn happening, then settle the state
function spin(m, after) {
  flat(false)
  turning = { m, angle: 0 }
  tween(
    'turn',
    480,
    k => {
      turning.angle = angleOf(m) * ease(k)
      tube() && ((tube().beat = Math.sin(Math.PI * k)), drawScreen())
    },
    () => {
      turning = null
      after()
      sync()
    }
  )
}
function turn(rev) {
  if (turning) return
  const m = KEYS[selected] + (rev ? "'" : '')
  if (cube.preview === m) {
    $('note').textContent = 'That turn is already previewed. Keep it to turn again.'
    return
  }
  if (tube() && !facing()) aimCube(...FRONT_ON[selected].map((a, i) => a + [-0.5, 0.42][i] * (selected === 1 || selected === 4 ? 0.6 : 1)))
  if (cube.preview) {
    const was = cube.preview
    spin(inverse(was), () => {
      cube.discard()
      queueMicrotask(() => turn(rev))
    })
    return
  }
  spin(m, () => cube.tryMove(m))
}
function facing() {
  const s = tube(),
    a = axisOf(KEYS[selected]),
    c = Math.cos(s.yaw),
    n = Math.sin(s.yaw),
    z = -n * a[0] + c * a[2]
  return Math.sin(s.pitch) * a[1] + Math.cos(s.pitch) * z > 0.15
}
function back(fromPreview) {
  if (turning || !cube.turns.length) return
  const m = cube.turns.at(-1).m,
    focus = document.activeElement === $('drop')
  spin(inverse(m), () => {
    cube.undo()
    if (focus) queueMicrotask(() => $('cw').focus({ preventScroll: true }))
  })
}
$('cw').onclick = () => turn(false)
$('ccw').onclick = () => turn(true)
$('keep').onclick = () => {
  if (turning) return
  const m = cube.keep()
  sync(`Kept ${pretty(m)}.`)
  $('cw').focus({ preventScroll: true })
}
$('drop').onclick = () => back(true)
$('undo').onclick = () => back(false)
$('scramble').onclick = () => {
  if (turning) return
  cube.scramble()
  aimCube(...REST)
  sync('Scrambled with 12 turns.')
}
$('restart').onclick = () => {
  if (turning) return
  cube.restart()
  selected = 2
  aimCube(...REST)
  sync('Back to the starting position.')
}
$('flat').onclick = () => flat($('flat').getAttribute('aria-pressed') !== 'true')

// ---------- Dialogs ----------
let opener
function openDialog(d, from) {
  opener = from || document.activeElement
  stopWalking()
  if (document.pointerLockElement) document.exitPointerLock()
  d.showModal()
  d.scrollTop = 0
  d.querySelector('[data-close]').focus({ preventScroll: true })
}
for (const d of all('dialog')) {
  d.querySelector('[data-close]').onclick = () => d.close()
  d.onclick = e => {
    if (e.target === d) {
      const r = d.getBoundingClientRect()
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) d.close()
    }
  }
  d.onclose = () => {
    if (d.id === 'photo') filed()
    ;(opener?.isConnected && opener !== body ? opener : ground()).focus({ preventScroll: true })
    touch()
    if (view === 'walk') askToLook()
  }
}
const modal = () => !!document.querySelector('dialog[open]')
let work = null // the projects dialog's own controls
$('projects').onclick = e => openDialog($('showcase'), e.currentTarget)
function openProject(id) {
  openDialog($('showcase'), ground())
  work?.card(id)
}
$('propose').onclick = e => {
  if (!cube.preview || turning) return
  const p = cube.proposal()
  $('propName').textContent = p.title
  $('json').textContent = p.json
  $('issue').href = p.issue
  $('pr').href = p.pr
  $('copy').textContent = 'Copy the move'
  openDialog($('proposal'), e.currentTarget)
}
$('copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText($('json').textContent)
    $('copy').textContent = 'Copied'
  } catch {
    const r = document.createRange()
    r.selectNodeContents($('json'))
    getSelection().removeAllRanges()
    getSelection().addRange(r)
    $('copy').textContent = 'Selected, copy it now'
  }
}

// ---------- Room switches ----------
const pressed = (id, v) => $(id).setAttribute('aria-pressed', v)
function toggle(what) {
  if (!eng) return
  const S = eng.S
  if (what === 'blinds') {
    const v = $('blinds').getAttribute('aria-pressed') !== 'true',
      a = S.closed
    pressed('blinds', v)
    tween('blinds', 1500, k => {
      S.closed = a + ((v ? 1 : 0) - a) * ease(k)
    })
    say(v ? 'Blinds down' : 'Blinds up')
  }
  if (what === 'lamps') {
    const v = $('lamps').getAttribute('aria-pressed') !== 'true',
      a = S.lamps
    if (v && !Object.values(S.on).some(Boolean)) for (const k in S.on) S.on[k] = k === 'wall' ? 0 : 1
    pressed('lamps', v)
    tween('lamps', 320, k => {
      S.lamps = a + ((v ? 1 : 0) - a) * k
    })
    sound.fx('click')
    say(v ? 'Lamps on' : 'Lamps off')
  }
  if (what === 'power') {
    desk?.pause()
    const v = $('power').getAttribute('aria-pressed') !== 'true',
      a = eng.T.uOn.value
    pressed('power', v)
    $('panel').inert = !v
    $('panel').style.opacity = v ? '' : 0.45
    tween('power', v ? 1100 : 380, k => {
      eng.T.uOn.value = a + ((v ? 1 : 0) - a) * k
      S.screen = Math.max(0, eng.T.uOn.value * 1.4 - 0.4)
    })
    say(v ? 'Screen on' : 'Screen off')
  }
  touch()
}
for (const id of ['blinds', 'lamps', 'power']) $(id).onclick = () => toggle(id)
// One lamp. With everything off, it is the only one that comes on
function flipLamp(k) {
  const S = eng.S,
    off = $('lamps').getAttribute('aria-pressed') !== 'true'
  if (off) for (const j in S.on) S.on[j] = 0
  const a = S.on[k],
    b = off || a < 0.5 ? 1 : 0
  S.on[k] = b
  if (off) toggle('lamps')
  else sound.fx('click')
  if (!Object.values(S.on).some(x => x > 0.5)) {
    toggle('lamps')
    S.on[k] = 1
  } else if (!off)
    tween('lamp' + k, 260, t => {
      S.on[k] = a + (b - a) * t
    })
  say(eng.things.find(t => t.lamp === k).title + (b ? ' on' : ' off'))
  touch()
}
$('sound').onclick = () => {
  const v = !sound.on
  sound.mute(!v)
  pressed('sound', v)
  if (v && eng?.toys.s.play) sound.play()
  say(v ? 'Sound on' : 'Sound off')
}
function say(t) {
  $('say').textContent = t
}
function setCalm(v) {
  calm = v
  body.classList.toggle('calm', v)
  pressed('motion', !v)
  if (eng) {
    eng.T.uCalm.value = v ? 0 : 1
    eng.room.shared.uSway.value = v ? 0 : 1
  }
  touch()
}
$('motion').onclick = () => setCalm(!calm)
wish.addEventListener('change', () => setCalm(wish.matches))
setCalm(calm)
$('reset').onclick = () => {
  letGo(true)
  if (seat) stand()
  if (view === 'walk') {
    walker.reset()
    input.releaseAll()
    say('Back at the start')
  } else if (view === 'room') setSpot(0)
  else {
    aimCube(...REST)
    zoom = 1
    aimView()
  }
  touch()
}

// ---------- The computer's browser ----------
// Where the pointer meets the glass, in the tube's own units
const lit = () => $('power').getAttribute('aria-pressed') === 'true'
function glass(e) {
  if (!lit()) return null
  ndc.set((e.clientX / size.w) * 2 - 1, 1 - (e.clientY / size.h) * 2)
  ray.setFromCamera(ndc, eng.cam)
  return eng.screen.at(ray.ray, eng.live.crt.geometry, eng.room.shared.uLo.value, eng.room.shared.uHi.value)
}
function startDesk(web, url) {
  const screen = () => ground().focus({ preventScroll: true }),
    changed = p => {
      tube().run(p)
      zoom = 1
      if (album) {
        album.near(p === 'web')
        idle()
      } else if (view === 'cube') depart(650)
      drawScreen()
    }
  web.calm = calm
  web.touch = body.classList.contains('touch')
  canvas.setAttribute('aria-describedby', 'help webHelp')
  $('reset').addEventListener('click', () => {
    if (view === 'cube' && desk.on) desk.home()
  })
  for (const ev of ['blur', 'pagehide']) addEventListener(ev, () => desk.pause())
  document.addEventListener('visibilitychange', () => desk.pause())
  body.classList.add('desk')
  desk = makePane({
    $,
    web,
    say,
    screen,
    changed,
    hear: n => sound.fx(n),
    isTouch: () => web.touch,
    picture: async i => {
      const im = new Image()
      im.src = url(`p/site-${i}.webp`)
      await im.decode()
      return im
    }
  })
  if (eng) eng.desk = desk
}
// ---------- Cameras ----------
// Moves start and stop without a jolt, and take longer the farther they go
const glide = t => t * t * t * (10 - 15 * t + 6 * t * t)
const pose = { p: new THREE.Vector3(), q: new THREE.Quaternion(), fov: 45, ox: 0, oy: 0 },
  from = { p: new THREE.Vector3(), q: new THREE.Quaternion() },
  to = { p: new THREE.Vector3(), q: new THREE.Quaternion() }
let orbit = { ...HOME },
  spot = 0,
  zoom = 1,
  par = { x: 0, y: 0, tx: 0, ty: 0 },
  moving = 0
const size = { w: 1, h: 1 }
const wanted = o =>
  cameraFor(
    view,
    {
      ...size,
      panel: view === 'cube' ? $('panel').getBoundingClientRect() : null,
      box: eng.live.crt.box,
      par,
      zoom,
      orbit,
      walker,
      calm,
      seat,
      spot: VIEWS[spot].id,
      turn: seat?.free ? glance : null,
      near: desk?.on
    },
    o
  )
function aimView() {
  touch()
}
function depart(ms = 950) {
  from.p.copy(pose.p)
  from.q.copy(pose.q)
  from.fov = pose.fov
  from.ox = pose.ox
  from.oy = pose.oy
  moving = calm ? 0 : 1
  wanted(to)
  const far = from.p.distanceTo(to.p),
    turn = 2 * Math.acos(Math.min(1, Math.abs(from.q.dot(to.q))))
  tween('view', ms * Math.max(0.75, Math.min(1.5, 0.5 + far * 0.22 + turn * 0.28)), k => {
    moving = 1 - k
  })
}
// The places to stand in Room view, by button, swipe, Page Up and Page Down
function setSpot(i, ms = 1150) {
  const way = i < spot ? -1 : 1
  i = (i + VIEWS.length) % VIEWS.length
  if (album) for (let k = 0; k < 4 && !album.has(VIEWS[i].id); k++) i = (i + way + VIEWS.length) % VIEWS.length
  spot = i
  orbit = { ...HOME }
  for (const b of all('#spots div button'))
    b.dataset.spot === VIEWS[spot].id ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current')
  if (view !== 'room') return
  if (eng) {
    cue(null)
    depart(ms)
  } else if (album) album.show(VIEWS[spot].id)
  else return
  say(VIEWS[spot].name)
}
VIEWS.forEach((v, i) => {
  const b = document.createElement('button')
  b.textContent = v.name
  b.dataset.spot = v.id
  b.onclick = e => {
    setSpot(i)
    if (e.detail) ground().focus({ preventScroll: true })
  }
  $('spots').children[1].append(b)
})
setSpot(0)
for (const b of all('[data-step]')) b.onclick = () => setSpot(spot + +b.dataset.step)
// Sitting down, or leaning in to look at something. Moving, Esc or Step back gets you up again
let seat = null,
  seatName = '',
  glance = { yaw: 0, pitch: 0 },
  heading = null,
  cameFrom = ''
const isTouch = () => body.classList.contains('touch'),
  byName = n => here().find(t => t.name === n)
// What E does while you look closely at something: the thing itself goes on working
const subject = () =>
  (seat && !seat.free && seatName !== 'arcade' && eng.things.find(t => (t.near === seatName || t.place === seatName) && !t.plain)) || null
function settleAt(name) {
  if (album) return hang(name)
  if (seatName === name || !eng.toys.places[name]) return
  const was = seat ? cameFrom : view,
    free = eng.toys.places[name].free
  if (view !== 'walk') go('walk')
  if (document.pointerLockElement && !free) document.exitPointerLock()
  letGo(true)
  stopWalking()
  if (seatName === 'arcade') eng.toys.act.arcade(false)
  cameFrom = was
  seat = eng.toys.places[name]
  seatName = eng.toys.s.seat = name
  depart(name === 'arcade' ? 700 : 850)
  glance = { yaw: 0, pitch: 0 }
  heading = null
  body.classList.add('seated')
  cue(null)
  const p = byName(name)?.kind ? byName(name) : null,
    t = subject()
  $('plate').hidden = !p
  if (p) label(p)
  seat.c ? eng.post.focus?.(reach()) : eng.post.focus?.(0, 0)
  if (name === 'arcade') {
    eng.toys.act.arcade(true)
    hint(
      isTouch()
        ? 'Drag anywhere to steer. Fence off the dark and keep clear of the sparks.'
        : '[W] [A] [S] [D] or arrows steer|Fence off the dark and keep clear of the sparks'
    )
  } else if (seat.free) hint(isTouch() ? '' : 'Drag to look around|Move to get up')
  else if (byName(name)?.about && !p) {
    hint(byName(name).about)
    say(byName(name).about)
  } else if (p) hint(isTouch() || here().filter(t => t.kind).length < 2 ? '' : '[←] [→] along the wall')
  else hint(isTouch() ? (t ? `Tap it: ${text(t).toLowerCase()}` : '') : t ? `[E] ${text(t).toLowerCase()}` : '')
}
// How far away the thing you lean in to will be
const reach = () => {
  const o = wanted({ p: new THREE.Vector3(), q: new THREE.Quaternion() })
  return Math.hypot(...seat.c.map((x, i) => x - o.p.getComponent(i)))
}
function stand() {
  if (album && seatName) {
    seatName = ''
    body.classList.remove('seated')
    $('plate').hidden = true
    album.hang(null)
    hint('')
    ground().focus({ preventScroll: true })
    return
  }
  if (!seat) return
  if (seatName === 'arcade') eng.toys.act.arcade(false)
  seat = null
  seatName = eng.toys.s.seat = ''
  body.classList.remove('seated')
  $('plate').hidden = true
  eng.post.focus?.(0, 0)
  stopWalking()
  hint('')
  touch()
  if (document.activeElement === $('leave') || document.activeElement === body || $('plate').contains(document.activeElement))
    ground().focus({ preventScroll: true })
  if (cameFrom === 'room') go('room')
  else depart(650)
}
$('leave').onclick = () => {
  if (holding()) letGo(true)
  else stand()
}
// The paper label beside a picture
function label(p) {
  const f = $('plate'),
    a = f.querySelector('a')
  f.querySelector('strong').textContent = p.title
  f.querySelector('p').textContent = p.about
  f.querySelector('small').textContent = p.where
  a.hidden = !p.link
  if (p.link) {
    a.href = p.link
    a.textContent = p.linkLabel
    a.setAttribute('aria-label', `${p.linkLabel}: ${p.where}`)
  } else a.removeAttribute('href')
  f.querySelector('.turn').hidden = here().filter(t => t.kind).length < 2
  say(`${p.title}. ${p.about}`)
}
// The next picture along the wall
function along(d) {
  const l = here()
      .filter(t => t.kind)
      .sort((a, b) => a.spot.n[0] - b.spot.n[0] || (a.spot.c[2] - b.spot.c[2]) * -Math.sign(a.spot.n[0] || 1) || b.spot.c[1] - a.spot.c[1]),
    i = l.findIndex(t => t.name === seatName)
  hang.way = d
  if (i >= 0) settleAt(l[(i + d + l.length) % l.length].name)
}
for (const b of all('[data-by]')) b.onclick = () => along(+b.dataset.by)
function lookBy(dx, dy) {
  if (!seat) walker.look(dx, dy)
  else if (seat.free) {
    glance.yaw = Math.max(-1.5, Math.min(1.5, glance.yaw - dx))
    glance.pitch = Math.max(-0.9, Math.min(0.8, glance.pitch - dy))
  }
}
function go(v) {
  if (album) return leaf(v)
  if (v === view && v !== 'walk') return
  cameFrom = ''
  pinned = null
  if (v !== 'walk') letGo(true)
  if (v !== 'walk' || view === 'walk') stand()
  if (view === 'walk' && document.pointerLockElement) document.exitPointerLock()
  stopWalking()
  if (v === 'walk' && view !== 'walk') {
    walker.halt()
  }
  view = v
  body.dataset.view = v
  for (const b of all('[data-go]')) b.setAttribute('aria-pressed', b.dataset.go === v)
  if (!seat) depart()
  cue(null)
  eng.hover.value = 0
  say({ cube: 'Cube view', room: 'Room view', walk: 'Walk view' }[v])
  hint(
    v === 'room'
      ? isTouch()
        ? 'Drag to look. Tap anything that looks useful.'
        : 'Drag to look around|Click anything that looks useful'
      : ''
  )
  if (v === 'walk') {
    ground().focus({ preventScroll: true })
    askToLook()
  }
}
for (const b of all('[data-go]'))
  b.onclick = () => {
    if (b.dataset.go === 'cube') desk?.run('cube')
    go(b.dataset.go)
    if (b.dataset.go === 'walk' && !coarse.matches) lock()
  }

// ---------- Walking ----------
let locked = false,
  dragLook = null,
  noLock = false,
  hadLock = false
const WALKING = '[W] [A] [S] [D] walk',
  DRAGGING = `Drag to look|${WALKING}|[E] use`
// Words for the slot at the bottom: | parts them, [E] draws a key
function keyed(t) {
  return t
    .split(/\[(.+?)\]/)
    .map((x, i) => (i % 2 ? Object.assign(document.createElement('kbd'), { textContent: x }) : x.trim()))
    .filter(x => x)
}
function hint(t) {
  if (t)
    $('ask').replaceChildren(
      ...(/[|[]/.test(t)
        ? t
            .split('|')
            .map(p => {
              const s = document.createElement('span')
              s.append(...keyed(p).flatMap((x, i) => (i ? [' ', x] : [x])))
              return s
            })
            .flatMap((s, i) => (i ? [' ', s] : [s]))
        : [t])
    )
  $('ask').classList.toggle('on', !!t)
  clearTimeout(hint.t)
  if (t && !(view === 'walk' && t.startsWith('Click'))) hint.t = setTimeout(() => $('ask').classList.remove('on'), 6500)
}
function askToLook() {
  if (view !== 'walk' || locked) return
  hint(
    isTouch()
      ? 'Left thumb walks, right thumb looks. Tap things to use them.'
      : noLock
        ? DRAGGING
        : `Click to look with the mouse|${WALKING}|[E] use`
  )
}
function stopWalking() {
  input.releaseAll()
  walker?.halt()
  dragLook = null
  $('stick').classList.remove('on')
  canvas.classList.remove('held')
}
// Some places (embedded previews, some browsers) refuse the mouse. Dragging works everywhere
function refuse() {
  if (hadLock) {
    askToLook()
    return
  }
  if (!noLock) {
    noLock = true
    if (view === 'walk') hint(DRAGGING)
  }
}
function lock() {
  if (noLock || modal() || locked || !canvas.requestPointerLock) {
    if (!canvas.requestPointerLock) refuse()
    return
  }
  try {
    const r = canvas.requestPointerLock({ unadjustedMovement: false })
    r?.catch?.(refuse)
  } catch {
    refuse()
  }
}
document.addEventListener('pointerlockerror', refuse)
document.addEventListener('pointerlockchange', () => {
  locked = document.pointerLockElement === canvas
  if (locked) {
    hint(hadLock ? '' : `${WALKING}|[Shift] hurry|[Space] jump|[E] use|[Esc] let go`)
    hadLock = true
  } else if (view === 'walk') {
    stopWalking()
    if (!modal()) askToLook()
  }
})
document.addEventListener('mousemove', e => {
  if (locked && view === 'walk') {
    lookBy(Math.max(-90, Math.min(90, e.movementX)) * 0.0022, Math.max(-90, Math.min(90, e.movementY)) * 0.0022)
    touch()
  }
})
for (const ev of ['blur', 'pagehide']) addEventListener(ev, stopWalking)
document.addEventListener('visibilitychange', () => {
  document.hidden ? sound.quiet() : sound.back()
  stopWalking()
  last = 0
  touch()
})
canvas.addEventListener('blur', () => {
  input.keys.clear()
  walker?.halt()
})

// ---------- Things you can use ----------
const ray = new THREE.Raycaster(),
  ndc = new THREE.Vector2()
let aimed = null
function under(x, y) {
  ndc.set((x / size.w) * 2 - 1, 1 - (y / size.h) * 2)
  ray.setFromCamera(ndc, eng.cam)
  return (
    pick(
      ray.ray.origin.toArray(),
      ray.ray.direction.toArray(),
      holding() ? eng.things.filter(t => t.name !== holding()) : eng.things,
      eng.solids,
      view === 'walk' ? 2.7 : Infinity
    )?.thing || null
  )
}
const text = t => (typeof t.label === 'function' ? t.label() : t.label),
  THROW = {
    name: 'throw',
    get title() {
      return byName(holding())?.title || ''
    }
  }
// ---- The label on what you look at. Everything has one or two uses: E is the thing itself, F a closer look or its page
let cueText = '',
  pinned = null,
  leaving = 0,
  telling = 0
function options(t) {
  if (t === THROW)
    return [
      { key: 'E', text: 'Throw', run: () => letGo(false) },
      { key: 'Q', text: 'Put it down', run: () => letGo(true) }
    ]
  const l = [{ key: 'E', text: text(t), run: () => use(t) }]
  if (t.near && eng.toys.places[t.near]) l.push({ key: 'F', text: 'Look closer', run: () => settleAt(t.near) })
  else if (t.link) l.push({ key: 'F', text: t.linkLabel, href: t.link, run: () => visit(t.link) })
  return l
}
// A page outside the room only ever opens from a key, a click or a tap, and in its own tab
function visit(href) {
  if (document.pointerLockElement) document.exitPointerLock()
  open(href, '_blank', 'noopener,noreferrer')
}
function cue(t, at) {
  clearTimeout(leaving)
  if (holding() && view === 'walk') t = THROW
  const tag = $('tag'),
    list = t ? options(t) : [],
    w = t ? [t.title, ...list.map(o => o.text)].join('|') : ''
  if (t === aimed && w === cueText) return
  const fresh = t !== aimed
  aimed = t
  cueText = w
  eng.hover.value = t?.name === 'frame' ? 1 : 0
  if (fresh) eng.pick?.(t && t !== THROW ? t : null, t && t.min && Math.hypot(...t.min.map((x, i) => t.max[i] - x)) > 1.2 ? 0.5 : 1)
  touch()
  $('cross').classList.toggle('on', !!t)
  tag.classList.toggle('on', !!t)
  clearTimeout(telling)
  if (!t) return
  const had = [...tag.querySelectorAll('button, a')].indexOf(document.activeElement)
  tag.firstElementChild.textContent = t.title
  tag.lastElementChild.replaceChildren(
    ...list.map(o => {
      const b = document.createElement(o.href ? 'a' : 'button'),
        k = document.createElement('kbd')
      if (o.href) {
        Object.assign(b, { href: o.href, target: '_blank', rel: 'noopener', className: 'button' })
      } else
        b.onclick = () => {
          pinned = null
          o.run()
          if (view === 'room' && isTouch()) cue(null)
          if (!modal()) ground().focus({ preventScroll: true })
        }
      k.textContent = o.key
      b.append(k, o.text)
      return b
    })
  )
  if (had >= 0) tag.querySelectorAll('button, a')[had]?.focus({ preventScroll: true })
  // Below the crosshair, or just below where the pointer first met the thing, so it can be reached
  if (fresh) {
    const x = at?.x ?? size.w / 2,
      y = at?.y ?? size.h / 2,
      half = (tag.offsetWidth || 240) / 2 + 10,
      cx = Math.max(half, Math.min(size.w - half, x))
    tag.style.left = cx + 'px'
    tag.style.top = y + 'px'
    tag.classList.toggle('up', y > size.h - 210)
    tag.classList.toggle('side', Math.abs(cx - x) > 2)
  }
  if (view === 'walk') telling = setTimeout(() => say(`${t.title}. ${list.map(o => o.text).join(', or ')}`), 450)
}
// The things in the picture from left to right, for the N and P keys: only what is really in sight
function stepTo(d) {
  if (moving > 0.05) return
  const p = eng.cam.position.toArray(),
    v = new THREE.Vector3(),
    seen = []
  for (const t of eng.things) {
    if (t.twin) continue
    const c = t.min.map((x, i) => (x + t.max[i]) / 2)
    v.set(...c).project(eng.cam)
    if (v.z > 1 || Math.abs(v.x) > 0.96 || Math.abs(v.y) > 0.92) continue
    const to = c.map((x, i) => x - p[i]),
      l = Math.hypot(...to)
    if (
      pick(
        p,
        to.map(x => x / l),
        eng.things,
        eng.solids
      )?.thing === t
    )
      seen.push({ t, x: ((v.x + 1) / 2) * size.w, y: ((1 - v.y) / 2) * size.h })
  }
  if (!seen.length) return say('Nothing to use in this part of the room')
  seen.sort((a, b) => a.x - b.x)
  const at = seen.findIndex(s => s.t === aimed),
    next = seen[at < 0 ? (d > 0 ? 0 : seen.length - 1) : (at + d + seen.length) % seen.length]
  cue(next.t, next)
  say(
    `${next.t.title}. ${options(next.t)
      .map(o => o.text)
      .join(', or ')}`
  )
}
// The pointer may cross other things on its way to the label
function hoverOn(t, at) {
  if (t === aimed) {
    clearTimeout(leaving)
    return
  }
  if (!aimed) return cue(t, at)
  clearTimeout(leaving)
  leaving = setTimeout(() => cue(t, at), t ? 110 : 240)
}
$('tag').addEventListener('pointerenter', () => clearTimeout(leaving))
$('tag').addEventListener('pointerleave', e => {
  if (view === 'room' && e.pointerType === 'mouse') {
    clearTimeout(leaving)
    leaving = setTimeout(() => cue(null), 240)
  }
})
// The second use, by F, 2 or the right mouse button
function second() {
  const t = seat ? (byName(seatName)?.link ? byName(seatName) : null) : aimed
  if (t) options(t)[1]?.run()
}
// A finger has no hover: with two uses to choose from, the first tap shows them and the next one uses the thing
function tapOn(t, x, y, mouse) {
  if (!t) {
    pinned = null
    if (view === 'room') cue(null)
    return
  }
  if (!mouse && options(t).length > 1 && aimed !== t) {
    pinned = view === 'walk' ? { t, till: performance.now() + 7000 } : null
    cue(t, { x, y })
    return
  }
  pinned = null
  use(t)
}
const gaze = new THREE.Vector3(),
  holding = () => eng?.toys.play.held.name || null
const sight = () => {
    eng.cam.getWorldDirection(gaze)
    return { p: eng.cam.position.toArray(), f: gaze.toArray() }
  },
  scene = () => ({ cam: sight(), walker: seat ? null : walker, view, calm })
// How loud something is from here, and how far to one side
function heard(at) {
  const p = eng.cam.position,
    e = eng.cam.matrixWorld.elements,
    d = [at[0] - p.x, at[1] - p.y, at[2] - p.z],
    l = Math.hypot(...d)
  return { gain: 1 / (1 + l * l * 0.1), pan: ((d[0] * e[0] + d[1] * e[1] + d[2] * e[2]) / (l + 0.6)) * 0.7 }
}
function noise(name, at, gain = 1) {
  const h = at ? heard(at) : { gain: 1, pan: 0 }
  sound.fx(name, { gain: gain * h.gain * 1.2, pan: h.pan })
}
// What a thing asks of the page after it was used
function told(r, t) {
  if (!r) return
  if (r.fx) noise(r.fx, r.at || (t && t.min.map((x, i) => (x + t.max[i]) / 2)), r.gain)
  if (r.music !== undefined) r.music ? sound.play() : sound.stop()
  if (r.side !== undefined) {
    sound.turnTo(r.side)
    if (r.side && !eng.toys.s.play) {
      eng.toys.act.record()
      sound.play()
    }
  }
  if (r.wear) {
    const [what, on] = r.wear
    body.classList.toggle('wear-' + what, on)
    if (what === 'phones') sound.ears(on)
  }
  if (r.loud !== undefined) sound.loud(r.loud)
  // Typing at the computer: the cube on its screen turns to the next side
  if (r.type && lit() && !desk?.on && !turning) {
    const s = eng.screen
    flat(false)
    aimCube(s.yaw + Math.PI / 2, s.pitch)
  }
  if (r.blinds !== undefined) {
    const S = eng.S,
      a = S.closed,
      b = r.blinds
    pressed('blinds', b === 1)
    tween('blinds', 1100, k => {
      S.closed = a + (b - a) * ease(k)
    })
  }
  if (r.toggle) toggle(r.toggle)
  if (r.photo) snap = true
  if (r.hold) {
    body.classList.add('holding')
    leaveSays('Put it down', 'Q')
    hint(isTouch() ? 'Tap to throw it.' : '')
  }
  if (r.say) {
    say(r.say)
    if ((!r.hold && t && (t.group !== 'Lights' || r.wear)) || /^(The .* of|Stopped|Locked|Drawer open)/.test(r.say)) hint(r.say)
    else if (r.show) hint(r.say)
  }
  touch()
}
const leaveSays = (t, k) => {
  $('leave').firstElementChild.textContent = t
  $('leave').lastElementChild.textContent = k
}
// Let go of what you carry: put it down, or throw it
function letGo(gently) {
  if (!holding()) return
  const p = eng.toys.play,
    r = gently ? p.dropHeld(scene()) : p.throwHeld(scene())
  body.classList.remove('holding')
  leaveSays('Step back', 'Esc')
  hint('')
  cue(null)
  told(r)
}
function use(t) {
  if (!t) return
  if (t.carry && view !== 'walk') go('walk')
  if (t.carry && seat) stand()
  const n = t.name,
    acts = eng.toys.act
  if (n === 'frame') openDialog($('showcase'), ground())
  else if (t.project) openProject(t.project)
  else if (t.kind) settleAt(n)
  else if (n === 'screen') {
    if ($('power').getAttribute('aria-pressed') !== 'true') toggle('power')
    go('cube')
  } else if (n === 'cube') go('cube')
  else if (n === 'switch') toggle('lamps')
  else if (t.lamp) flipLamp(t.lamp)
  else if (n === 'arcade') settleAt('arcade')
  else if (n === 'cards') {
    settleAt('cards')
    told(acts.cards(), t)
  } else if (t.place && n !== 'timer') settleAt(t.place)
  else if (acts[n]) {
    told(acts[n](performance.now(), scene()), t)
    if (n === 'timer' && view !== 'walk') settleAt('timer')
  } else toggle(n)
}
// The one button you press on what is in front of you
const press1 = () => (holding() ? letGo(false) : use(aimed))
// While you sit or look closely: use the thing in front of you again, or step back
const again = () => {
  const t = subject()
  if (t) use(t)
  else if (seatName !== 'arcade') stand()
}

// ---------- The same things as a plain list, for keyboards, screen readers and anyone in a hurry ----------
function listThings() {
  const box = $('list'),
    items = [
      ...eng.things.filter(t => !t.twin),
      {
        name: 'power',
        title: 'Computer screen',
        label: () => (lit() ? 'Turn off' : 'Turn on'),
        group: 'Lights',
        state: () => $('power').getAttribute('aria-pressed') === 'true'
      }
    ],
    had = document.activeElement?.dataset?.name
  box.replaceChildren(
    ...['Lights', 'Desk', 'Play', 'Room', 'Rest', 'Projects', 'On the wall']
      .filter(g => items.some(t => t.group === g))
      .map(g => {
        const s = document.createElement('section'),
          h = document.createElement('h3'),
          d = document.createElement('div')
        h.textContent = g
        s.append(h, d)
        for (const t of items.filter(t => t.group === g)) {
          const b = document.createElement('button')
          b.dataset.name = t.name
          b.append(
            Object.assign(document.createElement('span'), { textContent: t.title }),
            Object.assign(document.createElement('small'), { textContent: text(t) })
          )
          if (t.state) b.setAttribute('aria-pressed', !!t.state())
          b.onclick = () => {
            if (t.place || t.carry || t.kind || t.project || ['frame', 'screen', 'cube', 'camera'].includes(t.name)) {
              $('things').close()
              ground().focus({ preventScroll: true })
              use(t)
            } else {
              t.name === 'power' ? toggle('power') : use(t)
              stir = performance.now() + 5000
              listThings()
            }
          }
          d.append(b)
        }
        return s
      })
  )
  $('many').textContent =
    `${items.filter(t => !t.kind && !t.project && !t.plain).length} things that do something. A reload puts them all back.`
  sift()
  if (had) box.querySelector(`[data-name="${had}"]`)?.focus({ preventScroll: true })
}
function sift() {
  const q = $('find').value.trim().toLowerCase()
  let n = 0
  for (const s of $('list').children) {
    let k = 0
    for (const b of s.lastElementChild.children) {
      b.hidden = !(b.textContent + ' ' + s.firstElementChild.textContent).toLowerCase().includes(q)
      k += !b.hidden
    }
    s.hidden = !k
    n += k
  }
  $('none').hidden = !!n
}
$('find').oninput = sift
$('use').onclick = e => {
  $('find').value = ''
  listThings()
  openDialog($('things'), e.currentTarget)
}
$('tidy').onclick = () => {
  const { toys, S } = eng,
    playing = toys.s.play
  body.classList.remove('holding')
  leaveSays('Step back', 'Esc')
  for (const r of toys.tidy()) told(r)
  if (playing) sound.stop()
  sound.turnTo(0)
  for (const k in S.on) S.on[k] = k === 'wall' ? 0 : 1
  if ($('lamps').getAttribute('aria-pressed') !== 'true') toggle('lamps')
  if ($('power').getAttribute('aria-pressed') !== 'true') toggle('power')
  if (S.closed) told({ blinds: 0 })
  stir = performance.now() + 2000
  listThings()
  say('Everything is back in its place')
}
$('home').onclick = () => {
  $('things').close()
  $('reset').click()
}

// ---------- The instant camera: a picture of this very view. It stays in this window unless you save it ----------
let snap = false,
  print = ''
function develop() {
  const c = $('print'),
    k = c.getContext('2d'),
    v = renderer.domElement,
    s = Math.min(v.width, v.height) / eng.toys.play.zoom
  c.width = 720
  c.height = 860
  k.fillStyle = '#f5efe1'
  k.fillRect(0, 0, 720, 860)
  k.imageSmoothingQuality = 'high'
  k.drawImage(v, (v.width - s) / 2, (v.height - s) / 2, s, s, 40, 40, 640, 640)
  // A little fade in the blacks and corners, as instant film has
  k.fillStyle = 'rgba(255,214,160,.07)'
  k.fillRect(40, 40, 640, 640)
  const g = k.createRadialGradient(360, 360, 260, 360, 360, 470)
  g.addColorStop(0, 'rgba(40,20,10,0)')
  g.addColorStop(1, 'rgba(40,20,10,.34)')
  k.fillStyle = g
  k.fillRect(40, 40, 640, 640)
  k.fillStyle = '#5a4a3c'
  k.font = '500 30px ibm-plex-sans, Arial, sans-serif'
  k.textAlign = 'center'
  k.fillText('One Cube', 360, 748)
  k.font = '400 22px ibm-plex-sans, Arial, sans-serif'
  k.fillStyle = '#8a7763'
  k.fillText(new Date().toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }), 360, 786)
  if (print) URL.revokeObjectURL(print)
  print = ''
  $('save').removeAttribute('href')
  c.toBlob?.(b => {
    if (b) {
      print = URL.createObjectURL(b)
      $('save').href = print
    }
  }, 'image/png')
  if (!calm) {
    $('flash').classList.remove('on')
    void $('flash').offsetWidth
    $('flash').classList.add('on')
  }
  openDialog($('photo'), canvas)
}
function filed() {
  if (eng) eng.toys.s.photo = false
  $('flash').classList.remove('on')
}

// ---------- Pointer ----------
let held = null,
  pinch = null
const fingers = new Map()
canvas.addEventListener('pointerdown', e => {
  if (!eng || e.button > 0) {
    if (eng && e.button === 2 && view === 'walk' && locked) second()
    return
  }
  ground().focus({ preventScroll: true })
  const t = e.timeStamp
  if (e.pointerType === 'touch') body.classList.add('touch')
  if (view === 'walk') {
    if (e.pointerType === 'touch') {
      canvas.setPointerCapture(e.pointerId)
      const p = input.touchStart(e.pointerId, e.clientX, e.clientY, byName(seatName)?.kind ? 0 : size.w, size.h, t, seatName === 'arcade')
      if (p.steer) stick(e.clientX, e.clientY, 0, 0)
    } else if (locked) seat ? again() : press1()
    else {
      canvas.setPointerCapture(e.pointerId)
      dragLook = { x: e.clientX, y: e.clientY, moved: 0 }
    }
    return
  }
  try {
    canvas.setPointerCapture(e.pointerId)
  } catch {}
  fingers.set(e.pointerId, [e.clientX, e.clientY])
  if (fingers.size === 2) {
    const [a, b] = fingers.values()
    pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), z: view === 'cube' ? zoom : orbit.fov }
    held = null
    desk?.lift(null, true, true)
    return
  }
  held = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t0: t, moved: false, on: view === 'cube' && !turning }
  if (e.pointerType !== 'mouse') desk.web.touch = true
  if (view === 'cube' && lit() && desk?.press(glass(e), e.clientY)) {
    held.on = false
    held.desk = true
    touch()
    return
  }
  canvas.classList.add('held')
  if (held.on) tweens.delete('aim')
})
canvas.addEventListener('pointermove', e => {
  if (!eng) return
  if (view === 'walk') {
    if (e.pointerType === 'touch') {
      const d = input.touchMove(e.pointerId, e.clientX, e.clientY)
      if (d) {
        lookBy(d.dx * 0.0055, d.dy * 0.0055)
        pinned = null
      }
      const s = input.stick
      if (s?.id === e.pointerId) stick(s.x0, s.z0 ?? s.y0, s.x, s.z)
    } else if (dragLook && !locked) {
      const dx = e.clientX - dragLook.x,
        dy = e.clientY - dragLook.y
      dragLook.x = e.clientX
      dragLook.y = e.clientY
      dragLook.moved += Math.abs(dx) + Math.abs(dy)
      lookBy(-dx * 0.0042, -dy * 0.0042)
    }
    touch()
    return
  }
  if (fingers.has(e.pointerId)) fingers.set(e.pointerId, [e.clientX, e.clientY])
  if (pinch && fingers.size === 2) {
    const [a, b] = fingers.values(),
      k = Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d
    setZoom(view === 'cube' ? pinch.z * k : pinch.z / k)
    return
  }
  if (held) {
    const dx = e.clientX - held.x,
      dy = e.clientY - held.y
    held.x = e.clientX
    held.y = e.clientY
    if (Math.hypot(e.clientX - held.x0, e.clientY - held.y0) > 6) held.moved = true
    if (held.desk) {
      desk.drag(glass(e), e.clientY, held.moved)
      touch()
      return
    }
    if (!held.moved) return
    if (view === 'cube') {
      if (held.on && !eng.screen.flat) {
        eng.screen.yaw += dx / 105
        eng.screen.pitch = Math.max(-1.57, Math.min(1.57, eng.screen.pitch + dy / 105))
        drawScreen()
      }
    } else {
      if (aimed) cue(null)
      const k = eng.cam.fov / 57
      swing(dx * 0.0036 * k, dy * 0.0032 * k)
    }
    touch()
    return
  }
  if (e.pointerType === 'mouse') {
    par.tx = (e.clientX / size.w) * 2 - 1
    par.ty = (e.clientY / size.h) * 2 - 1
    if (view === 'cube') canvas.classList.toggle('point', !!desk?.hover(glass(e)))
    else {
      const t = moving > 0.05 && !arriving ? null : under(e.clientX, e.clientY)
      hoverOn(t, { x: e.clientX, y: e.clientY })
      canvas.classList.toggle('point', !!t)
    }
    touch()
  }
})
function press(x, y, mouse) {
  if (holding()) {
    letGo(false)
    return
  }
  const t = under(x, y)
  if (seat && !seat.free) {
    if (seatName !== 'arcade') t && t === subject() ? again() : !t && subject() ? again() : stand()
    return
  }
  if (t || !mouse) tapOn(t, x, y, mouse)
  else if (!seat) lock()
}
function release(e, cancelled) {
  if (!eng) return
  if (view === 'walk') {
    if (e.pointerType === 'touch') {
      const p = input.touches.get(e.pointerId),
        tap = input.touchEnd(e.pointerId, e.timeStamp, cancelled)
      if (!input.stick) {
        $('stick').classList.remove('on')
      }
      if (tap && p) press(p.x, p.y)
      else if (p && !cancelled && byName(seatName)?.kind && Math.abs(e.clientX - p.x0) > 50) along(e.clientX < p.x0 ? 1 : -1)
      if (!input.active) walker.halt()
    } else if (dragLook) {
      const still = dragLook.moved < 5
      dragLook = null
      if (still && !cancelled) press(e.clientX, e.clientY, true)
    }
    return
  }
  fingers.delete(e.pointerId)
  if (fingers.size < 2) pinch = null
  const h = held
  held = null
  canvas.classList.remove('held')
  if (h?.desk) {
    desk.lift(glass(e), h.moved, cancelled)
    touch()
    return
  }
  // A quick flick to the side goes to the next place
  if (h?.moved && !cancelled && view === 'room' && e.pointerType === 'touch') {
    const dx = e.clientX - h.x0
    if (e.timeStamp - h.t0 < 280 && Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(e.clientY - h.y0)) setSpot(spot + (dx < 0 ? 1 : -1))
  }
  if (h && !h.moved && !cancelled) {
    const t = under(e.clientX, e.clientY)
    if (view === 'room') tapOn(t, e.clientX, e.clientY, e.pointerType === 'mouse')
    else if (t?.name === 'screen' && $('power').getAttribute('aria-pressed') !== 'true') toggle('power')
  }
}
canvas.addEventListener('pointerup', e => release(e, false))
canvas.addEventListener('pointercancel', e => release(e, true))
canvas.addEventListener('lostpointercapture', e => {
  if (held || dragLook || input.touches.has(e.pointerId) || fingers.has(e.pointerId)) release(e, true)
})
canvas.addEventListener('contextmenu', e => e.preventDefault())
canvas.addEventListener(
  'wheel',
  e => {
    e.preventDefault()
    if (!eng || view === 'walk') return
    if (view === 'cube' && desk.wheel(e)) {
      touch()
      return
    }
    const k = Math.exp(Math.max(-80, Math.min(80, e.deltaY)) * 0.0016)
    setZoom(view === 'cube' ? zoom / k : orbit.fov * k)
  },
  { passive: false }
)
function setZoom(z) {
  if (view === 'cube') zoom = Math.max(0.62, Math.min(1.75, z))
  else orbit.fov = Math.max(0.45, Math.min(1.15, z))
  touch()
}
function swing(y, p) {
  orbit.yaw = Math.max(-1.7, Math.min(1.7, orbit.yaw + y))
  orbit.pitch = Math.max(-0.75, Math.min(0.62, orbit.pitch + p))
  touch()
}
function stick(x, y, sx, sz) {
  const s = $('stick')
  s.classList.add('on')
  s.style.left = x + 'px'
  s.style.top = y + 'px'
  s.firstElementChild.style.translate = `${sx * 40}px ${-sz * 40}px`
}
const jump = $('jump')
jump.addEventListener('pointerdown', e => {
  e.preventDefault()
  input.jumpHeld = true
  touch()
})
for (const n of ['pointerup', 'pointercancel', 'pointerleave', 'lostpointercapture'])
  jump.addEventListener(n, () => {
    input.jumpHeld = false
  })
jump.addEventListener('click', e => {
  if (!e.detail) {
    input.jumpHeld = true
    setTimeout(() => {
      input.jumpHeld = false
    }, 80)
  }
})

// ---------- Keyboard, while the room itself has focus ----------
canvas.addEventListener('keydown', e => {
  if (!eng || e.ctrlKey || e.metaKey || e.altKey || modal()) return
  const k = e.code,
    arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[k]
  let did = true
  if (view === 'cube' && !e.repeat) {
    eng.toys.play.tap(k)
    touch()
  }
  if (view === 'cube') {
    const r = desk?.key(e)
    if (r) {
      if (r !== 'type') e.preventDefault()
      touch()
      return
    }
  }
  if (view === 'walk') {
    if (seat && (k === 'Escape' || (seatName === 'arcade' && k === 'KeyE'))) stand()
    else if (seat && byName(seatName)?.kind && (k === 'ArrowLeft' || k === 'ArrowRight')) along(k === 'ArrowLeft' ? -1 : 1)
    else if (input.key(k, true)) pinned = null
    else if (k === 'KeyF' || k === 'Digit2') {
      if (!e.repeat) second()
    } else if (k === 'KeyE' || k === 'Enter' || k === 'Digit1') {
      if (!e.repeat) seat && !seat.free ? again() : press1()
    } else if ((k === 'KeyQ' || k === 'Escape') && holding()) letGo(true)
    else if (k === 'KeyR') {
      letGo(true)
      stand()
      walker.reset()
      input.releaseAll()
    } else if (k === 'KeyC') go('cube')
    else did = false
  } else if (arrow) {
    if (view === 'cube') {
      tweens.delete('aim')
      eng.screen.yaw += arrow[0] * 0.2
      eng.screen.pitch = Math.max(-1.57, Math.min(1.57, eng.screen.pitch + arrow[1] * 0.2))
      drawScreen()
    } else swing(arrow[0] * -0.08, arrow[1] * -0.06)
  } else if (view === 'room' && /^Page(Up|Down)$|^Bracket(Left|Right)$/.test(k)) setSpot(spot + (/Down|Right/.test(k) ? 1 : -1))
  else if (view === 'room' && (k === 'KeyN' || k === 'KeyP')) stepTo(k === 'KeyN' ? 1 : -1)
  else if (view === 'room' && aimed && /^Key[EF]$|^Digit[12]$|^Enter$/.test(k)) {
    if (!e.repeat) /F|2/.test(k) ? second() : use(aimed)
  } else if (k === 'Equal' || k === 'Minus')
    setZoom((view === 'cube') === (k === 'Equal') ? (view === 'cube' ? zoom : orbit.fov) * 1.1 : (view === 'cube' ? zoom : orbit.fov) / 1.1)
  else if (k === 'Escape') {
    if (view === 'cube') go('room')
    else if (aimed) cue(null)
    else {
      say('You are in Room view. Tab goes to the buttons: Cube, Walk, Things and the rest.')
      hint('[Tab] to the buttons|[N] next thing')
    }
  } else did = false
  if (did) {
    e.preventDefault()
    touch()
  }
})
addEventListener('keyup', e => {
  desk?.keyup(e)
  if (input.key(e.code, false)) touch()
})

// ---------- Frame loop ----------
let stir = 0,
  renderer,
  tier,
  scale,
  last = 0,
  clock = 0,
  acc = 0,
  count = 0
const pace = makePace()
const stats = { frames: 0, ms: 0, worst: 0, load: 0, tier: '', scale: 0 }
if (query.has('stats')) {
  const p = document.createElement('pre')
  p.id = 'stats'
  p.style.cssText = 'position:fixed;left:12px;top:62px;z-index:9;margin:0;pointer-events:none;max-height:none;font-size:12px'
  body.append(p)
  stats.el = p
}
function resize() {
  size.w = innerWidth
  size.h = innerHeight
  if (!eng) return
  const d = Math.min(devicePixelRatio || 1, tier.dpr) * scale
  renderer.setPixelRatio(1)
  renderer.setSize(Math.max(2, Math.round(size.w * d)), Math.max(2, Math.round(size.h * d)), false)
  eng.size(renderer.domElement.width, renderer.domElement.height)
  touch()
}
// One picture. The steps below each do one part of it, in this order
function frame(now) {
  requestAnimationFrame(frame)
  if (lost || document.hidden || !eng) {
    last = 0
    return
  }
  const raw = last ? (now - last) / 1000 : 1 / 60,
    dt = Math.min(raw, 0.1)
  last = now
  if (desk.web.calm !== calm) {
    desk.web.calm = calm
    desk.web.dirty = true
  }
  if (modal() || view !== 'cube') desk.pause()
  if (modal() && dirty <= 0) return
  run(dt)
  if (view === 'walk' && !modal()) stepWalk(dt, now)
  if (!modal() || (now < stir && $('things').hasAttribute('open'))) stepThings(dt, now)
  if (!modal() && (view === 'cube' || desk.web.dirty || desk.web.page === 'site') && eng.screen.tick(dt)) touch()
  hearRecord()
  leanWithPointer(dt)
  // With motion off nothing moves by itself, so nothing needs drawing until something changes
  if (calm && dirty <= 0) return
  dirty--
  if (!calm) clock += dt
  placeCamera()
  const info = eng.frame(clock)
  if (snap) takePhoto()
  if (view === 'walk' && !modal()) {
    cue(moving > 0.05 || (seat && !seat.free) ? null : pinned?.t || under(size.w / 2, size.h / 2))
  }
  // What a thing offers can change while the pointer rests on it
  else if (view === 'room' && aimed && !modal()) cue(aimed)
  // A gap of a quarter of a second is a tab that slept, not a slow picture
  if (raw < 0.25) measure(raw * 1000, info)
}
// Feet and head, from whatever is held down
function stepWalk(dt, now) {
  const s = input.state(),
    pushed = s.x || s.z
  if (pinned && (pushed || s.turn || now > pinned.till)) pinned = null
  if (seat && seatName !== 'arcade' && moving < 0.2 && (pushed || s.jump)) stand()
  if (s.turn && !(seat && !seat.free)) {
    lookBy(-s.turn * 1.9 * dt, 0)
    touch()
  }
  const was = walker.p.join()
  if (!seat) walker.update(dt, moving > 0.4 ? {} : s)
  if (was !== walker.p.join() || s.turn || walker.dip > 0.001) touch()
}
// Everything in the room that moves by itself or was set going, and what it asks of the page
function stepThings(dt, now) {
  heading = seatName === 'arcade' ? input.way(heading) : null
  const event = eng.toys.update(dt, {
    calm,
    dir: heading,
    now,
    seen: view !== 'cube',
    cam: sight(),
    walker: seat ? null : walker,
    view,
    px: renderer.domElement.height,
    thump: sound.thump()
  })
  if (event && seatName === 'arcade') sound.fx(event)
  if (eng.toys.busy) touch()
  const play = eng.toys.play
  for (const e of play.queue.splice(0)) told(e)
  for (const k in play.levels) sound.bed(k, play.levels[k] * heard(play.spot(k)).gain)
}
// How far off the record player is, and to which side
function hearRecord() {
  const p = eng.cam.position,
    e = eng.cam.matrixWorld.elements,
    c = eng.toys.places.record?.c || [2.1, 0.9, 1.9],
    d = [c[0] - p.x, c[1] - p.y, c[2] - p.z],
    far = Math.hypot(...d)
  sound.update(far, (d[0] * e[0] + d[1] * e[1] + d[2] * e[2]) / (far + 0.5))
}
// The view shifts its weight a little after the pointer
function leanWithPointer(dt) {
  if (view === 'walk' || calm || Math.abs(par.tx - par.x) + Math.abs(par.ty - par.y) <= 0.002) return
  const k = 1 - Math.exp(-5 * dt)
  par.x += (par.tx - par.x) * k
  par.y += (par.ty - par.y) * k
  touch()
}
// Where the view wants the camera; on the way between two places, a point along that way
function placeCamera() {
  wanted(pose)
  if (moving > 0) {
    const k = glide(1 - moving)
    pose.p.lerpVectors(from.p, pose.p, k)
    pose.q.slerpQuaternions(from.q, pose.q.clone(), k)
    pose.fov = from.fov + (pose.fov - from.fov) * k
    pose.ox = from.ox + (pose.ox - from.ox) * k
    pose.oy = from.oy + (pose.oy - from.oy) * k
  }
  const c = eng.cam,
    s = renderer.domElement.width / size.w
  c.position.copy(pose.p)
  c.quaternion.copy(pose.q)
  c.fov = pose.fov
  if (pose.ox || pose.oy) c.setViewOffset(size.w * s, size.h * s, pose.ox * s, pose.oy * s, size.w * s, size.h * s)
  else c.clearViewOffset()
}
function takePhoto() {
  snap = false
  try {
    develop()
  } catch (e) {
    console.error(e)
    filed()
    hint('The photo did not come out here.')
  }
}
// How long pictures take. Too long, and resolution goes first, then light shafts, before smoothness does
function measure(ms, info) {
  acc += ms / 1000
  count++
  stats.worst = Math.max(stats.worst, ms)
  if (count >= 45) {
    stats.ms = (acc / count) * 1000
    if (stats.el) {
      const v = renderer.domElement
      stats.el.textContent = [
        `${stats.ms.toFixed(1)} ms  worst ${stats.worst.toFixed(0)} ms`,
        `${v.width} x ${v.height}  scale ${scale.toFixed(2)}  ${tier.name}`,
        `${info.calls} draws  ${(info.tris / 1000).toFixed(0)}k triangles`,
        `loaded in ${(stats.load / 1000).toFixed(1)} s`
      ].join('\n')
    }
    stats.worst = acc = count = 0
  }
  if (query.has('scale')) return
  const s = pace.frame(ms)
  if (!s) return
  scale = s.scale
  eng.ease(s.level)
  resize()
}
addEventListener('resize', resize)

// ---------- Start ----------
function trouble(t) {
  $('trouble').hidden = false
  $('trouble').firstElementChild.textContent = t
}
$('again').onclick = () => location.reload()
// ---------- Without 3D: the same room in pictures, with the same places, projects, posters and computer ----------
let still = null // what tools/stills.mjs and the build wrote down about the pictures
const shots = () => {
  const l = $('stills'),
    h = l?.getAttribute('href')
  return !l
    ? Promise.resolve(null)
    : (h
        ? fetch(h).then(r => {
            if (!r.ok) throw new Error('pictures: ' + r.status)
            return r.json()
          })
        : Promise.resolve().then(() => JSON.parse(l.textContent))
      ).catch(e => {
        console.warn(String(e))
        return null
      })
}
async function pictures(why, url = () => '', retry = false) {
  if (album) return
  still = await shots()
  if (album) return
  const from = k => still?.files?.[k] || url(k),
    views = still?.views || {},
    poster = $('poster'),
    src = n =>
      (views[n] &&
        (views[n].src || (n === 'bed' ? poster.getAttribute('src') : n === 'bed-tall' ? $('posterTall')?.getAttribute('srcset') : ''))) ||
      ''
  if (document.pointerLockElement) document.exitPointerLock()
  for (const d of all('dialog[open]')) d.close()
  stopWalking()
  body.classList.remove('seated', 'holding', 'wear-cap', 'wear-glasses', 'wear-phones')
  $('plate').hidden = true
  sound.stop?.()
  tweens.clear()
  turning = null
  const cv = Object.assign(document.createElement('canvas'), { id: 'tube', width: 1024, height: 772 }),
    c = cv.getContext('2d')
  c?.scale(2, 2)
  const old = eng?.screen,
    make = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h })
  if (c)
    tv = makeTube(c, {
      canvas: make,
      seed: Date.now(),
      yaw: old?.yaw ?? REST[0],
      pitch: old?.pitch ?? REST[1],
      ...(old ? { web: old.web } : {})
    })
  const list = [
    { name: 'frame', title: 'Selected work', text: 'Open', main: 1 },
    { name: 'screen', title: 'Computer', text: 'Use it', main: 1 },
    ...pieces(GALLERY, []).map(t => ({ ...t, text: 'Look closer' })),
    ...PROJECTS.map(p => ({ name: 'project:' + p.id, title: p.name, text: 'See the project', project: p.id }))
  ]
  album = makeAlbum({
    list: views,
    src,
    things: Object.fromEntries(list.map(t => [t.name, t])),
    use: n => {
      const t = byName(n)
      t.kind ? hang(n) : t.project ? openProject(t.project) : n === 'screen' ? leaf('cube') : openDialog($('showcase'), ground())
    },
    tube: cv,
    panel: () => $('panel').getBoundingClientRect(),
    tag: $('tag'),
    calm: () => calm
  })
  Object.assign(album, { list, from })
  eng = null
  seat = null
  seatName = ''
  canvas.hidden = true
  canvas.after(album.root)
  if (!work) work = showcase(PROJECTS, from)
  if (!desk) startDesk(tv?.web || makeWeb({ canvas: make }), from)
  else tv?.run(desk.on ? 'web' : 'cube')
  const seen = VIEWS.filter(v => album.has(v.id))
  body.classList.add('still')
  body.classList.toggle('bare', !seen.length)
  for (const b of all('#spots div button')) b.hidden = !album.has(b.dataset.spot)
  $('spots').classList.toggle('one', seen.length < 2)
  $('spots').style.setProperty('--n', seen.length)
  if (!album.has('cube')) $('panel').prepend(cv)
  $('panel').inert = false
  $('panel').style.opacity = ''
  touchTube(cv)
  addEventListener('resize', () => album.resize())
  sync()
  setSpot(spot)
  leaf(!seen.length || location.hash === '#cube' ? 'cube' : 'room')
  body.classList.remove('loading')
  trouble(why)
  $('again').textContent = retry ? 'Try again' : 'Close'
  $('again').onclick = () => {
    if (retry) location.reload()
    else {
      $('trouble').hidden = true
      ground().focus({ preventScroll: true })
    }
  }
}
// Turning over to another picture
function leaf(v) {
  if (v === 'walk') v = 'room'
  if (seatName) stand()
  view = v
  body.dataset.view = v
  for (const b of all('[data-go]')) b.setAttribute('aria-pressed', b.dataset.go === v)
  $('tag').classList.remove('on')
  album.show(v === 'cube' && album.has('cube') ? 'cube' : VIEWS[spot].id)
  if (v === 'cube') {
    drawScreen()
    if (desk?.on) idle()
  }
  say(v === 'cube' ? 'Cube view' : VIEWS[spot].name + '. A still picture')
  hint(v === 'cube' ? '' : isTouch() ? 'Swipe to look around. Tap a frame to open it.' : '[←] [→] look around|Click a frame to open it')
}
// A picture off the wall, with its label. On a website each is a file; the single page cuts it out of the sheet it carries
async function hang(name) {
  const t = byName(name)
  if (!t || seatName === name) return
  const side = seatName ? hang.way || 0 : 0
  seatName = name
  body.classList.add('seated')
  $('plate').hidden = false
  label(t)
  hint(isTouch() ? '' : '[←] [→] along the wall')
  const id = name.slice(6),
    cut = (hang.cut ||= {})
  let a = still?.art?.[id] || cut[id] || ''
  if (!a && album.from('printsGallery.webp'))
    try {
      const r = GALLERY.find(p => p.id === id).rect,
        im = (hang.sheet ||= new Image())
      if (!im.src) im.src = album.from('printsGallery.webp')
      await im.decode()
      const c = Object.assign(document.createElement('canvas'), { width: r[2], height: r[3] })
      c.getContext('2d').drawImage(im, ...r, 0, 0, r[2], r[3])
      const b = await new Promise(f => c.toBlob(f, 'image/png'))
      if (b) a = cut[id] = URL.createObjectURL(b)
    } catch {}
  if (seatName === name) a ? album.hang(t, a, side) : album.hang(null)
}
// Drags on the flat screen turn the cube or scroll the page, as on the real one; elsewhere a swipe goes to the next place
function touchTube(cv) {
  const at = e => {
    const r = cv.getBoundingClientRect()
    return { x: ((e.clientX - r.left) / r.width) * 512, y: ((e.clientY - r.top) / r.height) * 386 }
  }
  let h = null,
    swipe = null
  cv.onpointerdown = e => {
    if (e.button > 0) return
    e.stopPropagation()
    cv.setPointerCapture(e.pointerId)
    if (e.pointerType !== 'mouse') desk.web.touch = true
    h = { x: e.clientX, y: e.clientY, y0: e.clientY, far: false, desk: desk.press(at(e), e.clientY) }
    if (!h.desk) tweens.delete('aim')
  }
  cv.onpointermove = e => {
    if (!h) {
      cv.style.cursor = desk.hover(at(e)) ? 'pointer' : ''
      return
    }
    const dx = e.clientX - h.x,
      dy = e.clientY - h.y
    h.x = e.clientX
    h.y = e.clientY
    h.far ||= Math.abs(e.clientY - h.y0) > 6
    if (h.desk) desk.drag(at(e), e.clientY, h.far)
    else if (!tv.flat && !turning) {
      tv.yaw += dx / 105
      tv.pitch = Math.max(-1.57, Math.min(1.57, tv.pitch + dy / 105))
      drawScreen()
    }
  }
  cv.onpointerup = e => {
    if (h?.desk) desk.lift(at(e), h.far, false)
    h = null
  }
  cv.onpointercancel = () => {
    if (h?.desk) desk.lift(null, true, true)
    h = null
  }
  const root = album.root
  root.addEventListener(
    'wheel',
    e => {
      if (view === 'cube' && desk.wheel(e)) e.preventDefault()
    },
    { passive: false }
  )
  root.addEventListener('pointerdown', e => {
    if (e.pointerType === 'touch') {
      body.classList.add('touch')
      swipe = { x: e.clientX, y: e.clientY }
    }
  })
  addEventListener('pointercancel', () => {
    swipe = null
  })
  addEventListener('pointerup', e => {
    if (!swipe) return
    const dx = e.clientX - swipe.x,
      dy = e.clientY - swipe.y
    swipe = null
    if (Math.abs(dx) < 44 || Math.abs(dx) < 1.5 * Math.abs(dy) || modal() || view === 'cube') return
    const d = dx < 0 ? 1 : -1
    seatName ? along(d) : setSpot(spot + d)
  })
  document.addEventListener('keydown', e => {
    if (
      modal() ||
      e.ctrlKey ||
      e.metaKey ||
      e.altKey ||
      /^(INPUT|TEXTAREA)$/.test(e.target.tagName) ||
      e.target.closest?.('[role=tablist]')
    )
      return
    const k = e.code,
      d = { ArrowLeft: -1, ArrowRight: 1, PageUp: -1, PageDown: 1, BracketLeft: -1, BracketRight: 1 }[k],
      own = e.target === root || e.target === body
    let did = true
    if (view === 'cube' && own) {
      const r = desk.key(e)
      if (r) {
        if (r !== 'type') e.preventDefault()
        return
      }
    }
    if (k === 'Escape') {
      if (seatName) stand()
      else if (view === 'cube' && album.has(VIEWS[spot].id)) leaf('room')
      else did = false
    } else if (seatName && d) along(d)
    else if (view === 'room' && d) setSpot(spot + d)
    else if (view === 'cube' && own && /^Arrow/.test(k)) {
      tweens.delete('aim')
      tv.yaw += (k === 'ArrowRight') * 0.2 - (k === 'ArrowLeft') * 0.2
      tv.pitch = Math.max(-1.57, Math.min(1.57, tv.pitch + (k === 'ArrowDown') * 0.2 - (k === 'ArrowUp') * 0.2))
      drawScreen()
    } else did = false
    if (did) e.preventDefault()
  })
}
let gone = 0,
  address = () => ''
canvas.addEventListener('webglcontextlost', e => {
  e.preventDefault()
  lost = true
  stopWalking()
  trouble('The 3D picture stopped. Your cube is still here.')
  $('again').textContent = 'Reload'
  clearTimeout(gone)
  gone = setTimeout(
    () => pictures('3D stopped here, so these are still pictures of the room. Your cube is as you left it.', address, true),
    3500
  )
})
canvas.addEventListener('webglcontextrestored', () => {
  clearTimeout(gone)
  if (!album) location.reload()
})
// The opening screen: one side of a cube, and what is going on behind it
const STEPS = [
  'Finding the door',
  'Unpacking the shelves',
  'Making the bed, roughly',
  'Hanging the posters straight',
  'Plugging in the computer',
  'Warming up the lamps',
  'Waiting for the sun to drop',
  'Putting the needle back',
  'Nearly there',
  'Come in'
]
let done = 0
function opened(k) {
  const n = Math.min(9, Math.floor(k * 9 + 0.001))
  if (n <= done && done) return
  done = n
  const l = $('load')
  l.setAttribute('aria-valuenow', n)
  l.setAttribute('aria-valuetext', STEPS[n])
  l.querySelector('span').textContent = STEPS[n]
  ;[...l.querySelectorAll('i')].forEach((e, i) => e.classList.toggle('on', i < n))
}
// The room itself sits inside the single file. On a website it is a file of its own, and shows how far it is
async function load(progress) {
  const el = $('pack'),
    src = el.getAttribute('href')
  if (!src) {
    const raw = atob(el.textContent),
      out = new Uint8Array(raw.length)
    el.textContent = ''
    for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i)
    return out
  }
  for (let left = 1; ; left--)
    try {
      const r = await fetch(src)
      if (!r.ok) throw new Error('room: ' + r.status)
      if (!r.body?.getReader) return new Uint8Array(await r.arrayBuffer())
      const all = +el.dataset.size,
        out = new Uint8Array(all),
        read = r.body.getReader()
      let at = 0
      for (;;) {
        const { done, value } = await read.read()
        if (done) break
        if (at + value.length > all) throw new Error('room: too long')
        out.set(value, at)
        at += value.length
        progress(at / all)
      }
      if (at !== all) throw new Error('room: cut short')
      return out
    } catch (e) {
      if (!left) throw e
    }
}
async function start() {
  sync()
  size.w = innerWidth
  size.h = innerHeight
  opened(0)
  const t0 = performance.now(),
    web = !$('pack') || $('pack').hasAttribute('href'),
    from0 = web ? 0.62 : 0.12,
    asked = query.has('still') || query.has('flat') || !$('pack')
  let why = asked ? 'You asked for the still pictures of the room.' : ''
  await new Promise(r => setTimeout(r, 30))
  // Whether 3D works here is known before the room is fetched, so a browser without it never waits for it
  if (!asked)
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance' })
    } catch {
      why = '3D could not start in this browser, so these are still pictures of the room.'
    }
  if (why && web) return pictures(why)
  const pack = await unpack(await load(k => opened(k * from0))),
    urls = {},
    url = (address = k => {
      try {
        return (urls[k] ||= URL.createObjectURL(new Blob([pack.file(k)], { type: 'image/webp' })))
      } catch {
        return ''
      }
    })
  if (why) return pictures(why, url)
  opened(from0)
  work = showcase(PROJECTS, url)
  const mem = navigator.deviceMemory || 8,
    name = query.get('quality') || (coarse.matches || mem <= 4 ? 'medium' : 'high')
  tier = { ...(TIERS[name] || TIERS.high), name }
  scale = +query.get('scale') || 1
  const logos = {}
  await Promise.all([
    document.fonts.load('500 40px ibm-plex-sans').catch(() => {}),
    ...PROJECTS.filter(p => p.logo !== false).map(async p => {
      const i = new Image()
      i.src = url(`p/${p.id}-logo.webp`)
      try {
        await i.decode()
        logos[p.id] = i
      } catch {}
    })
  ])
  const built = await makeEngine({
    renderer,
    bytes: pack,
    tier,
    projects: PROJECTS,
    logos,
    canvas: (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h }),
    progress: k => opened(from0 + (0.98 - from0) * k),
    decode: async (b, max) => {
      const im = await createImageBitmap(new Blob([b], { type: 'image/webp' }), {
        ...(max ? { resizeWidth: max, resizeHeight: max, resizeQuality: 'high' } : {}),
        colorSpaceConversion: 'none',
        premultiplyAlpha: 'none'
      })
      return new THREE.Texture(im)
    }
  })
  eng = built
  walker = new Walker(ROOM, eng.solids, SPAWN)
  furnish()
  startDesk(eng.screen.web, url)
  setCalm(calm)
  resize()
  sync()
  const first = location.hash.slice(1)
  if (first === 'cube' || first === 'walk') {
    go(first)
    tweens.delete('view')
    moving = 0
  } else hint(isTouch() ? 'Drag to look. Tap anything that looks useful.' : 'Drag to look around|Click anything that looks useful')
  if (view === 'room' && !calm) arrive()
  // Draw once behind the loading picture so the first visible frame is complete
  eng.frame(0)
  stats.load = performance.now() - t0
  opened(1)
  body.classList.remove('loading')
  if (!calm) {
    eng.T.uOn.value = 0
    tween('power', 1300, k => {
      eng.T.uOn.value = k
    })
  }
  // For looking inside, and for the tests. Everyone else gets a page that keeps its things to itself
  if (query.has('debug'))
    window.oneCube = {
      stats,
      cube,
      eng,
      walker,
      sound,
      go,
      use,
      stand,
      letGo,
      options,
      setSpot,
      settleAt,
      get spot() {
        return VIEWS[spot].id
      },
      get holding() {
        return holding()
      },
      get aimed() {
        return aimed?.name || null
      },
      get seat() {
        return seatName
      },
      get view() {
        return view
      }
    }
  requestAnimationFrame(frame)
}
// One slow step in from the door. It is already under way when the picture clears, and any press, key or wheel ends it at once
let arriving = false
function arrive() {
  wanted(pose)
  from.p.copy(pose.p).add(new THREE.Vector3(-0.12, 0.05, 0.26).applyQuaternion(pose.q))
  from.q.copy(pose.q).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), 0.055))
  from.fov = pose.fov
  from.ox = pose.ox
  from.oy = pose.oy
  arriving = true
  moving = 0.7
  tween(
    'view',
    4200,
    k => {
      moving = 0.7 * (1 - k)
    },
    () => {
      arriving = false
    }
  )
  const stop = () => {
    if (arriving && tweens.has('view') && view === 'room') depart(420)
    arriving = false
  }
  for (const e of ['pointerdown', 'keydown', 'wheel']) addEventListener(e, stop, { once: true, capture: true, passive: true })
}
// What the page itself adds to the room's own list: words that fit the label, the pictures on the wall and the project frames
function furnish() {
  const T = eng.things,
    P = eng.toys.places,
    set = (n, o) => {
      const t = byName(n)
      if (t) Object.assign(t, o)
    }
  set('screen', { title: 'Computer', label: () => (desk.on ? 'Use the browser' : 'Use the cube') })
  set('cube', { title: 'Desk cube', label: 'Turn it on the screen' })
  set('blinds', { label: () => (eng.S.closed > 0.5 ? 'Raise' : 'Lower') })
  set('frame', { title: 'Selected work', label: 'Open', group: 'Projects', near: P.frame && 'frame' })
  for (const t of [
    ...pieces(GALLERY, eng.solids),
    ...frames(eng.live.logos, eng.room.shared.uLo.value.toArray(), eng.room.shared.uHi.value.toArray(), PROJECTS, eng.solids)
  ]) {
    T.push(t)
    if (t.spot) P[t.name] = t.spot
  }
}
start().catch(e => {
  console.error(e)
  pictures('The 3D room did not load, so these are still pictures of it.', address, true).catch(e => {
    console.error(e)
    body.classList.remove('loading')
    trouble('The room did not load.')
  })
})
