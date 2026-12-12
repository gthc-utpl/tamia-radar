# Sensitivity of the clutter rule (LOXX)

Supports Table 11 and the two paragraphs that surround it in Section 4.5
(frequency of cells near the rule boundary, sensitivity to the parameters,
comparison with a subtraction in linear reflectivity), plus supplementary
checks that are not in the article (the range of each parameter separately). Run

    python reproduce.py

(Python 3.8+, standard library only).

## What was measured

The production rule (Equation 1) corrects a polar cell with observed
reflectivity *Z* over a reference value *R* of the clutter map as *Z − 0.5R*
when *Z > 2R* and *Z − 1.95R* otherwise, and removes every cell below the
8 dBZ floor. It was compared with a subtraction in linear reflectivity,
*Z_c = 10 log10(10^(Z/10) − 10^(R/10))*, and each parameter was varied in turn:
ratio 1.5–3.0, upper-branch factor 0–1.0, lower-branch factor 1.0–2.5 and floor
4–12 dBZ (the linear subtraction also with floors 4–12 dBZ).

* **Precipitation:** the 311 volumes of the event of 26 June 2026 03:10 UTC to
  27 June 2026 05:00 UTC, with the production map of 1 December 2025
  (`EDGE/LOXX/clutter_cache_dbzh.pkl`).
* **Clear air:** the 27 scans of 1 December 2025 that contain all five
  elevations, each corrected with a map built from the other 26 (leave one out).

All counts are polar cells (488 rays × 704 bins per elevation) of the maximum
composite of the five elevations, before gap filling and before the Cartesian
projection. They are therefore not the same quantity as the Cartesian pixels
of `../loxx_clutter_leave_one_out.csv` (Table 9, 98.78 %), which counts 28 scans.

For each configuration: *clear-air reduction* = 1 − Σ cells after / Σ cells
uncorrected; *echo kept in precipitation* = Σ cells after / Σ cells
uncorrected. For the floor variations the uncorrected reference uses the same
floor (`uncorrected_floor_<t>`).

## Files

### clear_air_leave_one_out_cells.csv — 27 rows; precipitation_event_cells.csv — 311 rows
One row per raw volume (`filename`). Each other column is the number of
composite cells with echo at or above the floor after one configuration:
`production`, `uncorrected`, `linear` (floor 8 dBZ); `lower_branch_factor_<f>`,
`upper_branch_factor_<f>`, `ratio_<r>` (production rule with that parameter);
`production_floor_<t>`, `uncorrected_floor_<t>`, `linear_floor_<t>` (floor *t* dBZ).

### precipitation_event_boundary_cells.csv — 311 rows
Per volume, summed over the five elevations, cells with *Z* ≥ 8 dBZ:

| column | meaning |
|---|---|
| `echo_cells_ge8` | all echo cells |
| `over_map_ge8` | echo cells with a reference value in the map |
| `upper_branch_ge8`, `removal_branch_ge8` | of those, cells with *Z > 2R* and *Z ≤ 2R* |
| `within_1db_of_boundary` | cells over the map with \|*Z − 2R*\| ≤ 1 dBZ |
| `within_1db_of_boundary_ref_ge_5p33` | the same with *R* ≥ 16/3 dBZ, where the jump is visible in the product (*1.5R* ≥ 8 dBZ) |

### reference_map_summary.csv — 5 rows
For each elevation of the production map: cells, cells with a reference value,
median, 90th percentile and maximum reference value (dBZ), and cells with
*R* ≥ 16/3 dBZ. The maximum (71 dBZ) bounds the lower branch: *Z − 1.95R ≤ 0.05R*
< 3.6 dBZ, always below the floor, so the factor 1.95 has no effect.

### clutter_rule_analysis.py
Generic script that recomputes the three per-file tables from raw LOXX
volumes and a reference map (paths given as arguments; requires numpy, h5py
and scipy). Run on the sample volumes of `EDGE/LOXX/data_test/` it reproduces
exactly the rows of the 7 sample volumes of 26 June 2026 in the two
precipitation tables. The clear-air rows of the sample differ from the
published ones because each leave-one-out map is then built from 4 scans
instead of 26.

## Figures and the article

All figures are reproduced: Table 11 (production 99.06 % / 10 125 cells /
65.0 %; parameters varied 98.73–99.34 % / 5 523–14 955 / 63.2–67.3 %; linear
93.88 % / 65 979 / 72.8 %), the 47.0 %, 91.3 %, 2.65 % and 1.25 % of the
following paragraph, the factor 6.5 and the 7.8 percentage points, and the
supplementary checks that are not in the article (the range of each parameter,
the 81.3 million echo cells, the 2.30 % / 1.08 % restricted to *R* ≥ 5.3 dBZ and the 4 points between
ratios 1.5 and 3.0).
