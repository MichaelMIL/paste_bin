"""On-disk item storage: one folder per item under data/, plus index.json."""

import json
import os
import re
import shutil
import threading

from . import config

_lock = threading.Lock()


def load_index():
    try:
        with open(config.INDEX_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_index(items):
    tmp = config.INDEX_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)
    os.replace(tmp, config.INDEX_FILE)


def add_item(item):
    with _lock:
        items = load_index()
        items.insert(0, item)
        save_index(items)


def remove_item(item_id):
    with _lock:
        items = load_index()
        kept, removed = [], None
        for it in items:
            if it["id"] == item_id:
                removed = it
            else:
                kept.append(it)
        if removed:
            save_index(kept)
            shutil.rmtree(os.path.join(config.DATA_DIR, item_id),
                          ignore_errors=True)
        return removed


def get_item(item_id):
    for it in load_index():
        if it["id"] == item_id:
            return it
    return None


def item_path(item):
    return os.path.join(config.DATA_DIR, item["id"], item["name"])


def safe_filename(name):
    name = os.path.basename(name.replace("\\", "/")).strip()
    name = re.sub(r"[^\w.\- ()\[\]]", "_", name)
    return name or "unnamed"


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024
