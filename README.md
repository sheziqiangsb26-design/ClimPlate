# ClimPlate

**15 daily-input indices with traceable methods. Local Python computation. Editable maps for research papers.**

ClimPlate runs ETCCDI-based temperature and precipitation calculations plus a documented freeze–thaw extension. It clips native climate grids to a study polygon and exports comparable maps with shared scales, location insets, detail views and reproducible captions.

[中文说明](README.zh-CN.md) · [Install in your Agent](skills/clim-plate/references/agents.md) · [Methods and inputs](skills/clim-plate/references/methods.md) · [Figure design](docs/figure-design.md)

![Synthetic Basin, a software test figure with invented precipitation and terrain](docs/demo-rx5d.jpg)

## Try it

Download or clone this repository. If Conda is unavailable, install [Miniforge](https://github.com/conda-forge/miniforge#install). From the repository root, run:

```text
conda env create --file skills/clim-plate/scripts/environment.yml
conda run --name clim-plate python -B -X utf8 skills/clim-plate/scripts/demo.py --out demo-run
```

The demo creates its own NetCDF, GeoJSON and DEM, calculates Rx1d and Rx5d for two years, and checks the computed values. Open `demo-run/results/Rx5d/figure.pdf` or `figure.png` to see the result. Each method has a PDF, SVG, PNG, annual maps and a statistics CSV. All demo inputs are synthetic.

ArcGIS is optional. Once Conda is installed, Windows users can also set up and check the environment with `./skills/clim-plate/scripts/setup_environment.ps1`. The Agent configures the job. Python reads the arrays, calculates the indices and redraws the maps locally.

## Use with an Agent

Copy the **whole** `skills/clim-plate` directory into the project-level location for your Agent. For example, use `.agents/skills/clim-plate` for Codex or `.claude/skills/clim-plate` for Claude Code. Open that project in your Agent and ask:

> Use the clim-plate skill to run the synthetic demo and show me the two-year Rx5d comparison.

Follow the [Agent setup table](skills/clim-plate/references/agents.md) for Gemini CLI, Qwen Code, Kimi Code CLI and other clients. The calculation and rendering CLI also works independently of any Agent.

## Use your own data

Prepare regular gridded NetCDF and, for a named map, a polygon layer with a name field and known CRS. Write a task JSON following the [input contract](skills/clim-plate/references/methods.md). Run this single-line example from the repository root after replacing the paths and name:

```text
conda run --name clim-plate python skills/clim-plate/scripts/run_region_job.py task.json --boundary districts.geojson --name "Example District" --name-field name --style skills/clim-plate/assets/rx1d.en.json --style skills/clim-plate/assets/rx5d.en.json --mode both --out outputs/district
```

Add `--dem terrain.tif --terrain-boundary municipality.geojson` for overview hillshade clipped to the administrative boundary. Add `--code-field` and `--code` when the name is ambiguous. Choose `preview`, `panel`, `single` or `both`. Use `run_task.py` for calculations without maps. [Four user decisions](skills/clim-plate/references/choices.md)

## Scope and verification

The calculator has 15 daily-input and three monthly-input annual metrics. Blank days or months follow the complete-period rule. Season aggregation, event inventories, trend tests, curvilinear grids and global antimeridian clipping are outside this release's validated workflow. Maps retain native grid values and share one scale for years of the same indicator.

The supplied workflow tests computation and rendering on Windows and Linux after the repository is published. The first local release check used Windows with Python 3.11.10. See the Agent guide for client-specific discovery and permission checks.
