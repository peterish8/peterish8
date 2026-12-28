// Unpacks the baked scene and turns it into draw calls.
//
// Moving something. Every piece modelled with live='mvName' has room.moves.mvName:
//   .value          Matrix4, world to world: where the piece is now, compared with where it was baked. Write only this.
//   .box            its Box3 as baked, .at its middle
//   .shade          0..1, how strong a shadow it throws once moved (1 unless you set it; 0 for something held in the hand)
// Each frame settle() compares the matrix with rest. Over the first few centimetres the piece goes over from its baked
// light to room.lightAt(its place) plus the sun if it is in the beam, and starts to throw a soft contact shadow and a
// sun shadow on whatever is near (drawn in post.js, high and medium only, the 8 nearest pieces).
//   room.lightAt([x, y, z])   six Vector3, the light reaching a surface there that faces +x -x +y -y +z -z, with the
//                             lamps, blinds and screens as they are now. Use it for anything drawn by hand.
//   room.shade(key, box3, matrix, strength)   the same shadow for something that is not a baked piece; strength 0 removes it.
// The shadow baked under a piece at rest stays behind when it leaves, unless the bake left it out (see meta.free).
// room.pick is described in engine.js.
import * as THREE from 'three'
import MATS from '../materials.json'
import { surface, plain, LIGHT, PANES } from './surface.js'
import { W, D, H, WINDOW, SUN, PROBE, CARVED, WALL_LAMP, colliders } from './layout.js'
import { shapeOf } from './shape.js'
import { cut, keycaps } from './carve.js'

// In the order they are packed: three to a picture
export const LAMPS = ['desk', 'bed', 'ceiling', 'floor', 'strip', 'halo']
// How bright one source of each kind is as blender/light.py sets it, for highlights: colour times watts over 4 pi, and its size
const POINT = {
  desk: [70, [1, 0.62, 0.32], 0.03],
  bed: [17, [1, 0.66, 0.36], 0.055],
  ceiling: [154, [1, 0.7, 0.42], 0.02],
  floor: [42, [1, 0.62, 0.32], 0.035]
}
// What comes round the edges of closed blinds, as a share of the lamps' light
const DUSK = [0.125, 0.16, 0.23]
const SUN_E = [12.5, 8.25, 4.5],
  GLOW = [3.7, 4.3, 4.8] // sunlight square on, and what the window really looks like beside a room this dark
// Pieces whose picture the page paints itself, on a surface lit like the rest (engine.js, picture())
const PAINTED = ['cat', 'brand', 'art', 'logos', 'gallery']
const V3 = a => new THREE.Vector3(...a)
const six = () => Array.from({ length: 6 }, () => new THREE.Vector3())
const lin = h => new THREE.Color(h) // hex is sRGB, stored linear

// Pack: u32 header length, JSON header {files:{name:[offset,length]}}, then the files
export async function unpack(buf) {
  const n = new DataView(buf.buffer, buf.byteOffset, 4).getUint32(0, true),
    head = JSON.parse(new TextDecoder().decode(buf.subarray(4, 4 + n)))
  const base = 4 + n,
    file = k => {
      const f = head.files[k]
      if (!f) throw new Error('missing ' + k)
      return buf.subarray(base + f[0], base + f[0] + f[1])
    }
  const meta = JSON.parse(new TextDecoder().decode(await gunzip(file('scene.json.gz'))))
  return { names: Object.keys(head.files), file, meta, bin: undelta(await gunzip(file('scene.bin.gz')), meta) }
}
// The other half of planes() in blender/export.py: [bytes per number, numbers per vertex, numbers stored]
const STREAMS = {
  p: [2, 4, 3],
  n: [1, 4, 3],
  u: [2, 2, 2],
  c: [1, 4, 4],
  l: [2, 2, 2],
  x: [1, 4, 4],
  y: [1, 4, 4],
  z: [1, 4, 4],
  s: [1, 4, 3],
  t: [1, 4, 3]
}
export function undelta(src, meta) {
  const out = new Uint8Array(meta.raw),
    b16 = new Uint16Array(out.buffer, 0, meta.raw >> 1),
    b32 = new Uint32Array(out.buffer, 0, meta.raw >> 2)
  let at = 0
  for (const [k, [size, per, use]] of Object.entries(STREAMS)) {
    const list = meta.groups.filter(g => g[k] !== undefined),
      all = list.reduce((n, g) => n + g.nv * use, 0)
    for (const g of list)
      for (let c = 0; c < use; c++) {
        let v = 0
        if (size === 1) for (let o = g[k] + c, e = o + g.nv * per; o < e; o += per) out[o] = v = (v + src[at++]) & 255
        else
          for (let o = (g[k] >> 1) + c, e = o + g.nv * per; o < e; o += per) {
            const z = src[at] | (src[all + at++] << 8)
            b16[o] = v = (v + ((z >> 1) ^ -(z & 1))) & 65535
          }
      }
    if (size === 2) at += all
  }
  const all = meta.groups.reduce((n, g) => n + g.ni, 0)
  for (const g of meta.groups) {
    const to = g.i16 ? b16 : b32,
      o = g.i16 ? g.idx >> 1 : g.idx >> 2
    let top = 0
    for (let i = 0; i < g.ni; i++, at++) {
      const v = top - (src[at] | (src[all + at] << 8) | (src[2 * all + at] << 16))
      to[o + i] = v
      if (v >= top) top = v + 1
    }
  }
  out.set(src.subarray(at + 2 * all), meta.rest)
  return out
}
async function gunzip(b) {
  const s = new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))
  return new Uint8Array(await new Response(s).arrayBuffer())
}

export async function loadRoom(renderer, pack, { decode, canvas, tier, progress = () => {} }) {
  const { meta, bin } = pack,
    tex = {},
    aniso = Math.min(tier.aniso, renderer.capabilities.getMaxAnisotropy())
  const list = pack.names.filter(k => k.endsWith('.webp') && !k.startsWith('p/'))
  let done = 0
  await Promise.all(
    list.map(async k => {
      const name = k.slice(0, -5),
        t = await decode(pack.file(k), name === 'lmA_a' ? tier.light : /^lmA/.test(name) ? tier.lamp : 0),
        light = /^(lm|probe|city|sky)/.test(name)
      t.flipY = false
      t.wrapS = t.wrapT = light ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping
      t.colorSpace = /_c$|^prints/.test(name) ? THREE.SRGBColorSpace : THREE.NoColorSpace
      const mips = !/^(lm|probe|sky)/.test(name)
      t.generateMipmaps = mips
      t.minFilter = mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter
      t.magFilter = THREE.LinearFilter
      t.anisotropy = mips ? aniso : 1
      t.needsUpdate = true
      tex[name] = t
      progress(++done / list.length)
    })
  )

  // Each lamp's light is a grey picture of its own; three go into the channels of one
  for (const page of 'AB')
    for (const [k, n] of [
      ['p', 3],
      ['q', 3],
      ['d', 2]
    ]) {
      const s = Array.from({ length: n }, (_, i) => tex[`lm${page}_${k}${i}`]),
        w = s[0].image.width,
        rt = new THREE.WebGLRenderTarget(w, s[0].image.height, { depthBuffer: false })
      const q = quad('uniform sampler2D a, b, c; void main(){ o = vec4(texture(a, v).g, texture(b, v).g, texture(c, v).g, 1.); }', {
        a: { value: s[0] },
        b: { value: s[1] },
        c: { value: s[2] || s[1] }
      })
      renderer.setRenderTarget(rt)
      q.render(renderer)
      renderer.setRenderTarget(null)
      q.mat.dispose()
      for (let i = 0; i < n; i++) {
        s[i].dispose()
        delete tex[`lm${page}_${k}${i}`]
      }
      tex[`lm${page}_${k}`] = rt.texture
    }

  // lamps is the switch for all of them; each also has its own
  // wall is the arm lamp over the bed, which the bake leaves dark: its light is worked out here and it starts off
  const S = { closed: 0, lamps: 1, screen: 1, arcade: 1, on: { ...Object.fromEntries(LAMPS.map(k => [k, 1])), wall: 0 } }
  const lit = meta.lamps,
    lines = [...lit.lines, ...lit.halo],
    many = Math.max(1, lit.spots.length),
    rows = Math.max(1, lines.length)
  const fill3 = (l, n) => Array.from({ length: n }, (_, i) => V3(l[i] || l[0] || [0, -9, 0])),
    fill4 = (l, n) => Array.from({ length: n }, (_, i) => new THREE.Vector4(...(l[i] || l[0] || [0, -9, 0, 0.01])))
  const shared = {
    uFaint: { value: new THREE.Vector2(...meta.faint) },
    uK: { value: meta.k },
    uRange: { value: meta.range },
    uLo: { value: V3(meta.lo) },
    uHi: { value: V3(meta.hi) },
    uClosed: { value: 0 },
    uTime: { value: 0 },
    uSway: { value: 1 },
    uMix: { value: new THREE.Vector3(0, 1, 1) },
    tEnv: { value: null },
    uEnvLod: { value: 5 },
    uProbe: { value: V3(PROBE) },
    uBoxLo: { value: new THREE.Vector3(-W / 2 - 0.02, 0, -D / 2) },
    uBoxHi: { value: new THREE.Vector3(W / 2, H, D / 2) },
    uRef: { value: new THREE.Vector3(1, 1, 1) },
    uEye: { value: 1 }, // how far the eye has opened (engine.js)
    uDusk: { value: new THREE.Vector3() },
    uWall: { value: new THREE.Vector4(...WALL_LAMP.bulb, 0) },
    uWallAim: { value: V3(WALL_LAMP.aim).normalize() },
    uSunE: { value: V3(SUN_E) },
    uSky: { value: V3(GLOW).multiplyScalar(((1.36 * 1.94) / 2) * 0.67) },
    uLampI: { value: Object.values(POINT).map(([w, c]) => V3(c).multiplyScalar(w / (4 * Math.PI))) },
    uDesk: { value: new THREE.Vector4(...lit.desk, POINT.desk[2]) },
    uFloorL: { value: new THREE.Vector4(...lit.floor, POINT.floor[2]) },
    uGlobe: { value: fill4(lit.globes, 3) },
    uSpot: {
      value: fill4(
        lit.spots.map(p => [...p.slice(0, 3), POINT.ceiling[2]]),
        many
      )
    },
    uAim: {
      value: fill3(
        lit.spots.map(p => V3(p.slice(3)).normalize().toArray()),
        many
      )
    },
    uLineA: {
      value: fill3(
        lines.map(l => l[0]),
        rows
      )
    },
    uLineB: {
      value: fill3(
        lines.map(l => l[1]),
        rows
      )
    },
    uBias: { value: tier.bias ?? -0.5 },
    uBelow: { value: 0 },
    uPickLo: { value: new THREE.Vector3(9, 9, 9) },
    uPickHi: { value: new THREE.Vector3(-9, -9, -9) },
    uPick: { value: new THREE.Vector3() },
    uMine: { value: 0 },
    tMirror: { value: null },
    uMirrorVP: { value: new THREE.Matrix4() },
    uMirror: { value: new THREE.Vector2(0, 1) },
    uOnP: { value: new THREE.Vector3(1, 1, 1) },
    uOnQ: { value: new THREE.Vector3(1, 1, 1) },
    uTube: { value: V3(meta.tint.crt) },
    uArc: { value: new THREE.Vector3(0.5, 0.7, 0.8) }
  }
  const pages = {}
  for (const k of 'AB') pages[k] = Object.fromEntries([...'abpqhd'].map(s => ['l' + s.toUpperCase(), { value: tex[`lm${k}_${s}`] }]))
  const base = {
    NGLOBE: Math.min(3, Math.max(1, lit.globes.length)),
    NSPOT: many,
    NLINE: rows - lit.halo.length,
    NHALO: lit.halo.length,
    LOW: tier.name === 'low' || !tier.aux,
    SLAT_TOP: WINDOW.y1.toFixed(4),
    SLAT_GAP: ((WINDOW.y1 - WINDOW.y0 - 0.125) / 27).toFixed(6),
    SLAT_X: (-W / 2 - 0.035).toFixed(4)
  }
  const white = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1)
  white.needsUpdate = true
  const buf = (o, T, n) => {
    const a = bin.byteOffset + o
    return new T(bin.buffer.slice(a, a + n * T.BYTES_PER_ELEMENT))
  }
  const scene = new THREE.Scene()
  scene.matrixWorldAutoUpdate = false
  const live = {},
    moves = {},
    stickers = { value: Array.from({ length: 54 }, () => new THREE.Vector3(1, 1, 1)) }

  function mover(tag, box) {
    const m = (moves[tag] ||= {
      value: new THREE.Matrix4(),
      box: new THREE.Box3(),
      at: new THREE.Vector3(),
      shade: 1,
      away: { value: 0 },
      amb: { value: six() },
      amb0: { value: six() }
    })
    m.box.union(box)
    m.box.getCenter(m.at)
    return { uMove: m, uAway: m.away, uAmb: m.amb, uAmb0: m.amb0 }
  }
  function geometry(g) {
    const G = new THREE.BufferGeometry(),
      at = (k, T, n, size, norm = true) => G.setAttribute(k, new THREE.BufferAttribute(buf(g[n], T, g.nv * size), size, norm))
    at('position', Uint16Array, 'p', 4)
    at('normal', Int8Array, 'n', 4)
    at('uv', Uint16Array, 'u', 2)
    at('col', Uint8Array, 'c', 4)
    if (g.l !== undefined) at('luv', Uint16Array, 'l', 2)
    if (g.x !== undefined)
      for (const [a, k] of [
        ['la', 'x'],
        ['lb', 'y'],
        ['lc', 'z'],
        ['ls', 's'],
        ['lt', 't']
      ])
        at(a, Uint8Array, k, 4)
    G.setIndex(new THREE.BufferAttribute(buf(g.idx, g.i16 ? Uint16Array : Uint32Array, g.ni), 1))
    const b = new THREE.Box3(V3(g.box[0]), V3(g.box[1]))
    if (g.kind === 'S') {
      b.min.y = WINDOW.y0
      b.max.y = WINDOW.y1
    }
    G.boundingBox = b
    G.boundingSphere = b.getBoundingSphere(new THREE.Sphere())
    return G
  }
  // The floor is whatever material asks for a mirror
  const shiny = n => !!MATS[n]?.mirror || n === 'floor'
  for (const g of meta.groups) {
    const m = MATS[g.mat],
      ph = meta.ph[g.mat],
      tag = g.kind.length > 2 ? g.kind.slice(2) : '',
      atlas = g.kind === 'A' || g.kind === 'B'
    const def = {
      ...base,
      ATLAS: atlas,
      SLAT: g.kind === 'S',
      STICKER: tag === 'sticker',
      SHADE: tag === 'shade',
      MOVE: tag.startsWith('mv')
    }
    const uv = new THREE.Vector4(g.uvs[0], g.uvs[1], g.uvo[0], g.uvo[1])
    let own
    if (ph) {
      own = {
        tC: { value: tex[ph.key + '_c'] },
        tN: { value: tex[ph.key + '_n'] },
        uTint: { value: new THREE.Color(1, 1, 1) },
        uMat: { value: new THREE.Vector4(1, 0, 1, ph.metal) },
        uGloss: { value: new THREE.Vector2(0.18, 0.3) }
      }
      Object.assign(def, { RELIEF: true, CUTOUT: ph.alpha, TWOSIDE: ph.alpha })
    } else {
      own = {
        tC: { value: m.atlas ? tex[m.atlas] : tex[m.tex + '_c'] },
        tN: { value: m.detail ? tex[m.detail + '_n'] : m.tex ? tex[m.tex + '_n'] : white },
        tD: { value: m.detail ? tex[m.detail + '_c'] : white },
        uDetail: { value: m.detailScale || 1 },
        uTint: { value: g.tint ? new THREE.Color(...g.tint) : lin(m.tint) },
        uMat: { value: new THREE.Vector4(m.rough, m.coat || 0, m.relief || 0, m.metal || 0) },
        uGloss: { value: new THREE.Vector2(m.coatRough || 0.18, m.sheen ?? 0.3) }
      }
      Object.assign(def, {
        RELIEF: !!m.tex && m.relief > 0,
        DETAIL: !!m.detail,
        COAT: (m.coat || 0) > 0,
        TWOSIDE: !!m.thin || /leaf|shade|paper|print/.test(g.mat),
        FABRIC: m.sheen > 0 || (/linen|knit|pile|weave|felt|wool/.test(m.tex || m.detail || '') && !m.metal),
        FLOOR: shiny(g.mat) && tier.mirror > 0
      })
    }
    const G = geometry(g)
    if ((tag && g.kind[0] === 'N') || PAINTED.includes(tag)) {
      live[tag] = {
        geometry: G,
        uv,
        box: G.boundingBox,
        near: meta.near[tag],
        uniforms: { ...shared, ...own, uUv: { value: uv }, uGlow: { value: new THREE.Vector3() } },
        def
      }
      continue
    }
    const mat = surface(
      shared,
      {
        ...own,
        uUv: { value: uv },
        uGlow: { value: new THREE.Vector3() },
        uMine: { value: 0 },
        ...(atlas ? pages[g.kind] : {}),
        ...(def.STICKER ? { uSticker: stickers } : {}),
        ...(def.MOVE ? mover(tag, G.boundingBox) : {})
      },
      def
    )
    const mesh = new THREE.Mesh(G, mat)
    mesh.name = g.kind + ':' + g.mat
    mesh.userData.tag = tag
    mesh.matrixAutoUpdate = false
    if (def.MOVE) mesh.userData.move = moves[tag]
    mesh.userData.def = def
    if (tag) {
      if (live[tag]) live[tag].box.union(G.boundingBox)
      else live[tag] = { mesh, box: G.boundingBox.clone() }
    }
    scene.add(mesh)
  }

  // Parts that move though the model stores them among the still ones
  for (const [tag, want] of Object.entries(CARVED))
    for (const m of scene.children.filter(m => m.name.startsWith('V:') && want.mats.test(m.name.slice(2)))) {
      const G = cut(m.geometry, want, meta.lo, meta.hi)
      if (!G) continue
      const box = G.boundingBox,
        mat = surface(
          shared,
          { ...m.material.uniforms, uGlow: { value: new THREE.Vector3() }, uMine: { value: 0 }, ...mover(tag, box) },
          { ...m.userData.def, MOVE: true }
        ),
        part = new THREE.Mesh(G, mat)
      part.name = `V_${tag}:${m.name.slice(2)}`
      part.matrixAutoUpdate = false
      Object.assign(part.userData, { tag, move: moves[tag], def: { ...m.userData.def, MOVE: true } })
      if (live[tag]) live[tag].box.union(box)
      else live[tag] = { mesh: part, box: box.clone() }
      scene.add(part)
    }
  const keys = scene.children.filter(m => m.name === 'V:keycap').flatMap(m => keycaps(m.geometry, meta.lo, meta.hi))
  // What each moving piece looks like to its shadow: its own axes, how far it reaches along them, how round it is
  for (const [tag, m] of Object.entries(moves)) m.shape = shapeOf(points(tag))
  function points(tag) {
    const out = []
    for (const m of scene.children)
      if (m.userData.tag === tag) {
        const P = m.geometry.attributes.position,
          step = Math.max(1, Math.ceil(P.count / 700))
        for (let i = 0; i < P.count; i += step)
          out.push([P.getX(i), P.getY(i), P.getZ(i)].map((x, a) => meta.lo[a] + (meta.hi[a] - meta.lo[a]) * x))
      }
    return out
  }

  // Moving pieces are many and small, and nearly all of them stand still. Those that do are drawn together, one call for
  // each material; a piece that stirs, or is looked at, leaves its bundle and is drawn by itself until it is back
  const bundles = []
  {
    const by = {}
    for (const m of scene.children) {
      const t = m.userData.tag
      if (m.userData.move && !meta.free.includes(t)) (by[m.name.slice(m.name.indexOf(':') + 1)] ||= []).push(m)
    }
    for (const [mat, list] of Object.entries(by)) {
      if (list.length < 2) continue
      const nv = list.reduce((n, m) => n + m.geometry.attributes.position.count, 0),
        G = new THREE.BufferGeometry(),
        uv = new Float32Array(nv * 2),
        index = [],
        parts = []
      let at = 0
      for (const [k, a] of Object.entries(list[0].geometry.attributes))
        if (k !== 'uv') G.setAttribute(k, new THREE.BufferAttribute(new a.array.constructor(nv * a.itemSize), a.itemSize, true))
      for (const m of list) {
        const g = m.geometry,
          n = g.attributes.position.count,
          u = m.material.uniforms.uUv.value,
          from = index.length
        for (const k in G.attributes) G.attributes[k].array.set(g.attributes[k].array, at * G.attributes[k].itemSize)
        for (let i = 0; i < n; i++) {
          uv[(at + i) * 2] = g.attributes.uv.getX(i) * u.x + u.z
          uv[(at + i) * 2 + 1] = g.attributes.uv.getY(i) * u.y + u.w
        }
        for (const i of g.index.array) index.push(i + at)
        at += n
        parts.push({ tag: m.userData.tag, from, to: index.length })
        m.userData.bundled = true
      }
      G.setAttribute('uv', new THREE.BufferAttribute(uv, 2))
      const all = Uint32Array.from(index)
      G.setIndex(new THREE.BufferAttribute(all.slice(), 1))
      G.boundingBox = list.reduce((b, m) => b.union(m.geometry.boundingBox), new THREE.Box3())
      G.boundingSphere = G.boundingBox.getBoundingSphere(new THREE.Sphere())
      const a = list[0].material,
        { MOVE, ...def } = a.defines,
        mesh = new THREE.Mesh(
          G,
          surface(
            shared,
            { ...a.uniforms, uUv: { value: new THREE.Vector4(1, 1, 0, 0) }, uMine: { value: 0 } },
            { ...def, TWOSIDE: a.side === THREE.DoubleSide }
          )
        )
      mesh.name = 'rest:' + mat
      mesh.matrixAutoUpdate = false
      scene.add(mesh)
      bundles.push({ mesh, parts, all })
    }
  }
  const alone = new Set(),
    looked = new Set()
  let gone = ''
  function bundle() {
    alone.clear()
    for (const [tag, m] of Object.entries(moves)) {
      const e = m.value.elements
      if (looked.has(tag) || !(e[0] === 1 && e[5] === 1 && e[10] === 1 && !e[1] && !e[2] && !e[6] && !e[12] && !e[13] && !e[14]))
        alone.add(tag)
    }
    const now = [...alone].join()
    if (now === gone) return
    gone = now
    for (const { mesh, parts, all } of bundles) {
      const i = mesh.geometry.index
      let n = 0
      for (const p of parts)
        if (!alone.has(p.tag)) {
          i.array.set(all.subarray(p.from, p.to), n)
          n += p.to - p.from
        }
      if (n !== mesh.geometry.drawRange.count) {
        mesh.geometry.setDrawRange(0, n)
        i.needsUpdate = true
      }
      mesh.visible = n > 0
    }
  }

  // The street: everything outside is lit and hazed already
  const cg = new THREE.BufferGeometry(),
    nq = meta.city.nv / 4,
    ci = new Uint16Array(nq * 6)
  for (let i = 0; i < nq; i++)
    ci.set(
      [0, 1, 2, 0, 2, 3].map(k => i * 4 + k),
      i * 6
    )
  cg.setAttribute('position', new THREE.BufferAttribute(buf(meta.city.p, Float32Array, meta.city.nv * 3), 3))
  cg.setAttribute('uv', new THREE.BufferAttribute(buf(meta.city.u, Uint16Array, meta.city.nv * 2), 2, true))
  cg.setIndex(new THREE.BufferAttribute(ci, 1))
  const out = {
    uFaint: shared.uFaint,
    uK: shared.uK,
    uRange: shared.uRange,
    uBelow: shared.uBelow,
    uClosed: shared.uClosed,
    uOut: { value: 0.7 },
    uGlow: { value: new THREE.Vector3() }
  } // The eye settles between the room and the street; so does this
  // Seen by the floor, the window glows; nothing outside shows but through the panes
  const THROUGH = `${LIGHT}${PANES} uniform float uOut, uBelow, uClosed; uniform vec3 uGlow, cameraPosition; vec3 shine(vec3 c, vec3 d){ if (uBelow <= 0.) return c * uOut; vec3 q = cameraPosition + d * ((${(WINDOW.x - 0.06).toFixed(3)} - cameraPosition.x) / min(d.x, -1e-4)); return (c * uOut + uGlow) * panes(q.yz, .02) * (1. - uClosed); }`
  const city = new THREE.Mesh(
    cg,
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      side: THREE.DoubleSide,
      uniforms: { ...out, t: { value: tex.city } },
      vertexShader: `
          precision highp float;
          in vec3 position;
          in vec2 uv;
          uniform mat4 viewMatrix, projectionMatrix;
          out vec2 v;
          out vec3 vP;
          void main(){
            vP = position;
            v = vec2(uv.x, 1. - uv.y);
            gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.);
          }
        `,
      fragmentShader: `precision highp float; in vec2 v; in vec3 vP; uniform sampler2D t; out vec4 o; ${THROUGH} void main(){ o = vec4(shine(dec(texture(t, v).rgb), vP - cameraPosition), 2.5); }`
    })
  )
  city.name = 'city'
  city.frustumCulled = false
  city.renderOrder = 1
  scene.add(city)
  const sky = new THREE.Mesh(
    new THREE.PlaneGeometry(2, 2),
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      depthWrite: false,
      uniforms: { ...out, t: { value: tex.sky }, uInv: { value: new THREE.Matrix4() } },
      vertexShader: `
          precision highp float;
          in vec3 position;
          uniform mat4 uInv;
          out vec3 d;
          void main(){
            gl_Position = vec4(position.xy, 1., 1.);
            vec4 q = uInv * vec4(position.xy, 1., 1.);
            d = q.xyz / q.w;
          }
        `,
      // Azimuth is measured from straight out of the window
      fragmentShader: `precision highp float; in vec3 d; uniform sampler2D t; out vec4 o; ${THROUGH} void main(){ vec3 n = normalize(d); vec2 u = vec2(atan(-n.z, -n.x) / 3.14159265 + .5, .5 - asin(n.y) / 3.14159265); o = vec4(shine(dec(texture(t, clamp(u, .001, .999)).rgb), n), 2.5); }`
    })
  )
  sky.name = 'sky'
  sky.frustumCulled = false
  sky.renderOrder = 2
  scene.add(sky)
  sky.onBeforeRender = (r, s, cam) => {
    sky.material.uniforms.uInv.value.copy(cam.matrixWorld).setPosition(0, 0, 0).multiply(cam.projectionMatrixInverse)
  }

  // Reflections: three panoramas of this room mixed like the light, then filtered by roughness
  const equi = new THREE.WebGLRenderTarget(1024, 512, { type: THREE.HalfFloatType, depthBuffer: false, wrapS: THREE.RepeatWrapping })
  equi.texture.mapping = THREE.EquirectangularReflectionMapping
  // The window itself is far brighter than the panorama says: there the eye had settled, here it lights the varnish
  const mixer = quad(
    `uniform sampler2D a, b, c, e;
      uniform vec3 m, uAt;
      ${LIGHT}${PANES} void main(){
        vec2 u = vec2(v.x, 1. - v.y);
        vec3 day = dec(texture(a, u).rgb);
    float az = (v.x - .5) * 6.2831853, el = (v.y - .5) * 3.14159265;
    vec3 d = vec3(cos(el) * cos(az), sin(el), cos(el) * sin(az));
    if (d.x < -.05) {
      vec3 q = uAt + d * ((${(WINDOW.x - 0.06).toFixed(3)} - uAt.x) / d.x);
      day += vec3(${GLOW.join()}) * panes(q.yz, .02);
    }
    o = vec4(mix(day, dec(texture(b, u).rgb), m.x) + dec(texture(c, u).rgb) * m.y + dec(texture(e, u).rgb) * m.z, 1.);
    }`,
    {
      ...out,
      a: { value: tex.probe_a },
      b: { value: tex.probe_b },
      c: { value: tex.probe_c },
      e: { value: tex.probe_d },
      m: shared.uMix,
      uAt: shared.uProbe
    }
  )
  const pmrem = new THREE.PMREMGenerator(renderer)
  let env = null,
    envAt = [NaN, NaN, NaN],
    seen = '',
    skip = 0
  // meta.ref: how bright a lit surface usually is in each group, to judge how sheltered a point is. meta.share: each lamp's part of the lamplight
  function relight(force) {
    const m = shared.uMix.value,
      gain = S.lamps * (1 + 0.5 * S.closed),
      w = LAMPS.map(k => gain * S.on[k]),
      part = LAMPS.reduce((n, k, i) => n + meta.share[i] * S.on[k], 0),
      R = meta.ref
    m.set(S.closed, gain * part, S.screen * (1 + S.closed))
    shared.uClosed.value = S.closed
    shared.uWall.value.w = S.lamps * S.on.wall
    // With every lamp off a little of the street still finds its way in, more to the point once the blinds are down: it shows the shapes, by the light the lamps would reach
    const dark = Math.max(0, 1 - m.y * 4) * (0.3 + 0.7 * S.closed)
    shared.uDusk.value.set(...DUSK).multiplyScalar(dark)
    shared.uOnP.value.set(w[0], w[1], w[2])
    shared.uOnQ.value.set(w[3], w[4], w[5])
    shared.uRef.value.setScalar(R[0] + (R[1] - R[0]) * S.closed + R[2] * m.y + R[3] * m.z)
    if (!force && envAt.every((x, i) => Math.abs(x - m.getComponent(i)) < 0.004)) return
    // Filtering reflections is the dearest step, so while a switch is moving it runs every fifth frame, then once it settles
    const at = m.toArray().join(),
      settled = at === seen
    seen = at
    if (!force && !settled && skip++ % 5) return
    envAt = m.toArray()
    const was = renderer.getRenderTarget()
    renderer.setRenderTarget(equi)
    mixer.render(renderer)
    env = pmrem.fromEquirectangular(equi.texture, env)
    shared.tEnv.value = env.texture
    shared.uEnvLod.value = env.texture.mipmaps.length - 1
    renderer.setRenderTarget(was)
  }
  relight(true)

  // Light for things that move, from the coarse grid in the pack
  const vol = meta.vol,
    V = vol && bin.subarray(vol.at, vol.at + vol.n[0] * vol.n[1] * vol.n[2] * 6 * vol.per),
    lut = Float32Array.from({ length: 256 }, (_, i) => (Math.pow(1 + meta.range * meta.k, i / 255) - 1) / meta.k)
  const sum = new Float32Array(17)
  function lightAt(p, out = six()) {
    if (!vol) return out.map(v => v.setScalar(0.3))
    const on = shared.uOnP.value,
      oq = shared.uOnQ.value,
      tube = shared.uTube.value,
      arc = shared.uArc.value,
      m = shared.uMix.value,
      i0 = [],
      f = []
    for (let k = 0; k < 3; k++) {
      const x = Math.max(0, Math.min(vol.n[k] - 1.001, ((p[k] - vol.lo[k]) / (vol.hi[k] - vol.lo[k])) * vol.n[k] - 0.5))
      i0[k] = Math.floor(x)
      f[k] = x - i0[k]
    }
    for (let a = 0; a < 6; a++) {
      sum.fill(0)
      for (let c = 0; c < 8; c++) {
        const w = (c & 1 ? f[0] : 1 - f[0]) * (c & 2 ? f[1] : 1 - f[1]) * (c & 4 ? f[2] : 1 - f[2])
        if (!w) continue
        const o = ((((i0[0] + (c & 1)) * vol.n[1] + i0[1] + ((c >> 1) & 1)) * vol.n[2] + i0[2] + (c >> 2)) * 6 + a) * vol.per
        for (let q = 0; q < 17; q++) {
          const v = V[o + q]
          sum[q] += w * (q > 11 && q < 15 ? ((v * v) / 65025) * 4 : lut[v] * (q < 3 ? 1 : q < 6 ? meta.faint[1] : meta.faint[0]))
        }
      }
      const L = sum[6] * on.x + sum[7] * on.y + sum[8] * on.z + sum[9] * oq.x + sum[10] * oq.y + sum[11] * oq.z,
        c = m.x,
        t = sum[15] * m.z,
        r = sum[16],
        g = k => sum[k] * (1 - c) + sum[k + 3] * c + sum[12 + k] * L
      const all = 0.3 * sum[6] + 0.9 * sum[7] + 1.6 * sum[8] + sum[9] + 0.3 * sum[10] + 0.15 * sum[11],
        dusk = k => sum[12 + k] * all * shared.uDusk.value.getComponent(k)
      out[a].set(g(0) + dusk(0) + tube.x * t + arc.x * r, g(1) + dusk(1) + tube.y * t + arc.y * r, g(2) + dusk(2) + tube.z * t + arc.z * r)
    }
    return out
  }
  const hand = new Map(),
    one = new THREE.Matrix4(),
    corners = b => Array.from({ length: 8 }, (_, i) => [i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z]),
    mid = new THREE.Vector3(),
    back = new THREE.Matrix4()
  const shade = (key, box, matrix, k = 1) =>
    k > 0
      ? hand.set(key, { shape: shapeOf(corners(box)), value: matrix || one, at: box.getCenter(new THREE.Vector3()), k })
      : hand.delete(key)
  // Run once a frame: which pieces have left their place, the light where they are now, and the shadows they throw
  function settle(post, eye) {
    const list = []
    for (const [tag, m] of Object.entries(moves)) {
      const e = m.value.elements,
        b = m.box
      mid.copy(m.at).applyMatrix4(m.value)
      const size = b.min.distanceTo(b.max) * 0.5
      const turn = Math.hypot(e[0] - 1, e[1], e[2]) + Math.hypot(e[4], e[5] - 1, e[6]) + Math.hypot(e[8], e[9], e[10] - 1),
        d = mid.distanceTo(m.at) + turn * size * 0.25,
        x = Math.min(1, Math.max(0, (d - 0.004) / 0.08)),
        away = x * x * (3 - 2 * x)
      m.away.value = away
      if (away) {
        lightAt(mid.toArray(), m.amb.value)
        lightAt(m.at.toArray(), m.amb0.value)
      }
      const k = (meta.free?.includes(tag) ? 1 : away) * m.shade
      if (k > 0.01) list.push({ shape: m.shape, value: m.value, k, d: mid.distanceToSquared(eye) })
    }
    for (const h of hand.values()) list.push({ ...h, d: mid.copy(h.at).applyMatrix4(h.value).distanceToSquared(eye) })
    list.sort((a, b) => a.d - b.d)
    const n = (post.uCount.value = Math.min(list.length, post.uHalf.value.length))
    for (let i = 0; i < n; i++) {
      const {
        shape: { R, c, h, round, soft },
        value,
        k
      } = list[i]
      post.uBox.value[i]
        .set(...R[0], 0, ...R[1], 0, ...R[2], 0, 0, 0, 0, 1)
        .multiply(back.makeTranslation(-c[0], -c[1], -c[2]))
        .multiply(back.copy(value).invert())
      post.uHalf.value[i].set(...h, k)
      post.uRound.value[i].set(round, soft)
    }
  }

  // What the varnished floor mirrors: the room once more from below the floor, in colour and light only
  const pool =
    tier.mirror > 0 &&
    new THREE.WebGLRenderTarget(4, 4, {
      type: THREE.HalfFloatType,
      generateMipmaps: true,
      minFilter: THREE.LinearMipmapLinearFilter,
      magFilter: THREE.LinearFilter
    })
  const floor = new THREE.Box3(new THREE.Vector3(-W / 2, -0.01, -D / 2), new THREE.Vector3(W / 2, 0.01, D / 2)),
    under = new THREE.PerspectiveCamera(),
    fr = new THREE.Frustum(),
    pv = new THREE.Matrix4(),
    swap = [],
    a3 = new THREE.Vector3(),
    up3 = new THREE.Vector3(),
    c4 = new THREE.Vector4(),
    crop = new THREE.Matrix4()
  // The knit, the plants and other fine things are mirrored from a plainer mesh: corners within three or four centimetres that face
  // the same way become one. Same vertices, shorter list of triangles, so it costs next to no memory
  function coarse(m) {
    const G = m.geometry,
      I = G.index.array
    if (I.length < 9000 || !m.name.startsWith('V:')) return G
    const P = G.attributes.position.array,
      N = G.attributes.normal.array,
      k = [0, 1, 2].map(i => (meta.hi[i] - meta.lo[i]) / 65535 / 0.036),
      first = new Map(),
      to = new Uint32Array(P.length / 4),
      out = []
    for (let i = 0; i < to.length; i++) {
      const x = N[i * 4],
        y = N[i * 4 + 1],
        z = N[i * 4 + 2],
        X = Math.abs(x),
        Y = Math.abs(y),
        Z = Math.abs(z),
        f = X > Y && X > Z ? (x > 0 ? 0 : 1) : Y > Z ? (y > 0 ? 2 : 3) : z > 0 ? 4 : 5
      const c = ((Math.floor(P[i * 4] * k[0]) * 400 + Math.floor(P[i * 4 + 1] * k[1])) * 400 + Math.floor(P[i * 4 + 2] * k[2])) * 6 + f
      if (!first.has(c)) first.set(c, i)
      to[i] = first.get(c)
    }
    for (let i = 0; i < I.length; i += 3) {
      const a = to[I[i]],
        b = to[I[i + 1]],
        c = to[I[i + 2]]
      if (a !== b && b !== c && a !== c) out.push(a, b, c)
    }
    if (out.length > I.length * 0.7) return G
    const g = new THREE.BufferGeometry()
    for (const n in G.attributes) g.setAttribute(n, G.attributes[n])
    g.setIndex(new THREE.BufferAttribute(Uint32Array.from(out), 1))
    g.boundingBox = G.boundingBox
    g.boundingSphere = G.boundingSphere
    return g
  }
  if (pool) {
    shared.tMirror.value = pool.texture
    for (const m of scene.children)
      if (m.name.includes(':'))
        swap.push([m, shiny(m.name.slice(2)) || m.geometry.boundingBox.max.y < 0.04 ? null : plain(m.material), m.geometry, coarse(m)])
  }
  // Boxes fit furniture far better than the spheres three.js tests, so fewer pieces are drawn for nothing. A moved piece is
  // tested where it is now. small: how many metres across something must look, a metre away, to be worth drawing
  const at4 = new THREE.Box3()
  function draw(cam, f, small = 0.0016) {
    if (!f) (f = fr).setFromProjectionMatrix(pv.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse))
    const off = scene.children.filter(m => {
      let b = m.geometry?.boundingBox
      if (!m.visible || !m.frustumCulled || !b) return false
      if (m.userData.bundled && !alone.has(m.userData.tag)) return true
      if (m.userData.move) b = at4.copy(b).applyMatrix4(m.userData.move.value)
      return !f.intersectsBox(b) || b.min.distanceTo(b.max) < small * b.distanceToPoint(cam.position)
    })
    for (const m of off) m.visible = false
    // Everything is baked in place, so three.js sees no distances to sort by. Near things first and the walls and floor
    // last: then most of what is hidden is never shaded
    for (const m of scene.children)
      if (m.visible && m.renderOrder <= 0 && m.geometry?.boundingBox) {
        const b = m.geometry.boundingBox
        m.renderOrder = -1 + Math.min(0.99, (b.min.distanceTo(b.max) > 3.2 ? 20 : b.distanceToPoint(cam.position)) / 40)
      }
    renderer.render(scene, cam)
    for (const m of off) m.visible = true
  }
  let share = 1 // of the reflection's full size; 0 leaves it to the panorama
  const seenFrom = { elements: new Float32Array(16) }
  let rest = 0
  function mirror(cam, w, h) {
    bundle()
    if (!pool || !share) return
    // A reflection this soft may lag: every other frame while you move, one in six while you stand still. A jump, a new size or the blinds redraw it at once
    const e0 = cam.matrixWorld.elements,
      seen = seenFrom.elements,
      still = e0.every((x, i) => Math.abs(x - seen[i]) < 1e-4),
      jump =
        w !== seenFrom.w ||
        S.closed !== seenFrom.closed ||
        Math.hypot(e0[12] - seen[12], e0[13] - seen[13], e0[14] - seen[14]) > 0.15 ||
        e0[8] * seen[8] + e0[9] * seen[9] + e0[10] * seen[10] < 0.99 ||
        cam.projectionMatrix.elements[5] !== seenFrom.zoom
    if (!jump && ++rest % (still ? 6 : 2)) return
    fr.setFromProjectionMatrix(pv.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse))
    if (!fr.intersectsBox(floor)) return
    seenFrom.elements.set(cam.matrixWorld.elements)
    Object.assign(seenFrom, { w, closed: S.closed, zoom: cam.projectionMatrix.elements[5] })
    rest = 0
    const tw = Math.max(4, Math.round(w * tier.mirror * share)),
      th = Math.max(4, Math.round(h * tier.mirror * share))
    if (pool.width !== tw || pool.height !== th) pool.setSize(tw, th)
    // Same eye below the floor, looking up at the same slant: a true camera, so faces keep their winding
    const e = cam.matrixWorld.elements
    under.position.set(e[12], -e[13], e[14])
    a3.set(e[12] - e[8], -(e[13] - e[9]), e[14] - e[10])
    up3.set(e[4], -e[5], e[6]).negate()
    under.up.copy(up3)
    under.lookAt(a3)
    under.near = cam.near
    under.far = cam.far
    under.updateMatrixWorld()
    under.projectionMatrix.copy(cam.projectionMatrix)
    under.projectionMatrix.elements[9] *= -1
    under.projectionMatrixInverse.copy(under.projectionMatrix).invert()
    shared.uMirrorVP.value.multiplyMatrices(under.projectionMatrix, under.matrixWorldInverse)
    shared.uMirror.value.set(1, th / (2 * Math.tan((cam.fov * Math.PI) / 360)))
    // Only what can show in the part of the picture the floor covers
    let x0 = 1,
      x1 = -1,
      y0 = 1,
      y1 = -1
    for (let i = 0; i <= 12; i++)
      for (let j = 0; j <= 12; j++) {
        c4.set(-W / 2 + (W * i) / 12, 0, -D / 2 + (D * j) / 12, 1).applyMatrix4(pv)
        if (c4.w < 0.05) {
          if (c4.w > -0.6) {
            x0 = y0 = -1
            x1 = 1
          }
          continue
        }
        const x = c4.x / c4.w,
          y = c4.y / c4.w
        x0 = Math.min(x0, x)
        x1 = Math.max(x1, x)
        y0 = Math.min(y0, y)
        y1 = Math.max(y1, y)
      }
    x0 = Math.max(-1, x0) - 0.2
    x1 = Math.min(1, x1) + 0.2
    y0 = Math.max(-1, y0) - 0.5
    y1 = Math.min(1, y1) + 0.1
    if (x1 <= x0 || y1 <= y0) return
    // Room beyond the picture's edge, mostly towards you: blurred reflections reach for what is above the frame
    // The second eye is upside down, so top and bottom trade places
    const sx = 2 / (x1 - x0),
      sy = 2 / (y1 - y0)
    crop.set(sx, 0, 0, (-(x0 + x1) / 2) * sx, 0, sy, 0, ((y0 + y1) / 2) * sy, 0, 0, 1, 0, 0, 0, 0, 1)
    under.projectionMatrix.premultiply(crop)
    under.projectionMatrixInverse.copy(under.projectionMatrix).invert()
    shared.uMirrorVP.value.premultiply(crop)
    shared.uMirror.value.y *= Math.sqrt(sx * sy)
    fr.setFromProjectionMatrix(shared.uMirrorVP.value)
    const keep = swap.map(([m, p, , g]) => {
        const k = [m.material, m.visible]
        if (p) {
          m.material = p
          m.geometry = g
        } else m.visible = false
        return k
      }),
      was = renderer.getRenderTarget()
    out.uGlow.value.set(...GLOW).multiplyScalar(1 - S.closed)
    shared.uBelow.value = 1
    renderer.setRenderTarget(pool)
    renderer.setClearColor(0, 1)
    renderer.clear()
    draw(under, fr, 0.035)
    swap.forEach(([m, , g], i) => {
      ;[m.material, m.visible] = keep[i]
      m.geometry = g
    })
    out.uGlow.value.set(0, 0, 0)
    shared.uBelow.value = 0
    renderer.setRenderTarget(was)
  }
  // Let the browser compile every shader at once, off the main thread where it can, before the first picture
  async function warm(cam, target) {
    if (!renderer.extensions.has('KHR_parallel_shader_compile')) return
    const all = async () => {
      renderer.setRenderTarget(target)
      const p = renderer.compileAsync(scene, cam)
      renderer.setRenderTarget(null)
      await p
    }
    try {
      await all()
      for (const x of swap) if (x[1]) [x[0].material, x[1]] = [x[1], x[0].material]
      const p = all()
      for (const x of swap) if (x[1]) [x[0].material, x[1]] = [x[1], x[0].material]
      await p
    } catch (e) {
      console.warn(e)
    }
  }
  return {
    ease(level) {
      share = [1, 0.6, 0][level]
      shared.uMirror.value.x = share ? 1 : 0
      seenFrom.w = 0
    },
    warm,
    mirror,
    draw,
    settle,
    lightAt,
    shade,
    looked,
    keys,
    scene,
    S,
    moves,
    relight,
    shared,
    live,
    stickers,
    tex,
    meta,
    solids: colliders(meta.solids),
    equi,
    city,
    sky,
    env: () => env.texture
  }
}

export function quad(body, uniforms, defines) {
  const mat = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    depthTest: false,
    depthWrite: false,
    uniforms,
    defines: defines || {},
    vertexShader: 'in vec3 position; out vec2 v; void main(){ v = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: 'precision highp float; precision highp int; in vec2 v; out vec4 o; ' + body.replace(/^/, '\n')
  })
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3))
  const mesh = new THREE.Mesh(g, mat)
  mesh.frustumCulled = false
  const scene = new THREE.Scene(),
    cam = new THREE.Camera()
  scene.add(mesh)
  return { mat, uniforms, render: r => r.render(scene, cam) }
}
