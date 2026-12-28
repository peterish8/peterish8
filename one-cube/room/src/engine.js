// Everything drawn, with no page around it. The page, and the headless picture test, both drive this.
//
// eng.pick(what, amount)   a gentle lift and rim on the thing being looked at. what: the name of a piece ('mvMug', 'cat'),
//                          a list of names, or any entry of eng.things (or a box { min: [x, y, z], max: [x, y, z] }).
//                          Moving pieces light up exactly, wherever they are; other things by their box. amount 0..1 (1 if left out).
//                          It fades in and out by itself and breathes slowly; with T.uCalm.value = 0 it neither fades nor
//                          breathes. eng.pick(null) ends it. Call it only when the thing changes; it costs nothing at rest.
// picture(tag, texture, opt) puts a painted picture on a piece that is lit like the rest of the room, for live='art', 'logos'
//                          or 'gallery'. opt.glass 0..1 lays glass over it, opt.rough is the paper's roughness.
import * as THREE from 'three'
import { loadRoom, unpack } from './room.js'
import { surface } from './surface.js'
import { makePost } from './post.js'
import { makeScreen, TUBE } from './screen.js'
import { poster, catBadge, brandPlate, clock } from './art.js'
import { makeToys, COUNTED } from './toys.js'
import { lava } from './lava.js'
import { glows, lines } from './glow.js'
import { logoSheet } from './logos.js'
import { gallery } from './gallery.js'
import { SUN, WINDOW } from './layout.js'

export const TIERS = {
  // aux: dust, contact shade and shadows of moved things. mirror: size of the floor's reflection against the picture
  high: { dpr: 1.75, msaa: 4, aux: true, mirror: 0.5, aniso: 8, screen: 896, dust: 260, light: 0, lamp: 0 },
  medium: { dpr: 1.35, msaa: 4, aux: true, mirror: 0.34, aniso: 4, screen: 704, dust: 160, light: 2048, lamp: 1536 },
  low: { dpr: 1, msaa: 2, aux: false, mirror: 0, aniso: 2, screen: 512, dust: 0, light: 1536, lamp: 1024 }
}
const BLIND = [WINDOW.x - 0.075, WINDOW.x + 0.01] // the slats hang just inside the wall
export { unpack }
export async function makeEngine({ renderer, bytes, tier, decode, canvas, projects, logos, progress }) {
  renderer.autoClear = false
  renderer.toneMapping = THREE.NoToneMapping
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace
  renderer.info.autoReset = false
  const pack = bytes.meta ? bytes : await unpack(bytes),
    room = await loadRoom(renderer, pack, { decode, canvas, tier, progress })
  const { scene, live, shared, S } = room,
    post = makePost(renderer, tier),
    screen = makeScreen(renderer, canvas, { width: tier.screen, samples: tier.msaa })
  const cam = new THREE.PerspectiveCamera(50, 1, 0.04, 1400)
  const near = Object.fromEntries(Object.keys(live).map(k => [k, live[k].near]))
  const put = (tag, mat, order = 0) => {
    if (live[tag].mesh) return live[tag].mesh
    const m = new THREE.Mesh(live[tag].geometry, mat)
    m.matrixAutoUpdate = false
    m.renderOrder = order
    m.name = tag
    scene.add(m)
    live[tag].mesh = m
    return m
  }

  // Live surfaces share the room's vertex layout
  const VTX = `precision highp float;
    in vec4 position;
    in vec3 normal;
    in vec2 uv;
    uniform mat4 viewMatrix, projectionMatrix;
    uniform vec3 uLo, uHi;
    uniform vec4 uUv;
    out vec3 vP, vN;
    out vec2 v;
    void main(){
      vP = mix(uLo, uHi, position.xyz);
      vN = normal;
      v = uv * uUv.xy + uUv.zw;
      gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.);
    }`
  const HEAD = `precision highp float;
    precision highp samplerCube;
    in vec3 vP, vN;
    in vec2 v;
    out vec4 o;
    uniform vec3 cameraPosition, uMix, uOnP, uOnQ, uProbe, uBoxLo, uBoxHi, uL[4];
    uniform samplerCube tEnv;
    uniform float uEnvLod;
    vec3 env(vec3 R, float r){
      vec3 t = max((uBoxHi - vP) / R, (uBoxLo - vP) / R);
      float k = 1. - r;
      return textureLod(tEnv, vP + R * max(min(t.x, min(t.y, t.z)), .02) - uProbe, uEnvLod * (1. - k * k)).rgb;
    }
    vec3 here(){ return mix(uL[0], uL[1], uMix.x) + uL[2] * uMix.y + uL[3] * uMix.z; }
    float fres(vec3 N, vec3 V){ return .04 + .96 * pow(1. - clamp(dot(N, V), 0., 1.), 5.); }\n`
  const L4 = (k, d) => ({ value: d.map((x, i) => new THREE.Vector3(...(near[k]?.[i] || x))) }),
    DEF = [
      [0.3, 0.28, 0.26],
      [0.1, 0.1, 0.1],
      [0.08, 0.06, 0.04],
      [0, 0, 0]
    ]
  const liveMat = (tag, body, u = {}, extra = {}) =>
    live[tag] &&
    put(
      tag,
      new THREE.RawShaderMaterial({
        glslVersion: THREE.GLSL3,
        vertexShader: VTX,
        fragmentShader: HEAD + body,
        uniforms: { ...shared, uUv: { value: live[tag].uv }, uL: L4(tag, DEF), ...u },
        ...extra
      }),
      extra.transparent ? 5 : 0
    )

  // The tube
  const T = {
    tScreen: { value: screen.rt.texture },
    tText: { value: screen.overlay },
    uOn: { value: 1 },
    uTime: shared.uTime,
    uCalm: { value: 1 },
    uEye: shared.uEye,
    uRes: { value: new THREE.Vector2(screen.rt.width, screen.rt.height) }
  }
  liveMat(
    'crt',
    TUBE +
      `void main(){
          vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
          vec2 w = fwidth(v);
          vec3 c = tube(v, max(w.x, w.y)) * step(.002, uOn);
    vec3 dead = vec3(.018, .022, .024) * here();
    float f = fres(N, V);
    o = vec4(dead + c * (1. - f) + env(reflect(-V, N), .10) * f * .55, 1.);
    }`,
    {
      ...T,
      uL: {
        value: [
          [0.5, 0.45, 0.4],
          [0.2, 0.2, 0.2],
          [0.2, 0.15, 0.1],
          [0, 0, 0]
        ].map(a => new THREE.Vector3(...a))
      }
    }
  )
  const time = clock(canvas)
  liveMat(
    'clock',
    `
      uniform sampler2D t;
      void main(){
        vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
        float f = fres(N, V);
        vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb;
        o = vec4(c * 1.15 + env(reflect(-V, N), .12) * f * .5, 1.);
      }
    `,
    { t: { value: time } }
  )
  liveMat('led', 'uniform float uOn; void main(){ o = vec4(mix(vec3(.05, .09, .07), vec3(.35, 2.6, 1.5), uOn), 1.); }', { uOn: T.uOn })
  const painted = {}
  function picture(tag, texture, { glass = 0, rough = 0.7 } = {}) {
    const l = live[tag]
    if (!l || !texture) return
    const u = (painted[tag] = {
      ...l.uniforms,
      tC: { value: texture },
      uTint: { value: new THREE.Color(1, 1, 1) },
      uMat: { value: new THREE.Vector4(rough, glass, 0, 0) },
      uGloss: { value: new THREE.Vector2(0.045, 0) },
      uGlow: { value: new THREE.Vector3() },
      uMine: { value: 0 }
    })
    return put(tag, surface(shared, u, { ...l.def, RELIEF: false, DETAIL: false, FABRIC: false, COAT: glass > 0, TWOSIDE: false }))
  }
  picture('art', poster(canvas, projects, logos), { rough: 0.8 })
  picture('logos', logoSheet(canvas, projects, logos), { glass: 0.8 })
  // The poster wall
  const wall = gallery(room)
  if (wall) liveMat('gallery', wall.body, wall.uniforms, wall.extra)
  const hover = {
    get value() {
      return painted.art?.uGlow.value.x / 0.16 || 0
    },
    set value(v) {
      painted.art?.uGlow.value.setScalar(v * 0.16)
    }
  }
  glows(liveMat, T.uEye)
  const tape = lines(shared, room.meta.lamps, T.uEye, room.meta.near.ledStrip)
  if (tape) scene.add(tape)
  liveMat(
    'glass',
    'void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); o = vec4(env(reflect(-V, N), .06) * fres(N, V) * .8, 1.); }',
    {},
    { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }
  )
  // Small clear things: a jar, a vase, a glass. Tinted a little by their colour, darker and more mirror-like at the edge
  liveMat(
    'glassy',
    `
      uniform vec3 uClear;
      void main(){
        vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
        if (!gl_FrontFacing) N = -N;
        float nv = clamp(dot(N, V), 0., 1.), e = pow(1. - nv, 2.5), f = fres(N, V);
        vec3 c = env(reflect(-V, N), .04) * f + env(refract(-V, N, .74), .25) * uClear * (.05 + .28 * e);
        o = vec4(gl_FrontFacing ? c : c * .5, .05 + .42 * e);
      }
    `,
    { uClear: { value: new THREE.Vector3(0.8, 0.92, 0.88) } },
    { transparent: true, premultipliedAlpha: true, depthWrite: false, side: THREE.DoubleSide }
  )
  const wax = live.lava && lava(live.lava.geometry, shared.uLo.value, shared.uHi.value, live.lava.box)
  if (wax) liveMat('lava', wax.body, wax.uniforms)
  S.lava = 1 // S.lava = 0 switches it off
  for (const [tag, tex] of [
    ['cat', catBadge(canvas)],
    ['brand', brandPlate(canvas)]
  ]) {
    const l = live[tag]
    put(
      tag,
      surface(
        shared,
        {
          ...l.uniforms,
          tC: { value: tex },
          uTint: { value: new THREE.Color(1, 1, 1) },
          uMat: { value: new THREE.Vector4(0.6, 0, 0, 0) },
          uMine: { value: 0 }
        },
        { ...l.def, ATLAS: false, RELIEF: false, DECAL: true, TWOSIDE: false }
      ),
      4
    )
  }
  // Window glass: only its reflection is visible from inside. Two panes a finger apart, never quite parallel, so the lit room hangs in it twice
  const pane = new THREE.PlaneGeometry(WINDOW.z1 - WINDOW.z0 - 0.1, WINDOW.y1 - WINDOW.y0 - 0.1)
  pane.rotateY(Math.PI / 2)
  pane.translate(WINDOW.x - 0.115, (WINDOW.y0 + WINDOW.y1) / 2, (WINDOW.z0 + WINDOW.z1) / 2)
  const glass = new THREE.Mesh(
    pane,
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { ...shared, uL: L4('x', DEF) },
      vertexShader: `
          precision highp float;
          in vec3 position;
          uniform mat4 viewMatrix, projectionMatrix;
          out vec3 vP, vN;
          out vec2 v;
          void main(){
            v = vec2(0.);
            vP = position;
            vN = vec3(1., 0., 0.);
            gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.);
          }
        `,
      fragmentShader:
        HEAD +
        `
          void main(){
            vec3 N = vec3(1., 0., 0.), V = normalize(cameraPosition - vP);
            o = vec4((env(reflect(-V, normalize(N + vec3(0., .004, .003))), .05) + env(reflect(-V, normalize(N - vec3(0., .006, .005))), .07)) * fres(N, V) * 1.6, 1.);
          }
        `
    })
  )
  glass.matrixAutoUpdate = false
  glass.renderOrder = 5
  scene.add(glass)
  // Dust that only shows inside the sunbeam
  let dust
  if (tier.dust) {
    const n = tier.dust,
      a = new Float32Array(n * 3)
    let s = 9
    const r = () => (s = (s * 16807) % 2147483647) / 2147483647
    for (let i = 0; i < n; i++) a.set([-2.3 + r() * 4, 0.2 + r() * 2.1, -1.95 + r() * 2.6], i * 3)
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.BufferAttribute(a, 3))
    dust = new THREE.Points(
      g,
      new THREE.RawShaderMaterial({
        glslVersion: THREE.GLSL3,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: { uTime: shared.uTime, uClosed: shared.uClosed, uPx: { value: 1 } },
        vertexShader: `precision highp float;
          in vec3 position;
          uniform mat4 viewMatrix, projectionMatrix;
          uniform float uTime, uClosed, uPx;
          out float a;
          const vec3 s = vec3(${SUN.map(x => x.toFixed(5)).join()});
        void main(){
          vec3 p = position + vec3(sin(uTime * .11 + position.y * 9.), sin(uTime * .07 + position.z * 7.), cos(uTime * .09 + position.x * 5.)) * .16;
          vec3 q = p - s * ((p.x - ${WINDOW.x.toFixed(2)}) / s.x);
        a = step(${(WINDOW.y0 + 0.06).toFixed(2)}, q.y) * step(q.y, ${(WINDOW.y1 - 0.15).toFixed(2)}) * step(${(WINDOW.z0 + 0.06).toFixed(2)}, q.z) * step(q.z, ${(WINDOW.z1 - 0.06).toFixed(2)}) * (1. - uClosed);
        vec4 e = viewMatrix * vec4(p, 1.);
        a *= smoothstep(.15, .5, -e.z) * smoothstep(4.5, 1., -e.z);
        gl_Position = projectionMatrix * e;
        gl_PointSize = clamp(uPx * .0026 / -e.z, 1., 3.5);
        }`,
        fragmentShader: `
            precision highp float;
            in float a;
            out vec4 o;
            void main(){
              vec2 p = gl_PointCoord * 2. - 1.;
              o = vec4(vec3(1., .74, .46) * .13 * a * max(0., 1. - dot(p, p)), 1.);
            }
          `
      })
    )
    dust.frustumCulled = false
    dust.matrixAutoUpdate = false
    dust.renderOrder = 6
    scene.add(dust)
  }

  const box = t => {
      const b = live[t].box
      return { min: b.min.toArray(), max: b.max.toArray() }
    },
    grow = (b, k) => ({ min: b.min.map(x => x - k), max: b.max.map(x => x + k) })
  const toys = makeToys({ canvas, room, live, liveMat, meta: room.meta, S, T })
  const things = [
    {
      name: 'frame',
      title: 'Selected work',
      group: 'Look closer',
      label: 'See selected work',
      ...grow(box('art'), 0.035),
      ignore: ['deskLegs']
    },
    {
      name: 'screen',
      title: 'Computer and cube',
      group: 'Play',
      label: 'Use the cube',
      ...grow(box('crt'), 0.05),
      ignore: ['computer', 'desk']
    },
    {
      name: 'blinds',
      title: 'Blinds',
      group: 'Lights',
      state: () => S.closed > 0.5,
      label: () => (S.closed > 0.5 ? 'Raise the blinds' : 'Lower the blinds'),
      // Only the blind itself: the bundle at the top while it is up, all of it once it is down. The rest of the window is the view
      get min() {
        return [BLIND[0], S.closed > 0.25 ? WINDOW.y0 : WINDOW.y1 - 0.24, WINDOW.z0]
      },
      max: [BLIND[1], WINDOW.y1, WINDOW.z1],
      ignore: ['radiator', 'curtain']
    },
    {
      name: 'cube',
      title: 'Desk cube',
      group: 'Play',
      twin: true,
      label: 'Turn the desk cube',
      min: [-0.985, 0.745, -1.84],
      max: [-0.905, 0.81, -1.76],
      ignore: ['desk']
    },
    ...toys.things
  ]
  // The thing being looked at
  const aim = { now: 0, want: 0, box: null },
    made = Object.fromEntries(COUNTED.map(c => [c.name, c.needs]))
  function pick(what, amount = 1) {
    wall?.look(/^piece:/.test(what?.name || '') ? what.name.slice(6) : null)
    const named = typeof what === 'string' ? [what] : Array.isArray(what) ? what : what ? what.tags || made[what.name] || [] : [],
      tags = named.filter(t =>
        scene.children.some(
          m => (m.userData.tag || m.name) === t && m.material?.uniforms?.uMine && m.material.uniforms.uMine !== shared.uMine
        )
      ),
      box = !tags.length && what?.min ? what : null
    if (!tags.length && !box) {
      aim.want = 0
      return
    }
    aim.want = amount
    aim.now *= 0.3
    aim.box = box
    if (!box) {
      shared.uPickLo.value.setScalar(9)
      shared.uPickHi.value.setScalar(-9)
    }
    for (const m of scene.children) {
      const u = m.material?.uniforms
      if (u?.uMine && u.uMine !== shared.uMine) u.uMine.value = tags.includes(m.userData.tag || m.name) ? 1 : 0
    }
    room.looked.clear()
    for (const t of tags) room.looked.add(t)
  }
  function look(t, dt) {
    const calm = T.uCalm.value < 0.5
    aim.now += (aim.want - aim.now) * (calm ? 1 : 1 - Math.exp(-(aim.want ? 11 : 7) * dt))
    if (aim.now < 0.004 && !aim.want) {
      aim.now = 0
      room.looked.clear()
    }
    let size = 0
    if (aim.box) {
      shared.uPickLo.value.set(...aim.box.min)
      shared.uPickHi.value.set(...aim.box.max)
      size = shared.uPickLo.value.distanceTo(shared.uPickHi.value)
    } // read each time: a carried thing takes its box along
    shared.uPick.value.set((aim.now / Math.max(1, size * 0.75)) * (calm ? 1 : 0.86 + 0.14 * Math.sin(t * 2.6)), 0.62 / exposure, 0)
  }
  const color = ['#e92722', '#fffef9', '#00b56a', '#ff7011', '#ffdb16', '#176aed'].map(h => {
    const c = new THREE.Color().setStyle(h, THREE.LinearSRGBColorSpace)
    return new THREE.Vector3(c.r, c.g, c.b)
  })
  toys.update(0, { calm: true, dir: null, now: 0, seen: false })
  await room.warm(cam, post.main)
  let exposure = 1,
    at = -9
  const shared_eye = new THREE.Vector3(),
    KEY = 0.26
  return {
    room,
    scene,
    cam,
    toys,
    screen,
    post,
    liveMat,
    picture,
    pick,
    things,
    live,
    hover,
    T,
    S,
    tier,
    solids: room.solids,
    near,
    // Give up finer passes on a slow machine: src/pace.js says when
    ease(level) {
      room.ease(level)
      post.ease(level)
      if (dust) dust.visible = level < 2
    },
    stick(cube) {
      cube.slots().forEach((f, i) => room.stickers.value[i].copy(color[f]))
    },
    size(w, h) {
      post.size(w, h)
      cam.aspect = w / h
      tape?.userData.size.set(w, h)
      if (dust) dust.material.uniforms.uPx.value = h * 1.2
    },
    frame(t, target) {
      shared.uTime.value = t
      time.tick(new Date(), toys.s.h12)
      post.F.uSeed.value = (t * 60) % 97
      post.S.uFrame.value = Math.floor(t * 60) % 64
      post.S.uClosed.value = S.closed
      cam.updateMatrixWorld()
      cam.updateProjectionMatrix()
      const dt = t - at,
        cut = !(dt > 0 && dt < 1),
        eye = shared_eye.setFromMatrixPosition(cam.matrixWorld)
      at = t
      T.uEye.value = Math.pow(exposure, 0.9)
      look(t, cut ? 1 : dt)
      wall?.tick(cut ? 0 : dt, T.uCalm.value < 0.5)
      wax?.step(cut ? 0 : dt, S.lava, T.uEye.value)
      room.relight()
      room.settle(post.S, eye)
      screen.render(room.env())
      renderer.info.reset()
      room.mirror(cam, post.main.width, post.main.height)
      renderer.setRenderTarget(post.main)
      renderer.setClearColor(0, 1)
      renderer.clear()
      room.draw(cam)
      const stats = { calls: renderer.info.render.calls, tris: renderer.info.render.triangles }
      // Eyes adjust to how bright the view is, about two thirds of the way, slower into the dark than into the light
      post.finish(
        cam,
        target,
        level => {
          const want = Math.max(0.62, Math.min(3.6, 1.0 * Math.pow(KEY / level, 0.62)))
          return (exposure = cut ? want : exposure + (want - exposure) * (1 - Math.exp(-(want < exposure ? 3 : 1.5) * dt)))
        },
        cut
      )
      stats.passes = post.passes
      return stats
    }
  }
}
export { quad } from './room.js'
export { lava } from './lava.js'
export {
  WebGLRenderer,
  WebGLRenderTarget,
  HalfFloatType,
  Texture,
  LatheGeometry,
  Vector2,
  Vector4,
  Box3,
  BufferGeometry,
  BufferAttribute,
  Matrix4,
  Sphere,
  Vector3
} from 'three'
