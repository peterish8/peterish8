// Things that give light, drawn live so that each follows its own lamp. The model only brings the shape: any mesh with
// live='ledStrip', 'ledHalo', 'globe', 'spotGlow', 'bulbFloor' or 'bulbPic' and bake='N'. No picture coordinates are needed.
// Brightness is chosen against the room, low enough to keep its colour.
// How much stronger the lamp really is goes into alpha, and post.js scatters that much round it. Seen by the floor
// (uBelow) it goes into the light itself, because a reflection spreads it, and alpha says how high the lamp hangs.
import * as THREE from 'three'
const v3 = a => `vec3(${a.join()})`,
  OFF = 'vec3(.62, .59, .53) * here()' // the milky cover of a lamp that is off
// lamp: its place in LAMPS (room.js)
const on = i => `min(${i < 3 ? 'uOnP' : 'uOnQ'}[${i % 3}], 1.)`
const LOOK = 'vec3 N = normalize(vN), V = normalize(cameraPosition - vP); if (dot(N, V) < 0.) N = -N; float nv = dot(N, V);'
const SHOW =
  'uniform float uEye, uBelow; void show(vec3 c, float far){ o = uBelow > 0. ? vec4(c * (1. + far * uBelow), vP.y) : vec4(c, 3. + far); }\n'
export const AMBER = [1, 0.54, 0.16],
  TAPE = 3.6 // a lit LED line as the camera sees it
export function glows(liveMat, eye) {
  const u = { uEye: eye },
    two = { side: 2 } // both faces: a strip is often a single thin sheet
  // Up close the tape is a real thing with a cover; once it is thinner than a pixel or two, lines() below takes over
  const tape = (tag, i, far) =>
    liveMat(
      tag,
      `${SHOW} void main(){
          ${LOOK} float w = .55 + .45 * nv, px = max(length(dFdx(vP)), length(dFdy(vP))), near = 1. - smoothstep(.0022, .0050, px * min(1., nv + .3));
    show(mix(${OFF} * mix(.10, 1., near), ${v3(AMBER)} * ${TAPE.toFixed(1)} * w * near / uEye, ${on(i)}) + env(reflect(-V, N), .35) * fres(N, V) * .5, ${far.toFixed(1)} * ${on(i)} * near);
    }`,
      u,
      two
    )
  tape('ledStrip', 4, 4)
  tape('ledHalo', 5, 4)
  // Blown opal glass: light scatters in its wall, so it is brightest where you look straight through, over the lamp a little above the middle,
  // and falls to deep amber at the rim. Kept just under what the film turns white, so the glass still shows; how strong it really is goes to the lens
  liveMat(
    'globe',
    `${SHOW} void main(){ ${LOOK} float rim = pow(nv, .55), warm = smoothstep(.0, .55, nv);
    float heart = pow(clamp(dot(N, normalize(V + vec3(0., .35, 0.))), 0., 1.), 5.);
    vec3 lit = mix(vec3(1., .25, .03), vec3(1., .50, .14), warm) * (.7 + 1.9 * rim + 2.6 * heart) / uEye, off = vec3(.80, .77, .71) * here() * (.62 + .38 * N.y * .5 + .19);
    show(mix(off, lit, ${on(1)}) + env(reflect(-V, N), .03) * fres(N, V) * .9, 7. * ${on(1)}); }`,
    u
  )
  // The lens of a spot is blinding from inside its beam and only bright from the side
  liveMat(
    'spotGlow',
    `${SHOW} void main(){ ${LOOK} show(mix(${OFF} * .5, vec3(1., .74, .46) * (1.6 + 3. * pow(nv, 5.)) / uEye, ${on(2)}), (1. + 7. * pow(nv, 5.)) * ${on(2)}); }`,
    u,
    two
  )
  const bulb = (tag, i, k) =>
    liveMat(
      tag,
      `${SHOW} void main(){ ${LOOK} show(mix(${OFF}, vec3(1., .64, .33) * ${k.toFixed(1)} * (.6 + .4 * nv) / uEye, ${on(i)}), 4. * ${on(i)}); }`,
      u,
      two
    )
  bulb('bulbFloor', 3, 4)
  bulb('bulbPic', 2, 3)
}

// LED lines at any distance. A strip a centimetre wide is a fraction of a pixel across the room, and drawn as a solid it
// breaks into dashes. This draws each one as a line of light that never gets thinner than a pixel and a half, with soft
// edges. The real tape is some hundred times brighter than it is painted, so a thin one still burns white; only when it
// covers less than a twelfth of the line does it fade.
// lit: meta.lamps. The halo's profile stands a finger's breadth out beside the concrete; its line is the middle of that
const WIDE = 0.005
// near: the light that reaches the strips themselves, for the pale cover of one that is off
export function lines(shared, lit, eye, near) {
  const rows = [
    ...lit.lines.map(l => [...l, WIDE, 4, 1]),
    ...lit.halo.map(([a, b]) => {
      const up = Math.abs(a[1] - b[1]) > Math.abs(a[0] - b[0]),
        to = p => [p[0] + (up || p === a ? 0.0075 : 0), p[1] - (up && p === a ? 0 : 0.0075), p[2] + 0.0265]
      return [to(a), to(b), 0.0055, 5, 1]
    })
  ]
  if (!rows.length) return null
  const n = rows.length,
    A = new Float32Array(n * 12),
    B = new Float32Array(n * 12),
    K = new Float32Array(n * 12),
    C = new Float32Array(n * 8),
    I = new Uint16Array(n * 6)
  rows.forEach(([a, b, half, lamp, gain], i) => {
    for (let k = 0; k < 4; k++) {
      A.set(a, (i * 4 + k) * 3)
      B.set(b, (i * 4 + k) * 3)
      K.set([half, lamp, gain], (i * 4 + k) * 3)
      C.set([k >> 1, (k & 1) * 2 - 1], (i * 4 + k) * 2)
    }
    I.set(
      [0, 1, 2, 2, 1, 3].map(q => i * 4 + q),
      i * 6
    )
  })
  const G = new THREE.BufferGeometry(),
    put = (k, a, s) => G.setAttribute(k, new THREE.BufferAttribute(a, s))
  put('A', A, 3)
  put('B', B, 3)
  put('K', K, 3)
  put('C', C, 2)
  G.setIndex(new THREE.BufferAttribute(I, 1))
  const uSize = { value: new THREE.Vector2(1, 1) }
  const mesh = new THREE.Mesh(
    G,
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      // Colour is added; alpha, which is how much the lens scatters, takes the larger of the two
      blending: THREE.CustomBlending,
      blendEquation: THREE.AddEquation,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneFactor,
      blendEquationAlpha: THREE.MaxEquation,
      blendSrcAlpha: THREE.OneFactor,
      blendDstAlpha: THREE.OneFactor,
      uniforms: { ...shared, uEye: eye, uSize, uL: { value: [0, 1, 2, 3].map(i => new THREE.Vector3(...(near?.[i] || [0.1, 0.1, 0.1]))) } },
      vertexShader: `precision highp float;
        in vec3 A, B;
        in vec3 K;
        in vec2 C;
        uniform mat4 viewMatrix, projectionMatrix;
        uniform vec3 cameraPosition;
        uniform vec2 uSize;
        out float vS, vY;
        flat out vec2 vK;
        out vec3 vW;
      void main(){
        vec4 a = projectionMatrix * viewMatrix * vec4(A, 1.), b = projectionMatrix * viewMatrix * vec4(B, 1.);
        const float near = .06;
        vec3 pa = A, pb = B;
        if (a.w < near && b.w < near) {
          gl_Position = vec4(2., 2., 2., 1.);
          vS = vY = 0.;
          vK = vec2(0.);
          vW = vec3(0.);
          return;
        }
        if (a.w < near) {
          float t = (near - a.w) / (b.w - a.w);
          a = mix(a, b, t);
          pa = mix(A, B, t);
        }
        else if (b.w < near) {
          float t = (near - b.w) / (a.w - b.w);
          b = mix(b, a, t);
          pb = mix(B, A, t);
        }
        vec2 d = (b.xy / b.w - a.xy / a.w) * uSize;
        d = d / max(length(d), 1e-4);
        vec4 q = C.x > .5 ? b : a;
        vec3 p = C.x > .5 ? pb : pa;
        float real = K.x * projectionMatrix[1][1] * uSize.y * .5 / q.w, half_ = max(real, .75), out_ = half_ + 1.; // pixels each side
        // A little towards you, so that the board it is let into does not cut the widened line
        vec4 z = projectionMatrix * viewMatrix * vec4(p + normalize(cameraPosition - p) * .010, 1.);
        gl_Position = vec4((q.xy / q.w + vec2(-d.y, d.x) * C.y * out_ / uSize * 2.) * z.w, z.z, z.w);
        vS = C.y * out_;
        vY = p.y;
        vK = vec2(K.y, K.z * (1. - smoothstep(1., 2.4, real)));
        vW = vec3(half_, min(1., real / half_ * 12.), min(1., real / half_));
      }`,
      fragmentShader: `precision highp float;
        in float vS, vY;
        flat in vec2 vK;
        in vec3 vW;
        out vec4 o;
        uniform vec3 uOnQ, uMix, uL[4];
        uniform float uEye, uBelow;
      void main(){
        float lamp = min(vK.x > 4.5 ? uOnQ.z : uOnQ.y, 1.), on = lamp * vK.y * vW.y, c = 1. - smoothstep(vW.x - .75, vW.x + 1., abs(vS));
        if (c < .004) discard;
        // Off, it is a dim milky line that covers just as much of the pixel as the strip really does
        vec3 off = vec3(.62, .59, .53) * .75 * (mix(uL[0], uL[1], uMix.x) + uL[2] * uMix.y + uL[3] * uMix.z) * (1. - lamp) * vK.y * vW.z;
        vec3 l = (${v3(AMBER)} * ${TAPE.toFixed(1)} * on / uEye + off) * c;
        o = uBelow > 0. ? vec4(l * (1. + 5. * uBelow), vY) : vec4(l, 3. + 5. * on * c);
        }`
    })
  )
  mesh.name = 'lines'
  mesh.frustumCulled = false
  mesh.matrixAutoUpdate = false
  mesh.renderOrder = 4
  mesh.userData.size = uSize.value
  return mesh
}
