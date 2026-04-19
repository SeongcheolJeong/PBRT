#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any

HEADER_PATTERNS = {
    "film_type": re.compile(r'Film\s+"([^"]+)"'),
    "integrator": re.compile(r'Integrator\s+"([^"]+)"'),
    "sampler": re.compile(r'Sampler\s+"([^"]+)"'),
    "pixelsamples": re.compile(r'"integer pixelsamples"\s+\[(\d+)\]'),
    "seed": re.compile(r'"integer seed"\s+\[(\d+)\]'),
    "nbuckets": re.compile(r'"integer nbuckets"\s+\[(\d+)\]'),
    "lambdamin_nm": re.compile(r'"float lambdamin"\s+\[(\d+(?:\.\d+)?)\]'),
    "lambdamax_nm": re.compile(r'"float lambdamax"\s+\[(\d+(?:\.\d+)?)\]'),
}


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def parse_scene_header_text(text: str) -> dict[str, Any]:
    parsed: dict[str, Any] = {}
    for key, pattern in HEADER_PATTERNS.items():
        match = pattern.search(text)
        if not match:
            parsed[key] = None
            continue
        value = match.group(1)
        if key in {"pixelsamples", "seed", "nbuckets"}:
            parsed[key] = int(value)
        elif key in {"lambdamin_nm", "lambdamax_nm"}:
            parsed[key] = float(value)
        else:
            parsed[key] = value
    return parsed


def parse_scene_header(scene_path: Path) -> dict[str, Any]:
    return parse_scene_header_text(scene_path.read_text(encoding="utf-8"))


def dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        deduped.append(item)
    return deduped


def resolve_curve_export(item: str, exports: list[dict[str, Any]]) -> dict[str, Any] | None:
    if item.startswith("generated:"):
        curve_id = item.split(":", 1)[1]
        return next((entry for entry in exports if entry.get("curve_id") == curve_id), None)

    item_path = Path(item)
    item_stem = item_path.stem

    if item.endswith(".npz"):
        for entry in exports:
            source_path = entry.get("source_path")
            if not source_path:
                continue
            source_ref = Path(source_path)
            if source_path == item or source_ref.as_posix().endswith(item) or source_ref.stem == item_stem:
                return entry
        return None

    return next(
        (
            entry
            for entry in exports
            if entry.get("curve_id") == item
            or Path(entry.get("output_path", "")).stem == item
            or Path(entry.get("source_path", "")).stem == item
        ),
        None,
    )


def resolve_spectra(case: dict[str, Any], conversion_manifest: dict[str, Any]) -> list[str]:
    exports = conversion_manifest["spectrum_exports"]
    resolved: list[str] = []
    for item in case["source_curve_paths"]:
        match = resolve_curve_export(item, exports)
        if match:
            resolved.append(match["output_path"])
    return dedupe_preserve_order(resolved)


def resolve_meshes(case: dict[str, Any], conversion_manifest: dict[str, Any]) -> list[str]:
    manifest_paths = set(case["source_manifest_paths"])
    meshes: list[str] = []
    for asset in conversion_manifest["mesh_exports"]:
        if asset["source_manifest_path"] in manifest_paths:
            meshes.extend(part["output_path"] for part in asset["parts"])
    return meshes


def output_path_for_variant(base_output_exr: Path, wavefront: bool) -> Path:
    if not wavefront:
        return base_output_exr
    return base_output_exr.parent.parent / f"{base_output_exr.parent.name}_wavefront" / base_output_exr.name


def append_variant_suffix(base_output_exr: Path, suffix: str) -> Path:
    return base_output_exr.parent.parent / f"{base_output_exr.parent.name}_{suffix}" / base_output_exr.name


def scene_with_overrides(scene_path: Path, output_exr: Path, film_name: str | None) -> str:
    return scene_with_outputs(scene_path, output_exr, film_name, None)


def scene_with_outputs(
    scene_path: Path,
    output_exr: Path,
    film_name: str | None,
    native_zarr_output: Path | None,
) -> str:
    scene_text = scene_path.read_text(encoding="utf-8")
    scene_text = re.sub(
        r'("string filename"\s+)"[^"]+"',
        lambda match: f'{match.group(1)}"{output_exr}"',
        scene_text,
        count=1,
    )
    if film_name:
        scene_text = re.sub(r'Film\s+"[^"]+"', f'Film "{film_name}"', scene_text, count=1)
    if native_zarr_output:
        scene_text = re.sub(
            r'(Film\s+"[^"]+")',
            lambda match: (
                f'{match.group(1)}\n'
                f'    "bool writezarr" [true]\n'
                f'    "string zarrfilename" "{native_zarr_output}"'
            ),
            scene_text,
            count=1,
        )
    return scene_text


def write_metadata(
    repo_root: Path,
    case_id: str,
    case: dict[str, Any],
    conversion_manifest: dict[str, Any],
    scene_header: dict[str, Any],
    output_exr: Path,
    wavefront: bool,
    nspectrum_samples: int,
    native_zarr_output: Path | None,
) -> Path:
    metadata_path = repo_root / "outputs" / "metadata" / output_exr.parent.name / "000001.metadata.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    nbuckets = scene_header["nbuckets"] or 31
    lambdamin = scene_header["lambdamin_nm"] or 395.0
    lambdamax = scene_header["lambdamax_nm"] or 705.0
    bucket_centers = [
        lambdamin + (i + 0.5) * ((lambdamax - lambdamin) / nbuckets)
        for i in range(nbuckets)
    ]
    payload = {
        "case_id": case_id,
        "frame_index": 1,
        "film_type": scene_header["film_type"],
        "nbuckets": nbuckets,
        "lambdamin_nm": lambdamin,
        "lambdamax_nm": lambdamax,
        "bucket_centers_nm": bucket_centers,
        "integrator": scene_header["integrator"],
        "sampler": scene_header["sampler"],
        "pixelsamples": scene_header["pixelsamples"],
        "seed": scene_header["seed"],
        "nspectrum_samples": nspectrum_samples,
        "source_manifest_paths": case["source_manifest_paths"],
        "source_curve_paths": case["source_curve_paths"],
        "converted_mesh_paths": resolve_meshes(case, conversion_manifest),
        "converted_spectrum_paths": resolve_spectra(case, conversion_manifest),
        "scenario_id": case["scenario_id"],
        "camera_profile_ref": case.get("camera_profile_ref"),
        "output_exr": str(output_exr),
        "native_zarr_output": str(native_zarr_output) if native_zarr_output else None,
        "wavefront": wavefront,
        "notes": case.get("active_state"),
    }
    with metadata_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")
    return metadata_path


def render_case(
    pbrt_binary: Path,
    scene_path: Path,
    scene_text: str,
    output_exr: Path,
    wavefront: bool,
) -> None:
    cmd = [str(pbrt_binary)]
    if wavefront:
        cmd.append("--wavefront")
    effective_scene_path = scene_path.parent / f".{scene_path.stem}.render_tmp.pbrt"
    try:
        effective_scene_path.write_text(scene_text, encoding="utf-8")
        cmd.append(str(effective_scene_path))
        subprocess.run(cmd, check=True)
    finally:
        effective_scene_path.unlink(missing_ok=True)


def wait_for_render_outputs(metadata_path: Path, timeout_seconds: float = 10.0) -> None:
    item = load_json(metadata_path)
    exr_path = Path(item["output_exr"])
    native_zarr_output = item.get("native_zarr_output")
    native_zarr_attrs = (
        Path(native_zarr_output) / ".zattrs" if native_zarr_output else None
    )
    deadline = time.time() + timeout_seconds
    while time.time() <= deadline:
        exr_ready = exr_path.exists()
        native_ready = native_zarr_attrs.exists() if native_zarr_attrs else True
        if exr_ready and native_ready:
            return
        time.sleep(0.25)


def refresh_batch_artifacts(
    repo_root: Path,
    metadata_paths: list[Path],
    refresh_zarr: bool,
    refresh_validation_matrix: bool,
) -> None:
    if refresh_zarr:
        from export_exr_to_zarr import export_metadata_to_default_zarr, sync_metadata_to_native_zarr

        for metadata_path in metadata_paths:
            wait_for_render_outputs(metadata_path)
            export_metadata_to_default_zarr(repo_root, metadata_path, overwrite=True)
            sync_metadata_to_native_zarr(metadata_path)
    if refresh_validation_matrix:
        from build_validation_matrix import write_validation_matrix
        from build_anchor_validation_summary import write_anchor_validation_summary

        matrix_path = write_validation_matrix(
            repo_root,
            repo_root / "outputs" / "validation" / "validation-matrix.json",
        )
        write_anchor_validation_summary(
            repo_root,
            repo_root / "outputs" / "validation" / "anchor-validation-summary.md",
            matrix_path=matrix_path,
        )


def native_zarr_output_path(repo_root: Path, output_exr: Path) -> Path:
    return repo_root / "outputs" / "zarr-native" / f"{output_exr.parent.name}.zarr"


def main() -> int:
    parser = argparse.ArgumentParser(description="Render generated anchor cases and write metadata sidecars.")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument(
        "--pbrt-binary",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "pbrt-fork" / "vendor" / "pbrt-v4" / "build" / "pbrt",
    )
    parser.add_argument("--cases", nargs="*", default=["V1", "V2", "V3", "V4", "V5", "V6"])
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--wavefront", action="store_true")
    parser.add_argument("--film-name")
    parser.add_argument("--variant-suffix")
    parser.add_argument("--nspectrum-samples", type=int, default=4)
    parser.add_argument("--native-zarr", action="store_true")
    parser.add_argument("--skip-zarr-refresh", action="store_true")
    parser.add_argument("--skip-validation-matrix-refresh", action="store_true")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    anchor_cases = load_json(repo_root / "assets" / "manifests" / "anchor_cases.json")["cases"]
    conversion_manifest = load_json(repo_root / "assets" / "manifests" / "conversion_manifest.json")
    written_metadata_paths: list[Path] = []

    for case_id in args.cases:
        case = anchor_cases[case_id]
        scene_path = Path(case["scene_path"])
        output_exr = Path(case["output_exr"])
        if args.film_name and args.film_name != "spectral":
            output_exr = append_variant_suffix(output_exr, args.film_name)
        if args.variant_suffix:
            output_exr = append_variant_suffix(output_exr, args.variant_suffix)
        output_exr = output_path_for_variant(output_exr, args.wavefront)
        output_exr.parent.mkdir(parents=True, exist_ok=True)
        native_zarr_output = (
            native_zarr_output_path(repo_root, output_exr) if args.native_zarr else None
        )
        scene_text = scene_with_outputs(
            scene_path,
            output_exr,
            args.film_name,
            native_zarr_output,
        )
        if not args.skip_render:
            render_case(
                args.pbrt_binary.resolve(),
                scene_path.resolve(),
                scene_text,
                output_exr.resolve(),
                args.wavefront,
            )
        scene_header = parse_scene_header_text(scene_text)
        metadata_path = write_metadata(
            repo_root,
            case_id,
            case,
            conversion_manifest,
            scene_header,
            output_exr,
            args.wavefront,
            args.nspectrum_samples,
            native_zarr_output,
        )
        written_metadata_paths.append(metadata_path)

    refresh_batch_artifacts(
        repo_root,
        written_metadata_paths,
        refresh_zarr=not args.skip_zarr_refresh,
        refresh_validation_matrix=not args.skip_validation_matrix_refresh,
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
