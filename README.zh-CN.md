# ClimPlate 气候指数与论文制图

**15 项日尺度输入指标，逐项可查计算出处。Python 本地计算，直接生成论文地图。**

把逐日气温或降水格网交给 ClimPlate，即可计算年度指标、按研究区裁剪并导出 PDF、SVG、高清 PNG、图注和统计表。Python 环境配置一次后即可复用，Agent 负责读取研究要求、配置任务和整理出图选项。

[English README](README.md) · [Agent 安装](skills/clim-plate/references/agents.md) · [指标与方法](skills/clim-plate/references/methods.md) · [制图设计](docs/figure-design.md)

[下载 Skill 安装包](https://github.com/sheziqiangsb26-design/climate-paper/raw/refs/heads/downloads-v0.6.1/clim-plate-v0.6.1-skill.zip) · [下载可选合成样例包](https://github.com/sheziqiangsb26-design/climate-paper/raw/refs/heads/downloads-v0.6.1/clim-plate-synthetic-data.zip)

## 北京实测案例

| 平谷区 · 强降水日数 | 密云区 · 最大连续 5 日降水量 |
| --- | --- |
| [![平谷区 2023—2024 年 R20mm 英文图](docs/examples/pinggu-r20mm-2023-2024.jpg)](docs/examples/pinggu-r20mm-2023-2024.jpg) | [![密云区 2023—2024 年 Rx5d 英文图](docs/examples/miyun-rx5d-2023-2024.jpg)](docs/examples/miyun-rx5d-2023-2024.jpg) |

同一指标的两年图共用一个色标，采用完整区界裁剪，并附北京市定位图。[图件说明与数据选项](docs/examples/README.md)

## 快速开始

1. 下载仓库，复制整个 `skills/clim-plate` 文件夹到 Agent 的项目技能目录。Codex 使用 `.agents/skills/clim-plate`。[各 Agent 接入说明](skills/clim-plate/references/agents.md)
2. 有可用的 Python 3.11 和依赖时可以直接复用。也可以先安装 [Miniforge](https://github.com/conda-forge/miniforge#install)，在项目根目录运行以下命令。

```text
conda env create --file skills/clim-plate/scripts/environment.yml
conda run --name clim-plate python -B -X utf8 skills/clim-plate/scripts/demo.py --out demo-run
```

已装 Conda 的 Windows 用户可运行 `./skills/clim-plate/scripts/setup_environment.ps1` 配置并预检环境。ArcGIS 为可选环境。演示会自动生成合成降水、研究区边界和高程，完成后打开 `demo-run/results/Rx5d/figure.pdf`，或直接在 Agent 对话中输入：

> 用 $clim-plate 跑自带示例，给我展示两年 Rx5d 对比图。

## 使用自己的数据

| 任务 | 提前准备 |
| --- | --- |
| 计算气候指数 | NetCDF 路径、变量名、单位、时间频率、分析年份与数据出处。逐日极值使用逐日数据，逐月输入可做受支持的年度汇总。 |
| 用现成指数出图 | 各年 GeoTIFF、指标名称与单位。需要重分类时补充分级阈值、类别编码或配色。 |
| 按地名裁剪 | 研究区面文件及其坐标系，提供名称或行政代码。需要地形或定位图时，另备 DEM、地形阴影或更大范围的边界。 |

支持异步选择的 Agent 会把配色、构图和交付选项合并成一张对话卡片，计算和草稿可同时进行。图版支持跨年统一色标、定位与放大图，修改样式后可复用计算结果。 [出图选项](skills/clim-plate/references/choices.md) · [已有栅格出图](skills/clim-plate/references/prepared-maps.md)

发布版提供 14 项有 ETCCDI 或 ClimDex 依据的指标、1 项有明确计算口径的冻融指标，以及 3 项逐月输入的年度汇总。 [指标与数据要求](skills/clim-plate/references/methods.md) · [指标注册表](skills/clim-plate/assets/registry.json)

[MIT 许可证](LICENSE)
