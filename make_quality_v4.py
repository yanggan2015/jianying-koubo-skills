# -*- coding: utf-8 -*-
"""
V4 图文成片风格：真实 B-roll + 整段旁白 + 底部大字幕（不叠字）
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from script_how_to_live import ENDING, HOOK, SEGMENTS, score_script  # noqa: E402

OUT = ROOT / "output" / "v4"
STOCK = ROOT / "assets" / "stock"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

# 每档位匹配本地素材（竖裁中心 + 压暗，方便字幕）
BROLL = {
    "hook": "work.mp4",
    "1万": "bike.mp4",
    "2万": "coffee2.mp4",
    "5万": "pexels3.mp4",
    "10万": "coffee2.mp4",
    "20万": "car.mp4",
    "50万": "work.mp4",
    "100万": "pexels2.mp4",
    "end": "pexels2.mp4",
}


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2000:])


def probe(path: Path) -> float:
    return float(
        subprocess.check_output(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nk=1:nw=1", str(path)],
            text=True,
        ).strip()
    )


async def tts(text: str, path: Path) -> Path:
    import edge_tts

    path.parent.mkdir(parents=True, exist_ok=True)
    await edge_tts.Communicate(text, "zh-CN-YunxiNeural", rate="+5%").save(str(path))
    return path


def split_sents(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[。！？])", text) if p.strip()]


def make_broll_clip(src: Path, dur: float, out: Path, label: str, accent: str) -> Path:
    """竖屏裁切 + 轻微推镜 + 底部渐变遮罩 + 左上角档位角标"""
    out.parent.mkdir(parents=True, exist_ok=True)
    src_dur = probe(src)
    # loop if needed
    inputs = ["-stream_loop", "-1", "-i", str(src)] if src_dur < dur + 0.5 else ["-i", str(src)]
    # crop to 9:16 center, scale 1080x1920, darken, draw badge
    # use zoompan for slow push
    frames = max(int(dur * 30), 2)
    vf = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,"
        f"eq=brightness=-0.08:saturation=1.05,"
        f"drawbox=x=0:y=1400:w=1080:h=520:color=black@0.55:t=fill,"
        f"drawtext=fontfile=/Windows/Fonts/msyhbd.ttc:text='{label}':fontsize=56:fontcolor={accent}:"
        f"x=48:y=72:borderw=3:bordercolor=black@0.7,"
        f"fps=30,format=yuv420p"
    )
    run(
        [
            FFMPEG,
            "-y",
            *inputs,
            "-t",
            f"{dur:.3f}",
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            str(out),
        ]
    )
    return out


def write_ass(events, path: Path) -> Path:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Microsoft YaHei,70,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,6,0,2,55,55,140,1
Style: Hit,Microsoft YaHei,74,&H0000F0FF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,7,0,2,55,55,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def ts(t: float) -> str:
        return f"{int(t // 3600)}:{int((t % 3600) // 60):02d}:{t % 60:05.2f}"

    def esc(s: str) -> str:
        return s.replace("{", "\\{").replace("}", "\\}")

    lines = [header]
    for st, et, text, style in events:
        body = esc(text)
        if len(body) > 15:
            cut = len(body) // 2
            for i in range(cut, min(cut + 6, len(body))):
                if body[i] in "，、 ":
                    cut = i + 1
                    break
            body = body[:cut].rstrip("，、 ") + r"\N" + body[cut:].lstrip("，、 ")
        lines.append(f"Dialogue: 0,{ts(st)},{ts(et)},{style},,0,0,0,,{body}\n")
    path.write_text("".join(lines), encoding="utf-8-sig")
    return path


ACCENT = {
    "hook": "yellow",
    "1万": "red",
    "2万": "orange",
    "5万": "cyan",
    "10万": "violet",
    "20万": "deepskyblue",
    "50万": "gold",
    "100万": "hotpink",
    "end": "yellow",
}
LABEL = {
    "hook": "物种分化",
    "1万": "1万·待机生物",
    "2万": "2万·省电模式",
    "5万": "5万·新手村",
    "10万": "10万·假装中产",
    "20万": "20万·有氧生活",
    "50万": "50万·选项动物",
    "100万": "100万·规则玩家",
    "end": "下期预告",
}


async def main():
    score = score_script()
    print("[score]", score["overall"])
    OUT.mkdir(parents=True, exist_ok=True)

    blocks = [("hook", HOOK)] + [(s["money"], "".join(s["lines"])) for s in SEGMENTS] + [("end", ENDING)]

    audio_parts = []
    video_parts = []
    events = []
    t = 0.0

    for i, (key, text) in enumerate(blocks):
        print("[seg]", key)
        mp3 = OUT / f"a_{i:02d}.mp3"
        await tts(text, mp3)
        dur = probe(mp3)
        src = STOCK / BROLL[key]
        if not src.exists():
            raise FileNotFoundError(src)
        clip = OUT / f"v_{i:02d}.mp4"
        make_broll_clip(src, dur + 0.15, clip, LABEL[key], ACCENT[key])

        sents = split_sents(text)
        total = sum(len(s) for s in sents) or 1
        cur = t
        for s in sents:
            sd = dur * (len(s) / total)
            style = "Hit" if any(k in s for k in ("反认知", "一句话", "记住", "但如果你", "真正贵")) else "Cap"
            events.append((cur, cur + max(sd, 0.35), s, style))
            cur += sd

        audio_parts.append(mp3)
        video_parts.append(clip)
        # short black gap
        gap_a = OUT / f"ga_{i}.mp3"
        gap_v = OUT / f"gv_{i}.mp4"
        run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.1", "-q:a", "9", str(gap_a)])
        run(
            [
                FFMPEG,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=1080x1920:d=0.1",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(gap_v),
            ]
        )
        audio_parts.append(gap_a)
        video_parts.append(gap_v)
        t += dur + 0.15 + 0.1

    vlist = OUT / "v.txt"
    alist = OUT / "a.txt"
    vlist.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in video_parts), encoding="utf-8")
    alist.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in audio_parts), encoding="utf-8")
    raw_v = OUT / "visual.mp4"
    raw_a = OUT / "narration.mp3"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c", "copy", str(raw_v)])
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(alist), "-c:a", "libmp3lame", "-q:a", "2", str(raw_a)])

    ass = write_ass(events, OUT / "captions.ass")
    ass_esc = str(ass).replace("\\", "/").replace(":", "\\:")
    final = ROOT / "output" / "final_koubo_v4.mp4"
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(raw_v),
            "-i",
            str(raw_a),
            "-filter_complex",
            f"[0:v]ass='{ass_esc}'[v]",
            "-map",
            "[v]",
            "-map",
            "1:a",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-preset",
            "medium",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(final),
        ]
    )

    # 同步进剪映：整条成片作为草稿，方便你再调色/配乐/导出
    try:
        sys.path.insert(0, str(ROOT / "skills" / "jianying-editor" / "scripts"))
        from jy_wrapper import JyProject

        project = JyProject("一万到一百万_图文成片V4", width=1080, height=1920, overwrite=True)
        project.add_media_safe(str(final), "0s", track_name="Video")
        project.save()
        print("[ok] jianying draft ready")
    except Exception as e:
        print("[warn] draft:", e)

    meta = {"final": str(final), "duration": probe(final), "size": final.stat().st_size, "score": score}
    (ROOT / "output" / "v4_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
