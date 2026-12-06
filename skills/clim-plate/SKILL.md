---
name: clim-plate
description: Calculate 15 temperature and precipitation indices from daily NetCDF, summarize supported monthly data, and export reproducible study-area maps. Use for ETCCDI-style calculations, prepared GeoTIFFs, named-region clipping, and year comparisons.
license: MIT
metadata:
  version: "0.6.1"
---

# ClimPlate

**Before a real-data run**, collect the study area, years, index names, and one of these inputs:

- **Calculate from NetCDF:** provide file paths, variable names, units, daily or monthly frequency, and a source or product description. Daily extremes require daily inputs. Check the [input and method reference](references/methods.md) for eligible monthly summaries.
- **Map an existing index:** provide the GeoTIFF for each year, the method and units, and any class thresholds, class codes or palette requirements. Check the [prepared raster contract](references/prepared-maps.md).
- **Clip or add terrain:** provide a polygon with its CRS and an exact name or code for the study area. A DEM or hillshade, its source, and a broader boundary for a locator or terrain mask are optional.

For a first run, the [synthetic demo](scripts/demo.py) creates its own data. Use a local Python environment with the required libraries.

Use one [asynchronous choice card](references/choices.md) in the active Agent conversation. Combine unresolved color, layout and delivery preferences in one call to the host's asynchronous user-input tool. Then continue file checks, calculation and draft previews in the same turn. Read an incoming selection as steering and apply it as soon as the data are ready. Previously specified choices are already settled. If the host lacks cards, work through the draft and show one compact selection prompt alongside it.

1. Resolve the indicator, inclusive years, available data and requested deliverable. If the user delegates indicator selection, choose supported indicators and explain the choice. Check variables and frequency in [the methods reference](references/methods.md) and [registry](assets/registry.json). Prepare a method card for an unregistered formula. Suggest separately named monthly alternatives when daily data are missing.
2. Locate a working Python, run [the environment check](scripts/check_runtime.py) for the requested stage, and reuse that launcher. Use [the installation and Agent instructions](references/agents.md) for setup or a host without local execution. Run [the synthetic demo](scripts/demo.py) to verify installation.
3. Ask about scientific choices only when the inputs support multiple materially different interpretations. For a named township or administrative area, resolve the exact feature by name and code, then use its complete polygon for thematic clipping and area statistics. A bounding box controls display extent only. Record the study polygon, source and code. Ask for a code or boundary file when competing matches remain.
4. Use [the annual calculator](scripts/run_task.py) for raw annual inputs on one regular grid, then feed its manifest into the conversation session. Existing calculated GeoTIFFs follow [the prepared grid recipe](references/prepared-maps.md). The [regional batch job](scripts/run_region_job.py) is for explicitly authorized unattended jobs and synthetic demos.
5. Use `plot_wizard.py init --combined` for new jobs. Run `draft` while preferences are pending. Use `apply` with the reply and resolved style after submission. A card answer authorizing direct export covers preview and final production. Offer review from the generated preview if the user chose it. Keep scale bars and north arrows inside the map and verify `in_map_keys`. Group multiple indices in the same card. Return the selected style and outputs.
6. Interpret only when requested. Check coverage and use the regional summaries and grid evidence. Describe differences across two years as comparisons. Trend or significance requires a separately verified analysis.

All resources are inside this skill directory.
