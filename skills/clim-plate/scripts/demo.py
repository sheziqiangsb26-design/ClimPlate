"""Generate synthetic inputs and verify the complete two-index map workflow."""
import argparse
from datetime import date
import json
from pathlib import Path
import subprocess
import sys

from netCDF4 import Dataset
import numpy as np
from osgeo import gdal, osr


SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
YEARS = (2020, 2021)
TERRITORY = [
    [10.002, 45.012], [10.203, 45.004], [10.224, 45.164],
    [10.179, 45.214], [10.026, 45.198], [10.002, 45.012],
]


def json_file(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_inputs(folder):
    folder.mkdir(parents=True, exist_ok=False)
    x = 10 + np.arange(24) / 100
    y = 45 + np.arange(24) / 100
    for i, year in enumerate(YEARS):
        days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
        with Dataset(folder / f"daily-{year}.nc", "w") as ds:
            ds.title = "Synthetic precipitation for software verification"
            ds.createDimension("time", days)
            ds.createDimension("lat", len(y))
            ds.createDimension("lon", len(x))
            t = ds.createVariable("time", "i4", ("time",))
            t.units = f"days since {year}-01-01"
            t.calendar = "gregorian"
            t[:] = np.arange(days)
            ds.createVariable("lat", "f8", ("lat",))[:] = y
            ds.createVariable("lon", "f8", ("lon",))[:] = x
            ds["lat"].units = "degrees_north"
            ds["lon"].units = "degrees_east"
            pr = ds.createVariable("prec", "f4", ("time", "lat", "lon"))
            pr.units = "mm/day"
            pr.cell_methods = "time: sum"
            pr[:] = 0.25
            level = 8 + 4 * i + np.arange(len(x))[None, :] + np.arange(len(y))[:, None]
            for day, increment in enumerate((0, 1, 2, 1, 0), start=35):
                pr[day] = level + increment
    json_file(folder / "region.geojson", {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"name": "Synthetic Basin", "id": "demo-01"},
            "geometry": {"type": "Polygon", "coordinates": [[
                [10.035, 45.075], [10.092, 45.036], [10.167, 45.058],
                [10.192, 45.126], [10.143, 45.185], [10.072, 45.162], [10.035, 45.075],
            ]]},
        }],
    })
    json_file(folder / "context.geojson", {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature", "properties": {"kind": "district"},
            "geometry": {"type": "LineString", "coordinates": TERRITORY},
        }],
    })
    json_file(folder / "terrain-boundary.geojson", {"type": "Polygon", "coordinates": [TERRITORY]})
    style = json.loads((ASSETS / "rx5d.en.json").read_text(encoding="utf-8"))
    style["locator"] = {"bbox": [9.99, 44.99, 10.24, 45.23],
                        "label": "Study location"}
    style["scale_km"] = 2
    style["zoom"] = {"bbox": [10.065, 45.073, 10.16, 45.123],
                     "label": "Central basin detail", "scale_km": 1}
    json_file(folder / "rx5d.json", style)
    gdal.UseExceptions()
    terrain = gdal.GetDriverByName("GTiff").Create(str(folder / "terrain.tif"), 200, 200, 1, gdal.GDT_Float32)
    terrain.SetGeoTransform((9.9, .002, 0, 45.3, 0, -.002))
    ref = osr.SpatialReference()
    ref.ImportFromEPSG(4326)
    terrain.SetProjection(ref.ExportToWkt())
    row, col = np.indices((200, 200))
    terrain.GetRasterBand(1).WriteArray(600 + 90 * np.sin(col / 11 + row / 24)
                                       + 140 * np.cos(row / 13 - col / 8))
    terrain = None
    json_file(folder / "task.json", {
        "frequency": "daily", "years": list(YEARS), "methods": ["Rx1d", "Rx5d"],
        "inputs": {"pr": {"files": [f"daily-{year}.nc" for year in YEARS],
                          "variable": "prec", "statistic": "daily_total",
                          "evidence": "Synthetic daily precipitation totals written by demo.py."}},
    })


def verify(output, mode):
    manifest = json.loads((output / "calculation/manifest.json").read_text(encoding="utf-8"))
    assert manifest["preflight"]["input_checks"]["pr"]["observed_labels"] == 731
    checked = 0
    for method in ("Rx1d", "Rx5d"):
        product = output / method
        details = json.loads((product / "figure_evidence.json").read_text(encoding="utf-8"))
        assert Path(details["terrain_boundary"]).name == "terrain-boundary.geojson"
        with np.load(product / "region_grid.npz") as grid:
            mask = grid["overlap_m2"] > 0
            ix = np.rint((grid["lon"] - 10) * 100).astype(int)
            iy = np.rint((grid["lat"] - 45) * 100).astype(int)
            assert mask.any() and (~mask).any()
            for i, year in enumerate(YEARS):
                assert grid["year"][i] == year
                level = 8 + 4 * i + ix[None, :] + iy[:, None]
                expected = level + 2 if method == "Rx1d" else 5 * level + 4
                np.testing.assert_array_equal(grid["value"][i][mask], expected[mask])
                assert np.isnan(grid["value"][i][~mask]).all()
                checked += int(mask.sum())
        chart = "preview.png" if mode == "preview" else "figure.png"
        assert (product / chart).stat().st_size > 1000
        if method == "Rx5d":
            assert "Dashed boxes" in (product / "caption.md").read_text(encoding="utf-8")
        if mode == "both":
            assert (product / "figure.pdf").read_bytes().startswith(b"%PDF")
            svg = (product / "figure.svg").read_text(encoding="utf-8")
            assert "<svg" in svg
            if method == "Rx5d":
                assert "Central basin detail" in svg and "Study location" in svg
            assert len(list((product / "annual_maps").glob("*.png"))) == len(YEARS)
    print(f"Verified {checked} grid/year/index values and {mode} exports from synthetic inputs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("both", "preview"), default="both")
    args = parser.parse_args()
    write_inputs(args.out / "data")
    data = args.out / "data"
    output = args.out / "results"
    subprocess.run([
        sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "run_region_job.py"), str(data / "task.json"),
        "--boundary", str(data / "region.geojson"), "--name", "Synthetic Basin", "--name-field", "name",
        "--code-field", "id", "--code", "demo-01", "--style", str(ASSETS / "rx1d.en.json"),
        "--style", str(data / "rx5d.json"), "--dem", str(data / "terrain.tif"),
        "--context", str(data / "context.geojson"),
        "--terrain-boundary", str(data / "terrain-boundary.geojson"),
        "--mode", args.mode, "--out", str(output),
        "--unattended", "User-requested synthetic installation demo",
    ], check=True)
    verify(output, args.mode)


if __name__ == "__main__":
    main()
