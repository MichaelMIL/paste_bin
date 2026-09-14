"""On-disk item storage.

Layout under config.DATA_DIR:

    <id>/meta.json        the item's metadata
    <id>/paste.txt        a text paste
    <id>/<filename>       an uploaded file
    .trash/<id>/          deleted items, purged after config.TRASH_TTL seconds

Metadata is scanned into memory by init_store() and kept in sync by the
mutating functions below, so listing never touches the disk. A pre-3.0
index.json is migrated to per-item meta.json files on first start.
"""

import io
import json
import os
import re
import secrets
import shutil
import sys
import threading
import time

from . import config

_lock = threading.Lock()
_items = {}   # id -> item        (live)
_trash = {}   # id -> item + "deleted" timestamp
_sweeper = None


# ---------------------------------------------------------------- metadata files

def _meta_path(item_dir):
    return os.path.join(item_dir, "meta.json")


def _write_meta(item_dir, item):
    tmp = _meta_path(item_dir) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(item, f, indent=2)
    os.replace(tmp, _meta_path(item_dir))


def _read_meta(item_dir):
    try:
        with open(_meta_path(item_dir), encoding="utf-8") as f:
            item = json.load(f)
        return item if isinstance(item, dict) and "type" in item else None
    except (OSError, json.JSONDecodeError):
        return None


def _rebuild_meta(item_id, item_dir):
    """Reconstruct metadata for a directory that has none (written by an older server)."""
    files = [f for f in os.listdir(item_dir) if not f.startswith(".") and f != "meta.json"]
    if not files:
        return None
    try:
        when = float(item_id.split("-")[0])
    except ValueError:
        when = os.path.getmtime(item_dir)
    if "paste.txt" in files:
        path = os.path.join(item_dir, "paste.txt")
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read().strip("\r\n")
        return {"id": item_id, "type": "text", "name": "paste.txt", "title": "",
                "size": os.path.getsize(path), "time": when,
                "preview": text[:config.PREVIEW_CHARS], "lines": text.count("\n") + 1}
    name = sorted(files)[0]
    return {"id": item_id, "type": "file", "name": name,
            "size": os.path.getsize(os.path.join(item_dir, name)), "time": when}


def _scan(base):
    found = {}
    if not os.path.isdir(base):
        return found
    for item_id in os.listdir(base):
        item_dir = os.path.join(base, item_id)
        if item_id.startswith(".") or not os.path.isdir(item_dir):
            continue
        item = _read_meta(item_dir)
        if item is None:
            item = _rebuild_meta(item_id, item_dir)
            if item is None:
                continue
            _write_meta(item_dir, item)
        item["id"] = item_id
        found[item_id] = item
    return found


def _migrate_legacy_index():
    """One-time move from a single index.json to per-item meta.json files."""
    if not os.path.exists(config.LEGACY_INDEX):
        return
    try:
        with open(config.LEGACY_INDEX, encoding="utf-8") as f:
            legacy = json.load(f)
    except (OSError, json.JSONDecodeError):
        legacy = []
    moved = 0
    for it in legacy:
        item_dir = os.path.join(config.DATA_DIR, str(it.get("id", "")))
        if os.path.isdir(item_dir) and not os.path.exists(_meta_path(item_dir)):
            _write_meta(item_dir, it)
            moved += 1
    os.replace(config.LEGACY_INDEX, config.LEGACY_INDEX + ".bak")
    print(f"Migrated {moved} entries from index.json to per-item meta.json "
          f"(old index kept as index.json.bak)")


# ---------------------------------------------------------------- lifecycle

def init_store(sweep=True):
    """Load (or migrate) everything under config.DATA_DIR into memory."""
    global _items, _trash, _sweeper
    os.makedirs(config.TRASH_DIR, exist_ok=True)
    with _lock:
        _migrate_legacy_index()
        _items = _scan(config.DATA_DIR)
        _trash = _scan(config.TRASH_DIR)
    purge_trash()
    if sweep and _sweeper is None:
        _sweeper = threading.Thread(target=_purge_loop, daemon=True)
        _sweeper.start()


def clear_cache():
    """Forget everything in memory (tests switch data directories between cases)."""
    with _lock:
        _items.clear()
        _trash.clear()


def _purge_loop():
    while True:
        time.sleep(config.TRASH_SWEEP)
        try:
            purge_trash()
        except Exception as e:  # keep the sweeper alive no matter what
            sys.stderr.write(f"trash purge failed: {e}\n")


# ---------------------------------------------------------------- queries

def load_index():
    with _lock:
        return sorted(_items.values(), key=lambda it: it["time"], reverse=True)


def load_trash():
    with _lock:
        return sorted(_trash.values(), key=lambda it: it.get("deleted", 0), reverse=True)


def get_item(item_id):
    with _lock:
        return _items.get(item_id)


def item_path(item):
    name = "paste.txt" if item["type"] == "text" else item["name"]
    return os.path.join(config.DATA_DIR, item["id"], name)


# ---------------------------------------------------------------- mutations

def add_item(item):
    _write_meta(os.path.join(config.DATA_DIR, item["id"]), item)
    with _lock:
        _items[item["id"]] = item


def remove_item(item_id):
    """Move an item to the trash. Returns the trashed item or None."""
    with _lock:
        item = _items.pop(item_id, None)
        if item is None:
            return None
        item = dict(item, deleted=time.time())
        src = os.path.join(config.DATA_DIR, item_id)
        dst = os.path.join(config.TRASH_DIR, item_id)
        if os.path.isdir(dst):
            shutil.rmtree(dst, ignore_errors=True)
        os.replace(src, dst)
        _write_meta(dst, item)
        _trash[item_id] = item
        return item


def restore_item(item_id):
    """Bring an item back from the trash. Returns the live item or None."""
    with _lock:
        item = _trash.pop(item_id, None)
        if item is None:
            return None
        item = {k: v for k, v in item.items() if k != "deleted"}
        src = os.path.join(config.TRASH_DIR, item_id)
        dst = os.path.join(config.DATA_DIR, item_id)
        os.replace(src, dst)
        _write_meta(dst, item)
        _items[item_id] = item
        return item


def purge_item(item_id):
    """Delete a trashed item permanently."""
    with _lock:
        item = _trash.pop(item_id, None)
        if item is not None:
            shutil.rmtree(os.path.join(config.TRASH_DIR, item_id), ignore_errors=True)
        return item


def purge_trash(everything=False):
    """Purge expired trash (or all of it). Returns how many items were removed."""
    cutoff = time.time() - config.TRASH_TTL
    with _lock:
        expired = [i for i, it in _trash.items()
                   if everything or it.get("deleted", 0) < cutoff]
    for item_id in expired:
        purge_item(item_id)
    return len(expired)


# ---------------------------------------------------------------- creating items

def new_item_id():
    return f"{int(time.time())}-{secrets.token_hex(4)}"


def store_text(text, title=""):
    """Save a text paste; returns the new item or None if the text is empty."""
    text = text.strip("\r\n")
    if not text:
        return None
    item_id = new_item_id()
    item_dir = os.path.join(config.DATA_DIR, item_id)
    os.makedirs(item_dir, exist_ok=True)
    with open(os.path.join(item_dir, "paste.txt"), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    item = {
        "id": item_id, "type": "text", "name": "paste.txt",
        "title": title.strip()[:120],
        "size": len(text.encode("utf-8")), "time": time.time(),
        "preview": text[:config.PREVIEW_CHARS], "lines": text.count("\n") + 1,
    }
    add_item(item)
    return item


def store_stream(stream, length, filename):
    """Stream exactly `length` bytes from `stream` to disk as a new file item."""
    name = safe_filename(filename)
    item_id = new_item_id()
    item_dir = os.path.join(config.DATA_DIR, item_id)
    os.makedirs(item_dir, exist_ok=True)
    written = 0
    try:
        with open(os.path.join(item_dir, name), "wb") as f:
            remaining = length
            while remaining > 0:
                chunk = stream.read(min(config.CHUNK, remaining))
                if not chunk:
                    raise ValueError("Connection closed before the upload finished")
                f.write(chunk)
                written += len(chunk)
                remaining -= len(chunk)
    except BaseException:
        shutil.rmtree(item_dir, ignore_errors=True)
        raise
    item = {"id": item_id, "type": "file", "name": name,
            "size": written, "time": time.time()}
    add_item(item)
    return item


def store_bytes(payload, filename):
    return store_stream(io.BytesIO(payload), len(payload), filename)


# ---------------------------------------------------------------- names & sizes

def safe_filename(name):
    name = os.path.basename(name.replace("\\", "/")).strip()
    name = re.sub(r"[^\w.\- ()\[\]]", "_", name)
    return name or "unnamed"


def slug(text, fallback="paste"):
    text = re.sub(r"[^\w.\-]+", "-", text).strip("-.")[:60]
    return text or fallback


def download_name(item):
    """File name offered when downloading: the title for pastes, else the file name."""
    if item["type"] == "text":
        name = slug(item.get("title", ""), f"paste-{item['id']}")
        return name if re.search(r"\.\w{1,8}$", name) else name + ".txt"  # keep "notes.md"
    return item["name"]


def human_size(n):
    if n < 1024:
        return f"{n} B"
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1024
        if n < 1024 or unit == "TB":
            return f"{n:.1f}".rstrip("0").rstrip(".") + f" {unit}"
