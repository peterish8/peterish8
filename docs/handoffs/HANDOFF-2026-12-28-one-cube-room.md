# One Cube room handoff · 2026-12-28

## Read first

1. Read this document and STARTER-PROMPT-one-cube-room.md.
2. Inspect the existing profile README and repository rules before editing.
3. Read one-cube/source/desk.js, room.js, demo.html, build.mjs, cad.mjs and one-cube/github-kit/SETUP.md.
4. Open one-cube/preview.html locally in Chrome, select Room and Walk.

## Context and goal

This is Prathick Dhanes R's GitHub profile repository, peterish8/peterish8. The branch codex/one-cube-room-handoff adds a standalone prototype and this handoff. The profile README on main is unchanged. The user wants a photorealistic interactive bedroom and sunset city around the retro computer, a normal six-colour interactive cube, and a project portfolio accessible by touching a picture frame. The user also wants this eventually reflected in the special profile repository. This prototype remains visually stylized. Do not claim photorealism.

The source uses Three.js 0.188, Sculta 0.5.1 and esbuild. The HTML is standalone and includes the model and texture assets. At one-cube/source run npm ci and node build.mjs. Open demo-built.html locally. shared-built.html targets the separate, undeployed GitHub integration. The prebuilt one-cube/preview.html opens directly without a server and can use #room. A GPU with WebGL 2 is needed for full 3D.

## User decisions

- “work for continuous like 15 minutes use gfx skills” and “make the room and outside city actually photorealistic like my references, use proper 3d models and textures, add all my projects with their real logos.”
- “btns and header footer ... properforsted ... shadows and feels shld blend with the scenes.” The frosted finish is an implementation direction and needs user review.
- “clock i want modern look ... easter egg of my product ... touch the phot frame ... zoomed view each product ... its screens.” Clockit is used as a digital clock. Frame click is an initial prototype. User wants individual project details and real screens.
- “whatever is private as private and allegra is public to try redirect link.” Check GitHub visibility before exposing links or screenshots. Do not publish private repository contents.
- “full room ... navigate through like minecraft ... sculta.” A first-person walk prototype exists. The requested full room and photoreal quality remain open.
- User explicitly authorised writing this handoff and pushing the work. This branch is the delivery. No permission to merge or deploy was stated.

## Work done

The prototype contains a cube with turn previews, screen power, orbit, exploded workstation, room and blinds. The bedroom adds a simple bed, bedside table and lamp. Walk enables WASD and drag to look, plus touch directional buttons. The desk has basic collision. Touch or click on the frame is intended to open the project dialog. The digital Clockit clock uses the browser's local time. The glass UI is HTML/CSS over a Three.js scene.

Four embedded Poly Haven glTF assets add a lamp, plant, book set and modular apartment pieces. The sunset HDRI is embedded. See asset provenance below. Original Sculta workstation geometry and AO are retained. Additional procedural room surfaces and a photographed wood texture are included.

The project dialog currently includes Prodit and ProtoPen as private, Clockit as private, Rosit as public, and Allegra as public with a link to https://allegravibe.vercel.app. Rosit and Allegra showcase images come from the local READMEs. These five entries are only a subset of the user's projects. Prodit and Rosit use locally sourced artwork, ProtoPen uses a drawn approximation and Clockit uses a symbol. All real logos and individual details remain to be completed. The frame art itself still shows four older tiles and needs updating.

## Assets and provenance

- Poly Haven assets, CC0: https://polyhaven.com/a/desk_lamp_arm_01, https://polyhaven.com/a/potted_plant_01, https://polyhaven.com/a/book_encyclopedia_set_01, https://polyhaven.com/a/modular_urban_apartments_facade, https://polyhaven.com/a/belfast_sunset, https://polyhaven.com/a/wood_table.
- Models are embedded as glTF JSON with data URIs under one-cube/source. sunset.bin is HDR. project-icons.json and surface-images.json contain embedded texture data.
- Rosit and Prodit logos came from local Android resources. Allegra logo and screens came from C:/dev/allegra. Rosit screens came from C:/dev/rosit-last-light-release/docs/art/hero.svg. Screenshot content was not audited for sensitive data beyond its existing README use.
- Real workspace references on the originating machine: C:/dev/prodit, C:/dev/rosit-last-light-release, C:/dev/allegra, C:/Users/nithy/Desktop/apps/ProtoPen/protopen and C:/Users/nithy/Desktop/apps/clockit. These local paths will not exist in cloud.
- one-cube/github-kit is an earlier integration draft and has not been deployed or synchronised to the latest shared build. Do not assume it is production ready.

## Verification

Chrome loaded all four glTF assets with no reported loader error. The direct preview was opened locally. A browser check entered Walk, moved forward with W, opened and closed the Projects dialog, and returned to orbit. Desktop and phone-width layouts and preview preservation were checked on the prior iteration. The updated first-person controls, frame hit testing, gallery, performance and all mobile interaction require further testing. The preview is about 51 MB and needs performance optimisation. No real GitHub issue or PR submission has been tested.

## Known problems

- The outside facade asset is a modular kit and appears as disconnected floating facade tiles. Assemble the modules into coherent buildings or replace with properly licensed complete building models.
- The panoramic sky sampling shows an unsuitable sky/horizon in the current capture. Use a calibrated HDRI and coherent direction for sun and lighting.
- The room, bed and furniture are still stylized and use simplified geometry. The bed has no realistic fabric simulation or scanned fabric material.
- Camera starts low in Walk and parts of the desktop clip the view. Tune human eye height, movement speed, collision and interaction affordances. Collision covers only desk footprint. Bed and room wall collision are incomplete.
- Current glass and reflections are approximations. The window lighting is artist-directed shader projection, not physically traced sunlight. The floor and room AO are partly baked for an earlier arrangement. Validate UV alignment after geometry changes.
- The frame raycast only tests the frame mesh and may ignore occlusion. Verify actual pointer and touch hit tests, and keyboard access. The Projects button is the accessible fallback.
- Screen content and logos are incomplete. Rosit is a public repository according to GitHub; Prodit, ProtoPen and Clockit were private when inspected. Recheck visibility.
- GitHub profile README and live repository are not changed on main. User photo must remain unchanged.

## Next work

1. Build and run the prototype. Record desktop and mobile screenshots, WebGL errors, frame rate, file size and loading time. Compare to the attached references described below.
2. Replace disconnected modules with assembled city blocks and natural atmospheric perspective. Fix HDRI orientation and match the sun direction to the window, glass and room. Keep all room geometry interactive and three-dimensional.
3. Improve material definition and model silhouette. Use physically based measured albedo, normal and roughness maps. Apply real material detail to furniture, plaster, fabric, glass and computer. Retain warm sunset and teal fill. Assess at close view as well as room view.
4. Complete first-person navigation and collision, keyboard, touch and reduced-motion modes. Keep preview state across navigation. Make click/tap frame work at real angles with focus return.
5. Inspect local/connected source repositories to inventory all appropriate projects, real logos, privacy state and safe public screenshot assets. Avoid exposing private code. Build a per-project showcase with actual screenshots, a concise description and public destination where available. Allegra public site is above. Do not invent screens.
6. Make controls coherent with the room and preserve accessible contrast, focus and visible labels. Verify all controls on phone and desktop. User expects modern frosted surfaces and depth.
7. Assess final visuals honestly. Prepare a separate reviewable branch/PR. Do not merge or publish without authorization. Profile photo is untouched.

## References and requested feel

User supplied screenshots of a warm bedroom with a large window, a detailed desk with CRT, books and props, and sunset or cinematic lighting. They expect the room itself to be 3D, rather than a static image backdrop. Use the GFX skills at the source installation when available, especially materials, texturing, lighting, cinematography and animation. Sculta builds physical scene parts. Vite/React are permitted when needed but the current build deliberately preserves a standalone HTML file.

## Rebuild and checks

From one-cube/source run npm ci then node build.mjs. GLTF assets and HDRI are embedded. demo-built.html should work via file URL. Test Walk with W/A/S/D, drag to look, touch arrows, frame click, Projects dialog, Room, Blinds, power, cube turn preview and return. Test when reduced motion is enabled. Room AO baking additionally needs Python numpy, scipy and embreex and is not required for routine rebuild.

## Continuation

Read the starter prompt and this handoff, inspect the current branch, then reproduce the prototype and fix the largest visual and interaction problems. Report observations and limitations precisely.
