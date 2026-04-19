# Roadmap

## Phase Summary

| Phase | Focus | Primary output | Depends on |
| --- | --- | --- | --- |
| `P0` | Docs foundation | complete docs set and stable cross-links | none |
| `P1` | SpectralAsset bridge MVP | geometry and spectrum conversion contract | `P0` |
| `P2` | PBRT spectral render MVP | stock `SpectralFilm` render path and EXR contract | `P1` |
| `P3` | Hybrid film design | `spectralgbuffer` spec and file touch points | `P2` |
| `P4` | Validation and parity | anchor scene validation plan and parity method | `P2`, `P3` |
| `P5` | Dataset hardening | Zarr layout, metadata rules, and storage-path consolidation | `P2`, `P4` |

## Phase Goals

### `P0` Docs Foundation

Goal:

- create the repository-wide docs set
- capture the three source inputs without duplication
- fix the implementation defaults and phase ordering

Entry criteria:

- archival report exists locally

Exit criteria:

- all planned markdown files exist
- root README and docs index link every document
- defaults and source boundaries are explicit

### `P1` SpectralAsset Bridge MVP

Goal:

- define the conversion layer from SpectralAsset into PBRT-ready assets

Entry criteria:

- `P0` docs are accepted

Exit criteria:

- geometry conversion rules are documented
- spectrum conversion rules are documented
- real example paths are listed for the anchor scenes

### `P2` PBRT Spectral Render MVP

Goal:

- stand up the first render path using stock `SpectralFilm`

Entry criteria:

- bridge contract is stable

Exit criteria:

- scene preset is fixed
- output contract is fixed
- MVP keeps `NSpectrumSamples=4` and visible-only scope

### `P3` Hybrid Film Design

Goal:

- specify `spectralgbuffer` as the production-target film

Entry criteria:

- stock `SpectralFilm` MVP is fully documented

Exit criteria:

- channel family is fixed
- file touch points are fixed
- integrator policy stays minimal and explicit

### `P4` Validation and Parity

Goal:

- define what counts as a correct implementation

Entry criteria:

- output contract exists
- hybrid-film design exists

Exit criteria:

- anchor scenes are fixed
- smoke-test order is fixed
- CPU versus wavefront parity method is fixed

### `P5` Dataset Hardening

Goal:

- define the output path beyond EXR without inflating MVP scope

Entry criteria:

- EXR output contract is stable
- validation plan is stable

Exit criteria:

- Zarr target layout is fixed
- metadata sidecar contract is fixed
- deferred GPU and NIR boundaries remain explicit

## Dependency Notes

- `P0` is the foundation for every later phase.
- `P1` must complete before any scene or render implementation can be trusted.
- `P2` locks the first executable render behavior.
- `P3` depends on `P2` because the hybrid film extends the MVP, not replaces it blindly.
- `P4` depends on both `P2` and `P3` so parity is checked against a stable target.
- `P5` hardens storage and metadata only after render behavior is stable.
