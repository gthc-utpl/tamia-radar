"""Sensitivity of the LOXX clutter rule and comparison with a subtraction in linear reflectivity.

Recomputes, from raw LOXX volumes (ODIM HDF5, .h5.gz) and a clutter reference map, the per-file
tables of this folder:

  precipitation_event_cells.csv          composite cells >= floor after each configuration
  precipitation_event_boundary_cells.csv cells over the map and near the rule boundary Z = 2R
  clear_air_leave_one_out_cells.csv      as the first, on clear-air scans, each corrected with a
                                         map built from the other clear-air scans (leave one out)

All counts are polar cells (488 rays x 704 bins per elevation) of the maximum composite of the
five elevations, before gap filling and before the Cartesian projection, as in Section 4.5 of the
article. The per-elevation preprocessing (cap at 100 dBZ, 3x3 median filter) uses the functions of
the released LOXX module.

usage:
  python clutter_rule_analysis.py --module-dir ../../../EDGE/LOXX
         --map ../../../EDGE/LOXX/clutter_cache_dbzh.pkl
         --rain-dir ../../../EDGE/LOXX/data_test/20260626
         --clear-dir ../../../EDGE/LOXX/data_test/clutter_data
         --out <output folder>

With the sample volumes shipped in the repository (7 volumes of 26 June 2026 and 5 clear-air scans
of 1 December 2025) the per-file rows of the precipitation tables are identical to the
corresponding rows of the published CSV files. The clear-air rows differ, because the leave-one-out
map is built from the other 4 sample scans instead of the other 26 scans of the full morning.
Requirements: numpy, h5py, scipy (through the LOXX module).
"""
import argparse
import csv
import glob
import gzip
import os
import shutil
import sys
import tempfile

import numpy as np

ELEVS = range(1, 6)
BASE = dict(kind="adaptive", weak=1.95, strong=0.5, ratio=2.0, thr=8.0)
CONFIGS = [("production", dict(BASE)), ("uncorrected", dict(BASE, kind="none")),
           ("linear", dict(BASE, kind="linear"))]
for w in (1.0, 1.3, 1.5, 1.75, 2.25, 2.5):
    CONFIGS.append((f"lower_branch_factor_{w}", dict(BASE, weak=w)))
for s in (0.0, 0.25, 0.75, 1.0):
    CONFIGS.append((f"upper_branch_factor_{s}", dict(BASE, strong=s)))
for r in (1.5, 2.5, 3.0):
    CONFIGS.append((f"ratio_{r}", dict(BASE, ratio=r)))
for t in (4.0, 6.0, 10.0, 12.0):
    CONFIGS.append((f"production_floor_{t}", dict(BASE, thr=t)))
    CONFIGS.append((f"uncorrected_floor_{t}", dict(BASE, kind="none", thr=t)))
    CONFIGS.append((f"linear_floor_{t}", dict(BASE, kind="linear", thr=t)))


def correct(d, c, cfg):
    """d: reflectivity (dBZ, NaN = no echo); c: reference map clipped at >= 0 (NaN = no clutter)."""
    out = d.copy()
    v = ~np.isnan(d) & ~np.isnan(c)
    if cfg["kind"] == "adaptive":
        upper = v & (d > c * cfg["ratio"])
        lower = v & ~upper
        out[upper] = d[upper] - c[upper] * cfg["strong"]
        out[lower] = d[lower] - c[lower] * cfg["weak"]
    elif cfg["kind"] == "linear":
        z = np.power(10.0, d[v] / 10.0) - np.power(10.0, c[v] / 10.0)
        r = np.full(z.shape, np.nan)
        pos = z > 0
        r[pos] = 10.0 * np.log10(z[pos])
        out[v] = r
    out[out < cfg["thr"]] = np.nan
    return out


def read_volume(L, gz, tmp, filtered=True):
    """List of the five DBZH sweeps (or None). filtered=True applies the production cap and median filter."""
    h5 = os.path.join(tmp, os.path.basename(gz)[:-3])
    with gzip.open(gz, "rb") as fi, open(h5, "wb") as fo:
        shutil.copyfileobj(fi, fo)
    vol = []
    try:
        for k in ELEVS:
            d, _ = L.extract_dbzh_data(h5, k, 2)
            if d is None:
                return None
            if filtered:
                d = np.where(d > 100.0, 100.0, d)
                d = L.apply_median_filter_2d(d, size=3)
            vol.append(d.astype(np.float32))
    finally:
        os.remove(h5)
    return vol


def composite_counts(vol, maps):
    res = {}
    for name, cfg in CONFIGS:
        layers = [correct(d, c, cfg) for d, c in zip(vol, maps)]
        with np.errstate(all="ignore"):
            comp = np.nanmax(np.stack(layers), axis=0)
        res[name] = int(np.count_nonzero(~np.isnan(comp)))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--module-dir", required=True, help="folder that contains loxx_dbzh_georeferenciado.py")
    ap.add_argument("--map", required=True, help="clutter reference map (.pkl) used for the precipitation volumes")
    ap.add_argument("--rain-dir", required=True, help="folder with the precipitation volumes (*.h5.gz)")
    ap.add_argument("--clear-dir", required=True, help="folder with the clear-air scans (*.h5.gz)")
    ap.add_argument("--out", required=True, help="output folder")
    a = ap.parse_args()
    sys.path.insert(0, os.path.abspath(a.module_dir))
    import loxx_dbzh_georeferenciado as L  # noqa: E402
    os.makedirs(a.out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="clutter_rule_")
    try:
        maps_raw, _ = L.load_clutter_cache(a.map)
        prod = [np.maximum(maps_raw[f"dataset{k}_data2"], 0.0).astype(np.float32) for k in ELEVS]

        bfields = ["filename", "echo_cells_ge8", "over_map_ge8", "upper_branch_ge8", "removal_branch_ge8",
                   "within_1db_of_boundary", "within_1db_of_boundary_ref_ge_5p33"]
        with open(os.path.join(a.out, "precipitation_event_boundary_cells.csv"), "w", newline="") as fb, \
                open(os.path.join(a.out, "precipitation_event_cells.csv"), "w", newline="") as fk:
            wb = csv.DictWriter(fb, fieldnames=bfields); wb.writeheader()
            wk = csv.DictWriter(fk, fieldnames=["filename"] + [n for n, _ in CONFIGS]); wk.writeheader()
            for gz in sorted(glob.glob(os.path.join(a.rain_dir, "*.h5.gz"))):
                vol = read_volume(L, gz, tmp)
                if vol is None:
                    continue
                row = dict.fromkeys(bfields, 0); row["filename"] = os.path.basename(gz)
                for d, c in zip(vol, prod):
                    ge8 = ~np.isnan(d) & (d >= 8.0)
                    v = ge8 & ~np.isnan(c)
                    gap = d[v] - 2.0 * c[v]
                    row["echo_cells_ge8"] += int(ge8.sum())
                    row["over_map_ge8"] += int(v.sum())
                    row["upper_branch_ge8"] += int((gap > 0).sum())
                    row["removal_branch_ge8"] += int((gap <= 0).sum())
                    row["within_1db_of_boundary"] += int((np.abs(gap) <= 1).sum())
                    # boundary visible in the product: the upper side would stay >= 8 dBZ (1.5 R >= 8)
                    row["within_1db_of_boundary_ref_ge_5p33"] += int(((np.abs(gap) <= 1) & (c[v] >= 16.0 / 3.0)).sum())
                wb.writerow(row)
                k = composite_counts(vol, prod); k["filename"] = row["filename"]
                wk.writerow(k)
                print("precipitation", row["filename"], flush=True)

        # clear air, leave one out: the map is the maximum of the unfiltered scans, as in production
        raw, fil, names = [], [], []
        for gz in sorted(glob.glob(os.path.join(a.clear_dir, "*.h5.gz"))):
            u = read_volume(L, gz, tmp, filtered=False)
            f = read_volume(L, gz, tmp, filtered=True)
            if u is None or f is None:
                continue  # scans without the five elevations are skipped
            raw.append(u); fil.append(f); names.append(os.path.basename(gz))
        with open(os.path.join(a.out, "clear_air_leave_one_out_cells.csv"), "w", newline="") as fo:
            w = csv.DictWriter(fo, fieldnames=["filename"] + [n for n, _ in CONFIGS]); w.writeheader()
            for i in range(len(names)):
                held = []
                for e in range(5):
                    stack = np.stack([raw[j][e] for j in range(len(names)) if j != i])
                    with np.errstate(all="ignore"):
                        held.append(np.maximum(np.nanmax(stack, axis=0), 0.0))
                k = composite_counts(fil[i], held); k["filename"] = names[i]
                w.writerow(k)
                print("clear air", names[i], flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
