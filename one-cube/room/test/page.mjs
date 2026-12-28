// Opens the finished page in a simulated browser with a software graphics context. Shared by the tests and tools/states.mjs.
// Needs: npm run build first, and NODE_GL pointing at a folder with gl, sharp, @napi-rs/canvas and jsdom.
import { existsSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
const html = new URL('../../preview.html', import.meta.url)
export const ready = process.env.NODE_GL && existsSync(html), wait = ms => new Promise(r => setTimeout(r, ms))

let before = null // The last page: closed, and its graphics memory freed, before the next one opens
export async function open({ gl = true, calm = false, touch = false, hash = '', file = html, W = 320, H = 200, code: script = null, fetch = null, seen: early = null, max = 480 } = {}) {
  before?.(); before = null; const need = createRequire(process.env.NODE_GL + '/x.js'), { JSDOM, VirtualConsole } = need('jsdom'), sharp = need('sharp'), { createCanvas, loadImage } = need('@napi-rs/canvas'), createGL = need('gl')
  const { shim } = await import('../tools/shot.mjs')
  const vc = new VirtualConsole(), errors = []; vc.on('jsdomError', e => errors.push(e.detail || e)); vc.on('error', (...a) => errors.push(a.join(' '))); vc.on('warn', (...a) => errors.push(a.join(' ')))
  const src = readFileSync(file, 'utf8'), own = src.lastIndexOf('<script type="module"'), code = script || src.slice(own + 22, src.lastIndexOf('</script>')), page = src.slice(0, own) + '</body></html>'
  const dom = new JSDOM(page, { url: 'https://room.test/?debug' + hash.replace('?', '&'), runScripts: 'outside-only', pretendToBeVisual: false, virtualConsole: vc }), w = dom.window, d = w.document
  Object.defineProperty(d, 'hidden', { value: false, configurable: true }); Object.defineProperty(w, 'innerWidth', { value: W, configurable: true }); Object.defineProperty(w, 'innerHeight', { value: H, configurable: true })
  const mq = {}; w.matchMedia = q => mq[q] ||= { matches: q.includes('reduced') ? calm : q.includes('coarse') ? touch : false, addEventListener(_, f) { this.f = f } }
  for (const k of ['DecompressionStream', 'Response', 'Blob', 'TextDecoder', 'structuredClone', 'Uint8Array', 'Uint16Array', 'Uint32Array', 'Int8Array', 'Float32Array', 'ArrayBuffer', 'DataView']) w[k] = globalThis[k]
  w.URL.createObjectURL = b => { const id = 'blob:' + Math.random(); blobs.set(id, b); return id }; const blobs = new Map()
  w.createImageBitmap = async b => { const { data, info } = await sharp(Buffer.from(await b.arrayBuffer())).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); return { width: info.width, height: info.height, pixels: data } }
  w.Image = class { set src(v) { this.u = v } async decode() { this.real = await loadImage(await sharp(Buffer.from(await blobs.get(this.u).arrayBuffer())).png().toBuffer()) } }
  d.fonts = { load: async () => [] }
  const P = w.HTMLCanvasElement.prototype, big = new Map()
  P.getContext = function (t) {
    if (this.id === 'view') { if (!gl) return null; if (!this.gl) { this.gl = createGL(Math.min(W, max), Math.min(H, max), { preserveDrawingBuffer: true }, { contextType: 'webgl2' }); shim(this.gl) } return t === 'webgl2' ? this.gl : null }
    if (!big.has(this)) { const c = createCanvas(this.width, this.height), x = c.getContext('2d'), di = x.drawImage.bind(x); x.drawImage = (i, ...a) => di(i.real || (i.gl ? seen(i.gl) : big.get(i)?.canvas) || i, ...a); big.set(this, x) } return big.get(this)
  }
  // The 3D canvas as a picture, for the instant camera
  const seen = g => { const px = new Uint8Array(W * H * 4), c = createCanvas(W, H), x = c.getContext('2d'), im = x.createImageData(W, H); g.bindFramebuffer(g.FRAMEBUFFER, null); g.readPixels(0, 0, W, H, g.RGBA, g.UNSIGNED_BYTE, px); for (let y = 0; y < H; y++) im.data.set(px.subarray((H - 1 - y) * W * 4, (H - y) * W * 4), y * W * 4); x.putImageData(im, 0, 0); return c }
  P.toBlob = function (f) { f(new Blob([big.get(this).canvas.toBuffer('image/png')])) }; w.URL.revokeObjectURL = id => blobs.delete(id)
  P.setPointerCapture = P.releasePointerCapture = () => { }
  w.HTMLElement.prototype.setPointerCapture = () => { }
  const D = w.HTMLDialogElement.prototype; D.showModal = function () { this.setAttribute('open', '') }; D.close = function () { if (this.hasAttribute('open')) { this.removeAttribute('open'); this.onclose?.() } }
  w.Element.prototype.getBoundingClientRect = function () { return this.id === 'panel' ? { left: 200, top: 20, right: 310, bottom: 180, width: 110, height: 160 } : { left: 0, top: 0, right: W, bottom: H, width: W, height: H } }
  // Time moves only when the test says so
  let now = 0, q = []; w.requestAnimationFrame = f => q.push(f); w.performance.now = () => now
  const step = async (secs, fps = 20) => { for (let i = 0; i < Math.round(secs * fps); i++) { now += 1000 / fps; const r = q; q = []; for (const f of r) f(now); await null } }
  if (fetch) w.fetch = fetch
  early?.({ d, $: id => d.getElementById(id), errors })
  w.eval('(async()=>{' + code + '\n})()')
  for (let i = 0; i < 600 && d.body.classList.contains('loading'); i++) await wait(50)
  const $ = id => d.getElementById(id)
  // The first frame is drawn for real. After that only the camera is kept up to date, or each test second takes minutes
  let draw = null // draws what the page would show now, and gives it as pixels
  if (w.oneCube) { const e = w.oneCube.eng, real = e.frame.bind(e); draw = () => { real(now / 1000); const g = $('view').gl, c = e.cam.aspect ? [$('view').width, $('view').height] : [W, H], px = new Uint8Array(c[0] * c[1] * 4); g.bindFramebuffer(g.FRAMEBUFFER, null); g.readPixels(0, 0, ...c, g.RGBA, g.UNSIGNED_BYTE, px); return sharp(Buffer.from(px), { raw: { width: c[0], height: c[1], channels: 4 } }).flip().removeAlpha() }; e.frame = () => { e.cam.updateProjectionMatrix(); e.cam.updateMatrixWorld(); return { calls: 0, tris: 0 } } }
  const view = $('view')
  const key = (c, up) => { const e = new w.KeyboardEvent(up ? 'keyup' : 'keydown', { code: c, key: c, bubbles: true, cancelable: true }); (d.activeElement || view).dispatchEvent(e); return e }
  const ptr = (type, x, y, o = {}) => view.dispatchEvent(new w.PointerEvent(type, { clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', bubbles: true, cancelable: true, ...o }))
  before = () => { q = []; view.gl?.getExtension('STACKGL_destroy_context')?.destroy(); big.clear(); blobs.clear(); delete w.oneCube; w.close() }
  return { w, d, $, view, draw, key, ptr, step, errors, ink: c => big.get(c), get one() { return w.oneCube } }
}
