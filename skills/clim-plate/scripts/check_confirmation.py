"""Regression checks for the conversation handoff at the rendering entry."""
from argparse import Namespace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from map_confirmation import verify_confirmation


def rejected(args, message):
    try:
        verify_confirmation(args)
    except ValueError as error:
        assert message in str(error), str(error)
        return
    raise AssertionError("An unconfirmed render was accepted")


def main():
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        style = root / "style.json"
        style.write_text('{"method":"Rx1d"}', encoding="utf-8")
        args = Namespace(receipt=None, unattended=None, mode="preview", style=style,
                         region=root / "region.json", manifest=root / "manifest.json", prepared=False)
        rejected(args, "缺少确认记录")
        answers = [{"step": key, "choice": choice, "user_reply": "Automated fixture reply"}
                   for key, choice in (("scope", "confirm"), ("classification", "keep"),
                                       ("composition", "keep"))]
        receipt = {"stage": "preview", "style": {"method": "Rx1d"}, "answers": answers,
                   "job": {"region": str(args.region), "manifest": str(args.manifest),
                           "export_mode": "panel"}}
        args.receipt = root / "receipt.json"
        def write():
            args.receipt.write_text(json.dumps(receipt), encoding="utf-8")
        receipt["stage"] = "draft"
        receipt["answers"] = []
        write()
        assert verify_confirmation(args)["mode"] == "draft"
        args.mode = "panel"
        rejected(args, "预览确认不能用于正式导出")
        args.mode = "preview"
        receipt.update(stage="preview", answers=answers)
        write()
        assert verify_confirmation(args)["stage"] == "preview"
        args.mode = "panel"
        rejected(args, "预览确认不能用于正式导出")
        receipt["stage"] = "export"
        write()
        rejected(args, "delivery")
        answers.append({"step": "delivery", "choice": "export", "user_reply": ""})
        write()
        rejected(args, "delivery")
        answers[-1]["user_reply"] = "Automated export approval"
        write()
        assert verify_confirmation(args)["stage"] == "export"
        style.write_text('{"method":"Rx5d"}', encoding="utf-8")
        rejected(args, "样式已修改")
        args.region = root / "other-region.json"
        rejected(args, "region")
        args.receipt = None
        args.unattended = "Explicit synthetic installation test"
        assert verify_confirmation(args)["mode"] == "unattended"
    print("Verified required conversation records, preview/export separation, replies and input/style matching.")


if __name__ == "__main__":
    main()
