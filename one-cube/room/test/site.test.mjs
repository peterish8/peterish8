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
  let q = await open({ file: new URL('index.html', dist), code: text(file('app')), fetch: async () => ({ ok: false, status: 503 }) }); assert.ok(q.d.body.classList.contains('flat')); assert.equal(q.$('trouble').hidden, false); assert.equal(q.d.querySelectorAll('.card').length, ALL.length - HELD.length); q.$('cw').click(); assert.equal(q.$('review').hidden, false)
})
