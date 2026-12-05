# Climate Paper

**From daily climate grids to reproducible paper maps.** An Agent Skill and a local Python CLI for calculating annual climate indices and comparing them within a named study area.

[中文说明](README.zh-CN.md) · [Install in your Agent](skills/climate-paper/references/agents.md) · [Methods and inputs](skills/climate-paper/references/methods.md)

![Two-year Rx5d example using synthetic precipitation and terrain](docs/demo-rx5d.jpg)

## Try it

Download or clone this repository. If Conda is unavailable, install [Miniforge](https://github.com/conda-forge/miniforge#install). From the repository root, run:

```text
conda env create --file skills/climate-paper/scripts/environment.yml
conda run --name climate-paper python -B -X utf8 skills/climate-paper/scripts/demo.py --out demo-run
```

The demo creates its own NetCDF, GeoJSON and DEM, calculates Rx1d and Rx5d for two years, and checks the computed values. Open `demo-run/results/Rx5d/figure.pdf` or `figure.png` to see the result. Each method has a PDF, SVG, PNG, annual maps and a statistics CSV. All demo inputs are synthetic.

ArcGIS is optional. An existing Python 3.11 with compatible scientific and GIS packages can use `skills/climate-paper/scripts/check_runtime.py` before running the demo.

## Use with an Agent

Copy the **whole** `skills/climate-paper` directory into the project-level location for your Agent. For example, use `.agents/skills/climate-paper` for Codex or `.claude/skills/climate-paper` for Claude Code. Open that project in your Agent and ask:

> Use the climate-paper skill to run the synthetic demo and show me the two-year Rx5d comparison.

Follow the [Agent setup table](skills/climate-paper/references/agents.md) for Gemini CLI, Qwen Code, Kimi Code CLI and other clients. The calculation and rendering CLI also works independently of any Agent.

## Use your own data

Prepare regular gridded NetCDF and, for a named map, a polygon layer with a name field and known CRS. Write a task JSON following the [input contract](skills/climate-paper/references/methods.md). Run this single-line example from the repository root after replacing the paths and name:

```text
conda run --name climate-paper python skills/climate-paper/scripts/run_region_job.py task.json --boundary districts.geojson --name "Example District" --name-field name --style skills/climate-paper/assets/rx1d.en.json --style skills/climate-paper/assets/rx5d.en.json --mode both --out outputs/district
```

Add `--dem terrain.tif` for hillshade. Add `--code-field` and `--code` when the name is ambiguous. Choose `preview`, `panel`, `single` or `both`. Use `run_task.py` for calculations without maps.

## Scope and verification

The calculator has 15 daily-input and three monthly-input annual metrics. Blank days or months follow the complete-period rule. Season aggregation, event inventories, trend tests, curvilinear grids and global antimeridian clipping are outside this release's validated workflow. Maps retain native grid values and share one scale for years of the same indicator.

The supplied workflow tests computation and rendering on Windows and Linux after the repository is published. The first local release check used Windows with Python 3.11.10. See the Agent guide for client-specific discovery and permission checks.
