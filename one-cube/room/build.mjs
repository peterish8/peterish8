// Builds the page from one set of sources:
//   ../preview.html   everything in one file that opens straight from disk
//   ../dist/          the same page for a web host: a small index.html, and the room as separate files that a browser may keep for good
// node build.mjs [OUT.html] [--url https://where.it.will.live] [--all] [--gallery FILE] [--projects DIR]
//   --web [DIR]    writes only the website, to DIR (public-web beside this file). This is what the web host runs: npm run web
//   --url          the address the page will live at, for link previews. Without it: the variable ROOM_URL, then the host's own VERCEL_PROJECT_PRODUCTION_URL
//   --all          keeps projects marked "hold": true in projects.json. Without it nothing of them is in any build
//   --still FILE   writes only the version without 3D, as one file with every picture in it, for looking at the page where 3D does not run
//   --gallery      another list of pictures on the wall than gallery/gallery.json
//   --projects     another folder with a projects.json and its pictures than projects/
import { build } from 'esbuild'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { pack } from './pack.mjs'

// ---- What was asked for
const args = process.argv.slice(2)
const option = k => {
  const i = args.indexOf(k)
  return i < 0 ? null : args.splice(i, 2)[1]
}
const flag = k => {
  const i = args.indexOf(k)
  return i >= 0 && !!args.splice(i, 1)
}
const at = p => new URL(p, import.meta.url)
const given = (p, folder) => new URL(p + (folder && !p.endsWith('/') ? '/' : ''), 'file://' + process.cwd() + '/')
const read = p => readFileSync(at(p)),
  text = p => readFileSync(at(p), 'utf8'),
  have = p => existsSync(at(p))

const host = process.env.VERCEL_PROJECT_PRODUCTION_URL
const site = (option('--url') || process.env.ROOM_URL || (host ? 'https://' + host : '')).replace(/\/+$/, '') || '__SITE_URL__'
if (site !== '__SITE_URL__' && !/^https:\/\/[\w.-]+(\/[\w./-]*)?$/.test(site))
  throw new Error('--url and ROOM_URL need a plain https address')
const walls = option('--gallery'),
  flat = option('--still'),
  shelf = option('--projects'),
  all = flag('--all'),
  onlyWeb = flag('--web')
const gallery = walls ? given(walls) : at('gallery/gallery.json'),
  folder = shelf ? given(shelf, true) : at('projects/')

// ---- The projects. One on hold leaves no trace: not in the list, the script or the pictures
const projects = JSON.parse(readFileSync(new URL('projects.json', folder), 'utf8'))
const held = all ? [] : projects.filter(p => p.hold).map(p => p.id)
const shown = projects.filter(p => !held.includes(p.id)).map(({ hold, ...p }) => p)
const isHeld = file => held.includes(file.replace(/(-logo)?\.webp$/, ''))
const pics = readdirSync(folder).filter(f => f.endsWith('.webp') && !isHeld(f))

// ---- The script and the stylesheet
const wall = () => {
  const list = existsSync(gallery) ? JSON.parse(readFileSync(gallery, 'utf8')) : []
  return (list.pieces || list).map(({ id, title, kind, centre, facing, size, rect, description, alt, link, linkLabel }) => ({
    id,
    title,
    kind,
    centre,
    facing,
    size,
    rect,
    description: description || alt,
    link: link || undefined,
    linkLabel: linkLabel || undefined
  }))
}
const lists = {
  name: 'lists',
  setup(b) {
    b.onResolve({ filter: /^gallery$/ }, () => ({ path: 'gallery', namespace: 'list' }))
    b.onLoad({ filter: /.*/, namespace: 'list' }, () => ({ contents: JSON.stringify(wall()), loader: 'json' }))
    b.onLoad({ filter: /projects\.json$/ }, () => ({ contents: JSON.stringify(shown), loader: 'json' }))
  }
}
let js = (
  await build({
    entryPoints: [at('src/main.js').pathname],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    write: false,
    legalComments: 'none',
    logLevel: 'warning',
    loader: { '.json': 'json' },
    plugins: [lists]
  })
).outputFiles[0].text
for (const id of held) js = js.replaceAll(`"${id}"`, '""') // drawing code may name one as an exception
const css = (
  await build({ stdin: { contents: text('src/style.css'), loader: 'css' }, minify: true, write: false })
).outputFiles[0].text.trim()
const styled = (plex, title) => css.replace(/"?FONT_URL"?/, plex).replace(/"?TITLE_URL"?/, title)
const { bytes } = pack({ skip: held, projects: folder })

// ---- Bits every version shares
const licence =
  [
    'three.js (c) 2010-2026 three.js authors, MIT licence. IBM Plex Sans (c) 2017 IBM Corp. and Big Shoulders (c) 2019 The Big Shoulders Project Authors, both SIL Open Font Licence 1.1. ' +
      'The posters and prints are set in Inter and Caladea, both SIL Open Font Licence 1.1: only pictures of the words ship, not the fonts. ' +
      'A plant, a set of books and the fronts of the nearest houses: Poly Haven, CC0. Sources: one-cube/room/ASSETS.md in github.com/peterish8/peterish8',
    ...['node_modules/three/LICENSE', 'assets/Plex-LICENSE.txt', 'assets/BigShoulders-OFL.txt'].map(f => text(f).trim())
  ].join('\n\n') + '\n'
const icon =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" rx="5" fill="#1b1918"/><path fill="#efe5d3" d="M6 13 20 6 34 13 20 20Z"/><path fill="#e0632b" d="M6 15 19 21.500V35L6 28.500Z"/><path fill="#8f8a83" d="M21 21.500 34 15V28.500L21 35Z"/></svg>'
const page = slots =>
  Object.entries(slots).reduce((s, [k, v]) => {
    if (!s.includes(k)) throw new Error('no slot ' + k)
    return s.replaceAll(k, () => v)
  }, text('src/index.html'))
const data = (type, bytes) => `data:${type};base64,${bytes.toString('base64')}`,
  webp = b => data('image/webp', b)
const json = o => JSON.stringify(o).replace(/</g, '\\u003c')
const tall = src => (src ? `<source id="posterTall" media="(max-aspect-ratio:1/1)" srcset="${src}">` : '')

// The still pictures for browsers without 3D, and what can be pressed in them (tools/stills.mjs). A project on hold is not marked
const shots = have('assets/still/still.json') ? JSON.parse(text('assets/still/still.json')) : {}
for (const v of Object.values(shots))
  for (const id of Object.keys(v.marks)) if (id.startsWith('project:') && !shown.some(p => 'project:' + p.id === id)) delete v.marks[id]
const still = n => read(`assets/still/${n}.webp`),
  art = JSON.parse(text('gallery/gallery.json')).pieces
const poster = have('assets/poster.webp') ? read('assets/poster.webp') : null,
  tallPoster = shots['bed-tall'] && still('bed-tall')

// ---- Everything in one file. Its policy names the one script and the one style that may run, and lets nothing in or out
const RULES = ["default-src 'none'", "base-uri 'none'", "form-action 'none'"]
const sum = s => `'sha256-${createHash('sha256').update(s).digest('base64')}'`
function single({ comment = '', packed = '', stills }) {
  const script = js.replace(/<\/script/g, '<\\/script'),
    style = styled(data('font/woff2', read('assets/plex-sans.woff2')), data('font/woff2', read('assets/big-shoulders.woff2')))
  const policy = [...RULES, `script-src ${sum(script)}`, `style-src ${sum(style)}`, 'img-src data: blob:', 'font-src data:'].join('; ')
  return page({
    '<!--HEAD-->': `<meta http-equiv="Content-Security-Policy" content="${policy}">\n<link rel="icon" href="data:image/svg+xml,${encodeURIComponent(icon)}">`,
    '<!--STYLE-->': `<style>${style}</style>`,
    '<!--TALL-->': tall(tallPoster && webp(tallPoster)),
    '/*POSTER*/': poster ? `src="${webp(poster)}"` : 'hidden',
    '/*AVATAR*/': data('image/jpeg', read('assets/avatar.jpg')),
    '<!--PACK-->': `${comment}${packed}<script id="stills" type="application/json">${json(stills)}</script>\n<script type="module">${script}</script>`
  })
}
const size = n => (n / 1e6).toFixed(2) + ' MB'

if (flat) {
  // Everything but the 3D
  const views = Object.fromEntries(Object.entries(shots).map(([k, v]) => [k, /^bed/.test(k) ? v : { ...v, src: webp(still(k)) }]))
  const html = single({
      stills: {
        views,
        art: Object.fromEntries(art.map(p => [p.id, webp(read('gallery/' + p.file))])),
        files: Object.fromEntries(pics.map(f => ['p/' + f, webp(readFileSync(new URL(f, folder)))]))
      }
    }),
    to = given(flat)
  writeFileSync(to, html)
  console.log(to.pathname, size(html.length) + ', still pictures only')
} else if (onlyWeb) website(args[0] ? given(args[0], true) : at('public-web/'))
else {
  // It carries the opening picture (both shapes) and the computer; the other places are for the website only
  const views = Object.fromEntries(
    Object.entries(shots)
      .filter(([k]) => /^(bed(-tall)?|cube)$/.test(k))
      .map(([k, v]) => [k, k === 'cube' ? { ...v, src: webp(still(k)) } : v])
  )
  const html = single({
      comment: `<!-- ${licence.replace(/--+/g, '')}-->\n`,
      packed: `<script id="pack" type="application/octet-stream">${bytes.toString('base64')}</script>\n`,
      stills: { views }
    }),
    to = args[0] ? given(args[0]) : at('../preview.html')
  writeFileSync(to, html)
  console.log(
    to.pathname,
    size(html.length) + ', script',
    (js.length / 1e3).toFixed(0) + ' kB' + (held.length ? ', without ' + held.join(' and ') : '')
  )
  if (!args[0]) website(at('../dist/'))
}

// ---- The website. Files in a/ are named after what is in them, so a browser may keep them for a year and still never show an old one
function website(dist) {
  rmSync(dist, { recursive: true, force: true })
  mkdirSync(new URL('a/', dist), { recursive: true })
  const put = (name, data) => {
    const [n, x] = name.split('.'),
      f = `a/${n}.${createHash('sha256').update(data).digest('hex').slice(0, 10)}.${x}`
    writeFileSync(new URL(f, dist), data)
    return '/' + f
  }
  const plex = put('plex.woff2', read('assets/plex-sans.woff2')),
    title = put('title.woff2', read('assets/big-shoulders.woff2')),
    style = put('style.css', styled(plex, title))
  const room = put('room.bin', bytes),
    app = put('app.js', js),
    face = put('face.jpg', read('assets/avatar.jpg')),
    first = poster && put('still.webp', poster),
    firstTall = tallPoster && put('still-tall.webp', tallPoster)

  // For browsers without 3D: the other places, the wall's pictures one by one, and what the projects and the browser show. Each is fetched only when looked at
  const small = (n, b) => put(n.replace(/[^\w.-]/g, '-'), b)
  const notes = put(
    'stills.json',
    json({
      views: Object.fromEntries(
        Object.entries(shots).map(([k, v]) => [k, /^bed/.test(k) ? v : { ...v, src: small(`still-${k}.webp`, still(k)) }])
      ),
      art: Object.fromEntries(art.map(p => [p.id, small('gallery-' + p.file, read('gallery/' + p.file))])),
      files: Object.fromEntries(pics.map(f => ['p/' + f, small('projects-' + f, readFileSync(new URL(f, folder)))]))
    })
  )

  const about = {
    'og:type': 'website',
    'og:site_name': 'One Cube',
    'og:title': 'One Cube, a room by Prathick Dhanes R',
    'og:description': 'Look around, walk about, use nearly everything. A whole room at sunset, in the browser.',
    'og:url': site + '/',
    'og:image': site + '/og.jpg',
    'og:image:width': '1200',
    'og:image:height': '630',
    'og:image:alt': 'A dark bedroom at sunset: an orange headboard under a glowing concrete wall, walnut shelves and a desk by the window'
  }
  const head = [
    `<link rel="canonical" href="${site}/">`,
    '<link rel="icon" type="image/svg+xml" href="/favicon.svg">',
    ...Object.entries(about).map(([k, v]) => `<meta property="${k}" content="${v}">`),
    '<meta name="twitter:card" content="summary_large_image">',
    ...['title', 'description', 'image'].map(k => `<meta name="twitter:${k}" content="${about['og:' + k]}">`),
    first && `<link rel="preload" as="image" href="${first}" fetchpriority="high"${firstTall ? ' media="(min-aspect-ratio:1/1)"' : ''}>`,
    firstTall && `<link rel="preload" as="image" href="${firstTall}" fetchpriority="high" media="(max-aspect-ratio:1/1)">`,
    ...[title, plex].map(f => `<link rel="preload" as="font" type="font/woff2" href="${f}" crossorigin>`),
    `<link rel="modulepreload" href="${app}">`,
    // Not fetched ahead: the script first makes sure that 3D works, so nobody downloads a room they cannot see
    `<link id="pack" href="${room}" data-size="${bytes.length}">`,
    `<link id="stills" href="${notes}">`
  ]
    .filter(Boolean)
    .join('\n')
  const html = page({
    '<!--HEAD-->': head,
    '<!--STYLE-->': `<link rel="stylesheet" href="${style}">`,
    '<!--TALL-->': tall(firstTall),
    '/*POSTER*/': first ? `src="${first}" fetchpriority="high"` : 'hidden',
    '/*AVATAR*/': face,
    '<!--PACK-->': `<script type="module" src="${app}"></script>`
  })
  writeFileSync(new URL('index.html', dist), html)
  writeFileSync(new URL('favicon.svg', dist), icon)
  writeFileSync(new URL('licences.txt', dist), licence)
  if (have('assets/og.jpg')) writeFileSync(new URL('og.jpg', dist), read('assets/og.jpg'))
  else console.log('No assets/og.jpg yet: link previews will have no picture. node tools/stills.mjs makes it')
  // The host reads vercel.json beside this file. The folder carries the same headers, for whoever uploads just the folder
  const { $schema, headers } = JSON.parse(text('vercel.json'))
  writeFileSync(new URL('vercel.json', dist), JSON.stringify({ $schema, headers }, null, 2) + '\n')
  console.log(
    dist.pathname,
    `index.html ${(html.length / 1e3).toFixed(0)} kB, room ${size(bytes.length)}`,
    site === '__SITE_URL__' ? '(no address given: link previews still hold __SITE_URL__)' : 'for ' + site
  )
}
