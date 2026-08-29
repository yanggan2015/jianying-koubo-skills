# -*- coding: utf-8 -*-
"""批发人生：剪映 JyProject 脚本（项目根目录，非 skill 内）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)

skill_candidates = [
    os.getenv("JY_SKILL_ROOT", "").strip(),
    str(ROOT / "skills" / "jianying-editor"),
]
scripts_path = None
for p in skill_candidates:
    if not p:
        continue
    cand = os.path.join(os.path.abspath(p), "scripts")
    if os.path.exists(os.path.join(cand, "jy_wrapper.py")):
        scripts_path = cand
        break
if not scripts_path:
    raise ImportError("找不到 jianying-editor/scripts/jy_wrapper.py")
sys.path.insert(0, scripts_path)

from jy_wrapper import JyProject  # noqa: E402

SCRIPT = ROOT / "output" / "script_wholesale_million.txt"
STILLS = sorted((ROOT / "output" / "capcut_intl" / "stills").glob("*.jpg"))
AUDIOS = sorted((ROOT / "output" / "koubo_work").glob("a_*.ogg"))
DRAFT_NAME = "批发人生_剪映脚本"
SPEAKER = "ICL_zh_female_manbo_jianying"


def wrap_cn(text: str, width: int = 14) -> str:
    text = text.strip()
    if len(text) <= width:
        return text
    # prefer break near punctuation
    for i in range(width, max(width // 2, 8), -1):
        if text[i] in "，、；： ":
            return text[: i + 1] + "\n" + text[i + 1 :]
    return text[:width] + "\n" + text[width:]


def main() -> None:
    lines = [ln.strip() for ln in SCRIPT.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not AUDIOS or len(AUDIOS) < len(lines):
        raise SystemExit(f"音频不足: audios={len(AUDIOS)} lines={len(lines)}，请先跑满 TTS")
    if not STILLS:
        raise SystemExit("缺少 stills")

    project = JyProject(DRAFT_NAME, width=1080, height=1920, overwrite=True)

    # try cloud B-roll first (best effort), fallback to local stills
    cloud_queries = ["办公", "金钱", "城市夜景", "电脑工作", "握手合作", "成长", "时钟", "会议室"]
    cursor = 0
    for i, text in enumerate(lines):
        ogg = AUDIOS[i]
        # duration from audio via add_audio_safe
        audio_seg = project.add_audio_safe(str(ogg), start_time=cursor, track_name="VoiceOver")
        if not audio_seg:
            raise RuntimeError(f"音频导入失败: {ogg}")
        dur = audio_seg.target_timerange.duration

        # video: prefer cloud, else still
        vseg = None
        q = cloud_queries[i % len(cloud_queries)]
        try:
            vseg = project.add_cloud_media(q, start_time=cursor, duration=dur, track_name="Video")
        except Exception as e:
            print(f"[warn] cloud media {q}: {e}")
        if vseg is None:
            still = STILLS[i % len(STILLS)]
            vseg = project.add_media_safe(str(still), start_time=cursor, duration=dur, track_name="Video")
            if vseg is None:
                raise RuntimeError(f"画面导入失败: {still}")

        wrapped = wrap_cn(text, 13)
        project.add_text_simple(
            wrapped,
            start_time=cursor,
            duration=dur,
            track_name="Subtitles",
            # bottom safe area
            clip_settings=__import__("pyJianYingDraft", fromlist=["ClipSettings"]).ClipSettings(
                transform_y=-0.78
            ),
            style=__import__("pyJianYingDraft", fromlist=["TextStyle"]).TextStyle(size=5.5),
            border=__import__("pyJianYingDraft", fromlist=["TextBorder"]).TextBorder(
                color=(0.0, 0.0, 0.0), alpha=1.0, width=36.0
            ),
        )
        cursor += dur

    # soft BGM if available
    for q in ["励志", "轻快科技", "inspire"]:
        bgm = project.add_cloud_music(q, start_time=0, duration=cursor)
        if bgm is not None:
            try:
                bgm.volume = 0.25
            except Exception:
                pass
            print(f"[ok] bgm: {q}")
            break

    result = project.save()
    print(
        {
            "draft": result.get("draft_path") or DRAFT_NAME,
            "duration_us": cursor,
            "duration_s": round(cursor / 1e6, 3),
            "lines": len(lines),
            "speaker": SPEAKER,
            "note": "已用预生成曼波 ogg；打开剪映草稿「批发人生_剪映脚本」预览",
        }
    )


if __name__ == "__main__":
    main()
