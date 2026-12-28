// Bundles everything into one HTML file that opens straight from disk.
import { build } from 'esbuild'
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { pack } from './pack.mjs'
const at = p => new URL(p, import.meta.url), b64 = p => readFileSync(at(p)).toString('base64')
const js = await build({ entryPoints: [at('src/main.js').pathname], bundle: true, minify: true, format: 'esm', target: 'es2022', write: false, legalComments: 'none', logLevel: 'warning', loader: { '.json': 'json' } })
const css = (await build({ stdin: { contents: readFileSync(at('src/style.css'), 'utf8'), loader: 'css' }, minify: true, write: false })).outputFiles[0].text.replace(/"?FONT_URL"?/, 'data:font/woff2;base64,' + b64('assets/plex-sans.woff2'))
const { bytes } = pack(), put = (s, k, v) => { if (!s.includes(k)) throw new Error('no slot ' + k); return s.replace(k, () => v) }
const licence = '<!-- three.js (c) 2010-2026 three.js authors, MIT licence. IBM Plex Sans (c) 2017 IBM Corp., SIL Open Font Licence 1.1. Lamp, plant and books: Poly Haven, CC0. Sources: one-cube/room/ASSETS.md in github.com/peterish8/peterish8\n\n' + ['node_modules/three/LICENSE', 'assets/Plex-LICENSE.txt'].map(f => readFileSync(at(f), 'utf8').trim().replace(/--+/g, '')).join('\n\n') + '\n-->\n'
let html = readFileSync(at('src/index.html'), 'utf8')
html = put(html, '/*STYLE*/', css); html = put(html, '/*POSTER*/', existsSync(at('assets/poster.webp')) ? 'data:image/webp;base64,' + b64('assets/poster.webp') : ''); html = put(html, '/*AVATAR*/', 'data:image/jpeg;base64,' + b64('assets/avatar.jpg'))
html = put(html, '/*PACK*/', bytes.toString('base64')); html = put(html, '/*SCRIPT*/', js.outputFiles[0].text.replace(/<\/script/g, '<\\/script'))
html = html.replace('<script id="pack"', () => licence + '<script id="pack"')
const out = at(process.argv[2] || '../preview.html'); writeFileSync(out, html)
console.log(out.pathname, (html.length / 1e6).toFixed(2) + ' MB, script', (js.outputFiles[0].text.length / 1e3).toFixed(0) + ' kB')
