# Clutter correction on independent days (LOXX)

Supports the second part of procedure C (Section 3.4) and the validation on
independent dates of Section 4.5 (Table 10 and the paragraphs around it), the
clutter figures of the Limitations (Section 5.4), where a fixed reference map
is tested on dates that were not used to build it. Run

    python reproduce.py

(Python 3.8+, standard library only). It prints each figure next to the value
stated in the article and the folder file it comes from.

## What was measured

The clutter reference map of 1 December 2025 and all correction parameters
were kept fixed, and the archived raw volumes of 12 complete days (288 scans
each, 3 456 in total) were reprocessed with the released LOXX chain (cap at
100 dBZ, 3 × 3 median filter, `adaptive` correction, gap filling, maximum
composite of the five elevations, Cartesian projection, 8 dBZ floor): four
clear-air days and eight precipitation days. The *footprint* is the Cartesian
projection of the cells that have a reference value at any elevation, aligned
with the azimuths of each volume (about 22 900 pixels of 200 m, about 6 % of
the 70-km domain). The whole test was repeated with the map that the node has
used in production since 21 September 2026, built from clear-air scans of that
day with the same method. Day types were checked against four UTPL rain gauges
0.3–40 km from the radar.

Precipitation removed inside the footprint was estimated with two labels that
use neither the map nor the correction: *A*, the pixel rarely shows echo on the
four clear-air days (< 5 % of their scans) or the observed value exceeds the
99th percentile of its clear-air echo; *S*, at least half of the pixels outside
the footprint within 2 km (5 km if fewer than 20) show echo in the same scan.
Removed pixels labelled A and S give the lower estimate, A or S the upper
estimate. On the clear-air days the climatology of each day leaves that day
out, which measures the false-labelling rate. Fractions are ratios of sums over
the scans of each day:

* inside the footprint: lower = LB / (LB + K); upper = UB / (UB + KL);
* whole product: lower = LB / (LB + echo after correction); upper = UB / (UB + KL + Σ max(outside after − 388, 0)),
  where 388 px/scan is the mean echo outside the footprint after correction on
  the four clear-air days (the background that is not precipitation).

The reprocessing and the labelling were run on the complete archive of raw
volumes of the 12 days, which is not part of this repository; the scripts are
therefore not included. The chain is the released module in `EDGE/LOXX`.

## Files

### clutter_independent_days_per_scan.csv — 6 912 rows
One row per raw volume and map (12 days × 288 scans × 2 maps). Pixel counts
are over the Cartesian composite with echo ≥ 8 dBZ.

| column | meaning |
|---|---|
| `filename` | raw volume (`1003_YYYYMMDD_HHMMSS.h5.gz`, scan start, UTC) |
| `date_utc` | day of the volume (UTC) |
| `day_type` | `clear_air`, `light_rain`, `moderate_rain`, `widespread_rain`, `convective` |
| `map` | `dec2025` (map of the article) or `sep2026` (map in production since 21 September 2026) |
| `echo_px_before`, `echo_px_after` | echo pixels without and with the correction |
| `inside_footprint_before`, `inside_footprint_after` | the same, inside the footprint of the map |
| `outside_footprint_before`, `outside_footprint_after` | the same, outside the footprint |
| `footprint_px` | pixels of the footprint for that volume |

### precipitation_removed_per_day.csv — 12 rows
December 2025 map. Pixel counts summed over the 288 scans of each day.

| column | meaning |
|---|---|
| `date_utc`, `day_type`, `scans` | day, type and number of scans |
| `removed_inside_px` | echo pixels inside the footprint removed by the correction (R) |
| `precip_removed_lower_px`, `precip_removed_upper_px` | removed pixels labelled precipitation, lower (LB) and upper (UB) estimate |
| `kept_inside_px` | echo pixels inside the footprint kept by the correction (K) |
| `kept_inside_labelled_px` | kept pixels labelled precipitation by A or S (KL) |
| `mean_reduction_kept_precip_db` | mean reduction (dB) of the kept pixels labelled precipitation |

### rain_gauge_daily_maximum.csv — 12 rows
Daily rainfall (UTC day) at four UTPL tipping-bucket gauges, reduced to the
aggregate quoted in the article: `gauges` (4), `gauges_with_rain` (gauges with
a non-zero daily total) and `max_daily_rain_mm` (largest daily total among
them).

## Figures and the article

All figures of procedure C (second paragraph) and of Section 4.5 on
independent dates are recomputed, together with the residual of 1.3–2.5 % and
the precipitation loss of the Limitations.

The statement that the September 2026 map "differs by at most 0.5 percentage
points on the precipitation days" is checked on the reduction inside the
footprint (largest difference 0.51 points); over the whole product the
largest difference is 0.83 points.

The two reference maps are in `EDGE/LOXX`: `clutter_cache_dbzh.pkl` (December
2025) and `clutter_cache_dbzh_20260921.pkl` (September 2026).
