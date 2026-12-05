"""Check the selected Python and exercise the dependencies used by climate-paper."""
import argparse
import importlib
from io import BytesIO
import json
import platform
import sys


def check_netcdf():
    from netCDF4 import Dataset, num2date
    from numpy.lib.stride_tricks import sliding_window_view

    with Dataset("check-runtime.nc", mode="w", diskless=True) as dataset:
        dataset.createDimension("time", 5)
        values = dataset.createVariable("rain", "f4", ("time",))
        values[:] = [1, 2, 3, 4, 5]
        assert float(sliding_window_view(values[:], 5).sum()) == 15
        assert num2date(0, "days since 2020-01-01").year == 2020


def check_scipy():
    from scipy.stats import theilslopes

    assert theilslopes([1, 3, 5]).slope == 2


def check_gdal():
    from osgeo import gdal, ogr, osr

    gdal.UseExceptions()
    ogr.UseExceptions()
    source = osr.SpatialReference()
    target = osr.SpatialReference()
    source.ImportFromEPSG(4326)
    target.ImportFromEPSG(4527)
    for ref in (source, target):
        ref.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    x, y, _ = osr.CoordinateTransformation(source, target).TransformPoint(116, 40)
    if not (39000000 < x < 40000000 and 4000000 < y < 5000000):
        raise RuntimeError(f"Unexpected easting/northing after reprojection: {x}, {y}")
    ds = gdal.GetDriverByName("MEM").Create("", 2, 2)
    assert ds.ReadAsArray().shape == (2, 2)
    assert ogr.GetDriverByName("ESRI Shapefile") and ogr.GetDriverByName("GeoJSON")


def check_matplotlib(font, sample):
    from matplotlib import font_manager
    from matplotlib.figure import Figure
    from matplotlib.ft2font import FT2Font

    options = {}
    if font:
        selected = FT2Font(font)
        missing = sorted({char for char in sample if not char.isspace()
                          and not selected.get_char_index(ord(char))})
        if missing:
            raise ValueError(f"字体缺少字形 {''.join(missing)}")
        options["fontproperties"] = font_manager.FontProperties(fname=font)
    fig = Figure(figsize=(1.8, 1))
    fig.add_subplot().set_title(sample if font else "Rx5d", **options)
    for fmt in ("png", "pdf", "svg"):
        with BytesIO() as stream:
            fig.savefig(stream, format=fmt, dpi=72)
            assert stream.tell() > 100


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("compute", "render", "all"), default="all")
    parser.add_argument("--font", help="本次出图所用字体文件的路径")
    parser.add_argument("--sample", default="研究区边界 地形阴影 降水量")
    args = parser.parse_args()
    modules = ["numpy", "netCDF4", "cftime"]
    probes = {"netcdf_and_numpy": check_netcdf}
    if args.stage in ("compute", "all"):
        modules.append("scipy")
        probes["scipy_theilslopes"] = check_scipy
    if args.stage in ("render", "all"):
        modules.extend(("matplotlib", "osgeo.gdal"))
        probes["gdal_ogr_proj"] = check_gdal
        probes["matplotlib_export"] = lambda: check_matplotlib(args.font, args.sample)
    result = {
        "stage": args.stage, "python": platform.python_version(), "executable": sys.executable,
        "prefix": sys.prefix, "platform": platform.platform(), "font": args.font,
        "packages": {}, "probes": {}, "errors": {},
    }
    if sys.version_info < (3, 11):
        result["errors"]["python"] = "本项目的运行基线为 Python 3.11。请选择较新的环境。"
    for name in modules:
        try:
            mod = importlib.import_module(name)
            result["packages"][name] = mod.__version__
        except Exception as exc:
            result["errors"][name] = f"{type(exc).__name__}: {exc}"
    if not result["errors"]:
        for name, probe in probes.items():
            try:
                probe()
                result["probes"][name] = "pass"
            except Exception as exc:
                result["errors"][name] = f"{type(exc).__name__}: {exc}"
    result["ok"] = not result["errors"]
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
