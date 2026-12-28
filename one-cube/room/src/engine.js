// Everything drawn, with no page around it. The page, and the headless picture test, both drive this.
import * as THREE from 'three'
import { loadRoom, unpack } from './room.js'
import { LIGHT, surface } from './surface.js'
import { makePost } from './post.js'
import { makeScreen, TUBE } from './screen.js'
import { poster, catBadge, brandPlate, clock } from './art.js'
import { makeToys } from './toys.js'
import { lava } from './lava.js'
import { WINDOW, D, ROOM } from './layout.js'

export const TIERS = {
  // aux: dust, contact shade and shadows of moved things. mirror: size of the floor's reflection against the picture
  high: { dpr: 1.75, msaa: 4, aux: true, mirror: .5, aniso: 8, screen: 896, dust: 260, light: 0, lamp: 0 },
  medium: { dpr: 1.35, msaa: 4, aux: true, mirror: .34, aniso: 4, screen: 704, dust: 160, light: 2048, lamp: 1536 },
  low: { dpr: 1, msaa: 2, aux: false, mirror: 0, aniso: 2, screen: 512, dust: 0, light: 1536, lamp: 1024 }
}
export { unpack }
export async function makeEngine({ renderer, bytes, tier, decode, canvas, projects, logos, progress }) {
  renderer.autoClear = false; renderer.toneMapping = THREE.NoToneMapping; renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.info.autoReset = false
  const pack = bytes.meta ? bytes : await unpack(bytes), room = await loadRoom(renderer, pack, { decode, canvas, tier, progress })
  const { scene, live, shared, S } = room, post = makePost(renderer, tier), screen = makeScreen(renderer, canvas, { width: tier.screen, samples: tier.msaa })
  const cam = new THREE.PerspectiveCamera(50, 1, .04, 1400)
  const near = Object.fromEntries(Object.keys(live).map(k => [k, live[k].near]))
  const put = (tag, mat, order = 0) => { const m = new THREE.Mesh(live[tag].geometry, mat); m.matrixAutoUpdate = false; m.renderOrder = order; m.name = tag; scene.add(m); live[tag].mesh = m; return m }

  // Live surfaces share the room's vertex layout
  const VTX = `precision highp float; in vec4 position; in vec3 normal; in vec2 uv; uniform mat4 viewMatrix, projectionMatrix; uniform vec3 uLo, uHi; uniform vec4 uUv; out vec3 vP, vN; out vec2 v;
    void main(){ vP = mix(uLo, uHi, position.xyz); vN = normal; v = uv * uUv.xy + uUv.zw; gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.); }`
  const HEAD = `precision highp float; precision highp samplerCube; in vec3 vP, vN; in vec2 v; out vec4 o; uniform vec3 cameraPosition, uMix, uOnP, uOnQ, uProbe, uBoxLo, uBoxHi, uL[4]; uniform samplerCube tEnv; uniform float uEnvLod;
    vec3 env(vec3 R, float r){ vec3 t = max((uBoxHi - vP) / R, (uBoxLo - vP) / R); float k = 1. - r; return textureLod(tEnv, vP + R * max(min(t.x, min(t.y, t.z)), .02) - uProbe, uEnvLod * (1. - k * k)).rgb; }
    vec3 here(){ return mix(uL[0], uL[1], uMix.x) + uL[2] * uMix.y + uL[3] * uMix.z; }
    float fres(vec3 N, vec3 V){ return .04 + .96 * pow(1. - clamp(dot(N, V), 0., 1.), 5.); }\n`
  const L4 = (k, d) => ({ value: d.map((x, i) => new THREE.Vector3(...(near[k]?.[i] || x))) }), DEF = [[.3, .28, .26], [.1, .1, .1], [.08, .06, .04], [0, 0, 0]]
  const liveMat = (tag, body, u = {}, extra = {}) => live[tag] && put(tag, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VTX, fragmentShader: HEAD + body, uniforms: { ...shared, uUv: { value: live[tag].uv }, uL: L4(tag, DEF), ...u }, ...extra }), extra.transparent ? 5 : 0)

  // The tube
  const T = { tScreen: { value: screen.rt.texture }, tText: { value: screen.overlay }, uOn: { value: 1 }, uTime: shared.uTime, uCalm: { value: 1 }, uEye: { value: 1 }, uRes: { value: new THREE.Vector2(screen.rt.width, screen.rt.height) } }
  liveMat('crt', TUBE + `void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); vec2 w = fwidth(v); vec3 c = tube(v, max(w.x, w.y)) * step(.002, uOn);
    vec3 dead = vec3(.018, .022, .024) * here(); float f = fres(N, V); o = vec4(dead + c * (1. - f) + env(reflect(-V, N), .10) * f * .55, 1.); }`, { ...T, uL: { value: [[.5, .45, .4], [.2, .2, .2], [.2, .15, .1], [0, 0, 0]].map(a => new THREE.Vector3(...a)) } })
  const time = clock(canvas)
  liveMat('clock', 'uniform sampler2D t; void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); float f = fres(N, V); vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb; o = vec4(c * 1.15 + env(reflect(-V, N), .12) * f * .5, 1.); }', { t: { value: time } })
  liveMat('led', 'uniform float uOn; void main(){ o = vec4(mix(vec3(.05, .09, .07), vec3(.35, 2.6, 1.5), uOn), 1.); }', { uOn: T.uOn })
  const art = poster(canvas, projects, logos), hover = { value: 0 }
  liveMat('art', `uniform sampler2D t; uniform float uHover; void main(){ vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb; vec3 L = here(); L += vec3(.20, .14, .083) * uMix.y * pow(v.y, 1.6) + .16 * uHover; vec2 e = min(v, 1. - v) * vec2(594., 774.) / 14.; L *= .72 + .28 * smoothstep(0., 1., min(e.x, e.y)); o = vec4(c * L, 1.); }`, { t: { value: art }, uHover: hover })
  liveMat('glass', 'void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); o = vec4(env(reflect(-V, N), .06) * fres(N, V) * .8, 1.); }', {}, { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })
  // Small clear things: a jar, a vase, a glass. Tinted a little by their colour, darker and more mirror-like at the edge
  liveMat('glassy', 'uniform vec3 uClear; void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); if (!gl_FrontFacing) N = -N; float nv = clamp(dot(N, V), 0., 1.), e = pow(1. - nv, 2.5), f = fres(N, V); vec3 c = env(reflect(-V, N), .04) * f + env(refract(-V, N, .74), .25) * uClear * (.05 + .28 * e); o = vec4(gl_FrontFacing ? c : c * .5, .05 + .42 * e); }', { uClear: { value: new THREE.Vector3(.80, .92, .88) } }, { transparent: true, premultipliedAlpha: true, depthWrite: false, side: THREE.DoubleSide })
  const wax = live.lava && lava(live.lava.geometry, shared.uLo.value, shared.uHi.value, live.lava.box); if (wax) liveMat('lava', wax.body, wax.uniforms); S.lava = 1 // S.lava = 0 switches it off
  for (const [tag, tex] of [['cat', catBadge(canvas)], ['brand', brandPlate(canvas)]]) {
    const l = live[tag]; put(tag, surface(shared, { ...l.uniforms, tC: { value: tex }, uTint: { value: new THREE.Color(1, 1, 1) }, uMat: { value: new THREE.Vector4(.6, 0, 0, 0) } }, { ...l.def, ATLAS: false, RELIEF: false, DECAL: true, TWOSIDE: false }), 4)
  }
  // Window glass: only its reflection is visible from inside
  const pane = new THREE.PlaneGeometry(WINDOW.z1 - WINDOW.z0 - .1, WINDOW.y1 - WINDOW.y0 - .1); pane.rotateY(Math.PI / 2); pane.translate(WINDOW.x - .115, (WINDOW.y0 + WINDOW.y1) / 2, (WINDOW.z0 + WINDOW.z1) / 2)
  const glass = new THREE.Mesh(pane, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { ...shared, uL: L4('x', DEF) },
    vertexShader: 'precision highp float; in vec3 position; uniform mat4 viewMatrix, projectionMatrix; out vec3 vP, vN; out vec2 v; void main(){ v = vec2(0.); vP = position; vN = vec3(1., 0., 0.); gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }',
    fragmentShader: HEAD + 'void main(){ vec3 N = vec3(1., 0., 0.), V = normalize(cameraPosition - vP); vec3 R = reflect(-V, N); o = vec4(env(R, .04) * fres(N, V) * .8, 1.); }' }))
  glass.matrixAutoUpdate = false; glass.renderOrder = 5; scene.add(glass)
  // Dust that only shows inside the sunbeam
  let dust
  if (tier.dust) {
    const n = tier.dust, a = new Float32Array(n * 3); let s = 9; const r = () => (s = s * 16807 % 2147483647) / 2147483647
    for (let i = 0; i < n; i++) a.set([-2.3 + r() * 4, .2 + r() * 2.1, -1.95 + r() * 2.6], i * 3)
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(a, 3)); const s_ = post.S
    dust = new THREE.Points(g, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uTime: shared.uTime, uClosed: shared.uClosed, uPx: { value: 1 } },
      vertexShader: `precision highp float; in vec3 position; uniform mat4 viewMatrix, projectionMatrix; uniform float uTime, uClosed, uPx; out float a; const vec3 s = vec3(${s_ ? '' : ''}${sunVec()});
        void main(){ vec3 p = position + vec3(sin(uTime * .11 + position.y * 9.), sin(uTime * .07 + position.z * 7.), cos(uTime * .09 + position.x * 5.)) * .16; vec3 q = p - s * ((p.x - ${WINDOW.x.toFixed(2)}) / s.x);
        a = step(${(WINDOW.y0 + .06).toFixed(2)}, q.y) * step(q.y, ${(WINDOW.y1 - .15).toFixed(2)}) * step(${(WINDOW.z0 + .06).toFixed(2)}, q.z) * step(q.z, ${(WINDOW.z1 - .06).toFixed(2)}) * (1. - uClosed); vec4 e = viewMatrix * vec4(p, 1.); a *= smoothstep(.15, .5, -e.z) * smoothstep(4.5, 1., -e.z); gl_Position = projectionMatrix * e; gl_PointSize = clamp(uPx * .0026 / -e.z, 1., 3.5); }`,
      fragmentShader: 'precision highp float; in float a; out vec4 o; void main(){ vec2 p = gl_PointCoord * 2. - 1.; o = vec4(vec3(1., .74, .46) * .13 * a * max(0., 1. - dot(p, p)), 1.); }' }))
    dust.frustumCulled = false; dust.matrixAutoUpdate = false; dust.renderOrder = 6; scene.add(dust)
  }
  function sunVec() { const e = 18.5 * Math.PI / 180, a = 17 * Math.PI / 180; return [Math.cos(e) * Math.cos(a), -Math.sin(e), -Math.cos(e) * Math.sin(a)].map(x => x.toFixed(5)).join(',') }

  const box = t => { const b = live[t].box; return { min: b.min.toArray(), max: b.max.toArray() } }, grow = (b, k) => ({ min: b.min.map(x => x - k), max: b.max.map(x => x + k) })
  const toys = makeToys({ canvas, room, live, liveMat, meta: room.meta, S, T })
  const things = [
    { name: 'frame', title: 'Selected work', group: 'Look closer', label: 'See selected work', ...grow(box('art'), .035), ignore: ['deskLegs'] },
    { name: 'screen', title: 'Computer and cube', group: 'Play', label: 'Use the cube', ...grow(box('crt'), .05), ignore: ['computer', 'desk'] },
    { name: 'blinds', title: 'Blinds', group: 'Lights', state: () => S.closed > .5, label: () => S.closed > .5 ? 'Raise the blinds' : 'Lower the blinds', min: [WINDOW.x - .16, WINDOW.y0, WINDOW.z0], max: [WINDOW.x + .02, WINDOW.y1, WINDOW.z1], ignore: ['radiator', 'curtain'] },
    { name: 'cube', title: 'Desk cube', group: 'Play', twin: true, label: 'Turn the desk cube', min: [-.985, .745, -1.84], max: [-.905, .81, -1.76], ignore: ['desk'] },
    ...toys.things
  ]
  const color = ['#e92722', '#fffef9', '#00b56a', '#ff7011', '#ffdb16', '#176aed'].map(h => { const c = new THREE.Color().setStyle(h, THREE.LinearSRGBColorSpace); return new THREE.Vector3(c.r, c.g, c.b) })
  toys.update(0, { calm: true, dir: null, now: 0, seen: false })
  await room.warm(cam, post.main)
  let exposure = 1, at = -9; const shared_eye = new THREE.Vector3(), KEY = .23
  return {
    room, scene, cam, toys, screen, post, liveMat, things, live, hover, T, S, tier,
    solids: room.solids, near,
    stick(cube) { cube.slots().forEach((f, i) => room.stickers.value[i].copy(color[f])) },
    size(w, h) { post.size(w, h); cam.aspect = w / h; if (dust) dust.material.uniforms.uPx.value = h * 1.2 },
    frame(t, target) {
      shared.uTime.value = t; time.tick(new Date(), toys.s.h12); post.F.uSeed.value = t * 60 % 97; post.S.uFrame.value = Math.floor(t * 60) % 64; post.S.uClosed.value = S.closed
      cam.updateMatrixWorld(); cam.updateProjectionMatrix()
      const dt = t - at, cut = !(dt > 0 && dt < 1), eye = shared_eye.setFromMatrixPosition(cam.matrixWorld); at = t
      T.uEye.value = Math.pow(exposure, .9); wax?.step(cut ? 0 : dt, S.lava, T.uEye.value); room.relight(); room.settle(post.S, eye); screen.render(room.env())
      renderer.info.reset(); room.mirror(cam, post.main.width, post.main.height); renderer.setRenderTarget(post.main); renderer.setClearColor(0, 1); renderer.clear(); room.draw(cam)
      const stats = { calls: renderer.info.render.calls, tris: renderer.info.render.triangles }
      // Eyes adjust to how bright the view is, about two thirds of the way, slower into the dark than into the light
      post.finish(cam, target, level => {
        const want = Math.max(.62, Math.min(2.6, 1.0 * Math.pow(KEY / level, .62))); return exposure = cut ? want : exposure + (want - exposure) * (1 - Math.exp(-(want < exposure ? 3 : 1.5) * dt))
      }, cut)
      stats.passes = post.passes; return stats
    }
  }
}
export { PLACES } from './toys.js'
export { quad } from './room.js'
export { lava } from './lava.js'
export { WebGLRenderer, WebGLRenderTarget, HalfFloatType, Texture, LatheGeometry, Vector2, Vector4, Box3, BufferGeometry, BufferAttribute, Matrix4, Sphere, Vector3 } from 'three'
