# Climate Paper 气候指数与论文制图

从逐日或逐月 NetCDF 计算年度气候指标，按给定行政区或研究区裁切，批量生成逐年图和对比图。可以由 AI Agent 调用，也可直接在本地终端执行。 [English README](README.md)

## 第一次运行

下载或克隆本项目。如果电脑没有可用的 Python 环境，先安装 [Miniforge](https://github.com/conda-forge/miniforge#install)，然后在项目根目录执行：

```text
conda env create --file skills/climate-paper/scripts/environment.yml
conda run --name climate-paper python -B -X utf8 skills/climate-paper/scripts/demo.py --out demo-run
```

演示会自动生成合成逐日降水、研究区边界和 DEM。它重算两个年度的 Rx1d、Rx5d，并核对格元值。完成后打开 `demo-run/results/Rx5d/figure.pdf`。每个指标均生成论文组图、逐年 PNG、统计表和重绘配置。你也可以用现有 Python 3.11 运行预检，通过后直接复用。

## 装进 Agent

复制整个 `skills/climate-paper` 文件夹到 Agent 的项目技能目录。例如 Codex 放在 `.agents/skills/climate-paper`，Claude Code 放在 `.claude/skills/climate-paper`。打开该项目后输入：

> 用 climate-paper 跑自带示例，展示两年 Rx5d 对比图。

其他客户端的目录、加载方式、环境权限和验证步骤见 [Agent 接入说明](skills/climate-paper/references/agents.md)。仅能聊天的 Agent 可以整理任务配置或解译结果，再由本地 CLI 运行计算。

## 使用自己的数据

1. 按[输入与方法](skills/climate-paper/references/methods.md)填写指标、年份、NetCDF 变量和来源。需要按地名裁切时提供有坐标系和名称字段的面图层。
2. 使用 `run_region_job.py` 执行计算和制图，具体命令见 [英文快速开始](README.md#use-your-own-data)。可先预览，再选组图、逐年图或两套图。
3. 中文图使用 `assets/` 中的 `.zh.json` 样式，并传入实际中文字体文件，例如 `--font "C:/Windows/Fonts/msyh.ttc"`。可选提供 DEM。
4. 用已有的 `manifest.json`、`style.json` 和重绘配置改色带或版式。数值结果由计算清单核对。

当前提供 15 项逐日输入和 3 项逐月输入的年度计算。命名研究区制图适用规则经纬网。首轮本机实测使用 Windows 和 Python 3.11.10；GitHub Actions 已配置 Windows、Linux 的依赖安装和端到端示例，各 Agent 的识别与授权可按接入表单独验收。
