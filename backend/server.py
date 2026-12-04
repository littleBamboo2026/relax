"""Static file + JSON API server built on the standard library.

    python3 -m backend.server --port 8000

The database is created and seeded on startup, so the first run needs no
setup. ``/api/*`` goes to :mod:`backend.api`; everything else is served from
``frontend/`` with directory-traversal protection.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import api, db

FRONTEND_DIR = (Path(__file__).resolve().parent.parent / "frontend").resolve()
MAX_BODY_BYTES = 1 << 20

_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
}


class Handler(BaseHTTPRequestHandler):
    """Serves the API and the static frontend."""

    server_version = "relax/0.1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003 - stdlib API
        """Stay quiet unless the server was started with --verbose."""
        if getattr(self.server, "verbose", False):
            super().log_message(fmt, *args)

    # --- HTTP verbs -------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802 - stdlib API
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib API
        self._dispatch("HEAD")

    def do_POST(self) -> None:  # noqa: N802 - stdlib API
        self._dispatch("POST")

    # --- internals --------------------------------------------------------

    def _dispatch(self, method: str) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path
        head_only = method == "HEAD"

        if path.startswith("/api/"):
            body = self._read_body() if method == "POST" else None
            conn = self.server.shared_conn  # type: ignore[attr-defined]
            own = conn is None
            if own:
                conn = db.connect(self.server.db_path)  # type: ignore[attr-defined]
            try:
                try:
                    status, payload = api.handle(
                        "GET" if head_only else method,
                        path, parse_qs(parsed.query), body, conn,
                    )
                except api.ApiError as exc:
                    status, payload = exc.status, {"error": exc.message}
            finally:
                if own:
                    conn.close()
            self._send_json(status, payload, head_only=head_only)
            return

        if method == "POST":
            self._read_body()  # drain the request body so keep-alive stays in sync
            self._send_json(405, {"error": "method not allowed: POST"}, head_only=head_only)
            return

        self._serve_static(path, head_only=head_only)

    def _read_body(self) -> bytes:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return b""
        if length > MAX_BODY_BYTES:
            return self.rfile.read(MAX_BODY_BYTES)
        return self.rfile.read(length)

    def _send_json(self, status: int, payload: dict, head_only: bool = False) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    def _serve_static(self, path: str, head_only: bool = False) -> None:
        relative = path.lstrip("/") or "index.html"
        target = (FRONTEND_DIR / relative).resolve()
        if not target.is_relative_to(FRONTEND_DIR):
            self._send_json(403, {"error": "forbidden"})
            return
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            self._send_json(404, {"error": "not found"})
            return

        content_type = _MIME.get(target.suffix.lower())
        if content_type is None:
            content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if not head_only:
            self.wfile.write(data)


def create_server(host: str = "127.0.0.1", port: int = 8000,
                  db_path: str | None = None, verbose: bool = False) -> ThreadingHTTPServer:
    """Build a ready-to-serve HTTP server with a seeded database."""
    path = db_path if db_path is not None else str(db.DEFAULT_DB_PATH)
    shared = None
    if path == ":memory:":
        shared = db.ensure_seeded(db.connect(":memory:"))
    else:
        bootstrap = db.ensure_seeded(db.connect(path))
        bootstrap.close()

    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.db_path = path          # type: ignore[attr-defined]
    httpd.shared_conn = shared    # type: ignore[attr-defined]
    httpd.verbose = verbose       # type: ignore[attr-defined]
    return httpd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="relax: 3D villa teardown + comfort server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=None, help="SQLite path (default: data/relax.db)")
    parser.add_argument("--verbose", action="store_true", help="log every request")
    args = parser.parse_args(argv)

    httpd = create_server(args.host, args.port, args.db, args.verbose)
    print(f"relax running at http://{args.host}:{args.port}  (db: {httpd.db_path})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.shutdown()
        httpd.server_close()
        if httpd.shared_conn is not None:  # type: ignore[attr-defined]
            httpd.shared_conn.close()      # type: ignore[attr-defined]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
