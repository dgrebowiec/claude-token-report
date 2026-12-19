"""`claude-token-report dashboard`: a small HTTP server on 127.0.0.1 that serves the dashboard page.

The transcripts hold the content of conversations, so the server binds only to the loopback
address; there is no option to listen anywhere else.
"""
from __future__ import annotations

import argparse
import errno
import http.client
import http.cookies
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
from ..settings import parse_port, save_dashboard_port, saved_dashboard_port
from ..transcripts import current_session, default_root, find_session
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


DEFAULT_PORT = 8765  # tried first when --port is not given; a foreign program there -> any free port
PORT_ENV = "CLAUDE_TOKEN_REPORT_PORT"
APP = "claude-token-report"  # what /api/ping answers, so another copy of the dashboard is recognised
LANG_COOKIE = "ctr-lang"  # the language the browser chose in the header; without it -> --lang


def _prog_name() -> str:
    path = sys.argv[0]
    name = os.path.basename(path)
    if name == "claude-token-dashboard":
        return name
    if name == "__main__.py":
        if os.path.basename(os.path.dirname(path)) == "dashboard":
            return "python3 -m token_report.dashboard"
        return "python3 -m token_report dashboard"
    return (name or "claude-token-report") + " dashboard"


def probe(port: int, timeout: float = 1.0) -> Optional[dict]:
    """the /api/ping answer of a dashboard of this app listening on `port`, None for anything else"""
    conn = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        conn.request("GET", "/api/ping")
        resp = conn.getresponse()
        data = json.loads(resp.read(4096).decode("utf-8"))
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        conn.close()
    return data if resp.status == 200 and isinstance(data, dict) and data.get("app") == APP else None


def resolve_port() -> "tuple[int, Optional[str]]":
    """the port to try when --port is not given, and where it came from (None = the built-in default):
    env CLAUDE_TOKEN_REPORT_PORT > saved setting `dashboard_port` > DEFAULT_PORT. A bad value is
    reported once and skipped."""
    raw = os.environ.get(PORT_ENV)
    if raw not in (None, ""):
        port = parse_port(raw)
        if port:
            return port, f"env {PORT_ENV}"
        print(L(f"{PORT_ENV}={raw!r} to nie port (1-65535), pomijam",
                f"{PORT_ENV}={raw!r} is not a port (1-65535), ignoring"), flush=True)
    saved = saved_dashboard_port()
    if saved is not None:
        port = parse_port(saved)
        if port:
            return port, L("zapisane ustawienie dashboard_port", "saved setting dashboard_port")
        print(L(f"zapisane dashboard_port={saved!r} to nie port (1-65535), pomijam",
                f"saved dashboard_port={saved!r} is not a port (1-65535), ignoring"), flush=True)
    return DEFAULT_PORT, None


def session_url(base: str, session_id: Optional[str]) -> str:
    return base + (f"#/session/{session_id}" if session_id else "")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=_prog_name(),
        description=L(
            "Interaktywny dashboard w przeglądarce. Lokalny serwer na 127.0.0.1 działa, dopóki\n"
            "polecenie jest uruchomione (Ctrl+C kończy). Niczego nie wysyła, nie zużywa tokenów.",
            "Interactive dashboard in the browser. A local server on 127.0.0.1 runs as long as\n"
            "the command does (Ctrl+C stops it). Sends nothing, uses no tokens."),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=None, metavar="N",
                    help=L(f"port serwera (domyślnie {DEFAULT_PORT}, albo zmienna {PORT_ENV}, albo zapisane dashboard_port). "
                           f"Działający dashboard jest używany "
                           f"ponownie. Gdy port zajmuje inny program, wybierany jest wolny port. "
                           f"Jawne --port N nie ma zapasowego wyjścia. 0 = dowolny wolny port",
                           f"server port (default {DEFAULT_PORT}, or env {PORT_ENV}, or the saved dashboard_port). A running dashboard is reused. If another "
                           f"program holds the port, a free one is used. An explicit --port N has no fallback. "
                           f"0 = any free port"))
    ap.add_argument("--save-port", action="store_true",
                    help=L("zapisz port z --port jako domyślny (ustawienie dashboard_port) i uruchom. "
                           f"Bez zapisu można go ustawić zmienną {PORT_ENV}",
                           "save the --port value as the default (setting dashboard_port) and start. "
                           f"Without saving, the {PORT_ENV} variable sets it"))
    ap.add_argument("--no-browser", action="store_true",
                    help=L("nie otwieraj przeglądarki, tylko wypisz adres",
                           "do not open the browser, only print the address"))
    ap.add_argument("--days", type=int, metavar="N",
                    help=L("wczytaj tylko ostatnie N dni (domyślnie cała historia)",
                           "load only the last N days (default: the whole history)"))
    ap.add_argument("--dir", metavar=L("KATALOG", "DIR"),
                    help=L("katalog transkryptów (domyślnie ~/.claude/projects)",
                           "transcripts dir (default ~/.claude/projects)"))
    ap.add_argument("--private", action="store_true",
                    help=L("ukryj nazwy projektów i treść próśb", "hide project names and prompt text"))
    ap.add_argument("--session", metavar="ID|current",
                    help=L("otwórz od razu tę sesję: id (albo jego początek, min. 6 znaków) albo „current” (najnowsza "
                           "sesja projektu bieżącego katalogu)",
                           "open this session right away: an id (or its first 6+ characters) or “current” (the "
                           "newest session of the current directory's project)"))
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
                    .replace("{{lang}}", i18n.get_lang())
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
            elif name == "definition":
                try:
                    self._json(store.definition(params))
                except KeyError:
                    self._json({"error": L("nie ma takiego skilla ani agenta w transkryptach",
                                           "no such skill or agent in the transcripts")}, HTTPStatus.NOT_FOUND)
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

    def _request_lang(self) -> str:
        """the language of this request: the `ctr-lang` cookie when it names a supported language,
        otherwise the server's default (--lang)"""
        cookies = http.cookies.SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie") or "")
        except http.cookies.CookieError:
            pass
        morsel = cookies.get(LANG_COOKIE)
        if morsel is not None and morsel.value in i18n.SUPPORTED:
            return morsel.value
        return self.server.lang  # type: ignore[attr-defined]

    def do_GET(self) -> None:  # noqa: N802 — stdlib naming
        with i18n.use_lang(self._request_lang()):
            self._get()

    def _get(self) -> None:
        if not self._host_ok():
            return
        parts = urlsplit(self.path)
        path = parts.path
        if path in ("/", "/index.html"):
            self._asset("index.html")
        elif path.startswith("/assets/"):
            self._asset(path[len("/assets/"):])
        elif path == "/api/ping":
            srv = self.server
            self._json({"app": APP, "ok": True, "version": __version__,
                        "private": srv.private, "days": srv.days})  # type: ignore[attr-defined]
        elif path.startswith("/api/") and path[len("/api/"):] in ("meta", "sessions", "trends", "work",
                                                                        "definition") + ENDPOINTS:
            self._api(path[len("/api/"):], parts.query)
        elif path.startswith("/api/session/") and len(path) > len("/api/session/"):
            self._api(path[len("/api/"):], parts.query)
        else:
            self._not_found()

    do_HEAD = do_GET

    def do_POST(self) -> None:  # noqa: N802 — stdlib naming
        with i18n.use_lang(self._request_lang()):
            self._post()

    def _post(self) -> None:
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
    # SO_REUSEADDR on Windows lets a second program bind a port that is in use, which would defeat
    # the "port held by another program" detection; on POSIX it only skips TIME_WAIT
    allow_reuse_address = os.name != "nt"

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


def _reuse(args: argparse.Namespace, session_id: Optional[str], explicit: bool) -> bool:
    """True when our dashboard already runs on args.port: it is opened (not started again).
    A running instance without --private is not reused for a --private request: it would show names."""
    info = probe(args.port)
    if info is None:
        return False
    if args.private and not info.get("private"):
        if not explicit:
            print(L(f"na porcie {args.port} działa dashboard bez --private, więc uruchamiam prywatny na wolnym porcie",
                    f"a dashboard without --private runs on port {args.port}, so starting a private one on a free port"),
                  flush=True)
            return False
        sys.exit(L(f"na porcie {args.port} działa dashboard bez --private. Zatrzymaj go albo wybierz inny "
                   f"--port (tryb prywatny nie może współdzielić takiego serwera)",
                   f"a dashboard without --private is already running on port {args.port}. Stop it or "
                   f"pick another --port (private mode must not reuse such a server)"))
    url = session_url(f"http://localhost:{args.port}/", session_id)
    print(L(f"Dashboard już działa pod {url}, otwieram go",
            f"Dashboard already running at {url}, opening it"), flush=True)
    if args.days is not None and args.days != info.get("days"):
        print(L("(ustawienia --days działającego serwera zostają bez zmian)",
                "(the running server keeps its own --days setting)"), flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    return True


def run() -> None:
    """entry point of the `claude-token-dashboard` command"""
    main()


def main(argv: Optional[Sequence[str]] = None) -> None:
    argv = sys.argv[1:] if argv is None else list(argv)
    i18n.set_lang(i18n.detect_lang(argv))
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.days is not None and args.days <= 0:
        ap.error(L("--days musi być > 0", "--days must be > 0"))
    if args.save_port and not args.port:
        ap.error(L("--save-port wymaga --port N (1-65535)", "--save-port needs --port N (1-65535)"))
    if args.port is not None and not 0 <= args.port <= 65535:
        ap.error(L("--port musi być w zakresie 0-65535", "--port must be 0-65535"))
    root = args.dir or default_root()
    if not os.path.isdir(root):
        sys.exit(L(f"brak katalogu {root}. Czy Claude Code był tu używany? (--dir)",
                   f"no directory {root}. Has Claude Code been used here? (--dir)"))
    session_id = None
    if args.session:
        session_id = (current_session(root, os.getcwd()) if args.session == "current"
                      else (lambda f: f[0][1] if f else None)(find_session(root, args.session)))
        if session_id is None:
            what = (L("bieżącego katalogu", "the current directory") if args.session == "current"
                    else f"'{args.session}'")
            print(L(f"nie znaleziono sesji dla {what}, otwieram przegląd",
                    f"no session found for {what}, opening the overview"), flush=True)
    explicit = args.port is not None
    if args.save_port:
        try:
            path = save_dashboard_port(args.port)
            print(L(f"zapisano port {args.port} w {path}", f"saved port {args.port} in {path}"), flush=True)
        except OSError as e:
            print(L(f"nie udało się zapisać portu: {e}", f"could not save the port: {e}"), flush=True)
    if not explicit:
        args.port, source = resolve_port()
        if source:
            print(L(f"port {args.port} ({source})", f"port {args.port} ({source})"), flush=True)
    fallback = False  # the default port is held by another program (or by a server we may not reuse)
    if args.port and _reuse(args, session_id, explicit):
        return
    if not explicit and probe(args.port) is not None:
        fallback = True  # our server there, but not usable for this request: _reuse said so already
    print(L("wczytuję transkrypty…", "loading transcripts…"), flush=True)
    try:
        try:
            if fallback:
                raise OSError(errno.EADDRINUSE, "in use")
            server = DashboardServer(args.port, root=root, days=args.days,
                                     private=args.private, lang=args.lang)
        except OSError as e:
            if explicit or e.errno != errno.EADDRINUSE:
                raise
            if not fallback:
                print(L(f"port {args.port} jest zajęty przez inny program, używam wolnego portu",
                        f"port {args.port} is used by another program, using a free port"), flush=True)
            server = DashboardServer(0, root=root, days=args.days, private=args.private, lang=args.lang)
    except OSError as e:
        if e.errno == errno.EADDRINUSE:
            sys.exit(L(f"port {args.port} jest zajęty przez inny program (to nie ten dashboard). "
                       f"Wybierz inny (--port) albo pomiń --port",
                       f"port {args.port} is used by another program (not this dashboard). "
                       f"Pick another (--port) or leave --port out"))
        sys.exit(L(f"nie udało się uruchomić serwera: {e}", f"could not start the server: {e}"))
    url = session_url(server.url, session_id)
    print(L(f"dashboard: {url}  (Ctrl+C kończy)", f"dashboard: {url}  (Ctrl+C stops)"), flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(L("\nzatrzymano", "\nstopped"))
    finally:
        server.server_close()
