"""Local server for the collage studio. Serves the repository read-only, saves renders and recipes,
and runs compose.py for the studio's Render button.

Usage: python -P serve.py [port]
  http://127.0.0.1:5320/collage/studio.html   arrange cut-outs on a snapshot
  http://127.0.0.1:5320/collage/still.html    render a clad snapshot (?save=name)
GET  /api/library            every cut-out in library/ with its credit
GET  /api/recipes            the recipe names in recipes/
POST /save/<name>.png|.json  writes out/<name>          (still.html)
POST /api/recipe/<name>      writes recipes/<name>.json  (studio)
POST /api/compose/<name>     runs compose.py on recipes/<name>.json, answers with the output path
"""
import http.server, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
OUT, LIB, REC = (os.path.join(HERE, d) for d in ("out", "library", "recipes"))
for d in (OUT, LIB, REC):
    os.makedirs(d, exist_ok=True)

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=TOP, **k)
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/library":
            items = []
            for f in sorted(os.listdir(LIB)):
                if f.endswith(".json"):
                    m = json.load(open(os.path.join(LIB, f), encoding="utf8"))
                    if os.path.exists(os.path.join(LIB, m["id"] + ".png")):
                        items.append({k: m.get(k) for k in ("id", "credit", "licence", "source", "size_px")})
            return self.send_json(items)
        if self.path == "/api/recipes":
            return self.send_json(sorted(f[:-5] for f in os.listdir(REC) if f.endswith(".json")))
        return super().do_GET()
    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))
    def do_POST(self):
        m = re.fullmatch(r"/save/([\w.-]+\.(png|json))", self.path)
        if m:
            open(os.path.join(OUT, m.group(1)), "wb").write(self.body())
            self.send_response(204); self.end_headers(); return
        m = re.fullmatch(r"/api/recipe/([\w-]+)", self.path)
        if m:
            data = json.loads(self.body())          # refuse anything that is not JSON
            with open(os.path.join(REC, m.group(1) + ".json"), "w", encoding="utf8") as f:
                json.dump(data, f, indent=2)
            return self.send_json({"saved": m.group(1)})
        m = re.fullmatch(r"/api/compose/([\w-]+)", self.path)
        if m:
            p = subprocess.run([sys.executable, "-P", os.path.join(HERE, "compose.py"),
                                os.path.join(REC, m.group(1) + ".json")], capture_output=True, text=True, cwd=HERE)
            if p.returncode:
                return self.send_json({"error": p.stderr[-1500:]}, 500)
            return self.send_json({"jpg": f"/collage/out/{m.group(1)}.jpg"})
        self.send_error(404)
    def log_message(self, *a): pass

port = int(sys.argv[1]) if len(sys.argv) > 1 else 5320
print(f"http://127.0.0.1:{port}/collage/studio.html", flush=True)
http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
