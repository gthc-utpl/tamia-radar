# Indicative comparison of LOXX and GUAXX in their common coverage area

Supports the paragraph of Section 4.6 on the comparison of the two radars
(about 8 400 km², 16 days, 2 440 pairs, echo in both on 15 of the 16 days,
r = 0.51 and 0.74, GUAXX 1.5–1.9 % and LOXX 12.7 % of the overlap, azimuth
offset of about 36°) and a supplementary control that is not in the article,
with GUAXX shifted by 3 h (r = 0.27). Run

    python reproduce.py

(Python 3.8+, standard library only).

## What was measured

* **Common grid.** The 200-m cells of the LOXX Cartesian grid that both radars
  cover, minus the footprint of the LOXX clutter map of December 2025:
  209 688 cells, 8 387.5 km². All areas are counted on this grid.
* **Days.** Every day with data from both radars: 1–3 April, 6, 12, 13, 19 and
  26 May 2025; 1–2 February, 14–18 April and 26 June 2026 (UTC).
* **LOXX.** Raw volumes processed with the released chain (median filter,
  clutter correction, maximum composite of the five elevations); echo = cells
  ≥ 8 dBZ.
* **GUAXX.** The 8-bit values of the product: in 2025, the gridded PPI products
  of the radar software; in February 2026, the polar volumes; in April and
  June 2026, the frames published by the node, read back from the public API
  and decoded to the 8-bit values. Two conversions to dBZ are given, both
  applied to every date: *without the 11 dB added at the node*
  (raw × 0.5 − 31.5) and *with the 11 dB added at the node*
  (raw × 0.498 − 20.5, the conversion of the released chain, Section 3.3.6).
  Echo = cells ≥ 8 dBZ.
* **Pairs.** Each LOXX volume (time = start of the scan) is paired with the
  GUAXX product 5 min later (time = end of its 5-min window). The control pairs
  each LOXX volume with the GUAXX product 3 h 5 min later.
* **Azimuth offset.** Every pair is evaluated twice: with GUAXX as published
  (`rotation_deg` = 0) and with GUAXX rotated about its site by the azimuth
  offset (`rotation_deg` = 36). The offset was found as the rotation of the
  GUAXX product that maximizes its agreement with LOXX over the overlap; the
  article reports it as about 36°.
* **Rules.** A pair has echo when at least 4 km² (100 cells) have echo; a day
  has echo when at least 3 of its pairs have echo. The correlation is the
  Pearson coefficient of the echo areas of LOXX and GUAXX over all pairs.

The pairing and projection were run on raw volumes and products archived by
the authors, most of which are not public; the scripts are therefore not
included.

## Files

### radar_comparison_pairs.csv — 9 370 rows
One row per pair and rotation: 2 440 main pairs and 2 245 control pairs, each
with rotation 0 and 36.

| column | meaning |
|---|---|
| `date_utc` | day of the LOXX volume (UTC) |
| `loxx_scan_start_utc` | LOXX volume, start of the scan (UTC) |
| `guaxx_time_utc` | GUAXX product, end of its 5-min window (UTC) |
| `pairing` | `main_5min` or `control_shift_3h` |
| `rotation_deg` | 0 = GUAXX as published; 36 = azimuth offset removed |
| `loxx_echo_km2` | LOXX area with echo ≥ 8 dBZ in the overlap (km²) |
| `guaxx_echo_km2_without_11db`, `guaxx_echo_km2_with_11db` | GUAXX area with echo ≥ 8 dBZ, with each conversion (km²) |

### radar_comparison_per_day.csv — 32 rows
Main pairs, one row per day and rotation: `pairs`; mean area with echo as a
percentage of the overlap for LOXX and for GUAXX with each conversion; number
of pairs with echo for each; and `day_echo_without_11db` / `day_echo_with_11db`
(`both`, `loxx_only`, `guaxx_only`, `neither`).

## Figures and the article

All figures of the paragraph and of the supplementary control are reproduced. The overlap
area (8 387.5 km²) is a property of the grid and is entered as a constant.
