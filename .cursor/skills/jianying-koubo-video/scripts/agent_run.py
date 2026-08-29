# -*- coding: utf-8 -*-
"""
Agent 一键入口：环境自检/搭建 → 文案 → 剪映草稿 + 可选预览 MP4。

用法：
  # 仅搭建环境
  python agent_run.py --bootstrap

  # 已有文案 → 剪映草稿 + 本地预览
  python agent_run.py --script path/to.txt --draft-name 我的口播 --out output/final.mp4

  # 只要剪映草稿
  python agent_run.py --script path/to.txt --mode draft

  # 只要本地 MP4（generate_koubo）
  python agent_run.py --script path/to.txt --mode mp4 --out output/x.mp4
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"


def run(cmd: list[str], check: bool = True) -> int:
    print("+", " ".join(str(c) for c in cmd))
    p = subprocess.run(cmd)
    if check and p.returncode != 0:
        raise SystemExit(p.returncode)
    return p.returncode


def project_root() -> Path:
    cwd = Path.cwd().resolve()
    if (cwd / "output").exists() or (cwd / ".cursor").exists():
        return cwd
    return SKILL_ROOT.parents[2] if SKILL_ROOT.parents[2].exists() else cwd


def ensure_env(force_bootstrap: bool) -> None:
    check = [sys.executable, str(SCRIPTS / "setup_check.py")]
    rc = run(check, check=False)
    if rc == 0 and not force_bootstrap:
        return
    print("[..] setup_check failed or --bootstrap → bootstrap_env.py")
    run(
        [
            sys.executable,
            str(SCRIPTS / "bootstrap_env.py"),
            "--project-root",
            str(project_root()),
        ]
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Agent one-shot runner")
    ap.add_argument("--bootstrap", action="store_true", help="强制换机搭建")
    ap.add_argument("--script", default="", help="UTF-8 文案文件")
    ap.add_argument("--draft-name", default="口播成片")
    ap.add_argument("--out", default="", help="预览 MP4 输出路径")
    ap.add_argument(
        "--mode",
        choices=["both", "draft", "mp4"],
        default="both",
        help="both=剪映草稿+预览MP4；draft=仅草稿；mp4=仅本地合成",
    )
    ap.add_argument("--voice", default="manbo")
    ap.add_argument("--visual", default="kinetic")
    ap.add_argument("--storyboard", default="sentence")
    ap.add_argument("--ratio", default="9:16")
    ap.add_argument("--stills-dir", default="")
    ap.add_argument("--audio-dir", default="")
    ap.add_argument("--no-cloud", action="store_true")
    args = ap.parse_args()

    # 有本地分镜图时，预览 MP4 默认改用 stock_local，避免 kinetic 占位卡盖住素材
    if args.stills_dir and args.visual == "kinetic":
        args.visual = "stock_local"

    ensure_env(force_bootstrap=args.bootstrap)

    if args.bootstrap and not args.script:
        print("[OK] bootstrap only")
        return 0

    if not args.script:
        print("[FAIL] 需要 --script 文案文件（Agent 应先把提示词写成文案再调用）")
        return 2

    script = Path(args.script).resolve()
    if not script.exists():
        print(f"[FAIL] script not found: {script}")
        return 2

    root = project_root()
    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) TTS + preview mp4 via generate_koubo (also fills koubo_work/*.ogg)
    audio_dir = Path(args.audio_dir) if args.audio_dir else (out_dir / "koubo_work")
    mp4_out = Path(args.out) if args.out else (out_dir / f"{args.draft_name}.mp4")

    if args.mode in ("both", "mp4"):
        cmd = [
            sys.executable,
            str(SCRIPTS / "generate_koubo.py"),
            "--script",
            str(script),
            "--voice",
            args.voice,
            "--visual",
            args.visual,
            "--storyboard",
            args.storyboard,
            "--ratio",
            args.ratio,
            "--draft-name",
            f"{args.draft_name}_preview",
            "--out",
            str(mp4_out),
        ]
        if args.stills_dir:
            cmd += ["--stock-dir", args.stills_dir]
        run(cmd)

    # 2) 正式剪映脚本草稿（JyProject）
    if args.mode in ("both", "draft"):
        # prefer freshly generated oggs
        if not args.audio_dir and (out_dir / "koubo_work").exists():
            audio_dir = out_dir / "koubo_work"
        cmd = [
            sys.executable,
            str(SCRIPTS / "make_jy_draft.py"),
            "--script",
            str(script),
            "--draft-name",
            args.draft_name,
            "--voice",
            "ICL_zh_female_manbo_jianying" if args.voice == "manbo" else args.voice,
        ]
        if audio_dir.exists():
            cmd += ["--audio-dir", str(audio_dir)]
        if args.stills_dir:
            cmd += ["--stills-dir", args.stills_dir]
        if args.no_cloud:
            cmd.append("--no-cloud")
        run(cmd)

    print("\n=== DONE ===")
    print(f"script: {script}")
    if args.mode in ("both", "mp4"):
        print(f"mp4: {mp4_out} exists={mp4_out.exists()}")
    if args.mode in ("both", "draft"):
        print(f"jianying draft name: {args.draft_name}")
        print("请重启剪映或切换草稿后打开；11.x 请手动导出。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
