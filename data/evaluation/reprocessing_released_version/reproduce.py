"""Controlled reprocessing on the LOXX node with the released version (procedure B of the article).

Recomputes, from the CSV files of this folder, the processing figures of Sections 3.4 and 4.3 (Tables 6
and 7 of the article: per-stage time and time by type of day) and the related numbers of Sections 4.2 and 5. Standard library only (Python 3.8+).
Run:  python reproduce.py      Exit code 0 if every reproduced figure matches; 1 otherwise.

Definitions (as in the article):
  valid frame      exit_code = 0 and png_bytes > 0
  processing time  decompression_s + chain_s + cleanup_s   (the pipeline, without interpreter start-up)
  wall time        wall_s: the whole child process, interpreter start-up and library loading included
  P95              sorted(x)[int(0.95 * n)] for the period sample; linear interpolation (numpy default)
                   for the table by type of day
"""
import csv
import os
import statistics as st
import sys
from decimal import Decimal, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
GUAXX_MEAN_MS = 65.8         # GUAXX mean per frame, from ../guaxx_reprocessing.csv (checked below if present)


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def fl(r, k):
    return float(r[k])


def total(r):
    return fl(r, "decompression_s") + fl(r, "chain_s") + fl(r, "cleanup_s")


def hu(x, nd=1):
    """Round half up (the article rounds 12.25 s to 12.3 s)."""
    return str(Decimal(repr(x)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def p95_rank(x):
    x = sorted(x)
    return x[int(0.95 * len(x))]


def p95_lin(x):
    return st.quantiles(x, n=100, method="inclusive")[94]


def pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return sxy / (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5


results = []


def show(label, calc, paper, where, ok=None, status=None):
    if status is None:
        status = "OK" if (ok if ok is not None else calc == paper) else "MISMATCH"
    results.append(status)
    print("%-60s %-30s %-30s %-9s %s" % (label, calc, paper, status, where))


print("%-60s %-30s %-30s %-9s %s" % ("figure", "calculated", "published", "status", "source"))
H = rows("loxx_reprocessing_hourly_released.csv")
V = [r for r in H if r["exit_code"] == "0" and int(r["png_bytes"]) > 0]
print("== Hourly sample of the evaluation period (loxx_reprocessing_hourly_released.csv)")
bad10 = [r for r in H if r not in V]
show("sampled; valid; without image", "%d; %d; %d" % (len(H), len(V), len(bad10)), "1982; 1972; 10", "Sec. 3.4; Sec. 4.3")
show("   the ten without image: within the April/May bursts", "%d of 10" % sum(
    ("2026-04-18" <= r["scan_start_utc"][:10] <= "2026-04-24") or ("2026-05-21" <= r["scan_start_utc"][:10] <= "2026-05-27") for r in bad10),
     "10 of 10 (after the Apr/May interruptions)", "Sec. 4.3", ok=all(("2026-04-18" <= r["scan_start_utc"][:10] <= "2026-04-24") or
                                                            ("2026-05-21" <= r["scan_start_utc"][:10] <= "2026-05-27") for r in bad10))
T = [total(r) for r in V]
show("processing time: mean (median; P95; max) s", "%.2f (%.2f; %.1f; %.1f)" % (st.mean(T), st.median(T), p95_rank(T), max(T)),
     "4.85 (3.41; 12.5; 40.7)", "Sec. 4.3; Sec. 3.4")
W = [fl(r, "wall_s") for r in V]
show("wall time incl. start-up: mean (median; P95; max) s", "%.2f (%.2f; %.1f; %.1f)" % (st.mean(W), st.median(W), p95_rank(W), max(W)),
     "5.90 (4.46; 13.6; 41.7)", "Sec. 4.3")
show("   DBZH processing incl. start-up in the latency table (s)", "%.1f" % st.mean(W), "5.9", "Table 5")

STAGES = [("Decompression", ["decompression_s"], "64.5 / 32.7 / 1.3"),
          ("DBZH extraction + median filter", ["extraction_s", "median_filter_s"], "2106.9 / 631.5 / 43.4"),
          ("Clutter correction + gap filling", ["clutter_s", "gap_filling_s"], "1182.4 / 2293.1 / 24.4"),
          ("Polar-to-Cartesian + georeferencing", ["projection_s"], "1379.6 / 2115.5 / 28.4"),
          ("PNG generation and encoding", ["png_s"], "98.2 / 5.3 / 2.0")]
mt = st.mean(T) * 1000
stage_vals = {}
measured_sum = [0.0] * len(V)
for name, cols, paper in STAGES:
    v = [1000 * sum(fl(r, c) for c in cols) for r in V]
    stage_vals[name] = v
    measured_sum = [a + b for a, b in zip(measured_sum, v)]
    show("Table 6 %s: mean / sd / %% (ms)" % name, "%.1f / %.1f / %.1f" % (st.mean(v), st.stdev(v), 100 * st.mean(v) / mt), paper,
         "Table 6")
other = [1000 * t - m for t, m in zip(T, measured_sum)]
show("Table 6 Other operations: mean / sd / % (ms)", "%.1f / %.1f / %.1f" % (st.mean(other), st.stdev(other), 100 * st.mean(other) / mt),
     "22.9 / 4.0 / 0.5", "Table 6")
show("Table 6 Total per frame: mean / sd (ms)", "%.1f / %.1f" % (mt, 1000 * st.stdev(T)), "4854.4 / 4389.3", "Table 6")
cg, pj = stage_vals["Clutter correction + gap filling"], stage_vals["Polar-to-Cartesian + georeferencing"]
show("sd/mean: clutter + gap filling; projection", "%.1f; %.1f" % (st.stdev(cg) / st.mean(cg), st.stdev(pj) / st.mean(pj)), "1.9; 1.5",
     "Sec. 4.3")
png = [float(r["png_bytes"]) for r in V]
show("Pearson r with PNG size: projection; clutter; total", "%.2f; %.2f; %.2f" % (pearson(pj, png), pearson(cg, png), pearson(T, png)),
     "0.95; 0.85; 0.91", "Sec. 4.3")
mf = [1000 * fl(r, "median_filter_s") for r in V]
show("2-D median filter, mean (s)", "%.1f" % (st.mean(mf) / 1000), "2.1", "Sec. 4.3")
top = sorted(V, key=total, reverse=True)[:10]
show("ten largest: range (s); on 9 June", "%.0f-%.0f; %d of 10" % (total(top[-1]), total(top[0]), sum(r["scan_start_utc"].startswith("2026-06-09") for r in top)),
     "30-41; 7 of 10", "Sec. 4.3")
show("mean and worst case as % of the 300-s interval", "%.1f%%; %.1f%%" % (100 * st.mean(T) / 300, 100 * max(T) / 300), "1.6%; 13.6%",
     "Sec. 4.2-4.3")
show("frames below one seventh of the interval", "%d of %d" % (sum(t < 300 / 7 for t in T), len(T)), "1972 of 1972", "Sec. 4.3")
cpu_frac = [(fl(r, "cpu_user_s") + fl(r, "cpu_system_s")) / fl(r, "in_process_s") for r in V]
show("CPU time / elapsed time in the process: max (single core)", "%.2f" % max(cpu_frac), "< 1 (single-threaded)", "Sec. 4.3",
     ok=max(cpu_frac) < 1)
pm = [fl(r, "peak_mem_mib") for r in V]
show("peak memory per process: median (max) MiB", "%.0f (%.1f)" % (st.median(pm), max(pm)), "~199", "Sec. 4.3",
     ok=round(st.median(pm)) == 199)
gpath = os.path.join(os.path.dirname(HERE), "guaxx_reprocessing.csv")
if os.path.exists(gpath):
    with open(gpath, encoding="utf-8", newline="") as f:
        g = st.mean(float(r["total_ms"]) for r in csv.DictReader(f))
    show("   GUAXX mean per frame (../guaxx_reprocessing.csv), ms", "%.1f" % g, "65.8", "Sec. 4.3")
    GUAXX_MEAN_MS = g
show("LOXX / GUAXX processing time", "%.0f" % (mt / GUAXX_MEAN_MS), "74", "Sec. 4.3; Sec. 5.2")
kib = [p / 1024 for p in png]
show("output PNG: mean (median; max) KiB", "%.1f (%.1f; %.1f)" % (st.mean(kib), st.median(kib), max(kib)), "9.7 (7.0; 55.5)",
     "Sec. 4.3; Sec. 5.1")
show("images of a 288-scan day at the mean size (MiB)", "%.1f" % (288 * st.mean(kib) / 1024), "2.7", "Sec. 5.1")

print("== Full 5-min cadence, 14-26 June 2026 (loxx_reprocessing_june_full_released.csv)")
F = rows("loxx_reprocessing_june_full_released.csv")
FV = [r for r in F if r["exit_code"] == "0" and int(r["png_bytes"]) > 0]
days = sorted({r["scan_start_utc"][:10] for r in FV})
show("days; volumes; valid", "%d; %d; %d" % (len(days), len(F), len(FV)), "13; 3744; 3744", "Sec. 3.4")
show("mean processing time, full cadence vs hourly sample (s)", "%.2f vs %.2f" % (st.mean(total(r) for r in FV), st.mean(T)), "4.71 vs 4.85",
     "Sec. 3.4")
hourly_names = {r["filename"] for r in H}
sub = [total(r) for r in FV if r["filename"] in hourly_names]
print("   (same 13 days, hourly subsample of this run: N = %d, mean %.2f s)" % (len(sub), st.mean(sub)))

print("== By type of day, 12 days x 72 volumes (loxx_reprocessing_by_day_type.csv)")
D = [r for r in rows("loxx_reprocessing_by_day_type.csv") if r["exit_code"] == "0" and int(r["png_bytes"]) > 0]
TABLE = [("clear_air", "4; 288; 3.8 / 4.3 / 6.8; 3.3; 199"), ("light_rain", "3; 216; 4.8 / 7.0 / 9.7; 4.3; 199"),
         ("moderate_rain", "1; 72; 6.0 / 8.6 / 9.8; 5.3; 199"), ("widespread_rain", "2; 144; 12.8 / 26.5 / 31.0; 12.3; 199"),
         ("convective", "2; 144; 16.3 / 34.7 / 40.3; 15.7; 199")]
cpu_below = True
for k, paper in TABLE:
    s = [r for r in D if r["day_type"] == k]
    w = [fl(r, "wall_s") for r in s]
    cpu = [fl(r, "cpu_user_s") + fl(r, "cpu_system_s") for r in s]
    cpu_below &= st.median(cpu) < st.median(w)
    show("Table 7 %s: days; volumes; wall med / P95 / max; CPU; MiB" % k,
         "%d; %d; %s / %s / %s; %s; %s" % (len({r["scan_start_utc"][:10] for r in s}), len(s), hu(st.median(w)), hu(p95_lin(w)), hu(max(w)),
                                          hu(st.median(cpu)), hu(st.median(fl(r, "peak_mem_mib") for r in s), 0)),
         paper, "Table 7")
show("all 864 volumes produced an image; largest value % of 300 s", "%d; %.1f%%" % (len(D), 100 * max(fl(r, "wall_s") for r in D) / 300),
     "864; 13.4%", "Sec. 4.3")
show("median CPU below the median elapsed time in every class", str(cpu_below), "True", "Sec. 4.3")

bad = [s for s in results if s == "MISMATCH"]
print("\n%d figures checked: %d OK, %d mismatch, %d not reproduced" % (
    len(results), results.count("OK"), len(bad), results.count("NOT REPRODUCED")))
sys.exit(1 if bad else 0)
