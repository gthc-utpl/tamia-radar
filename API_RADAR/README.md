# Central API (FastAPI + PostgreSQL)

Receives the georeferenced PNG frames produced by the edge nodes, stores them
on disk and in PostgreSQL, serves them to the web viewer and notifies connected
viewers in real time over a WebSocket. Version 2.3.0.

---

## Files

| File | Purpose |
|------|---------|
| `main.py` | FastAPI application: routes, WebSocket manager, API-key check, CORS, access log. |
| `models.py` | SQLAlchemy models (`radars`, `radar_frames`). |
| `database.py` | Engine and session (`DATABASE_URL`, read from `.env`). |
| `.env.example` | Template for the environment (copy to `.env`, git-ignored). |
| `requirements.txt` | Python dependencies. |

The database schema and the radar seed rows are in `../BD/schema.sql`.

---

## Running

```bash
cd API_RADAR
pip install -r requirements.txt
cp .env.example .env          # set DATABASE_URL and RADAR_API_KEY
psql "$DATABASE_URL" -f ../BD/schema.sql
uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1
```

Run it from this folder: frames are stored under `./data/radar/` (relative to
the working directory). Use a single worker (see *Idempotent upload*).

Environment variables:

| Variable | Required | Meaning |
|----------|----------|---------|
| `DATABASE_URL` | yes | PostgreSQL connection string (`postgresql+psycopg://...`). |
| `RADAR_API_KEY` | yes | Pre-shared key of the edge nodes; the API does not start without it. |
| `RADAR_CORS_ORIGINS` | no | Allowed viewer origins, comma-separated (default `*`). CORS allows `GET` only. |
| `RADAR_API_ACCESS_LOG` | no | Access-log file (default `access.log` next to `main.py`). |

---

## Routes

The API exposes five routes:

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/upload/{radar_id}` | `X-Api-Key` | Ingest one frame from an edge node (multipart: `file` = PNG, `metadata` = JSON). |
| `GET`  | `/frames/{radar_id}` | — | Frames of a radar for the last N hours, newest first. Query: `hours_back` (1–72, default 4), `end_date` (ISO 8601 local time, default now). |
| `GET`  | `/radars` | — | Radar catalog. |
| `GET`  | `/data/{relative_path}` | — | Stored PNG files (static content), e.g. `/data/radar/loxx/DBZH/2026/176/radar_loxx_20260625221500.png`. |
| `WS`   | `/ws/radar/updates` | — | Real-time notifications, one `NEW_RADAR_FRAME` message per new frame. |

The automatic documentation pages (`/docs`, `/redoc`, `/openapi.json`) are
disabled and answer `404`.

### `POST /upload/{radar_id}`

`metadata` fields: `timestamp_utc` and `timestamp_local` (`YYYY-MM-DD HH:MM:SS`),
`data_type` (default `DBZH`), `bounds` (`[[lat_min, lon_min], [lat_max, lon_max]]`)
and `center` (`[lat, lon]`). The PNG is stored at
`data/radar/{radar_id}/{data_type}/{year}/{julian_day}/{filename}` (year and
Julian day of the local timestamp) and one row is added to `radar_frames`.

Responses: `201 {"status": "success", "file": ...}` for a new frame;
`201 {"status": "duplicate", "file": ...}` for a frame already stored;
`403` wrong key; `404` unknown radar; `400` invalid metadata JSON;
`422 {"detail": "Bad request"}` malformed request.

**Idempotent upload.** If a frame with the same `(radar_id, timestamp_local,
data_type)` already exists, the API answers `201` with `{"status": "duplicate"}`
without rewriting the file, inserting a second row or notifying the viewers
again. A node that re-sends a frame (for example after a timeout whose original
request did reach the API) therefore creates no duplicate. The check is done in
the application, not by a unique constraint in the table: it relies on a single
worker process.

### `WS /ws/radar/updates`

Message sent after each new frame:

```json
{
  "type": "NEW_RADAR_FRAME",
  "radar_id": "loxx",
  "radar_name": "Radar Loja (LOXX)",
  "filename": "radar_loxx_20260625221500.png",
  "timestamp": "2026-06-25 22:15:00",
  "url": "/data/radar/loxx/DBZH/2026/176/radar_loxx_20260625221500.png",
  "bounds": [[-4.8473, -79.9999], [-3.1309, -78.2907]]
}
```
