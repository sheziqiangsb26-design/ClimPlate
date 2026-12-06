# Figure gallery / 图件示例

| Figure | Input and display |
| --- | --- |
| [Pinggu District · R20mm](pinggu-r20mm-2023-2024.jpg) | Annual count of days with daily precipitation ≥20 mm. |
| [Miyun District · Rx5d](miyun-rx5d-2023-2024.jpg) | Annual maximum precipitation over complete consecutive five-day windows. |

The panels compare 2023 and 2024. Each uses the project’s clipped Jing–Jin–Ji daily precipitation NetCDF series, the corresponding polygon from the 2023 Beijing district boundary layer and the same color scale across years. The published images are figure previews. The local workflow exports PDF, SVG, 600 dpi PNG and area-weighted tables.

## Inputs for your own maps / 数据准备

The built-in [synthetic demo](../../skills/clim-plate/scripts/demo.py) generates a ready-to-use climate grid, region polygon and DEM. You can run it with the source package alone. The project’s Beijing boundary and terrain layers are separate local assets pending confirmation of redistribution terms. To reproduce the layout on your own data, use an appropriately licensed study boundary and, optionally, a DEM or hillshade. [Prepared raster and terrain options](../../skills/clim-plate/references/prepared-maps.md)

内置合成演示会自动生成气候格网、研究区和高程文件。项目使用的北京市区界与地形底图另存为本地素材，待核实再分发许可。使用自己的数据时，提供经授权的研究区和降水格网即可，可加 DEM 或地形阴影。
