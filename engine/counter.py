#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Context Feeder — Counter
Counts tag calls + ranks tags (best/normal/worst) + auto-deletes stale tags.

Modes:
  classify  — Read match_result.json → count + rank → write ranked_result.json
  rank      — Recalculate all rankings + delete worst tags (30 days unused)
  reset     — Reset session counts to 0 (called at session start)

Ranking thresholds (configurable):
  best:   inject on 1st match (frequently used)
  normal: inject on 2nd match (default)
  worst:  inject on 3rd match, auto-delete after 30 days unused
"""

import os
import sys
import io
import json
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(SCRIPT_DIR, ".state")
TAG_LOG_PATH = os.path.join(STATE_DIR, "tag_log.json")
CONFIG_DIR = os.path.join(SCRIPT_DIR, "..", "config")
CONFIG_DIR = os.path.normpath(CONFIG_DIR)
TAGS_JSON_PATH = os.path.join(CONFIG_DIR, "tags.json")

# Configurable thresholds
WORST_DELETE_DAYS = 30
RANK_THRESHOLDS = {
    "best": 1,
    "normal": 2,
    "worst": 3,
}


def ensure_state_dir():
    os.makedirs(STATE_DIR, exist_ok=True)


def load_tag_log():
    try:
        with open(TAG_LOG_PATH, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_tag_log(data):
    ensure_state_dir()
    with open(TAG_LOG_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_tags_json():
    try:
        with open(TAGS_JSON_PATH, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_tags_json(data):
    with open(TAGS_JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def do_count(tag_ids):
    """Count tag calls and return current ranking info."""
    tag_log = load_tag_log()
    today = datetime.now().strftime("%Y-%m-%d")
    results = []

    for tag_id in tag_ids:
        if tag_id not in tag_log:
            tag_log[tag_id] = {
                "registered": today,
                "last_called": today,
                "call_count": 1,
                "session_count": 1,
                "rank": "normal",
                "deleted": False,
                "deleted_date": "",
            }
        else:
            entry = tag_log[tag_id]
            entry["call_count"] = entry.get("call_count", 0) + 1
            entry["session_count"] = entry.get("session_count", 0) + 1
            entry["last_called"] = today
            if entry.get("deleted", False):
                entry["deleted"] = False
                entry["deleted_date"] = ""
                entry["rank"] = "normal"

        entry = tag_log[tag_id]
        results.append({
            "tag_id": tag_id,
            "rank": entry["rank"],
            "session_count": entry["session_count"],
            "threshold": RANK_THRESHOLDS.get(entry["rank"], 2),
            "should_inject": entry["session_count"] >= RANK_THRESHOLDS.get(entry["rank"], 2),
        })

    save_tag_log(tag_log)
    return results


def do_classify():
    """Read match_result.json → count → rank → write ranked_result.json."""
    parser_state = os.path.join(SCRIPT_DIR, ".state")
    match_result_path = os.path.join(parser_state, "match_result.json")
    ranked_result_path = os.path.join(parser_state, "ranked_result.json")

    try:
        with open(match_result_path, encoding='utf-8') as f:
            match_data = json.load(f)
    except Exception:
        return

    tag_ids = match_data.get("tag_ids", [])
    files = match_data.get("files", [])
    if not tag_ids:
        return

    do_count(tag_ids)

    tag_log = load_tag_log()
    ranked_tags = []
    for tag_id in tag_ids:
        entry = tag_log.get(tag_id, {})
        ranked_tags.append({
            "tag_id": tag_id,
            "rank": entry.get("rank", "normal"),
            "session_count": entry.get("session_count", 0),
        })

    result = {
        "tags": ranked_tags,
        "files": files,
        "timestamp": int(datetime.now().timestamp())
    }
    try:
        os.makedirs(os.path.dirname(ranked_result_path), exist_ok=True)
        with open(ranked_result_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def do_rank():
    """Recalculate rankings + auto-delete worst tags after WORST_DELETE_DAYS."""
    tag_log = load_tag_log()
    tags_json = load_tags_json()
    today = datetime.now()
    today_str = today.strftime("%Y-%m-%d")

    deleted_tags = []
    rank_changes = []

    for tag_id, entry in tag_log.items():
        if entry.get("deleted", False):
            continue

        last_called_str = entry.get("last_called", today_str)
        try:
            last_called = datetime.strptime(last_called_str, "%Y-%m-%d")
        except Exception:
            last_called = today

        days_since = (today - last_called).days
        call_count = entry.get("call_count", 0)
        old_rank = entry.get("rank", "normal")

        if days_since <= 7 and call_count >= 10:
            new_rank = "best"
        elif days_since > WORST_DELETE_DAYS:
            new_rank = "worst"
        elif days_since > 14 and call_count < 3:
            new_rank = "worst"
        else:
            new_rank = "normal"

        if new_rank == "worst" and days_since >= WORST_DELETE_DAYS:
            entry["deleted"] = True
            entry["deleted_date"] = today_str
            deleted_tags.append(tag_id)
            remove_from_tags_json(tags_json, tag_id)

        if old_rank != new_rank:
            rank_changes.append(f"{tag_id}: {old_rank} -> {new_rank}")

        entry["rank"] = new_rank

    save_tag_log(tag_log)

    if deleted_tags:
        save_tags_json(tags_json)
        print(f"[context-feeder] deleted worst tags: {', '.join(deleted_tags)}")

    if rank_changes:
        print(f"[context-feeder] rank changes: {'; '.join(rank_changes)}")

    ranks = {"best": 0, "normal": 0, "worst": 0}
    for entry in tag_log.values():
        if not entry.get("deleted", False):
            r = entry.get("rank", "normal")
            ranks[r] = ranks.get(r, 0) + 1

    print(f"[context-feeder] stats: best {ranks['best']} / normal {ranks['normal']} / worst {ranks['worst']} / deleted {len(deleted_tags)}")


def remove_from_tags_json(tags_json, tag_id):
    """Remove a tag from tags.json keywords and tag_to_file."""
    categories = tags_json.get("categories", {})
    for cat_name, cat_info in categories.items():
        keywords = cat_info.get("keywords", {})
        tag_to_file = cat_info.get("tag_to_file", {})
        if tag_id in keywords:
            del keywords[tag_id]
        if tag_id in tag_to_file:
            del tag_to_file[tag_id]


def reset_session_counts():
    """Reset all session_count to 0 (call at session start)."""
    tag_log = load_tag_log()
    for entry in tag_log.values():
        entry["session_count"] = 0
    save_tag_log(tag_log)


def main():
    if len(sys.argv) < 2:
        print("Usage: counter.py [classify|rank|reset]")
        return

    mode = sys.argv[1]

    if mode == "classify":
        do_classify()
    elif mode == "rank":
        do_rank()
    elif mode == "reset":
        reset_session_counts()
        print("[context-feeder] session counts reset")
    else:
        print(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()
