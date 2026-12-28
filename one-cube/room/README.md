# One Cube room

A bedroom and workspace you can look around and walk through in a browser. The computer on the desk runs the cube, and the framed picture opens selected work.

Open `../preview.html`. It is one file and needs no server.

| Address | Does |
|---|---|
| `preview.html` | Starts in the room |
| `#cube`, `#walk` | Starts in that view |
| `?quality=high`, `medium`, `low` | Picks the quality instead of guessing |
| `?stats` | Shows frame time, size and draw calls |
| `?still` | Shows the version without 3D, whatever the browser can do |

## Controls

| View | Mouse or keyboard | Touch |
|---|---|---|
| Room | Drag or arrow keys to look, wheel to zoom. Four places to stand, by the names at the bottom, their arrows, or Page Up and Page Down. Click a thing to use it | Drag, pinch, flick sideways for the next place, tap |
| Walk | Click, then look with the mouse. W A S D or up and down to walk, left and right to turn, Shift to hurry, Space to jump, R to start over, C for the cube, Esc to let go of the mouse | Left thumb walks, right thumb looks, Jump button, tap to use |
| Cube | Drag the screen or use the arrow keys to look around the cube, wheel to zoom | Drag, pinch |
| Browser (the computer's second program) | Tabs in the panel or the buttons on the tube. Wheel, arrow keys, Page Up/Down or drag to scroll. On a blocked page Space or up hops, down tucks, Esc leaves the game, then the browser | Drag to scroll. Tap to hop, hold for a higher hop, swipe down to tuck |

Whatever you point at shows one label with its name and what it can do. E (or 1, or a click) is the thing itself. F (or 2, or the right button while walking) is the second use, if it has one: a closer look, or the official page of a favourite. On touch, a thing with two uses shows them on the first tap and acts on the next. A web address never opens from pointing alone.

In front of a picture on the wall, left and right go to its neighbours.

If a page may not hold the mouse, as in many embedded previews, walking falls back to dragging.

## Without 3D

An old phone, a locked-down browser, or a graphics card that gives up in the middle gets the same room in still pictures: the four places to stand and the computer, each wide and upright. The page is otherwise the same. The frames, the posters and the computer can be pressed in the pictures, the projects open, the cube turns and the browser runs, both drawn flat onto the glass of the photographed tube. One line says why there is no 3D. `src/still.js` shows the pictures, `src/tube.js` draws the flat screen.

`node tools/stills.mjs` makes the pictures with the room's own renderer and works out the corners of everything that can be pressed (`assets/still/still.json`), so both have to be made again after a bake or when a camera in `src/views.js` changes. The website fetches each picture when it is looked at and never fetches the room if 3D cannot start. The single file carries the opening view and the computer only. `node build.mjs --still OUT.html` writes the whole of this version as one file, to look at the layout where 3D does not run.

## The browser on the computer

`src/web.js` holds the program and `src/pane.js` its controls in the panel. It opens one site, prathick.pro, and shows it as five pictures (`projects/site-1.webp` to `site-5.webp`, 1060 by 760, taken from the public page on 28 December 2026). Nothing is fetched or framed: the real site is an ordinary link beside it. When the site changes, take five new pictures at the same size.

`allowed()` decides what opens. The whole text must be `prathick.pro`, with an optional `http(s)://`, `www.`, path, capitals or stray spaces. It is a list of one, so everything else is blocked, including look-alikes, other schemes, ports and `user@` parts. What somebody types is only ever drawn as text.

A blocked page has a small running game. `src/hop.js` holds its rules, with no drawing in them: a seed and the keys give the same run every time. The best score is forgotten on reload.

## The poster wall

`gallery/` holds one picture for each frame, board and record label on the right wall, and `gallery.json`, which says what each is, how large, where it hangs and which page a favourite links to. The posters are original designs for films, tours and stories that do not exist (`blender/posters.py` draws them). The eight small cards name things Prats likes, in plain type.

To put up another picture:

1. Replace the file in `gallery/` under the same name, for example `gallery/river.webp`. Any size will do; it is cropped from the middle to the shape of its frame (portraits about 5:7, the square ones 1:1). WebP, PNG and JPEG all work, whatever the name ends in.
2. Change its `title` and `alt` in `gallery.json`. Screen readers and the page's labels use them. Leave `size`, `centre` and `rect` alone: the model depends on them.
3. Run `npm i --no-save sharp` once, then `npm run gallery`. It lays all pictures into `gallery/atlas.webp` and builds the page.

Nothing has to be baked again: the page draws the pictures live, in the light that reaches the wall. The faint colour a picture casts on its frame stays that of the old one until the next bake.

Only use pictures you have the right to show on a public page: your own, ones you bought a licence for that covers this, or ones whose licence allows it. A film poster or an album cover is somebody's work even if it is easy to find.
## Where things are

`src/places.js` and `src/toys.js` read every box, seat and close-up from the model: the live pieces and the collision boxes. Move a piece in Blender and its label and close-up move with it; leave it out and its entry is gone. `gallery/gallery.json` lists the pictures on the wall. The twelve small frames belong to the projects in the order of `projects/projects.json`.

A project with `"hold": true` is left out of both builds completely: the list, the frames, the script and the packed pictures. `node build.mjs --all` keeps it.

## The two builds

`node build.mjs` writes `../preview.html` and, from the same code, `../dist/` for a web host: a page of about 45 kB with the still picture, and the room, script and fonts as separate files named after their contents. `vercel.json` in it carries the caching rules and a policy that allows the page's own files, one profile picture from GitHub and nothing else. Give the final address for link previews: `node build.mjs --url https://where.it.lives`.

After a new bake, `node pack.mjs && node tools/stills.mjs` draws the opening still, the pictures for browsers without 3D and the one for shared links from the live renderer. Then build again. `node tools/acts.mjs OUTDIR` draws every thing in the middle of being used.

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
node sculta/desk.mjs
node sculta.mjs
node sculta/unit.mjs
node sculta.mjs && node sculta-shell.mjs
.venv/bin/python blender/textures.py $ROOM_TEX
.venv/bin/python blender/prints.py $ROOM_TEX
.venv/bin/python blender/shell_prints.py $ROOM_TEX
.venv/bin/python blender/desk_prints.py $ROOM_TEX
.venv/bin/python blender/sky.py $WORK
.venv/bin/python blender/city.py $WORK 48
.venv/bin/python blender/bake_all.py $WORK $PWD/baked
npm run build
```

`bake_all.py` runs the model, every light group, the reflections and the export, and says how long is left. Stop it and start it again as you like: whatever is finished for the same model and lamps is kept. `--only strip,halo` bakes only those, `--spp 12` is a quick look, `--dry` only lists the steps.

`node tools/shot.mjs OUT.png room,desk,crt` draws the live renderer without a browser. It needs the packages `gl`, `sharp` and `@napi-rs/canvas`.

## How the light works

Blender's Cycles traces the light once, with real bounces, in ten separate groups: daylight with the blind up, daylight with the blind down, each of the six lamps (desk, globes, ceiling spots, reading lamp, shelf LEDs, the glow behind the concrete), the computer screen and the arcade. The page mixes them, so lowering the blind or switching a lamp changes the bounced light and shadows as well. One sun direction is used for the room, the sky, the city and the light shafts, and the lamps' watts and colours are the same numbers in the bake and in the page (`blender/light.py`, `src/room.js`, `src/layout.js`; `npm test` compares them).

| Effect | How | Limit |
|---|---|---|
| Bounced light, soft shadows, contact shading | Path traced ahead of time. Two light maps (about 5 mm per texel in the room for daylight and 7 mm for lamps, finer on the painted wall and the floor, 1.4 mm at the computer; faces nobody can see give up their room), per vertex on dense props | Fixed. Nothing that moves casts a new shadow, apart from the blind's two poses |
| Reflections | Panoramas of the same room, filtered by roughness and corrected for the room's walls | Approximate. Nearby objects do not appear in a gloss surface where they should. There is no ray tracing in the page |
| Fine relief | Normal and roughness maps. The bake has no direction, so relief is shaded from the window, the sun or the nearest lamp | An estimate |
| Cloth and leaves lit from behind | Translucent in the bake | Curtains and leaves that sway keep their resting light |
| Varnish | A second, weaker reflection | |
| Light shafts | Marched through the window opening along the sun. Medium and high quality | Ignores furniture |
| Bloom, tone curve | A little of every bright thing is scattered over the picture, then AgX, a curve that lets bright colours fade the way film does. The look on top of it keeps amber amber and leaves shape in the dark walls. Noise finer than one step of the screen hides banding | |
| Eyes adjusting | Exposure eases up when you face away from the window or lower the blind, and the lamps are turned up a little with the blind down | A view aid, not part of the bake |
| Fill light | One soft sky-coloured light at the window lifts the room to what a camera would record | The only added light in the bake. The street outside is drawn at 70 percent so that it doesn't bleach |

## Checked, and not checked

`npm test` runs the cube, walking and touch logic, including 6,000 random steps through the real room. With `NODE_GL` set to a folder that holds `gl`, `sharp`, `@napi-rs/canvas` and `jsdom`, it also loads the finished page in a simulated browser with software 3D and works through the views, switches, dialogs, reduced motion, touch and the version without 3D.

Frames were drawn with software WebGL2 at 1440 x 900 and 390 x 844. No physical graphics card, phone or full browser has run this page yet, so frame rate, battery use, pointer lock and the frosted panels still need a look on real devices. `?stats` shows the numbers to read there.
