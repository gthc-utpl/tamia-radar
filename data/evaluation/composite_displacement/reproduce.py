"""Recompute the geometric and temporal displacement of the LOXX multi-elevation composite
(event of 26-27 June 2026) from the CSV files in this folder.
Standard library only. Run:  python reproduce.py
Prints  computed | article or supplementary check | match  for each figure. A figure that the data do not reproduce and
whose difference is explained in README.md is printed as NOT REPRODUCED and does not stop the run;
the exit status is 1 only if some other figure does not match.
"""
import csv
import math
import os
import statistics as st
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL, NOTREP = [], []
T = "Sec. 4.6"
LET = "supplementary check (not in the article)"


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def show(label, value, paper, where, known=False):
    ok = value == paper
    status = "yes" if ok else ("NOT REPRODUCED" if known else "NO")
    print(f"{label:66s} {value:>18s} | {paper:>18s} | {status}   [{where}]")
    if not ok:
        (NOTREP if known else FAIL).append(label)


def pct(x, q):
    """Percentile with linear interpolation (as numpy.percentile)."""
    x = sorted(x); k = (len(x) - 1) * q / 100.0; f = math.floor(k); c = min(f + 1, len(x) - 1)
    return x[f] + (x[c] - x[f]) * (k - f)


def flat(r_m, th):
    """Displacement of placing slant range r at horizontal distance r instead of r cos(theta)."""
    return r_m * (1 - math.cos(math.radians(th)))


print("== Geometric displacement (formula; geometric_displacement_by_range.csv)")
show("4.5 deg sweep at 70 km: r(1 - cos theta) (m)", f"{flat(70000, 4.5):.0f}", "216", T)
show("   same in output pixels of 200 m", f"{flat(70000, 4.5) / 200:.1f}", "1.1", f"{T} (about one pixel)")
show("4.5 deg sweep at 7.7 / 20 / 30 / 70 km (m)", " / ".join(f"{flat(r * 1000, 4.5):.0f}" for r in (7.7, 20, 30, 70)), "24 / 62 / 92 / 216", LET)
show("sweeps <= 1.5 deg, largest displacement within 70 km (m)", f"{flat(70000, 1.5):.1f} < 25", "24.0 < 25", LET)
show("range beyond which the 4.5 deg sweep exceeds 100 m (km)", f"{100 / (1 - math.cos(math.radians(4.5))) / 1000:.0f}", "32", LET)
g = {(r["slant_range_km"], r["elevation_deg"]): r for r in rows("geometric_displacement_by_range.csv")}
show("table row 70 km, 4.5 deg: flat_vs_0deg_m", g[("70", "4.5")]["flat_vs_0deg_m"], "215.8", "table check")

print("== Radial displacement weighted by echo (radial_displacement_histogram_2026-06-26.csv)")
h = [(int(r["radial_displacement_m"]), int(r["echo_pixels"])) for r in rows("radial_displacement_histogram_2026-06-26.csv")]
n = sum(c for _, c in h)
mean = sum(x * c for x, c in h) / n
acc, p95 = 0, None
for x, c in h:
    acc += c
    if p95 is None and acc / n >= 0.95:
        p95 = x
show("mean radial displacement (m)", f"{mean:.0f}", "33", T)
show("95th percentile (m)", str(p95), "102", T)

print("== Sweep timing (sweep_timing_2026-06-26.csv)")
sw = rows("sweep_timing_2026-06-26.csv")
vol = {}
for r in sw:
    vol.setdefault(r["filename"], []).append(r)
ts = lambda s: datetime.fromisoformat(s)  # noqa: E731
sep, dur, gaps, span, order = set(), set(), set(), set(), set()
for f, ss in vol.items():
    ss.sort(key=lambda r: ts(r["sweep_start_utc"]))
    order.add(" ".join(r["elevation_deg"] for r in ss))
    sep.add((ts(ss[-1]["sweep_start_utc"]) - ts(ss[0]["sweep_start_utc"])).total_seconds())
    span.add((ts(ss[-1]["sweep_end_utc"]) - ts(ss[0]["sweep_start_utc"])).total_seconds())
    dur.update(int(r["duration_s"]) for r in ss)
    gaps.update((ts(b["sweep_start_utc"]) - ts(a["sweep_end_utc"])).total_seconds() for a, b in zip(ss, ss[1:]))
show("volumes; sweeps per volume", f"{len(vol)}; {sorted(set(len(v) for v in vol.values()))}", "311; [5]", "Section 4.6 (311 volumes)")
show("sweep order (all volumes)", "; ".join(sorted(order)), "-1.5 0.0 1.5 3.0 4.5", f"{T} (lowest to highest)")
show("duration of one sweep (s)", "; ".join(str(x) for x in sorted(dur)), "54", T)
show("pause between consecutive sweeps (s)", f"{min(gaps):.0f}-{max(gaps):.0f}", "1-2", T)
show("start of first to start of last sweep (s)", "; ".join(f"{x:.0f}" for x in sorted(sep)), "223", f"{T}; Sec. 5.4")
show("start of first to end of last sweep (min)", "; ".join(f"{x / 60:.1f}" for x in sorted(span)), "4.6", T)

print("== Echo motion (echo_motion_vectors_2026-06-26.csv)")
vv = rows("echo_motion_vectors_2026-06-26.csv")
v = [math.hypot(int(r["dx_px"]), int(r["dy_px_down"])) * 200 / float(r["dt_s"])
     for r in vv if float(r["peak_correlation"]) >= 0.5 and r["at_search_edge"] == "0"]
print(f"   valid vectors (peak >= 0.5, not at the search edge): {len(v)} (17 432 in the original run; see README)")
show("echo speed: median (m/s)", f"{st.median(v):.1f}", "6.8", T)
show("echo speed: 95th percentile (m/s)", f"{pct(v, 95):.1f}", "14.8", T)
d = [x * 223 for x in v]
show("displacement over 223 s: median (km)", f"{st.median(d) / 1000:.1f}", "1.5", T)
show("displacement over 223 s: 95th percentile (km)", f"{pct(d, 95) / 1000:.1f}", "3.3", T)

print()
if NOTREP:
    print(f"{len(NOTREP)} figure(s) not reproduced, explained in README.md: " + "; ".join(NOTREP))
print(("all other figures match" if NOTREP else "all figures match") if not FAIL else f"{len(FAIL)} figure(s) do not match: " + "; ".join(FAIL))
sys.exit(1 if FAIL else 0)
