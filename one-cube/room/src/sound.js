// Everything you can hear is made here, note by note. Nothing plays until you ask for it.
export class Sound {
  constructor() { this.on = true; this.playing = false }
  wake() {
    if (!this.on) return null
    const A = globalThis.AudioContext || globalThis.webkitAudioContext; if (!A) return null
    if (!this.c) {
      try { this.c = new A() } catch { return null }
      const c = this.c; this.out = c.createGain(); this.out.gain.value = .8; const lim = c.createDynamicsCompressor(); this.out.connect(lim); lim.connect(c.destination)
      const n = this.noise = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
      const k = this.crackle = c.createBuffer(1, c.sampleRate * 4, c.sampleRate), e = k.getChannelData(0); for (let i = 0; i < 90; i++) { const p = Math.floor(Math.random() * (e.length - 200)), a = Math.random() ** 3 * .5; for (let j = 0; j < 120; j++) e[p + j] += a * Math.exp(-j / 9) * (Math.random() * 2 - 1) }
    }
    if (this.c.state === 'suspended') this.c.resume().catch(() => {})
    return this.c
  }
  mute(v) { this.on = !v; if (this.c) this.out.gain.setTargetAtTime(v ? 0 : .8, this.c.currentTime, .05); if (!v && this.playing && !this.c) this.play() }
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
  // Short sounds for things you touch
  fx(name) {
    const c = this.wake(); if (!c) return; const t = c.currentTime + .005
    if (name === 'click') { this.hiss(t, .03, { gain: .35, f: 3200 }); this.tone(190, t, .05, { gain: .16, to: 90 }) }
    if (name === 'knob') for (const d of [0, .09, .2]) { this.hiss(t + d, .04, { gain: .25, f: 1300 }); this.tone(120, t + d, .06, { gain: .14, to: 70 }) }
    if (name === 'drawer') { this.hiss(t, .42, { gain: .10, f: 620, q: .5 }); this.hiss(t + .38, .06, { gain: .22, f: 300 }) }
    if (name === 'card') this.hiss(t, .07, { gain: .22, f: 4200 })
    if (name === 'leaf') for (const d of [0, .07, .16, .24]) this.hiss(t + d, .12, { gain: .06, f: 5200 })
    if (name === 'beep') this.tone(1180, t, .09, { type: 'square', gain: .05 })
    if (name === 'soft') this.hiss(t, .25, { gain: .12, f: 260, type: 'lowpass' })
    if (name === 'out') this.tone(330, t, .06, { type: 'square', gain: .035 })
    if (name === 'claim') [392, 523, 659].forEach((f, i) => this.tone(f, t + i * .06, .1, { type: 'square', gain: .045 }))
    if (name === 'hurt') this.tone(240, t, .32, { type: 'sawtooth', gain: .06, to: 60 })
    if (name === 'over') [330, 262, 196, 131].forEach((f, i) => this.tone(f, t + i * .14, .2, { type: 'square', gain: .05 }))
    if (name === 'level') [523, 659, 784, 1047, 784, 1047].forEach((f, i) => this.tone(f, t + i * .085, .13, { type: 'square', gain: .045 }))
  }
  // The record: a slow original loop in four chords, with a brushed beat and a little surface noise
  play() {
    this.playing = true; const c = this.wake(); if (!c || this.deck) return
    const g = c.createGain(), lp = c.createBiquadFilter(), pan = c.createStereoPanner ? c.createStereoPanner() : c.createGain(); lp.type = 'lowpass'; lp.frequency.value = 3400; g.gain.value = 0
    g.gain.setTargetAtTime(.55, c.currentTime + .9, .3); g.connect(lp); lp.connect(pan); pan.connect(this.out)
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
    const t = c.currentTime; d.lp.frequency.setTargetAtTime(1300 + 4200 / (1 + dist * dist * .5), t, .15); d.pan.pan?.setTargetAtTime(Math.max(-.6, Math.min(.6, side * .6)), t, .15)
    const B = 60 / 76 / 2, m = n => 440 * 2 ** ((n - 69) / 12)
    if (d.next < t - 1) d.next = t + .1
    while (d.next < t + .35) {
      const b = d.beat++, at = d.next + (b % 2 ? B * .16 : 0), bar = Math.floor(b / 8) % 8, k = b % 8
      const ch = [[50, 57, 60, 64, 65], [55, 59, 62, 65, 69], [48, 55, 59, 62, 64], [45, 52, 55, 60, 64]][bar % 4], o = d.g
      if (k === 0) { ch.slice(1).forEach((n, i) => this.tone(m(n), at + i * .018, B * 7.4, { type: 'triangle', gain: .075, attack: .03, out: o })); this.tone(m(ch[0] - 12), at, B * 3.4, { gain: .30, attack: .01, out: o }) }
      if (k === 5) this.tone(m(ch[0] - 12 + (bar % 2 ? 7 : 0)), at, B * 2, { gain: .22, attack: .01, out: o })
      if (k === 3 || k === 6 && bar % 2) ch.slice(2).forEach(n => this.tone(m(n), at, B * 1.6, { type: 'triangle', gain: .045, out: o }))
      if (k === 0 || k === 5 && bar % 2 === 0) this.tone(118, at, .20, { gain: .42, to: 42, out: o })
      if (k === 2 || k === 6) this.hiss(at, .16, { gain: .11, f: 1900, q: .5, out: o })
      this.hiss(at, .045, { gain: k % 2 ? .03 : .05, f: 7600, type: 'highpass', out: o })
      const tune = [[, , 76, , 74, , 72, ,], [71, , , 74, , , 69, ,], [, 67, , 71, , 72, , 74], [76, , 72, , , 69, , ,], [, , 77, , 76, , 74, ,], [74, , 71, , 69, , , 67], [, 67, , 64, , 67, , 71], [69, , , , 72, , , ,]][bar][k]
      if (tune) this.tone(m(tune), at, B * 1.9, { gain: .10, attack: .008, out: o })
      d.next += B
    }
  }
}
