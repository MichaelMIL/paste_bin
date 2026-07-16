#!/usr/bin/env python3
"""Local paste-bin: post text or upload files to this PC, list and download them.

Zero dependencies (Python 3 stdlib only).

    python3 server.py [-p PORT] [-b ADDR]    # default: port 8080, binds 0.0.0.0
"""

import argparse
import email.parser
import email.policy
import html
import json
import mimetypes
import os
import re
import secrets
import shutil
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
INDEX_FILE = os.path.join(DATA_DIR, "index.json")
MAX_UPLOAD = 500 * 1024 * 1024  # 500 MB

_lock = threading.Lock()


# ---------------------------------------------------------------- storage

def load_index():
    try:
        with open(INDEX_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_index(items):
    tmp = INDEX_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)
    os.replace(tmp, INDEX_FILE)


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
            shutil.rmtree(os.path.join(DATA_DIR, item_id), ignore_errors=True)
        return removed


def get_item(item_id):
    for it in load_index():
        if it["id"] == item_id:
            return it
    return None


def safe_filename(name):
    name = os.path.basename(name.replace("\\", "/")).strip()
    name = re.sub(r"[^\w.\- ()\[\]]", "_", name)
    return name or "unnamed"


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


# ---------------------------------------------------------------- html

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paste Bin</title>
<style>
  :root {{ color-scheme: light dark; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: system-ui, sans-serif; max-width: 780px; margin: 0 auto;
         padding: 1.5rem 1rem; line-height: 1.5; }}
  h1 {{ font-size: 1.4rem; }}
  form {{ border: 1px solid color-mix(in srgb, currentColor 25%, transparent);
          border-radius: 8px; padding: 1rem; margin-bottom: 1rem; }}
  textarea {{ width: 100%; min-height: 7rem; font-family: ui-monospace, monospace;
              font-size: 0.9rem; padding: 0.5rem; }}
  input[type=file] {{ margin: 0.25rem 0 0.5rem; max-width: 100%; }}
  button {{ padding: 0.4rem 1.1rem; cursor: pointer; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 0.45rem 0.5rem;
            border-bottom: 1px solid color-mix(in srgb, currentColor 20%, transparent); }}
  td.name {{ word-break: break-all; }}
  .muted {{ opacity: 0.65; font-size: 0.85em; white-space: nowrap; }}
  .del button {{ padding: 0.15rem 0.6rem; }}
  a {{ color: #2f6fd6; }}
  pre.preview {{ margin: 0.3rem 0 0; padding: 0.4rem 0.5rem; font-size: 0.8rem;
                 max-height: 5.5rem; overflow: auto; white-space: pre-wrap;
                 word-break: break-word;
                 background: color-mix(in srgb, currentColor 8%, transparent);
                 border-radius: 5px; }}
</style>
</head>
<body>
<h1>&#128203; Paste Bin <span class="muted">on {host}</span></h1>

<form method="post" action="/paste">
  <strong>Paste text</strong><br>
  <textarea name="text" placeholder="Paste text here..." required></textarea><br>
  <button type="submit">Save text</button>
</form>

<form method="post" action="/upload" enctype="multipart/form-data">
  <strong>Upload files</strong><br>
  <input type="file" name="file" multiple required><br>
  <button type="submit">Upload</button>
</form>


<h2 style="font-size:1.1rem">Stored items ({count})</h2>
{table}
</body>
</html>
"""


def render_index(host):
    items = load_index()
    if not items:
        table = '<p class="muted">Nothing here yet.</p>'
    else:
        rows = []
        for it in items:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(it["time"]))
            qid = urllib.parse.quote(it["id"])
            if it["type"] == "text":
                preview = html.escape(it.get("preview", ""))
                name = (f'<a href="/raw/{qid}">text paste</a>'
                        f'<pre class="preview">{preview}</pre>')
                dl = f'<a href="/raw/{qid}?dl=1">download</a>'
            else:
                qname = urllib.parse.quote(it["name"])
                name = f'<a href="/file/{qid}/{qname}">{html.escape(it["name"])}</a>'
                dl = f'<a href="/file/{qid}/{qname}?dl=1">download</a>'
            rows.append(
                f"<tr><td class='name'>{name}</td>"
                f"<td class='muted'>{human_size(it['size'])}</td>"
                f"<td class='muted'>{when}</td>"
                f"<td>{dl}</td>"
                f"<td class='del'><form method='post' action='/delete/{qid}' "
                f"onsubmit=\"return confirm('Delete this item?')\">"
                f"<button>&#10005;</button></form></td></tr>"
            )
        table = ("<table><tr><th>Item</th><th>Size</th><th>Added</th>"
                 "<th></th><th></th></tr>" + "".join(rows) + "</table>")
    return PAGE.format(host=html.escape(host), count=len(items), table=table)


# ---------------------------------------------------------------- handler

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "PasteBin/1.0"

    # -- helpers

    def send_page(self, body, status=200, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location="/"):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_UPLOAD:
            raise ValueError(f"Upload too large (limit {human_size(MAX_UPLOAD)})")
        return self.rfile.read(length)

    # -- routes

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]
        query = urllib.parse.parse_qs(parsed.query)
        as_download = query.get("dl") == ["1"]

        if not parts:
            return self.send_page(render_index(self.headers.get("Host", "")))

        if parts[0] == "raw" and len(parts) == 2:
            item = get_item(parts[1])
            if item and item["type"] == "text":
                path = os.path.join(DATA_DIR, item["id"], "paste.txt")
                return self.send_file(path, "paste.txt",
                                      "text/plain; charset=utf-8", as_download)

        if parts[0] == "file" and len(parts) == 3:
            item = get_item(parts[1])
            if item and item["type"] == "file":
                path = os.path.join(DATA_DIR, item["id"], item["name"])
                ctype = mimetypes.guess_type(item["name"])[0] or "application/octet-stream"
                return self.send_file(path, item["name"], ctype, as_download)

        self.send_page("Not found", 404, "text/plain; charset=utf-8")

    def send_file(self, path, name, ctype, as_download):
        try:
            f = open(path, "rb")
        except OSError:
            return self.send_page("File missing on disk", 404,
                                  "text/plain; charset=utf-8")
        with f:
            size = os.fstat(f.fileno()).st_size
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            disp = "attachment" if as_download else "inline"
            qname = urllib.parse.quote(name)
            self.send_header("Content-Disposition",
                             f"{disp}; filename*=UTF-8''{qname}")
            self.end_headers()
            shutil.copyfileobj(f, self.wfile)

    def do_POST(self):
        parts = [urllib.parse.unquote(p) for p in self.path.split("?")[0].split("/") if p]
        try:
            if parts == ["paste"]:
                return self.handle_paste()
            if parts == ["upload"]:
                return self.handle_upload()
            if len(parts) == 2 and parts[0] == "delete":
                remove_item(parts[1])
                return self.redirect()
        except ValueError as e:
            return self.send_page(str(e), 413, "text/plain; charset=utf-8")
        self.send_page("Not found", 404, "text/plain; charset=utf-8")

    def handle_paste(self):
        body = self.read_body()
        ctype = self.headers.get("Content-Type", "")
        if ctype.startswith("application/x-www-form-urlencoded"):
            fields = urllib.parse.parse_qs(body.decode("utf-8", "replace"))
            text = fields.get("text", [""])[0]
        else:
            text = body.decode("utf-8", "replace")  # curl --data-binary @file /paste
        text = text.strip("\r\n")
        if not text:
            return self.redirect()
        item_id = f"{int(time.time())}-{secrets.token_hex(4)}"
        item_dir = os.path.join(DATA_DIR, item_id)
        os.makedirs(item_dir, exist_ok=True)
        with open(os.path.join(item_dir, "paste.txt"), "w", encoding="utf-8") as f:
            f.write(text)
        add_item({
            "id": item_id, "type": "text", "name": "paste.txt",
            "size": len(text.encode("utf-8")), "time": time.time(),
            "preview": text[:200],
        })
        self.redirect()

    def handle_upload(self):
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            return self.send_page("Expected multipart/form-data", 400,
                                  "text/plain; charset=utf-8")
        body = self.read_body()
        msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(
            b"Content-Type: " + ctype.encode("latin-1") + b"\r\n\r\n" + body)
        saved = 0
        for part in msg.iter_parts():
            filename = part.get_filename()
            if not filename:
                continue
            payload = part.get_payload(decode=True) or b""
            if not payload and not filename:
                continue
            name = safe_filename(filename)
            item_id = f"{int(time.time())}-{secrets.token_hex(4)}"
            item_dir = os.path.join(DATA_DIR, item_id)
            os.makedirs(item_dir, exist_ok=True)
            with open(os.path.join(item_dir, name), "wb") as f:
                f.write(payload)
            add_item({
                "id": item_id, "type": "file", "name": name,
                "size": len(payload), "time": time.time(),
            })
            saved += 1
        if not saved:
            return self.send_page("No file received", 400,
                                  "text/plain; charset=utf-8")
        self.redirect()

    def log_message(self, fmt, *args):
        sys.stderr.write(f"{self.address_string()} - {fmt % args}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Local paste bin: post text and files, list and download them.")
    parser.add_argument("port_pos", nargs="?", type=int, metavar="PORT",
                        help=argparse.SUPPRESS)  # legacy positional form
    parser.add_argument("-p", "--port", type=int, default=None,
                        help="port to listen on (default: 8080)")
    parser.add_argument("-b", "--bind", default="0.0.0.0",
                        help="address to bind (default: 0.0.0.0 — all interfaces)")
    args = parser.parse_args()
    port = args.port if args.port is not None else (args.port_pos or 8080)
    os.makedirs(DATA_DIR, exist_ok=True)
    server = ThreadingHTTPServer((args.bind, port), Handler)
    print(f"Paste bin running:")
    print(f"  local:   http://localhost:{port}")
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        print(f"  network: http://{s.getsockname()[0]}:{port}")
        s.close()
    except OSError:
        pass
    print(f"  data dir: {DATA_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
