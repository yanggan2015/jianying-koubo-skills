# -*- coding: utf-8 -*-
"""
一键换机搭建：新电脑上由 Agent 先跑本脚本，再生成视频。

用法（在项目根或任意目录）：
  python <SKILL_ROOT>/scripts/bootstrap_env.py
  python <SKILL_ROOT>/scripts/bootstrap_env.py --project-root C:\\path\\to\\project
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

SKILL_ROOT = Path(__file__).resolve().parents[1]
EDITOR_ZIP = (
    "https://github.com/luoluoluo22/jianying-editor-skill/archive/refs/heads/main.zip"
)


def run(cmd: list[str], check: bool = True) -> int:
    print("+", " ".join(cmd))
    p = subprocess.run(cmd)
    if check and p.returncode != 0:
        raise SystemExit(p.returncode)
    return p.returncode


def ensure_python() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit(f"需要 Python>=3.10，当前 {sys.version}")
    print(f"[OK] Python {sys.version.split()[0]}")


def ensure_ffmpeg() -> None:
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        print("[OK] ffmpeg/ffprobe already in PATH")
        return
    if sys.platform.startswith("win") and shutil.which("winget"):
        print("[..] installing FFmpeg via winget")
        run(
            [
                "winget",
                "install",
                "--id",
                "Gyan.FFmpeg",
                "-e",
                "--accept-package-agreements",
                "--accept-source-agreements",
                "--disable-interactivity",
            ],
            check=False,
        )
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("[FAIL] 请安装 FFmpeg 并加入 PATH 后重开终端")
        raise SystemExit(2)
    print("[OK] ffmpeg ready")


def resolve_project_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    # prefer cwd if it looks like a project, else skill's project (parents[2] for .cursor/skills/x)
    cwd = Path.cwd().resolve()
    if (cwd / ".cursor").exists() or (cwd / "skills").exists():
        return cwd
    # SKILL_ROOT = project/.cursor/skills/jianying-koubo-video
    maybe = SKILL_ROOT.parents[2]
    if maybe.exists():
        return maybe
    return cwd


def ensure_jianying_editor(project_root: Path) -> Path:
    env = os.getenv("JY_EDITOR_ROOT", "").strip()
    if env and (Path(env) / "scripts" / "jy_wrapper.py").exists():
        print(f"[OK] JY_EDITOR_ROOT={env}")
        return Path(env)

    target = project_root / "skills" / "jianying-editor"
    if (target / "scripts" / "jy_wrapper.py").exists():
        print(f"[OK] jianying-editor exists: {target}")
        return target

    print("[..] downloading jianying-editor-skill zip …")
    target.parent.mkdir(parents=True, exist_ok=True)
    zpath = project_root / "skills" / "_jianying-editor.zip"
    urlretrieve(EDITOR_ZIP, zpath)
    extract_to = project_root / "skills" / "_jy_extract"
    if extract_to.exists():
        shutil.rmtree(extract_to, ignore_errors=True)
    with zipfile.ZipFile(zpath, "r") as zf:
        zf.extractall(extract_to)
    # github zip root: jianying-editor-skill-main
    roots = [p for p in extract_to.iterdir() if p.is_dir()]
    if not roots:
        raise SystemExit("zip 解压失败")
    if target.exists():
        shutil.rmtree(target)
    shutil.move(str(roots[0]), str(target))
    shutil.rmtree(extract_to, ignore_errors=True)
    zpath.unlink(missing_ok=True)
    if not (target / "scripts" / "jy_wrapper.py").exists():
        raise SystemExit(f"安装失败: {target}")
    print(f"[OK] installed jianying-editor → {target}")
    return target


def pip_install(reqs: Path) -> None:
    if not reqs.exists():
        print(f"[WARN] missing {reqs}")
        return
    run([sys.executable, "-m", "pip", "install", "-r", str(reqs), "-q"])


def main() -> int:
    ap = argparse.ArgumentParser(description="Bootstrap jianying-koubo-video env")
    ap.add_argument("--project-root", default="")
    ap.add_argument("--skip-ffmpeg", action="store_true")
    ap.add_argument("--skip-playwright", action="store_true")
    args = ap.parse_args()

    ensure_python()
    project_root = resolve_project_root(args.project_root or None)
    print("Project root:", project_root)
    print("Skill root:", SKILL_ROOT)

    (project_root / "output").mkdir(parents=True, exist_ok=True)
    (project_root / "skills").mkdir(parents=True, exist_ok=True)

    if not args.skip_ffmpeg:
        ensure_ffmpeg()

    editor = ensure_jianying_editor(project_root)
    os.environ["JY_EDITOR_ROOT"] = str(editor)

    print("[..] pip install skill + editor requirements")
    pip_install(SKILL_ROOT / "requirements.txt")
    pip_install(editor / "requirements.txt")

    if not args.skip_playwright:
        try:
            import playwright  # noqa: F401

            run([sys.executable, "-m", "playwright", "install", "chromium"], check=False)
        except Exception as e:
            print("[WARN] playwright:", e)

    # draft dir hint
    draft = (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "JianyingPro"
        / "User Data"
        / "Projects"
        / "com.lveditor.draft"
    )
    if draft.exists():
        print(f"[OK] Jianying drafts: {draft}")
    else:
        print(
            "[WARN] 剪映草稿目录不存在。请安装并打开「剪映专业版」登录一次后再生成。"
        )

    print("[..] running setup_check.py")
    rc = run([sys.executable, str(SKILL_ROOT / "scripts" / "setup_check.py")], check=False)
    if rc == 0:
        print("\nBootstrap DONE. Next: python scripts/agent_run.py --script <文案.txt>")
    else:
        print("\nBootstrap finished with warnings/failures — see SETUP.md")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
