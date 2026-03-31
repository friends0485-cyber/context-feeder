#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Context Feeder — Scanner
Traverses directories defined in scan_roots.toml,
collects tags from *.toml files, and updates tags.json automatically.

Usage: python scanner.py
Trigger: manually, or via watchdog on file changes
"""

import os
import sys
import json
from datetime import datetime

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib
    except ImportError:
        print("tomllib/tomli required — Python 3.11+ or pip install tomli")
        sys.exit(1)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.join(SCRIPT_DIR, "..", "config")
CONFIG_DIR = os.path.normpath(CONFIG_DIR)
SCAN_ROOTS_CONF = os.path.join(CONFIG_DIR, "scan_roots.toml")
TAGS_JSON = os.path.join(CONFIG_DIR, "tags.json")

# Default base_path: two levels up from engine/
BASE_PATH = os.path.normpath(os.path.join(SCRIPT_DIR, ".."))


def load_scan_roots():
    """Load root paths from scan_roots.toml."""
    if not os.path.isfile(SCAN_ROOTS_CONF):
        print(f"scan_roots.toml not found: {SCAN_ROOTS_CONF}")
        return []
    try:
        with open(SCAN_ROOTS_CONF, "rb") as f:
            data = tomllib.load(f)
        return data.get("roots", [])
    except Exception as e:
        print(f"Failed to parse scan_roots.toml: {e}")
        return []


def scan_category(category_path):
    """Scan *.toml files in a category folder.
    Returns: (files, keywords, tag_to_file)
    """
    files = []
    keywords = {}
    tag_to_file = {}

    if not os.path.isdir(category_path):
        return files, keywords, tag_to_file

    for fname in sorted(os.listdir(category_path)):
        if not fname.endswith(".toml"):
            continue

        fpath = os.path.join(category_path, fname)
        files.append(fname)

        try:
            with open(fpath, "rb") as f:
                data = tomllib.load(f)
        except Exception:
            continue

        for section_id, section_data in data.items():
            if not isinstance(section_data, dict):
                continue
            tags = section_data.get("tags", [])
            if isinstance(tags, list) and tags:
                keywords[section_id] = tags
                tag_to_file[section_id] = fname

    return files, keywords, tag_to_file


def compute_relative_root(root_path, base_path):
    """Convert absolute root path to relative path from base_path."""
    root_norm = os.path.normpath(root_path)
    base_norm = os.path.normpath(base_path)
    try:
        rel = os.path.relpath(root_norm, base_norm)
        return rel.replace("\\", "/")
    except ValueError:
        return root_norm.replace("\\", "/")


def run_scan():
    """Main scan execution."""
    roots = load_scan_roots()
    if not roots:
        print("No scan roots defined")
        return

    categories = {}
    scan_roots_rel = []
    total_files = 0
    total_keywords = 0

    for root in roots:
        root_path = os.path.normpath(root)
        if not os.path.isdir(root_path):
            continue

        rel_root = compute_relative_root(root_path, BASE_PATH)
        scan_roots_rel.append(rel_root)

        for cat_name in sorted(os.listdir(root_path)):
            cat_path = os.path.join(root_path, cat_name)
            if not os.path.isdir(cat_path):
                continue
            if cat_name.startswith(".") or cat_name == "backup":
                continue

            files, keywords, tag_to_file = scan_category(cat_path)
            if not files:
                continue

            categories[cat_name] = {
                "root": rel_root,
                "files": files,
                "keywords": keywords,
                "tag_to_file": tag_to_file,
            }
            total_files += len(files)
            total_keywords += sum(len(v) for v in keywords.values())

    tags_data = {
        "base_path": BASE_PATH.replace("\\", "/"),
        "last_scan": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "scan_roots": scan_roots_rel,
        "categories": categories,
    }

    os.makedirs(os.path.dirname(TAGS_JSON), exist_ok=True)
    with open(TAGS_JSON, "w", encoding="utf-8") as f:
        json.dump(tags_data, f, ensure_ascii=False, indent=2)

    print(f"[context-feeder] scan complete: {len(categories)} categories, {total_files} files, {total_keywords} keywords")


if __name__ == "__main__":
    run_scan()
