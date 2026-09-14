"""Unit and end-to-end tests. Run from the project root:

    python3 -m unittest discover tests
"""

import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pastebin import config, storage           # noqa: E402
from pastebin.handler import Handler           # noqa: E402


class TempDataMixin:
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="pastebin-test-")
        self._old = config.DATA_DIR
        config.set_data_dir(self._tmp)
        storage.init_store(sweep=False)

    def tearDown(self):
        storage.clear_cache()
        config.set_data_dir(self._old)
        shutil.rmtree(self._tmp, ignore_errors=True)

    def write_legacy_item(self, item_id, filename, payload):
        """Create an item directory the way the pre-3.0 server did (no meta.json)."""
        d = os.path.join(config.DATA_DIR, item_id)
        os.makedirs(d, exist_ok=True)
        mode = "wb" if isinstance(payload, bytes) else "w"
        with open(os.path.join(d, filename), mode) as f:
            f.write(payload)
        return d


class TestStorage(TempDataMixin, unittest.TestCase):
    def test_store_text_and_trash_roundtrip(self):
        item = storage.store_text("hello\nworld\n", title="Greeting")
        self.assertEqual(item["preview"], "hello\nworld")
        self.assertEqual(item["lines"], 2)
        self.assertEqual(storage.get_item(item["id"])["title"], "Greeting")
        self.assertTrue(os.path.exists(os.path.join(config.DATA_DIR, item["id"], "meta.json")))

        trashed = storage.remove_item(item["id"])
        self.assertIn("deleted", trashed)
        self.assertIsNone(storage.get_item(item["id"]))
        self.assertEqual(storage.load_index(), [])
        self.assertEqual([t["id"] for t in storage.load_trash()], [item["id"]])
        self.assertTrue(os.path.isdir(os.path.join(config.TRASH_DIR, item["id"])))
        self.assertFalse(os.path.isdir(os.path.join(config.DATA_DIR, item["id"])))

        restored = storage.restore_item(item["id"])
        self.assertNotIn("deleted", restored)
        self.assertEqual(storage.get_item(item["id"])["title"], "Greeting")
        self.assertEqual(storage.load_trash(), [])
        self.assertIsNone(storage.restore_item(item["id"]))  # not in trash any more

    def test_empty_text_is_rejected(self):
        self.assertIsNone(storage.store_text("\r\n\n"))
        self.assertEqual(storage.load_index(), [])

    def test_purge_expired_only(self):
        keep = storage.store_text("keep")
        old = storage.store_text("old")
        storage.remove_item(keep["id"])
        storage.remove_item(old["id"])
        # Age one entry past the TTL by rewriting its deleted timestamp.
        with storage._lock:
            storage._trash[old["id"]]["deleted"] = time.time() - config.TRASH_TTL - 1
        self.assertEqual(storage.purge_trash(), 1)
        self.assertEqual([t["id"] for t in storage.load_trash()], [keep["id"]])
        self.assertFalse(os.path.exists(os.path.join(config.TRASH_DIR, old["id"])))
        self.assertEqual(storage.purge_trash(everything=True), 1)
        self.assertEqual(storage.load_trash(), [])

    def test_stream_upload_writes_exact_bytes(self):
        payload = os.urandom(3 * config.CHUNK + 17)
        item = storage.store_stream(io.BytesIO(payload), len(payload), "../x/blob.bin")
        self.assertEqual(item["name"], "blob.bin")
        self.assertEqual(item["size"], len(payload))
        with open(storage.item_path(item), "rb") as f:
            self.assertEqual(f.read(), payload)

    def test_truncated_stream_leaves_nothing_behind(self):
        with self.assertRaises(ValueError):
            storage.store_stream(io.BytesIO(b"short"), 100, "blob.bin")
        self.assertEqual(storage.load_index(), [])
        self.assertEqual([d for d in os.listdir(config.DATA_DIR) if not d.startswith(".")], [])

    def test_legacy_index_is_migrated(self):
        self.write_legacy_item("1700000000-aaaa0001", "paste.txt", "legacy text")
        self.write_legacy_item("1700000001-aaaa0002", "photo.jpg", b"\xff\xd8jpeg")
        legacy = [
            {"id": "1700000001-aaaa0002", "type": "file", "name": "photo.jpg",
             "size": 6, "time": 1700000001.0},
            {"id": "1700000000-aaaa0001", "type": "text", "name": "paste.txt",
             "size": 11, "time": 1700000000.0, "preview": "legacy text"},
            {"id": "1700000002-gone", "type": "text", "name": "paste.txt",
             "size": 1, "time": 1700000002.0, "preview": "x"},   # directory missing
        ]
        with open(config.LEGACY_INDEX, "w") as f:
            json.dump(legacy, f)

        storage.init_store(sweep=False)

        self.assertEqual([i["id"] for i in storage.load_index()],
                         ["1700000001-aaaa0002", "1700000000-aaaa0001"])
        self.assertEqual(storage.get_item("1700000000-aaaa0001")["preview"], "legacy text")
        self.assertTrue(os.path.exists(os.path.join(config.DATA_DIR, "1700000000-aaaa0001", "meta.json")))
        self.assertFalse(os.path.exists(config.LEGACY_INDEX))
        self.assertTrue(os.path.exists(config.LEGACY_INDEX + ".bak"))

    def test_directory_without_meta_is_reconstructed(self):
        self.write_legacy_item("1700000010-bbbb0001", "paste.txt", "rebuilt\ntext\n")
        self.write_legacy_item("1700000011-bbbb0002", "archive.zip", b"PK\x03\x04")
        os.makedirs(os.path.join(config.DATA_DIR, "1700000012-empty"))  # nothing inside

        storage.init_store(sweep=False)

        text = storage.get_item("1700000010-bbbb0001")
        self.assertEqual((text["type"], text["preview"], text["lines"], text["time"]),
                         ("text", "rebuilt\ntext", 2, 1700000010.0))
        blob = storage.get_item("1700000011-bbbb0002")
        self.assertEqual((blob["type"], blob["name"], blob["size"]), ("file", "archive.zip", 4))
        self.assertIsNone(storage.get_item("1700000012-empty"))
        self.assertEqual(len(storage.load_index()), 2)

    def test_safe_filename(self):
        self.assertEqual(storage.safe_filename("../../etc/passwd"), "passwd")
        self.assertEqual(storage.safe_filename("a b (v2) [x].txt"), "a b (v2) [x].txt")
        self.assertEqual(storage.safe_filename("bad/na<me>.txt"), "na_me_.txt")
        self.assertEqual(storage.safe_filename(""), "unnamed")

    def test_download_name(self):
        text = {"id": "1-abc", "type": "text", "title": ""}
        self.assertEqual(storage.download_name(text), "paste-1-abc.txt")
        self.assertEqual(storage.download_name({**text, "title": "My notes / draft"}),
                         "My-notes-draft.txt")
        self.assertEqual(storage.download_name({**text, "title": "notes.md"}), "notes.md")
        self.assertEqual(storage.download_name({"type": "file", "name": "a.zip"}), "a.zip")

    def test_human_size(self):
        self.assertEqual(storage.human_size(10), "10 B")
        self.assertEqual(storage.human_size(2048), "2 KB")
        self.assertEqual(storage.human_size(1536), "1.5 KB")
        self.assertEqual(storage.human_size(5 * 1024**3), "5 GB")


class TestServer(TempDataMixin, unittest.TestCase):
    JSON = {"Accept": "application/json"}
    FORM = {"Content-Type": "application/x-www-form-urlencoded"}

    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def request(self, path, data=None, headers=None, method=None):
        """Returns (status, body, headers). Redirects are followed like a browser."""
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data,
            headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def api(self, path, data=None, method=None, headers=None):
        status, body, _ = self.request(path, data, {**self.JSON, **(headers or {})}, method)
        return status, json.loads(body)

    def upload(self, name, payload):
        status, j = self.api(f"/upload/{name}", data=payload, method="PUT")
        self.assertEqual(status, 200)
        return j["item"]

    # -- pastes

    def test_paste_form_redirects_and_raw(self):
        status, _, _ = self.request("/paste", data=b"text=hello+test", headers=self.FORM)
        self.assertEqual(status, 200)  # 303 back to /, followed by urllib
        item = storage.load_index()[0]
        status, body, _ = self.request(f"/raw/{item['id']}")
        self.assertEqual((status, body), (200, b"hello test"))

    def test_paste_json_with_title(self):
        status, j = self.api("/paste", data=b"text=print(1)&title=Snippet.py", headers=self.FORM)
        self.assertEqual(status, 200)
        self.assertTrue(j["ok"])
        self.assertEqual((j["item"]["title"], j["item"]["lines"]), ("Snippet.py", 1))
        status, body, hdrs = self.request(f"/raw/{j['item']['id']}?dl=1")
        self.assertEqual(body, b"print(1)")
        self.assertIn("attachment; filename*=UTF-8''Snippet.py", hdrs["Content-Disposition"])

    def test_paste_raw_body_with_form_content_type(self):
        # curl --data-binary labels a raw body as form-urlencoded; it must be kept verbatim.
        status, j = self.api("/paste?title=via-curl", data=b"a=b&c\nline two", headers=self.FORM)
        self.assertEqual(status, 200)
        self.assertEqual(j["item"]["preview"], "a=b&c\nline two")
        self.assertEqual(j["item"]["title"], "via-curl")

    def test_empty_paste_rejected(self):
        status, j = self.api("/paste", data=b"text=%0A", headers=self.FORM)
        self.assertEqual((status, j["ok"]), (400, False))

    # -- files

    def test_multipart_upload_download_delete(self):
        payload = os.urandom(1000)
        boundary = "testboundary123"
        body = (f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="blob.bin"\r\n'
                f"Content-Type: application/octet-stream\r\n\r\n"
                ).encode() + payload + f"\r\n--{boundary}--\r\n".encode()
        status, _, _ = self.request(
            "/upload", data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        self.assertEqual(status, 200)
        item = storage.load_index()[0]
        self.assertEqual(item["name"], "blob.bin")
        status, got, _ = self.request(f"/file/{item['id']}/blob.bin?dl=1")
        self.assertEqual((status, got), (200, payload))
        self.request(f"/delete/{item['id']}", data=b"")          # legacy form delete
        self.assertEqual(self.request(f"/file/{item['id']}/blob.bin")[0], 404)
        self.assertEqual([t["id"] for t in storage.load_trash()], [item["id"]])

    def test_streamed_put_upload(self):
        payload = os.urandom(50_000)
        item = self.upload("big%20file.bin", payload)
        self.assertEqual((item["name"], item["size"]), ("big file.bin", len(payload)))
        status, got, hdrs = self.request(f"/file/{item['id']}/big%20file.bin")
        self.assertEqual((status, got), (200, payload))
        self.assertEqual(hdrs["Accept-Ranges"], "bytes")
        self.assertEqual(hdrs["X-Content-Type-Options"], "nosniff")

    def test_upload_too_large(self):
        old = config.MAX_UPLOAD
        config.MAX_UPLOAD = 10
        try:
            status, j = self.api("/upload/x.bin", data=b"x" * 11, method="PUT")
        finally:
            config.MAX_UPLOAD = old
        self.assertEqual(status, 413)
        self.assertIn("too large", j["error"])
        self.assertEqual(storage.load_index(), [])

    def test_html_upload_is_not_rendered_inline(self):
        item = self.upload("page.html", b"<script>alert(1)</script>")
        _, _, inline = self.request(f"/file/{item['id']}/page.html")
        self.assertTrue(inline["Content-Type"].startswith("text/plain"))
        _, _, download = self.request(f"/file/{item['id']}/page.html?dl=1")
        self.assertTrue(download["Content-Type"].startswith("text/html"))

    def test_range_requests_and_head(self):
        payload = bytes(range(256)) * 4
        item = self.upload("r.bin", payload)
        url = f"/file/{item['id']}/r.bin"

        status, body, hdrs = self.request(url, headers={"Range": "bytes=0-99"})
        self.assertEqual((status, body), (206, payload[:100]))
        self.assertEqual(hdrs["Content-Range"], "bytes 0-99/1024")

        status, body, _ = self.request(url, headers={"Range": "bytes=-100"})
        self.assertEqual((status, body), (206, payload[-100:]))

        status, body, hdrs = self.request(url, headers={"Range": "bytes=1000-"})
        self.assertEqual((status, body), (206, payload[1000:]))
        self.assertEqual(hdrs["Content-Range"], "bytes 1000-1023/1024")

        status, body, hdrs = self.request(url, headers={"Range": "bytes=2000-"})
        self.assertEqual((status, body), (416, b""))
        self.assertEqual(hdrs["Content-Range"], "bytes */1024")

        status, body, hdrs = self.request(url, method="HEAD")
        self.assertEqual((status, body, hdrs["Content-Length"]), (200, b"", "1024"))

    # -- zip

    def test_zip_download(self):
        blob = os.urandom(2000)
        f = self.upload("blob.bin", blob)
        _, a = self.api("/paste", data=b"text=alpha&title=notes.md", headers=self.FORM)
        _, b = self.api("/paste", data=b"text=beta&title=notes.md", headers=self.FORM)
        ids = ",".join([f["id"], a["item"]["id"], b["item"]["id"], "missing"])

        status, body, hdrs = self.request(f"/zip?ids={ids}")
        self.assertEqual(status, 200)
        self.assertEqual(hdrs["Content-Type"], "application/zip")
        self.assertIn('filename="pastebin-', hdrs["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            self.assertEqual(sorted(z.namelist()), ["blob.bin", "notes-2.md", "notes.md"])
            self.assertEqual(z.read("blob.bin"), blob)
            self.assertEqual({z.read("notes.md"), z.read("notes-2.md")}, {b"alpha", b"beta"})
            self.assertEqual(z.getinfo("blob.bin").compress_type, zipfile.ZIP_DEFLATED)

        self.assertEqual(self.api("/zip?ids=missing")[0], 404)

    # -- trash API

    def test_trash_lifecycle(self):
        item = self.upload("t.bin", b"data")
        status, j = self.api(f"/api/items/{item['id']}", method="DELETE")
        self.assertEqual((status, j["ok"]), (200, True))
        self.assertIn("deleted", j["item"])
        self.assertEqual(self.request(f"/file/{item['id']}/t.bin")[0], 404)

        _, trash = self.api("/api/trash")
        self.assertEqual([t["id"] for t in trash], [item["id"]])
        _, everything = self.api("/api/all")
        self.assertEqual((everything["items"], len(everything["trash"])), ([], 1))

        status, j = self.api(f"/api/items/{item['id']}/restore", data=b"", method="POST")
        self.assertEqual(status, 200)
        self.assertNotIn("deleted", j["item"])
        self.assertEqual(self.request(f"/file/{item['id']}/t.bin")[1], b"data")
        self.assertEqual(self.api(f"/api/items/{item['id']}/restore", data=b"", method="POST")[0], 404)

        self.api(f"/api/items/{item['id']}", method="DELETE")
        status, j = self.api(f"/api/trash/{item['id']}", method="DELETE")
        self.assertEqual((status, j["item"]["name"]), (200, "t.bin"))
        self.assertFalse(os.path.exists(os.path.join(config.TRASH_DIR, item["id"])))
        self.assertEqual(self.api(f"/api/trash/{item['id']}", method="DELETE")[0], 404)
        self.assertEqual(self.api(f"/api/items/{item['id']}", method="DELETE")[0], 404)

    def test_empty_trash(self):
        for i in range(3):
            it = self.upload(f"f{i}.bin", b"x")
            self.api(f"/api/items/{it['id']}", method="DELETE")
        status, j = self.api("/api/trash", method="DELETE")
        self.assertEqual((status, j["purged"]), (200, 3))
        self.assertEqual(self.api("/api/trash")[1], [])
        self.assertEqual(os.listdir(config.TRASH_DIR), [])

    # -- page

    def test_index_page_embeds_state(self):
        _, j = self.api("/paste", data=b"text=abc+%3C%2Fscript%3E&title=T1", headers=self.FORM)
        status, body, hdrs = self.request("/")
        self.assertEqual(status, 200)
        self.assertTrue(hdrs["Content-Type"].startswith("text/html"))
        page = body.decode()
        for placeholder in ("__HOST__", "__STATE__", "__MAX__", "__TRASH_H__", "__TRASH_TTL__"):
            self.assertNotIn(placeholder, page)
        self.assertIn(f"127.0.0.1:{self.port}", page)
        self.assertIn('"title": "T1"', page)
        self.assertIn("<\\/script>", page)      # embedded JSON cannot break out of its tag
        self.assertNotIn("abc </script>", page)
        self.assertIn("up to 500 MB per file", page)

    def test_unknown_routes_404(self):
        self.assertEqual(self.request("/nonsense")[0], 404)
        self.assertEqual(self.request("/raw/nope")[0], 404)
        self.assertEqual(self.api("/nonsense", data=b"", method="POST")[0], 404)
        self.assertEqual(self.api("/api/items/nope", method="DELETE")[0], 404)


if __name__ == "__main__":
    unittest.main()
