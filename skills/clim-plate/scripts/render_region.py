"""Clip a verified annual grid to a named polygon and render comparable maps."""
import argparse
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, patheffects, ticker
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap, Normalize
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.path import Path as PlotPath
from matplotlib.patches import Patch, PathPatch, Rectangle
from matplotlib import pyplot as plt
import numpy as np
from osgeo import ogr, osr

from map_support import degrees, hillshade, load_panel, read_hillshade
from map_elements import place_map_keys, validate_layout, validate_site_labels
from classification import apply_classification, write_class_summary
from prepared_grid import read_prepared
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


def region_stats(years, values, areas, total, codes=False):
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
            "area_weighted_mean": round(float(np.average(layer[ok], weights=areas[ok])), 4) if covered and not codes else None,
            "min_cell": round(float(layer[ok].min()), 4) if covered and not codes else None,
            "max_cell": round(float(layer[ok].max()), 4) if covered and not codes else None,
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


def draw_locator(ax, locator, clip, context, focus_box=None):
    w, s, e, n = locator["bbox"]
    inset = ax
    inset.set(xlim=(w, e), ylim=(s, n), xticks=[], yticks=[],
              aspect=1 / np.cos(np.deg2rad((s + n) / 2)))
    if context and context["district"]:
        inset.add_collection(LineCollection(context["district"], colors="#a3aaad", linewidths=.38))
    if focus_box:
        fw, fe, fs, fn = focus_box
        inset.add_patch(Rectangle((fw, fs), fe - fw, fn - fs, lw=.9, edgecolor="#8b3740",
                                  facecolor="#8b374027", zorder=5))
    else:
        inset.add_patch(PathPatch(clip, facecolor="#6d8090", edgecolor="#4a5a64", lw=.42))
    inset.set_title(locator["label"], loc="left", fontsize=7, pad=4)
    for spine in inset.spines.values():
        spine.set(linewidth=.45, color="#747b7a")


def figure_title(style, unit):
    return f"{style['legend']} ({unit})" if unit else style["legend"]


def make_colorbar(fig, image, rectangle, style, unit):
    ax = fig.add_axes(rectangle)
    bar = fig.colorbar(image, cax=ax, orientation="horizontal", ticks=style["ticks"])
    if style.get("classification"):
        bar.set_ticks(style["ticks"], labels=style["classification"]["labels"])
    bar.outline.set_linewidth(.42)
    bar.ax.tick_params(labelsize=6, length=2, width=.4, pad=1.8)
    bar.ax.set_title(figure_title(style, unit), fontsize=7, loc="left", pad=3)
    return ax


def overlay_handles(context, shade, rows, chinese):
    handles = [Line2D([], [], color="#233640", lw=.8, label="研究区边界" if chinese else "Boundary")]
    for key, color, zh, en in (
        ("district", "#6a7378", "区界", "District line"),
        ("township", "#344752", "乡镇界", "Township line"),
        ("wall", "#7b2d36", "长城线", "Wall line"),
    ):
        if context and context[key]:
            handles.append(Line2D([], [], color=color, lw=.65, label=zh if chinese else en))
    if context and context["heritage"]:
        handles.append(Line2D([], [], color="#522a35", markerfacecolor="#fcfcf9", markersize=2.4,
                              marker="o", linestyle="none", label="遗产点" if chinese else "Heritage point"))
    if shade is not None:
        handles.append(Patch(facecolor="#d9d8d4", edgecolor="#888a87", lw=.4,
                             label="地形阴影" if chinese else "Terrain"))
    if any(row["coverage_pct"] < 99.9999 for row in rows):
        handles.append(Patch(facecolor="#e1d8ca", edgecolor="#888a87", lw=.4,
                             label="无有效值" if chinese else "No data"))
    return handles


def annotate_ticks(ax, interval, left=True, bottom=True):
    ax.xaxis.set_major_locator(ticker.MultipleLocator(interval))
    ax.yaxis.set_major_locator(ticker.MultipleLocator(interval))
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: degrees(v, True)))
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: degrees(v, False)))
    ax.tick_params(length=2, width=.4, pad=2.4, color="#667176", labelcolor="#39464b",
                   labelsize=6.4, left=left, labelleft=left, labelbottom=bottom)


def draw_focus(data, row, name, clip, frame, extent, shade, norm, cmap, style, unit, context,
               terrain_clip):
    west, east, south, north = frame
    aspect = 1 / np.cos(np.deg2rad((south + north) / 2))
    width, map_width, footer, header = 183, 108, 23, 15
    body = min(118, max(88, map_width * (north - south) * aspect / (east - west)))
    height = footer + body + header
    fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor="white")
    chinese = style.get("language") == "zh"
    def axis(x, y, w, h):
        return fig.add_axes([x / width, y / height, w / width, h / height])
    head = fig.text(16 / width, 1 - 3 / height, f"{name}  {row['year']}  {style['title']}",
                    size=8, weight="bold", va="top")
    main = axis(16, footer, map_width, body)
    image = paint_map(main, data, clip, frame, extent, shade, norm, cmap, context, aspect,
                      terrain_clip=terrain_clip)
    annotate_ticks(main, style["grid_step_minutes"] / 60)
    main.apply_aspect()
    handles = overlay_handles(context, shade, [row], chinese)
    sites = style.get("sites", [])
    direct = style.get("site_labels") == "direct"
    names = []
    for i, site in enumerate(sites, 1):
        x, y = site["coordinates"]
        if not (west <= x <= east and south <= y <= north):
            raise ValueError(f"Site lies outside the focus map: {site['name']}")
        if direct:
            main.scatter([x], [y], s=24, facecolor="white", edgecolor="#742e39",
                         linewidth=1, zorder=10)
            names.append(main.annotate(site["name"], (x, y), xytext=site.get("label_offset", (6, 6)),
                                       textcoords="offset points", fontsize=7, color="#662b35", zorder=11,
                                       bbox={"fc": "white", "alpha": .9, "ec": "none", "pad": 1.1}))
        else:
            main.annotate(str(i), (x, y), ha="center", va="center", fontsize=6, color="#742e39", zorder=10,
                          bbox={"boxstyle": "circle,pad=.18", "fc": "white", "ec": "#742e39", "lw": .72})
            marker = Line2D([], [], color="#742e39", linestyle="none", marker=f"${i}$", markersize=6)
            marker.set_label(site["name"])
            handles.insert(i - 1, marker)
    if direct:
        handles.insert(0, Line2D([], [], marker="o", markerfacecolor="white", color="#742e39",
                                 markersize=4, linestyle="none", label="定位点" if chinese else "Landmark"))
    legend = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(133 / width,
                        (footer + body - 1) / height), fontsize=7, frameon=False,
                        handlelength=1.6, labelspacing=.7, borderaxespad=0)
    groups = {"heading": [head], "focus map": [main], "map symbols": [legend]}
    if style.get("locator"):
        location = axis(133, footer + 1, 44, 40)
        draw_locator(location, style["locator"], clip, context, focus_box=frame)
        groups["locator"] = [location]
    color_axis = make_colorbar(fig, image, [16 / width, 8 / height, map_width / width, 2.5 / height],
                              style, unit)
    groups["color scale"] = [color_axis]
    in_map = place_map_keys(main, frame, style["scale_km"], clip)
    fig.clim_plate_layout = validate_layout(fig, groups)
    validate_site_labels(main, names)
    fig.clim_plate_layout["in_map_keys"] = {"focus": in_map}
    return fig


def draw(values, rows, name, clip, frame, extent, shade, norm, cmap, style, unit, single,
         columns=None, context=None, terrain_clip=None):
    west, east, south, north = frame
    chinese = style.get("language") == "zh"
    aspect = 1 / np.cos(np.deg2rad((south + north) / 2))
    compact = single or (columns == 1 if columns else len(rows) == 1)
    locator, zoom = style.get("locator"), style.get("zoom")
    cols = 1 if compact else (columns or min(3, len(rows)))
    nrows = (len(rows) + cols - 1) // cols
    width = style.get("single_width_mm", 89) if compact else 183
    if locator:
        width = max(width, 124)
    margin, gap, reserve = 15, 7, 33 if locator else 0
    panel_width = (width - margin - gap * cols - reserve) / cols
    header, footer, row_gap = 15, 36, 10
    zoom_height = 0
    if zoom:
        w, s, e, n = zoom["bbox"]
        zoom_height = min(37, panel_width * (n - s) * aspect / (e - w), 39 / nrows)
    detail_height = zoom_height + 16 if zoom else 0
    group_height = (170 - header - footer - (nrows - 1) * row_gap) / nrows
    panel_height = min(panel_width * (north - south) * aspect / (east - west),
                       group_height - detail_height)
    row_height = panel_height + detail_height
    height = header + nrows * row_height + (nrows - 1) * row_gap + footer
    fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor="white")
    def axis(x, y, w, h):
        return fig.add_axes([x / width, y / height, w / width, h / height])
    title = f"{name}  {style['title']}" if chinese else f"{name} · {style['title']}"
    if compact:
        title = f"{name}\n{style['title']}"
    head = fig.text(margin / width, 1 - 3 / height, title, size=8, weight="bold", va="top")
    groups = {"heading": [head]}
    in_map = {}
    for i, (data, row) in enumerate(zip(values, rows)):
        r, c = divmod(i, cols)
        x = margin + c * (panel_width + gap)
        y = height - header - r * (row_height + row_gap) - panel_height
        main = axis(x, y, panel_width, panel_height)
        image = paint_map(main, data, clip, frame, extent, shade, norm, cmap, context, aspect,
                          terrain_clip=terrain_clip)
        annotate_ticks(main, style["grid_step_minutes"] / 60, left=c == 0,
                       bottom=i + cols >= len(rows))
        main.set_title(str(row["year"]), loc="left", fontsize=7, weight="bold", pad=4)
        if row["coverage_pct"] < 99.9999:
            label = "有效覆盖" if chinese else "Coverage"
            main.set_title(f"{label} {row['coverage_pct']:.1f}%", loc="right", fontsize=6.2, pad=4)
        main.apply_aspect()
        groups[f"overview {i+1}"] = [main]
        if zoom:
            w, s, e, n = zoom["bbox"]
            main.add_patch(Rectangle((w, s), e-w, n-s, fill=False, lw=.82, linestyle=(0, (3, 2)),
                                     edgecolor="#fff", zorder=8,
                                     path_effects=[patheffects.Stroke(linewidth=1.25, foreground="#263840"),
                                                   patheffects.Normal()]))
            detail = axis(x, y - 9 - zoom_height, panel_width, zoom_height)
            paint_map(detail, data, clip, frame, extent, None, norm, cmap, context, aspect, zoom["bbox"])
            detail.set(xticks=[], yticks=[])
            detail.set_title(zoom["label"], loc="left", fontsize=6.3, pad=2)
            detail.apply_aspect()
            groups[f"detail {i+1}"] = [detail]
            in_map[f"detail {i+1}"] = place_map_keys(detail, (w, e, s, n), zoom["scale_km"], clip, detail=True)
        in_map[f"overview {i+1}"] = place_map_keys(main, frame, style["scale_km"], clip)
    narrow = width < 100
    colorbar_width = width - margin - gap if narrow else .48 * width
    groups["color scale"] = [make_colorbar(fig, image, [margin / width, (24 if narrow else 17) / height,
                                                       colorbar_width / width, 2.35 / height], style, unit)]
    symbols = fig.legend(handles=overlay_handles(context, shade, rows, chinese), loc="lower right",
                         bbox_to_anchor=(.96, (10 if narrow else 12) / height), fontsize=6.3,
                         handlelength=1.7, borderaxespad=0, frameon=False, ncol=3 if narrow else 2)
    groups["map symbols"] = [symbols]
    if locator:
        location = axis(width - 31, footer + 2, 27, 29)
        draw_locator(location, locator, clip, context)
        groups["locator"] = [location]
    fig.clim_plate_layout = validate_layout(fig, groups)
    fig.clim_plate_layout["in_map_keys"] = in_map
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
        if key == "locator" and style.get("layout") == "focus":
            covers_main = w <= frame[0] < frame[1] <= e and s <= frame[2] < frame[3] <= n
            same_extent = np.allclose((w, e, s, n), frame, rtol=0, atol=1e-8)
            if not covers_main or same_extent:
                raise ValueError("The focus locator must show a broader area containing the primary map")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("region", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("style", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--font", type=Path)
    confirmation = parser.add_mutually_exclusive_group()
    confirmation.add_argument("--receipt", type=Path)
    confirmation.add_argument("--unattended", help="Explicit user instruction or synthetic test reason")
    terrain = parser.add_mutually_exclusive_group()
    terrain.add_argument("--dem", type=Path)
    terrain.add_argument("--hillshade", type=Path, help="Reusable hillshade GeoTIFF, values in 0–1")
    parser.add_argument("--prepared", action="store_true", help="Read an input JSON referencing prepared rasters")
    parser.add_argument("--terrain-boundary", type=Path, help="One WGS84 GeoJSON polygon for clipping overview terrain")
    parser.add_argument("--context", type=Path, help="Optional WGS84 GeoJSON cartographic overlays")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mode", choices=("preview", "panel", "single", "both"), default="panel")
    modes.add_argument("--single", dest="mode", action="store_const", const="both",
                       help="同时导出组图及单年 PNG，等同于 --mode both")
    args = parser.parse_args()
    from map_confirmation import verify_confirmation
    try:
        verification = verify_confirmation(args)
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))
    if args.terrain_boundary and not (args.dem or args.hillshade):
        parser.error("--terrain-boundary requires --dem or --hillshade")
    ogr.UseExceptions()
    style = json.loads(args.style.read_text(encoding="utf-8"))
    item = json.loads(args.region.read_text(encoding="utf-8"))
    name = item["properties"]["name"]
    geometry = ogr.CreateGeometryFromJson(json.dumps(item["geometry"]))
    prepared, digest = [], None
    if args.prepared:
        x, y, years, raw, unit, prepared = read_prepared(args.manifest, item["bbox"], style["method"])
    else:
        x, y, years, raw, unit, digest, _ = load_panel(
            args.manifest.parent, {"manifest": args.manifest.name, "method": style["method"]})
    if x[0] > x[-1]:
        x, raw = x[::-1], raw[:, :, ::-1]
    if y[0] > y[-1]:
        y, raw = y[::-1], raw[:, ::-1, :]
    xe, ye = cell_edges(x), cell_edges(y)
    areas, total = overlap_areas(geometry, xe, ye)
    values = np.where(areas > 0, raw, np.nan)
    if not np.any(np.isfinite(values)):
        raise ValueError("研究区内没有有效指数值")
    classified = None
    if style.get("classification"):
        classified, style["classification"] = apply_classification(values, style["classification"], args.style.parent)
    rows = region_stats(years, values, areas, total,
                        classified is not None and style["classification"]["mode"] == "codes")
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
    if args.hillshade:
        shade = read_hillshade(args.hillshade, frame)
    terrain_clip = terrain_outline(args.terrain_boundary) if args.terrain_boundary else None
    data_low, data_high = float(np.nanmin(values)), float(np.nanmax(values))
    if classified is None and style.get("limits") in (None, "auto"):
        if data_low == data_high:
            data_low, data_high = data_low - .5, data_high + .5
        ticks = ticker.MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]).tick_values(data_low, data_high)
        style["limits"] = [float(ticks[0]), float(ticks[-1])]
        style["ticks"] = ticks.tolist()
    if classified is not None:
        colors = style["classification"]["colors"]
        cmap = ListedColormap(colors)
        style["ticks"] = list(range(len(colors)))
        norm = BoundaryNorm(np.arange(len(colors) + 1) - .5, cmap.N)
    else:
        low, high = style["limits"]
        if low > data_low or high < data_high or low >= high:
            raise ValueError("Color scale must cover the complete mapped data range")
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
    destination = args.out.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".clim-plate-") as temporary:
        product = Path(temporary) / "product"
        product.mkdir()
        (product / "confirmation.json").write_text(json.dumps(verification, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")
        style_snapshot = product / "style.json"
        style_snapshot.write_text(json.dumps(style, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with (product / "annual_summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        np.savez_compressed(product / "region_grid.npz", year=years, lat=y, lon=x, value=values,
                            overlap_m2=areas, unit=unit)
        plot_values = values if classified is None else classified
        if classified is not None:
            write_class_summary(product / "class_summary.csv", years, classified, areas, style["classification"])
        redraw = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                  str(args.region.resolve()), str(args.manifest.resolve()), str(args.style.resolve()),
                  "--mode", args.mode]
        if args.receipt:
            redraw.extend(("--receipt", str(args.receipt.resolve())))
        if args.unattended:
            redraw.extend(("--unattended", args.unattended))
        if args.font:
            redraw.extend(("--font", str(args.font.resolve())))
        if args.dem:
            redraw.extend(("--dem", str(args.dem.resolve())))
        if args.hillshade:
            redraw.extend(("--hillshade", str(args.hillshade.resolve())))
        if args.prepared:
            redraw.append("--prepared")
        if args.terrain_boundary:
            redraw.extend(("--terrain-boundary", str(args.terrain_boundary.resolve())))
        if args.context:
            redraw.extend(("--context", str(args.context.resolve())))
        evidence = {"region": item["properties"], "area_km2": total / 1e6, "unit": unit,
                    "area_crs": "EPSG:6933", "display_crs": "EPSG:4326",
                    "source_manifest": str(args.manifest.resolve()), "source_npz_sha256": digest,
                    "dem": str(args.dem.resolve()) if args.dem else None, "style": style, "annual": rows,
                    "terrain_boundary": str(args.terrain_boundary.resolve()) if args.terrain_boundary else None,
                    "prepared_rasters": prepared,
                    "hillshade": str(args.hillshade.resolve()) if args.hillshade else None,
                    "context": str(args.context.resolve()) if args.context else None,
                    "mode": args.mode, "redraw_command_prefix": redraw}
        (product / "figure_evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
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
        if classified is not None:
            caption += " 分级规则见图层设置及分级统计表。" if style.get("language") == "zh" else " Class definitions are saved with the figure."
        if style.get("zoom"):
            caption += (" 虚线框对应下方局部图，局部图沿用主图格网与色标。"
                        if style.get("language") == "zh" else
                        " Dashed boxes mark the detail views, which use the same grid and color scale.")
        (product / "caption.md").write_text(caption + "\n", encoding="utf-8")
        audits = {}
        def export(fig, stem, formats):
            audits[stem] = fig.clim_plate_layout
            for fmt in formats:
                dpi = min(200, style["dpi"]) if args.mode == "preview" else (
                    style["dpi"] if fmt == "png" else min(300, style["dpi"]))
                fig.savefig(product / f"{stem}.{fmt}", dpi=dpi)
            plt.close(fig)
        prefix = "preview" if args.mode == "preview" else "figure"
        formats = ("png",) if args.mode == "preview" else ("png", "pdf", "svg")
        if style.get("layout") == "focus":
            for data, row in zip(plot_values, rows):
                fig = draw_focus(data, row, name, outline, frame, extent, shade, norm, cmap,
                                 style, unit, context, terrain_clip)
                export(fig, f"{prefix}_{row['year']}", formats)
        else:
            if args.mode != "single":
                for i in range(0, len(rows), 6):
                    block = slice(i, i + 6)
                    fig = draw(plot_values[block], rows[block], name, outline, frame, extent, shade,
                               norm, cmap, style, unit, single=False, columns=min(3, len(rows)),
                               context=context, terrain_clip=terrain_clip)
                    export(fig, prefix if len(rows) <= 6 else f"{prefix}_{years[i]}", formats)
            if args.mode in ("single", "both"):
                (product / "annual_maps").mkdir()
                for i, year in enumerate(years):
                    fig = draw(plot_values[i:i+1], rows[i:i+1], name, outline, frame, extent, shade,
                               norm, cmap, style, unit, single=True, context=context, terrain_clip=terrain_clip)
                    export(fig, f"annual_maps/{style['method']}_{year}", ("png",))
        (product / "layout_check.json").write_text(json.dumps(audits, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
        product.rename(destination)


if __name__ == "__main__":
    main()
