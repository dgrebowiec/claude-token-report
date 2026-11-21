"""The dashboard server: serves the page and the ping endpoint, only on 127.0.0.1."""
import contextlib
import http.client
import io
import json
import os
import socket
import tempfile
import threading
import unittest
from unittest import mock

from token_report import __version__, i18n
from token_report.cli import main
from token_report.dashboard import server as dash


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.srv = dash.DashboardServer(0, root=cls.tmp.name, lang="pl")
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        conn = http.client.HTTPConnection(dash.HOST, self.srv.server_address[1], timeout=5)
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            return resp, resp.read()
        finally:
            conn.close()

    def test_index_page(self):
        i18n.set_lang("pl")
        resp, body = self.get("/")
        self.assertEqual(resp.status, 200)
        self.assertTrue(resp.getheader("Content-Type").startswith("text/html"))
        self.assertEqual(resp.getheader("Cache-Control"), "no-store")
        self.assertEqual(resp.getheader("X-Content-Type-Options"), "nosniff")
        page = body.decode("utf-8")
        self.assertIn('<html lang="pl">', page)
        self.assertIn("ładowanie…", page)
        self.assertNotIn("{{", page)

    def test_ping(self):
        resp, body = self.get("/api/ping")
        self.assertEqual(resp.status, 200)
        self.assertEqual(json.loads(body), {"ok": True, "version": __version__})
        self.assertEqual(resp.getheader("Cache-Control"), "no-store")

    def test_assets_outside_whitelist_are_404(self):
        for path in ("/assets/../cli.py", "/assets/..%2Fcli.py", "/assets/report.css",
                     "/assets/", "/nope", "/api/nope"):
            with self.subTest(path=path):
                resp, _ = self.get(path)
                self.assertEqual(resp.status, 404)
                self.assertEqual(resp.getheader("X-Content-Type-Options"), "nosniff")

    def test_page_assets(self):
        resp, body = self.get("/")
        page = body.decode("utf-8")
        for name, ctype in dash.ASSET_TYPES.items():
            with self.subTest(name=name):
                resp, body = self.get("/assets/" + name)
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.getheader("Content-Type"), ctype)
                self.assertEqual(resp.getheader("X-Content-Type-Options"), "nosniff")
                self.assertTrue(body)
                if name != "index.html":
                    self.assertIn(f'"/assets/{name}"', page)  # the page loads every listed file

    def test_assets_load_nothing_from_outside(self):
        """no URL in the page files except the SVG namespace (an identifier, never fetched)"""
        for name in dash.ASSET_TYPES:
            with self.subTest(name=name):
                with open(os.path.join(dash.ASSETS, name), encoding="utf-8") as f:
                    text = f.read().replace("http://www.w3.org/2000/svg", "")
                self.assertNotRegex(text, r"https?://|//[a-z0-9.-]+\.[a-z]{2,}/")

    def test_cancelled_request_prints_no_traceback(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            try:
                raise BrokenPipeError(32, "Broken pipe")
            except BrokenPipeError:
                self.srv.handle_error(None, ("127.0.0.1", 1))
        self.assertEqual(err.getvalue(), "")

    def test_binds_only_to_loopback(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")
        self.assertTrue(self.srv.url.startswith("http://127.0.0.1:"))


class MainTest(unittest.TestCase):
    def test_missing_dir_exits(self):
        with self.assertRaises(SystemExit) as cm:
            main(["dashboard", "--dir", "/nonexistent/xyz", "--no-browser"])
        self.assertIn("/nonexistent/xyz", str(cm.exception.code))

    def test_port_in_use_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as root, socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            port = busy.getsockname()[1]
            with self.assertRaises(SystemExit) as cm:
                main(["dashboard", "--dir", root, "--no-browser", "--port", str(port), "-l", "pl"])
        self.assertIn(f"port {port} jest zajęty", str(cm.exception.code))
        i18n.set_lang("en")

    def test_prints_url_and_stops_on_ctrl_c(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.DashboardServer, "serve_forever",
                                  side_effect=KeyboardInterrupt), \
                mock.patch.object(dash.webbrowser, "open") as browser, \
                contextlib.redirect_stdout(out):
            main(["dashboard", "--dir", root, "--no-browser"])
        browser.assert_not_called()
        self.assertRegex(out.getvalue(), r"http://127\.0\.0\.1:\d+/")
        self.assertIn("stopped", out.getvalue())

    def test_opens_browser_by_default(self):
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.DashboardServer, "serve_forever",
                                  side_effect=KeyboardInterrupt), \
                mock.patch.object(dash.webbrowser, "open") as browser, \
                contextlib.redirect_stdout(io.StringIO()):
            main(["dashboard", "--dir", root])
        browser.assert_called_once()
        self.assertTrue(browser.call_args[0][0].startswith("http://127.0.0.1:"))


if __name__ == "__main__":
    unittest.main()
