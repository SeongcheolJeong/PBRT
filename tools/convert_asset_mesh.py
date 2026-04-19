#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_lib import (
    dump_json,
    ensure_dir,
    load_json,
    parse_usd_meshes,
    slugify,
    write_ascii_ply,
)


def resolve_usd_source(manifest: dict, spectralasset_root: Path) -> tuple[Path, str]:
    export_targets = manifest["export_targets"]
    if "usd_ascii" in export_targets:
        return spectralasset_root / export_targets["usd_ascii"], "usd_ascii"
    if "usd_binary" in export_targets:
        return spectralasset_root / export_targets["usd_binary"], "usd_binary"
    raise ValueError(f"Manifest {manifest['id']} does not provide a USD export target")


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert a SpectralAsset USD asset into per-mesh PLY files.")
    parser.add_argument("manifest", type=Path, help="Path to a SpectralAsset asset manifest JSON")
    parser.add_argument("output_root", type=Path, help="Output directory for converted PLY files")
    parser.add_argument("--spectralasset-root", type=Path, required=True)
    parser.add_argument("--lod", default="LOD0")
    parser.add_argument("--write-manifest", type=Path, help="Optional JSON summary output")
    args = parser.parse_args()

    manifest = load_json(args.manifest)
    usd_path, source_kind = resolve_usd_source(manifest, args.spectralasset_root)
    meshes = parse_usd_meshes(usd_path, args.lod)

    asset_root = args.output_root / manifest["id"] / args.lod
    ensure_dir(asset_root)

    parts = []
    for mesh in meshes:
        filename = f"{slugify(mesh.name)}.ply"
        output_path = asset_root / filename
        write_ascii_ply(output_path, mesh)
        parts.append(
            {
                "mesh_name": mesh.name,
                "material_id": mesh.material_id,
                "output_path": str(output_path),
                "vertex_count": len(mesh.points),
                "face_count": len(mesh.face_vertex_counts),
            }
        )

    if args.write_manifest:
        dump_json(
            args.write_manifest,
            {
                "asset_id": manifest["id"],
                "lod": args.lod,
                "source_manifest_path": str(args.manifest),
                "source_geometry_path": str(usd_path),
                "source_geometry_kind": source_kind,
                "parts": parts,
            },
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
