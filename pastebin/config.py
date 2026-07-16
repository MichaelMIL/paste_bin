"""Paths and limits. Values are module attributes so tests can override them."""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
INDEX_FILE = os.path.join(DATA_DIR, "index.json")

MAX_UPLOAD = 500 * 1024 * 1024  # 500 MB

DEFAULT_PORT = 8080
DEFAULT_BIND = "0.0.0.0"
