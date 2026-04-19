#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

from export_exr_to_zarr import write_zarr


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def store_size_bytes(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def mib(value: int | float) -> float:
    return float(value) / (1024.0 * 1024.0)


def relative_delta(candidate: float, reference: float) -> float:
    if reference == 0:
        return 0.0
    return candidate / reference - 1.0


def derive_baseline_variant(native_variant: str) -> str:
    return re.sub(r"_nativezarr[a-z0-9]*(?=_|$)", "", native_variant, count=1)


def benchmark_export(metadata_path: Path, temp_root: Path) -> tuple[float, int]:
    output_path = temp_root / f"{metadata_path.parent.name}.zarr"
    if output_path.exists():
        shutil.rmtree(output_path)
    start = time.perf_counter()
    write_zarr([metadata_path], output_path, overwrite=True)
    elapsed = time.perf_counter() - start
    size_bytes = store_size_bytes(output_path)
    return elapsed, size_bytes


def summary_block(records: list[dict[str, Any]]) -> dict[str, Any]:
    native_total = [record["native_end_to_end_seconds"] for record in records]
    baseline_total = [record["baseline_end_to_end_seconds"] for record in records]
    post_export = [record["postprocess_export_seconds"] for record in records]
    native_minus_baseline = [
        record["native_end_to_end_seconds"] - record["baseline_end_to_end_seconds"]
        for record in records
    ]
    return {
        "pair_count": len(records),
        "native_faster_count": sum(delta < 0 for delta in native_minus_baseline),
        "postprocess_faster_count": sum(delta > 0 for delta in native_minus_baseline),
        "equal_count": sum(delta == 0 for delta in native_minus_baseline),
        "median_postprocess_export_seconds": statistics.median(post_export),
        "mean_postprocess_export_seconds": statistics.fmean(post_export),
        "median_baseline_end_to_end_seconds": statistics.median(baseline_total),
        "mean_baseline_end_to_end_seconds": statistics.fmean(baseline_total),
        "median_native_end_to_end_seconds": statistics.median(native_total),
        "mean_native_end_to_end_seconds": statistics.fmean(native_total),
        "median_native_minus_baseline_seconds": statistics.median(native_minus_baseline),
        "mean_native_minus_baseline_seconds": statistics.fmean(native_minus_baseline),
        "median_native_store_mib": statistics.median(
            [record["native_zarr_size_mib"] for record in records]
        ),
        "median_postprocess_store_mib": statistics.median(
            [record["postprocess_zarr_size_mib"] for record in records]
        ),
        "median_native_total_storage_mib": statistics.median(
            [record["native_total_storage_mib"] for record in records]
        ),
        "median_postprocess_total_storage_mib": statistics.median(
            [record["baseline_total_storage_mib"] for record in records]
        ),
    }


def grouped_summary(records: list[dict[str, Any]], key: str) -> dict[str, Any]:
    values = sorted({record[key] for record in records})
    grouped: dict[str, Any] = {}
    for value in values:
        subset = [record for record in records if record[key] == value]
        grouped[str(value)] = summary_block(subset)
    return grouped


def build_markdown_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Zarr Path Benchmark",
        "",
        "## Scope",
        "",
        f"- benchmark date: `{payload['benchmark_date']}`",
        f"- benchmarked pairs: `{payload['summary']['pair_count']}`",
        "- comparison method: baseline render time plus measured post-process export time versus native-Zarr render time",
        "- all export timings are from fresh temporary post-process writes using the baseline EXR and metadata sidecar",
        "",
        "## Summary",
        "",
        f"- native faster count: `{payload['summary']['native_faster_count']}`",
        f"- post-process faster count: `{payload['summary']['postprocess_faster_count']}`",
        f"- median post-process export time: `{payload['summary']['median_postprocess_export_seconds']:.2f}s`",
        f"- median baseline end-to-end time: `{payload['summary']['median_baseline_end_to_end_seconds']:.2f}s`",
        f"- median native end-to-end time: `{payload['summary']['median_native_end_to_end_seconds']:.2f}s`",
        f"- median native minus baseline end-to-end delta: `{payload['summary']['median_native_minus_baseline_seconds']:.2f}s`",
        f"- median post-process total storage: `{payload['summary']['median_postprocess_total_storage_mib']:.2f} MiB`",
        f"- median native total storage: `{payload['summary']['median_native_total_storage_mib']:.2f} MiB`",
        "",
        "## By Film Type",
        "",
        "| Film | Pair count | Native faster | Median export (s) | Median baseline total (s) | Median native total (s) | Median delta (s) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for film_type, block in payload["by_film_type"].items():
        lines.append(
            f"| `{film_type}` | `{block['pair_count']}` | `{block['native_faster_count']}` | "
            f"`{block['median_postprocess_export_seconds']:.2f}` | "
            f"`{block['median_baseline_end_to_end_seconds']:.2f}` | "
            f"`{block['median_native_end_to_end_seconds']:.2f}` | "
            f"`{block['median_native_minus_baseline_seconds']:.2f}` |"
        )

    lines.extend(
        [
            "",
            "## Pair Results",
            "",
            "| Variant | Film | Wavefront | `NSpectrumSamples` | Export (s) | Baseline total (s) | Native total (s) | Native delta (s) | Post Zarr (MiB) | Native Zarr (MiB) |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for record in payload["records"]:
        lines.append(
            f"| `{record['native_variant']}` | `{record['film_type']}` | `{record['wavefront']}` | "
            f"`{record['nspectrum_samples']}` | `{record['postprocess_export_seconds']:.2f}` | "
            f"`{record['baseline_end_to_end_seconds']:.2f}` | `{record['native_end_to_end_seconds']:.2f}` | "
            f"`{record['native_minus_baseline_seconds']:.2f}` | `{record['postprocess_zarr_size_mib']:.2f}` | "
            f"`{record['native_zarr_size_mib']:.2f}` |"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark baseline post-process Zarr export against native-Zarr render variants."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument(
        "--matrix",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "outputs" / "validation" / "validation-matrix.json",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "outputs" / "validation" / "zarr-path-benchmark.json",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "outputs" / "validation" / "zarr-path-benchmark.md",
    )
    parser.add_argument("--variants", nargs="*")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    matrix = load_json(args.matrix.resolve())
    entries = matrix["entries"]
    entries_by_variant = {entry["output_variant"]: entry for entry in entries}

    native_entries = [entry for entry in entries if entry.get("native_zarr_path")]
    if args.variants:
        wanted = set(args.variants)
        native_entries = [entry for entry in native_entries if entry["output_variant"] in wanted]

    records: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="pbrt-zarr-benchmark-", dir=repo_root / "outputs") as temp_dir:
        temp_root = Path(temp_dir)
        for native_entry in native_entries:
            baseline_variant = derive_baseline_variant(native_entry["output_variant"])
            baseline_entry = entries_by_variant.get(baseline_variant)
            if baseline_entry is None:
                raise KeyError(f"missing baseline entry for {native_entry['output_variant']}")

            metadata_path = Path(baseline_entry["metadata_path"])
            export_seconds, temp_zarr_size_bytes = benchmark_export(metadata_path, temp_root)

            baseline_exr_size_bytes = store_size_bytes(Path(baseline_entry["exr_path"]))
            native_exr_size_bytes = store_size_bytes(Path(native_entry["exr_path"]))
            postprocess_zarr_size_bytes = store_size_bytes(Path(baseline_entry["zarr_path"]))
            native_zarr_size_bytes = store_size_bytes(Path(native_entry["native_zarr_path"]))

            baseline_end_to_end = float(baseline_entry["render_time_seconds"]) + export_seconds
            native_end_to_end = float(native_entry["render_time_seconds"])
            records.append(
                {
                    "case_id": native_entry["case_id"],
                    "film_type": native_entry["film_type"],
                    "wavefront": native_entry["wavefront"],
                    "nspectrum_samples": native_entry["nspectrum_samples"],
                    "baseline_variant": baseline_variant,
                    "native_variant": native_entry["output_variant"],
                    "baseline_render_seconds": float(baseline_entry["render_time_seconds"]),
                    "native_render_seconds": float(native_entry["render_time_seconds"]),
                    "postprocess_export_seconds": export_seconds,
                    "baseline_end_to_end_seconds": baseline_end_to_end,
                    "native_end_to_end_seconds": native_end_to_end,
                    "native_minus_baseline_seconds": native_end_to_end - baseline_end_to_end,
                    "native_minus_baseline_relative": relative_delta(
                        native_end_to_end, baseline_end_to_end
                    ),
                    "baseline_exr_size_mib": mib(baseline_exr_size_bytes),
                    "native_exr_size_mib": mib(native_exr_size_bytes),
                    "postprocess_zarr_size_mib": mib(postprocess_zarr_size_bytes),
                    "native_zarr_size_mib": mib(native_zarr_size_bytes),
                    "temp_export_zarr_size_mib": mib(temp_zarr_size_bytes),
                    "baseline_total_storage_mib": mib(
                        baseline_exr_size_bytes + postprocess_zarr_size_bytes
                    ),
                    "native_total_storage_mib": mib(
                        native_exr_size_bytes + native_zarr_size_bytes
                    ),
                }
            )

    records.sort(key=lambda record: record["native_variant"])
    payload = {
        "benchmark_date": time.strftime("%Y-%m-%d"),
        "matrix_path": str(args.matrix.resolve()),
        "summary": summary_block(records),
        "by_film_type": grouped_summary(records, "film_type"),
        "by_wavefront": grouped_summary(records, "wavefront"),
        "by_nspectrum_samples": grouped_summary(records, "nspectrum_samples"),
        "records": records,
    }

    args.output_json.resolve().parent.mkdir(parents=True, exist_ok=True)
    args.output_json.resolve().write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )
    args.output_md.resolve().parent.mkdir(parents=True, exist_ok=True)
    args.output_md.resolve().write_text(build_markdown_report(payload), encoding="utf-8")

    print(args.output_json.resolve())
    print(args.output_md.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
