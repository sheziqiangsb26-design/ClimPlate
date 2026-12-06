# ClimPlate

**15 daily-input climate indices with documented methods. Local Python computation. Paper-ready maps in PDF, SVG and PNG.**

ClimPlate turns gridded precipitation and temperature data into annual indices and comparable maps. Set up Python once, then use the Skill in your agent or run the same scripts from the terminal. Python handles the grid calculation, clipping and redraws locally.

[中文说明](README.zh-CN.md) · [Install the Skill](#quick-start) · [Inputs and methods](skills/clim-plate/references/methods.md) · [Figure design](docs/figure-design.md)

[Skill ZIP](https://github.com/sheziqiangsb26-design/climate-paper/raw/refs/heads/downloads-v0.6.1/clim-plate-v0.6.1-skill.zip) · [Optional synthetic data ZIP](https://github.com/sheziqiangsb26-design/climate-paper/raw/refs/heads/downloads-v0.6.1/clim-plate-synthetic-data.zip)

## Beijing examples

| Pinggu District · Heavy precipitation days | Miyun District · Maximum 5-day precipitation |
| --- | --- |
| [![Pinggu District R20mm, 2023 and 2024](docs/examples/pinggu-r20mm-2023-2024.jpg)](docs/examples/pinggu-r20mm-2023-2024.jpg) | [![Miyun District Rx5d, 2023 and 2024](docs/examples/miyun-rx5d-2023-2024.jpg)](docs/examples/miyun-rx5d-2023-2024.jpg) |

Both figures use the original daily precipitation calculations, the full district boundary, a common scale for the two years and a Beijing locator. [Figure notes and data options](docs/examples/README.md)

## Quick start

1. Download the repository and copy the entire `skills/clim-plate` directory into your agent's project skill directory. For Codex use `.agents/skills/clim-plate`. [Agent setup guide](skills/clim-plate/references/agents.md)
2. Install the Python environment once. Use an existing compatible Python 3.11 or install [Miniforge](https://github.com/conda-forge/miniforge#install) and run the following commands from the repository root.

```text
conda env create --file skills/clim-plate/scripts/environment.yml
conda run --name clim-plate python -B -X utf8 skills/clim-plate/scripts/demo.py --out demo-run
```

With Conda installed on Windows, run `./skills/clim-plate/scripts/setup_environment.ps1` to create and check the environment. ArcGIS is optional. The demo generates synthetic precipitation, a boundary and terrain. Open `demo-run/results/Rx5d/figure.pdf`, or ask your agent:

> Use $clim-plate to run the synthetic demo and show me the two-year Rx5d map.

## Bring your own data

| Task | Prepare |
| --- | --- |
| Calculate indices | Daily NetCDF with time, latitude, longitude, variable names, units and data source. For monthly data, specify monthly totals or means. |
| Map existing results | One supported GeoTIFF per year with a common native grid and known units. Supply thresholds or class codes if you want a classified map. |
| Map a named region | A polygon layer with a known CRS and a name or administrative code. Add a DEM or hillshade and a broader boundary if you want terrain or a locator. |

The Skill groups open style and export choices in one conversation card on agents that support asynchronous input. Calculation and draft preparation can continue while the card is open. The map template supports a shared color scale, terrain, location and detail insets, captions and an area-weighted CSV. Save the style and redraw with the same values. [Agent choices](skills/clim-plate/references/choices.md) · [Existing GeoTIFFs](skills/clim-plate/references/prepared-maps.md)

The release includes 14 daily-input indices based on ETCCDI or ClimDex definitions, one documented freeze–thaw index and three annual summaries for monthly inputs. Each method records its definition and period. [Methods and input contract](skills/clim-plate/references/methods.md) · [Method registry](skills/clim-plate/assets/registry.json)

[MIT license](LICENSE)
