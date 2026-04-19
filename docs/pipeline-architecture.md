# Pipeline Architecture

## Summary

The pipeline is organized around one principle: keep SpectralAsset as the upstream asset contract and keep PBRT as the renderer, with a thin conversion layer between them. The MVP uses stock `SpectralFilm`; the local fork now also includes a smoke-tested `spectralgbuffer` film for combined spectral and G-buffer outputs and an optional native spectral Zarr writer.

## End-to-End Flow

```mermaid
flowchart LR
    A["SpectralAsset manifests, materials, emissive profiles, scenarios, camera profiles"] --> B["Conversion layer"]
    A2["SpectralAsset GLB/USD geometry"] --> B
    A3["SpectralAsset NPZ spectra"] --> B
    B --> C["PBRT-ready assets"]
    C --> D["PBRT scene assembly"]
    D --> E["PBRT stock SpectralFilm MVP"]
    D --> J["Local spectralgbuffer film"]
    E --> F["EXR + metadata sidecar"]
    E --> G["Validation and parity checks"]
    E --> H["Post-process Zarr writer"]
    E --> I["Native PBRT Zarr writer (optional)"]
    J --> F
    J --> G
    J --> H
    J --> I
```

## Pipeline Stages

| Stage | Input | Output | Notes |
| --- | --- | --- | --- |
| `S1` Asset selection | SpectralAsset manifests and scenario profiles | chosen asset set and scenario bundle | start from manifest IDs and scenario IDs, not raw files |
| `S2` Geometry conversion | `exports/gltf/*.glb` or `exports/usd/*.usdc` | `assets/meshes/**/*.ply` | prefer `GLB` first, fall back to `USD` only when needed |
| `S3` Spectrum conversion | `canonical/spectra/*.npz` | `assets/spectra/*.spd` | export to PBRT text spectra over `360..830 nm` |
| `S4` Scene assembly | converted meshes, spectra, scenario selections | `scenes/generated/*.pbrt` | scene files reference PBRT-ready assets only |
| `S5` Render | PBRT stock `Film "spectral"` | EXR spectral image | first milestone is EXR only |
| `S6` Validation | renders plus expected source mappings | pass/fail checks | use the anchor cases in [validation-checklist.md](validation-checklist.md) |
| `S7` Production hardening | stock MVP outputs | `spectralgbuffer` outputs and Zarr exports | `spectralgbuffer` is implemented in the local fork; post-process Zarr is the default dataset path; native Zarr is validated across the full primary anchor set plus representative parity and `ns8` comparison variants, with merged provenance attrs |

## Directory Layout

```text
assets/
  meshes/
    road_asphalt_dry/
    road_asphalt_wet/
    sign_stop/
    signal_vehicle_vertical_3_aspect/
  spectra/
    mat_asphalt_dry_reflectance.spd
    mat_asphalt_wet_reflectance.spd
    spd_signal_red_vendor_ref.spd
    illuminant_am1_5_global_tilt.spd
  manifests/
    conversion_manifest.json
scenes/
  anchors/
    V1_flat_patch.pbrt
    V2_narrow_band_emitter.pbrt
    V3_road_asphalt_dry_clear_noon.pbrt
    V4_road_asphalt_wet_wet_dusk.pbrt
    V5_sign_stop_clear_noon.pbrt
    V6_signal_vehicle_red_urban_night.pbrt
outputs/
  exr/
  metadata/
  zarr/
  zarr-native/
```

## MVP Versus Production

| Area | MVP | Production target |
| --- | --- | --- |
| Film | stock `Film "spectral"` | custom `Film "spectralgbuffer"` |
| Output | EXR + JSON sidecar | EXR + JSON sidecar + post-process Zarr, with optional native Zarr from the local fork |
| Channels | `R,G,B` plus `31` spectral bands | spectral bands plus G-buffer channels |
| Camera handling | SRF weighting in post-process only | optional later sensor integration, still not in first phase |
| Integrator changes | none expected | minimal, only parity or registration changes if required |
| Validation | CPU spectral render plus wavefront parity check | add broader regression set and dataset-facing checks |

## Deferred Items

- NIR rendering beyond `830 nm`
- making native Zarr the default dataset path before the current representative parity/comparison coverage has been operationally benchmarked
- direct camera SRF integration inside PBRT
- GPU-first optimization work
- full material provenance propagation into OpenMATERIAL or other registry formats

## Architectural Rule

When a decision can live in the conversion layer instead of the PBRT fork, keep it in the conversion layer. The PBRT fork is reserved for render-time behavior that cannot be expressed through converted assets or scene files.
