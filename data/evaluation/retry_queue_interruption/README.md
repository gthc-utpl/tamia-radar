# Controlled interruption of the retry queue (LOXX node, 8 December 2026)

Test of the persistent retry queue of the released node software in production, after the evaluation
period. On 8 December 2026 the path from the LOXX node to the central API was blocked for 30 min 23 s
(01:00:32–01:30:55 local time) while the radar, the local processing and the server kept running. Supports
the last paragraph of Section 4.4 of the article (and its mention in Section 4.1); the exact times, the
processing ranges and the publication delays are supplementary checks that are not in the article.

    python reproduce.py        # standard library only, Python 3.8+

## How it was done

* **Software:** the released uploader of `EDGE/LOXX` (order of each cycle: process the new volume, put its
  frame behind any pending ones, then try once to empty the queue), deployed on the node at 00:40:31 local
  time. The two cycles before (00:35 and 00:40) still ran the previous uploader; the processing module was
  the same.
* **Interruption:** a temporary, non-persistent host route on the node sent the traffic for the address of
  the API to the loopback interface (T0, 01:00:31.735); removing it restored the path (T1, 01:30:54.582).
  No firewall rule, service or server setting was touched. Every upload attempt during the cut failed with
  a connection time-out; no HTTP error was produced.
* **Clocks and resolution:** all times are node clock, continental Ecuador time (UTC−5), except columns
  ending in `_utc`. Times from the uploader log have a resolution of 1 s. The server records were not
  consulted: delivery times come from the node log (HTTP 201 received) and the absence of duplicates and
  gaps from the public API (`GET /frames/loxx?hours_back=2` at 01:42).

## Files

### processing_per_volume.csv — 14 rows
Every volume from 00:35 to 01:40 local time: six before, six during and two after the interruption.

| column | meaning |
|---|---|
| `raw_volume`, `scan_start_utc` | raw volume and nominal scan start (UTC) |
| `detected_local` | "file detected" entry of the uploader log (1-s resolution) |
| `raw_file_created_local` | creation time of the raw file at the node |
| `png_written_local` | modification time of the PNG written by the node |
| `detection_to_png_written_s` | `png_written_local` − `detected_local`, s. It is the time from file detection to PNG written, **not the processing time alone**: it includes the 3 s of file-stability checks and the start-up of the processing process |
| `raw_created_to_png_written_s` | the same interval counted from the creation of the raw file, s |
| `phase` | `before`, `during` or `after` the interruption |
| `uploader_version` | `previous` for the two cycles before the deployment, `released` afterwards |

### frame_delivery.csv — 13 rows
Every frame from 00:35 to 01:35 local time.

| column | meaning |
|---|---|
| `timestamp_local`, `timestamp_utc` | nominal time of the frame (local time is the one in the file name of the published PNG) |
| `api_id` | identifier assigned by the API (public listing) |
| `http_201_at_node_local` | time at which the node received HTTP 201 for that frame (node log, 1 s) |
| `publication_delay_s` | `http_201_at_node_local` − `timestamp_local`, s |
| `path` | `direct` (uploaded in its own cycle) or `queue` (held in the retry queue) |
| `upload_attempts` | upload attempts logged for the frame (the head of the queue was retried once per cycle) |
| `http_201_count` | HTTP 201 responses logged for the frame |

The frame of 01:30 went through the queue in the recovery cycle itself (it was put behind the six pending
frames); it is not one of the six frames held during the interruption.

### api_frames_after_test.csv — 23 rows
Frames listed by the public API at 01:42 local time (23:45–01:35): `api_id`, `filename`,
`timestamp_local`, `timestamp_utc`, `size_bytes`. They are 5 min apart with no gap and no repeated
timestamp.

### interruption_events.csv — 10 rows
`event`, `time_local` and `source` of the key instants: T0, T1, queue contents, first and last delivery of
the queued frames and the moment the queue file became empty (01:35:28.538, 4 min 34 s after T1; the
backlog leaves with the next volume, detected at 01:35:11).

### simulated_long_outage.csv — 1 row
Longest outage of the uploader test suite (not production): the API answered HTTP 500 to every request for
96 consecutive 5-min cycles (8 h), then recovered; the 97 frames (96 held and the one of the recovery cycle)
were delivered in chronological order and none was set aside. `upload_attempts_during_outage` counts the
HTTP requests made during the 96 cycles. The article only states that longer outages were tested in
simulation (Section 4.4); this row gives the figures of that simulation (supplementary check). The test suite runs the uploader against a mock API on a workstation; it belongs with the code of
the uploader and is not reproduced here.

## Not included

The uploader log, the console output of the test and the copies of the queue file (they hold host names,
paths and network addresses of the production system), and the earlier trial of 7 December 2026 with the
previous order of the cycle, which the article does not use.
