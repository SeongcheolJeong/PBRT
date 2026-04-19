# Project Overview

## Goal and Scope

This repository defines and now partially implements a PBRT-based visible-range spectral raytracing pipeline. The pipeline must:

- ingest SpectralAsset geometry, spectra, and metadata contracts
- convert those assets into PBRT-ready mesh and spectrum inputs
- render `31` visible spectral bands centered at `400..700 nm`
- write quantitative EXR outputs first
- define the production path toward a custom `spectralgbuffer` film with G-buffer channels

The project started as a documentation-complete implementation plan and now includes the first executable bridge and render pass. The intent remains that another engineer can continue from this repo without reopening architectural decisions.

## Current Repo State

- Initial baseline before this docs bootstrap: only [../deep-research-report-2.md](../deep-research-report-2.md)
- Current baseline after implementation pass: the archival report, this `docs/` set, conversion scripts in `tools/`, generated bridge assets in `assets/`, and anchor scenes in `scenes/anchors/`
- Local renderer baseline: stock `pbrt-v4` checkout in `pbrt-fork/vendor/pbrt-v4/`, with the default `build/` tree kept at `NSpectrumSamples=4` and a separate `build-ns8/` comparison tree at `NSpectrumSamples=8`
- Generated output baseline: EXR renders in `outputs/exr/`, JSON sidecars in `outputs/metadata/`, post-process Zarr stores in `outputs/zarr/`, native validation Zarr stores in `outputs/zarr-native/`, and parity variants using `_wavefront` output directories
- Repository state: not initialized as git
- Implementation state:
  - `NPZ -> SPD` conversion script exists
  - `USD -> PLY` conversion script exists
  - anchor scene scaffolding exists for `V1` through `V6`
  - stock `SpectralFilm` renders exist for `V1` through `V6`
  - a local metadata writer exists through `tools/render_anchor_cases.py`
  - first CPU versus wavefront parity artifact exists for `V3`
  - the local PBRT fork implements `Film "spectralgbuffer"` and has smoke-test outputs for `V3`, `V5`, and `V6`, with wavefront runs for `V3` and `V6`
  - a separate `NSpectrumSamples=8` comparison build exists and has recorded representative comparison outputs for `V3`, `V5`, and `V6`
  - a machine-readable EXR comparison tool exists through `tools/compare_exr_variants.py`, with JSON artifacts under `outputs/validation/`
  - a post-process Zarr exporter exists through `tools/export_exr_to_zarr.py`, and the current metadata set has been exported into `35` verified stores under `outputs/zarr/`
  - the local PBRT fork now also contains a native spectral Zarr writer through `src/pbrt/util/zarr_writer.*`, with `19` validated stores under `outputs/zarr-native/` across the primary anchor set plus representative parity and `ns8` comparison variants, including a `3`-case compressed-native pilot
  - native Zarr stores now receive the same shared provenance keys as the post-process stores during artifact refresh, while keeping native-only render attrs
  - `tools/render_anchor_cases.py` now waits for expected EXR/native-Zarr outputs before refresh, and the matrix/export tooling now skips incomplete metadata instead of aborting later batches
  - a storage-path benchmark now exists at `outputs/validation/zarr-path-benchmark.{json,md}`; on the current `16` paired variants, measured post-process export remains negligible relative to render time and native stores are substantially larger on disk
  - a compressed-native pilot benchmark now also exists at `outputs/validation/zarr-path-benchmark-libdeflate-pilot.{json,md}`; on `3` paired variants, `zlib` level `1` narrows native total storage to near-baseline levels while still leaving native end-to-end time materially slower
  - a consolidated machine-readable validation summary now exists at `outputs/validation/validation-matrix.json`
  - `tools/build_anchor_validation_summary.py` now generates `outputs/validation/anchor-validation-summary.md` from the current validation artifacts
  - `tools/render_anchor_cases.py` now refreshes touched post-process Zarr stores and rewrites both `outputs/validation/validation-matrix.json` and `outputs/validation/anchor-validation-summary.md` automatically after each batch unless the skip flags are used
  - current validation-matrix summary counts are `35` entries, `6` wavefront entries, `35` post-process Zarr entries, `19` native Zarr entries, and `19` native Zarr entries with merged provenance attrs
  - the active dataset recommendation remains post-process Zarr by default because the measured native path is slower on most current paired variants, and the compressed pilot still does not close the end-to-end cost gap

## Reviewed Source Inputs

### 1. Archival Research Source

- File: [../deep-research-report-2.md](../deep-research-report-2.md)
- Role: strategic rationale, phase ordering, recommended defaults, and validation targets
- Key conclusions adopted here:
  - use PBRT film-layer extension points rather than rewriting integrators
  - keep `NSpectrumSamples=4` for MVP
  - evaluate higher sample-count builds only as isolated comparison builds
  - use `nbuckets=31`, `lambdamin=395`, `lambdamax=705`
  - prioritize EXR first and document Zarr as the next storage layer

### 2. SpectralAsset Source

- Path: `/Users/seongcheoljeong/Documents/SpectralAsset`
- Role: source-of-truth contract for asset manifests, material spectra, emissive state maps, scenario profiles, and camera profiles
- Real examples used in this docs set:
  - `canonical/manifests/road_asphalt_dry.asset_manifest.json`
  - `canonical/manifests/road_asphalt_wet.asset_manifest.json`
  - `canonical/manifests/sign_stop.asset_manifest.json`
  - `canonical/manifests/signal_vehicle_vertical_3_aspect.asset_manifest.json`
  - `canonical/materials/mat_asphalt_dry.spectral_material.json`
  - `canonical/materials/mat_asphalt_wet.spectral_material.json`
  - `canonical/emissive/emissive_vehicle_standard.emissive_profile.json`
  - `canonical/scenarios/scenario_clear_noon.scenario_profile.json`
  - `canonical/scenarios/scenario_wet_dusk.scenario_profile.json`
  - `canonical/scenarios/scenario_urban_night.scenario_profile.json`

### 3. Upstream PBRT Source

- Repository: [`pbrt-v4`](https://github.com/mmp/pbrt-v4)
- Role: renderer implementation reference
- Confirmed facts used here:
  - `SpectralFilm` already exists
  - `GBufferFilm` already exists
  - CPU `RayIntegrator::EvaluatePixelSample()` and wavefront `WavefrontPathIntegrator::UpdateFilm()` both flow through `Film::AddSample()`
  - `SpectralFilm::UsesVisibleSurface()` is `false`
  - `GBufferFilm::UsesVisibleSurface()` is `true`
  - `NSpectrumSamples` is `4`

## Non-Goals

The first implementation pass does not include:

- NIR rendering or `400..1100 nm` output
- sensor-accurate in-render camera modeling
- direct import of SpectralAsset `USD`, `GLB`, `JSON`, or `NPZ` without conversion
- a full OpenMATERIAL registry implementation
- making native Zarr the default dataset path before its current size and write-cost disadvantages are addressed
- production GPU optimization as a baseline requirement

## Constraints

- MVP must remain visible-only because upstream PBRT defaults and current research grounding are visible-range.
- The docs must use real local SpectralAsset paths and real upstream PBRT file paths.
- The pipeline must treat SpectralAsset as an upstream dependency rather than duplicating its data contracts here.
- Quantitative outputs must default to float32, not FP16.
- The custom film design must minimize integrator changes and leverage existing PBRT film plumbing.

## Future Repo Layout

This layout is the active working structure after the first implementation pass:

```text
PBRT/
  README.md
  deep-research-report-2.md
  docs/
  tools/
    convert_npz_to_spd.py
    convert_asset_mesh.py
    build_anchor_pipeline.py
    build_anchor_validation_summary.py
    benchmark_zarr_paths.py
    compare_exr_variants.py
    export_exr_to_zarr.py
  assets/
    meshes/
    spectra/
    manifests/
  scenes/
    anchors/
    generated/
  pbrt-fork/
    vendor/pbrt-v4/ or fork checkout
  outputs/
    exr/
    metadata/
    validation/
    zarr/
    zarr-native/
```

## Success Condition

This repo is on track if an engineer can now implement:

1. any wider `NSpectrumSamples=8` sampling study across the full anchor matrix without disturbing the default `4`-sample baseline
2. any decision to broaden compressed native Zarr beyond an optional fork path without first improving or justifying its current operational cost profile

without reopening architectural scope, channel layout, or validation criteria.
