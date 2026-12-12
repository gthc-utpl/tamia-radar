"""Recompute the figures of the clutter validation on independent days from the CSV files in this folder.
Standard library only. Run:  python reproduce.py
Prints  computed | article | match  for each figure. A figure that the data do not reproduce and
whose difference is explained in README.md is printed as NOT REPRODUCED and does not stop the run;
the exit status is 1 only if some other figure does not match.
"""
import csv
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL, NOTREP = [], []


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def show(label, value, paper, ok, where, known=False):
    status = "yes" if ok else ("NOT REPRODUCED" if known else "NO")
    print(f"{label:66s} {value:>22s} | {paper:>18s} | {status}   [{where}]")
    if not ok:
        (NOTREP if known else FAIL).append(label)


def rng(vals, nd, scale=1.0):
    lo, hi = min(vals) * scale, max(vals) * scale
    return f"{lo:.{nd}f}-{hi:.{nd}f}"


def signed(x, nd=2):
    return f"{x:+.{nd}f}"


scan = rows("clutter_independent_days_per_scan.csv")
DAYS = []
for r in scan:
    if r["date_utc"] not in DAYS:
        DAYS.append(r["date_utc"])
TYPE = {r["date_utc"]: r["day_type"] for r in scan}
CLEAR = [d for d in DAYS if TYPE[d] == "clear_air"]
PREC = [d for d in DAYS if TYPE[d] != "clear_air"]
INT = ("echo_px_before", "echo_px_after", "inside_footprint_before", "inside_footprint_after",
       "outside_footprint_before", "outside_footprint_after", "footprint_px")
day = {}
for r in scan:
    k = (r["map"], r["date_utc"])
    s = day.setdefault(k, dict({c: 0 for c in INT}, n=0, after=[], fp=[], out_after=[]))
    for c in INT:
        s[c] += int(r[c])
    s["n"] += 1
    s["after"].append(int(r["echo_px_after"]))
    s["fp"].append(int(r["footprint_px"]))
    s["out_after"].append(int(r["outside_footprint_after"]))


def red_in(m, d):
    s = day[(m, d)]; return 100 * (1 - s["inside_footprint_after"] / s["inside_footprint_before"])


def red_tot(m, d):
    s = day[(m, d)]; return 100 * (1 - s["echo_px_after"] / s["echo_px_before"])


def out_share(m, d):
    s = day[(m, d)]; return 100 * s["outside_footprint_before"] / s["echo_px_before"]


def out_change(m, d):
    s = day[(m, d)]; return 100 * (s["outside_footprint_after"] / s["outside_footprint_before"] - 1)


S6, S7, S8 = "Sec. 3.4 (procedure C)", "Sec. 4.5", "Sec. 5.4"
print("== Design (clutter_independent_days_per_scan.csv)")
n = [day[("dec2025", d)]["n"] for d in DAYS]
show("days; scans per day; total scans", f"{len(DAYS)}; {sorted(set(n))}; {sum(n)}", "12; 288; 3 456",
     len(DAYS) == 12 and set(n) == {288} and sum(n) == 3456, f"{S6}; {S7}")
show("clear-air days; precipitation days", f"{len(CLEAR)}; {len(PREC)}", "4; 8", (len(CLEAR), len(PREC)) == (4, 8), S6)
fp = st.median([x for d in DAYS for x in day[("dec2025", d)]["fp"]])
dom = math.pi * (70.0 / 0.2) ** 2
show("footprint, share of the 70-km domain (%)", f"{100 * fp / dom:.1f}", "about 6", round(100 * fp / dom) == 6, S7)

print("== Clear-air days, December 2025 map")
v = [red_in("dec2025", d) for d in CLEAR]
show("reduction inside the footprint (%)", rng(v, 1), "97.5-98.7", rng(v, 1) == "97.5-98.7", S7)
v = [red_tot("dec2025", d) for d in CLEAR]
show("reduction over the whole product (%)", rng(v, 1), "93.5-96.9", rng(v, 1) == "93.5-96.9", S7)
v = [out_share("dec2025", d) for d in CLEAR]
show("uncorrected echo outside the footprint (%)", rng(v, 1), "1.3-4.1", rng(v, 1) == "1.3-4.1", S7)
v = [st.median(day[("dec2025", d)]["after"]) for d in CLEAR]
show("median residual per scan (px)", f"{min(v):.0f}-{max(v):.0f}", "252-436", f"{min(v):.0f}-{max(v):.0f}" == "252-436", S7)
z = sum(1 for d in CLEAR for x in day[("dec2025", d)]["after"] if x == 0)
show("clear-air scans with no residual pixel", str(z), "0", z == 0, S7)
v = [100 - red_in("dec2025", d) for d in CLEAR]
show("residual of the clutter pixels inside the footprint (%)", rng(v, 1), "1.3-2.5", rng(v, 1) == "1.3-2.5", S8)

print("== Clear-air days, September 2026 map")
v = [red_in("sep2026", d) for d in CLEAR]
show("reduction inside the footprint (%)", rng(v, 1), "97.7-99.1", rng(v, 1) == "97.7-99.1", S6)
v = [abs(red_in("sep2026", d) - red_in("dec2025", d)) for d in PREC]
show("precipitation days: max |difference| of reduction inside footprint (pp)", f"{max(v):.2f}", "at most 0.5",
     round(max(v), 1) <= 0.5, S6 + " (see note 1)")
v = [abs(red_tot("sep2026", d) - red_tot("dec2025", d)) for d in PREC]
print(f"   note 1: the same difference over the whole product reaches {max(v):.2f} pp; the article does not say "
      "which quantity it compares, so only the inside-footprint value is checked")

print("== Outside the footprint (Table 10, first column)")
PUB_OUT = {"2026-05-17": "-0.01", "2026-06-18": "-0.07", "2026-07-10": "-0.12", "2026-05-19": "-0.10",
           "2026-04-15": "+0.07", "2026-05-03": "+0.03", "2026-06-09": "+0.10", "2026-11-19": "+0.08"}
for d in PREC:
    c = signed(out_change("dec2025", d))
    show(f"  {d}: change in echo pixels outside the footprint (%)", c, PUB_OUT[d], c == PUB_OUT[d], "Table 10")
v = [out_change("dec2025", d) for d in PREC]
show("precipitation days: range of that change (%)", f"{min(v):+.2f} to {max(v):+.2f}", "-0.12 to +0.10",
     f"{min(v):+.2f} to {max(v):+.2f}" == "-0.12 to +0.10", S7)

print("== Precipitation removed (precipitation_removed_per_day.csv, December 2025 map)")
pr = {r["date_utc"]: r for r in rows("precipitation_removed_per_day.csv")}
bg = st.mean([x for d in CLEAR for x in day[("dec2025", d)]["out_after"]])
show("clear-air echo outside the footprint after correction (px/scan)", f"{bg:.0f}", "388 (method)", round(bg) == 388, "README")


def frac(d):
    r = pr[d]; s = day[("dec2025", d)]
    LB, UB, K, KL = (int(r[c]) for c in ("precip_removed_lower_px", "precip_removed_upper_px", "kept_inside_px", "kept_inside_labelled_px"))
    lout = sum(max(x - bg, 0) for x in s["out_after"])
    return dict(LB=LB, UB=UB, K=K, KL=KL, ncor=s["echo_px_after"], lout=lout, R=int(r["removed_inside_px"]),
                in_lo=100 * LB / (LB + K), in_hi=100 * UB / (UB + KL),
                fr_lo=100 * LB / (LB + s["echo_px_after"]), fr_hi=100 * UB / (UB + KL + lout))


PUB = {"2026-05-17": ("3.4-42.4", "0.7-8.7"), "2026-06-18": ("2.7-39.3", "0.8-11.1"), "2026-07-10": ("3.9-37.9", "1.4-13.7"),
       "2026-05-19": ("3.9-33.8", "1.4-12.3"), "2026-04-15": ("3.5-22.7", "0.3-2.4"), "2026-05-03": ("4.5-21.4", "0.9-4.7"),
       "2026-06-09": ("4.0-17.9", "0.4-2.1"), "2026-11-19": ("2.6-16.8", "0.3-2.3")}
F = {d: frac(d) for d in DAYS}
for d in PREC:
    a = f"{F[d]['in_lo']:.1f}-{F[d]['in_hi']:.1f}"; b = f"{F[d]['fr_lo']:.1f}-{F[d]['fr_hi']:.1f}"
    show(f"  {d} ({TYPE[d]}): removed inside footprint (%)", a, PUB[d][0], a == PUB[d][0], "Table 10")
    show(f"  {d} ({TYPE[d]}): removed, whole product (%)", b, PUB[d][1], b == PUB[d][1], "Table 10")
t = {k: sum(F[d][k] for d in PREC) for k in ("LB", "UB", "K", "KL", "ncor", "lout")}
a = f"{100 * t['LB'] / (t['LB'] + t['K']):.1f}-{100 * t['UB'] / (t['UB'] + t['KL']):.1f}"
b = f"{100 * t['LB'] / (t['LB'] + t['ncor']):.1f}-{100 * t['UB'] / (t['UB'] + t['KL'] + t['lout']):.1f}"
show("all eight days: removed inside footprint (%)", a, "3.7-22.7", a == "3.7-22.7", f"{S7}; Table 10")
show("all eight days: removed, whole product (%)", b, "0.5-3.5", b == "0.5-3.5", f"{S7}; Table 10; {S8}")
v = [F[d]["fr_hi"] for d in PREC if TYPE[d] in ("widespread_rain", "convective")]
show("widespread and convective days: upper estimate, whole product (%)", f"max {max(v):.1f}", "below 5", max(v) < 5, S7)
v = [F[d]["fr_hi"] for d in PREC if TYPE[d] == "light_rain"]
show("light-rain days: upper estimate, whole product (%)", rng(v, 0), "9-14", rng(v, 0) == "9-14", f"{S7}; {S8}")
v = [float(pr[d]["mean_reduction_kept_precip_db"]) for d in PREC]
show("mean reduction of precipitation echo kept inside footprint (dB)", rng(v, 1), "1.5-2.5", rng(v, 1) == "1.5-2.5", S7)
v = [100 * F[d]["LB"] / F[d]["R"] for d in CLEAR]
show("clear-air days: removed pixels flagged by the lower estimate (%)", f"max {max(v):.3f}", "less than 0.02", max(v) < 0.02, S7)
v = [100 * F[d]["UB"] / F[d]["R"] for d in CLEAR]
show("clear-air days: removed pixels flagged by the upper estimate (%)", rng(v, 1), "1.1-1.7", rng(v, 1) == "1.1-1.7", S7)

print("== Rain gauges (rain_gauge_daily_maximum.csv)")
g = {r["date_utc"]: r for r in rows("rain_gauge_daily_maximum.csv")}
v = [float(g[d]["max_daily_rain_mm"]) for d in CLEAR]
w = [int(g[d]["gauges_with_rain"]) for d in CLEAR]
show("clear-air days: max daily rain (mm); gauges with rain per day", f"{max(v):.1f}; {max(w)}", "1.2; one gauge",
     max(v) == 1.2 and max(w) <= 1, S6)
v = [float(g[d]["max_daily_rain_mm"]) for d in PREC if TYPE[d] in ("light_rain", "moderate_rain")]
show("light and moderate days: daily maximum (mm)", rng(v, 1), "0.3-5.4", rng(v, 1) == "0.3-5.4", S6)
v = [float(g[d]["max_daily_rain_mm"]) for d in PREC if TYPE[d] in ("widespread_rain", "convective")]
show("widespread and convective days: daily maximum (mm)", rng(v, 1), "10.7-64.3", rng(v, 1) == "10.7-64.3", S6)

print()
if NOTREP:
    print(f"{len(NOTREP)} figure(s) not reproduced, explained in README.md: " + "; ".join(NOTREP))
print(("all other figures match" if NOTREP else "all figures match") if not FAIL else f"{len(FAIL)} figure(s) do not match: " + "; ".join(FAIL))
sys.exit(1 if FAIL else 0)
