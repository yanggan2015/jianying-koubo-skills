# -*- coding: utf-8 -*-
"""TTS：优先剪映 SAMI（曼波等），失败回退 Edge。"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Optional, Tuple


def _ensure_editor_path(editor_root: Path) -> None:
    scripts = editor_root / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))


async def synthesize(
    text: str,
    out_path: Path,
    *,
    speaker_id: str,
    backend: str,
    edge_fallback: str,
    editor_root: Optional[Path] = None,
) -> Tuple[Path, str]:
    """
    returns (audio_path, backend_used)
    backend: sami | edge | auto
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if backend in ("sami", "auto") and editor_root and editor_root.exists():
        _ensure_editor_path(editor_root)
        try:
            from universal_tts import generate_voice_with_meta

            path, used = await generate_voice_with_meta(
                text,
                str(out_path.with_suffix(".ogg")),
                speaker_id,
                backend="sami" if backend == "sami" else None,
                allow_fallback=(backend == "auto"),
                sami_retries=2,
            )
            if path:
                return Path(path), used or "sami"
        except Exception as e:
            print(f"[tts] SAMI failed: {e}")

    # Edge fallback
    import edge_tts

    mp3 = out_path if out_path.suffix.lower() == ".mp3" else out_path.with_suffix(".mp3")
    voice = edge_fallback or "zh-CN-XiaoxiaoNeural"
    if backend == "edge":
        # speaker_id itself may be an edge voice name
        if speaker_id.startswith("zh-CN-") or speaker_id.startswith("en-"):
            voice = speaker_id
    await edge_tts.Communicate(text, voice, rate="+5%").save(str(mp3))
    return mp3, "edge"
