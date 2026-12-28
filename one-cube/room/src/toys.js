// The things in the room you can use: what each is, where it is, what it does and how it moves.
// Drawing only; the page decides about keys, sound and where the camera goes.
import * as THREE from 'three'
import { Claim, GW, GH, HELD, TRAIL } from './claim.js'
import { digits, texture, FONT } from './art.js'
import { WINDOW, ROOM } from './layout.js'
import { makePlay } from './play.js'
import { about, box, closeUp, grow, islands, mid, seats, square, touches } from './places.js'
import { outward } from './shape.js'

const ease = t => t * t * (3 - 2 * t),
  near = (a, b, k) => (Math.abs(b - a) < 1e-4 ? b : a + (b - a) * k)

// Every separate object that answers in its own way, for the page, the tests and anyone who wants to check.
// back: how it changes back. again: use it once more. time: by itself after a moment. leave: step back or close. tidy: "Tidy the room" (or a reload)
// needs: the moving pieces it is made of. Looking closer at a picture is not counted
export const COUNTED = [
  ['lamp:desk', 'Desk lamp', 'turns on and off', 'again'],
  ['lamp:bed', 'Globe lamps', 'turn on and off', 'again'],
  ['lamp:floor', 'Reading lamp', 'turns on and off', 'again'],
  ['lamp:ceiling', 'Ceiling spots', 'turn on and off', 'again'],
  ['lamp:halo', 'Wall glow', 'turns on and off', 'again'],
  ['lamp:strip', 'Shelf lights', 'turn on and off', 'again'],
  ['switch', 'Light switch', 'flips every lamp at once', 'again'],
  ['blinds', 'Blinds', 'lower and rise', 'again'],
  ['screen', 'Computer', 'opens the cube on its screen', 'leave'],
  ['record', 'Record player', 'the arm swings over and music plays', 'again'],
  ['arcade', 'Arcade cabinet', 'plays a full game, Claim', 'leave'],
  ['cards', 'Deck of cards', 'turns over a random card', 'tidy'],
  ['timer', 'Solve timer', 'starts and stops', 'tidy'],
  ['drawer', 'Bedside drawer', 'slides open', 'again'],
  ['camera', 'Instant camera', 'takes a photo of the view', 'leave'],
  ['lamp:wall', 'Arm lamp over the bed', 'turns on and off, and nods', 'again'],
  ['keys', 'Keyboard', 'its keys go down, and the cube on the screen turns', 'time'],
  ['clock', 'Desk clock', 'switches between 24 and 12 hours', 'again'],
  ['plant', 'Snake plant', 'its leaves shake and rustle', 'time'],
  ['door', 'Door', 'the handle turns, and it is locked', 'time'],
  ['sit:chair', 'Desk chair', 'you sit down', 'leave'],
  ['sit:pouf', 'Pouf', 'you sit by the window', 'leave'],
  ['sit:bed', 'Bed', 'you lie down', 'leave'],
  ['sash', 'Window', 'opens, lets in the street and stirs the curtains', 'again', ['mvSash']],
  ['valve', 'Radiator valve', 'turns, and the metal ticks as it warms', 'again', ['mvValve']],
  ['wand', 'Blinds wand', 'twists the blinds half shut', 'again', ['mvWand']],
  ['deskDrawer', 'Desk drawer', 'slides open', 'again', ['mvDeskDrawer']],
  ['fan', 'Desk fan', 'spins, turns its head and stirs the leaves', 'again', ['mvFanBlade']],
  ['cradle', "Newton's cradle", 'balls swing and click', 'again', ['mvBall0', 'mvBall1', 'mvBall2', 'mvBall3', 'mvBall4']],
  ['mug', 'Mug', 'a sip', 'time', ['mvMug']],
  ['book', 'Loose book', 'slides out of the row', 'again', ['mvBookOut']],
  ['phones', 'Headphones', 'quieten the room and bring the music close', 'again', ['mvPhones']],
  ['disk', 'Floppy disk', 'goes in and the drive reads it, then pops out', 'again', ['mvDisk']],
  ['pen', 'Pen', 'spins', 'time', ['mvPen']],
  ['alarm', 'Alarm clock', 'keeps real time, rings and hops', 'again', ['mvAlarm']],
  ['glasses', 'Reading glasses', 'soften the edges of the view', 'again', ['mvGlasses']],
  ['cap', 'Cap', 'you wear it and see its brim', 'again', ['mvCap']],
  ['teddy', 'Teddy bear', 'squeaks', 'time', ['mvTeddy']],
  ['hat', 'Top hat', 'a rabbit looks out', 'time', ['mvBunny']],
  ['magic', 'Magic wand', 'waves the lamps out in a shower of sparks', 'again', ['mvWandM']],
  ['bin', 'Storage bin', 'slides out', 'again', ['mvBin']],
  ['lp', 'Other record', 'changes the music', 'again', ['mvLp']],
  ['lens', 'Camera lens ring', 'turns, and photos come out closer', 'again', ['mvLens']],
  ['basket', 'Wool basket', 'its lid lifts and leans back', 'again', ['mvBasketLid']],
  ['lava', 'Lava lamp', 'the wax rises and glows', 'again', ['lava']],
  ['phone', 'Phone', 'buzzes, with light round its edges', 'time', ['mvPhone']],
  ['speakers', 'Speakers', 'play louder or softer, and their cones move with the drum', 'again', ['mvConeL', 'mvConeR']],
  ['coat', 'Work jacket', 'swings on its hook', 'time', ['mvCoat']],
  ['tote', 'Tote bag', 'swings on its hook', 'time', ['mvTote']],
  ['waste', 'Paper ball', 'pick up and throw; it knows when it lands in the basket', 'tidy', ['mvWaste']],
  ['loose', 'Loose speedcube', 'pick up, carry, throw; it scrambles', 'tidy', ['mvLoose']],
  ['ball', 'Football', 'kick it by walking or pressing; it rolls and bounces', 'tidy', ['mvBallKick']],
  ['pillow', 'Pillow', 'pick up, carry, throw; it squashes', 'tidy', ['mvPillow']],
  ['plane', 'Paper plane', 'pick up and throw; it glides and lands', 'tidy', ['mvPlane']],
  ['skate', 'Skateboard', 'set down, then push; it rolls across the floor', 'tidy', ['mvSkate']]
].map(([name, title, does, back, needs = []]) => ({ name, title, does, back, needs }))

export function makeToys({ canvas, room, live, liveMat, art, meta, S, T }) {
  const { shared, moves } = room,
    P = Object.fromEntries(Object.entries(meta.pivots).map(([k, v]) => [k, new THREE.Vector3(...v)])),
    m4 = new THREE.Matrix4(),
    q = new THREE.Quaternion(),
    X = new THREE.Vector3(1, 0, 0),
    Y = new THREE.Vector3(0, 1, 0),
    Z = new THREE.Vector3(0, 0, 1)
  // Turn a piece about a fixed point, and slide it
  const pose = (tag, at, axis, a, dx = 0, dy = 0, dz = 0) => {
    const u = moves[tag]
    if (!u) return
    q.setFromAxisAngle(axis, a)
    u.value
      .makeRotationFromQuaternion(q)
      .setPosition(at.x + dx, at.y + dy, at.z + dz)
      .multiply(m4.makeTranslation(-at.x, -at.y, -at.z))
  }
  const U = v => ({ value: v }),
    s = {
      drawer: 0,
      wantDrawer: 0,
      spin: 0,
      speed: 0,
      arm: 0,
      play: false,
      played: 0,
      knob: 0,
      sw: 1,
      rec: false,
      h12: false,
      timer: { on: false, from: 0, last: 0 },
      leaf: 0,
      card: null,
      flip: 1,
      stick: [0, 0],
      photo: false,
      blink: 0,
      seat: ''
    }

  // ---- The arcade cabinet
  const game = new Claim(11),
    AW = 288,
    AH = 216,
    cv = canvas(AW, AH),
    c = cv.getContext('2d'),
    tex = texture(cv)
  tex.generateMipmaps = true
  const eve = canvas(GW * 4, GH * 4)
  evening(eve.getContext('2d'), GW * 4, GH * 4)
  let playing = false,
    since = 9
  function paint() {
    const g = game.g
    c.fillStyle = '#05080d'
    c.fillRect(0, 0, AW, AH)
    c.drawImage(eve, 16, 20)
    c.fillStyle = '#0b1420'
    for (let y = 0; y < GH; y++) {
      let x = 0
      while (x < GW) {
        if (g[y * GW + x] === HELD) {
          x++
          continue
        }
        const a = x
        while (x < GW && g[y * GW + x] !== HELD) x++
        c.fillRect(16 + a * 4, 20 + y * 4, (x - a) * 4, 4)
      }
    }
    c.fillStyle = '#1b3142'
    for (let y = 4; y < GH; y += 6) for (let x = 4; x < GW; x += 6) if (g[y * GW + x] === 0) c.fillRect(17 + x * 4, 21 + y * 4, 2, 2)
    c.fillStyle = '#ffcf6b'
    for (const i of game.trail) c.fillRect(16 + (i % GW) * 4, 20 + ((i / GW) | 0) * 4, 4, 4)
    c.fillStyle = '#fff3d6'
    c.fillRect(16, 20, GW * 4, 1)
    c.fillRect(16, 19 + GH * 4, GW * 4, 1)
    c.fillRect(16, 20, 1, GH * 4)
    c.fillRect(15 + GW * 4, 20, 1, GH * 4)
    for (const f of game.foes) {
      const x = 18 + f.x * 4,
        y = 22 + f.y * 4,
        a = Math.atan2(f.vy, f.vx) + since * 3
      c.fillStyle = '#48d6cf'
      c.beginPath()
      for (let i = 0; i < 8; i++) {
        const r = i % 2 ? 3.4 : 9,
          b = a + (i * Math.PI) / 4
        c.lineTo(x + Math.cos(b) * r, y + Math.sin(b) * r)
      }
      c.fill()
      c.fillStyle = '#eafffb'
      c.fillRect(x - 1.5, y - 1.5, 3, 3)
    }
    const px = 18 + game.x * 4,
      py = 22 + game.y * 4
    c.fillStyle = game.flash > 0 && (since * 14) % 2 < 1 ? '#ff6a4a' : '#ffffff'
    c.beginPath()
    c.moveTo(px, py - 6.5)
    c.lineTo(px + 6.5, py)
    c.lineTo(px, py + 6.5)
    c.lineTo(px - 6.5, py)
    c.fill()
    c.textBaseline = 'middle'
    c.font = `600 12px ${FONT}`
    c.fillStyle = '#ffd98a'
    c.textAlign = 'left'
    c.fillText(String(game.score).padStart(5, '0'), 16, 10)
    c.textAlign = 'center'
    c.fillText(Math.floor(game.claimed * 100) + '%', AW / 2, 10)
    c.textAlign = 'right'
    if (!playing) c.fillText('BEST ' + game.best, AW - 16, 10)
    else
      for (let i = 0; i < game.lives; i++) {
        const x = AW - 21 - i * 13
        c.beginPath()
        c.moveTo(x, 5)
        c.lineTo(x + 5, 10)
        c.lineTo(x, 15)
        c.lineTo(x - 5, 10)
        c.fill()
      }
    const say = !playing
      ? (since * 0.8) % 2 < 1.3
        ? 'STEP UP TO PLAY'
        : ''
      : game.over
        ? 'GAME OVER'
        : game.won > 0
          ? 'EVENING CLEARED'
          : ''
    if (say) {
      c.textAlign = 'center'
      c.font = `600 20px ${FONT}`
      const w = c.measureText(say).width + 26
      c.fillStyle = '#05080dcc'
      c.fillRect(AW / 2 - w / 2, 98, w, 34)
      c.fillStyle = '#fff3d6'
      c.fillText(say, AW / 2, 116)
      if (game.over && playing) {
        c.font = `500 11px ${FONT}`
        c.fillText('push any way to start again', AW / 2, 146)
      }
    }
    tex.needsUpdate = true
    const k = game.claimed
    shared.uArc.value.set(0.3 + 0.62 * k, 0.46 + 0.1 * k, 0.56 - 0.22 * k).multiplyScalar(0.95 * S.arcade)
  }
  paint()
  const aOn = U(1)
  liveMat(
    'arcade',
    `uniform sampler2D t;
      uniform float uOn, uEye;
      void main(){
        vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
        vec2 w = fwidth(v);
        vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb;
        float fine = clamp(1.5 - max(w.x, w.y) * 330., 0., 1.);
    c *= mix(1., .78 + .32 * sin(v.y * 216. * 6.2832), fine * .6);
    vec2 e = min(v, 1. - v) * vec2(4., 3.);
    c *= smoothstep(-.02, .12, min(e.x, e.y));
    float f = fres(N, V);
    o = vec4(c * 1.55 * uOn / uEye * (1. - f) + vec3(.012, .014, .016) * here() + env(reflect(-V, N), .12) * f * .6, 1.);
    }`,
    { t: U(tex), uOn: aOn, uEye: T.uEye }
  )
  liveMat(
    'marquee',
    `
      uniform sampler2D t;
      uniform float uOn, uEye;
      void main(){
        vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
        vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb;
        o = vec4(c * (here() * .5 + (1.25 + .25 * sin(vP.x * 5.)) * uOn / uEye) + env(reflect(-V, N), .1) * fres(N, V) * .5, 1.);
      }
    `,
    { t: U(room.tex.prints2), uOn: aOn, uEye: T.uEye }
  )

  // ---- Small lamps on machines. The room's own lights are drawn by glow.js
  const rec = U(0),
    deck = U(0)
  liveMat('rec', 'uniform float k; void main(){ o = vec4(vec3(.12, .012, .01) * (here() + .2) + vec3(4., .22, .12) * k, 1.); }', { k: rec })
  liveMat('ttled', 'uniform float k; void main(){ o = vec4(vec3(.05, .06, .05) + vec3(2.8, 1.5, .5) * k, 1.); }', { k: deck })

  // ---- Solve timer
  const tc = canvas(312, 120),
    t2 = tc.getContext('2d'),
    ttex = texture(tc)
  let shown = ''
  function lcd(ms) {
    const n = Math.min(5999, Math.floor(ms / 10)),
      str = String(n).padStart(4, '0')
    if (str === shown) return
    shown = str
    t2.fillStyle = '#0a0d0c'
    t2.fillRect(0, 0, 312, 120)
    ;[...str].forEach((d, i) => {
      if (i || d !== '0') digits(t2, +d, 26 + i * 66 + (i > 1 ? 14 : 0), 18, 48, 84, '#ffb562', '#1c1712', 10)
    })
    t2.fillStyle = '#ffb562'
    t2.fillRect(151, 92, 10, 10)
    ttex.needsUpdate = true
  }
  lcd(0)
  liveMat(
    'timer',
    `
      uniform sampler2D t;
      uniform float uEye;
      void main(){
        vec3 N = normalize(vN), V = normalize(cameraPosition - vP);
        o = vec4(texture(t, vec2(v.x, 1. - v.y)).rgb * 1.3 / uEye + env(reflect(-V, N), .12) * fres(N, V) * .5, 1.);
      }
    `,
    { t: U(ttex), uEye: T.uEye }
  )

  // ---- A deck of cards
  const cc = canvas(252, 352),
    k2 = cc.getContext('2d'),
    ctex = texture(cc),
    flip = U(1),
    face = U(0)
  function drawCard(n) {
    const suit = '♠♥♦♣'[(n >> 4) & 3],
      rank = ['A', 2, 3, 4, 5, 6, 7, 8, 9, 10, 'J', 'Q', 'K'][n & 15],
      red = suit === '♥' || suit === '♦'
    k2.fillStyle = '#f8f3e6'
    k2.fillRect(0, 0, 252, 352)
    k2.fillStyle = red ? '#b5321f' : '#1b2328'
    k2.textAlign = 'center'
    k2.textBaseline = 'middle'
    for (const a of [0, 1]) {
      k2.save()
      if (a) {
        k2.translate(252, 352)
        k2.rotate(Math.PI)
      }
      k2.font = `600 46px ${FONT}`
      k2.fillText(rank, 36, 42)
      pip(k2, suit, 36, 84, 17)
      k2.restore()
    }
    if (typeof rank === 'number') {
      const xs = [84, 126, 168],
        rows = {
          2: [
            [1, 0],
            [1, 6]
          ],
          3: [
            [1, 0],
            [1, 3],
            [1, 6]
          ],
          4: [
            [0, 0],
            [2, 0],
            [0, 6],
            [2, 6]
          ]
        },
        base = rows[4]
      let l = rows[rank] || [...base]
      if (rank === 5) l.push([1, 3])
      if (rank > 5) l.push([0, 3], [2, 3])
      if (rank === 7 || rank === 8) l.push([1, 1.5])
      if (rank === 8) l.push([1, 4.5])
      if (rank > 8)
        l = [0, 2, 4, 6]
          .flatMap(y => [
            [0, y],
            [2, y]
          ])
          .concat(
            rank === 9
              ? [[1, 3]]
              : [
                  [1, 1],
                  [1, 5]
                ]
          )
      for (const [x, y] of l) pip(k2, suit, xs[x], 62 + y * 38, 19, y > 3)
    } else {
      pip(k2, suit, 126, 176, 66)
      if (rank !== 'A') {
        k2.fillStyle = '#f8f3e6'
        k2.font = `600 62px ${FONT}`
        k2.fillText(rank, 126, 180)
      }
    }
    ctex.needsUpdate = true
  }
  drawCard(0)
  liveMat(
    'card',
    `uniform sampler2D t, b;
      uniform vec4 uBack;
      uniform float uFlip, uFace;
      void main(){
        float w = abs(uFlip * 2. - 1.);
        vec2 p = vec2((v.x - .5) / max(w, .02) + .5, v.y);
        if (p.x < 0. || p.x > 1.) discard;
        bool up = uFlip > .5 == uFace > .5;
    vec2 e = min(p, 1. - p) * vec2(63., 88.);
    if (length(max(vec2(4.) - e, 0.)) > 4.) discard;
    vec3 c = up ? texture(t, vec2(p.x, 1. - p.y)).rgb : texture(b, vec2(uBack.x + (uBack.z - uBack.x) * p.x, 1. - uBack.y - (uBack.w - uBack.y) * p.y)).rgb;
    o = vec4(c * here() * (.75 + .25 * w), 1.);
    }`,
    { t: U(ctex), b: U(room.tex.prints2), uBack: U(new THREE.Vector4(...BACK)), uFlip: flip, uFace: face }
  )

  // The pieces that move. Whatever the model lacks is simply not there
  const play = makePlay({ room, live, liveMat, meta, S, T })

  // ---- What you can use. One list feeds the label, the pointer and the plain list of buttons.
  // Every box comes from the model, so a piece may move or be left out: without it, its thing is not there
  const solids = room.solids || [],
    solid = n => {
      const q = solids.find(q => q.name === n)
      return q && box(q.min, q.max)
    },
    tag = t => live[t]?.box && box(live[t].box.min.toArray(), live[t].box.max.toArray()),
    first = (...l) => l.find(Boolean)
  const lampAt = k => meta.lamps?.[k],
    parts = t => (live[t] ? islands(play.part(t).pts) : [])
  const things = [],
    places = seats(solids)
  // `also` names furniture that may stand in the way of the first touch; whatever overlaps the thing never does
  function add(name, b, o, also = []) {
    if (!b) return
    const t = { name, group: 'Play', ...o, min: b.min, max: b.max }
    t.ignore = [...solids.filter(q => touches(t, q)).map(q => q.name), ...also]
    things.push(t)
    return t
  }
  const lamp = (k, title, boxes, also) => {
    if (k in S.on)
      boxes
        .filter(Boolean)
        .forEach((b, i) =>
          add(
            'lamp:' + k,
            b,
            {
              title,
              label: () => (S.on[k] && S.lamps > 0.5 ? 'Turn off' : 'Turn on'),
              group: 'Lights',
              state: () => S.on[k] > 0.5 && S.lamps > 0.5,
              lamp: k,
              ...(i ? { twin: true } : {})
            },
            also
          )
        )
  }
  {
    // The desk lamp's own mesh, or the space round its bulb
    const arm = room.scene.children.find(m => /desk_lamp/.test(m.name || '') && m.geometry?.boundingBox)?.geometry.boundingBox,
      a = arm && box(arm.min.toArray(), arm.max.toArray()),
      l = lampAt('desk')
    lamp(
      'desk',
      'Desk lamp',
      [
        a && a.max[0] - a.min[0] < 0.9
          ? a
          : l && { min: [l[0] - 0.26, l[1] - 0.41, l[2] - 0.22], max: [l[0] + 0.12, l[1] + 0.14, l[2] + 0.14] }
      ],
      ['computer']
    )
  }
  const bulb = first(tag('globe'), tag('bulbBed')),
    floor = tag('bulbFloor'),
    spot = parts('spotGlow'),
    hang = lampAt('ceiling')
  lamp('bed', 'Globe lamps', [bulb && grow(bulb, 0.07, 0.09, 0.07)])
  lamp('floor', 'Reading lamp', [
    floor && {
      min: [mid(floor)[0] - 0.22, mid(floor)[1] - 0.85, mid(floor)[2] - 0.22],
      max: [mid(floor)[0] + 0.22, mid(floor)[1] + 0.2, mid(floor)[2] + 0.22]
    }
  ])
  lamp('ceiling', 'Ceiling spots', spot.length ? spot.map(b => grow(b, 0.05, 0.05, 0.05)) : [hang && about(hang, 0.2, 0.22, 0.2)])
  lamp('wall', 'Arm lamp over the bed', [tag('mvWallHead') && grow(tag('mvWallHead'), 0.03)])
  // Every strip has a thin box of its own, just under the board it sits in, so nothing on the shelves is covered
  const under = ([a, b]) => {
    const out = -Math.sign(a[2]),
      z = [a[2] - out * 0.02, a[2] + out * 0.13]
    return { min: [Math.min(a[0], b[0]), a[1] - 0.032, Math.min(...z)], max: [Math.max(a[0], b[0]), a[1] + 0.008, Math.max(...z)] }
  }
  lamp(
    'strip',
    'Shelf lights',
    meta.lamps?.lines?.length
      ? meta.lamps.lines.map(under)
      : live.ledStrip
        ? parts('ledStrip').map(b => grow(b, 0.01, 0.035, 0.05))
        : [lampAt('strip') && about(lampAt('strip'), 0.6, 0.07, 0.12)]
  )
  {
    const h = tag('ledHalo'),
      t =
        h &&
        add(
          'lamp:halo',
          { min: [h.min[0], Math.max(h.min[1], 1.2), h.min[2] - 0.02], max: [h.max[0], h.max[1], h.max[2] + 0.06] },
          {
            title: 'Wall glow',
            label: () => (S.on.halo && S.lamps > 0.5 ? 'Turn off' : 'Turn on'),
            group: 'Lights',
            state: () => S.on.halo > 0.5 && S.lamps > 0.5,
            lamp: 'halo'
          }
        )
    if (t && !('halo' in S.on)) things.pop()
    else if (t) {
      t.near = 'wall'
      const c = mid(t)
      places.wall = square([c[0], c[1], t.max[2]], outward(c, ROOM), t.max[0] - t.min[0], 1.3, 3.2)
    }
  }
  const sw = tag('mvSwitch'),
    disc = tag('mvPlatter'),
    lens = tag('mvLens'),
    red = tag('rec'),
    knob = tag('mvKnob'),
    pot = solid('plant'),
    cardBox = tag('card'),
    time = tag('timer'),
    tray = tag('mvDrawer'),
    dial = tag('clock')
  add('switch', sw && grow(sw, 0.05), {
    title: 'Light switch',
    label: () => (S.lamps > 0.5 ? 'All lights off' : 'All lights on'),
    group: 'Lights',
    state: () => S.lamps > 0.5
  })
  add('record', disc && about([mid(disc)[0] + 0.03, mid(disc)[1] - 0.01, mid(disc)[2]], 0.22, 0.09, 0.17), {
    title: 'Record player',
    label: () => (s.play ? 'Stop' : 'Play'),
    state: () => s.play,
    near: 'record'
  })
  add('arcade', solid('arcade'), { title: 'Arcade cabinet', label: 'Play Claim', place: 'arcade' }, ['arcadePanel'])
  add('cards', cardBox && grow(cardBox, 0.09, 0.05, 0.11), { title: 'Deck of cards', label: 'Turn one over', place: 'cards' })
  add('timer', time && grow(time, 0.03), {
    title: 'Solve timer',
    label: () => (s.timer.on ? 'Stop' : 'Start'),
    state: () => s.timer.on,
    place: 'timer',
    near: time && 'timer'
  })
  add('drawer', tray && grow(tray, 0.02), {
    title: 'Bedside drawer',
    label: () => (s.wantDrawer ? 'Close' : 'Open'),
    state: () => !!s.wantDrawer
  })
  if (lens || red) {
    const l = [lens, red].filter(Boolean),
      b = { min: [0, 1, 2].map(i => Math.min(...l.map(q => q.min[i]))), max: [0, 1, 2].map(i => Math.max(...l.map(q => q.max[i]))) }
    add('camera', about(mid(b), 0.14, 0.15, 0.14), { title: 'Instant camera', label: 'Take a photo' })
  }
  add('clock', dial && grow(dial, 0.035), { title: 'Desk clock', label: () => (s.h12 ? 'Show 24 hours' : 'Show 12 hours') })
  add('plant', pot && { min: pot.min, max: [pot.max[0], pot.max[1] + 0.15, pot.max[2]] }, {
    title: 'Snake plant',
    label: 'Brush the leaves'
  })
  if (knob) {
    const c = mid(knob),
      wide = c[0] < -1.49 ? [c[0] - 0.08, c[0] + 0.8] : [c[0] - 0.8, c[0] + 0.08]
    add('door', { min: [wide[0], 0, 2.03], max: [wide[1], 2.06, 2.1] }, { title: 'Door', label: 'Try the handle' }, ['shoes'])
  }
  add(
    'sit:chair',
    solid('chair') && {
      min: solid('chair').min,
      max: (solid('chairBack') || solid('chair')).max.map((x, i) => (i === 1 ? x : solid('chair').max[i]))
    },
    { title: 'Desk chair', label: 'Sit down', group: 'Rest', place: 'chair' },
    ['chairBack']
  )
  add('sit:pouf', solid('pouf'), { title: 'Seat by the window', label: 'Sit down', group: 'Rest', place: 'pouf' })
  {
    const b = solid('bed')
    add(
      'sit:bed',
      b && { min: [b.min[0], 0.2, b.min[2]], max: [b.max[0], b.max[1] + 0.12, b.max[2]] },
      { title: 'Bed', label: 'Lie down', group: 'Rest', place: 'bed' },
      ['bedHead']
    )
  }
  // Close-ups
  {
    const g = room.scene.children.find(m => m.name === 'A:printUnit')?.geometry?.boundingBox,
      b = g && box(g.min.toArray(), g.max.toArray())
    if (b) {
      add('solved', grow(b, 0.012), {
        title: 'SOLVED poster',
        label: 'Look closer',
        group: 'On the wall',
        place: 'solved',
        plain: true,
        about: 'A cube has 43 252 003 274 489 856 000 arrangements. Only one of them is this.'
      })
      places.solved = square(mid(b), outward(mid(b), ROOM), b.max[0] - b.min[0], b.max[1] - b.min[1])
    }
  }
  if (live.arcade) {
    const c = mid(tag('arcade'))
    places.arcade = { ...square(c, [0, 0.3, -0.954], 0.5, 0.56, 0.74) }
  }
  if (time) {
    const o = outward(mid(time), ROOM)
    places.timer = square(mid(time), [o[0], 1.05, o[2]], 0.3, 0.2)
  }
  if (cardBox) {
    const c = mid(cardBox),
      o = outward(c, ROOM)
    places.cards = square([c[0], c[1], c[2]], [o[0] * 0.5, 0.84, o[2] * 0.5], 0.34, 0.28)
  }
  if (live.art) {
    const b = tag('art')
    places.frame = square(mid(b), outward(mid(b), ROOM), b.max[0] - b.min[0] + 0.08, b.max[1] - b.min[1] + 0.08)
  }

  // Everything here changes state. The page adds sound and words
  const act = {
    record() {
      s.play = !s.play
      return { fx: 'click', music: s.play, say: s.play ? 'Record playing' : 'Record stopped' }
    },
    timer(now) {
      const t = s.timer
      if (t.on) {
        t.on = false
        t.last = now - t.from
      } else {
        t.on = true
        t.from = now
      }
      return { fx: 'beep', say: t.on ? 'Timer running' : `Stopped at ${(t.last / 1000).toFixed(2)} seconds` }
    },
    cards() {
      const names = ['ace', 2, 3, 4, 5, 6, 7, 8, 9, 10, 'jack', 'queen', 'king'],
        i = Math.floor(Math.random() * 52),
        n = (((i / 13) | 0) << 4) | (i % 13)
      s.card = n
      drawCard(n)
      face.value = 1
      s.flip = 0
      return { fx: 'card', say: `The ${names[n & 15]} of ${['spades', 'hearts', 'diamonds', 'clubs'][n >> 4]}` }
    },
    drawer() {
      s.wantDrawer = s.wantDrawer ? 0 : 1
      return { fx: 'drawer', say: s.wantDrawer ? 'Drawer open. A notebook and a tin of cube grease.' : 'Drawer closed' }
    },
    camera() {
      s.photo = true
      s.blink = 1.6
      return { fx: 'shutter', photo: true, say: 'A photo of what you see now' }
    },
    clock() {
      s.h12 = !s.h12
      return { fx: 'click', say: s.h12 ? 'Clock shows 12 hours' : 'Clock shows 24 hours' }
    },
    plant() {
      s.leaf = 1
      s.brush = 0
      return { fx: 'leaf', say: 'The leaves rustle' }
    },
    door() {
      s.knob = 1
      return { fx: 'knob', say: 'Locked. The room is this side of the door.' }
    },
    arcade(on) {
      playing = on
      if (on && (game.over || !game.human)) {
        game.start()
        game.human = true
      }
      if (!on) game.human = false
      paint()
      return {}
    }
  }
  things.push(...play.things)
  // Small things worth a close look get a second option
  for (const [n, o] of [
    ['record', { least: 0.34, tilt: 0.7, turn: 0.4 }],
    ['cradle', {}],
    ['alarm', {}],
    ['hat', { least: 0.3 }],
    ['teddy', { tilt: 0.7, turn: -0.9 }],
    ['lava', {}],
    ['drawer', { least: 0.4, tilt: 1.1 }],
    ['camera', {}],
    ['fan', {}],
    ['deskDrawer', { least: 0.42, tilt: 1.0 }],
    ['bin', { least: 0.42, tilt: 0.62 }],
    ['basket', { least: 0.34, tilt: 0.95 }],
    ['lp', { least: 0.42, tilt: 0.3, turn: 0.6 }]
  ]) {
    const t = things.find(t => t.name === n),
      p = t && closeUp(t.span ? { min: t.span.min, max: t.span.max } : t, solids, o)
    if (p) {
      places[n] = p
      t.near = n
    }
  }
  for (const k in play.act) act[k] = (now, c) => play.act[k](c)
  // How far the arm has to turn for its needle to stand a given way from the middle of the record
  const armTo = (() => {
      if (!moves.mvArm || !P.mvPlatter) return () => 0
      const A = P.mvArm,
        C = P.mvPlatter,
        tip = play.part('mvArm').pts.reduce(
          (b, p) => {
            const l = Math.hypot(p[0] - A.x, p[2] - A.z)
            return l > b.l ? { l, p } : b
          },
          { l: 0 }
        ),
        l = tip.l,
        d = Math.hypot(C.x - A.x, C.z - A.z),
        turn = (x, z) => Math.atan2(-z, x),
        wrap = a => Math.atan2(Math.sin(a), Math.cos(a)),
        rest = wrap(turn(tip.p[0] - A.x, tip.p[2] - A.z) - turn(C.x - A.x, C.z - A.z))
      return r => Math.sign(rest) * Math.acos(Math.max(-1, Math.min(1, (d * d + l * l - r * r) / (2 * d * l)))) - rest
    })(),
    armOut = armTo(0.142),
    armIn = armTo(0.062)
  const still = { p: [0, 1.6, 0], f: [0, 0, -1] }
  // What each counted thing looks like right now, as a short text. Tests and the plain list read this
  const reads = {
    record: () => s.play,
    arcade: () => playing,
    cards: () => (s.card === null ? 'back' : 'card ' + s.card),
    timer: () => (s.timer.on ? 'running' : 'stopped at ' + Math.round(s.timer.last)),
    drawer: () => !!s.wantDrawer,
    camera: () => s.photo,
    clock: () => s.h12,
    plant: () => s.leaf > 0,
    door: () => s.knob > 0,
    switch: () => S.lamps > 0.5,
    blinds: () => S.closed > 0.5,
    screen: () => S.screen > 0.5
  }
  const read = n =>
    String(n.startsWith('sit:') ? s.seat === n.slice(4) : n.startsWith('lamp:') ? S.on[n.slice(5)] > 0.5 : (reads[n]?.() ?? play.read(n)))
  function tidy() {
    s.wantDrawer = 0
    s.card = null
    face.value = 0
    s.flip = 1
    s.timer = { on: false, from: 0, last: 0 }
    s.h12 = false
    s.leaf = s.knob = 0
    s.photo = false
    s.play = false
    return play.tidy()
  }
  function lampToggle(k) {
    S.on[k] = S.on[k] ? 0 : 1
    return { fx: 'click', say: things.find(t => t.lamp === k).title + (S.on[k] ? ' on' : ' off') }
  }

  let acc = 0
  return {
    things,
    act,
    lampToggle,
    s,
    game,
    play,
    places,
    read,
    tidy,
    get playing() {
      return playing
    },
    // Something is still moving, so the page must keep drawing even when motion is off
    get busy() {
      return (
        playing ||
        s.timer.on ||
        s.flip < 1 ||
        Math.abs(s.wantDrawer - s.drawer) > 0.001 ||
        s.knob > 0 ||
        (s.play ? s.arm < 1 : s.arm > 0 || s.speed > 0.01) ||
        s.leaf > 0.01 ||
        s.blink > 0 ||
        play.busy
      )
    },
    update(dt, { calm, dir, now, seen, cam = still, walker, view, px, thump = 0 }) {
      const k = r => (calm ? 1 : 1 - Math.exp(-r * dt))
      s.drawer = near(s.drawer, s.wantDrawer, k(6))
      pose('mvDrawer', P.mvDrawer, X, 0, 0, 0, 0.185 * s.drawer)
      // Arm over, then down the side of the record in about four minutes
      s.arm = calm ? +s.play : Math.max(0, Math.min(1, s.arm + ((s.play ? 1 : -1) * dt) / 1.3))
      s.speed = near(s.speed, s.play ? 1 : 0, k(2.2))
      s.played = s.play ? Math.min(1, s.played + dt / 240) : s.arm ? s.played : 0
      if (!calm) s.spin = (s.spin - dt * 3.49 * s.speed) % 6.28318
      pose('mvPlatter', P.mvPlatter, Y, s.spin)
      pose('mvArm', P.mvArm, Y, ease(s.arm) * (armOut + (armIn - armOut) * s.played), 0, Math.sin(Math.PI * s.arm) * 0.008)
      deck.value = near(deck.value, s.play ? 1 : 0, k(9))
      s.knob = Math.max(0, s.knob - dt / 0.55)
      pose('mvKnob', P.mvKnob, Z, calm ? 0 : 0.75 * Math.sin(s.knob * 9.42) * s.knob)
      s.sw = near(s.sw, S.lamps > 0.5 ? 1 : 0, k(22))
      pose('mvSwitch', P.mvSwitch, X, (0.5 - s.sw) * 0.34)
      // Brushed leaves shake quickly and settle; the fan and the open window keep them stirring
      s.leaf *= Math.exp(-1.9 * dt)
      if (s.leaf < 0.01) s.leaf = 0
      else s.brush = (s.brush || 0) + dt
      const gust = s.leaf * Math.min(1, s.brush / 0.12) * 2.6 * Math.sin(s.brush * 17)
      shared.uSway.value = calm ? 0 : play.sway() + (s.leaf ? gust : 0)
      s.flip = calm ? 1 : Math.min(1, s.flip + dt / 0.42)
      flip.value = ease(s.flip)
      s.blink = Math.max(0, s.blink - dt)
      rec.value = s.blink > 0 ? 1 : 0
      if (s.timer.on) lcd(now - s.timer.from)
      else lcd(s.timer.last)
      // The game plays itself while you are across the room, unless motion is off
      since += dt
      let ev = null
      if (playing) {
        if (game.over) {
          if (dir && since > 1) {
            game.start()
            since = 0
          }
        } else ev = game.update(dt, dir)
        if (ev === 'over' || ev === 'level') since = 0
      } else if (!calm && seen) game.demo(dt)
      const want = playing && dir ? { l: [0, 0.28], r: [0, -0.28], u: [0.28, 0], d: [-0.28, 0] }[dir] : [0, 0]
      s.stick = s.stick.map((x, i) => near(x, want[i], k(24)))
      const st = moves.mvStick
      if (st)
        st.value
          .makeTranslation(P.mvStick.x, P.mvStick.y, P.mvStick.z)
          .multiply(m4.makeRotationFromEuler(new THREE.Euler(s.stick[0], 0, -s.stick[1])))
          .multiply(new THREE.Matrix4().makeTranslation(-P.mvStick.x, -P.mvStick.y, -P.mvStick.z))
      acc += dt
      if ((playing || (!calm && seen)) && acc > (playing ? 1 / 40 : 1 / 14)) {
        acc = 0
        paint()
      }
      play.update(dt, { calm, cam, walker, view, px, thump })
      return ev
    }
  }
}
// Where the back of a card is in the prints sheet, which blender/prints.py lays out on 1024 points: left, bottom, right, top.
// The model draws the deck from the side only, so the place is in no mesh and has to be written down here
const BACK = [738.75, 1024 - 419.25, 863.25, 1024 - 244.75].map(x => x / 1024)

function pip(c, suit, x, y, r, down) {
  c.save()
  c.translate(x, y)
  if (down) c.rotate(Math.PI)
  c.scale(r, r)
  c.beginPath()
  if (suit === '♦') {
    c.moveTo(0, -1)
    c.lineTo(0.74, 0)
    c.lineTo(0, 1)
    c.lineTo(-0.74, 0)
  } else if (suit === '♣') {
    for (const [a, b] of [
      [0, -0.46],
      [-0.46, 0.2],
      [0.46, 0.2]
    ]) {
      c.moveTo(a + 0.44, b)
      c.arc(a, b, 0.44, 0, 7)
    }
    c.moveTo(-0.06, 0)
    c.lineTo(-0.3, 1)
    c.lineTo(0.3, 1)
    c.lineTo(0.06, 0)
  } else {
    const f = suit === '♠' ? -1 : 1
    c.moveTo(0, 0.95 * f)
    c.bezierCurveTo(-1.35 * 1, -0.05 * f, -0.75, -1.05 * f, 0, -0.42 * f)
    c.bezierCurveTo(0.75, -1.05 * f, 1.35, -0.05 * f, 0, 0.95 * f)
    if (f < 0) {
      c.moveTo(-0.05, 0.1)
      c.lineTo(-0.32, 1)
      c.lineTo(0.32, 1)
      c.lineTo(0.05, 0.1)
    }
  }
  c.fill()
  c.restore()
}
// The picture under the dark: the same evening as outside
function evening(c, w, h) {
  const g = c.createLinearGradient(0, 0, 0, h)
  ;[
    [0, '#3b4f8f'],
    [0.34, '#b4648a'],
    [0.58, '#f08a4b'],
    [0.76, '#ffd27a']
  ].forEach(([a, b]) => g.addColorStop(a, b))
  c.fillStyle = g
  c.fillRect(0, 0, w, h)
  c.fillStyle = '#fff0b8'
  c.beginPath()
  c.arc(w * 0.62, h * 0.6, h * 0.13, 0, 7)
  c.fill()
  let s = 5
  const r = () => (s = (s * 16807) % 2147483647) / 2147483647
  for (const [base, col, win, step] of [
    [0.62, '#8d4a66', '#ffcf7a', 13],
    [0.74, '#4a2f55', '#ffd98a', 17],
    [0.86, '#1f2036', '#ffe2a0', 23]
  ])
    for (let x = 0; x < w; x += step) {
      const t = h * (base - r() * 0.2)
      c.fillStyle = col
      c.fillRect(x, t, step - 1, h)
      c.fillStyle = win
      for (let y = t + 5; y < h - 6; y += 6) for (let i = 3; i < step - 4; i += 4) if (r() < 0.3) c.fillRect(x + i, y, 2, 3)
    }
}
export { WINDOW }
