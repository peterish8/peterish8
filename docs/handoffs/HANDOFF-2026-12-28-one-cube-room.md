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

## Rendering brief added on 2026-12-28

The user supplied a list of rendering techniques and asked the next agent to apply the ones that suit this scene. Treat these as an implementation brief and evaluation criteria, not a claim that all techniques are present in the current build. Continue using the GFX materials, texturing, lighting, cinematography and animation skills. Read the matching skill references before implementing each system. The experience is a real-time Three.js/WebGL room. Vite and React are allowed if they solve a concrete need. The user also wants an HTML preview they can open and inspect.

Work in layers. Establish geometry and scale, then materials, direct and indirect lighting, reflections, atmosphere, camera response and final post-processing. Compare the actual render against the user's room and workstation references at a repeatable camera, exposure and viewport. Inspect from first-person, orbit, near the window and near the desk. Preserve the 3D room and its interactive objects. The exterior should be coherent buildings with real geometry, not disconnected tiles.

### Materials and surface detail

- Use layered procedural noise at macro and micro scales to break up flat colour. Each material should have its own physical character and scale. Inspect texture repetition, filtering and shimmer during camera motion.
- Add appropriate normal or bump maps for visible wood grain, plaster, fabric, worn edges and hardware. Use displacement or actual geometry where the silhouette needs to change. Validate tangent conventions, orientation and seams.
- Use material-specific roughness maps with correct colour space. Rough cloth and plaster should respond differently from coated wood, CRT glass, metal and painted plastic. Verify the result at grazing angles.
- Use a restrained clear-coat layer for appropriate lacquered or glazed surfaces. Maintain physically sensible energy and avoid making the whole room glossy.
- Use subsurface or translucency approximations only where justified, such as thin leaves or a lampshade. Label approximations accurately. A plausible real-time result is acceptable when full scattering is too expensive.
- Verify asset licences, colour spaces, normal-map conventions and attribution. Retain source URLs and licences in the repository. Ensure downloaded textures, models, HDRIs and screens are safe to redistribute.

### Light, reflections and atmosphere

- Calibrate a real-world HDRI for environment lighting and reflections. Align the HDRI horizon and sun with the visible exterior and the room's key light. Keep the surrounding room and city as 3D geometry.
- Use a directional or appropriately sized area source for sunlight through the window. Its direction, window opening, blind state, cast shadows, penumbra and interior highlights should agree. Closing blinds should visibly change transmitted sunlight and recover smoothly when reopened.
- Ground furniture, books and props with validated ambient occlusion and contact shadows. Re-bake or replace stale AO when geometry changes. Dynamic objects must not inherit obviously incorrect static shadows.
- Use planar, screen-space, probe-based or ray-traced reflections where appropriate and supported. Match the choice to material, hardware and performance budget. Explain off-screen and fallback limitations. Do not label an environment map as a real-time planar or ray-traced reflection.
- Add subtle light shafts or atmospheric depth when they help communicate the window light. Evaluate a real volumetric method against a cheaper approximation. Do not obscure the controls or make the room hazy by default.
- Add selective HDR bloom to actual emissive sources such as the CRT, practical lamp or neon. Preserve detail and legibility, and avoid making the entire scene glow.
- Use one coherent display transform. The current renderer uses ACES filmic tone mapping. Calibrate exposure and highlight roll-off after lighting, preserve cube colours and UI contrast, and compare with the unprocessed result.
- Establish target values per material and light based on measured or defensible references. The user's roughness values for dry asphalt and puddles are examples, not requirements for this bedroom.

### Animation and visual acceptance

Animate with clear physical causes and separate timescales. Blinds and their cord should respond to input and settle naturally. Plant motion should be subtle and anchored. Screens, status lights, clock and practical lights should respond to their actual states. Clouds or distant motion should not distract. Avoid fake camera shake and changes that imply real physics where none is implemented. Honour reduced-motion settings, pause unnecessary work when hidden, and keep interactive state during transitions.

The user asked for photorealism comparable to the supplied bedroom and workstation references. Evaluate whole-scene geometry, object proportions, surfaces, colour bleeding, contact, reflections, sunlight, atmosphere and camera behaviour together. Record before-and-after captures and short motion checks. Be candid when the result remains stylized or when a feature uses an approximation. Do not claim photorealism or 100 percent polish based only on technique names.

## Production-grade first-person exploration brief added on 2026-12-28

The user explicitly requested “production grade minecraft moving exploring.” This means a complete, robust first-person exploration experience in the existing room, with controls inspired by a first-person game. The user did not ask for Minecraft assets or copyrighted world reproduction.

The current prototype is an early implementation, not production-grade. WASD movement, drag-to-look, touch direction buttons, and a basic desk collision were checked once in desktop Chrome. Room collision, camera height, unobstructed frame picking, touch operation, performance and keyboard accessibility remain unverified. The rendered scene remains stylized.

Build and verify the following:

1. **Room and camera.** Make the bedroom, desk, window, floor, walls, bed, bedside table and props a connected, proportionate 3D space. Set a credible eye height and camera field of view. Give a stable initial position and orientation, prevent clipping into walls and furniture, and provide a reliable reset and exit to the cube view. Keep the same room state and cube preview when switching modes.
2. **Desktop movement.** Support WASD and an intuitive keyboard alternative, consistent frame-rate-independent speed, diagonal movement normalization, smooth acceleration and deceleration, and collision for the room boundaries and solid furniture. Mouse-look must clearly indicate whether it is active and allow an immediate escape. If pointer lock is used, request it only through a user gesture and handle denial, Escape and focus loss.
3. **Touch movement.** Provide discoverable on-screen move and look controls that work independently with multiple pointers. Do not trap scrolling or browser gestures outside the canvas. Test real touch-size targets and narrow screens. Allow the user to stop moving immediately on release, pointer cancellation, modal open, tab change or focus loss.
4. **Interactions.** Let a visitor point at and click or tap the picture frame to open the project showcase. Raycast only within an appropriate range and respect occlusion by other geometry. Give a visible interaction cue and a keyboard-accessible Projects button. Blinds, room mode, desk view and other interactive objects should acknowledge input and preserve state. Modal close must restore focus to the originating control or a sensible fallback.
5. **Safety against broken states.** Release movement keys when focus changes, a modal opens, pointer lock exits or the page becomes hidden. Prevent simultaneous camera modes or controls fighting each other. Clamp pitch, avoid motion through walls, and support reduced motion. Provide an understandable WebGL failure or fallback state.
6. **Performance and delivery.** Measure loading time, downloaded and decoded asset sizes, frame time and memory on representative desktop and phone hardware. Set and document budgets after measuring real devices. Use sensible LOD, instancing, compressed assets, asynchronous loading and quality scaling where needed. The existing 51 MB standalone HTML is a baseline, not an acceptable performance claim. Preserve a directly openable HTML preview, or explicitly document and provide an equally simple local preview if technical constraints require a server.
7. **Verification.** Exercise desktop keyboard and pointer, touch, game-state transitions, repeated open/close, collision at each wall and furniture, initial loading, low frame rate, resize, reduced motion, tab visibility and GPU failure. Test frame interaction with an object between the camera and frame. Verify motion stops on every interruption. Record browser, device, viewport and measured results, and state what was not tested.

## Project-frame detail added on 2026-12-28

The user wants the picture frame to open a clear, zoomed project showcase. Inventory the available projects from authorised repositories and local project folders, verify each project's current public/private visibility, and use genuine logos and safe-to-share screens. Each project needs a short factual description and its own readable detail view. Provide public destinations only where verified. Allegra is public and the local README lists https://allegravibe.vercel.app as its web destination. Do not expose private source code, private URLs, personal data or unreviewed screenshots. Label private projects clearly and use an honest placeholder when a real logo or screen cannot be sourced. The current five cards and four tiles in the 3D frame are incomplete and inconsistent.

## Delivery and continuation

Update this handoff when assumptions change, track exactly which rendering techniques are implemented and measured, and distinguish real-time approximations from physically simulated features. Keep the existing profile photo untouched. The user authorised the prototype branch and the handoff push. Continue work on a reviewable branch and do not merge, deploy or publish changes to the profile without appropriate authorization.

## Reference images available in this branch

The user's five visual references are included under one-cube/references. Review 01-outfit-interface.png, 02-night-workspace.png, 03-retro-portfolio.png, 04-daylight-desk.png and 05-bedroom.png during visual comparison. These are reference images supplied by the user, not scene assets or static backgrounds.
