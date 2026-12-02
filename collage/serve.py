"""Bower Collage: the one local server for cutting, arranging, treating and exporting.

Usage: python -P serve.py [--port 5320] [--photos DIR]...
  http://127.0.0.1:5320/collage/              the tool (index.html)
  http://127.0.0.1:5320/collage/still.html    renders a clad snapshot (?save=name)

Photos come from collage/photos/ (uploads land in photos/uploads/) and from every --photos folder.
A photo's credit can sit beside it as <name>.json {"credit": ..., "licence": ...}.

GET  /api/photos                 every photo: id, name, folder, credit
GET  /api/photo/<id>?w=360       the photo, w pixels wide at most (cached)
POST /api/upload?name=x.jpg      body: the file; saved to photos/uploads/
POST /api/cut/preview            {photo, crop, pos, neg, mode, tol, sky} -> PNG mask of the crop
POST /api/cut/save               the same plus {id, credit, licence, margin, seed} -> library/<id>.png
GET  /api/library                every cut-out in library/ with its credit
GET  /api/buildings              every clad render in out/ that has marks
POST /api/bake                   {kind: cutout|building, from, to, png}: a treated copy, credit kept
GET  /api/recipes, POST /api/recipe/<name>, POST /api/compose/<name>
POST /save/<name>.png|.json      writes out/<name> (still.html, exports)
"""
import argparse, base64, hashlib, http.server, json, os, re, shutil, subprocess, sys, threading, time
from collections import OrderedDict
from urllib.parse import urlparse, parse_qs
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cutout as C

OUT, LIB, REC, PHOTOS, CACHE = (os.path.join(HERE, d) for d in ("out", "library", "recipes", "photos", ".cache"))
for d in (OUT, LIB, REC, PHOTOS, os.path.join(PHOTOS, "uploads"), os.path.join(CACHE, "thumbs")):
    os.makedirs(d, exist_ok=True)
NAME = re.compile(r"^[\w-]{1,80}$")
EXT = (".jpg", ".jpeg", ".png", ".webp")

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=5320)
ap.add_argument("--photos", action="append", default=[], help="another folder of photos to cut from")
ARGS = ap.parse_args()
ROOTS = [PHOTOS] + [os.path.abspath(p) for p in ARGS.photos]

# ---------- photos ----------
_photos = {}
def scan():
    found = {}
    for root in ROOTS:
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if not d.startswith(".")]
            for f in sorted(fns):
                if f.lower().endswith(EXT):
                    p = os.path.join(dp, f)
                    found[hashlib.sha1(p.encode()).hexdigest()[:12]] = p
    _photos.clear(); _photos.update(found)
    return found

def sidecar(path):
    j = os.path.splitext(path)[0] + ".json"
    if os.path.exists(j):
        try:
            m = json.load(open(j, encoding="utf8"))
            return m.get("credit", ""), m.get("licence", "")
        except ValueError:
            pass
    return "", ""

def read_reduced(path, want_long):
    """Decode no larger than needed: JPEG can decode at 1/2, 1/4 or 1/8 size directly."""
    flags = cv2.IMREAD_COLOR
    head = cv2.imread(path, cv2.IMREAD_REDUCED_COLOR_8)
    if head is not None:
        full_long = max(head.shape[:2]) * 8
        for f, k in ((8, cv2.IMREAD_REDUCED_COLOR_8), (4, cv2.IMREAD_REDUCED_COLOR_4), (2, cv2.IMREAD_REDUCED_COLOR_2)):
            if full_long / f >= want_long:
                flags = k; break
    img = cv2.imread(path, flags)
    if img is None:
        raise ValueError("cannot read " + os.path.basename(path))
    s = want_long / max(img.shape[:2])
    if s < 1:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return img

# ---------- cutting: the slow parts once per picture ----------
_cache, _lock = OrderedDict(), threading.Lock()
PREVIEW_LONG = 1536
def prepared(pid, crop):
    key = (pid, tuple(crop) if crop else None)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key); return _cache[key]
    img = C.crop_frac(read_reduced(_photos[pid], PREVIEW_LONG if not crop else 4096), crop)
    s = PREVIEW_LONG / max(img.shape[:2])
    if s < 1:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    item = {"img": img, "depth": C.depth(img), "enc": C.sam_embed(img)}
    with _lock:
        _cache[key] = item
        while len(_cache) > 4:
            _cache.popitem(last=False)
    return item

def rel_points(pts, crop):
    if not crop:
        return [list(map(float, p)) for p in pts]
    x0, y0, x1, y1 = crop
    return [[(p[0] - x0) / (x1 - x0), (p[1] - y0) / (y1 - y0)] for p in pts]

def cut_args(b):
    crop = b.get("crop") or None
    if crop and (crop[2] - crop[0] < 0.02 or crop[3] - crop[1] < 0.02):
        crop = None
    return dict(crop=crop, pos=rel_points(b.get("pos", []), crop), neg=rel_points(b.get("neg", []), crop),
                mode=b.get("mode", "both"), tol=float(b.get("tol", 0.12)), sky=bool(b.get("sky")))

def preview(b):
    a = cut_args(b)
    if not a["pos"]:
        raise ValueError("click on the plant first")
    p = prepared(b["photo"], a["crop"])
    m, iou = C.find_mask(p["img"], p["depth"], a["pos"], a["neg"], a["mode"], a["tol"], a["sky"], enc=p["enc"])
    ok, png = cv2.imencode(".png", m * 255)
    return png.tobytes(), iou, float(m.mean())

def save_cut(b):
    a = cut_args(b)
    cid = b.get("id", "")
    if not NAME.match(cid):
        raise ValueError("name the cut-out with letters, digits, - or _")
    path = _photos[b["photo"]]
    # the mask is the preview's own, made on the same picture at the same size, so what was seen
    # is what is saved (the near-layer rule can tip differently at another size); only the
    # picture it cuts is larger
    p = prepared(b["photo"], a["crop"])
    m, iou = C.find_mask(p["img"], p["depth"], a["pos"], a["neg"], a["mode"], a["tol"], a["sky"], enc=p["enc"])
    img = C.crop_frac(read_reduced(path, 8192 if a["crop"] else 3072), a["crop"])
    s = 3072 / max(img.shape[:2])
    if s < 1:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    if m.shape != img.shape[:2]:
        m = (cv2.resize(m.astype(np.float32), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR) > 0.5).astype(np.uint8)
    rgba, box, m = C.finish(img, m, float(b.get("margin", 14)), int(b.get("seed", 1)))
    credit, licence = sidecar(path)
    meta = {"id": cid, "source": os.path.basename(path), "credit": b.get("credit") or credit or "Photo: Bower",
            "licence": b.get("licence") or licence or "Bower's own photograph",
            "points": a["pos"], "negative": a["neg"], "crop": a["crop"], "mode": a["mode"], "tol": a["tol"], "sky": a["sky"],
            "sam_iou": round(iou, 3), "box_px": box, "size_px": [rgba.shape[1], rgba.shape[0]], "plant_share": round(float(m.mean()), 4),
            "made": time.strftime("%Y-%m-%d")}
    cv2.imwrite(os.path.join(LIB, cid + ".png"), rgba)
    json.dump(meta, open(os.path.join(LIB, cid + ".json"), "w", encoding="utf8"), indent=2)
    return meta

def compose(*args):
    p = subprocess.run([sys.executable, "-P", os.path.join(HERE, "compose.py"), *args], capture_output=True, text=True, cwd=HERE)
    if p.returncode:
        raise ValueError((p.stderr or p.stdout).strip().splitlines()[-1] if (p.stderr or p.stdout).strip() else "compose failed")

def bake(b):
    src, dst, kind = b.get("from", ""), b.get("to", ""), b.get("kind")
    if not (NAME.match(src) and NAME.match(dst)):
        raise ValueError("bad name")
    png = base64.b64decode(b["png"].split(",", 1)[-1])
    if cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED) is None:
        raise ValueError("not a picture")
    folder = LIB if kind == "cutout" else OUT if kind == "building" else None
    if not folder:
        raise ValueError("kind is cutout or building")
    meta = json.load(open(os.path.join(folder, src + ".json"), encoding="utf8"))
    open(os.path.join(folder, dst + ".png"), "wb").write(png)
    meta.update({"treated_from": meta.get("treated_from", src), "treatment": b.get("treatment")})
    if kind == "cutout":
        meta["id"] = dst
    json.dump(meta, open(os.path.join(folder, dst + ".json"), "w", encoding="utf8"), indent=2)
    if kind == "building":
        compose("--cut", dst)
    return {"saved": dst}

def buildings():
    out = []
    for f in sorted(os.listdir(OUT)):
        n = f[:-5]
        if f.endswith(".json") and os.path.exists(os.path.join(OUT, n + ".png")):
            try:
                m = json.load(open(os.path.join(OUT, f), encoding="utf8"))
            except ValueError:
                continue
            if "marks" in m:
                if not os.path.exists(os.path.join(OUT, n + "-cut.png")):
                    compose("--cut", n)
                out.append({"name": n, "snapshot": m.get("snapshot"), "variant": m.get("variant"), "treatment": m.get("treatment")})
    return out

# ---------- http ----------
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=TOP, **k)
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def send(self, body, ctype, code=200, extra=None):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def send_json(self, obj, code=200):
        self.send(json.dumps(obj).encode(), "application/json", code)
    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))
    def guard(self, fn):
        try:
            return fn()
        except (ValueError, KeyError, OSError) as e:
            return self.send_json({"error": str(e) or e.__class__.__name__}, 400)

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path == "/":
            self.send_response(302); self.send_header("Location", "/collage/"); self.end_headers(); return
        if u.path == "/api/photos":
            items = []
            for pid, p in scan().items():
                root = next(r for r in ROOTS if p.startswith(r))
                items.append({"id": pid, "name": os.path.splitext(os.path.basename(p))[0],
                              "folder": os.path.relpath(os.path.dirname(p), os.path.dirname(root)).replace("\\", "/"),
                              "credit": sidecar(p)[0]})
            return self.send_json(items)
        m = re.fullmatch(r"/api/photo/([0-9a-f]{12})", u.path)
        if m:
            def photo():
                pid = m.group(1)
                if pid not in _photos:
                    scan()
                w = max(64, min(2400, int(q.get("w", ["360"])[0])))
                c = os.path.join(CACHE, "thumbs", f"{pid}-{w}.jpg")
                if not os.path.exists(c):
                    cv2.imwrite(c, read_reduced(_photos[pid], w), [cv2.IMWRITE_JPEG_QUALITY, 86])
                self.send(open(c, "rb").read(), "image/jpeg")
            return self.guard(photo)
        if u.path == "/api/library":
            items = []
            for f in sorted(os.listdir(LIB)):
                if f.endswith(".json"):
                    mm = json.load(open(os.path.join(LIB, f), encoding="utf8"))
                    if os.path.exists(os.path.join(LIB, mm["id"] + ".png")):
                        items.append({k: mm.get(k) for k in ("id", "credit", "licence", "source", "size_px", "treated_from", "made")})
            return self.send_json(items)
        if u.path == "/api/buildings":
            return self.guard(lambda: self.send_json(buildings()))
        if u.path == "/api/recipes":
            return self.send_json(sorted(f[:-5] for f in os.listdir(REC) if f.endswith(".json")))
        return super().do_GET()

    def do_POST(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        m = re.fullmatch(r"/save/([\w.-]+\.(png|json|jpg))", u.path)
        if m:
            open(os.path.join(OUT, m.group(1)), "wb").write(self.body())
            self.send_response(204); self.end_headers(); return
        if u.path == "/api/upload":
            def up():
                name = re.sub(r"[^\w.-]", "_", os.path.basename(q.get("name", ["photo.jpg"])[0]))[:80]
                if not name.lower().endswith(EXT):
                    raise ValueError("a .jpg, .png or .webp, please")
                data = self.body()
                if cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) is None:
                    raise ValueError("that file is not a picture")
                p = os.path.join(PHOTOS, "uploads", name)
                open(p, "wb").write(data)
                scan()
                self.send_json({"id": hashlib.sha1(p.encode()).hexdigest()[:12], "name": os.path.splitext(name)[0]})
            return self.guard(up)
        if u.path == "/api/cut/preview":
            def pv():
                png, iou, share = preview(json.loads(self.body()))
                self.send(png, "image/png", extra={"X-Iou": f"{iou:.3f}", "X-Share": f"{share:.4f}"})
            return self.guard(pv)
        if u.path == "/api/cut/save":
            return self.guard(lambda: self.send_json(save_cut(json.loads(self.body()))))
        if u.path == "/api/bake":
            return self.guard(lambda: self.send_json(bake(json.loads(self.body()))))
        m = re.fullmatch(r"/api/recipe/([\w-]+)", u.path)
        if m:
            def rec():
                data = json.loads(self.body())
                json.dump(data, open(os.path.join(REC, m.group(1) + ".json"), "w", encoding="utf8"), indent=2)
                self.send_json({"saved": m.group(1)})
            return self.guard(rec)
        m = re.fullmatch(r"/api/compose/([\w-]+)", u.path)
        if m:
            def comp():
                compose(os.path.join(REC, m.group(1) + ".json"))
                self.send_json({"jpg": f"/collage/out/{m.group(1)}.jpg", "credits": f"/collage/out/{m.group(1)}.credits.json"})
            return self.guard(comp)
        self.send_error(404)
    def log_message(self, *a): pass

scan()
print(f"http://127.0.0.1:{ARGS.port}/collage/  ({len(_photos)} photos)", flush=True)
http.server.ThreadingHTTPServer(("127.0.0.1", ARGS.port), H).serve_forever()
