# Zarr Path Benchmark

## Scope

- benchmark date: `2026-04-19`
- benchmarked pairs: `3`
- comparison method: baseline render time plus measured post-process export time versus native-Zarr render time
- all export timings are from fresh temporary post-process writes using the baseline EXR and metadata sidecar

## Summary

- native faster count: `0`
- post-process faster count: `3`
- median post-process export time: `0.25s`
- median baseline end-to-end time: `52.86s`
- median native end-to-end time: `113.58s`
- median native minus baseline end-to-end delta: `67.18s`
- median post-process total storage: `92.01 MiB`
- median native total storage: `95.20 MiB`

## By Film Type

| Film | Pair count | Native faster | Median export (s) | Median baseline total (s) | Median native total (s) | Median delta (s) |
| --- | --- | --- | --- | --- | --- | --- |
| `spectral` | `2` | `0` | `0.25` | `66.70` | `119.47` | `52.77` |
| `spectralgbuffer` | `1` | `0` | `0.23` | `45.76` | `112.94` | `67.18` |

## Pair Results

| Variant | Film | Wavefront | `NSpectrumSamples` | Export (s) | Baseline total (s) | Native total (s) | Native delta (s) | Post Zarr (MiB) | Native Zarr (MiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `V3_road_asphalt_dry_clear_noon_nativezarrzlib` | `spectral` | `False` | `4` | `0.25` | `52.86` | `125.37` | `72.50` | `35.80` | `49.01` |
| `V5_sign_stop_clear_noon_ns8_nativezarrzlib` | `spectral` | `False` | `8` | `0.25` | `80.54` | `113.58` | `33.04` | `45.17` | `39.67` |
| `V6_signal_vehicle_red_urban_night_spectralgbuffer_nativezarrzlib` | `spectralgbuffer` | `False` | `4` | `0.23` | `45.76` | `112.94` | `67.18` | `27.24` | `24.21` |
