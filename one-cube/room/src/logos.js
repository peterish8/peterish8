// The first twelve projects as one sheet, four across and three down, in the order of the list from the top left. The model
// lays each cell (a quarter wide, a third high) on its own small frame: live='logos'.
import { texture, monogram, mark, FONT } from './art.js'
export const LOGO_COLS = 4,
  LOGO_ROWS = 3

export function logoSheet(canvas, projects, logos) {
  const S = 320,
    s = 176,
    cv = canvas(S * LOGO_COLS, S * LOGO_ROWS),
    c = cv.getContext('2d')
  c.fillStyle = '#ece2cf'
  c.fillRect(0, 0, cv.width, cv.height)
  projects.slice(0, LOGO_COLS * LOGO_ROWS).forEach((p, i) => {
    const x = (i % LOGO_COLS) * S,
      y = Math.floor(i / LOGO_COLS) * S,
      a = x + (S - s) / 2,
      b = y + 44
    if (logos[p.id]) mark(c, logos[p.id], p.id, a, b, s)
    else monogram(c, p.name, a, b, s)
    c.fillStyle = '#2a2620'
    c.textAlign = 'center'
    c.textBaseline = 'middle'
    let f = 35
    do c.font = `600 ${f--}px ${FONT}`
    while (c.measureText(p.name).width > S - 44 && f > 18)
    c.fillText(p.name, x + S / 2, y + 266)
  })
  return texture(cv)
}
