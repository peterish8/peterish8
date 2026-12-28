// The tour without 3D: the same places to stand and the same things to open, over pictures drawn beforehand by the room's own renderer.
// tools/stills.mjs makes the pictures and works out where in each of them a thing can be pressed; both go into still.json.
const NS = 'http://www.w3.org/2000/svg',
  el = (t, p = {}, ...kids) => {
    const e = Object.assign(document.createElement(t), p)
    e.append(...kids)
    return e
  }
const shape = (t, a) => {
  const e = document.createElementNS(NS, t)
  for (const k in a) e.setAttribute(k, a[k])
  return e
}

// How a picture lies in the window: it always covers it. `aim` is a part of it (x, y, w, h) that has to fit a free area
export function cover(w, h, p, aim, free) {
  let s = Math.max(w / p.w, h / p.h),
    x = (w - p.w * s) / 2,
    y = (h - p.h * s) / 2
  if (aim) {
    s = Math.max(s, Math.min(free.w / aim.w, free.h / aim.h))
    x = free.x + free.w / 2 - (aim.x + aim.w / 2) * s
    y = free.y + free.h / 2 - (aim.y + aim.h / 2) * s
  }
  return { s, x: Math.min(0, Math.max(w - p.w * s, x)), y: Math.min(0, Math.max(h - p.h * s, y)) }
}
// The matrix that lays a w by h rectangle on four points (top left, top right, bottom right, bottom left), for CSS
export function drape(w, h, [a, b, c, d]) {
  const x = a[0] - b[0] + c[0] - d[0],
    y = a[1] - b[1] + c[1] - d[1],
    p = b[0] - c[0],
    q = d[0] - c[0],
    r = b[1] - c[1],
    s = d[1] - c[1],
    k = p * s - q * r,
    g = (x * s - q * y) / k,
    i = (p * y - x * r) / k
  return [
    (b[0] - a[0] + g * b[0]) / w,
    (b[1] - a[1] + g * b[1]) / w,
    0,
    g / w,
    (d[0] - a[0] + i * d[0]) / h,
    (d[1] - a[1] + i * d[1]) / h,
    0,
    i / h,
    0,
    0,
    1,
    0,
    a[0],
    a[1],
    0,
    1
  ]
}

// list: still.json. src(name): the address of a picture, or nothing. use(name): something was pressed
export function makeAlbum({ list, src, things, use, tube, panel, tag, calm }) {
  const root = el('div', { id: 'album', tabIndex: 0 }),
    stage = el('div', { className: 'stage' }),
    marks = shape('svg', { class: 'marks' }),
    glass = el('div', { id: 'glass', hidden: true }, tube),
    wall = el('div', { id: 'hang', hidden: true })
  root.setAttribute('role', 'group')
  root.setAttribute('aria-label', 'The room in still pictures')
  stage.append(glass, marks)
  root.append(stage, wall)
  let now = null,
    name = '',
    near = false,
    img = null
  const tall = () => innerWidth <= innerHeight,
    pick = n => (((tall() && src(n + '-tall')) || !src(n)) && list[n + '-tall'] ? n + '-tall' : n)
  const has = n => !!(src(n) || src(n + '-tall'))
  function free() {
    const p = panel(),
      up = innerWidth <= 720 || innerWidth < innerHeight
    return up
      ? { x: 8, y: 58, w: innerWidth - 16, h: Math.max(130, p.top - 70) }
      : { x: 16, y: 56, w: Math.max(240, p.left - 40), h: innerHeight - 150 }
  }
  function layout() {
    if (!now) return
    const q = now.glass,
      box = q && { x: Math.min(q[0][0], q[3][0]), y: Math.min(q[0][1], q[1][1]) }
    if (q) {
      box.w = Math.max(q[1][0], q[2][0]) - box.x
      box.h = Math.max(q[2][1], q[3][1]) - box.y
      const up = innerWidth <= 720 || innerWidth < innerHeight,
        k = near ? (up ? 1.08 : 1.2) : up ? 1.47 : 2.3 // as close as the 3D view goes
      box.x -= (box.w * (k - 1)) / 2
      box.y -= (box.h * (k - 1)) / 2
      box.w *= k
      box.h *= k
    }
    const c = cover(innerWidth, innerHeight, now, box, q && free())
    stage.style.width = now.w + 'px'
    stage.style.height = now.h + 'px'
    stage.style.transform = `translate(${c.x}px,${c.y}px) scale(${c.s})`
    stage.style.setProperty('--px', 1 / c.s)
  }
  function hide() {
    tag.classList.remove('on')
  }
  function point(t, g, m) {
    const r = g.getBoundingClientRect(),
      x = Math.max(110, Math.min(innerWidth - 110, r.left + r.width / 2)),
      up = r.top + r.height * 0.5 > innerHeight * 0.62
    tag.firstElementChild.textContent = t.title
    tag.lastElementChild.replaceChildren(el('span', { textContent: m }))
    tag.style.left = x + 'px'
    tag.style.top = (up ? r.top + 14 : Math.min(r.bottom - 14, innerHeight - 190)) + 'px'
    tag.classList.toggle('up', up)
    tag.classList.add('on')
  }
  // Each thing is outlined by its own corners, so what lights up is what you press
  function mark() {
    marks.replaceChildren()
    marks.setAttribute('viewBox', `0 0 ${now.w} ${now.h}`)
    hide()
    // The dot sits near the lower edge, clear of what the frame or the screen shows
    for (const [id, pts] of Object.entries(now.marks)) {
      const t = things[id]
      if (!t) continue
      const g = shape('g', {
          role: 'button',
          tabindex: 0,
          'aria-label': `${t.title}. ${t.text}`,
          class: t.main ? 'main' : '',
          'data-name': id
        }),
        m = [0, 1].map(k => (pts[0][k] + pts[1][k]) * 0.07 + (pts[2][k] + pts[3][k]) * 0.43)
      g.append(shape('polygon', { points: pts.map(p => p.join()).join(' ') }))
      if (t.main) g.append(shape('circle', { cx: m[0], cy: m[1], r: 5 }))
      const go = () => {
        hide()
        use(id)
      }
      g.onclick = go
      g.onkeydown = e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          go()
        }
      }
      g.onpointerenter = e => {
        if (e.pointerType === 'mouse') point(t, g, t.text)
      }
      g.onfocus = () => {
        if (g.matches(':focus-visible')) point(t, g, t.text)
      }
      g.onpointerleave = g.onblur = hide
      marks.append(g)
    }
  }
  function show(n) {
    const k = pick(n),
      p = list[k]
    if (!p || !src(k)) return false
    name = n
    if (now === p) {
      layout()
      return true
    }
    now = p
    const old = img
    img = el('img', { alt: p.alt || '', src: src(k), width: p.w, height: p.h, draggable: false })
    if (old) {
      img.className = 'new'
      const done = () => {
        img?.classList.remove('new')
        setTimeout(
          () => {
            for (const i of stage.querySelectorAll('img')) if (i !== img) i.remove()
          },
          calm() ? 0 : 620
        )
      }
      const mine = img
      ;(mine.decode?.() || Promise.resolve())
        .catch(() => {})
        .then(() => {
          if (img === mine) requestAnimationFrame(done)
        })
    }
    glass.before(img)
    glass.hidden = !p.glass
    if (p.glass) glass.style.transform = `matrix3d(${drape(1024, 772, p.glass).join()})`
    layout()
    mark()
    return true
  }
  // One picture off the wall, by itself. A record keeps its grooves
  function hang(t, address, side = 0) {
    if (!t) {
      wall.hidden = true
      root.classList.remove('close')
      return
    }
    const [w, h] = t.size,
      art = el('img', { alt: t.about, src: address, draggable: false }),
      box = el('div', { className: t.kind === 'record' ? 'disc' : 'framed' }, art)
    box.style.setProperty('--shape', w / h)
    box.style.setProperty('--side', side)
    box.style.setProperty('--big', t.kind === 'favourite' ? 0.72 : 1)
    wall.replaceChildren(box)
    wall.hidden = false
    root.classList.add('close')
    hide()
  }
  return {
    root,
    show,
    layout,
    hang,
    has,
    get name() {
      return name
    },
    near(v) {
      near = v
      root.classList.add('moves')
      layout()
    },
    resize() {
      root.classList.remove('moves')
      if (name) {
        if (list[pick(name)] !== now) show(name)
        else layout()
      }
    }
  }
}
