#!/bin/bash
# Context Feeder — Prompt Handler (3-Stage Chain Orchestrator)
# Called by UserPromptSubmit hook
# Chain: Parser(match) → Counter(classify) → Injector(inject)
# stdin: JSON from Claude Code hook
# stdout: injected content → Claude Code context

set +e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

PARSER="$SCRIPT_DIR/tag_search.py"
COUNTER="$SCRIPT_DIR/counter.py"
TAG_INJECTOR="$SCRIPT_DIR/tag_injector.sh"
STATE_DIR="$SCRIPT_DIR/.state"
MATCH_RESULT="$STATE_DIR/match_result.json"
RANKED_RESULT="$STATE_DIR/ranked_result.json"

mkdir -p "$STATE_DIR"
rm -f "$MATCH_RESULT" "$RANKED_RESULT"

# Capture stdin (hook JSON)
STDIN_DATA=$(cat)

# === Stage 1: Parser (match only) ===
PARSER_OUTPUT=$(echo "$STDIN_DATA" | PYTHONIOENCODING=utf-8 python3 "$PARSER" 2>/dev/null)
if [ -n "$PARSER_OUTPUT" ]; then
    echo "$PARSER_OUTPUT"
fi

# === Stage 2: Counter (count + classify) ===
if [ -f "$MATCH_RESULT" ]; then
    PYTHONIOENCODING=utf-8 python3 "$COUNTER" classify 2>/dev/null
fi

# === Stage 3: Injector (rank-based injection) ===
if [ -f "$RANKED_RESULT" ]; then
    RANKED_RESULT="$RANKED_RESULT" \
    COOLDOWN_FILE="$STATE_DIR/.tag_cooldown.json" \
    BASE_PATH=$(PYTHONIOENCODING=utf-8 python3 -c "
import json
try:
    with open('$SCRIPT_DIR/../config/tags.json') as f:
        print(json.load(f).get('base_path','.'))
except:
    print('.')
" 2>/dev/null) \
    bash "$TAG_INJECTOR" 2>/dev/null
fi

# Cleanup intermediate files
rm -f "$MATCH_RESULT" "$RANKED_RESULT"
