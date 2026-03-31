#!/bin/bash
# Context Feeder — Tag Injector
# Reads ranked_result.json → decides injection based on ranking → outputs content to stdout
# stdout = injected into Claude Code context
# Cooldown: 30 min — prevents re-injection of the same file within 30 minutes

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG_DIR="$ROOT_DIR/config"

RANKED_RESULT="${RANKED_RESULT:-$SCRIPT_DIR/.state/ranked_result.json}"
COOLDOWN_FILE="${COOLDOWN_FILE:-$SCRIPT_DIR/.state/.tag_cooldown.json}"
COOLDOWN_MIN="${COOLDOWN_MIN:-30}"

[ ! -f "$RANKED_RESULT" ] && exit 0
mkdir -p "$(dirname "$COOLDOWN_FILE")"

# Read base_path from tags.json
BASE_PATH=$(PYTHONIOENCODING=utf-8 python3 -c "
import json
try:
    with open('$CONFIG_DIR/tags.json', encoding='utf-8') as f:
        print(json.load(f).get('base_path', '$ROOT_DIR'))
except:
    print('$ROOT_DIR')
" 2>/dev/null)

PYTHONIOENCODING=utf-8 python3 << 'PYEOF'
import json, os, sys, io, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib
    except ImportError:
        sys.exit(0)

RANKED_RESULT = os.environ.get("RANKED_RESULT", "")
COOLDOWN_FILE = os.environ.get("COOLDOWN_FILE", "")
COOLDOWN_MIN = int(os.environ.get("COOLDOWN_MIN", "30"))
BASE_PATH = os.environ.get("BASE_PATH", ".")

RANK_THRESHOLDS = {
    "best": 1,
    "normal": 2,
    "worst": 3,
}

# Read ranked_result.json
try:
    with open(RANKED_RESULT, encoding='utf-8') as f:
        data = json.load(f)
except Exception:
    sys.exit(0)

tags = data.get("tags", [])
files = data.get("files", [])
if not tags or not files:
    sys.exit(0)

# Load cooldown
try:
    with open(COOLDOWN_FILE, encoding='utf-8') as f:
        cooldown_data = json.load(f)
except Exception:
    cooldown_data = {}

now = time.time()
cooldown_sec = COOLDOWN_MIN * 60

# Decide which files to inject
files_to_inject = set()
for tag_info in tags:
    rank = tag_info.get("rank", "normal")
    session_count = tag_info.get("session_count", 0)
    threshold = RANK_THRESHOLDS.get(rank, 2)

    if session_count >= threshold:
        for f in files:
            files_to_inject.add(f)

if not files_to_inject:
    sys.exit(0)

# Inject with cooldown check
injected = False
for rel_path in files_to_inject:
    last_inject = cooldown_data.get(rel_path, 0)
    if (now - last_inject) < cooldown_sec:
        continue

    full_path = os.path.join(BASE_PATH, rel_path)
    if not os.path.isfile(full_path):
        continue

    try:
        with open(full_path, 'rb') as f:
            toml_data = tomllib.load(f)

        print(f"=== {rel_path} ===")
        for key, val in toml_data.items():
            if isinstance(val, dict) and 'content' in val:
                title = val.get('title', '')
                content = val.get('content', '')
                if title:
                    print(f"[{key}] {title}")
                if content:
                    print(content)
                print("")
        print("")

        cooldown_data[rel_path] = now
        injected = True
    except Exception:
        pass

if injected:
    try:
        with open(COOLDOWN_FILE, 'w', encoding='utf-8') as f:
            json.dump(cooldown_data, f)
    except Exception:
        pass
PYEOF
