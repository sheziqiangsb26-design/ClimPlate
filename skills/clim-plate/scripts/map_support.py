"""Rendering helpers for verified annual grids."""
import hashlib
import json

from matplotlib.colors import LightSource
import numpy as np
from osgeo import gdal


def load_panel(base, panel):
    path = base / panel["manifest"]
    manifest = json.loads(path.read_text(encoding="utf-8"))
    record = manifest["outputs"][panel["method"]]
    file = path.parent / record["file"]
    actual = hashlib.sha256(file.read_bytes()).hexdigest()
    if record["status"] != "done" or actual != record["sha256"]:
        raise ValueError(f"Invalid result or hash: {file}")
    with np.load(file,allow_pickle=False) as z:
        y, x, years, values = (z[k] for k in ("lat","lon","year","value"))
        unit=z["unit"].item()
    definition=record["definition"]
    return x,y,years,values,unit,actual,tuple(definition[k] for k in ("version","window","rule"))


def degrees(value, longitude):
    total=int(round(abs(value)*60))
    d,m=divmod(total,60)
    suffix=("E" if value>=0 else "W") if longitude else ("N" if value>=0 else "S")
    return f"{d}°{m:02d}′{suffix}" if m else f"{d}°{suffix}"


def hillshade(path, extent):
    gdal.UseExceptions()
    west, east, south, north = extent
    d = gdal.Warp("", str(path), format="MEM", dstSRS="EPSG:4326",
                  outputBounds=(west, south, east, north), width=400, height=370,
                  resampleAlg="bilinear", dstNodata=-9999)
    z = d.ReadAsArray().astype(float)
    z[z == -9999] = np.nan
    if not np.any(np.isfinite(z)):
        raise ValueError("DEM 没有覆盖试验窗口")
    dx = (east - west) / z.shape[1] * 111320 * np.cos(np.deg2rad((south + north) / 2))
    dy = (north - south) / z.shape[0] * 110900
    return LightSource(azdeg=315, altdeg=40).hillshade(z, dx=dx, dy=dy)


def read_hillshade(path, extent):
    """Read a precomputed 0–1 hillshade, preserving its NoData mask."""
    gdal.UseExceptions()
    west, east, south, north = extent
    result = gdal.Warp("", str(path), format="MEM", dstSRS="EPSG:4326",
                       outputBounds=(west, south, east, north), width=800, height=600,
                       outputType=gdal.GDT_Float32, resampleAlg="bilinear", dstNodata=-9999)
    z = result.ReadAsArray().astype(float)
    z[z == -9999] = np.nan
    valid = z[np.isfinite(z)]
    if not valid.size or valid.min() < 0 or valid.max() > 1:
        raise ValueError("A reusable hillshade needs values in 0–1 and coverage of the map")
    return z
