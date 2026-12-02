"""Comparison sheets from rendered styles.

  python -P sheets.py            one labelled sheet per composition (out/<recipe>-sheet.png), the overview
                                 (out/overview.png) and a 1:1 crop of a torn edge (out/torn-edge-1to1.png)
Reads out/<recipe>/<style>.jpg, written by render.py --all."""
import os, sys, json
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from PIL import Image, ImageDraw, ImageFont
OUT = os.path.join(HERE, "out")
INFO = json.load(open(os.path.join(HERE, "styles.json"), encoding="utf8"))

def F(sz, bold=False):
    try: return ImageFont.truetype("C:/Windows/Fonts/" + ("consolab.ttf" if bold else "consola.ttf"), sz)
    except Exception: return ImageFont.load_default()

def detail_sheet(name, title, box, cols=4, cw=520, ch=380):
    """Eight crops of the same patch of page at 1:1 (no resampling): the edges as the pixels make them."""
    ids = [s["id"] for s in INFO]
    gx, gy, top, lab = 18, 12, 74, 44
    rows = (len(ids) + cols - 1) // cols
    W = cols * cw + (cols + 1) * gx; H = top + rows * (ch + lab + gy) + 10
    S = Image.new("RGB", (W, H), (244, 242, 236)); d = ImageDraw.Draw(S)
    d.text((gx, 16), title + ", detail at 1:1", fill=(30, 34, 32), font=F(22, True))
    d.text((gx, 46), "The same patch of the 2160 px page in every cell, one screen pixel per page pixel.", fill=(110, 114, 110), font=F(15))
    for k, s in enumerate(INFO):
        im = Image.open(os.path.join(OUT, name, s["id"] + ".jpg")).convert("RGB")
        x0, y0 = int(box[0] * im.width), int(box[1] * im.height)
        c = im.crop((x0, y0, x0 + cw, y0 + ch))
        r, cc = divmod(k, cols)
        x = gx + cc * (cw + gx); y = top + r * (ch + lab + gy)
        S.paste(c, (x, y + lab))
        d.text((x, y + 2), f"{k + 1:02d}  {s['id']}", fill=(30, 34, 32), font=F(18, True))
        d.text((x, y + 24), s["label"], fill=(110, 114, 110), font=F(14))
    S.save(os.path.join(OUT, name + "-detail.png"))

def thumb(path, w):
    im = Image.open(path).convert("RGB")
    return im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)

def sheet(name, title, cols=4, tw=520):
    ids = [s["id"] for s in INFO]
    ims = [thumb(os.path.join(OUT, name, i + ".jpg"), tw) for i in ids]
    th = ims[0].height; gx, gy, top, lab = 18, 12, 74, 44
    rows = (len(ids) + cols - 1) // cols
    W = cols * tw + (cols + 1) * gx; H = top + rows * (th + lab + gy) + 10
    S = Image.new("RGB", (W, H), (244, 242, 236)); d = ImageDraw.Draw(S)
    d.text((gx, 16), title, fill=(30, 34, 32), font=F(22, True))
    d.text((gx, 46), "Same crop in every cell. Style ids are the recipe's \"style\" key.", fill=(110, 114, 110), font=F(15))
    for k, (s, im) in enumerate(zip(INFO, ims)):
        r, c = divmod(k, cols)
        x = gx + c * (tw + gx); y = top + r * (th + lab + gy)
        S.paste(im, (x, y + lab))
        d.text((x, y + 2), f"{k + 1:02d}  {s['id']}", fill=(30, 34, 32), font=F(18, True))
        d.text((x, y + 24), s["label"], fill=(110, 114, 110), font=F(14))
    S.save(os.path.join(OUT, name + "-sheet.png"))
    return S

def overview(names, titles, tw=270):
    ids = [s["id"] for s in INFO]
    gx, gy, top, lab = 10, 10, 70, 30
    ims = [[thumb(os.path.join(OUT, n, i + ".jpg"), tw) for i in ids] for n in names]
    th = ims[0][0].height
    W = len(ids) * tw + (len(ids) + 1) * gx + 150; H = top + len(names) * (th + gy) + 10
    S = Image.new("RGB", (W, H), (244, 242, 236)); d = ImageDraw.Draw(S)
    d.text((gx, 14), "Bower Collage: eight styles on three compositions", fill=(30, 34, 32), font=F(22, True))
    for c, s in enumerate(INFO):
        d.text((150 + gx + c * (tw + gx), top - 28), f"{c + 1:02d} {s['id']}", fill=(30, 34, 32), font=F(15, True))
    for r, (n, row) in enumerate(zip(names, ims)):
        y = top + r * (th + gy)
        d.text((gx, y + 6), titles[r], fill=(30, 34, 32), font=F(14, True))
        for c, im in enumerate(row):
            S.paste(im, (150 + gx + c * (tw + gx), y))
    S.save(os.path.join(OUT, "overview.png"))

def edge_crop(name, style, box, out, scale=1):
    """A 1:1 crop (no resampling) so the edge can be judged at the pixels it is made of."""
    im = cv2.imread(os.path.join(OUT, name, style + ".jpg"))
    x0, y0, x1, y1 = box
    c = im[y0:y1, x0:x1]
    if scale != 1: c = cv2.resize(c, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(out, c)

def torn_proof(name, box, out):
    """Clean, torn and strips side by side at 1:1: the proof that the torn edge reads as paper."""
    cs = []
    for sid in ("clean", "torn", "strips"):
        im = cv2.imread(os.path.join(OUT, name, sid + ".jpg"))
        x0, y0, x1, y1 = box
        cs.append(im[y0:y1, x0:x1])
    gap = np.full((cs[0].shape[0], 14, 3), (236, 242, 244), np.uint8)
    cv2.imwrite(out, np.hstack([cs[0], gap, cs[1], gap, cs[2]]))

if __name__ == "__main__":
    names = ["c1-living-meadow", "c2-living-paperbark", "c3-patches-meadow"]
    titles = ["Meadow, living", "Paperbark, living", "Meadow, patched"]
    for n, t in zip(names, titles):
        sheet(n, t)
        detail_sheet(n, t, json.load(open(os.path.join(HERE, "recipes", n + ".json"), encoding="utf8"))["detail"])
    overview(names, titles)
    torn_proof("c1-living-meadow", (110, 1080, 690, 1480), os.path.join(OUT, "torn-edge-1to1.png"))
    print("sheets written to", OUT)
