This prompt started the second build, which is finished. It is kept for the record only. The present state is in `HANDOFF-2026-12-28-one-cube-room-v2.md`.

Copy everything below the line.

---

You are continuing the One Cube room in peterish8/peterish8, branch codex/one-cube-room-handoff. Read docs/handoffs/HANDOFF-2026-12-28-one-cube-room.md and the repository rules first. Do not rely on earlier conversation. The user wants a photorealistic 3D bedroom and sunset city, interactive cube, first-person walk navigation, real project logos and screens with correct public/private status, and a modern frosted UI. Keep the avatar unchanged.

Build one-cube/source with npm ci and node build.mjs. Open demo-built.html and compare to the handoff. Assemble proper exterior buildings, improve rendering, finish navigation and the accessible project frame, and audit all project data and privacy. Test real interactions at desktop and mobile widths, reduced motion, and performance. Preserve the standalone HTML and existing cube behaviour. Use GFX and Sculta when available. The user authorised this branch and push. Further merge or live publication requires explicit authorization. Report completed work, specific remaining limitations, and verification.

Additional requirement from the user: treat the rendering brief and the production-grade first-person exploration brief in the handoff as acceptance criteria. Use suitable procedural textures, normal or bump detail, roughness and clear coat, HDRI lighting, coherent soft shadows and AO, appropriate reflections, selective atmospheric effects and ACES tone mapping. Validate actual visual output and report approximations honestly. Deliver complete desktop and touch movement, object collision, safe interruption, accessible frame interaction and measured performance rather than treating the existing walk prototype as finished.
