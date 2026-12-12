"""Delivery balance of the evaluation period (Table 4 of the article) and related figures.

Step 1 rebuilds the per-slot classification from files of the repository only
(../frame_registry.csv, ../loxx_node_raw_arrival.csv, ../guaxx_reprocessing.csv and
loxx_node_raw_arrival_2026-07-14_supplement.csv) and checks that it equals delivery_slots.csv.
Step 2 recomputes every figure that the article quotes from it, plus a few supplementary checks that are
not in the article (labelled as such).

Standard library only (Python 3.8+). Run:  python reproduce.py
Exit code 0 if every reproduced figure matches; 1 otherwise.
"""
import csv
import os
import statistics as st
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)

T0 = datetime(2026, 4, 14, 5, 0)            # 14 April 2026 00:00 local time (UTC-5), in UTC
NSLOT = 91 * 288
SLOTS = [T0 + timedelta(minutes=5 * i) for i in range(NSLOT)]
ON_TIME = {"loxx": 600, "guaxx": 300}       # registered before the next frame is due
# Gap in the registrations of the central API in June 2026 (created_at, UTC), visible in frame_registry.csv
API_GAP = {"loxx": (datetime(2026, 6, 4, 9, 34), datetime(2026, 6, 22, 20, 49)),
           "guaxx": (datetime(2026, 6, 4, 9, 34), datetime(2026, 6, 22, 21, 10))}


def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ts(s):
    s = s.replace("T", " ")
    if len(s) > 6 and s[-6] in "+-" and s[-3] == ":":
        s = s[:-6]
    return datetime.fromisoformat(s)


def local_day(t):
    return (t - timedelta(hours=5)).date().isoformat()


def p95(x):
    x = sorted(x)
    return x[int(round(0.95 * len(x))) - 1]


def r1(x):
    return "" if x is None else "%.1f" % round(x, 1)


# ------------------------------------------------------------------ step 1: rebuild the slot table
reg = defaultdict(list)
fr = rows(os.path.join(PARENT, "frame_registry.csv"))
for r in fr:
    reg[(r["radar_id"], ts(r["timestamp_utc"]))].append(ts(r["created_at"]) + timedelta(hours=5))
arrival = {}
for name in (os.path.join(PARENT, "loxx_node_raw_arrival.csv"),
             os.path.join(HERE, "loxx_node_raw_arrival_2026-07-14_supplement.csv")):
    for r in rows(name):
        arrival[ts(r["scan_start_utc"])] = ts(r["node_mtime_utc"])
raw_guaxx = {datetime.strptime(r["filename"][:12], "%Y%m%d%H%M") for r in rows(os.path.join(PARENT, "guaxx_reprocessing.csv"))}
g0, g1 = min(raw_guaxx), max(raw_guaxx)

rebuilt = []
for radar in ("loxx", "guaxx"):
    for t in SLOTS:
        pub = reg.get((radar, t))
        d = local_day(t)
        if radar == "loxx":
            mt = arrival.get(t)
            have_raw = mt is not None
            raw_status = "yes" if have_raw else "no"
        else:
            covered = g0 <= t <= g1
            have_raw = (t in raw_guaxx) if covered else None
            raw_status = ("yes" if have_raw else "no") if covered else "no_record"
            mt = None
        cause, L = "", None
        if pub:
            L = (min(pub) - t).total_seconds()
            outcome = "on_time" if L <= ON_TIME[radar] else "late"
        elif have_raw:
            outcome = "not_published"
            a, b = API_GAP[radar]
            cause = "api_outage_4_22_june" if a <= t + timedelta(minutes=5) <= b else "other"
            if radar == "loxx" and cause == "other":
                if datetime(2026, 6, 1, 5) <= t < datetime(2026, 6, 5, 5):
                    cause = "degraded_delivery_1_4_june"
                elif mt is not None and (mt - t).total_seconds() > 600:
                    cause = "arrived_late_at_node"
        elif have_raw is None:
            outcome = "no_node_record"
        else:
            outcome = "no_raw_file"
            cause = ("site_or_instrument_outage_1_7_july" if "2026-07-01" <= d <= "2026-07-07"
                     else "scan_not_generated_or_not_received")
        rebuilt.append([radar, t.isoformat(), d, raw_status,
                        "" if mt is None else r1((mt - t).total_seconds()), outcome, cause, r1(L),
                        str(len(pub) if pub else 0)])

published = rows(os.path.join(HERE, "delivery_slots.csv"))
cols = ["radar", "nominal_utc", "local_day", "raw_at_node", "node_arrival_delay_s", "outcome", "cause",
        "registration_delay_s", "n_registrations"]
same = sum(1 for a, b in zip(rebuilt, published) if a == [b[c] for c in cols])
print("== Step 1: slot table rebuilt from repository files")
print("   rows identical to delivery_slots.csv: %d of %d (rebuilt %d)" % (same, len(published), len(rebuilt)))

# ------------------------------------------------------------------ step 2: figures
results = []


def show(label, calc, paper, where, ok=None, status=None):
    if status is None:
        status = "OK" if (ok if ok is not None else calc == paper) else "MISMATCH"
    results.append(status)
    print("%-66s %-26s %-26s %-9s %s" % (label, calc, paper, status, where))


def pct(a, b):
    return "%.1f" % (100.0 * a / b)


def n_pct(a, b):
    return "{:,} ({}%)".format(a, pct(a, b)).replace(",", " ")


S = published
print("\n== Step 2: figures                                               calculated                 published                  status    source")
show("slot table identical to the rebuilt one", "%d / %d" % (same, len(S)), "%d / %d" % (len(S), len(S)),
     "(consistency check)", ok=(same == len(S) == len(rebuilt)))
cnt = {radar: Counter(r["outcome"] for r in S if r["radar"] == radar) for radar in ("loxx", "guaxx")}
lx, gx = cnt["loxx"], cnt["guaxx"]
show("expected scans per radar (91 days x 288)", str(NSLOT), "26208", "Table 4")
raw_n = NSLOT - lx["no_raw_file"]
show("LOXX raw file received at the node", n_pct(raw_n, NSLOT), "23 776 (90.7%)", "Table 4")
show("LOXX published on time (<= 600 s)", n_pct(lx["on_time"], NSLOT), "13 133 (50.1%)", "Table 4")
show("LOXX published late", n_pct(lx["late"], NSLOT), "4 353 (16.6%)", "Table 4")
show("LOXX not published", n_pct(lx["not_published"], NSLOT), "6 290 (24.0%)", "Table 4")
show("LOXX no raw file at the node", n_pct(lx["no_raw_file"], NSLOT), "2 432 (9.3%)", "Table 4")
show("GUAXX published on time (<= 300 s)", n_pct(gx["on_time"], NSLOT), "2 373 (9.1%)", "Table 4")
show("GUAXX published late", str(gx["late"]), "0", "Table 4")
show("GUAXX not published (raw file on record)", n_pct(gx["not_published"], NSLOT), "2 290 (8.7%)", "Table 4")
show("GUAXX no raw file (inside the record)", "%d (%s%%)" % (gx["no_raw_file"], "%.2f" % (100.0 * gx["no_raw_file"] / NSLOT)),
     "2 (<0.1%)", "Table 4", ok=(gx["no_raw_file"] == 2 and 100.0 * gx["no_raw_file"] / NSLOT < 0.1))
show("GUAXX no node record", n_pct(gx["no_node_record"], NSLOT), "21 543 (82.2%)", "Table 4")
gcov = sum(1 for r in S if r["radar"] == "guaxx" and r["raw_at_node"] != "no_record")
show("GUAXX scan slots with raw files on record (14-26 June)", "{:,}".format(gcov).replace(",", " "), "3 392", "Table 4")
pubx = lx["on_time"] + lx["late"]
show("LOXX published / raw files at the node", pct(pubx, raw_n) + "%", "73.5%", "supplementary check (not in the article)")
show("LOXX not published / raw files at the node", pct(lx["not_published"], raw_n) + "%", "26.5%", "Sec. 4.1")
show("LOXX late / published", pct(lx["late"], pubx) + "%", "24.9%", "Sec. 4.2")
L_late = [float(r["registration_delay_s"]) for r in S if r["radar"] == "loxx" and r["outcome"] == "late"]
for th, paper in ((900, "50.2%"), (3600, "50.4%")):
    n = lx["on_time"] + sum(1 for x in L_late if x <= th)
    show("LOXX on-time share with threshold %d s" % th, pct(n, NSLOT) + "%", paper, "supplementary check (not in the article)")
show("late frames: median; P95 of the delay (h)", "%.1f; %.1f" % (st.median(L_late) / 3600, p95(L_late) / 3600),
     "90.5; 169.9", "Sec. 4.2")
jul = sum(1 for r in S if r["radar"] == "loxx" and r["outcome"] == "no_raw_file" and r["cause"].startswith("site_or_instrument"))
jul_days = sorted({r["local_day"] for r in S if r["radar"] == "loxx" and r["cause"].startswith("site_or_instrument")})
show("no raw file: 1-7 July (days; slots) + rest", "%d; %d + %d" % (len(jul_days), jul, lx["no_raw_file"] - jul),
     "7; 2016 + 416", "Sec. 4.1")
june = sum(1 for r in S if r["radar"] == "loxx" and r["outcome"] == "not_published" and "2026-06-01" <= r["local_day"] <= "2026-06-22")
show("LOXX not published 1-22 June (slot level)", str(june), "5833 (= 5 085 + 748)", "Sec. 4.1; ../README.md (daily balance)",
     ok=(june == 5085 + 748))

# days of sustained operation (Table 3 rule: frames per local day >= 280)
day = defaultdict(lambda: [0, 0])
for r in S:
    if r["radar"] == "loxx" and r["outcome"] in ("on_time", "late"):
        day[r["local_day"]][0] += 1
        day[r["local_day"]][1] += r["outcome"] == "on_time"
sus = {d: v for d, v in day.items() if v[0] >= 280}
n_sus, n_on = sum(v[0] for v in sus.values()), sum(v[1] for v in sus.values())
show("LOXX sustained days: published; on time (%)", "%d; %d (%s%%)" % (n_sus, n_on, pct(n_on, n_sus)),
     "15542; 11309 (72.8%)", "Sec. 4.1")
dom = sorted(d for d, v in sus.items() if v[1] < v[0] / 2)
rest = {d: v for d, v in sus.items() if d not in dom}
show("days dominated by the bursts (on time < half)", "%d (%s..%s)" % (len(dom), dom[0], dom[-1]), "14", "Sec. 4.1",
     ok=(len(dom) == 14))
show("   without them: published / expected on N days", "%d / %d on %d" % (sum(v[0] for v in rest.values()), 288 * len(rest), len(rest)),
     "11512 / 11520 on 40", "Sec. 4.1")
for radar, paper in (("loxx", "+3 days; 99.5%"), ("guaxx", "+0 days; 99.4%")):
    per = Counter(r["local_day"] for r in S if r["radar"] == radar and r["outcome"] in ("on_time", "late"))
    a = {d: n for d, n in per.items() if n >= 280}
    b = {d: n for d, n in per.items() if n >= 245}
    show("%s threshold 85%% (>= 245 frames): extra days; rate" % radar.upper(),
         "+%d days; %s%%" % (len(b) - len(a), pct(sum(b.values()), 288 * len(b))), paper, "Sec. 4.1")

# the steady-state latency sample (rule of ../README.md, procedure A) and the 74 frames
P0, P1 = "2026-04-14", "2026-07-13"
lo = [r for r in fr if r["radar_id"] == "loxx"]
loc = [r for r in lo if P0 <= r["timestamp_local"][:10] <= P1]
utc = sorted([r for r in lo if P0 <= r["timestamp_utc"][:10] <= P1], key=lambda r: r["created_at"])
steady, burst, rest14, prev = {}, 0, [], None
for r in utc:
    c = ts(r["created_at"])
    L = (c + timedelta(hours=5) - ts(r["timestamp_utc"])).total_seconds()
    gap = None if prev is None else (c - prev).total_seconds()
    if gap is not None and gap < 60:
        burst += 1
    elif 3 <= L <= 600:
        steady[r["timestamp_utc"].replace(" ", "T")[:19]] = L
    else:
        rest14.append(L)
    prev = c
only_local = [r for r in loc if not (P0 <= r["timestamp_utc"][:10] <= P1)]
show("74 frames = local-day only + neither group", "%d = %d + %d" % (len(loc) - len(steady) - burst, len(only_local), len(rest14)),
     "74 = 60 + 14", "supplementary check (not in the article)")
heads = sorted(x for x in rest14 if x > 86400)
iso = sorted(x for x in rest14 if x <= 86400)
show("   14 = first frames of a recovery + isolated", "%d (%.1f-%.1f d) + %d (%d-%d s)" % (
    len(heads), heads[0] / 86400, heads[-1] / 86400, len(iso), iso[0], iso[-1]), "3 (7.1-8.2 d) + 11 (604-956 s)", "supplementary check (not in the article)")
on_slots = {r["nominal_utc"]: float(r["registration_delay_s"]) for r in S if r["radar"] == "loxx" and r["outcome"] == "on_time"}
sub = all(k in on_slots for k in steady)
show("steady-state sample: N; subset of the on-time frames; others", "%d; %s; %d" % (len(steady), sub, len(on_slots) - len(steady)),
     "13055; True; 78", "Sec. 4.2", ok=(len(steady) == 13055 and sub and len(on_slots) - len(steady) == 78))
v1, v2 = list(steady.values()), list(on_slots.values())
show("mean (median; P95) latency: 13 055 vs all 13 133 on time (s)",
     "%.1f (%.1f; %.1f) vs %.1f (%.1f; %.1f)" % (st.mean(v1), st.median(v1), p95(v1), st.mean(v2), st.median(v2), p95(v2)),
     "299.3 vs 299.6, median/P95 equal", "Sec. 4.2",
     ok=("%.1f" % st.mean(v1) == "299.3" and "%.1f" % st.mean(v2) == "299.6" and
         "%.1f" % st.median(v1) == "%.1f" % st.median(v2) and "%.1f" % p95(v1) == "%.1f" % p95(v2)))
on_local = sum(1 for r in only_local if (ts(r["created_at"]) + timedelta(hours=5) - ts(r["timestamp_utc"])).total_seconds() <= 600)
show("   the 60 frames of 13 July 19:00-23:55 local: on time", "%d of %d" % (on_local, len(only_local)), "60 of 60", "supplementary check (not in the article)")
pub74 = rows(os.path.join(HERE, "latency_sample_74_frames.csv"))
show("   latency_sample_74_frames.csv rows by group", "%d + %d + %d" % (
    sum(r["group"] == "outside_utc_day_selection" for r in pub74), sum(r["group"] == "first_frame_of_recovery" for r in pub74),
    sum(r["group"] == "isolated_604_956_s" for r in pub74)), "60 + 3 + 11", "(consistency check)")

# the two bursts: raw files that reached the node more than 30 min after their scan, grouped by arrival
late_raw = sorted((m, t) for t, m in arrival.items() if T0 <= t <= SLOTS[-1] and (m - t).total_seconds() > 1800)
groups, cur = [], [late_raw[0]]
for a, b in zip(late_raw, late_raw[1:]):
    if (b[0] - a[0]).total_seconds() > 1800:
        groups.append(cur)
        cur = []
    cur.append(b)
groups.append(cur)
big = [g for g in groups if len(g) > 100]
cut = ["%.1f" % ((g[0][0] - min(t for _, t in g)).total_seconds() / 86400) for g in big]
deliv = ["%.1f" % ((g[-1][0] - g[0][0]).total_seconds() / 3600) for g in big]
show("bursts: radar-to-node interruption (days)", "; ".join(cut), "7.8; 7.1", "Sec. 4.2 (about a week)")
show("bursts: release of the accumulated volumes (h)", "; ".join(deliv), "about 5 h", "Sec. 4.2",
     ok=all(4.5 <= float(x) <= 6.0 for x in deliv))
by_t = {r["nominal_utc"]: r for r in S if r["radar"] == "loxx"}
in_ep, live = 0, []
win = []
for g in big:
    files = {t.isoformat() for _, t in g}
    last_reg = max(ts(k) + timedelta(seconds=float(by_t[k]["registration_delay_s"])) for k in files
                   if by_t[k]["outcome"] in ("on_time", "late"))
    win.append((min(t for _, t in g), last_reg, files))
for k, r in by_t.items():
    if r["outcome"] != "late":
        continue
    t = ts(k)
    for a, b, files in win:
        if a <= t <= b:
            in_ep += 1
            if k not in files and r["node_arrival_delay_s"] != "" and float(r["node_arrival_delay_s"]) <= 600:
                live.append(float(r["registration_delay_s"]))
show("late frames outside the two bursts", str(lx["late"] - in_ep), "14", "Sec. 4.2")
# Live volume: late frame inside a burst window whose raw file reached the node within 600 s.
show("live volumes (arrived on time) published late during the bursts", str(len(live)), "63", "Sec. 4.2")
rng = "%.0f-%.0f min" % (min(live) / 60, max(live) / 60)
show("   their publication delay after the nominal time", rng, "10-46 min", "Sec. 4.2")

bad = [s for s in results if s == "MISMATCH"]
nr = [s for s in results if s == "NOT REPRODUCED"]
print("\n%d figures checked: %d OK, %d mismatch, %d not reproduced" % (len(results), results.count("OK"), len(bad), len(nr)))
sys.exit(1 if bad else 0)
