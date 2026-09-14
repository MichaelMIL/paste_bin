#!/usr/bin/env python3
"""Launcher kept for convenience — same as `python3 -m pastebin`.

    python3 server.py [-p PORT] [-b ADDR] [-d DATA_DIR]    # default: port 8080, all interfaces
"""

from pastebin.__main__ import main

if __name__ == "__main__":
    main()
