# EDGE node — GUAXX radar (Celica)

Edge processing node for the **GUAXX** radar (Rainscanner RS120, Cerro
Guachaurco, Celica). It watches for new radar files, runs the DBZH processing
pipeline, and uploads the resulting georeferenced PNG to the central API.

Input: NetCDF4 (`.nc4`). Center: −4.0333, −79.8667. Coverage: ~100 km.

> Status: the GUAXX radar has been under maintenance since 26 June 2026, so the
> node has had no frames to deliver. The uploader in this folder (V4, ordered
> retry queue) has not yet been observed in operation at GUAXX.

---

## Files

| File | Purpose |
|------|---------|
| `generar_png_radar.py` | Processing pipeline. Reads one `.nc4` frame and produces an RGBA PNG using the Furuno WR110 "v8" 13-class color scale (discrete classes; transparent below 8 dBZ). |
| `radar_edge_uploader_guaxx.py` | `watchdog` service (V4, ordered retry queue): on each new file, runs the pipeline on that file (`--file`) and uploads the PNG to the API. The API key is read from `.env` / the `RADAR_API_KEY` environment variable; if absent, the service does not start. See *Retry queue* below. |
| `config.ini` | Radar, processing and geo configuration (input path, resolution, gain/offset, CRS, center). `[RADAR] base_input` is only used when the pipeline runs without `--file` (it then processes the most recent file of `<base_input>/<resolution>km.ppi/`). `[PROCESSING] azimuth_offset_deg`: azimuth offset of the instrument in degrees (positive = echoes appear clockwise of their true azimuth); the pipeline removes it by rotating the product about the radar site (nearest neighbour, same bounds); 0 = no change. Provisional value 30.5, to be verified on site. |
| `.env.example` | Template for the node environment (copy to `.env` and fill in). |
| `requirements.txt` | Python dependencies. |
| `.gitignore` | Excludes `.env` and generated artifacts. |
| `data_test/` | Example input frames (see the top-level README). |

---

## Requirements

Python 3.11. Install with `pip install -r requirements.txt`
(`numpy`, `netCDF4`, `rasterio`, `Pillow`, `pyproj`).

---

## Usage

Run the commands from this folder: the pipeline reads `config.ini` from the
working directory and writes to `output_dir` (`./output`).

Process a single frame (uses a file from `data_test/`):

```bash
python generar_png_radar.py --file data_test/2025040200000000dBZ.ppi_top.nc4
```

It writes `output/<timestamp>.png`, `output/<timestamp>_metadata.json` and the
copies `output/radar_latest.png` / `output/radar_latest_metadata.json` (bounds,
center, file name and `azimuth_offset_deg`) that the uploader attaches to the
frame.

Run the uploader/watchdog (configure the API key first — see below):

```bash
python radar_edge_uploader_guaxx.py
```

---

## Retry queue

Each new file is processed first. If the upload fails (link down, API
unreachable, timeout or a retryable HTTP error), the frame is appended to a
persistent queue on disk, `output/upload_retry_queue.json`. Pending frames are
delivered in chronological order at start-up and after each new frame is
processed: the new frame is queued behind the pending ones and the queue is sent
in order, stopping at the first failure (one network attempt per cycle during an
outage). The queue is also flushed when a cycle does not reach the upload step
(unstable file, pipeline error or timeout).

- The queue is saved atomically after each delivered frame; an unreadable queue
  is kept as `upload_retry_queue.json.ilegible_<date>`.
- A definitive rejection by the API (HTTP 400/413/422 with the API's JSON error
  body) drops the entry. An entry rejected 12 times with another HTTP error is
  moved to `output/upload_dead_letter.json`, unless the following entries fail
  too (API-wide failure).
- The central API is idempotent: re-sending a stored frame returns `201` with
  `{"status": "duplicate"}` and creates no second record.
- On Windows, a named mutex prevents two uploader instances from running on the
  same queue.
- Log file with rotation: `logs/uploader.log` (`RADAR_UPLOADER_LOG`).

---

## Configuration and security

Copy `.env.example` to `.env` and set:

- `RADAR_API_KEY` — central-API key (**required**; the uploader aborts if unset).
- `RADAR_API_URL` — API URL (defaults to `http://localhost:8000`).
- Optional: `GUAXX_WATCH_DIR` (RainView Analyzer `.nc4` output tree, watched
  recursively; default `./data_in`), `GUAXX_PROCESSOR_SCRIPT` (default
  `./generar_png_radar.py`), `GUAXX_OUTPUT_PNG` (default
  `./output/radar_latest.png`; its folder holds the queue), `RADAR_UPLOADER_LOG`.

The `.env` file is kept out of version control and never travels with the code;
for updates, copy only the `.py` files and leave the node's `.env` untouched.

---

## DBZH color scale — Furuno WR110 "v8"

GUAXX shares the same 13-class lookup table as the LOXX node, the web viewer and
the paper figures (levels 8–70 dBZ; transparent below 8 dBZ). See the LOXX node
README for the full LUT.

> Note: GUAXX does not apply clutter correction, so high reflectivity maxima may
> include unfiltered clutter — verify before reporting them as precipitation.
