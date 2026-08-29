# -*- coding: utf-8 -*-
"""
高质量口播成片（可直接发布的 MP4）
修复上一版问题：静图叠字、碎句旁白、AI水印、无节奏/无BGM。
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "jianying-editor" / "scripts"))

from script_how_to_live import ENDING, HOOK, SEGMENTS, TITLE, score_script  # noqa: E402

OUT = ROOT / "output" / "v2"
ASSETS = ROOT / "assets" / "v2"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"cmd failed: {' '.join(cmd)}\n{p.stderr[-2000:]}")


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nk=1:nw=1", str(path)],
        text=True,
    ).strip()
    return float(out)


async def tts_edge(text: str, out_mp3: Path, voice: str = "zh-CN-YunxiNeural") -> Path:
    import edge_tts

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    # 口播稍快一点更有网感
    communicate = edge_tts.Communicate(text, voice, rate="+8%", pitch="+0Hz")
    await communicate.save(str(out_mp3))
    return out_mp3


def make_bg_png(path: Path, money: str, accent: tuple[int, int, int], base: tuple[int, int, int]) -> Path:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), base)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = tuple(int(base[i] + (min(255, base[i] + 35) - base[i]) * t) for i in range(3))
        draw.line([(0, y), (W, y)], fill=c)

    # soft accent glow (no watermark, no extra copy)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for r, a in [(520, 40), (360, 55), (220, 70)]:
        od.ellipse([W // 2 - r, 480 - r, W // 2 + r, 480 + r], fill=(*accent, a))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    font_path = next(
        (
            p
            for p in [
                r"C:\Windows\Fonts\msyhbd.ttc",
                r"C:\Windows\Fonts\msyh.ttc",
                r"C:\Windows\Fonts\simhei.ttf",
            ]
            if os.path.exists(p)
        ),
        None,
    )
    money_font = ImageFont.truetype(font_path, 200) if font_path else ImageFont.load_default()
    # ONLY big money number as visual anchor — captions go in video layer
    draw.text((W // 2, 520), money, font=money_font, fill=accent, anchor="mm")

    # subtle bottom progress line
    draw.rounded_rectangle([120, 1780, W - 120, 1792], radius=6, fill=(*accent, ))

    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=95)
    return path


def make_cover(path: Path) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1080, 1920
    base = (8, 10, 18)
    accent = (255, 214, 90)
    img = Image.new("RGB", (W, H), base)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = (
            int(8 + 28 * t),
            int(10 + 8 * t),
            int(18 + 42 * t),
        )
        draw.line([(0, y), (W, y)], fill=c)
    font_path = next(
        (p for p in [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"] if os.path.exists(p)),
        None,
    )
    f1 = ImageFont.truetype(font_path, 64) if font_path else ImageFont.load_default()
    f2 = ImageFont.truetype(font_path, 40) if font_path else ImageFont.load_default()
    draw.text((W // 2, 700), TITLE, font=f1, fill=(255, 255, 255), anchor="mm")
    draw.text((W // 2, 860), "同样活一年，差的是物种等级", font=f2, fill=accent, anchor="mm")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=95)
    return path


def escape_ass(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def write_ass(events: list[tuple[float, float, str, str]], path: Path) -> Path:
    """events: (start, end, text, style) style in {caption, punch}"""
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Microsoft YaHei,72,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,0,2,60,60,220,1
Style: Punch,Microsoft YaHei,84,&H0000E5FF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,0,2,60,60,220,1
Style: Hook,Microsoft YaHei,78,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,0,2,60,60,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def ts(t: float) -> str:
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = t % 60
        return f"{h}:{m:02d}:{s:05.2f}"

    lines = [header]
    for st, et, text, style in events:
        # wrap long lines ~14 chars
        wrapped = []
        buf = ""
        for ch in text:
            buf += ch
            if len(buf) >= 14 and ch in "，。！？、 ":
                wrapped.append(buf.strip())
                buf = ""
        if buf.strip():
            wrapped.append(buf.strip())
        body = "\\N".join(escape_ass(x) for x in wrapped[:3])
        lines.append(f"Dialogue: 0,{ts(st)},{ts(et)},{style},,0,0,0,,{body}\n")
    path.write_text("".join(lines), encoding="utf-8-sig")
    return path


def split_sentences(text: str) -> list[str]:
    # 只按句末拆，避免「能。」这种碎句
    parts = re.split(r"(?<=[。！？])", text)
    return [p.strip() for p in parts if p.strip()]


def clip_from_image(img: Path, dur: float, out: Path, zoom: bool = True) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = max(int(dur * 30), 2)
    if zoom:
        # slow push-in
        z = f"zoompan=z='min(1.12,1+0.0012*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30"
        vf = f"{z},format=yuv420p"
    else:
        vf = "scale=1080:1920,format=yuv420p"
    run(
        [
            FFMPEG,
            "-y",
            "-loop",
            "1",
            "-i",
            str(img),
            "-vf",
            vf,
            "-t",
            f"{dur:.3f}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(out),
        ]
    )
    return out


async def build_audio_and_subs() -> tuple[Path, Path, list[dict]]:
    ASSETS.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    timeline = []
    t = 0.0
    audio_parts: list[Path] = []
    events: list[tuple[float, float, str, str]] = []

    # cover silence + title beat
    cover_dur = 2.2
    timeline.append({"kind": "cover", "start": t, "dur": cover_dur, "money": "", "label": ""})
    silent = ASSETS / "silence_cover.mp3"
    run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(cover_dur), "-q:a", "9", str(silent)])
    audio_parts.append(silent)
    t += cover_dur

    blocks = [("hook", HOOK, "封面", (255, 214, 90), (8, 10, 18))]
    for seg in SEGMENTS:
        blocks.append(("tier", "".join(seg["lines"]), seg["money"], seg["accent"], seg["color"]))
    blocks.append(("end", ENDING, "结尾", (255, 214, 90), (8, 10, 18)))

    for kind, text, money, accent, base in blocks:
        # 整段一条旁白，保证连贯
        mp3 = ASSETS / f"tts_{len(audio_parts):02d}.mp3"
        await tts_edge(text, mp3)
        dur = probe_duration(mp3)
        timeline.append(
            {
                "kind": kind,
                "start": t,
                "dur": dur,
                "money": money if kind == "tier" else ("封面" if kind == "hook" else "结尾"),
                "label": money,
                "accent": accent,
                "base": base,
                "text": text,
            }
        )
        # sentence-level captions aligned roughly by char ratio
        sents = split_sentences(text)
        total_chars = sum(len(s) for s in sents) or 1
        cursor = t
        for i, s in enumerate(sents):
            sd = dur * (len(s) / total_chars)
            style = "Punch" if ("反认知" in s or "一句话" in s or "记住" in s or "但如果你" in s) else ("Hook" if kind == "hook" else "Caption")
            events.append((cursor, cursor + max(sd, 0.35), s, style))
            cursor += sd
        audio_parts.append(mp3)
        t += dur + 0.18  # 小停顿换档

        # short gap
        gap = ASSETS / f"gap_{len(audio_parts)}.mp3"
        run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.18", "-q:a", "9", str(gap)])
        audio_parts.append(gap)

    # concat audio
    lst = ASSETS / "audio_concat.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in audio_parts), encoding="utf-8")
    narration = OUT / "narration.mp3"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "libmp3lame", "-q:a", "2", str(narration)])

    ass = OUT / "captions.ass"
    write_ass(events, ass)
    return narration, ass, timeline


def make_bgm(path: Path, dur: float) -> Path:
    # 轻节奏铺底（免版权合成），音量后续压低
    run(
        [
            FFMPEG,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=196:duration={dur:.2f}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=246.94:duration={dur:.2f}",
            "-filter_complex",
            "[0][1]amix=inputs=2:duration=longest,volume=0.035,afade=t=in:st=0:d=1.5,afade=t=out:st={:.2f}:d=2".format(max(dur - 2, 0.1)),
            "-c:a",
            "aac",
            str(path),
        ]
    )
    return path


def build_visual_track(timeline: list[dict]) -> Path:
    clips = []
    for i, item in enumerate(timeline):
        if item["kind"] == "cover":
            img = make_cover(ASSETS / "cover.png")
        elif item["kind"] == "hook":
            img = make_cover(ASSETS / "cover.png")
        elif item["kind"] == "end":
            img = make_cover(ASSETS / "end.png")
        else:
            img = make_bg_png(
                ASSETS / f"bg_{item['money']}.png",
                item["money"],
                tuple(item["accent"]),
                tuple(item["base"]),
            )
        clip = ASSETS / f"clip_{i:02d}.mp4"
        clip_from_image(img, item["dur"], clip, zoom=True)
        clips.append(clip)

    lst = ASSETS / "video_concat.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips), encoding="utf-8")
    silent_video = OUT / "visual_raw.mp4"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent_video)])
    return silent_video


def mux_final(visual: Path, narration: Path, ass: Path) -> Path:
    narr_dur = probe_duration(narration)
    vis_dur = probe_duration(visual)
    # pad visual if needed
    target = max(narr_dur, vis_dur)
    bgm = OUT / "bgm.m4a"
    make_bgm(bgm, target)

    final = ROOT / "output" / "final_koubo_v2.mp4"
    # burn ASS + mix narration/bgm
    # Windows path for ass filter needs escaping
    ass_escaped = str(ass).replace("\\", "/").replace(":", "\\:")
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(visual),
            "-i",
            str(narration),
            "-i",
            str(bgm),
            "-filter_complex",
            f"[0:v]scale=1080:1920,setsar=1,ass='{ass_escaped}'[v];"
            f"[1:a]volume=1.0[a1];[2:a]volume=1.0[a2];[a1][a2]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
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
    return final


def write_jianying_draft(timeline: list[dict], narration: Path) -> str:
    """写入干净版剪映草稿：整段旁白 + 干净背景 + 大字幕。"""
    from jy_wrapper import JyProject
    import pyJianYingDraft as draft

    name = "一万到一百万_优质版"
    project = JyProject(name, width=1080, height=1920, overwrite=True)

    # 视觉
    t_cursor = 0
    for item in timeline:
        if item["kind"] == "cover" or item["kind"] == "hook" or item["kind"] == "end":
            img = ASSETS / ("cover.png" if item["kind"] != "end" else "end.png")
            if not img.exists():
                make_cover(img)
        else:
            img = ASSETS / f"bg_{item['money']}.png"
        dur_us = int(item["dur"] * 1_000_000)
        project.add_media_safe(str(img), t_cursor, duration=dur_us, track_name="Video")
        if item["kind"] == "tier":
            project.add_text_simple(
                f"{item['money']}",
                start_time=t_cursor,
                duration=min(dur_us, 1_800_000),
                track_name="MoneyBadge",
                font_size=14.0,
                color_rgb=(1.0, 0.85, 0.3),
                clip_settings=draft.ClipSettings(transform_y=0.55),
            )
        t_cursor += dur_us + 180_000

    # 整轨旁白
    project.add_media_safe(str(narration), "0s", track_name="VoiceOver")

    # 字幕：按 timeline 文本粗拆
    # 用 add_narrated 会再次碎句；这里直接文本轨
    # 简化：把 hook/各档/ending 作为大字幕块
    t = timeline[0]["dur"]  # after cover
    for item in timeline[1:]:
        sents = split_sentences(item["text"])
        if not sents:
            t += item["dur"] + 0.18
            continue
        slot = item["dur"] / len(sents)
        for s in sents:
            project.add_text_simple(
                s,
                start_time=int(t * 1_000_000),
                duration=int(max(slot, 0.4) * 1_000_000),
                track_name="Subtitles",
                font_size=8.0,
                color_rgb=(1, 1, 1),
                clip_settings=draft.ClipSettings(transform_y=-0.72),
            )
            t += slot
        t += 0.18

    result = project.save()
    return result.get("draft_path", name)


async def main():
    score = score_script()
    print("[score]", score)
    if score["overall"] < 9:
        raise SystemExit("script < 9")

    print("[1/4] TTS + captions...")
    narration, ass, timeline = await build_audio_and_subs()
    (OUT / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    print("[2/4] visuals...")
    visual = build_visual_track(timeline)

    print("[3/4] mux final mp4...")
    final = mux_final(visual, narration, ass)
    print("[ok] final:", final, "size=", final.stat().st_size)

    print("[4/4] jianying draft...")
    try:
        draft_path = write_jianying_draft(timeline, narration)
        print("[ok] draft:", draft_path)
    except Exception as e:
        print("[warn] draft failed:", e)

    meta = {
        "final_mp4": str(final),
        "duration": probe_duration(final),
        "score": score,
        "fixes": [
            "去掉AI水印与背景叠字",
            "旁白按整段生成，不再碎成70句",
            "大号ASS字幕+金句高亮样式",
            "Ken Burns推镜+轻BGM",
            "直接产出可播放MP4",
        ],
    }
    (ROOT / "output" / "v2_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
