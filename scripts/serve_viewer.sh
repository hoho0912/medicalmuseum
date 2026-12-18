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
    def end_headers(self):
        path_only = self.path.split("?", 1)[0].lower()
        if path_only.endswith("/") or path_only.endswith(NO_CACHE_EXTS):
            self.send_header("Cache-Control", "no-cache, must-revalidate")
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
