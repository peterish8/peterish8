// More things that answer, made of parts that src/carve.js took out of the still room: the arm lamp over the bed, the phone,
// the keyboard, the speakers, the coat, the tote bag and the paper in the waste basket. Also the two sets of cupboard doors,
// which are fronts without an inside and say so. kit: what play.js shares with it.
import * as THREE from 'three'
import { block, add, len, qaxis, sub } from './physics.js'
import { Spring } from './shape.js'
import { WALL_LAMP } from './layout.js'

const X = [1, 0, 0],
  Y = [0, 1, 0],
  Z = [0, 0, 1]

export function makeSmall({ room, live, S, T, act, part, has, place, toy, tell, steps, homes, busy, world, carry, bodies, held, join }) {
  const api = { tap() {}, spot: {} }
  wallLamp()
  phone()
  keyboard()
  speakers()
  hanging('coat', 'mvCoat', {
    title: 'Work jacket',
    say: 'The jacket swings on its hook',
    fx: 'soft',
    hz: 0.85,
    kick: 1.5,
    inset: [0.13, 0.2]
  })
  hanging('tote', 'mvTote', { title: 'Tote bag', say: 'The bag swings and taps the wall', fx: 'soft', hz: 0.95, kick: 1.8 })
  waste()
  fronts()
  return api

  // The lamp itself is switched like every other one (toys.js, main.js). Here its head nods when it is, and its bulb glows
  function wallLamp() {
    if (!has('mvWallHead')) return
    const nod = new Spring(0, 1.7, 0.16),
      bulb = room.scene.children.find(m => m.name === 'V_mvWallHead:ceramicW')?.material?.uniforms?.uGlow
    let was = S.on.wall
    busy.push(() => !nod.still)
    homes.push(() => {
      nod.x = nod.v = 0
      place('mvWallHead')
    })
    steps.push((dt, c) => {
      if (S.on.wall !== was) {
        if (!c.calm && S.on.wall > 0.5 !== was > 0.5) nod.v = 0.55
        was = S.on.wall
      }
      if (!nod.still) place('mvWallHead', { at: WALL_LAMP.elbow, q: qaxis(X, nod.step(dt, c.calm) * 0.5) })
      const k = S.on.wall * S.lamps
      bulb?.value.set(3.4 * k, 2.1 * k, 1.05 * k)
    })
  }

  // It lies face down, so all you see of a call is light round its edges
  function phone() {
    if (!has('mvPhone')) return
    const p = part('mvPhone'),
      s = p.spread,
      glow = { value: 0 },
      long = 2 * Math.max(...p.pts.map(q => Math.abs(s.long.reduce((t, x, i) => t + x * (q[i] - p.c[i]), 0))))
    const plane = new THREE.PlaneGeometry(1, 1)
    const light = new THREE.Mesh(
      plane,
      new THREE.RawShaderMaterial({
        glslVersion: THREE.GLSL3,
        transparent: true,
        depthWrite: false,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        uniforms: { k: glow, uEye: T.uEye },
        vertexShader: `
            precision highp float;
            in vec3 position;
            uniform mat4 modelMatrix, viewMatrix, projectionMatrix;
            out vec2 v;
            void main(){
              v = position.xy * 2.;
              gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(position, 1.);
            }
          `,
        fragmentShader: `
            precision highp float;
            in vec2 v;
            out vec4 o;
            uniform float k, uEye;
            void main(){
              vec2 q = max(abs(v) - vec2(.42, .56), 0.) / vec2(.58, .44);
              float f = max(0., 1. - length(q));
              o = vec4(vec3(.55, .78, 1.) * k * f * f * f / uEye, 0.);
            }
          `
      })
    )
    light.name = 'phoneLight'
    light.frustumCulled = false
    light.renderOrder = 4
    light.visible = false
    light.matrixAutoUpdate = false
    light.matrix
      .makeBasis(new THREE.Vector3(...s.mid), new THREE.Vector3(...s.long), new THREE.Vector3(0, 1, 0))
      .scale(new THREE.Vector3(long * 0.85, long * 1.35, 1))
      .setPosition(p.c[0], p.min[1] + 0.0022, p.c[2])
    light.matrixWorld.copy(light.matrix)
    room.scene.add?.(light)
    let t = 9
    const LAST = 2.6,
      still = () => {
        t = 9
        glow.value = 0
        light.visible = false
        place('mvPhone')
      }
    toy('phone', ['mvPhone'], {
      title: 'Phone',
      group: 'Desk',
      grow: 0.014,
      label: 'Tap it',
      state: () => t < LAST,
      read: () => t < LAST,
      busy: () => t < LAST,
      home: still,
      use: () => {
        t = 0
        tell({ fx: 'buzz', gain: 0.8, at: p.c })
        return { fx: 'click', say: 'It buzzes face down, with light round its edges. Nothing urgent.' }
      },
      step(dt, c) {
        if (t >= LAST) return
        t += dt
        if (t >= LAST) return still()
        const hum = !c.calm && (t < 0.5 || (t > 0.75 && t < 1.25)) ? 1 : 0
        place('mvPhone', {
          at: p.c,
          d: [0.0005 * hum * Math.sin(t * 171), 0, 0.0004 * hum * Math.cos(t * 133)],
          q: qaxis(Y, 0.01 * hum * Math.sin(t * 153))
        })
        glow.value = 5 * Math.min(1, t * 8) * Math.min(1, (LAST - t) / 0.8)
        light.visible = true
      }
    })
  }

  // Real caps, each its own. Typing on your own keyboard at the computer presses one here as well
  function keyboard() {
    const keys = room.keys || []
    if (!keys.length) return
    const min = [0, 1, 2].map(i => Math.min(...keys.map(k => k.at[i])) - 0.02),
      max = [0, 1, 2].map(i => Math.max(...keys.map(k => k.at[i])) + 0.02),
      down = new Map()
    const press = (k, after = 0) => down.set(k, -after)
    let left = 0
    api.tap = code => {
      let h = 0
      for (const x of String(code)) h = (h * 31 + x.charCodeAt(0)) % 9973
      press(keys[h % keys.length])
    }
    toy('keys', [], {
      box: { min, max },
      title: 'Keyboard',
      group: 'Desk',
      grow: 0,
      label: 'Type something',
      state: undefined,
      read: () => down.size > 0,
      busy: () => down.size > 0,
      home: () => {
        for (const k of down.keys()) k.down(0)
        down.clear()
        left = 0
      },
      use: () => {
        for (let i = 0; i < 11; i++) press(keys[Math.floor(Math.random() * keys.length)], 0.05 + i * 0.1 + Math.random() * 0.04)
        left = 11
        return { type: true, say: 'The keys clatter' }
      },
      step(dt, c) {
        for (const [k, t] of down) {
          const now = t + dt
          if (t <= 0 && now > 0 && left) {
            left--
            tell({ fx: 'key', gain: 0.55 + Math.random() * 0.3, at: k.at })
          }
          if (now > 0.16) {
            k.down(0)
            down.delete(k)
            continue
          }
          down.set(k, now)
          k.down(now <= 0 ? 0 : c.calm ? 0.003 : 0.0034 * Math.min(1, now / 0.03) * Math.min(1, (0.16 - now) / 0.06))
        }
      }
    })
  }

  // The cones follow the kick drum of whatever record is on
  function speakers() {
    const cones = ['mvConeL', 'mvConeR'].filter(t => has(t))
    if (!cones.length) return
    let loud = false,
      knock = 0,
      drawn = 0
    for (const [i, tag] of cones.entries()) {
      const c = part(tag).c,
        box = { min: [c[0] - 0.083, c[1] - 0.096, c[2] - 0.012], max: [c[0] + 0.083, c[1] + 0.175, c[2] + 0.2] }
      const t = toy(i ? 'speakers' + (i + 1) : 'speakers', [tag], {
        box,
        title: 'Speakers',
        group: 'Play',
        grow: 0,
        label: () => (loud ? 'Turn down' : 'Turn up'),
        state: () => loud,
        read: () => loud,
        home: () => {
          loud = false
          return { loud }
        },
        use: () => {
          loud = !loud
          knock = 1
          return { fx: 'thump', loud, say: loud ? 'Louder' : 'Back to room level' }
        },
        ...(i
          ? {}
          : {
              step(dt, c) {
                knock *= Math.exp(-13 * dt)
                if (knock < 0.01) knock = 0
                const x = c.calm ? 0 : Math.max(knock, (c.thump || 0) * (loud ? 1 : 0.55))
                if (x === drawn) return
                drawn = x
                for (const tag of cones) place(tag, { d: [0, 0, -0.0035 * x] })
              }
            })
      })
      if (i) t.twin = true
    }
  }

  // Cloth on a hook: it swings out from the wall and along it, and never goes through it
  function hanging(name, tag, { title, say, fx, hz, kick, inset = [0, 0] }) {
    if (!has(tag)) return
    const p = part(tag),
      hook = [p.c[0], p.max[1], p.max[2]],
      along = new Spring(0, hz, 0.13),
      away = new Spring(0, hz * 1.12, 0.16)
    let side = 1
    // inset: the sleeves and shoulders reach behind their neighbours on the rack, which want to be picked too
    toy(name, [tag], {
      box: { min: [p.min[0] + inset[0], p.min[1], p.min[2]], max: [p.max[0], p.max[1] - inset[1], p.max[2]] },
      title,
      group: 'Room',
      label: 'Give it a push',
      read: () => !along.still,
      busy: () => !along.still || !away.still,
      home: () => {
        for (const s of [along, away]) s.x = s.v = 0
        place(tag)
      },
      use: c => {
        side = -side
        if (!c.calm) {
          along.v = side * kick * 0.28
          away.v = kick * 0.55
        }
        return { fx, say }
      },
      step(dt, c) {
        if (along.still && away.still) return
        const a = along.step(dt, c.calm)
        let b = away.step(dt, c.calm)
        if (b < 0) {
          away.x = b = 0
          if (away.v < -0.12) tell({ fx: 'soft', gain: 0.3, at: p.c })
          away.v *= -0.3
        }
        place(tag, { at: hook, q: qaxis(Z, a), d: [0, 0, 0] })
        room.moves[tag].value.premultiply(
          new THREE.Matrix4()
            .makeTranslation(...hook)
            .multiply(new THREE.Matrix4().makeRotationX(b))
            .multiply(new THREE.Matrix4().makeTranslation(...hook.map(x => -x)))
        )
      }
    })
  }

  // A ball of paper, and a basket to throw it back into
  function waste() {
    if (!has('mvWaste')) return
    const p = part('mvWaste'),
      RIM = { at: [-1.985, 0.28, -1.8], r: 0.125 },
      wall = (x, z, w, d) =>
        world.blocks.push(block({ name: 'waste', c: [RIM.at[0] + x, 0.135, RIM.at[2] + z], h: [w, 0.135, d], q: [0, 0, 0, 1] }))
    wall(-0.121, 0, 0.008, 0.115)
    wall(0.121, 0, 0.008, 0.115)
    wall(0, -0.121, 0.115, 0.008)
    wall(0, 0.121, 0.115, 0.008)
    let y = 9
    const b = carry(
      'waste',
      'mvWaste',
      {
        title: 'Paper ball',
        label: 'Pick up',
        pick: 'paper',
        say: 'You are holding a paper ball. The basket under the desk is the goal.',
        toss: 3.4,
        spin: 7
      },
      {
        ball: 0.046,
        mass: 0.012,
        bounce: 0.25,
        grip: 0.5,
        roll: 1.6,
        air: 0.5,
        spin: 1.2,
        onHit: (v, o, x) => tell({ fx: 'paper', gain: Math.min(0.6, v / 4), at: x })
      }
    )
    b.t.group = 'Desk'
    steps.push(() => {
      if (held.name === 'waste' || !b.moved) {
        y = 9
        return
      }
      const in_ = Math.hypot(b.p[0] - RIM.at[0], b.p[2] - RIM.at[2]) < RIM.r
      if (in_ && y >= RIM.at[1] && b.p[1] < RIM.at[1]) {
        b.put()
        y = 9
        tell({ fx: 'paper', gain: 0.8, at: RIM.at })
        tell({ say: 'In the basket', show: true })
        return
      }
      y = b.p[1]
    })
  }

  // Doors that are only fronts. Better to say so than to look broken
  function fronts() {
    const s = (room.solids || []).find(q => q.name === 'storage'),
      up = (room.solids || []).find(q => q.name === 'shelves')
    if (!s || !up) return
    let t = 0
    const door = (name, title, box, say) =>
      (toy(name, [], {
        box,
        title,
        group: 'Room',
        grow: 0,
        label: 'Try it',
        read: () => t > 0,
        busy: () => t > 0,
        home: () => {
          t = 0
        },
        use: () => {
          t = 1.2
          return { fx: 'knob', say }
        },
        step(dt) {
          t = Math.max(0, t - dt)
        }
      }).plain = true)
    door(
      'cupboard',
      'Cupboard doors',
      { min: [s.min[0], 0.03, s.min[2] - 0.012], max: [1.7, s.max[1] - 0.045, s.min[2] + 0.02] },
      'They stay shut: these doors and drawers are fronts only.'
    )
    door(
      'flaps',
      'Top cupboard',
      { min: [1.05, up.max[1] - 0.25, up.min[2] - 0.012], max: [1.71, up.max[1] - 0.03, up.min[2] + 0.02] },
      'It stays shut: these two doors are fronts only.'
    )
  }
}
