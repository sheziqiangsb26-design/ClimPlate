"""Read-only preflight for annual tasks on gridded NetCDF."""
import argparse
from datetime import timedelta
import json
from pathlib import Path

from cftime import datetime
from netCDF4 import Dataset, num2date
import numpy as np

REGISTRY = json.loads((Path(__file__).resolve().parents[1] / "assets" / "registry.json").read_text(encoding="utf-8"))
ROLES = {
    "pr": ("daily_total", {"mm", "mm/day", "mm d-1"}),
    "tx": ("daily_max", {"degC", "degree_Celsius", "K"}),
    "tn": ("daily_min", {"degC", "degree_Celsius", "K"}),
    "monthly_total": ("monthly_total", {"mm", "mm/month"}),
    "monthly_mean": ("monthly_mean", None),
}


def key(stamp, frequency):
    return stamp.year, stamp.month, stamp.day if frequency == "daily" else 1


def scan(spec, directory, frequency, years, role):
    statistic, allowed_units = ROLES[role]
    if spec["statistic"] != statistic or not spec["evidence"].strip():
        raise ValueError(f"{role}: 需提供 {statistic} 及产品依据")
    keys, axis, grid, records = set(), None, None, []
    for name in spec["files"]:
        path = directory / name
        with Dataset(path, mode="r") as ds:
            var, time = ds[spec["variable"]], ds["time"]
            unit = getattr(var, "units", "")
            if not unit or (allowed_units and unit not in allowed_units):
                raise ValueError(f"{path.name}: 单位缺失或未登记 {unit!r}")
            spatial = var.dimensions[1:]
            if var.dimensions[:1] != ("time",) or spatial not in (("lat","lon"), ("latitude","longitude")):
                raise ValueError(f"{path.name}: 需要 time × lat × lon")
            coords = tuple(np.ma.asarray(ds[d][:],dtype=float).filled(np.nan) for d in spatial)
            if any(c.ndim != 1 or c.size < 2 or not np.isfinite(c).all()
                   or not (np.all(np.diff(c)>0) or np.all(np.diff(c)<0)) for c in coords):
                raise ValueError(f"{path.name}: 经纬轴需为有限、严格单调的一维坐标")
            cal = getattr(time, "calendar", "standard")
            dates = list(num2date(time[:], time.units, cal))
            if not dates:
                raise ValueError(f"{path.name}: 时间轴为空")
            clock = {(d.hour,d.minute,d.second,d.microsecond) for d in dates}
            signature = (cal, unit, clock)
            if len(clock) != 1 and frequency == "daily":
                raise ValueError(f"{path.name}: 日标签时刻不一")
            if axis is not None and (signature != axis or any(
                not np.array_equal(a,b) for a,b in zip(grid,coords)
            )):
                raise ValueError(f"{path.name}: 文件间日历、标签、单位或格网不同")
            axis, grid = signature, coords
            stamps = [key(d,frequency) for d in dates]
            if stamps != sorted(set(stamps)) or keys.intersection(stamps):
                raise ValueError(f"{path.name}: 日期或月份重复、重叠或倒序")
            keys.update(stamps)
            records.append({"file": str(path), "count": len(stamps), "unit": unit,
                            "cell_methods": getattr(var,"cell_methods",None),
                            "time_bounds": getattr(time,"bounds",None)})
    if not records:
        raise ValueError(f"{role}: 无输入文件")
    first,last = years
    expected = []
    if frequency == "monthly":
        expected = [(y,m,1) for y in range(first,last+1) for m in range(1,13)]
    else:
        current = datetime(first,1,1,calendar=axis[0])
        stop = datetime(last+1,1,1,calendar=axis[0])
        while current < stop:
            expected.append(key(current,frequency))
            current += timedelta(days=1)
    target = keys.intersection(expected)
    missing = [f"{y:04}-{m:02}" + (f"-{d:02}" if frequency == "daily" else "")
               for y,m,d in expected if (y,m,d) not in keys]
    report = {"files":records, "calendar":axis[0], "grid_shape":[len(c) for c in grid],
              "expected_labels":len(expected),"observed_labels":len(target),"missing_count":len(missing),
              "missing_preview":missing[:12], "statistic_evidence":spec["evidence"]}
    return report, missing, grid, target, axis


def inspect(task, directory):
    frequency = task["frequency"]
    years = task["years"]
    if frequency not in ("daily","monthly") or len(years)!=2 or years[0] > years[1]:
        raise ValueError("入口支持逐日或逐月来源与明确的年度范围")
    if not task["methods"]:
        raise ValueError("至少选择一项指标")
    checks, scans = [], {}
    for name in task["methods"]:
        method = REGISTRY.get(name)
        item = {"method":name}
        try:
            if method is None:
                item.update(status="new_method", detail="转 02 建立带出处的方法卡")
            elif frequency != method["frequency"]:
                item.update(status="incompatible_frequency", detail=f"需要 {method['frequency']} 输入")
            else:
                selected = []
                for role in method["roles"]:
                    if role not in task["inputs"]:
                        raise ValueError(f"缺少变量角色 {role}")
                    if role not in scans:
                        scans[role] = scan(task["inputs"][role],directory,frequency,years,role)
                    selected.append(scans[role])
                if len(selected) == 2:
                    a,b = selected
                    if a[3] != b[3] or a[4][::2] != b[4][::2] or any(
                        not np.array_equal(x,y) for x,y in zip(a[2],b[2])
                    ):
                        raise ValueError("最高温与最低温的时间标签或格网不一致")
                gaps = sorted(set(d for s in selected for d in s[1]))
                if gaps:
                    raise ValueError(f"Missing {len(gaps)} dates or months, e.g. {gaps[:6]}")
                item.update(status="ready_for_02", version=method["version"],
                            unit=method["unit"], missing_policy="complete")
        except (ValueError, KeyError, OSError) as exc:
            item.update(status="blocked_input",detail=str(exc))
        checks.append(item)
    return {"frequency":frequency,"years":years,"methods":checks,
            "input_checks":{k:v[0] for k,v in scans.items()},
            "scope":"metadata only; pixel coverage and conversions are verified in 02"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task",type=Path)
    cli.add_argument("--out",type=Path)
    args = cli.parse_args()
    result = inspect(json.loads(args.task.read_text(encoding="utf-8-sig")),args.task.resolve().parent)
    payload = json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        with args.out.open("x",encoding="utf-8") as report:
            report.write(payload+"\n")
    else:
        print(payload)
    return 0 if all(x["status"] == "ready_for_02" for x in result["methods"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())

