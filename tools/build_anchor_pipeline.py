#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_lib import (
    dump_json,
    ensure_dir,
    flat,
    gaussian,
    interpolate_spectrum,
    load_json,
    load_npz_arrays,
    parse_usd_meshes,
    path_for_scene,
    pbrt_trianglemesh,
    primary_curve_ref,
    slugify,
    write_ascii_ply,
    write_generated_spd,
    write_spd,
)


def _material_definition(material_id: str, spectrum_path: str) -> str:
    return (
        f'MakeNamedMaterial "{material_id}"\n'
        '    "string type" "diffuse"\n'
        f'    "spectrum reflectance" "{spectrum_path}"\n'
    )


def _shape_block(material_id: str, mesh_path: str) -> str:
    return (
        "AttributeBegin\n"
        f'  NamedMaterial "{material_id}"\n'
        f'  Shape "plymesh" "string filename" "{mesh_path}"\n'
        "AttributeEnd\n"
    )


def _scene_header(case_id: str, output_exr: str, xres: int = 1280, yres: int = 720, spp: int = 512, seed: int = 1) -> str:
    return (
        'ColorSpace "srgb"\n'
        f'Sampler "sobol" "integer pixelsamples" [{spp}] "integer seed" [{seed}]\n'
        'Integrator "volpath"\n'
        'Film "spectral"\n'
        f'    "string filename" "{output_exr}"\n'
        f'    "integer xresolution" [{xres}]\n'
        f'    "integer yresolution" [{yres}]\n'
        '    "integer nbuckets" [31]\n'
        '    "float lambdamin" [395]\n'
        '    "float lambdamax" [705]\n'
        '    "bool savefp16" [false]\n'
    )


def _write_scene(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _convert_curve(npz_path: Path, out_path: Path) -> dict:
    arrays = load_npz_arrays(npz_path)
    wavelengths, values = interpolate_spectrum(
        arrays["wavelength_nm"],
        arrays["values"],
        360,
        830,
        1,
    )
    write_spd(out_path, wavelengths, values)
    return {
        "source_path": str(npz_path),
        "output_path": str(out_path),
        "start_nm": 360,
        "end_nm": 830,
        "step_nm": 1,
    }


def _convert_asset(
    manifest_path: Path,
    spectralasset_root: Path,
    meshes_root: Path,
) -> dict:
    manifest = load_json(manifest_path)
    if "usd_ascii" in manifest["export_targets"]:
        geometry_path = spectralasset_root / manifest["export_targets"]["usd_ascii"]
        geometry_kind = "usd_ascii"
    else:
        geometry_path = spectralasset_root / manifest["export_targets"]["usd_binary"]
        geometry_kind = "usd_binary"

    meshes = parse_usd_meshes(geometry_path, "LOD0")
    asset_output_root = meshes_root / manifest["id"] / "LOD0"
    ensure_dir(asset_output_root)
    part_summaries = []
    for mesh in meshes:
        ply_path = asset_output_root / f"{slugify(mesh.name)}.ply"
        write_ascii_ply(ply_path, mesh)
        part_summaries.append(
            {
                "mesh_name": mesh.name,
                "material_id": mesh.material_id,
                "output_path": str(ply_path),
                "face_count": len(mesh.face_vertex_counts),
                "vertex_count": len(mesh.points),
            }
        )
    return {
        "asset_id": manifest["id"],
        "source_manifest_path": str(manifest_path),
        "source_geometry_path": str(geometry_path),
        "source_geometry_kind": geometry_kind,
        "parts": part_summaries,
    }


def _ensure_material_curve(
    material_id: str,
    spectralasset_root: Path,
    spectra_root: Path,
    converted_spectra: dict[str, dict],
) -> tuple[str, dict]:
    material_json = spectralasset_root / "canonical" / "materials" / f"{material_id}.spectral_material.json"
    material = load_json(material_json)
    curve = primary_curve_ref(material)
    curve_id = curve["curve_id"]
    if curve_id not in converted_spectra:
        source_path = spectralasset_root / curve["path"]
        output_path = spectra_root / f"{curve_id}.spd"
        converted_spectra[curve_id] = _convert_curve(source_path, output_path)
        converted_spectra[curve_id]["curve_id"] = curve_id
    return curve_id, material


def build_pipeline(repo_root: Path, spectralasset_root: Path) -> None:
    assets_root = repo_root / "assets"
    meshes_root = assets_root / "meshes"
    spectra_root = assets_root / "spectra"
    manifests_root = assets_root / "manifests"
    scenes_root = repo_root / "scenes" / "anchors"
    outputs_root = repo_root / "outputs"

    for directory in [meshes_root, spectra_root, manifests_root, scenes_root, outputs_root]:
        ensure_dir(directory)

    write_generated_spd(spectra_root / "flat_white_reflectance.spd", flat(1.0))
    write_generated_spd(spectra_root / "flat_unit_illuminant.spd", flat(1.0))
    write_generated_spd(spectra_root / "narrowband_550nm_emission.spd", gaussian(550.0, 5.0))

    converted_spectra = {
        "flat_white_reflectance": {
            "curve_id": "flat_white_reflectance",
            "source_path": "generated",
            "output_path": str(spectra_root / "flat_white_reflectance.spd"),
            "start_nm": 360,
            "end_nm": 830,
            "step_nm": 1,
        },
        "flat_unit_illuminant": {
            "curve_id": "flat_unit_illuminant",
            "source_path": "generated",
            "output_path": str(spectra_root / "flat_unit_illuminant.spd"),
            "start_nm": 360,
            "end_nm": 830,
            "step_nm": 1,
        },
        "narrowband_550nm_emission": {
            "curve_id": "narrowband_550nm_emission",
            "source_path": "generated",
            "output_path": str(spectra_root / "narrowband_550nm_emission.spd"),
            "start_nm": 360,
            "end_nm": 830,
            "step_nm": 1,
        },
    }

    anchor_asset_manifest_paths = {
        "road_asphalt_dry": spectralasset_root / "canonical" / "manifests" / "road_asphalt_dry.asset_manifest.json",
        "road_asphalt_wet": spectralasset_root / "canonical" / "manifests" / "road_asphalt_wet.asset_manifest.json",
        "sign_stop": spectralasset_root / "canonical" / "manifests" / "sign_stop.asset_manifest.json",
        "signal_vehicle_vertical_3_aspect": spectralasset_root / "canonical" / "manifests" / "signal_vehicle_vertical_3_aspect.asset_manifest.json",
    }

    converted_assets = {
        asset_id: _convert_asset(path, spectralasset_root, meshes_root)
        for asset_id, path in anchor_asset_manifest_paths.items()
    }

    clear_noon = load_json(spectralasset_root / "canonical" / "scenarios" / "scenario_clear_noon.scenario_profile.json")
    wet_dusk = load_json(spectralasset_root / "canonical" / "scenarios" / "scenario_wet_dusk.scenario_profile.json")
    urban_night = load_json(spectralasset_root / "canonical" / "scenarios" / "scenario_urban_night.scenario_profile.json")
    emissive_vehicle = load_json(spectralasset_root / "canonical" / "emissive" / "emissive_vehicle_standard.emissive_profile.json")

    for scenario in [clear_noon, wet_dusk, urban_night]:
        illuminant_path = spectralasset_root / scenario["illuminant_ref"]
        illuminant_id = Path(scenario["illuminant_ref"]).stem
        if illuminant_id not in converted_spectra:
            converted_spectra[illuminant_id] = _convert_curve(
                illuminant_path,
                spectra_root / f"{illuminant_id}.spd",
            )
            converted_spectra[illuminant_id]["curve_id"] = illuminant_id

    signal_red_id = Path(emissive_vehicle["spd_ref"]["red"]).stem
    if signal_red_id not in converted_spectra:
        converted_spectra[signal_red_id] = _convert_curve(
            spectralasset_root / emissive_vehicle["spd_ref"]["red"],
            spectra_root / f"{signal_red_id}.spd",
        )
        converted_spectra[signal_red_id]["curve_id"] = signal_red_id

    material_models = {}
    for asset_summary in converted_assets.values():
        for part in asset_summary["parts"]:
            material_id = part["material_id"]
            if material_id not in material_models:
                curve_id, material_json = _ensure_material_curve(
                    material_id,
                    spectralasset_root,
                    spectra_root,
                    converted_spectra,
                )
                material_models[material_id] = {
                    "curve_id": curve_id,
                    "material_type": material_json["material_type"],
                    "quantity_type": material_json["quantity_type"],
                    "source_quality": material_json["source_quality"],
                }

    scenes = {}

    v1_scene = scenes_root / "V1_flat_white_patch.pbrt"
    v1_out = str((outputs_root / "exr" / "V1_flat_white_patch" / "000001.exr").resolve())
    v1_flat = path_for_scene(v1_scene, spectra_root / "flat_unit_illuminant.spd")
    v1_white = path_for_scene(v1_scene, spectra_root / "flat_white_reflectance.spd")
    _write_scene(
        v1_scene,
        (
            _scene_header("V1", v1_out, spp=256, seed=101)
            + 'LookAt 0 1.2 4  0 0 0  0 1 0\n'
            + 'Camera "perspective" "float fov" [35]\n'
            + "WorldBegin\n\n"
            + f'LightSource "infinite" "spectrum L" "{v1_flat}"\n\n'
            + "AttributeBegin\n"
            + f'  Material "diffuse" "spectrum reflectance" "{v1_white}"\n'
            + '  Shape "bilinearmesh"\n'
            + '      "point3 P" [ -1 0 -1   1 0 -1   -1 0 1   1 0 1 ]\n'
            + '      "point2 uv" [ 0 0   1 0   0 1   1 1 ]\n'
            + "AttributeEnd\n"
        ),
    )
    scenes["V1"] = {
        "scene_path": str(v1_scene),
        "output_exr": str((outputs_root / "exr" / "V1_flat_white_patch" / "000001.exr").resolve()),
        "source_manifest_paths": [],
        "source_curve_paths": ["generated:flat_unit_illuminant", "generated:flat_white_reflectance"],
        "scenario_id": "synthetic_flat_calibration",
        "camera_profile_ref": None,
    }

    v2_scene = scenes_root / "V2_narrow_band_emitter.pbrt"
    v2_out = str((outputs_root / "exr" / "V2_narrow_band_emitter" / "000001.exr").resolve())
    v2_emission = path_for_scene(v2_scene, spectra_root / "narrowband_550nm_emission.spd")
    _write_scene(
        v2_scene,
        (
            _scene_header("V2", v2_out, spp=256, seed=102)
            + 'LookAt 0 0.5 4  0 0.5 0  0 1 0\n'
            + 'Camera "perspective" "float fov" [30]\n'
            + "WorldBegin\n\n"
            + "AttributeBegin\n"
            + f'  AreaLightSource "diffuse" "spectrum L" "{v2_emission}" "bool twosided" true\n'
            + '  Shape "bilinearmesh"\n'
            + '      "point3 P" [ -0.5 0 -0.5   0.5 0 -0.5   -0.5 1 0.5   0.5 1 0.5 ]\n'
            + '      "point2 uv" [ 0 0   1 0   0 1   1 1 ]\n'
            + "AttributeEnd\n"
        ),
    )
    scenes["V2"] = {
        "scene_path": str(v2_scene),
        "output_exr": str((outputs_root / "exr" / "V2_narrow_band_emitter" / "000001.exr").resolve()),
        "source_manifest_paths": [],
        "source_curve_paths": ["generated:narrowband_550nm_emission"],
        "scenario_id": "synthetic_narrowband_emitter",
        "camera_profile_ref": None,
    }

    def build_asset_scene(
        case_id: str,
        scene_name: str,
        asset_ids: list[str],
        scenario: dict,
        camera_lookat: str,
        spp: int,
    ) -> dict:
        scene_path = scenes_root / scene_name
        output_exr = str((outputs_root / "exr" / scene_name.replace(".pbrt", "") / "000001.exr").resolve())
        lines = [_scene_header(case_id, output_exr, spp=spp, seed=200 + len(scenes))]
        lines.append(camera_lookat + "\n")
        lines.append('Camera "perspective" "float fov" [40]\n')
        lines.append("WorldBegin\n\n")
        illuminant_id = Path(scenario["illuminant_ref"]).stem
        lines.append(
            f'LightSource "infinite" "spectrum L" "{path_for_scene(scene_path, Path(converted_spectra[illuminant_id]["output_path"]))}"\n\n'
        )

        used_materials = []
        for asset_id in asset_ids:
            for part in converted_assets[asset_id]["parts"]:
                material_id = part["material_id"]
                if material_id not in used_materials:
                    used_materials.append(material_id)
        for material_id in used_materials:
            curve_id = material_models[material_id]["curve_id"]
            lines.append(
                _material_definition(
                    material_id,
                    path_for_scene(scene_path, Path(converted_spectra[curve_id]["output_path"])),
                )
            )
        lines.append("\n")

        for asset_id in asset_ids:
            for part in converted_assets[asset_id]["parts"]:
                lines.append(
                    _shape_block(
                        part["material_id"],
                        path_for_scene(scene_path, Path(part["output_path"])),
                    )
                )
        _write_scene(scene_path, "".join(lines))
        source_curve_paths = [scenario["illuminant_ref"]]
        for material_id in used_materials:
            source_curve_paths.append(material_models[material_id]["curve_id"])
        return {
            "scene_path": str(scene_path),
            "output_exr": str((outputs_root / "exr" / scene_name.replace(".pbrt", "") / "000001.exr").resolve()),
            "source_manifest_paths": [str(anchor_asset_manifest_paths[asset_id]) for asset_id in asset_ids],
            "source_curve_paths": source_curve_paths,
            "scenario_id": scenario["id"],
            "camera_profile_ref": scenario["camera_profile_ref"],
        }

    scenes["V3"] = build_asset_scene(
        "V3",
        "V3_road_asphalt_dry_clear_noon.pbrt",
        ["road_asphalt_dry"],
        clear_noon,
        "LookAt 0 1.5 4  0 0 0  0 1 0",
        512,
    )
    scenes["V4"] = build_asset_scene(
        "V4",
        "V4_road_asphalt_wet_wet_dusk.pbrt",
        ["road_asphalt_wet"],
        wet_dusk,
        "LookAt 0 1.5 4  0 0 0  0 1 0",
        512,
    )
    scenes["V5"] = build_asset_scene(
        "V5",
        "V5_sign_stop_clear_noon.pbrt",
        ["road_asphalt_dry", "sign_stop"],
        clear_noon,
        "LookAt 2.5 1.8 5  0 1.7 0  0 1 0",
        512,
    )

    v6_scene = scenes_root / "V6_signal_vehicle_red_urban_night.pbrt"
    v6_out = str((outputs_root / "exr" / "V6_signal_vehicle_red_urban_night" / "000001.exr").resolve())
    v6_lines = [
        _scene_header("V6", v6_out, spp=512, seed=206),
        'LookAt 2.5 1.8 5  0 1.8 0  0 1 0\n',
        'Camera "perspective" "float fov" [35]\n',
        "WorldBegin\n\n",
        f'LightSource "infinite" "spectrum L" "{path_for_scene(v6_scene, Path(converted_spectra[Path(urban_night["illuminant_ref"]).stem]["output_path"]))}"\n\n',
    ]

    v6_materials = {}
    for material_id in ["mat_signal_housing", "mat_signal_lens_green_off", "mat_signal_lens_yellow_off", "mat_metal_galvanized", "mat_asphalt_dry"]:
        curve_id, _ = _ensure_material_curve(material_id, spectralasset_root, spectra_root, converted_spectra)
        v6_materials[material_id] = curve_id
        v6_lines.append(
            _material_definition(
                material_id,
                path_for_scene(v6_scene, Path(converted_spectra[curve_id]["output_path"])),
            )
        )
    v6_lines.append("\n")

    signal_asset = converted_assets["signal_vehicle_vertical_3_aspect"]
    road_asset = converted_assets["road_asphalt_dry"]
    signal_usda_path = spectralasset_root / "canonical" / "geometry" / "usd" / "signal_vehicle_vertical_3_aspect.usda"
    signal_meshes = {mesh.name: mesh for mesh in parse_usd_meshes(signal_usda_path, "LOD0")}
    red_lens_mesh = signal_meshes["lens_red"]

    for part in road_asset["parts"]:
        v6_lines.append(_shape_block(part["material_id"], path_for_scene(v6_scene, Path(part["output_path"]))))
    for part in signal_asset["parts"]:
        if part["mesh_name"] == "lens_red":
            continue
        v6_lines.append(_shape_block(part["material_id"], path_for_scene(v6_scene, Path(part["output_path"]))))

    v6_lines.append("AttributeBegin\n")
    v6_lines.append(
        f'  AreaLightSource "diffuse" "spectrum L" "{path_for_scene(v6_scene, Path(converted_spectra[signal_red_id]["output_path"]))}" "bool twosided" true\n'
    )
    v6_lines.append('  Material "diffuse" "rgb reflectance" [ 0 0 0 ]\n')
    triangle_body = pbrt_trianglemesh(red_lens_mesh).splitlines()
    for line in triangle_body:
        v6_lines.append(f"  {line}\n")
    v6_lines.append("AttributeEnd\n")

    _write_scene(v6_scene, "".join(v6_lines))
    scenes["V6"] = {
        "scene_path": str(v6_scene),
        "output_exr": str((outputs_root / "exr" / "V6_signal_vehicle_red_urban_night" / "000001.exr").resolve()),
        "source_manifest_paths": [
            str(anchor_asset_manifest_paths["road_asphalt_dry"]),
            str(anchor_asset_manifest_paths["signal_vehicle_vertical_3_aspect"]),
        ],
        "source_curve_paths": [
            urban_night["illuminant_ref"],
            emissive_vehicle["spd_ref"]["red"],
            v6_materials["mat_signal_housing"],
            v6_materials["mat_signal_lens_green_off"],
            v6_materials["mat_signal_lens_yellow_off"],
            v6_materials["mat_metal_galvanized"],
            v6_materials["mat_asphalt_dry"],
        ],
        "scenario_id": urban_night["id"],
        "camera_profile_ref": urban_night["camera_profile_ref"],
        "active_state": "active_red",
    }

    conversion_manifest = {
        "generated_by": "tools/build_anchor_pipeline.py",
        "spectralasset_root": str(spectralasset_root),
        "mesh_exports": list(converted_assets.values()),
        "spectrum_exports": list(converted_spectra.values()),
        "material_models": material_models,
    }
    dump_json(manifests_root / "conversion_manifest.json", conversion_manifest)

    anchor_cases = {
        "generated_by": "tools/build_anchor_pipeline.py",
        "cases": scenes,
    }
    dump_json(manifests_root / "anchor_cases.json", anchor_cases)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate anchor conversion assets and PBRT scene scaffolding.")
    parser.add_argument(
        "--spectralasset-root",
        type=Path,
        default=Path("/Users/seongcheoljeong/Documents/SpectralAsset"),
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    args = parser.parse_args()

    build_pipeline(args.repo_root.resolve(), args.spectralasset_root.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
