# -*- coding: utf-8 -*-
"""Local server for the pages of a literature-harness project: serves the output directory and saves the
reader's comments into reviews/comments/<date>.md, the place writing-harness uses. Listens on this machine
only by default; a token in the first URL guards saving."""
import json
import secrets
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import atlas_html


def save_comment(root, text):
    d = Path(root) / "reviews" / "comments"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{datetime.now():%Y-%m-%d}.md"
    with p.open("a", encoding="utf-8") as f:
        f.write(f"\n## {datetime.now():%H:%M:%S}\n\n{text.strip()}\n")
    return p


def handler(root, out, token):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(out), **k)

        def log_message(self, *a):
            pass

        def authed(self):
            q = parse_qs(urlparse(self.path).query).get("t", [""])[0]
            cookie = self.headers.get("Cookie") or ""
            return q == token or f"lit_token={token}" in cookie

        def do_GET(self):
            path = urlparse(self.path).path
            f = out / (path.lstrip("/") or "index.html")
            if f.is_dir():
                f = f / "index.html"
            if f.suffix == ".html" and f.is_file():
                html = f.read_text(encoding="utf-8")
                if atlas_html._comment_script:
                    cfg = atlas_html._comment_script("ja")
                    live = atlas_html._comment_script("ja", extra={"saveUrl": "/api/comments", "saveLabel": "コメントを保存",
                                                                    "savedLabel": "保存しました："})
                    html = html.replace(cfg, live) if cfg in html else html
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                if self.authed():
                    self.send_header("Set-Cookie", f"lit_token={token}; Path=/; SameSite=Strict")
                self.end_headers()
                self.wfile.write(body)
                return
            return super().do_GET()

        def do_POST(self):
            if urlparse(self.path).path != "/api/comments":
                return self.reply(404, {"ok": False})
            if not self.authed():
                return self.reply(403, {"ok": False, "error": "no token: open the URL printed by serve"})
            n = int(self.headers.get("Content-Length") or 0)
            try:
                d = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self.reply(400, {"ok": False})
            p = save_comment(root, d.get("text", ""))
            return self.reply(200, {"ok": True, "path": str(p.relative_to(root))})

        def reply(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return H


def serve(root, out, host="127.0.0.1", port=8766):
    token = secrets.token_urlsafe(12)
    srv = ThreadingHTTPServer((host, port), handler(Path(root), Path(out), token))
    shown = "localhost" if host in ("127.0.0.1", "::1", "localhost") else host
    print(f"open http://{shown}:{srv.server_address[1]}/?t={token}   (comments go to reviews/comments/)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
