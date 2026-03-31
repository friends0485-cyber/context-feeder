# Customization Guide

## Adding Context Files

### Step 1: Write a TOML context file

```toml
# contexts/my-project-rules.toml

[api_auth]
title = "Authentication Rules"
tags = ["auth", "login", "token", "JWT", "session"]
content = '''
Authentication requirements:
- All endpoints except /health require Bearer token
- Tokens expire in 1 hour, refresh tokens in 7 days
- Use httpOnly cookies for refresh tokens
- Rate limit login attempts: 5 per minute per IP
'''

[api_validation]
title = "Input Validation"  
tags = ["validate", "input", "zod", "schema", "sanitize"]
content = '''
Input validation rules:
- Use Zod schemas for all request bodies
- Sanitize all string inputs (trim, escape HTML)
- Validate query params with coercion
- Return 400 with field-level error messages
'''
```

### Step 2: Register in tags.json

**Option A: Manual** — Edit `config/tags.json` directly.

**Option B: Automatic** — Add your contexts directory to `config/scan_roots.toml`, then run:

```bash
python engine/scanner.py
```

The scanner reads all `.toml` files, extracts `tags` fields, and rebuilds `tags.json`.

## Adjusting Ranking Thresholds

Edit the constants in `engine/counter.py`:

```python
RANK_THRESHOLDS = {
    "best": 1,     # Inject on 1st match
    "normal": 2,   # Inject on 2nd match  
    "worst": 3,    # Inject on 3rd match
}
WORST_DELETE_DAYS = 30  # Auto-delete after 30 days unused
```

## Adjusting Cooldown

The default cooldown is 30 minutes. To change it, set the `COOLDOWN_MIN` environment variable when calling the injector, or edit `engine/tag_injector.sh`.

## Multi-Language Keywords

tags.json supports any language. Mix keywords freely:

```json
{
  "rule_001": ["에러", "error", "catch", "예외처리", "exception"]
}
```

The parser does case-insensitive matching, so "Error", "error", and "ERROR" all match.

## Monorepo Setup

For monorepos with different rules per package:

```
contexts/
├── api/
│   └── api-rules.toml      # API-specific rules
├── ui/
│   └── ui-rules.toml       # Frontend-specific rules
└── shared/
    └── shared-rules.toml   # Shared conventions
```

Set `scan_roots.toml`:

```toml
roots = [
    "./contexts",
]
```

The scanner creates categories matching folder names: `api`, `ui`, `shared`.

## Adding More Hook Points

The basic setup uses `UserPromptSubmit` only. You can add more:

```json
{
  "hooks": {
    "UserPromptSubmit": [...],
    "SessionStart": [...],
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{
          "type": "command", 
          "command": "bash /path/to/examples/pre-injector.sh"
        }]
      }
    ]
  }
}
```

See `examples/` for ready-to-use patterns.
