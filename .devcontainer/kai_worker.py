#!/usr/bin/env python3
"""Captain Kai Local Worker API (port 8787) — scoped to ~/kai-workspace."""
import base64, json, os, secrets, subprocess, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WORKSPACE = Path(os.environ.get("KAI_WORKSPACE", str(Path.home() / "kai-workspace"))).resolve()
WORKSPACE.mkdir(parents=True, exist_ok=True)

TOKEN_FILE = Path.home() / ".kai_worker_token"
TOKEN = os.environ.get("KAI_WORKER_TOKEN", "").strip()
if not TOKEN:
    if TOKEN_FILE.exists():
        TOKEN = TOKEN_FILE.read_text(encoding="utf-8").strip()
    else:
        TOKEN = secrets.token_urlsafe(24)
        TOKEN_FILE.write_text(TOKEN, encoding="utf-8")
        TOKEN_FILE.chmod(0o600)

def safe_path(rel: str) -> Path:
    p = (WORKSPACE / (rel or "").lstrip("/")).resolve()
    if WORKSPACE not in p.parents and p != WORKSPACE:
        raise ValueError("path_outside_workspace")
    return p

class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type, x-kai-worker-token")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _auth(self) -> bool:
        got = self.headers.get("x-kai-worker-token", "").strip()
        if not got or not secrets.compare_digest(got, TOKEN):
            self._send(401, {"ok": False, "error": "unauthorized"})
            return False
        return True

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type, x-kai-worker-token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"ok": True, "service": "kai-worker", "workspace": str(WORKSPACE), "ts": int(time.time())})
        if not self._auth():
            return
        if self.path == "/files":
            items = []
            for p in sorted(WORKSPACE.rglob("*"))[:100]:
                if p.is_file():
                    items.append({"path": str(p.relative_to(WORKSPACE)), "bytes": p.stat().st_size})
            return self._send(200, {"ok": True, "files": items})
        return self._send(404, {"ok": False, "error": "not_found"})

    def do_POST(self):
        if not self._auth():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception as e:
            return self._send(400, {"ok": False, "error": f"bad_json: {e}"})

        if self.path == "/exec":
            cmd = str(body.get("cmd", "")).strip()
            timeout = min(max(int(body.get("timeout", 30)), 5), 120)
            if not cmd:
                return self._send(400, {"ok": False, "error": "empty_cmd"})
            try:
                r = subprocess.run(cmd, shell=True, cwd=str(WORKSPACE), capture_output=True, text=True, timeout=timeout)
                return self._send(200, {
                    "ok": r.returncode == 0,
                    "returncode": r.returncode,
                    "stdout": (r.stdout or "")[-4000:],
                    "stderr": (r.stderr or "")[-2000:],
                })
            except subprocess.TimeoutExpired:
                return self._send(408, {"ok": False, "error": "timeout"})

        if self.path == "/file/write":
            try:
                target = safe_path(str(body.get("path", "")))
                target.parent.mkdir(parents=True, exist_ok=True)
                content = str(body.get("content", ""))
                target.write_text(content, encoding="utf-8")
                return self._send(200, {"ok": True, "path": str(target.relative_to(WORKSPACE)), "bytes": len(content)})
            except Exception as e:
                return self._send(400, {"ok": False, "error": str(e)})

        if self.path == "/file/read":
            try:
                target = safe_path(str(body.get("path", "")))
                if not target.is_file():
                    return self._send(404, {"ok": False, "error": "file_not_found"})
                return self._send(200, {"ok": True, "path": str(target.relative_to(WORKSPACE)), "content": target.read_text(encoding="utf-8")[:12000]})
            except Exception as e:
                return self._send(400, {"ok": False, "error": str(e)})

        if self.path == "/browser/screenshot":
            url = str(body.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                return self._send(400, {"ok": False, "error": "invalid_url"})
            shot = WORKSPACE / "last_shot.png"
            code = f"""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={{"width": 1280, "height": 720}})
    page.goto({json.dumps(url)}, timeout=30000, wait_until="domcontentloaded")
    page.wait_for_timeout(1500)
    page.screenshot(path={json.dumps(str(shot))})
    b.close()
"""
            r = subprocess.run(["python3", "-c", code], capture_output=True, text=True, timeout=60)
            if r.returncode != 0 or not shot.exists():
                return self._send(500, {"ok": False, "error": (r.stderr or "screenshot_failed")[-500:]})
            return self._send(200, {"ok": True, "image_base64": base64.b64encode(shot.read_bytes()).decode("ascii")})

        return self._send(404, {"ok": False, "error": "not_found"})

    def log_message(self, fmt, *args):
        return

if __name__ == "__main__":
    port = int(os.environ.get("KAI_WORKER_PORT", "8787"))
    print(f"Kai Worker listening on 0.0.0.0:{port} | workspace={WORKSPACE} | token_file={TOKEN_FILE}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
