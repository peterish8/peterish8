// The computer's two programs as the page sees them: the tabs and the browser's controls in the panel, and keys, taps and drags on the tube.
import { SECTIONS, NAMES, inMenu, tidy, SITE } from './web.js'
const S = 482 / 1060 // the site's pixels in the tube's own units
// Places on the site's own bar and first page that lead to another part: x0, x1, y0, y1, part
const LINKS = [
    [0, 112, 0, 40, 0],
    [118, 171, 0, 40, 1],
    [172, 240, 0, 40, 2],
    [241, 326, 0, 40, 3],
    [980, 1060, 0, 40, 4]
  ],
  FIRST = [
    [388, 553, 450, 494, 1],
    [563, 672, 450, 494, 4]
  ]
const SOUNDS = { hop: 'out', sticker: 'beep', face: 'claim', solved: 'level', bonk: 'over', open: 'click', new: 'click', blocked: 'knob' }

export function makePane({ $, web, picture, hear, say, screen, changed, isTouch }) {
  const tabs = { cube: $('tabCube'), web: $('tabWeb') },
    panes = { cube: $('cubePane'), web: $('webPane') },
    addr = $('addr'),
    note = (t, loud) => {
      $('webNote').textContent = t
      $('webNote').classList.toggle('loud', !!loud)
      say(t)
    },
    parts = []
  let on = 'cube',
    asked = false,
    was = null,
    start = null,
    speed = 0
  SECTIONS.forEach((name, i) => {
    const b = document.createElement('button')
    b.textContent = name
    b.onclick = () => web.show(i)
    parts.push(b)
    $('parts').append(b)
  })

  // ---- Which program is running
  function run(p, focus) {
    if (p === on) return
    const lost = panes[on].contains(document.activeElement)
    on = p
    for (const k in tabs) {
      tabs[k].setAttribute('aria-selected', k === p)
      tabs[k].tabIndex = k === p ? 0 : -1
      panes[k].hidden = k !== p
    }
    if (p === 'web') {
      load()
      sync()
      if (!$('webNote').textContent) note(HELP.new)
    } else web.pause()
    if (focus) tabs[p].focus({ preventScroll: true })
    else if (lost) screen()
    changed(p)
    if (!focus) say(p === 'web' ? 'Browser. ' + $('webNote').textContent : 'Cube')
  }
  for (const k in tabs) {
    tabs[k].onclick = () => run(k)
    tabs[k].onkeydown = e => {
      if (/^Arrow(Left|Right)$|^Home$|^End$/.test(e.code)) {
        e.preventDefault()
        run(e.code === 'Home' ? 'cube' : e.code === 'End' ? 'web' : k === 'cube' ? 'web' : 'cube', true)
      }
    }
  }
  // The pictures are only unpacked once somebody opens the browser
  async function load() {
    if (asked) return
    asked = true
    for (let i = 0; i < SECTIONS.length; i++) {
      try {
        web.pics[i] = await picture(i + 1)
      } catch {
        if (!i) web.failed = true
      }
      web.dirty = true
    }
  }

  // ---- What the panel says about the page that is open
  const HELP = {
    new: 'Type an address, or pick the one shortcut.',
    open: 'Opening prathick.pro.',
    loaded: 'prathick.pro is open. Scroll the screen, or pick a part.',
    blocked: `Blocked. Only ${SITE} opens on this computer. There is a small game on the screen while you are here.`,
    pause: 'Paused.'
  }
  function sync() {
    const p = web.page,
      playing = p === 'blocked' && web.mode !== 'ready'
    $('webTitle').textContent = p === 'new' ? 'New tab' : p === 'site' ? SITE : 'Blocked'
    $('tile').hidden = p !== 'new'
    $('parts').hidden = p !== 'site'
    $('play').hidden = p !== 'blocked'
    $('newTab').hidden = p === 'new'
    $('hop').textContent = web.mode === 'run' ? 'Hop' : web.mode === 'over' ? 'Play again' : web.mode === 'pause' ? 'Go on' : 'Play'
    $('tuck').disabled = web.mode !== 'run'
    $('quit').hidden = !playing
    parts.forEach((b, i) => b.setAttribute('aria-pressed', i === web.section))
  }
  const heard = e => {
    if (SOUNDS[e]) hear(SOUNDS[e])
    if (HELP[e]) note(HELP[e])
    if (e === 'loaded' && web.failed) note('The picture didn’t load here. The button below opens the real site.', true)
    if (e === 'run')
      note(
        isTouch()
          ? 'Tap to hop, hold for a higher hop, swipe down to tuck.'
          : 'Space or Up hops, hold for a higher hop. Down tucks. Esc stops.'
      )
    if (e === 'over') note(`You bumped into ${NAMES[web.game.hit]}. Score ${web.game.score}, best ${web.game.best}.`)
    if (e === 'open') addr.value = SITE
    if (e === 'new') addr.value = ''
    if (['new', 'open', 'blocked', 'run', 'over', 'pause', 'scroll'].includes(e)) sync()
  }
  web.listen(heard)

  // ---- The address field. What is typed goes to the checker and, as plain text, to the picture of the address bar. Nowhere else
  const shown = () => (web.page === 'site' ? 'www.' + SITE : web.page === 'blocked' ? web.bad : '')
  addr.onfocus = () => {
    web.pause()
    web.focus = true
    web.typed = tidy(addr.value, 60)
    web.dirty = true
  }
  addr.oninput = () => {
    web.typed = tidy(addr.value, 60)
    web.dirty = true
  }
  addr.onblur = () => {
    web.focus = false
    web.typed = shown()
    web.dirty = true
  }
  $('go').onsubmit = e => {
    e.preventDefault()
    if (web.go(addr.value) === 'empty') {
      note('Type an address first.', true)
      return
    }
    screen()
  }
  $('tile').onclick = () => {
    web.visit()
    screen()
  }
  $('newTab').onclick = () => {
    web.home()
    addr.focus({ preventScroll: true })
  }

  // ---- Game buttons. A press counts at once; the keyboard's own click is a short tap
  const hold = (b, f) => {
    b.addEventListener('pointerdown', e => {
      if (e.button > 0) return
      e.preventDefault()
      f(true)
    })
    for (const n of ['pointerup', 'pointercancel', 'pointerleave', 'lostpointercapture']) b.addEventListener(n, () => f(false))
    b.addEventListener('click', e => {
      if (!e.detail) {
        f(true)
        setTimeout(() => f(false), 160)
      }
    })
  }
  hold($('hop'), v => web.hop(v))
  hold($('tuck'), v => web.tuck(v))
  $('quit').onclick = () => leave()
  function leave() {
    if (!web.leave()) return false
    note(HELP.blocked)
    sync()
    screen()
    return true
  }

  const HOP = { Space: 1, ArrowUp: 1, KeyW: 1 },
    TUCK = { ArrowDown: 1, KeyS: 1 }
  // Returns true when used, 'type' when the letter belongs in the address field
  function key(e) {
    if (on !== 'web' || $('panel').inert) return false
    const k = e.code,
      p = web.page
    if (k === 'Escape') {
      if (!leave()) run('cube')
      return true
    }
    if (p === 'blocked') {
      if (web.mode === 'run') {
        if (HOP[k]) {
          if (!e.repeat) web.hop(true)
          return true
        }
        if (TUCK[k]) {
          web.tuck(true)
          return true
        }
        return false
      }
      if (k === 'Space' || k === 'ArrowUp' || k === 'Enter' || (k === 'KeyR' && web.mode === 'over')) {
        if (!e.repeat) web.hop(true)
        return true
      }
    }
    if (p === 'site') {
      const d = { ArrowDown: 130, ArrowUp: -130, PageDown: 620, PageUp: -620, Space: e.shiftKey ? -620 : 620, Home: -1e5, End: 1e5 }[k]
      if (d) {
        web.by(d)
        return true
      }
      if (k === 'ArrowLeft' || k === 'ArrowRight') {
        web.show(web.section + (k === 'ArrowRight' ? 1 : -1))
        return true
      }
    }
    if (p === 'new' && (k === 'Enter' || k === 'Space')) {
      web.visit()
      return true
    }
    if (/^Arrow|^Equal$|^Minus$/.test(k)) return k.startsWith('Arrow')
    if (e.key?.length === 1 && e.key !== ' ') {
      if (document.activeElement !== addr) {
        addr.value = ''
        addr.focus({ preventScroll: true })
      }
      return 'type'
    }
    return false
  }
  function keyup(e) {
    if (HOP[e.code] || e.code === 'Enter' || e.code === 'KeyR') web.hop(false)
    if (TUCK[e.code]) web.tuck(false)
  }
  panes.web.addEventListener('keydown', e => {
    if (e.target === addr) {
      if (e.code === 'Escape') {
        e.preventDefault()
        screen()
      }
      return
    }
    if (/^Arrow(Up|Down)$|^Escape$/.test(e.code) && key(e)) e.preventDefault()
  })
  panes.web.addEventListener('keyup', e => {
    if (e.target !== addr && /^Arrow/.test(e.code)) keyup(e)
  })

  // ---- Taps and drags. p is a point on the tube in its own units, or null when the glass was missed
  function link(p) {
    if (web.page !== 'site' || web.load < 1 || !p) return -1
    const x = (p.x - 15) / S,
      y = (p.y - 46) / S
    return (
      (LINKS.concat(web.at < 60 ? FIRST.map(l => [l[0], l[1], l[2] - web.at, l[3] - web.at, l[4]]) : []).find(
        l => x >= l[0] && x <= l[1] && y >= l[2] && y <= l[3]
      ) || [])[4] ?? -1
    )
  }
  const target = p => (!p ? null : on === 'cube' ? inMenu(p.x, p.y) : web.hit(p.x, p.y))
  // True when the press belongs to the computer and should not turn the cube
  function press(p, y) {
    const t = target(p)
    if (on === 'cube' && !t) return false
    start = { t, y, p, hop: false }
    was = p
    speed = 0
    if (on === 'web' && web.page === 'blocked' && (t === 'game' || !t)) {
      start.hop = true
      web.hop(true)
    }
    return true
  }
  function drag(p, y, moved) {
    if (!start) return
    if (start.hop) {
      if (y - start.y > 26) {
        web.hop(false)
        web.tuck(true)
      }
      return
    }
    if (moved && web.page === 'site' && on === 'web' && p && was) {
      const d = (was.y - p.y) / S
      speed = speed * 0.6 + d * 0.4
      web.slide(d)
    }
    if (p) was = p
  }
  function lift(p, moved, cancelled) {
    const s = start
    start = null
    if (!s) return
    web.hop(false)
    web.tuck(false)
    if (s.hop || cancelled) return
    if (moved) {
      if (web.page === 'site' && on === 'web') web.by(speed * 9)
      return
    }
    if (target(p) !== s.t) return
    if (s.t === 'cube' || s.t === 'web') run(s.t)
    else if (s.t === 'home') web.home()
    else if (s.t === 'tile') web.visit()
    else if (s.t === 'address') {
      addr.focus({ preventScroll: true })
      addr.select()
    } else if (s.t === 'page') {
      const i = link(p)
      if (i >= 0) web.show(i)
    }
  }
  function hover(p) {
    const t = target(p),
      o = on === 'web' ? t : null
    if (web.over !== o) {
      web.over = o
      if (on === 'web') web.dirty = true
    }
    return !!t && (t !== 'page' || link(p) >= 0) && t !== 'game'
  }
  return {
    get on() {
      return on === 'web'
    },
    run,
    key,
    keyup,
    press,
    drag,
    lift,
    hover,
    web,
    pause: () => web.pause(),
    home: () => web.home(),
    wheel(e) {
      if (on !== 'web' || e.ctrlKey) return false
      if (web.page === 'site') web.by(Math.max(-400, Math.min(400, e.deltaY * (e.deltaMode ? 30 : 1) * 1.2)))
      return web.page === 'site'
    }
  }
}
