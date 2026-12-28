# One Cube / studio
Run npm ci and node build.mjs in this folder. Open demo-built.html locally in a WebGL 2 browser. The shared-built.html variant is for the reviewable integration in ../github-kit. See its SETUP.md before making live changes. Only the shared variant encodes the revision in the issue title. No automation is deployed.

The Sculta scripts in cad.mjs, body.sculta and tile.sculta define the pieces. desk.js lays out the workstation. The HTML templates handle the UI and camera controls. Keyboard arrows orbit the desk, Escape returns. Orbit and exploded view need WebGL 2. The fallback projects simplified mesh bounds in canvas. Neither route uses an image backdrop.

The ambient occlusion map ao.bin and matching UV layout uv.json are already included. To rebake after changing assembly geometry, use Python with numpy, scipy and embreex. Run node cad.mjs, node instances.mjs, python bake.py and node build.mjs in that order. The bake uses 32 samples per texel. If changing part counts keep the export order and offsets in sync. Lighting represents the assembled pose, with contact shading reduced during disassembly. The electronics are illustrative.

Tests in desktop Chrome included phone-width layouts, all six turn pairs, preview preservation after power cycling, orbit and disassembly, and simulated GitHub issue replay. The attached preview used a 24 fps virtual timeline. No real issue or PR was posted.
