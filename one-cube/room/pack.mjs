// Gathers the baked scene, textures and project pictures into one file the page can unpack.
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { read as gallery, stamp } from './tools/gallery.mjs'
const here = new URL('.', import.meta.url)
// skip: ids of projects whose pictures stay out. projects: the folder with those pictures
export function pack({
  skip = [],
  build = new URL('baked/', here),
  tex = new URL('baked/tex/', here),
  projects = new URL('projects/', here)
} = {}) {
  const files = {},
    mats = JSON.parse(readFileSync(new URL('materials.json', here))),
    need = new Set()
  files['scene.json.gz'] = gzipSync(readFileSync(new URL('scene.json', build)), { level: 9 })
  files['scene.bin.gz'] = readFileSync(new URL('scene.bin.gz', build))
  for (const f of readdirSync(build)) if (f.endsWith('.webp') && f !== 'poster.webp') files[f] = readFileSync(new URL(f, build))
  for (const m of Object.values(mats)) {
    for (const t of [m.tex, m.detail]) if (t) need.add(t + '_c').add(t + '_n')
    if (m.atlas) need.add(m.atlas)
  }
  // The poster wall's sheet comes straight from its folder, so a picture can be swapped without baking anything
  for (const n of need)
    files[n + '.webp'] = readFileSync(n === 'printsGallery' ? new URL('gallery/atlas.webp', here) : new URL(n + '.webp', tex))
  const wall = gallery()
  if (stamp(wall) !== wall.atlas.made) console.warn('A picture in gallery/ changed after atlas.webp was made. Run  npm run gallery')
  for (const f of readdirSync(projects))
    if (f.endsWith('.webp') && !skip.includes(f.replace(/(-logo)?\.webp$/, ''))) files['p/' + f] = readFileSync(new URL(f, projects))
  const head = {},
    parts = []
  let at = 0
  for (const [k, b] of Object.entries(files)) {
    head[k] = [at, b.length]
    parts.push(b)
    at += b.length
  }
  let h = Buffer.from(JSON.stringify({ files: head }))
  h = Buffer.concat([h, Buffer.alloc((4 - (h.length % 4)) % 4, 32)])
  const n = Buffer.alloc(4)
  n.writeUInt32LE(h.length)
  return { bytes: Buffer.concat([n, h, ...parts]), files }
}
if (process.argv[1] === new URL(import.meta.url).pathname) {
  const { bytes, files } = pack()
  mkdirSync(new URL('build/', here), { recursive: true })
  writeFileSync(new URL('build/room.pack', here), bytes)
  const g = {}
  for (const [k, b] of Object.entries(files)) {
    const t = /^p\//.test(k)
      ? 'projects'
      : /^lm|^probe/.test(k)
        ? 'light'
        : /^scene/.test(k)
          ? 'geometry'
          : /^city|^sky/.test(k)
            ? 'city'
            : 'surfaces'
    g[t] = (g[t] || 0) + b.length
  }
  console.log((bytes.length / 1e6).toFixed(2) + ' MB', Object.fromEntries(Object.entries(g).map(([k, v]) => [k, (v / 1e6).toFixed(2)])))
}
