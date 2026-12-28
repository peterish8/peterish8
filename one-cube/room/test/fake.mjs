// A stand-in for the baked room: plain boxes and rods where the moving pieces would be. No graphics needed.
import * as THREE from 'three'
import { readFileSync, existsSync } from 'node:fs'
import { makeToys } from '../src/toys.js'
import { colliders } from '../src/layout.js'
const LO = [-3, -.1, -3], HI = [3, 2.9, 3], ctx = new Proxy({}, { get: (_, k) => k === 'measureText' ? () => ({ width: 10 }) : k === 'createLinearGradient' ? () => ({ addColorStop() { } }) : () => { }, set: () => true })
export const canvas = (width, height) => ({ width, height, getContext: () => ctx })
const Q = (ax, a) => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(...ax).normalize(), a)
// tag: [middle, size, pivot or null, turned by]
const B = (c, s, at = null, q = null) => ({ c, s, at, q })
export const PIECES = {
  mvKnob: B([-1.13, 1, 2.06], [.05, .02, .05]), mvDrawer: B([.72, .34, -1.81], [.38, .14, .3]), mvArm: B([2.265, .94, 1.85], [.02, .02, .2], [2.305, .944, 1.785]), mvPlatter: B([2.1, .916, 1.89], [.3, .02, .3]), mvStick: B([-.03, .98, 1.42], [.02, .08, .02], [-.03, .94, 1.42]), mvSwitch: B([-.925, 1.14, 2.09], [.02, .04, .01]),
  mvSash: B([-2.6, 1.59, -.98], [.04, 1.3, .9], [-2.6, 1.59, -1.43]), mvValve: B([-2.38, .16, .12], [.05, .03, .05]), mvWand: B([-2.46, 1.75, .28], [.012, .8, .012], [-2.46, 2.15, .28]), mvDeskDrawer: B([-.77, .5, -1.75], [.36, .12, .5]),
  mvFan: B([-2.05, .93, -1.72], [.2, .22, .12], [-2.05, .8, -1.72]), mvFanBlade: B([-2.05, .95, -1.65], [.17, .17, .02]),
  ...Object.fromEntries([0, 1, 2, 3, 4].map(i => ['mvBall' + i, B([-1.0 + i * .02, .80, -1.55], [.02, .09, .02], [-1.0 + i * .02, .845, -1.55])])),
  mvMug: B([-1.02, .79, -1.52], [.08, .095, .08]), mvBookOut: B([-1.6, 1.42, -1.98], [.03, .24, .17]), mvPhones: B([-.62, .80, -1.5], [.18, .1, .16]), mvDisk: B([-1.2, .82, -1.49], [.09, .004, .06]), mvPen: B([-1.45, .75, -1.45], [.14, .009, .009], null, Q([0, 1, 0], .5)),
  mvAlarm: B([.83, .546, -1.78], [.09, .13, .05]), mvHour: B([.83, .561, -1.75], [.006, .024, .001], [.83, .551, -1.75]), mvMinute: B([.83, .568, -1.748], [.004, .034, .001], [.83, .551, -1.748]), mvPillow: B([1.7, .72, -1.78], [.6, .14, .4], null, Q([1, 0, 0], .5)), mvGlasses: B([.68, .50, -1.72], [.14, .03, .05]), mvTeddy: B([1.5, .74, -1.4], [.2, .28, .16]), lava: B([.60, .615, -1.97], [.09, .26, .09]),
  mvHat: B([1.6, .88, 1.9], [.3, .16, .3]), mvBunny: B([1.6, .87, 1.9], [.1, .15, .1]), mvSkate: B([-.42, .4, 1.98], [.2, .8, .012], null, Q([1, 0, 0], .15)), ...Object.fromEntries([0, 1, 2, 3].map(i => ['mvSkateW' + i, B([-.42 + (i & 1 ? .08 : -.08), i & 2 ? .62 : .18, 1.93], [.032, .053, .053])])),
  mvBallKick: B([.2, .11, -1.4], [.22, .22, .22]), mvLoose: B([1.02, .0285, 1.06], [.057, .057, .057], null, Q([0, 1, 0], .8)), mvPlane: B([-1.35, .76, -1.55], [.30, .03, .12], null, Q([0, 1, 0], .3)), mvLp: B([1.2, .96, 1.9], [.31, .31, .004]), mvCap: B([-.7, 1.7, 2.03], [.2, .12, .12]), mvBin: B([1.0, .4, 1.88], [.35, .3, .35]), mvLens: B([2.05, 1.25, 1.2], [.016, .066, .066]), mvBasketLid: B([-1.0, .34, 1.5], [.28, .06, .28]), mvWandM: B([.85, .815, 1.8], [.3, .014, .014]),
  mvPhone: B([-1.61, .755, -1.44], [.07, .008, .148]), mvWaste: B([-1.975, .245, -1.79], [.09, .09, .09]), mvCoat: B([-.668, 1.24, 2.02], [.5, .9, .12]), mvTote: B([-.355, 1.33, 2.05], [.28, .76, .08]),
  mvConeL: B([1.749, .896, 1.84], [.1, .1, .026]), mvConeR: B([2.367, .896, 1.84], [.1, .1, .026]), mvWallHead: B([1.977, 1.413, -1.645], [.13, .17, .13])
}
// Pieces the page draws by itself: screens, bulbs and strips of light
export const LIT = { arcade: B([.10, 1.19, 1.5625], [.46, .35, .1]), card: B([-1.905, .52, 1.405], [.063, .002, .088]), timer: B([1.95, 1.24, 1.95], [.16, .06, .01]), clock: B([-.695, .785, -1.765], [.13, .05, .01]), rec: B([2.105, 1.305, 1.185], [.006, .006, .006]), globe: B([.72, 1.08, -1.86], [.13, .28, .13]), bulbFloor: B([-2.23, 1.42, 1.78], [.07, .07, .07]), spotGlow: B([.1, 2.6, -.95], [2.6, .01, .06]), ledStrip: B([-1.41, 1.6, -1.95], [1.8, .01, .02]), ledHalo: B([1.5, 1.86, -2.07], [2, 1.2, .02]) }
const crt = B([-1.33, 1.03, -1.6], [.3, .24, .05]), art = B([.14, 1.6, -2.08], [.6, .8, .02])
function geometry({ c, s, q }, tag) {
  const p = []; for (let i = 0; i < 9; i++) for (let j = 0; j < 9; j++) for (const k of [0, 1]) for (let a = 0; a < 3; a++) { const v = [0, 0, 0]; v[a] = k - .5; v[(a + 1) % 3] = i / 8 - .5; v[(a + 2) % 3] = j / 8 - .5; if (tag === 'mvPlane') v[2] *= .5 - v[0]; const x = new THREE.Vector3(...v.map((t, n) => t * s[n])); if (q) x.applyQuaternion(q); p.push(x.x + c[0], x.y + c[1], x.z + c[2]) }
  const n = p.length / 3, u = new Uint16Array(n * 4), G = new THREE.BufferGeometry(), b = new THREE.Box3(); for (let i = 0; i < n; i++) { for (let a = 0; a < 3; a++) u[i * 4 + a] = Math.round((p[i * 3 + a] - LO[a]) / (HI[a] - LO[a]) * 65535); b.expandByPoint(new THREE.Vector3(p[i * 3], p[i * 3 + 1], p[i * 3 + 2])) }
  G.setAttribute('position', new THREE.BufferAttribute(u, 4, true)); G.setAttribute('col', new THREE.BufferAttribute(new Uint8Array(n * 4).fill(200), 4, true)); G.boundingBox = b; return G
}
const solidsFile = new URL('../../room/baked/scene.json', import.meta.url), FURNITURE = [['radiator', [-2.5, -.05, 0], [-2.3, .91, .68]], ['desk', [-2.24, 1.36, .64], [-.46, 2.08, .74]], ['pedestal', [-.97, 1.41, 0], [-.57, 2.08, .65]], ['computer', [-1.56, 1.5, .74], [-1.1, 2, 1.25]], ['chair', [-.94, .69, 0], [-.46, 1.17, .47]], ['bed', [.98, 0, 0], [2.42, 2.04, .6]], ['bedHead', [.98, 1.94, 0], [2.42, 2.1, 1.12]], ['bedside', [.5, 1.66, 0], [.94, 2.08, .48]], ['storage', [.45, -2.1, 0], [2.48, -1.71, .8]], ['shelves', [.45, -2.1, 1.172], [2.5, -1.81, 2.42]], ['crate', [1.17, -1.19, 0], [1.63, -.77, .2]], ['pouf', [-1.6, -1, 0], [-1.1, -.5, .32]], ['plant', [-2.29, -1.18, 0], [-1.97, -.86, .9]], ['skateboard', [-.55, -2.1, 0], [-.3, -1.85, .8]], ['arcade', [-.2, -2.1, 0], [.4, -1.4, 1.68]], ['tripod', [1.9, -1.42, 0], [2.3, -1.02, 1.4]]].map(([name, min, max]) => ({ name, min, max }))
// model: a file with the real pieces' points (tags, pivots, solids), to try the same motions on the real shapes
const MODEL = process.env.ROOM_MODEL ? JSON.parse(readFileSync(process.env.ROOM_MODEL, 'utf8')) : null
export function fake({ without = [], only = null, model = MODEL } = {}) {
  const V = a => ({ value: new THREE.Vector3(...a) }), scene = new THREE.Scene(), live = {}, moves = {}, pivots = {}
  for (const [tag, p] of Object.entries({ ...PIECES, ...LIT, crt, art })) {
    if (without.includes(tag) || only && tag.startsWith('mv') && !only.includes(tag) && !/^mv(Knob|Drawer|Arm|Platter|Stick|Switch)$/.test(tag)) continue
    if (only && tag === 'lava' && !only.includes('lava')) continue
    const g = geometry(p, tag); if (tag.startsWith('mv')) { const m = new THREE.Mesh(g); m.name = `V_${tag}:gloss`; scene.add(m); moves[tag] = { value: new THREE.Matrix4() }; live[tag] = { mesh: m, box: g.boundingBox.clone() }; pivots[tag] = p.at || p.c } else live[tag] = { geometry: g, box: g.boundingBox.clone() }
  }
  if (model) for (const [tag, list] of Object.entries(model.tags)) {
    if (only && !only.includes(tag) || without.includes(tag)) continue
    for (const m of [...scene.children]) if (m.name.startsWith(`V_${tag}:`)) scene.remove(m)
    const box = new THREE.Box3(); for (const o of list) { const n = o.v.length / 3, u = new Uint16Array(n * 4), G = new THREE.BufferGeometry(); for (let i = 0; i < n; i++) { for (let a = 0; a < 3; a++) u[i * 4 + a] = Math.round((o.v[i * 3 + a] - LO[a]) / (HI[a] - LO[a]) * 65535); box.expandByPoint(new THREE.Vector3(o.v[i * 3], o.v[i * 3 + 1], o.v[i * 3 + 2])) } G.setAttribute('position', new THREE.BufferAttribute(u, 4, true)); G.setAttribute('col', new THREE.BufferAttribute(new Uint8Array(n * 4).fill(200), 4, true)); if (o.t) G.setIndex(o.t); const m = new THREE.Mesh(G); m.name = `V_${tag}:${o.mat}`; m.userData.c = o.c; if (tag.startsWith('mv')) scene.add(m); else live[tag] = { geometry: G } }
    if (tag.startsWith('mv')) moves[tag] ||= { value: new THREE.Matrix4() }; live[tag] = { ...live[tag], box }; if (model.pivots[tag]) pivots[tag] = model.pivots[tag]
  }
  const rug = new THREE.Mesh(geometry(B([.3, .006, .3], [1.6, .012, 2])), null); rug.name = 'A:printRug'; scene.add(rug)
  const S = { lava: 1, closed: 0, lamps: 1, screen: 1, arcade: 1, on: { desk: 1, bed: 1, ceiling: 1, floor: 1, strip: 1, halo: 1, wall: 0 } }, shared = { uLo: V(LO), uHi: V(HI), uSway: { value: 1 }, uTime: { value: 0 }, uArc: V([1, 1, 1]) }
  const room = { scene, live, moves, shared, S, solids: colliders(model?.solids || FURNITURE), tex: {}, keys: Array.from({ length: 60 }, (_, i) => ({ at: [-1.48 + i % 15 * .019, .77, -1.49 + Math.floor(i / 15) * .019], down(d) { this.d = d } })) }, lit = {}
  const toys = makeToys({ canvas, room, live, liveMat: (t, f, u) => { lit[t] = { f, u } }, art: null, meta: { pivots, lamps: model?.lamps || { desk: [-1.8, 1.16, -1.76] } }, S, T: { uEye: { value: 1 } } })
  return { toys, room, S, moves, lit, live }
}
