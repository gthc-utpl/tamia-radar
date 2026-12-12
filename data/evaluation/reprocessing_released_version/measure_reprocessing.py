"""Controlled reprocessing of LOXX raw volumes with the released pipeline (procedure B of the article).

One child process per volume, in series, as the node uploader does; each volume is run through
instrumented_child.py, and every `--plain-every` volumes the same file is also run through the unmodified
generar_png_loxx.py (mode "plain") to bound the cost of the instrumentation. The order is shuffled with a
fixed seed, so that the time of execution is not confounded with the date of the scan. Two warm-up runs are
not recorded. Each row is written as soon as it is measured; an interrupted run resumes where it stopped.

Usage:
  python measure_reprocessing.py --code-dir WORKCOPY --raw-dir RAW --list names.txt --out timings.csv
         [--plain-every 50] [--seed 20260714] [--max-n 0] [--pause 0.5]

  WORKCOPY  a copy of EDGE/LOXX of this repository with its config.ini and the clutter map in use
            (regenerate_clutter = False). PNG files go to <output_dir>/png_individual of that config.ini;
            they are deleted before every run.
  RAW       folder with the raw volumes (1003_YYYYMMDD_HHMMSS.h5.gz); it is only read.
  names.txt one raw file name per line (e.g. one volume per hour over a period).

The output columns are those of loxx_reprocessing_*_released.csv plus run_order and mode.
"""
import argparse
import configparser
import csv
import json
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ["run_order", "filename", "scan_start_utc", "mode", "raw_bytes", "exit_code", "png_bytes", "echo_px",
          "clutter_map_from_cache", "wall_s", "in_process_s", "import_s", "cpu_user_s", "cpu_system_s",
          "peak_mem_mib", "end_mem_mib", "clutter_map_load_s", "decompression_s", "extraction_s", "median_filter_s",
          "clutter_s", "gap_filling_s", "projection_s", "png_s", "chain_s", "cleanup_s", "error"]


def png_dir(code_dir):
    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(code_dir, "config.ini"), encoding="utf-8")
    out = cfg.get("Settings", "output_dir", fallback=".")
    return os.path.normpath(os.path.join(code_dir, out, "png_individual"))


def clear(folder):
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            try:
                os.remove(os.path.join(folder, f))
            except OSError:
                pass


def run(cmd, code_dir, out_dir, fn):
    clear(out_dir)
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=code_dir, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    wall = time.perf_counter() - t0
    png = os.path.join(out_dir, "radar_loxx_%s.png" % fn[5:20])
    nb = os.path.getsize(png) if os.path.exists(png) else 0
    m = {}
    for line in r.stdout.splitlines():
        if line.startswith("##MEASURE## "):
            m = json.loads(line[12:])
    if r.returncode != 0 or nb == 0:
        m["error"] = (r.stderr or "").strip().replace("\r", " ").replace("\n", " | ")[-300:]
    return wall, r.returncode, nb, m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code-dir", required=True)
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--plain-every", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20260714)
    ap.add_argument("--max-n", type=int, default=0)
    ap.add_argument("--pause", type=float, default=0.5)
    a = ap.parse_args()
    code_dir = os.path.abspath(a.code_dir)
    out_dir = png_dir(code_dir)
    os.makedirs(out_dir, exist_ok=True)
    py, child, plain = sys.executable, os.path.join(HERE, "instrumented_child.py"), os.path.join(code_dir, "generar_png_loxx.py")
    with open(a.list, encoding="utf-8") as f:
        names = [x.strip() for x in f if x.strip()]
    order = [n for n in names if os.path.exists(os.path.join(a.raw_dir, n))]
    missing = len(names) - len(order)
    random.Random(a.seed).shuffle(order)
    if a.max_n:
        order = order[:a.max_n]
    done = set()
    if os.path.exists(a.out) and os.path.getsize(a.out) > 0:
        with open(a.out, newline="", encoding="utf-8") as f:
            done = {(r["filename"], r["mode"]) for r in csv.DictReader(f)}
    print("volumes: %d listed, %d missing, %d to measure, %d rows already done" % (len(names), missing, len(order), len(done)))
    if not order:
        return
    for _ in range(2):  # warm-up, not recorded
        run([py, "-X", "utf8", child, os.path.join(a.raw_dir, order[0])], code_dir, out_dir, order[0])
    new = not (os.path.exists(a.out) and os.path.getsize(a.out) > 0)
    with open(a.out, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        for i, fn in enumerate(order):
            path = os.path.join(a.raw_dir, fn)
            modes = [("instrumented", [py, "-X", "utf8", child, path])]
            if a.plain_every and i % a.plain_every == 0:
                modes.append(("plain", [py, "-X", "utf8", plain, path]))
            for mode, cmd in modes:
                if (fn, mode) in done:
                    continue
                try:
                    wall, rc, nb, m = run(cmd, code_dir, out_dir, fn)
                except Exception as e:  # timeout or other failure: recorded, the run continues
                    wall, rc, nb, m = float("nan"), -1, 0, {"error": repr(e)[-300:]}
                t = fn[5:20]
                row = {"run_order": i, "filename": fn, "mode": mode, "raw_bytes": os.path.getsize(path),
                       "scan_start_utc": "%s-%s-%sT%s:%s:%s" % (t[0:4], t[4:6], t[6:8], t[9:11], t[11:13], t[13:15]),
                       "wall_s": round(wall, 4), "exit_code": rc, "png_bytes": nb}
                row.update(m)
                w.writerow(row)
                fh.flush()
                time.sleep(a.pause)
            if (i + 1) % 50 == 0:
                print("%d / %d" % (i + 1, len(order)))
    clear(out_dir)


if __name__ == "__main__":
    main()
