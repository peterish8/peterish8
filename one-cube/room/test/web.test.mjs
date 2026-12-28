import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { allowed, tidy, makeWeb, HOME, W, H, menu, inMenu } from '../src/web.js'

// Stands in for a canvas: takes every drawing call and remembers the words
function paper() { const said = []; let size = 10; const grad = { addColorStop() { } }
  const c = new Proxy({ said }, { get: (o, k) => k === 'said' ? said : k === 'measureText' ? t => ({ width: t.length * size * .55 }) : /Gradient$/.test(String(k)) ? () => grad : k === 'fillText' ? t => said.push(t) : k in o ? o[k] : () => { }, set: (o, k, v) => { o[k] = v; if (k === 'font') size = +/([\d.]+)px/.exec(v)[1]; return true } }); return c }
const make = (o = {}) => { const b = makeWeb({ canvas: (w, h) => ({ width: w, height: h, getContext: paper }), seed: 3 }), heard = []; b.listen(e => heard.push(e)); b.pics = Array(5).fill({}); Object.assign(b, o); return Object.assign(b, { heard, words() { const c = paper(); b.paint(c); return c.said.join('|') } }) }

const YES = ['prathick.pro', 'www.prathick.pro', 'http://prathick.pro', 'https://prathick.pro', 'https://www.prathick.pro/', 'prathick.pro/', 'prathick.pro/work', 'https://www.prathick.pro/journey/csuf?x=1#top', 'PRATHICK.PRO', 'HTTPS://WWW.Prathick.Pro/', '  prathick.pro  ', 'prathick.pro ', 'prathick. pro', '\tprathick.pro\n', '\u00a0prathick.pro']
const NO = [
  '', ' ', 'google.com', 'prathick', 'prathick.com', 'prathickpro', 'prathick.pro.evil.com', 'evil.com/prathick.pro', 'evil.com?prathick.pro', 'evil.com#prathick.pro', 'prathick.pro@evil.com', 'https://prathick.pro@evil.com', 'https://prathick.pro:pw@evil.com/', 'user@prathick.pro',
  'prathick.pro:8080', 'prathick.pro:@evil.com', 'prathick.pro\\@evil.com', 'https:\\\\prathick.pro', 'https:/prathick.pro', 'https:prathick.pro', '//prathick.pro', 'http://https://prathick.pro', 'ftp://prathick.pro', 'file://prathick.pro', 'view-source:https://prathick.pro',
  'javascript:alert(1)//prathick.pro', 'javascript:prathick.pro', 'data:text/html,prathick.pro', 'data:text/html,<script>alert(1)</script>', 'blob:https://prathick.pro/x', 'about:blank',
  'prathick.pr0', 'prathlck.pro', 'prathick-pro', 'xprathick.pro', 'my-prathick.pro', 'evil.prathick.pro', 'www.www.prathick.pro', 'ww.prathick.pro', 'prathick.pro.', 'prathick..pro', 'prathick.profile', 'prathick.pro-evil.com', 'prathick.pro%2eevil.com', 'prathick%2epro',
  'pr\u0430thick.pro', 'prathi\u0441k.pro', 'prath\u0131ck.pro', 'prathic\u212a.pro', 'http\u017f://prathick.pro', 'prathick\u3002pro', 'prathick\uff0epro', 'prathick\u2024pro', '\uff50rathick.pro', 'prathick.pro\u2044evil.com', 'prathick\u200b.pro', '\u202eorp.kcihtarp', 'prathick.p\u00adro', 'prathick.\u03c1ro', 'xn--prthick-9nf.pro',
  'evil.com prathick.pro', 'prathick.pro evil.com', 'prathick.pro\n.evil.com', '<b>prathick.pro</b>', '"prathick.pro"', 'prathick.pro/\u0000', 'prathick.pro/' + 'a'.repeat(400)
]
test('the one site opens however it is reasonably typed', () => { for (const t of YES) { assert.equal(allowed(t), true, JSON.stringify(t)); const b = make(); assert.equal(b.go(t), 'open'); assert.equal(b.page, 'site') } })
test('everything else is blocked, look-alikes most of all', () => { for (const t of NO) { assert.equal(allowed(t), false, JSON.stringify(t)); const b = make(); assert.notEqual(b.go(t), 'open'); assert.notEqual(b.page, 'site') } })
test('the browser agrees with the check about where each accepted address leads', () => {
  for (const t of YES) { const bare = t.replace(/\s/g, ''), u = new URL(/^https?:/i.test(bare) ? bare : 'https://' + bare); assert.match(u.hostname, /^(www\.)?prathick\.pro$/); assert.equal(u.username + u.password + u.port, '') }
})
test('thousands of near misses: whatever is accepted really is the site', () => {
  let s = 7, kept = 0; const r = n => (s = s * 48271 % 2147483647) % n, bits = ['prathick', '.pro', '.', 'pro', 'www.', 'https://', 'http://', '/', '@', ':', '\\', '?', '#', 'evil.com', ' ', '%2e', 'prathick.pro', '-', '\u0430', 'X', '//', ';', '443']
  for (let i = 0; i < 60000; i++) { let t = ''; for (let k = 1 + r(5); k; k--) t += bits[r(bits.length)]; if (!allowed(t)) continue; kept++; const bare = t.replace(/ /g, ''); assert.match(new URL(/^https?:\/\//i.test(bare) ? bare : 'https://' + bare).hostname, /^(www\.)?prathick\.pro$/, t) }
  assert.ok(kept > 100, String(kept))
})
test('typed text is drawn as one short, visible line', () => {
  assert.equal(tidy('  a\n\tb  '), 'a b'); assert.equal(tidy('x'.repeat(1e5), 10), 'xxxxxxxxx…'); assert.equal(tidy('a\u202eb\u200bc\u0007d\u2066'), 'abcd'); assert.equal([...tidy('😀'.repeat(50), 10)].length, 10); assert.equal(tidy('z\u0335\u0336\u0337algo'), 'zalgo')
  const b = make(); assert.equal(b.go('evil.com/' + 'y'.repeat(5000)), 'blocked'); assert.ok(b.bad.length <= 34); assert.match(b.words(), /Only prathick\.pro opens/); assert.match(b.words(), /stays shut/); assert.equal(b.go(' \u200b '), 'empty')
})
test('nothing that is typed can reach the network, the page or the console', () => {
  for (const f of ['web.js', 'pane.js', 'hop.js']) { const s = readFileSync(new URL('../src/' + f, import.meta.url), 'utf8').replace(/^\s*\/\/.*$/gm, ''); assert.doesNotMatch(s, /fetch\(|XMLHttp|sendBeacon|WebSocket|EventSource|import\(|window\.open|location|innerHTML|outerHTML|insertAdjacent|document\.write|eval\(|console\.|localStorage|sessionStorage|indexedDB|cookie|\.href|\.src\b|iframe/, f) }
  const page = readFileSync(new URL('../src/index.html', import.meta.url), 'utf8'); assert.match(page, /<a id="real"[^>]*href="https:\/\/www\.prathick\.pro\/" target="_blank" rel="noopener">/); assert.equal(HOME, 'https://www.prathick.pro/'); assert.doesNotMatch(page, /<iframe/); assert.match(page, /shows a picture of the site/)
})
test('a new tab offers one shortcut and nothing else', () => {
  const b = make(), seen = new Set(); for (let x = 2; x < W; x += 4) for (let y = 2; y < H; y += 4) seen.add(b.hit(x, y)); assert.deepEqual([...seen].filter(Boolean).sort(), ['address', 'cube', 'home', 'tile', 'web'].filter(k => seen.has(k)).sort()); assert.ok(seen.has('tile') && seen.has('address')); assert.equal(b.words().match(/prathick\.pro/g).length, 1)
})
test('the site loads, scrolls smoothly to each part and stops at the ends', () => {
  const b = make(); b.visit(); assert.equal(b.load, 0); for (let i = 0; i < 60; i++) b.update(.05); assert.equal(b.load, 1); assert.deepEqual(b.heard, ['open', 'loaded'])
  b.show(3); b.update(.016); assert.ok(b.at > 0 && b.at < b.goal); let last = b.at; for (let i = 0; i < 300; i++) { b.update(.016); assert.ok(b.at >= last); last = b.at } assert.equal(b.at, b.goal); assert.equal(b.section, 3); b.words()
  b.by(1e6); assert.equal(b.section, 4); const end = b.goal; b.by(10); assert.equal(b.goal, end); b.by(-1e7); assert.equal(b.goal, 0); assert.equal(b.update(.001) || true, true)
})
test('while the pictures are not there it waits, and says so when they fail', () => {
  const b = make({ pics: [] }); b.visit(); for (let i = 0; i < 40; i++) b.update(.05); assert.equal(b.load, 0); assert.match(b.words(), /Opening prathick\.pro/); b.failed = true; for (let i = 0; i < 40; i++) b.update(.05); assert.match(b.words(), /real site still opens/)
})
test('the game: start, crash, wait a moment, again, leave; the best score lasts only this visit', () => {
  const b = make(); b.go('nope.example'); assert.equal(b.mode, 'ready'); b.hop(true); assert.equal(b.mode, 'run'); b.hop(false); for (let i = 0; i < 2000 && b.mode === 'run'; i++) b.update(1 / 60)
  assert.equal(b.mode, 'over'); assert.ok(b.heard.includes('over')); const best = b.game.best; assert.ok(best > 0); assert.match(b.words(), new RegExp('Score ' + b.game.score)); b.hop(true); assert.equal(b.mode, 'over'); b.hop(false)
  for (let i = 0; i < 30; i++) b.update(1 / 60); b.hop(true); assert.equal(b.mode, 'run'); assert.equal(b.game.best, best); assert.ok(b.game.score < 5); b.pause(); assert.equal(b.mode, 'pause'); const d = b.game.dist; b.update(1); assert.equal(b.game.dist, d); b.hop(true); assert.equal(b.mode, 'run'); b.update(.05); assert.ok(b.game.dist > d)
  assert.equal(b.leave(), true); assert.equal(b.mode, 'ready'); assert.equal(b.leave(), false); assert.equal(make().game.best, 0)
})
test('with motion off nothing moves by itself, but the game still runs', () => {
  const b = make({ calm: true }); b.go('nope.example'); b.words(); assert.equal(b.update(.1), false); b.hop(true); assert.equal(b.update(.05), true); const d = b.game.dist; b.update(.05); assert.ok(b.game.dist > d); b.visit(); b.update(.01); assert.equal(b.load, 1); assert.equal(b.heard.at(-1), 'loaded'); b.show(2); assert.equal(b.at, b.goal)
})
test('the program buttons sit where they are drawn, in both programs', () => {
  for (const p of ['cube', 'web']) { menu(paper(), p, '0 turns'); const row = []; for (let x = 0; x < W; x++) { const k = inMenu(x, 28); if (k && row.at(-1) !== k) row.push(k) } assert.deepEqual(row, ['cube', 'web']); assert.equal(inMenu(200, 200), null) }
})
test('the pictures of the site stay small', () => { const d = new URL('../projects/', import.meta.url), f = readdirSync(d).filter(n => n.startsWith('site-')); assert.equal(f.length, 5); assert.ok(f.reduce((a, n) => a + statSync(new URL(n, d)).size, 0) < 450e3) })
