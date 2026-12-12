# Edge versus centralized processing: replay of 26 June 2026

Replay of the 72 consecutive LOXX volumes of the most intense part of the 26 June 2026 event
(03:10–09:05 UTC) through two paths: **edge** (processed on the LOXX node, PNG uploaded to the server) and
**centralized** (raw volume uploaded, processed on the central server). Supports Section 4.4 of the article
(Table 8), the recovery times quoted there and the raw-volume sizes of Section 5.1. The recovery times for
each link rate and both outage lengths are a supplementary check that is not in the article.

    python reproduce.py        # standard library only, Python 3.8+

## How it was measured (7 December 2026, 00:30–02:59 local time, UTC−5)

* **Machines:** the LOXX node (Intel i7-7700T, 8 threads, 16 GB) and the central server, a shared virtual
  machine (Xeon E5-2690 v4, 16 vCPU, 32 GB) with its production services running. Same Python (3.11.0),
  same library versions (numpy 1.26.4, scipy 1.15.2, h5py 3.13.0, Pillow 11.1.0), same code and clutter map
  as in `../reprocessing_released_version/` (production parameters), same `config.ini` byte for byte. The
  72 raw volumes were identical on both machines (SHA-256).
* **Processing:** one child process per volume, in series, with the method and scripts of
  `../reprocessing_released_version/` (two warm-up runs, 0.5 s between runs). The PNG files of the two
  machines were byte-identical (72/72, SHA-256), so the output does not depend on the machine.
* **Transfers:** real HTTP uploads from the node to a temporary receiver on the server, one file after
  another, with `curl` (multipart POST, no `Expect` header), unrestricted and limited with `--limit-rate`
  to 2 Mbit/s (250 000 B/s), 256 kbit/s (32 000 B/s) and 64 kbit/s (8 000 B/s). They ran over the
  private overlay network that links the node and the server (about 6 Mbit/s, round trip ≈ 155 ms), not
  over the HTTPS path of production. Every upload returned HTTP 201 and arrived intact (SHA-256). At 256
  and 64 kbit/s only 24 and 12 of the 72 raw volumes were uploaded; the rest are composed with a fit.
* **Composition:** processing and transfer were measured separately and combined per volume
  (`reproduce.py` documents the model). Four bursts of six consecutive volumes were also sent end to end
  and agree with the composition within −2.4 % to +1.9 %.

## Files

### replay_volumes.csv — 311 rows
All raw volumes of the window 26 June 03:10 UTC – 27 June 05:00 UTC. The first 72 (`replayed` = 1) were
replayed; the 178 later volumes of 26 June are used by the composition of the recovery after an outage
(their real size and arrival time), and the full local day of 26 June (288 volumes, 05:00 UTC on 26 June
to 04:55 UTC on 27 June) gives the raw sizes of Section 5.1.

| column | meaning |
|---|---|
| `filename`, `scan_start_utc` | raw volume and nominal scan start (UTC) |
| `node_arrival_utc` | modification time of the raw file at the node (UTC), as in `../loxx_node_raw_arrival.csv` |
| `raw_bytes` | size of the raw `.h5.gz`, bytes |
| `replayed` | 1 for the 72 replayed volumes |
| `png_bytes` | size of the PNG produced (identical on both machines), bytes |
| `png_identical_node_server`, `metadata_identical_node_server` | 1 if the PNG / its JSON metadata were byte-identical on node and server |
| `node_wall_s`, `server_wall_s` | wall time of the child process that processed the volume, s (used by the composition) |
| `node_chain_s`, `server_chain_s` | processing function alone, s |
| `node_peak_mem_mib`, `server_peak_mem_mib` | peak memory of the child process, MiB |

### replay_uploads.csv — 468 rows
One row per measured upload: 72 PNG and 72 raw volumes at each of the four link profiles, except the raw
volumes at 256 kbit/s (24, one in three) and 64 kbit/s (12, one in six).

| column | meaning |
|---|---|
| `link_profile` | `unrestricted`, `2M`, `256k`, `64k` |
| `rate_limit_bytes_per_s` | value given to `curl --limit-rate` (0 = none) |
| `file_type` | `png` (edge path) or `raw` (centralized path) |
| `raw_volume` | raw volume the file belongs to |
| `file_bytes` | size of the file sent, bytes |
| `upload_time_s` | `curl` `time_total`: from the start of the connection to the end of the response, s |
| `http_code` | response of the receiver |

### relay_throughput.csv — 3 rows
Unrestricted upload of a 10 MiB random file over the same network (`bytes_sent` includes the multipart
envelope; `mbit_s` = bytes_sent × 8 / upload_time_s / 10^6). It shows that the unrestricted profile is about
6 Mbit/s, above the three limited profiles.

### replay_bursts_end_to_end.csv — 4 rows
The six consecutive largest volumes (05:00–05:25 UTC) sent in one burst, raw (and processed on the server as
they arrived) or PNG, at 2 Mbit/s and 256 kbit/s. `measured_duration_s` runs, on the server clock, from the
headers of the first request to the last PNG produced (raw) or to the last byte received (PNG).
`received_intact` counts files received with the same SHA-256 as sent; `png_produced` counts images.

## Figures

`reproduce.py` prints Table 8 (median / P95 time from file availability to publication, both paths, four
rates), the share within 5 min, the bytes sent on the real-time path (2.45 MiB against 76.23 MiB, ratio 31),
the processing medians (26.7 s node, 33.4 s server), the recovery times after 30-min and 6-h outages (edge,
centralized sequential, centralized with unlimited parallelism as a lower bound; the article quotes the 6-h
values, the rest is a supplementary check), and the four bursts.
Sizes are in MiB/KiB (the article writes MB/KB). Percentiles use linear interpolation.

## Not included

The 144 PNG files and the raw volumes (the raw files are part of the node archive), the receiver and upload
logs (they hold network addresses of the test network), and the test-specific receiver and upload scripts.
The uploads can be repeated with any HTTP endpoint that accepts a multipart POST, e.g.:

    curl -s -o /dev/null -H "Expect:" --limit-rate 250000 -F "file=@<file>" \
         -w "%{time_total} %{size_upload} %{http_code}\n" <url>

and the processing with `../reprocessing_released_version/measure_reprocessing.py` on each machine.
