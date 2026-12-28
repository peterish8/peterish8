// Camera side: light shafts, bloom from the brightest parts only, filmic tone curve.
import * as THREE from 'three'
import { quad } from './room.js'
import { WINDOW, SUN } from './layout.js'

const ACES = /* glsl */`
// The fit three.js uses for ACESFilmicToneMapping (Stephen Hill)
vec3 aces(vec3 c){
  const mat3 a = mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777), b = mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);
  c = a * (c / .6); c = (c * (c + .0245786) - .000090537) / (c * (.983729 * c + .4329510) + .238081);
  return clamp(b * c, 0., 1.);
}
vec3 srgb(vec3 c){ return mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c)); }
float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
`
export function makePost(renderer, tier) {
  const HF = { type: THREE.HalfFloatType, depthBuffer: false }, lin = t => { t.texture.minFilter = t.texture.magFilter = THREE.LinearFilter; return t }
  const main = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: tier.msaa }); lin(main)
  if (tier.shafts) { main.depthTexture = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType); main.depthTexture.minFilter = main.depthTexture.magFilter = THREE.NearestFilter }
  const down = Array.from({ length: 5 }, () => lin(new THREE.WebGLRenderTarget(4, 4, HF))), up = Array.from({ length: 4 }, () => lin(new THREE.WebGLRenderTarget(4, 4, HF)))
  const shaft = [0, 1].map(() => lin(new THREE.WebGLRenderTarget(4, 4, HF)))
  const src = { value: null }, px = { value: new THREE.Vector2() }
  const bright = quad(`uniform sampler2D t; uniform vec2 px; void main(){ vec3 c = vec3(0.); float w = 0.;
    for (int i = 0; i < 4; i++) { vec2 d = vec2(float(i & 1), float(i >> 1)) * 2. - 1.; vec3 s = min(texture(t, v + d * px * .5).rgb, vec3(24.)); float k = 1. / (1. + max(s.r, max(s.g, s.b))); c += s * k; w += k; }
    c /= w; float l = max(c.r, max(c.g, c.b)); float k = clamp(l - 1.05, 0., 1.4); k = max(k * k / 2.8, l - 1.75) / max(l, 1e-4); o = vec4(c * max(k, 0.), 1.); }`, { t: src, px })
  const half = quad('uniform sampler2D t; uniform vec2 px; void main(){ vec3 c = texture(t, v).rgb * 4.; for (int i = 0; i < 4; i++) { vec2 d = vec2(float(i & 1), float(i >> 1)) * 2. - 1.; c += texture(t, v + d * px).rgb; } o = vec4(c / 8., 1.); }', { t: src, px })
  const add = { value: null }
  const grow = quad('uniform sampler2D t, a; uniform vec2 px; void main(){ vec3 c = vec3(0.); for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) c += texture(t, v + vec2(x, y) * px).rgb * float((2 - abs(x)) * (2 - abs(y))); o = vec4(texture(a, v).rgb + c / 16., 1.); }', { t: src, a: add, px })

  const S = { tDepth: { value: main.depthTexture }, uInv: { value: new THREE.Matrix4() }, uEye: { value: new THREE.Vector3() }, uClosed: { value: 0 }, uFrame: { value: 0 } }
  const W = WINDOW, third = (W.z1 - W.z0 - .09) / 3, mid = (W.z0 + W.z1) / 2
  // Dusty air, lit by the sun through the real window opening: each step looks back along the sun
  const beams = quad(`${ACES} uniform sampler2D tDepth; uniform mat4 uInv; uniform vec3 uEye; uniform float uClosed, uFrame;
    const vec3 s = vec3(${SUN.map(x => x.toFixed(5))});
    float lit(vec3 p){
      vec3 q = p - s * ((p.x + ${(-W.x + .09).toFixed(3)}) / s.x);
      float a = smoothstep(0., .03, q.y - ${(W.y0 + .05).toFixed(3)}) * smoothstep(0., .03, ${(W.y1 - .05).toFixed(3)} - q.y - .10) * smoothstep(0., .03, q.z - ${(W.z0 + .05).toFixed(3)}) * smoothstep(0., .03, ${(W.z1 - .05).toFixed(3)} - q.z);
      float m = abs(abs(q.z - ${mid.toFixed(3)}) - ${(third / 2).toFixed(4)}), t = abs(q.y - ${(W.y0 + (W.y1 - W.y0) * .7).toFixed(3)});
      a *= smoothstep(.045, .075, m) * smoothstep(.035, .06, t);
      return a * mix(1., .10 * step(.5, fract(q.y * 21.)), uClosed);
    }
    void main(){
      float d = texture(tDepth, v).r; vec4 w = uInv * vec4(vec3(v, d) * 2. - 1., 1.); vec3 e = w.xyz / w.w, r = e - uEye; float L = length(r); r /= L; L = min(L, 6.5);
      const int N = 28; float k = L / float(N), j = hash(gl_FragCoord.xy + uFrame * 7.3), sum = 0.;
      for (int i = 0; i < N; i++) { vec3 p = uEye + r * (float(i) + j) * k; if (p.x > -2.5) sum += lit(p); }
      float c = dot(r, -s), g = .55, ph = (1. - g * g) / pow(1. + g * g - 2. * g * c, 1.5);
      o = vec4(vec3(1., .69, .40) * sum * k * (.35 + .5 * ph) * .040, L);
    }`, S)
  const soften = quad('uniform sampler2D t; uniform vec2 px; void main(){ vec4 m = texture(t, v); vec3 c = m.rgb; float w = 1.; for (int x = -2; x <= 2; x++) for (int y = -2; y <= 2; y++) { vec4 q = texture(t, v + vec2(x, y) * px); float k = exp(-abs(q.a - m.a) * 6.); c += q.rgb * k; w += k; } o = vec4(c / w, m.a); }', { t: src, px })
  const F = { t: { value: null }, b: { value: null }, s: { value: null }, uExp: { value: 1 }, uSeed: { value: 0 }, uFade: { value: 1 }, uAspect: { value: 1 } }
  const final = quad(`${ACES} uniform sampler2D t, b, s; uniform float uExp, uSeed, uFade, uAspect; void main(){
    vec3 c = texture(t, v).rgb + texture(b, v).rgb * .055;
    #ifdef SHAFTS
    c += texture(s, v).rgb;
    #endif
    vec2 p = (v - .5) * vec2(min(uAspect, 1.4), 1.); c *= 1. - .30 * smoothstep(.25, 1.05, dot(p, p) * 2.);
    c = srgb(aces(c * uExp * uFade)); float n = hash(gl_FragCoord.xy + uSeed) + hash(gl_FragCoord.xy * 1.7 + uSeed + 9.) - 1.;
    o = vec4(c + n * (.0055 + .010 * (1. - dot(c, vec3(.333)))), 1.); }`, F, tier.shafts ? { SHAFTS: 1 } : {})
  let w = 0, h = 0
  return {
    main, F, S,
    size(W_, H_) {
      if (W_ === w && H_ === h) return; w = W_; h = H_; main.setSize(w, h)
      down.forEach((t, i) => t.setSize(Math.max(2, w >> i + 1), Math.max(2, h >> i + 1))); up.forEach((t, i) => t.setSize(down[i].width, down[i].height)); shaft.forEach(t => t.setSize(Math.max(2, w >> 1), Math.max(2, h >> 1))); F.uAspect.value = w / h
    },
    finish(cam, target = null) {
      const R = renderer, go = (q, t, from) => { src.value = from.texture; px.value.set(1 / from.width, 1 / from.height); R.setRenderTarget(t); q.render(R) }
      if (tier.shafts) {
        S.uInv.value.copy(cam.matrixWorld).multiply(cam.projectionMatrixInverse); S.uEye.value.setFromMatrixPosition(cam.matrixWorld)
        R.setRenderTarget(shaft[0]); beams.render(R); go(soften, shaft[1], shaft[0]); F.s.value = shaft[1].texture
      }
      go(bright, down[0], main); for (let i = 1; i < 5; i++) go(half, down[i], down[i - 1])
      for (let i = 3; i >= 0; i--) { add.value = down[i].texture; go(grow, up[i], i === 3 ? down[4] : up[i + 1]) }
      F.t.value = main.texture; F.b.value = up[0].texture; R.setRenderTarget(target); final.render(R)
    }
  }
}
