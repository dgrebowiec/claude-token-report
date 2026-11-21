"""`claude-token-report dashboard`: a small HTTP server on 127.0.0.1 that serves the dashboard page.

The transcripts hold the content of conversations, so the server binds only to the loopback
address; there is no option to listen anywhere else.
"""
from __future__ import annotations

import argparse
import errno
import json
import os
import sys
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional, Sequence
from urllib.parse import parse_qs, unquote, urlsplit

from .. import __version__, i18n
from ..i18n import L
from ..transcripts import default_root
from .api import ENDPOINTS, DataStore, FilterError

HOST = "127.0.0.1"
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "assets", "dashboard")

# the only files /assets/<name> serves; anything else is a 404, so no path can leave the folder
ASSET_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "dashboard.css": "text/css; charset=utf-8",
    "charts.js": "text/javascript; charset=utf-8",
    "dashboard.js": "text/javascript; charset=utf-8",
    "views.js": "text/javascript; charset=utf-8",
}


def _prog_name() -> str:
    name = os.path.basename(sys.argv[0])
    base = "python3 -m token_report" if name == "__main__.py" else name or "claude-token-report"
    return base + " dashboard"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=_prog_name(),
        description=L(
            "Interaktywny dashboard w przeglądarce. Lokalny serwer na 127.0.0.1 działa, dopóki\n"
            "polecenie jest uruchomione (Ctrl+C kończy). Niczego nie wysyła, nie zużywa tokenów.",
            "Interactive dashboard in the browser. A local server on 127.0.0.1 runs as long as\n"
            "the command does (Ctrl+C stops it). Sends nothing, uses no tokens."),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=0, metavar="N",
                    help=L("port serwera (domyślnie 0, czyli dowolny wolny)",
                           "server port (default 0: any free port)"))
    ap.add_argument("--no-browser", action="store_true",
                    help=L("nie otwieraj przeglądarki, tylko wypisz adres",
                           "don't open the browser, only print the address"))
    ap.add_argument("--days", type=int, metavar="N",
                    help=L("wczytaj tylko ostatnie N dni (domyślnie cała historia)",
                           "load only the last N days (default: the whole history)"))
    ap.add_argument("--dir", metavar=L("KATALOG", "DIR"),
                    help=L("katalog transkryptów (domyślnie ~/.claude/projects)",
                           "transcripts dir (default ~/.claude/projects)"))
    ap.add_argument("--private", action="store_true",
                    help=L("ukryj nazwy projektów i treść próśb", "hide project names and prompt text"))
    ap.add_argument("-l", "--lang", choices=i18n.SUPPORTED, default="en",
                    help=L("język: en (domyślnie) albo pl", "language: en (default) or pl"))
    return ap


class Handler(BaseHTTPRequestHandler):
    server_version = "claude-token-report"
    sys_version = ""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 — stdlib signature
        pass  # keep the terminal quiet; errors are answered to the browser

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, data: object, status: int = HTTPStatus.OK) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _not_found(self) -> None:
        self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def _asset(self, name: str) -> None:
        ctype = ASSET_TYPES.get(name)
        if ctype is None:
            self._not_found()
            return
        with open(os.path.join(ASSETS, name), "rb") as f:
            body = f.read()
        if name == "index.html":
            body = (body.decode("utf-8")
                    .replace("{{lang}}", self.server.lang)  # type: ignore[attr-defined]
                    .replace("{{loading}}", L("ładowanie…", "loading…"))
                    .encode("utf-8"))
        self._send(HTTPStatus.OK, body, ctype)

    def _api(self, name: str, query: str) -> None:
        store: DataStore = self.server.store  # type: ignore[attr-defined]
        try:
            params = parse_qs(query, keep_blank_values=True, strict_parsing=False)
            if name == "meta":
                if params:
                    raise FilterError(L("/api/meta nie ma parametrów",
                                        "/api/meta takes no parameters"))
                self._json(store.meta())
            elif name == "sessions":
                self._json(store.sessions_list(params))
            elif name == "trends":
                self._json(store.trends(params))
            elif name == "work":
                self._json(store.work(params))
            elif name.startswith("session/"):
                ident = unquote(name[len("session/"):])
                try:
                    self._json(store.session(ident, params))
                except KeyError:
                    self._json({"error": L(f"nie znaleziono sesji '{ident}'",
                                           f"no session matching '{ident}'")},
                               HTTPStatus.NOT_FOUND)
            else:
                self._json(store.endpoint(name, params))
        except FilterError as e:
            self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)

    def _host_ok(self) -> bool:
        """only requests addressed to this server by its loopback name: a page from elsewhere
        that rebinds its own domain to 127.0.0.1 sends its domain in Host and is refused"""
        port = self.server.server_address[1]
        if (self.headers.get("Host") or "") in (f"{HOST}:{port}", f"localhost:{port}"):
            return True
        self._json({"error": "forbidden host"}, HTTPStatus.FORBIDDEN)
        return False

    def do_GET(self) -> None:  # noqa: N802 — stdlib naming
        if not self._host_ok():
            return
        parts = urlsplit(self.path)
        path = parts.path
        if path in ("/", "/index.html"):
            self._asset("index.html")
        elif path.startswith("/assets/"):
            self._asset(path[len("/assets/"):])
        elif path == "/api/ping":
            self._json({"ok": True, "version": __version__})
        elif path.startswith("/api/") and path[len("/api/"):] in ("meta", "sessions", "trends", "work") + ENDPOINTS:
            self._api(path[len("/api/"):], parts.query)
        elif path.startswith("/api/session/") and len(path) > len("/api/session/"):
            self._api(path[len("/api/"):], parts.query)
        else:
            self._not_found()

    do_HEAD = do_GET

    def do_POST(self) -> None:  # noqa: N802 — stdlib naming
        if not self._host_ok():
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(min(length, 1 << 16))  # the body is not used
        if urlsplit(self.path).path == "/api/reload":
            store: DataStore = self.server.store  # type: ignore[attr-defined]
            store.reload()
            self._json(store.meta())
        else:
            self._not_found()


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, *, root: str, days: Optional[int] = None,
                 private: bool = False, lang: str = "en") -> None:
        self.root, self.days, self.private, self.lang = root, days, private, lang
        super().__init__((HOST, port), Handler)
        try:
            self.store = DataStore(root, days, private)
        except BaseException:
            self.server_close()
            raise

    def handle_error(self, request: object, client_address: object) -> None:
        # the page cancels a request when the filters change before the answer is ready:
        # writing to the closed socket is expected then and must not print a traceback
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)  # type: ignore[arg-type]

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.server_address[1]}/"


def main(argv: Optional[Sequence[str]] = None) -> None:
    argv = sys.argv[2:] if argv is None else list(argv)
    i18n.set_lang(i18n.detect_lang(argv))
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.days is not None and args.days <= 0:
        ap.error(L("--days musi być > 0", "--days must be > 0"))
    root = args.dir or default_root()
    if not os.path.isdir(root):
        sys.exit(L(f"brak katalogu {root} — czy Claude Code był tu używany? (--dir)",
                   f"no directory {root} — has Claude Code been used here? (--dir)"))
    print(L("wczytuję transkrypty…", "loading transcripts…"), flush=True)
    try:
        server = DashboardServer(args.port, root=root, days=args.days,
                                 private=args.private, lang=args.lang)
    except OSError as e:
        if e.errno == errno.EADDRINUSE:
            sys.exit(L(f"port {args.port} jest zajęty — wybierz inny (--port) albo pomiń --port",
                       f"port {args.port} is in use — pick another (--port) or leave --port out"))
        sys.exit(L(f"nie udało się uruchomić serwera: {e}", f"could not start the server: {e}"))
    url = server.url
    print(L(f"dashboard: {url}  (Ctrl+C kończy)", f"dashboard: {url}  (Ctrl+C stops)"), flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(L("\nzatrzymano", "\nstopped"))
    finally:
        server.server_close()
