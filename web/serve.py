#!/usr/bin/env python3
"""Local AssayGuard browser UI. No network service, storage, or API keys required."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, base64, binascii, csv, importlib.util, json, os
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
MOD = importlib.util.spec_from_file_location("assayguard_audit", ROOT/"skills/assayguard/scripts/audit.py")
core = importlib.util.module_from_spec(MOD)
MOD.loader.exec_module(core)
MAX_BYTES = 8 * 1024 * 1024

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):  # no data / identifier logging
        pass
    def send(self, data, status=200, mime="application/json; charset=utf-8", download=None):
        if isinstance(data, str): data = data.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if download: self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers(); self.wfile.write(data)
    def json(self, payload, status=200):
        self.send(json.dumps(payload, ensure_ascii=False, allow_nan=False),status)
    def check_origin(self):
        # Browser requests to this local server only; protect against cross-site POST.
        origin = self.headers.get("Origin")
        allowed = {f"http://127.0.0.1:{self.server.server_port}",f"http://localhost:{self.server.server_port}"}
        return (not origin or origin in allowed) and self.headers.get("Host","") in {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}
    def do_GET(self):
        if not self.check_origin(): return self.json({"error":"Local access only"},403)
        path=urlsplit(self.path).path
        if path=="/": return self.send((ROOT/"web/index.html").read_bytes(),mime="text/html; charset=utf-8")
        if path in {"/clean.csv","/problem.csv","/design.json"}:
            filename=path[1:]; kind="application/json" if filename.endswith("json") else "text/csv; charset=utf-8"
            return self.send((ROOT/"examples"/filename).read_bytes(),mime=kind,download=filename)
        return self.json({"error":"Not found"},404)
    def do_POST(self):
        if not self.check_origin(): return self.json({"error":"Local access only"},403)
        if self.path!="/audit": return self.json({"error":"Not found"},404)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=MAX_BYTES*2: raise ValueError("Input too large or empty")
            if self.headers.get("Content-Type","").split(";")[0]!="application/json":
                raise ValueError("Expected JSON")
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict) or set(d)!={"csv_b64","spec"} or not isinstance(d["csv_b64"],str):
                raise ValueError("Expected CSV bytes and design object")
            raw=base64.b64decode(d["csv_b64"],validate=True)
            if len(raw)>MAX_BYTES: raise ValueError("CSV must be 8 MB or smaller")
            self.json(core.audit(raw,d["spec"]))
        except (ValueError, UnicodeError, csv.Error, binascii.Error, KeyError, TypeError) as exc:
            self.json({"error":str(exc)},400)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8766)
    p.add_argument("--no-open",action="store_true")
    args=p.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        url=f"http://127.0.0.1:{server.server_port}"
        print("AssayGuard: "+url+" (data stays on this machine; Ctrl-C to stop)",flush=True)
        if not args.no_open: webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=="__main__": main()
