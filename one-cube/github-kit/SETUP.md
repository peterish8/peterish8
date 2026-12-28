# One Cube integration draft

The local demo runs independently. This kit targets peterish8/peterish8 on main. It has not been deployed. Copy cube/ and .github/workflows/cube.yml to the repository root after review. Enable Issues, Actions and GitHub Pages from the main branch root. Check that repository rules permit the workflow to push to main. Review root contents for public hosting first. If the profile already hosts a site, preserve its current deployment method and serve cube/ at /cube/.

Insert this in the profile README when Pages is ready.

[![One Cube. Inspect all six faces and propose the next turn.](cube/board.svg)](https://peterish8.github.io/peterish8/cube/)

Only issues titled exactly like "One Cube / 0 / R" apply a quarter turn at that revision. The title is authoritative. The body is ignored. An ordinary push prevents a stale run overwriting another player's move. Rejected moves must be resubmitted after refreshing. A solve records the solver and begins another round. GitHub caching can delay image updates. Local demo issues and PRs are not auto-applied. No rate limiting is included. Disable the workflow to pause public play.

Before launching, test in a separate repo with matching links and a test event. Check the issue reply, commit, updated profile image and stale move rejection. The workflow requires contents and issues write permission. It never executes issue text.
