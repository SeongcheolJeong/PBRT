# Documentation Index

This directory is the management and implementation-spec layer for the PBRT spectral pipeline project. Use it to understand scope, execution order, interfaces, output expectations, and live implementation status without reverse-engineering the source report or external repos.

## Document Map

- [../README.md](../README.md): repo entrypoint, canonical defaults, and top-level doc map
- [project-overview.md](project-overview.md): stable snapshot of scope, constraints, repo state, and future layout
- [pipeline-architecture.md](pipeline-architecture.md): end-to-end flow from SpectralAsset inputs to PBRT outputs
- [spectralasset-bridge.md](spectralasset-bridge.md): exact geometry, spectrum, scenario, and state-conversion contract
- [pbrt-fork-spec.md](pbrt-fork-spec.md): PBRT-side implementation spec, extension points, and file touch points
- [output-contract.md](output-contract.md): EXR schema, metadata sidecar contract, and Zarr layout/runtime choices
- [validation-checklist.md](validation-checklist.md): anchor scenes, smoke tests, parity rules, and QA checks
- [roadmap.md](roadmap.md): phase-level delivery plan
- [task-backlog.md](task-backlog.md): live backlog with task IDs, dependencies, and done criteria

## Update Rules

- Update [../README.md](../README.md) when canonical defaults, scope, or the top-level doc map changes.
- Update [project-overview.md](project-overview.md) when the repo state, reviewed source assumptions, non-goals, or future layout change.
- Update [pipeline-architecture.md](pipeline-architecture.md) when stage boundaries, directory layout, or MVP versus production responsibilities change.
- Update [spectralasset-bridge.md](spectralasset-bridge.md) when SpectralAsset source paths, conversion rules, or naming conventions change.
- Update [pbrt-fork-spec.md](pbrt-fork-spec.md) when upstream PBRT touch points, film behavior, or implementation scope changes.
- Update [output-contract.md](output-contract.md) when channel layout, metadata requirements, file naming, or Zarr layout decisions change.
- Update [validation-checklist.md](validation-checklist.md) when anchor scenes, acceptance thresholds, or QA procedure changes.
- Update [roadmap.md](roadmap.md) only when phase boundaries, goals, or dependency order change.
- Update [task-backlog.md](task-backlog.md) for all task status changes. This is the live task board.

## Status Legend

- `planned`: scoped and ready, but not started
- `in_progress`: currently being worked
- `blocked`: waiting on an unresolved dependency or external input
- `done`: completed and accepted into the current baseline

## Where Current Truth Comes From

- [../deep-research-report-2.md](../deep-research-report-2.md): archival research rationale and first-pass recommendations
- `/Users/seongcheoljeong/Documents/SpectralAsset`: source-of-truth asset contracts and example assets
- [`https://github.com/mmp/pbrt-v4`](https://github.com/mmp/pbrt-v4): upstream renderer reference
- upstream PBRT files:
  - `src/pbrt/base/film.h`
  - `src/pbrt/film.h`
  - `src/pbrt/film.cpp`
  - `src/pbrt/cpu/integrators.cpp`
  - `src/pbrt/wavefront/film.cpp`
  - `src/pbrt/util/spectrum.h`
  - `src/pbrt/util/zarr_writer.h`
  - `src/pbrt/util/zarr_writer.cpp`

## Practical Rule

If a detail is already defined in SpectralAsset JSON or in upstream PBRT code, this docs set should reference and interpret it rather than redefine it. New rules belong here only when they are pipeline-specific decisions for this repo.
