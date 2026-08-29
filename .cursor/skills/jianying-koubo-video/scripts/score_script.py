# -*- coding: utf-8 -*-
"""
口播文案质量自检（Agent 写完文案后可调用；≥9 分才成片）。

用法：
  python score_script.py path/to.txt
  echo 文案 | python score_script.py -
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def score(text: str) -> tuple[float, list[str]]:
    notes: list[str] = []
    t = text.strip()
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    chars = len(re.sub(r"\s+", "", t))
    s = 10.0

    if chars < 120:
        s -= 2.0
        notes.append("过短(<120字)，信息密度不足")
    elif chars > 900:
        s -= 1.0
        notes.append("偏长(>900字)，口播易疲劳")
    else:
        notes.append("篇幅合适")

    if len(lines) < 8:
        s -= 1.5
        notes.append("行数过少，节奏单薄")
    elif len(lines) > 40:
        s -= 0.5
        notes.append("行数偏多，注意单句别过碎")

    short = sum(1 for ln in lines if len(ln) < 8)
    if short > len(lines) * 0.35:
        s -= 1.0
        notes.append("碎句过多")

    hooks = ("不是", "别", "先", "靠的是", "差的是", "才叫", "普通人")
    if not any(h in t for h in hooks):
        s -= 1.0
        notes.append("缺少反认知/对比钩子")
    else:
        notes.append("有对比/反认知表达")

    if "？" not in t and "?" not in t:
        s -= 0.5
        notes.append("无互动问句，结尾转化弱")

    # cliché penalty
    cliche = ("加油", "梦想成真", "相信自己一定可以")
    if any(c in t for c in cliche):
        s -= 1.5
        notes.append("鸡汤套话偏多")

    s = max(0.0, min(10.0, round(s, 2)))
    return s, notes


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: score_script.py <file|->")
        return 2
    src = sys.argv[1]
    if src == "-":
        text = sys.stdin.read()
    else:
        text = Path(src).read_text(encoding="utf-8")
    s, notes = score(text)
    print(f"score={s}/10")
    for n in notes:
        print("-", n)
    print("PASS" if s >= 9.0 else "REWRITE")
    return 0 if s >= 9.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
