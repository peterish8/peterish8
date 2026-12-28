// Pictures drawn at run time: the framed showcase, the desk clock, the badges on the computer.
import * as THREE from 'three'
export const STATUS = { public: 'Public', site: 'Public site, private code', private: 'Private' }
export const FONT = 'ibm-plex-sans, "IBM Plex Sans", Arial, sans-serif'

export function texture(cv, srgb = true) {
  const t = new THREE.CanvasTexture(cv)
  t.flipY = false
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace
  t.anisotropy = 8
  t.generateMipmaps = true
  t.minFilter = THREE.LinearMipmapLinearFilter
  return t
}
// A project without a logo gets its initial on a plain tile, as large and as finished as the others: a letter, never an invented mark
// The rounded square every mark stands on, with its shadow on the paper
export function tile(c, x, y, s, colour) {
  c.beginPath()
  c.roundRect(x, y, s, s, s * 0.225)
  c.shadowColor = '#5a452a4d'
  c.shadowBlur = s * 0.09
  c.shadowOffsetY = s * 0.04
  c.fillStyle = colour
  c.fill()
  c.shadowColor = 'transparent'
}
export function mark(c, picture, id, x, y, s) {
  const k = s * inset(id)
  c.save()
  tile(c, x, y, s, '#10131c')
  c.clip()
  c.drawImage(picture, x + k, y + k, s - 2 * k, s - 2 * k)
  c.restore()
}
export function monogram(c, name, x, y, s) {
  c.save()
  tile(c, x, y, s, '#2b2a2b')
  c.fillStyle = '#efe5d3'
  c.font = `600 ${s * 0.56}px ${FONT}`
  c.textAlign = 'center'
  c.textBaseline = 'middle'
  c.fillText(name[0], x + s / 2, y + s * 0.53)
  c.restore()
}

// The same projects, names and marks as the showcase dialog, from the same list. The sheet is always full: columns and
// sizes follow from how many there are, and a last row that is not complete is centred
// How far a mark stands in from the edge of its tile: some need air, some bring rounded corners of their own and reach past ours
export const inset = id =>
  ['allegra', 'cineblock', 'classdrop'].includes(id) ? 0.13 : ['interview', 'gavelogy', 'cubemate'].includes(id) ? -0.05 : 0
export function poster(canvas, projects, logos) {
  const W = 1188,
    H = 1548,
    cv = canvas(W, H),
    c = cv.getContext('2d'),
    m = 80,
    INK = '#262322',
    SOFT = '#6a6157'
  const rule = y => {
    c.fillStyle = INK
    c.fillRect(m, y, W - 2 * m, 3)
  }
  c.fillStyle = '#efe6d5'
  c.fillRect(0, 0, W, H)
  c.fillStyle = INK
  c.textBaseline = 'alphabetic'
  c.font = `600 112px ${FONT}`
  c.letterSpacing = '-4px'
  c.fillText('Selected work', m - 6, 166)
  c.letterSpacing = '0px'
  // One face of a cube, halfway through being solved
  const q = 38,
    g = 7,
    X = W - m - 3 * q - 2 * g,
    face = ['#d2561e', INK, '#d2561e', INK, '#d2561e', '#2f5d7c', '#cfc3ae', '#d2561e', INK]
  face.forEach((f, i) => {
    c.fillStyle = f
    c.beginPath()
    c.roundRect(X + (i % 3) * (q + g), 60 + Math.floor(i / 3) * (q + g), q, q, 8)
    c.fill()
  })
  rule(222)

  // The names are as large as the sheet allows, on two lines where one is too short, so they can be read from the desk
  const n = projects.length,
    cols = n > 12 ? 4 : n > 4 ? 3 : 2,
    rows = Math.ceil(n / cols),
    top = 262,
    foot = H - 96,
    gx = (W - 2 * m + 40) / cols,
    gy = (foot - top) / rows
  const s = Math.min(gx * 0.56, gy - 138),
    room = gx - 22,
    line = 50
  const fits = (words, z) => {
    c.font = `600 ${z}px ${FONT}`
    return words.every(t => c.measureText(t).width <= room)
  }
  projects.forEach((p, i) => {
    const row = Math.floor(i / cols),
      mid = m - 20 + ((i % cols) + 0.5 + (cols - Math.min(cols, n - row * cols)) / 2) * gx,
      x = mid - s / 2,
      y = top + row * gy,
      im = logos[p.id]
    if (im) mark(c, im, p.id, x, y, s)
    else monogram(c, p.name, x, y, s)
    const words = fits([p.name], 50) ? [p.name] : p.name.split(' ')
    let z = 50
    while (!fits(words, z) && z > 24) z--
    c.fillStyle = INK
    c.textAlign = 'center'
    words.forEach((t, k) => c.fillText(t, mid, y + s + 54 + k * line))
    c.textAlign = 'left'
  })
  rule(H - 84)
  c.fillStyle = SOFT
  c.font = `400 34px ${FONT}`
  c.fillText('Prathick Dhanes R', m, H - 36)
  c.textAlign = 'right'
  c.fillText('prathick.pro', W - m, H - 36)
  c.textAlign = 'left'
  return texture(cv)
}
export function catBadge(canvas) {
  // An original little cat, sitting
  const cv = canvas(256, 208),
    c = cv.getContext('2d')
  c.clearRect(0, 0, 256, 208)
  c.fillStyle = '#23211f'
  c.beginPath()
  c.moveTo(88, 34)
  c.lineTo(100, 66)
  c.quadraticCurveTo(122, 58, 144, 66)
  c.lineTo(156, 34)
  c.lineTo(166, 84)
  c.quadraticCurveTo(168, 112, 148, 122)
  c.quadraticCurveTo(176, 146, 172, 192)
  c.lineTo(72, 192)
  c.quadraticCurveTo(68, 146, 96, 122)
  c.quadraticCurveTo(76, 112, 78, 84)
  c.closePath()
  c.fill()
  c.lineWidth = 15
  c.lineCap = 'round'
  c.strokeStyle = '#23211f'
  c.beginPath()
  c.moveTo(166, 184)
  c.bezierCurveTo(222, 188, 214, 132, 188, 142)
  c.stroke()
  c.fillStyle = '#e8a13c'
  for (const x of [106, 138]) {
    c.beginPath()
    c.ellipse(x, 88, 7.5, 9, 0, 0, 7)
    c.fill()
  }
  c.fillStyle = '#23211f'
  for (const x of [106, 138]) {
    c.beginPath()
    c.ellipse(x, 88, 2.4, 7.5, 0, 0, 7)
    c.fill()
  }
  c.fillStyle = '#d98a76'
  c.beginPath()
  c.moveTo(118, 101)
  c.lineTo(126, 101)
  c.lineTo(122, 106)
  c.fill()
  return texture(cv)
}
export function brandPlate(canvas) {
  const cv = canvas(320, 112),
    c = cv.getContext('2d')
  c.clearRect(0, 0, 320, 112)
  c.fillStyle = '#4a443b'
  c.font = `600 58px ${FONT}`
  c.textBaseline = 'middle'
  c.letterSpacing = '-2px'
  c.fillText('One Cube', 14, 60)
  return texture(cv)
}
const SEG = { 0: 'abcdef', 1: 'bc', 2: 'abged', 3: 'abgcd', 4: 'fgbc', 5: 'afgcd', 6: 'afgedc', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg' }
// One seven-segment figure
export function digits(c, d, x, y, w, h, on = '#7ff5e6', off = '#0c1c1d', k = 12) {
  const seg = {
    a: [x + k, y, w - 2 * k, k],
    g: [x + k, y + h / 2 - k / 2, w - 2 * k, k],
    d: [x + k, y + h - k, w - 2 * k, k],
    f: [x, y + k, k, h / 2 - k * 1.4],
    b: [x + w - k, y + k, k, h / 2 - k * 1.4],
    e: [x, y + h / 2 + k * 0.4, k, h / 2 - k * 1.4],
    c: [x + w - k, y + h / 2 + k * 0.4, k, h / 2 - k * 1.4]
  }
  for (const s in seg) {
    c.fillStyle = SEG[d].includes(s) ? on : off
    c.beginPath()
    c.roundRect(...seg[s], 5)
    c.fill()
  }
}
export function clock(canvas) {
  const cv = canvas(416, 148),
    c = cv.getContext('2d'),
    t = texture(cv)
  let was = ''
  t.tick = (now, h12) => {
    const h = h12 ? now.getHours() % 12 || 12 : now.getHours(),
      s = String(h).padStart(2, '0') + String(now.getMinutes()).padStart(2, '0')
    if (s + h12 === was) return false
    was = s + h12
    c.fillStyle = '#050a0b'
    c.fillRect(0, 0, 416, 148)
    ;[...s].forEach((d, i) => {
      if (!h12 || i || d !== '0') digits(c, +d, 44 + i * 78 + (i > 1 ? 26 : 0), 30, 58, 90)
    })
    c.fillStyle = '#7ff5e6'
    c.fillRect(203, 56, 11, 11)
    c.fillRect(203, 86, 11, 11)
    t.needsUpdate = true
    return true
  }
  return t
}
