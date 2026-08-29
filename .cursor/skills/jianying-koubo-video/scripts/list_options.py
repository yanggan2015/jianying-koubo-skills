# -*- coding: utf-8 -*-
"""列出 AI文字成片 对应可选项（画面/分镜/配音/比例）。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]


def load(name: str) -> dict:
    return json.loads((SKILL_ROOT / "config" / name).read_text(encoding="utf-8"))


def print_section(title: str, default: str, rows: list[dict], cols: list[tuple[str, str]]) -> None:
    print(f"\n== {title} ==  默认: {default}")
    print("-" * 72)
    headers = [c[1] for c in cols]
    print(" | ".join(headers))
    print("-" * 72)
    for row in rows:
        print(" | ".join(str(row.get(c[0], ""))[:28] for c in cols))


def main() -> None:
    p = argparse.ArgumentParser(description="列出可选项")
    p.add_argument(
        "--category",
        choices=["all", "visual", "storyboard", "voice", "ratio"],
        default="all",
    )
    args = p.parse_args()

    print("说明: 剪映官方「积分画风/在线素材库扣积分」无法由 Agent 自动点选。")
    print("下列为本 skill 可执行选项；jy_ai_manual 需你在剪映里手动操作。")

    if args.category in ("all", "visual"):
        cfg = load("visuals.json")
        print_section(
            "视频画面 --visual",
            cfg["default"],
            cfg["options"],
            [("id", "id"), ("label", "名称"), ("points", "积分"), ("jianying_like", "对应剪映"), ("description", "说明")],
        )

    if args.category in ("all", "storyboard"):
        cfg = load("storyboards.json")
        print_section(
            "分镜素材 --storyboard",
            cfg["default"],
            cfg["options"],
            [("id", "id"), ("label", "名称"), ("jianying_like", "对应剪映"), ("description", "说明")],
        )

    if args.category in ("all", "voice"):
        cfg = load("voices.json")
        rows = [
            {
                "id": v["alias"],
                "label": v["display"],
                "speaker_id": v["speaker_id"],
                "backend": v["backend"],
            }
            for v in cfg["voices"]
        ]
        print_section(
            "配音 --voice",
            cfg["default"],
            rows,
            [("id", "alias"), ("label", "名称"), ("speaker_id", "speaker_id"), ("backend", "后端")],
        )

    if args.category in ("all", "ratio"):
        cfg = load("ratios.json")
        print_section(
            "视频比例 --ratio",
            cfg["default"],
            cfg["options"],
            [("id", "id"), ("label", "名称"), ("width", "宽"), ("height", "高"), ("jianying_like", "对应剪映")],
        )

    print("\n生成示例:")
    print(
        "  python scripts/generate_koubo.py --script 文案.txt "
        "--visual kinetic --storyboard smart --voice manbo --ratio 9:16"
    )


if __name__ == "__main__":
    main()
