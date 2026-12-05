# Inputs and methods

The calculator accepts NetCDF arrays with dimensions `time, lat, lon` or `time, latitude, longitude`, finite one-dimensional coordinates, and one timestamp per observation period. Annual calculations retain the native grid. Named-region maps assume one regular WGS 84-compatible grid in −180° to 180° longitude, one valid named polygon, and no antimeridian crossing. Areas are calculated in EPSG:6933 within its supported latitude range.

| Variables | Role and statistic | Annual results |
| --- | --- | --- |
| Daily precipitation | `pr`, `daily_total`; daily amount in `mm` or daily accumulation in `mm/day` | Rx1d, Rx5d, R10mm, R20mm, PRCPTOT, SDII, CDD and CWD |
| Daily temperature | `tn`, `daily_min`; `tx`, `daily_max`; `degC`, `degree_Celsius` or `K` | TXx, TNn, FD, SU, TR, DTR and FTD. DTR and FTD require both fields |
| Monthly totals or means | `monthly_total` or `monthly_mean`, with matching semantics | `annual_sum`, `max_monthly_total`, and days-weighted `annual_mean` |

Write the source metadata or documentation under `evidence`. Split files must have disjoint time labels and identical grid coordinates. A missing timestamp blocks the corresponding method; a missing grid observation masks the grid cell for the year. Rx1d takes the largest daily amount. Rx5d takes the largest total over all complete consecutive five-day windows within each calendar year. FTD counts days strictly crossing zero and is a project method. The registry contains the remaining rules and citations. [Zhang et al., 2011, Table 1](https://doi.org/10.1002/wcc.147) · [Canadian index definitions](https://climate-scenarios.canada.ca/?page=climdex-indices)

```json
{
  "frequency": "daily",
  "years": [2020, 2021],
  "methods": ["Rx1d", "Rx5d"],
  "inputs": {
    "pr": {
      "files": ["daily-2020.nc", "daily-2021.nc"],
      "variable": "prec",
      "statistic": "daily_total",
      "evidence": "Replace with the actual product metadata and source."
    }
  }
}
```

Paths inside the input JSON are relative to that JSON. Use `scripts/inspect_inputs.py task.json` for readiness or `scripts/run_task.py task.json --out output-directory` to calculate. Calculation includes preflight and preserves completed methods when other methods are blocked.
