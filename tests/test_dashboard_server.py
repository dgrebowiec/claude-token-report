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
from token_report.transcripts import current_session, project_slug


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
        self.assertEqual(json.loads(body), {"app": "claude-token-report", "ok": True,
                                            "version": __version__, "private": False, "days": None})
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
    def setUp(self):  # never touch the real default port: a dashboard of the owner may run there
        patcher = mock.patch.object(dash, "DEFAULT_PORT", 0)
        patcher.start()
        self.addCleanup(patcher.stop)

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


class ReuseTest(unittest.TestCase):
    def serve(self, **kw):
        tmp = tempfile.TemporaryDirectory()
        srv = dash.DashboardServer(0, root=tmp.name, **kw)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv, srv.server_address[1]

    def run_main(self, *argv):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.webbrowser, "open") as browser, \
                mock.patch.object(dash.DashboardServer, "serve_forever") as serve, \
                contextlib.redirect_stdout(out):
            main(["dashboard", "--dir", root, *argv])
        return out.getvalue(), browser, serve

    def test_probe_recognises_our_dashboard_only(self):
        _, port = self.serve()
        self.assertEqual(dash.probe(port)["app"], "claude-token-report")
        with socket.socket() as foreign:  # accepts the connection, never answers
            foreign.bind(("127.0.0.1", 0))
            foreign.listen(1)
            self.assertIsNone(dash.probe(foreign.getsockname()[1], timeout=0.2))
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            closed = free.getsockname()[1]
        self.assertIsNone(dash.probe(closed))

    def test_running_dashboard_is_reused_and_opened(self):
        _, port = self.serve()
        out, browser, serve = self.run_main("--port", str(port))
        self.assertIn(f"Dashboard already running at http://localhost:{port}/ — opening it", out)
        browser.assert_called_once_with(f"http://localhost:{port}/")
        serve.assert_not_called()

    def test_reuse_with_no_browser_and_session(self):
        _, port = self.serve()
        out, browser, _ = self.run_main("--port", str(port), "--no-browser", "--session", "nope")
        browser.assert_not_called()
        self.assertIn("no session found", out)

    def test_private_request_does_not_reuse_a_public_server(self):
        _, port = self.serve()
        with self.assertRaises(SystemExit) as cm:
            self.run_main("--port", str(port), "--private")
        self.assertIn("--private", str(cm.exception.code))

    def test_private_server_is_reused_by_any_request(self):
        _, port = self.serve(private=True)
        out, _, serve = self.run_main("--port", str(port), "--private", "--no-browser")
        self.assertIn("already running", out)
        serve.assert_not_called()

    def test_foreign_port_keeps_the_error_and_suggests_port(self):
        with tempfile.TemporaryDirectory() as root, socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            port = busy.getsockname()[1]
            with self.assertRaises(SystemExit) as cm:
                main(["dashboard", "--dir", root, "--no-browser", "--port", str(port)])
        self.assertIn("another program", str(cm.exception.code))
        self.assertIn("--port", str(cm.exception.code))


class DefaultPortTest(unittest.TestCase):
    """no --port: DEFAULT_PORT is tried first (a free port stands in for 8765 here)"""

    def setUp(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        patcher = mock.patch.object(dash, "DEFAULT_PORT", self.port)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_main(self, *argv):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.webbrowser, "open"), \
                mock.patch.object(dash.DashboardServer, "serve_forever") as serve, \
                contextlib.redirect_stdout(out):
            main(["dashboard", "--dir", root, "--no-browser", *argv])
        return out.getvalue(), serve

    def test_default_port_is_8765(self):
        self.assertIn(f"default {self.port}", dash.build_parser().format_help())

    def test_free_default_port_is_used(self):
        out, serve = self.run_main()
        self.assertIn(f"http://127.0.0.1:{self.port}/", out)
        serve.assert_called_once()

    def test_our_dashboard_on_the_default_port_is_reused(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        srv = dash.DashboardServer(self.port, root=tmp.name)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        out, serve = self.run_main()
        self.assertIn(f"already running at http://localhost:{self.port}/", out)
        serve.assert_not_called()

    def test_foreign_program_on_the_default_port_falls_back_to_a_free_port(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", self.port))
            busy.listen(1)
            out, serve = self.run_main()
        self.assertIn(f"port {self.port} is used by another program — using a free port", out)
        self.assertNotIn(f"127.0.0.1:{self.port}/", out)
        self.assertRegex(out, r"dashboard: http://127\.0\.0\.1:\d+/")
        serve.assert_called_once()

    def test_explicit_port_stays_strict(self):
        with tempfile.TemporaryDirectory() as root, socket.socket() as busy:
            busy.bind(("127.0.0.1", self.port))
            busy.listen(1)
            with self.assertRaises(SystemExit) as cm:
                main(["dashboard", "--dir", root, "--no-browser", "--port", str(self.port)])
        self.assertIn("another program", str(cm.exception.code))

    def test_private_request_with_a_public_server_on_the_default_port_gets_its_own_port(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        srv = dash.DashboardServer(self.port, root=tmp.name)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        out, serve = self.run_main("--private")
        self.assertIn("starting a private one on a free port", out)
        serve.assert_called_once()


class SessionOptionTest(unittest.TestCase):
    def setUp(self):  # never touch the real default port: a dashboard of the owner may run there
        patcher = mock.patch.object(dash, "DEFAULT_PORT", 0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make(self, root, slug, sid, mtime):
        d = os.path.join(root, slug)
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, sid + ".jsonl")
        with open(path, "w") as f:
            f.write("{}\n")
        os.utime(path, (mtime, mtime))
        return d

    def test_current_is_newest_main_transcript_of_the_cwd_project(self):
        with tempfile.TemporaryDirectory() as root:
            d = self.make(root, "-tmp-my-app", "old", 100)
            self.make(root, "-tmp-my-app", "new", 200)
            self.make(root, "-tmp-other", "newest", 300)
            sub = os.path.join(d, "old", "subagents")
            os.makedirs(sub)
            with open(os.path.join(sub, "agent-x.jsonl"), "w") as f:
                f.write("{}\n")
            os.utime(os.path.join(sub, "agent-x.jsonl"), (400, 400))
            self.assertEqual(current_session(root, "/tmp/my.app"), "new")
            self.assertEqual(current_session(root, "/tmp/nothing"), None)

    def test_slug_rule(self):
        self.assertEqual(project_slug("/home/me/my.app_2"), "-home-me-my-app-2")

    def test_session_url_and_browser(self):
        with tempfile.TemporaryDirectory() as root:
            self.make(root, project_slug(os.getcwd()), "abc-123", 100)
            out = io.StringIO()
            with mock.patch.object(dash.webbrowser, "open") as browser, \
                    mock.patch.object(dash.DashboardServer, "serve_forever",
                                      side_effect=KeyboardInterrupt), \
                    contextlib.redirect_stdout(out):
                main(["dashboard", "--dir", root, "--session", "current"])
            self.assertTrue(browser.call_args[0][0].endswith("/#/session/abc-123"))
            self.assertIn("#/session/abc-123", out.getvalue())

    def test_no_session_opens_overview(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.webbrowser, "open") as browser, \
                mock.patch.object(dash.DashboardServer, "serve_forever",
                                  side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(out):
            main(["dashboard", "--dir", root, "--session", "current"])
        self.assertIn("no session found", out.getvalue())
        self.assertTrue(browser.call_args[0][0].endswith("/"))


if __name__ == "__main__":
    unittest.main()
