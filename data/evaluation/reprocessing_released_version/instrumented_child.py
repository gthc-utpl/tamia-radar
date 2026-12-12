"""Processes one LOXX raw volume exactly as the edge node does and reports per-stage timings.

Equivalent to `python generar_png_loxx.py <volume.h5.gz>` (the call that the node uploader makes for every
volume), but each stage of the pipeline is wrapped in memory with time.perf_counter() (the code on disk is
not modified). At the end it prints one line "##MEASURE## {json}" with the stage times (s), CPU time
(user + system) and peak memory of the process (MiB).

Run it with the working directory set to a copy of EDGE/LOXX of this repository (the folder that holds
generar_png_loxx.py and its config.ini); measure_reprocessing.py does that for every volume of a list.
Requires the packages of EDGE/LOXX/requirements.txt plus psutil.
"""
import json
import os
import sys
import time

T0 = time.perf_counter()
import psutil  # noqa: E402

PROC = psutil.Process()
sys.path.insert(0, os.getcwd())
ACC = {}
INFO = {"echo_px": None, "clutter_map_from_cache": None}


def timed(stage, func):
    def wrapper(*a, **k):
        t = time.perf_counter()
        try:
            return func(*a, **k)
        finally:
            ACC[stage] = ACC.get(stage, 0.0) + time.perf_counter() - t
    return wrapper


t = time.perf_counter()
import numpy as np  # noqa: E402
import generar_png_loxx as gpl  # noqa: E402  (numpy, scipy, h5py, Pillow and config.ini)
T_IMPORT = time.perf_counter() - t


def count_echo(func):
    def w(cart_data, cart_metadata, *a, **k):
        nod = cart_metadata["nodata"]
        INFO["echo_px"] = int(np.sum((cart_data != nod) & (cart_data >= gpl.MIN_DBZH_THRESHOLD) & ~np.isnan(cart_data)))
        return func(cart_data, cart_metadata, *a, **k)
    return w


def note_cache(func):
    def w(*a, **k):
        res = func(*a, **k)
        maps = res[0] if isinstance(res, tuple) else res
        INFO["clutter_map_from_cache"] = maps is not None
        return res
    return w


gpl.load_clutter_cache = timed("clutter_map_load", note_cache(gpl.load_clutter_cache))
gpl.decompress_gz_file_simple = timed("decompression", gpl.decompress_gz_file_simple)
gpl.extract_dbzh_data = timed("extraction", gpl.extract_dbzh_data)
gpl.apply_median_filter_2d = timed("median_filter", gpl.apply_median_filter_2d)
gpl.apply_clutter_correction = timed("clutter", gpl.apply_clutter_correction)
gpl.fast_interpolate_small_gaps_optimized = timed("gap_filling", gpl.fast_interpolate_small_gaps_optimized)
gpl.create_cartesian_data_optimized_new = timed("projection", gpl.create_cartesian_data_optimized_new)
# the echo count runs inside the PNG timer (a few ms), as in the measurements of the article
gpl.visualize_dbzh_transparent = timed("png", count_echo(gpl.visualize_dbzh_transparent))
gpl.process_single_file = timed("chain", gpl.process_single_file)
gpl.cleanup_temp_files = timed("cleanup", gpl.cleanup_temp_files)

ok = gpl.generar_png_ultimo_loxx(sys.argv[1])
t_in = time.perf_counter() - T0
ct = PROC.cpu_times()
mi = PROC.memory_info()
peak = getattr(mi, "peak_wset", None)          # Windows: peak working set
if peak is None:
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    except ImportError:
        peak = mi.rss
res = {"ok": bool(ok), "import_s": round(T_IMPORT, 4), "in_process_s": round(t_in, 4),
       "cpu_user_s": round(ct.user, 3), "cpu_system_s": round(ct.system, 3),
       "peak_mem_mib": round(peak / 2 ** 20, 1), "end_mem_mib": round(mi.rss / 2 ** 20, 1)}
res.update(INFO)
res.update({"%s_s" % k: round(v, 4) for k, v in ACC.items()})
print("##MEASURE## " + json.dumps(res))
sys.exit(0 if ok else 1)
