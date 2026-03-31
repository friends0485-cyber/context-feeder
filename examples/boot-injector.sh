#!/bin/bash
# Example: Boot Injector — inject core context at session start
# Hook: SessionStart
# stdout = injected into Claude Code context

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Inject your project's core instructions
CORE_FILE="$ROOT_DIR/contexts/coding-standards.toml"
if [ -f "$CORE_FILE" ]; then
  echo "=== Project Standards ==="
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
  echo "=== Boot complete ==="
fi
