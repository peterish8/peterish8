// Where things are, in three.js axes (metres).
export const W = 5,
  D = 4.2,
  H = 2.65
export const WINDOW = { x: -W / 2, y0: 0.88, y1: 2.3, z0: -1.65, z1: 0.35 }
export const ROOM = { min: [-W / 2 + 0.03, 0, -D / 2 + 0.03], max: [W / 2 - 0.03, H, D / 2 - 0.03] }
export const SPAWN = { x: 0.55, z: 0.75, yaw: 0.42, pitch: -0.06 }
export const SUN = (() => {
  const e = (18.5 * Math.PI) / 180,
    a = (17 * Math.PI) / 180
  return [Math.cos(e) * Math.cos(a), -Math.sin(e), -Math.cos(e) * Math.sin(a)]
})()
// Small parts that move though the model stores them among the still ones: src/carve.js finds them by material and by the
// box they must fit into, and room.js makes a moving piece of each. A part the model lacks is simply not there
export const CARVED = {
  mvPhone: { mats: /^(steel|gloss)$/, min: [-1.71, 0.745, -1.54], max: [-1.52, 0.78, -1.34] },
  mvWaste: { mats: /^paper$/, min: [-2.05, 0.18, -1.86], max: [-1.9, 0.32, -1.72] },
  mvTote: { mats: /^(cloth|print2|paper)$/, min: [-0.51, 0.94, 2.0], max: [-0.21, 1.72, 2.1] },
  mvCoat: { mats: /^(cloth|gloss)$/, min: [-0.95, 0.74, 1.94], max: [-0.38, 1.72, 2.1] },
  mvConeL: { mats: /^(paper|cloth)$/, min: [1.69, 0.84, 1.815], max: [1.81, 0.95, 1.86] },
  mvConeR: { mats: /^(paper|cloth)$/, min: [2.31, 0.84, 1.815], max: [2.43, 0.95, 1.86] },
  mvWallHead: { mats: /^(absDark|steel|ceramicW)$/, min: [1.905, 1.32, -1.715], max: [2.045, 1.505, -1.575] }
}
// The black arm lamp over the bed. The bake leaves it dark, so the page adds its light: the bulb, where the shade points, the elbow it nods about
export const WALL_LAMP = { bulb: [1.9925, 1.413, -1.66], aim: [-0.337, -0.892, 0.297], elbow: [2.035, 1.475, -1.7] }
export const PROBE = [-0.1, 1.35, 0.05]
// Blender boxes (z up) to three.js boxes (y up)
export const flip = (min, max) => ({ min: [min[0], min[2], -max[1]], max: [max[0], max[2], -min[1]] })
export const colliders = list => list.map(s => ({ name: s.name, ...flip(s.min, s.max) }))
