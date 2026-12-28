// The sounds, played into a small stand-in for the browser's audio and measured: silent until something is used, gentle after that, and mute means silent.
import test from 'node:test'
import assert from 'node:assert/strict'
import { Sound, SOUNDS } from '../src/sound.js'
const RATE = 24000, SPAN = 3
// Just enough of Web Audio to add up what a graph would give: gains with their ramps, sine and other waves, looped noise and second-order filters
class P { constructor(v = 0) { this.v = v; this.e = [] } get value() { return this.v } set value(v) { this.v = v; this.e = [] } add(k, v, t, c) { this.e.push({ k, v, t, c }); return this } setValueAtTime(v, t) { return this.add('set', v, t) } linearRampToValueAtTime(v, t) { return this.add('lin', v, t) } exponentialRampToValueAtTime(v, t) { return this.add('exp', v, t) } setTargetAtTime(v, t, c) { return this.add('aim', v, t, c) } cancelScheduledValues() { return this }
  at(t) { let v = this.v, t0 = 0; for (const e of this.e) { if (e.k === 'set') { if (t < e.t) return v; v = e.v; t0 = e.t } else if (e.k === 'aim') { if (t < e.t) return v; v = e.v + (v - e.v) * Math.exp(-(t - e.t) / e.c); t0 = t } else { if (t < e.t) { const k = Math.max(0, (t - t0) / (e.t - t0)); return e.k === 'lin' ? v + (e.v - v) * k : v * (e.v / v) ** k } v = e.v; t0 = e.t } } return v } }
class Node { constructor(c, o = {}) { this.c = c; this.in = []; Object.assign(this, o) } connect(n) { n.in.push(this); return n } disconnect() { } start(t = 0) { this.t0 = t } stop(t) { this.t1 = t }
  render() { if (this.done) return this.done; const n = RATE * SPAN, o = new Float32Array(n); if (!this.osc && !this.buffer) for (const i of this.in) { const x = i.render(); for (let k = 0; k < n; k++) o[k] += x[k] }
    if (this.osc) { let a = 0; for (let k = 0; k < n; k++) { const t = k / RATE; if (t < this.t0 || t > (this.t1 ?? 99)) continue; a += this.frequency.at(t) / RATE; const p = a % 1; o[k] = this.type === 'square' ? p < .5 ? 1 : -1 : this.type === 'sawtooth' ? 2 * p - 1 : this.type === 'triangle' ? 1 - 4 * Math.abs(p - .5) : Math.sin(p * 6.28318) } }
    else if (this.buffer) { const d = this.buffer.getChannelData(0); for (let k = Math.ceil((this.t0 || 0) * RATE); k < n && k / RATE < (this.t1 ?? 99); k++) o[k] = d[k % d.length] }
    else if (this.gain) for (let k = 0; k < n; k++) o[k] *= this.gain.at(k / RATE)
    else if (this.Q) { const w = 6.28318 * Math.min(this.frequency.at(0), RATE * .45) / RATE, a = Math.sin(w) / 2 / this.Q.at(0), c = Math.cos(w), b = this.type === 'bandpass' ? [a, 0, -a] : this.type === 'highpass' ? [(1 + c) / 2, -1 - c, (1 + c) / 2] : [(1 - c) / 2, 1 - c, (1 - c) / 2]; let x1 = 0, x2 = 0, y1 = 0, y2 = 0; for (let k = 0; k < n; k++) { const x = o[k], y = (b[0] * x + b[1] * x1 + b[2] * x2 + 2 * c * y1 - (1 - a) * y2) / (1 + a); x2 = x1; x1 = x; y2 = y1; y1 = y; o[k] = y } }
    return this.done = o } }
let made = 0
class Audio { constructor() { made++; this.state = 'running'; this.sampleRate = RATE; this.currentTime = 0; this.destination = new Node(this) } resume() { return Promise.resolve() } suspend() { return Promise.resolve() } createGain() { return new Node(this, { gain: new P(1) }) } createDynamicsCompressor() { return new Node(this) } createBiquadFilter() { return new Node(this, { frequency: new P(350), Q: new P(1), type: 'lowpass' }) } createOscillator() { return new Node(this, { osc: true, frequency: new P(440), type: 'sine' }) } createBufferSource() { return new Node(this) } createBuffer(_, n) { const d = new Float32Array(n); return { getChannelData: () => d } } }
const fresh = () => { globalThis.AudioContext = Audio; made = 0; return new Sound() }, db = x => 20 * Math.log10(x || 1e-9), hear = s => { const o = s.c.destination.render(); let peak = 0, loud = 0; const w = RATE * .05; for (let i = 0; i + w < o.length; i += w) { let e = 0; for (let k = i; k < i + w; k++) { peak = Math.max(peak, Math.abs(o[k])); e += o[k] * o[k] } loud = Math.max(loud, Math.sqrt(e / w)) } return { peak: db(peak), loud: db(loud) } }
globalThis.setTimeout = (f => (g, ms) => { const t = f(g, ms); t.unref?.(); return t })(setTimeout)

test('nothing is made or played until something is used', () => { const s = fresh(); s.update(2, 0); s.bed('city', 1); s.ears(true); s.mute(true); s.mute(false); assert.equal(made, 0) })
test('every sound is gentle: no peak near full scale, and none much louder than the rest', () => {
  const l = SOUNDS.map(n => { const s = fresh(); s.fx(n, { gain: 1.2 }); return { n, ...hear(s) } }); for (const x of l) { assert.ok(x.peak < -9, `${x.n} peaks at ${x.peak.toFixed(1)} dB`); assert.ok(x.loud < -17, `${x.n} is ${x.loud.toFixed(1)} dB loud`); assert.ok(x.loud > -52, `${x.n} cannot be heard: ${x.loud.toFixed(1)} dB`) } if (process.env.LEVELS) console.log(l.map(x => `${x.n} ${x.peak.toFixed(0)}/${x.loud.toFixed(0)}`).join('  '))
})
test('both records stay in the background, and the alarm and the street stay below them', () => {
  const l = {}; for (const side of [0, 1]) { const s = fresh(); s.side = side; s.play(); for (let t = 0; t < 2.6; t += .2) { s.c.currentTime = t; s.update(1.2, 0) } l['record ' + side] = hear(s) }
  for (const k of ['ring', 'city', 'fan', 'roll']) { const s = fresh(); s.fx('click', { gain: 1e-6 }); for (let t = 0; t < 2.6; t += .05) { s.c.currentTime = t; s.bed(k, 1) } l[k] = hear(s) }
  if (process.env.LEVELS) console.log(l); for (const k in l) { assert.ok(l[k].peak < -9 && l[k].loud < -17, k + ' ' + JSON.stringify(l[k])) }
})
test('mute is silence, and coming back needs no reload', () => { const s = fresh(); s.fx('click'); s.mute(true); const n = s.out.gain; assert.ok(n.at(1) < .001); s.fx('thud'); assert.equal(s.on, false); s.mute(false); assert.ok(n.at(3) > .3) })
