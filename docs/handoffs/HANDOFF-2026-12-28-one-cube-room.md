# One Cube room: the brief for the first prototype (28 December 2026)

This is where the room started. The prototype it describes has been replaced: read `HANDOFF-2026-12-28-one-cube-room-v2.md` for the present room. What is kept here is the part that still explains why the room is as it is: the wish for a real, lived-in room at sunset with a normal six-colour cube on the computer, a picture frame that opens selected projects, and walking about in first person, as one page that opens straight from disk.

The first prototype stays as it was in `one-cube/source/`. It was stylised, with four Poly Haven models (CC0) and a sunset sky, and had been opened once in desktop Chrome. Notes about the machine it was made on and about projects that are not public were removed from this file.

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

The user wants the picture frame to open a clear, zoomed project showcase. Inventory the available projects from authorised repositories and local project folders, verify each project's current public/private visibility, and use genuine logos and safe-to-share screens. Each project needs a short factual description and its own readable detail view. Provide public destinations only where verified. Allegra is public and the local README lists https://allegravibe.vercel.app as its web destination. Do not expose private source code, private URLs, personal data or unreviewed screenshots. Label private projects clearly and use an honest placeholder when a real logo or screen cannot be sourced. 

## Delivery and continuation

Update this handoff when assumptions change, track exactly which rendering techniques are implemented and measured, and distinguish real-time approximations from physically simulated features. Keep the existing profile photo untouched. The user authorised the prototype branch and the handoff push. Continue work on a reviewable branch and do not merge, deploy or publish changes to the profile without appropriate authorization.

## Reference images available in this branch

The user's five visual references are included under one-cube/references. Review 01-outfit-interface.png, 02-night-workspace.png, 03-retro-portfolio.png, 04-daylight-desk.png and 05-bedroom.png during visual comparison. These are reference images supplied by the user, not scene assets or static backgrounds.
