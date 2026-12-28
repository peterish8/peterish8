// Takes small separate parts out of a big mesh, so that they can move by themselves. The model joins everything of one
// material; parts that do not touch are still apart, and each can be found again by where it is.
import * as THREE from 'three'

// Which part every corner belongs to. Corners in the same place count as one, as flat shading splits them
function parts(geometry) {
  const P = geometry.attributes.position,
    I = geometry.index.array,
    n = P.count,
    size = P.itemSize
  const first = new Map(),
    same = new Int32Array(n),
    up = new Int32Array(n)
  for (let i = 0; i < n; i++) {
    const at = P.array[i * size] * 4294967296 + P.array[i * size + 1] * 65536 + P.array[i * size + 2]
    if (!first.has(at)) first.set(at, i)
    same[i] = first.get(at)
    up[i] = i
  }
  const root = i => {
    while (up[i] !== i) i = up[i] = up[up[i]]
    return i
  }
  for (let i = 0; i < I.length; i += 3) {
    const a = root(same[I[i]])
    up[root(same[I[i + 1]])] = a
    up[root(same[I[i + 2]])] = root(a)
  }
  return i => root(same[i])
}
const known = new WeakMap(),
  partsOf = g => {
    let p = known.get(g.index.array)
    if (!p) known.set(g.index.array, (p = parts(g)))
    return p
  }

// The box of every part, in the mesh's own whole numbers
function boxes(geometry) {
  const P = geometry.attributes.position,
    I = geometry.index.array,
    s = P.itemSize,
    of = partsOf(geometry),
    out = new Map()
  for (const i of I) {
    const k = of(i)
    let b = out.get(k)
    if (!b) out.set(k, (b = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] }))
    for (let a = 0; a < 3; a++) {
      const x = P.array[i * s + a]
      if (x < b.min[a]) b.min[a] = x
      if (x > b.max[a]) b.max[a] = x
    }
  }
  return out
}

// Every part that lies wholly inside want.min .. want.max leaves the mesh and comes back as a geometry of its own; null if there is none
export function cut(geometry, want, lo, hi) {
  const whole = (v, a) => ((v - lo[a]) / (hi[a] - lo[a])) * 65535,
    min = want.min.map(whole),
    max = want.max.map(whole),
    b = geometry.boundingBox
  if (b && (b.min.toArray().some((x, i) => x > want.max[i]) || b.max.toArray().some((x, i) => x < want.min[i]))) return null
  const I = geometry.index.array,
    of = partsOf(geometry),
    mine = new Set()
  for (const [k, p] of boxes(geometry)) if (p.min.every((x, i) => x >= min[i]) && p.max.every((x, i) => x <= max[i])) mine.add(k)
  if (!mine.size) return null
  const take = [],
    keep = []
  for (let i = 0; i < I.length; i += 3) (mine.has(of(I[i])) ? take : keep).push(I[i], I[i + 1], I[i + 2])
  geometry.setIndex(new THREE.BufferAttribute(I.constructor.from(keep), 1))
  known.set(geometry.index.array, of)

  const G = new THREE.BufferGeometry(),
    old = [...new Set(take)],
    now = new Map(old.map((v, i) => [v, i]))
  for (const [name, a] of Object.entries(geometry.attributes)) {
    const array = new a.array.constructor(old.length * a.itemSize)
    old.forEach((v, i) => array.set(a.array.subarray(v * a.itemSize, (v + 1) * a.itemSize), i * a.itemSize))
    G.setAttribute(name, new THREE.BufferAttribute(array, a.itemSize, a.normalized))
  }
  G.setIndex(
    new THREE.BufferAttribute(
      Uint32Array.from(take, v => now.get(v)),
      1
    )
  )
  const P = G.attributes.position,
    box = (G.boundingBox = new THREE.Box3()),
    v = new THREE.Vector3()
  for (let i = 0; i < P.count; i++)
    box.expandByPoint(v.set(...[P.getX(i), P.getY(i), P.getZ(i)].map((x, a) => lo[a] + (hi[a] - lo[a]) * x)))
  G.boundingSphere = box.getBoundingSphere(new THREE.Sphere())
  return G
}

// A keyboard's caps. Each can be pushed down without a draw call of its own: down(metres) moves its corners in the mesh
export function keycaps(geometry, lo, hi) {
  const P = geometry.attributes.position,
    s = P.itemSize,
    of = partsOf(geometry),
    all = new Map()
  for (let i = 0; i < P.count; i++) {
    const k = of(i)
    ;(all.get(k) || all.set(k, []).get(k)).push(i)
  }
  return [...all.values()].map(list => {
    const rest = list.map(i => P.array[i * s + 1]),
      at = [0, 1, 2].map(a => lo[a] + (((hi[a] - lo[a]) / 65535) * list.reduce((t, i) => t + P.array[i * s + a], 0)) / list.length)
    let now = 0
    return {
      at,
      down(metres) {
        const d = Math.round((metres / (hi[1] - lo[1])) * 65535)
        if (d === now) return
        now = d
        list.forEach((i, j) => {
          P.array[i * s + 1] = rest[j] - d
        })
        P.needsUpdate = true
      }
    }
  })
}
