"""Recompute the figures of the clutter-rule sensitivity analysis from the CSV files in this folder.
Standard library only. Run:  python reproduce.py
Prints  computed | article or supplementary check | match  for each figure; exits with status 1 if any figure does not match.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = []
T = "Sec. 4.5"
LET = "supplementary check (not in the article)"


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def show(label, value, paper, where):
    ok = value == paper
    print(f"{label:62s} {value:>24s} | {paper:>24s} | {'yes' if ok else 'NO'}   [{where}]")
    if not ok:
        FAIL.append(label)


def total(rs):
    out = {}
    for r in rs:
        for k, v in r.items():
            if k != "filename":
                out[k] = out.get(k, 0) + int(v)
    return out


clear = rows("clear_air_leave_one_out_cells.csv")
rain = rows("precipitation_event_cells.csv")
C, P = total(clear), total(rain)


def ref(name):
    return name.replace("production_floor_", "uncorrected_floor_").replace("linear_floor_", "uncorrected_floor_") \
        if "floor_" in name else "uncorrected"


def metrics(name):
    """clear-air reduction (%), clear-air residual (cells), echo kept in precipitation (%)."""
    return 100 * (1 - C[name] / C[ref(name)]), C[name], 100 * P[name] / P[ref(name)]


def fmt(vals, nd):
    lo, hi = min(vals), max(vals)
    return f"{lo:.{nd}f}-{hi:.{nd}f}" if nd else f"{lo:,}-{hi:,}".replace(",", " ")


print("== Data (clear_air_leave_one_out_cells.csv, precipitation_event_cells.csv)")
show("clear-air scans; precipitation volumes", f"{len(clear)}; {len(rain)}", "27; 311", f"{T}; Table 11")
print(f"   (uncorrected composite cells: clear air {C['uncorrected']}, precipitation {P['uncorrected']}; not quoted)")

print("== Table 11 and the range of each parameter (supplementary check)")
r, n, k = metrics("production")
show("production rule: clear-air reduction; residual; echo kept", f"{r:.2f}%; {n}; {k:.1f}%", "99.06%; 10125; 65.0%", "Table 11")
r, n, k = metrics("linear")
show("linear subtraction (floor 8): reduction; residual; kept", f"{r:.2f}%; {n}; {k:.1f}%", "93.88%; 65979; 72.8%", "Table 11")
GROUPS = {"lower_branch_factor": ["production"] + [f"lower_branch_factor_{w}" for w in (1.0, 1.3, 1.5, 1.75, 2.25, 2.5)],
          "upper_branch_factor": ["production"] + [f"upper_branch_factor_{s}" for s in (0.0, 0.25, 0.75, 1.0)],
          "ratio": ["production"] + [f"ratio_{x}" for x in (1.5, 2.5, 3.0)],
          "production_floor": ["production"] + [f"production_floor_{t}" for t in (4.0, 6.0, 10.0, 12.0)],
          "linear_floor": [f"linear_floor_{t}" for t in (4.0, 6.0, 10.0, 12.0)]}
PUB = {"lower_branch_factor": ("98.95-99.06", "10 125-11 337", "65.0-66.7"),
       "upper_branch_factor": ("99.05-99.07", "10 008-10 194", "64.7-65.2"),
       "ratio": ("98.89-99.12", "9 527-12 010", "63.2-67.3"),
       "production_floor": ("98.73-99.34", "5 523-14 955", "65.0-66.3"),
       "linear_floor": ("92.05-95.31", "39 241-93 900", "73.0-74.0")}
for g, names in GROUPS.items():
    m = [metrics(x) for x in names]
    show(f"{g}: clear-air reduction (%)", fmt([x[0] for x in m], 2), PUB[g][0], LET)
    show(f"{g}: clear-air residual (cells)", fmt([x[1] for x in m], 0), PUB[g][1], LET)
    show(f"{g}: echo kept in precipitation (%)", fmt([x[2] for x in m], 1), PUB[g][2], LET)
allv = [metrics(x) for g in ("lower_branch_factor", "upper_branch_factor", "ratio", "production_floor") for x in GROUPS[g]]
show("production rule, all variations: clear-air reduction (%)", fmt([x[0] for x in allv], 2), "98.73-99.34", "Table 11")
show("production rule, all variations: clear-air residual (cells)", fmt([x[1] for x in allv], 0), "5 523-14 955", "Table 11")
show("production rule, all variations: echo kept (%)", fmt([x[2] for x in allv], 1), "63.2-67.3", f"Table 11; {T}")
show("   same, clear-air reduction at one decimal (%)", fmt([x[0] for x in allv], 1), "98.7-99.3", T)

print("== Comparison and parameter effects")
rp, np_, kp = metrics("production"); rl, nl, kl = metrics("linear")
show("linear / production clear-air residual (times)", f"{nl / np_:.1f}", "6.5", T)
show("linear minus production echo kept (percentage points)", f"{kl - kp:.1f}", "7.8", T)
show("echo kept, ratio 1.5 minus ratio 3.0 (percentage points)", f"{metrics('ratio_1.5')[2] - metrics('ratio_3.0')[2]:.0f}", "4", LET)
same = all(C[f"lower_branch_factor_{w}"] == C["production"] and P[f"lower_branch_factor_{w}"] == P["production"] for w in (1.75, 2.25, 2.5))
show("lower-branch factor 1.75-2.5 gives exactly the production output", str(same), "True", f"{LET}: factor 1.95 has no effect")
mx = max(float(r["reference_max_dbz"]) for r in rows("reference_map_summary.csv"))
v = f"{0.05 * mx:.2f}"
ok = 0.05 * mx < 3.6
print(f"{'lower branch: largest reference x 0.05 (dBZ), below 3.6':62s} {v:>24s} | {'below 3.6':>24s} | "
      f"{'yes' if ok else 'NO'}   [{LET}]")
if not ok:
    FAIL.append("lower-branch bound")

print("== Cells near the rule boundary (precipitation_event_boundary_cells.csv)")
B = total(rows("precipitation_event_boundary_cells.csv"))
show("echo cells >= 8 dBZ, five elevations (million)", f"{B['echo_cells_ge8'] / 1e6:.1f}", "81.3", LET)
show("echo over the clutter map (%)", f"{100 * B['over_map_ge8'] / B['echo_cells_ge8']:.1f}", "47.0", T)
show("cells over the map in the removal branch Z <= 2R (%)", f"{100 * B['removal_branch_ge8'] / B['over_map_ge8']:.1f}", "91.3", T)
show("within +-1 dBZ of Z = 2R: % of cells over the map; % of all echo",
     f"{100 * B['within_1db_of_boundary'] / B['over_map_ge8']:.2f}; {100 * B['within_1db_of_boundary'] / B['echo_cells_ge8']:.2f}",
     "2.65; 1.25", T)
show("   same, restricted to R >= 5.3 dBZ (jump visible in the product)",
     f"{100 * B['within_1db_of_boundary_ref_ge_5p33'] / B['over_map_ge8']:.2f}; {100 * B['within_1db_of_boundary_ref_ge_5p33'] / B['echo_cells_ge8']:.2f}",
     "2.30; 1.08", LET)

print()
print("all figures match" if not FAIL else f"{len(FAIL)} figure(s) do not match: " + "; ".join(FAIL))
sys.exit(1 if FAIL else 0)
