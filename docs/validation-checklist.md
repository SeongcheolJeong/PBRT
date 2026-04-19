# Validation Checklist

## Purpose

This document defines the acceptance plan for the first PBRT spectral pipeline implementation. The checklist covers physics sanity, bridge correctness, output integrity, and parity between render paths.

## Anchor Cases

| ID | Scene or case | Purpose | Pass condition |
| --- | --- | --- | --- |
| `V1` | Flat white Lambertian under flat SPD | verify bucket normalization | EXR contains all `31` spectral channels, no NaN/Inf, and near-flat band means |
| `V2` | Narrow-band emitter | verify wavelength-to-bucket mapping | dominant energy lands in the expected bucket neighborhood with no gross wavelength shift |
| `V3` | `road_asphalt_dry` + `scenario_clear_noon` | first real SpectralAsset material bridge | converted mesh and spectra are traceable to source files and render with stock `SpectralFilm` |
| `V4` | `road_asphalt_wet` + `scenario_wet_dusk` | wet/dry scenario override handling | wet asset selection, illuminant mapping, and output metadata are explicit and reproducible |
| `V5` | `sign_stop` + `scenario_clear_noon` | multi-material reflective asset assembly | manifest, materials, geometry, and scene bindings are traceable end to end |
| `V6` | `signal_vehicle_vertical_3_aspect` red state + `scenario_urban_night` | emissive-state handling | emissive profile state resolves to the correct SPD and emitting mesh section |
| `V7` | CPU vs wavefront parity on one anchor scene | implementation parity target | same-scene comparison shows no systematic wavelength shift and acceptable relative error on image means |
| `V8` | EXR metadata and channel audit | output contract integrity | channel count, names, wavelengths, precision, and metadata fields match [output-contract.md](output-contract.md) |

## Validation Layers

| Layer | What it checks | Primary cases |
| --- | --- | --- |
| Bridge validation | source-path resolution and conversion traceability | `V3`, `V4`, `V5`, `V6` |
| Physics sanity | flatness, bucket placement, and basic spectral behavior | `V1`, `V2` |
| Output integrity | channel schema, metadata, float precision | `V8` |
| Render-path parity | CPU versus wavefront consistency | `V7` |

## Smoke Test Sequence

Run the first implementation in this order:

1. `V1` flat patch
2. `V2` narrow-band emitter
3. `V3` dry asphalt clear noon
4. `V4` wet asphalt wet dusk
5. `V5` stop sign clear noon
6. `V6` vehicle signal red urban night
7. `V8` EXR metadata audit
8. `V7` CPU versus wavefront parity

This order isolates spectral correctness before mixed-material and emissive scene complexity.

## CPU Versus Wavefront Parity Method

`V7` uses one anchor scene rendered twice:

- same scene file
- same film preset
- same `pixelsamples`
- same image resolution
- same visible spectrum inputs
- same seed when that seed is controllable in both paths

### Recommended parity case

- start with `V3`
- use `512` pixel samples
- compare full-frame and ROI band means rather than per-pixel identity

### Acceptance rule

- RGB preview mean relative error: `<= 1%`
- spectral band mean relative error: `<= 2%`
- no systematic wavelength-bin shift across the `31` channels
- any larger difference must be explained by a documented implementation reason, not left implicit

## Output Checks

For every validated render:

- confirm EXR exists at the expected output path
- confirm metadata sidecar exists
- confirm `savefp16=false`
- confirm spectral channels span `400..700 nm`
- confirm metadata `source_manifest_paths` and `source_curve_paths` are populated
- when native Zarr is enabled, confirm `native_zarr_output` exists and the store is readable with shape `(1, Y, X, 31)`

## Manual QA Checklist

- inspect RGB preview for obvious mesh orientation or scale errors
- inspect first, middle, and last spectral channels for plausible energy placement
- confirm dry and wet asphalt cases are not writing the same source material IDs
- confirm the signal red case does not light the yellow or green lens mesh
- confirm stop sign render uses multiple materials rather than one collapsed fallback
- confirm output filenames and metadata case IDs match the anchor case being run

## Deferred GPU Notes

- GPU is not required for MVP validation.
- Do not block the first acceptance pass on CUDA or OptiX.
- Once CPU and wavefront parity are stable, GPU can be added as an acceleration and parity extension.

## Release Gate For First Implementation

The first implementation pass is acceptable when:

- `V1` through `V6` render successfully
- `V7` passes the parity rule
- `V8` passes the output audit
- no acceptance result depends on undocumented manual interpretation

## Observed Baseline: 2026-04-19

First execution results currently on disk:

- `V1` through `V6` rendered successfully with stock `Film "spectral"` into `outputs/exr/`
- metadata sidecars exist for `V1` through `V6` in `outputs/metadata/`
- `V7` first parity case was executed on `V3`
- `V8` output audit was executed against representative stock-film outputs using `imgtool info`
- the `V3` CPU and `V3` wavefront EXRs have the same size and differ by only `4` bytes total at the start of the file, consistent with header-only drift such as render-time metadata
- `imgtool info` confirms the live EXRs carry `34` float channels with PBRT naming `R`, `G`, `B`, and `S0.400,000nm` through `S0.700,000nm`
- the local fork also produced `spectralgbuffer` outputs for `V3`, `V5`, and `V6`, with wavefront runs for `V3` and `V6`, each carrying `56` float channels
- the post-process Zarr exporter produced verified stores with shape `(1, 720, 1280, 31)` and chunk `(1, 256, 256, 31)`
- the local fork now also produced native Zarr validation stores for the full primary anchor set plus representative parity and `ns8` comparison variants: `V3 nativezarr wavefront`, `V3 spectralgbuffer nativezarr wavefront`, `V3 ns8 nativezarr`, `V3 spectralgbuffer ns8 nativezarr`, `V5 ns8 nativezarr`, and `V6 spectralgbuffer ns8 nativezarr`; all are readable in Python `zarr`
- the native Zarr validation stores match their post-process counterparts exactly with `max_abs_diff=0.0`
- the native Zarr validation stores now also carry the same shared provenance keys as the post-process stores after artifact refresh
- the current fork-side writer was also exercised on a `3`-pair compressed-native pilot: `V3 nativezarrzlib`, `V6 spectralgbuffer nativezarrzlib`, and `V5 ns8 nativezarrzlib`; all three are readable in Python `zarr`, preserve the shared provenance keys apart from expected native-only fields, and match the post-process spectral cube with `max_abs_diff=0.0`
- `tools/render_anchor_cases.py` now waits for expected EXR/native-Zarr outputs before refresh, and the matrix/export tooling skips incomplete metadata instead of aborting later batches
- `outputs/validation/zarr-path-benchmark.{json,md}` now records a paired storage-path benchmark over the current `16` native-covered variants; the measured post-process export cost is `0.24s` median, native is faster on `4/16` pairs, and native total storage is substantially larger
- `outputs/validation/zarr-path-benchmark-libdeflate-pilot.{json,md}` now records the compressed-native pilot over `3` paired variants; `zlib` level `1` narrows median total storage to `95.20 MiB` versus `92.01 MiB` baseline, but native remains slower end-to-end on all `3/3` pairs
- the local fork now also has an isolated `build-ns8/` comparison build with representative comparison renders for `V3`, `V5`, and `V6`
- machine-readable comparison artifacts now exist in:
  - `outputs/validation/V3_ns8_vs_ns4_spectral.json`
  - `outputs/validation/V3_ns8_vs_ns4_spectralgbuffer.json`
  - `outputs/validation/V5_ns8_vs_ns4_spectral.json`
  - `outputs/validation/V6_ns8_vs_ns4_spectralgbuffer.json`
- the recorded `V3` stock-film `4`-versus-`8` comparison shows RGB relative L1 `0.000652` and spectral relative L1 `0.001366`
- the recorded `V5` stock-film `4`-versus-`8` comparison shows RGB relative L1 `0.000446` and spectral relative L1 `0.001447`
- the recorded `V6 spectralgbuffer` `4`-versus-`8` comparison shows RGB relative L1 `0.000349` and spectral relative L1 `0.000642`
- the current render set now has `35` exported post-process Zarr stores, each using shape `(1, 720, 1280, 31)`, chunk `(1, 256, 256, 31)`, and dtype `float32`
- `outputs/validation/validation-matrix.json` now summarizes all `35` validation entries, including film type, channel count, render time, wavefront flag, post-process Zarr coverage, native Zarr coverage, and native provenance-merge state
- `tools/build_anchor_validation_summary.py` now generates `outputs/validation/anchor-validation-summary.md` from the current matrix and benchmark artifacts
- `tools/render_anchor_cases.py` now refreshes touched post-process Zarr stores and rewrites both `validation-matrix.json` and `anchor-validation-summary.md` automatically after each batch by default

Remaining closure work:

- expand the optional `NSpectrumSamples=8` comparison to the full anchor matrix only if a downstream consumer needs it
- broaden the compressed native-Zarr path beyond the current pilot only if a downstream consumer needs fork-side dataset output despite the current write-time cost
