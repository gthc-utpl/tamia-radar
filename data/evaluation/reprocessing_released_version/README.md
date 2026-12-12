# Controlled reprocessing with the released version (LOXX node)

Processing time and resource use of the released LOXX pipeline, measured on the LOXX edge node itself
(Intel i7-7700T, 4 cores / 8 threads, 16 GB RAM, Windows, Python 3.11.0, numpy 1.26.4, scipy 1.15.2,
h5py 3.13.0, Pillow 11.1.0, psutil 7.0.0). This is procedure (B) of Section 3.4 of the article and supports
Section 4.3 (Tables 6 and 7), the processing row of Table 5 and the related figures of Sections 4.2 and 5.

These files replace, for the current version of the article, `../loxx_reprocessing_hourly.csv` and
`../loxx_reprocessing_june_full.csv`, which were measured in July 2026 with the version of the node that ran
during the evaluation period (one-dimensional median filter, PNG encoded at a larger size).

    python reproduce.py        # standard library only, Python 3.8+

## How it was measured

* **Code and map:** an isolated copy of the node code as deployed in December 2026, byte-identical to the
  production files (SHA-256 of `generar_png_loxx.py` 042bfddb…88746e, `loxx_dbzh_georeferenciado.py`
  494b4d89…c0375), with the clutter map in production since 21 September 2026 (SHA-256 51de4abf…f9d58f) and
  the production parameters (`regenerate_clutter = False`, `min_dbzh_threshold = 8.0`, `apply_filters = False`).
  The raw volumes were read, not modified, from the archive of the node.
* **Method:** one child process per volume, in series, as the node uploader does
  (`measure_reprocessing.py` + `instrumented_child.py`). Each stage is timed with `time.perf_counter()` by
  wrapping the functions in memory; CPU time and peak memory come from `psutil`. Two warm-up runs were
  discarded and 0.5 s separated two runs. In the hourly and full-cadence runs the order of the volumes was
  shuffled with a fixed seed; the 12-day run went in rounds of one volume of each date. The
  production uploader kept running on the node (one volume every 5 min). A share of the volumes (40, 72
  and 75 in the three runs) was also run without instrumentation: PNG and echo count were identical and
  the median wall time differed by about 2 % or less; those control runs are not included.
* **Runs (node clock, UTC−5):** hourly sample, 6 December 2026, 07:14–10:51; 12 days by type of day,
  6 December 2026, 00:29–02:46; full 5-min cadence, 7 December 2026, 13:47–20:25.

## Files

### loxx_reprocessing_hourly_released.csv — 1 982 rows
One raw volume per hour over the evaluation period (14 April–13 July 2026), the same 1 982 files as
`../loxx_reprocessing_hourly.csv`. Ten volumes, all in the two bursts delivered after the April and May
link interruptions, ended without image (`exit_code` = 1); the other 1 972 are the valid sample.

### loxx_reprocessing_june_full_released.csv — 3 744 rows
All volumes of 14–26 June 2026 at the native 5-min cadence (13 × 288), used to check the hourly sampling
(mean 4.71 s against 4.85 s for the hourly sample of the whole period).

### loxx_reprocessing_by_day_type.csv — 864 rows
One volume every 20 min (72 per day) on the 12 days of the independent clutter validation (Section 3.4,
procedure C): 4 clear-air days, 3 light-rain, 1 moderate, 2 widespread and 2 convective. Supports Table 7.

### Columns (the three files)

| column | meaning |
|---|---|
| `filename` | raw volume |
| `scan_start_utc` | nominal scan start, from the file name (UTC) |
| `day_type` | only in `loxx_reprocessing_by_day_type.csv`: `clear_air`, `light_rain`, `moderate_rain`, `widespread_rain`, `convective` |
| `raw_bytes` | size of the raw `.h5.gz` volume, bytes |
| `exit_code` | exit code of the child process (0 = image produced) |
| `png_bytes` | size of the PNG produced, bytes (0 if none) |
| `echo_px` | pixels of the Cartesian grid with reflectivity ≥ 8 dBZ (proxy of echo extent) |
| `wall_s` | wall time of the whole child process, s: interpreter start-up, imports, clutter map loading, processing and writing |
| `in_process_s` | time from the start of the child to the end of processing, s (excludes interpreter start-up) |
| `import_s` | loading of numpy, scipy, h5py, Pillow and the pipeline modules, s |
| `cpu_user_s`, `cpu_system_s` | CPU time of the process, s |
| `peak_mem_mib`, `end_mem_mib` | peak working set and resident memory at the end of the process, MiB (2^20 bytes; the article writes "MB") |
| `clutter_map_load_s` | loading of the clutter map from its cache file, s |
| `decompression_s` | `.h5.gz` → `.h5`, s |
| `extraction_s` | DBZH extraction of the five elevations, s |
| `median_filter_s` | two-dimensional median filter, s |
| `clutter_s` | clutter correction, s |
| `gap_filling_s` | interpolation of small gaps, s |
| `projection_s` | polar-to-Cartesian transformation and georeferencing, s |
| `png_s` | colour mapping and PNG encoding, s (includes the echo count, a few ms) |
| `chain_s` | the whole processing function (`process_single_file`), s; it contains the stages from extraction to PNG |
| `cleanup_s` | removal of the temporary `.h5` file, s |

Stage times are empty for the ten volumes without image after the failing stage.

Rules used in the article: **processing time** = `decompression_s + chain_s + cleanup_s` (4.85 s on
average); **wall time** = `wall_s`, which includes interpreter start-up because the node launches one
process per volume (5.90 s). Table 6: *extraction + median filter* = `extraction_s + median_filter_s`;
*clutter correction + gap filling* = `clutter_s + gap_filling_s`; *other operations* = processing time
minus the five timed stages (compositing, bounds, clipping, cleanup); percentages are stage mean / mean
processing time. P95 of the period sample = `sorted(x)[int(0.95 n)]`; P95 of Table 7 = linear
interpolation. Table 7 gives `wall_s` (median, P95, maximum), the median of `cpu_user_s + cpu_system_s`
and the median of `peak_mem_mib` per type of day. The ratio LOXX/GUAXX (≈ 74) uses the GUAXX mean of
`../guaxx_reprocessing.csv`. PNG sizes are quoted in KiB (bytes/1024).

## Measurement scripts

* `measure_reprocessing.py` — runs a list of raw volumes through the pipeline, one child process per
  volume, and writes one row per run (columns above plus `run_order`, `mode` and `error`). Paths are given
  on the command line; see `python measure_reprocessing.py -h`.
* `instrumented_child.py` — the child process: imports the pipeline of `EDGE/LOXX`, wraps its stages
  with timers and processes one volume exactly as `generar_png_loxx.py` does.

They are an English, parameterized version of the scripts used for the measurement, with the same
method. The clutter map measured here is provided as `EDGE/LOXX/clutter_cache_dbzh_20260921.pkl`
(select it with `clutter_cache_file` in `EDGE/LOXX/config.ini`). The two code files of `EDGE/LOXX` differ
from the deployed ones only in their default paths, so their SHA-256 differ from the values above; with
that map, the seven sample volumes of `EDGE/LOXX/data_test/20260626/` give PNG files of the same size as
measured on the node (`png_bytes` of `../edge_vs_centralized/replay_volumes.csv`).

Not included: run logs, the uninstrumented control runs, and the exploratory analyses of drift and of
concurrency with production.
