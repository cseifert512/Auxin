"""Compose a collage still from a recipe: paper, a rendered snapshot cut out with a torn margin,
and cut-out plants placed on its members.

Usage: python -P compose.py recipes/<name>.json  ->  out/<name>.jpg and out/<name>.credits.json

A recipe (the arranging interface will write the same file):
{
  "building": "bldg-patches",            # out/<building>.png and .json, made by still.html
  "paper": [236, 233, 226],              # RGB
  "margin": 16, "seed": 4,
  "items": [                             # drawn in this order; "layer" puts an item behind the building
    {"asset": "roses", "at": "R1.B1.arch.R:foot", "height": 0.55, "anchor": "bottom",
     "dx": 0, "dy": 0, "rot": 0, "flip": false, "layer": "front"}
  ]
}
"at" is a member and :foot or :top (from the render's marks), or [x, y] as fractions of the frame.
"height" is a share of the building's height on the page. "anchor" is the point of the cut-out
that sits on "at": bottom, top or centre.
"""
import json, os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cutout import torn  # the same tear as the plants

def over(dst, rgba, x, y, shadow=True):
    """Alpha-blend rgba onto dst with its top-left at (x, y), with a soft paper shadow."""
    h, w = rgba.shape[:2]
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = src[..., 3:4] / 255
    if shadow:
        sh = cv2.GaussianBlur(rgba[..., 3].astype(np.float32) / 255, (0, 0), 5) * 0.22
        sx, sy = x + 5, y + 7
        sx0, sy0, sx1, sy1 = max(0, sx), max(0, sy), min(W, sx + w), min(H, sy + h)
        if sx0 < sx1 and sy0 < sy1:
            s = sh[sy0 - sy:sy1 - sy, sx0 - sx:sx1 - sx][..., None]
            dst[sy0:sy1, sx0:sx1] = dst[sy0:sy1, sx0:sx1] * (1 - s) + np.array([60, 55, 50], np.float32) * s
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + src[..., :3] * a

def paper_ground(h, w, rgb, seed):
    rng = np.random.default_rng(seed)
    g = np.empty((h, w, 3), np.float32)
    g[:] = rgb[::-1]
    g += cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 2)[..., None] * 2.2
    g += cv2.resize(rng.normal(0, 1, (h // 80 + 2, w // 80 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)[..., None] * 1.6
    return g

def main(path):
    r = json.load(open(path, encoding="utf8"))
    name = os.path.splitext(os.path.basename(path))[0]
    b = cv2.imread(os.path.join(HERE, "out", r["building"] + ".png"), cv2.IMREAD_UNCHANGED)
    marks = json.load(open(os.path.join(HERE, "out", r["building"] + ".json"), encoding="utf8"))
    byname = {m["name"]: m for m in marks["marks"]}
    H, W = b.shape[:2]
    canvas = paper_ground(H, W, np.array(r.get("paper", [236, 233, 226]), np.float32), r.get("seed", 4))
    # the building, cut out of its render with a torn paper margin
    m = (b[..., 3] > 8).astype(np.uint8)
    ys, xs = np.nonzero(m)
    bh = ys.max() - ys.min()
    paper = torn(m, b[..., :3], r.get("margin", 6), r.get("seed", 4))
    PAPER = np.array([241, 244, 245], np.float32)
    al = b[..., 3:4].astype(np.float32) / 255
    rgb = b[..., :3].astype(np.float32) * al + PAPER * (1 - al)
    bldg = np.dstack([rgb, cv2.GaussianBlur(paper.astype(np.float32), (0, 0), 0.7) * 255]).astype(np.uint8)
    # the Arrange step draws this same cut, so what is arranged is what is rendered
    cv2.imwrite(os.path.join(HERE, "out", r["building"] + "-cut.png"), bldg)
    if r.get("cut_only"):
        return

    credits = {"building": {"snapshot": marks["snapshot"], "variant": marks["variant"],
                            "patches": json.load(open(os.path.join(HERE, "textures", "textures.json")))},
               "plants": []}

    def place(it):
        a = cv2.imread(os.path.join(HERE, "library", it["asset"] + ".png"), cv2.IMREAD_UNCHANGED)
        meta = json.load(open(os.path.join(HERE, "library", it["asset"] + ".json"), encoding="utf8"))
        credits["plants"].append({"asset": it["asset"], "source": meta["source"], "credit": meta["credit"], "licence": meta["licence"]})
        if it.get("flip"):
            a = a[:, ::-1]
        s = it.get("height", 0.4) * bh / a.shape[0]
        a = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        if it.get("rot"):
            h, w = a.shape[:2]
            M = cv2.getRotationMatrix2D((w / 2, h), it["rot"], 1)
            c, sn = abs(M[0, 0]), abs(M[0, 1])
            nw, nh = int(h * sn + w * c), int(h * c + w * sn)
            M[0, 2] += nw / 2 - w / 2; M[1, 2] += nh - h
            a = cv2.warpAffine(a, M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
        at = it["at"]
        if isinstance(at, str):
            mem, end = at.split(":")
            x, y = byname[mem][end][:2]
        else:
            x, y = at[0] * W, at[1] * H
        h, w = a.shape[:2]
        anc = it.get("anchor", "bottom")
        ox = x - w / 2 + it.get("dx", 0) * bh
        oy = (y - h if anc == "bottom" else y if anc == "top" else y - h / 2) + it.get("dy", 0) * bh
        over(canvas, a, int(ox), int(oy))

    for it in r["items"]:
        if it.get("layer") == "back":
            place(it)
    over(canvas, bldg, 0, 0)
    for it in r["items"]:
        if it.get("layer") != "back":
            place(it)
    if r.get("aspect"):
        ax, ay = r["aspect"]
        inked = np.abs(canvas - paper_ground(H, W, np.array(r.get("paper", [236, 233, 226]), np.float32), r.get("seed", 4))).sum(2) > 12
        ys, xs = np.nonzero(inked)
        cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
        pad = r.get("pad", 0.1)
        cw, ch = (xs.max() - xs.min()) * (1 + 2 * pad), (ys.max() - ys.min()) * (1 + 2 * pad)
        if cw / ch < ax / ay: cw = ch * ax / ay
        else: ch = cw * ay / ax
        big = np.empty((int(ch) + 4 * H, int(cw) + 4 * W, 3), np.float32)
        big[:] = canvas.mean((0, 1))
        big = paper_ground(big.shape[0], big.shape[1], np.array(r.get("paper", [236, 233, 226]), np.float32), r.get("seed", 4) + 1)
        oy, ox = big.shape[0] // 2 - int(cy), big.shape[1] // 2 - int(cx)
        f = cv2.GaussianBlur(cv2.dilate(inked.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(np.float32), (0, 0), 6)[..., None]
        big[oy:oy + H, ox:ox + W] = canvas * f + big[oy:oy + H, ox:ox + W] * (1 - f)
        y0, x0 = big.shape[0] // 2 - int(ch / 2), big.shape[1] // 2 - int(cw / 2)
        canvas = cv2.resize(big[y0:y0 + int(ch), x0:x0 + int(cw)], (r.get("out_w", 2160), int(r.get("out_w", 2160) * ay / ax)), interpolation=cv2.INTER_AREA)
    out = os.path.join(HERE, "out", name)
    cv2.imwrite(out + ".jpg", np.clip(canvas, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    json.dump(credits, open(out + ".credits.json", "w", encoding="utf8"), indent=2)
    print(out + ".jpg")

if __name__ == "__main__":
    if sys.argv[1] == "--cut":   # compose.py --cut bldg-patches: only the building's torn cut-out
        tmp = os.path.join(HERE, "out", "_cut.json")
        json.dump({"building": sys.argv[2], "items": [], "cut_only": True}, open(tmp, "w"))
        main(tmp); os.remove(tmp)
    else:
        main(sys.argv[1])
