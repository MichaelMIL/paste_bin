"""HTTP request handler and server entry point."""

import email.parser
import email.policy
import json
import mimetypes
import os
import re
import socket
import sys
import time
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, config, storage
from .pages import render_index


class ChunkedWriter:
    """Wraps a socket file so zipfile can stream into an HTTP chunked response."""

    def __init__(self, raw):
        self.raw = raw

    def write(self, data):
        if data:
            self.raw.write(b"%x\r\n" % len(data) + data + b"\r\n")
        return len(data)

    def flush(self):
        self.raw.flush()

    def finish(self):
        self.raw.write(b"0\r\n\r\n")
        self.raw.flush()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = f"PasteBin/{__version__}"
    head_only = False

    # -- helpers

    def wants_json(self):
        return "application/json" in self.headers.get("Accept", "")

    def send_page(self, body, status=200, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not self.head_only:
            self.wfile.write(data)

    def send_json(self, obj, status=200):
        self.send_page(json.dumps(obj), status, "application/json; charset=utf-8")

    def fail(self, msg, status=400):
        if self.wants_json():
            return self.send_json({"ok": False, "error": msg}, status)
        return self.send_page(msg, status, "text/plain; charset=utf-8")

    def done(self, item=None, **extra):
        """Success reply: JSON for API clients, redirect back to / for plain forms."""
        if self.wants_json():
            return self.send_json({"ok": True, "item": item, **extra})
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def content_length(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Bad Content-Length header")
        if length > config.MAX_UPLOAD:
            self.close_connection = True
            raise ValueError(
                f"Upload too large (limit {storage.human_size(config.MAX_UPLOAD)})")
        return length

    def read_body(self):
        return self.rfile.read(self.content_length())

    def split_path(self):
        parsed = urllib.parse.urlsplit(self.path)
        parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]
        return parts, urllib.parse.parse_qs(parsed.query)

    # -- GET / HEAD

    def do_HEAD(self):
        self.head_only = True
        self.do_GET()

    def do_GET(self):
        parts, query = self.split_path()
        as_download = query.get("dl") == ["1"]

        if not parts:
            return self.send_page(render_index(self.headers.get("Host", "")))

        if parts == ["api", "items"]:
            return self.send_json(storage.load_index())
        if parts == ["api", "trash"]:
            return self.send_json(storage.load_trash())
        if parts == ["api", "all"]:
            return self.send_json({"items": storage.load_index(),
                                   "trash": storage.load_trash()})

        if parts == ["zip"]:
            ids = [i for i in ",".join(query.get("ids", [])).split(",") if i]
            return self.send_zip(ids)

        if parts[0] == "raw" and len(parts) == 2:
            item = storage.get_item(parts[1])
            if item and item["type"] == "text":
                return self.send_file(storage.item_path(item), storage.download_name(item),
                                      "text/plain; charset=utf-8", as_download)

        if parts[0] == "file" and len(parts) == 3:
            item = storage.get_item(parts[1])
            if item and item["type"] == "file":
                ctype = mimetypes.guess_type(item["name"])[0] or "application/octet-stream"
                return self.send_file(storage.item_path(item), item["name"], ctype, as_download)

        self.fail("Not found", 404)

    def send_file(self, path, name, ctype, as_download):
        """Serve a stored file, honouring single byte ranges (206 / 416) and HEAD."""
        try:
            f = open(path, "rb")
        except OSError:
            return self.fail("File missing on disk", 404)
        if not as_download and (ctype.startswith("text/html") or "svg" in ctype or "xml" in ctype):
            ctype = "text/plain; charset=utf-8"  # never render uploaded markup inline
        with f:
            size = os.fstat(f.fileno()).st_size
            start, end, status = 0, size - 1, 200
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
                else:                                   # suffix range: last N bytes
                    start = max(size - int(m.group(2)), 0)
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206
            length = max(end - start + 1, 0)
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("X-Content-Type-Options", "nosniff")
            disp = "attachment" if as_download else "inline"
            self.send_header("Content-Disposition",
                             f"{disp}; filename*=UTF-8''{urllib.parse.quote(name)}")
            self.end_headers()
            if self.head_only:
                return
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(config.CHUNK, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def send_zip(self, ids):
        """Stream several items as one zip (chunked, nothing buffered in memory)."""
        items = [it for it in (storage.get_item(i) for i in ids) if it]
        if not items:
            return self.fail("No such items", 404)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Content-Disposition", f'attachment; filename="pastebin-{stamp}.zip"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.head_only:
            return
        out = ChunkedWriter(self.wfile)
        used = set()
        with zipfile.ZipFile(out, "w") as z:
            for it in items:
                name = storage.download_name(it)
                base, ext = os.path.splitext(name)
                n = 1
                while name in used:
                    n += 1
                    name = f"{base}-{n}{ext}"
                used.add(name)
                method = (zipfile.ZIP_STORED if ext.lower().lstrip(".") in config.STORED_EXTS
                          else zipfile.ZIP_DEFLATED)
                try:
                    z.write(storage.item_path(it), name, compress_type=method)
                except OSError:
                    continue  # vanished from disk; skip it
        out.finish()
        self.log_message("zipped %d item(s)", len(items))

    # -- POST / PUT / DELETE

    def do_POST(self):
        parts, query = self.split_path()
        try:
            if parts == ["paste"]:
                return self.handle_paste(query)
            if parts == ["upload"]:
                return self.handle_multipart()
            if len(parts) == 2 and parts[0] == "upload":
                return self.handle_stream(parts[1])
            if len(parts) == 2 and parts[0] == "delete":
                return self.handle_delete(parts[1])
            if len(parts) == 4 and parts[:2] == ["api", "items"] and parts[3] == "restore":
                item = storage.restore_item(parts[2])
                return self.done(item) if item else self.fail("Not in trash", 404)
        except ValueError as e:
            return self.fail(str(e), 413 if "too large" in str(e) else 400)
        self.fail("Not found", 404)

    def do_PUT(self):
        parts, _ = self.split_path()
        try:
            if len(parts) == 2 and parts[0] == "upload":
                return self.handle_stream(parts[1])
            if parts == ["paste"]:
                return self.handle_paste({})
        except ValueError as e:
            return self.fail(str(e), 413 if "too large" in str(e) else 400)
        self.fail("Not found", 404)

    def do_DELETE(self):
        parts, _ = self.split_path()
        if len(parts) == 3 and parts[:2] == ["api", "items"]:
            return self.handle_delete(parts[2])
        if len(parts) == 2 and parts[0] == "delete":
            return self.handle_delete(parts[1])
        if parts == ["api", "trash"]:
            return self.done(purged=storage.purge_trash(everything=True))
        if len(parts) == 3 and parts[:2] == ["api", "trash"]:
            item = storage.purge_item(parts[2])
            return self.done(item) if item else self.fail("Not in trash", 404)
        self.fail("Not found", 404)

    def handle_delete(self, item_id):
        item = storage.remove_item(item_id)
        if item is None:
            return self.fail("No such item", 404)
        self.done(item)

    def handle_paste(self, query):
        body = self.read_body()
        ctype = self.headers.get("Content-Type", "")
        title = query.get("title", [""])[0]
        text = body.decode("utf-8", "replace")
        if ctype.startswith("application/x-www-form-urlencoded"):
            # The browser form sends text=...&title=...; curl --data-binary also
            # claims this content type but sends the raw text, so only trust the
            # parsed fields when a real "text" field is present.
            fields = urllib.parse.parse_qs(text, keep_blank_values=True)
            if "text" in fields:
                text = fields["text"][0]
                title = fields.get("title", [title])[0]
        item = storage.store_text(text, title)
        if item is None:
            return self.fail("Empty paste", 400)
        self.done(item)

    def handle_stream(self, filename):
        """PUT /upload/<name>: raw body streamed straight to disk (browser JS and curl -T)."""
        if not filename.strip():
            return self.fail("Missing file name", 400)
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            self.close_connection = True
            return self.fail("Chunked uploads are not supported; send Content-Length", 411)
        item = storage.store_stream(self.rfile, self.content_length(), filename)
        self.log_message("stored %s (%s)", item["name"], storage.human_size(item["size"]))
        self.done(item)

    def handle_multipart(self):
        """POST /upload with multipart/form-data (no-JS fallback form and curl -F)."""
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            return self.fail("Expected multipart/form-data", 400)
        body = self.read_body()
        msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(
            b"Content-Type: " + ctype.encode("latin-1") + b"\r\n\r\n" + body)
        last = None
        for part in msg.iter_parts():
            filename = part.get_filename()
            if not filename:
                continue
            last = storage.store_bytes(part.get_payload(decode=True) or b"", filename)
        if last is None:
            return self.fail("No file received", 400)
        self.done(last)

    # -- misc

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError, TimeoutError):
            pass  # client went away mid-transfer; nothing to do

    def log_message(self, fmt, *args):
        sys.stderr.write(f"{self.address_string()} - {fmt % args}\n")


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return None


def serve(bind=config.DEFAULT_BIND, port=config.DEFAULT_PORT):
    sys.stdout.reconfigure(line_buffering=True)   # keep output visible when redirected
    os.makedirs(config.DATA_DIR, exist_ok=True)
    storage.init_store()
    server = ThreadingHTTPServer((bind, port), Handler)
    server.daemon_threads = True
    ip = lan_ip()
    host = ip or "localhost"
    print("Paste bin running:")
    print(f"  local:    http://localhost:{port}")
    if ip:
        print(f"  network:  http://{ip}:{port}")
    print(f"  data dir: {config.DATA_DIR}  ({len(storage.load_index())} items, "
          f"{len(storage.load_trash())} in trash)")
    print(f"  curl:     curl --data-binary @file.txt http://{host}:{port}/paste")
    print(f"            curl -T file.zip http://{host}:{port}/upload/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
