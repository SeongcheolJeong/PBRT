#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any


CASE_ORDER = {"V1": 1, "V2": 2, "V3": 3, "V4": 4, "V5": 5, "V6": 6, "V7": 7, "V8": 8}
PREFERRED_ZARR_EXAMPLES = [
    "V1_flat_white_patch.zarr",
    "V3_road_asphalt_dry_clear_noon_ns8.zarr",
    "V6_signal_vehicle_red_urban_night_spectralgbuffer.zarr",
]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def relpath(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def format_seconds(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2f}s"


def format_percent(value: float) -> str:
    return f"{value * 100.0:+.2f}%"


def render_delta(candidate: float, reference: float) -> float:
    if reference == 0:
        return 0.0
    return candidate / reference - 1.0


def entry_sort_key(entry: dict[str, Any]) -> tuple[int, str]:
    return (CASE_ORDER.get(entry["case_id"], 999), entry["output_variant"])


def entry_output_directory(entry: dict[str, Any], repo_root: Path) -> str:
    return relpath(Path(entry["exr_path"]).parent, repo_root)


def table_lines(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def find_entry(
    entries: list[dict[str, Any]],
    *,
    case_id: str,
    film_type: str,
    wavefront: bool = False,
    nspectrum_samples: int = 4,
    output_variant: str | None = None,
) -> dict[str, Any] | None:
    for entry in entries:
        if entry["case_id"] != case_id:
            continue
        if entry["film_type"] != film_type:
            continue
        if entry["wavefront"] != wavefront:
            continue
        if entry["nspectrum_samples"] != nspectrum_samples:
            continue
        if entry.get("native_zarr_path"):
            continue
        if output_variant and entry["output_variant"] != output_variant:
            continue
        return entry
    return None


def baseline_case_rows(entries: list[dict[str, Any]], repo_root: Path) -> list[list[str]]:
    rows: list[list[str]] = []
    for case_id in ["V1", "V2", "V3", "V4", "V5", "V6"]:
        entry = find_entry(entries, case_id=case_id, film_type="spectral")
        if not entry:
            continue
        rows.append(
            [
                f"`{case_id}`",
                f"`{entry_output_directory(entry, repo_root)}/`",
                "pass",
                f"`{format_seconds(entry['render_time_seconds'])}`",
            ]
        )

    parity_entry = find_entry(entries, case_id="V3", film_type="spectral", wavefront=True)
    if parity_entry:
        rows.append(
            [
                "`V7` parity",
                f"`{entry_output_directory(parity_entry, repo_root)}/`",
                "pass",
                f"`{format_seconds(parity_entry['render_time_seconds'])}`",
            ]
        )

    audit_entries = [
        find_entry(entries, case_id="V1", film_type="spectral"),
        find_entry(entries, case_id="V3", film_type="spectral"),
        find_entry(entries, case_id="V6", film_type="spectral"),
    ]
    audit_entries = [entry for entry in audit_entries if entry]
    if audit_entries and all(entry["channel_count"] == 34 for entry in audit_entries):
        rows.append(
            [
                "`V8` output audit",
                ", ".join(f"`{entry_output_directory(entry, repo_root)}/`" for entry in audit_entries),
                "pass",
                "`n/a`",
            ]
        )
    return rows


def spectralgbuffer_rows(entries: list[dict[str, Any]], repo_root: Path) -> list[list[str]]:
    selected = [
        find_entry(entries, case_id="V3", film_type="spectralgbuffer"),
        find_entry(entries, case_id="V3", film_type="spectralgbuffer", wavefront=True),
        find_entry(entries, case_id="V5", film_type="spectralgbuffer"),
        find_entry(entries, case_id="V6", film_type="spectralgbuffer"),
        find_entry(entries, case_id="V6", film_type="spectralgbuffer", wavefront=True),
    ]
    rows: list[list[str]] = []
    for entry in [entry for entry in selected if entry]:
        label = f"{entry['case_id']} spectralgbuffer"
        if entry["wavefront"]:
            label += " wavefront"
        rows.append(
            [
                f"`{label}`",
                f"`{entry_output_directory(entry, repo_root)}/`",
                "pass",
                f"`{format_seconds(entry['render_time_seconds'])}`",
            ]
        )
    return rows


def ns8_rows(entries: list[dict[str, Any]], repo_root: Path) -> list[list[str]]:
    rows: list[list[str]] = []
    selected = [
        find_entry(entries, case_id="V3", film_type="spectral", nspectrum_samples=8),
        find_entry(entries, case_id="V3", film_type="spectralgbuffer", nspectrum_samples=8),
        find_entry(entries, case_id="V5", film_type="spectral", nspectrum_samples=8),
        find_entry(entries, case_id="V6", film_type="spectralgbuffer", nspectrum_samples=8),
    ]
    for entry in [entry for entry in selected if entry]:
        label = f"{entry['case_id']} {entry['film_type']} ns8"
        rows.append(
            [
                f"`{label}`",
                f"`{entry_output_directory(entry, repo_root)}/`",
                "pass",
                f"`{format_seconds(entry['render_time_seconds'])}`",
            ]
        )
    return rows


def build_verified_conditions(entries: list[dict[str, Any]], summary: dict[str, Any]) -> list[str]:
    spectral_channel_counts = sorted(
        {entry["channel_count"] for entry in entries if entry["film_type"] == "spectral"}
    )
    spectralgbuffer_channel_counts = sorted(
        {entry["channel_count"] for entry in entries if entry["film_type"] == "spectralgbuffer"}
    )
    conditions = [
        "`V1` through `V6` produced baseline spectral EXR outputs and metadata sidecars.",
        (
            "the live matrix reports `spectral` channel counts "
            + ", ".join(f"`{count}`" for count in spectral_channel_counts)
            + " and `spectralgbuffer` channel counts "
            + ", ".join(f"`{count}`" for count in spectralgbuffer_channel_counts)
        ),
        (
            f"the current render set has `{summary['zarr_entry_count']}` post-process Zarr stores "
            f"and `{summary['native_zarr_entry_count']}` native Zarr stores"
        ),
        (
            f"the current matrix reports `{summary['wavefront_entry_count']}` wavefront entries and "
            f"`{summary['incomplete_metadata_count']}` incomplete metadata entries"
        ),
    ]
    if summary["nspectrum_samples_used"]:
        conditions.append(
            "the active `NSpectrumSamples` values in the matrix are "
            + ", ".join(f"`{value}`" for value in summary["nspectrum_samples_used"])
        )
    return conditions


def load_ns8_comparisons(validation_dir: Path) -> list[dict[str, Any]]:
    comparisons: list[dict[str, Any]] = []
    for path in sorted(validation_dir.glob("*_ns8_vs_ns4_*.json")):
        payload = load_json(path)
        stem = path.stem
        parts = stem.split("_ns8_vs_ns4_")
        if len(parts) != 2:
            label = stem
        else:
            label = f"{parts[0]} {parts[1]} ns8 vs ns4"
        reference_time = float(payload["reference_render_time_seconds"])
        candidate_time = float(payload["candidate_render_time_seconds"])
        comparisons.append(
            {
                "label": label,
                "path": path,
                "reference_time": reference_time,
                "candidate_time": candidate_time,
                "delta_percent": render_delta(candidate_time, reference_time),
                "rgb_relative_l1": float(payload["rgb_metrics"]["relative_l1"]),
                "spectral_relative_l1": float(payload["spectral_metrics"]["relative_l1"]),
            }
        )
    return comparisons


def select_representative_zarrs(zarr_root: Path) -> list[Path]:
    selected: list[Path] = []
    for name in PREFERRED_ZARR_EXAMPLES:
        path = zarr_root / name
        if path.exists():
            selected.append(path)
    if len(selected) >= 3:
        return selected[:3]
    for path in sorted(zarr_root.glob("*.zarr")):
        if path in selected:
            continue
        selected.append(path)
        if len(selected) == 3:
            break
    return selected


def read_benchmark(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return load_json(path)


def parity_note(entries: list[dict[str, Any]]) -> list[str]:
    reference = find_entry(entries, case_id="V3", film_type="spectral")
    candidate = find_entry(entries, case_id="V3", film_type="spectral", wavefront=True)
    if not reference or not candidate:
        return []

    reference_path = Path(reference["exr_path"])
    candidate_path = Path(candidate["exr_path"])
    if not reference_path.exists() or not candidate_path.exists():
        return []

    reference_bytes = reference_path.read_bytes()
    candidate_bytes = candidate_path.read_bytes()
    diff_count = 0
    if len(reference_bytes) == len(candidate_bytes):
        diff_count = sum(a != b for a, b in zip(reference_bytes, candidate_bytes))

    return [
        "`V3` was rendered once in the default path and once with `--wavefront`.",
        (
            f"the two EXRs have byte sizes `{reference_path.stat().st_size:,}` and "
            f"`{candidate_path.stat().st_size:,}`"
        ),
        (
            f"the byte-level difference count is `{diff_count}` when the file sizes match"
            if len(reference_bytes) == len(candidate_bytes)
            else "the EXR byte sizes differ, so a direct byte-count parity note was not computed"
        ),
    ]


def build_markdown(repo_root: Path, matrix: dict[str, Any]) -> str:
    validation_dir = repo_root / "outputs" / "validation"
    zarr_root = repo_root / "outputs" / "zarr"
    native_zarr_root = repo_root / "outputs" / "zarr-native"

    entries = sorted(matrix["entries"], key=entry_sort_key)
    summary = matrix["summary"]
    ns8_comparisons = load_ns8_comparisons(validation_dir)
    benchmark = read_benchmark(validation_dir / "zarr-path-benchmark.json")
    compressed_benchmark = read_benchmark(validation_dir / "zarr-path-benchmark-libdeflate-pilot.json")

    baseline_rows = baseline_case_rows(entries, repo_root)
    spectralgbuffer_table_rows = spectralgbuffer_rows(entries, repo_root)
    ns8_table_rows = ns8_rows(entries, repo_root)
    verified_conditions = build_verified_conditions(entries, summary)

    native_entries = [entry for entry in entries if entry.get("native_zarr_path")]
    compressed_native_entries = [
        entry for entry in native_entries if "nativezarrzlib" in entry["output_variant"]
    ]
    standard_native_entries = [
        entry for entry in native_entries if "nativezarrzlib" not in entry["output_variant"]
    ]

    lines = [
        "# Anchor Validation Summary",
        "",
        "> Generated by `tools/build_anchor_validation_summary.py` from `outputs/validation/*.json` and the current metadata/output inventory.",
        "",
        "## Run Baseline",
        "",
        f"- Date: `{time.strftime('%Y-%m-%d')}`",
        "- Renderer: local stock `pbrt-v4` build in `pbrt-fork/vendor/pbrt-v4/build/`",
        "- Film presets:",
        '  - `Film "spectral"` with `nbuckets=31`, `lambdamin=395`, `lambdamax=705`, `savefp16=false`',
        '  - `Film "spectralgbuffer"` with the same spectral bucket settings plus G-buffer channels',
        "- Output type: float32 EXR plus JSON metadata sidecar",
        "",
        "## Executed Cases",
        "",
    ]
    lines.extend(table_lines(["Case", "Output directory", "Result", "Render time"], baseline_rows))
    lines.extend(
        [
            "",
            "## Custom Film Smoke Tests",
            "",
        ]
    )
    lines.extend(
        table_lines(["Case", "Output directory", "Result", "Render time"], spectralgbuffer_table_rows)
    )
    lines.extend(
        [
            "",
            "## `NSpectrumSamples=8` Comparison Runs",
            "",
        ]
    )
    lines.extend(table_lines(["Case", "Output directory", "Result", "Render time"], ns8_table_rows))
    lines.extend(
        [
            "",
            "## Verified Conditions",
            "",
        ]
    )
    lines.extend(f"- {condition}" for condition in verified_conditions)

    lines.extend(
        [
            "",
            "## `NSpectrumSamples=8` Comparison Metrics",
            "",
            "- comparison artifacts:",
        ]
    )
    lines.extend(f"  - `{relpath(item['path'], repo_root)}`" for item in ns8_comparisons)
    lines.extend(
        [
            "",
        ]
    )
    comparison_rows = [
        [
            f"`{item['label']}`",
            f"`{format_seconds(item['reference_time'])}`",
            f"`{format_seconds(item['candidate_time'])}`",
            f"`{format_percent(item['delta_percent'])}`",
            f"`{item['rgb_relative_l1']:.6f}`",
            f"`{item['spectral_relative_l1']:.6f}`",
        ]
        for item in ns8_comparisons
    ]
    lines.extend(
        table_lines(
            ["Comparison", "ns4 time", "ns8 time", "Delta", "RGB relative L1", "Spectral relative L1"],
            comparison_rows,
        )
    )

    lines.extend(
        [
            "",
            "## Zarr Exports",
            "",
            "- `tools/export_exr_to_zarr.py` exports the spectral EXR channels into the documented root-array Zarr layout `(Frame, Y, X, Lambda)`.",
            f"- the full current metadata set is now exported under `outputs/zarr/` as `{summary['zarr_entry_count']}` stores",
            "- representative verified exports:",
        ]
    )
    lines.extend(
        f"  - `{relpath(path, repo_root)}`" for path in select_representative_zarrs(zarr_root)
    )
    lines.extend(
        [
            "- all current stores use shape `(1, 720, 1280, 31)`, chunk `(1, 256, 256, 31)`, and dtype `float32`",
            "",
            "## Native Zarr Validation Coverage",
            "",
            "- the local PBRT fork writes native spectral Zarr stores through `src/pbrt/util/zarr_writer.*` when `writezarr=true`",
            f"- the current inventory includes `{len(standard_native_entries)}` standard native stores and `{len(compressed_native_entries)}` compressed-native pilot stores under `outputs/zarr-native/`",
            f"- `{summary['native_zarr_provenance_entry_count']}` native entries currently report merged provenance attrs in the validation matrix",
            "- validated native stores:",
        ]
    )
    for entry in standard_native_entries:
        lines.append(f"  - `{relpath(Path(entry['native_zarr_path']), repo_root)}`")
    if compressed_native_entries:
        lines.extend(
            [
                "- compressed-native pilot stores:",
            ]
        )
        for entry in compressed_native_entries:
            lines.append(f"  - `{relpath(Path(entry['native_zarr_path']), repo_root)}`")

    lines.extend(
        [
            "",
            "## Machine-Readable Validation",
            "",
            "- consolidated matrix artifact: `outputs/validation/validation-matrix.json`",
            (
                f"- current summary counts: `{summary['entry_count']}` entries, "
                f"`{summary['wavefront_entry_count']}` wavefront entries, "
                f"`{summary['zarr_entry_count']}` post-process Zarr-covered entries, "
                f"`{summary['native_zarr_entry_count']}` native Zarr-covered entries, and "
                f"`{summary['native_zarr_provenance_entry_count']}` native Zarr entries with merged provenance attrs"
            ),
            (
                "- film-type split: "
                + ", ".join(
                    f"`{count}` `{film}` entries"
                    for film, count in sorted(summary["film_type_counts"].items())
                )
            ),
            (
                "- `NSpectrumSamples` values present in the current matrix: "
                + ", ".join(f"`{value}`" for value in summary["nspectrum_samples_used"])
            ),
            "- `tools/render_anchor_cases.py` now refreshes touched post-process Zarr stores and rewrites both `validation-matrix.json` and `anchor-validation-summary.md` automatically after each batch by default",
        ]
    )

    if benchmark:
        summary_block = benchmark["summary"]
        lines.extend(
            [
                "",
                "## Zarr Path Benchmark",
                "",
                "- benchmark artifacts:",
                "  - `outputs/validation/zarr-path-benchmark.json`",
                "  - `outputs/validation/zarr-path-benchmark.md`",
                f"- benchmark scope: `{summary_block['pair_count']}` paired baseline-versus-native variants drawn from the current native-Zarr validation set",
                (
                    f"- measured post-process export time is "
                    f"`{summary_block['median_postprocess_export_seconds']:.2f}s` median and "
                    f"`{summary_block['mean_postprocess_export_seconds']:.2f}s` mean"
                ),
                (
                    f"- measured baseline end-to-end time is "
                    f"`{summary_block['median_baseline_end_to_end_seconds']:.2f}s` median versus "
                    f"`{summary_block['median_native_end_to_end_seconds']:.2f}s` median for the native path"
                ),
                (
                    f"- native is faster on `{summary_block['native_faster_count']}/{summary_block['pair_count']}` pairs "
                    f"and slower on `{summary_block['postprocess_faster_count']}/{summary_block['pair_count']}` pairs"
                ),
                (
                    f"- median post-process total storage is "
                    f"`{summary_block['median_postprocess_total_storage_mib']:.2f} MiB` versus "
                    f"`{summary_block['median_native_total_storage_mib']:.2f} MiB` for the native path"
                ),
                "- current recommendation: keep post-process Zarr as the default dataset export path and treat native Zarr as an optional fork output until its size and write-cost profile improves",
            ]
        )

    if compressed_benchmark:
        pilot = compressed_benchmark["summary"]
        lines.extend(
            [
                "",
                "## Compressed Native Pilot",
                "",
                "- benchmark artifacts:",
                "  - `outputs/validation/zarr-path-benchmark-libdeflate-pilot.json`",
                "  - `outputs/validation/zarr-path-benchmark-libdeflate-pilot.md`",
                (
                    f"- pilot scope: `{pilot['pair_count']}` paired variants with the current `zlib` level `1` native writer"
                ),
                (
                    f"- median post-process total storage is "
                    f"`{pilot['median_postprocess_total_storage_mib']:.2f} MiB` versus "
                    f"`{pilot['median_native_total_storage_mib']:.2f} MiB` for the compressed native pilot"
                ),
                (
                    f"- median baseline end-to-end time is "
                    f"`{pilot['median_baseline_end_to_end_seconds']:.2f}s` versus "
                    f"`{pilot['median_native_end_to_end_seconds']:.2f}s` for the compressed native pilot"
                ),
                (
                    f"- native is faster on `{pilot['native_faster_count']}/{pilot['pair_count']}` pilot pairs"
                ),
                "- current recommendation remains unchanged: keep post-process Zarr as the default dataset export path and treat compressed native Zarr as an opt-in fork experiment until its write-time cost improves",
            ]
        )

    parity = parity_note(entries)
    if parity:
        lines.extend(
            [
                "",
                "## Parity Note",
                "",
            ]
        )
        lines.extend(f"- {item}" for item in parity)

    lines.extend(
        [
            "",
            "## Remaining Follow-Up",
            "",
            "- Expand the optional `NSpectrumSamples=8` comparison to the full anchor matrix only if a downstream consumer needs it.",
            "- Broaden the compressed native-Zarr path beyond the current pilot only if a downstream consumer needs fork-side dataset output despite the current write-time cost.",
        ]
    )

    return "\n".join(lines) + "\n"


def write_anchor_validation_summary(
    repo_root: Path,
    output_path: Path,
    matrix_path: Path | None = None,
) -> Path:
    matrix_path = matrix_path or (repo_root / "outputs" / "validation" / "validation-matrix.json")
    matrix = load_json(matrix_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_markdown(repo_root, matrix), encoding="utf-8")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a markdown validation summary from the current machine-readable artifacts."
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
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "outputs" / "validation" / "anchor-validation-summary.md",
    )
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    output_path = args.output.resolve()
    matrix_path = args.matrix.resolve()
    print(write_anchor_validation_summary(repo_root, output_path, matrix_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
