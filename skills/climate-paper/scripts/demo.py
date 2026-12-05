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
            "properties": {"name": "Demo Basin", "id": "demo-01"},
            "geometry": {"type": "Polygon", "coordinates": [[
                [10.035, 45.075], [10.092, 45.036], [10.167, 45.058],
                [10.192, 45.126], [10.143, 45.185], [10.072, 45.162], [10.035, 45.075],
            ]]},
        }],
    })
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
        if mode == "both":
            assert (product / "figure.pdf").read_bytes().startswith(b"%PDF")
            assert "<svg" in (product / "figure.svg").read_text(encoding="utf-8")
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
        "--boundary", str(data / "region.geojson"), "--name", "Demo Basin", "--name-field", "name",
        "--code-field", "id", "--code", "demo-01", "--style", str(ASSETS / "rx1d.en.json"),
        "--style", str(ASSETS / "rx5d.en.json"), "--dem", str(data / "terrain.tif"),
        "--mode", args.mode, "--out", str(output),
    ], check=True)
    verify(output, args.mode)


if __name__ == "__main__":
    main()
