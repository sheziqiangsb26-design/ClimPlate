"""Persist map decisions made with an Agent in the current conversation."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile


STEPS = [
    ("scope", "确认研究范围与资料", [
        ("confirm", "使用列出的完整研究区和指标成果"),
        ("stop", "暂停，先修改研究范围或资料")]),
    ("classification", "选择分级与配色", [
        ("keep", "沿用所列分级和配色"),
        ("continuous", "连续值，使用青蓝色带"),
        ("file", "从 JSON 文件读取阈值、类名和颜色")]),
    ("composition", "选择主图与定位方式", [
        ("keep", "沿用所列主图、定位图及放大图"),
        ("main_only", "只保留主图"),
        ("file", "读取自定义样式 JSON，可设置定位图或放大图")]),
    ("delivery", "查看预览后选择交付方式", [
        ("export", "确认预览，导出正式图件"),
        ("pause", "保存预览，稍后继续"),
        ("revise", "回到分级与版式，重新选择")]),
]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            suffix=".tmp", delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        temporary = Path(handle.name)
    temporary.replace(path)


def load_style(path):
    style = read(path)
    if isinstance(style.get("classification"), str):
        style["classification"] = read(path.parent / style["classification"])
    return style


def initialize(job_path, session, combined=False):
    job = read(job_path)
    for key in ("region", "manifest", "style", "context", "font", "dem", "hillshade", "terrain_boundary"):
        if job.get(key):
            job[key] = str((job_path.parent / job[key]).resolve())
            if not Path(job[key]).is_file():
                raise ValueError(f"资料文件不存在 {key}: {job[key]}")
    region = read(job["region"])
    manifest = read(job["manifest"])
    years = manifest.get("task", {}).get("years", [])
    if "rasters" in manifest:
        years = [item["year"] for item in manifest["rasters"]]
    job["export_mode"] = job.get("export_mode", "both")
    if job["export_mode"] not in ("panel", "single", "both"):
        raise ValueError("export_mode 应为 panel、single 或 both")
    save(session, {"schema": "clim-plate-dialog-v1", "job": job, "combined": combined,
                   "region": region["properties"], "bbox": region["bbox"], "years": years,
                   "style": load_style(Path(job["style"])), "step": 0,
                   "revision": 0, "answers": [], "preview": None, "result": None})


def question(state):
    if state["step"] == len(STEPS):
        return {"status": "complete", "result": state["result"]}
    if state.get("combined") and state["step"] in (0, 1):
        style = state["style"]
        return {"status": "collect_while_working", "id": "preferences",
                "draft": state.get("draft"), "region": state["region"],
                "years": state["years"], "method": style["method"],
                "proposed_style": style, "accepts_free_text": True,
                "groups": [
                    {"id": "style", "title": "分级与配色",
                     "options": ["沿用推荐设置", "连续青蓝", "自定义分级或配色"]},
                    {"id": "layout", "title": "图版构图",
                     "options": ["沿用推荐构图", "只保留主图", "自定义定位或放大图"]},
                    {"id": "delivery", "title": "图件交付",
                     "options": ["选定后直接导出", "先看预览", "稍后决定"]}]}
    key, title, options = STEPS[state["step"]]
    style = state["style"]
    details = {
        "scope": {"region": state["region"], "bbox": state["bbox"],
                  "manifest": state["job"]["manifest"], "method": style["method"], "years": state["years"]},
        "classification": {"classification": style.get("classification", "continuous"),
                           "palette": style.get("palette_id", style.get("palette", style.get("cmap")))},
        "composition": {"layout": style.get("layout", "overview"),
                        "locator": style.get("locator"), "zoom": style.get("zoom")},
        "delivery": {"preview": state["preview"], "export_mode": state["job"]["export_mode"]},
    }
    return {"status": "awaiting_user", "step": state["step"] + 1, "total": 4,
            "id": key, "title": title,
            "options": [{"value": value, "label": label} for value, label in options],
            "details": details[key], "accepts_free_text": True, "wait_for_user": True}


def render(state, session, mode, destination, pending=None, draft=False):
    style_path = session.parent / f"style-{destination.name}.json"
    save(style_path, state["style"])
    if not draft:
        save(session.parent / "selected-style.json", state["style"])
    receipt = session.parent / f"confirmation-{destination.name}.json"
    stage = "draft" if draft else ("preview" if mode == "preview" else "export")
    save(receipt, {"stage": stage,
                   "job": state["job"], "style": state["style"],
                   "answers": state["answers"] + ([pending] if pending else [])})
    job = state["job"]
    command = [sys.executable, "-B", "-X", "utf8",
               str(Path(__file__).with_name("render_region.py")),
               job["region"], job["manifest"], str(style_path),
               "--mode", mode, "--out", str(destination), "--receipt", str(receipt)]
    for key, flag in (("context", "--context"), ("font", "--font"), ("dem", "--dem"),
                      ("hillshade", "--hillshade"), ("terrain_boundary", "--terrain-boundary")):
        if job.get(key):
            command.extend([flag, job[key]])
    if job.get("prepared"):
        command.append("--prepared")
    subprocess.run(command, check=True)


def prepare_draft(state, session):
    if not state.get("combined") or state["step"] not in (0, 1):
        raise ValueError("此会话当前可继续处理已选图版")
    destination = session.parent / f"draft-{state['revision'] + 1}"
    if not (destination / "layout_check.json").is_file():
        render(state, session, "preview", destination, draft=True)
    state["draft"] = str(destination)
    save(session, state)


def apply_preferences(state, session, style_file, delivery, reply):
    if not state.get("combined") or state["step"] not in (0, 1):
        raise ValueError("请先读取当前会话状态")
    if style_file:
        style = load_style(style_file)
        if style.get("method", state["style"]["method"]) != state["style"]["method"]:
            raise ValueError("图件选项必须对应当前指标")
        state["style"].update(style)
    state["answers"].extend(
        {"step": step, "choice": choice, "file": str(style_file) if style_file else None,
         "user_reply": reply}
        for step, choice in (("scope", "confirm"), ("classification", "keep")))
    state["step"] = 2
    answer(state, session, "keep", reply=reply)
    if delivery == "export":
        answer(state, session, "export", reply=reply)


def answer(state, session, choice, file=None, reply=None):
    if not reply or not reply.strip():
        raise ValueError("请先等待当前对话中的真实用户回复")
    if state["step"] >= len(STEPS):
        raise ValueError("本次流程已完成，请建立新会话")
    index = state["step"]
    key, _, options = STEPS[index]
    if choice not in dict(options):
        raise ValueError("选择不属于当前问题，请重新读取 next")
    pending = {"step": key, "choice": choice, "file": str(file) if file else None, "user_reply": reply}
    style = state["style"]
    if choice == "file":
        if file is None:
            raise ValueError("此选项需要 JSON 文件路径")
        if index == 1:
            style["classification"] = read(file)
        else:
            replacement = load_style(file)
            if replacement.get("method", style["method"]) != style["method"]:
                raise ValueError("修改版式时指标须与当前成果一致")
            style.update(replacement)
    if index == 1 and choice == "continuous":
        if style.get("classification", {}).get("mode") == "codes":
            raise ValueError("当前栅格为分类编码，请提供分类图例或改用连续值源栅格")
        style.pop("classification", None)
        style["palette_id"] = "water_sequential"
        style["limits"] = "auto"
        style.pop("ticks", None)
    if index == 2 and choice == "main_only":
        style.pop("locator", None)
        style.pop("zoom", None)
    if index == 2:
        state["revision"] += 1
        destination = session.parent / f"preview-{state['revision']}"
        render(state, session, "preview", destination, pending)
        state["preview"] = str(destination)
    if index == 3 and choice == "export":
        if not state["preview"] or not Path(state["preview"], "layout_check.json").is_file():
            raise ValueError("请先生成并检查预览")
        destination = session.parent / f"export-{state['revision']}"
        render(state, session, state["job"]["export_mode"], destination, pending)
        state["result"] = str(destination)
    state["answers"].append(pending)
    if choice in ("stop", "pause"):
        save(session, state)
        return
    state["step"] = 1 if choice == "revise" else index + 1
    if choice == "revise":
        state.pop("draft", None)
    save(session, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "next", "draft", "apply", "answer"))
    parser.add_argument("--session", required=True, type=Path)
    parser.add_argument("--job", type=Path)
    parser.add_argument("--choice")
    parser.add_argument("--combined", action="store_true")
    parser.add_argument("--delivery", choices=("preview", "export"), default="preview")
    parser.add_argument("--file", type=Path)
    parser.add_argument("--reply-file", type=Path, help="UTF-8 file containing the actual user reply")
    parser.add_argument("--expected-step", choices=[step[0] for step in STEPS])
    args = parser.parse_args()
    session = args.session.resolve()
    if args.command == "init":
        if session.exists():
            parser.error("会话已存在，请用 next 继续")
        if not args.job:
            parser.error("init 需要 --job")
        initialize(args.job.resolve(), session, combined=args.combined)
    state = read(session)
    if args.command == "draft":
        prepare_draft(state, session)
    if args.command in ("apply", "answer"):
        if not args.reply_file:
            parser.error("请提供 --reply-file")
        reply = args.reply_file.read_text(encoding="utf-8-sig").strip()
        if not reply:
            parser.error("用户回复为空，请继续等待")
        file = args.file.resolve() if args.file else None
        if args.command == "apply":
            apply_preferences(state, session, file, args.delivery, reply)
        else:
            if not args.expected_step or question(state).get("id") != args.expected_step:
                parser.error("回复对应步骤与当前等待步骤不一致，请先读取 next")
            answer(state, session, args.choice, file, reply=reply)
    print(json.dumps(question(state), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
