"""Annual, in-period methods for a regular daily grid already aligned to dates."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

METHODS = {
    "Rx1d": ("pr", "mm"), "Rx5d": ("pr", "mm"), "R10mm": ("pr", "d"),
    "R20mm": ("pr", "d"), "PRCPTOT": ("pr", "mm"), "SDII": ("pr", "mm/d"),
    "CDD": ("pr", "d"), "CWD": ("pr", "d"), "TXx": ("tx", "°C"),
    "TNn": ("tn", "°C"), "FD": ("tn", "d"), "SU": ("tx", "d"),
    "TR": ("tn", "d"), "DTR": ("tx+tn", "°C"), "FTD": ("tx+tn", "d"),
}


def longest(mask):
    run = np.zeros(mask.shape[1:], dtype=np.int32)
    best = run.copy()
    for day in mask:
        run = np.where(day, run + 1, 0)
        best = np.maximum(best, run)
    return best


def calculate(pr, tx, tn):
    if pr.shape != tx.shape or pr.shape != tn.shape:
        raise ValueError("All arrays require the same time and spatial axes")
    pr, tx, tn = (np.where(np.isfinite(x), x, np.nan) for x in (pr, tx, tn))
    if np.any(pr < 0) or np.any(tn > tx):
        raise ValueError("Negative precipitation or Tmin above Tmax")
    valid = {"pr": np.isfinite(pr), "tx": np.isfinite(tx), "tn": np.isfinite(tn)}
    valid["tx+tn"] = valid["tx"] & valid["tn"]
    coverage = {name: mask.sum(axis=0) for name, mask in valid.items()}
    wet = pr >= 1
    wet_total = np.where(wet, pr, 0).sum(axis=0)
    wet_days = wet.sum(axis=0)
    dry = (pr < 1) & valid["pr"]
    if len(pr) >= 5:
        windows = sliding_window_view(pr, 5, axis=0)
        rx5 = np.fmax.reduce(windows.sum(axis=-1), axis=0)
    else:
        rx5 = np.full(pr.shape[1:], np.nan)
    paired_days = coverage["tx+tn"]
    def divide(n, d):
        return np.divide(n, d, out=np.full(np.shape(n), np.nan), where=d > 0)

    out = {
        "Rx1d": np.fmax.reduce(pr, axis=0), "Rx5d": rx5,
        "R10mm": (pr >= 10).sum(axis=0), "R20mm": (pr >= 20).sum(axis=0),
        "PRCPTOT": wet_total, "SDII": divide(wet_total, wet_days),
        "CDD": longest(dry), "CWD": longest(wet),
        "TXx": np.fmax.reduce(tx, axis=0), "TNn": np.fmin.reduce(tn, axis=0),
        "FD": (tn < 0).sum(axis=0), "SU": (tx > 25).sum(axis=0),
        "TR": (tn > 20).sum(axis=0),
        "DTR": divide(np.nansum(tx - tn, axis=0), paired_days),
        "FTD": ((tn < 0) & (tx > 0)).sum(axis=0),
    }
    for index, array in out.items():
        required_days = len(pr)
        out[index] = np.where(coverage[METHODS[index][0]] >= required_days, array, np.nan)
    return out, coverage

