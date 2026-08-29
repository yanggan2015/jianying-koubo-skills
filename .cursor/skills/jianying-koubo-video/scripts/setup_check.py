# -*- coding: utf-8 -*-
"""环境自检：换机后先跑这个。"""

from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]


def ok(msg: str) -> None:
    print(f"[OK] {msg}")


def bad(msg: str) -> None:
    print(f"[FAIL] {msg}")


def warn(msg: str) -> None:
    print(f"[WARN] {msg}")


def find_editor() -> Path | None:
    env = os.getenv("JY_EDITOR_ROOT", "").strip()
    cands = []
    if env:
        cands.append(Path(env))
    here = SKILL_ROOT
    for p in [
        here.parents[2] / "skills" / "jianying-editor",
        here.parents[1] / "jianying-editor",
        Path.cwd() / "skills" / "jianying-editor",
        Path.cwd() / ".cursor" / "skills" / "jianying-editor",
    ]:
        cands.append(p)
    for p in cands:
        if (p / "scripts" / "jy_wrapper.py").exists():
            return p
    return None


def main() -> int:
    failed = 0
    print("Skill root:", SKILL_ROOT)

    if sys.version_info < (3, 10):
        bad(f"Python>=3.10 required, got {sys.version}")
        failed += 1
    else:
        ok(f"Python {sys.version.split()[0]}")

    for exe in ("ffmpeg", "ffprobe"):
        path = shutil.which(exe)
        if path:
            ok(f"{exe}: {path}")
        else:
            bad(f"{exe} not in PATH")
            failed += 1

    for mod in ("edge_tts", "PIL"):
        try:
            importlib.import_module(mod if mod != "PIL" else "PIL")
            ok(f"import {mod}")
        except Exception as e:
            bad(f"import {mod}: {e}")
            failed += 1

    editor = find_editor()
    if editor:
        ok(f"jianying-editor: {editor}")
    else:
        bad("jianying-editor not found (set JY_EDITOR_ROOT or clone into skills/jianying-editor)")
        failed += 1

    draft = Path(os.environ.get("LOCALAPPDATA", "")) / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
    if draft.exists():
        ok(f"drafts root: {draft}")
    else:
        warn(f"default drafts root missing: {draft} (open Jianying once, or pass --drafts-root)")

    for f in (
        "config/styles.json",
        "config/voices.json",
        "scripts/generate_koubo.py",
        "scripts/make_jy_draft.py",
        "scripts/agent_run.py",
        "scripts/bootstrap_env.py",
        "scripts/score_script.py",
    ):
        p = SKILL_ROOT / f
        if p.exists():
            ok(f"file {f}")
        else:
            bad(f"missing {f}")
            failed += 1

    print("-" * 40)
    if failed:
        print(f"Result: {failed} failure(s). See SETUP.md")
        return 1
    print("Result: all critical checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
