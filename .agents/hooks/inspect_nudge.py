#!/usr/bin/env python3
"""Once-per-session PostToolUse hook reminding AI agents to inspect generated sprites.

Reads hook JSON from stdin (expects optional `session_id`) and emits a single
concise reminder per session so agents do not treat `exit code 0` as visual QA.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

REMINDER = (
    "PixelAI-Tools reminder: exit code 0 only confirms rendering succeeded. "
    "Always inspect generated PNG/GIF outputs at 1x native and 4x zoom "
    "(`pixelai inspect <file> --ascii --ruler ruler.png`) or run a blind A/B check "
    "(`pixelai ab compare <old.png> <new.png> -o ab.png --blind`) before approving."
)


def main() -> int:
    raw = sys.stdin.read().strip()
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        payload = {}

    session_id = str(payload.get("session_id") or os.environ.get("PIXELAI_SESSION_ID") or "default")
    state_dir = Path(tempfile.gettempdir()) / "pixelai-tools-hooks"
    marker = state_dir / f"{session_id}.nudged"

    if marker.exists():
        return 0

    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        marker.write_text(str(time.time()), encoding="utf-8")
    except OSError:
        pass

    print(
        json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": REMINDER,
            }
        })
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
