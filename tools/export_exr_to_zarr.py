#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import OpenEXR
import numpy as np
import zarr


def load_metadata(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def spectral_channel_name(center_nm: float) -> str:
    return "S0." + f"{center_nm:.3f}nm".replace(".", ",")


def read_spectral_frame(exr_path: Path, bucket_centers_nm: list[float]) -> np.ndarray:
    exr = OpenEXR.File(str(exr_path))
    channels = exr.channels()
    planes = []
    for center_nm in bucket_centers_nm:
        channel_name = spectral_channel_name(center_nm)
        channel = channels.get(channel_name)
        if channel is None:
            raise KeyError(f"{exr_path}: missing spectral channel {channel_name}")
        planes.append(np.asarray(channel.pixels, dtype=np.float32))
    return np.stack(planes, axis=-1)


def validate_metadata_sequence(items: list[dict[str, Any]]) -> None:
    if not items:
        raise ValueError("at least one metadata file is required")

    ref = items[0]
    required_equal = [
        "case_id",
        "film_type",
        "nbuckets",
        "lambdamin_nm",
        "lambdamax_nm",
        "bucket_centers_nm",
        "scenario_id",
        "camera_profile_ref",
    ]
    for item in items[1:]:
        for key in required_equal:
            if item.get(key) != ref.get(key):
                raise ValueError(f"inconsistent metadata field {key!r} across frames")


def build_attrs(
    items: list[dict[str, Any]],
    metadata_paths: list[Path],
    chunk_shape: list[int],
) -> dict[str, Any]:
    first = items[0]
    return {
        "layout": "Frame,Y,X,Lambda",
        "dtype": "float32",
        "case_id": first["case_id"],
        "film_type": first["film_type"],
        "nbuckets": first["nbuckets"],
        "lambdamin_nm": first["lambdamin_nm"],
        "lambdamax_nm": first["lambdamax_nm"],
        "bucket_centers_nm": first["bucket_centers_nm"],
        "integrator": first.get("integrator"),
        "sampler": first.get("sampler"),
        "pixelsamples": first.get("pixelsamples"),
        "seed": first.get("seed"),
        "nspectrum_samples": first.get("nspectrum_samples", 4),
        "scenario_id": first["scenario_id"],
        "camera_profile_ref": first.get("camera_profile_ref"),
        "frame_indices": [item["frame_index"] for item in items],
        "source_metadata_files": [str(path) for path in metadata_paths],
        "source_exr_files": [item["output_exr"] for item in items],
        "source_manifest_paths": first.get("source_manifest_paths", []),
        "source_curve_paths": first.get("source_curve_paths", []),
        "converted_mesh_paths": first.get("converted_mesh_paths", []),
        "converted_spectrum_paths": first.get("converted_spectrum_paths", []),
        "native_zarr_output": first.get("native_zarr_output"),
        "wavefront": first.get("wavefront", False),
        "notes": first.get("notes"),
        "chunk_shape": chunk_shape,
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def write_zarr(metadata_paths: list[Path], output_path: Path, overwrite: bool) -> Path:
    items = [load_metadata(path) for path in metadata_paths]
    items.sort(key=lambda item: item["frame_index"])
    validate_metadata_sequence(items)

    bucket_centers_nm = list(items[0]["bucket_centers_nm"])
    frames = []
    for item in items:
        frame = read_spectral_frame(Path(item["output_exr"]), bucket_centers_nm)
        frames.append(frame)

    data = np.stack(frames, axis=0).astype(np.float32, copy=False)
    mode = "w" if overwrite else "w-"
    array = zarr.open(
        str(output_path),
        mode=mode,
        shape=data.shape,
        chunks=(1, 256, 256, len(bucket_centers_nm)),
        dtype="f4",
    )
    array[:] = data
    array.attrs.update({"zarr_writer": "postprocess"})
    array.attrs.update(
        build_attrs(
            items,
            metadata_paths,
            [1, 256, 256, len(bucket_centers_nm)],
        )
    )
    return output_path


def resolve_default_output(repo_root: Path, metadata_path: Path) -> Path:
    case_dir = metadata_path.parent.name
    return repo_root / "outputs" / "zarr" / f"{case_dir}.zarr"


def export_metadata_to_default_zarr(
    repo_root: Path,
    metadata_path: Path,
    overwrite: bool = True,
) -> Path | None:
    item = load_metadata(metadata_path)
    exr_path = Path(item["output_exr"])
    if not exr_path.exists():
        return None
    output_path = resolve_default_output(repo_root, metadata_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    return write_zarr([metadata_path], output_path, overwrite)


def sync_metadata_to_native_zarr(metadata_path: Path) -> Path | None:
    item = load_metadata(metadata_path)
    native_zarr_output = item.get("native_zarr_output")
    if not native_zarr_output:
        return None

    native_zarr_path = Path(native_zarr_output)
    zattrs_path = native_zarr_path / ".zattrs"
    if not zattrs_path.exists():
        return None

    attrs = load_metadata(zattrs_path)
    chunk_shape = list(attrs.get("chunk_shape", [1, 256, 256, item["nbuckets"]]))
    merged_attrs = dict(attrs)
    merged_attrs.update(build_attrs([item], [metadata_path], chunk_shape))
    merged_attrs["metadata_provenance_merged"] = True
    merged_attrs["metadata_provenance_source"] = "metadata_sidecar"
    write_json(zattrs_path, merged_attrs)
    return native_zarr_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export spectral EXR channels into the documented Zarr layout."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        nargs="+",
        required=True,
        help="One or more metadata JSON sidecars describing the EXR frames to export.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output Zarr path. Defaults to outputs/zarr/<metadata_dir>.zarr",
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    metadata_paths = [path.resolve() for path in args.metadata]
    output_path = (
        args.output.resolve()
        if args.output
        else resolve_default_output(repo_root, metadata_paths[0])
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_zarr(metadata_paths, output_path, args.overwrite)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
