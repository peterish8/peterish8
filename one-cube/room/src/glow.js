// Things that give light, drawn live so that each follows its own lamp. The model only brings the shape: any mesh with
// live='ledStrip', 'ledHalo', 'globe', 'spotGlow', 'bulbFloor' or 'bulbPic' and bake='N'. No picture coordinates are needed.
// Brightness is chosen against the room, low enough to keep its colour.
// How much stronger the lamp really is goes into alpha, and post.js scatters that much round it.
const v3 = a => `vec3(${a.join()})`, OFF = 'vec3(.62, .59, .53) * here()' // the milky cover of a lamp that is off
// lamp: its place in LAMPS (room.js)
const on = i => `min(${i < 3 ? 'uOnP' : 'uOnQ'}[${i % 3}], 1.)`
const LOOK = 'vec3 N = normalize(vN), V = normalize(cameraPosition - vP); if (dot(N, V) < 0.) N = -N; float nv = dot(N, V);'
export function glows(liveMat, eye) {
  const u = { uEye: eye }, two = { side: 2 } // both faces: a strip is often a single thin sheet
  const tape = (tag, i, c, k, far) => liveMat(tag, `uniform float uEye; void main(){ ${LOOK} float w = .55 + .45 * nv; o = vec4(mix(${OFF}, ${v3(c)} * ${k.toFixed(1)} * w / uEye, ${on(i)}) + env(reflect(-V, N), .35) * fres(N, V) * .5, 3. + ${far.toFixed(1)} * ${on(i)}); }`, u, two)
  tape('ledStrip', 4, [1, .62, .25], 3.4, 4); tape('ledHalo', 5, [1, .58, .21], 3.4, 4)
  // Blown opal glass: light scatters in its wall, so it is brightest where you look straight through and darkens at the rim. The lamp sits a little above the middle
  liveMat('globe', `uniform float uEye; void main(){ ${LOOK} float rim = pow(nv, .55), warm = smoothstep(.0, .55, nv);
    vec3 lit = mix(vec3(1., .50, .17), vec3(1., .80, .50), warm) * (4. + 7. * rim) * (1. + .15 * N.y) / uEye, off = vec3(.80, .77, .71) * here() * (.62 + .38 * N.y * .5 + .19);
    o = vec4(mix(off, lit, ${on(1)}) + env(reflect(-V, N), .03) * fres(N, V) * .9, 3. + 3. * ${on(1)}); }`, u)
  // The lens of a spot is blinding from inside its beam and only bright from the side
  liveMat('spotGlow', `uniform float uEye; void main(){ ${LOOK} o = vec4(mix(${OFF} * .5, vec3(1., .74, .46) * (1.6 + 3. * pow(nv, 5.)) / uEye, ${on(2)}), 3. + (1. + 7. * pow(nv, 5.)) * ${on(2)}); }`, u, two)
  const bulb = (tag, i, k) => liveMat(tag, `uniform float uEye; void main(){ ${LOOK} o = vec4(mix(${OFF}, vec3(1., .64, .33) * ${k.toFixed(1)} * (.6 + .4 * nv) / uEye, ${on(i)}), 3. + 4. * ${on(i)}); }`, u, two)
  bulb('bulbFloor', 3, 4); bulb('bulbPic', 2, 3)
}
