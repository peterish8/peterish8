// Lays the pictures of room/gallery/ out in one sheet, atlas.webp, which is what the page and the model read.
//   npm run gallery          after you replace a picture: makes the sheet, then builds the page
// Needs the package sharp (npm i --no-save sharp, or NODE_GL). The build itself does not: the sheet is in the repository.
// Any size or format sharp can read will do: each picture is cropped to the shape of its frame, from the middle.
import { createRequire } from 'node:module'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
const dir = new URL('../gallery/', import.meta.url), at = f => new URL(f, dir)
export const read = () => JSON.parse(readFileSync(at('gallery.json'), 'utf8'))
// What the sheet was made from. The build compares it, so an old sheet does not go out unnoticed
export const stamp = J => { const h = createHash('sha256'); for (const p of J.pieces) h.update(p.id + p.rect.join()).update(readFileSync(at(p.file))); return h.digest('hex').slice(0, 16) }
export async function compose(quality = 87) {
  let sharp
  for (const base of [process.env.NODE_GL, new URL('..', import.meta.url).pathname]) if (base && !sharp) try { sharp = createRequire(base + '/x.js')('sharp') } catch {}
  if (!sharp) throw new Error('This step needs sharp: run  npm i --no-save sharp  first')
  const J = read(), [w, h] = J.atlas.size, G = 4, parts = []
  for (const p of J.pieces) {
    const [x, y, pw, ph] = p.rect
    // A few pixels of the picture's own edge around it, so that smaller mip levels never pick up a neighbour
    const one = await sharp(readFileSync(at(p.file))).rotate().resize(pw, ph, { fit: 'cover', kernel: 'lanczos3' }).removeAlpha().png().toBuffer()
    parts.push({ input: await sharp(one).extend({ top: G, bottom: G, left: G, right: G, extendWith: 'copy' }).png().toBuffer(), left: x - G, top: y - G })
  }
  const out = await sharp({ create: { width: w, height: h, channels: 3, background: '#2b2a2b' } }).composite(parts).webp({ quality, effort: 6, smartSubsample: true }).toBuffer()
  writeFileSync(at(J.atlas.file), out)
  const text = readFileSync(at('gallery.json'), 'utf8').replace(/("made": )"[^"]*"/, `$1"${stamp(J)}"`); writeFileSync(at('gallery.json'), text)
  return out.length
}
if (process.argv[1] === new URL(import.meta.url).pathname) console.log('atlas.webp', Math.round(await compose(+process.argv[2] || undefined) / 1000), 'kB')
