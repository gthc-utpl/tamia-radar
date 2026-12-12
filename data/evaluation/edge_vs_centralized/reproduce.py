"""Edge versus centralized replay (Section 4.4 and Table 8 of the article; recovery times by link rate as a
supplementary check that is not in the article).

Recomputes, from the CSV files of this folder only, the measured figures (processing on both machines,
bytes, link throughput) and the composed ones (time from file availability to publication, recovery
after an outage, end-to-end bursts). Standard library only (Python 3.8+). Run:  python reproduce.py
Exit code 0 if every reproduced figure matches; 1 otherwise.

Composition model (same as in the article):
  * each volume becomes available at its node arrival time (node_arrival_utc) plus 3 s of stabilization;
  * edge: processed on the node (node_wall_s), then its PNG is uploaded;
  * centralized: the raw volume is uploaded, then processed on the server (server_wall_s), one process at
    a time ("sequential") or as soon as it arrives ("unlimited parallelism", a lower bound);
  * one link, uploads in series, FIFO. The upload time is the one measured for that file and link
    profile when it exists; otherwise a least-squares fit t = a + bytes / rate of the measured uploads
    of the same profile and file type;
  * volumes after the replayed window (replayed = 0, 26 June only) use their real raw size and arrival
    time and the median PNG size and processing times of the 72 replayed volumes;
  * outage: no upload from before the first volume until 1 s after the arrival of the 6th (30 min) or of
    the 72nd (6 h) volume; then the queue is emptied at once. "Recovery" is the time from the restoration
    of the link to the publication of the last volume delayed by more than 1 s with respect to the same
    sequence without outage.
"""
import csv
import os
import statistics as st
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
STAB_S, DEADLINE = 3.0, 300.0
PROFILES = ("unrestricted", "2M", "256k", "64k")


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def pct(v, p):                      # linear interpolation between closest ranks
    v = sorted(v)
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


vol = rows("replay_volumes.csv")
rep = [r for r in vol if r["replayed"] == "1"]
fns = [r["filename"] for r in rep]
raw_b = {r["filename"]: int(r["raw_bytes"]) for r in vol}
png_b = {r["filename"]: int(r["png_bytes"]) for r in rep}
p_node = {r["filename"]: float(r["node_wall_s"]) for r in rep}
p_srv = {r["filename"]: float(r["server_wall_s"]) for r in rep}
arr = {r["filename"]: datetime.fromisoformat(r["node_arrival_utc"]) for r in vol}
later = [r["filename"] for r in vol if r["replayed"] == "0" and r["filename"].startswith("1003_20260626_") and r["filename"] > fns[-1]]
med_pn, med_ps, med_png = pct(list(p_node.values()), .5), pct(list(p_srv.values()), .5), pct(list(png_b.values()), .5)

up = rows("replay_uploads.csv")
t_meas, xy = {}, {}
for u in up:
    t_meas[(u["link_profile"], u["file_type"], u["raw_volume"])] = float(u["upload_time_s"])
    xy.setdefault((u["link_profile"], u["file_type"]), []).append((float(u["file_bytes"]), float(u["upload_time_s"])))
fit = {}
for k, v in xy.items():
    mx, my = st.mean(x for x, _ in v), st.mean(y for _, y in v)
    slope = sum((x - mx) * (y - my) for x, y in v) / sum((x - mx) ** 2 for x, _ in v)
    fit[k] = (my - slope * mx, slope)


def t_up(profile, ftype, fn, nbytes):
    if (profile, ftype, fn) in t_meas:
        return t_meas[(profile, ftype, fn)]
    a, slope = fit[(profile, ftype)]
    return a + slope * nbytes


def volume(f):
    if f in p_node:
        return dict(fn=f, t=arr[f], raw=raw_b[f], png=png_b[f], pn=p_node[f], ps=p_srv[f])
    return dict(fn=f, t=arr[f], raw=raw_b[f], png=med_png, pn=med_pn, ps=med_ps)


def simulate(vols, path, profile, t_rest=None):
    """{fn: (available, arrival at server, publication, upload start)} in s from the first volume."""
    t0 = vols[0]["t"]
    link = node = srv = 0.0
    out = {}
    for v in vols:
        disp = (v["t"] - t0).total_seconds()
        if path == "edge":
            node = max(disp + STAB_S, node) + v["pn"]
            ready, ftype, nb = node, "png", v["png"]
        else:
            ready, ftype, nb = disp + STAB_S, "raw", v["raw"]
        ini = max(ready, link)
        if t_rest is not None:
            ini = max(ini, t_rest)
        link = ini + t_up(profile, ftype, v["fn"], nb)
        if path == "edge":
            pub = link
        elif path == "central_sequential":
            srv = max(link, srv) + v["ps"]
            pub = srv
        else:
            pub = link + v["ps"]
        out[v["fn"]] = (disp, link, pub, ini)
    return out


results = []


def show(label, calc, paper, where, ok=None, status=None):
    if status is None:
        status = "OK" if (ok if ok is not None else calc == paper) else "MISMATCH"
    results.append(status)
    print("%-62s %-24s %-24s %-9s %s" % (label, calc, paper, status, where))


print("%-62s %-24s %-24s %-9s %s" % ("figure", "calculated", "published", "status", "source"))
print("== Measured: processing on both machines (72 volumes, one process per volume, wall time)")
show("PNG byte-identical, node vs server (SHA-256)", "%d / %d" % (sum(r["png_identical_node_server"] == "1" for r in rep), len(rep)),
     "72 / 72", "Sec. 4.4; Sec. 3.4")
show("processing median, node; server (s)", "%.1f; %.1f" % (pct(list(p_node.values()), .5), pct(list(p_srv.values()), .5)),
     "26.7; 33.4", "Sec. 4.4")
ratio = [p_srv[f] / p_node[f] for f in fns]
slow = 100 * (pct(ratio, .5) - 1)
# supplementary, not quoted in the article: median of the per-volume ratios (the ratio of the two medians is 1.25)
print("%-62s %-24s %-24s %-9s %s" % ("server slower than the node (median of per-volume ratios - 1)", "%.1f%%" % slow, "-", "-",
                                     "supplementary (not in the article)"))
print("== Measured: bytes and link")
mib_png = sum(png_b.values()) / 2 ** 20
mib_raw = sum(raw_b[f] for f in fns) / 2 ** 20
show("bytes on the real-time path, edge; centralized (MiB)", "%.2f; %.2f" % (mib_png, mib_raw), "2.45; 76.23", "Sec. 4.4")
show("ratio raw / PNG (totals)", "%.0f" % (mib_raw / mib_png), "31", "Sec. 4.4; Sec. 5.1")
thr = [float(r["mbit_s"]) for r in rows("relay_throughput.csv")]
show("unrestricted link (private overlay network), Mbit/s", "%.2f-%.2f" % (min(thr), max(thr)), "about 6",
     "Table 8", ok=all(5.5 <= x <= 6.5 for x in thr))
show("uploads with HTTP 201", "%d / %d" % (sum(u["http_code"] == "201" for u in up), len(up)), "%d / %d" % (len(up), len(up)), "(consistency check)")
day = [raw_b[f] / 1024 for f in raw_b if "20260626_050000" <= f[5:20] <= "20260627_045500"]
show("raw volumes of 26 June (local day): N; mean; median (KiB)", "%d; %.0f; %.0f" % (len(day), st.mean(day), st.median(day)),
     "288; 645; 595", "Sec. 5.1")
show("   range (KiB); daily total (MiB)", "%.0f-%.0f; %.0f" % (min(day), max(day), sum(day) / 1024), "340-1425; 181", "Sec. 5.1")

print("== Composed: steady state, file availability -> publication (72 volumes)")
TABLE8 = {"unrestricted": ("30.4 / 36.8", "38.8 / 48.8"), "2M": ("30.4 / 36.8", "41.3 / 51.5"),
          "256k": ("31.1 / 37.4", "74.5 / 88.0"), "64k": ("34.5 / 41.4", "194.3 / 221.7")}
vols72 = [volume(f) for f in fns]
med = {}
for profile in PROFILES:
    lat = {}
    for path in ("edge", "central_sequential", "central_parallel"):
        o = simulate(vols72, path, profile)
        lat[path] = [o[f][2] - o[f][0] for f in fns]
    for path, i in (("edge", 0), ("central_sequential", 1)):
        x = lat[path]
        med[(profile, path)] = pct(x, .5)
        show("%-12s %-19s median / P95 (s)" % (profile, path.replace("central_sequential", "centralized")),
             "%.1f / %.1f" % (pct(x, .5), pct(x, .95)), TABLE8[profile][i], "Table 8")
    inside = sum(x <= DEADLINE for p in ("edge", "central_sequential") for x in lat[p])
    same_par = max(abs(a - b) for a, b in zip(lat["central_sequential"], lat["central_parallel"]))
    show("%-12s within 5 min, both paths; parallel = sequential" % profile, "%d%%; %s" % (round(100 * inside / 144), same_par < 1e-9),
         "100%; True", "Sec. 4.4")
d1 = med[("unrestricted", "central_sequential")] - med[("unrestricted", "edge")]
d2 = med[("2M", "central_sequential")] - med[("2M", "edge")]
show("difference of medians, unrestricted and 2 Mbit/s (s)", "%.0f-%.0f" % (d1, d2), "8-11", "Sec. 4.4")
e64 = med[("64k", "edge")] - med[("unrestricted", "edge")]
c64 = (med[("64k", "central_sequential")] - med[("unrestricted", "central_sequential")]) / 60
show("at 64 kbit/s: edge adds (s); centralized adds (min)", "%.0f; %.1f" % (e64, c64), "4; 2.6", "Sec. 4.4")

print("== Composed: recovery after an outage (supplementary check; Sec. 4.4 quotes the 6-h outage)")
A2 = {("30min", "unrestricted"): ("3.1", "156", "40"), ("30min", "2M"): ("2.8", "158", "54"),
      ("30min", "256k"): ("6.7", "236", "236"), ("30min", "64k"): ("21.7", "1513", "1513"),
      ("6h", "unrestricted"): ("43.7", "2498", "189"), ("6h", "2M"): ("43.8", "2500", "369"),
      ("6h", "256k"): ("81.9", "2892", "2702"), ("6h", "64k"): ("316", "14946", "14946")}
rec = {}
for nvol, name in ((6, "30min"), (72, "6h")):
    vols = [volume(f) for f in fns] + [volume(f) for f in later]
    t_rest = (vols[nvol - 1]["t"] - vols[0]["t"]).total_seconds() + 1.0
    for profile in PROFILES:
        calc = []
        for path in ("edge", "central_sequential", "central_parallel"):
            o, b = simulate(vols, path, profile, t_rest), simulate(vols, path, profile)
            delayed = [f for f in o if o[f][2] - b[f][2] > 1.0]
            t_rec = max(o[f][2] for f in delayed) - t_rest if delayed else 0.0
            rec[(name, profile, path)] = t_rec
            # the supplementary table rounds to whole seconds the values first rounded to 0.1 s (e.g. 14 945.47 -> 14 945.5 -> 14 946)
            calc.append(("%.1f" % t_rec) if (path == "edge" and t_rec < 100) else "%d" % int(round(t_rec, 1) + 0.5))
        show("%-5s %-12s edge / central seq. / central par. (s)" % (name, profile), " / ".join(calc), " / ".join(A2[(name, profile)]),
             "supplementary check (not in the article)")
show("6-h outage, unrestricted: edge (s); centralized (min)",
     "%.0f; %.0f-%.0f" % (rec[("6h", "unrestricted", "edge")], rec[("6h", "unrestricted", "central_parallel")] / 60,
                          rec[("6h", "unrestricted", "central_sequential")] / 60), "44; 3-42", "Sec. 4.4")
e_rng = [rec[("6h", p, "edge")] for p in PROFILES]
c_rng = [rec[("6h", p, k)] for p in PROFILES for k in ("central_sequential", "central_parallel")]
show("6-h outage, all rates: edge; centralized", "%.0f s-%.0f min; %.0f min-%.0f h" % (min(e_rng), max(e_rng) / 60, min(c_rng) / 60, max(c_rng) / 3600),
     "44 s-5 min; 3 min-4 h", "supplementary check (not in the article)")
show("6-h backlog, edge; centralized (MiB)", "%.2f; %.2f" % (mib_png, mib_raw), "2.45; 76.23", "supplementary check (not in the article)")

print("== Measured vs composed: four bursts of 6 consecutive volumes, end to end")
diffs = []
for b in rows("replay_bursts_end_to_end.csv"):
    fs = sorted(f for f in fns if b["first_raw_volume"] <= f <= b["last_raw_volume"])
    t = srv = 0.0
    for f in fs:
        t += t_up(b["link_profile"], b["file_type"], f, raw_b[f] if b["file_type"] == "raw" else png_b[f])
        if b["file_type"] == "raw":
            srv = max(t, srv) + p_srv[f]
    comp = srv if b["file_type"] == "raw" else t
    real = float(b["measured_duration_s"])
    diffs.append(100 * (comp - real) / real)
    print("   %-9s measured %7.1f s  composed %7.1f s  (%+.1f %%)  intact %s/%s" % (
        b["burst"], real, comp, diffs[-1], b["received_intact"], b["n_files"]))
show("composed - measured, four bursts (%)", "%+.1f to %+.1f" % (min(diffs), max(diffs)), "-2.4 to +1.9", "Sec. 4.4 (less than 2.5 %)")

bad = [s for s in results if s == "MISMATCH"]
print("\n%d figures checked: %d OK, %d differ only by rounding, %d mismatch, %d not reproduced" % (
    len(results), results.count("OK"), results.count("ROUNDING"), len(bad), results.count("NOT REPRODUCED")))
sys.exit(1 if bad else 0)
