# SpectralAsset Bridge Specification

## Purpose

This document defines the exact contract for converting SpectralAsset files into PBRT-ready inputs. SpectralAsset remains the upstream source of truth; this repo defines how those files become `PLY`, `.spd`, and `.pbrt` assets for rendering.

## Source Contract Summary

| SpectralAsset source | Role | PBRT-facing output |
| --- | --- | --- |
| `canonical/manifests/*.asset_manifest.json` | asset identity, materials, states, export paths | conversion manifest entries and scene assembly input |
| `canonical/materials/*.spectral_material.json` | material type and curve bindings | material-to-spectrum binding rules |
| `canonical/emissive/*.emissive_profile.json` | state-driven SPD mapping | emitting mesh state selection |
| `canonical/scenarios/*.scenario_profile.json` | illuminant and surface overrides | scene preset selection |
| `canonical/camera/*.camera_profile.json` | SRF metadata | post-process weighting only |
| `exports/gltf/*.glb` | preferred geometry source | `PLY` mesh assets |
| `exports/usd/*.usdc` or `canonical/geometry/usd/*.usda` | geometry fallback | `PLY` mesh assets when `GLB` path is insufficient |
| `canonical/spectra/*.npz` | numeric spectral curves | PBRT text `.spd` files |

## Asset Manifest Mapping

Use the SpectralAsset manifest as the entry point for every asset conversion.

| Manifest field | Meaning | PBRT bridge use |
| --- | --- | --- |
| `id` | stable asset ID | directory and scene identifier |
| `family` | asset family | scene-template selection and render grouping |
| `semantic_class` | semantic meaning | scenario override and validation labeling |
| `lods` | available mesh scopes | pick `LOD0` for anchor scenes, reserve lower LODs for later |
| `materials` | linked material IDs | resolve material JSON and spectra |
| `states` | optional state map | bind emissive profiles and active states |
| `export_targets.gltf_binary` | preferred mesh source | first-choice geometry input |
| `export_targets.usd_binary` / `usd_ascii` | geometry fallback | alternate conversion input |

## Material, Emissive, Scenario, and Camera Mapping

### Materials

- Read `material_type`, `quantity_type`, and `source_curve_refs`.
- Resolve the primary curve into a `.spd` file under `assets/spectra/`.
- Use the material ID as the output basename.
- Preserve the source path and curve ID in the conversion manifest.

Examples:

- `mat_asphalt_dry` -> `canonical/materials/mat_asphalt_dry.spectral_material.json`
- `mat_asphalt_wet` -> `canonical/materials/mat_asphalt_wet.spectral_material.json`

### Emissive Profiles

- Read `state_map` and `spd_ref`.
- Choose the desired state from the asset manifest.
- Export the referenced SPD to `assets/spectra/`.
- Bind only the emitting mesh section for that state in the PBRT scene.

Example:

- `signal_vehicle_vertical_3_aspect` state `active_red`
- uses `emissive_vehicle_standard`
- resolves to `canonical/spectra/spd_signal_red_vendor_ref.npz`

### Scenario Profiles

- Use `illuminant_ref` as the lighting spectrum source.
- Apply `surface_state_overrides` when selecting dry/wet asset variants.
- Keep `camera_profile_ref` only for the metadata sidecar and post-process stage.

Examples:

- `scenario_clear_noon` -> `illuminant_am1_5_global_tilt.npz`
- `scenario_wet_dusk` -> `illuminant_wet_dusk_mix.npz` and `road.asphalt=road_asphalt_wet`
- `scenario_urban_night` -> `illuminant_urban_night_mix.npz`

### Camera Profiles

- Do not convert camera profiles into PBRT inputs for MVP.
- Record the selected camera profile in metadata.
- Use the effective SRF curves only in post-process after the spectral render.

The active SpectralAsset camera profile is `canonical/camera/camera_reference_rgb_nir_v3.camera_profile.json`, but the NIR branch is out of scope for the first implementation pass.

## Geometry Conversion Contract

### Source Selection

1. Prefer `export_targets.gltf_binary`.
2. Use `USD` only when `GLB` import fails or loses required part separation.
3. Always start from the manifest-defined export target rather than filename guessing.

### Output Rules

- Output path: `assets/meshes/<asset_id>/LOD0/<part_name>.ply`
- Use `LOD0` for all validation anchors.
- Bake node transforms into vertex positions during export.
- Preserve metric scale from SpectralAsset.
- If an importer applies an axis conversion, bake it once during export and do not duplicate it in the PBRT scene.
- Split emissive submeshes into separate `PLY` files when the active state needs selective emission.

### Tooling Assumption

The first implementation may use Blender or an Assimp-based converter, but the conversion manifest must be deterministic regardless of tool choice.

## Spectrum Conversion Contract

### Export Rules

- Input: `canonical/spectra/*.npz`
- Required arrays: `wavelength_nm`, `values`
- Output: PBRT text spectrum at `360..830 nm`, inclusive, `1 nm` step
- Interpolation: linear
- Values outside the source wavelength range: `0`
- Negative values after interpolation: clamp to `0`
- Output format: one `"<wavelength> <value>"` pair per line

### Output Naming

- Output path: `assets/spectra/<curve_id>.spd`
- Use `curve_id` from the source JSON where available
- When a scenario spectrum is referenced directly, use the input basename

Examples:

- `mat_asphalt_dry_reflectance.npz` -> `assets/spectra/mat_asphalt_dry_reflectance.spd`
- `spd_signal_red_vendor_ref.npz` -> `assets/spectra/spd_signal_red_vendor_ref.spd`
- `illuminant_am1_5_global_tilt.npz` -> `assets/spectra/illuminant_am1_5_global_tilt.spd`

## Naming and Path Rules

- Keep SpectralAsset IDs unchanged in output filenames.
- Do not invent alias IDs for assets, materials, or scenarios.
- Store one conversion manifest at `assets/manifests/conversion_manifest.json`.
- Each conversion manifest entry must record:
  - source file path
  - output file path
  - source asset or curve ID
  - selected scenario ID, if applicable
  - active state key, if applicable

## Sample Walkthroughs

### V3: Dry Asphalt Under Clear Noon

- Manifest: `canonical/manifests/road_asphalt_dry.asset_manifest.json`
- Geometry source: `exports/gltf/road_asphalt_dry.glb`
- Material: `canonical/materials/mat_asphalt_dry.spectral_material.json`
- Reflectance curve: `canonical/spectra/mat_asphalt_dry_reflectance.npz`
- Scenario: `canonical/scenarios/scenario_clear_noon.scenario_profile.json`
- Illuminant: `canonical/spectra/illuminant_am1_5_global_tilt.npz`

### V4: Wet Asphalt Under Wet Dusk

- Manifest: `canonical/manifests/road_asphalt_wet.asset_manifest.json`
- Geometry source: `exports/gltf/road_asphalt_wet.glb`
- Material: `canonical/materials/mat_asphalt_wet.spectral_material.json`
- Curves:
  - `canonical/spectra/mat_asphalt_wet_reflectance.npz`
  - `canonical/spectra/mat_wet_overlay_transmittance.npz`
- Scenario: `canonical/scenarios/scenario_wet_dusk.scenario_profile.json`

### V5: Stop Sign Under Clear Noon

- Manifest: `canonical/manifests/sign_stop.asset_manifest.json`
- Geometry source: `exports/gltf/sign_stop.glb`
- Materials:
  - `mat_metal_galvanized`
  - `mat_sign_stop_red`
  - `mat_sign_white`
- Scenario: `canonical/scenarios/scenario_clear_noon.scenario_profile.json`

### V6: Vehicle Signal Red State at Urban Night

- Manifest: `canonical/manifests/signal_vehicle_vertical_3_aspect.asset_manifest.json`
- Geometry source: `exports/gltf/signal_vehicle_vertical_3_aspect.glb`
- Active state: `active_red`
- Emissive profile: `canonical/emissive/emissive_vehicle_standard.emissive_profile.json`
- Emission curve: `canonical/spectra/spd_signal_red_vendor_ref.npz`
- Scenario: `canonical/scenarios/scenario_urban_night.scenario_profile.json`

## Bridge Acceptance Criteria

- Every anchor scene in [validation-checklist.md](validation-checklist.md) resolves to real SpectralAsset source files.
- Every exported `.spd` file is traceable to one `NPZ` source and one output path.
- Every generated `PLY` file is traceable to one manifest ID, one source geometry path, and one chosen LOD.
- The bridge never bypasses the manifest, material, emissive, or scenario JSON contracts.
