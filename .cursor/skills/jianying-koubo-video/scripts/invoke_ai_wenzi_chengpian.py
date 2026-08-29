# -*- coding: utf-8 -*-
"""
[已弃用] 键鼠/OCR 方案。按产品要求改走后台 HTTP。

请改用：
  scripts/jy_text_to_video_api.py
  docs/backend-api.md
"""
import sys

print(
    "[DEPRECATED] 已停用键鼠控制。请使用 jy_text_to_video_api.py（见 docs/backend-api.md）",
    file=sys.stderr,
)
sys.exit(2)
