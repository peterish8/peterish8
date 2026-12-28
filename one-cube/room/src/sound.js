// Everything you can hear is made here, note by note. Nothing plays until you ask for it.
const LEVEL = .55 // How loud everything together may be
export class Sound {
  constructor() { this.kicks = []; this.gain = .55; this.on = true; this.playing = false; this.side = 0; this.close = false; this.beds = {} }
  wake() {
    if (!this.on) return null
    const A = globalThis.AudioContext || globalThis.webkitAudioContext; if (!A) return null
    if (!this.c) {
      try { this.c = new A() } catch { return null }
      const c = this.c; this.out = c.createGain(); this.out.gain.value = LEVEL; const lim = c.createDynamicsCompressor(); this.out.connect(lim); lim.connect(c.destination)
      // Everything in the room goes through here, so headphones can hold it back. The music has its own way out
      this.air = c.createGain(); this.muffle = c.createBiquadFilter(); this.muffle.type = 'lowpass'; this.muffle.frequency.value = this.close ? 480 : 18000; this.air.gain.value = this.close ? .3 : 1; this.air.connect(this.muffle); this.muffle.connect(this.out)
      const n = this.noise = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
      const k = this.crackle = c.createBuffer(1, c.sampleRate * 4, c.sampleRate), e = k.getChannelData(0); for (let i = 0; i < 90; i++) { const p = Math.floor(Math.random() * (e.length - 200)), a = Math.random() ** 3 * .5; for (let j = 0; j < 120; j++) e[p + j] += a * Math.exp(-j / 9) * (Math.random() * 2 - 1) }
    }
    if (this.c.state === 'suspended') this.c.resume().catch(() => {})
    return this.c
  }
  mute(v) { this.on = !v; if (this.c) this.out.gain.setTargetAtTime(v ? 0 : LEVEL, this.c.currentTime, .05); if (!v && this.playing && !this.c) this.play() }
  quiet() { if (this.c?.state === 'running') this.c.suspend().catch(() => {}) }
  back() { if (this.on && this.playing && this.c?.state === 'suspended') this.c.resume().catch(() => {}) }
  tone(f, t, len, { type = 'sine', gain = .2, to, attack = .004, out = this.out } = {}) {
    const c = this.c, o = c.createOscillator(), g = c.createGain(); o.type = type; o.frequency.setValueAtTime(f, t); if (to) o.frequency.exponentialRampToValueAtTime(to, t + len)
    g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + len); o.connect(g); g.connect(out); o.start(t); o.stop(t + len + .02)
  }
  hiss(t, len, { gain = .15, f = 2000, q = .8, type = 'bandpass', out = this.out } = {}) {
    const c = this.c, s = c.createBufferSource(), b = c.createBiquadFilter(), g = c.createGain(); s.buffer = this.noise; b.type = type; b.frequency.value = f; b.Q.value = q
    g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(.0001, t + len); s.connect(b); b.connect(g); g.connect(out); s.start(t, Math.random()); s.stop(t + len + .02)
  }
  // Short sounds for things you touch. at: how loud and how far to one side
  fx(name, { gain = 1, pan = 0 } = {}) {
    const c = this.wake(); if (!c) return; const t = c.currentTime + .005, make = FX[name]; if (!make) return
    const g = c.createGain(), p = c.createStereoPanner ? c.createStereoPanner() : c.createGain(); g.gain.value = gain; if (p.pan) p.pan.value = Math.max(-.8, Math.min(.8, pan)); g.connect(p); p.connect(this.air)
    make({ t, tone: (f, d, len, o) => this.tone(f, t + d, len, { ...o, out: g }), hiss: (d, len, o) => this.hiss(t + d, len, { ...o, out: g }) }); setTimeout(() => p.disconnect(), 3500)
  }
  // Sounds that go on: the street through the window, the fan, the alarm, wheels on boards. k is 0 to 1
  bed(name, k) {
    let b = this.beds[name]; if (!b && k < .01) return
    const c = this.c; if (!c || c.state !== 'running') return // only ever after something was used
    if (!b) {
      const s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain(), [type, freq, q] = { city: ['lowpass', 420, .4], fan: ['bandpass', 260, .7], roll: ['bandpass', 190, .9], ring: ['bandpass', 5200, 6] }[name]
      s.buffer = this.noise; s.loop = true; f.type = type; f.frequency.value = freq; f.Q.value = q; g.gain.value = 0; s.connect(f); f.connect(g); g.connect(this.air); s.start(); b = this.beds[name] = { s, g, next: 0 }
      if (name === 'fan') { const o = c.createOscillator(), h = c.createGain(); o.frequency.value = 92; h.gain.value = .12; o.connect(h); h.connect(g); o.start(); b.o = o }
    }
    const t = c.currentTime; if (Math.abs((b.k ?? -1) - k) > .004) { b.k = k; b.g.gain.setTargetAtTime(k * { city: .30, fan: .20, roll: .55, ring: .02 }[name], t, .06) }
    if (k < .01 || t < b.next) return
    if (name === 'ring') { b.next = t + .055; const o = { out: this.air, gain: .07 }; this.tone(2093, t, .16, o); this.tone(3322, t, .10, { ...o, gain: .04 }); this.tone(5230, t, .05, { ...o, gain: .025 }) }
    if (name === 'city') { // Now and then a horn far off, or a bird
      if (b.next) { if (Math.random() < .45) for (const f of [392, 494]) this.tone(f, t, .28 + Math.random() * .3, { type: 'triangle', gain: .010 * k, attack: .05, out: this.air }); else for (let i = 0; i < 3 + Math.random() * 3; i++) { const f = 2600 + Math.random() * 1200; this.tone(f, t + i * .13, .08, { gain: .014 * k, to: f * (Math.random() < .5 ? 1.25 : .8), out: this.air }) } }
      b.next = t + 2.5 + Math.random() * 6
    }
  }
  // The speakers: how loud the record plays
  loud(on) { this.gain = on ? 1 : .55; if (this.deck) this.deck.g.gain.setTargetAtTime(this.gain, this.c.currentTime, .1) }
  // How far the drum of the record pushes the speakers' cones right now, 0 to 1
  thump() {
    if (!this.deck || !this.on || this.c?.state !== 'running') return 0
    const t = this.c.currentTime
    while (this.kicks.length > 1 && this.kicks[1] <= t) this.kicks.shift()
    const d = t - this.kicks[0]
    return d >= 0 && d < .6 ? Math.exp(-d * 14) : 0
  }
  // Headphones: the room goes quiet and the record comes close
  ears(on) { this.close = on; if (!this.c) return; const t = this.c.currentTime; this.muffle.frequency.setTargetAtTime(on ? 480 : 18000, t, .12); this.air.gain.setTargetAtTime(on ? .3 : 1, t, .12) }
  // Another record: lift the needle, change, and start again
  turnTo(side) { if (side === this.side) return; this.side = side; if (this.deck) { this.stop(); this.playing = true; clearTimeout(this.swap); this.swap = setTimeout(() => { if (this.playing) this.play() }, 650) } }
  // The records: two slow original loops in four chords each, with a brushed beat and a little surface noise
  play() {
    this.playing = true; const c = this.wake(); if (!c || this.deck) return
    const g = c.createGain(), lp = c.createBiquadFilter(), pan = c.createStereoPanner ? c.createStereoPanner() : c.createGain(); lp.type = 'lowpass'; lp.frequency.value = 3400; g.gain.value = 0
    g.gain.setTargetAtTime(this.gain, c.currentTime + .9, .3); this.kicks.length = 0; g.connect(lp); lp.connect(pan); pan.connect(this.out)
    const s = c.createBufferSource(), sg = c.createGain(); s.buffer = this.crackle; s.loop = true; sg.gain.value = .5; s.connect(sg); sg.connect(g); s.start(c.currentTime + .7)
    this.deck = { g, lp, pan, s, next: c.currentTime + 1.6, beat: 0 }
  }
  stop() {
    this.playing = false; const d = this.deck; this.deck = null; if (!d) return
    const t = this.c.currentTime; d.g.gain.cancelScheduledValues(t); d.g.gain.setTargetAtTime(0, t, .12); setTimeout(() => { d.s.stop(); d.g.disconnect(); d.pan.disconnect() }, 900)
  }
  // Called every frame: schedules a little ahead, and turns the music down as you walk away
  update(dist, side) {
    const d = this.deck, c = this.c; if (!d || c.state !== 'running') return
    const t = c.currentTime, near = this.close; d.lp.frequency.setTargetAtTime(near ? 9000 : 1300 + 4200 / (1 + dist * dist * .5), t, .15); d.pan.pan?.setTargetAtTime(near ? 0 : Math.max(-.6, Math.min(.6, side * .6)), t, .15)
    if (this.side) return this.second(d, t)
    const B = 60 / 76 / 2, m = n => 440 * 2 ** ((n - 69) / 12)
    if (d.next < t - 1) d.next = t + .1
    while (d.next < t + .35) {
      const b = d.beat++, at = d.next + (b % 2 ? B * .16 : 0), bar = Math.floor(b / 8) % 8, k = b % 8
      const ch = [[50, 57, 60, 64, 65], [55, 59, 62, 65, 69], [48, 55, 59, 62, 64], [45, 52, 55, 60, 64]][bar % 4], o = d.g
      if (k === 0) { ch.slice(1).forEach((n, i) => this.tone(m(n), at + i * .018, B * 7.4, { type: 'triangle', gain: .075, attack: .03, out: o })); this.tone(m(ch[0] - 12), at, B * 3.4, { gain: .30, attack: .01, out: o }) }
      if (k === 5) this.tone(m(ch[0] - 12 + (bar % 2 ? 7 : 0)), at, B * 2, { gain: .22, attack: .01, out: o })
      if (k === 3 || k === 6 && bar % 2) ch.slice(2).forEach(n => this.tone(m(n), at, B * 1.6, { type: 'triangle', gain: .045, out: o }))
      if (k === 0 || k === 5 && bar % 2 === 0) { this.tone(118, at, .20, { gain: .42, to: 42, out: o }); this.kicks.push(at) }
      if (k === 2 || k === 6) this.hiss(at, .16, { gain: .11, f: 1900, q: .5, out: o })
      this.hiss(at, .045, { gain: k % 2 ? .03 : .05, f: 7600, type: 'highpass', out: o })
      const tune = [[, , 76, , 74, , 72, ,], [71, , , 74, , , 69, ,], [, 67, , 71, , 72, , 74], [76, , 72, , , 69, , ,], [, , 77, , 76, , 74, ,], [74, , 71, , 69, , , 67], [, 67, , 64, , 67, , 71], [69, , , , 72, , , ,]][bar][k]
      if (tune) this.tone(m(tune), at, B * 1.9, { gain: .10, attack: .008, out: o })
      d.next += B
    }
  }
  // The other record: quicker and brighter, plucked notes over a walking bass
  second(d, t) {
    const B = 60 / 104 / 2, m = n => 440 * 2 ** ((n - 69) / 12); if (d.next < t - 1) d.next = t + .1
    while (d.next < t + .35) {
      const b = d.beat++, bar = Math.floor(b / 8) % 8, k = b % 8, at = d.next + (b % 2 ? B * .10 : 0), o = d.g
      const ch = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [55, 59, 62, 65]][bar % 4], walk = [0, 0, 7, 0, 12, 0, 7, 10][k]
      if (k % 2 === 0) this.tone(m(ch[0] - 12 + walk), at, B * 1.7, { gain: .22, attack: .008, out: o })
      const pick = ch[[0, 2, 1, 3, 2, 1, 3, 2][k]] + 12; this.tone(m(pick), at, .34, { type: 'triangle', gain: k % 4 === 0 ? .11 : .075, attack: .003, out: o }); this.tone(m(pick) * 2, at, .10, { gain: .02, attack: .002, out: o })
      if (k === 0) ch.slice(1).forEach(n => this.tone(m(n), at, B * 7, { gain: .035, attack: .12, out: o }))
      if (k === 0 || k === 3) { this.tone(112, at, .16, { gain: .34, to: 44, out: o }); this.kicks.push(at) }
      if (k === 4) this.hiss(at, .12, { gain: .10, f: 2300, q: .6, out: o })
      this.hiss(at, .03, { gain: k % 2 ? .035 : .02, f: 8200, type: 'highpass', out: o })
      const tune = [[81, , , 79, , 76, , ,], [, 79, , 76, , 74, , ,], [77, , , 76, , 74, , 72], [74, , 71, , , , , ,], [81, , , 84, , 83, , 79], [, 79, , , 76, , 74, ,], [77, , 76, , 74, , 72, ,], [71, , , 74, , , , ,]][bar][k]
      if (tune) this.tone(m(tune), at, B * 2.4, { type: 'sine', gain: .085, attack: .02, out: o })
      d.next += B
    }
  }
}
const NOTE = (f, n = 1) => f * 2 ** (n / 12)
// Each sound in a few strokes: tone(pitch, delay, length, how), hiss(delay, length, how)
const FX = {
  click({ tone, hiss }) { hiss(0, .03, { gain: .35, f: 3200 }); tone(190, 0, .05, { gain: .16, to: 90 }) },
  knob({ tone, hiss }) { for (const d of [0, .09, .2]) { hiss(d, .04, { gain: .25, f: 1300 }); tone(120, d, .06, { gain: .14, to: 70 }) } },
  drawer({ hiss }) { hiss(0, .42, { gain: .10, f: 620, q: .5 }); hiss(.38, .06, { gain: .22, f: 300 }) },
  card({ hiss }) { hiss(0, .07, { gain: .22, f: 4200 }) },
  leaf({ hiss }) { for (const d of [0, .07, .16, .24]) hiss(d, .12, { gain: .06, f: 5200 }) },
  beep({ tone }) { tone(1180, 0, .09, { type: 'square', gain: .05 }) },
  soft({ hiss }) { hiss(0, .25, { gain: .30, f: 260, type: 'lowpass' }) },
  out({ tone }) { tone(330, 0, .06, { type: 'square', gain: .035 }) },
  claim({ tone }) { [392, 523, 659].forEach((f, i) => tone(f, i * .06, .1, { type: 'square', gain: .045 })) },
  hurt({ tone }) { tone(240, 0, .32, { type: 'sawtooth', gain: .06, to: 60 }) },
  over({ tone }) { [330, 262, 196, 131].forEach((f, i) => tone(f, i * .14, .2, { type: 'square', gain: .05 })) },
  level({ tone }) { [523, 659, 784, 1047, 784, 1047].forEach((f, i) => tone(f, i * .085, .13, { type: 'square', gain: .045 })) },
  sash({ tone, hiss }) { hiss(0, .7, { gain: .09, f: 480, q: 1.2 }); tone(310, .05, .30, { type: 'triangle', gain: .02, to: 370, attack: .1 }); tone(74, .66, .12, { gain: .3, to: 50 }); hiss(.66, .05, { gain: .25, f: 900 }) },
  valve({ tone, hiss }) { for (let i = 0; i < 5; i++) tone(640 + i * 35, i * .11, .05, { type: 'triangle', gain: .025 }); hiss(.2, .9, { gain: .04, f: 6400, q: .4 }) },
  tick({ tone, hiss }) { tone(1850, 0, .05, { gain: .08, to: 1500 }); hiss(0, .012, { gain: .2, f: 4200 }) },
  wand({ hiss }) { for (let i = 0; i < 9; i++) hiss(i * .06, .035, { gain: .13, f: 2400 + i * 120 }) },
  lift({ hiss, tone }) { hiss(0, .05, { gain: .06, f: 2600 }); tone(880, 0, .07, { gain: .03 }) },
  sip({ hiss }) { for (let i = 0; i < 5; i++) hiss(i * .055, .07, { gain: .10 + i * .02, f: 1500 + i * 260, q: 3 }); hiss(.42, .06, { gain: .12, f: 380 }) },
  clink({ tone, hiss }) { tone(2300, 0, .12, { gain: .06 }); tone(3480, 0, .07, { gain: .04 }); hiss(0, .02, { gain: .2, f: 2600 }) },
  book({ hiss }) { hiss(0, .34, { gain: .13, f: 1500, q: .5 }); hiss(.28, .14, { gain: .06, f: 4200 }) },
  bookIn({ hiss, tone }) { hiss(0, .25, { gain: .12, f: 1300, q: .5 }); tone(105, .24, .10, { gain: .3, to: 62 }) },
  eject({ hiss, tone }) { hiss(0, .02, { gain: .4, f: 2100 }); tone(230, 0, .05, { gain: .16, to: 130 }); hiss(.05, .12, { gain: .12, f: 1700 }) },
  floppy({ hiss, tone }) { hiss(0, .03, { gain: .4, f: 1400 }); tone(150, 0, .06, { gain: .2, to: 80 }); for (const [d, n, f] of [[.35, 6, 110], [.95, 3, 147], [1.25, 9, 98]]) for (let i = 0; i < n; i++) tone(f + i % 3 * 12, d + i * .045, .035, { type: 'sawtooth', gain: .045 }); hiss(.3, 1.6, { gain: .025, f: 900, q: 2 }) },
  pen({ hiss }) { for (let i = 0; i < 13; i++) hiss(.02 + (i / 13) ** 1.9 * 2.4, .03, { gain: .11 * (1 - i / 16), f: 2700 - i * 60 }) },
  puton({ hiss }) { hiss(0, .16, { gain: .10, f: 1100, q: .5 }) }, putoff({ hiss }) { hiss(0, .12, { gain: .08, f: 900, q: .5 }); hiss(.6, .04, { gain: .15, f: 500 }) },
  squeak({ tone }) { tone(760, 0, .11, { type: 'triangle', gain: .13, to: 1320, attack: .015 }); tone(1180, .17, .14, { type: 'triangle', gain: .10, to: 700, attack: .015 }) },
  bin({ hiss, tone }) { hiss(0, .5, { gain: .13, f: 420, q: .6 }); tone(90, .48, .10, { gain: .24, to: 58 }) },
  wicker({ hiss }) { for (let i = 0; i < 6; i++) hiss(i * .05 + Math.random() * .02, .04, { gain: .13, f: 1700 + Math.random() * 1400, q: 1.4 }) },
  sleeve({ hiss }) { hiss(0, .4, { gain: .10, f: 3100, q: .5 }); hiss(.34, .06, { gain: .14, f: 800 }) },
  paper({ hiss }) { for (const d of [0, .03, .08]) hiss(d, .06, { gain: .14, f: 3600 + d * 9000 }) },
  whoosh({ hiss }) { hiss(0, .24, { gain: .13, f: 900, q: .7 }); hiss(.05, .16, { gain: .07, f: 2200, q: .7 }) },
  steel({ tone }) { tone(2750, 0, .06, { gain: .13 }); tone(4380, 0, .035, { gain: .09 }); tone(6900, 0, .02, { gain: .05 }) },
  clack({ tone, hiss }) { hiss(0, .03, { gain: .4, f: 1900 }); tone(520, 0, .035, { gain: .18, to: 300 }) },
  twist({ hiss }) { hiss(.03, .05, { gain: .16, f: 2600 }); hiss(.10, .03, { gain: .3, f: 3600 }) },
  bounce({ tone, hiss }) { tone(168, 0, .13, { gain: .38, to: 82 }); hiss(0, .03, { gain: .3, f: 700 }) },
  kick({ tone, hiss }) { tone(130, 0, .12, { gain: .40, to: 60 }); hiss(0, .04, { gain: .32, f: 1100 }) },
  roll({ tone, hiss }) { hiss(0, .04, { gain: .4, f: 1600 }); tone(140, .02, .08, { gain: .3, to: 85 }) },
  key({ hiss, tone }) { hiss(0, .012, { gain: .34, f: 2500 }); tone(310, 0, .025, { gain: .07, to: 180 }); hiss(.055, .010, { gain: .13, f: 3300 }) },
  buzz({ tone }) { for (const d of [0, .75]) { tone(168, d, .48, { type: 'square', gain: .035, attack: .02 }); tone(84, d, .48, { type: 'triangle', gain: .10, attack: .02 }) } },
  thump({ tone, hiss }) { tone(92, 0, .22, { gain: .5, to: 38 }); hiss(0, .02, { gain: .08, f: 600 }) },
  thud({ tone, hiss }) { tone(96, 0, .14, { gain: .40, to: 46 }); hiss(0, .06, { gain: .4, f: 520 }) },
  wind({ hiss }) { for (let i = 0; i < 4; i++) hiss(i * .05, .03, { gain: .2, f: 1900 }) },
  magic({ tone }) { [0, 4, 7, 11, 14, 19, 23].forEach((n, i) => tone(NOTE(784, n), i * .055, .55, { gain: .05, attack: .006 })) },
  shutter({ hiss, tone }) { hiss(0, .02, { gain: .5, f: 3400 }); hiss(.07, .03, { gain: .45, f: 2300 }); for (let i = 0; i < 12; i++) tone(205 + i * 2, .25 + i * .06, .055, { type: 'sawtooth', gain: .03 }) }
}
export const SOUNDS = Object.keys(FX)
