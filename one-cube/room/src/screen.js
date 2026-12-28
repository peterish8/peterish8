// What the computer shows: the cube, drawn into a texture, then seen through old glass.
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import { AXIS, RIGHT, UP, COLORS, FACES, dot, rot } from './cube.js'
const FONT = 'ibm-plex-sans, "IBM Plex Sans", Arial, sans-serif'
export const FRONT_ON = [[-Math.PI / 2, 0], [0, Math.PI / 2], [0, 0], [Math.PI / 2, 0], [0, -Math.PI / 2], [Math.PI, 0]]
export const REST = [-.66, .49]

function tile() {
  const s = .425, r = .10, sh = new THREE.Shape()
  sh.moveTo(-s + r, -s); sh.lineTo(s - r, -s); sh.quadraticCurveTo(s, -s, s, -s + r); sh.lineTo(s, s - r); sh.quadraticCurveTo(s, s, s - r, s); sh.lineTo(-s + r, s); sh.quadraticCurveTo(-s, s, -s, s - r); sh.lineTo(-s, -s + r); sh.quadraticCurveTo(-s, -s, -s + r, -s)
  return new THREE.ExtrudeGeometry(sh, { depth: .006, bevelThickness: .014, bevelSize: .014, bevelSegments: 2, curveSegments: 5 })
}
export function makeScreen(renderer, canvas, { width, samples }) {
  const height = Math.round(width * .22 / .292)
  const rt = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples }), scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(26, width / height, 1, 40)
  rt.texture.generateMipmaps = true; rt.texture.minFilter = THREE.LinearMipmapLinearFilter; rt.texture.anisotropy = 4
  cam.position.set(0, .1, 13.2)
  const body = new THREE.InstancedMesh(new RoundedBoxGeometry(.985, .985, .985, 3, .085), new THREE.MeshPhysicalMaterial({ color: '#0b0c10', roughness: .42, clearcoat: .3, clearcoatRoughness: .3 }), 27)
  const tiles = new THREE.InstancedMesh(tile(), new THREE.MeshPhysicalMaterial({ roughness: .34, clearcoat: .6, clearcoatRoughness: .16 }), 54)
  for (const m of [body, tiles]) { m.frustumCulled = false; scene.add(m) }
  const key = new THREE.DirectionalLight('#fff1dc', 2.5); key.position.set(-3, 5, 7); scene.add(key)
  const rim = new THREE.DirectionalLight('#7db4ff', 1.6); rim.position.set(6, -1, 3); scene.add(rim, new THREE.HemisphereLight('#dfe9ff', '#33406e', 1.5))
  scene.environmentIntensity = .55
  const back = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ depthWrite: false, depthTest: false, uniforms: { uBeat: { value: 0 } },
    vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 1., 1.); }',
    fragmentShader: 'varying vec2 v; uniform float uBeat; void main(){ vec2 p = (v - vec2(.5, .52)) * vec2(1.25, 1.); float d = length(p); vec3 c = mix(vec3(.085, .20, .98), vec3(.016, .030, .30), smoothstep(.05, .74, d)); c += vec3(.05, .12, .5) * uBeat * exp(-d * 4.); vec2 s = (v - vec2(.5, .165)) * vec2(1.6, 9.); c *= 1. - .62 * exp(-dot(s, s) * 3.4); gl_FragColor = vec4(c, 1.); }' }))
  back.frustumCulled = false; back.renderOrder = -1; scene.add(back)
  const over = canvas(1024, Math.round(1024 * .22 / .292)), o = over.getContext('2d'), ot = new THREE.CanvasTexture(over); ot.colorSpace = THREE.SRGBColorSpace
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), S = new THREE.Vector3(1, 1, 1), P = new THREE.Vector3(), B = new THREE.Matrix4(), T = new THREE.Vector3(), col = COLORS.map(c => new THREE.Color(c))
  const v3 = a => new THREE.Vector3(a[0], a[1], a[2])
  let label = '', lines = ''
  const api = {
    rt, overlay: ot, yaw: REST[0], pitch: REST[1], flat: false, dirty: true, beat: 0,
    // stickers, plus the layer that is part-way through a turn
    draw(cube, turning) {
      Q.setFromEuler(new THREE.Euler(api.pitch, api.yaw, 0, 'XYZ')); const R = new THREE.Matrix4().makeRotationFromQuaternion(Q), L = new THREE.Matrix4()
      if (turning) L.makeRotationAxis(v3(turning.axis), turning.angle)
      let i = 0
      for (let x = -1; x <= 1; x++) for (let y = -1; y <= 1; y++) for (let z = -1; z <= 1; z++) {
        M.copy(R); if (turning && dot([x, y, z], turning.axis) === 1) M.multiply(L); body.setMatrixAt(i++, M.multiply(B.makeTranslation(x, y, z)))
      }
      cube.stickers.forEach((s, j) => {
        const f = AXIS.findIndex(a => dot(a, s.n) === 1); M.copy(R); if (turning && dot(s.p, turning.axis) === 1) M.multiply(L)
        B.makeBasis(v3(RIGHT[f]), v3(UP[f]), v3(s.n)); P.set(...s.p).addScaledVector(T.set(...s.n), .492); B.setPosition(P); tiles.setMatrixAt(j, M.multiply(B)); tiles.setColorAt(j, col[s.f])
      })
      body.instanceMatrix.needsUpdate = tiles.instanceMatrix.needsUpdate = tiles.instanceColor.needsUpdate = true; body.visible = tiles.visible = !api.flat; api.dirty = true
    },
    text(cube, caption, moves) {
      const sig = caption + '|' + moves + '|' + api.flat + (api.flat ? cube.slots().join('') : ''); if (sig === lines) return; lines = sig
      const w = over.width, h = over.height; o.clearRect(0, 0, w, h); o.textBaseline = 'alphabetic'
      o.fillStyle = '#e9f0ff'; o.font = `500 34px ${FONT}`; o.fillText('One Cube', 62, 82); o.textAlign = 'right'; o.fillStyle = '#a9c1ff'; o.fillText(moves, w - 62, 82)
      o.textAlign = 'center'; o.fillStyle = '#f4f7ff'; o.font = `450 36px ${FONT}`; o.fillText(caption, w / 2, h - 52); o.textAlign = 'left'
      if (api.flat) {
        const u = 57, g = 5, X = (w - 12 * u - 3 * 18) / 2, Y = 118, at = { 1: [1, 0], 3: [0, 1], 2: [1, 1], 0: [2, 1], 5: [3, 1], 4: [1, 2] }
        for (const f in at) { const [a, b] = at[f], x = X + a * (3 * u + 18), y = Y + b * (3 * u + 14)
          cube.face(+f).forEach((k, i) => { o.fillStyle = COLORS[k]; o.beginPath(); o.roundRect(x + (i % 3) * u, y + Math.floor(i / 3) * u, u - g, u - g, 9); o.fill() })
          o.fillStyle = '#c9d7ff'; o.font = `450 27px ${FONT}`; if (b !== 1 || a !== 1) { o.textAlign = b === 1 ? 'center' : 'left'; b === 1 ? o.fillText(FACES[f], x + 1.5 * u - 2, y - 12) : o.fillText(FACES[f], x + 3 * u + 12, y + 1.6 * u) } o.textAlign = 'left' }
      }
      ot.needsUpdate = true; api.dirty = true
    },
    render(env) {
      if (!api.dirty) return; api.dirty = false
      if (scene.environment !== env) scene.environment = env
      back.material.uniforms.uBeat.value = api.beat
      renderer.setRenderTarget(rt); renderer.setClearColor(0, 1); renderer.clear(); renderer.render(scene, cam)
    },
    // Which side faces you most
    facing() { let best = 0, k = -2; AXIS.forEach((a, f) => { const z = rot(rot(a, AXIS[1], api.yaw), AXIS[0], api.pitch)[2]; if (z > k) { k = z; best = f } }); return best }
  }
  return api
}

export const TUBE = /* glsl */`
uniform sampler2D tScreen, tText; uniform float uOn, uTime, uCalm, uEye; uniform vec2 uRes;
vec3 tube(vec2 uv, float px){
  // uOn runs 0..1 as the tube warms up: a line, then a picture
  float open = smoothstep(.12, .62, uOn), wide = smoothstep(.0, .16, uOn);
  vec2 q = uv - .5; q *= 1. + dot(q, q) * .045;
  q.y /= max(open, .006); q.x /= max(wide, .01);
  if (abs(q.x) > .5 || abs(q.y) > .5) return vec3(0.);
  vec2 s = q + .5; vec2 ca = q * .0016;
  vec3 c = vec3(texture(tScreen, s + ca).r, texture(tScreen, s).g, texture(tScreen, s - ca).b);
  vec4 t = texture(tText, vec2(s.x, s.y)); c = mix(c, t.rgb * 1.25, t.a);
  // Scan lines and phosphor stripes fade out before they would alias
  float row = s.y * uRes.y * .5, fine = smoothstep(.55, .2, px * uRes.y * .5);
  c *= 1. - fine * .20 * (.5 + .5 * cos(row * 6.28318));
  float st = s.x * uRes.x * .5, f2 = smoothstep(.40, .16, px * uRes.x * .5);
  c *= 1. + f2 * .12 * vec3(cos(st * 6.28318), cos(st * 6.28318 - 2.09), cos(st * 6.28318 + 2.09));
  float roll = fract(uTime * .06); c *= 1. + uCalm * .035 * exp(-60. * pow(fract(s.y - roll) - .5, 2.));
  vec2 e = abs(q) * 2.; c *= smoothstep(1.0, .95, e.x) * smoothstep(1.0, .94, e.y) * (1. - .28 * dot(q, q));
  c *= 1.35 + 5. * (1. - smoothstep(.35, .95, uOn)) * step(uOn, .999);
  // The set keeps its own brightness when the room is dark, so the six colours stay true
  return c / uEye;
}`
