#!/bin/bash
# Example: Heart Injector — periodic re-injection based on time
# Hook: UserPromptSubmit
# Re-injects core context every 2 hours to prevent context decay

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
STATE_DIR="$ROOT_DIR/engine/.state"
mkdir -p "$STATE_DIR"

HEART_INTERVAL=7200  # 2 hours in seconds
LAST_FILE="$STATE_DIR/.last_heart_inject"

NOW=$(date +%s)
NEED_INJECT=0

if [ -f "$LAST_FILE" ]; then
  LAST_TS=$(cat "$LAST_FILE")
  DIFF=$(( NOW - LAST_TS ))
  if [ "$DIFF" -ge "$HEART_INTERVAL" ]; then
    NEED_INJECT=1
  fi
else
  NEED_INJECT=1
fi

if [ "$NEED_INJECT" -eq 1 ]; then
  echo "=== Context refresh (${HEART_INTERVAL}s elapsed) ==="
  
  # Inject your core context file here
  CORE_FILE="$ROOT_DIR/contexts/coding-standards.toml"
  if [ -f "$CORE_FILE" ]; then
    PYTHONIOENCODING=utf-8 python3 -c "
import tomllib, sys, io
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
with open('$CORE_FILE', 'rb') as f:
    data = tomllib.load(f)
for key, val in data.items():
    if isinstance(val, dict) and 'content' in val:
        title = val.get('title', '')
        if title: print(f'### {title}')
        print(val['content'])
        print('')
" 2>/dev/null
  fi

  echo "=== Context refresh complete ==="
  echo "$NOW" > "$LAST_FILE"
fi
