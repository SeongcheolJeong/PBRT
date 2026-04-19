#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import OpenEXR


def load_channels(path: Path) -> tuple[dict[str, Any], np.ndarray, list[str], np.ndarray]:
    exr = OpenEXR.File(str(path))
    header = exr.header()
    channels = exr.channels()

    rgb = np.asarray(channels["RGB"].pixels, dtype=np.float32)
    spectral_names = sorted(
        (name for name in channels if name.startswith("S0.")),
        key=lambda name: float(name[3:-2].replace(",", ".")),
    )
    spectral = np.stack(
        [np.asarray(channels[name].pixels, dtype=np.float32) for name in spectral_names],
        axis=-1,
    )
    return header, rgb, spectral_names, spectral


def metric_block(reference: np.ndarray, candidate: np.ndarray) -> dict[str, float]:
    diff = candidate - reference
    abs_diff = np.abs(diff)
    denom = float(np.maximum(np.abs(reference).sum(), 1e-12))
    return {
        "mean_abs": float(abs_diff.mean()),
        "max_abs": float(abs_diff.max()),
        "rmse": float(np.sqrt(np.mean(diff * diff))),
        "relative_l1": float(abs_diff.sum() / denom),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare PBRT EXR outputs across RGB and spectral channels.")
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    reference_header, reference_rgb, spectral_names, reference_spectral = load_channels(args.reference)
    candidate_header, candidate_rgb, candidate_spectral_names, candidate_spectral = load_channels(args.candidate)

    if reference_rgb.shape != candidate_rgb.shape:
        raise ValueError(f"RGB shape mismatch: {reference_rgb.shape} vs {candidate_rgb.shape}")
    if spectral_names != candidate_spectral_names:
        raise ValueError("Spectral channel names do not match between reference and candidate")
    if reference_spectral.shape != candidate_spectral.shape:
        raise ValueError(
            f"Spectral shape mismatch: {reference_spectral.shape} vs {candidate_spectral.shape}"
        )

    payload = {
        "reference_exr": str(args.reference.resolve()),
        "candidate_exr": str(args.candidate.resolve()),
        "reference_render_time_seconds": float(reference_header.get("renderTimeSeconds", 0.0)),
        "candidate_render_time_seconds": float(candidate_header.get("renderTimeSeconds", 0.0)),
        "spectral_channel_names": spectral_names,
        "rgb_metrics": metric_block(reference_rgb, candidate_rgb),
        "spectral_metrics": metric_block(reference_spectral, candidate_spectral),
        "spectral_band_mean_abs": {
            name: float(
                np.abs(candidate_spectral[..., index] - reference_spectral[..., index]).mean()
            )
            for index, name in enumerate(spectral_names)
        },
    }

    text = json.dumps(payload, indent=2, sort_keys=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
