# 当前对话中的出图选项

优先调用宿主的异步用户输入工具。Codex 提供 request_user_input_async 时，将本次尚未明确的选项合并到一次调用。工具返回后继续工作，接收用户稍后提交的选项或自由文本。卡片的位置和外观由宿主决定。

| 卡片字段 | 推荐选项 | 自由文本例子 |
| --- | --- | --- |
| 分级与配色 | 推荐分级、连续青蓝、自定义 | 40、80、120、180 mm 四个边界，青蓝色 |
| 图版构图 | 推荐构图、仅主图、自定义 | 右侧加北京市定位图 |
| 图件交付 | 按选择直接导出、先看预览、稍后决定 | 两年并列，导出 PDF 和 PNG |

在卡片题干注明已核实的研究区、年份和指标，用户可以直接在自由文本中调整。已明确的字段无需重问。研究区、输入数据或度量定义存在实质歧义时，先继续可独立完成的检查，并在同一张卡片中询问该项。接收回复后，优先使用最新明确选择，按需重做受影响的步骤。多个指标共享一张卡片。

卡片不可用时，继续计算和出草稿，汇总预览时给一条简短文字选择。用户选择先看预览时，将图展示在当前对话，用异步卡片收集“导出、修改、暂存”。已通过卡片选定“直接导出”的任务，在版式验收后交付。未提交的预选值用于草稿。程序以用户实际提交的回复记录选择。

## Agent 后台接口

任务文件引用已有计算结果，路径相对任务文件。选填 font、context、dem、hillshade、terrain_boundary，dem 与 hillshade 二选一。导入已有 GeoTIFF 时设 prepared 为 true。

```json
{"region":"study.geojson","manifest":"calculation/manifest.json","style":"style.json","export_mode":"both"}
```

```text
python scripts/plot_wizard.py init --combined --job job.json --session run/session.json
python scripts/plot_wizard.py draft --session run/session.json
python scripts/plot_wizard.py apply --session run/session.json --reply-file run/user-reply.txt --file run/chosen-style.json
python scripts/plot_wizard.py apply --session run/session.json --reply-file run/user-reply.txt --delivery export
```

两条 apply 命令对应不同交付选择，每轮执行一条。只有用户明确选择直接导出时，才使用 --delivery export。--file 选填，有自定义配色、分级或构图时传入完整样式或补充字段。已确认的已有样式可直接复用。用户修改研究区、年份、指标或数据源时，先重核验对应输入，必要时初始化新会话。用户回复文件保存本轮真实原话，采用 UTF-8。

使用 next 读回会话，status 为 collect_while_working 时可继续计算和草稿。草稿与交付图件分目录保存，草稿确认记录只适用于预览。在先看预览的流程中，用户确认后运行：

```text
python scripts/plot_wizard.py answer --session run/session.json --expected-step delivery --choice export --reply-file run/delivery-reply.txt
```

使用 revise 可回到合并选项。旧会话可继续使用其原有 answer 步骤。相同参数下复用已有格网，布局变化只重新绘图。正式交付附图件、统计、样式和方法记录。
