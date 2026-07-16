"""End-to-end and unit tests. Run from the project root:

    python3 -m unittest discover tests
"""

import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pastebin import config, storage           # noqa: E402
from pastebin.handler import Handler           # noqa: E402


class TempDataMixin:
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="pastebin-test-")
        self._old = (config.DATA_DIR, config.INDEX_FILE)
        config.DATA_DIR = self._tmp
        config.INDEX_FILE = os.path.join(self._tmp, "index.json")

    def tearDown(self):
        config.DATA_DIR, config.INDEX_FILE = self._old
        shutil.rmtree(self._tmp, ignore_errors=True)


class TestStorage(TempDataMixin, unittest.TestCase):
    def test_add_get_remove(self):
        storage.add_item({"id": "a1", "type": "text", "name": "paste.txt",
                          "size": 5, "time": 0, "preview": "hello"})
        self.assertEqual(storage.get_item("a1")["preview"], "hello")
        storage.remove_item("a1")
        self.assertIsNone(storage.get_item("a1"))
        self.assertEqual(storage.load_index(), [])

    def test_safe_filename(self):
        self.assertEqual(storage.safe_filename("../../etc/passwd"), "passwd")
        self.assertEqual(storage.safe_filename("a b (v2) [x].txt"),
                         "a b (v2) [x].txt")
        self.assertEqual(storage.safe_filename("bad/na<me>.txt"), "na_me_.txt")
        self.assertEqual(storage.safe_filename(""), "unnamed")

    def test_human_size(self):
        self.assertEqual(storage.human_size(10), "10 B")
        self.assertEqual(storage.human_size(2048), "2.0 KB")
        self.assertEqual(storage.human_size(5 * 1024**3), "5.0 GB")


class TestServer(TempDataMixin, unittest.TestCase):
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
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data,
            headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_paste_and_raw(self):
        status, _ = self.request(
            "/paste", data=b"text=hello+test",
            headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 200)  # after redirect to /
        item = storage.load_index()[0]
        status, body = self.request(f"/raw/{item['id']}")
        self.assertEqual((status, body), (200, b"hello test"))

    def test_upload_download_delete(self):
        payload = os.urandom(1000)
        boundary = "testboundary123"
        body = (f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; '
                f'filename="blob.bin"\r\n'
                f"Content-Type: application/octet-stream\r\n\r\n"
                ).encode() + payload + f"\r\n--{boundary}--\r\n".encode()
        status, _ = self.request(
            "/upload", data=body,
            headers={"Content-Type":
                     f"multipart/form-data; boundary={boundary}"})
        self.assertEqual(status, 200)
        item = storage.load_index()[0]
        self.assertEqual(item["name"], "blob.bin")
        status, got = self.request(f"/file/{item['id']}/blob.bin?dl=1")
        self.assertEqual((status, got), (200, payload))
        self.request(f"/delete/{item['id']}", data=b"")
        status, _ = self.request(f"/file/{item['id']}/blob.bin")
        self.assertEqual(status, 404)

    def test_index_lists_items(self):
        self.request("/paste", data=b"text=abc",
                     headers={"Content-Type":
                              "application/x-www-form-urlencoded"})
        status, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Text paste", body)
        self.assertIn(b'Stored items <span class="count">1</span>', body)

    def test_unknown_route_404(self):
        self.assertEqual(self.request("/nonsense")[0], 404)


if __name__ == "__main__":
    unittest.main()
