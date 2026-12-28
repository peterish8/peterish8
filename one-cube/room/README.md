# One Cube room

A bedroom and workspace you can look around and walk through in a browser. The computer on the desk runs the cube, and the framed picture opens selected work.

Open `../preview.html`. It is one file and needs no server.

| Address | Does |
|---|---|
| `preview.html` | Starts at the cube |
| `#room`, `#walk` | Starts in that view |
| `?quality=high`, `medium`, `low` | Picks the quality instead of guessing |
| `?stats` | Shows frame time, size and draw calls |
| `?flat` | Shows the version without 3D |

## Controls

| View | Mouse or keyboard | Touch |
|---|---|---|
| Cube | Drag the screen or use the arrow keys to look around the cube, wheel to zoom | Drag, pinch |
| Browser (the computer's second program) | Tabs in the panel or the buttons on the tube. Wheel, arrow keys, Page Up/Down or drag to scroll. On a blocked page Space or up hops, down tucks, Esc leaves the game, then the browser | Drag to scroll. Tap to hop, hold for a higher hop, swipe down to tuck |
| Room | Drag or arrow keys to look, wheel to zoom, click the picture, screen, lamps or blinds | Drag, pinch, tap |
| Walk | Click, then look with the mouse. W A S D or up and down to walk, left and right to turn, Shift to hurry, Space to jump, E to use, R to start over, C for the cube, Esc to let go of the mouse | Left thumb walks, right thumb looks, tap to use, Jump button |

If a page may not hold the mouse, as in many embedded previews, walking falls back to dragging.

## The browser on the computer

`src/web.js` holds the program and `src/pane.js` its controls in the panel. It opens one site, prathick.pro, and shows it as five pictures (`projects/site-1.webp` to `site-5.webp`, 1060 by 760, taken from the public page on 28 December 2026). Nothing is fetched or framed: the real site is an ordinary link beside it. When the site changes, take five new pictures at the same size.

`allowed()` decides what opens. The whole text must be `prathick.pro`, with an optional `http(s)://`, `www.`, path, capitals or stray spaces. It is a list of one, so everything else is blocked, including look-alikes, other schemes, ports and `user@` parts. What somebody types is only ever drawn as text.

A blocked page has a small running game. `src/hop.js` holds its rules, with no drawing in them: a seed and the keys give the same run every time. The best score is forgotten on reload.

## Rebuild

The page only:

```sh
cd one-cube/room
npm ci
npm test
npm run build
```

That uses `baked/`, which holds the finished room and its light. To make those again from nothing, with Python 3.13 and about an hour on four cores:

```sh
python3 -m venv .venv && .venv/bin/pip install bpy==5.2.6 pillow
export ROOM_TEX=$PWD/build/tex WORK=$PWD/build/work && mkdir -p $ROOM_TEX $WORK
node sculta.mjs
.venv/bin/python blender/textures.py $ROOM_TEX
.venv/bin/python blender/prints.py $ROOM_TEX
.venv/bin/python blender/desk_prints.py $ROOM_TEX
.venv/bin/python blender/sky.py $WORK
.venv/bin/python blender/city.py $WORK 48
.venv/bin/python blender/bake.py prep $WORK
.venv/bin/python blender/bake.py light $WORK guide 1
for s in a b c d; do .venv/bin/python blender/bake.py light $WORK $s 64; .venv/bin/python blender/bake.py probe $WORK $s 64; done
.venv/bin/python blender/bake.py export $WORK $PWD/baked
npm run build
```

`node tools/shot.mjs OUT.png room,desk,crt` draws the live renderer without a browser. It needs the packages `gl`, `sharp` and `@napi-rs/canvas`.

## How the light works

Blender's Cycles traces the light once, with real bounces, in four separate groups: daylight with the blind up, daylight with the blind down, the lamps, and the screen. The page mixes them, so lowering the blind or switching a lamp changes the bounced light and shadows as well. One sun direction is used for the room, the sky, the city and the light shafts (`blender/light.py`, `src/layout.js`).

| Effect | How | Limit |
|---|---|---|
| Bounced light, soft shadows, contact shading | Path traced ahead of time. Two light maps (about 8 mm per texel in the room, 1.5 mm at the computer), per vertex on dense props | Fixed. Nothing that moves casts a new shadow, apart from the blind's two poses |
| Reflections | Panoramas of the same room, filtered by roughness and corrected for the room's walls | Approximate. Nearby objects do not appear in a gloss surface where they should. There is no ray tracing in the page |
| Fine relief | Normal and roughness maps. The bake has no direction, so relief is shaded from the window, the sun or the nearest lamp | An estimate |
| Cloth and leaves lit from behind | Translucent in the bake | Curtains and leaves that sway keep their resting light |
| Varnish | A second, weaker reflection | |
| Light shafts | Marched through the window opening along the sun. Medium and high quality | Ignores furniture |
| Bloom, tone curve | Bloom from the brightest parts only, then the ACES fit used by three.js | |
| Eyes adjusting | Exposure eases up when you face away from the window or lower the blind, and the lamps are turned up a little with the blind down | A view aid, not part of the bake |
| Fill light | One soft sky-coloured light at the window lifts the room to what a camera would record | The only added light in the bake. The street outside is drawn at 70 percent so that it doesn't bleach |

## Checked, and not checked

`npm test` runs the cube, walking and touch logic, including 6,000 random steps through the real room. With `NODE_GL` set to a folder that holds `gl`, `sharp`, `@napi-rs/canvas` and `jsdom`, it also loads the finished page in a simulated browser with software 3D and works through the views, switches, dialogs, reduced motion, touch and the version without 3D.

Frames were drawn with software WebGL2 at 1440 x 900 and 390 x 844. No physical graphics card, phone or full browser has run this page yet, so frame rate, battery use, pointer lock and the frosted panels still need a look on real devices. `?stats` shows the numbers to read there.
