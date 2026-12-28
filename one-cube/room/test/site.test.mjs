// The two builds: nothing held back leaks into either, and the web version is small, strict and complete.
import test from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { pack } from '../pack.mjs'
import { open, ready } from './page.mjs'
const at = p => new URL(p, import.meta.url), dist = at('../../dist/'), built = existsSync(new URL('index.html', dist)), text = p => readFileSync(new URL(p, dist), 'utf8'), files = built ? readdirSync(new URL('a/', dist)) : [], file = n => 'a/' + files.find(f => f.startsWith(n + '.'))
const ALL = JSON.parse(readFileSync(at('../projects/projects.json'))), HELD = ALL.filter(p => p.hold)

test('projects on hold are in no build: not in the script, the page or the packed pictures', { skip: !built }, () => {
  assert.ok(HELD.length); const one = readFileSync(at('../../preview.html'), 'utf8'), i = one.indexOf('<script id="pack"'), rest = one.slice(0, i) + one.slice(one.indexOf('</script>', i)), app = text(file('app')), page = text('index.html'), names = Object.keys(pack({ skip: HELD.map(p => p.id) }).files)
  for (const p of HELD) { const word = new RegExp(p.name + '|\\b' + p.id + '\\b', 'i'); for (const [n, s] of [['script', app], ['page', page], ['single file', rest]]) assert.ok(!word.test(s), p.name + ' in the ' + n); assert.ok(!names.some(f => f.includes(p.id))) }
  assert.ok(!app.includes('hold:!0') && !app.includes('"hold"'))
  // The packed files' own list, as it is served
  const b = readFileSync(new URL(file('room'), dist)), head = JSON.parse(b.subarray(4, 4 + b.readUInt32LE(0)).toString()); for (const p of HELD) assert.ok(!Object.keys(head.files).some(f => f.includes(p.id))); for (const p of ALL.filter(p => !p.hold && p.logo !== false)) assert.ok(head.files[`p/${p.id}-logo.webp`], p.id)
})
test('the web page is small and says what it is', { skip: !built }, () => {
  const h = text('index.html'); assert.ok(h.length < 60000, h.length + ' bytes'); for (const k of ['og:title', 'og:description', 'og:image', 'og:url', 'twitter:card', 'theme-color', 'name="description"', 'rel="canonical"', 'rel="icon"']) assert.ok(h.includes(k), k)
  assert.doesNotMatch(h, /<!--(HEAD|PACK)-->|\/\*[A-Z]+\*\//); for (const m of h.matchAll(/(?:href|src)="\/(a\/[^"]+)"/g)) assert.ok(existsSync(new URL(m[1], dist)), m[1])
  for (const f of files) { const [, hash] = f.split('.'); assert.equal(createHash('sha256').update(readFileSync(new URL('a/' + f, dist))).digest('hex').slice(0, 10), hash) } assert.equal(+h.match(/data-size="(\d+)"/)[1], statSync(new URL(file('room'), dist)).size)
})
test('the policy lets the page do what it needs and nothing else', { skip: !built }, () => {
  const rules = JSON.parse(text('vercel.json')).headers, csp = rules[0].headers.find(x => x.key === 'Content-Security-Policy').value, h = text('index.html'), style = h.match(/<style>([\s\S]*?)<\/style>/)[1]
  assert.ok(csp.includes(createHash('sha256').update(style).digest('base64')), 'the style on the page is the one allowed'); assert.doesNotMatch(csp, /unsafe|\*|http:/); assert.doesNotMatch(h, /<script(?![^>]*src=)|\son\w+=|\sstyle=/, 'nothing inline that the policy would stop')
  const app = text(file('app')); assert.doesNotMatch(app, /innerHTML=[^;]{0,200}style=/); assert.equal(rules[1].source, '/a/(.*)'); assert.match(rules[1].headers[0].value, /immutable/)
})
test('the web version loads its room as a file, shows how far it is, and survives a dropped connection once', { skip: !built || !ready, timeout: 200000 }, async () => {
  const bytes = readFileSync(new URL(file('room'), dist)); let tries = 0; const steps = []
  const fetch = async u => { tries++; assert.match(u, /^\/a\/room\./); const n = 7, cut = tries === 1; let i = 0; return { ok: true, body: { getReader: () => ({ read: async () => { if (cut && i === 2) throw new Error('dropped'); if (i === n) return { done: true }; const a = Math.floor(bytes.length * i / n), b = Math.floor(bytes.length * ++i / n); steps.push(p.d && p.$('load').getAttribute('aria-valuenow')); return { done: false, value: new Uint8Array(bytes.subarray(a, b)) } } }) } } }
  let p = {}; p = await open({ file: new URL('index.html', dist), code: text(file('app')), fetch, seen: q => { p = q } }); assert.ok(p.one, p.errors.map(String).join('\n')); assert.equal(tries, 2); assert.ok(new Set(steps.filter(x => x !== undefined)).size >= 3, steps.join()); await p.step(1); assert.deepEqual(p.errors.map(String), [])
  let q = await open({ file: new URL('index.html', dist), code: text(file('app')), fetch: async () => ({ ok: false, status: 503 }) }); assert.ok(q.d.body.classList.contains('still')); assert.equal(q.$('trouble').hidden, false); assert.equal(q.d.querySelectorAll('.card').length, ALL.length - HELD.length); q.$('cw').click(); await q.step(1); assert.equal(q.$('review').hidden, false)
})
test('the web version without 3D never asks for the room, and has all four places, the wall and the computer', { skip: !built || !ready || !files.some(f => f.startsWith('still-desk.')), timeout: 100000 }, async () => {
  const asked = [], fetch = async u => { asked.push(u); return { ok: true, json: async () => JSON.parse(text(u.slice(1))) } }, p = await open({ gl: false, file: new URL('index.html', dist), code: text(file('app')), fetch }), { $, d, w, key } = p, on = id => existsSync(new URL(id.slice(1), dist)), names = () => [...d.querySelectorAll('.marks g')].map(g => g.dataset.name), last = () => [...d.querySelectorAll('.stage img')].at(-1).getAttribute('src')
  assert.equal(asked.length, 1); assert.match(asked[0], /^\/a\/stills\./); assert.ok(d.body.classList.contains('still')); assert.equal([...d.querySelectorAll('#spots div button')].filter(b => !b.hidden).length, 4); const J = JSON.parse(text(asked[0].slice(1))); for (const u of [...Object.values(J.art), ...Object.values(J.files), ...Object.values(J.views).map(v => v.src).filter(Boolean)]) assert.ok(on(u), u); for (const x of HELD) assert.ok(!JSON.stringify(J).includes(x.id)); for (const v of Object.keys(J.views)) assert.ok(statSync(at('../assets/' + (v === 'bed' ? 'poster' : 'still/' + v) + '.webp')).size < 200e3, v)
  const seen = [last()]; for (const n of ['desk', 'shelves', 'gallery']) { d.querySelector('[data-step="1"]').click(); assert.match(last(), new RegExp('/a/.*' + n)); seen.push(last()); if (n === 'shelves') assert.ok(names().filter(x => x.startsWith('project:')).length > 8) } assert.equal(new Set(seen).size, 4); assert.equal(names().length, 25)
  const g = d.querySelector('.marks g'); g.dispatchEvent(new w.MouseEvent('click', { bubbles: true })); await new Promise(r => w.setTimeout(r, 20)); assert.ok(on(d.querySelector('#hang img').getAttribute('src'))); const t = new Set(); for (let i = 0; i < 25; i++) { t.add($('plate').querySelector('strong').textContent); key('ArrowRight'); await null } assert.equal(t.size, 25); key('Escape'); assert.equal(d.body.dataset.view, 'room')
  const touch = (type, x) => $('album').dispatchEvent(new w.PointerEvent(type, { clientX: x, clientY: 90, pointerId: 4, pointerType: 'touch', bubbles: true })); touch('pointerdown', 250); touch('pointerup', 120); assert.match(last(), /still|poster/, 'a swipe goes on to the first place again'); assert.equal(asked.length, 1)
  assert.deepEqual(p.errors.map(String).filter(e => !/creating WebGL/.test(e)), [])
})
