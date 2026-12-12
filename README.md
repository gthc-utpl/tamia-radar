# TAMIA — Edge Computing System for Real-Time Weather Radar Reflectivity (LOXX & GUAXX)

**TAMIA** (*Tropical Andean Meteorological Imaging Architecture*) is the system
described in the paper below. *Tamia* means "rain" in Kichwa.

Source code accompanying the paper:

> **TAMIA: An Edge Computing System for Real-Time Processing and Visualization
> of Weather Radar Reflectivity in the Tropical Andes.**
> S. Quiñones-Cuenca, A. Fries, M. Quiñones-Cuenca and J. Bendix.
> Universidad Técnica Particular de Loja (UTPL), Loja, Ecuador, and Philipps-Universität Marburg, Germany. *(submitted to Remote Sensing, MDPI, 2026).*

This repository contains a functional, self-contained copy of the three-layer
system that processes and visualizes the DBZH reflectivity field of two X-band
weather radars of the RadarNet-Sur network in southern Ecuador in near real time.

> **Note.** Source-code comments are mostly written in Spanish. This document,
> the per-component READMEs (`EDGE/LOXX`, `EDGE/GUAXX`, `API_RADAR`, `VISOR`) and
> the documentation of the evaluation data are in English.

**Version 1.2.0.** See [What is new in v1.2.0](#what-is-new-in-v120).

---

## 1. System architecture

The system is organized in three decoupled layers:

```
        ┌─────────────────────┐        ┌──────────────────────┐        ┌────────────────────┐
        │   EDGE NODES        │  HTTP  │   CENTRAL API        │  WS/   │   WEB VIEWER       │
        │  (one per radar)    │  POST  │  FastAPI + Postgres  │  HTTP  │  React + Leaflet   │
        │  watchdog +         │ ─────► │  stores georef PNGs  │ ─────► │  real-time overlay │
        │  DBZH pipeline      │        │  + WebSocket push    │        │  + time animation  │
        └─────────────────────┘        └──────────────────────┘        └────────────────────┘
```

1. **Edge nodes** (`EDGE/LOXX`, `EDGE/GUAXX`) — one per radar. A `watchdog`
   detects each new radar file, the processing pipeline converts it into a
   georeferenced RGBA PNG, and an uploader POSTs it to the central API. Each
   new volume is processed first; frames that cannot be uploaded (link down,
   API unreachable) are kept in a persistent retry queue on disk and delivered
   in chronological order when the link returns.
2. **Central API** (`API_RADAR`) — FastAPI (v2.3.0) + PostgreSQL. Receives PNGs,
   stores them under `data/radar/{radar_id}/DBZH/{year}/{julian_day}/`, exposes
   REST endpoints and pushes `NEW_RADAR_FRAME` messages over a WebSocket. A
   frame that is sent again is recognized and not stored twice.
3. **Web viewer** (`VISOR`) — React 19 + Leaflet + Zustand. Renders multi-radar
   georeferenced overlays with temporal animation and live push updates, in
   Spanish or English.

### Radars

| Radar | Site | Input format | Coordinates | Coverage |
|-------|------|--------------|-------------|----------|
| **LOXX** | Cerro El Tiro, Loja (Furuno WR110) | ODIM HDF5 (`.h5.gz`) | −3.989060, −79.145308 (2 850 m) | ~70 km |
| **GUAXX** | Cerro Guachaurco, Celica (Rainscanner RS120) | NetCDF4 (`.nc4`) | −4.0333, −79.8667 | ~100 km |

Both radars are operated by UTPL within the RadarNet-Sur network.

### Web viewer in action

![TAMIA web viewer showing DBZH reflectivity from both LOXX and GUAXX overlaid on OpenStreetMap during the 26 June 2026 precipitation event](docs/img/figura_5_visor.png)

*Web viewer showing the DBZH reflectivity of both radars overlaid simultaneously
on the OpenStreetMap basemap during the precipitation event of 26 June 2026
(02:10 LT / 07:10 UTC), as displayed by the production viewer (English
interface, 13-class legend; reduced to 1920 px wide). Figure 5 of the
accompanying paper shows the same view. Base map:
© OpenStreetMap contributors (ODbL).*

### DBZH color scale (Furuno WR110 jet, 13 classes)

Reflectivity is rendered with an identical 13-class scale across the edge nodes,
the viewer and the paper figures. Values below **8 dBZ** are transparent.

```
levels (dBZ): 8 10 15 20 25 30 35 40 45 50 55 60 65 70
colors:       #000080 #0000B4 #0060FF #00C8F0 #00E0A0 #00C800 #80E000
              #FFF000 #FFC000 #FF8000 #FF3800 #E00000 #900000
```

---

## 2. Repository structure

```
tamia-radar/
├── EDGE/
│   ├── LOXX/                          # Edge node — Radar Loja (ODIM HDF5)
│   │   ├── loxx_dbzh_georeferenciado.py  # DBZH extraction, clutter correction, projection
│   │   ├── generar_png_loxx.py        # DBZH processing pipeline (one .h5.gz -> PNG)
│   │   ├── radar_edge_uploader_loxx.py   # watchdog + uploader + retry queue
│   │   ├── clutter_cache_dbzh.pkl     # clutter map of 1 Dec 2025 (default; validation of the paper)
│   │   ├── clutter_cache_dbzh_20260921.pkl  # clutter map in operation since 21 Sep 2026
│   │   ├── config.ini                 # processing configuration (selects the clutter map)
│   │   ├── uploader_config.ini.example   # uploader template (key, URL, paths)
│   │   ├── requirements.txt
│   │   ├── README.md
│   │   ├── .gitignore
│   │   └── data_test/                 # example input frames (see §5), CC BY 4.0
│   │       ├── 20260626/              # 7 frames of the 26 June 2026 event
│   │       ├── clutter_data/          # 5 reference frames (1 Dec 2025)
│   │       └── DATA_LICENSE.txt
│   └── GUAXX/                         # Edge node — Radar Celica (NetCDF4)
│       ├── generar_png_radar.py       # DBZH processing pipeline (one .nc4 -> PNG)
│       ├── radar_edge_uploader_guaxx.py  # watchdog + uploader + retry queue
│       ├── config.ini                 # radar, processing and geo configuration (azimuth offset)
│       ├── .env.example               # node environment template (key, URL)
│       ├── requirements.txt
│       ├── README.md
│       ├── .gitignore
│       └── data_test/                 # 6 example .nc4 frames (see §5), CC BY 4.0
│           └── DATA_LICENSE.txt
├── API_RADAR/                         # Central API (FastAPI + PostgreSQL), v2.3.0
│   ├── main.py                        # endpoints + WebSocket
│   ├── database.py  models.py  __init__.py
│   ├── .env.example                   # DATABASE_URL, RADAR_API_KEY (+ optional CORS / access log)
│   ├── requirements.txt
│   └── README.md                      # routes, environment, idempotent upload
├── BD/
│   └── schema.sql                     # PostgreSQL schema + radar seed rows
├── VISOR/                             # Web viewer (React 19 + Vite + Leaflet)
│   ├── src/
│   │   ├── components/                # Map, Sidebar, AnimationBar, ColorLegend, Header, FABs, common
│   │   ├── hooks/                     # useRadarData, useAnimation, useWebSocketUpdates, ...
│   │   ├── i18n/                      # interface texts, Spanish and English (es.js, en.js)
│   │   ├── services/                  # radarService (REST), websocketClient, imageCache
│   │   ├── store/                     # Zustand store
│   │   ├── config/  utils/            # radar config, julian-date and freshness helpers
│   │   ├── App.jsx  main.jsx  index.css
│   ├── index.html
│   ├── package.json  package-lock.json
│   ├── vite.config.js  eslint.config.js
│   ├── .env.example                   # VITE_API_BASE, VITE_ENABLE_WS
│   ├── .gitignore
│   └── README.md                      # running, legend, language
├── data/
│   └── evaluation/                    # measurement records of the paper's evaluation (see §6)
│       ├── README.md                  # data dictionary and index
│       ├── reproduce_key_figures.py   # checks the figures of the CSV files and runs every subfolder script
│       ├── DATA_LICENSE.txt           # CC BY 4.0
│       ├── *.csv                      # 11 record files (production records and earlier measurements)
│       ├── reprocessing_released_version/  # processing time of the released version (Tables 5-7)
│       ├── edge_vs_centralized/       # node vs server replay at four link rates (Table 8)
│       ├── retry_queue_interruption/  # controlled 30-min interruption of the upload path
│       ├── delivery_balance/          # outcome of every expected scan (Table 4)
│       ├── clutter_independent_days/  # clutter correction on 12 independent days (Table 10)
│       ├── clutter_rule_sensitivity/  # sensitivity of the clutter rule (Table 11)
│       ├── composite_displacement/    # geometric and temporal displacement of the composite
│       └── radar_comparison/          # LOXX vs GUAXX in the common coverage area
│           (each subfolder: CSV files, README.md, reproduce.py)
├── docs/
│   └── img/
│       └── figura_5_visor.png         # web viewer screenshot (README §1, paper Figure 5)
├── CITATION.cff
├── LICENSE                            # MIT (source code)
├── .gitignore
└── README.md                          # this file
```

`node_modules/` and `dist/` are not shipped — regenerate them with
`npm install` / `npm run build`. No real `.env` files are included, only
`*.example` templates.

---

## 3. Requirements

- **Edge nodes:** Python 3.11. See `EDGE/<RADAR>/requirements.txt`.
  `GDAL`/`cartopy` (LOXX) are easiest to install with conda:
  `conda install gdal cartopy`.
- **Central API:** Python 3.11, PostgreSQL 14+. See `API_RADAR/requirements.txt`.
- **Web viewer:** Node.js 20+ and npm.

---

## 4. Quick start

### 4.1 Central API

```bash
cd API_RADAR
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # set DATABASE_URL and RADAR_API_KEY
# create the schema in PostgreSQL:
psql "$DATABASE_URL" -f ../BD/schema.sql
uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1
```

Use a single worker: the check that avoids storing a re-sent frame twice is done
in the application (see `API_RADAR/README.md`).

The API exposes five routes:

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/upload/{radar_id}` | `X-Api-Key` | Ingest one frame from an edge node (multipart: `file` = PNG, `metadata` = JSON). |
| `GET`  | `/frames/{radar_id}` | — | Frames of a radar for the last N hours, newest first. Query: `hours_back` (1–72, default 4), `end_date` (ISO 8601 local time, default now). |
| `GET`  | `/radars` | — | Radar catalog. |
| `GET`  | `/data/{relative_path}` | — | Stored PNG files (static content). |
| `WS`   | `/ws/radar/updates` | — | Real-time notifications (`NEW_RADAR_FRAME`). |

### 4.2 Edge node (example: LOXX)

```bash
cd EDGE/LOXX
pip install -r requirements.txt
# Configure the uploader (choose ONE):
#   a) environment variables: RADAR_API_KEY, RADAR_API_URL, RADAR_WATCH_DIR, RADAR_OUTPUT_DIR
#   b) copy uploader_config.ini.example -> uploader_config.ini and fill it (git-ignored)
python radar_edge_uploader_loxx.py
```

Process a single stored frame without the watchdog (uses `data_test/`):

```bash
python generar_png_loxx.py data_test/20260626/1003_20260626_034500.h5.gz
```

The clutter map is chosen with `clutter_cache_file` in `config.ini` (see
*Clutter maps* in `EDGE/LOXX/README.md`).

GUAXX is analogous (`EDGE/GUAXX`, uses `.env` / `.env.example`; see its
`README.md`):

```bash
cd EDGE/GUAXX
python generar_png_radar.py --file data_test/2025040200000000dBZ.ppi_top.nc4
```

### 4.3 Web viewer

```bash
cd VISOR
npm install
cp .env.example .env          # set VITE_API_BASE (default http://localhost:8000) and VITE_ENABLE_WS
npm run dev                   # development
npm run build                 # production build -> dist/
```

---

## 5. Example data (`data_test/`)

Small example datasets are included so the pipeline can be run end-to-end
without access to the live radars:

- **LOXX** `data_test/20260626/` — 7 ODIM HDF5 frames of the 26 June 2026
  convective event: six frames at 10-min steps (03:15–04:05 UTC) used in the
  temporal-sequence figure, plus the 06:10 UTC frame used in the
  clutter-correction figure.
- **LOXX** `data_test/clutter_data/` — 5 frames used to illustrate clutter-map
  computation (`clutter_cache_dbzh.pkl` is already provided).
- **GUAXX** `data_test/` — 6 NetCDF4 frames of 2 April 2025 (00:00–00:25 UTC,
  5-min step).

These example datasets are licensed under **CC BY 4.0** (see the
`DATA_LICENSE.txt` file in each `data_test/` directory), separately from the
source code.

---

## 6. Evaluation data (`data/evaluation/`)

The measurement records that support the operational evaluation reported in the
paper (91 days of production, 14 April–13 July 2026) are documented in English
in `data/evaluation/README.md`:

- **11 CSV files** at the top of the folder: the export of the frame registry,
  the arrival times of the raw files at the LOXX node, the daily frame balance,
  the controlled reprocessing on both nodes with the node version of the
  evaluation period, the leave-one-out validation of the clutter correction, the
  multi-elevation compositing comparison, the WebSocket push-latency test and the
  link-throughput measurements.
- **8 subfolders**, each with its CSV files, a `README.md` and a `reproduce.py`:
  the processing time of the released version (Tables 5–7 of the paper), the
  edge versus centralized replay (Table 8), a controlled interruption of the
  upload path, the delivery balance of every expected scan (Table 4), the clutter
  correction on independent days (Table 10), the sensitivity of the clutter rule
  (Table 11), the displacement of the composite and the comparison of the two
  radars (Section 4.6).

The figures can be recomputed with

```bash
cd data/evaluation
python reproduce_key_figures.py      # Python 3.8+, standard library only
```

The script checks the figures of the top-level CSV files, runs the
`reproduce.py` of every subfolder and ends with an overall exit code; each figure
is printed next to the value stated in the article. These records are licensed
under **CC BY 4.0** (see `data/evaluation/DATA_LICENSE.txt`).

---

## What is new in v1.2.0

- **Edge nodes (LOXX and GUAXX):** the uploader processes each new volume first,
  then puts its frame behind any pending ones and delivers the retry queue in
  chronological order, with one network attempt per cycle during an outage.
- **Central API (v2.3.0):** a frame that is sent again (same radar, local
  timestamp and data type) is answered with `201` and `{"status": "duplicate"}`
  and is not stored twice; `API_RADAR/README.md` documents the five routes.
- **GUAXX node:** configurable azimuth offset (`azimuth_offset_deg` in
  `config.ini`), applied by rotating the product about the radar site.
- **Web viewer:** reflectivity legend in dBZ that names the product of each
  radar, an `ES | EN` language selector, and a control for the radar drawn on
  top where the two coverage areas overlap. During an animation the settings
  panel shows the time of the frame on screen.
- **LOXX clutter map:** the map in operation since 21 September 2026 is included
  next to the December 2025 map, selectable in `config.ini`.
- **Evaluation data:** eight new folders of measurements and analyses, each with
  its reproduction script, and an updated `reproduce_key_figures.py`.
- **Documentation:** README files for the API and the viewer; the configuration
  files use relative example paths (`data_test/`, `data_in/`).

---

## 7. Configuration and security

- Secrets are **never** hardcoded. Uploaders and the API read the API key from
  environment variables (or a git-ignored `uploader_config.ini` / `.env`).
- Only `*.example` templates are distributed; fill your own values locally.
- The API protects `/upload` with the `X-Api-Key` header.

---

## 8. Citation

If you use this software, please cite the accompanying paper (see top of this
file) and this software deposit:

```
Quiñones-Cuenca, S.; Fries, A.; Quiñones-Cuenca, M.; Bendix, J. TAMIA: Edge
Computing System for Real-Time Weather Radar Reflectivity (v1.2.0). Zenodo, 2026.
https://doi.org/10.5281/zenodo.22308494
```

Machine-readable metadata are in [`CITATION.cff`](CITATION.cff).

---

## 9. License

- **Source code** — released under the **MIT License**; see the
  [`LICENSE`](LICENSE) file. © 2026 Santiago Quiñones-Cuenca, Andreas Fries, Manuel Quiñones-Cuenca (Universidad Técnica Particular de Loja).
- **Example radar data** (`EDGE/*/data_test/`) and **evaluation records**
  (`data/evaluation/`) — released under **CC BY 4.0**; see the
  `DATA_LICENSE.txt` file in each of those directories.

---

## 10. Funding and acknowledgments

This research was funded by Universidad Técnica Particular de Loja (UTPL),
through the projects PROY_VIN_CLIMA_2024_4209
and PROY_INV_IC_2024_4464.

The radar equipment was provided by the Philipps-Universität Marburg (Germany)
within the RadarNet-Sur network, funded by the Deutsche Forschungsgemeinschaft
(DFG); the radars are operated by the Climate Observatory and the Hydrology and
Climatology Research Group (GTHC, *Grupo de Investigación de Hidrología y
Climatología*) of UTPL.
