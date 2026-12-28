// The first twelve projects as one sheet, four across and three down, in the order of the list from the top left; one
// without a logo gets its plain dashed initial, as in the big picture. The model lays each cell (a quarter wide, a third high) on its own small frame: live='logos'.
import { texture, monogram, FONT } from './art.js'
export const LOGO_COLS = 4, LOGO_ROWS = 3
export function logoSheet(canvas, projects, logos) {
  const S = 320, cv = canvas(S * LOGO_COLS, S * LOGO_ROWS), c = cv.getContext('2d'), list = projects.slice(0, LOGO_COLS * LOGO_ROWS)
  c.fillStyle = '#ece2cf'; c.fillRect(0, 0, cv.width, cv.height); c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = '#2a2620'
  list.forEach((p, i) => {
    const x = i % LOGO_COLS * S, y = Math.floor(i / LOGO_COLS) * S, s = 176, a = x + (S - s) / 2, b = y + 48, im = logos[p.id]
    const pad = ['allegra', 'cineblock', 'prodit', 'classdrop'].includes(p.id) ? 17 : 0
    if (!im) monogram(c, p.name, a, b, s)
    else { c.save(); c.beginPath(); c.roundRect(a, b, s, s, 38); c.shadowColor = '#5a452a66'; c.shadowBlur = 14; c.shadowOffsetY = 6; c.fillStyle = p.id === 'prodit' ? '#fdfaf2' : '#10131c'; c.fill()
    c.shadowColor = 'transparent'; c.clip(); c.drawImage(im, a + pad, b + pad, s - 2 * pad, s - 2 * pad); c.restore() }
    c.fillStyle = '#2a2620'; c.textAlign = 'center'; c.textBaseline = 'middle'
    let f = 27; do c.font = `500 ${f--}px ${FONT}`; while (c.measureText(p.name).width > S - 56 && f > 16)
    c.fillText(p.name, x + S / 2, y + 266)
  })
  return texture(cv)
}
