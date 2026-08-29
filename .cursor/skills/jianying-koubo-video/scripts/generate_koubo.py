# -*- coding: utf-8 -*-
"""
剪映口播成片主入口。

示例：
  python generate_koubo.py --script ../../examples/sample_script.txt --voice manbo --style meme
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tts_engine import synthesize  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def run(cmd: List[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"cmd failed\n{p.stderr[-2000:]}")


def probe(path: Path) -> float:
    return float(
        subprocess.check_output(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nk=1:nw=1", str(path)],
            text=True,
        ).strip()
    )


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def find_editor() -> Optional[Path]:
    env = os.getenv("JY_EDITOR_ROOT", "").strip()
    cands = []
    if env:
        cands.append(Path(env))
    for p in [
        SKILL_ROOT.parents[2] / "skills" / "jianying-editor",
        Path.cwd() / "skills" / "jianying-editor",
        Path.cwd() / ".cursor" / "skills" / "jianying-editor",
    ]:
        cands.append(p)
    for p in cands:
        if (p / "scripts" / "jy_wrapper.py").exists():
            return p.resolve()
    return None


def resolve_voice(voice_arg: str, voices_cfg: dict) -> dict:
    arg = voice_arg.strip()
    for v in voices_cfg["voices"]:
        if arg.lower() == v["alias"].lower() or arg == v["display"] or arg == v["speaker_id"]:
            return v
    # raw speaker id
    return {
        "alias": arg,
        "display": arg,
        "speaker_id": arg,
        "backend": "auto",
        "edge_fallback": "zh-CN-XiaoxiaoNeural",
    }


def resolve_style(style_arg: str, styles_cfg: dict) -> Tuple[str, dict]:
    key = style_arg.strip() or styles_cfg.get("default", "meme")
    styles = styles_cfg["styles"]
    if key not in styles:
        raise SystemExit(f"未知风格 {key}，可选: {', '.join(styles)}")
    return key, styles[key]


def split_paragraphs(text: str) -> List[str]:
    parts = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if parts:
        return parts
    # fallback: by sentence groups
    sents = [s.strip() for s in re.split(r"(?<=[。！？])", text) if s.strip()]
    chunks, buf = [], ""
    for s in sents:
        buf += s
        if len(buf) >= 40:
            chunks.append(buf)
            buf = ""
    if buf:
        chunks.append(buf)
    return chunks or [text.strip()]


def split_sents(text: str) -> List[str]:
    return [p.strip() for p in re.split(r"(?<=[。！？])", text) if p.strip()]


def paragraph_label(text: str, index: int) -> str:
    """从段落首句提取可读角标，避免永远显示「第N段」。"""
    head = text.strip().split("。")[0][:24]
    rules = [
        (r"一万版|生存系统", "一万·生存系统"),
        (r"十万版|选择系统", "十万·选择系统"),
        (r"一百万版|决策系统", "一百万·决策系统"),
        (r"反转", "反转"),
        (r"更扎心", "更扎心"),
        (r"^记住", "记住"),
        (r"操作系统|差的不是菜单", "开场"),
    ]
    for pat, lab in rules:
        if re.search(pat, text[:40]):
            return lab
    # 去掉过长标点，留短标题
    clean = re.sub(r"[：:，,].*$", "", head).strip()
    return clean[:10] if clean else f"第{index+1}段"


HIT_KEYWORDS = (
    "反认知",
    "一句话",
    "记住",
    "但是",
    "真正",
    "反转",
    "更扎心",
    "翻译一下",
    "但别飘",
    "钱没到位",
    "评论区",
)


def list_stock(stock_dir: Optional[Path]) -> List[Path]:
    if not stock_dir or not stock_dir.exists():
        return []
    # Windows 下 glob 大小写不敏感，*.png/*.PNG 会重复；用后缀集合去重
    exts = {".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp"}
    files = [
        p
        for p in stock_dir.iterdir()
        if p.is_file() and p.suffix.lower() in exts
    ]
    return sorted(files, key=lambda p: p.name.lower())


def font_file() -> str:
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ):
        if os.path.exists(p):
            return p.replace("\\", "/")
    return "Sans"


def make_color_bg(path: Path, w: int, h: int, color: str = "0x101018") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            FFMPEG,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={w}x{h}:d=3",
            "-frames:v",
            "1",
            str(path),
        ]
    )
    return path


def make_broll_clip(
    src: Path,
    dur: float,
    out: Path,
    label: str,
    style: dict,
    w: int,
    h: int,
) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    src_dur = probe(src) if src.suffix.lower() in {".mp4", ".mov"} else 3.0
    if src.suffix.lower() in {".mp4", ".mov", ".webm"}:
        inputs = ["-stream_loop", "-1", "-i", str(src)] if src_dur < dur + 0.3 else ["-i", str(src)]
    else:
        inputs = ["-loop", "1", "-i", str(src)]

    bri = style.get("brightness", -0.08)
    sat = style.get("saturation", 1.05)
    shade = style.get("bottom_shade", 0.55)
    # 不用 drawtext（Windows 路径冒号/中文易炸），角标交给 ASS/剪映文字轨
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,"
        f"crop={w}:{h},"
        f"eq=brightness={bri}:saturation={sat},"
        f"drawbox=x=0:y={int(h*0.72)}:w={w}:h={int(h*0.28)}:color=black@{shade}:t=fill,"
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
            str(style.get("crf", 18)),
            str(out),
        ]
    )
    return out


def write_ass(
    events: List[Tuple[float, float, str, str]],
    path: Path,
    style: dict,
    w: int,
    h: int,
    badges: Optional[List[Tuple[float, float, str]]] = None,
) -> Path:
    size = int(style.get("caption_size", 70))
    punch = style.get("punch_color", "&H0000F0FF")
    margin_v = max(100, int(h * 0.07))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Microsoft YaHei,{size},&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,6,0,2,55,55,{margin_v},1
Style: Hit,Microsoft YaHei,{size + 4},{punch},&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,7,0,2,55,55,{margin_v},1
Style: Badge,Microsoft YaHei,{max(42, size-18)},&H0000E5FF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,0,7,40,40,{max(70, int(h*0.04))},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def ts(t: float) -> str:
        return f"{int(t // 3600)}:{int((t % 3600) // 60):02d}:{t % 60:05.2f}"

    lines = [header]
    for st, et, text in badges or []:
        body = text.replace("{", "\\{").replace("}", "\\}")
        lines.append(f"Dialogue: 1,{ts(st)},{ts(et)},Badge,,0,0,0,,{body}\n")
    for st, et, text, stype in events:
        body = text.replace("{", "\\{").replace("}", "\\}")
        if len(body) > 16:
            cut = len(body) // 2
            for i in range(cut, min(cut + 6, len(body))):
                if body[i] in "，、 ":
                    cut = i + 1
                    break
            body = body[:cut].rstrip("，、 ") + r"\N" + body[cut:].lstrip("，、 ")
        lines.append(f"Dialogue: 0,{ts(st)},{ts(et)},{stype},,0,0,0,,{body}\n")
    path.write_text("".join(lines), encoding="utf-8-sig")
    return path


def write_jianying_draft(
    *,
    name: str,
    width: int,
    height: int,
    narration: Path,
    paragraphs: List[str],
    timeline: List[dict],
    work: Path,
    editor_root: Path,
    drafts_root: Optional[str],
) -> str:
    sys.path.insert(0, str(editor_root / "scripts"))
    from jy_wrapper import JyProject
    import pyJianYingDraft as draft

    kwargs = {"width": width, "height": height, "overwrite": True}
    if drafts_root:
        kwargs["drafts_root"] = drafts_root
    project = JyProject(name, **kwargs)

    # visual placeholders from timeline images/clips if exist
    for item in timeline:
        media = Path(item["visual"])
        start_us = int(item["start"] * 1_000_000)
        dur_us = int(item["dur"] * 1_000_000)
        project.add_media_safe(str(media), start_us, duration=dur_us, track_name="Video")
        project.add_text_simple(
            item.get("label", ""),
            start_time=start_us,
            duration=min(dur_us, 1_800_000),
            track_name="Badge",
            font_size=9.0,
            color_rgb=(1.0, 0.85, 0.3),
            clip_settings=draft.ClipSettings(transform_y=0.72),
        )

    project.add_media_safe(str(narration), "0s", track_name="VoiceOver")

    for item, para in zip(timeline, paragraphs):
        sents = split_sents(para)
        if not sents:
            continue
        slot = item["dur"] / len(sents)
        for idx, s in enumerate(sents):
            project.add_text_simple(
                s,
                start_time=int((item["start"] + idx * slot) * 1_000_000),
                duration=int(max(slot, 0.35) * 1_000_000),
                track_name="Subtitles",
                font_size=8.0,
                color_rgb=(1, 1, 1),
                clip_settings=draft.ClipSettings(transform_y=-0.72),
            )

    result = project.save()
    return result.get("draft_path", name)


def make_kinetic_card(path: Path, w: int, h: int, label: str, idx: int) -> Path:
    """多彩底板，减轻「同一灰底循环」的单调感。"""
    from PIL import Image, ImageDraw, ImageFont

    palettes = [
        ((12, 14, 28), (255, 214, 90)),
        ((28, 10, 16), (255, 90, 110)),
        ((8, 28, 26), (64, 230, 190)),
        ((18, 12, 40), (180, 140, 255)),
        ((10, 22, 40), (80, 180, 255)),
        ((36, 22, 8), (255, 180, 70)),
        ((30, 8, 24), (255, 90, 170)),
        ((8, 18, 12), (120, 255, 160)),
    ]
    base, accent = palettes[idx % len(palettes)]
    img = Image.new("RGB", (w, h), base)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        c = tuple(int(base[i] + (min(255, base[i] + 40) - base[i]) * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    cx, cy = w // 2, int(h * 0.32)
    for r, a in [(int(w * 0.55), 45), (int(w * 0.38), 70), (int(w * 0.22), 90)]:
        od.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*accent, a))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)
    font_path = next(
        (p for p in [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"] if os.path.exists(p)),
        None,
    )
    f1 = ImageFont.truetype(font_path, max(48, w // 16)) if font_path else ImageFont.load_default()
    f2 = ImageFont.truetype(font_path, max(36, w // 22)) if font_path else ImageFont.load_default()
    draw.text((w // 2, int(h * 0.30)), label[:12] or "口播", font=f1, fill=accent, anchor="mm")
    draw.text((w // 2, int(h * 0.40)), "AI 口播分镜", font=f2, fill=(230, 230, 235), anchor="mm")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=95)
    return path


def split_units(text: str, storyboard: str) -> List[str]:
    if storyboard == "paragraph":
        return split_paragraphs(text)
    if storyboard == "sentence":
        return split_sents(text)
    # smart: 句子级，但合并极短句，金句独立
    sents = split_sents(text)
    units: List[str] = []
    buf = ""
    for s in sents:
        if any(k in s for k in HIT_KEYWORDS) or len(s) >= 22:
            if buf:
                units.append(buf)
                buf = ""
            units.append(s)
        else:
            buf += s
            if len(buf) >= 28:
                units.append(buf)
                buf = ""
    if buf:
        units.append(buf)
    return units or split_paragraphs(text)


def pick_by_id(cfg: dict, key: str) -> dict:
    for opt in cfg["options"]:
        if opt["id"] == key:
            return opt
    raise SystemExit(f"未知选项 {key}，可选: {', '.join(o['id'] for o in cfg['options'])}")


async def build(args: argparse.Namespace) -> dict:
    styles_cfg = load_json(SKILL_ROOT / "config" / "styles.json")
    voices_cfg = load_json(SKILL_ROOT / "config" / "voices.json")
    visuals_cfg = load_json(SKILL_ROOT / "config" / "visuals.json")
    story_cfg = load_json(SKILL_ROOT / "config" / "storyboards.json")
    ratio_cfg = load_json(SKILL_ROOT / "config" / "ratios.json")

    visual = pick_by_id(visuals_cfg, args.visual or visuals_cfg["default"])
    storyboard_id = args.storyboard or story_cfg["default"]
    pick_by_id(story_cfg, storyboard_id)  # validate
    ratio = pick_by_id(ratio_cfg, args.ratio) if args.ratio else None

    # style: --style 优先；否则跟 visual.style_preset
    style_key = args.style or visual.get("style_preset") or styles_cfg.get("default", "meme")
    if visual.get("mode") == "manual_jianying_ai":
        raise SystemExit(
            "该画面选项对应剪映官方「AI文字成片+积分画风」，Agent 无法自动扣积分生成。\n"
            "请打开剪映 → AI文字成片，粘贴文案后自选画风；或改用 --visual kinetic / stock_local。"
        )
    style_key, style = resolve_style(style_key, styles_cfg)
    voice = resolve_voice(args.voice, voices_cfg)
    editor = find_editor()

    script_text = Path(args.script).read_text(encoding="utf-8").strip()
    if not script_text:
        raise SystemExit("文案为空")
    units = split_units(script_text, storyboard_id)

    work = Path(args.work_dir) if args.work_dir else Path.cwd() / "output" / "koubo_work"
    work.mkdir(parents=True, exist_ok=True)
    out_mp4 = Path(args.out) if args.out else Path.cwd() / "output" / "final_koubo.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    if ratio:
        w, h = int(ratio["width"]), int(ratio["height"])
    else:
        w, h = args.width, args.height

    stock = list_stock(Path(args.stock_dir) if args.stock_dir else None)
    mode = visual.get("mode") or style.get("mode", "broll")
    # kinetic 风格或无素材时强制多彩底板，避免单调灰片
    if mode in ("kinetic", "kinetic_color") or (mode == "broll" and not stock):
        mode = "kinetic_color"

    print(
        f"[cfg] visual={visual['id']} storyboard={storyboard_id} "
        f"voice={voice['display']} size={w}x{h} mode={mode} units={len(units)}"
    )

    audio_parts: List[Path] = []
    video_parts: List[Path] = []
    events: List[Tuple[float, float, str, str]] = []
    badges: List[Tuple[float, float, str]] = []
    timeline: List[dict] = []
    t = 0.0
    backends_used = set()

    solid = make_color_bg(work / "solid.png", w, h)

    for i, para in enumerate(units):
        label = paragraph_label(para, i)
        mp3 = work / f"a_{i:02d}.mp3"
        audio_path, used = await synthesize(
            para,
            mp3,
            speaker_id=voice["speaker_id"],
            backend=voice.get("backend", "auto") if args.voice_backend == "auto" else args.voice_backend,
            edge_fallback=voice.get("edge_fallback", "zh-CN-XiaoxiaoNeural"),
            editor_root=editor,
        )
        backends_used.add(used)
        if audio_path.suffix.lower() != ".mp3":
            mp3_norm = work / f"a_{i:02d}.mp3"
            run([FFMPEG, "-y", "-i", str(audio_path), "-c:a", "libmp3lame", "-q:a", "2", str(mp3_norm)])
            audio_path = mp3_norm
        dur = probe(audio_path)
        clip = work / f"v_{i:02d}.mp4"

        if mode == "kinetic_color":
            card = make_kinetic_card(work / f"card_{i:02d}.png", w, h, label, i)
            make_broll_clip(card, dur + 0.12, clip, label, style, w, h)
        elif mode == "draft":
            card = make_kinetic_card(work / f"card_{i:02d}.png", w, h, label, i)
            make_broll_clip(card, dur + 0.12, clip, label, style, w, h)
        else:
            src = stock[i % len(stock)] if stock else solid
            make_broll_clip(src, dur + 0.12, clip, label, style, w, h)

        # 每镜字幕：一镜可多句时再拆
        sents = split_sents(para) or [para]
        total = sum(len(s) for s in sents) or 1
        cur = t
        for s in sents:
            sd = dur * (len(s) / total)
            stype = "Hit" if any(k in s for k in HIT_KEYWORDS) else "Cap"
            events.append((cur, cur + max(sd, 0.35), s, stype))
            cur += sd

        badges.append((t, t + dur + 0.12, label))
        audio_parts.append(audio_path)
        video_parts.append(clip)
        timeline.append({"start": t, "dur": dur + 0.12, "label": label, "visual": str(clip)})
        t += dur + 0.12

        gap_a = work / f"ga_{i}.mp3"
        gap_v = work / f"gv_{i}.mp4"
        run([FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.08", "-q:a", "9", str(gap_a)])
        run(
            [
                FFMPEG,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c=black:s={w}x{h}:d=0.08",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(gap_v),
            ]
        )
        audio_parts.append(gap_a)
        video_parts.append(gap_v)
        t += 0.08

    # keep variable name for draft writer
    paragraphs = units

    # concat
    vlist = work / "v.txt"
    alist = work / "a.txt"
    vlist.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in video_parts), encoding="utf-8")
    alist.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in audio_parts), encoding="utf-8")
    raw_v = work / "visual.mp4"
    narration = work / "narration.mp3"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c", "copy", str(raw_v)])
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(alist), "-c:a", "libmp3lame", "-q:a", "2", str(narration)])

    meta: Dict[str, Any] = {
        "visual": visual["id"],
        "storyboard": storyboard_id,
        "style": style_key,
        "voice": voice,
        "backends_used": sorted(backends_used),
        "size": f"{w}x{h}",
        "units": len(units),
    }

    if mode != "draft":
        ass = write_ass(events, work / "captions.ass", style, w, h, badges=badges)
        ass_esc = ass.resolve().as_posix().replace(":", "\\:")
        run(
            [
                FFMPEG,
                "-y",
                "-i",
                str(raw_v),
                "-i",
                str(narration),
                "-filter_complex",
                f"[0:v]ass='{ass_esc}'[v]",
                "-map",
                "[v]",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-crf",
                str(style.get("crf", 18)),
                "-preset",
                "medium",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(out_mp4),
            ]
        )
        meta["mp4"] = str(out_mp4.resolve())
        meta["duration"] = probe(out_mp4)
        print("[ok] mp4:", out_mp4)

    if not args.no_draft:
        if not editor:
            print("[warn] skip draft: jianying-editor missing")
        else:
            try:
                draft_path = write_jianying_draft(
                    name=args.draft_name,
                    width=w,
                    height=h,
                    narration=narration,
                    paragraphs=paragraphs,
                    timeline=timeline,
                    work=work,
                    editor_root=editor,
                    drafts_root=args.drafts_root,
                )
                meta["draft"] = draft_path
                print("[ok] draft:", draft_path)
            except Exception as e:
                print("[warn] draft failed:", e)
                meta["draft_error"] = str(e)

    if "edge" in backends_used and voice.get("backend") == "sami":
        print("[warn] 请求的剪映音色未全部成功，已部分/全部回退 Edge TTS，听感可能与「曼波讲故事」不同。请确认已登录剪映。")

    meta_path = work / "meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def parse_args() -> argparse.Namespace:
    voices = load_json(SKILL_ROOT / "config" / "voices.json")
    styles = load_json(SKILL_ROOT / "config" / "styles.json")
    visuals = load_json(SKILL_ROOT / "config" / "visuals.json")
    stories = load_json(SKILL_ROOT / "config" / "storyboards.json")
    ratios = load_json(SKILL_ROOT / "config" / "ratios.json")
    p = argparse.ArgumentParser(description="剪映口播成片")
    p.add_argument("--script", default=None, help="UTF-8 文案文件（--list 时可省略）")
    p.add_argument("--list", action="store_true", help="列出画面/分镜/配音/比例后退出")
    p.add_argument(
        "--visual",
        default=visuals.get("default", "stock_local"),
        help=f"视频画面: {', '.join(o['id'] for o in visuals['options'])}",
    )
    p.add_argument(
        "--storyboard",
        default=stories.get("default", "smart"),
        help=f"分镜: {', '.join(o['id'] for o in stories['options'])}",
    )
    p.add_argument(
        "--ratio",
        default=ratios.get("default", "9:16"),
        help=f"比例: {', '.join(o['id'] for o in ratios['options'])}",
    )
    p.add_argument("--style", default=None, help=f"覆盖风格预设: {', '.join(styles['styles'])}")
    p.add_argument("--voice", default=voices.get("default", "manbo"), help="音色，默认 manbo=曼波讲故事")
    p.add_argument("--voice-backend", default="auto", choices=["auto", "sami", "edge"])
    p.add_argument("--width", type=int, default=1080, help="若未传 --ratio 则生效")
    p.add_argument("--height", type=int, default=1920, help="若未传 --ratio 则生效")
    p.add_argument("--stock-dir", default=None, help="本地 B-roll 目录")
    p.add_argument("--out", default=None, help="输出 MP4 路径")
    p.add_argument("--work-dir", default=None, help="中间文件目录")
    p.add_argument("--draft-name", default="口播成片")
    p.add_argument("--drafts-root", default=None, help="剪映草稿根目录")
    p.add_argument("--no-draft", action="store_true", help="不写剪映草稿")
    return p.parse_args()


def main() -> None:
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    args = parse_args()
    if args.list:
        import runpy

        runpy.run_path(str(Path(__file__).with_name("list_options.py")), run_name="__main__")
        return
    if not args.script:
        raise SystemExit("请提供 --script 文案文件，或使用 --list 查看选项")
    meta = asyncio.run(build(args))
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
