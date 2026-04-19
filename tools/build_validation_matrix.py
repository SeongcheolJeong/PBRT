#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import OpenEXR


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def exr_summary(path: Path) -> dict[str, Any]:
    exr = OpenEXR.File(str(path))
    header = exr.header()
    channel_names = sorted(channel.name for channel in header["channels"])
    return {
        "render_time_seconds": float(header.get("renderTimeSeconds", 0.0)),
        "samples_per_pixel": int(header.get("samplesPerPixel", 0)),
        "channel_count": len(channel_names),
        "channel_names": channel_names,
    }


def zarr_path_for(repo_root: Path, metadata_path: Path) -> Path:
    return repo_root / "outputs" / "zarr" / f"{metadata_path.parent.name}.zarr"


def load_native_zarr_attrs(native_zarr_path: Path) -> dict[str, Any]:
    zattrs_path = native_zarr_path / ".zattrs"
    if not zattrs_path.exists():
        return {}
    return load_json(zattrs_path)


def build_entry(repo_root: Path, metadata_path: Path) -> dict[str, Any] | None:
    metadata = load_json(metadata_path)
    exr_path = Path(metadata["output_exr"])
    if not exr_path.exists():
        return None
    zarr_path = zarr_path_for(repo_root, metadata_path)
    native_zarr_path = metadata.get("native_zarr_output")
    native_zarr_attrs = (
        load_native_zarr_attrs(Path(native_zarr_path))
        if native_zarr_path and Path(native_zarr_path).exists()
        else {}
    )
    exr = exr_summary(exr_path)
    return {
        "case_id": metadata["case_id"],
        "output_variant": metadata_path.parent.name,
        "film_type": metadata["film_type"],
        "wavefront": metadata.get("wavefront", False),
        "nspectrum_samples": metadata.get("nspectrum_samples", 4),
        "frame_index": metadata["frame_index"],
        "metadata_path": str(metadata_path),
        "exr_path": str(exr_path),
        "zarr_path": str(zarr_path) if zarr_path.exists() else None,
        "native_zarr_path": native_zarr_path if native_zarr_path and Path(native_zarr_path).exists() else None,
        "native_zarr_provenance_merged": bool(native_zarr_attrs.get("metadata_provenance_merged", False)),
        "render_time_seconds": exr["render_time_seconds"],
        "samples_per_pixel": exr["samples_per_pixel"],
        "channel_count": exr["channel_count"],
        "channel_names": exr["channel_names"],
        "nbuckets": metadata["nbuckets"],
        "scenario_id": metadata["scenario_id"],
        "camera_profile_ref": metadata.get("camera_profile_ref"),
    }


def build_summary(entries: list[dict[str, Any]], incomplete_metadata_paths: list[str]) -> dict[str, Any]:
    film_counts: dict[str, int] = {}
    for entry in entries:
        film_counts[entry["film_type"]] = film_counts.get(entry["film_type"], 0) + 1
    return {
        "entry_count": len(entries),
        "incomplete_metadata_count": len(incomplete_metadata_paths),
        "wavefront_entry_count": sum(1 for entry in entries if entry["wavefront"]),
        "zarr_entry_count": sum(1 for entry in entries if entry["zarr_path"]),
        "native_zarr_entry_count": sum(1 for entry in entries if entry["native_zarr_path"]),
        "native_zarr_provenance_entry_count": sum(
            1 for entry in entries if entry["native_zarr_provenance_merged"]
        ),
        "film_type_counts": film_counts,
        "nspectrum_samples_used": sorted({entry["nspectrum_samples"] for entry in entries}),
    }


def write_validation_matrix(repo_root: Path, output_path: Path) -> Path:
    metadata_paths = sorted((repo_root / "outputs" / "metadata").glob("*/000001.metadata.json"))
    entries: list[dict[str, Any]] = []
    incomplete_metadata_paths: list[str] = []
    for path in metadata_paths:
        entry = build_entry(repo_root, path.resolve())
        if entry is None:
            incomplete_metadata_paths.append(str(path.resolve()))
            continue
        entries.append(entry)
    payload = {
        "repo_root": str(repo_root),
        "summary": build_summary(entries, incomplete_metadata_paths),
        "incomplete_metadata_paths": incomplete_metadata_paths,
        "entries": entries,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a machine-readable summary of current validation outputs.")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "outputs" / "validation" / "validation-matrix.json",
    )
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    output_path = args.output.resolve()
    print(write_validation_matrix(repo_root, output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
