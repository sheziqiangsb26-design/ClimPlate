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
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.path import Path as PlotPath
from matplotlib.patches import Patch, PathPatch, Rectangle
from matplotlib import pyplot as plt
import numpy as np
from osgeo import ogr, osr

from map_support import degrees, hillshade, load_panel
from map_elements import draw_north, draw_scale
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


def terrain_outline(filename):
    payload = json.loads(filename.read_text(encoding="utf-8-sig"))
    item = payload["geometry"] if payload.get("type") == "Feature" else payload
    if item["type"] not in ("Polygon", "MultiPolygon"):
        raise ValueError("Terrain boundary must be one WGS84 GeoJSON Polygon or MultiPolygon")
    coords = item["coordinates"]
    return polygon_path([coords] if item["type"] == "Polygon" else coords)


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


def overlay_layers(context_path):
    groups = {"township": [], "wall": [], "district": [], "heritage": []}
    if context_path:
        context = json.loads(context_path.read_text(encoding="utf-8-sig"))
        for feature in context["features"]:
            key = feature["properties"]["kind"]
            geo = feature["geometry"]
            coordinates = geo["coordinates"]
            if key in ("township", "wall", "district") and geo["type"] in ("LineString", "MultiLineString"):
                groups[key].extend([coordinates] if geo["type"] == "LineString" else coordinates)
            elif key == "heritage" and geo["type"] == "Point":
                groups[key].append(coordinates)
    return groups


def paint_map(ax, data, clip, frame, extent, shade, norm, cmap, context, aspect, bounds=None,
              terrain_clip=None):
    west, east, south, north = frame
    ax.set(xlim=(west, east), ylim=(south, north), facecolor="white", aspect=aspect)
    if shade is not None:
        terrain = ax.imshow(shade, extent=frame, origin="upper", cmap="Greys_r",
                            vmin=-1.1, vmax=1.08, alpha=.62, interpolation="bilinear", zorder=0)
        if terrain_clip is not None:
            terrain.set_clip_path(terrain_clip, ax.transData)
    image = ax.imshow(data, extent=extent, origin="lower", cmap=cmap, norm=norm,
                      interpolation="none", zorder=1)
    image.set_clip_path(clip, ax.transData)
    ax.add_patch(PathPatch(clip, facecolor="none", edgecolor="#233640", lw=.58, zorder=4,
                           path_effects=[patheffects.Stroke(linewidth=1.1, foreground="#fff", alpha=.8),
                                         patheffects.Normal()]))
    for key, color, weight, alpha in (
        ("district", "#6a7378", .36, .55),
        ("township", "#344752", .32, .68),
        ("wall", "#7b2d36", .49, 1.0),
    ):
        if context and context[key]:
            segments = LineCollection(context[key], colors=color, linewidths=weight, alpha=alpha,
                                      zorder=5)
            if key == "wall":
                segments.set_path_effects([
                    patheffects.Stroke(linewidth=weight + .6, foreground="white", alpha=.9),
                    patheffects.Normal()])
            ax.add_collection(segments)
    if context and context["heritage"]:
        lon, lat = np.asarray(context["heritage"])[:, :2].T
        ax.scatter(lon, lat, s=2.7 if bounds else 1.15, c="#fffdf5", edgecolor="#492a34",
                   linewidth=.27 if bounds else .15, alpha=.92 if bounds else .78, zorder=6)
    if bounds:
        w, s, e, n = bounds
        ax.set(xlim=(w, e), ylim=(s, n))
    ax.set_aspect(aspect)
    for spine in ax.spines.values():
        spine.set(linewidth=.45, color="#747b7a")
    return image


def draw_locator(ax, locator, clip, context):
    w, s, e, n = locator["bbox"]
    inset = ax.inset_axes(locator["rect"], zorder=12, facecolor="#fcfcfb")
    inset.set(xlim=(w, e), ylim=(s, n), xticks=[], yticks=[],
              aspect=1 / np.cos(np.deg2rad((s + n) / 2)))
    if context and context["district"]:
        inset.add_collection(LineCollection(context["district"], colors="#a3aaad", linewidths=.38))
    inset.add_patch(PathPatch(clip, facecolor="#6d8090", edgecolor="#4a5a64", lw=.42))
    inset.text(.045, .965, locator["label"], size=5.7, va="top", transform=inset.transAxes,
               bbox={"facecolor": "#fcfcfb", "alpha": .86, "edgecolor": "none", "pad": .4})
    for spine in inset.spines.values():
        spine.set(linewidth=.45, color="#747b7a")


def draw(values, rows, name, clip, frame, extent, shade, norm, cmap, style, unit, single,
         columns=None, context=None, terrain_clip=None):
    west, east, south, north = frame
    chinese = style.get("language") == "zh"
    aspect = 1 / np.cos(np.deg2rad((south + north) / 2))
    ratio = (north - south) * aspect / (east - west)
    compact = single or (columns == 1 if columns else len(rows) == 1)
    cols = 1 if compact else (columns or min(3, len(rows)))
    nrows = (len(rows) + cols - 1) // cols
    width = style.get("single_width_mm", 89) if compact else 183
    margin, gap = (13, 7) if compact else (15, 5)
    panel_width = (width - margin - gap * cols) / cols
    header, footer, row_gap = 14, 23, 9
    locator = style.get("locator")
    zoom = style.get("zoom")
    zoom_height = 0
    if zoom:
        wz, sz, ez, nz = zoom["bbox"]
        zoom_ratio = (nz - sz) / (ez - wz) * aspect
        zoom_height = min(40, panel_width * zoom_ratio, 42 / nrows)
    group_height = (170 - header - footer - (nrows - 1) * row_gap) / nrows
    panel_height = min(panel_width * ratio, group_height - (zoom_height + 9 if zoom else 0))
    set_height = panel_height + (zoom_height + 9 if zoom else 0)
    height = header + nrows * set_height + (nrows - 1) * row_gap + footer
    fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor="white")
    title = f"{name}  {style['title']}" if chinese else f"{name} · {style['title']}"
    fig.text(margin / width, 1 - 3 / height, title, size=8, weight="bold", va="top")
    if not compact:
        fig.text(1 - gap / width, 1 - 3.5 / height, style["method"], size=7, ha="right", va="top")

    for index, (data, row) in enumerate(zip(values, rows)):
        r, c = divmod(index, cols)
        left = margin + c * (panel_width + gap)
        bottom = height - header - r * (set_height + row_gap) - panel_height
        ax = fig.add_axes([left / width, bottom / height, panel_width / width, panel_height / height])
        image = paint_map(ax, data, clip, frame, extent, shade, norm, cmap, context, aspect,
                          terrain_clip=terrain_clip)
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
        ax.grid(color="#fdfdfc", lw=.37, linestyle=(0, (2.0, 2.5)), alpha=.67)
        for spine in ax.spines.values():
            spine.set(linewidth=.45, color="#747b7a")
        if not compact:
            ax.text(0, 1.025, chr(97 + index), transform=ax.transAxes, va="bottom",
                    weight="bold", size=8)
        ax.text(0 if compact else .095, 1.025, str(row["year"]), transform=ax.transAxes,
                va="bottom", weight="bold", size=7)
        if row["coverage_pct"] < 99.9999:
            label = "有效覆盖" if chinese else "Coverage"
            ax.text(1, 1.025, f"{label} {row['coverage_pct']:.1f}%", transform=ax.transAxes,
                    ha="right", va="bottom", size=6.2)
        if locator and index == 0:
            draw_locator(ax, locator, clip, context)
        if zoom:
            w, s, e, n = zoom["bbox"]
            ax.add_patch(Rectangle((w, s), e-w, n-s, fill=False, lw=.75, linestyle=(0, (3, 2)),
                                   edgecolor="#fff", zorder=8,
                                   path_effects=[patheffects.Stroke(linewidth=1.35, foreground="#263840"),
                                                 patheffects.Normal()]))
            local = fig.add_axes([left / width, (bottom - 9 - zoom_height) / height,
                                  panel_width / width, zoom_height / height])
            paint_map(local, data, clip, frame, extent, None, norm, cmap, context, aspect, zoom["bbox"])
            local.set(xticks=[], yticks=[])
            local.apply_aspect()
            local.text(0, 1.02, zoom["label"], transform=local.transAxes, size=6.3, va="bottom")
            draw_scale(local, (w, e, s, n), zoom["scale_km"], zoom.get("scale_anchor", (.065, .095)))
        if index == 0:
            ax.apply_aspect()
            draw_north(ax, style.get("north_anchor", (.085, .94)))
            draw_scale(ax, frame, style["scale_km"], style.get("scale_anchor", (.065, .095)))

    narrow = width < 100
    colorbar_width = width - margin - gap if narrow else .51 * width
    cax = fig.add_axes([margin / width, (12 if narrow else 8.7) / height,
                        colorbar_width / width, 2.15 / height])
    bar = fig.colorbar(image, cax=cax, orientation="horizontal", ticks=style["ticks"])
    bar.outline.set_linewidth(.42)
    bar.ax.tick_params(labelsize=6, length=2, width=.4, pad=1.8)
    bar.ax.set_title(f"{style['legend']} ({unit})", fontsize=6.8, loc="left", pad=3)
    handles = [Line2D([], [], color="#233640", lw=.8, label="研究区边界" if chinese else "Boundary")]
    if context:
        for key, color, zh, en in (
            ("district", "#6a7378", "区界", "District line"),
            ("township", "#344752", "乡镇界", "Township line"),
            ("wall", "#7b2d36", "长城线", "Wall line"),
        ):
            if context[key]:
                handles.append(Line2D([], [], color=color, lw=.65, label=zh if chinese else en))
        if context["heritage"]:
            handles.append(Line2D([], [], color="#522a35", markerfacecolor="#fcfcf9", markersize=2.4,
                                  marker="o", linestyle="none", label="遗产点" if chinese else "Heritage point"))
    if shade is not None:
        handles.append(Patch(facecolor="#d9d8d4", edgecolor="#888a87", lw=.4, label="地形阴影" if chinese else "Terrain"))
    if any(row["coverage_pct"] < 99.9999 for row in rows):
        handles.append(Patch(facecolor="#e1d8ca", edgecolor="#888a87", lw=.4, label="无有效值" if chinese else "No data"))
    legend_columns = min(3, len(handles)) if narrow else (2 if len(handles) > 3 else 1)
    fig.legend(handles=handles, loc="lower right",
               bbox_to_anchor=((.94 if narrow else .963), (1.3 if narrow else 5.5) / height),
               fontsize=6.3, handlelength=1.8, borderaxespad=0, frameon=False,
               ncol=legend_columns)
    return fig


def validate_boxes(style, frame):
    for key in ("zoom", "locator"):
        if not style.get(key):
            continue
        w, s, e, n = style[key]["bbox"]
        if not (-180 <= w < e <= 180 and -86 <= s < n <= 86):
            raise ValueError(f"{key} bbox must be WGS84 west, south, east, north")
        if key == "zoom" and not (frame[0] <= w < e <= frame[1] and frame[2] <= s < n <= frame[3]):
            raise ValueError("Zoom bbox must lie inside the main map extent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("region", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("style", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--dem", type=Path)
    parser.add_argument("--terrain-boundary", type=Path, help="One WGS84 GeoJSON polygon for clipping overview terrain")
    parser.add_argument("--context", type=Path, help="Optional WGS84 GeoJSON cartographic overlays")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mode", choices=("preview", "panel", "single", "both"), default="panel")
    modes.add_argument("--single", dest="mode", action="store_const", const="both",
                       help="同时导出组图及单年 PNG，等同于 --mode both")
    args = parser.parse_args()
    if args.terrain_boundary and not args.dem:
        parser.error("--terrain-boundary requires --dem")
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
    if style.get("frame_bbox"):
        w, s, e, n = style["frame_bbox"]
        if not (-180 <= w <= west < east <= e <= 180 and -86 <= s <= south < north <= n <= 86):
            raise ValueError("frame_bbox must contain the study boundary and use WGS84 coordinates")
        frame = (w, e, s, n)
    validate_boxes(style, frame)
    # Choose legible defaults from the map window, unless specified by the style.
    degree_span = max(frame[1] - frame[0], frame[3] - frame[2])
    tick = ticker.MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(0, 60 * degree_span)
    style.setdefault("grid_step_minutes", float(tick[1]))
    horizontal_km = (frame[1] - frame[0]) * 111.32 * np.cos(np.deg2rad((frame[2] + frame[3]) / 2))
    step = ticker.MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]).tick_values(0, horizontal_km)[1]
    style.setdefault("scale_km", float(step))
    extent = (xe[0], xe[-1], ye[0], ye[-1])
    outline = polygon_path(item["geometry"]["coordinates"])
    context = overlay_layers(args.context)
    shade = hillshade(args.dem, frame) if args.dem else None
    terrain_clip = terrain_outline(args.terrain_boundary) if args.terrain_boundary else None
    data_low, data_high = float(np.nanmin(values)), float(np.nanmax(values))
    if style.get("limits") in (None, "auto"):
        if data_low == data_high:
            data_low, data_high = data_low - .5, data_high + .5
        ticks = ticker.MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]).tick_values(data_low, data_high)
        style["limits"] = [float(ticks[0]), float(ticks[-1])]
        style["ticks"] = ticks.tolist()
    low, high = style["limits"]
    if low > data_low or high < data_high or low >= high:
        raise ValueError("共用色标须覆盖研究区内所有有效值")
    norm = Normalize(low, high)
    if "palette_id" in style:
        path = Path(__file__).resolve().parents[1] / "assets" / "palettes.json"
        palette = json.loads(path.read_text(encoding="utf-8"))[style["palette_id"]]
        cmap = LinearSegmentedColormap.from_list(style["palette_id"], palette)
    elif "cmap" in style:
        cmap = plt.colormaps[style["cmap"]]
    else:
        cmap = LinearSegmentedColormap.from_list("region", style["palette"])
    cmap = cmap.with_extremes(bad="#e2cfae")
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
    if args.terrain_boundary:
        redraw.extend(("--terrain-boundary", str(args.terrain_boundary.resolve())))
    if args.context:
        redraw.extend(("--context", str(args.context.resolve())))
    evidence = {"region": item["properties"], "area_km2": total / 1e6, "unit": unit,
                "area_crs": "EPSG:6933", "display_crs": "EPSG:4326",
                "source_manifest": str(args.manifest.resolve()), "source_npz_sha256": digest,
                "dem": str(args.dem.resolve()) if args.dem else None, "style": style, "annual": rows,
                "terrain_boundary": str(args.terrain_boundary.resolve()) if args.terrain_boundary else None,
                "context": str(args.context.resolve()) if args.context else None,
                "mode": args.mode, "redraw_command_prefix": redraw}
    (args.out / "figure_evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")
    period = f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0])
    minimum, maximum = min(row["coverage_pct"] for row in rows), max(row["coverage_pct"] for row in rows)
    coverage = f"{minimum:g}%" if minimum == maximum else f"{minimum:g}–{maximum:g}%"
    if style.get("language") == "zh":
        caption = (f"{name} {period} 年{style['title']}（{unit}）。各年共用色标。"
                   f"统计表中的区域均值按格元与研究区相交面积加权，有效面积覆盖率为 {coverage}。")
    else:
        caption = (f"{style['title']} ({unit}), {name}, {period}. All years use a shared scale. "
                   f"Means are weighted by grid-cell overlap area. Valid area coverage was {coverage}.")
    if shade is not None:
        caption += " 总览中的浅灰阴影表示地形。" if style.get("language") == "zh" else " Gray shading in the overview shows terrain."
    if style.get("zoom"):
        caption += (" 虚线框对应下方局部图，局部图沿用主图格网与色标。"
                    if style.get("language") == "zh" else
                    " Dashed boxes mark the detail views, which use the same grid and color scale.")
    (args.out / "caption.md").write_text(caption + "\n", encoding="utf-8")
    if args.mode != "single":
        preview = args.mode == "preview"
        prefix = "preview" if preview else "figure"
        formats = ("png",) if preview else ("png", "pdf", "svg")
        for i in range(0, len(rows), 6):
            block = slice(i, i + 6)
            fig = draw(values[block], rows[block], name, outline, frame, extent, shade, norm, cmap,
                       style, unit, single=False, columns=min(3, len(rows)), context=context,
                       terrain_clip=terrain_clip)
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
                       norm, cmap, style, unit, single=True, context=context, terrain_clip=terrain_clip)
            fig.savefig(directory / f"{style['method']}_{year}.png", dpi=style["dpi"])
            plt.close(fig)


if __name__ == "__main__":
    main()
