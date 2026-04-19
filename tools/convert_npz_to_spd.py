#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline_lib import interpolate_spectrum, load_npz_arrays, write_spd


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert a SpectralAsset NPZ curve to a PBRT SPD text file.")
    parser.add_argument("input", type=Path, help="Input .npz file")
    parser.add_argument("output", type=Path, help="Output .spd file")
    parser.add_argument("--start-nm", type=int, default=360)
    parser.add_argument("--end-nm", type=int, default=830)
    parser.add_argument("--step-nm", type=int, default=1)
    args = parser.parse_args()

    arrays = load_npz_arrays(args.input)
    wavelengths = arrays["wavelength_nm"]
    values = arrays["values"]
    out_wavelengths, out_values = interpolate_spectrum(
        wavelengths,
        values,
        args.start_nm,
        args.end_nm,
        args.step_nm,
    )
    write_spd(args.output, out_wavelengths, out_values)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
