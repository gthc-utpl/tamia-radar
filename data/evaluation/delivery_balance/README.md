# Delivery balance of the evaluation period (Table 4)

Outcome of every 5-min scan slot expected over the 91 days of the evaluation period, for each radar: raw
file at the node or not, published on time, published late or never published. Supports Table 4 of the
article and its notes, the figures on late and lost frames of Sections 4.1 and 4.2, and a few supplementary
checks that are not in the article (other on-time thresholds, the reconciliation of 74 frames with the
latency sample).

    python reproduce.py        # standard library only, Python 3.8+

The script first **rebuilds** `delivery_slots.csv` from files of the repository only
(`../frame_registry.csv`, `../loxx_node_raw_arrival.csv`, `../guaxx_reprocessing.csv` and the supplement of
this folder) and checks that both are identical (52 416 of 52 416 rows); then it recomputes the figures.

## Definitions

* **Window:** 91 local days (UTC−5), 14 April to 13 July 2026, the same days as Table 3; in UTC, from
  2026-04-14 05:00 to 2026-07-14 04:55. 288 slots per day and radar: 26 208 expected scans per radar.
* **Matching:** each slot is matched by its nominal UTC time to the raw file at the node (LOXX file name =
  scan start, UTC) and to the frames of `../frame_registry.csv` (`timestamp_utc`).
* **On time:** registered in the API before the next frame was due: ≤ 600 s after the nominal time for LOXX
  (which marks the start of the scan) and ≤ 300 s for GUAXX (which marks the end of the averaging window).
  Registration delay = `created_at` (UTC−5, converted to UTC) − nominal time; for a slot registered twice
  the first registration counts.
* **Raw files:** LOXX — every raw file kept in the archive of the node (`../loxx_node_raw_arrival.csv`,
  which covers the UTC days of the period, plus the 60 files of 14 July 00:00–04:55 UTC, which belong to the
  local day of 13 July and are given in the supplement). GUAXX — raw files are on record only for
  14–26 June 2026 (`../guaxx_reprocessing.csv`, 3 392 slots); outside those dates an unpublished slot is
  `no_node_record`.

## Files

### delivery_slots.csv — 52 416 rows (26 208 per radar)

| column | meaning |
|---|---|
| `radar` | `loxx` or `guaxx` |
| `nominal_utc` | nominal time of the slot (UTC) |
| `local_day` | calendar day in UTC−5 |
| `raw_at_node` | `yes`, `no`, or `no_record` (GUAXX outside 14–26 June) |
| `node_arrival_delay_s` | LOXX: modification time of the raw file at the node − nominal time, s |
| `outcome` | `on_time`, `late`, `not_published` (raw file at the node, no frame), `no_raw_file`, `no_node_record` |
| `cause` | for `not_published`: `api_outage_4_22_june` (no registration in the API, both sites, 4–22 June), `degraded_delivery_1_4_june`, `arrived_late_at_node`, `other`; for `no_raw_file`: `site_or_instrument_outage_1_7_july`, `scan_not_generated_or_not_received` |
| `registration_delay_s` | first registration in the API − nominal time, s (empty if not published) |
| `n_registrations` | number of rows of `../frame_registry.csv` for the slot |

### loxx_node_raw_arrival_2026-07-14_supplement.csv — 60 rows
Same columns as `../loxx_node_raw_arrival.csv` (`filename`, `scan_start_utc`, `node_mtime_utc`,
`arrival_delay_s`) for the raw files of 14 July 2026 00:00–04:55 UTC. Their modification time has a
resolution of 1 s.

### latency_sample_74_frames.csv — 74 rows
The 74 LOXX frames that are in Table 3 (17 486, selected by local day) but neither in the steady-state
latency sample (13 055) nor among the frames of the recovery bursts (4 357): `group` =
`outside_utc_day_selection` (60 frames of 13 July 19:00–23:55 local time, outside the latency analysis
because it selected by UTC day), `first_frame_of_recovery` (3) or `isolated_604_956_s` (11);
`timestamp_local`, `created_at_local` (UTC−5), `registration_delay_s` and
`gap_to_previous_registration_s` (empty for the first group).

## Figures and rules

`reproduce.py` prints every cell of Table 4, the share of the raw files that were published (73.5 %), the
on-time share with thresholds of 900 s and 3 600 s, the median and P95 delay of the late frames (90.5 h;
169.9 h; P95 = `sorted(x)[round(0.95 n) − 1]`), the split of the slots without raw file (2 016 in 1–7 July
+ 416), the days of sustained operation (≥ 280 frames; on-time share; the 14 days in which fewer than half
of the frames were on time; threshold of 245 frames), the reconciliation of the 74 frames and of the
steady-state sample (13 055 of the 13 133 on-time frames), and the two bursts. A **burst** is a group of
raw files that reached the node more than 30 min after their scan, grouped by arrival time with gaps of at
most 30 min; the two groups of more than 100 files are the April and May bursts. The interruption is the
time from the first delayed scan to the first arrival of the group; the release, from the first to the last
arrival.

A live volume of the bursts is a late frame inside a burst window whose raw file reached the node within
600 s; the 63 such volumes were published 10.4–46.3 min after their nominal time (10–46 min in the article).

## Note

The node clock runs on UTC−5; node times were converted to UTC. Published PNG file names
(`radar_loxx_YYYYMMDDHHMMSS.png`) carry the **local** nominal time.
