# Where everything comes from

## Made for this room

| What | How |
|---|---|
| Room, furniture, bedding, curtains, blinds, rug, props, desk cube | Modelled in code, `blender/room.py` and `blender/lib.py` |
| Desk nook: small sculpture, arm lamp shade and joints, drawer pulls, desk frame, picture light housing | [Sculta](https://www.npmjs.com/package/sculta-3d) 0.5.1, `sculta/desk.mjs`. Sculta is GPL-3.0 and is only used to build the shapes. None of its code is in the page |
| Computer, keyboard, mouse, boards, shelves, desk, chair and the rest of the nook | Modelled in code, `blender/computer.py`, `blender/nook.py`, `blender/desk_extra.py` and `blender/room.py` |
| Reclaimed boards and their stencils | Procedural, `blender/textures.py` |
| Book spines, pinned notes, photos and cards, keycaps, desk top | Drawn in code, `blender/desk_prints.py`. All are original |
| Floor, oak, walnut, plaster, paint, linen, knit, rug pile, plastic, metal and paper surfaces | Procedural, `blender/textures.py` |
| Posters, record sleeves, board, calendar, rug and duvet patterns | Drawn in code, `blender/prints.py`. All are original |
| Computer case, drive, keycaps and mouse profiles; the unit's cat, sculpture and pulls (`sculta/unit.mjs`) | [Sculta](https://www.npmjs.com/package/sculta-3d) 0.5.1, `sculta.mjs`. Sculta is GPL-3.0 and is only used to build the shapes. None of its code is in the page |
| Floor, oak, walnut, plaster, paint, linen, knit, rug pile, plastic, metal and paper surfaces | Procedural, `blender/textures.py` |
| Posters, notes, photos, record covers, box labels, book spines, rug and duvet patterns | Drawn in code, `blender/prints.py`. All are original |
| Posters, notes, photos, record sleeves, book spines, board, calendar, rug and duvet patterns | Drawn in code, `blender/prints.py`. All are original |
| The poster wall: posters, small prints, record labels, name cards | Drawn in code, `blender/posters.py`, set in Inter, Caladea (both SIL Open Font Licence) and an alphabet drawn for it. All are original designs for things that do not exist; the eight cards only name works and artists |
| Computer case, drive, keycaps and mouse profiles | [Sculta](https://www.npmjs.com/package/sculta-3d) 0.5.1, `sculta.mjs`. Sculta is GPL-3.0 and is only used to build the shapes. None of its code is in the page |
| Limestone floor, board-marked concrete, limewash, oak, walnut, plaster, paint, linen, knit, rug pile, plastic, metal and paper surfaces | Procedural, `blender/textures.py` |
| Posters, notes, photos, record sleeves, book spines, board, calendar and duvet patterns | Drawn in code, `blender/prints.py`. All are original |
| Painting on the concrete wall, rug pattern | Drawn in code, stroke by stroke, `blender/shell_prints.py`. Both are original |
| Curtain | Cloth simulated once in Blender, `blender/curtain_sim.py` |
| Door lever, window handles | Sculta, `sculta-shell.mjs` |
| Sky | Procedural, `blender/sky.py` |
| City | Generated, `blender/city.py`. The five nearest fronts are assembled from the Poly Haven kit below |
| The browser on the computer, its icons and its game | Drawn in the page, `src/web.js`. The game and its art are original |
| Cat badge, brand plate, desk clock, framed picture | Drawn in the page, `src/art.js` |

## Third party

| Asset | Source | Licence |
|---|---|---|
| Shelf plant (`potted_plant_01`) | [Poly Haven](https://polyhaven.com/a/potted_plant_01) | CC0 |
| Encyclopedias (`book_encyclopedia_set_01`) | [Poly Haven](https://polyhaven.com/a/book_encyclopedia_set_01) | CC0 |
| Apartment facade kit (`modular_urban_apartments_facade`) | [Poly Haven](https://polyhaven.com/a/modular_urban_apartments_facade) | CC0 |
| IBM Plex Sans | IBM Corp. | SIL OFL 1.1, `assets/Plex-LICENSE.txt` |
| Big Shoulders Bold, cut down to Latin letters (8 kB), for titles | [The Big Shoulders Project Authors](https://github.com/xotypeco/big_shoulders) | SIL OFL 1.1, `assets/BigShoulders-OFL.txt` |
| three.js 0.188.0 | [threejs.org](https://threejs.org) | MIT |

The three Poly Haven models were already in `../source/`. They are reduced and their pictures resized to 512 px here.
The five pictures in `../references/` guided the mood only. Nothing is copied from them.

## Project logos and screens

Logos come from each project's own repository or live site. Screens were taken on 28 December 2026 from public pages with nobody signed in, or are the product pictures those projects already publish. MediaPipe Playground and Clockit have no logo, so they show a dashed letter marked as a temporary placeholder. ProtoPen is private and shows no screen or link. Prodit and Clockit are on hold and in no build.

`projects/site-1.webp` to `site-5.webp` are pictures of the owner's own public page, prathick.pro, taken on 28 December 2026. The mail address on the last one is blanked out.

`assets/avatar.jpg` is a copy of the current GitHub profile photo. It only appears if GitHub's own copy can't load.
