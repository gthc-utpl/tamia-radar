"""Controlled interruption of the node-to-API path on 8 December 2026 (LOXX node, production, released version).

Recomputes from the CSV files of this folder the figures quoted in Section 4.4 of the article and a few
supplementary checks that are not in the article (exact times, ranges, delays). All times are node-clock local time (UTC-5) unless the
column name ends in _utc. Standard library only (Python 3.8+). Run:  python reproduce.py
Exit code 0 if every reproduced figure matches; 1 otherwise.
"""
import csv
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def t(s):
    return datetime.fromisoformat(s)


def mmss(sec):
    return "%d min %d s" % (int(round(sec)) // 60, int(round(sec)) % 60)


results = []


def show(label, calc, paper, where, ok=None):
    status = "OK" if (ok if ok is not None else calc == paper) else "MISMATCH"
    results.append(status)
    print("%-58s %-30s %-30s %-9s %s" % (label, calc, paper, status, where))


print("%-58s %-30s %-30s %-9s %s" % ("figure", "calculated", "published", "status", "source"))
ev = {r["event"]: t(r["time_local"]) for r in rows("interruption_events.csv")}
T0, T1 = ev["path_blocked_T0"], ev["path_restored_T1"]
show("interruption: start - end (local)", "%s-%s" % (T0.strftime("%H:%M:") + "%02d" % round(T0.second + T0.microsecond / 1e6),
                                                     T1.strftime("%H:%M:") + "%02d" % round(T1.second + T1.microsecond / 1e6)),
     "01:00:32-01:30:55", "supplementary check (not in the article)")
show("interruption: duration", mmss((T1 - T0).total_seconds()), "30 min 23 s", "Sec. 4.4")

vol = rows("processing_per_volume.csv")
during = [v for v in vol if v["phase"] == "during"]
show("volumes scanned (detected) during the interruption", str(len(during)), "6", "Sec. 4.4",
     ok=len(during) == 6 and all(T0 <= t(v["detected_local"]) <= T1 for v in during))
show("   of which processed locally (PNG written)", "%d of %d" % (sum(v["png_written_local"] != "" for v in during), len(during)),
     "6 of 6", "Sec. 4.4")
before = [float(v["detection_to_png_written_s"]) for v in vol if v["phase"] == "before"]
dur = [float(v["detection_to_png_written_s"]) for v in during]
show("detection -> PNG written, before / during (s)", "%.1f-%.1f / %.1f-%.1f" % (min(before), max(before), min(dur), max(dur)),
     "14.4-16.8 / 14.1-17.6", "supplementary check (not in the article)")
show("   mean before / during (s): 'did not change'", "%.1f / %.1f" % (sum(before) / len(before), sum(dur) / len(dur)),
     "unchanged", "Sec. 4.4", ok=abs(sum(before) / len(before) - sum(dur) / len(dur)) < 1.5)

fd = rows("frame_delivery.csv")
held_utc = {v["scan_start_utc"] for v in during}          # frame timestamp_utc = scan start of its volume
held = [f for f in fd if f["timestamp_utc"] in held_utc]
show("frames held in the queue at the end of the interruption", str(len(held)), "6", "Sec. 4.4",
     ok=len(held) == 6 and all(f["path"] == "queue" for f in held))
ok_order = [f["timestamp_local"] for f in sorted(held, key=lambda f: (f["http_201_at_node_local"], int(f["api_id"])))] == \
    sorted(f["timestamp_local"] for f in held)
show("delivered after the link returned; in chronological order", "%d of %d; %s" % (
    sum(f["http_201_count"] == "1" and t(f["http_201_at_node_local"]) > T1 for f in held), len(held), ok_order),
    "6 of 6; True", "Sec. 4.4")
api = rows("api_frames_after_test.csv")
ts_api = [r["timestamp_local"] for r in api]
gaps = sum((t(b) - t(a)).total_seconds() != 300 for a, b in zip(ts_api, ts_api[1:]))
dup = len(ts_api) - len(set(ts_api))
lost = sum(f["timestamp_local"] not in ts_api for f in held)
show("duplicated / lost frames (public API listing)", "%d / %d" % (dup, lost), "0 / 0", "Sec. 4.4; Sec. 4.1", ok=(dup == 0 and lost == 0 and gaps == 0))
show("   one HTTP 201 per frame at the node", str(all(f["http_201_count"] == "1" for f in fd)), "True", "(consistency check)")
d201 = [t(f["http_201_at_node_local"]) for f in held]
show("time to deliver the queued frames (node log, 1-s resolution)", "%d s" % (max(d201) - min(d201)).total_seconds(), "about 1 s",
     "Sec. 4.4", ok=(max(d201) - min(d201)).total_seconds() <= 1.5)
show("time from link restoration to empty queue", mmss((ev["queue_file_empty"] - T1).total_seconds()), "4 min 34 s",
     "Sec. 4.4")
show("   the backlog left with the next volume (detected - T1)", mmss((ev["next_volume_detected"] - T1).total_seconds()),
     "most of that time", "Sec. 4.4", ok=(ev["next_volume_detected"] - T1).total_seconds() > 0.9 * (ev["queue_file_empty"] - T1).total_seconds())
qd = [int(f["publication_delay_s"]) for f in held]
nd = [int(f["publication_delay_s"]) for f in fd if f["path"] == "direct"]
show("publication delay, queued frames (normal operation) s", "%d-%d (%d-%d)" % (min(qd), max(qd), min(nd), max(nd)),
     "628-2127 (324-328)", "supplementary check (not in the article)")

print("== Simulated long outage (uploader test suite with a mock API)")
s = rows("simulated_long_outage.csv")[0]
show("longest simulated outage: hours; frames delivered in order", "%g h; %s of %s; %s" % (
    float(s["simulated_hours"]), s["frames_delivered_after_recovery"], s["frames_expected"], s["in_chronological_order"]),
    "8 h; 97 of 97; True", "supplementary check (not in the article)")

bad = [x for x in results if x == "MISMATCH"]
print("\n%d figures checked: %d OK, %d mismatch" % (len(results), results.count("OK"), len(bad)))
sys.exit(1 if bad else 0)
