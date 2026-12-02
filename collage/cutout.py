"""Cut a plant out of a photograph along its own silhouette, with a torn paper edge.

Two local models, both run on the CPU through onnxruntime, nothing leaves the machine:
  SlimSAM (Xenova/slimsam-77-uniform)          outlines the thing under a point you give
  Depth Anything V2 Small (onnx-community)     says what is near, so the cut keeps the near layer
Edges come from OpenCV (Canny) and a noise field, never from a generator.

Usage:
  python -P cutout.py <image> <out_dir> --id roses --point 0.45,0.55 [--point ...] [--neg 0.1,0.1]
         [--credit "Photo: Bower, 2 Oct 2026"] [--long 2048] [--margin 10]
Writes <id>.png (RGBA, the plant with its paper margin), <id>.json (credit, source, box),
and <id>-check.jpg (mask, depth and result side by side).
"""
import argparse, json, os
import numpy as np, cv2, onnxruntime as ort

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models")
_sess = {}

def sess(name):
    if name not in _sess:
        _sess[name] = ort.InferenceSession(os.path.join(MODELS, name), providers=["CPUExecutionProvider"])
    return _sess[name]

def load(path, long_side):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"cannot read {path}")
    h, w = img.shape[:2]
    s = long_side / max(h, w)
    if s < 1:
        img = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    return img

def depth(img):
    """Relative inverse depth, 0 far .. 1 near, at the image's size."""
    h, w = img.shape[:2]
    s = 518 / min(h, w)
    nh, nw = max(14, round(h * s / 14) * 14), max(14, round(w * s / 14) * 14)
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (nw, nh), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    d = sess("depth-anything-v2-small.onnx").run(None, {"pixel_values": x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 1), np.percentile(d, 99)
    return np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)

def sam_embed(img):
    """SlimSAM's picture encoding: the slow half (about 2 s), done once per picture."""
    h, w = img.shape[:2]
    s = 1024 / max(h, w)
    rh, rw = round(h * s), round(w * s)
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (rw, rh), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    x = (x - [123.675, 116.28, 103.53]) / [58.395, 57.12, 57.375]
    pad = np.zeros((1024, 1024, 3), np.float32)
    pad[:rh, :rw] = x
    emb, pe = sess("slimsam-vision-encoder.onnx").run(None, {"pixel_values": pad.transpose(2, 0, 1)[None]})
    return emb, pe, (h, w)

def sam(img, pos, neg, enc=None):
    """Mask of the thing under the positive points (normalised x,y), avoiding the negative ones.
    enc: sam_embed(img), when the picture has been encoded already."""
    emb, pe, (h, w) = enc or sam_embed(img)
    s = 1024 / max(h, w)
    rh, rw = round(h * s), round(w * s)
    pts = [(px * rw, py * rh) for px, py in pos] + [(px * rw, py * rh) for px, py in neg]
    lab = [1] * len(pos) + [0] * len(neg)
    iou, masks = sess("slimsam-decoder.onnx").run(None, {
        "input_points": np.array(pts, np.float32)[None, None],
        "input_labels": np.array(lab, np.int64)[None, None],
        "image_embeddings": emb, "image_positional_embeddings": pe})
    iou, masks = iou[0, 0], masks[0, 0]
    # prefer the largest of the confident masks: a whole plant, not one leaf
    areas = [(m > 0).mean() for m in masks]
    ok = [i for i in range(3) if iou[i] >= iou.max() - 0.08]
    k = max(ok, key=lambda i: areas[i])
    m = cv2.resize(masks[k], (1024, 1024), interpolation=cv2.INTER_LINEAR)[:rh, :rw]
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
    return (m > 0).astype(np.uint8), float(iou[k])

def keep_near(mask, d):
    """Drop the parts of the mask that sit well behind the subject (sky and lawn caught at its edge)."""
    if mask.sum() < 50:
        return mask
    ref = np.median(d[mask > 0])
    near = (d >= ref - 0.28).astype(np.uint8)
    m = mask & near
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n > 1:
        big = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        keep = np.isin(lab, [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.02 * stats[big, cv2.CC_STAT_AREA]])
        m = keep.astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

def depth_layer(d, pos, tol):
    """Everything at least as near as the points, minus `tol`, joined to a point: a plant's own
    silhouette, stems and gaps included, wherever it stands in front of what is behind it."""
    h, w = d.shape
    refs = []
    for px, py in pos:
        x, y = int(px * (w - 1)), int(py * (h - 1))
        refs.append(np.median(d[max(0, y - 6):y + 7, max(0, x - 6):x + 7]))
    m = (d >= min(refs) - tol).astype(np.uint8)
    n, lab = cv2.connectedComponents(m, connectivity=8)
    keep = {lab[int(py * (h - 1)), int(px * (w - 1))] for px, py in pos} - {0}
    return np.isin(lab, list(keep)).astype(np.uint8)

def sky_matte(img, mask, cloud_v=165):
    """Remove sky (blue, or bright and colourless cloud) from a mask, for branches and stalks against the sky."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hh, ss, vv = (hsv[..., i].astype(np.int16) for i in range(3))
    sky = ((hh >= 92) & (hh <= 128) & (ss > 35) & (vv > 110)) | ((ss < 40) & (vv > cloud_v))
    sky = cv2.morphologyEx(sky.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = (mask & (1 - sky)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] > 0.0004 * m.size
    return keep[lab].astype(np.uint8)

def tear_frame(mask, seed, depth=70):
    """Where a plant runs off the photograph, tear it instead of leaving the camera's straight crop."""
    rng = np.random.default_rng(seed + 11)
    h, w = mask.shape
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)).astype(np.float32)
    lo = cv2.resize(rng.random((max(2, h // 45), max(2, w // 45))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    hi = cv2.GaussianBlur(rng.random((h, w)).astype(np.float32), (0, 0), 1.5)
    return (mask & (edge > depth * (0.25 + 1.3 * lo) + 6 * (hi - 0.5))).astype(np.uint8)

def torn(mask, img, margin, seed):
    """A paper margin that follows the silhouette loosely, with a torn, fibrous outer edge.
    Canny edges inside the plant pull the tear in where the picture has a strong contour."""
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    # low-frequency wobble plus fine fibre noise, both from the seed
    lo = cv2.resize(rng.random((max(2, h // 60), max(2, w // 60))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    hi = cv2.GaussianBlur(rng.random((h, w)).astype(np.float32), (0, 0), 1.2)
    dist = cv2.distanceTransform(1 - mask, cv2.DIST_L2, 5)
    edges = cv2.Canny(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 60, 160)
    pull = cv2.GaussianBlur((edges > 0).astype(np.float32), (0, 0), margin * 0.6)
    reach = margin * (0.55 + 0.9 * lo) * (1 - 0.35 * np.clip(pull * 4, 0, 1)) + 2.2 * (hi - 0.5)
    paper = ((dist <= reach) | (mask > 0)).astype(np.uint8)
    paper = cv2.morphologyEx(paper, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # keep only paper that belongs to a kept piece of plant
    n, lab = cv2.connectedComponents(paper, connectivity=8)
    keep = np.unique(lab[mask > 0]); keep = keep[keep > 0]
    return np.isin(lab, keep).astype(np.uint8)

def compose(img, mask, paper):
    """RGBA: the plant in its own pixels, a warm paper margin round it, a soft alpha at the tear."""
    h, w = mask.shape
    PAPER = np.array([232, 238, 241], np.float32)  # BGR, off-white newsprint
    soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.8)
    rgb = img.astype(np.float32) * soft[..., None] + PAPER * (1 - soft[..., None])
    grain = np.random.default_rng(3).normal(0, 4, (h, w, 1)).astype(np.float32)
    rgb = np.where(mask[..., None] > 0, rgb, np.clip(rgb + grain, 0, 255))
    a = cv2.GaussianBlur(paper.astype(np.float32), (0, 0), 0.7) * 255
    out = np.dstack([rgb, a]).astype(np.uint8)
    ys, xs = np.nonzero(paper)
    if len(ys) == 0:
        raise ValueError("nothing was cut: move the point onto the plant")
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return out[y0:y1, x0:x1], (int(x0), int(y0), int(x1 - x0), int(y1 - y0))

def find_mask(img, d, pos, neg=(), mode="sam", tol=0.12, sky=False, cloud_v=165, enc=None, use_depth=True):
    """The cut's mask, before any paper: what the CLI and the page both use."""
    iou = 0.0
    m = np.zeros(img.shape[:2], np.uint8)
    if mode in ("sam", "both"):
        m, iou = sam(img, pos, neg, enc)
        if use_depth:
            m = keep_near(m, d)
    if mode in ("depth", "both"):
        dl = depth_layer(d, pos, tol)
        m = dl if mode == "depth" else (m | dl)
    if sky:
        m = sky_matte(img, m, cloud_v)
    return m, iou

def finish(img, m, margin, seed):
    """Tear the paper round a mask: the RGBA cut-out and its box in the picture."""
    m = tear_frame(m, seed)
    paper = torn(m, img, margin, seed)
    paper = tear_frame(paper, seed + 1, depth=10)
    rgba, box = compose(img, m, paper)
    return rgba, box, m

def crop_frac(img, crop):
    """The part of the picture inside crop = [x0, y0, x1, y1] (fractions)."""
    if not crop:
        return img
    x0, y0, x1, y1 = crop
    H0, W0 = img.shape[:2]
    return img[int(y0 * H0):int(y1 * H0), int(x0 * W0):int(x1 * W0)].copy()

def pt(s):
    x, y = (float(v) for v in s.split(","))
    return x, y

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image"); ap.add_argument("out_dir")
    ap.add_argument("--id", required=True)
    ap.add_argument("--point", type=pt, action="append", required=True)
    ap.add_argument("--neg", type=pt, action="append", default=[])
    ap.add_argument("--credit", default="Photo: Bower")
    ap.add_argument("--licence", default="Bower's own photograph")
    ap.add_argument("--long", type=int, default=2048)
    ap.add_argument("--margin", type=float, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--no-depth", action="store_true")
    ap.add_argument("--mode", choices=["sam", "depth", "both"], default="sam",
                    help="sam: outline the thing under the point; depth: the near layer joined to the point")
    ap.add_argument("--tol", type=float, default=0.12, help="depth mode: how far behind the point still counts")
    ap.add_argument("--sky", action="store_true", help="remove sky from the cut (branches against the sky)")
    ap.add_argument("--cloud-v", type=int, default=165, help="with --sky: colourless pixels brighter than this are cloud (lower it for grey cloud)")
    ap.add_argument("--crop", type=lambda s: [float(v) for v in s.split(",")], default=None,
                    help="x0,y0,x1,y1 as fractions: cut only from this part of the photo; its edges tear like the frame's. Points stay in whole-photo fractions")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    img = crop_frac(load(a.image, a.long), a.crop)
    if a.crop:
        x0, y0, x1, y1 = a.crop
        rel = lambda p: [(p[0] - x0) / (x1 - x0), (p[1] - y0) / (y1 - y0)]
        a.point = [rel(p) for p in a.point]; a.neg = [rel(p) for p in a.neg]
    d = depth(img)
    m, iou = find_mask(img, d, a.point, a.neg, a.mode, a.tol, a.sky, a.cloud_v, use_depth=not a.no_depth)
    try:
        rgba, box, m = finish(img, m, a.margin, a.seed)
    except ValueError as e:
        raise SystemExit(str(e))
    cv2.imwrite(os.path.join(a.out_dir, a.id + ".png"), rgba)
    meta = {"id": a.id, "source": os.path.basename(a.image), "credit": a.credit, "licence": a.licence,
            "points": a.point, "negative": a.neg, "crop": a.crop, "sam_iou": round(iou, 3), "box_px": box,
            "size_px": [rgba.shape[1], rgba.shape[0]], "plant_share": round(float(m.mean()), 4)}
    with open(os.path.join(a.out_dir, a.id + ".json"), "w", encoding="utf8") as f:
        json.dump(meta, f, indent=2)
    # check sheet: photo with points, depth, result on grey
    h, w = img.shape[:2]
    t = img.copy()
    for px, py in a.point:
        cv2.circle(t, (int(px * w), int(py * h)), 14, (0, 200, 255), -1)
    for px, py in a.neg:
        cv2.circle(t, (int(px * w), int(py * h)), 14, (0, 0, 255), -1)
    dv = cv2.applyColorMap((d * 255).astype(np.uint8), cv2.COLORMAP_BONE)
    on = np.full((h, w, 3), 128, np.uint8)
    x0, y0, bw, bh = box
    al = rgba[..., 3:4].astype(np.float32) / 255
    on[y0:y0 + bh, x0:x0 + bw] = (rgba[..., :3] * al + on[y0:y0 + bh, x0:x0 + bw] * (1 - al)).astype(np.uint8)
    sheet = np.hstack([t, dv, on])
    s = 2400 / sheet.shape[1]
    cv2.imwrite(os.path.join(a.out_dir, a.id + "-check.jpg"), cv2.resize(sheet, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
    print(json.dumps(meta))

if __name__ == "__main__":
    main()
