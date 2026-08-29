# -*- coding: utf-8 -*-
"""
生成「剪映脚本」草稿：文案 + 曼波 TTS（预生成 ogg 或现场合成）+ 画面 + 字幕 + 可选 BGM。

这是 Agent 写入剪映的主脚本（可换机）。

用法：
  python make_jy_draft.py --script ../../output/a.txt --draft-name 口播成片
  python make_jy_draft.py --script a.txt --audio-dir ../../output/koubo_work --stills-dir ../../output/stills
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]


def find_editor() -> Path:
    env = os.getenv("JY_EDITOR_ROOT", "").strip()
    cands = []
    if env:
        cands.append(Path(env))
    cands += [
        SKILL_ROOT.parents[2] / "skills" / "jianying-editor",
        SKILL_ROOT.parents[1] / "jianying-editor",
        Path.cwd() / "skills" / "jianying-editor",
        Path.cwd() / ".cursor" / "skills" / "jianying-editor",
    ]
    for p in cands:
        if (p / "scripts" / "jy_wrapper.py").exists():
            return p
    raise ImportError(
        "找不到 jianying-editor。请先运行: python scripts/bootstrap_env.py"
    )


def wrap_cn(text: str, width: int = 13) -> str:
    text = text.strip()
    if len(text) <= width:
        return text
    parts: list[str] = []
    while text:
        if len(text) <= width:
            parts.append(text)
            break
        cut = width
        for i in range(width, max(width // 2, 6), -1):
            if text[i - 1] in "，、；：。！？ ":
                cut = i
                break
        parts.append(text[:cut])
        text = text[cut:]
    return "\n".join(parts)


def split_lines(text: str) -> list[str]:
    raw = []
    for ln in text.replace("\r\n", "\n").split("\n"):
        ln = ln.strip()
        if ln:
            raw.append(ln)
    if raw:
        return raw
    # fallback: split by punctuation
    parts = re.split(r"(?<=[。！？；])", text.strip())
    return [p.strip() for p in parts if p.strip()]


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate Jianying draft (剪映脚本)")
    ap.add_argument("--script", required=True, help="UTF-8 文案文件")
    ap.add_argument("--draft-name", default="口播成片")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--audio-dir", default="", help="已有 a_00.ogg… 目录；空则用 TTS")
    ap.add_argument("--stills-dir", default="", help="本地 jpg/png 画面目录")
    ap.add_argument(
        "--cloud-queries",
        default="办公,电脑工作,成长,城市,会议,时间,商务,键盘",
        help="云端素材关键词，逗号分隔",
    )
    ap.add_argument("--bgm-query", default="励志")
    ap.add_argument("--voice", default="ICL_zh_female_manbo_jianying")
    ap.add_argument("--no-cloud", action="store_true", help="禁用云端画面，仅本地静帧")
    args = ap.parse_args()

    editor = find_editor()
    sys.path.insert(0, str(editor / "scripts"))
    os.environ.setdefault("JY_EDITOR_ROOT", str(editor))

    from jy_wrapper import JyProject
    import pyJianYingDraft as draft

    script_path = Path(args.script).resolve()
    lines = split_lines(script_path.read_text(encoding="utf-8"))
    if not lines:
        print("[FAIL] empty script")
        return 1

    audio_dir = Path(args.audio_dir) if args.audio_dir else None
    audios = sorted(audio_dir.glob("a_*.ogg")) if audio_dir and audio_dir.exists() else []

    stills_dir = Path(args.stills_dir) if args.stills_dir else None
    stills = []
    if stills_dir and stills_dir.exists():
        stills = sorted(
            list(stills_dir.glob("*.jpg"))
            + list(stills_dir.glob("*.jpeg"))
            + list(stills_dir.glob("*.png"))
        )

    queries = [q.strip() for q in args.cloud_queries.split(",") if q.strip()]

    project = JyProject(
        args.draft_name,
        width=args.width,
        height=args.height,
        overwrite=True,
    )

    cursor = 0
    for i, text in enumerate(lines):
        # audio
        audio_seg = None
        if i < len(audios):
            audio_seg = project.add_audio_safe(
                str(audios[i]), start_time=cursor, track_name="VoiceOver"
            )
        if audio_seg is None:
            # live TTS via narrated helper for this one sentence
            end = project.add_narrated_subtitles(
                text,
                speaker=args.voice,
                start_time=cursor,
                track_name=f"TTS_{i}",
            )
            # add_narrated_subtitles already added audio+subtitle; still need video
            dur = end - cursor
            if not args.no_cloud and queries:
                q = queries[i % len(queries)]
                try:
                    project.add_cloud_media(
                        q, start_time=cursor, duration=dur, track_name="Video"
                    )
                except Exception as e:
                    print(f"[warn] cloud {q}: {e}")
            if stills:
                project.add_media_safe(
                    str(stills[i % len(stills)]),
                    start_time=cursor,
                    duration=dur,
                    track_name="Video",
                )
            cursor = end
            continue

        dur = audio_seg.target_timerange.duration

        # video
        vseg = None
        if not args.no_cloud and queries:
            q = queries[i % len(queries)]
            try:
                vseg = project.add_cloud_media(
                    q, start_time=cursor, duration=dur, track_name="Video"
                )
            except Exception as e:
                print(f"[warn] cloud {q}: {e}")
        if vseg is None and stills:
            vseg = project.add_media_safe(
                str(stills[i % len(stills)]),
                start_time=cursor,
                duration=dur,
                track_name="Video",
            )
        if vseg is None:
            # solid color fallback via tiny still generation is skipped; warn
            print(f"[warn] no video for line {i}, timeline continues with audio only")

        project.add_text_simple(
            wrap_cn(text, 13),
            start_time=cursor,
            duration=dur,
            track_name="Subtitles",
            clip_settings=draft.ClipSettings(transform_y=-0.78),
            style=draft.TextStyle(size=5.5),
            border=draft.TextBorder(color=(0.0, 0.0, 0.0), alpha=1.0, width=36.0),
        )
        cursor += dur

    if args.bgm_query:
        bgm = project.add_cloud_music(args.bgm_query, start_time=0, duration=cursor)
        if bgm is not None:
            try:
                bgm.volume = 0.25
            except Exception:
                pass
            print(f"[ok] bgm: {args.bgm_query}")

    result = project.save()
    print(
        {
            "draft_name": args.draft_name,
            "draft_path": result.get("draft_path"),
            "duration_s": round(cursor / 1e6, 3),
            "lines": len(lines),
            "voice": args.voice,
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
