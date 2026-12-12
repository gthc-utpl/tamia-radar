"""Recompute the figures of the indicative comparison of the LOXX and GUAXX radars in their common
coverage area from the CSV files in this folder.
Standard library only. Run:  python reproduce.py
Prints  computed | article or supplementary check | match  for each figure; exits with status 1 if any figure does not match.
"""
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = []
T = "Sec. 4.6"
LET = "supplementary check (not in the article)"
OVERLAP_CELLS = 209688          # 200-m cells of the overlap, clutter footprint of LOXX excluded (grid definition)
CELL_KM2 = 0.04
OVERLAP_KM2 = OVERLAP_CELLS * CELL_KM2
MIN_KM2 = 4.0                   # a pair "with echo": at least 100 cells (4 km2) with echo
MIN_PAIRS = 3                   # a day "with echo": at least 3 pairs with echo


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def show(label, value, paper, where):
    ok = value == paper
    print(f"{label:62s} {value:>14s} | {paper:>14s} | {'yes' if ok else 'NO'}   [{where}]")
    if not ok:
        FAIL.append(label)


def pearson(x, y):
    n = len(x); mx = sum(x) / n; my = sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return sxy / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))


P = rows("radar_comparison_pairs.csv")


def sel(pairing, rot):
    return [r for r in P if r["pairing"] == pairing and r["rotation_deg"] == str(rot)]


L, G_A, G_B = "loxx_echo_km2", "guaxx_echo_km2_without_11db", "guaxx_echo_km2_with_11db"
main0, main36 = sel("main_5min", 0), sel("main_5min", 36)
ctrl0 = sel("control_shift_3h", 0)
col = lambda rs, c: [float(r[c]) for r in rs]  # noqa: E731

print("== Overlap and pairs (radar_comparison_pairs.csv)")
show("overlap area (km2, rounded to hundreds)", f"{round(OVERLAP_KM2, -2):.0f}", "8400", f"{T} (grid constant)")
days = sorted(set(r["date_utc"] for r in main0))
show("days with data from both radars", str(len(days)), "16", T)
months = sorted(set(d[:7] for d in days))
show("months", ", ".join(months), "2025-04, 2025-05, 2026-02, 2026-04, 2026-06", T)
show("pairs of scans within 5 min", str(len(main0)), "2440", T)
show("same pairs with the azimuth offset removed", str(len(main36)), "2440", "consistency")

print("== Detection by day (pairs, as published; GUAXX with the 11 dB added at the node)")
both = 0
for d in days:
    rs = [r for r in main0 if r["date_utc"] == d]
    nl = sum(1 for x in col(rs, L) if x >= MIN_KM2); ng = sum(1 for x in col(rs, G_B) if x >= MIN_KM2)
    both += nl >= MIN_PAIRS and ng >= MIN_PAIRS
show("days on which both radars detected echo in the overlap", f"{both} of {len(days)}", "15 of 16", T)
dd = {(r["date_utc"], r["rotation_deg"]): r for r in rows("radar_comparison_per_day.csv")}
show("   same, from radar_comparison_per_day.csv", f"{sum(1 for d in days if dd[(d, '0')]['day_echo_with_11db'] == 'both')} of {len(days)}",
     "15 of 16", "table check")
show("   same, GUAXX without the 11 dB", f"{sum(1 for d in days if dd[(d, '0')]['day_echo_without_11db'] == 'both')} of {len(days)}",
     "15 of 16", "robustness")

print("== Area with echo")
show("Pearson r of the echo area, as published", f"{pearson(col(main0, L), col(main0, G_B)):.2f}", "0.51", T)
show("Pearson r with the azimuth offset removed", f"{pearson(col(main36, L), col(main36, G_B)):.2f}", "0.74", T)
show("Pearson r, control with GUAXX shifted by 3 h", f"{pearson(col(ctrl0, L), col(ctrl0, G_B)):.2f}", "0.27", LET)
fa = 100 * sum(col(main0, G_A)) / len(main0) / OVERLAP_KM2
fb = 100 * sum(col(main0, G_B)) / len(main0) / OVERLAP_KM2
fl = 100 * sum(col(main0, L)) / len(main0) / OVERLAP_KM2
show("GUAXX mean echo, % of overlap (without / with the 11 dB)", f"{fa:.1f}-{fb:.1f}", "1.5-1.9", T)
show("LOXX mean echo, % of overlap", f"{fl:.1f}", "12.7", T)

print()
print("all figures match" if not FAIL else f"{len(FAIL)} figure(s) do not match: " + "; ".join(FAIL))
sys.exit(1 if FAIL else 0)
