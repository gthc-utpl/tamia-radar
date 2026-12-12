"""Recompute the key figures of the TAMIA article from the CSV files in this folder, then run the
reproduction script of each subfolder. Standard library only (Python 3.8+). Run:

    python reproduce_key_figures.py

Part 1 checks the figures that come from the CSV files of this folder (production records of the
evaluation period, clutter leave-one-out, compositing, WebSocket and link tests). The processing figures
of the article (Tables 5-7, Sections 4.3 and 5) were measured with the released version of the software
and are checked in reprocessing_released_version/, not here: loxx_reprocessing_hourly.csv and
loxx_reprocessing_june_full.csv hold the earlier measurement with the node version of the evaluation period.
Part 2 runs the reproduce.py of each subfolder. The exit code is 0 only if every check of part 1 matches
and every subfolder script ends with exit code 0.
"""
import csv
import os
import statistics as st
import subprocess
import sys
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
P0, P1 = "2026-04-14", "2026-07-13"
SUBFOLDERS = ["reprocessing_released_version", "edge_vs_centralized", "retry_queue_interruption",
              "delivery_balance", "clutter_independent_days", "clutter_rule_sensitivity",
              "composite_displacement", "radar_comparison"]
results = []


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ts(s):
    s = s.replace("T", " ")
    if len(s) > 6 and s[-6] in "+-" and s[-3] == ":":
        s = s[:-6]
    return datetime.fromisoformat(s)


def p95(x):
    x = sorted(x); return x[int(round(0.95 * len(x))) - 1]


def hu(x, nd=0):
    """Round half up."""
    return str(Decimal(repr(x)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def show(label, value, paper, where, ok=None, status=None):
    """Print one figure. status: OK / MISMATCH, or INFO for a figure that is not checked."""
    if status is None:
        status = "OK" if (ok if ok is not None else value == paper) else "MISMATCH"
    results.append(status)
    print(f"{label:66s} {value:>34s}   article: {paper:<30s} {status:8s} [{where}]")


print("=" * 100)
print("Part 1: figures from the CSV files of this folder")
print("=" * 100)

fr = rows("frame_registry.csv")
print("== Table 3: availability (frame_registry.csv)")
for radar in ("loxx", "guaxx"):
    sel = [r for r in fr if r["radar_id"] == radar and P0 <= r["timestamp_local"][:10] <= P1]
    per_day = {}
    for r in sel:
        per_day[r["timestamp_local"][:10]] = per_day.get(r["timestamp_local"][:10], 0) + 1
    sust = {d: n for d, n in per_day.items() if n >= 280}
    show(f"{radar}: published frames", str(len(sel)), {"loxx": "17486", "guaxx": "2373"}[radar], "Table 3")
    show(f"{radar}: days with data / days >= 280 frames", f"{len(per_day)} / {len(sust)}",
         {"loxx": "67 / 54", "guaxx": "13 / 6"}[radar], "Table 3")
    show(f"{radar}: capture rate on sustained days (%)", f"{100 * sum(sust.values()) / (288 * len(sust)):.1f}",
         {"loxx": "99.9", "guaxx": "99.4"}[radar], "Table 3; Sec. 4.1")
    show(f"{radar}: published / expected on sustained days", f"{sum(sust.values())} / {288 * len(sust)}",
         {"loxx": "15542 / 15552", "guaxx": "1717 / 1728"}[radar], "Sec. 4.1")
    step = []
    for d in sust:
        t = sorted(ts(r["timestamp_local"]) for r in sel if r["timestamp_local"][:10] == d)
        step += [(b - a).total_seconds() for a, b in zip(t, t[1:])]
    show(f"{radar}: median spacing of the frames on sustained days (min)", f"{st.median(step) / 60:.2f}", "5.00", "Sec. 4.1")
    if radar == "guaxx":
        # The LOXX PNG sizes of the registry are those of the node version of the evaluation period; the
        # article gives the LOXX size of the released version (reprocessing_released_version/).
        sizes = [int(r["size_bytes"]) for r in sel]
        show(f"{radar}: mean PNG size in production (KiB)", f"{st.mean(sizes) / 1024:.1f}", "32.6", "Sec. 4.3")

print("== Section 4.2 and procedure A: steady-state interval nominal timestamp -> registration")
for radar in ("loxx", "guaxx"):
    sel = sorted([r for r in fr if r["radar_id"] == radar and P0 <= r["timestamp_utc"][:10] <= P1], key=lambda r: r["created_at"])
    lat, bursts, prev = [], 0, None
    for r in sel:
        c = ts(r["created_at"]); L = (c + timedelta(hours=5) - ts(r["timestamp_utc"])).total_seconds()
        if prev is not None and (c - prev).total_seconds() < 60:
            bursts += 1
        elif 3 <= L <= 600:
            lat.append(L)
        prev = c
    show(f"{radar}: mean +- sd (median; P95; N) s",
         f"{st.mean(lat):.1f} +- {st.stdev(lat):.1f} ({st.median(lat):.1f}; {p95(lat):.1f}; {len(lat)})",
         {"loxx": "299.3 +- 20.2 (293.0; 345.3; 13055)", "guaxx": "28.9 +- 9.5 (32.4; 38.2; 2373)"}[radar],
         "Sec. 4.2; Sec. 3.4 (A); Table 5")
    if radar == "loxx":
        show("loxx: frames registered in recovery bursts (< 60 s after the previous)", str(bursts), "-",
             "not in the article: it gives 4 353 late frames by the 600-s rule (Table 4, delivery_balance/)",
             status="INFO")

ar = rows("loxx_node_raw_arrival.csv")
d = [float(r["arrival_delay_s"]) for r in ar]
steady = [x for x in d if x <= 600]
show("LOXX arrival delay at node, mean +- sd (median; N)",
     f"{st.mean(steady):.0f} +- {st.pstdev(steady):.0f} ({st.median(steady):.1f}; {len(steady)})", "286 +- 21 (281.1; 19484)",
     "Table 5; Sec. 4.2")
show("   files excluded (arrived late)", str(len(d) - len(steady)), "4292", "Sec. 4.2")

print("== Section 4.3: GUAXX controlled reprocessing (guaxx_reprocessing.csv)")
tg = [float(r["total_ms"]) for r in rows("guaxx_reprocessing.csv")]
show("GUAXX total per frame, mean +- sd (median; max; N) ms",
     f"{st.mean(tg):.1f} +- {st.pstdev(tg):.1f} ({st.median(tg):.1f}; {max(tg):.1f}; {len(tg)})", "65.8 +- 8.7 (62.8; 108.4; 3390)",
     "Sec. 4.3; Sec. 3.4 (B)")
print("   (LOXX processing figures: see reprocessing_released_version/ in part 2)")

print("== Section 4.5: clutter leave-one-out (loxx_clutter_leave_one_out.csv)")
ho = rows("loxx_clutter_leave_one_out.csv")
b = sum(int(r["echo_px_before"]) for r in ho); a = sum(int(r["echo_px_after_heldout"]) for r in ho); i = sum(int(r["echo_px_after_insample"]) for r in ho)
show("echo px before; after held-out; after in-sample", f"{b}; {a}; {i}", "359842; 4395; 89", "Table 9")
show("reduction held-out / in-sample (%)", f"{100 * (1 - a / b):.2f} / {100 * (1 - i / b):.2f}", "98.78 / 99.98", "Table 9")
show("mean residual dBZ (mean of per-scan means)", f"{st.mean(float(r['residual_mean_dbz_heldout']) for r in ho):.1f}", "13.4", "Table 9")
res = [int(r["echo_px_after_heldout"]) for r in ho]
show("residual pixels per frame: min-max; mean", f"{min(res)}-{max(res)}; {hu(a / len(ho))}", "79-277; 157", "Sec. 4.5")

print("== Section 4.5 (procedure D): composite vs lowest beams (loxx_composite_vs_lowest_beam.csv)")
cp = rows("loxx_composite_vs_lowest_beam.csv")
n = sum(int(r["n_px_compared"]) for r in cp)
show("elevations per volume; lowest elevation", f"{sorted(set(r['n_elevations'] for r in cp))}; {sorted(set(r['elangle_min'] for r in cp))}",
     "['5']; ['-1.5']", "Sec. 3.3.3; Sec. 4.5")
show("vs -1.5 deg: pixels compared (million); lowest beam = max (%)",
     f"{n / 1e6:.1f}; {sum(float(r['pct_px_max_equals_lowest']) * int(r['n_px_compared']) for r in cp) / n:.1f}", "3.2; 9.2", "Sec. 4.5; Sec. 5.4")
show("   pixel-weighted mean excess of the composite (dBZ)",
     f"{sum(float(r['mean_diff_dbz']) * int(r['n_px_compared']) for r in cp) / n:.2f}", "5.75", "Sec. 4.5")
show("   P95 of the per-frame P95 differences; largest single-pixel difference (dBZ)",
     f"{st.quantiles([float(r['p95_diff_dbz']) for r in cp], n=20)[18]:.1f}; {max(float(r['max_diff_dbz']) for r in cp):.1f}", "17.5; 32.5", "Sec. 4.5")
n0 = sum(int(r["n_px_compared_0deg"]) for r in cp)
show("vs 0 deg: pixels compared (million); 0 deg beam = max (%)",
     f"{n0 / 1e6:.1f}; {sum(float(r['pct_px_max_equals_0deg']) * int(r['n_px_compared_0deg']) for r in cp) / n0:.1f}", "8.1; 32.6", "Sec. 4.5; Sec. 5.4")
cm = rows("loxx_reprocessing_vs_production_2026-06-26.csv")
show("reprocessing vs production, 26 June 2026: identical / total",
     f"{sum(1 for r in cm if r['status'] == 'identical')} / {len(cm)}", "-",
     "not in the current article (see README)", status="INFO")

print("== Section 4.2 (procedure E): WebSocket push (websocket_push_latency_2026-09.csv)")
ws = [float(r["push_s"]) for r in rows("websocket_push_latency_2026-09.csv")]
show("push latency: median; P95; N (s)", f"{st.median(ws):.2f}; {p95(ws):.2f}; {len(ws)}", "0.03; 0.12; 229", "Sec. 4.2; Sec. 3.4 (E)")
show("   every value below 1 s (max)", f"{max(ws):.2f}", "< 1", "Sec. 4.2", ok=max(ws) < 1)

print("== Section 4.1: LOXX loss decomposition (loxx_daily_frame_balance.csv)")
db = rows("loxx_daily_frame_balance.csv")
show("days with raw files; raw files; published",
     f"{len(db)}; {sum(int(r['raw_files_at_node']) for r in db)}; {sum(int(r['frames_published']) for r in db)}", "84; 23776; 17486",
     "Sec. 4.1; Table 4")
show("missing at source; attributable to the system",
     f"{sum(int(r['missing_at_source_vs_288']) for r in db)}; {sum(int(r['missing_attributable_to_system']) for r in db)}", "416; 6290",
     "Sec. 4.1; Table 4")
jun = sum(int(r["missing_attributable_to_system"]) for r in db if "2026-06-05" <= r["date"] <= "2026-06-22")
tot = sum(int(r["missing_attributable_to_system"]) for r in db)
show("   in the June episode (5-22 June 2026, incl. recovery day); remaining", f"{jun}; {tot - jun}", "5085; 1205", "Sec. 4.1")
show("   share of the raw files never published (%)", f"{100 * tot / sum(int(r['raw_files_at_node']) for r in db):.1f}", "26.5", "Sec. 4.1")

print("== Section 3.2.1 and Table 8 note: upstream throughput (link_throughput_2026-10-26.csv)")
lk = [r for r in rows("link_throughput_2026-10-26.csv") if r["upload_mbps"] and "Ecuador" in r["server_location"]]
for site, paper in (("LOXX", "45-51"), ("GUAXX", "68-94")):
    u = [float(r["upload_mbps"]) for r in lk if r["site"] == site]
    show(f"{site}: upload against servers in Ecuador (Mbit/s)", f"{hu(min(u))}-{hu(max(u))}", paper, "Sec. 3.2.1; Table 8")

checked = [s for s in results if s != "INFO"]
bad1 = [s for s in checked if s != "OK"]
print(f"\nPart 1: {len(checked)} figures checked, {len(checked) - len(bad1)} OK, {len(bad1)} mismatch; "
      f"{results.count('INFO')} printed for information only")

print()
print("=" * 100)
print("Part 2: reproduction scripts of the subfolders")
print("=" * 100)
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
codes = {}
for sub in SUBFOLDERS:
    print(f"\n----- {sub}/reproduce.py " + "-" * max(0, 70 - len(sub)), flush=True)
    p = subprocess.run([sys.executable, "-B", "reproduce.py"], cwd=os.path.join(HERE, sub), env=env)
    codes[sub] = p.returncode

print()
print("=" * 100)
print("Summary")
print("=" * 100)
print(f"{'part 1 (this script)':40s} {'OK' if not bad1 else 'MISMATCH (%d)' % len(bad1)}")
for sub, c in codes.items():
    print(f"{sub + '/reproduce.py':40s} exit code {c}")
code = 0 if (not bad1 and all(c == 0 for c in codes.values())) else 1
print(f"overall exit code: {code}")
sys.exit(code)
