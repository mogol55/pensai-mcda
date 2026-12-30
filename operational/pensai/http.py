"""API e interfaccia locale: unico servizio governato, audit obbligatorio."""
import hmac
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import __version__, FOUNDATION_VERSION
from .audit import AuditError, verify
from .rust_check import EngineVerificationError
from .service import decode, process, MAX_BODY
from pensai_app.scoring import InputError

UI_PATH = Path(__file__).parent.parent / "pensai_app" / "ui.html"

def make_server(host, port, audit_path, token=None):
    if host != "127.0.0.1":
        raise ValueError("Il server di riferimento è solo loopback IPv4")
    if token and (len(token) < 32 or not token.isascii() or any(c.isspace() for c in token)):
        raise ValueError("PENSAI_API_TOKEN: almeno 32 caratteri ASCII senza spazi")
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"
        server_version = "PENSAI"
        sys_version = ""
        def setup(self):
            super().setup()
            self.connection.settimeout(10)
        def log_message(self, format, *args):
            pass
        def respond(self, code, payload, content_type="application/json; charset=utf-8"):
            if isinstance(payload, dict):
                content = json.dumps(payload, ensure_ascii=True, allow_nan=False).encode("utf-8")
            else:
                content = payload
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)
        def trusted(self):
            expected = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != expected:
                self.respond(403, {"error":"INVALID_HOST"}); return False
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + expected:
                self.respond(403, {"error":"INVALID_ORIGIN"}); return False
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                self.respond(403, {"error":"INVALID_ORIGIN"}); return False
            return True
        def authorized(self):
            auth = self.headers.get("Authorization", "")
            if token and not hmac.compare_digest(auth.encode("utf-8"), ("Bearer "+token).encode("utf-8")):
                self.respond(401, {"error":"UNAUTHORIZED"}); return False
            return True
        def do_GET(self):
            if not self.trusted(): return
            if self.path == "/":
                self.respond(200, UI_PATH.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/health":
                self.respond(200, {"status":"alive", "software_version":__version__, "foundation_version":FOUNDATION_VERSION})
            elif self.path == "/v2/audit/verify":
                if not self.authorized(): return
                try: self.respond(200, verify(audit_path))
                except (AuditError, OSError, ValueError): self.respond(503, {"error":"AUDIT_UNAVAILABLE"})
            else: self.respond(404, {"error":"NOT_FOUND"})
        def do_POST(self):
            if not self.trusted() or not self.authorized(): return
            if self.path not in ("/v2/decisions", "/api/evaluate"):
                self.respond(404, {"error":"NOT_FOUND"}); return
            if self.headers.get_content_type() != "application/json":
                self.respond(415, {"error":"UNSUPPORTED_MEDIA_TYPE"}); return
            lengths = self.headers.get_all("Content-Length", [])
            if self.headers.get("Transfer-Encoding") or len(lengths) != 1:
                self.respond(400, {"error":"INVALID_LENGTH"}); return
            try:
                if not lengths[0].isascii() or not lengths[0].isdigit(): raise ValueError
                count = int(lengths[0])
            except ValueError:
                self.respond(400, {"error":"INVALID_LENGTH"}); return
            if count > MAX_BODY:
                self.respond(413, {"error":"PAYLOAD_TOO_LARGE"}); return
            try:
                raw = self.rfile.read(count)
                if len(raw) != count:
                    self.respond(400, {"error":"INVALID_LENGTH"}); return
                result = process(decode(raw), audit_path)
                self.respond(200, result)
            except InputError as e:
                self.respond(400, e.as_dict())
            except EngineVerificationError:
                self.respond(503, {"error":"RUST_VERIFICATION_FAILED"})
            except AuditError:
                self.respond(503, {"error":"AUDIT_UNAVAILABLE"})
            except (TimeoutError, socket.timeout):
                self.respond(408, {"error":"REQUEST_TIMEOUT"})
            except (BrokenPipeError, ConnectionResetError):
                return
    return ThreadingHTTPServer((host, port), Handler)
