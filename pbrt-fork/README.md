# PBRT Fork Packaging

This repository does not track the full local `pbrt-v4` clone or its build trees.

Reasons:

- the vendored clone contains its own `.git` history
- the local build trees are large
- the rendered dataset outputs are also intentionally excluded from git

Tracked fork artifacts:

- upstream base commit: `8c19f304558fd7681e2fef2c395a689d0106fb05`
- patch file: `pbrt-fork/patches/pbrt-v4-spectral-pipeline.patch`
- bootstrap script: `tools/bootstrap_pbrt_fork.sh`

To recreate the local fork checkout:

```bash
./tools/bootstrap_pbrt_fork.sh
```

That script clones upstream `pbrt-v4`, checks out the pinned base commit, and applies the tracked patch.
