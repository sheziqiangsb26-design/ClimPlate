"""Read verified, already-computed annual GeoTIFFs on a shared native WGS84 grid."""
import hashlib
import json
import math

import numpy as np
from osgeo import gdal, osr

from resolve_region import spatial_ref


def read_prepared(file, bbox, method):
    gdal.UseExceptions()
    request = json.loads(file.read_text(encoding="utf-8-sig"))
    if request["method"] != method:
        raise ValueError("The prepared-grid method must match the style")
    expected = None
    records = []
    sources = []
    values = []
    w, s, e, n = bbox
    for item in request["rasters"]:
        path = (file.parent / item["path"]).resolve()
        ds = gdal.Open(str(path))
        crs = ds.GetSpatialRef()
        if crs is not None:
            crs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        if crs is None or not (crs.IsGeographic() and crs.IsSameGeogCS(spatial_ref(4326))):
            raise ValueError("Prepared rasters must be on a regular WGS84 grid (EPSG:4326)")
        ox, dx, rx, oy, ry, dy = ds.GetGeoTransform()
        if rx or ry or dx <= 0 or dy >= 0 or ds.RasterCount != 1:
            raise ValueError("Prepared input needs one north-up, unrotated GeoTIFF band")
        grid = (ds.RasterXSize, ds.RasterYSize, ox, dx, oy, dy)
        if expected is not None and grid != expected:
            raise ValueError("All prepared years must have the same shape and geotransform")
        expected = grid
        x0 = max(0, math.floor((w - ox) / dx))
        x1 = min(ds.RasterXSize, math.ceil((e - ox) / dx))
        y0 = max(0, math.floor((n - oy) / dy))
        y1 = min(ds.RasterYSize, math.ceil((s - oy) / dy))
        if x1 - x0 < 2 or y1 - y0 < 2:
            raise ValueError("The prepared grid must cover at least two rows and columns of the study area")
        band = ds.GetRasterBand(1)
        window = (x0, y0, x1 - x0, y1 - y0)
        z = band.ReadAsArray(*window).astype(float)
        valid = band.GetMaskBand().ReadAsArray(*window) != 0
        z = z * (band.GetScale() if band.GetScale() is not None else 1) + (band.GetOffset() or 0)
        values.append(np.where(valid, z, np.nan))
        with path.open("rb") as stream:
            sources.append({"year": item["year"], "path": str(path),
                            "sha256": hashlib.file_digest(stream, "sha256").hexdigest()})
        records.append(int(item["year"]))
    if not records or records != sorted(set(records)):
        raise ValueError("Prepared raster years must be unique and in ascending order")
    longitude = ox + (np.arange(x0, x1) + .5) * dx
    latitude = oy + (np.arange(y0, y1) + .5) * dy
    return longitude, latitude, np.asarray(records), np.stack(values), request.get("unit", ""), sources
