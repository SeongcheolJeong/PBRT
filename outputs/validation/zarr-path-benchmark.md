# Zarr Path Benchmark

## Scope

- benchmark date: `2026-04-19`
- benchmarked pairs: `16`
- comparison method: baseline render time plus measured post-process export time versus native-Zarr render time
- all export timings are from fresh temporary post-process writes using the baseline EXR and metadata sidecar

## Summary

- native faster count: `4`
- post-process faster count: `12`
- median post-process export time: `0.24s`
- median baseline end-to-end time: `55.82s`
- median native end-to-end time: `92.30s`
- median native minus baseline end-to-end delta: `36.08s`
- median post-process total storage: `89.34 MiB`
- median native total storage: `170.19 MiB`

## By Film Type

| Film | Pair count | Native faster | Median export (s) | Median baseline total (s) | Median native total (s) | Median delta (s) |
| --- | --- | --- | --- | --- | --- | --- |
| `spectral` | `9` | `2` | `0.24` | `52.53` | `94.23` | `44.00` |
| `spectralgbuffer` | `7` | `2` | `0.26` | `64.78` | `79.83` | `12.94` |

## Pair Results

| Variant | Film | Wavefront | `NSpectrumSamples` | Export (s) | Baseline total (s) | Native total (s) | Native delta (s) | Post Zarr (MiB) | Native Zarr (MiB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `V1_flat_white_patch_nativezarr` | `spectral` | `False` | `4` | `0.15` | `18.44` | `34.42` | `15.98` | `1.20` | `116.25` |
| `V2_narrow_band_emitter_nativezarr` | `spectral` | `False` | `4` | `0.12` | `19.63` | `63.63` | `44.00` | `2.22` | `116.25` |
| `V3_road_asphalt_dry_clear_noon_nativezarr` | `spectral` | `False` | `4` | `0.24` | `52.85` | `90.37` | `37.52` | `35.80` | `116.25` |
| `V3_road_asphalt_dry_clear_noon_nativezarr_wavefront` | `spectral` | `True` | `4` | `0.24` | `170.38` | `169.44` | `-0.94` | `35.80` | `116.25` |
| `V3_road_asphalt_dry_clear_noon_ns8_nativezarr` | `spectral` | `False` | `8` | `0.25` | `58.80` | `121.54` | `62.75` | `44.57` | `116.25` |
| `V3_road_asphalt_dry_clear_noon_spectralgbuffer_nativezarr` | `spectralgbuffer` | `False` | `4` | `0.30` | `63.44` | `187.20` | `123.76` | `35.80` | `116.25` |
| `V3_road_asphalt_dry_clear_noon_spectralgbuffer_nativezarr_wavefront` | `spectralgbuffer` | `True` | `4` | `0.30` | `183.78` | `339.97` | `156.19` | `35.80` | `116.25` |
| `V3_road_asphalt_dry_clear_noon_spectralgbuffer_ns8_nativezarr` | `spectralgbuffer` | `False` | `8` | `0.31` | `64.78` | `64.80` | `0.02` | `44.57` | `116.25` |
| `V4_road_asphalt_wet_wet_dusk_nativezarr` | `spectral` | `False` | `4` | `0.24` | `52.53` | `148.49` | `95.97` | `34.34` | `116.25` |
| `V5_sign_stop_clear_noon_nativezarr` | `spectral` | `False` | `4` | `0.23` | `40.30` | `128.06` | `87.75` | `36.47` | `116.26` |
| `V5_sign_stop_clear_noon_ns8_nativezarr` | `spectral` | `False` | `8` | `0.25` | `80.54` | `43.07` | `-37.47` | `45.17` | `116.26` |
| `V5_sign_stop_clear_noon_spectralgbuffer_nativezarr` | `spectralgbuffer` | `False` | `4` | `0.26` | `45.20` | `79.83` | `34.64` | `36.47` | `116.26` |
| `V6_signal_vehicle_red_urban_night_nativezarr` | `spectral` | `False` | `4` | `0.21` | `40.69` | `94.23` | `53.54` | `27.24` | `116.25` |
| `V6_signal_vehicle_red_urban_night_spectralgbuffer_nativezarr` | `spectralgbuffer` | `False` | `4` | `0.23` | `45.77` | `58.71` | `12.94` | `27.24` | `116.25` |
| `V6_signal_vehicle_red_urban_night_spectralgbuffer_nativezarr_wavefront` | `spectralgbuffer` | `True` | `4` | `0.24` | `133.90` | `128.70` | `-5.20` | `27.24` | `116.25` |
| `V6_signal_vehicle_red_urban_night_spectralgbuffer_ns8_nativezarr` | `spectralgbuffer` | `False` | `8` | `0.25` | `82.98` | `45.08` | `-37.89` | `32.89` | `116.25` |
