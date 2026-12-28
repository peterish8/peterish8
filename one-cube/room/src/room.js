// Unpacks the baked scene and turns it into draw calls.
import * as THREE from 'three'
import MATS from '../materials.json'
import { surface, LIGHT } from './surface.js'
import { W, D, H, WINDOW, SUN, PROBE, colliders } from './layout.js'

// In the order they are packed: three to a picture
export const LAMPS = ['desk', 'bed', 'ceiling', 'floor', 'strip', 'fairy']
const V3 = a => new THREE.Vector3(...a)
const lin = h => new THREE.Color(h) // hex is sRGB, stored linear

// Pack: u32 header length, JSON header {files:{name:[offset,length]}}, then the files
export async function unpack(buf) {
  const n = new DataView(buf.buffer, buf.byteOffset, 4).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(buf.subarray(4, 4 + n)))
  const base = 4 + n, file = k => { const f = head.files[k]; if (!f) throw new Error('missing ' + k); return buf.subarray(base + f[0], base + f[0] + f[1]) }
  return { names: Object.keys(head.files), file, meta: JSON.parse(new TextDecoder().decode(await gunzip(file('scene.json.gz')))), bin: await gunzip(file('scene.bin.gz')) }
}
async function gunzip(b) {
  const s = new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))
  return new Uint8Array(await new Response(s).arrayBuffer())
}

export async function loadRoom(renderer, pack, { decode, canvas, tier, progress = () => {} }) {
  const { meta, bin } = pack, tex = {}, aniso = Math.min(tier.aniso, renderer.capabilities.getMaxAnisotropy())
  const list = pack.names.filter(k => k.endsWith('.webp') && !k.startsWith('p/'))
  let done = 0
  await Promise.all(list.map(async k => {
    const name = k.slice(0, -5), t = await decode(pack.file(k), name === 'lmA_a' ? tier.light : 0), light = /^(lm|probe|city|sky)/.test(name)
    t.flipY = false; t.wrapS = t.wrapT = light ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping
    t.colorSpace = /_c$|^prints/.test(name) ? THREE.SRGBColorSpace : THREE.NoColorSpace
    const mips = !/^(lm|probe|sky)/.test(name)
    t.generateMipmaps = mips; t.minFilter = mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter; t.magFilter = THREE.LinearFilter
    t.anisotropy = mips ? aniso : 1; t.needsUpdate = true
    tex[name] = t; progress(++done / list.length)
  }))

  // lamps is the switch for all of them; each also has its own
  const S = { closed: 0, lamps: 1, screen: 1, arcade: 1, on: Object.fromEntries(LAMPS.map(k => [k, 1])) }
  const shared = {
    uK: { value: meta.k }, uRange: { value: meta.range }, uLo: { value: V3(meta.lo) }, uHi: { value: V3(meta.hi) },
    uClosed: { value: 0 }, uTime: { value: 0 }, uSway: { value: 1 }, uMix: { value: new THREE.Vector3(0, 1, 1) },
    tEnv: { value: null }, uEnvLod: { value: 5 }, uProbe: { value: V3(PROBE) }, uBoxLo: { value: new THREE.Vector3(-W / 2 - .02, 0, -D / 2) }, uBoxHi: { value: new THREE.Vector3(W / 2, H, D / 2) },
    uRef: { value: new THREE.Vector3(1, 1, 1) }, uLamp0: { value: new THREE.Vector3(-1.80, 1.16, -1.76) }, uLamp1: { value: new THREE.Vector3(.97, .83, -1.91) }, uLamp2: { value: new THREE.Vector3(-2.23, 1.43, 1.78) },
    uOnP: { value: new THREE.Vector3(1, 1, 1) }, uOnQ: { value: new THREE.Vector3(1, 1, 1) }, uStrip: { value: V3(meta.tint.strip) }, uTube: { value: V3(meta.tint.crt) }, uArc: { value: new THREE.Vector3(.5, .7, .8) }
  }
  const pages = {}
  for (const k of 'AB') pages[k] = Object.fromEntries([...'abpqhd'].map(s => ['l' + s.toUpperCase(), { value: tex[`lm${k}_${s}`] }]))
  const SUNV = `vec3(${SUN.map(x => x.toFixed(5)).join(',')})`
  const base = { SUN: SUNV, SLAT_TOP: WINDOW.y1.toFixed(4), SLAT_GAP: ((WINDOW.y1 - WINDOW.y0 - .125) / 27).toFixed(6), SLAT_X: (-W / 2 - .035).toFixed(4) }
  const white = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); white.needsUpdate = true
  const buf = (o, T, n) => { const a = bin.byteOffset + o; return new T(bin.buffer.slice(a, a + n * T.BYTES_PER_ELEMENT)) }
  const scene = new THREE.Scene(); scene.matrixWorldAutoUpdate = false
  const live = {}, moves = {}, stickers = { value: Array.from({ length: 54 }, () => new THREE.Vector3(1, 1, 1)) }

  function geometry(g) {
    const G = new THREE.BufferGeometry(), at = (k, T, n, size, norm = true) => G.setAttribute(k, new THREE.BufferAttribute(buf(g[n], T, g.nv * size), size, norm))
    at('position', Uint16Array, 'p', 4); at('normal', Int8Array, 'n', 4); at('uv', Uint16Array, 'u', 2); at('col', Uint8Array, 'c', 4)
    if (g.l !== undefined) at('luv', Uint16Array, 'l', 2)
    if (g.x !== undefined) for (const [a, k] of [['la', 'x'], ['lb', 'y'], ['lc', 'z'], ['ls', 's'], ['lt', 't']]) at(a, Uint8Array, k, 4)
    G.setIndex(new THREE.BufferAttribute(buf(g.idx, g.i16 ? Uint16Array : Uint32Array, g.ni), 1))
    const b = new THREE.Box3(V3(g.box[0]), V3(g.box[1])); if (g.kind === 'S') { b.min.y = WINDOW.y0; b.max.y = WINDOW.y1 }
    G.boundingBox = b; G.boundingSphere = b.getBoundingSphere(new THREE.Sphere())
    return G
  }
  for (const g of meta.groups) {
    const m = MATS[g.mat], ph = meta.ph[g.mat], tag = g.kind.length > 2 ? g.kind.slice(2) : '', atlas = g.kind === 'A' || g.kind === 'B'
    const def = { ...base, ATLAS: atlas, SLAT: g.kind === 'S', STICKER: tag === 'sticker', MOVE: tag.startsWith('mv') }
    const uv = new THREE.Vector4(g.uvs[0], g.uvs[1], g.uvo[0], g.uvo[1])
    let own
    if (ph) {
      own = { tC: { value: tex[ph.key + '_c'] }, tN: { value: tex[ph.key + '_n'] }, uTint: { value: new THREE.Color(1, 1, 1) }, uMat: { value: new THREE.Vector4(1, 0, 1, ph.metal) } }
      Object.assign(def, { RELIEF: true, CUTOUT: ph.alpha, TWOSIDE: ph.alpha })
    } else {
      own = { tC: { value: m.atlas ? tex[m.atlas] : tex[m.tex + '_c'] }, tN: { value: m.detail ? tex[m.detail + '_n'] : m.tex ? tex[m.tex + '_n'] : white }, tD: { value: m.detail ? tex[m.detail + '_c'] : white }, uDetail: { value: m.detailScale || 1 },
        uTint: { value: lin(m.tint) }, uMat: { value: new THREE.Vector4(m.rough, m.coat || 0, m.relief || 0, m.metal || 0) } }
      Object.assign(def, { RELIEF: !!m.tex && m.relief > 0, DETAIL: !!m.detail, COAT: (m.coat || 0) > 0, TWOSIDE: /leaf|shade|paper|print|mustard/.test(g.mat) })
    }
    const G = geometry(g)
    if (tag && g.kind[0] === 'N' || tag === 'cat' || tag === 'brand') { live[tag] = { geometry: G, uv, box: G.boundingBox, near: meta.near[tag], uniforms: { ...shared, ...own, uUv: { value: uv }, uGlow: { value: new THREE.Vector3() } }, def }; continue }
    const mat = surface(shared, { ...own, uUv: { value: uv }, uGlow: { value: new THREE.Vector3() }, ...(atlas ? pages[g.kind] : {}), ...(def.STICKER ? { uSticker: stickers } : {}), ...(def.MOVE ? { uMove: moves[tag] ||= { value: new THREE.Matrix4() } } : {}) }, def)
    const mesh = new THREE.Mesh(G, mat); mesh.name = g.kind + ':' + g.mat; mesh.matrixAutoUpdate = false
    if (def.MOVE) mesh.frustumCulled = false
    if (tag) { if (live[tag]) live[tag].box.union(G.boundingBox); else live[tag] = { mesh, box: G.boundingBox.clone() } }
    scene.add(mesh)
  }

  // The street: everything outside is lit and hazed already
  const cg = new THREE.BufferGeometry(), nq = meta.city.nv / 4, ci = new Uint16Array(nq * 6)
  for (let i = 0; i < nq; i++) ci.set([0, 1, 2, 0, 2, 3].map(k => i * 4 + k), i * 6)
  cg.setAttribute('position', new THREE.BufferAttribute(buf(meta.city.p, Float32Array, meta.city.nv * 3), 3))
  cg.setAttribute('uv', new THREE.BufferAttribute(buf(meta.city.u, Uint16Array, meta.city.nv * 2), 2, true)); cg.setIndex(new THREE.BufferAttribute(ci, 1))
  const out = { uK: shared.uK, uRange: shared.uRange, uOut: { value: .7 } } // The eye settles between the room and the street; so does this
  const city = new THREE.Mesh(cg, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, side: THREE.DoubleSide, uniforms: { ...out, t: { value: tex.city } },
    vertexShader: 'precision highp float; in vec3 position; in vec2 uv; uniform mat4 viewMatrix, projectionMatrix; out vec2 v; void main(){ v = vec2(uv.x, 1. - uv.y); gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }',
    fragmentShader: `precision highp float; in vec2 v; uniform sampler2D t; uniform float uOut; out vec4 o; ${LIGHT} void main(){ o = vec4(dec(texture(t, v).rgb) * uOut, 1.); }` }))
  city.name = 'city'; city.frustumCulled = false; city.renderOrder = 1; scene.add(city)
  const sky = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthWrite: false, uniforms: { ...out, t: { value: tex.sky }, uInv: { value: new THREE.Matrix4() } },
    vertexShader: 'precision highp float; in vec3 position; uniform mat4 uInv; out vec3 d; void main(){ gl_Position = vec4(position.xy, 1., 1.); vec4 q = uInv * vec4(position.xy, 1., 1.); d = q.xyz / q.w; }',
    // Azimuth is measured from straight out of the window
    fragmentShader: `precision highp float; in vec3 d; uniform sampler2D t; uniform float uOut; out vec4 o; ${LIGHT} void main(){ vec3 n = normalize(d); vec2 u = vec2(atan(-n.z, -n.x) / 3.14159265 + .5, .5 - asin(n.y) / 3.14159265); o = vec4(dec(texture(t, clamp(u, .001, .999)).rgb) * uOut, 1.); }` }))
  sky.name = 'sky'; sky.frustumCulled = false; sky.renderOrder = 2; scene.add(sky)
  sky.onBeforeRender = (r, s, cam) => { sky.material.uniforms.uInv.value.copy(cam.matrixWorld).setPosition(0, 0, 0).multiply(cam.projectionMatrixInverse) }

  // Reflections: three panoramas of this room mixed like the light, then filtered by roughness
  const equi = new THREE.WebGLRenderTarget(1024, 512, { type: THREE.HalfFloatType, depthBuffer: false, wrapS: THREE.RepeatWrapping }); equi.texture.mapping = THREE.EquirectangularReflectionMapping
  const mixer = quad(`uniform sampler2D a, b, c, e; uniform vec3 m; ${LIGHT} void main(){ vec2 u = vec2(v.x, 1. - v.y); o = vec4(mix(dec(texture(a, u).rgb), dec(texture(b, u).rgb), m.x) + dec(texture(c, u).rgb) * m.y + dec(texture(e, u).rgb) * m.z, 1.); }`,
    { ...out, a: { value: tex.probe_a }, b: { value: tex.probe_b }, c: { value: tex.probe_c }, e: { value: tex.probe_d }, m: shared.uMix })
  const pmrem = new THREE.PMREMGenerator(renderer); let env = null, envAt = [NaN, NaN, NaN], seen = '', skip = 0
  // Typical light level in each group, used to judge how sheltered a point is
  const REF = [.42, .16, .16, .03], SHARE = [.18, .14, .30, .22, .06, .10], POWER = 4.2 // The lamps are baked gently and turned up here to hold their own against the sun
  function relight(force) {
    const m = shared.uMix.value; const gain = S.lamps * POWER * (1 + .7 * S.closed), w = LAMPS.map(k => gain * S.on[k]); let part = 0; LAMPS.forEach((k, i) => { part += SHARE[i] * S.on[k] })
    m.set(S.closed, gain * part, S.screen * (1 + S.closed)); shared.uClosed.value = S.closed; shared.uOnP.value.set(w[0], w[1], w[2]); shared.uOnQ.value.set(w[3], w[4], w[5])
    const r = (REF[0] + (REF[1] - REF[0]) * S.closed + REF[2] * S.lamps * part + REF[3] * S.screen); shared.uRef.value.setScalar(r)
    if (!force && envAt.every((x, i) => Math.abs(x - m.getComponent(i)) < .004)) return
    // Filtering reflections is the dearest step, so while a switch is moving it runs every fifth frame, then once it settles
    const at = m.toArray().join(), settled = at === seen; seen = at
    if (!force && !settled && skip++ % 5) return
    envAt = m.toArray()
    const was = renderer.getRenderTarget()
    renderer.setRenderTarget(equi); mixer.render(renderer)
    env = pmrem.fromEquirectangular(equi.texture, env); shared.tEnv.value = env.texture; shared.uEnvLod.value = env.texture.mipmaps.length - 1
    renderer.setRenderTarget(was)
  }
  relight(true)
  return { scene, S, moves, relight, shared, live, stickers, tex, meta, solids: colliders(meta.solids), equi, city, sky, env: () => env.texture }
}

export function quad(body, uniforms, defines) {
  const mat = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, uniforms, defines: defines || {},
    vertexShader: 'in vec3 position; out vec2 v; void main(){ v = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: 'precision highp float; precision highp int; in vec2 v; out vec4 o; ' + body.replace(/^/, '\n') })
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3))
  const mesh = new THREE.Mesh(g, mat); mesh.frustumCulled = false
  const scene = new THREE.Scene(), cam = new THREE.Camera(); scene.add(mesh)
  return { mat, uniforms, render: r => r.render(scene, cam) }
}
