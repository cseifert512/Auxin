"""The design's bonds, drawn plainly: each bond's planned ladder against the band the simulator predicts, and each
stem's thickness against what the structure counts on. Then, beside it, the stills of the grown structure.

    python pipeline/bonds-chart.py <bonds.json> <out folder>

Reads the report `npm run bonds` writes (pipeline/bonds.mjs) and works nothing out about plants: every figure on the
chart is one of the report's. Black is the plan, grey the prediction, red where the two part. Writes
plan-and-prediction.png and, for each bond with stills, bonds-<id>.png.
"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

PAPER = (250, 250, 247)
INK = (24, 24, 24)
GREY = (150, 150, 150)
PALE = (215, 215, 212)
RED = (190, 30, 30)

FONT_DIRS = [r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu", "/Library/Fonts", "/System/Library/Fonts/Supplemental"]


def font(size, bold=False):
    names = ["arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf", "Arial.ttf"]
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F = font(20)
FS = font(16)
FB = font(24, bold=True)
FT = font(30, bold=True)

WORDS = {"held": "held", "grown_over": "grown over", "merged_wood": "merged wood", "shared_ring": "shared ring", "tested": "tested", "parted": "parted", "planned": "planned"}
ROWS = ["held", "grown_over", "merged_wood", "shared_ring", "tested"]


def wrap(draw, text, f, width):
    words, lines, line = text.split(), [], ""
    for w in words:
        trial = f"{line} {w}".strip()
        if draw.textlength(trial, font=f) > width and line:
            lines.append(line)
            line = w
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def text_block(draw, xy, text, f, width, fill=INK, gap=4):
    x, y = xy
    for line in wrap(draw, text, f, width):
        draw.text((x, y), line, font=f, fill=fill)
        y += f.size + gap
    return y


def diamond(draw, cx, cy, r, outline, fill=None, width=3):
    draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], outline=outline, fill=fill, width=width)


def bond_panel(draw, x0, y0, w, report, bond, years):
    """A bond's ladder: rows are states, across are phase years. Black diamonds the plan, grey bars the prediction."""
    draw.text((x0, y0), f"{bond['id']}: {bond.get('how', '')}, {bond.get('heldBy', '')}, bark {bond.get('bark', '')}", font=FB, fill=INK)
    y = y0 + 40
    if not bond["grown"]:
        return text_block(draw, (x0, y), "Not grown yet. " + bond["notGrown"], F, w, fill=RED) + 20
    left = x0 + 150
    right = x0 + w - 20
    row_h = 46
    top = y + 10
    sx = lambda yr: left + (right - left) * yr / max(1, years)
    # the year grid
    for yr in range(0, years + 1):
        x = sx(yr)
        draw.line([(x, top - 6), (x, top + row_h * len(ROWS))], fill=PALE, width=1)
        label = f"{yr}"
        draw.text((x - draw.textlength(label, font=FS) / 2, top + row_h * len(ROWS) + 6), label, font=FS, fill=GREY)
    draw.text((left, top + row_h * len(ROWS) + 28), "growing seasons after planting (phase year)", font=FS, fill=GREY)
    steps = {s["state"]: s for s in bond["steps"]}
    for i, state in enumerate(ROWS):
        cy = top + row_h * i + row_h / 2
        draw.text((x0, cy - 11), WORDS[state], font=F, fill=INK)
        if state == "tested":
            draw.text((left + 8, cy - 9), "not predicted by the simulator", font=FS, fill=GREY)
        else:
            # the band of years in which the state begins, were the join to take, from the report's runs
            band = (bond.get("reached") or {}).get(state)
            if band and None not in band.values():
                lo, mid, hi = band["low"], band["as_modelled"], band["high"]
                draw.line([(sx(hi), cy), (right, cy)], fill=PALE, width=6)
                draw.rectangle([sx(lo) - 3, cy - 9, sx(hi) + 3, cy + 9], fill=GREY)
                draw.line([(sx(mid), cy - 14), (sx(mid), cy + 14)], fill=INK, width=3)
        s = steps.get(state)
        if s:
            parted = s["verdict"] in ("behind", "depends")
            colour = RED if parted else INK
            cx = sx(s["year"])
            diamond(draw, cx, cy, 11, colour, fill=PAPER, width=3)
            tag = f"planned by {s['by']}" + (" - behind" if s["verdict"] == "behind" else " - only sometimes" if s["verdict"] == "depends" else "")
            tx = cx + 16 if cx + 16 + draw.textlength(tag, font=FS) < right else cx - 16 - draw.textlength(tag, font=FS)
            draw.text((tx, cy - 30), tag, font=FS, fill=colour)
    y = top + row_h * len(ROWS) + 60
    share = bond.get("share") or {}
    note = (
        f"Grey: the years in which each state begins if the join takes, from every join at the low end of its seasons to every join at the high end; "
        f"the black tick is the join's own draw. Whether it takes at all is a provisional share ({share.get('value')}); if it does not, it parts "
        f"and reaches none of them."
    )
    return text_block(draw, (x0, y), note, FS, w, fill=GREY) + 16


def member_panel(draw, x0, y0, w, h, m, years, parting):
    """A stem's thickness by year at its foot and at its bonds, against what the structure counts on."""
    draw.text((x0, y0), f"{m['id']}: thickness, mm", font=FB, fill=INK)
    left, right = x0 + 60, x0 + w - 20
    top, bottom = y0 + 46, y0 + h - 40
    pts = [p for p in m.get("byYear", []) if p["foot"]]
    values = ([m["counts"]["mm"]] if m.get("counts") else []) + ([m["stock"]["diameter_mm"]] if (m.get("stock") or {}).get("diameter_mm") else [])
    for p in pts:
        values += [v for v in (p["foot"]["low"], p["foot"]["high"], p["foot"]["as_modelled"]) if v is not None]
        for b in p["bonds"]:
            values += [v for v in (b["low"], b["high"], b["as_modelled"]) if v is not None]
    top_mm = max(values + [10]) * 1.15
    sx = lambda yr: left + (right - left) * yr / max(1, years)
    sy = lambda mm: bottom - (bottom - top) * mm / top_mm
    for yr in range(0, years + 1):
        draw.line([(sx(yr), top), (sx(yr), bottom)], fill=PALE, width=1)
        draw.text((sx(yr) - 5, bottom + 6), str(yr), font=FS, fill=GREY)
    step = 20 if top_mm > 60 else 10
    for mm in range(0, int(top_mm) + 1, step):
        draw.line([(left, sy(mm)), (right, sy(mm))], fill=PALE, width=1)
        draw.text((x0, sy(mm) - 9), str(mm), font=FS, fill=GREY)

    def series(get, dash=False, label=None):
        xy = [(sx(p["year"]), sy(get(p))) for p in pts if get(p) is not None]
        if len(xy) < 1:
            return
        for a, b in zip(xy, xy[1:]):
            if dash:
                n = 12
                for k in range(0, n, 2):
                    pa = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                    pb = (a[0] + (b[0] - a[0]) * (k + 1) / n, a[1] + (b[1] - a[1]) * (k + 1) / n)
                    draw.line([pa, pb], fill=INK, width=3)
            else:
                draw.line([a, b], fill=INK, width=3)
        for p in xy:
            draw.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=INK)
        if label:
            draw.text((xy[-1][0] - draw.textlength(label, font=FS) - 8, xy[-1][1] - 26), label, font=FS, fill=INK)

    # the band between the growth ends, where there is one
    for p in pts:
        f = p["foot"]
        if f["low"] is not None and f["high"] is not None and abs(f["high"] - f["low"]) > 0.5:
            draw.rectangle([sx(p["year"]) - 5, sy(f["high"]), sx(p["year"]) + 5, sy(f["low"])], fill=GREY)
    series(lambda p: p["foot"]["as_modelled"], label="at the foot")
    for i, b in enumerate(m.get("bonds", [])):
        series(lambda p, i=i: p["bonds"][i]["as_modelled"] if i < len(p["bonds"]) else None, dash=True, label=f"at {b['id']}")
    stock = (m.get("stock") or {}).get("diameter_mm")
    if stock:
        cx, cy = sx(0), sy(stock)
        draw.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=INK, width=3, fill=PAPER)
        draw.text((cx + 8, cy - 32), f"stock {stock} mm (given)", font=FS, fill=INK)
    if m.get("counts") and m["counts"].get("year"):
        short = any(x["about"] == m["id"] and x["verdict"] == "short" for x in parting)
        colour = RED if short else INK
        cx, cy = sx(m["counts"]["year"]), sy(m["counts"]["mm"])
        draw.line([(cx - 26, cy), (cx + 6, cy)], fill=colour, width=4)
        diamond(draw, cx, cy, 10, colour, fill=PAPER)
        tag = f"counts on {m['counts']['mm']} mm by {m['counts']['by']}" + (" - short" if short else "")
        draw.text((cx - draw.textlength(tag, font=FS) - 16, cy - 30), tag, font=FS, fill=colour)
    return bottom + 40


def chart(report):
    years = max([s["year"] for b in report["bonds"] for s in b.get("steps", [])] + [m["counts"]["year"] for m in report["members"] if m.get("counts") and m["counts"].get("year") is not None] + [1])
    W = 1500
    img = Image.new("RGB", (W, 4000), PAPER)
    d = ImageDraw.Draw(img)
    x0, w = 50, W - 100
    d.text((x0, 40), f"{report['structure']}: each bond's plan against what the simulator predicts", font=FT, fill=INK)
    y = text_block(
        d,
        (x0, 90),
        f"Provisional. How soon a join grows over and the share that take are design assumptions nobody has measured; so is how a stem thickens. "
        f"Planted in {report['plantingYear']}, assumed: the structure gives no date. Black is the plan, grey the prediction, red where they part.",
        F,
        w,
    )
    y += 20
    for b in report["bonds"]:
        y = bond_panel(d, x0, y, w, report, b, years) + 20
    half = (w - 40) // 2
    for i in range(0, len(report["members"]), 2):
        row = report["members"][i : i + 2]
        bottoms = [member_panel(d, x0 + k * (half + 40), y, half, 360, m, years, report["parting"]) for k, m in enumerate(row)]
        y = max(bottoms) + 10
    d.text((x0, y), "Where they part:", font=FB, fill=RED if report["parting"] else INK)
    y += 34
    for p in report["parting"] or [{"words": "nowhere."}]:
        y = text_block(d, (x0 + 20, y), p["words"], FS, w - 20, fill=INK) + 4
    y += 20
    return img.crop((0, 0, W, y))


def beside(chart_img, stills, report, bond):
    """The stills of one bond stacked on the left, the chart on the right, and a line under them saying what each is."""
    pics = [Image.open(s["file"]).convert("RGB") for s in stills]
    H = chart_img.height
    col_w = 900
    scaled = []
    each_h = (H - 60 * len(pics)) // max(1, len(pics))
    for p in pics:
        r = min(col_w / p.width, each_h / p.height)
        scaled.append(p.resize((int(p.width * r), int(p.height * r))))
    out = Image.new("RGB", (col_w + 40 + chart_img.width, H), PAPER)
    d = ImageDraw.Draw(out)
    y = 20
    for s, p in zip(stills, scaled):
        out.paste(p, (20, y))
        shot = "the structure's own view" if s["shot"] == "view" else "close on the bond"
        cap = f"{bond['id']} as grown, year {s['year']} ({WORDS.get(s['step'], s['step'])} planned by then): {shot}; drawn by the plant viewer on {s['date']} of its calendar"
        text_block(d, (20, y + p.height + 6), cap, FS, col_w, fill=GREY)
        y += p.height + 60
    out.paste(chart_img, (col_w + 40, 0))
    return out


def main():
    src, out = sys.argv[1], sys.argv[2]
    report = json.load(open(src, encoding="utf8"))
    img = chart(report)
    path = os.path.join(out, "plan-and-prediction.png")
    img.save(path)
    print(path)
    for b in report["bonds"]:
        stills = [dict(s, file=os.path.join(out, s["file"])) for s in report.get("stills", []) if s["bond"] == b["id"]]
        stills = [s for s in stills if os.path.exists(s["file"])]
        if not stills:
            continue
        p = os.path.join(out, f"bonds-{b['id']}.png")
        beside(img, stills, report, b).save(p)
        print(p)


if __name__ == "__main__":
    main()
