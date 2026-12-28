// Nothing may be remembered: a reload has to bring the room back exactly as it was
import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { build } from 'esbuild'
const root = new URL('../', import.meta.url), BAD = /localStorage|sessionStorage|indexedDB|document\s*\.\s*cookie|cookieStore|caches\s*\.\s*open|history\s*\.\s*(push|replace)State|location\s*\.\s*(hash|search|href)\s*=[^=]|navigator\s*\.\s*storage|showSaveFilePicker|serviceWorker|window\s*\.\s*name\s*=/
const SENDS = /sendBeacon|XMLHttpRequest|new\s+WebSocket|new\s+EventSource|new\s+RTCPeerConnection/
test('no source file stores anything or puts state in the address', () => { for (const f of readdirSync(new URL('src/', root))) assert.doesNotMatch(readFileSync(new URL('src/' + f, root), 'utf8'), BAD, f) })
test('nor does the finished script, libraries included', async () => {
  const r = await build({ entryPoints: [new URL('src/main.js', root).pathname], bundle: true, minify: true, format: 'esm', write: false, alias: { gallery: new URL('test/gallery.json', root).pathname }, loader: { '.json': 'json' }, logLevel: 'error' }), code = r.outputFiles[0].text; const m = code.match(BAD); assert.equal(m && code.slice(m.index - 60, m.index + 60), null); for (const f of readdirSync(new URL('src/', root))) assert.doesNotMatch(readFileSync(new URL('src/' + f, root), 'utf8'), SENDS, f)
})
test('nor does the page as it ships', { skip: !existsSync(new URL('../preview.html', root)) }, () => { const h = readFileSync(new URL('../preview.html', root), 'utf8'), i = h.indexOf('<script id="pack"'), j = h.indexOf('</script>', i); assert.doesNotMatch(h.slice(0, i) + h.slice(j), BAD) })
