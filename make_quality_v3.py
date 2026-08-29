# -*- coding: utf-8 -*-
"""
V3：竖屏动态图文成片
- HTML/CSS 场景动效（每档位独立视觉语言）
- Playwright 录屏 1080x1920
- 整段旁白 + 大字幕 + 轻BGM（可关）
产出：output/final_koubo_v3.mp4
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from script_how_to_live import ENDING, HOOK, SEGMENTS, TITLE, score_script  # noqa: E402

OUT = ROOT / "output" / "v3"
HTML_DIR = OUT / "html"
CLIPS = OUT / "clips"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"fail: {' '.join(cmd[:6])}...\n{p.stderr[-2500:]}")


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
    await edge_tts.Communicate(text, "zh-CN-YunxiNeural", rate="+6%").save(str(path))
    return path


SCENE_META = {
    "hook": {
        "money": "HOOK",
        "label": "物种分化开始",
        "accent": "#FFD65A",
        "bg1": "#07090F",
        "bg2": "#1A1030",
        "icons": "🧬 💸 ⬆️ 🧠",
        "hint": "一万到一百万",
    },
    "1万": {
        "label": "待机生物",
        "accent": "#FF5A5A",
        "bg1": "#0B0B10",
        "bg2": "#2A1018",
        "icons": "🛏️ 🍜 🔌 💤",
        "hint": "没死 = 活着？",
    },
    "2万": {
        "label": "省电模式",
        "accent": "#FFA040",
        "bg1": "#0B1220",
        "bg2": "#1E2A18",
        "icons": "🥡 💡 📱 🌫️",
        "hint": "幻觉很贵",
    },
    "5万": {
        "label": "新手村毕业",
        "accent": "#40DCB4",
        "bg1": "#071820",
        "bg2": "#0E2E2A",
        "icons": "🦷 🛏️ 🚇 ✅",
        "hint": "拒绝权入场",
    },
    "10万": {
        "label": "假装中产",
        "accent": "#B48CFF",
        "bg1": "#120B22",
        "bg2": "#2A1848",
        "icons": "☕ 🎭 🛍️ 🧱",
        "hint": "边界感 > 消费力",
    },
    "20万": {
        "label": "有氧生活",
        "accent": "#40B4FF",
        "bg1": "#061422",
        "bg2": "#0C2A48",
        "icons": "🏋️ 📚 ✈️ 📈",
        "hint": "长期主义门票",
    },
    "50万": {
        "label": "选项动物",
        "accent": "#FFC850",
        "bg1": "#1A1408",
        "bg2": "#3A2810",
        "icons": "🧠 ⏱️ 🎯 ✂️",
        "hint": "少做垃圾决策",
    },
    "100万": {
        "label": "规则玩家",
        "accent": "#FF5AA0",
        "bg1": "#1A0812",
        "bg2": "#3A1028",
        "icons": "🕹️ 🚪 💎 🚫",
        "hint": "说不的能力",
    },
    "end": {
        "money": "END",
        "label": "下期预告",
        "accent": "#FFD65A",
        "bg1": "#07090F",
        "bg2": "#1A1030",
        "icons": "👀 🔔 💬",
        "hint": "自由 or 仓鼠",
    },
}


def html_scene(key: str, duration: float, subtitle_lines: list[str]) -> str:
    meta = SCENE_META[key]
    money = meta.get("money") or key
    # staggered caption display hints via data attrs
    caps = "".join(
        f'<div class="cap" style="animation-delay:{0.4 + i * max((duration - 1.2) / max(len(subtitle_lines), 1), 0.8):.2f}s">{line}</div>'
        for i, line in enumerate(subtitle_lines[:4])
    )
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
html,body{{margin:0;width:1080px;height:1920px;overflow:hidden;font-family:"Microsoft YaHei","PingFang SC",sans-serif;background:#000;}}
.stage{{position:relative;width:1080px;height:1920px;background:radial-gradient(1200px 900px at 50% 28%, {meta['bg2']} 0%, {meta['bg1']} 55%, #000 100%);}}
.orb{{position:absolute;width:720px;height:720px;left:180px;top:220px;border-radius:50%;
background:radial-gradient(circle,{meta['accent']}55 0%, transparent 70%);filter:blur(8px);
animation:pulse {max(duration/3,1.5):.1f}s ease-in-out infinite alternate;}}
@keyframes pulse{{from{{transform:scale(.92);opacity:.55}}to{{transform:scale(1.08);opacity:.95}}}}
.ring{{position:absolute;left:140px;top:180px;width:800px;height:800px;border-radius:50%;
border:2px solid {meta['accent']}33;animation:spin {max(duration,8):.1f}s linear infinite;}}
.ring2{{position:absolute;left:220px;top:260px;width:640px;height:640px;border-radius:50%;
border:1px dashed {meta['accent']}55;animation:spin {max(duration*1.3,10):.1f}s linear infinite reverse;}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
.money{{position:absolute;top:420px;width:100%;text-align:center;font-size:200px;font-weight:900;color:{meta['accent']};
letter-spacing:2px;text-shadow:0 0 40px {meta['accent']}88;animation:pop .7s cubic-bezier(.2,1.4,.3,1) both;}}
@keyframes pop{{from{{transform:scale(.6);opacity:0}}to{{transform:scale(1);opacity:1}}}}
.label{{position:absolute;top:680px;width:100%;text-align:center;font-size:54px;color:#fff;font-weight:700;}}
.hint{{position:absolute;top:780px;width:100%;text-align:center;font-size:36px;color:{meta['accent']};opacity:.95}}
.icons{{position:absolute;top:920px;width:100%;text-align:center;font-size:64px;letter-spacing:18px;
animation:float 2.4s ease-in-out infinite alternate;}}
@keyframes float{{from{{transform:translateY(0)}}to{{transform:translateY(-18px)}}}}
.caps{{position:absolute;left:70px;right:70px;bottom:260px;}}
.cap{{opacity:0;transform:translateY(24px);background:rgba(0,0,0,.45);backdrop-filter:blur(6px);
border-left:6px solid {meta['accent']};padding:18px 22px;margin:14px 0;border-radius:14px;
color:#fff;font-size:40px;line-height:1.45;font-weight:700;
animation:in .55s ease forwards;}}
@keyframes in{{to{{opacity:1;transform:translateY(0)}}}}
.bar{{position:absolute;left:90px;right:90px;bottom:120px;height:8px;background:#ffffff22;border-radius:8px;overflow:hidden}}
.bar>i{{display:block;height:100%;width:0;background:{meta['accent']};animation:bar {duration:.2f}s linear forwards}}
@keyframes bar{{to{{width:100%}}}}
.badge{{position:absolute;top:120px;left:0;right:0;text-align:center;color:#ffffff99;font-size:28px;letter-spacing:6px}}
</style></head>
<body>
<div class="stage">
  <div class="orb"></div><div class="ring"></div><div class="ring2"></div>
  <div class="badge">活一年物种图鉴</div>
  <div class="money">{money if money not in ("HOOK","END") else ("START" if money=="HOOK" else "NEXT")}</div>
  <div class="label">{meta['label']}</div>
  <div class="hint">{meta['hint']}</div>
  <div class="icons">{meta['icons']}</div>
  <div class="caps">{caps}</div>
  <div class="bar"><i></i></div>
</div>
<script>
setTimeout(()=>{{window.animationFinished=true}}, {int(duration * 1000)});
</script>
</body></html>"""


async def record_html(html_path: Path, out_mp4: Path, duration: float) -> Path:
    from playwright.async_api import async_playwright

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_mp4.parent / f"_rec_{out_mp4.stem}"
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1080, "height": 1920},
            record_video_dir=str(tmp),
            record_video_size={"width": 1080, "height": 1920},
        )
        page = await context.new_page()
        await page.goto(html_path.resolve().as_uri())
        await page.wait_for_timeout(int(duration * 1000) + 400)
        await context.close()
        await browser.close()

    webs = list(tmp.glob("*.webm"))
    if not webs:
        raise RuntimeError(f"no webm recorded for {html_path}")
    webm = webs[0]
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(webm),
            "-vf",
            f"scale=1080:1920,fps=30,trim=duration={duration:.3f},setpts=PTS-STARTPTS",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            str(out_mp4),
        ]
    )
    shutil.rmtree(tmp, ignore_errors=True)
    return out_mp4


def split_sents(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[。！？])", text) if p.strip()]


def escape_ass(s: str) -> str:
    return s.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")


def write_ass(events, path: Path) -> Path:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Microsoft YaHei,64,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,0,2,50,50,160,1
Style: Hit,Microsoft YaHei,68,&H0000E5FF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,0,2,50,50,160,1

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
        # 底部字幕（画面里已有场景字，这里做强化可读）
        body = escape_ass(text)
        if len(body) > 16:
            mid = len(body) // 2
            # break near middle punctuation if any
            cut = mid
            for i in range(mid, min(mid + 8, len(body))):
                if body[i] in "，、 ":
                    cut = i + 1
                    break
            body = body[:cut] + r"\N" + body[cut:]
        lines.append(f"Dialogue: 0,{ts(st)},{ts(et)},{style},,0,0,0,,{body}\n")
    path.write_text("".join(lines), encoding="utf-8-sig")
    return path


async def main():
    score = score_script()
    print("[score]", score["overall"])
    OUT.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    CLIPS.mkdir(parents=True, exist_ok=True)

    blocks = [("hook", HOOK)]
    for seg in SEGMENTS:
        blocks.append((seg["money"], "".join(seg["lines"])))
    blocks.append(("end", ENDING))

    audio_files = []
    video_files = []
    events = []
    t = 0.0
    timeline = []

    # 0.8s cold open
    open_html = HTML_DIR / "open.html"
    open_html.write_text(
        html_scene("hook", 1.2, ["同样活一年", "差的是物种等级"]),
        encoding="utf-8",
    )
    open_clip = CLIPS / "open.mp4"
    await record_html(open_html, open_clip, 1.2)
    video_files.append(open_clip)
    silence = OUT / "silence.mp3"
    run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "1.2", "-q:a", "9", str(silence)])
    audio_files.append(silence)
    t = 1.2

    for i, (key, text) in enumerate(blocks):
        print(f"[scene] {key}")
        mp3 = OUT / f"a_{i:02d}.mp3"
        await tts(text, mp3)
        dur = probe(mp3)
        # pad visual slightly longer than audio for breathing room
        vdur = dur + 0.25
        sents = split_sents(text)
        html = HTML_DIR / f"{i:02d}_{key}.html"
        html.write_text(html_scene(key, vdur, sents[:4]), encoding="utf-8")
        clip = CLIPS / f"{i:02d}_{key}.mp4"
        await record_html(html, clip, vdur)

        # caption timing
        total_c = sum(len(s) for s in sents) or 1
        cursor = t
        for s in sents:
            sd = dur * (len(s) / total_c)
            style = "Hit" if any(k in s for k in ("反认知", "一句话", "记住", "但如果你", "真正贵")) else "Cap"
            events.append((cursor, cursor + max(sd, 0.4), s, style))
            cursor += sd

        audio_files.append(mp3)
        video_files.append(clip)
        # micro gap
        gap_a = OUT / f"gap_a_{i}.mp3"
        run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.12", "-q:a", "9", str(gap_a)])
        audio_files.append(gap_a)
        gap_v = CLIPS / f"gap_v_{i}.mp4"
        # freeze last frame-ish: black short
        run(
            [
                FFMPEG,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=1080x1920:d=0.12",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(gap_v),
            ]
        )
        video_files.append(gap_v)

        timeline.append({"key": key, "start": t, "dur": dur})
        t += vdur + 0.12

    # concat
    vlist = OUT / "v.txt"
    alist = OUT / "a.txt"
    vlist.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in video_files), encoding="utf-8")
    alist.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in audio_files), encoding="utf-8")
    raw_v = OUT / "visual.mp4"
    raw_a = OUT / "narration.mp3"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c", "copy", str(raw_v)])
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(alist), "-c:a", "libmp3lame", "-q:a", "2", str(raw_a)])

    ass = OUT / "captions.ass"
    write_ass(events, ass)
    ass_esc = str(ass).replace("\\", "/").replace(":", "\\:")

    final = ROOT / "output" / "final_koubo_v3.mp4"
    # 无刺耳合成BGM：只保留清晰旁白；画面动效已经够满
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(raw_v),
            "-i",
            str(raw_a),
            "-filter_complex",
            f"[0:v]scale=1080:1920,setsar=1,ass='{ass_esc}'[v]",
            "-map",
            "[v]",
            "-map",
            "1:a",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "17",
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

    meta = {
        "final": str(final),
        "duration": probe(final),
        "size": final.stat().st_size,
        "score": score,
        "timeline": timeline,
    }
    (ROOT / "output" / "v3_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
