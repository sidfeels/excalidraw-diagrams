#!/usr/bin/env bash
# PostToolUse hook: auto-render .excalidraw files to PNG after Write/Edit.
# Zero external deps (python3 parses the hook JSON, not jq). Never blocks, always exits 0.

# Read the hook payload from stdin.
payload="$(cat)"

# Extract .tool_input.file_path via python3 (stdlib json only).
file_path="$(printf '%s' "$payload" | python3 -c 'import sys, json
try:
    print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
except Exception:
    pass' 2>/dev/null)"

# Only act on .excalidraw files when uv is available.
case "$file_path" in
  *.excalidraw)
    if command -v uv >/dev/null 2>&1 && [ -f "$file_path" ]; then
      # Background it so the hook returns immediately.
      uv run --python 3.12 "$CLAUDE_PLUGIN_ROOT/skills/excalidraw/scripts/excal.py" render "$file_path" >/dev/null 2>&1 &
    fi
    ;;
esac

exit 0
