"""Local server for the collage studio. Serves the repository read-only and saves renders.
Usage: python -P serve.py [port]   then open http://127.0.0.1:5320/collage/still.html
GET  anything under the repository top.  POST /save/<name>.png|.json writes collage/out/<name>."""
import http.server, os, re, sys
TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(TOP, "collage", "out")
os.makedirs(OUT, exist_ok=True)
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=TOP, **k)
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def do_POST(self):
        m = re.fullmatch(r"/save/([\w.-]+\.(png|json))", self.path)
        if not m: self.send_error(404); return
        n = int(self.headers.get("Content-Length", 0))
        with open(os.path.join(OUT, m.group(1)), "wb") as f: f.write(self.rfile.read(n))
        self.send_response(204); self.end_headers()
    def log_message(self, *a): pass
port = int(sys.argv[1]) if len(sys.argv) > 1 else 5320
print(f"http://127.0.0.1:{port}/collage/still.html", flush=True)
http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
