"""Comparison sheets from rendered styles and combinations.

  python -P sheets.py            the single-style sheets (styles.json), then the combination sheets (combos.json),
                                 the combination overview and the 1:1 crops of the torn edges
Reads out/<recipe>/<id>.jpg, written by render.py --all / --combos. Writes into out/."""
import os, sys, json
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from PIL import Image, ImageDraw, ImageFont
OUT = os.path.join(HERE, "out")
STYLES = json.load(open(os.path.join(HERE, "styles.json"), encoding="utf8"))
COMBOS = json.load(open(os.path.join(HERE, "combos.json"), encoding="utf8"))
NAMES = ["c1-living-meadow", "c2-living-paperbark", "c3-patches-meadow"]
TITLES = ["Meadow, living", "Paperbark, living", "Meadow, patched"]

def F(sz, bold=False):
    try: return ImageFont.truetype("C:/Windows/Fonts/" + ("consolab.ttf" if bold else "consola.ttf"), sz)
    except Exception: return ImageFont.load_default()

def thumb(path, w):
    im = Image.open(path).convert("RGB")
    return im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)

def sheet(name, title, items, fname, note, cols=4, tw=520):
    """A labelled grid of one composition in several styles. items: [{id, label}]. Same crop in every cell."""
    ims = [thumb(os.path.join(OUT, name, i["id"] + ".jpg"), tw) for i in items]
    th = ims[0].height; gx, gy, top, lab = 18, 12, 74, 62
    rows = (len(items) + cols - 1) // cols
    W = cols * tw + (cols + 1) * gx; H = top + rows * (th + lab + gy) + 10
    S = Image.new("RGB", (W, H), (244, 242, 236)); d = ImageDraw.Draw(S)
    d.text((gx, 16), title, fill=(30, 34, 32), font=F(22, True))
    d.text((gx, 46), note, fill=(110, 114, 110), font=F(15))
    for k, (it, im) in enumerate(zip(items, ims)):
        r, c = divmod(k, cols)
        x = gx + c * (tw + gx); y = top + r * (th + lab + gy)
        S.paste(im, (x, y + lab))
        d.text((x, y + 2), f"{k + 1:02d}  {it['label']}", fill=(30, 34, 32), font=F(17, True))
        d.text((x, y + 28), it["id"], fill=(110, 114, 110), font=F(14))
    S.save(os.path.join(OUT, fname))

def detail_sheet(name, title, items, fname, box, cols=4, cw=520, ch=380):
    """The same patch of page in every cell at 1:1 (no resampling): the edges as the pixels make them."""
    gx, gy, top, lab = 18, 12, 74, 62
    rows = (len(items) + cols - 1) // cols
    W = cols * cw + (cols + 1) * gx; H = top + rows * (ch + lab + gy) + 10
    S = Image.new("RGB", (W, H), (244, 242, 236)); d = ImageDraw.Draw(S)
    d.text((gx, 16), title + ", detail at 1:1", fill=(30, 34, 32), font=F(22, True))
    d.text((gx, 46), "The same patch of the 2160 px page in every cell, one screen pixel per page pixel.", fill=(110, 114, 110), font=F(15))
    for k, it in enumerate(items):
        im = Image.open(os.path.join(OUT, name, it["id"] + ".jpg")).convert("RGB")
        x0, y0 = int(box[0] * im.width), int(box[1] * im.height)
        r, cc = divmod(k, cols)
        x = gx + cc * (cw + gx); y = top + r * (ch + lab + gy)
        S.paste(im.crop((x0, y0, x0 + cw, y0 + ch)), (x, y + lab))
        d.text((x, y + 2), f"{k + 1:02d}  {it['label']}", fill=(30, 34, 32), font=F(17, True))
        d.text((x, y + 28), it["id"], fill=(110, 114, 110), font=F(14))
    S.save(os.path.join(OUT, fname))

def overview(items, fname, heading, tw=250):
    gx, top, lab, left = 10, 96, 0, 150
    ims = [[thumb(os.path.join(OUT, n, i["id"] + ".jpg"), tw) for i in items] for n in NAMES]
    th = ims[0][0].height
    W = len(items) * tw + (len(items) + 1) * gx + left; H = top + len(NAMES) * (th + gx) + 10
    S = Image.new("RGB", (W, H), (244, 242, 236)); d = ImageDraw.Draw(S)
    d.text((gx, 14), heading, fill=(30, 34, 32), font=F(22, True))
    for c, it in enumerate(items):
        x = left + gx + c * (tw + gx)
        d.text((x, top - 62), f"{c + 1:02d}", fill=(30, 34, 32), font=F(15, True))
        words, line = it["label"].split(), ""
        for w_ in words:                                   # wrap the label to the column
            if len(line + " " + w_) > 27 and line:
                d.text((x, top - 44 + 0), line, fill=(30, 34, 32), font=F(13)); line = w_; top_off = 15
            else:
                line = (line + " " + w_).strip()
        # two label lines at most: first line printed above when wrapped, the rest below it
        d.text((x, top - 44 + (15 if len(it["label"]) > 27 else 0)), line, fill=(30, 34, 32), font=F(13))
    for r, (n, row) in enumerate(zip(NAMES, ims)):
        y = top + r * (th + gx)
        d.text((gx, y + 6), TITLES[r], fill=(30, 34, 32), font=F(14, True))
        for c, im in enumerate(row):
            S.paste(im, (left + gx + c * (tw + gx), y))
    S.save(os.path.join(OUT, fname))

def side_by_side(name, ids, box, fname, labels):
    """Crops of the same patch, side by side, at 1:1 with a caption strip above each."""
    x0, y0, x1, y1 = box
    cs = [cv2.imread(os.path.join(OUT, name, i + ".jpg"))[y0:y1, x0:x1] for i in ids]
    gap = np.full((cs[0].shape[0] + 34, 14, 3), (236, 242, 244), np.uint8)
    cells = []
    for c, lab in zip(cs, labels):
        cap = Image.new("RGB", (c.shape[1], 34), (244, 242, 236))
        ImageDraw.Draw(cap).text((8, 8), lab, fill=(30, 34, 32), font=F(16, True))
        cells.append(np.vstack([np.asarray(cap)[..., ::-1], c]))
    row = []
    for k, c in enumerate(cells):
        row.append(c)
        if k < len(cells) - 1: row.append(gap)
    cv2.imwrite(os.path.join(OUT, fname), np.hstack(row))

if __name__ == "__main__":
    for n, t in zip(NAMES, TITLES):
        recipe = json.load(open(os.path.join(HERE, "recipes", n + ".json"), encoding="utf8"))
        sheet(n, t, STYLES, n + "-sheet.png", "Single styles, same crop in every cell. The id is the recipe's \"style\" key.")
        detail_sheet(n, t, STYLES, n + "-detail.png", recipe["detail"])
        sheet(n, t + ": combinations", COMBOS, f"combos-{n}-sheet.png",
              "Edge treatment plus layers, same crop in every cell. The id is the recipe's \"style\" (ids joined with +).")
    overview(COMBOS, "combos-overview.png", "Bower Collage: eight combinations on three compositions")
    box = (110, 1080, 690, 1480)
    side_by_side("c1-living-meadow", ["torn", "torn-wide"], box, "torn-wide-1to1.png", ["torn (before)", "torn-wide (2x the white margin)"])
    print("sheets written to", OUT)
