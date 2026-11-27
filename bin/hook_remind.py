#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PostToolUse hook: remind the agent to snapshot after audio config changes.

Reads hook JSON from stdin (Claude/Qoder compatible shape). Prints a reminder
to stdout when an audio config file was written or edited. Exits 0 always so
it never blocks the user's workflow.
"""

import json
import sys


def extract_path(payload):
    tool_input = payload.get("tool_input") or {}
    if isinstance(tool_input, dict):
        for key in ("file_path", "path", "notebook_path"):
            if key in tool_input:
                return str(tool_input[key])
    return ""


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}
    path = extract_path(payload).replace("\\", "/").lower()

    watched = ("audio-manifest.json", "atmosphere-spec", "score-spec.json")
    if any(word in path for word in watched):
        print(
            "[score-director] 检测到配乐配置被修改。请调用 MCP 工具 snapshot "
            "保存一个版本快照，改坏了可以用 rollback 回退。"
        )
    sys.exit(0)


if __name__ == "__main__":
    main()
