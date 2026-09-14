"""Paths and limits. Values are module attributes so tests can override them."""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
TRASH_DIR = os.path.join(DATA_DIR, ".trash")
LEGACY_INDEX = os.path.join(DATA_DIR, "index.json")   # pre-3.0 single-file catalog

MAX_UPLOAD = 500 * 1024 * 1024  # 500 MB per file
CHUNK = 1024 * 1024             # streaming block size
PREVIEW_CHARS = 300             # characters of a text paste shown in the list
TRASH_TTL = 24 * 3600           # seconds a deleted item stays restorable
TRASH_SWEEP = 600               # how often the purge thread runs

# Already-compressed formats are stored, not deflated, when zipping several items.
STORED_EXTS = {"zip", "gz", "tgz", "bz2", "xz", "7z", "rar", "dmg", "iso", "apk",
               "png", "jpg", "jpeg", "gif", "webp", "heic", "avif",
               "mp4", "mov", "mkv", "webm", "mp3", "m4a", "ogg", "flac"}

DEFAULT_PORT = 8080
DEFAULT_BIND = "0.0.0.0"


def set_data_dir(path):
    """Point storage at another directory (the -d flag, or a temp dir in tests)."""
    global DATA_DIR, TRASH_DIR, LEGACY_INDEX
    DATA_DIR = os.path.abspath(path)
    TRASH_DIR = os.path.join(DATA_DIR, ".trash")
    LEGACY_INDEX = os.path.join(DATA_DIR, "index.json")
