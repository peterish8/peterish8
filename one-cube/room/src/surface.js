// One surface shader for the whole room. Diffuse light is path traced ahead of time, each lamp on its own, and
// mixed live. Highlights of the sun, the window and every lamp, relief, coats and sheen are computed per pixel.
import * as THREE from 'three'
import { WINDOW, SUN } from './layout.js'

export const LIGHT = /* glsl */ `
uniform float uK, uRange;
uniform vec2 uFaint; // faint light is stored brighter: lamps and screens .x, blinds down .y
vec3 dec(vec3 v){ return (exp2(v * log2(1. + uRange * uK)) - 1.) / uK; }
float dec1(float v){ return (exp2(v * log2(1. + uRange * uK)) - 1.) / uK; }
`
const W = WINDOW,
  f = x => x.toFixed(4),
  bar = (W.z1 - W.z0) / 6,
  mid = (W.z0 + W.z1) / 2
// Where the panes are (six casements, as blender/room.py builds them), and how much of the sun reaches a point through them
export const PANES = /* glsl */ `
float panes(vec2 q, float e){ // q: height and z on the window
  float a = smoothstep(0., e, q.x - ${f(W.y0 + 0.076)}) * smoothstep(0., e, ${f(W.y1 - 0.076)} - q.x) * smoothstep(0., e, q.y - ${f(W.z0 + 0.076)}) * smoothstep(0., e, ${f(W.z1 - 0.076)} - q.y);
  float m = abs(abs(q.y - ${f(mid)}) - ${f(bar)}), t = abs(q.x - ${f(W.y0 + (W.y1 - W.y0) * 0.7)});
  return a * smoothstep(.059 - e * .5, .059 + e * .5, m) * smoothstep(.059 - e * .5, .059 + e * .5, t);
}
const vec3 SUNDIR = vec3(${SUN.map(x => x.toFixed(5))});
// closed 1: the slats let thin lines of it through
float sunAt(vec3 p, float e, float closed){
  vec3 q = p - SUNDIR * ((p.x + ${f(-W.x + 0.09)}) / SUNDIR.x);
  return panes(vec2(q.y, q.z), e) * smoothstep(0., e, ${f(W.y1 - 0.15)} - q.y) * mix(1., .10 * step(.5, fract(q.y * 21.)), closed);
}
`
// For a live piece whose geometry carries baked light (attribute ls): baked() is all the light on this corner, as the switches are now
export const BAKED = /* glsl */ `in vec4 la, lb, lc, ls, lt; uniform vec3 uOnP, uOnQ, uTube, uArc, uMix, uDusk; ${LIGHT}
vec3 baked(){
  return mix(dec(la.rgb), dec(lb.rgb) * uFaint.y, uMix.x) + uFaint.x * (lc.rgb * lc.rgb * 4. * (dot(dec(ls.rgb), uOnP) + dot(dec(lt.rgb), uOnQ) + (dot(dec(ls.rgb), vec3(.3, .9, 1.6)) + dot(dec(lt.rgb), vec3(1., .30, .15))) * uDusk) + uTube * dec1(lb.a) * uMix.z + uArc * dec1(lc.a));
}
`
const VERT = /* glsl */ `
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
#ifdef MOVE
uniform vec3 uAmb0[6]; out float vSelf; // light round its resting place, to find how much it shades itself
#endif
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
  vCol.rgb = mix(vCol.rgb / 12.92, pow((vCol.rgb + .055) / 1.055, vec3(2.4)), step(.04045, vCol.rgb)); // tints are stored as sRGB
#ifdef ATLAS
  vL = vec2(luv.x, 1. - luv.y);
#else
  float sw = la.a * .02 * uSway;
  p += sw * vec3(sin(uTime * .9 + p.z * 5. + p.y * 1.3), 0., .8 * sin(uTime * .7 + p.x * 6. + p.y * 1.7));
  vA = dec(la.rgb);
  vB = dec(lb.rgb) * uFaint.y;
  vD = vec2(dec1(lb.a), dec1(lc.a)) * uFaint.x;
  vH = lc.rgb * lc.rgb * 4.;
  vPq = dec(ls.rgb) * uFaint.x;
  vQq = dec(lt.rgb) * uFaint.x;
#endif
#ifdef MOVE
  vec3 nn = n * n, r0 = nn.x * (n.x > 0. ? uAmb0[0] : uAmb0[1]) + nn.y * (n.y > 0. ? uAmb0[2] : uAmb0[3]) + nn.z * (n.z > 0. ? uAmb0[4] : uAmb0[5]);
  vSelf = clamp(sqrt((dot(vA, vec3(.2, .7, .1)) + dot(vB, vec3(.6, 2.1, .3)) + .02) / (dot(r0, vec3(.2, .7, .1)) + .02)), .5, 1.1);
  p = (uMove * vec4(p, 1.)).xyz; n = mat3(uMove) * n;
#endif
  vP = p; vN = n;
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
}`
const FRAG = /* glsl */ `
precision highp float; precision highp int; precision highp samplerCube;
in vec3 vP; centroid in vec3 vN; in vec2 vUv; centroid in vec4 vCol;
#ifdef ATLAS
centroid in vec2 vL; uniform sampler2D lA, lB, lP, lQ, lH, lD;
#else
centroid in vec3 vA, vB, vH, vPq, vQq; centroid in vec2 vD;
#endif
#ifdef MOVE
in float vSelf; uniform vec3 uAmb[6]; uniform float uAway;
#endif
uniform vec3 cameraPosition;
uniform sampler2D tC, tN, tD; uniform samplerCube tEnv;
uniform vec3 uTint, uProbe, uBoxLo, uBoxHi, uRef, uGlow, uOnP, uOnQ, uTube, uArc;
uniform vec4 uMat; // rough, coat, relief, metal
uniform float uBias; // pictures are read a little sharper than the pixel grid asks for
uniform vec3 uMix; // blind closed, lamps, screen
uniform float uDetail, uEnvLod;
uniform vec4 uDesk, uFloorL, uGlobe[3], uSpot[NSPOT];
uniform vec3 uAim[NSPOT], uLampI[4], uLineA[NLINE + NHALO], uLineB[NLINE + NHALO]; // where the lamps are and how large; strength as baked of desk, bed, ceiling, floor
uniform vec2 uGloss; // roughness of the coat, sheen of cloth
uniform vec3 uPickLo, uPickHi, uPick; uniform float uMine; // the thing being looked at
uniform float uEye;
uniform vec3 uDusk; // what still comes in with the blinds down and the lamps off
uniform vec4 uWall; uniform vec3 uWallAim; // the arm lamp over the bed: where, how bright, which way
uniform vec3 uSunE, uSky; // the sun square on; one half of the window
#ifdef FLOOR
uniform sampler2D tMirror;
uniform mat4 uMirrorVP;
uniform vec2 uMirror; // strength, pixels per unit of angle
#endif
out vec4 outColor;
${LIGHT}
${PANES}
float lum(vec3 c){ return dot(c, vec3(.2126, .7152, .0722)); }
vec3 env(vec3 R, vec3 N, float r){
  R = normalize(mix(R, N, r * r * r * r));
  // Parallax: meet the room's own walls, not infinity
  vec3 t = max((uBoxHi - vP) / R, (uBoxLo - vP) / R);
  float far = max(min(t.x, min(t.y, t.z)), .02); vec3 d = vP + R * far - uProbe;
  // What is close to the surface is reflected sharper than what is far from it
  float k = 1. - r * clamp(sqrt(far / length(d)), .45, 1.25); k = max(k, 0.);
  return textureLod(tEnv, d, uEnvLod * (1. - k * k)).rgb;
}
vec4 toward(vec3 p){ vec3 l = p - vP; float d2 = dot(l, l); return vec4(l * inversesqrt(d2), d2); }
// How much of a spot goes this way: a tight beam inside a wide faint one, as blender/light.py makes them
float cone(vec3 L, vec3 aim){
  float c = -dot(L, aim);
  return (110. * smoothstep(.9272, 1., c) + 44. * smoothstep(.5736, 1., c)) / 154.;
}
vec3 line(int from, int n){
  vec3 best = vec3(0.); float near = 1e9;
  for (int i = from; i < from + n; i++) {
    vec3 a = uLineA[i] - vP, b = uLineB[i] - uLineA[i];
    vec3 l = a + b * clamp(-dot(a, b) / dot(b, b), 0., 1.);
    float d = dot(l, l);
    if (d < near) {
      near = d;
      best = l;
    }
  }
  return best * inversesqrt(near + 1e-6);
}
vec2 ab(float r, float nv){
  vec4 q = r * vec4(-1., -.0275, -.572, .022) + vec4(1., .0425, 1.04, -.04);
  float a = min(q.x * q.x, exp2(-9.28 * nv)) * q.x + q.y;
  return vec2(-1.04, 1.04) * a + q.zw;
}
// GGX highlight of a small light of angular size s
float glint(vec3 N, vec3 V, vec3 L, float r, float s, float nv, out float vh){
  float a = min(r * r + s, 1.), a2 = a * a, nl = clamp(dot(N, L), 0., 1.);
  vec3 H = normalize(V + L);
  float nh = clamp(dot(N, H), 0., 1.);
  vh = clamp(dot(V, H), 0., 1.);
  float d = (nh * a2 - nh) * nh + 1.; float n = r * r / a; // a light with size spreads the same energy
  return nl * n * n * a2 / (3.14159 * d * d) * .5 / max(mix(2. * nl * nv, nl + nv, a), .02);
}
#ifdef FLOOR
// The lobe of the varnish, sampled by tilting the surface: so it is long towards you and narrow across, as on a real floor.
// Things that touch the floor stay sharp where they touch and dissolve with height
vec3 mirror(vec3 V, vec3 N, float a, int n, vec3 other){
  vec4 q = uMirrorVP * vec4(vP, 1.);
  float h = textureLod(tMirror, q.xy / q.w * .5 + .5, 3.).a, far = min(h, 2.6) / max(V.y, .10) + .01;
  float lod = clamp(log2(max(a * far / (far + distance(cameraPosition, vP)) * uMirror.y * (n > 4 ? 1.1 : 1.6), 1.)), 0., 6.);
  vec3 c = vec3(0.);
  for (int i = 0; i < n; i++) {
    float u = (float(i) + .5) / float(n), t = a * sqrt(u / (1.06 - u)), f = float(i) * 2.39996 + .6;
    vec3 R = reflect(-V, normalize(N + vec3(cos(f), 0., sin(f)) * t));
    R.y = max(R.y, .03);
    q = uMirrorVP * vec4(vP + R * min(far * max(V.y, .10) / R.y, 6.), 1.);
    vec2 p = q.xy / q.w * .5 + .5, e = min(p, 1. - p);
    c += mix(other, textureLod(tMirror, p, lod).rgb, smoothstep(-.01, .03, min(e.x, e.y)));
  }
  return mix(other, c / float(n), uMirror.x);
}
#endif
void main(){
  vec3 V = normalize(cameraPosition - vP), Ng = normalize(vN);
  if (!gl_FrontFacing) Ng = -Ng;
  vec2 st = vec2(vUv.x, 1. - vUv.y);
  vec4 tc = texture(tC, st, uBias); float cover = 1.;
#ifdef CUTOUT
  cover = clamp((tc.a - .5) / max(fwidth(tc.a), 1e-3) + .5, 0., 1.);
  if (cover < .02) discard;
#endif
#ifdef DECAL
  if (tc.a < .02) discard;
#endif
  vec3 alb = tc.rgb * uTint * vCol.rgb;
#ifdef ATLAS
  vec3 A = dec(texture(lA, vL).rgb), Bk = dec(texture(lB, vL).rgb) * uFaint.y, P = dec(texture(lP, vL).rgb) * uFaint.x, Q = dec(texture(lQ, vL).rgb) * uFaint.x, H = texture(lH, vL).rgb;
  vec2 D = dec(texture(lD, vL).rgb).xy * uFaint.x;
  H *= H * 4.;
#else
  vec3 A = vA, Bk = vB, P = vPq, Q = vQq, H = vH; vec2 D = vD;
#endif
  // Every lamp keeps its own brightness and shares one colour of bounced light
  vec3 day = mix(A, Bk, uMix.x), lamp = H * (dot(P, uOnP) + dot(Q, uOnQ) + (dot(P, vec3(.3, .9, 1.6)) + dot(Q, vec3(1., .30, .15))) * uDusk) /* mostly by way of the ceiling: the hidden strips would look as if they were on */, scr = uTube * D.x * uMix.z + uArc * D.y;
#ifdef SHADE
  // A lit linen drum: brightest level with the bulb and where you look straight at the cloth, amber towards its edges. As baked it is
  // so much brighter than the room that every thread of it would burn out, so it is painted at the strength the film can hold
  float near_ = vP.y - uFloorL.y, core = exp(-near_ * near_ / .0055) * pow(clamp(abs(dot(Ng, V)), 0., 1.), .8);
  vec3 linen = tc.rgb * mix(vec3(1., .31, .07), vec3(1., .53, .20), core) * (.85 + 3.1 * core) * min(uOnQ.x, 1.) / uEye;
  lamp -= H * Q.x * uOnQ.x;
#endif
#ifdef CHEAP
  // What the floor mirrors: colour and light only, and how high it is, so the reflection can blur with distance
  outColor = vec4(alb * (day + lamp + scr) * (1. - .45 * uMat.w) + uGlow * alb, vP.y);
#else
  float rough = uMat.x; vec3 nt = vec3(0., 0., 1.);
#ifdef DETAIL
  vec2 du = st * uDetail; vec4 dn = texture(tN, du, uBias); vec3 dc = texture(tD, du, uBias).rgb;
  alb *= dc; nt = vec3((dn.xy * 2. - 1.) * uMat.z, 1.); rough *= dn.z;
  vec2 duv = vUv * uDetail;
#else
  vec2 duv = vUv;
  #ifdef RELIEF
  vec4 dn = texture(tN, st, uBias); nt = vec3((dn.xy * 2. - 1.) * uMat.z, 1.); rough *= dn.z;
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
  float sunny = sunAt(vP, .03, 0.) * (1. - uMix.x), sunN = max(dot(Ng, -SUNDIR), 0.);
  // The sun's own share of the baked light, from how bright this spot is against full sun
  sunny *= smoothstep(.3, .75, lum(day) / max(lum(uSunE) * .3183 * sunN, .05));
#if defined(RELIEF) || defined(DETAIL)
  // The bake knows how much light arrives, not from where. The window, lamps and sun give the direction
  vec3 w = vec3(-2.5, clamp(vP.y, 1., 2.2), clamp(vP.z, -1.5, .2));
  vec3 Ld = normalize(mix(normalize(w - vP), -SUNDIR, clamp(sunny * 1.2, 0., 1.)));
  vec3 pl = P * uOnP, ql = Q * uOnQ, down = vec3(0., 1e-3, 0.), Ls = toward(uDesk.xyz).xyz * pl.x + toward(uGlobe[0].xyz).xyz * pl.y + toward(uFloorL.xyz).xyz * ql.x;
  if (pl.z > 0.) {
    for (int i = 0; i < NSPOT; i++) {
      vec4 l = toward(uSpot[i].xyz);
      down += l.xyz * cone(l.xyz, uAim[i]) / l.w;
    }
    Ls += normalize(down) * pl.z;
  }
  // LED lines light a surface from the nearest point of the nearest line; only worth finding close to one
  if (ql.y > .2 * (pl.x + pl.y + pl.z + ql.x)) Ls += line(0, NLINE) * ql.y;
  if (ql.z > .2 * (pl.x + pl.y + pl.z + ql.x)) Ls += line(NLINE, NHALO) * ql.z;
  vec3 Ll = normalize(Ls + Ng * 1e-3);
  #define REL(L) ((.42 + max(dot(N, L), 0.)) / (.42 + max(dot(Ng, L), 0.)))
  day *= clamp(REL(Ld), .3, 1.9); lamp *= clamp(REL(Ll), .3, 1.9);
#endif
  vec3 E = day + lamp + scr;
#ifdef MOVE
  // Away from where it was baked: the light of the place it is in now, and the sun if it is in the beam
  vec3 nn = N * N, now = nn.x * (N.x > 0. ? uAmb[0] : uAmb[1]) + nn.y * (N.y > 0. ? uAmb[2] : uAmb[3]) + nn.z * (N.z > 0. ? uAmb[4] : uAmb[5]);
  float beam = sunAt(vP, .03, uMix.x);
  E = mix(E, now * vSelf + uSunE * .3183 * max(dot(N, -SUNDIR), 0.) * beam, uAway);
  sunny = mix(sunny, beam, uAway);
#endif
  // The arm lamp over the bed is not in the bake, so it lights things directly: a soft cone that fades with distance
  if (uWall.w > .001) {
    vec4 to = toward(uWall.xyz); float c = -dot(to.xyz, uWallAim);
    E += vec3(1., .60, .30) * (uWall.w * 4.2 * (smoothstep(.62, .92, c) + .35 * smoothstep(.30, .75, c)) * max(dot(N, to.xyz), 0.) / (to.w + .02) * smoothstep(.20, .45, vP.y) * .3183);
  }
  float nv = clamp(dot(N, V), .001, 1.), le = lum(E);
  // Corners that get little light also see little to reflect. The window's own frame stands in its opening, where the
  // panorama taken in the middle of the room would put the whole bright sky on every ledge
  float occ = pow(clamp(le / max(lum(uRef), .001), .001, 1.), .35) * mix(.16, 1., smoothstep(-2.56, -2.34, vP.x));
  // A surface this dull mirrors over a wide angle, and its relief is already part of that: following each stroke of it
  // would draw the edge of the window along every one
  vec3 Nr = normalize(mix(N, Ng, .92 * smoothstep(.42, .80, rough)));
  vec3 R = reflect(-V, Nr);
  R = normalize(R + Ng * max(0., -dot(R, Ng)) * 1.2);
  vec3 F0 = mix(vec3(.04), alb, uMat.w); vec2 f = ab(rough, nv);
  vec3 seen = env(R, Nr, rough) * occ;
#ifdef COAT
  #ifdef FLOOR
  vec3 Nc = normalize(mix(Ng, N, .05)); // honed flat: its veins are colour, not relief
  #else
  vec3 Nc = normalize(mix(Ng, N, .25));
  #endif
  float ncv = clamp(dot(Nc, V), .001, 1.);
  float fc = min((.04 + .96 * pow(1. - ncv, 5.)) * uMat.y, 1.);
  vec3 Rc = reflect(-V, Nc); Rc = normalize(Rc + Ng * max(0., -dot(Rc, Ng)) * 1.2);
  vec3 top = env(Rc, Nc, uGloss.x) * occ;
#endif
#ifdef FLOOR
  // The stone itself is dull: what it adds under the sealed surface needs few samples
  seen = mirror(V, Nr, rough * rough, 4, seen);
  #ifdef COAT
  top = mirror(V, Nc, uGloss.x * uGloss.x, 6, top);
  #endif
#endif
  // Highlights of the lights themselves. The bake says which of them this spot can see
  vec3 hot = vec3(0.), hotc = vec3(0.);
  float vh;
#ifndef LOW
  // Rough things pick up the window over a wide angle, most of all where its light only grazes them. The filtered panorama misses that
  float broad = smoothstep(.40, .85, rough) * (1. - uMix.x);
  if (broad > 0.) for (int i = -1; i < 2; i += 2) {
    vec3 l = vec3(-2.5, 1.62, -.65 + float(i) * .42) - vP;
    float d2 = dot(l, l) + .25;
    l *= inversesqrt(dot(l, l));
    hot += uSky * max(-l.x, 0.) / d2 * glint(Nr, V, l, rough, .10, nv, vh) * (F0 + (1. - F0) * pow(1. - vh, 5.)) * broad * occ * occ;
  }
#endif
  {
    float g = glint(N, V, -SUNDIR, rough, .010, nv, vh) * sunny;
    hot += uSunE * g * (F0 + (1. - F0) * pow(1. - vh, 5.));
  }
#ifndef FABRIC
  #ifdef COAT
  hotc += uSunE * glint(Nc, V, -SUNDIR, uGloss.x, .010, ncv, vh) * sunny * (.04 + .96 * pow(1. - vh, 5.));
  #endif
  #ifndef LOW
  for (int i = 0; i < 2 + NGLOBE + NSPOT; i++) {
    int s = i - 2 - NGLOBE;
    vec4 l = i == 0 ? uDesk : i == 1 ? uFloorL : s < 0 ? uGlobe[i - 2] : uSpot[s], to = toward(l.xyz);
    float on, got;
    vec3 I;
    if (i == 0) {
      on = uOnP.x;
      got = P.x;
      I = uLampI[0];
    }
    else if (i == 1) {
      on = uOnQ.x;
      got = Q.x;
      I = uLampI[3];
    }
    else if (s < 0) {
      on = uOnP.y;
      got = P.y;
      I = uLampI[1];
    }
    else {
      on = uOnP.z * cone(to.xyz, uAim[s]);
      got = P.z;
      I = uLampI[2];
    }
    if (on < .01 || dot(Ng, to.xyz) < 0.) continue;
    float vis = smoothstep(.2, .8, got * 3.14159 * to.w / (lum(I) * min(on, 1.) * max(dot(Ng, to.xyz), .04)));
    #ifdef MOVE
    vis = mix(vis, 1., uAway);
    #endif
    I *= on * vis / to.w; float size = l.w / sqrt(to.w) * .5;
    hot += I * glint(Nr, V, to.xyz, rough, size, nv, vh) * (F0 + (1. - F0) * pow(1. - vh, 5.));
    #ifdef COAT
    hotc += I * glint(Nc, V, to.xyz, uGloss.x, size, ncv, vh) * (.04 + .96 * pow(1. - vh, 5.));
    #endif
  }
  #endif
#endif
  vec3 c = alb * E * (1. - uMat.w) * (1. - .04 * f.x - f.y * .6) + seen * (F0 * f.x + f.y) + min(hot, vec3(24.));
#ifdef FABRIC
  // Loose fibres at the edge of cloth catch the light
  c += E * mix(alb, vec3(sqrt(lum(alb))), .5) * pow(1. - nv, 3.5) * uGloss.y;
#endif
#ifdef COAT
  c = c * (1. - fc) + top * fc + min(hotc * uMat.y, vec3(24.));
#endif
  c += uGlow * alb;
#ifdef SHADE
  c += linen;
#endif
  if (uPick.x > 0.) {
    // What you are looking at: a little lift, more at its edges, as if you had leaned towards it
    vec3 e = min(vec3(.015), (uPickHi - uPickLo) * .2), q = smoothstep(vec3(0.), e, vP - uPickLo) * smoothstep(vec3(0.), e, uPickHi - vP);
    c += max(uMine, q.x * q.y * q.z) * uPick.x * uPick.y * (alb * .5 + (alb * .6 + .10) * pow(1. - nv, 2.5) * 1.8) * vec3(1., .86, .68);
  }
#ifdef DECAL
  outColor = vec4(c, tc.a);
#else
  outColor = vec4(c, cover);
#endif
#endif
}`

export function surface(shared, own, defines) {
  const d = { ...defines }
  for (const k in d) if (d[k] === false) delete d[k]
  const both = d.TWOSIDE
  delete d.TWOSIDE
  const m = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    defines: d,
    uniforms: { ...shared, ...own },
    side: both ? THREE.DoubleSide : THREE.FrontSide,
    transparent: !!d.DECAL
  })
  m.alphaToCoverage = !!d.CUTOUT
  return m
}
// The same thing with nothing but colour and light, for the floor's reflection
export function plain(mat) {
  const { FLOOR, COAT, RELIEF, DETAIL, FABRIC, LOW, ...d } = mat.defines,
    k = { CHEAP: true, ...d }
  return new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    defines: k,
    uniforms: mat.uniforms,
    side: mat.side
  })
}
