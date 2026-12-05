---
name: clim-plate
description: Calculate annual climate indices from daily or monthly gridded NetCDF and produce reproducible, boundary-clipped research maps. Use for ETCCDI-style summaries, Rx1d, Rx5d, named study areas, year comparisons, and exporting or updating paper figures.
license: MIT
metadata:
  version: "0.3.0"
---

# ClimPlate

Use the [four decision points](references/choices.md) only when a decision is open. A complete calculation and figure request can run directly.

1. Resolve the indicator, inclusive years, available data and requested deliverable. If the user delegates indicator selection, choose supported indicators and explain the choice. Check variables and frequency in [the methods reference](references/methods.md) and [registry](assets/registry.json). Prepare a method card for an unregistered formula. Suggest separately named monthly alternatives when daily data are missing.
2. Locate a working Python, run [the environment check](scripts/check_runtime.py) for the requested stage, and reuse that launcher. Use [the installation and Agent instructions](references/agents.md) for setup or a host without local execution. Run [the synthetic demo](scripts/demo.py) to verify installation.
3. Ask about scientific choices only when the inputs support multiple materially different interpretations. Record the exact study polygon, source and code. Disclose a well-supported spelling correction. Ask for a code or boundary file when competing matches remain.
4. Use [the regional job](scripts/run_region_job.py) for named areas on one regular grid, supplying one style per indicator. It calculates and maps each successful indicator. For computation only, call [the annual calculator](scripts/run_task.py). Read the manifest and report completed and blocked indicators separately.
5. If layout is open, render a preview and offer a final panel, annual maps, both, or a style edit. Follow explicit export requests directly. Keep units, extent and color limits fixed across years of a given comparison. Repaint from the verified manifest and polygon with [the renderer](scripts/render_region.py) and [the figure contract](references/figures.md). Return the style and redraw arguments.
6. Interpret only when requested. Check coverage and use the regional summaries and grid evidence. Describe differences across two years as comparisons. Trend or significance requires a separately verified analysis.

All resources are inside this skill directory.
