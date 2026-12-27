#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${1:-8765}"
echo "대한의원 3D 지형복원 뷰어: http://127.0.0.1:${PORT}/viewer/"
exec python3 - "$PORT" "$ROOT" <<'PY'
import functools
import http.server
import os
import sys

port = int(sys.argv[1])
root = sys.argv[2]

NO_CACHE_EXTS = (".html", ".js", ".mjs", ".css", ".json")

class ViewerRequestHandler(http.server.SimpleHTTPRequestHandler):
    def _is_no_cache_path(self):
        path_only = self.path.split("?", 1)[0].lower()
        return path_only.endswith("/") or path_only.endswith(NO_CACHE_EXTS)

    def send_head(self):
        if self._is_no_cache_path() and "If-Modified-Since" in self.headers:
            del self.headers["If-Modified-Since"]
        return super().send_head()

    def end_headers(self):
        if self._is_no_cache_path():
            self.send_header("Cache-Control", "no-store")
        else:
            self.send_header("Cache-Control", "public, max-age=3600")
        super().end_headers()

class ViewerThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    request_queue_size = 128

handler = functools.partial(ViewerRequestHandler, directory=root)
with ViewerThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
    print(f"Serving HTTP on 127.0.0.1 port {port} (http://127.0.0.1:{port}/) ...", flush=True)
    httpd.serve_forever()
PY
