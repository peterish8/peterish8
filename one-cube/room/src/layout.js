// Where things are, in three.js axes (metres).
export const W = 5, D = 4.2, H = 2.65
export const WINDOW = { x: -W / 2, y0: .88, y1: 2.30, z0: -1.65, z1: .35 }
export const ROOM = { min: [-W / 2 + .03, 0, -D / 2 + .03], max: [W / 2 - .03, H, D / 2 - .03] }
export const SPAWN = { x: .55, z: .75, yaw: .42, pitch: -.06 }
export const SUN = (() => { const e = 18.5 * Math.PI / 180, a = 17 * Math.PI / 180; return [Math.cos(e) * Math.cos(a), -Math.sin(e), -Math.cos(e) * Math.sin(a)] })()
export const PROBE = [-.10, 1.35, .05]
// Blender boxes (z up) to three.js boxes (y up)
export const flip = (min, max) => ({ min: [min[0], min[2], -max[1]], max: [max[0], max[2], -min[1]] })
export const colliders = list => list.map(s => ({ name: s.name, ...flip(s.min, s.max) }))
