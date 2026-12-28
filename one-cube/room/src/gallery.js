// The poster wall. The pictures are one sheet (gallery/atlas.webp), drawn live, so that they can be swapped without a bake.
// The model gives the faces (live tag 'gallery', blender/gallery.py); gallery.json says what each one is.
import * as THREE from 'three'
import { BAKED } from './surface.js'
import WALL from '../gallery/gallery.json'

const [AW, AH] = WALL.atlas.size,
  KIND = { board: 1, record: 2 }
// Everything about a piece the page needs, and a box to aim at. c and n: its middle and the way it faces, w and h: its size
export const pieces = WALL.pieces.map(({ id, title, kind, alt, link, linkLabel, size: [w, h], centre: c, facing: n, lean }) => ({
  id,
  title,
  kind,
  alt,
  link,
  linkLabel,
  w,
  h,
  c,
  n,
  min: [c[0] - 0.012, c[1] - h / 2, c[2] - w / 2],
  max: [lean ? 2.49 : 2.5, c[1] + h / 2, c[2] + w / 2]
}))
export const piece = id => pieces.find(p => p.id === id)

// Returns what engine.js hands to liveMat, and the few calls that keep it up to date:
//   const G = gallery(room);  G && liveMat('gallery', G.body, G.uniforms, G.extra)
//   G.look(id|null)  the piece you point at: it brightens a little and comes forward
//   G.tick(dt)       every frame, in seconds; dt 0 or calm = true jumps to the end
export function gallery(room) {
  const live = room.live.gallery
  if (!live) return null
  const geo = live.geometry,
    uv = geo.attributes.uv,
    k = live.uv,
    n = uv.count,
    rect = new Float32Array(n * 4),
    info = new Float32Array(n * 4),
    mid = new Float32Array(n * 2)
  const rects = WALL.pieces.map(p => [p.rect[0] / AW, 1 - (p.rect[1] + p.rect[3]) / AH, p.rect[2] / AW, p.rect[3] / AH])
  for (let i = 0; i < n; i++) {
    const u = uv.getX(i) * k.x + k.z,
      v = uv.getY(i) * k.y + k.w,
      e = 0.0012,
      j = rects.findIndex(r => u > r[0] - e && u < r[0] + r[2] + e && v > r[1] - e && v < r[1] + r[3] + e),
      p = WALL.pieces[j]
    if (!p) continue
    rect.set(rects[j], i * 4)
    info.set([j, KIND[p.frame] || 0, ...p.size], i * 4)
    mid.set([p.centre[1], p.centre[2]], i * 2)
  }
  geo.setAttribute('rect', new THREE.BufferAttribute(rect, 4))
  geo.setAttribute('info', new THREE.BufferAttribute(info, 4))
  geo.setAttribute('mid', new THREE.BufferAttribute(mid, 2))

  // uPick: the piece pointed at and the one before it, each with how far it has come
  const U = { t: live.uniforms.tC, uPick: { value: new THREE.Vector4(-1, 0, -1, 0) } },
    pick = U.uPick.value
  const extra = {
    vertexShader: `precision highp float;
      in vec4 position, rect, info;
      in vec3 normal;
      in vec2 uv, mid;
      uniform mat4 viewMatrix, projectionMatrix;
      uniform vec3 uLo, uHi;
      uniform vec4 uUv, uPick;
      out vec3 vP, vN;
      out vec2 v;
      out vec4 vR, vI;
      out float vOn;
      out vec3 vLit;
      ${BAKED}
      void main(){
        vP = mix(uLo, uHi, position.xyz);
        vN = normal;
        v = uv * uUv.xy + uUv.zw;
        vR = rect;
        vI = info;
        vLit = baked();
        vOn = max(uPick.y * step(abs(info.x - uPick.x), .5), uPick.w * step(abs(info.x - uPick.z), .5));
        // Boards come off the wall; behind a frame the print only swells, hidden by the lip
        vP.yz = mid + (vP.yz - mid) * (1. + .014 * vOn * step(info.y, 1.5));
        vP.x -= vOn * (info.y == 1. ? .012 : .0022);
        gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.); }`
  }
  const body = `uniform sampler2D t; in vec4 vR, vI; in float vOn; in vec3 vLit;
    void main(){
      vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
      vec2 q = clamp((v - vR.xy) / vR.zw, 0., 1.), m = q * vI.zw;
      float framed = step(vI.y, .5);
      vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb, L = vLit;
      // The frame shades the print, most along the top
      L *= 1. - framed * (.34 * exp(-(vI.w - m.y) / .009) + .20 * exp(-min(min(m.x, vI.z - m.x), m.y) / .005));
      L += (L * .55 + vec3(.085, .064, .044)) * vOn;
      // Glass over framed prints, bare satin paper on the boards
      float r = mix(.62, .22, framed), f = fres(N, V);
      o = vec4(c * L + env(reflect(-V, N), r) * f * mix(.45, .40, framed), 1.);
      }`
  return {
    body,
    uniforms: U,
    extra,
    pieces,
    look(id) {
      const j = id ? WALL.pieces.findIndex(p => p.id === id) : -1
      if (j === pick.x) return
      if (pick.x >= 0) {
        pick.z = pick.x
        pick.w = pick.y
      }
      pick.x = j
      pick.y = 0
    },
    tick(dt, calm) {
      const a = calm || !dt ? 1 : 1 - Math.exp(-dt * 9)
      if (pick.x >= 0) pick.y += (1 - pick.y) * a
      pick.w -= pick.w * a
      return pick.y
    }
  }
}
