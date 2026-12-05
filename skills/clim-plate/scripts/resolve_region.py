"""Resolve an exact administrative name to a WGS84 study polygon."""
import argparse
import json
from pathlib import Path

import netCDF4
import numpy as np
from osgeo import ogr, osr


def spatial_ref(epsg):
    ref = osr.SpatialReference()
    ref.ImportFromEPSG(epsg)
    ref.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return ref


def resolve(path, field, name, code_field=None, code=None):
    ogr.UseExceptions()
    dataset = ogr.Open(str(path))
    if dataset is None:
        raise ValueError(f"无法打开边界图层 {path}")
    layer = dataset.GetLayer()
    names = {item.GetName() for item in layer.schema}
    if field not in names or (code_field and code_field not in names):
        raise ValueError(f"找不到指定属性字段。可用字段 {sorted(names)}")
    source = layer.GetSpatialRef()
    if source is None:
        raise ValueError("边界图层缺少已知坐标系")
    source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    matches = [feature for feature in layer if str(feature.GetField(field)).strip() == name
               and (code is None or str(feature.GetField(code_field)).strip() == code)]
    if len(matches) != 1:
        ids = [item.GetField(code_field) if code_field else item.GetFID() for item in matches]
        raise ValueError(f"{name} 匹配 {len(matches)} 条记录 {ids}。请核对图层或补充行政代码")
    feature = matches[0]
    source_geometry = feature.GetGeometryRef()
    if source_geometry is None:
        raise ValueError("匹配的行政区记录没有几何")
    geometry = ogr.ForceToMultiPolygon(source_geometry.Clone())
    if geometry.GetGeometryName() != "MULTIPOLYGON" or geometry.IsEmpty() or not geometry.IsValid():
        raise ValueError("研究区必须是有效面几何")
    geometry.Transform(osr.CoordinateTransformation(source, spatial_ref(4326)))
    west, east, south, north = geometry.GetEnvelope()
    return {
        "type": "Feature",
        "geometry": json.loads(geometry.ExportToJson()),
        "bbox": [west, south, east, north],
        "properties": {
            "name": name, "source": str(path.resolve()), "source_layer": layer.GetName(),
            "source_epsg": source.GetAuthorityCode(None), "name_field": field,
            "code_field": code_field, "code": str(feature.GetField(code_field)) if code_field else None,
            "feature_id": feature.GetFID(),
        },
    }


def regional_task(path, region):
    task = json.loads(path.read_text(encoding="utf-8-sig"))
    for spec in task["inputs"].values():
        spec["files"] = [str((path.parent / file).resolve()) for file in spec["files"]]
    source = next(iter(task["inputs"].values()))
    with netCDF4.Dataset(source["files"][0]) as dataset:
        _, lat, lon = dataset[source["variable"]].dimensions
        x, y = (np.asarray(dataset[key][:], dtype=float) for key in (lon, lat))
    west, south, east, north = region["bbox"]
    bounds = []
    for values, lo, hi in ((x, west, east), (y, south, north)):
        spacing = np.abs(np.diff(values))
        if not spacing.size or not (spacing[0] > 0 and np.allclose(spacing, spacing[0])):
            raise ValueError("行政区裁剪需要规则经纬度格网")
        step = spacing[0]
        if lo < values.min() - step / 2 or hi > values.max() + step / 2:
            raise ValueError("源格网未覆盖完整研究区，请核查范围与经度约定")
        pad = step / 2
        if np.count_nonzero((values >= lo - pad) & (values <= hi + pad)) < 2:
            pad = step * 1.5
        bounds.append((lo - pad, hi + pad))
    (west, east), (south, north) = bounds
    task["bbox_wgs84"] = [max(-180, west), max(-90, south), min(360, east), min(90, north)]
    return task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boundary", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--field", required=True)
    parser.add_argument("--code-field")
    parser.add_argument("--code")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--task", type=Path, help="已填写数据和指标的原始任务")
    parser.add_argument("--regional-task", type=Path, help="写出带计算窗口的新任务")
    args = parser.parse_args()
    if args.code and not args.code_field:
        parser.error("--code 需要同时指定 --code-field")
    if bool(args.task) != bool(args.regional_task):
        parser.error("--task 与 --regional-task 必须同时指定")
    region = resolve(args.boundary, args.field, args.name, args.code_field, args.code)
    if args.task:
        task = regional_task(args.task, region)
        with args.regional_task.open("x", encoding="utf-8") as file:
            json.dump(task, file, ensure_ascii=False, indent=2)
            file.write("\n")
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(region, file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
