// Draws the live renderer without a browser (software WebGL2) to look at real frames.
//   node tools/shot.mjs OUT.png view [w h] [closed lamps screen]
// Needs the packages gl, sharp and @napi-rs/canvas (NODE_GL points at their folder).
import { createRequire } from 'node:module'
import { readFileSync, writeFileSync } from 'node:fs'
import { build } from 'esbuild'
const need = createRequire((process.env.NODE_GL || new URL('..', import.meta.url).pathname) + '/x.js'), createGL = need('gl'), sharp = need('sharp'), { createCanvas, GlobalFonts, loadImage } = need('@napi-rs/canvas')
const root = new URL('..', import.meta.url)
export async function start({ w = 960, h = 540, tier = 'high' } = {}) {
  const out = new URL('build/engine.node.mjs', root).pathname
  await build({ entryPoints: [new URL('src/engine.js', root).pathname], bundle: true, format: 'esm', outfile: out, platform: 'node', loader: { '.json': 'json' }, logLevel: 'error' })
  // DEBUG='E' shows one term of the surface shader on its own
  if (process.env.DEBUG) writeFileSync(out, readFileSync(out, 'utf8').replaceAll('c = c * (1. - fc) +', 'fcc = fc; cc = top * fc + min(hotc * uMat.y, vec3(24.)); c = c * (1. - fc) +').replaceAll('float sunny = ', 'float fcc = 0.; vec3 cc = vec3(0.); float sunny = ').replaceAll('outColor = vec4(c, cover);', `outColor = vec4(vec3(${process.env.DEBUG}), 1.);`))
  const E = await import(out + '?' + Date.now())
  const font = new URL('assets/plex-sans.woff2', root).pathname; try { GlobalFonts.registerFromPath(font, 'ibm-plex-sans') } catch {}
  const gl = createGL(w, h, { antialias: false, preserveDrawingBuffer: true }, { contextType: 'webgl2' })
  if (!gl) throw new Error('no WebGL2')
  shim(gl)
  const cv = { width: w, height: h, style: {}, addEventListener() {}, removeEventListener() {}, getContext: () => gl, clientWidth: w, clientHeight: h }
  const renderer = new E.WebGLRenderer({ canvas: cv, context: gl, antialias: false }); renderer.setSize(w, h, false)
  renderer.debug.onShaderError = (g, p, v, f) => { const bad = [v, f].find(s => !g.getShaderParameter(s, g.COMPILE_STATUS)); console.log('SHADER', bad ? g.getShaderInfoLog(bad) : g.getProgramInfoLog(p)); if (bad) console.log(g.getShaderSource(bad).split('\n').map((l, i) => i + 1 + ' ' + l).filter((_, i) => { const m = /0:(\d+)/.exec(g.getShaderInfoLog(bad)); return m && Math.abs(i + 1 - m[1]) < 3 }).join('\n')) }
  const projects = JSON.parse(readFileSync(new URL('projects/projects.json', root))).filter(p => !p.hold)
  const logos = {}; for (const p of projects) if (p.logo !== false) logos[p.id] = await loadImage(await sharp(readFileSync(new URL(`projects/${p.id}-logo.webp`, root))).png().toBuffer())
  const eng = await E.makeEngine({ renderer, bytes: new Uint8Array(readFileSync(new URL('build/room.pack', root))), tier: { ...E.TIERS[tier] }, projects, logos, canvas: (a, b) => createCanvas(a, b),
    decode: async b => { const { data, info } = await sharp(Buffer.from(b)).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); const t = new E.Texture({ width: info.width, height: info.height, pixels: data }); return t } })
  // The picture before exposure and film, as 32-bit floats, for comparing with a path-traced one
  const linear = (p, t = eng.post.main) => { const one = new E.WebGLRenderTarget(t.width, t.height, { type: E.HalfFloatType, depthBuffer: false }), q = E.quad('uniform sampler2D t; void main(){ o = texture(t, v); }', { t: { value: t.texture } }); renderer.setRenderTarget(one); q.render(renderer); const f = new Float32Array(t.width * t.height * 4); gl.readPixels(0, 0, t.width, t.height, gl.RGBA, gl.FLOAT, f); writeFileSync(p, f); renderer.setRenderTarget(null) }
  return { E, eng, renderer, gl, linear, save: async p => { const px = new Uint8Array(w * h * 4); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); await sharp(Buffer.from(px), { raw: { width: w, height: h, channels: 4 } }).flip().removeAlpha().png().toFile(p) } }
}
// What the browser on the computer shows
export const pictures = () => Promise.all([1, 2, 3, 4, 5].map(async i => loadImage(await sharp(readFileSync(new URL(`projects/site-${i}.webp`, root))).png().toBuffer())))
// Teach the context to take canvases and decoded pictures the way a browser does
export function shim(gl) {
  let flip = false; const ps = gl.pixelStorei.bind(gl); gl.pixelStorei = (k, v) => { if (k === gl.UNPACK_FLIP_Y_WEBGL) { flip = !!v; return } if (k === gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL || k === gl.UNPACK_COLORSPACE_CONVERSION_WEBGL) return; ps(k, v) }
  const px = s => { let d = s.pixels; if (!d) d = s.getContext('2d').getImageData(0, 0, s.width, s.height).data; if (!flip) return new Uint8Array(d.buffer, d.byteOffset, d.byteLength); const r = s.width * 4, o = new Uint8Array(d.length); for (let y = 0; y < s.height; y++) o.set(d.subarray(y * r, y * r + r), (s.height - 1 - y) * r); return o }
  const t = gl.texImage2D.bind(gl), s = gl.texSubImage2D.bind(gl)
  gl.texImage2D = (...a) => a.length === 6 ? t(a[0], a[1], a[2], a[5].width, a[5].height, 0, a[3], a[4], px(a[5])) : t(...a)
  gl.texSubImage2D = (...a) => a.length === 7 ? s(a[0], a[1], a[2], a[3], a[6].width, a[6].height, a[4], a[5], px(a[6])) : a.length === 9 && a[8]?.width ? s(...a.slice(0, 8), px(a[8])) : s(...a)
}
// Same cameras as blender/light.py, so a live frame can sit beside a path-traced one
export const CAMS = (() => {
  const src = readFileSync(new URL('blender/light.py', root), 'utf8'), out = {}
  for (const m of src.slice(src.indexOf('CAMS = {')).matchAll(/'(\w+)': \(\(([^()]+)\), \(([^()]+)\), ([\d.]+)\)/g)) out[m[1]] = [m[2].split(',').map(Number), m[3].split(',').map(Number), +m[4]]
  return out
})()
export function aim(eng, name) { const [p, t, f] = CAMS[name], b = a => [a[0], a[2], -a[1]]; eng.cam.fov = f; eng.cam.position.set(...b(p)); eng.cam.lookAt(...b(t)) }
if (process.argv[1] === new URL(import.meta.url).pathname) {
  const [out, views = 'room', w = 960, h = 540, closed = 0, lamps = 1, screen = 1] = process.argv.slice(2)
  const t0 = Date.now(), s = await start({ w: +w, h: +h }), { Cube } = await import(new URL('src/cube.js', root)); console.log('loaded', Date.now() - t0, 'ms')
  const cube = new Cube(); s.eng.stick(cube); s.eng.screen.draw(cube); s.eng.screen.text(cube, 'Drag to turn', '0 moves'); s.eng.size(+w, +h); Object.assign(s.eng.S, { closed: +closed, lamps: +lamps, screen: +screen })
  for (const v of views.split(',')) { aim(s.eng, v); const t = Date.now(), st = s.eng.frame(3.2); await s.save(out.replace('.png', views.includes(',') ? `-${v}.png` : '.png')); if (process.env.LINEAR) { s.linear(out.replace('.png', `-${v}.f32`)); if (process.env.LINEAR === 'mirror') s.linear(out.replace('.png', '-mirror.f32'), { width: s.eng.post.main.width >> 1, height: s.eng.post.main.height >> 1, texture: s.eng.room.shared.tMirror.value }) } console.log(v, st, Date.now() - t, 'ms', 'gl error', s.gl.getError()) }
  process.exit(0)
}
