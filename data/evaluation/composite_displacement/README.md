# Geometric and temporal displacement of the LOXX composite

Supports the paragraph of Section 4.6 that opens with "The accuracy of the
bounds does not establish the accuracy of the echo locations" (216 m, 33 m,
102 m, 223 s, 54 s, 1–2 s, 6.8 and 14.8 m/s, 1.5 and 3.3 km, 4.6 min), the
223 s of the Limitations (Section 5.4) and a few supplementary checks that are
not in the article (displacement at other ranges). Run

    python reproduce.py

(Python 3.8+, standard library only).

## What was measured

The LOXX composite takes, at identical ray and range-bin indices, the maximum
of the five elevations (−1.5° to 4.5°) before the projection, and treats slant
range as horizontal distance. Two displacements were assessed on the 311
volumes of the event of 26 June 2026 03:10 UTC to 27 June 2026 05:00 UTC.

* **Geometric.** Placing an echo at slant range *r* instead of its horizontal
  distance displaces it radially. With a flat Earth the displacement is
  *r(1 − cos θ)*; with the 4/3 effective Earth radius model it is *r − s*,
  where *s* is the distance over the ground below the beam centre. The
  production chain was rerun per elevation (released module of `EDGE/LOXX`,
  production clutter map) to find which elevation supplies the maximum at each
  Cartesian pixel with echo ≥ 8 dBZ; the 4/3-model displacement of that
  elevation at that range was accumulated over all pixels and volumes.
* **Temporal.** The start and end of each sweep are read from the ODIM
  `what` attributes of each dataset. Echo motion was measured by normalized
  cross-correlation of 64 × 64-pixel blocks (12.8 km, step 32 px, search
  ±30 px) between consecutive production composites 300 s apart, after masking
  pixels with echo in more than half of the frames. A vector is valid when the
  correlation peak is ≥ 0.5 and the peak is not at the edge of the search area.
  Speed = displacement × 200 m / 300 s (resolution 0.67 m/s).

The per-elevation reprocessing and the motion tracking need the complete raw
volumes of the event, which are not part of this repository (7 of them are in
`EDGE/LOXX/data_test/20260626`); the scripts are therefore not included.

## Files

### geometric_displacement_by_range.csv — 35 rows
Computed from the formulas (the reproduction script recomputes them).

| column | meaning |
|---|---|
| `slant_range_km`, `elevation_deg` | range along the beam and elevation of the sweep |
| `flat_vs_0deg_m`, `flat_vs_0deg_px` | *r(1 − cos θ)* in metres and in output pixels of 200 m |
| `offset_43_vs_ground_m` | *r − s*, 4/3 model |
| `beam_height_above_antenna_m` | height of the beam centre above the antenna, 4/3 model |

### radial_displacement_histogram_2026-06-26.csv — 264 rows
Histogram of the 4/3-model radial displacement over all Cartesian pixels with
echo of the 311 composites, each pixel taking the elevation that supplied its
maximum: `radial_displacement_m` (1-m classes, values rounded to the metre)
and `echo_pixels`.

### sweep_timing_2026-06-26.csv — 1 555 rows
One row per sweep: `filename` (raw volume), `sweep` (dataset 1–5),
`elevation_deg`, `sweep_start_utc`, `sweep_end_utc` (ODIM, 1-s resolution),
`duration_s`, `start_after_volume_start_s`.

### echo_motion_vectors_2026-06-26.csv — 18 380 rows
One row per block and pair of consecutive composites.

| column | meaning |
|---|---|
| `filename` | raw volume of the first composite of the pair |
| `row_px`, `col_px` | upper-left corner of the block in the 949 × 949 grid |
| `dx_px`, `dy_px_down` | displacement of the block (pixels; *y* positive downwards) |
| `peak_correlation` | correlation peak (rounded to 3 decimals) |
| `at_search_edge` | 1 if the peak lies on the edge of the search area |
| `echo_fraction` | fraction of the block with echo |
| `dt_s` | time between the two composites (300 s) |
| `speed_ms` | speed (m/s) |

Because `peak_correlation` is rounded, the selection gives 17 438 valid vectors
instead of the 17 432 of the original run; the median and the 95th percentile
are unchanged at the precision quoted.

## Figures and the article

All figures of the paragraph are reproduced.

The fractions 9.2 % and 32.6 % quoted in the Limitations next to the 223 s
come from procedure D and are reproduced from `../loxx_composite_vs_lowest_beam.csv`
by `../reproduce_key_figures.py`.
