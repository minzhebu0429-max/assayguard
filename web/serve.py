#!/usr/bin/env python3
"""Local AssayGuard browser UI. No network service, storage, or API keys required."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, base64, binascii, csv, importlib.util, io, json, os
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
MOD = importlib.util.spec_from_file_location("assayguard_audit", ROOT/"skills/assayguard/scripts/audit.py")
core = importlib.util.module_from_spec(MOD)
MOD.loader.exec_module(core)
MAPPER = importlib.util.spec_from_file_location("assayguard_mapping", ROOT/"skills/assayguard/scripts/map_table.py")
mapper = importlib.util.module_from_spec(MAPPER)
MAPPER.loader.exec_module(mapper)
PLATE96 = importlib.util.spec_from_file_location("assayguard_plate96", ROOT/"skills/assayguard/scripts/map_plate96.py")
plate96 = importlib.util.module_from_spec(PLATE96)
PLATE96.loader.exec_module(plate96)
MAX_BYTES = 8 * 1024 * 1024
PLATE96_MAX_BYTES = 1024 * 1024
PLATE96_MAX_REQUEST = 3 * 1024 * 1024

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
        if path in {"/clean.csv","/problem.csv","/design.json","/plate-export.tsv","/plate-mapping.json","/plate96-matrix.csv","/plate96-map.csv"}:
            filename=path[1:]; kind=("application/json" if filename.endswith(".json") else "text/tab-separated-values; charset=utf-8" if filename.endswith(".tsv") else "text/csv; charset=utf-8")
            return self.send((ROOT/"examples"/filename).read_bytes(),mime=kind,download=filename)
        return self.json({"error":"Not found"},404)
    def do_POST(self):
        if not self.check_origin(): return self.json({"error":"Local access only"},403)
        if self.path not in {"/audit", "/headers", "/map", "/plate96"}: return self.json({"error":"Not found"},404)
        try:
            n=int(self.headers.get("Content-Length","0"))
            limit=PLATE96_MAX_REQUEST if self.path=="/plate96" else MAX_BYTES*2
            if not 0<n<=limit: raise ValueError("Input too large or empty")
            if self.headers.get("Content-Type","").split(";")[0]!="application/json":
                raise ValueError("Expected JSON")
            try:
                d=json.loads(self.rfile.read(n),object_pairs_hook=mapper.no_duplicate_keys)
            except RecursionError:
                if self.path!="/plate96": raise
                raise ValueError("JSON nesting too deep") from None
            if self.path=="/plate96":
                return self.handle_plate96(d)
            expected = {"/audit":{"csv_b64","spec"}, "/headers":{"csv_b64","delimiter"}, "/map":{"csv_b64","mapping","mapping_confirmed"}}[self.path]
            if not isinstance(d,dict) or set(d)!=expected or not isinstance(d["csv_b64"],str):
                raise ValueError("Unexpected request fields")
            raw=base64.b64decode(d["csv_b64"],validate=True)
            if len(raw)>MAX_BYTES: raise ValueError("CSV must be 8 MB or smaller")
            if self.path=="/audit":
                return self.json(core.audit(raw,d["spec"]))
            if self.path=="/headers":
                delimiter=d["delimiter"]
                if not isinstance(delimiter,str) or delimiter not in mapper.DELIMITERS:
                    raise ValueError("Set delimiter explicitly: comma, tab, or semicolon")
                try:
                    headers=next(csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),
                                            delimiter=mapper.DELIMITERS[delimiter],strict=True))
                except StopIteration:
                    raise ValueError("Input table is empty") from None
                if (not headers or any(not h or h!=h.strip() for h in headers)
                        or len(set(headers))!=len(headers)):
                    raise ValueError("Source header contains blank, padded or duplicate labels")
                if len(headers)>256 or any(len(h)>1024 for h in headers):
                    raise ValueError("Too many or too-long source headers for the GUI; use the CLI")
                return self.json({"headers":headers})
            if d["mapping_confirmed"] is not True:
                raise ValueError("Explicitly confirm all mapped columns and constants")
            mapping_raw=json.dumps(d["mapping"], ensure_ascii=False, allow_nan=False, sort_keys=True).encode("utf-8")
            mapped, manifest=mapper.map_table(raw,mapping_raw)
            if len(mapped)>MAX_BYTES:
                raise ValueError("Mapped CSV exceeds 8 MB; use the CLI with local files")
            return self.json({"mapped_b64":base64.b64encode(mapped).decode("ascii"),"manifest":manifest})
        except (ValueError, UnicodeError, csv.Error, binascii.Error, KeyError, TypeError) as exc:
            self.json({"error":str(exc)},400)

    def handle_plate96(self, d):
        expected = {"matrix_b64", "map_b64", "experiment_id", "analyte", "unit",
                    "delimiter", "mapping_confirmed"}
        if not isinstance(d, dict) or set(d) != expected:
            raise ValueError("Unexpected request fields")
        if d["mapping_confirmed"] is not True:
            raise ValueError("Explicitly confirm the well mapping and measurement identifiers")
        if not all(isinstance(d[key], str) for key in expected - {"mapping_confirmed"}):
            raise ValueError("Plate files, identifiers and delimiter must be strings")
        if any(len(d[key])>1024 for key in ("experiment_id", "analyte", "unit")):
            raise ValueError("Plate identifiers must be 1024 characters or shorter")
        if d["delimiter"] not in ("comma", "tab"):
            raise ValueError("Set delimiter explicitly: comma or tab")
        raw, mapping = (base64.b64decode(d[key], validate=True) for key in ("matrix_b64", "map_b64"))
        if len(raw) > PLATE96_MAX_BYTES or len(mapping) > PLATE96_MAX_BYTES:
            raise ValueError("Each plate input must be 1 MiB or smaller")
        mapped, manifest = plate96.convert(raw, mapping, d["experiment_id"], d["analyte"],
                                          d["unit"], mapper.DELIMITERS[d["delimiter"]])
        return self.json({"mapped_b64":base64.b64encode(mapped).decode("ascii"), "manifest":manifest})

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
