"""Annual aggregation of complete monthly grids."""
import numpy as np

RULES = {"annual_sum": "monthly_total", "max_monthly_total": "monthly_total",
         "annual_mean": "monthly_mean"}


def summarize(block, stamps, year, metric):
    idx = [i for i, d in enumerate(stamps) if d.year == year]
    if [stamps[i].month for i in idx] != list(range(1, 13)):
        return np.full(block.shape[1:], np.nan), len(idx)
    values = block[idx]
    complete = np.isfinite(values).all(axis=0)
    if metric == "annual_sum":
        summary = values.sum(axis=0)
    elif metric == "max_monthly_total":
        summary = values.max(axis=0)
    else:
        days = [stamps[i].daysinmonth for i in idx]
        summary = np.average(values, axis=0, weights=days)
    return np.where(complete, summary, np.nan), len(idx)
