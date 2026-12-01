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

    def get_with_cookie(self, path, cookie):
        conn = http.client.HTTPConnection(dash.HOST, self.srv.server_address[1], timeout=5)
        try:
            conn.request("GET", path, headers={"Cookie": cookie})
            resp = conn.getresponse()
            return resp, resp.read().decode("utf-8")
        finally:
            conn.close()

    def test_lang_cookie_chooses_the_page_language(self):
        # the server runs with lang="pl"; the cookie of the header switch overrides it per request
        _, page = self.get_with_cookie("/", "ctr-lang=en")
        self.assertIn('<html lang="en">', page)
        self.assertIn("loading…", page)
        _, page = self.get_with_cookie("/", "theme=x; ctr-lang=pl")
        self.assertIn('<html lang="pl">', page)
        self.assertIn("ładowanie…", page)
        for bad in ("ctr-lang=de", "ctr-lang=", 'ctr-lang="en', "garbage;;=="):
            _, page = self.get_with_cookie("/", bad)
            self.assertIn('<html lang="pl">', page, bad)  # unknown or broken -> the server's --lang
        _, body = self.get_with_cookie("/api/meta", "ctr-lang=en")
        self.assertEqual(json.loads(body)["lang"], "en")
        _, body = self.get_with_cookie("/api/meta", "")
        self.assertEqual(json.loads(body)["lang"], "pl")

    def test_page_has_the_language_switch(self):
        resp, body = self.get("/assets/dashboard.js")
        js = body.decode("utf-8")
        self.assertIn("ctr-lang=", js)
        self.assertIn("lang_switch", js)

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
        self.assertIn(f"Dashboard already running at http://localhost:{port}/, opening it", out)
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
        self.assertIn(f"port {self.port} is used by another program, using a free port", out)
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
        with open(path, "w", encoding="utf-8") as f:
            f.write("{}\n")
        os.utime(path, (mtime, mtime))
        return d

    def test_current_is_newest_main_transcript_of_the_cwd_project(self):
        with tempfile.TemporaryDirectory() as root:
            app, other = os.path.join(root, "my.app"), os.path.join(root, "other")
            d = self.make(root, project_slug(app), "old", 100)
            self.make(root, project_slug(app), "new", 200)
            self.make(root, project_slug(other), "newest", 300)
            sub = os.path.join(d, "old", "subagents")
            os.makedirs(sub)
            with open(os.path.join(sub, "agent-x.jsonl"), "w", encoding="utf-8") as f:
                f.write("{}\n")
            os.utime(os.path.join(sub, "agent-x.jsonl"), (400, 400))
            self.assertEqual(current_session(root, app), "new")
            self.assertEqual(current_session(root, os.path.join(root, "nothing")), None)

    def test_slug_rule(self):
        if os.name != "nt":  # on Windows a leading "/" gets the current drive in front
            self.assertEqual(project_slug("/home/me/my.app_2"), "-home-me-my-app-2")
        # Claude Code names the folder of C:\Users\x\proj "C--Users-x-proj" (checked on any OS)
        self.assertEqual(project_slug("C:\\Users\\x\\proj"), "C--Users-x-proj")
        self.assertEqual(project_slug("D:/work/my.app"), "D--work-my-app")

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


class PortSourceTest(unittest.TestCase):
    """--port > env CLAUDE_TOKEN_REPORT_PORT > saved dashboard_port > default"""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = os.path.join(self.tmp.name, "cfg", "settings.json")
        env = mock.patch.dict(os.environ, {"CLAUDE_TOKEN_REPORT_CONFIG": self.cfg})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(dash.PORT_ENV, None)

    def save(self, data):
        os.makedirs(os.path.dirname(self.cfg), exist_ok=True)
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_default_when_nothing_is_set(self):
        self.assertEqual(dash.resolve_port(), (dash.DEFAULT_PORT, None))

    def test_saved_setting(self):
        self.save({"dashboard_port": 9123})
        port, source = dash.resolve_port()
        self.assertEqual(port, 9123)
        self.assertIn("dashboard_port", source)

    def test_env_beats_saved(self):
        self.save({"dashboard_port": 9123})
        with mock.patch.dict(os.environ, {dash.PORT_ENV: "9456"}):
            port, source = dash.resolve_port()
        self.assertEqual(port, 9456)
        self.assertIn(dash.PORT_ENV, source)

    def test_invalid_values_warn_and_are_ignored(self):
        self.save({"dashboard_port": 70000})
        for bad in ("abc", "0", "65536", "-3"):
            out = io.StringIO()
            with mock.patch.dict(os.environ, {dash.PORT_ENV: bad}), contextlib.redirect_stdout(out):
                self.assertEqual(dash.resolve_port(), (dash.DEFAULT_PORT, None))
            self.assertEqual(out.getvalue().count("ignoring"), 2, bad)  # env line + saved line

    def test_save_port_keeps_report_settings(self):
        self.save({"level": "long", "elements": ["models"]})
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.DashboardServer, "serve_forever", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(io.StringIO()):
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            sock.close()
            main(["dashboard", "--dir", root, "--no-browser", "--port", str(port), "--save-port"])
        with open(self.cfg, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data, {"level": "long", "elements": ["models"], "dashboard_port": port})

    def test_save_port_needs_port(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main(["dashboard", "--no-browser", "--save-port"])
        self.assertFalse(os.path.exists(self.cfg))

    def test_saved_port_is_used_and_announced(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        self.save({"dashboard_port": port})
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(dash.DashboardServer, "serve_forever", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(out):
            main(["dashboard", "--dir", root, "--no-browser"])
        self.assertIn(f"http://127.0.0.1:{port}/", out.getvalue())
        self.assertIn(f"port {port} (saved setting dashboard_port)", out.getvalue())

    def test_foreign_program_on_saved_port_falls_back(self):
        with tempfile.TemporaryDirectory() as root, socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            port = busy.getsockname()[1]
            self.save({"dashboard_port": port})
            out = io.StringIO()
            with mock.patch.object(dash.DashboardServer, "serve_forever", side_effect=KeyboardInterrupt), \
                    contextlib.redirect_stdout(out):
                main(["dashboard", "--dir", root, "--no-browser"])
        self.assertIn("using a free port", out.getvalue())
        self.assertNotIn(f"127.0.0.1:{port}/", out.getvalue())


if __name__ == "__main__":
    unittest.main()
