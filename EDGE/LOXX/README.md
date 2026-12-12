# EDGE node — LOXX radar (Loja)

Edge processing node for the **LOXX** radar (Furuno WR110, Cerro El Tiro, Loja).
It watches for new radar files, runs the DBZH processing pipeline, and uploads
the resulting georeferenced PNG to the central API.

Input: ODIM HDF5 (`.h5.gz`). Coordinates: −3.989060, −79.145308 (2 850 m).
Coverage: ~70 km.

---

## Files

| File | Purpose |
|------|---------|
| `loxx_dbzh_georeferenciado.py` | Core module: DBZH extraction, clutter correction, 2-D median filter, polar→Cartesian projection with WGS84 bounds. |
| `generar_png_loxx.py` | Processing pipeline. Reads one `.h5.gz`, produces an RGBA PNG rasterized directly from the Cartesian grid with PIL (Furuno WR110 "v8" 13-class color scale). |
| `radar_edge_uploader_loxx.py` | `watchdog` service (V4, ordered retry queue): on each new file, passes that file to the pipeline and uploads the PNG to the API (API key read from environment / ini, never hardcoded). See *Retry queue* below. |
| `clutter_cache_dbzh.pkl` | Precomputed clutter map of 1 December 2025, used by default (see *Clutter maps*). |
| `clutter_cache_dbzh_20260921.pkl` | Clutter map in operation on the node since 21 September 2026 (see *Clutter maps*). |
| `config.ini` | Processing configuration (paths, thresholds, cache file, clutter regeneration). Paths are relative to the working directory and point at `data_test/`; on a node, set them to the radar input folder and the output folder. |
| `uploader_config.ini.example` | Template for the uploader configuration (copy to `uploader_config.ini`, git-ignored). |
| `requirements.txt` | Python dependencies. |
| `data_test/` | Example input frames (see the top-level README). |

---

## Requirements

Python 3.11. Install with `pip install -r requirements.txt`.

Production (watchdog → pipeline) needs `h5py, numpy, scipy, Pillow` — the PNG is
rasterized with PIL, so **matplotlib is not required** at runtime. `GDAL`,
`cartopy` and `pyproj` are used by the georeferencing module; on Windows they are
easiest to install with conda (`conda install gdal cartopy`).

---

## Usage

Run the commands from this folder: the pipeline reads `config.ini` from the
working directory. With the provided `config.ini`, the clutter map is
`./clutter_cache_dbzh.pkl` and the PNG, its metadata JSON and the
`radar_loxx_latest.*` copies are written to `./png_individual/`.

Process a single frame (uses a file from `data_test/`):

```bash
python generar_png_loxx.py data_test/20260626/1003_20260626_034500.h5.gz
```

Run the uploader/watchdog (configure the API key first — see below):

```bash
python radar_edge_uploader_loxx.py
```

The uploader watches `RADAR_WATCH_DIR` (default `./data_in`) and reads the
pipeline output from `RADAR_OUTPUT_DIR` (default `./png_individual`, i.e.
`<output_dir of config.ini>/png_individual`).

---

## Retry queue

Each new volume is processed first. If the upload fails (link down, API
unreachable, timeout or a retryable HTTP error), the frame is appended to a
persistent queue on disk, `upload_retry_queue.json` in the output directory.
Pending frames are delivered in chronological order at start-up and after each
new frame is processed: the new frame is queued behind the pending ones and the
queue is sent in order, stopping at the first failure, so that during an outage
each cycle makes a single network attempt and frames reach the API in order once
the link returns. The queue is also flushed when a cycle does not reach the
upload step (unstable file, pipeline error or timeout).

- The queue is saved atomically after each delivered frame (temporary file +
  `os.replace`); an unreadable queue is kept as `upload_retry_queue.json.ilegible_<date>`.
- A definitive rejection by the API (HTTP 400/413/422 with the API's JSON error
  body) drops the entry. An entry rejected 12 times with another HTTP error is
  moved to `upload_dead_letter.json` (not deleted), unless the following entries
  fail too, which is treated as an API-wide failure.
- The central API is idempotent: re-sending a frame that was already stored
  (same radar, local timestamp and data type) returns `201` with
  `{"status": "duplicate"}` and creates no second record.
- On Windows, a named mutex prevents two uploader instances from running on the
  same queue.
- Log file with rotation: `logs/uploader.log` (`RADAR_UPLOADER_LOG` /
  `log_path`).

---

## Clutter maps

Two precomputed reference maps are provided, built with the same method from
clear-air scans:

| File | Built from | Use |
|------|------------|-----|
| `clutter_cache_dbzh.pkl` (default) | clear-air scans of 1 December 2025 | Map of the clutter validation of the article (leave-one-out test, independent days, sensitivity of the rule). |
| `clutter_cache_dbzh_20260921.pkl` | clear-air scans of 21 September 2026 | Map in operation on the LOXX node since 21 September 2026; used for the processing-time measurements of the released version and for the node/server replay (`data/evaluation/reprocessing_released_version/`, `data/evaluation/edge_vs_centralized/`). |

The map is selected with `clutter_cache_file` in `config.ini` (a file name
resolved relative to `output_dir`; with the provided `config.ini`, this folder):

```ini
clutter_cache_file = clutter_cache_dbzh.pkl            ; December 2025 (default)
clutter_cache_file = clutter_cache_dbzh_20260921.pkl   ; September 2026 (operational)
```

With `output_dir` set to another folder on a node, copy the chosen `.pkl` there.
With the September 2026 map, the seven volumes of `data_test/20260626/` give PNG
files of exactly the same size in bytes as those measured in the replay
(`png_bytes` of `data/evaluation/edge_vs_centralized/replay_volumes.csv`).

Regenerating the clutter cache (optional): set `regenerate_clutter = True` in
`config.ini` and point `clutter_dir` at a set of reference frames. On the next
run the pipeline rebuilds the clutter maps with `generate_clutter_maps` and saves
them to `clutter_cache_file`; set it back to `False` afterwards.

---

## Configuration and security

The uploader reads the central-API key from the `RADAR_API_KEY` environment
variable, or from `uploader_config.ini` (copied from the `.example` template and
kept out of version control). The other settings follow the same rule
(environment variable first, then the ini file): `RADAR_API_URL` / `api_url`,
`RADAR_WATCH_DIR` / `watch_dir`, `RADAR_OUTPUT_DIR` / `output_dir`,
`RADAR_UPLOADER_LOG` / `log_path`. If no key is provided, the uploader aborts instead
of sending with a default secret. The `/upload` endpoint is protected with the
`X-Api-Key` header.

---

## Processing notes

- **Undetect handling.** The Furuno WR110 uses raw value `0` as *undetect* but
  does not declare the ODIM `undetect` attribute. `extract_dbzh_data` masks raw
  `0` (→ NaN) in both data and clutter maps, and `apply_clutter_correction`
  clamps the clutter map to `>= 0 dBZ` before subtracting, so the correction can
  never amplify the signal.
- **Non-uniform azimuth.** When present, `dataset{n}/how/startazA` (the real
  start azimuth of each ray) is used to assign each Cartesian pixel to its ray
  (with wrap-around at north); otherwise a uniform ray spacing is assumed.
- **Exact-resolution PNG.** The RGBA image is rasterized 1 pixel = 1 grid cell
  (no interpolation); output size is an exact integer multiple of the grid.

## DBZH color scale — Furuno WR110 "v8"

Single 13-class lookup table, shared by the LOXX node, the GUAXX node, the web
viewer (`VISOR/src/config/radars.js`) and the paper figures. Values below
**8 dBZ** are transparent (`MIN_DBZH_THRESHOLD`). Defined in
`generar_png_loxx.py` (`DBZH_LEVELS` / `DBZH_COLORS`).

```
levels (dBZ): 8 10 15 20 25 30 35 40 45 50 55 60 65 70
RGB: (0,0,128) (0,0,180) (0,96,255) (0,200,240) (0,224,160) (0,200,0)
     (128,224,0) (255,240,0) (255,192,0) (255,128,0) (255,56,0) (224,0,0) (144,0,0)
```
