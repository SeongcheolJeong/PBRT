# PBRT Spectral Raytracing Pipeline

## Purpose

This repository is the planning and implementation-spec layer for a visible-range PBRT spectral rendering pipeline. It turns three source inputs into one execution-ready docs set:

- the archival research brief in [deep-research-report-2.md](deep-research-report-2.md)
- the local SpectralAsset project at `/Users/seongcheoljeong/Documents/SpectralAsset`
- upstream [`pbrt-v4`](https://github.com/mmp/pbrt-v4)

The target is an end-to-end pipeline that converts SpectralAsset geometry and spectra into PBRT-ready inputs, renders 31-band visible spectral outputs, and defines the production path toward a custom `spectralgbuffer` film.

## Current Status

- This repo started from a single archival document: [deep-research-report-2.md](deep-research-report-2.md).
- It now includes a working conversion scaffold under `tools/`, converted anchor assets under `assets/`, anchor scene files under `scenes/`, a local PBRT checkout under `pbrt-fork/vendor/pbrt-v4/`, and rendered outputs under `outputs/`.
- It is still not initialized as a git repository.
- MVP scope remains visible-only spectral rendering. NIR handling is explicitly deferred.
- Stock `SpectralFilm` renders for anchor cases `V1` through `V6` are completed.
- The first CPU versus wavefront parity render is completed for `V3` and written to the `_wavefront` output variant.
- The local PBRT fork now accepts `Film "spectralgbuffer"` and has smoke-tested outputs for `V3`, `V5`, and `V6`, including wavefront runs for `V3` and `V6`.
- A separate comparison build now exists in `pbrt-fork/vendor/pbrt-v4/build-ns8/` with `PBRT_NSPECTRUMSAMPLES=8`, along with representative comparison renders for `V3`, `V5`, and `V6` across the stock `spectral` and local `spectralgbuffer` paths.
- A post-process Zarr exporter now exists in `tools/export_exr_to_zarr.py`, and the full current metadata set is exported under `outputs/zarr/` as `35` verified stores.
- The local PBRT fork now also includes a native spectral Zarr writer in `src/pbrt/util/zarr_writer.*`, with validated native stores under `outputs/zarr-native/` covering the full primary anchor set plus representative parity and `ns8` comparison variants, plus a `3`-case compressed-native pilot, for `19` verified native stores total.
- Native Zarr stores now inherit the same shared sidecar provenance keys as the post-process Zarr path during artifact refresh, while preserving native-only render attrs such as `zarr_writer="native"` and `source_image_filename`.
- `tools/render_anchor_cases.py` now waits for expected EXR/native-Zarr outputs before refresh, and the matrix/export tooling skips incomplete metadata instead of aborting later batches.
- A storage-path benchmark now exists at `outputs/validation/zarr-path-benchmark.{json,md}`. On the current `16` paired variants, post-process export is `0.24s` median, native Zarr is faster on only `4/16` pairs, and native total storage is materially larger, so post-process Zarr remains the default dataset path.
- A compressed-native pilot benchmark now exists at `outputs/validation/zarr-path-benchmark-libdeflate-pilot.{json,md}`. Across `3` paired variants, `zlib` level `1` narrows median total storage to `95.20 MiB` versus `92.01 MiB` baseline, but median end-to-end time remains `113.58s` versus `52.86s`, so the default recommendation is unchanged.
- Structured EXR comparison metrics now exist in `tools/compare_exr_variants.py` and `outputs/validation/*_ns8_vs_ns4_*.json`.
- A consolidated machine-readable validation matrix now exists at `outputs/validation/validation-matrix.json`.
- `tools/build_anchor_validation_summary.py` now generates `outputs/validation/anchor-validation-summary.md` from the current validation artifacts instead of maintaining that file by hand.
- `tools/render_anchor_cases.py` now refreshes touched post-process Zarr stores and rebuilds both `validation-matrix.json` and `anchor-validation-summary.md` by default after each batch, with skip flags for raw-render-only runs and a `--native-zarr` path for fork-side Zarr emission.
- The current execution baseline is recorded in the generated `outputs/validation/anchor-validation-summary.md`.

## Canonical Defaults

| Item | Default |
| --- | --- |
| Renderer reference | `pbrt-v4` |
| Spectral output | `31` bands centered at `400..700 nm` |
| PBRT film preset | `Film "spectral"` |
| Film parameters | `nbuckets=31`, `lambdamin=395`, `lambdamax=705`, `savefp16=false` |
| Spectral sampling | `NSpectrumSamples=4` |
| Spectrum export | `360..830 nm` at `1 nm` spacing |
| Output priority | EXR first, with post-process Zarr as the default dataset export path and native Zarr as an optional fork output |
| Camera handling | post-process SRF weighting only |

## Documentation Map

- [docs/README.md](docs/README.md): docs index, ownership rules, and source-of-truth map
- [docs/project-overview.md](docs/project-overview.md): scope, constraints, repo state, and future layout
- [docs/pipeline-architecture.md](docs/pipeline-architecture.md): end-to-end pipeline flow and stage boundaries
- [docs/spectralasset-bridge.md](docs/spectralasset-bridge.md): conversion contract from SpectralAsset to PBRT-ready assets
- [docs/pbrt-fork-spec.md](docs/pbrt-fork-spec.md): PBRT-side extension spec and file touch points
- [docs/output-contract.md](docs/output-contract.md): EXR and Zarr output schema
- [docs/validation-checklist.md](docs/validation-checklist.md): test matrix and manual QA criteria
- [docs/roadmap.md](docs/roadmap.md): phase plan from docs foundation to dataset hardening
- [docs/task-backlog.md](docs/task-backlog.md): live implementation backlog and status

## Source Inputs

- Archival research source: [deep-research-report-2.md](deep-research-report-2.md)
- Asset-contract source: `/Users/seongcheoljeong/Documents/SpectralAsset`
- Renderer source: [`https://github.com/mmp/pbrt-v4`](https://github.com/mmp/pbrt-v4)

The docs intentionally summarize these sources instead of copying them verbatim. The SpectralAsset repo remains the source of truth for manifests, materials, emissive profiles, scenario profiles, and camera profiles.

## GitHub Packaging

This repo is packaged for GitHub without the multi-gigabyte local artifacts.

- tracked: docs, tools, scenes, converted assets, metadata sidecars, validation reports, and a patch-based description of the local `pbrt-v4` fork
- excluded from git: `outputs/exr/`, `outputs/zarr/`, `outputs/zarr-native/`, and the local vendored `pbrt-v4` clone/build trees
- fork recreation path: `./tools/bootstrap_pbrt_fork.sh`
- fork patch: `pbrt-fork/patches/pbrt-v4-spectral-pipeline.patch`

## Next Milestone

The next implementation milestone is selective follow-on benchmarking and storage-path optimization:

1. expand the optional `NSpectrumSamples=8` study to the full anchor matrix only if a downstream consumer needs wider sampling benchmarks
2. broaden the compressed native-Zarr path beyond the current pilot only if a downstream consumer explicitly needs fork-side dataset output despite the current write-time cost
