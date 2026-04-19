# Output Contract

## Purpose

This document defines the render-output schema for the PBRT spectral pipeline. EXR is the primary render output. Zarr is implemented both as a post-process export path over the spectral channels and as an optional native PBRT-side store in the local fork.

## EXR Contract: Stock `SpectralFilm` MVP

### File Naming

- EXR path: `outputs/exr/<case_id>/<frame:06d>.exr`
- Metadata sidecar path: `outputs/metadata/<case_id>/<frame:06d>.metadata.json`

Examples:

- `outputs/exr/V3_road_asphalt_dry_clear_noon/000001.exr`
- `outputs/metadata/V3_road_asphalt_dry_clear_noon/000001.metadata.json`
- parity variant EXR path: `outputs/exr/V3_road_asphalt_dry_clear_noon_wavefront/000001.exr`
- parity variant metadata path: `outputs/metadata/V3_road_asphalt_dry_clear_noon_wavefront/000001.metadata.json`

### Channel Count

- `34` channels total
- `3` RGB channels
- `31` spectral channels

### Channel Order

1. `R`
2. `G`
3. `B`
4. `S0.400,000nm`
5. `S0.410,000nm`
6. `S0.420,000nm`
7. `...`
8. `S0.700,000nm`

The spectral names follow upstream PBRT behavior:

- bucket center calculated from `lambdamin=395`, `lambdamax=705`, `nbuckets=31`
- formatted as `%.3fnm`
- `.` replaced with `,` before `S0.` prefixing

## EXR Contract: `spectralgbuffer`

### Channel Count

- `56` channels total

Current local status:

- smoke-test EXRs exist for `V3` in both CPU and wavefront variants
- `imgtool info` confirms the `56`-channel layout on those outputs

### Channel Order

1. `R`
2. `G`
3. `B`
4. `31` spectral channels `S0.400,000nm` through `S0.700,000nm`
5. `Albedo.R`
6. `Albedo.G`
7. `Albedo.B`
8. `P.X`
9. `P.Y`
10. `P.Z`
11. `dzdx`
12. `dzdy`
13. `N.X`
14. `N.Y`
15. `N.Z`
16. `Ns.X`
17. `Ns.Y`
18. `Ns.Z`
19. `u`
20. `v`
21. `Variance.R`
22. `Variance.G`
23. `Variance.B`
24. `RelativeVariance.R`
25. `RelativeVariance.G`
26. `RelativeVariance.B`

## Metadata Sidecar Contract

Each EXR file must have a JSON sidecar with these fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `case_id` | string | validation or shot identifier |
| `frame_index` | integer | frame number |
| `film_type` | string | `spectral` or `spectralgbuffer` |
| `nbuckets` | integer | expected `31` |
| `lambdamin_nm` | number | expected `395` |
| `lambdamax_nm` | number | expected `705` |
| `bucket_centers_nm` | array | `31` entries from `400` to `700` |
| `integrator` | string | e.g. `volpath` |
| `sampler` | string | e.g. `sobol` |
| `pixelsamples` | integer | scene sample count |
| `seed` | integer or null | render seed when controllable |
| `source_manifest_paths` | array | SpectralAsset manifests used for the shot |
| `source_curve_paths` | array | source `NPZ` paths used for the shot |
| `converted_mesh_paths` | array | exported `PLY` inputs |
| `converted_spectrum_paths` | array | exported `.spd` inputs |
| `scenario_id` | string | SpectralAsset scenario ID |
| `camera_profile_ref` | string | selected SpectralAsset camera profile |
| `output_exr` | string | absolute EXR output path written by the run |
| `wavefront` | boolean | `true` when the render used `--wavefront` and variant output routing |
| `native_zarr_output` | string or null | absolute native Zarr path when the fork-side writer was enabled |
| `notes` | string | freeform implementation note if needed |

## Float Precision Policy

- Quantitative render outputs must default to float32.
- `savefp16=false` is mandatory for MVP spectral outputs.
- FP16 previews are allowed only as explicitly labeled non-quantitative derivatives.

## Zarr Target Layout

The array contract is shared by both implemented writer paths:

| Item | Decision |
| --- | --- |
| Array shape | `(Frame, Y, X, Lambda)` |
| Dtype | `float32` |
| Lambda length | `31` |
| Chunk shape | `(1,256,256,31)` |
| Baseline storage location | `outputs/zarr/<case_id>.zarr` |
| Optional native storage location | `outputs/zarr-native/<case_id>.zarr` |
| Lambda metadata | store explicit `bucket_centers_nm=[400,410,...,700]` |

Writer variants:

| Path | Status | Notes |
| --- | --- | --- |
| `tools/export_exr_to_zarr.py` | baseline | covers the full current metadata set and remains the default dataset export path |
| native PBRT writer via `writezarr=true` | optional | lives in the local fork, writes the spectral cube directly during render, inherits the shared provenance attrs during artifact refresh, and is now validated on representative parity and `ns8` comparison variants |

Current verified exports:

- post-process coverage: `32` stores under `outputs/zarr/`
- native coverage: `16` stores under `outputs/zarr-native/`
- representative post-process exports:
  - `outputs/zarr/V3_road_asphalt_dry_clear_noon.zarr`
  - `outputs/zarr/V6_signal_vehicle_red_urban_night_spectralgbuffer_wavefront.zarr`
- representative native exports:
  - `outputs/zarr-native/V1_flat_white_patch_nativezarr.zarr`
  - `outputs/zarr-native/V3_road_asphalt_dry_clear_noon_nativezarr_wavefront.zarr`
  - `outputs/zarr-native/V3_road_asphalt_dry_clear_noon_spectralgbuffer_nativezarr_wavefront.zarr`
  - `outputs/zarr-native/V3_road_asphalt_dry_clear_noon_ns8_nativezarr.zarr`
  - `outputs/zarr-native/V3_road_asphalt_dry_clear_noon_spectralgbuffer_ns8_nativezarr.zarr`
  - `outputs/zarr-native/V5_sign_stop_clear_noon_ns8_nativezarr.zarr`
  - `outputs/zarr-native/V6_signal_vehicle_red_urban_night_spectralgbuffer_ns8_nativezarr.zarr`
  - `outputs/zarr-native/V3_road_asphalt_dry_clear_noon_nativezarrzlib.zarr`
  - `outputs/zarr-native/V6_signal_vehicle_red_urban_night_spectralgbuffer_nativezarrzlib.zarr`
  - `outputs/zarr-native/V5_sign_stop_clear_noon_ns8_nativezarrzlib.zarr`
- the rerendered native validation stores are readable through Python `zarr` and match the corresponding post-process stores with `max_abs_diff=0.0`
- the current native validation stores carry the same shared provenance keys as their post-process counterparts, with native-only extras such as `zarr_writer`, `source_image_filename`, `spectral_channel_names`, and render-time header fields retained
- artifact refresh now waits for expected EXR/native-Zarr visibility and excludes incomplete metadata from matrix/export summaries until the files exist
- `outputs/validation/zarr-path-benchmark.{json,md}` now records the current operational comparison: post-process export is `0.24s` median across `16` paired variants, native is faster on `4/16` pairs, and native total storage is substantially larger, so post-process remains the default dataset export path
- `outputs/validation/zarr-path-benchmark-libdeflate-pilot.{json,md}` now records a `3`-pair compressed-native pilot: `zlib` level `1` narrows median total storage to `95.20 MiB` versus `92.01 MiB` baseline, but median end-to-end time remains `113.58s` versus `52.86s`

Native-writer scope note:

- the current fork-side writer can emit uncompressed or `zlib`-compressed Zarr v2 chunks; new pilot renders use `compressor={"id":"zlib","level":1}`, while post-process stores continue to use Blosc LZ4
- when `Film "spectralgbuffer"` writes native Zarr, the store contains only the `31` spectral bands, not the auxiliary G-buffer channels

## Naming Rules

- Use validation case IDs for anchor scenes: `V1` through `V8`.
- Use descriptive shot names for later production renders.
- Keep source IDs unchanged in metadata.
- Do not collapse dry and wet variants into one output identifier.
- Route parity renders into a sibling output directory with `_wavefront` suffix rather than overwriting the CPU baseline.

## Deferred Output Items

- per-band uncertainty arrays
- derived RGB-only preview export contract
- revisiting whether native Zarr should replace the post-process dataset path before its current size and write-cost profile changes
- dataset sharding or multi-part EXR strategy

## Output Acceptance Criteria

- EXR channel count and order match this document.
- Metadata sidecar exists for every EXR output.
- Sidecar bucket centers match the film preset.
- No quantitative output is written with FP16 enabled.
- Native Zarr stores, when requested, are readable with standard Python `zarr` and match the post-process spectral cube for the same render.
- Native Zarr stores, when requested, inherit the shared provenance keys from the metadata sidecar while retaining native-only render attrs.
