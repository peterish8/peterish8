# One Cube room, second build

Branch `codex/one-cube-room-v2`, started from `codex/one-cube-room-handoff`. Not merged, not deployed, no pull request. `main` and the GitHub profile are unchanged.

Open `one-cube/preview.html`. Source and rebuild steps are in `one-cube/room/README.md`, asset sources in `one-cube/room/ASSETS.md`. The first prototype is kept as it was in `one-cube/source/`.

## What replaced what

| Brief | Now |
|---|---|
| Room, furniture, proportions | Remodelled from scratch in metres, `room/blender/room.py` |
| City facade | A generated district behind five fronts assembled from the CC0 facade kit, lit by the same sun as the room, with haze by distance |
| Light | Path traced with bounces in four groups, mixed live. The blind has its own baked light, so closing it changes the shadows |
| Walking | `room/src/walk.js`: box collision, sliding, jump, speed independent of frame rate. Tested on its own and against the real room |
| Framed picture | `room/projects/projects.json` feeds the picture and the dialog, so they cannot disagree |
| Cube | Same six colours, preview, keep, undo and GitHub proposal. The cube on the desk mirrors the one on the screen |

## Still true

- The shared cube is not live. `github-kit/` is a draft that has never run. The page says that a proposal is only a proposal.
- Do not merge, deploy or publish without Prats's explicit yes.
