// Camera side. Half resolution: sunlit dust, small contact shade the baked light is too coarse for, the shadow of
// moved things. Then light scattered in the lens, exposure, a film-like tone curve, edge smoothing and grain.
import * as THREE from 'three'
import { quad } from './room.js'
import { PANES } from './surface.js'

const TONE = /* glsl */ `
// AgX (Troy Sobotka), polynomial fit by Benjamin Wrensch: bright colours fade to white the way film does, instead of clipping.
// The look after it brings back the contrast and colour of a print
vec3 film(vec3 c){
  const mat3 a = mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);
  const mat3 b = mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116);
  vec3 x = clamp((log2(max(a * c, 1e-10)) + 12.47393) / 16.5, 0., 1.), x2 = x * x, x4 = x2 * x2;
  x = 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + .4298 * x2 + .1191 * x - .00232;
  float l = dot(x, vec3(.2126, .7152, .0722));
  x = pow(max(x, 0.), vec3(LOOK_P));
  float m = dot(x, vec3(.2126, .7152, .0722));
  x = m + (x - m) * LOOK_S;
  vec3 o = clamp(b * x, 0., 1.); // display values already
  // AgX turns bright amber to cream. Part of the way back to the light's own hue, at the same brightness, keeps it amber
  vec3 h = pow(max(c, 0.) / max(max(c.r, max(c.g, c.b)), 1e-9), vec3(1. / 2.2));
  float y = dot(o, vec3(.2126, .7152, .0722));
  h *= y / max(dot(h, vec3(.2126, .7152, .0722)), 1e-6);
  h = y + (h - y) * clamp((1. - y) / max(max(h.r, max(h.g, h.b)) - y, 1e-6), 0., 1.);
  return mix(o, h, KEEP);
}
`
const TONE_HASH =
  'float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }\n'
// White balance, as blender/light.py has it: a camera set between the lamps and the evening sky
const WHITE = [0.9, 1.02, 1.26]
export const SHADES = 8 // moved things that can cast a shadow at once
export function makePost(renderer, tier) {
  const HF = { type: THREE.HalfFloatType, depthBuffer: false },
    lin = t => {
      t.texture.minFilter = t.texture.magFilter = THREE.LinearFilter
      return t
    },
    RT = o => lin(new THREE.WebGLRenderTarget(4, 4, o || HF))
  const main = RT({ type: THREE.HalfFloatType, samples: tier.msaa })
  if (tier.aux) {
    main.depthTexture = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType)
    main.depthTexture.minFilter = main.depthTexture.magFilter = THREE.NearestFilter
  }
  const N = 6,
    down = Array.from({ length: N }, () => RT()),
    up = Array.from({ length: N - 1 }, () => RT()),
    aux = tier.aux ? [RT(), RT()] : [],
    soft = tier.aux ? RT() : null
  const flat = RT({ depthBuffer: false }),
    spot = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false })
  const uExp = { value: 1 },
    src = { value: null },
    px = { value: new THREE.Vector2() }
  // Lamps say in alpha (3 and up, src/glow.js) how much stronger they really are than they are painted: the lens scatters that, while the lamp keeps its colour
  // Only what is near white or brighter is scattered: spreading everything would lay a veil over the dark walls
  const first = quad(
    `uniform sampler2D t;
      uniform vec2 px;
      uniform float uExp;
      void main(){
        vec3 c = vec3(0.);
        float w = 0., y = 0.;
    for (int i = 0; i < 4; i++) {
      vec2 d = vec2(float(i & 1), float(i >> 1)) * 2. - 1.;
      vec4 q = texture(t, v + d * px * .5);
      vec3 s = min(q.rgb * (1. + max(q.a - 3., 0.)), vec3(40.));
      float m = max(s.r, max(s.g, s.b)), k = 1. / (1. + m);
      c += s * k * smoothstep(.5, 1.8, m * uExp);
      w += k;
      y += dot(min(q.rgb, vec3(12.)), vec3(.2126, .7152, .0722));
    }
    o = vec4(c / w, y * .25); }`,
    { t: src, px, uExp }
  )
  const half = quad(
    `
      uniform sampler2D t;
      uniform vec2 px;
      void main(){
        vec4 c = texture(t, v) * 4.;
        for (int i = 0; i < 4; i++) {
          vec2 d = vec2(float(i & 1), float(i >> 1)) * 2. - 1.;
          c += texture(t, v + d * px);
        }
        o = c / 8.;
      }
    `,
    { t: src, px }
  )
  const add = { value: null }
  const grow = quad(
    `
      uniform sampler2D t, a;
      uniform vec2 px;
      void main(){
        vec3 c = vec3(0.);
        for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) c += texture(t, v + vec2(x, y) * px).rgb * float((2 - abs(x)) * (2 - abs(y)));
        o = vec4(mix(texture(a, v).rgb, c / 16., .62), 1.);
      }
    `,
    { t: src, a: add, px }
  )
  // How bright the picture is on average (kept in alpha all the way down), weighted to the middle, as the eye would meter it
  const meter = quad(
    `uniform sampler2D t;
      void main(){
        float s = 0., w = 0.;
        for (int y = 0; y < 9; y++) for (int x = 0; x < 14; x++) {
          vec2 u = (vec2(x, y) + .5) / vec2(14., 9.), d = (u - .5) * 2.;
          float k = exp(-dot(d, d) * .8);
    s += k * log2(max(texture(t, u).a, 1e-4));
    w += k;
    }
    float q = clamp((s / w + 12.) / 16., 0., .999) * 255.;
    o = vec4(floor(q) / 255., fract(q), 0., 1.);
    }`,
    { t: src }
  )

  const S = {
    tDepth: { value: main.depthTexture },
    uInv: { value: new THREE.Matrix4() },
    uEye: { value: new THREE.Vector3() },
    uClosed: { value: 0 },
    uFrame: { value: 0 },
    uPx: { value: new THREE.Vector2() },
    uTan: { value: 1 },
    uCount: { value: 0 },
    uBox: { value: Array.from({ length: SHADES }, () => new THREE.Matrix4()) },
    uHalf: { value: Array.from({ length: SHADES }, () => new THREE.Vector4()) },
    uRound: { value: Array.from({ length: SHADES }, () => new THREE.Vector2()) }
  }
  const room = quad(
    `${TONE_HASH}${PANES} uniform sampler2D tDepth;
      uniform mat4 uInv, uBox[${SHADES}];
      uniform vec4 uHalf[${SHADES}];
      uniform vec2 uRound[${SHADES}];
      uniform int uCount;
      uniform vec3 uEye;
      uniform vec2 uPx;
      uniform float uClosed, uFrame, uTan;
    vec3 at(vec2 u){
      vec4 w = uInv * vec4(vec3(u, textureLod(tDepth, u, 0.).r) * 2. - 1., 1.);
      return w.xyz / w.w;
    }
    // How far a point is from a thing: a slab with rounded corners (r.x) and rounded edges (r.y). Both as large as they can be make a ball, long ones a capsule
    float body(vec3 q, vec3 h, vec2 r){
      vec2 a = abs(q.xy) - h.xy + r.x;
      float flat_ = length(max(a, 0.)) + min(max(a.x, a.y), 0.) - r.x + r.y, high = abs(q.z) - h.z + r.y;
      return min(max(flat_, high), 0.) + length(max(vec2(flat_, high), 0.)) - r.y;
    }
    void main(){
      float d = textureLod(tDepth, v, 0.).r;
      vec3 e = at(v), r = e - uEye;
      float L = length(r), far = L;
      r /= L;
      L = min(L, 6.5);
      float j = hash(gl_FragCoord.xy + uFrame * 7.3);
      // Dusty air, lit by the sun through the real window opening: each step looks back along the sun
      const int N = 24; float k = L / float(N), sum = 0.;
      for (int i = 0; i < N; i++) {
        vec3 p = uEye + r * (float(i) + j) * k;
        if (p.x > -2.5) sum += sunAt(p, .03, uClosed);
      }
      float c = dot(r, -SUNDIR), g = .55, ph = (1. - g * g) / pow(1. + g * g - 2. * g * c, 1.5), ao = 1., shade = 1.;
      if (d < 1. && far < 12.) {
        vec3 a = at(v + vec2(uPx.x, 0.)) - e, b = e - at(v - vec2(uPx.x, 0.)), p = at(v + vec2(0., uPx.y)) - e, q = e - at(v - vec2(0., uPx.y));
        vec3 n = normalize(cross(dot(a, a) < dot(b, b) ? a : b, dot(p, p) < dot(q, q) ? p : q));
        // Shade in the last few centimetres where two things meet
        const float RAD = .10;
        float s = 0., rad = min(RAD / (far * uTan * 2.), .12), t0 = j * 6.2832;
        vec3 o_ = e + n * .0015 * (1. + far);
        for (int i = 0; i < 10; i++) {
          float f = (float(i) + .5) / 10., t = t0 + float(i) * 2.39996;
          vec3 w = at(v + vec2(cos(t), sin(t)) * rad * sqrt(f) * vec2(uPx.x / uPx.y, 1.)) - o_;
          float l = dot(w, w);
          s += max(dot(w, n) / sqrt(l + 1e-6) - .12, 0.) * max(1. - l / (RAD * RAD), 0.);
        }
        ao = clamp(1. - s * .24, 0., 1.); ao = mix(1., ao, smoothstep(9., 5., far));
        // Things that were moved after the light was baked
        for (int i = 0; i < uCount; i++) {
          vec3 q = (uBox[i] * vec4(e, 1.)).xyz, h = uHalf[i].xyz;
          vec2 c_ = uRound[i];
          float s0 = body(q, h, c_), in_ = min(s0, 0.);
          mat3 M = mat3(uBox[i]);
          // Soft shade: how much of the way out from here the thing takes up, near and farther off, leaning up a little because most of the
          // light comes from above. The thing itself bulges away from each of its own points, so it does not shade itself
          if (s0 < .7) {
            vec3 m = M * normalize(n + vec3(0., .75 * (1. - abs(n.y)), 0.)); float u = 0.;
            for (int j = 1; j < 5; j++) {
              float t = .022 * float(j * j);
              u += clamp((t - body(q + m * t, h, c_) + in_) / t, 0., 1.) / float(j + 1);
            }
            float toward = smoothstep(.45, 0., dot(M * n, normalize(q))); // only what faces the thing, not its own far side
            shade *= 1. - .92 * uHalf[i].w * toward * (1. - exp(-3.6 * u));
          }
          if (s0 < .004) continue;
          float sun = max(dot(n, -SUNDIR), 0.);
          if (sun > .02) {
            sun = min(sun * 6., 1.) * sunAt(e, .03, 0.) * (1. - uClosed);
            if (sun > .02) {
              vec3 l = M * -SUNDIR;
              float t = .012, z = 1.;
              for (int j = 0; j < 16; j++) {
                float s1 = body(q + l * t, h, c_);
                z = min(z, .5 + .5 * s1 / (.028 * t + .003));
                if (z < .02 || t > 1.8) break;
                t += max(s1, .012);
              }
              shade *= 1. - .80 * uHalf[i].w * sun * (1. - clamp(z, 0., 1.));
            }
            }
        }
      }
      o = vec4(sum * k * (.35 + .5 * ph), ao, shade, L);
    }`,
    S
  )
  const soften = quad(
    `
      uniform sampler2D t;
      uniform vec2 px;
      void main(){
        vec4 m = texture(t, v);
        vec3 c = m.rgb;
        float w = 1.;
        for (int x = -2; x <= 2; x++) for (int y = -2; y <= 2; y++) {
          if (x == 0 && y == 0) continue;
          vec4 q = texture(t, v + vec2(x, y) * px);
          float k = exp(-abs(q.a - m.a) * 14.);
          c += q.rgb * k;
          w += k;
        }
        o = vec4(c / w, m.a);
      }
    `,
    { t: src, px }
  )
  // Shallow focus for close-ups: a disc of samples whose size follows the thin-lens blur at each depth
  const B = {
    t: { value: null },
    tDepth: S.tDepth,
    uFocus: { value: new THREE.Vector3(0, 0, 0) },
    uNF: { value: new THREE.Vector2() },
    uAspect: { value: 1 },
    uFrame: S.uFrame
  }
  const COC =
    'uniform vec3 uFocus; uniform vec2 uNF; float coc(float d){ float z = uNF.x * uNF.y / (uNF.y - d * (uNF.y - uNF.x)); return clamp(uFocus.y * (1. - uFocus.x / z), -uFocus.z, uFocus.z); }'
  const lens =
    tier.aux &&
    quad(
      `${TONE_HASH} uniform sampler2D t, tDepth;
        uniform float uAspect, uFrame;
        ${COC} void main(){
          float m = coc(texture(tDepth, v).r);
          vec3 c = min(texture(t, v).rgb, vec3(12.));
          float w = 1., near = 0., j = hash(gl_FragCoord.xy) * 6.28;
    for (int i = 0; i < 26; i++) {
      float r = sqrt((float(i) + .6) / 26.), a = j + float(i) * 2.39996;
      vec2 u = v + vec2(cos(a) / uAspect, sin(a)) * r * uFocus.z;
      float q = coc(texture(tDepth, u).r), k = smoothstep(0., .25, abs(q > m ? min(abs(q), abs(m)) : q) / uFocus.z - r * .92 + .125);
      c += min(texture(t, u).rgb, vec3(12.)) * k;
      w += k;
      near += q < 0. ? k : 0.;
    }
    o = vec4(c / w, clamp(max(abs(m) / uFocus.z * 2.5, near / 13.), 0., 1.)); }`,
      B
    )
  const F = {
    t: { value: null },
    b: { value: null },
    s: { value: null },
    l: { value: null },
    uExp,
    uFade: { value: 1 },
    uAspect: { value: 1 },
    uSeed: { value: 0 },
    uLens: { value: 0 }
  }
  // The look: the contrast of a print, blacks that stay black, and enough colour that amber stays amber up to the last stop
  const D = {
    WHITE: `vec3(${WHITE.map(x => x.toFixed(3))})`,
    LOOK_P: '1.46',
    LOOK_S: '1.27',
    KEEP: '.38',
    GLARE: '.06',
    ...(tier.aux ? { AUX: 1 } : {})
  }
  const develop = quad(
    `${TONE_HASH}${TONE} uniform sampler2D t, b, s, l;
      uniform float uExp, uFade, uAspect, uSeed, uLens;
      void main(){
    vec3 c = texture(t, v).rgb;
    #ifdef AUX
    if (uLens > 0.) { vec4 q = texture(l, v); c = mix(c, q.rgb, smoothstep(0., 1., q.a)); }
    vec4 x = texture(s, v);
    // Light bounces in small gaps too, more so between pale things
    vec3 a = c / (c + .6); c *= mix(vec3(x.y), vec3(1.), a * .35 * (1. - x.y)) * x.z;
    c += vec3(1., .69, .40) * x.x * .020;
    #endif
    c += texture(b, v).rgb * GLARE;
    vec2 p = (v - .5) * vec2(min(uAspect, 1.5), 1.); c *= 1. - .16 * smoothstep(.15, 1.1, dot(p, p) * 2.);
    c = film(c * WHITE * uExp * uFade);
    // Two hashes make triangular noise one step wide: long dark gradients dissolve instead of showing their steps
    vec3 n = vec3(hash(gl_FragCoord.xy + uSeed), hash(gl_FragCoord.yx + uSeed + 31.7), hash(gl_FragCoord.xy * 1.31 + uSeed + 57.1));
    n += fract(n * 91.7 + .37) - 1.;
    o = vec4(c + n / 255., dot(c, vec3(.299, .587, .114))); }`,
    F,
    D
  )
  // Edges of things are smoothed, what is printed on them is sharpened. Depth tells the two apart: across any flat face it
  // changes evenly, so an uneven step is an outline, and only there does FXAA (after Timothy Lottes) finish what multisampling
  // leaves, such as edges against the bright window and leaf cut-outs. Everywhere else contrast-adaptive sharpening (after AMD's
  // CAS) gives back what filtering took from wood grain, knit and small type: less where contrast is high already, so no halos.
  // Without a depth picture (low) only strong edges are smoothed. Grain goes on last
  const G = { t: src, px, uSeed: F.uSeed, tDepth: S.tDepth, uNear: { value: 0.04 } }
  const print = quad(
    `${TONE_HASH} uniform sampler2D t, tDepth;
      uniform vec2 px;
      uniform float uSeed, uNear;
      float L(vec2 u){
        return textureLod(t, u, 0.).a;
      }
    float D(vec2 u){ return textureLod(tDepth, u, 0.).r; }
    void main(){ vec4 c = textureLod(t, v, 0.); float edge = 1.;
      #ifdef AUX
      vec2 X = vec2(px.x, 0.), Y = vec2(0., px.y);
      float d = D(v), n0 = D(v - X), e0 = D(v + X), s0 = D(v - Y), w0 = D(v + Y); // 1 / distance is even across a plane, and depth is a straight line of it
      edge = smoothstep(.0015, .006, max(abs(n0 + e0 - 2. * d), abs(s0 + w0 - 2. * d)) / max(1. - d, 1e-7));
      if (edge < 1.) {
        vec3 a = textureLod(t, v - X, 0.).rgb, b = textureLod(t, v + X, 0.).rgb, e = textureLod(t, v - Y, 0.).rgb, f = textureLod(t, v + Y, 0.).rgb, lo = min(c.rgb, min(min(a, b), min(e, f))), hi = max(c.rgb, max(max(a, b), max(e, f)));
        float k = sqrt(clamp(min(min(lo.r, min(lo.g, lo.b)) + .04, 1. - max(hi.r, max(hi.g, hi.b))) / max(max(hi.r, max(hi.g, hi.b)), .05), 0., 1.)), w = -k * SHARP * (1. - edge);
        c.rgb = clamp((c.rgb + (a + b + e + f) * w) / (1. + 4. * w), lo * .92, hi * 1.06);
      }
      #endif
      if (edge > .01) {
        float nw = L(v + vec2(-.5, .5) * px), ne = L(v + vec2(.5, .5) * px), sw = L(v + vec2(-.5, -.5) * px), se = L(v + vec2(.5, -.5) * px), lo = min(c.a, min(min(nw, ne), min(sw, se))), hi = max(c.a, max(max(nw, ne), max(sw, se)));
        if (hi - lo > max(FXAA, hi * .12)) {
          vec2 dir = vec2(nw + ne - sw - se, nw + sw - ne - se);
          float r = max((nw + ne + sw + se) * .03125, .0078);
          dir = clamp(dir / (min(abs(dir.x), abs(dir.y)) + r), -8., 8.) * px;
          vec3 a = .5 * (textureLod(t, v + dir * (1. / 3. - .5), 0.).rgb + textureLod(t, v + dir * (2. / 3. - .5), 0.).rgb);
          vec4 b = vec4(a * .5, 0.) + .25 * (textureLod(t, v - dir * .5, 0.) + textureLod(t, v + dir * .5, 0.));
          float m = dot(b.rgb, vec3(.299, .587, .114));
          c.rgb = mix(c.rgb, m < lo || m > hi ? a : b.rgb, edge);
          }
      }
      float n = hash(gl_FragCoord.xy + uSeed) + hash(gl_FragCoord.xy * 1.7 + uSeed + 9.) - 1., l = dot(c.rgb, vec3(.333));
      o = vec4(c.rgb + n * (.005 + .012 * l * (1. - l)), 1.);
      }`,
    G,
    { ...(tier.aux ? { AUX: 1 } : {}), SHARP: '.16', FXAA: tier.aux ? '.04' : '.14' }
  )
  let w = 0,
    h = 0,
    passes = 0
  const go = (q, t, from) => {
    if (from) {
      src.value = from.texture
      px.value.set(1 / from.width, 1 / from.height)
    }
    renderer.setRenderTarget(t)
    q.render(renderer)
    passes++
  }
  const bytes = new Uint8Array(4),
    read = () => {
      const l = ((bytes[0] + bytes[1] / 255) / 255) * 16 - 12
      return Math.pow(2, l)
    }
  const plain = new THREE.DataTexture(new Uint8Array([0, 255, 255, 255]), 1, 1)
  plain.needsUpdate = true
  let lean = false // no light shafts, no contact shade
  let level = 0.15,
    asked = false
  return {
    ease(level) {
      lean = level > 1
    },
    main,
    F,
    S,
    get passes() {
      return passes
    },
    get level() {
      return level
    },
    // Focus at so many metres with a blur of up to max of the picture's height; amount 0 turns it off
    focus(z, amount = 0.012, max = 0.01) {
      B.uFocus.value.set(z, amount, max)
      F.uLens.value = tier.aux && amount ? 1 : 0
    },
    size(W_, H_) {
      if (W_ === w && H_ === h) return
      w = W_
      h = H_
      main.setSize(w, h)
      flat.setSize(w, h)
      const hw = Math.max(2, w >> 1),
        hh = Math.max(2, h >> 1)
      down.forEach((t, i) => t.setSize(Math.max(2, w >> (i + 1)), Math.max(2, h >> (i + 1))))
      up.forEach((t, i) => t.setSize(down[i].width, down[i].height))
      for (const t of [...aux, soft]) t?.setSize(hw, hh)
      F.uAspect.value = B.uAspect.value = w / h
      S.uPx.value.set(1 / hw, 1 / hh)
    },
    // cut: the view jumped, so read how bright it is right now instead of a few frames later
    finish(cam, target = null, expose = x => x, cut) {
      passes = 0
      if (tier.aux && lean) F.s.value = plain
      else if (tier.aux) {
        S.uInv.value.copy(cam.matrixWorld).multiply(cam.projectionMatrixInverse)
        S.uEye.value.setFromMatrixPosition(cam.matrixWorld)
        S.uTan.value = Math.tan((cam.fov * Math.PI) / 360)
        go(room, aux[0])
        go(soften, aux[1], aux[0])
        F.s.value = aux[1].texture
        if (F.uLens.value) {
          B.t.value = main.texture
          B.uNF.value.set(cam.near, cam.far)
          go(lens, soft)
          F.l.value = soft.texture
        }
      }
      go(first, down[0], main)
      for (let i = 1; i < N; i++) go(half, down[i], down[i - 1])
      for (let i = N - 2; i >= 0; i--) {
        add.value = down[i].texture
        go(grow, up[i], i === N - 2 ? down[N - 1] : up[i + 1])
      }
      if (cut || !asked) {
        go(meter, spot, down[4])
        if (cut) {
          renderer.readRenderTargetPixels(spot, 0, 0, 1, 1, bytes)
          level = read()
        } else {
          asked = true
          renderer.readRenderTargetPixelsAsync(spot, 0, 0, 1, 1, bytes).then(
            () => {
              level = read()
              asked = false
            },
            () => {
              asked = false
            }
          )
        }
      }
      F.uExp.value = expose(level)
      F.t.value = main.texture
      F.b.value = up[0].texture
      go(develop, flat)
      go(print, target, flat)
    }
  }
}
