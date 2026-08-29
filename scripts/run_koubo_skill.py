# -*- coding: utf-8 -*-
"""兼容入口：转发到 skill 内 make_jy_draft / agent_run。"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".cursor" / "skills" / "jianying-koubo-video"
TARGET = SKILL / "scripts" / "agent_run.py"
if not TARGET.exists():
    raise SystemExit(f"missing {TARGET}")
sys.argv[0] = str(TARGET)
runpy.run_path(str(TARGET), run_name="__main__")
