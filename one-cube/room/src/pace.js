// Keeps the room smooth on slower machines. It hears how long each frame took and says what to give up: first some
// resolution, then the finer passes, and it gives them back once things have been calm for a while.
//   const pace = makePace();  const step = pace.frame(ms)   null, or { scale, level } when something should change
//   scale   the picture's size, 1 to .5     level   0 everything, 1 a smaller floor reflection, 2 no floor reflection, contact shade or light shafts
const STEPS = [
  [1, 0],
  [0.86, 0],
  [0.74, 1],
  [0.66, 2],
  [0.56, 2],
  [0.5, 2]
]
export function makePace({ slow = 24, awful = 45, easy = 17.6, window = 40, wait = 900 } = {}) {
  let at = 0,
    list = [],
    high = 0,
    calm = 0,
    since = 0,
    tries = 0
  const say = i => {
    at = Math.max(0, Math.min(STEPS.length - 1, i))
    list = []
    high = calm = 0
    since = 0
    return { scale: STEPS[at][0], level: STEPS[at][1] }
  }
  return {
    get step() {
      return at
    },
    get ms() {
      return this.last
    },
    last: 0,
    // ms: time since the frame before. Long gaps (another tab, a dialog) are not the renderer's doing
    frame(ms) {
      if (!(ms > 0) || ms > 250) return null
      list.push(ms)
      since++
      if (list.length < window) return null
      // The middle value: one hitch while something loads is not a slow machine
      const m = (this.last = list.sort((a, b) => a - b)[window >> 1])
      list = []
      high = m > slow ? high + 1 : 0
      calm = m < easy ? calm + window : 0
      // Twice in a row, or once when it is really bad. The first window after a change still holds the hitch of changing
      if (at < STEPS.length - 1 && (m > awful || high >= 2)) {
        if (tries && since < wait * 2) tries++
        return say(at + (m > awful ? 2 : 1))
      }
      // Back up after a long calm stretch, but not again and again on a machine that cannot hold it
      if (at > 0 && calm >= wait * (1 + tries * 2) && tries < 3) {
        tries++
        return say(at - 1)
      }
      return null
    }
  }
}
