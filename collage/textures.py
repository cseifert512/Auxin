"""Photo patches for cladding a snapshot: crops of our own photographs, one per patch.
Usage: python -P textures.py <photos_dir> <out_dir>"""
import sys, os, json, cv2
SRC, OUT = sys.argv[1], sys.argv[2]
CREDIT = "Photo: Bower, UK trip, Oct 2026"
# id: (file, crop as fractions x0, y0, x1, y1)
PATCHES = {
    "sky":    ("IMG_20261002_124029_124.jpg", (0.05, 0.02, 0.95, 0.45)),
    "lawn":   ("IMG_20261002_124136_125.jpg", (0.10, 0.55, 0.90, 0.98)),
    "bark":   ("IMG_20261002_124329_128.jpg", (0.30, 0.35, 0.70, 0.95)),
    "pine":   ("IMG_20261002_122657_120.jpg", (0.05, 0.45, 0.95, 0.98)),
    "meadow": ("IMG_20261002_125355_136.jpg", (0.18, 0.50, 1.00, 0.95)),
    "sea":    ("IMG_20261004_150443_163.jpg", (0.00, 0.15, 1.00, 0.52)),
}
os.makedirs(OUT, exist_ok=True)
names = {f[:19]: f for f in os.listdir(SRC)}
meta = {}
for k, (f, (x0, y0, x1, y1)) in PATCHES.items():
    real = names.get(f[:19]) or f
    im = cv2.imread(os.path.join(SRC, real))
    h, w = im.shape[:2]
    c = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    s = 1600 / max(c.shape[:2])
    c = cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(OUT, k + ".jpg"), c, [cv2.IMWRITE_JPEG_QUALITY, 88])
    meta[k] = {"source": real, "crop": [x0, y0, x1, y1], "credit": CREDIT, "licence": "Bower's own photograph"}
json.dump(meta, open(os.path.join(OUT, "textures.json"), "w"), indent=2)
print(list(meta))
