# -*- coding: utf-8 -*-
"""生成竖屏图文成片背景卡（1080x1920）"""

from __future__ import annotations

import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from script_how_to_live import SEGMENTS, TITLE  # noqa: E402

OUT_DIR = os.path.join(ROOT, "assets", "backgrounds")
W, H = 1080, 1920


def _font(size: int):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_card(money: str, label: str, base, accent, path: str, subtitle: str = ""):
    img = Image.new("RGB", (W, H), base)
    draw = ImageDraw.Draw(img)
    # vertical gradient wash
    for y in range(H):
        t = y / H
        c = _lerp(base, tuple(min(255, int(x + 28)) for x in base), t * 0.55)
        draw.line([(0, y), (W, y)], fill=c)

    # soft accent orb
    orb = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    for r in range(420, 40, -8):
        alpha = int(28 * (1 - r / 420))
        od.ellipse(
            [W // 2 - r, int(H * 0.28) - r, W // 2 + r, int(H * 0.28) + r],
            fill=(*accent, alpha),
        )
    img = Image.alpha_composite(img.convert("RGBA"), orb).convert("RGB")
    draw = ImageDraw.Draw(img)

    # decorative dots
    for i in range(40):
        x = int((math.sin(i * 1.7) * 0.5 + 0.5) * W)
        y = int((math.cos(i * 1.3) * 0.5 + 0.5) * H)
        draw.ellipse([x, y, x + 4, y + 4], fill=accent)

    title_font = _font(42)
    money_font = _font(168)
    label_font = _font(64)
    tip_font = _font(36)

    draw.text((W // 2, 180), "物种进化档位", font=title_font, fill=(220, 220, 230), anchor="mm")
    draw.text((W // 2, 520), money, font=money_font, fill=accent, anchor="mm")
    draw.text((W // 2, 720), f"如何活一年 · {label}", font=label_font, fill=(245, 245, 250), anchor="mm")
    if subtitle:
        draw.text((W // 2, 860), subtitle, font=tip_font, fill=(190, 195, 210), anchor="mm")

    # bottom bar
    draw.rounded_rectangle([80, 1680, W - 80, 1780], radius=28, outline=accent, width=3)
    draw.text((W // 2, 1730), "口播图文成片 · AI 自动草稿", font=tip_font, fill=(210, 210, 220), anchor="mm")

    img.save(path, quality=95)
    return path


def make_cover(path: str):
    base = (10, 12, 20)
    accent = (255, 214, 90)
    img = Image.new("RGB", (W, H), base)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = _lerp(base, (40, 20, 60), t)
        draw.line([(0, y), (W, y)], fill=c)
    draw.text((W // 2, 520), TITLE, font=_font(58), fill=(255, 255, 255), anchor="mm")
    draw.text((W // 2, 700), "幽默 · 反认知 · 有用", font=_font(44), fill=accent, anchor="mm")
    draw.text((W // 2, 980), "1万 / 2万 / 5万 / 10万\n20万 / 50万 / 100万", font=_font(48), fill=(230, 230, 240), anchor="mm", align="center")
    img.save(path, quality=95)
    return path


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    paths = {"cover": make_cover(os.path.join(OUT_DIR, "cover.png"))}
    for seg in SEGMENTS:
        key = seg["money"]
        paths[key] = make_card(
            seg["money"],
            seg["label"],
            seg["color"],
            seg["accent"],
            os.path.join(OUT_DIR, f"bg_{key}.png"),
            subtitle="反认知生存说明书",
        )
    print("generated", len(paths), "images ->", OUT_DIR)
    for k, v in paths.items():
        print(k, v)


if __name__ == "__main__":
    main()
