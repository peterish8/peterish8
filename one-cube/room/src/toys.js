// The things in the room you can use: what each is, where it is, what it does and how it moves.
// Drawing only; the page decides about keys, sound and where the camera goes.
import * as THREE from 'three'
import { Claim, GW, GH, HELD, TRAIL } from './claim.js'
import { digits, texture, FONT } from './art.js'
import { WINDOW } from './layout.js'
import { makePlay } from './play.js'

const box = (x0, y0, z0, x1, y1, z1) => ({ min: [x0, y0, z0], max: [x1, y1, z1] }), grow = (b, k) => ({ min: b.min.toArray().map(x => x - k), max: b.max.toArray().map(x => x + k) })
const ease = t => t * t * (3 - 2 * t), near = (a, b, k) => Math.abs(b - a) < 1e-4 ? b : a + (b - a) * k
// Stand square in front of something: c its middle, n the way it faces, w and h what has to fit
const square = (c, n, w, h, keep = 9) => ({ c, n, w, h, keep })
export const PLACES = {
  cubePoster: square([2.485, 1.62, .28], [-1, 0, 0], .54, .72), cityPoster: square([2.485, 1.62, -.55], [-1, 0, 0], .54, .72), calendar: square([2.485, 1.60, .93], [-1, 0, 0], .24, .31),
  board: square([.835, 1.62, 2.085], [0, 0, -1], .48, .48), sleeves: square([1.78, 2.02, 2.085], [0, 0, -1], 1.06, .36), puzzles: square([1.78, 1.565, 1.99], [0, .12, -.993], 1.0, .20), moves: square([-2.485, 1.66, 1.60], [1, 0, 0], .46, .60), leaf: square([-2.485, 1.74, 1.13], [1, 0, 0], .31, .40),
  notes: square([-1.92, .76, -1.52], [.05, .94, .34], .34, .26), arcade: square([.10, 1.19, 1.5625], [0, .30, -.954], .50, .56, .74),
  drawer: { eye: [.86, .98, -.98], yaw: -.05, pitch: -.80, fov: 50 }, cards: { eye: [-1.62, 1.04, 1.06], yaw: 2.27, pitch: -.92, fov: 42 }, timer: square([2.045, 1.552, 1.985], [0, .36, -.93], .34, .16),
  chair: { eye: [-.98, 1.18, -.74], yaw: .33, pitch: -.13, fov: 62, free: 1 }, pouf: { eye: [-1.35, .99, .75], yaw: 1.15, pitch: .10, fov: 68, free: 1 }, bed: { eye: [1.72, .84, -1.28], yaw: 2.62, pitch: .34, fov: 72, free: 1 }
}

// Every separate object that answers in its own way, for the page, the tests and anyone who wants to check.
// back: how it changes back. again: use it once more. time: by itself after a moment. leave: step back or close. tidy: "Tidy the room" (or a reload)
// needs: the moving pieces it is made of. Looking closer at a picture is not counted
export const COUNTED = [
  ['lamp:desk', 'Desk lamp', 'turns on and off', 'again'], ['lamp:bed', 'Bedside lamp', 'turns on and off', 'again'], ['lamp:floor', 'Reading lamp', 'turns on and off', 'again'], ['lamp:ceiling', 'Paper lantern', 'turns on and off', 'again'], ['lamp:fairy', 'Fairy lights', 'turn on and off', 'again'], ['lamp:strip', 'Shelf light', 'turns on and off', 'again'],
  ['switch', 'Light switch', 'flips every lamp at once', 'again'], ['blinds', 'Blinds', 'lower and rise', 'again'], ['screen', 'Computer', 'opens the cube on its screen', 'leave'],
  ['record', 'Record player', 'the arm swings over and music plays', 'again'], ['arcade', 'Arcade cabinet', 'plays a full game, Claim', 'leave'], ['cards', 'Deck of cards', 'turns over a random card', 'tidy'], ['timer', 'Solve timer', 'starts and stops', 'tidy'], ['drawer', 'Bedside drawer', 'slides open', 'again'], ['camera', 'Instant camera', 'takes a photo of the view', 'leave'],
  ['clock', 'Desk clock', 'switches between 24 and 12 hours', 'again'], ['plant', 'Snake plant', 'its leaves shake and rustle', 'time'], ['door', 'Door', 'the handle turns, and it is locked', 'time'], ['sit:chair', 'Desk chair', 'you sit down', 'leave'], ['sit:pouf', 'Pouf', 'you sit by the window', 'leave'], ['sit:bed', 'Bed', 'you lie down', 'leave'],
  ['sash', 'Window', 'opens, lets in the street and stirs the curtains', 'again', ['mvSash']], ['valve', 'Radiator valve', 'turns, and the metal ticks as it warms', 'again', ['mvValve']], ['wand', 'Blinds wand', 'twists the blinds half shut', 'again', ['mvWand']], ['deskDrawer', 'Desk drawer', 'slides open', 'again', ['mvDeskDrawer']], ['fan', 'Desk fan', 'spins, turns its head and stirs the leaves', 'again', ['mvFanBlade']],
  ['cradle', "Newton's cradle", 'balls swing and click', 'again', ['mvBall0', 'mvBall1', 'mvBall2', 'mvBall3', 'mvBall4']], ['mug', 'Mug', 'a sip', 'time', ['mvMug']], ['book', 'Loose book', 'slides out of the row', 'again', ['mvBookOut']], ['phones', 'Headphones', 'quieten the room and bring the music close', 'again', ['mvPhones']], ['disk', 'Floppy disk', 'goes in and the drive reads it, then pops out', 'again', ['mvDisk']], ['pen', 'Pen', 'spins', 'time', ['mvPen']],
  ['alarm', 'Alarm clock', 'keeps real time, rings and hops', 'again', ['mvAlarm']], ['glasses', 'Reading glasses', 'soften the edges of the view', 'again', ['mvGlasses']], ['cap', 'Cap', 'you wear it and see its brim', 'again', ['mvCap']], ['teddy', 'Teddy bear', 'squeaks', 'time', ['mvTeddy']], ['hat', 'Top hat', 'a rabbit looks out', 'time', ['mvBunny']], ['magic', 'Magic wand', 'waves the lamps out in a shower of sparks', 'again', ['mvWandM']],
  ['bin', 'Storage bin', 'slides out', 'again', ['mvBin']], ['lp', 'Other record', 'changes the music', 'again', ['mvLp']], ['lens', 'Camera lens ring', 'turns, and photos come out closer', 'again', ['mvLens']], ['basket', 'Wool basket', 'its lid lifts and leans back', 'again', ['mvBasketLid']], ['lava', 'Lava lamp', 'the wax rises and glows', 'again', ['lava']],
  ['loose', 'Loose speedcube', 'pick up, carry, throw; it scrambles', 'tidy', ['mvLoose']], ['ball', 'Football', 'kick it by walking or pressing; it rolls and bounces', 'tidy', ['mvBallKick']], ['pillow', 'Pillow', 'pick up, carry, throw; it squashes', 'tidy', ['mvPillow']], ['plane', 'Paper plane', 'pick up and throw; it glides and lands', 'tidy', ['mvPlane']], ['skate', 'Skateboard', 'set down, then push; it rolls across the floor', 'tidy', ['mvSkate']]
].map(([name, title, does, back, needs = []]) => ({ name, title, does, back, needs }))

export function makeToys({ canvas, room, live, liveMat, art, meta, S, T }) {
  const { shared, moves } = room, P = Object.fromEntries(Object.entries(meta.pivots).map(([k, v]) => [k, new THREE.Vector3(...v)])), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1)
  // Turn a piece about a fixed point, and slide it
  const pose = (tag, at, axis, a, dx = 0, dy = 0, dz = 0) => { const u = moves[tag]; if (!u) return; q.setFromAxisAngle(axis, a); u.value.makeRotationFromQuaternion(q).setPosition(at.x + dx, at.y + dy, at.z + dz).multiply(m4.makeTranslation(-at.x, -at.y, -at.z)) }
  const U = v => ({ value: v }), s = { drawer: 0, wantDrawer: 0, spin: 0, speed: 0, arm: 0, play: false, played: 0, knob: 0, sw: 1, rec: false, h12: false, timer: { on: false, from: 0, last: 0 }, leaf: 0, card: null, flip: 1, stick: [0, 0], photo: false, blink: 0, seat: '' }

  // ---- The arcade cabinet
  const game = new Claim(11), AW = 288, AH = 216, cv = canvas(AW, AH), c = cv.getContext('2d'), tex = texture(cv); tex.generateMipmaps = true
  const eve = canvas(GW * 4, GH * 4); evening(eve.getContext('2d'), GW * 4, GH * 4)
  let playing = false, since = 9
  function paint() {
    const g = game.g; c.fillStyle = '#05080d'; c.fillRect(0, 0, AW, AH); c.drawImage(eve, 16, 20)
    c.fillStyle = '#0b1420'; for (let y = 0; y < GH; y++) { let x = 0; while (x < GW) { if (g[y * GW + x] === HELD) { x++; continue } const a = x; while (x < GW && g[y * GW + x] !== HELD) x++; c.fillRect(16 + a * 4, 20 + y * 4, (x - a) * 4, 4) } }
    c.fillStyle = '#1b3142'; for (let y = 4; y < GH; y += 6) for (let x = 4; x < GW; x += 6) if (g[y * GW + x] === 0) c.fillRect(17 + x * 4, 21 + y * 4, 2, 2)
    c.fillStyle = '#ffcf6b'; for (const i of game.trail) c.fillRect(16 + i % GW * 4, 20 + (i / GW | 0) * 4, 4, 4)
    c.fillStyle = '#fff3d6'; c.fillRect(16, 20, GW * 4, 1); c.fillRect(16, 19 + GH * 4, GW * 4, 1); c.fillRect(16, 20, 1, GH * 4); c.fillRect(15 + GW * 4, 20, 1, GH * 4)
    for (const f of game.foes) { const x = 18 + f.x * 4, y = 22 + f.y * 4, a = Math.atan2(f.vy, f.vx) + since * 3; c.fillStyle = '#48d6cf'; c.beginPath(); for (let i = 0; i < 8; i++) { const r = i % 2 ? 3.4 : 9, b = a + i * Math.PI / 4; c.lineTo(x + Math.cos(b) * r, y + Math.sin(b) * r) } c.fill(); c.fillStyle = '#eafffb'; c.fillRect(x - 1.5, y - 1.5, 3, 3) }
    const px = 18 + game.x * 4, py = 22 + game.y * 4; c.fillStyle = game.flash > 0 && since * 14 % 2 < 1 ? '#ff6a4a' : '#ffffff'; c.beginPath(); c.moveTo(px, py - 6.5); c.lineTo(px + 6.5, py); c.lineTo(px, py + 6.5); c.lineTo(px - 6.5, py); c.fill()
    c.textBaseline = 'middle'; c.font = `600 12px ${FONT}`; c.fillStyle = '#ffd98a'; c.textAlign = 'left'; c.fillText(String(game.score).padStart(5, '0'), 16, 10); c.textAlign = 'center'; c.fillText(Math.floor(game.claimed * 100) + '%', AW / 2, 10); c.textAlign = 'right'; if (!playing) c.fillText('BEST ' + game.best, AW - 16, 10); else for (let i = 0; i < game.lives; i++) { const x = AW - 21 - i * 13; c.beginPath(); c.moveTo(x, 5); c.lineTo(x + 5, 10); c.lineTo(x, 15); c.lineTo(x - 5, 10); c.fill() }
    const say = !playing ? (since * .8 % 2 < 1.3 ? 'STEP UP TO PLAY' : '') : game.over ? 'GAME OVER' : game.won > 0 ? 'EVENING CLEARED' : ''
    if (say) { c.textAlign = 'center'; c.font = `600 20px ${FONT}`; const w = c.measureText(say).width + 26; c.fillStyle = '#05080dcc'; c.fillRect(AW / 2 - w / 2, 98, w, 34); c.fillStyle = '#fff3d6'; c.fillText(say, AW / 2, 116); if (game.over && playing) { c.font = `500 11px ${FONT}`; c.fillText('push any way to start again', AW / 2, 146) } }
    tex.needsUpdate = true
    const k = game.claimed; shared.uArc.value.set(.30 + .62 * k, .46 + .10 * k, .56 - .22 * k).multiplyScalar(.95 * S.arcade)
  }
  paint()
  const aOn = U(1)
  liveMat('arcade', `uniform sampler2D t; uniform float uOn, uEye; void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); vec2 w = fwidth(v); vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb; float fine = clamp(1.5 - max(w.x, w.y) * 330., 0., 1.);
    c *= mix(1., .78 + .32 * sin(v.y * 216. * 6.2832), fine * .6); vec2 e = min(v, 1. - v) * vec2(4., 3.); c *= smoothstep(-.02, .12, min(e.x, e.y)); float f = fres(N, V);
    o = vec4(c * 1.55 * uOn / uEye * (1. - f) + vec3(.012, .014, .016) * here() + env(reflect(-V, N), .12) * f * .6, 1.); }`, { t: U(tex), uOn: aOn, uEye: T.uEye })
  liveMat('marquee', 'uniform sampler2D t; uniform float uOn, uEye; void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); vec3 c = texture(t, vec2(v.x, 1. - v.y)).rgb; o = vec4(c * (here() * .5 + (1.25 + .25 * sin(vP.x * 5.)) * uOn / uEye) + env(reflect(-V, N), .1) * fres(N, V) * .5, 1.); }', { t: U(room.tex.prints2), uOn: aOn, uEye: T.uEye })

  // ---- Small things that glow
  const OFF = 'vec3(.5, .46, .38) * here()', lit = (tag, i, w = '7., 4.3, 2.1') => liveMat(tag, `void main(){ o = vec4(mix(${OFF}, vec3(${w}), min(${i < 3 ? 'uOnP' : 'uOnQ'}[${i % 3}] * .25, 1.)), 1.); }`)
  lit('bulbBed', 1); lit('bulbPic', 2); lit('bulbFloor', 3)
  liveMat('fairy', `uniform float uTime, uTw; void main(){ float k = .78 + .22 * uTw * sin(uTime * 1.7 + floor(vP.x * 11.) * 2.1 + floor(vP.z * 11.) * 1.3); o = vec4(mix(${OFF} * vec3(1., .8, .5), vec3(5.5, 2.9, 1.05) * k, min(uOnQ[2] * .25, 1.)), 1.); }`, { uTw: U(1) })
  const rec = U(0), deck = U(0)
  liveMat('rec', 'uniform float k; void main(){ o = vec4(vec3(.12, .012, .01) * (here() + .2) + vec3(4., .22, .12) * k, 1.); }', { k: rec })
  liveMat('ttled', 'uniform float k; void main(){ o = vec4(vec3(.05, .06, .05) + vec3(2.8, 1.5, .5) * k, 1.); }', { k: deck })

  // ---- Solve timer
  const tc = canvas(312, 120), t2 = tc.getContext('2d'), ttex = texture(tc); let shown = ''
  function lcd(ms) { const n = Math.min(5999, Math.floor(ms / 10)), str = String(n).padStart(4, '0'); if (str === shown) return; shown = str; t2.fillStyle = '#0a0d0c'; t2.fillRect(0, 0, 312, 120);[...str].forEach((d, i) => { if (i || d !== '0') digits(t2, +d, 26 + i * 66 + (i > 1 ? 14 : 0), 18, 48, 84, '#ffb562', '#1c1712', 10) }); t2.fillStyle = '#ffb562'; t2.fillRect(151, 92, 10, 10); ttex.needsUpdate = true }
  lcd(0); liveMat('timer', 'uniform sampler2D t; uniform float uEye; void main(){ vec3 N = normalize(vN), V = normalize(cameraPosition - vP); o = vec4(texture(t, vec2(v.x, 1. - v.y)).rgb * 1.3 / uEye + env(reflect(-V, N), .12) * fres(N, V) * .5, 1.); }', { t: U(ttex), uEye: T.uEye })

  // ---- A deck of cards
  const cc = canvas(252, 352), k2 = cc.getContext('2d'), ctex = texture(cc), flip = U(1), face = U(0)
  function drawCard(n) {
    const suit = '♠♥♦♣'[n >> 4 & 3], rank = ['A', 2, 3, 4, 5, 6, 7, 8, 9, 10, 'J', 'Q', 'K'][n & 15], red = suit === '♥' || suit === '♦'
    k2.fillStyle = '#f8f3e6'; k2.fillRect(0, 0, 252, 352); k2.fillStyle = red ? '#b5321f' : '#1b2328'; k2.textAlign = 'center'; k2.textBaseline = 'middle'
    for (const a of [0, 1]) { k2.save(); if (a) { k2.translate(252, 352); k2.rotate(Math.PI) } k2.font = `600 46px ${FONT}`; k2.fillText(rank, 36, 42); pip(k2, suit, 36, 84, 17); k2.restore() }
    if (typeof rank === 'number') { const xs = [84, 126, 168], rows = { 2: [[1, 0], [1, 6]], 3: [[1, 0], [1, 3], [1, 6]], 4: [[0, 0], [2, 0], [0, 6], [2, 6]] }, base = rows[4]; let l = rows[rank] || [...base]; if (rank === 5) l.push([1, 3]); if (rank > 5) l.push([0, 3], [2, 3]); if (rank === 7 || rank === 8) l.push([1, 1.5]); if (rank === 8) l.push([1, 4.5]); if (rank > 8) l = [0, 2, 4, 6].flatMap(y => [[0, y], [2, y]]).concat(rank === 9 ? [[1, 3]] : [[1, 1], [1, 5]]); for (const [x, y] of l) pip(k2, suit, xs[x], 62 + y * 38, 19, y > 3) }
    else { pip(k2, suit, 126, 176, 66); if (rank !== 'A') { k2.fillStyle = '#f8f3e6'; k2.font = `600 62px ${FONT}`; k2.fillText(rank, 126, 180) } }
    ctex.needsUpdate = true
  }
  drawCard(0)
  liveMat('card', `uniform sampler2D t, b; uniform vec4 uBack; uniform float uFlip, uFace; void main(){ float w = abs(uFlip * 2. - 1.); vec2 p = vec2((v.x - .5) / max(w, .02) + .5, v.y); if (p.x < 0. || p.x > 1.) discard; bool up = uFlip > .5 == uFace > .5;
    vec2 e = min(p, 1. - p) * vec2(63., 88.); if (length(max(vec2(4.) - e, 0.)) > 4.) discard; vec3 c = up ? texture(t, vec2(p.x, 1. - p.y)).rgb : texture(b, vec2(uBack.x + (uBack.z - uBack.x) * p.x, 1. - uBack.y - (uBack.w - uBack.y) * p.y)).rgb; o = vec4(c * here() * (.75 + .25 * w), 1.); }`,
    { t: U(ctex), b: U(room.tex.prints2), uBack: U(new THREE.Vector4(...BACK)), uFlip: flip, uFace: face })

  // Boxes and viewpoints below were measured with each piece at the spot named here. When the model moves the piece, they move along
  const SPOT = { timer: [2.05, 1.545, 1.98], card: [-1.905, .52, 1.405], arcade: [.095, 1.18, 1.56], clock: [-.695, .785, -1.765], mvPlatter: [.935, .92, 1.89], bulbBed: [.97, .82, -1.91], bulbFloor: [-2.23, 1.42, 1.78], rec: [2.105, 1.305, 1.185] }
  const off = k => { const b = live[k]?.box; if (!b) return [0, 0, 0]; const d = SPOT[k].map((x, i) => (b.min.getComponent(i) + b.max.getComponent(i)) / 2 - x); return d.some(x => Math.abs(x) > .006) ? d : [0, 0, 0] }, by = (v, d) => v.map((x, i) => x + d[i])
  const places = { ...PLACES }; for (const [k, t] of [['timer', 'timer'], ['cards', 'card'], ['arcade', 'arcade']]) { const p = PLACES[k], d = off(t); places[k] = p.c ? { ...p, c: by(p.c, d) } : { ...p, eye: by(p.eye, d) } }

  // ---- What you can use. One list feeds the crosshair, the pointer and the plain list of buttons
  const lamp = (k, name, b, ignore) => ({ name: 'lamp:' + k, label: () => (S.on[k] ? 'Turn off ' : 'Turn on ') + name, title: name[0].toUpperCase() + name.slice(1), group: 'Lights', state: () => S.on[k] && S.lamps > .5, ...b, ignore, lamp: k })
  const look = (k, title, b, ignore) => ({ name: 'look:' + k, label: 'Look closer', title, group: 'Look closer', place: k, ...b, ignore })
  const things = [
    lamp('desk', 'the desk lamp', box(-2.06, .745, -1.98, -1.68, 1.30, -1.62), ['desk', 'computer']), lamp('bed', 'the bedside lamp', box(.82, .55, -2.03, 1.10, .94, -1.77), ['bedside', 'bed', 'bedHead']), lamp('floor', 'the reading lamp', box(-2.45, .55, 1.56, -2.01, 1.62, 2.0), ['floorLamp', 'curtain', 'sideTable', 'plant']),
    lamp('ceiling', 'the paper lantern', box(.35, 2.0, .05, .75, 2.63, .45), []), lamp('fairy', 'the fairy lights', { min: [.60, 2.24, -2.1], max: [2.5, 2.46, -2.03] }, []), { ...lamp('fairy', 'the fairy lights', { min: [2.43, 2.24, -2.1], max: [2.5, 2.46, -.2] }, []), twin: true }, lamp('strip', 'the shelf light', box(-1.98, 1.55, -2.1, -.68, 1.68, -1.88), []),
    { name: 'switch', label: () => S.lamps > .5 ? 'All lights off' : 'All lights on', title: 'Light switch by the door', group: 'Lights', state: () => S.lamps > .5, ...box(-.985, 1.05, 2.04, -.865, 1.23, 2.1) },
    { name: 'record', label: () => s.play ? 'Stop the record' : 'Play the record', title: 'Record player', group: 'Play', state: () => s.play, ...box(.765, .81, 1.72, 1.20, 1.0, 2.06), ignore: ['storage', 'hifi'] },
    { name: 'arcade', label: 'Play Claim', title: 'Arcade cabinet', group: 'Play', place: 'arcade', ...box(-.2, .2, 1.40, .40, 1.68, 2.1), ignore: ['arcade', 'arcadePanel'] },
    { name: 'cards', label: () => s.card === null ? 'Turn over a card' : 'Turn over another card', title: 'Deck of cards', group: 'Play', place: 'cards', ...box(-2.10, .49, 1.20, -1.84, .60, 1.52), ignore: ['sideTable', 'plant'] },
    { name: 'timer', label: () => s.timer.on ? 'Stop the timer' : 'Start the timer', title: 'Solve timer', group: 'Play', state: () => s.timer.on, place: 'timer', ...box(1.93, 1.50, 1.93, 2.16, 1.60, 2.1) },
    { name: 'drawer', label: () => s.wantDrawer ? 'Close the drawer' : 'Open the drawer', title: 'Bedside drawer', group: 'Play', state: () => !!s.wantDrawer, ...box(.68, .33, -1.73, 1.12, .54, -1.44), ignore: ['bedside'] },
    { name: 'camera', label: 'Take a photo', title: 'Instant camera', group: 'Play', ...box(1.96, 1.08, 1.06, 2.24, 1.38, 1.40), ignore: ['tripod'] },
    { name: 'clock', label: () => s.h12 ? 'Show 24 hours' : 'Show 12 hours', title: 'Desk clock', group: 'Play', ...box(-.77, .745, -1.86, -.60, .83, -1.74), ignore: ['desk'] },
    { name: 'plant', label: 'Brush the leaves', title: 'Snake plant', group: 'Play', ...box(-2.29, 0, .82, -1.97, 1.05, 1.22), ignore: ['plant'] },
    { name: 'door', label: 'Try the door', title: 'Door', group: 'Play', ...box(-1.92, 0, 2.03, -1.06, 2.06, 2.1), ignore: ['shoes'] },
    { name: 'sit:chair', label: 'Sit down', title: 'Sit at the desk', group: 'Rest', place: 'chair', ...box(-.94, 0, -1.17, -.46, .88, -.69), ignore: ['chair', 'chairBack'] }, { name: 'sit:pouf', label: 'Sit down', title: 'Sit by the window', group: 'Rest', place: 'pouf', ...box(-1.60, 0, .50, -1.10, .34, 1.0), ignore: ['pouf'] },
    { name: 'sit:bed', label: 'Lie down', title: 'Lie on the bed', group: 'Rest', place: 'bed', ...box(1.24, .2, -2.0, 2.4, .72, -.10), ignore: ['bed', 'bedHead'] },
    look('moves', 'R U R′ U′ print', box(-2.5, 1.36, 1.37, -2.45, 1.96, 1.83), ['floorLamp', 'curtain']), look('leaf', 'Leaf print', box(-2.5, 1.54, .97, -2.45, 1.94, 1.29), ['curtain', 'floorLamp']), look('cityPoster', 'City poster', box(2.45, 1.26, -.82, 2.5, 1.98, -.28), []), look('cubePoster', 'Cube poster', box(2.45, 1.26, .01, 2.5, 1.98, .55), []),
    look('calendar', 'Calendar', box(2.45, 1.45, .80, 2.5, 1.76, 1.06), ['tripod']), look('board', 'Chalkboard', box(.59, 1.38, 2.05, 1.08, 1.86, 2.1), []), look('sleeves', 'Record sleeves', box(1.25, 1.86, 2.05, 2.31, 2.18, 2.1), []), look('puzzles', 'Shelf of puzzles', box(1.26, 1.47, 1.93, 1.92, 1.61, 2.1), []), look('notes', 'Notebook', box(-2.10, .745, -1.65, -1.74, .78, -1.39), ['desk'])
  ]

  for (const [n, t] of [['timer', 'timer'], ['cards', 'card'], ['arcade', 'arcade'], ['clock', 'clock'], ['record', 'mvPlatter'], ['lamp:bed', 'bulbBed'], ['lamp:floor', 'bulbFloor'], ['camera', 'rec']]) { const q = things.find(q => q.name === n), d = off(t); q.min = by(q.min, d); q.max = by(q.max, d) }

  // Everything here changes state. The page adds sound and words
  const act = {
    record() { s.play = !s.play; return { fx: 'click', music: s.play, say: s.play ? 'Record playing' : 'Record stopped' } },
    timer(now) { const t = s.timer; if (t.on) { t.on = false; t.last = now - t.from } else { t.on = true; t.from = now } return { fx: 'beep', say: t.on ? 'Timer running' : `Stopped at ${(t.last / 1000).toFixed(2)} seconds` } },
    cards() { const names = ['ace', 2, 3, 4, 5, 6, 7, 8, 9, 10, 'jack', 'queen', 'king'], i = Math.floor(Math.random() * 52), n = (i / 13 | 0) << 4 | i % 13; s.card = n; drawCard(n); face.value = 1; s.flip = 0; return { fx: 'card', say: `The ${names[n & 15]} of ${['spades', 'hearts', 'diamonds', 'clubs'][n >> 4]}` } },
    drawer() { s.wantDrawer = s.wantDrawer ? 0 : 1; return { fx: 'drawer', say: s.wantDrawer ? 'Drawer open. A notebook and a tin of cube grease.' : 'Drawer closed' } },
camera() { s.photo = true; s.blink = 1.6; return { fx: 'shutter', photo: true, say: 'A photo of what you see now' } },
    clock() { s.h12 = !s.h12; return { fx: 'click', say: s.h12 ? 'Clock shows 12 hours' : 'Clock shows 24 hours' } },
    plant() { s.leaf = 1; s.brush = 0; return { fx: 'leaf', say: 'The leaves rustle' } },
    door() { s.knob = 1; return { fx: 'knob', say: 'Locked. The room is this side of the door.' } },
    arcade(on) { playing = on; if (on && (game.over || !game.human)) { game.start(); game.human = true } if (!on) game.human = false; paint(); return {} }
  }
  // The pieces that move. Whatever the model lacks is simply not there
  const play = makePlay({ room, live, liveMat, meta, S, T }); things.push(...play.things)
  for (const k in play.act) act[k] = (now, c) => play.act[k](c)
  // How far the arm has to turn for its needle to stand a given way from the middle of the record
  const armTo = (() => {
    if (!moves.mvArm || !P.mvPlatter) return () => 0
    const A = P.mvArm, C = P.mvPlatter, tip = play.part('mvArm').pts.reduce((b, p) => { const l = Math.hypot(p[0] - A.x, p[2] - A.z); return l > b.l ? { l, p } : b }, { l: 0 }), l = tip.l, d = Math.hypot(C.x - A.x, C.z - A.z), turn = (x, z) => Math.atan2(-(z), x), wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), rest = wrap(turn(tip.p[0] - A.x, tip.p[2] - A.z) - turn(C.x - A.x, C.z - A.z))
    return r => Math.sign(rest) * Math.acos(Math.max(-1, Math.min(1, (d * d + l * l - r * r) / (2 * d * l)))) - rest
  })(), armOut = armTo(.142), armIn = armTo(.062)
  const still = { p: [0, 1.6, 0], f: [0, 0, -1] }
  // What each counted thing looks like right now, as a short text. Tests and the plain list read this
  const reads = { record: () => s.play, arcade: () => playing, cards: () => s.card === null ? 'back' : 'card ' + s.card, timer: () => s.timer.on ? 'running' : 'stopped at ' + Math.round(s.timer.last), drawer: () => !!s.wantDrawer, camera: () => s.photo, clock: () => s.h12, plant: () => s.leaf > 0, door: () => s.knob > 0, switch: () => S.lamps > .5, blinds: () => S.closed > .5, screen: () => S.screen > .5 }
  const read = n => String(n.startsWith('sit:') ? s.seat === n.slice(4) : n.startsWith('lamp:') ? S.on[n.slice(5)] > .5 : reads[n]?.() ?? play.read(n))
  function tidy() { s.wantDrawer = 0; s.card = null; face.value = 0; s.flip = 1; s.timer = { on: false, from: 0, last: 0 }; s.h12 = false; s.leaf = s.knob = 0; s.photo = false; s.play = false; return play.tidy() }
  function lampToggle(k) { S.on[k] = S.on[k] ? 0 : 1; return { fx: 'click', say: things.find(t => t.lamp === k).title + (S.on[k] ? ' on' : ' off') } }

  let acc = 0
  return {
    things, act, lampToggle, s, game, play, places, read, tidy, get playing() { return playing },
    // Something is still moving, so the page must keep drawing even when motion is off
    get busy() { return playing || s.timer.on || s.flip < 1 || Math.abs(s.wantDrawer - s.drawer) > .001 || s.knob > 0 || (s.play ? s.arm < 1 : s.arm > 0 || s.speed > .01) || s.leaf > .01 || s.blink > 0 || play.busy },
    update(dt, { calm, dir, now, seen, cam = still, walker, view, px }) {
      const k = r => calm ? 1 : 1 - Math.exp(-r * dt)
      s.drawer = near(s.drawer, s.wantDrawer, k(6)); pose('mvDrawer', P.mvDrawer, X, 0, 0, 0, .185 * s.drawer)
      // Arm over, then down the side of the record in about four minutes
      s.arm = calm ? +s.play : Math.max(0, Math.min(1, s.arm + (s.play ? 1 : -1) * dt / 1.3)); s.speed = near(s.speed, s.play ? 1 : 0, k(2.2)); s.played = s.play ? Math.min(1, s.played + dt / 240) : s.arm ? s.played : 0; if (!calm) s.spin = (s.spin - dt * 3.49 * s.speed) % 6.28318
      pose('mvPlatter', P.mvPlatter, Y, s.spin); pose('mvArm', P.mvArm, Y, ease(s.arm) * (armOut + (armIn - armOut) * s.played), 0, Math.sin(Math.PI * s.arm) * .008); deck.value = near(deck.value, s.play ? 1 : 0, k(9))
      s.knob = Math.max(0, s.knob - dt / .55); pose('mvKnob', P.mvKnob, Z, calm ? 0 : .75 * Math.sin(s.knob * 9.42) * s.knob)
      s.sw = near(s.sw, S.lamps > .5 ? 1 : 0, k(22)); pose('mvSwitch', P.mvSwitch, X, (.5 - s.sw) * .34)
// Brushed leaves shake quickly and settle; the fan and the open window keep them stirring
      s.leaf *= Math.exp(-1.9 * dt); if (s.leaf < .01) s.leaf = 0; else s.brush = (s.brush || 0) + dt
      const gust = s.leaf * Math.min(1, s.brush / .12) * 2.6 * Math.sin(s.brush * 17); shared.uSway.value = calm ? 0 : play.sway() + (s.leaf ? gust : 0)
      s.flip = calm ? 1 : Math.min(1, s.flip + dt / .42); flip.value = ease(s.flip)
      s.blink = Math.max(0, s.blink - dt); rec.value = s.blink > 0 ? 1 : 0
      if (s.timer.on) lcd(now - s.timer.from); else lcd(s.timer.last)
      // The game plays itself while you are across the room, unless motion is off
      since += dt; let ev = null
      if (playing) {
        if (game.over) { if (dir && since > 1) { game.start(); since = 0 } } else ev = game.update(dt, dir)
        if (ev === 'over' || ev === 'level') since = 0
      } else if (!calm && seen) game.demo(dt)
      const want = playing && dir ? { l: [0, .28], r: [0, -.28], u: [.28, 0], d: [-.28, 0] }[dir] : [0, 0]; s.stick = s.stick.map((x, i) => near(x, want[i], k(24)))
      const st = moves.mvStick; if (st) st.value.makeTranslation(P.mvStick.x, P.mvStick.y, P.mvStick.z).multiply(m4.makeRotationFromEuler(new THREE.Euler(s.stick[0], 0, -s.stick[1]))).multiply(new THREE.Matrix4().makeTranslation(-P.mvStick.x, -P.mvStick.y, -P.mvStick.z))
      acc += dt; if ((playing || !calm && seen) && acc > (playing ? 1 / 40 : 1 / 14)) { acc = 0; paint() }
      play.update(dt, { calm, cam, walker, view, px })
      return ev
    }
  }
}
const BACK = [738.75 / 1024, 1 - 419.25 / 1024, 863.25 / 1024, 1 - 244.75 / 1024] // The card back in the prints sheet

function pip(c, suit, x, y, r, down) {
  c.save(); c.translate(x, y); if (down) c.rotate(Math.PI); c.scale(r, r); c.beginPath()
  if (suit === '♦') { c.moveTo(0, -1); c.lineTo(.74, 0); c.lineTo(0, 1); c.lineTo(-.74, 0) }
  else if (suit === '♣') { for (const [a, b] of [[0, -.46], [-.46, .20], [.46, .20]]) { c.moveTo(a + .44, b); c.arc(a, b, .44, 0, 7) } c.moveTo(-.06, 0); c.lineTo(-.30, 1); c.lineTo(.30, 1); c.lineTo(.06, 0) }
  else { const f = suit === '♠' ? -1 : 1; c.moveTo(0, .95 * f); c.bezierCurveTo(-1.35 * 1, -.05 * f, -.75, -1.05 * f, 0, -.42 * f); c.bezierCurveTo(.75, -1.05 * f, 1.35, -.05 * f, 0, .95 * f); if (f < 0) { c.moveTo(-.05, .1); c.lineTo(-.32, 1); c.lineTo(.32, 1); c.lineTo(.05, .1) } }
  c.fill(); c.restore()
}
// The picture under the dark: the same evening as outside
function evening(c, w, h) {
  const g = c.createLinearGradient(0, 0, 0, h);[[0, '#3b4f8f'], [.34, '#b4648a'], [.58, '#f08a4b'], [.76, '#ffd27a']].forEach(([a, b]) => g.addColorStop(a, b)); c.fillStyle = g; c.fillRect(0, 0, w, h)
  c.fillStyle = '#fff0b8'; c.beginPath(); c.arc(w * .62, h * .60, h * .13, 0, 7); c.fill()
  let s = 5; const r = () => (s = s * 16807 % 2147483647) / 2147483647
  for (const [base, col, win, step] of [[.62, '#8d4a66', '#ffcf7a', 13], [.74, '#4a2f55', '#ffd98a', 17], [.86, '#1f2036', '#ffe2a0', 23]]) for (let x = 0; x < w; x += step) { const t = h * (base - r() * .20); c.fillStyle = col; c.fillRect(x, t, step - 1, h); c.fillStyle = win; for (let y = t + 5; y < h - 6; y += 6) for (let i = 3; i < step - 4; i += 4) if (r() < .30) c.fillRect(x + i, y, 2, 3) }
}
export { WINDOW }
