"""Run preflight-approved annual gridded NetCDF calculations."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

import cftime
import netCDF4
import numpy as np

from inspect_inputs import REGISTRY, inspect, key
from indices import METHODS as DAILY_KERNELS, calculate
from monthly import RULES as MONTHLY_KERNELS, summarize


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def calendar_year(year, calendar, frequency):
    if frequency == "monthly":
        return [cftime.datetime(year, m, 1, calendar=calendar) for m in range(1, 13)]
    start = cftime.datetime(year, 1, 1, calendar=calendar)
    end = cftime.datetime(year + 1, 1, 1, calendar=calendar)
    return netCDF4.num2date(np.arange((end-start).days), f"days since {year:04}-01-01", calendar)


def source_layout(spec, directory, bbox):
    files = [directory / name for name in spec["files"]]
    with netCDF4.Dataset(files[0], mode="r") as ds:
        _, sy, sx = ds[spec["variable"]].dimensions
        lat, lon = (np.asarray(ds[k][:], dtype=float) for k in (sy, sx))
        calendar = getattr(ds["time"],"calendar","standard")
        unit = ds[spec["variable"]].units
    if bbox is None:
        iy, ix = np.arange(lat.size), np.arange(lon.size)
    else:
        w,s,e,n = bbox
        iy, ix = np.flatnonzero((lat>=s)&(lat<=n)), np.flatnonzero((lon>=w)&(lon<=e))
    if not iy.size or not ix.size:
        raise ValueError("研究范围内没有格点中心")
    return files, iy, ix, lat[iy], lon[ix], calendar, unit


def time_rows(files, positions, frequency):
    rows = []
    for path in files:
        with netCDF4.Dataset(path,mode="r") as ds:
            t=ds["time"]
            dates=netCDF4.num2date(t[:],t.units,getattr(t,"calendar","standard"))
        keep=[(i, positions[k]) for i,d in enumerate(dates)
              if (k:=key(d,frequency)) in positions]
        if keep:
            rows.append((path, *map(list,zip(*keep))))
    return rows


def read_block(rows, spec, unit, role, periods, y, x):
    data=np.full((periods,len(y),len(x)),np.nan)
    for path, source, target in rows:
        with netCDF4.Dataset(path,mode="r") as ds:
            raw=ds[spec["variable"]][source,y,x]
            if not np.issubdtype(raw.dtype,np.floating):
                raw=raw.astype(float)
            if role in ("tx","tn") and unit=="K":
                raw=raw - np.asarray(273.15, dtype=raw.dtype)
            data[target]=raw.filled(np.nan)
    return data


def compute(task, directory, methods, group):
    daily=task["frequency"]=="daily"
    first=group[0]
    specs={k:task["inputs"][k] for k in group}
    layouts={k:source_layout(v,directory,task.get("bbox_wgs84")) for k,v in specs.items()}
    _, iy, ix, lat, lon, calendar, input_unit=layouts[first]
    grids={m:[] for m in methods}
    coverages={m:[] for m in methods}
    expected=[]
    for year in range(task["years"][0],task["years"][1]+1):
        stamps=calendar_year(year,calendar,task["frequency"])
        periods=len(stamps)
        expected.append(periods)
        positions={key(d,task["frequency"]):i for i,d in enumerate(stamps)}
        rows={k:time_rows(layouts[k][0],positions,task["frequency"]) for k in group}
        for m in methods:
            grids[m].append(np.full((lat.size,lon.size),np.nan))
            coverages[m].append(np.zeros((lat.size,lon.size),dtype=np.uint16))
        for offset in range(0,lat.size,16):
            tile=slice(offset,offset+16)
            block={k:read_block(rows[k],specs[k],layouts[k][-1],k,periods,iy[tile],ix) for k in group}
            if daily:
                empty=np.broadcast_to(np.nan,(periods,len(iy[tile]),len(ix)))
                values, counts=calculate(*(block.get(k,empty) for k in ("pr","tx","tn")))
            else:
                values={m:summarize(block[first],stamps,year,m)[0] for m in methods}
                counts={first:np.isfinite(block[first]).sum(axis=0)}
            for m in methods:
                grid=values[m]
                current=counts["+".join(group)]
                if methods[m]["missing_policy"]=="complete":
                    grid=np.where(current==periods,grid,np.nan)
                grids[m][-1][tile]=grid
                coverages[m][-1][tile]=current
    return lat,lon,calendar,input_unit,grids,coverages,expected


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task",type=Path)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    task=json.loads(args.task.read_text(encoding="utf-8-sig"))
    directory=args.task.resolve().parent
    bbox=task.get("bbox_wgs84")
    if bbox is not None and not (len(bbox)==4 and all(np.isfinite(bbox)) and -180<=bbox[0]<bbox[2]<=360
                                 and -90<=bbox[1]<bbox[3]<=90):
        cli.error("bbox_wgs84 需要有效的西、南、东、北边界")
    preflight=inspect(task,directory)
    kernels=DAILY_KERNELS if task["frequency"]=="daily" else MONTHLY_KERNELS
    methods={m["method"]:m for m in preflight["methods"]
             if m["status"]=="ready_for_02" and m["method"] in kernels}
    groups={}
    for m in methods:
        groups.setdefault(tuple(REGISTRY[m]["roles"]),[]).append(m)
    args.out.mkdir(parents=True,exist_ok=False)
    sources={f["file"]:digest(Path(f["file"])) for v in preflight["input_checks"].values() for f in v["files"]}
    manifest={"schema":"climate-paper-annual-v1","task":task,"preflight":preflight,
              "sources_sha256":sources,"runtime":{"python":platform.python_version(),
              "numpy":np.__version__,"netCDF4":netCDF4.__version__,"cftime":cftime.__version__},"outputs":{}}
    for item in preflight["methods"]:
        if item["status"]=="ready_for_02" and item["method"] not in kernels:
            manifest["outputs"][item["method"]]={"status":"no_registered_kernel"}
    for group, requested in groups.items():
        try:
            lat,lon,calendar,input_unit,grids,counts,expected=compute(task,directory,{m:methods[m] for m in requested},group)
        except (ValueError,OSError,IndexError) as exc:
            for m in requested:
                manifest["outputs"][m]={"status":"failed","detail":str(exc)}
            continue
        for m in requested:
            path=args.out/f"{m}.npz"
            values=np.stack(grids[m])
            unit=input_unit if methods[m]["unit"]=="same_as_input" else methods[m]["unit"]
            np.savez_compressed(path,year=np.arange(task["years"][0],task["years"][1]+1),
                                lat=lat,lon=lon,value=values,valid_periods=np.stack(counts[m]),
                                expected_periods=expected,unit=unit,calendar=calendar)
            valid=np.isfinite(values).sum(axis=(1,2)).tolist()
            manifest["outputs"][m]={"status":"done" if any(valid) else "no_valid_cells","file":path.name,
                                    "unit":unit,"valid_cells_per_year":valid,"definition":REGISTRY[m],
                                    "sha256":digest(path)}
    (args.out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"manifest":str(args.out/"manifest.json"),"ready":len(methods),
                      "output_statuses":{m:v["status"] for m,v in manifest["outputs"].items()}},ensure_ascii=False))
    return 0 if len(methods)==len(preflight["methods"]) and all(
        v["status"]=="done" for v in manifest["outputs"].values()) else 2


if __name__=="__main__":
    raise SystemExit(main())

