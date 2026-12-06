"""Vector map furniture for the regular, north-up WGS84 layout."""
import math

from matplotlib.collections import LineCollection, PathCollection
from matplotlib.patches import Polygon, Rectangle
from matplotlib.text import Text
from matplotlib.transforms import Bbox


def scale_fraction(frame, km, anchor_y):
    """Length along the WGS84 parallel at the scale bar's displayed latitude."""
    west, east, south, north = frame
    phi = math.radians(south + anchor_y * (north - south))
    radius = 6378137.0 / math.sqrt(1 - 0.00669437999014 * math.sin(phi) ** 2)
    length = radius * math.cos(phi) * math.radians(east - west)
    if not 0 < km * 1000 <= 0.4 * length:
        raise ValueError("Scale bar must cover no more than 40% of this map's width")
    return km * 1000 / length


def draw_scale(ax, frame, km, anchor=(.065, .095)):
    x, y = anchor
    width = scale_fraction(frame, km, y)
    height_mm = ax.get_position().height * ax.figure.get_figheight() * 25.4
    bar_height = 0.85 / height_mm
    ink = "#25323a"
    artists = []
    for i in range(4):
        artists.append(ax.add_patch(Rectangle((x + i * width / 4, y), width / 4, bar_height,
                               transform=ax.transAxes, facecolor=ink if i % 2 == 0 else "white",
                               edgecolor=ink, linewidth=.45, zorder=13)))
    label_y = y + bar_height + .8 / height_mm
    printed_mm = width * ax.get_position().width * ax.figure.get_figwidth() * 25.4
    stops = [(0, "0"), (1, f"{km:g} km")]
    if printed_mm >= 12:
        stops.insert(1, (.5, f"{km / 2:g}"))
    for fraction, label in stops:
        artists.append(ax.text(x + fraction * width, label_y, label, transform=ax.transAxes,
                               fontsize=6, ha="left" if fraction == 1 else "center", va="bottom", zorder=14))
    return artists


def draw_north(ax, anchor=(.085, .94)):
    x, top = anchor
    rect = ax.get_position()
    width_mm = rect.width * ax.figure.get_figwidth() * 25.4
    height_mm = rect.height * ax.figure.get_figheight() * 25.4
    dy, dx = 5.4 / height_mm, 1.7 / width_mm
    tip = (x, top - 2.8 / height_mm)
    center = (x, tip[1] - .63 * dy)
    ink = "#25323a"
    artists = []
    for side, fill in ((-1, ink), (1, "white")):
        outside = (x + side * dx, tip[1] - dy)
        artists.append(ax.add_patch(Polygon([tip, center, outside], transform=ax.transAxes, facecolor=fill,
                                            edgecolor=ink, linewidth=.5, zorder=13)))
    artists.append(ax.text(x, top, "N", transform=ax.transAxes, fontsize=6.1, weight="medium",
                           ha="center", va="top", zorder=14))
    return artists


def place_map_keys(ax, frame, km, outline, detail=False):
    """Place both keys inside the map, clear of outline, overlays and labels."""
    renderer = ax.figure.canvas.get_renderer()
    frame_box = ax.bbox.padded(-2)
    outline = outline.transformed(ax.transData)
    occupied = [label.get_window_extent(renderer) for label in ax.texts]
    lines = [path.transformed(ax.transData) for group in ax.collections
             if isinstance(group, LineCollection) for path in group.get_paths()]
    lines.extend(patch.get_path().transformed(patch.get_transform())
                 for patch in ax.patches if isinstance(patch, Rectangle))
    for group in ax.collections:
        if isinstance(group, PathCollection):
            occupied.extend(Bbox.from_bounds(x - 4, y - 4, 8, 8)
                            for x, y in ax.transData.transform(group.get_offsets()))
    bottom = (.06, .11, .18)
    top = (.94, .89, .82)
    options = (
        ("scale", [(x, y) for y in (*bottom, .72, .8) for x in (.07, .62, .37, .22)],
         lambda anchor: draw_scale(ax, frame, km, anchor)),
        ("north", [(x, y) for y in (*top, .26, .36) for x in (.09, .91, .78, .23, .5)],
         lambda anchor: draw_north(ax, anchor)),
    )
    boxes = {}
    for key, anchors, draw in options:
        for anchor in anchors:
            artists = draw(anchor)
            box = Bbox.union([artist.get_window_extent(renderer) for artist in artists]).padded(2)
            if (frame_box.contains(box.x0, box.y0) and frame_box.contains(box.x1, box.y1)
                    and not outline.intersects_bbox(box, filled=not detail)
                    and not any(box.overlaps(other) for other in occupied)
                    and not any(path.intersects_bbox(box, filled=False) for path in lines)):
                occupied.append(box)
                x, y, w, h = ax.transAxes.inverted().transform_bbox(box).bounds
                ax.add_patch(Rectangle((x, y), w, h, transform=ax.transAxes,
                                       facecolor="white", edgecolor="none", zorder=12))
                boxes[key] = list(ax.figure.transFigure.inverted().transform_bbox(box).bounds)
                break
            for artist in artists:
                artist.remove()
        else:
            raise ValueError(f"No clear in-frame position for {key}; increase map padding or enlarge the panel")
    boxes["frame"] = list(ax.get_position().bounds)
    return boxes


def validate_layout(fig, groups):
    """Reject publication groups that overlap or fall outside the page."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    page = fig.bbox
    boxes = {}
    def check_text(label, objects):
        occupied = []
        for obj in objects:
            if not obj.get_visible() or not obj.get_text():
                continue
            box = obj.get_window_extent(renderer)
            for other in occupied:
                hit = Bbox.intersection(box, other)
                if hit is not None and hit.width > .5 and hit.height > .5:
                    raise ValueError(f"Overlapping text in {label}; shorten labels or use fewer ticks")
            occupied.append(box)
    for label, objects in groups.items():
        check_text(label, [obj for obj in objects if isinstance(obj, Text)])
        for obj in objects:
            if not hasattr(obj, "get_xticks"):
                continue
            for axis in (obj.xaxis, obj.yaxis):
                a, b = sorted(axis.get_view_interval())
                ticks = axis.get_major_ticks()
                visible = [tick.label1 for tick in ticks if a <= tick.get_loc() <= b]
                check_text(label, visible)
        extents = [obj.get_tightbbox(renderer) if hasattr(obj, "get_tightbbox")
                   else obj.get_window_extent(renderer) for obj in objects]
        box = Bbox.union([extent for extent in extents if extent is not None])
        if not (page.x0 - .5 <= box.x0 < box.x1 <= page.x1 + .5
                and page.y0 - .5 <= box.y0 < box.y1 <= page.y1 + .5):
            raise ValueError(f"Map layout leaves the publication page: {label}")
        for other, occupied in boxes.items():
            intersection = Bbox.intersection(box, occupied)
            if intersection is not None and intersection.width > .5 and intersection.height > .5:
                raise ValueError(f"Map layout collision: {label} / {other}; adjust style or layout")
        boxes[label] = box
    return {key: list(map(float, fig.transFigure.inverted().transform_bbox(box).bounds))
            for key, box in boxes.items()}


def validate_site_labels(ax, labels):
    renderer = ax.figure.canvas.get_renderer()
    occupied = []
    for label in labels:
        bbox = label.get_window_extent(renderer)
        if not (ax.bbox.contains(bbox.x0, bbox.y0) and ax.bbox.contains(bbox.x1, bbox.y1)):
            raise ValueError(f"Site label outside its map: {label.get_text()}")
        if any(bbox.overlaps(other) for other in occupied):
            raise ValueError(f"Site label collision: {label.get_text()}; adjust label_offset")
        occupied.append(bbox)
