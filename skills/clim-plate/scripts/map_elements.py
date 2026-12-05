"""Vector map furniture for the regular, north-up WGS84 layout."""
import math

from matplotlib.patches import Polygon, Rectangle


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
    for i in range(4):
        ax.add_patch(Rectangle((x + i * width / 4, y), width / 4, bar_height,
                               transform=ax.transAxes, facecolor=ink if i % 2 == 0 else "white",
                               edgecolor=ink, linewidth=.45, zorder=13))
    label_y = y + bar_height + .8 / height_mm
    for i, value in enumerate((0, km / 2, km)):
        ax.text(x + i * width / 2, label_y, f"{value:g}", transform=ax.transAxes,
                fontsize=5.8, ha="center", va="bottom", zorder=14)
    ax.text(x + width + .024, label_y, "km", transform=ax.transAxes,
            fontsize=5.8, ha="left", va="bottom", zorder=14)


def draw_north(ax, anchor=(.085, .94)):
    x, top = anchor
    rect = ax.get_position()
    width_mm = rect.width * ax.figure.get_figwidth() * 25.4
    height_mm = rect.height * ax.figure.get_figheight() * 25.4
    dy, dx = 5.4 / height_mm, 1.7 / width_mm
    tip = (x, top - 2.8 / height_mm)
    center = (x, tip[1] - .63 * dy)
    ink = "#25323a"
    for side, fill in ((-1, ink), (1, "white")):
        outside = (x + side * dx, tip[1] - dy)
        ax.add_patch(Polygon([tip, center, outside], transform=ax.transAxes, facecolor=fill,
                             edgecolor=ink, linewidth=.5, zorder=13))
    ax.text(x, top, "N", transform=ax.transAxes, fontsize=6.1, weight="medium",
            ha="center", va="top", zorder=14)
