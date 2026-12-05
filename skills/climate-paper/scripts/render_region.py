"""Clip a verified annual grid to a named polygon and render comparable maps."""
import argparse
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, patheffects, ticker
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D
from matplotlib.path import Path as PlotPath
from matplotlib.patches import Patch, PathPatch
from matplotlib import pyplot as plt
import numpy as np
from osgeo import ogr, osr

from map_support import degrees, hillshade, load_panel, scale_north
from resolve_region import spatial_ref


def cell_edges(centers):
    spacing = np.diff(centers)
    if not spacing.size or not (spacing[0] > 0 and np.allclose(spacing, spacing[0])):
        raise ValueError("地图需要至少两行两列且间隔一致的经纬度格网")
    return np.r_[centers - spacing[0] / 2, centers[-1] + spacing[0] / 2]


def overlap_areas(region, x, y):
    # An ellipsoidal equal-area projection gives comparable areas in any study region.
    area_crs = spatial_ref(6933)
    projection = osr.CoordinateTransformation(spatial_ref(4326), area_crs)
    west, east, south, north = region.GetEnvelope()
    tolerance = 1e-9
    if (west < x[0] - tolerance or east > x[-1] + tolerance
            or south < y[0] - tolerance or north > y[-1] + tolerance):
        raise ValueError("The verified grid does not cover the full study polygon")
    # Split long geographic edges before projecting the clipped pieces to equal area.
    region = region.Clone()
    region.Segmentize(min(x[1] - x[0], y[1] - y[0]) / 4)
    areas = np.zeros((len(y) - 1, len(x) - 1))
    for i, (south, north) in enumerate(zip(y, y[1:])):
        for j, (west, east) in enumerate(zip(x, x[1:])):
            cell = ogr.CreateGeometryFromWkt(
                f"POLYGON (({west} {south}, {east} {south}, {east} {north}, "
                f"{west} {north}, {west} {south}))")
            piece = region.Intersection(cell)
            if piece is not None and piece.GetDimension() == 2 and not piece.IsEmpty():
                piece.Transform(projection)
                areas[i, j] = piece.GetArea()
    if not np.any(areas):
        raise ValueError("研究区与结果格网没有面积重合")
    return areas, float(areas.sum())


def polygon_path(polygons):
    rings = []
    for polygon in polygons:
        for index, ring in enumerate(polygon):
            points = np.asarray(ring)[:, :2]
            x, y = (points - points[0]).T
            ccw = np.dot(x[:-1], y[1:]) > np.dot(y[:-1], x[1:])
            if ccw != (index == 0):
                points = points[::-1]
            rings.append(PlotPath(points, closed=True))
    return PlotPath.make_compound_path(*rings)


def region_stats(years, values, areas, total):
    rows = []
    for year, layer in zip(years, values):
        ok = np.isfinite(layer) & (areas > 0)
        covered = areas[ok].sum()
        rows.append({
            "year": int(year),
            "intersecting_cells": int((areas > 0).sum()),
            "valid_cells": int(ok.sum()),
            "covered_area_km2": round(float(covered / 1e6), 5),
            "coverage_pct": round(min(100, float(100 * covered / total)), 4),
            "area_weighted_mean": round(float(np.average(layer[ok], weights=areas[ok])), 4) if covered else None,
            "min_cell": round(float(layer[ok].min()), 4) if covered else None,
            "max_cell": round(float(layer[ok].max()), 4) if covered else None,
        })
    return rows


def draw(values, rows, name, clip, frame, extent, shade, norm, cmap, style, unit, single):
    west, east, south, north = frame
    chinese = style.get("language") == "zh"
    aspect = 1 / np.cos(np.deg2rad((south + north) / 2))
    ratio = (north - south) * aspect / (east - west)
    compact = single or len(rows) == 1
    cols = 1 if compact else min(3, len(rows))
    nrows = (len(rows) + cols - 1) // cols
    width = 89 if compact else 183
    margin, gap = (13, 7) if compact else (15, 5)
    panel_width = (width - margin - gap * cols) / cols
    panel_height = panel_width * ratio
    header, footer, row_gap = 12, 22, 8
    height = header + nrows * panel_height + (nrows - 1) * row_gap + footer
    fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor="white")
    fig.text(margin / width, 1 - 3 / height, f"{name} {style['title']}" if chinese else f"{style['title']} | {name}",
             size=8, weight="bold", va="top")
    if not compact:
        fig.text(1 - gap / width, 1 - 3.5 / height, style["method"], size=7, ha="right", va="top")

    for index, (data, row) in enumerate(zip(values, rows)):
        r, c = divmod(index, cols)
        left = margin + c * (panel_width + gap)
        bottom = height - header - (r + 1) * panel_height - r * row_gap
        ax = fig.add_axes([left / width, bottom / height, panel_width / width, panel_height / height])
        ax.set(xlim=(west, east), ylim=(south, north), facecolor="#f0efec", aspect=aspect)
        if shade is not None:
            ax.imshow(shade, extent=frame, origin="upper", cmap="Greys_r",
                      vmin=-1.55, vmax=1.06, interpolation="bilinear", zorder=0)
        image = ax.imshow(data, extent=extent, origin="lower", cmap=cmap, norm=norm,
                          interpolation="none", zorder=1)
        ax.set_aspect(aspect)
        image.set_clip_path(clip, ax.transData)
        outline = PathPatch(clip, facecolor="none", edgecolor="#233640", lw=.58, zorder=4,
                            path_effects=[patheffects.Stroke(linewidth=1.1, foreground="#ffffff", alpha=.8),
                                          patheffects.Normal()])
        ax.add_patch(outline)
        interval = style["grid_step_minutes"] / 60
        ax.xaxis.set_major_locator(ticker.MultipleLocator(interval))
        ax.yaxis.set_major_locator(ticker.MultipleLocator(interval))
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _: degrees(value, True)))
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _: degrees(value, False)))
        ax.tick_params(axis="both", length=2, width=.40, pad=2, color="#637076",
                       labelcolor="#343c40", labelsize=6, labelleft=c == 0,
                       labelbottom=index + cols >= len(rows))
        if c:
            ax.tick_params(axis="y", left=False)
        ax.set_axisbelow(False)
        ax.grid(color="#fdfdfc", lw=.48, linestyle=(0, (2.0, 2.0)), alpha=.78)
        for spine in ax.spines.values():
            spine.set(linewidth=.45, color="#747b7a")
        if not compact:
            ax.text(0, 1.025, chr(97 + index), transform=ax.transAxes, va="bottom",
                    weight="bold", size=8)
        ax.text(0 if compact else .095, 1.025, str(row["year"]), transform=ax.transAxes,
                va="bottom", weight="bold", size=7)
        if row["coverage_pct"] >= 99.9999 and row["area_weighted_mean"] is not None:
            label = "区域均值" if chinese else "Area mean"
            subtitle = f"{label} {row['area_weighted_mean']:.1f} {unit}"
        else:
            label = "有效覆盖" if chinese else "Coverage"
            subtitle = f"{label} {row['coverage_pct']:.1f}%"
        ax.text(1, 1.025, subtitle, transform=ax.transAxes, ha="right", va="bottom", size=6.2)
        if index == 0:
            scale_north(ax, frame, style["scale_km"])

    colorbar_width = width - margin - gap if compact else .55 * width
    cax = fig.add_axes([margin / width, 8.5 / height, colorbar_width / width, 2.2 / height])
    bar = fig.colorbar(image, cax=cax, orientation="horizontal", ticks=style["ticks"])
    bar.outline.set_linewidth(.42)
    bar.ax.tick_params(labelsize=6, length=2, width=.4, pad=1.8)
    bar.ax.set_title(f"{style['legend']} ({unit})", fontsize=6.8, loc="left", pad=3)
    handles = [Line2D([], [], color="#233640", lw=.8, label="研究区边界" if chinese else "Boundary")]
    if shade is not None:
        handles.append(Patch(facecolor="#d9d8d4", edgecolor="#888a87", lw=.4, label="地形阴影" if chinese else "Terrain"))
    if any(row["coverage_pct"] < 99.9999 for row in rows):
        handles.append(Patch(facecolor="#e1d8ca", edgecolor="#888a87", lw=.4, label="无有效值" if chinese else "No data"))
    fig.legend(handles=handles, loc="lower right",
               bbox_to_anchor=(1 - gap / width, (0.8 if compact else 5.5) / height),
               fontsize=6.2, handlelength=1.7, borderaxespad=0, frameon=False,
               ncol=len(handles) if compact else 1)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("region", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("style", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--dem", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mode", choices=("preview", "panel", "single", "both"), default="panel")
    modes.add_argument("--single", dest="mode", action="store_const", const="both",
                       help="同时导出组图及单年 PNG，等同于 --mode both")
    args = parser.parse_args()
    ogr.UseExceptions()
    style = json.loads(args.style.read_text(encoding="utf-8"))
    item = json.loads(args.region.read_text(encoding="utf-8"))
    name = item["properties"]["name"]
    geometry = ogr.CreateGeometryFromJson(json.dumps(item["geometry"]))
    x, y, years, raw, unit, digest, _ = load_panel(
        args.manifest.parent, {"manifest": args.manifest.name, "method": style["method"]})
    if x[0] > x[-1]:
        x, raw = x[::-1], raw[:, :, ::-1]
    if y[0] > y[-1]:
        y, raw = y[::-1], raw[:, ::-1, :]
    xe, ye = cell_edges(x), cell_edges(y)
    areas, total = overlap_areas(geometry, xe, ye)
    values = np.where(areas > 0, raw, np.nan)
    rows = region_stats(years, values, areas, total)
    if not np.any(np.isfinite(values)):
        raise ValueError("研究区内没有有效指数值")
    west, south, east, north = item["bbox"]
    dx, dy = east - west, north - south
    pad = style["frame_padding"]
    frame = (west - pad * dx, east + pad * dx, south - pad * dy, north + pad * dy)
    # Choose legible defaults from the map window, unless specified by the style.
    degree_span = max(dx, dy) * (1 + 2 * pad)
    tick = ticker.MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(0, 60 * degree_span)
    style.setdefault("grid_step_minutes", float(tick[1]))
    horizontal_km = dx * (1 + 2 * pad) * 111.32 * np.cos(np.deg2rad((south + north) / 2))
    step = ticker.MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]).tick_values(0, horizontal_km)[1]
    style.setdefault("scale_km", float(step))
    extent = (xe[0], xe[-1], ye[0], ye[-1])
    outline = polygon_path(item["geometry"]["coordinates"])
    shade = hillshade(args.dem, frame) if args.dem else None
    data_low, data_high = float(np.nanmin(values)), float(np.nanmax(values))
    if style.get("limits") in (None, "auto"):
        ticks = ticker.MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]).tick_values(data_low, data_high)
        style["limits"] = [float(ticks[0]), float(ticks[-1])]
        style["ticks"] = ticks.tolist()
    low, high = style["limits"]
    if low > data_low or high < data_high or low >= high:
        raise ValueError("共用色标须覆盖研究区内所有有效值")
    norm = Normalize(low, high)
    cmap = LinearSegmentedColormap.from_list("region", style["palette"]).with_extremes(bad="#e1d8ca")
    labels = f"{name} {style['title']} {style['legend']}"
    if (style.get("language") == "zh" or not labels.isascii()) and not args.font:
        parser.error("Supply --font with a local font covering the requested map labels")
    family = "DejaVu Sans"
    if args.font:
        font_manager.fontManager.addfont(args.font)
        family = font_manager.FontProperties(fname=args.font).get_name()
    plt.rcParams.update({"font.family": [family, "DejaVu Sans"], "font.size": 7, "text.color": "#1b262d",
                         "pdf.fonttype": 42, "pdf.compression": 0, "svg.fonttype": "none",
                         "axes.unicode_minus": False})
    args.out.mkdir(parents=True, exist_ok=False)
    style_snapshot = args.out / "style.json"
    style_snapshot.write_text(json.dumps(style, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (args.out / "annual_summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    np.savez_compressed(args.out / "region_grid.npz", year=years, lat=y, lon=x, value=values,
                        overlap_m2=areas, unit=unit)
    redraw = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
              str(args.region.resolve()), str(args.manifest.resolve()), str(style_snapshot.resolve())]
    if args.font:
        redraw.extend(("--font", str(args.font.resolve())))
    if args.dem:
        redraw.extend(("--dem", str(args.dem.resolve())))
    evidence = {"region": item["properties"], "area_km2": total / 1e6, "unit": unit,
                "area_crs": "EPSG:6933", "display_crs": "EPSG:4326",
                "source_manifest": str(args.manifest.resolve()), "source_npz_sha256": digest,
                "dem": str(args.dem.resolve()) if args.dem else None, "style": style, "annual": rows,
                "mode": args.mode, "redraw_command_prefix": redraw}
    (args.out / "figure_evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")
    if args.mode != "single":
        preview = args.mode == "preview"
        prefix = "preview" if preview else "figure"
        formats = ("png",) if preview else ("png", "pdf", "svg")
        for i in range(0, len(rows), 6):
            block = slice(i, i + 6)
            fig = draw(values[block], rows[block], name, outline, frame, extent, shade, norm, cmap,
                       style, unit, single=False)
            stem = prefix if len(rows) <= 6 else f"{prefix}_{years[i]}"
            for fmt in formats:
                dpi = min(200, style["dpi"]) if preview else (
                    style["dpi"] if fmt == "png" else min(300, style["dpi"]))
                fig.savefig(args.out / f"{stem}.{fmt}", dpi=dpi)
            plt.close(fig)
    if args.mode in ("single", "both"):
        directory = args.out / "annual_maps"
        directory.mkdir()
        for i, year in enumerate(years):
            fig = draw(values[i:i+1], rows[i:i+1], name, outline, frame, extent, shade,
                       norm, cmap, style, unit, single=True)
            fig.savefig(directory / f"{style['method']}_{year}.png", dpi=style["dpi"])
            plt.close(fig)


if __name__ == "__main__":
    main()
