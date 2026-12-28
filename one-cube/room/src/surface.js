// One surface shader for the whole room. Diffuse light is path traced ahead of time and stored in
// four groups that are mixed live; reflections, relief and coats are computed per pixel.
import * as THREE from 'three'

export const LIGHT = /* glsl */`
uniform float uK, uRange;
vec3 dec(vec3 v){ return (exp2(v * log2(1. + uRange * uK)) - 1.) / uK; }
float dec1(float v){ return (exp2(v * log2(1. + uRange * uK)) - 1.) / uK; }
`
const VERT = /* glsl */`
precision highp float; precision highp int;
in vec4 position; in vec3 normal; in vec2 uv; in vec4 col;
#ifdef ATLAS
in vec2 luv; centroid out vec2 vL;   // centroid: thin faces must not read light from beyond their edge
#else
in vec4 la, lb, lc, ls, lt; centroid out vec3 vA, vB, vH, vPq, vQq; centroid out vec2 vD;
#endif
uniform mat4 viewMatrix, projectionMatrix;
uniform vec3 uLo, uHi; uniform vec4 uUv; uniform float uClosed, uTime, uSway;
#ifdef STICKER
uniform vec3 uSticker[54];
#endif
#ifdef MOVE
uniform mat4 uMove; // drawers, knobs, the record: one rigid piece
#endif
out vec3 vP; centroid out vec3 vN; out vec2 vUv; centroid out vec4 vCol;
${LIGHT}
void main(){
  vec3 p = mix(uLo, uHi, position.xyz), n = normal;
  vUv = uv * uUv.xy + uUv.zw;
  vCol = vec4(col.rgb, 1.);
#ifdef SLAT
  // Same formula as pose_blinds() in blender/room.py, so baked light and live geometry agree
  float i = floor(col.a * 255. + .5), last = step(26.5, i);
  float up = SLAT_TOP - .052 - i * .0048 - .004 * last, dn = SLAT_TOP - .075 - i * SLAT_GAP - .004 * last;
  float a = radians(-62.) * uClosed * (1. - last), s = sin(a), c = cos(a);
  vec2 q = vec2(p.x - SLAT_X, p.y);
  q = vec2(c * q.x + s * q.y, -s * q.x + c * q.y); n.xy = vec2(c * n.x + s * n.y, -s * n.x + c * n.y);
  p.xy = q + vec2(SLAT_X, mix(up, dn, uClosed));
#endif
#ifdef STICKER
  vCol.rgb = uSticker[int(col.a * 255. + .5)];
#endif
#ifdef ATLAS
  vL = vec2(luv.x, 1. - luv.y);
#else
  float sw = la.a * .02 * uSway;
  p += sw * vec3(sin(uTime * .9 + p.z * 5. + p.y * 1.3), 0., .8 * sin(uTime * .7 + p.x * 6. + p.y * 1.7));
  vA = dec(la.rgb); vB = dec(lb.rgb); vD = vec2(dec1(lb.a), dec1(lc.a)); vH = lc.rgb * lc.rgb * 4.; vPq = dec(ls.rgb); vQq = dec(lt.rgb);
#endif
#ifdef MOVE
  p = (uMove * vec4(p, 1.)).xyz; n = mat3(uMove) * n;
#endif
  vP = p; vN = n;
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
}`
const FRAG = /* glsl */`
precision highp float; precision highp int; precision highp samplerCube;
in vec3 vP; centroid in vec3 vN; in vec2 vUv; centroid in vec4 vCol;
#ifdef ATLAS
centroid in vec2 vL; uniform sampler2D lA, lB, lP, lQ, lH, lD;
#else
centroid in vec3 vA, vB, vH, vPq, vQq; centroid in vec2 vD;
#endif
uniform vec3 cameraPosition;
uniform sampler2D tC, tN, tD; uniform samplerCube tEnv;
uniform vec3 uTint, uProbe, uBoxLo, uBoxHi, uRef, uLamp0, uLamp1, uLamp2, uGlow, uOnP, uOnQ, uStrip, uTube, uArc;
uniform vec4 uMat; // rough, coat, relief, metal
uniform vec3 uMix; // blind closed, lamps, screen
uniform float uDetail, uEnvLod;
out vec4 outColor;
${LIGHT}
vec3 env(vec3 R, vec3 N, float r){
  R = normalize(mix(R, N, r * r * r * r));
  // Parallax: meet the room's own walls, not infinity
  vec3 t = max((uBoxHi - vP) / R, (uBoxLo - vP) / R);
  vec3 d = vP + R * max(min(t.x, min(t.y, t.z)), .02) - uProbe;
  float k = 1. - r;
  return textureLod(tEnv, d, uEnvLod * (1. - k * k)).rgb;
}
vec2 ab(float r, float nv){
  vec4 q = r * vec4(-1., -.0275, -.572, .022) + vec4(1., .0425, 1.04, -.04);
  float a = min(q.x * q.x, exp2(-9.28 * nv)) * q.x + q.y;
  return vec2(-1.04, 1.04) * a + q.zw;
}
float lum(vec3 c){ return dot(c, vec3(.2126, .7152, .0722)); }
void main(){
  vec3 V = normalize(cameraPosition - vP), Ng = normalize(vN);
  if (!gl_FrontFacing) Ng = -Ng;
  vec2 st = vec2(vUv.x, 1. - vUv.y);
  vec4 tc = texture(tC, st);
#ifdef CUTOUT
  if (tc.a < .5) discard;
#endif
#ifdef DECAL
  if (tc.a < .02) discard;
#endif
  vec3 alb = tc.rgb * uTint * vCol.rgb * vCol.rgb;   // tints are stored near gamma 2
  float rough = uMat.x; vec3 nt = vec3(0., 0., 1.);
#ifdef DETAIL
  vec2 du = st * uDetail; vec4 dn = texture(tN, du); vec3 dc = texture(tD, du).rgb;
  alb *= dc; nt = vec3((dn.xy * 2. - 1.) * uMat.z, 1.); rough *= dn.z;
  vec2 duv = vUv * uDetail;
#else
  vec2 duv = vUv;
  #ifdef RELIEF
  vec4 dn = texture(tN, st); nt = vec3((dn.xy * 2. - 1.) * uMat.z, 1.); rough *= dn.z;
  #endif
#endif
  vec3 N = Ng;
#if defined(RELIEF) || defined(DETAIL)
  vec3 dpx = dFdx(vP), dpy = dFdy(vP); vec2 dux = dFdx(duv), duy = dFdy(duv);
  vec3 q1 = cross(dpy, Ng), q0 = cross(Ng, dpx);
  vec3 T = q1 * dux.x + q0 * duy.x, B = q1 * dux.y + q0 * duy.y;
  float m = max(dot(T, T), dot(B, B));
  if (m > 0.) { float k = inversesqrt(m); N = normalize(T * k * nt.x + B * k * nt.y + Ng); }
  // Relief finer than a pixel becomes roughness instead of sparkle
  vec3 nx = dFdx(N), ny = dFdy(N);
  rough = sqrt(clamp(rough * rough + min(.18, .35 * (dot(nx, nx) + dot(ny, ny))), 0., 1.));
#endif
  rough = clamp(rough, .045, 1.);
#ifdef ATLAS
  vec3 A = dec(texture(lA, vL).rgb), Bk = dec(texture(lB, vL).rgb), P = dec(texture(lP, vL).rgb), Q = dec(texture(lQ, vL).rgb), H = texture(lH, vL).rgb; vec2 D = dec(texture(lD, vL).rgb).xy;
  H *= H * 4.;
#else
  vec3 A = vA, Bk = vB, P = vPq, Q = vQq, H = vH; vec2 D = vD;
#endif
  // Every warm lamp keeps its own brightness and shares one colour of bounced light; the teal strip has its own
  vec3 day = mix(A, Bk, uMix.x), lamp = H * (dot(P, uOnP) + dot(Q.xz, uOnQ.xz)) + uStrip * Q.y * uOnQ.y, scr = uTube * D.x * uMix.z + uArc * D.y;
#if defined(RELIEF) || defined(DETAIL)
  // The bake knows how much light arrives, not from where. The window, lamps and sun give the direction
  vec3 w = vec3(-2.5, clamp(vP.y, 1., 2.2), clamp(vP.z, -1.5, .2));
  float sun = smoothstep(1.6, 4.5, lum(day));
  vec3 Ld = normalize(mix(normalize(w - vP), -SUN, sun));
  vec3 l0 = uLamp0 - vP, l1 = uLamp1 - vP, l2 = uLamp2 - vP; if (dot(l1, l1) < dot(l0, l0)) l0 = l1; if (dot(l2, l2) < dot(l0, l0)) l0 = l2; vec3 Ll = normalize(l0);
  #define REL(L) ((.42 + max(dot(N, L), 0.)) / (.42 + max(dot(Ng, L), 0.)))
  day *= clamp(REL(Ld), .3, 1.9); lamp *= clamp(REL(Ll), .3, 1.9);
#endif
  vec3 E = day + lamp + scr;
  float nv = clamp(dot(N, V), .001, 1.), le = lum(day + lamp + scr);
  // Corners that get little light also see little to reflect
  float occ = clamp(le / max(lum(uRef), .001), 0., 1.); occ = mix(occ, sqrt(occ), .5);
  vec3 R = reflect(-V, N);
  R = normalize(R + Ng * max(0., -dot(R, Ng)) * 1.2);
  vec3 F0 = mix(vec3(.04), alb, uMat.w); vec2 f = ab(rough, nv);
  vec3 spec = env(R, N, rough) * (F0 * f.x + f.y) * occ;
  vec3 c = alb * E * (1. - uMat.w) * (1. - .04 * f.x - f.y * .6) + spec;
#ifdef COAT
  vec3 Nc = normalize(mix(Ng, N, .25)); float ncv = clamp(dot(Nc, V), .001, 1.);
  float fc = (.04 + .96 * pow(1. - ncv, 5.)) * uMat.y;
  vec3 Rc = reflect(-V, Nc); Rc = normalize(Rc + Ng * max(0., -dot(Rc, Ng)) * 1.2);
  c = c * (1. - fc) + env(Rc, Nc, .16) * fc * occ;
#endif
  c += uGlow * alb;
#ifdef DECAL
  outColor = vec4(c, tc.a);
#else
  outColor = vec4(c, 1.);
#endif
}`

export function surface(shared, own, defines) {
  const d = { ...defines }
  for (const k in d) if (d[k] === false) delete d[k]
  return new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, defines: d,
    uniforms: { ...shared, ...own }, side: d.TWOSIDE ? THREE.DoubleSide : THREE.FrontSide, transparent: !!d.DECAL
  })
}
