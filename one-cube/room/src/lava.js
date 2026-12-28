// A lava lamp: wax in warm oil, drawn inside the glass. The model only has to bring the glass itself, one closed lathe
// about a vertical axis, live='lava', bake='N'. Its outline is read from the mesh, so any shape works.
import * as THREE from 'three'
const N = 16
export function lava(geometry, lo, hi, box) {
  const p = geometry.attributes.position.array,
    r = new Float32Array(N),
    cx = (box.min.x + box.max.x) / 2,
    cz = (box.min.z + box.max.z) / 2,
    H = box.max.y - box.min.y
  for (let i = 0; i < p.length; i += 4) {
    const x = lo.x + (p[i] / 65535) * (hi.x - lo.x) - cx,
      y = ((lo.y + (p[i + 1] / 65535) * (hi.y - lo.y) - box.min.y) / H) * (N - 1),
      z = lo.z + (p[i + 2] / 65535) * (hi.z - lo.z) - cz,
      k = Math.max(0, Math.min(N - 1, Math.round(y)))
    r[k] = Math.max(r[k], Math.hypot(x, z))
  }
  // Rings the mesh has no points on take the line between their neighbours
  for (let i = 0; i < N; i++)
    if (!r[i]) {
      let a = i,
        b = i
      while (a > 0 && !r[a]) a--
      while (b < N - 1 && !r[b]) b++
      r[i] = !r[a] ? r[b] : !r[b] ? r[a] : r[a] + ((r[b] - r[a]) * (i - a)) / (b - a)
    }
  const u = {
    uAxis: { value: new THREE.Vector4(cx, box.min.y, cz, H) },
    uR: { value: r },
    uPhase: { value: 40 },
    uHeat: { value: 1 },
    uGlow: { value: 1 },
    uEyes: { value: 1 },
    uWax: { value: new THREE.Vector3(1, 0.23, 0.035) },
    uOil: { value: new THREE.Vector3(0.62, 0.1, 0.035) }
  }
  return {
    uniforms: u,
    // on: 0 or 1. The bulb follows at once, the wax takes its time to rise and to settle
    step(dt, on, eye) {
      const near = (a, b, k) => a + (b - a) * (1 - Math.exp(-k * dt))
      u.uGlow.value = near(u.uGlow.value, on, 9)
      u.uHeat.value = near(u.uHeat.value, on, 0.12)
      u.uPhase.value += dt * (0.05 + 0.95 * u.uHeat.value)
      u.uEyes.value = eye
    },
    body: /* glsl */ `uniform vec4 uAxis; uniform float uR[${N}], uPhase, uHeat, uGlow, uEyes; uniform vec3 uWax, uOil;
    float wall(float y){
      float k = clamp(y / uAxis.w, 0., 1.) * ${(N - 1).toFixed(1)}, i = min(floor(k), ${(N - 2).toFixed(1)});
      return mix(uR[int(i)], uR[int(i) + 1], k - i);
    }
    float join(float a, float b, float k){
      float h = max(k - abs(a - b), 0.) / k;
      return min(a, b) - h * h * k * .25;
    }
    float wax(vec3 p){
      float h = uAxis.w, R = wall(h * .3), d = p.y - h * (.045 + .10 * (1. - uHeat)) - R * .10 * sin(p.x / R * 2. + uPhase * .2);
      // the pool it comes from
      d = join(d, h * .975 - p.y + R * .2 * (1. - uHeat), R * .5);
      for (int i = 0; i < 6; i++) {
        float f = float(i), t = uPhase * (.085 + .021 * f) + f * 2.4, y = h * mix(.04, .5 - .47 * cos(t), uHeat), v = sin(t), s = R * (.52 - .055 * f) * (.92 + .08 * sin(t * 2.3 + f));
        vec3 c = vec3(cos(f * 2.1 + t * .31), 0., sin(f * 1.7 + t * .27)) * max(wall(y) - s, 0.) * .55;
        c.y = y;
        d = join(d, length((p - c) * vec3(1. + .12 * v * v, 1. / (1. + .30 * v * v), 1. + .12 * v * v)) - s, R * .55);
      }
      return max(d, length(p.xz) - wall(p.y) + .0035);
    }
    void main(){
      vec3 N = normalize(vN), V = normalize(cameraPosition - vP), r = refract(-V, N, 1. / 1.25), p = vP - uAxis.xyz;
      float t = .001, h = uAxis.w, d = 1.;
      bool hit = false;
      for (int i = 0; i < 40; i++) {
        vec3 q = p + r * t;
        d = wax(q);
        if (d < .0006) {
          hit = true;
          break;
        }
        t += max(d * .8, .0008);
        if (length((p + r * t).xz) > wall(p.y + r.y * t) + .002 || q.y < 0. || q.y > h) break;
      }
      if (!hit) t = min(max(-2. * dot(p.xz, r.xz) / max(dot(r.xz, r.xz), .05), 0.), .2);
      vec3 q = p + r * t, L = here();
      float up = clamp((p.y + r.y * t * .5) / h, 0., 1.), lamp = uGlow / uEyes;
      // Oil: lit from below, deeper where you look through more of it
      vec3 thick = exp(-(1.05 - uOil) * t / wall(h * .4) * .9), c = uOil * (lamp * (1.5 * exp(-up * 2.6) + .16) + L * .35) * (1.2 - .5 * thick);
      if (hit) {
        const vec2 e = vec2(.0012, 0.);
        vec3 n = normalize(vec3(wax(q + e.xyy) - wax(q - e.xyy), wax(q + e.yxy) - wax(q - e.yxy), wax(q + e.yyx) - wax(q - e.yyx)));
        float under = .5 - .5 * n.y, rim = pow(1. - clamp(dot(n, -r), 0., 1.), 2.); // wax glows through: strongest underneath and at thin edges
        c = uWax * (lamp * (3.4 * exp(-up * 2.7) * (.16 + .84 * under * under) + .30 + .45 * rim) + L * (.45 + .35 * n.y)) * mix(vec3(1.), thick, .45);
        c += vec3(.30, .17, .02) * lamp * exp(-up * 4.) * under;
      }
      float f = fres(N, V);
      o = vec4(c * (1. - f) * (.55 + .45 * smoothstep(0., .35, dot(N, V))) + env(reflect(-V, N), .05) * f, 1.);
    }`
  }
}
