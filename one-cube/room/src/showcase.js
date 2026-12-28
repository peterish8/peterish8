// The projects dialog: a list of names at the left, one project at a time at the right. On narrow windows the projects simply follow one another.
import { STATUS } from './art.js'
const el = (t, props = {}, ...kids) => { const e = Object.assign(document.createElement(t), props); e.append(...kids); return e }
const out = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5h11v11M19 5 6 18"/></svg>'
export function showcase(projects, url) {
  const names = document.getElementById('names'), box = document.getElementById('cards'), rows = {}, cards = {}
  const mark = p => p.logo === false || !url(`p/${p.id}-logo.webp`) ? el('span', { className: 'logo none', textContent: p.name[0], title: 'Temporary placeholder: this project has no logo yet' }) : el('img', { className: 'logo', alt: `${p.name} logo`, width: 56, height: 56, src: url(`p/${p.id}-logo.webp`) })
  for (const p of [...projects].sort((a, b) => (a.status === 'private') - (b.status === 'private'))) {
    const body = el('div', { className: 'body' }, mark(p), el('div', {}, el('h3', { textContent: p.name }), el('span', { className: 'kind', textContent: p.kind })))
    if (p.link && p.status !== 'private') { const a = el('a', { className: 'button go', href: p.link, target: '_blank', rel: 'noopener', innerHTML: out }); a.prepend(p.linkText); body.append(a) }
    body.append(el('p', { textContent: p.text })); if (p.logo === false) body.append(el('p', { className: 'temp', textContent: 'No logo yet. The dashed letter is a temporary placeholder.' }))
    body.append(el('span', { className: 'status', textContent: STATUS[p.status] }))
    const c = cards[p.id] = el('article', { className: 'card' }); c.id = 'card-' + p.id; c.setAttribute('aria-label', p.name)
    if (p.image !== false && url('p/' + p.id + '.webp')) c.append(el('img', { className: 'shot', loading: 'lazy', alt: `${p.name}: ${p.screen}`, src: url(`p/${p.id}.webp`) }))
    c.append(body); box.append(c)
    const b = rows[p.id] = el('button', { textContent: p.name, onclick: () => show(p.id) }); b.setAttribute('aria-controls', c.id); names.append(b)
  }
  const ids = Object.keys(rows)
  function show(id, focus) {
    for (const k of ids) { cards[k].classList.toggle('on', k === id); k === id ? rows[k].setAttribute('aria-current', 'true') : rows[k].removeAttribute('aria-current') }
    box.scrollTop = 0; if (focus) rows[id].focus()
  }
  names.onkeydown = e => { const d = { ArrowDown: 1, ArrowUp: -1 }[e.code]; if (!d) return; e.preventDefault(); const i = ids.findIndex(k => rows[k] === e.target); show(ids[(i + d + ids.length) % ids.length], true) }
  if (ids.length) show(ids[0])
  // `card` brings one project up: selected in the list, or scrolled to where they follow one another
  return { card(id) { if (!cards[id]) return false; show(id); cards[id].scrollIntoView?.({ block: 'start' }); return true } }
}
