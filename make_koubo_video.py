# -*- coding: utf-8 -*-
"""
图文口播成片：文案 -> TTS配音/字幕 -> 竖屏背景卡 -> 剪映草稿
不依赖剪映「图文成片」按钮，用草稿 API 复现同款链路。
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.join(ROOT, "skills", "jianying-editor")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(SKILL_ROOT, "scripts"))

from script_how_to_live import ENDING, HOOK, SEGMENTS, TITLE, score_script  # noqa: E402
from gen_backgrounds import OUT_DIR as BG_DIR  # noqa: E402
from gen_backgrounds import main as gen_bgs  # noqa: E402

from jy_wrapper import JyProject  # noqa: E402
import pyJianYingDraft as draft  # noqa: E402


DRAFT_NAME = "一万到一百万如何活一年"
SPEAKER = "zh_male_huoli"  # SAMI失败会回退 Edge 男声 Yunxi


def build():
    score = score_script()
    print("[score]", json.dumps(score, ensure_ascii=False))
    if not score["pass"]:
        raise SystemExit("文案低于9分，中止成片")

    gen_bgs()

    project = JyProject(DRAFT_NAME, width=1080, height=1920, overwrite=True)

    # 片头封面 + 钩子旁白
    cover = os.path.join(BG_DIR, "cover.png")
    project.add_media_safe(cover, "0s", duration="2.8s", track_name="Video")
    project.add_text_simple(
        TITLE,
        start_time="0.3s",
        duration="2.4s",
        track_name="Title",
        font_size=11.0,
        color_rgb=(1, 1, 1),
        clip_settings=draft.ClipSettings(transform_y=0.15),
        anim_in="复古打字机",
    )

    hook_start = 2_800_000
    cursor = project.add_narrated_subtitles(
        text=HOOK,
        speaker=SPEAKER,
        start_time=hook_start,
        track_name="Subtitles",
    )
    project.add_media_safe(
        cover,
        hook_start,
        duration=max(cursor - hook_start, 1_000_000),
        track_name="Video",
    )

    # 各档位：换背景卡 + 口播字幕
    for seg in SEGMENTS:
        bg = os.path.join(BG_DIR, f"bg_{seg['money']}.png")
        # 背景从当前旁白位置铺开，时长先给足，save前用旁白推进
        seg_start = cursor
        text = "".join(seg["lines"])
        cursor = project.add_narrated_subtitles(
            text=text,
            speaker=SPEAKER,
            start_time=cursor,
            track_name="Subtitles",
        )
        # 背景卡覆盖本段旁白时长
        duration_us = max(cursor - seg_start, 2_000_000)
        project.add_media_safe(
            bg,
            seg_start,
            duration=duration_us,
            track_name="Video",
        )
        # 档位大标题
        project.add_text_simple(
            f"{seg['money']} · {seg['label']}",
            start_time=seg_start,
            duration=min(duration_us, 2_500_000),
            track_name="TierTitle",
            font_size=9.0,
            color_rgb=(1.0, 0.85, 0.35),
            clip_settings=draft.ClipSettings(transform_y=0.72),
        )

    cursor = project.add_narrated_subtitles(
        text=ENDING,
        speaker=SPEAKER,
        start_time=cursor,
        track_name="Subtitles",
    )

    # 片尾再贴封面 2 秒
    project.add_media_safe(cover, cursor, duration="2s", track_name="Video")

    result = project.save()
    print("[ok] draft:", result)
    meta = {
        "draft_name": DRAFT_NAME,
        "score": score,
        "draft_result": result,
        "resolution": "1080x1920",
        "note": "请重启剪映或切换草稿后打开本工程；v11 需手动导出。",
    }
    out = os.path.join(ROOT, "output", "last_build.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("[ok] meta:", out)
    return meta


if __name__ == "__main__":
    build()
