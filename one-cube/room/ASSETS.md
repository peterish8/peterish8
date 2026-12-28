# Where everything comes from

## Made for this room

| What | How |
|---|---|
| Room, walls, window, furniture, shelves, props | Modelled in code with Blender's Python: `blender/room.py`, `nook.py`, `computer.py`, `desk_extra.py`, `unit.py`, `far_extra.py`, `bed_extra.py`, `shell_extra.py`, `gallery.py`, with `lib.py` and `shapes.py` |
| Rounded and blended hard parts: computer case and mouse, lamp shade and joints, drawer pulls, desk frame, the unit's cat and small sculpture, bed parts, door lever, window handles | [Sculta](https://www.npmjs.com/package/sculta-3d) 0.5.1, `sculta/*.mjs` and `sculta-shell.mjs`; the results are kept as `sculta/*.json`. Sculta is GPL-3.0 and is only used to make the shapes. None of its code is in the page |
| Bedding, headboard, curtain, jacket, tote bag, silk | Cloth simulated once, by `blender/drape.c` and Blender's own solver: `bed_sim.py`, `curtain_sim.py`, `far_cloth.py`. The results are kept as `.npz` files |
| Stone, concrete, reclaimed boards and their stencils, walnut, oak, limewash, paint, linen, knit, rug pile, plastic, metal and paper surfaces | Procedural, `blender/textures.py` |
| Book spines, notes, photos, cards, keycaps, desk top, labels, record sleeves, cushion pattern, the SOLVED print | Drawn in code, `blender/prints.py` and `blender/desk_prints.py`. All are original |
| Painting on the concrete wall, rug pattern | Drawn in code, stroke by stroke, `blender/shell_prints.py`. Both are original |
| The poster wall: posters, small prints, record labels, name cards | Drawn in code, `blender/posters.py`. All are original designs for things that do not exist; the eight cards only name works and artists |
| Sky | Procedural, `blender/sky.py` |
| City | Generated, `blender/city.py`. The five nearest fronts are assembled from the Poly Haven kit below |
| The browser on the computer, its icons and its game; the arcade game | Drawn in the page, `src/web.js`, `src/hop.js`, `src/claim.js`, `src/toys.js`. Games and art are original |
| Cat badge, brand plate, desk clock, framed picture, project tiles | Drawn in the page, `src/art.js` and `src/logos.js` |
| Music and sounds | Made note by note in the page, `src/sound.js` |

## Third party

| Asset | Source | Licence |
|---|---|---|
| Shelf plant (`potted_plant_01`) | [Poly Haven](https://polyhaven.com/a/potted_plant_01) | CC0 |
| Encyclopedias (`book_encyclopedia_set_01`) | [Poly Haven](https://polyhaven.com/a/book_encyclopedia_set_01) | CC0 |
| Apartment facade kit (`modular_urban_apartments_facade`) | [Poly Haven](https://polyhaven.com/a/modular_urban_apartments_facade) | CC0 |
| IBM Plex Sans | IBM Corp. | SIL OFL 1.1, `assets/Plex-LICENSE.txt` |
| Big Shoulders Bold, cut down to Latin letters (8 kB), for titles | [The Big Shoulders Project Authors](https://github.com/xotypeco/big_shoulders) | SIL OFL 1.1, `assets/BigShoulders-OFL.txt` |
| Inter, Caladea, FreeSerif, Liberation Mono, DejaVu Serif | Installed fonts, used to draw words into the prints and posters | SIL OFL 1.1 (Inter, Caladea, Liberation), GPL with font exception (FreeSerif), Bitstream Vera licence (DejaVu). Only pictures of the words are here, no font files |
| three.js 0.188.0 | [threejs.org](https://threejs.org) | MIT |

The three Poly Haven models were already in `../source/`. They are reduced and their pictures resized to 512 px here.
The five pictures in `../references/` guided the mood only. Nothing is copied from them.

## Project logos and screens

Logos come from each project's own repository or live site. Screens were taken on 28 December 2026 from public pages with nobody signed in, or are the product pictures those projects already publish. MediaPipe Playground has no logo of its own, so it shows its initial on a plain tile like the others. ProtoPen is private and shows no screen or link.

`projects/site-1.webp` to `site-5.webp` are pictures of the owner's own public page, prathick.pro, taken on 28 December 2026. The mail address on the last one is blanked out.

`assets/avatar.jpg` is a copy of the GitHub profile photo of 28 December 2026. The page never loads it, or anything else, from another site.
