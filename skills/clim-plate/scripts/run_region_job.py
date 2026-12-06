"""Run the established annual calculation and map scripts for a named region."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def run(script, *args):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / script),
                           *map(str, args)]).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path, help="01 任务 JSON，填写指标、年份和原始数据")
    parser.add_argument("--boundary", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--name-field", required=True)
    parser.add_argument("--code-field")
    parser.add_argument("--code")
    parser.add_argument("--style", type=Path, action="append", required=True)
    parser.add_argument("--mode", choices=("preview", "panel", "single", "both"), default="preview")
    parser.add_argument("--font", type=Path)
    parser.add_argument("--unattended", help="Explicit user instruction or synthetic test reason")
    terrain = parser.add_mutually_exclusive_group()
    terrain.add_argument("--dem", type=Path)
    terrain.add_argument("--hillshade", type=Path)
    parser.add_argument("--terrain-boundary", type=Path)
    parser.add_argument("--context", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.unattended or not args.unattended.strip():
        parser.error("新任务请通过当前对话的 plot_wizard.py 完成选择；批处理需要 --unattended 记录明确授权")

    requested = json.loads(args.task.read_text(encoding="utf-8-sig"))["methods"]
    styles = {json.loads(path.read_text(encoding="utf-8-sig"))["method"]: path for path in args.style}
    if (set(requested) != set(styles) or len(styles) != len(args.style)
            or len(requested) != len(styles)):
        parser.error("任务的每个指标需要一份对应的样式，每项只填写一次")
    if args.code and not args.code_field:
        parser.error("--code 需要同时指定 --code-field")
    settings = [json.loads(path.read_text(encoding="utf-8-sig")) for path in args.style]
    chinese = any(item.get("language") == "zh" for item in settings)
    sample = " ".join([args.name] + [item["title"] for item in settings])
    if chinese:
        sample += " 区域均值 研究区边界 地形阴影 有效覆盖 无有效值"
    if not args.font and (chinese or not sample.isascii()):
        parser.error("Supply --font with a local font covering the requested map labels")
    font_args = ("--font", args.font) if args.font else ()
    sample_args = ("--sample", sample) if args.font else ()
    if run("check_runtime.py", "--stage", "all", *font_args, *sample_args):
        return 2

    args.out.mkdir(parents=True, exist_ok=False)
    region = args.out / "region.geojson"
    task = args.out / "task.json"
    calc = args.out / "calculation"
    code_args = []
    if args.code_field:
        code_args.extend(("--code-field", args.code_field))
    if args.code:
        code_args.extend(("--code", args.code))
    if run("resolve_region.py", args.boundary, "--name", args.name, "--field", args.name_field,
           "--out", region, "--task", args.task, "--regional-task", task, *code_args):
        return 2
    calc_status = run("run_task.py", task, "--out", calc)
    manifest = calc / "manifest.json"
    if not manifest.is_file():
        return calc_status or 2
    records = json.loads(manifest.read_text(encoding="utf-8"))
    dem_args = ("--dem", args.dem) if args.dem else ()
    if args.hillshade:
        dem_args = ("--hillshade", args.hillshade)
    if args.terrain_boundary:
        dem_args += ("--terrain-boundary", args.terrain_boundary)
    context_args = ("--context", args.context) if args.context else ()
    status = {}
    for method, style in styles.items():
        result = records["outputs"].get(method)
        if result is None or result["status"] != "done":
            check = next(row for row in records["preflight"]["methods"] if row["method"] == method)
            status[method] = {"status": (result or check)["status"], "detail": (result or check).get("detail")}
            continue
        destination = args.out / method
        code = run("render_region.py", region, manifest, style, "--out", destination,
                   "--mode", args.mode, "--unattended", args.unattended, *font_args, *dem_args, *context_args)
        status[method] = {"status": "rendered" if code == 0 else "render_failed",
                          "directory": str(destination.resolve())}
    summary = {"mode": args.mode, "region": args.name, "manifest": str(manifest.resolve()),
               "results": status}
    (args.out / "job_result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if all(row["status"] == "rendered" for row in status.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
