// Builds the page twice from the same code:
//   ../preview.html   everything in one file that opens straight from disk
//   ../dist/          the same page for a web host: a small index.html, and the room as separate files that a browser may keep for good
// node build.mjs [OUT.html] [--url https://where.it.will.live] [--all] [--gallery FILE]
//   --url      fills the absolute addresses that link previews need
//   --all      keeps projects marked "hold": true in projects/projects.json. Without it nothing of them is in either build
//   --still FILE   writes only the version without 3D, as one file with every picture in it, for looking at the page where 3D does not run
//   --gallery  another list of pictures on the wall than gallery/gallery.json
import { build } from 'esbuild'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { pack } from './pack.mjs'
const args = process.argv.slice(2), option = k => { const i = args.indexOf(k); return i < 0 ? null : args.splice(i, 2)[1] }, flag = k => { const i = args.indexOf(k); return i >= 0 && !!args.splice(i, 1) }
const site = option('--url')?.replace(/\/+$/, '') || '__SITE_URL__', walls = option('--gallery'), flat = option('--still'), all = flag('--all'), at = p => new URL(p, import.meta.url), read = p => readFileSync(at(p)), text = p => readFileSync(at(p), 'utf8'), b64 = b => b.toString('base64')
if (site !== '__SITE_URL__' && !/^https:\/\/[\w.-]+(\/[\w./-]*)?$/.test(site)) throw new Error('--url needs a plain https address')

const projects = JSON.parse(text('projects/projects.json')), held = all ? [] : projects.filter(p => p.hold).map(p => p.id), shown = projects.filter(p => !held.includes(p.id)).map(({ hold, ...p }) => p)
const gallery = walls ? new URL(walls, 'file://' + process.cwd() + '/') : at('gallery/gallery.json')
const lists = { name: 'lists', setup(b) {
  b.onResolve({ filter: /^gallery$/ }, () => ({ path: 'gallery', namespace: 'list' })); b.onLoad({ filter: /.*/, namespace: 'list' }, () => { const l = existsSync(gallery) ? JSON.parse(readFileSync(gallery, 'utf8')) : []; return { contents: JSON.stringify((l.pieces || l).map(({ id, title, kind, centre, facing, size, rect, description, alt, link, linkLabel }) => ({ id, title, kind, centre, facing, size, rect, description: description || alt, link: link || undefined, linkLabel: linkLabel || undefined }))), loader: 'json' } })
  b.onLoad({ filter: /projects\.json$/ }, () => ({ contents: JSON.stringify(shown), loader: 'json' }))
} }
let js = (await build({ entryPoints: [at('src/main.js').pathname], bundle: true, minify: true, format: 'esm', target: 'es2022', write: false, legalComments: 'none', logLevel: 'warning', loader: { '.json': 'json' }, plugins: [lists] })).outputFiles[0].text
for (const id of held) js = js.replaceAll(`"${id}"`, '""') // drawing code may name one as an exception
const css = (await build({ stdin: { contents: text('src/style.css'), loader: 'css' }, minify: true, write: false })).outputFiles[0].text.trim()
const { bytes } = pack({ skip: held })
const licence = 'three.js (c) 2010-2026 three.js authors, MIT licence. IBM Plex Sans (c) 2017 IBM Corp., SIL Open Font Licence 1.1. Big Shoulders (c) 2019 The Big Shoulders Project Authors, SIL Open Font Licence 1.1. Lamp, plant and books: Poly Haven, CC0. Sources: one-cube/room/ASSETS.md in github.com/peterish8/peterish8\n\n' + ['node_modules/three/LICENSE', 'assets/Plex-LICENSE.txt', 'assets/BigShoulders-OFL.txt'].map(f => text(f).trim()).join('\n\n') + '\n'
const icon = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" rx="5" fill="#1b1918"/><path fill="#efe5d3" d="M6 13 20 6 34 13 20 20Z"/><path fill="#e0632b" d="M6 15 19 21.500V35L6 28.500Z"/><path fill="#8f8a83" d="M21 21.500 34 15V28.500L21 35Z"/></svg>'
const put = (s, k, v) => { if (!s.includes(k)) throw new Error('no slot ' + k); return s.replaceAll(k, () => v) }, page = o => Object.entries(o).reduce((s, [k, v]) => put(s, k, v), text('src/index.html'))
const fonts = (plex, title) => css.replace(/"?FONT_URL"?/, plex).replace(/"?TITLE_URL"?/, title), poster = existsSync(at('assets/poster.webp')) ? read('assets/poster.webp') : null
// The still pictures for browsers without 3D, and what can be pressed in them (tools/stills.mjs). A project on hold is not marked
const shots = existsSync(at('assets/still/still.json')) ? JSON.parse(text('assets/still/still.json')) : {}, still = n => read(`assets/still/${n}.webp`), webp = b => 'data:image/webp;base64,' + b64(b)
for (const v of Object.values(shots)) for (const id of held) delete v.marks['project:' + id]
const json = o => JSON.stringify(o).replace(/</g, '\\u003c'), tallPoster = shots['bed-tall'] && still('bed-tall')

// ---- Everything but the 3D in one file
const pics = readdirSync(at('projects/')).filter(f => f.endsWith('.webp') && !held.includes(f.replace(/(-logo)?\.webp$/, ''))), art = JSON.parse(text('gallery/gallery.json')).pieces
if (flat) {
  const all = { views: Object.fromEntries(Object.entries(shots).map(([k, v]) => [k, /^bed/.test(k) ? v : { ...v, src: webp(still(k)) }])), art: Object.fromEntries(art.map(p => [p.id, webp(read('gallery/' + p.file))])), files: Object.fromEntries(pics.map(f => ['p/' + f, webp(read('projects/' + f))])) }
  const h = page({ '<!--HEAD-->': '', '/*STYLE*/': fonts('data:font/woff2;base64,' + b64(read('assets/plex-sans.woff2')), 'data:font/woff2;base64,' + b64(read('assets/big-shoulders.woff2'))), '<!--TALL-->': tallPoster ? `<source id="posterTall" media="(max-aspect-ratio:1/1)" srcset="${webp(tallPoster)}">` : '', '/*POSTER*/': poster ? `src="${webp(poster)}"` : 'hidden', '/*AVATAR*/': 'data:image/jpeg;base64,' + b64(read('assets/avatar.jpg')), '<!--PACK-->': `<script id="stills" type="application/json">${json(all)}</script>\n<script type="module">${js.replace(/<\/script/g, '<\\/script')}</script>` }), to = new URL(flat, 'file://' + process.cwd() + '/')
  writeFileSync(to, h); console.log(to.pathname, (h.length / 1e6).toFixed(2) + ' MB, still pictures only'); process.exit(0)
}
// ---- One file. It carries the opening picture (both shapes) and the computer; the other places are for the website only
const one1 = `<script id="stills" type="application/json">${json({ views: Object.fromEntries(Object.entries(shots).filter(([k]) => /^(bed(-tall)?|cube)$/.test(k)).map(([k, v]) => [k, k === 'cube' ? { ...v, src: webp(still(k)) } : v])) })}</script>\n`
const one = page({
  '<!--HEAD-->': `<link rel="icon" href="data:image/svg+xml,${encodeURIComponent(icon)}">`, '/*STYLE*/': fonts('data:font/woff2;base64,' + b64(read('assets/plex-sans.woff2')), 'data:font/woff2;base64,' + b64(read('assets/big-shoulders.woff2'))),
  '<!--TALL-->': tallPoster ? `<source id="posterTall" media="(max-aspect-ratio:1/1)" srcset="${webp(tallPoster)}">` : '', '/*POSTER*/': poster ? `src="${webp(poster)}"` : 'hidden', '/*AVATAR*/': 'data:image/jpeg;base64,' + b64(read('assets/avatar.jpg')),
  '<!--PACK-->': `<!-- ${licence.replace(/--+/g, '')}-->\n<script id="pack" type="application/octet-stream">${b64(bytes)}</script>\n${one1}<script type="module">${js.replace(/<\/script/g, '<\\/script')}</script>`
}), out = args[0] ? new URL(args[0], 'file://' + process.cwd() + '/') : at('../preview.html')
writeFileSync(out, one); console.log(out.pathname, (one.length / 1e6).toFixed(2) + ' MB, script', (js.length / 1e3).toFixed(0) + ' kB' + (held.length ? ', without ' + held.join(' and ') : ''))

// ---- The website. Files in a/ are named after what is in them, so a browser may keep them for a year and still never show an old one
if (!args[0]) {
  const dist = at('../dist/'); rmSync(dist, { recursive: true, force: true }); mkdirSync(new URL('a/', dist), { recursive: true })
  const put = (name, data) => { const [n, x] = name.split('.'), f = `a/${n}.${createHash('sha256').update(data).digest('hex').slice(0, 10)}.${x}`; writeFileSync(new URL(f, dist), data); return '/' + f }
  const plex = put('plex.woff2', read('assets/plex-sans.woff2')), title = put('title.woff2', read('assets/big-shoulders.woff2')), room = put('room.bin', bytes), app = put('app.js', js), face = put('face.jpg', read('assets/avatar.jpg')), first = poster && put('still.webp', poster), firstTall = tallPoster && put('still-tall.webp', tallPoster), style = fonts(plex, title)
  // For browsers without 3D: the other places, the wall's pictures one by one, and what the projects and the browser show. Each is fetched only when looked at
  const small = n => put(n.replace('assets/', '').replace(/[^\w.-]/g, '-'), read(n))
  const notes = put('stills.json', json({ views: Object.fromEntries(Object.entries(shots).map(([k, v]) => [k, /^bed/.test(k) ? v : { ...v, src: small(`assets/still/${k}.webp`) }])), art: Object.fromEntries(art.map(p => [p.id, small('gallery/' + p.file)])), files: Object.fromEntries(pics.map(f => ['p/' + f, small('projects/' + f)])) }))
  const about = [['og:type', 'website'], ['og:site_name', 'One Cube'], ['og:title', 'One Cube, a room by Prathick Dhanes R'], ['og:description', 'Look around, walk about, use nearly everything. A whole room at sunset, in the browser.'], ['og:url', site + '/'], ['og:image', site + '/og.jpg'], ['og:image:width', '1200'], ['og:image:height', '630'], ['og:image:alt', 'A dark bedroom at sunset: an orange headboard under a glowing concrete wall, walnut shelves and a desk by the window']]
  const head = [
    `<link rel="canonical" href="${site}/">`, '<link rel="icon" type="image/svg+xml" href="/favicon.svg">', ...about.map(([k, v]) => `<meta property="${k}" content="${v}">`), '<meta name="twitter:card" content="summary_large_image">', ...['title', 'description', 'image'].map(k => `<meta name="twitter:${k}" content="${about.find(a => a[0] === 'og:' + k)[1]}">`),
    first && `<link rel="preload" as="image" href="${first}" fetchpriority="high"${firstTall ? ' media="(min-aspect-ratio:1/1)"' : ''}>`, firstTall && `<link rel="preload" as="image" href="${firstTall}" fetchpriority="high" media="(max-aspect-ratio:1/1)">`, ...[title, plex].map(f => `<link rel="preload" as="font" type="font/woff2" href="${f}" crossorigin>`), `<link rel="modulepreload" href="${app}">`, // Not fetched ahead: the script first makes sure that 3D works, so nobody downloads a room they cannot see
    `<link id="pack" href="${room}" data-size="${bytes.length}">`, `<link id="stills" href="${notes}">`
  ].filter(Boolean).join('\n')
  const html = page({ '<!--HEAD-->': head, '/*STYLE*/': style, '<!--TALL-->': firstTall ? `<source id="posterTall" media="(max-aspect-ratio:1/1)" srcset="${firstTall}">` : '', '/*POSTER*/': first ? `src="${first}" fetchpriority="high"` : 'hidden', '/*AVATAR*/': face, '<!--PACK-->': `<script type="module" src="${app}"></script>` })
  writeFileSync(new URL('index.html', dist), html); writeFileSync(new URL('favicon.svg', dist), icon); writeFileSync(new URL('licences.txt', dist), licence)
  if (existsSync(at('assets/og.jpg'))) writeFileSync(new URL('og.jpg', dist), read('assets/og.jpg')); else console.log('No assets/og.jpg yet: link previews will have no picture. node tools/stills.mjs makes it')
  // The page draws from its own files and shows one picture from GitHub. Nothing else is allowed
  const policy = ["default-src 'none'", "script-src 'self'", `style-src 'sha256-${createHash('sha256').update(style).digest('base64')}'`, "img-src 'self' blob: https://avatars.githubusercontent.com", "font-src 'self'", "connect-src 'self'", "base-uri 'none'", "form-action 'none'", "frame-ancestors 'self'"].join('; ')
  const h = o => Object.entries(o).map(([key, value]) => ({ key, value })), always = 'public, max-age=31536000, immutable'
  writeFileSync(new URL('vercel.json', dist), JSON.stringify({ $schema: 'https://openapi.vercel.sh/vercel.json', headers: [
    { source: '/(.*)', headers: h({ 'Content-Security-Policy': policy, 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin', 'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=()', 'Cross-Origin-Opener-Policy': 'same-origin' }) },
    { source: '/a/(.*)', headers: h({ 'Cache-Control': always }) }, { source: '/a/(.*).bin', headers: h({ 'Content-Type': 'application/octet-stream' }) }, { source: '/(og.jpg|favicon.svg)', headers: h({ 'Cache-Control': 'public, max-age=86400' }) }
  ] }, null, 2) + '\n')
  console.log(dist.pathname, `index.html ${(html.length / 1e3).toFixed(0)} kB, room ${(bytes.length / 1e6).toFixed(2)} MB`, site === '__SITE_URL__' ? '(no --url: link previews still hold __SITE_URL__)' : 'for ' + site)
}
