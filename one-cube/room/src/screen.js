// What the computer shows, seen through old glass. Two programs share the tube: the cube, drawn in 3D into a texture, and the browser, drawn flat.
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import { AXIS, RIGHT, UP, COLORS, FACES, dot, rot } from './cube.js'
import { makeWeb, menu, W as LW, H as LH } from './web.js'
const FONT = 'ibm-plex-sans, "IBM Plex Sans", Arial, sans-serif'
export const FRONT_ON = [
  [-Math.PI / 2, 0],
  [0, Math.PI / 2],
  [0, 0],
  [Math.PI / 2, 0],
  [0, -Math.PI / 2],
  [Math.PI, 0]
]
export const REST = [-0.66, 0.49]

function tile() {
  const s = 0.425,
    r = 0.1,
    sh = new THREE.Shape()
  sh.moveTo(-s + r, -s)
  sh.lineTo(s - r, -s)
  sh.quadraticCurveTo(s, -s, s, -s + r)
  sh.lineTo(s, s - r)
  sh.quadraticCurveTo(s, s, s - r, s)
  sh.lineTo(-s + r, s)
  sh.quadraticCurveTo(-s, s, -s, s - r)
  sh.lineTo(-s, -s + r)
  sh.quadraticCurveTo(-s, -s, -s + r, -s)
  return new THREE.ExtrudeGeometry(sh, { depth: 0.006, bevelThickness: 0.014, bevelSize: 0.014, bevelSegments: 2, curveSegments: 5 })
}
export function makeScreen(renderer, canvas, { width, samples }) {
  const height = Math.round((width * 0.22) / 0.292)
  const rt = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples }),
    scene = new THREE.Scene(),
    cam = new THREE.PerspectiveCamera(26, width / height, 1, 40)
  rt.texture.generateMipmaps = true
  rt.texture.minFilter = THREE.LinearMipmapLinearFilter
  rt.texture.anisotropy = 4
  cam.position.set(0, 0.02, 14.1)
  const body = new THREE.InstancedMesh(
    new RoundedBoxGeometry(0.985, 0.985, 0.985, 3, 0.085),
    new THREE.MeshPhysicalMaterial({ color: '#0b0c10', roughness: 0.42, clearcoat: 0.3, clearcoatRoughness: 0.3 }),
    27
  )
  const tiles = new THREE.InstancedMesh(
    tile(),
    new THREE.MeshPhysicalMaterial({ roughness: 0.34, clearcoat: 0.6, clearcoatRoughness: 0.16 }),
    54
  )
  for (const m of [body, tiles]) {
    m.frustumCulled = false
    scene.add(m)
  }
  const key = new THREE.DirectionalLight('#fff1dc', 2.5)
  key.position.set(-3, 5, 7)
  scene.add(key)
  const rim = new THREE.DirectionalLight('#7db4ff', 1.6)
  rim.position.set(6, -1, 3)
  scene.add(rim, new THREE.HemisphereLight('#dfe9ff', '#33406e', 1.5))
  scene.environmentIntensity = 0.55
  const back = new THREE.Mesh(
    new THREE.PlaneGeometry(2, 2),
    new THREE.ShaderMaterial({
      depthWrite: false,
      depthTest: false,
      uniforms: { uBeat: { value: 0 } },
      vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 1., 1.); }',
      fragmentShader: `
          varying vec2 v;
          uniform float uBeat;
          void main(){
            vec2 p = (v - vec2(.5, .52)) * vec2(1.25, 1.);
            float d = length(p);
            vec3 c = mix(vec3(.085, .20, .98), vec3(.016, .030, .30), smoothstep(.05, .74, d));
            c += vec3(.05, .12, .5) * uBeat * exp(-d * 4.);
            vec2 s = (v - vec2(.5, .165)) * vec2(1.6, 9.);
            c *= 1. - .62 * exp(-dot(s, s) * 3.4);
            gl_FragColor = vec4(c, 1.);
          }
        `
    })
  )
  back.frustumCulled = false
  back.renderOrder = -1
  scene.add(back)
  // Everything flat (words, the menu, the whole browser) is drawn here, in the browser's own units
  const wide = width >= 896 ? 1280 : 1024,
    over = canvas(wide, Math.round((wide * LH) / LW)),
    o = over.getContext('2d'),
    ot = new THREE.CanvasTexture(over),
    scale = wide / LW
  ot.colorSpace = THREE.SRGBColorSpace
  ot.anisotropy = 8
  o.scale(scale, scale)
  const web = makeWeb({ canvas, scale, seed: Date.now() })
  const M = new THREE.Matrix4(),
    Q = new THREE.Quaternion(),
    S = new THREE.Vector3(1, 1, 1),
    P = new THREE.Vector3(),
    B = new THREE.Matrix4(),
    T = new THREE.Vector3(),
    col = COLORS.map(c => new THREE.Color(c))
  const v3 = a => new THREE.Vector3(a[0], a[1], a[2])
  let lines = ''
  const api = {
    rt,
    overlay: ot,
    web,
    prog: 'cube',
    yaw: REST[0],
    pitch: REST[1],
    flat: false,
    dirty: true,
    beat: 0,
    // stickers, plus the layer that is part-way through a turn
    draw(cube, turning) {
      Q.setFromEuler(new THREE.Euler(api.pitch, api.yaw, 0, 'XYZ'))
      const R = new THREE.Matrix4().makeRotationFromQuaternion(Q),
        L = new THREE.Matrix4()
      if (turning) L.makeRotationAxis(v3(turning.axis), turning.angle)
      let i = 0
      for (let x = -1; x <= 1; x++)
        for (let y = -1; y <= 1; y++)
          for (let z = -1; z <= 1; z++) {
            M.copy(R)
            if (turning && dot([x, y, z], turning.axis) === 1) M.multiply(L)
            body.setMatrixAt(i++, M.multiply(B.makeTranslation(x, y, z)))
          }
      cube.stickers.forEach((s, j) => {
        const f = AXIS.findIndex(a => dot(a, s.n) === 1)
        M.copy(R)
        if (turning && dot(s.p, turning.axis) === 1) M.multiply(L)
        B.makeBasis(v3(RIGHT[f]), v3(UP[f]), v3(s.n))
        P.set(...s.p).addScaledVector(T.set(...s.n), 0.492)
        B.setPosition(P)
        tiles.setMatrixAt(j, M.multiply(B))
        tiles.setColorAt(j, col[s.f])
      })
      body.instanceMatrix.needsUpdate = tiles.instanceMatrix.needsUpdate = tiles.instanceColor.needsUpdate = true
      body.visible = tiles.visible = !api.flat
      api.dirty = true
    },
    text(cube, caption, moves) {
      if (api.prog !== 'cube') return
      const sig = caption + '|' + moves + '|' + api.flat + (api.flat ? cube.slots().join('') : '')
      if (sig === lines) return
      lines = sig
      o.clearRect(0, 0, LW, LH)
      menu(o, 'cube', moves)
      o.textAlign = 'center'
      o.textBaseline = 'alphabetic'
      o.fillStyle = '#f4f7ff'
      o.font = `480 19px ${FONT}`
      o.fillText(caption, LW / 2, LH - 25)
      if (api.flat) {
        const u = 26,
          g = 2.5,
          X = (LW - 12 * u - 3 * 9) / 2,
          Y = 66,
          at = { 1: [1, 0], 3: [0, 1], 2: [1, 1], 0: [2, 1], 5: [3, 1], 4: [1, 2] }
        for (const f in at) {
          const [a, b] = at[f],
            x = X + a * (3 * u + 9),
            y = Y + b * (3 * u + 8)
          cube.face(+f).forEach((k, i) => {
            o.fillStyle = COLORS[k]
            o.beginPath()
            o.roundRect(x + (i % 3) * u, y + Math.floor(i / 3) * u, u - g, u - g, 4.5)
            o.fill()
          })
          o.fillStyle = '#c9d7ff'
          o.font = `480 15px ${FONT}`
          if (b !== 1 || a !== 1) {
            o.textAlign = b === 1 ? 'center' : 'left'
            b === 1 ? o.fillText(FACES[f], x + 1.5 * u - 1, y - 7) : o.fillText(FACES[f], x + 3 * u + 7, y + 1.6 * u)
          }
        }
      }
      ot.needsUpdate = true
      api.dirty = true
    },
    run(prog) {
      if (api.prog === prog) return
      api.prog = prog
      lines = ''
      api.dirty = web.dirty = true
      if (prog === 'cube') web.pause()
    },
    // Lets the browser move on. True when the tube shows something new
    tick(dt) {
      if (api.prog !== 'web' || !web.update(dt)) return false
      web.paint(o)
      ot.needsUpdate = true
      return true
    },
    // Which point of the picture a ray meets: through the real bulged glass, then the bend the shader adds
    at(ray, geometry, lo, hi) {
      const p = geometry.attributes.position,
        t = geometry.attributes.uv,
        ix = geometry.index,
        v = i => new THREE.Vector3().fromBufferAttribute(p, i).multiply(new THREE.Vector3().subVectors(hi, lo)).add(lo),
        hit = new THREE.Vector3()
      for (let i = 0; i < ix.count; i += 3) {
        const [a, b, c] = [0, 1, 2].map(k => ix.getX(i + k)),
          A = v(a),
          B = v(b),
          C = v(c)
        if (!ray.intersectTriangle(A, B, C, false, hit)) continue
        const uv = THREE.Triangle.getInterpolation(
            hit,
            A,
            B,
            C,
            ...[a, b, c].map(k => new THREE.Vector2().fromBufferAttribute(t, k)),
            new THREE.Vector2()
          ),
          x = uv.x - 0.5,
          y = uv.y - 0.5,
          k = 1 + (x * x + y * y) * BEND
        return { x: (x * k + 0.5) * LW, y: (0.5 - y * k) * LH }
      }
      return null
    },
    render(env) {
      if (!api.dirty || api.prog !== 'cube') return
      api.dirty = false
      if (scene.environment !== env) scene.environment = env
      back.material.uniforms.uBeat.value = api.beat
      renderer.setRenderTarget(rt)
      renderer.setClearColor(0, 1)
      renderer.clear()
      renderer.render(scene, cam)
    },
    // Which side faces you most
    facing() {
      let best = 0,
        k = -2
      AXIS.forEach((a, f) => {
        const z = rot(rot(a, AXIS[1], api.yaw), AXIS[0], api.pitch)[2]
        if (z > k) {
          k = z
          best = f
        }
      })
      return best
    }
  }
  return api
}

// The glass bends the picture a little; tapping has to undo exactly this
const BEND = 0.045
export const TUBE = /* glsl */ `
uniform sampler2D tScreen, tText; uniform float uOn, uTime, uCalm, uEye;
// Undoes the camera's tone curve, so a page on the tube comes out in the colours it was drawn in
vec3 meant(vec3 c){
  const mat3 a = mat3(1.76474,-.14703,-.03634,-.67578,1.16025,-.16244,-.08896,-.01322,1.19877), b = mat3(.64304,.05927,.00596,.31119,.93144,.06393,.04578,.00929,.93012);
  vec3 y = b * (c * .80 + .002), p = 1. - .983729 * y, q = .0245786 - .4329510 * y;
  return max(.6 * (a * ((-q + sqrt(q * q + 4. * p * (.238081 * y + .000090537))) / (2. * p))), 0.);
}
vec3 tube(vec2 uv, float px){
  // uOn runs 0..1 as the tube warms up: a line, then a picture
  float open = smoothstep(.12, .62, uOn), wide = smoothstep(.0, .16, uOn);
  vec2 q = uv - .5; q *= 1. + dot(q, q) * ${BEND};
  q.y /= max(open, .006); q.x /= max(wide, .01);
  vec2 e = abs(q); if (e.x > .5 || e.y > .5) return vec3(0.);
  // The three guns meet in the middle and drift apart towards the edge
  vec2 s = q + .5, ca = q * dot(q, q) * .0055;
  vec3 c = vec3(texture(tScreen, s + ca).r, texture(tScreen, s).g, texture(tScreen, s - ca).b) * 1.35;
  vec4 t = texture(tText, s, -.6);
  t.r = mix(t.r, texture(tText, s + ca, -.6).r, t.a);
  t.b = mix(t.b, texture(tText, s - ca, -.6).b, t.a);
  // A little is taken off for the daylight the glass adds back
  c = mix(c, max(meant(t.rgb) * 1.05 - .024, 0.), t.a);
  // Light spreading inside the glass: a soft halo round anything bright
  vec3 halo = vec3(0.);
  for (int i = 0; i < 4; i++) {
    vec2 d = vec2(float(i & 1), float(i >> 1)) * 2. - 1.;
    vec4 h = textureLod(tText, s + d * vec2(.011, .015), 4.5);
    halo += mix(textureLod(tScreen, s + d * vec2(.011, .015), 4.).rgb, h.rgb, h.a);
  }
  c = c * .97 + halo * .25 * .05;
  // 240 lines and 420 stripes of phosphor. Each is even about its middle, so fading it out before it could shimmer never changes the brightness
  float l = dot(c, vec3(.3, .59, .11)), lines = 240., dots = 420.;
  float a = smoothstep(.46, .22, px * lines) * .17 / (1. + l * .8), b = smoothstep(.42, .17, px * dots) * .20, x = s.x * dots;
  c *= 1. - a * cos(s.y * lines * 6.28318);
  c *= 1. + b * vec3(cos(x * 6.28318), cos(x * 6.28318 - 2.0944), cos(x * 6.28318 + 2.0944)) * (1. - .35 * cos(s.y * lines * 3.14159 + floor(x) * 3.14159) * smoothstep(.30, .12, px * dots));
  c *= 1. + uCalm * .022 * exp(-60. * pow(fract(s.y - uTime * .06) - .5, 2.));
  // Rounded corners, and the falling-off towards them
  vec2 k = (e - vec2(.5 - .045, .5 - .060)) / vec2(.045, .060);
  float r = length(max(k, 0.));
  c *= 1. - smoothstep(.55, 1., r);
  c *= 1. - .26 * dot(q, q);
  c *= 1. + 3.7 * (1. - smoothstep(.35, .95, uOn)) * step(uOn, .999);
  // The set keeps its own brightness when the room is dark, so the colours stay true
  return c / uEye;
}`
