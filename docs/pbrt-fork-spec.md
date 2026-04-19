# PBRT Fork Specification

## Purpose

This document defines the PBRT-side implementation boundary for the spectral rendering pipeline. It covers the stock `SpectralFilm` MVP, the now-implemented `spectralgbuffer` film in the local PBRT fork, the native spectral Zarr writer in that fork, and the isolated `NSpectrumSamples=8` comparison build path.

## Upstream Extension Points

The PBRT-side design is intentionally centered on the film layer.

| Upstream file | Symbol or area | Why it matters |
| --- | --- | --- |
| `src/pbrt/util/spectrum.h` | `Lambda_min`, `Lambda_max`, `NSpectrumSamples`, `SampledWavelengths::SampleUniform()` | confirms visible-range defaults and sample-count assumptions |
| `src/pbrt/film.h` | `SpectralFilm`, `GBufferFilm`, `Film::UsesVisibleSurface()`, `Film::AddSample()` | primary extension point |
| `src/pbrt/film.cpp` | `SpectralFilm::GetImage()`, `SpectralFilm::Create()`, `GBufferFilm::GetImage()` | output schema and film registration behavior |
| `src/pbrt/cpu/integrators.cpp` | `RayIntegrator::EvaluatePixelSample()` | CPU path already passes `VisibleSurface` when the film requests it |
| `src/pbrt/wavefront/film.cpp` | `WavefrontPathIntegrator::UpdateFilm()` | wavefront path already supports film updates with `VisibleSurface` |

## Confirmed Upstream Behavior

- upstream `NSpectrumSamples` default is `4`.
- `Lambda_min=360` and `Lambda_max=830`.
- `SpectralFilm::SampleWavelengths()` uses `SampleUniform(u, lambdaMin, lambdaMax)`.
- `SpectralFilm::UsesVisibleSurface()` is `false`.
- `GBufferFilm::UsesVisibleSurface()` is `true`.
- `SpectralFilm::GetImage()` writes `R,G,B` plus `S0.<lambda>` channels using bucket-center naming.
- `RayIntegrator::EvaluatePixelSample()` and `WavefrontPathIntegrator::UpdateFilm()` already funnel final radiance through `Film::AddSample()`.

These facts mean the first implementation should extend the film layer instead of rewriting light transport.

## MVP: Stock `SpectralFilm`

### Required Scene Preset

```pbrt
Film "spectral"
    "string filename" "outputs/exr/V3_road_asphalt_dry_clear_noon/000001.exr"
    "integer xresolution" [1920]
    "integer yresolution" [1080]
    "integer nbuckets" [31]
    "float lambdamin" [395]
    "float lambdamax" [705]
    "bool savefp16" [false]
```

### MVP Requirements

- Use stock upstream `SpectralFilm` without changing integrator math.
- Keep `NSpectrumSamples=4`.
- Treat EXR as the first quantitative output target.
- Keep camera SRF application outside PBRT.
- Use visible-only source spectra clipped to `360..830 nm`.

### MVP Output Expectation

- `34` EXR channels total
- `R,G,B`
- `31` spectral channels named according to upstream PBRT bucket-center formatting
- float32 output only

## Local Fork: `Film "spectralgbuffer"`

### Design Goal

Create a new film class that merges:

- spectral bucket accumulation from `SpectralFilm`
- auxiliary visible-surface channels from `GBufferFilm`

The film name is `spectralgbuffer`.

### Required Behavior

- `UsesVisibleSurface()` must return `true`.
- `SampleWavelengths()` must keep the uniform visible-range sampling model from `SpectralFilm`.
- `AddSample()` must:
  - preserve RGB preview accumulation
  - preserve spectral bucket accumulation
  - capture auxiliary channels using `VisibleSurface`
- `GetImage()` must emit the spectral channels first, then the G-buffer additions defined in [output-contract.md](output-contract.md).

### Expected Channel Family

- `R,G,B`
- `31` `S0.<lambda>` spectral channels
- `Albedo.R/G/B`
- `P.X/Y/Z`
- `dzdx`, `dzdy`
- `N.X/Y/Z`
- `Ns.X/Y/Z`
- `u`, `v`
- `Variance.R/G/B`
- `RelativeVariance.R/G/B`

This yields `56` total channels because the hybrid film reuses the existing RGB channels instead of duplicating them.

### Current Local Status

- `src/pbrt/base/film.h` now registers `SpectralGBufferFilm` in the `Film` tagged pointer.
- `src/pbrt/film.h` and `src/pbrt/film.cpp` now implement `SpectralGBufferFilm`.
- `Film::Create()` now accepts `Film "spectralgbuffer"`.
- Smoke-test renders now exist for `V3`, `V5`, and `V6`, with wavefront runs for `V3` and `V6`.
- `imgtool info` confirms `56` float channels on the generated EXRs.

## Local Comparison Build: `NSpectrumSamples=8`

### Build Rule

- The default build in `pbrt-fork/vendor/pbrt-v4/build/` remains the baseline at `NSpectrumSamples=4`.
- `CMakeLists.txt` now exposes `PBRT_NSPECTRUMSAMPLES` as a cache variable.
- `src/pbrt/util/spectrum.h` now maps `NSpectrumSamples` to `PBRT_NSPECTRUMSAMPLES`, defaulting to `4`.
- The `8`-sample comparison build lives in `pbrt-fork/vendor/pbrt-v4/build-ns8/` and must not replace the default build directory.

### Observed Comparison State

- `V3` was re-rendered with stock `spectral` in `outputs/exr/V3_road_asphalt_dry_clear_noon_ns8/`.
- `V3` was re-rendered with `spectralgbuffer` in `outputs/exr/V3_road_asphalt_dry_clear_noon_spectralgbuffer_ns8/`.
- `V5` was re-rendered with stock `spectral` in `outputs/exr/V5_sign_stop_clear_noon_ns8/`.
- `V6` was re-rendered with `spectralgbuffer` in `outputs/exr/V6_signal_vehicle_red_urban_night_spectralgbuffer_ns8/`.
- `tools/compare_exr_variants.py` now records baseline-versus-`ns8` metrics in:
  - `outputs/validation/V3_ns8_vs_ns4_spectral.json`
  - `outputs/validation/V3_ns8_vs_ns4_spectralgbuffer.json`
  - `outputs/validation/V5_ns8_vs_ns4_spectral.json`
  - `outputs/validation/V6_ns8_vs_ns4_spectralgbuffer.json`
- The stock `V3` run increased from `52.61s` to `58.54s`.
- The `spectralgbuffer` `V3` run increased from `63.14s` to `64.46s`.
- The stock `V5` run increased from `40.08s` to `80.29s`.
- The `spectralgbuffer` `V6` run increased from `45.53s` to `82.73s`.
- The recorded `V3` RGB relative L1 difference is `0.000652`, and the recorded spectral relative L1 difference is `0.001366`.
- The recorded `V5` RGB relative L1 difference is `0.000446`, and the recorded spectral relative L1 difference is `0.001447`.
- The recorded `V6 spectralgbuffer` RGB relative L1 difference is `0.000349`, and the recorded spectral relative L1 difference is `0.000642`.

## Local Fork: Native Spectral Zarr Writer

### Design Goal

Allow the local fork to write the spectral channel cube directly into a Zarr store without changing transport logic or the EXR contract.

### Parameters

- `bool writezarr`
- `string zarrfilename`

If `writezarr=true` and `zarrfilename` is omitted, the writer defaults to `RemoveExtension(filename) + ".zarr"`.

### Current Behavior

- `SpectralFilm` and `SpectralGBufferFilm` both accept `writezarr` and `zarrfilename`.
- The native writer exports the `31` spectral bands only, even when the film is `spectralgbuffer`.
- The native store uses the documented shape `(1, Y, X, 31)`, chunk `(1, 256, 256, 31)`, and dtype `float32`; the current fork-side writer supports uncompressed output and now defaults new native writes to `zlib` level `1`.
- The native writer pads edge chunks to the declared fixed chunk size so the store is readable by standard Python `zarr`.
- The native writer now uses `libdeflate` plus `ParallelFor` to emit `zlib`-compatible Zarr v2 chunks for current compressed-native runs.
- Native validation stores now exist for the full primary anchor set plus representative parity and `ns8` comparison variants, plus a `3`-case compressed-native pilot, for `19` native stores total.
- The rerendered native stores compare against the post-process exports with `max_abs_diff=0.0` and `nonzero_count=0`.
- `tools/render_anchor_cases.py` now merges the shared metadata-sidecar provenance keys into native `.zattrs` during artifact refresh, while the native writer keeps render-time attrs such as `zarr_writer="native"` and `source_image_filename`.
- `tools/render_anchor_cases.py` now also waits for expected EXR/native-Zarr outputs before refresh, and the matrix/export tooling skips incomplete metadata instead of aborting later batches.
- `tools/benchmark_zarr_paths.py` now benchmarks the paired baseline-versus-native path. On the current `16` paired variants, post-process export is `0.24s` median, native is faster on `4/16` pairs, and native stores are materially larger, so the fork-side writer stays optional.
- `tools/benchmark_zarr_paths.py` also records a compressed-native pilot at `outputs/validation/zarr-path-benchmark-libdeflate-pilot.{json,md}`. Across `3` paired variants, `zlib` level `1` narrows median total storage to `95.20 MiB` versus `92.01 MiB` baseline, but median end-to-end time remains `113.58s` versus `52.86s`, so the fork-side writer still stays optional.

## File Touch Points

| File | Implemented change |
| --- | --- |
| `CMakeLists.txt` | expose `PBRT_NSPECTRUMSAMPLES` as a configure-time cache variable |
| `src/pbrt/base/film.h` | register `SpectralGBufferFilm` in the `Film` tagged pointer |
| `src/pbrt/film.h` | declare `SpectralGBufferFilm` and its pixel storage |
| `src/pbrt/film.cpp` | implement accumulation, output schema, film registration, and optional native Zarr output dispatch |
| `src/pbrt/cpu/integrators.cpp` | no functional rewrite required; existing `UsesVisibleSurface()` path works |
| `src/pbrt/wavefront/film.cpp` | no structural rewrite required; existing `UsesVisibleSurface()` path works |
| `src/pbrt/util/spectrum.h` | keep the default `NSpectrumSamples=4` while allowing isolated comparison overrides |
| `src/pbrt/util/zarr_writer.*` | implement native spectral Zarr emission and the current compressed-chunk path for the local fork |

## Registration and Parsing Rules

- Stock `Film "spectral"` remains untouched for the MVP baseline.
- The local fork adds a parser branch for `Film "spectralgbuffer"` in `Film::Create()`.
- The custom film reuses the same `nbuckets`, `lambdamin`, `lambdamax`, and `savefp16` parameter names.
- `Film "spectral"` and `Film "spectralgbuffer"` now also accept `writezarr` and `zarrfilename`.
- Current render tooling passes `savefp16=false` explicitly for quantitative outputs.

## Integrator Policy

- CPU and wavefront integrators are not extension targets for MVP.
- Any PBRT-side work outside `film.*` must be justified by a missing registration or parity requirement.
- Do not implement a new integrator for the first pipeline.

## Deferred PBRT Work

- promoting native Zarr beyond the current representative validation set before its current size and write-cost profile is improved or justified
- per-band variance accumulation beyond the RGB variance family already present in `GBufferFilm`
- sensor-accurate in-render SRF/QE modeling
- GPU-specific optimizations beyond parity verification

## Implementation Acceptance

- Stock `SpectralFilm` can render all anchor scenes without fork-only scene syntax changes.
- The local PBRT fork accepts `Film "spectralgbuffer"` and emits the expected `56`-channel EXR family.
- The local PBRT fork can optionally emit readable native Zarr stores for the spectral cube when `writezarr=true`.
- No part of the PBRT plan requires a rewrite of `Li()` or light transport logic for the first milestone.
