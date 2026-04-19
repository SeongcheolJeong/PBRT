# Zarr Path Benchmark

## Scope

- benchmark date: `2026-04-19`
- benchmarked pairs: `3`
- comparison method: baseline render time plus measured post-process export time versus native-Zarr render time
- all export timings are from fresh temporary post-process writes using the baseline EXR and metadata sidecar

## Summary

- native faster count: `0`
- post-process faster count: `3`
- median post-process export time: `0.24s`
- median baseline end-to-end time: `52.86s`
- median native end-to-end time: `114.38s`
- median native minus baseline end-to-end delta: `68.02s`
- median post-process total storage: `92.01 MiB`
- median native total storage: `101.13 MiB`

## By Film Type

| Film | Pair count | Native faster | Median export (s) | Median baseline total (s) | Median native total (s) | Median delta (s) |
| --- | --- | --- | --- | --- | --- | --- |
| `spectral` | `2` | `0` | `0.25` | `66.70` | `120.56` | `53.86` |
| `spectralgbuffer` | `1` | `0` | `0.24` | `45.77` | `113.79` | `68.02` |

## Pair Results

| Variant | Film | Wavefront | `NSpectrumSamples` | Export (s) | Baseline total (s) | Native total (s) | Native delta (s) | Post Zarr (MiB) | Native Zarr (MiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `V3_road_asphalt_dry_clear_noon_nativezarrzlib` | `spectral` | `False` | `4` | `0.25` | `52.86` | `126.74` | `73.88` | `35.80` | `53.58` |
| `V5_sign_stop_clear_noon_ns8_nativezarrzlib` | `spectral` | `False` | `8` | `0.24` | `80.54` | `114.38` | `33.84` | `45.17` | `45.60` |
| `V6_signal_vehicle_red_urban_night_spectralgbuffer_nativezarrzlib` | `spectralgbuffer` | `False` | `4` | `0.24` | `45.77` | `113.79` | `68.02` | `27.24` | `27.14` |
