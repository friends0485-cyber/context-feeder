#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Context Feeder — Parser
Extracts keywords from user message → matches against tags.json → outputs matched file paths.
Called by UserPromptSubmit hook via prompt_handler.sh.
stdin: JSON from Claude Code hook (prompt field contains user message)
stdout: match notification → injector reads match_result.json
"""

import json
import sys
import io
import os
import time

sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.join(SCRIPT_DIR, "..", "config")
CONFIG_DIR = os.path.normpath(CONFIG_DIR)
TAGS_FILE = os.path.join(CONFIG_DIR, "tags.json")
STATE_DIR = os.path.join(SCRIPT_DIR, ".state")
MATCH_RESULT_FILE = os.path.join(STATE_DIR, "match_result.json")


def load_tags():
    """Load tags.json"""
    try:
        with open(TAGS_FILE, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def extract_prompt():
    """Extract user message from stdin JSON"""
    try:
        stdin_raw = sys.stdin.read().strip()
        if not stdin_raw:
            return ""
        data = json.loads(stdin_raw)
        return data.get("prompt", "")
    except Exception:
        return ""


def match_keywords(prompt, tags_data):
    """Match keywords in message → return file paths, matched keywords, tag IDs.
    Supports two formats:
      v1: tags_data["keywords"] simple mapping
      v2: tags_data["categories"][category]["keywords"][tag_id] = [keyword_list]
    """
    if not prompt or not tags_data:
        return [], [], []

    matched_files = []
    matched_keywords = []
    matched_tag_ids = []

    if "categories" in tags_data:
        # v2 structure
        categories = tags_data.get("categories", {})
        tag_matches = []
        for cat_name, cat_info in categories.items():
            cat_root = cat_info.get("root", "")
            kw_map = cat_info.get("keywords", {})
            t2f = cat_info.get("tag_to_file", {})
            for tag_id, kw_list in kw_map.items():
                tag_matched_kw = [kw for kw in kw_list if kw.lower() in prompt.lower()]
                if len(tag_matched_kw) >= 1:
                    fname = t2f.get(tag_id, f"{tag_id}.toml")
                    tag_matches.append((len(tag_matched_kw), cat_root, cat_name, tag_id, fname, tag_matched_kw))

        tag_matches.sort(key=lambda x: x[0], reverse=True)
        for match_count, cat_root, cat_name, tag_id, fname, tag_kws in tag_matches:
            rel_path = f"{cat_root}/{cat_name}/{fname}"
            if rel_path not in matched_files:
                matched_files.append(rel_path)
            if tag_id not in matched_tag_ids:
                matched_tag_ids.append(tag_id)
            for kw in tag_kws:
                if kw not in matched_keywords:
                    matched_keywords.append(kw)
    else:
        # v1 structure
        keywords = tags_data.get("keywords", {})
        for keyword, info in keywords.items():
            if keyword.lower() in prompt.lower():
                matched_keywords.append(keyword)
                for f in info.get("files", []):
                    if f not in matched_files:
                        matched_files.append(f)

    return matched_keywords, matched_files, matched_tag_ids


def save_match_result(keywords, files, tag_ids):
    """Save match result to JSON — counter reads this"""
    try:
        os.makedirs(os.path.dirname(MATCH_RESULT_FILE), exist_ok=True)
        result = {
            "keywords": keywords,
            "files": files,
            "tag_ids": tag_ids,
            "timestamp": int(time.time())
        }
        with open(MATCH_RESULT_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def main():
    tags_data = load_tags()
    prompt = extract_prompt()
    if not prompt:
        return

    if not tags_data:
        return

    matched_keywords, matched_files, matched_tag_ids = match_keywords(prompt, tags_data)
    if not matched_files:
        return

    print(f"[context-feeder] matched: {', '.join(matched_keywords)}")
    save_match_result(matched_keywords, matched_files, matched_tag_ids)


if __name__ == "__main__":
    main()
