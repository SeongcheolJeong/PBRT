# Task Backlog

## Status Legend

- `planned`: scoped and ready, but not started
- `in_progress`: currently being worked
- `blocked`: waiting on an external dependency or unresolved issue
- `done`: completed and accepted into the active baseline

## Priority Legend

- `P0`: repo safety, docs foundation, or blocking setup work
- `P1`: important implementation work that should follow next
- `P2`: valuable follow-up work after the higher-priority path is stable

## Backlog by Phase

### `P0` Docs Foundation

| Task ID | Phase | Priority | Status | Title | Depends on | Definition of done |
| --- | --- | --- | --- | --- | --- | --- |
| `P0-T001` | `P0` | `P0` | `done` | Create root README and docs index | none | `README.md` and `docs/README.md` exist and link every document |
| `P0-T002` | `P0` | `P0` | `done` | Document current repo state and constraints | `P0-T001` | `docs/project-overview.md` records the empty baseline, current docs state, source inputs, and constraints |

### `P1` SpectralAsset Bridge MVP

| Task ID | Phase | Priority | Status | Title | Depends on | Definition of done |
| --- | --- | --- | --- | --- | --- | --- |
| `P1-T001` | `P1` | `P1` | `done` | Define geometry conversion contract | `P0-T002` | `docs/spectralasset-bridge.md` specifies `GLB/USD -> PLY` workflow, naming, and traceability rules |
| `P1-T002` | `P1` | `P1` | `done` | Define spectrum conversion contract | `P0-T002` | `docs/spectralasset-bridge.md` specifies `NPZ -> SPD` export rules and visible-range clipping |
| `P1-T003` | `P1` | `P1` | `done` | Implement mesh conversion toolchain | `P1-T001` | one deterministic conversion path exists for the anchor assets and writes `PLY` outputs under `assets/meshes/` |
| `P1-T004` | `P1` | `P1` | `done` | Implement spectrum conversion toolchain | `P1-T002` | one deterministic converter exists for source `NPZ` curves and writes `.spd` outputs under `assets/spectra/` |

### `P2` PBRT Spectral Render MVP

| Task ID | Phase | Priority | Status | Title | Depends on | Definition of done |
| --- | --- | --- | --- | --- | --- | --- |
| `P2-T001` | `P2` | `P1` | `done` | Document stock `SpectralFilm` MVP | `P1-T001`, `P1-T002` | `docs/pbrt-fork-spec.md` contains exact scene preset and output expectations |
| `P2-T002` | `P2` | `P1` | `done` | Define output contract | `P2-T001` | `docs/output-contract.md` specifies EXR channels, metadata, and naming |
| `P2-T003` | `P2` | `P1` | `done` | Build first anchor scene files | `P1-T003`, `P1-T004` | `scenes/anchors/` contains renderable PBRT scenes for `V1` through `V6` |
| `P2-T004` | `P2` | `P1` | `done` | Produce first stock `SpectralFilm` renders | `P2-T003` | anchor cases render to EXR plus metadata sidecars with float32 output |

### `P3` Hybrid Film Design

| Task ID | Phase | Priority | Status | Title | Depends on | Definition of done |
| --- | --- | --- | --- | --- | --- | --- |
| `P3-T001` | `P3` | `P1` | `done` | Specify `SpectralGBufferFilm` | `P2-T001` | custom film behavior, channel list, and file touch points are fully documented |
| `P3-T002` | `P3` | `P1` | `done` | Implement `spectralgbuffer` parser and film class | `P3-T001` | PBRT fork accepts `Film "spectralgbuffer"` and emits the expected channel family |
| `P3-T003` | `P3` | `P2` | `done` | Evaluate optional `NSpectrumSamples=8` build | `P3-T002` | comparison build is benchmarked and documented without replacing the default |
| `P3-T004` | `P3` | `P2` | `done` | Expand representative `NSpectrumSamples=8` coverage | `P3-T003` | representative non-`V3` anchors are rendered and compared without replacing the default build |

### `P4` Validation and Parity

| Task ID | Phase | Priority | Status | Title | Depends on | Definition of done |
| --- | --- | --- | --- | --- | --- | --- |
| `P4-T001` | `P4` | `P1` | `done` | Define anchor scenes and smoke tests | `P2-T002` | `docs/validation-checklist.md` lists exact scenes, checks, and pass conditions |
| `P4-T002` | `P4` | `P1` | `done` | Define CPU vs wavefront parity method | `P3-T001` | validation doc includes parity inputs, comparison method, and tolerance language |
| `P4-T003` | `P4` | `P1` | `done` | Execute the first validation matrix | `P2-T004`, `P3-T002` | `V1` through `V8` are run and recorded with pass/fail outcomes |

### `P5` Dataset Hardening

| Task ID | Phase | Priority | Status | Title | Depends on | Definition of done |
| --- | --- | --- | --- | --- | --- | --- |
| `P5-T001` | `P5` | `P2` | `done` | Document Zarr target layout and writer boundary | `P2-T002` | Zarr contract is documented and writer responsibilities are explicit |
| `P5-T002` | `P5` | `P2` | `done` | Implement metadata sidecar generator | `P2-T004` | every EXR output gets a matching JSON sidecar with the required fields |
| `P5-T003` | `P5` | `P2` | `done` | Implement post-process Zarr writer | `P5-T001`, `P5-T002` | selected spectral outputs can be exported to the planned `(Frame, Y, X, Lambda)` layout |
| `P5-T004` | `P5` | `P2` | `done` | Automate post-render artifact refresh | `P5-T002`, `P5-T003` | render batches refresh touched Zarr outputs and rebuild `validation-matrix.json` by default |
| `P5-T005` | `P5` | `P2` | `done` | Implement native PBRT-side spectral Zarr writer | `P5-T001`, `P5-T002` | the local PBRT fork can emit readable native Zarr stores that match the post-process spectral cube for the same render |
| `P5-T006` | `P5` | `P2` | `done` | Merge metadata provenance into native Zarr attrs | `P5-T004`, `P5-T005` | native Zarr stores inherit the shared sidecar provenance keys while keeping native-only render attrs |
| `P5-T007` | `P5` | `P2` | `done` | Expand initial native Zarr validation coverage | `P5-T005`, `P5-T006` | native Zarr is first validated on an initial milestone set that includes stock spectral, hybrid spectralgbuffer, and one wavefront case |
| `P5-T008` | `P5` | `P2` | `done` | Expand native Zarr across the primary anchor set | `P5-T007` | native Zarr covers `V1` through `V6`, the primary `spectralgbuffer` anchors, and one wavefront anchor with exact post-process parity |
| `P5-T009` | `P5` | `P2` | `done` | Expand native Zarr across parity and comparison variants | `P5-T008`, `P3-T004` | representative wavefront and `ns8` variants write native Zarr stores with exact post-process parity |
| `P5-T010` | `P5` | `P2` | `done` | Harden post-render artifact refresh | `P5-T004`, `P5-T006` | artifact refresh waits for expected outputs and incomplete metadata no longer aborts matrix/export rebuilds |
| `P5-T011` | `P5` | `P2` | `done` | Benchmark post-process versus native Zarr path | `P5-T009`, `P5-T010` | paired timing and size metrics are written under `outputs/validation/` and the default export recommendation is recorded from measured results |
| `P5-T012` | `P5` | `P2` | `done` | Pilot compressed native Zarr writer | `P5-T011` | a representative compressed-native subset is rendered, benchmarked, and recorded without changing the default post-process Zarr recommendation |
| `P5-T013` | `P5` | `P2` | `done` | Automate validation summary snapshot | `P5-T004`, `P5-T011`, `P5-T012` | `anchor-validation-summary.md` is generated from the current validation artifacts and refreshed automatically with the validation matrix |

## Immediate Next Work

The next executable items are:

1. expand the optional `NSpectrumSamples=8` study to the full anchor matrix only if a downstream consumer needs wider sampling benchmarks
2. broaden the compressed native-Zarr path beyond the current pilot only if a downstream consumer explicitly needs fork-side dataset output despite the current write-time cost

The bridge layer, stock render path, custom film path, comparison build path, metadata sidecars, post-process Zarr path, representative native Zarr path, storage-path benchmark, compressed-native pilot, and automated validation snapshot are now established enough to move into consolidation work without revisiting architecture.
