"""HTTP request handler and server entry point."""

import email.parser
import email.policy
import mimetypes
import os
import secrets
import shutil
import socket
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, storage
from .pages import render_index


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
        if length > config.MAX_UPLOAD:
            raise ValueError(
                f"Upload too large (limit {storage.human_size(config.MAX_UPLOAD)})")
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
            item = storage.get_item(parts[1])
            if item and item["type"] == "text":
                path = os.path.join(config.DATA_DIR, item["id"], "paste.txt")
                return self.send_file(path, "paste.txt",
                                      "text/plain; charset=utf-8", as_download)

        if parts[0] == "file" and len(parts) == 3:
            item = storage.get_item(parts[1])
            if item and item["type"] == "file":
                path = storage.item_path(item)
                ctype = (mimetypes.guess_type(item["name"])[0]
                         or "application/octet-stream")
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
        parts = [urllib.parse.unquote(p)
                 for p in self.path.split("?")[0].split("/") if p]
        try:
            if parts == ["paste"]:
                return self.handle_paste()
            if parts == ["upload"]:
                return self.handle_upload()
            if len(parts) == 2 and parts[0] == "delete":
                storage.remove_item(parts[1])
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
        item_dir = os.path.join(config.DATA_DIR, item_id)
        os.makedirs(item_dir, exist_ok=True)
        with open(os.path.join(item_dir, "paste.txt"), "w", encoding="utf-8") as f:
            f.write(text)
        storage.add_item({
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
            name = storage.safe_filename(filename)
            item_id = f"{int(time.time())}-{secrets.token_hex(4)}"
            item_dir = os.path.join(config.DATA_DIR, item_id)
            os.makedirs(item_dir, exist_ok=True)
            with open(os.path.join(item_dir, name), "wb") as f:
                f.write(payload)
            storage.add_item({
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


def serve(bind=config.DEFAULT_BIND, port=config.DEFAULT_PORT):
    os.makedirs(config.DATA_DIR, exist_ok=True)
    server = ThreadingHTTPServer((bind, port), Handler)
    print("Paste bin running:")
    print(f"  local:   http://localhost:{port}")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        print(f"  network: http://{s.getsockname()[0]}:{port}")
        s.close()
    except OSError:
        pass
    print(f"  data dir: {config.DATA_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
