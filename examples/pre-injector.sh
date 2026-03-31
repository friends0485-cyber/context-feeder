#!/bin/bash
# Example: Pre-Tool Injector — inject tool-specific rules before tool execution
# Hook: PreToolUse (matcher: "Edit|Write")
# Injects relevant rules right before Claude edits or writes files

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CONTEXTS_DIR="$ROOT_DIR/contexts"

# Read tool_name from stdin JSON
STDIN_DATA=""
if read -t 2 -r STDIN_DATA; then
  while read -t 0.1 -r line; do
    STDIN_DATA="$STDIN_DATA$line"
  done
fi

TOOL_NAME=""
if [ -n "$STDIN_DATA" ]; then
  TOOL_NAME=$(echo "$STDIN_DATA" | python3 -c "
import json,sys
try:
    d=json.loads(sys.stdin.read().strip())
    print(d.get('tool_name',''))
except:
    print('')
" 2>/dev/null)
fi

# Inject tool-specific context
case "$TOOL_NAME" in
  Edit|Write)
    echo "Reminder: Follow project coding standards. Run tests after changes."
    ;;
  Bash)
    echo "Reminder: Avoid destructive commands. Always confirm before rm -rf."
    ;;
esac
