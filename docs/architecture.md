# Architecture

## Overview

Context Feeder is a deterministic context injection system that runs as Claude Code hooks. It guarantees that relevant project rules and knowledge reach Claude's context window — regardless of what the model thinks is relevant.

## Core Philosophy

> "Don't make the AI search the fridge. Set the table and put it in front of them."

Traditional approaches (CLAUDE.md, Skills) rely on the model to find and apply relevant context. Context Feeder inverts this — the system decides what's relevant based on keyword matching, and force-injects it.

## Data Flow

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│    Parser     │────▶│   Counter    │────▶│   Injector   │
│ tag_search.py │     │  counter.py  │     │tag_injector  │
│               │     │              │     │    .sh       │
│ keyword match │     │ count + rank │     │ rank check   │
│ → match_result│     │ → ranked_    │     │ → stdout     │
│   .json       │     │   result.json│     │   (inject)   │
└──────────────┘     └──────────────┘     └──────────────┘
       ▲                                         │
       │                                         ▼
  User Message                          Claude Code Context
  (via hook stdin)                      (force-injected)
```

## File Format: TOML Context Files

Each context file is a standard TOML file with sections:

```toml
[section_id]
title = "Human-readable title"
tags = ["keyword1", "keyword2", "keyword3"]
content = '''
The actual content that gets injected into Claude's context.
Can be multi-line. Supports any text format.
'''
```

- `tags`: Keywords that trigger this section's injection
- `content`: What gets injected (rules, guides, examples, etc.)
- `title`: Human label (shown in injection output)

## Ranking Algorithm

The counter tracks per-tag statistics:

```json
{
  "tag_id": {
    "registered": "2026-03-23",
    "last_called": "2026-03-25",
    "call_count": 15,
    "session_count": 3,
    "rank": "best"
  }
}
```

**Promotion:** 7 days active + 10+ calls → best
**Demotion:** 14+ days inactive + <3 calls → worst
**Deletion:** worst + 30 days inactive → removed from tags.json (toml source preserved)
**Revival:** If user mentions deleted keywords again, scanner re-registers them

## Hook Integration Points

| Hook Event | What Fires | Purpose |
|------------|-----------|---------|
| UserPromptSubmit | `prompt_handler.sh` | 3-stage chain (match → rank → inject) |
| SessionStart | `counter.py reset` | Reset session counts for fresh ranking |
| SessionStart | boot-injector (optional) | Load core context at session start |
| PreToolUse | pre-injector (optional) | Tool-specific rules before Edit/Write |

## Design Decisions

**Why not vector search?**
Claude Code's own team [found](https://zerofilter.medium.com/) that agentic search (grep/glob) outperformed RAG for code. Keyword matching is deterministic, fast, and requires zero infrastructure.

**Why TOML?**
Structured, human-readable, machine-parseable. Python 3.11+ has built-in `tomllib`. TOML's literal multiline strings (`'''`) avoid escaping issues with code content.

**Why 3-stage chain?**
Separation of concerns:
- Parser finds (no injection logic)
- Counter counts (no injection logic)
- Injector injects (no matching logic)

Each module can be debugged, replaced, or extended independently.
