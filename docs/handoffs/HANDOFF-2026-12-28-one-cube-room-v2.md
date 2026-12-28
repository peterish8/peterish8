# One Cube room: where it stands

A bedroom and workspace at sunset that you can look around, walk through and use, in one web page. It replaced the first prototype, which is kept as it was in `one-cube/source/`.

| Where | What |
|---|---|
| `one-cube/room/` | Everything the room is made from. `README.md` there explains the controls, the parts and how to build; `ASSETS.md` says where everything comes from and under which licence |
| `one-cube/preview.html` | The finished page as one file. Open it straight from disk |
| `one-cube/room/vercel.json` | How the same page is built and served as a website. Root directory `one-cube/room` |
| `one-cube/github-kit/` | A draft for a cube that everybody shares through GitHub. It has never run, and the page says that a proposal is only a proposal |

## What is in the room

Walnut shelves with hidden amber light, reclaimed boards behind the desk, a cast concrete wall with the cube moves R U R′ painted on it, a low timber bed with a padded orange headboard, a stone floor, a wall of original posters, an arcade cabinet and a window over a city at sunset. The computer runs a six-colour cube and a small browser that opens one site, prathick.pro. The framed sheet by the desk and twelve small frames on the shelves open selected projects.

- The light was traced once in Blender with real bounces, for daylight, for closed blinds and for every lamp by itself. The page mixes them, so each switch changes light and shade.
- More than fifty things answer to a click, a tap, or E while walking: lamps, blinds, window, drawers, record player, arcade game, camera, clock, keyboard, phone, things to pick up and throw. A reload puts everything back. Nothing is stored.
- A project marked `"hold": true` in `projects/projects.json` is in no build.
- Without 3D the same page shows still pictures of the room, with the projects, the posters and the computer working.

## Tested

- `npm test`: the cube, walking, physics, touch, the browser on the computer, and that every place worth standing in can be reached on foot.
- With the graphics packages named in the README, the whole page runs in a simulated browser with software 3D: every counted thing is used from the list and by looking at it, then put back; views, dialogs, keys, touch, reduced motion, lost graphics and the version without 3D.
- Still frames from the page's own renderer at 1440 x 900 and 390 x 844.
- The website was built from a clean copy of the folder with only `npm ci` and `npm run web`, and came out the same, byte for byte.

## Not tested

**We have never run this page on a real graphics card, on a phone or in a full browser.** So these are unknown: frame rate, heat and battery use, how the mouse is held while walking, how the thumbs feel on glass, what the sounds are like, and how a screen reader reads the page out loud. `?stats` shows the frame time and size on a real device; `?quality=low` and `medium` are there if it is slow.

## Known limits

- The room does not trace rays while you use it. Reflections in glossy things come from panoramas taken in the middle of the room, and only the floor mirrors what stands on it.
- Things that move carry a soft shadow of a plain rounded shape, not of their exact outline. On low quality they carry none.
- The arm lamp over the bed is worked out in the page and casts no shadow.
- The cupboard doors and drawers of the wall unit are fronts. They say so when you try them.
- After a new bake, or a change to a camera or the framed sheet, run `node pack.mjs && node tools/stills.mjs` and build again, or the still pictures show the old room.
