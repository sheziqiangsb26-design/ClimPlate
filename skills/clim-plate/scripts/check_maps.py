"""Regression checks for map classifications and print layout."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.path import Path as MapPath
import numpy as np

from classification import apply_classification
from map_elements import place_map_keys, validate_layout
from render_region import validate_boxes


def expect_error(message, action, *args):
    try:
        action(*args)
    except ValueError as error:
        if message in str(error):
            return
        raise
    raise AssertionError(f"Expected an error containing: {message}")


def main():
    legend = {"labels": ["Lower", "Upper"], "colors": ["#dbe9dd", "#20526b"]}
    breaks = {**legend, "mode": "breaks", "breaks": [0, 10, 20]}
    codes = {**legend, "mode": "codes", "codes": [5, 2]}
    data = np.array([0, 9.9, 10, 20, np.nan])
    classes, _ = apply_classification(data, breaks, Path.cwd())
    np.testing.assert_equal(classes, [0, 0, 1, 1, np.nan])
    np.testing.assert_equal(data, [0, 9.9, 10, 20, np.nan])
    classes, _ = apply_classification(np.array([5, 2, np.nan]), codes, Path.cwd())
    np.testing.assert_equal(classes, [0, 1, np.nan])
    expect_error("do not cover", apply_classification, np.array([21]), breaks, Path.cwd())
    expect_error("omit observed codes", apply_classification, np.array([3]), codes, Path.cwd())

    fig = plt.figure()
    first = fig.text(.25, .5, "Scale")
    second = fig.text(.25, .5, "North")
    groups = {"scale": [first], "north": [second]}
    expect_error("Map layout collision", validate_layout, fig, groups)
    second.set_position((1, .5))
    expect_error("leaves the publication page", validate_layout, fig, groups)
    second.set_position((.75, .5))
    assert set(validate_layout(fig, groups)) == {"scale", "north"}
    plt.close(fig)

    fig, ax = plt.subplots()
    ax.set(xlim=(0, 1), ylim=(0, 1))
    region = MapPath([(.2, .25), (.8, .25), (.8, .75), (.2, .75), (.2, .25)])
    keys = place_map_keys(ax, (0, 1, 0, 1), 10, region)
    x, y, width, height = keys["frame"]
    for key in ("scale", "north"):
        left, bottom, dx, dy = keys[key]
        assert x < left < left + dx < x + width
        assert y < bottom < bottom + dy < y + height
    plt.close(fig)

    style = {"layout": "focus", "locator": {"bbox": [0, 1, 2, 3]}}
    validate_boxes(style, (.5, 1.5, 1.5, 2.5))
    expect_error("broader area", validate_boxes, style, (0, 2, 1, 3))
    expect_error("containing the primary map", validate_boxes, style, (0, 4, 1, 3))
    print("Verified classifications, overlap, overflow, in-frame map keys and locator extent.")


if __name__ == "__main__":
    main()
