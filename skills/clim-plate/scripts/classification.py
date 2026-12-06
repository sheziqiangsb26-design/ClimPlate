"""Validate and apply a saved map classification without changing the input grid."""
import csv
import json
from pathlib import Path

import numpy as np
from matplotlib.colors import is_color_like


def apply_classification(values, specification, relative_to):
    if isinstance(specification, str):
        specification = json.loads((relative_to / specification).read_text(encoding="utf-8-sig"))
    mode = specification["mode"]
    labels = specification["labels"]
    colors = specification["colors"]
    if not labels or len(labels) != len(colors) or len(set(labels)) != len(labels):
        raise ValueError("Classification needs one unique label and one color per class")
    if any(not isinstance(label, str) or not label.strip() for label in labels):
        raise ValueError("Class labels must be nonempty strings")
    if not all(is_color_like(color) for color in colors):
        raise ValueError("Invalid classification color")
    source = values[np.isfinite(values)]
    mapped = np.full(values.shape, np.nan)
    valid = np.isfinite(values)
    if mode == "breaks":
        raw = np.asarray(specification["breaks"], dtype=float)
        if raw.size != len(labels) + 1 or not np.isfinite(raw).all() or np.any(np.diff(raw) <= 0):
            raise ValueError("Supply an increasing boundary list, one more than the number of classes")
        if np.any(source < raw[0]) or np.any(source > raw[-1]):
            raise ValueError("Classification boundaries do not cover the complete mapped data range")
        mapped[valid] = np.searchsorted(raw[1:-1], source, side="right")
    elif mode == "codes":
        codes = np.asarray(specification["codes"], dtype=float)
        if codes.size != len(labels) or not np.isfinite(codes).all() or len(set(codes)) != len(labels):
            raise ValueError("Each class needs one distinct numerical code")
        unknown = np.setdiff1d(source, codes)
        if unknown.size:
            raise ValueError(f"Class definitions omit observed codes: {unknown[:10].tolist()}")
        for index, code in enumerate(codes):
            mapped[values == code] = index
    else:
        raise ValueError("Classification mode must be breaks or codes")
    return mapped, specification


def write_class_summary(path, years, classes, areas, specification):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        table = csv.writer(file)
        table.writerow(("year", "class", "label", "cells", "area_km2"))
        for year, layer in zip(years, classes):
            for i, label in enumerate(specification["labels"]):
                members = layer == i
                table.writerow((int(year), i + 1, label, int(members.sum()), float(areas[members].sum() / 1e6)))
