// Pictures drawn at run time: the framed showcase, the desk clock, the badges on the computer.
import * as THREE from 'three'
export const STATUS = { public: 'Public', site: 'Public site, private code', private: 'Private' }
export const FONT = 'ibm-plex-sans, "IBM Plex Sans", Arial, sans-serif'

export function texture(cv, srgb = true) {
  const t = new THREE.CanvasTexture(cv); t.flipY = false; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace
  t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter
  return t
}
// A missing logo is shown as a plain dashed initial, never as an invented mark
export function monogram(c, name, x, y, s) {
  c.save(); c.setLineDash([s * .07, s * .055]); c.lineWidth = s * .022; c.strokeStyle = '#6d6455'
  c.beginPath(); c.roundRect(x + s * .04, y + s * .04, s * .92, s * .92, s * .2); c.stroke()
  c.fillStyle = '#6d6455'; c.font = `500 ${s * .42}px ${FONT}`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(name[0], x + s / 2, y + s * .53); c.restore()
}

// The same projects, names and marks as the showcase dialog, from the same list
export function poster(canvas, projects, logos) {
  const W = 1188, H = 1548, cv = canvas(W, H), c = cv.getContext('2d')
  c.fillStyle = '#f1e8d6'; c.fillRect(0, 0, W, H)
  const m = 92
  c.fillStyle = '#2a2620'; c.textBaseline = 'alphabetic'; c.font = `500 104px ${FONT}`; c.letterSpacing = '-4px'; c.fillText('Selected work', m - 5, 186); c.letterSpacing = '0px'
  c.font = `400 34px ${FONT}`; c.fillStyle = '#6d6455'; c.fillText('Prathick Dhanes R', m, 240)
  c.fillStyle = '#d4582a'; c.fillRect(m, 280, 86, 7); c.fillStyle = '#1f7f82'; c.fillRect(m + 98, 280, 86, 7); c.fillStyle = '#e2a53a'; c.fillRect(m + 196, 280, 86, 7)
  const cols = 4, gx = (W - 2 * m) / cols, s = 178, top = 350, gy = 278
  projects.forEach((p, i) => {
    // Last row centred
    const row = Math.floor(i / cols), n = Math.min(cols, projects.length - row * cols), x = m + (i % cols) * gx + (gx - s) / 2 + (cols - n) * gx / 2, y = top + row * gy
    c.save(); c.beginPath(); c.roundRect(x, y, s, s, 40); c.fillStyle = '#e6dac3'
    const im = logos[p.id]
    if (im) { c.shadowColor = '#5a452a55'; c.shadowBlur = 16; c.shadowOffsetY = 7; c.fillStyle = p.id === 'prodit' ? '#fdfaf2' : '#10131c'; c.fill(); c.shadowColor = 'transparent'; c.clip()
      const k = ['allegra', 'cineblock', 'prodit', 'classdrop'].includes(p.id) ? 26 : 0; c.drawImage(im, x + k, y + k, s - 2 * k, s - 2 * k); c.restore() }
    else { c.restore(); monogram(c, p.name, x, y, s) }
    c.fillStyle = '#2a2620'; c.textAlign = 'center'; c.font = `500 31px ${FONT}`; const wide = c.measureText(p.name).width > gx - 14, lines = wide ? p.name.split(' ') : [p.name]; if (wide) c.font = `500 28px ${FONT}`; lines.forEach((t, k) => c.fillText(t, x + s / 2, y + s + 42 + k * 30)); c.textAlign = 'left'
  })
  return texture(cv)
}
export function catBadge(canvas) {
  // An original little cat, sitting
  const cv = canvas(256, 208), c = cv.getContext('2d'); c.clearRect(0, 0, 256, 208)
  c.fillStyle = '#23211f'; c.beginPath()
  c.moveTo(88, 34); c.lineTo(100, 66); c.quadraticCurveTo(122, 58, 144, 66); c.lineTo(156, 34); c.lineTo(166, 84); c.quadraticCurveTo(168, 112, 148, 122)
  c.quadraticCurveTo(176, 146, 172, 192); c.lineTo(72, 192); c.quadraticCurveTo(68, 146, 96, 122); c.quadraticCurveTo(76, 112, 78, 84); c.closePath(); c.fill()
  c.lineWidth = 15; c.lineCap = 'round'; c.strokeStyle = '#23211f'; c.beginPath(); c.moveTo(166, 184); c.bezierCurveTo(222, 188, 214, 132, 188, 142); c.stroke()
  c.fillStyle = '#e8a13c'; for (const x of [106, 138]) { c.beginPath(); c.ellipse(x, 88, 7.5, 9, 0, 0, 7); c.fill() }
  c.fillStyle = '#23211f'; for (const x of [106, 138]) { c.beginPath(); c.ellipse(x, 88, 2.4, 7.5, 0, 0, 7); c.fill() }
  c.fillStyle = '#d98a76'; c.beginPath(); c.moveTo(118, 101); c.lineTo(126, 101); c.lineTo(122, 106); c.fill()
  return texture(cv)
}
export function brandPlate(canvas) {
  const cv = canvas(320, 112), c = cv.getContext('2d'); c.clearRect(0, 0, 320, 112)
  c.fillStyle = '#4a443b'; c.font = `600 58px ${FONT}`; c.textBaseline = 'middle'; c.letterSpacing = '-2px'; c.fillText('One Cube', 14, 60)
  return texture(cv)
}
const SEG = { 0: 'abcdef', 1: 'bc', 2: 'abged', 3: 'abgcd', 4: 'fgbc', 5: 'afgcd', 6: 'afgedc', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg' }
// One seven-segment figure
export function digits(c, d, x, y, w, h, on = '#7ff5e6', off = '#0c1c1d', k = 12) {
  const seg = { a: [x + k, y, w - 2 * k, k], g: [x + k, y + h / 2 - k / 2, w - 2 * k, k], d: [x + k, y + h - k, w - 2 * k, k], f: [x, y + k, k, h / 2 - k * 1.4], b: [x + w - k, y + k, k, h / 2 - k * 1.4], e: [x, y + h / 2 + k * .4, k, h / 2 - k * 1.4], c: [x + w - k, y + h / 2 + k * .4, k, h / 2 - k * 1.4] }
  for (const s in seg) { c.fillStyle = SEG[d].includes(s) ? on : off; c.beginPath(); c.roundRect(...seg[s], 5); c.fill() }
}
export function clock(canvas) {
  const cv = canvas(416, 148), c = cv.getContext('2d'), t = texture(cv); let was = ''
  t.tick = (now, h12) => {
    const h = h12 ? now.getHours() % 12 || 12 : now.getHours(), s = String(h).padStart(2, '0') + String(now.getMinutes()).padStart(2, '0'); if (s + h12 === was) return false; was = s + h12
    c.fillStyle = '#050a0b'; c.fillRect(0, 0, 416, 148);[...s].forEach((d, i) => { if (!h12 || i || d !== '0') digits(c, +d, 44 + i * 78 + (i > 1 ? 26 : 0), 30, 58, 90) })
    c.fillStyle = '#7ff5e6'; c.fillRect(203, 56, 11, 11); c.fillRect(203, 86, 11, 11); t.needsUpdate = true; return true
  }
  return t
}
