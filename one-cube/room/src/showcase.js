// The dialog behind the framed picture. Same list as the picture itself.
import { STATUS } from './art.js'
const el = (t, props = {}, ...kids) => { const e = Object.assign(document.createElement(t), props); e.append(...kids); return e }
export function showcase(projects, url) {
  const mark = p => p.logo === false ? el('span', { className: 'logo none', textContent: p.name[0], title: 'Temporary placeholder: this project has no logo yet' }) : el('img', { className: 'logo', alt: `${p.name} logo`, width: 46, height: 46, src: url(`p/${p.id}-logo.webp`) })
  const card = p => {
    const body = el('div', { className: 'body' }, mark(p), el('strong', { textContent: p.name }), el('span', { className: 'kind', textContent: p.kind }), el('p', { textContent: p.text }))
    if (p.logo === false) body.children[3].append(el('span', { className: 'temp', textContent: 'No logo yet. The dashed letter is a temporary placeholder.' }))
    const foot = el('div', { className: 'foot' }, el('span', { className: 'status ' + p.status, textContent: STATUS[p.status] }))
    if (p.link && p.status !== 'private') foot.append(el('a', { href: p.link, target: '_blank', rel: 'noopener', textContent: p.linkText }))
    body.append(foot)
    const c = el('article', { className: 'card' }); c.setAttribute('aria-label', p.name)
    if (p.image !== false) c.append(el('img', { className: 'shot', loading: 'lazy', alt: `${p.name}: ${p.screen}`, src: url(`p/${p.id}.webp`) }))
    c.append(body); return c
  }
  document.getElementById('cards').append(...projects.filter(p => p.status !== 'private').map(card))
  document.getElementById('closed').append(...projects.filter(p => p.status === 'private').map(card))
}
