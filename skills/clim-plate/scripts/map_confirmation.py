"""Verify a conversation handoff before any cartographic export."""
import json
from pathlib import Path


def verify_confirmation(args):
    if args.unattended:
        if not args.unattended.strip():
            raise ValueError("自动运行需要明确说明用户授权或示例测试用途")
        return {"mode": "unattended", "reason": args.unattended}
    if not args.receipt:
        raise ValueError("请先在当前对话完成出图选择，通过 plot_wizard.py 继续；缺少确认记录")
    receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
    expected = "preview" if args.mode == "preview" else "export"
    draft = receipt["stage"] == "draft" and expected == "preview"
    if receipt["stage"] != expected and not draft:
        raise ValueError("预览确认不能用于正式导出")
    last = {item["step"]: item for item in receipt["answers"]}
    required = {"scope": {"confirm"}, "classification": {"keep", "continuous", "file"},
                "composition": {"keep", "main_only", "file"}}
    if expected == "export":
        required["delivery"] = {"export"}
    if draft:
        required.clear()
    for step, choices in required.items():
        entry = last.get(step, {})
        if entry.get("choice") not in choices or not entry.get("user_reply", "").strip():
            raise ValueError(f"缺少本轮用户确认 {step}")
    for field in ("region", "manifest", "context", "font", "dem", "hillshade", "terrain_boundary"):
        supplied = getattr(args, field, None)
        recorded = receipt["job"].get(field)
        if (Path(supplied).resolve() if supplied else None) != (Path(recorded).resolve() if recorded else None):
            raise ValueError(f"出图资料与用户确认不一致 {field}")
    if bool(args.prepared) != bool(receipt["job"].get("prepared")):
        raise ValueError("源栅格读取方式与确认不一致")
    if expected == "export" and args.mode != receipt["job"]["export_mode"]:
        raise ValueError("交付方式与确认不一致")
    if json.loads(args.style.read_text(encoding="utf-8-sig")) != receipt["style"]:
        raise ValueError("样式已修改，请回到对话确认并重新预览")
    return {"mode": "draft" if draft else "conversation",
            "receipt": str(args.receipt.resolve()), "stage": expected}
