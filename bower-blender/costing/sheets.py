"""The drawing set: A3 sheets in one PDF, drawn from a measured snapshot.

    general      cover, model views, plan, elevation and section
    part types   where each sits, then one sheet a type: the piece laid out in its own plane, seen
                 on its face and on its edge with its joints numbered, the piece in place with a short
                 length of every member that joins it, and its bending and twist plotted along its length
    schedules    the part types with what a bender prices from, and the joints

Every scaled view is true to its scale when the sheet is printed at A3. Dimensions are in
millimetres. Line drawings are the members' sections swept along their centre lines, with hidden
lines removed (hidden.py), from the snapshot's finished timbers where it has them: ends cut and joints milled.
"""
from __future__ import annotations

import textwrap
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection, PolyCollection
from PIL import Image

from . import hidden, milled
from .analysis import FAMILY_NAME, FAMILY_ROLE, GAUGE_M, PartType, Snapshot

plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "pdf.fonttype": 42, "axes.unicode_minus": False})

PAGE_W, PAGE_H, EDGE, STRIP = 420.0, 297.0, 8.0, 15.0
INK, SOFT, FAINT = "#191919", "#666666", "#c2c2c2"
SERIES = ("#257de0", "#f47230")  # depth direction, width direction (checked with the dataviz validator)
SCALES = (5, 10, 20, 25, 50, 75, 100, 150, 200)
STATUS = "CONCEPT GEOMETRY  ·  FOR BUDGET PRICING  ·  NOT FOR FABRICATION"


def mm(metres: float) -> str:
    """A length in millimetres, as it is written on a drawing."""
    if not np.isfinite(metres):
        return "straight"
    return f"{round(metres * 1000):,}".replace(",", " ")


class Sheet:
    """One A3 sheet: a page in millimetres from its lower left corner, with a title strip."""

    def __init__(self, book: "Book", title: str, scale: str = ""):
        self.book, self.title, self.scale = book, title, scale
        self.fig = plt.figure(figsize=(PAGE_W / 25.4, PAGE_H / 25.4))
        self.page = self.fig.add_axes([0, 0, 1, 1])
        self.page.set_xlim(0, PAGE_W)
        self.page.set_ylim(0, PAGE_H)
        self.page.axis("off")
        book.sheets.append(self)

    def frame(self, number: int, of: int) -> None:
        p, b = self.page, self.book
        p.plot([EDGE, PAGE_W - EDGE, PAGE_W - EDGE, EDGE, EDGE], [EDGE, EDGE, PAGE_H - EDGE, PAGE_H - EDGE, EDGE], color=INK, lw=0.7)
        top = EDGE + STRIP
        p.plot([EDGE, PAGE_W - EDGE], [top, top], color=INK, lw=0.7)
        cells = [
            (EDGE, 62, "PROJECT", b.project),
            (EDGE + 62, 128, "DRAWING", self.title),
            (EDGE + 190, 40, "SCALE AT A3", self.scale or "not to scale"),
            (EDGE + 230, 62, "MADE FROM", f"snapshot {b.snapshot.name}"),
            (EDGE + 292, 44, "DATE", b.date),
            (EDGE + 336, 30, "REVISION", b.revision),
            (EDGE + 366, PAGE_W - 2 * EDGE - 366, "SHEET", f"{b.prefix}-{number:02d}  ({number} of {of})"),
        ]
        for x, w, label, value in cells:
            if x > EDGE:
                p.plot([x, x], [EDGE, top], color=INK, lw=0.4)
            p.text(x + 2, top - 3.4, label, fontsize=5, color=SOFT, va="center")
            p.text(x + 2, EDGE + 4.6, value, fontsize=8.5 if len(value) < 34 else 7, color=INK, va="center", fontweight="bold")
        p.text(PAGE_W - EDGE - 2, PAGE_H - EDGE - 4, STATUS, fontsize=6, color=SOFT, ha="right", va="center")

    def text(self, x, y, s, size=8, **kw):
        kw.setdefault("color", INK)
        kw.setdefault("va", "top")
        return self.page.text(x, y, s, fontsize=size, **kw)

    def heading(self, x, y, s, size=10):
        self.text(x, y, s, size=size, fontweight="bold")

    def paragraph(self, x, y, s, width=62, size=7.5, leading=3.5, **kw) -> float:
        """Wrapped text; returns the y below it."""
        for block in s.split("\n"):
            for line in textwrap.wrap(block, width) or [""]:
                self.text(x, y, line, size=size, **kw)
                y -= leading
        return y

    def rows(self, x, y, pairs, split=40.0, size=7.5, leading=4.4, width=44) -> float:
        """A two-column list: label, value. Returns the y below it."""
        for label, value in pairs:
            self.text(x, y, label, size=size, color=SOFT)
            lines = textwrap.wrap(str(value), width) or [""]
            for line in lines:
                self.text(x + split, y, line, size=size)
                y -= leading * 0.86
            y -= leading * 0.14
        return y

    def viewport(self, x, y, w, h, scale, centre):
        """Axes over a rectangle of the page, in metres, true to `scale` (1:scale)."""
        ax = self.fig.add_axes([x / PAGE_W, y / PAGE_H, w / PAGE_W, h / PAGE_H])
        half_w, half_h = w * scale / 2000.0, h * scale / 2000.0
        ax.set_xlim(centre[0] - half_w, centre[0] + half_w)
        ax.set_ylim(centre[1] - half_h, centre[1] + half_h)
        ax.axis("off")
        ax.paper = scale / 1000.0  # metres in the view for a millimetre on the sheet
        return ax

    def scale_bar(self, x, y, scale, metres=2.0):
        length = metres * 1000.0 / scale
        self.page.plot([x, x + length], [y, y], color=INK, lw=0.6)
        step = 1.0 if metres >= 1.0 else metres
        for i in range(int(round(metres / step)) + 1):
            xi = x + i * step * 1000.0 / scale
            self.page.plot([xi, xi], [y, y + 1.4], color=INK, lw=0.6)
            self.text(xi, y - 1.0, f"{i * step:g}", size=5.5, ha="center", color=SOFT)
        self.text(x + length + 2, y + 1.2, f"m   1:{scale}", size=6, color=SOFT, va="center")


class Book:
    def __init__(self, snapshot: Snapshot, date: str, revision: str = "P1", prefix: str = "BWR-C", project: str = "BOWER  ·  six-bay room"):
        self.snapshot, self.date, self.revision, self.prefix, self.project = snapshot, date, revision, prefix, project
        self.sheets: list[Sheet] = []

    def save(self, path: Path, previews: Path | None = None) -> int:
        """Write the set. `previews` is a folder to write each sheet to as a picture as well, for checking."""
        with PdfPages(path) as pdf:
            for n, sheet in enumerate(self.sheets, 1):
                sheet.frame(n, len(self.sheets))
                pdf.savefig(sheet.fig)
                if previews:
                    sheet.fig.savefig(previews / f"sheet-{n:02d}.png", dpi=110)
                plt.close(sheet.fig)
            info = pdf.infodict()
            info["Title"] = f"Bower six-bay room: timber geometry for budget pricing ({self.snapshot.name})"
            info["Author"] = "Bower"
        return len(self.sheets)


def fit_scale(width_m: float, height_m: float, w_mm: float, h_mm: float) -> int:
    for s in SCALES:
        if width_m * 1000.0 / s <= w_mm and height_m * 1000.0 / s <= h_mm:
            return s
    return SCALES[-1]


def lines(ax, drawing: hidden.Drawing, heavy=0.7, fine=0.25, colour=None, **kw):
    segments, widths, colours = drawing.collect((heavy, fine), colour)
    ax.add_collection(LineCollection(segments, linewidths=widths, colors=colours, capstyle="round", joinstyle="round", **kw))


def dim(ax, a, b, offset_mm, label=None, size=6.5, side=1.0, at=0.5):
    """A dimension between two points of a view, set off to the left of a-to-b by `offset_mm` on the sheet."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    along = (b - a) / np.linalg.norm(b - a)
    across = np.array([-along[1], along[0]]) * side
    k = ax.paper
    a2, b2 = a + across * offset_mm * k, b + across * offset_mm * k
    for p, q in ((a, a2), (b, b2)):
        ax.plot(*zip(p + across * 1.2 * k, q + across * 1.5 * k), color=INK, lw=0.25)
    ax.plot(*zip(a2, b2), color=INK, lw=0.25)
    tick = (along + across) * 0.9 * k
    for q in (a2, b2):
        ax.plot(*zip(q - tick, q + tick), color=INK, lw=0.6)
    angle = np.degrees(np.arctan2(along[1], along[0]))
    if angle > 90.0 or angle <= -90.0:
        angle += 180.0
    up = np.array([-np.sin(np.radians(angle)), np.cos(np.radians(angle))])
    middle = a2 + (b2 - a2) * at + up * 1.6 * k
    ax.text(*middle, label or mm(np.linalg.norm(b - a)), fontsize=size, color=INK, ha="center", va="center", rotation=angle, rotation_mode="anchor")


def level(ax, x, z, label, reach_mm=9.0):
    k = ax.paper
    ax.plot([x, x + reach_mm * k], [z, z], color=INK, lw=0.25)
    ax.text(x + (reach_mm + 1.0) * k, z, label, fontsize=6.5, color=INK, va="center")


# ---------------------------------------------------------------------------------- general


def parts(snapshot: Snapshot, facet=hidden.MESH_SPACING_M) -> list:
    """Every member ready to draw: its finished timber where the snapshot has them, else its section swept square-ended."""
    if snapshot.milled:
        return [hidden.mesh_solid(i, *snapshot.milled[m.id], snapshot.edges[m.id]) for i, m in enumerate(snapshot.members)]
    return hidden.solids(snapshot.members, spacing=facet)


def whole(snapshot: Snapshot, view: hidden.View, pixels=3000, facet=hidden.MESH_SPACING_M, simplify=hidden.SIMPLIFY_M, shortest=0.0) -> hidden.Drawing:
    return hidden.draw(parts(snapshot, facet), view, pixels, simplify, shortest)


def place(sheet: Sheet, drawing: hidden.Drawing, x, y, w, h, scale=None, heavy=0.7, fine=0.25, colour=None):
    """Put a drawing in the middle of a rectangle of the sheet, at a scale or at the largest that fits."""
    x0, y0, x1, y1 = drawing.bounds
    if scale is None:
        scale = max((x1 - x0) * 1000.0 / w, (y1 - y0) * 1000.0 / h) * 1.02
    ax = sheet.viewport(x, y, w, h, scale, ((x0 + x1) / 2.0, (y0 + y1) / 2.0))
    lines(ax, drawing, heavy, fine, colour)
    return ax


def cover(book: Book, axon: hidden.Drawing, files: list[str], contents: list[str]) -> None:
    s, snap = Sheet(book, "Cover, notes and list of sheets"), book.snapshot
    place(s, axon, 14, 30, 250, 250)
    x = 274
    s.text(x, 280, "BOWER", size=22, fontweight="bold")
    s.text(x, 269, "Six-bay room", size=13)
    s.text(x, 262.5, "Timber geometry for budget pricing", size=10, color=SOFT)
    y = s.paragraph(
        x,
        252,
        "One free-standing garden room in curved glued laminated timber. Six pointed arches stand on a hexagon. "
        "They carry a flush lattice of spiralling ribs that rises to an open ring at the crown. It stands outdoors, "
        "uncovered, and is made to be grown over by climbing plants.\n \n"
        "We ask for a budget price for the timber as drawn: bending, gluing and machining of every member. We also ask "
        "how that price is made up, so that we can change the geometry to suit your process. The geometry is generated "
        "by our own software from a few parameters: radii, sections, the number of members and the joints can all change.",
        width=86,
    )
    model = snap.manifest["model"]
    solid = np.vstack([points for points, _ in snap.milled.values()] if snap.milled else [m.corners(0.2).reshape(-1, 3) for m in snap.members])
    low, high = solid.min(axis=0), solid.max(axis=0)
    cut = f"; {sum(milled.volume(*mesh) for mesh in snap.milled.values()):.2f} m³ once the joints are cut" if snap.milled else ""
    radius = snap.design["rooms"][0]["layout"]["outline"]["radius_m"]
    joints = model["joints"]
    pieces = sum(len(m.pieces()) for m in snap.members)
    y -= 2
    s.heading(x, y, "In figures", 8.5)
    y = s.rows(
        x,
        y - 5,
        [
            ("Piers", f"{len(snap.design['rooms'][0]['piers'])}, on a circle of radius {mm(radius)}"),
            ("Overall", f"{mm(high[0] - low[0])} × {mm(high[1] - low[1])} on plan, {mm(high[2])} high"),
            ("Members", f"{len(snap.members)}, in {len(snap.types)} part types; {pieces} pieces as modelled"),
            ("Length", f"{model['total_length_m']:.1f} m on centre lines"),
            ("Net volume", f"{model['total_volume_m3']:.2f} m³  (b × h × length, no allowance for waste){cut}"),
            ("Joints", f"{joints['joints']}, of which {joints['by_kind']['cross_lap']} half laps and {joints['by_kind']['housing']} housings"),
        ],
        split=22,
        width=62,
    )
    y -= 2
    s.heading(x, y, "Notes", 8.5)
    notes = [
        "Concept geometry, for budget pricing only. Not for fabrication.",
        "Sections, joint depths and clearances are provisional. No structural design has been done: no loads have been worked out, among them the weight of the plants and the wind on them in full leaf.",
        "Dimensions are in millimetres; levels are in millimetres above the floor.",
        "Section: h is the depth, square to the roof surface, and b the width, in the roof surface. Arch: h is in the plane of the arch. Crown ring: h is vertical.",
        "Lengths are on the centre line. Volumes are net.",
        ("The line drawings are made from the model's finished timbers: every end is cut and every joint is milled, as in the model views."
         if snap.milled else "The line drawings show each member as its section swept along its centre line. Joints are scheduled, and shown in the model views, not cut into the line drawings."),
        "Timber: glued laminated softwood. Species, strength class and surface quality to be agreed. It stands outdoors, uncovered (we take that as service class 3).",
        "Fixings, footings and any steel are not designed and are not part of this set.",
    ]
    y -= 5
    for n, note in enumerate(notes, 1):
        s.text(x, y, f"{n}", size=7, color=SOFT)
        y = s.paragraph(x + 5, y, note, width=84, size=7, leading=3.2) - 0.8
    y -= 1.5
    s.heading(x, y, "Sheets", 8.5)
    y -= 5
    half = (len(contents) + 1) // 2
    for i, line in enumerate(contents):
        s.text(x + (68 if i >= half else 0), y - 3.3 * (i % half), line, size=6.5)
    y -= 3.3 * half + 2
    s.heading(x, y, "Issued with this set", 8.5)
    s.paragraph(x, y - 5, "\n".join(files), width=92, size=6.5, leading=3.2)


def model_views(book: Book, pictures: list[tuple[Path, str]]) -> None:
    s = Sheet(book, "Views of the 3D model, with every joint cut")
    boxes = [(14, 157, 194, 121), (212, 157, 194, 121), (14, 30, 194, 121), (212, 30, 194, 121)]
    for (path, caption), (x, y, w, h) in zip(pictures, boxes):
        ax = s.fig.add_axes([x / PAGE_W, (y + 5) / PAGE_H, w / PAGE_W, (h - 5) / PAGE_H])
        picture = Image.open(path).convert("RGB")
        picture.thumbnail((1100, 1100), Image.LANCZOS)  # enough for the size it is printed at, and a third of the file
        ax.imshow(np.asarray(picture), interpolation="lanczos")
        ax.axis("off")
        s.text(x, y + 3.6, caption, size=7, color=SOFT)
    same = "The line drawings that follow are drawn from the same timbers." if book.snapshot.milled else "Unlike the line drawings, these show the joints as cut."
    s.text(14, 28.5, f"Rendered from the model the drawings are made from. {same} The grey block is a standing person, 1 750 high.", size=6.5, color=SOFT)


def plan_sheet(book: Book) -> None:
    snap, scale = book.snapshot, 50
    s = Sheet(book, "Plan", f"1:{scale}")
    drawing = whole(snap, hidden.plan(), 3400)
    ax = s.viewport(12, 26, 290, 262, scale, (0.0, 0.0))
    lines(ax, drawing)
    room = snap.design["rooms"][0]
    piers = {p["id"]: np.array(p["position_m"]) for p in room["piers"]}
    ids = list(piers)
    for pid, at in piers.items():
        out = at / np.linalg.norm(at)
        ax.text(*(at + out * 9.5 * ax.paper), pid.split(".")[-1], fontsize=8, fontweight="bold", ha="center", va="center", color=INK)
    for bay in room["bays"]:
        middle = (piers[bay["from"]] + piers[bay["to"]]) / 2.0
        out = middle / np.linalg.norm(middle)
        ax.text(*(middle - out * 30.0 * ax.paper), bay["id"].split(".")[-1], fontsize=8, fontweight="bold", ha="center", va="center", color=INK, bbox=dict(fc="white", ec=INK, lw=0.3, pad=1.2))
    low = min(ids, key=lambda i: (round(piers[i][1], 3), piers[i][0]))
    row = sorted((i for i in ids if abs(piers[i][1] - piers[low][1]) < 1e-6), key=lambda i: piers[i][0])
    dim(ax, piers[row[0]], piers[row[-1]], 13, side=-1.0, at=0.3)
    west, east = min(ids, key=lambda i: piers[i][0]), max(ids, key=lambda i: piers[i][0])
    top = max(p[1] for p in piers.values())
    dim(ax, (piers[west][0], top), (piers[east][0], top), 13, at=0.3)
    dim(ax, (piers[east][0], -top), (piers[east][0], top), 15, side=-1.0)
    radius = room["layout"]["outline"]["radius_m"]
    ax.plot([0, piers[east][0]], [0, piers[east][1]], color=INK, lw=0.25, dashes=(8, 3, 1.5, 3))
    ax.text(radius * 0.72, 3.0 * ax.paper, f"R {mm(radius)} to piers", fontsize=6.5, ha="center", va="bottom", bbox=dict(fc="white", ec="none", pad=0.5))
    crown = next(m for m in snap.members if m.family == "crown")
    r = float(np.linalg.norm(crown.P[0][:2]))
    ax.text(0, 0, f"crown ring\nØ {mm(2 * r)} on centre line", fontsize=6.5, ha="center", va="center", color=INK)
    for k in (-1, 1):  # the section line
        ax.plot([0, 0], [k * (top + 0.25), k * (top + 0.95)], color=INK, lw=0.9)
        ax.annotate("", xy=(-0.5, k * (top + 0.9)), xytext=(0, k * (top + 0.9)), arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.7))
        ax.text(0.22, k * (top + 0.9), "A", fontsize=9, fontweight="bold", va="center")
    ax.annotate("", xy=(-6.6, 6.35), xytext=(-6.6, 5.45), arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.8))
    ax.text(-6.6, 6.45, "N", fontsize=8, fontweight="bold", ha="center", va="bottom")
    x = 310
    s.heading(x, 280, "Plan, seen from above")
    y = s.paragraph(
        x,
        272,
        "The six bays are the same, and each is its own mirror image about the middle of the bay. The 111 members are therefore 13 shapes: see the part sheets.\n \n"
        "A pier is not one post. It is a bundle: the feet of the two arches that meet there, with the feet of the hoops and of the ribs that are gathered to it. Each stands on the floor on its own.\n \n"
        "The lattice lies flush: where two of its members cross, both are halved, so that their outer faces lie in one surface and their inner faces in another.\n \n"
        "P1 to P6 are the piers, B1 to B6 the bays. Section A-A is on the next sheet.",
        width=56,
    )
    s.scale_bar(x, 34, scale)


def elevation_sheet(book: Book) -> None:
    snap, scale = book.snapshot, 75
    s = Sheet(book, "South elevation and section A-A", f"1:{scale}")
    room = snap.design["rooms"][0]
    top = max(float(m.corners()[..., 2].max()) for m in snap.members)
    crown = next(m for m in snap.members if m.family == "crown")
    rings = sorted(float(m.P[:, 2].mean()) for m in snap.members if m.family == "ring")
    apex = max(float(m.P[:, 2].max()) for m in snap.members if m.family == "arch")
    marks = [(room["shape"]["pier_height_m"], f"top of piers  +{mm(room['shape']['pier_height_m'])}"), (apex, f"arch apex, centre line  +{mm(apex)}")]
    marks += [(z, f"roof ring, centre line  +{mm(z)}") for z in rings]
    marks += [(float(crown.P[:, 2].mean() + crown.depth / 2), f"top of crown ring  +{mm(top)}")]

    def nudge(marks):  # keep the level labels from sitting on each other
        out, last = [], -1.0
        for z, label in sorted(marks):
            shown = max(z, last + 0.3)
            out.append((z, shown, label))
            last = shown
        return out

    elevation = whole(snap, hidden.elevation(180.0), 3000)
    ax = s.viewport(12, 150, 250, 130, scale, (0.0, 3.4))
    lines(ax, elevation)
    ax.plot([-8.2, 8.2], [0, 0], color=INK, lw=0.9)
    x_right = elevation.bounds[2] + 0.35
    for z, shown, label in nudge(marks):
        ax.plot([x_right, x_right + 0.5], [z, shown], color=INK, lw=0.25)
        level(ax, x_right + 0.5, shown, label, reach_mm=3)
    dim(ax, (elevation.bounds[0], 0), (elevation.bounds[2], 0), 9, side=-1.0)
    s.heading(14, 284, "South elevation")

    point, normal = (0.0, 0.0, 0.0), (-1.0, 0.0, 0.0)
    view = hidden.View((1.0, 0.0, 0.0))
    if snap.milled:
        kept, faces = [], []
        for part in parts(snap):
            piece, cut = hidden.slice_solid(part, point, normal)
            if piece is not None:
                kept.append(piece)
                faces += cut
        section = hidden.draw(kept, view, 3000)
    else:
        section = hidden.draw(hidden.solids(snap.members, clip=(point, normal)), view, 3000)
        faces = hidden.cut_faces(snap.members, point, normal)
    ax = s.viewport(12, 30, 250, 118, scale, (0.0, 3.1))
    lines(ax, section)
    cuts = [view.xy(face) for face in faces]
    ax.add_collection(PolyCollection(cuts, facecolors=INK, edgecolors=INK, linewidths=0.3))
    ax.plot([-8.2, 8.2], [0, 0], color=INK, lw=0.9)
    dim(ax, (section.bounds[0], 0), (section.bounds[2], 0), 9, side=-1.0)
    dim(ax, (section.bounds[2] + 0.5, 0), (section.bounds[2] + 0.5, top), 8, side=-1.0)
    s.heading(14, 146, "Section A-A, through the apex of two bays, looking west")

    x = 290
    s.heading(x, 280, "Heights")
    y = s.rows(x, 273, [("Floor", "0")] + [(label.split("  +")[0].capitalize(), label.split("  ")[-1]) for _, label in sorted(marks)], split=58, width=30)
    y = s.paragraph(
        x,
        y - 4,
        "In the section, members cut by the plane are black. The plane passes through the apex of two bays, where the two halves of an arch meet in a mitre.\n \n"
        "Above the piers the roof is one smooth surface: a canopy that gathers down on to each pier, and at the middle a lantern that rises to the crown ring. Every lattice member lies in that surface, which is why most of them bend two ways and turn along their length.",
        width=66,
    )
    s.scale_bar(x, 34, scale)


def type_caption(t: PartType) -> str:
    hands = [n for h, n in sorted(t.hands.items()) if h]
    count = f"{t.quantity}" + (f"  ({hands[0]} + {hands[1]} mirrored)" if len(hands) == 2 else "")
    return f"{FAMILY_NAME[t.family]}   × {count}"


def highlight(snapshot: Snapshot, t: PartType, one: str | None = None):
    """Colours for a drawing of the whole room: one part type black, the rest faint, and `one` member of it in colour."""
    chosen = {i for i, m in enumerate(snapshot.members) if m.mark == t.mark}
    the_one = {i for i, m in enumerate(snapshot.members) if m.id == one}
    return lambda i: SERIES[1] if i in the_one else INK if i in chosen else FAINT


def emphasised(drawing: hidden.Drawing, snapshot: Snapshot, t: PartType, one: str | None = None) -> hidden.Drawing:
    """The same drawing with one part type's lines last, so that they lie on top of the others, and `one` member's last of all."""
    chosen = {i for i, m in enumerate(snapshot.members) if m.mark == t.mark}
    the_one = {i for i, m in enumerate(snapshot.members) if m.id == one}
    order = sorted(range(len(drawing.lines)), key=lambda k: (drawing.member[k] in chosen) + (drawing.member[k] in the_one))
    return hidden.Drawing([drawing.lines[k] for k in order], [drawing.member[k] for k in order], [drawing.profile[k] or drawing.member[k] in chosen for k in order], drawing.bounds)


def key_sheet(book: Book, top_view: hidden.Drawing) -> None:
    snap = book.snapshot
    s = Sheet(book, "Part types: where each one is")
    s.text(14, 284, "Each of the 13 part types, drawn black in the whole room seen from above. The other members are grey.", size=8)
    cols, w, h = 5, 78.0, 80.0
    for n, t in enumerate(snap.types):
        x, y = 14 + (n % cols) * (w + 1.5), 196 - (n // cols) * (h + 4.5)
        place(s, emphasised(top_view, snap, t), x, y + 9, w, h - 9, heavy=0.55, fine=0.18, colour=highlight(snap, t))
        s.text(x, y + 8, t.mark, size=10, fontweight="bold")
        s.text(x + 13, y + 7.6, type_caption(t), size=7)
        m = t.rep
        s.text(x + 13, y + 4.0, f"{mm(m.width)} × {mm(m.depth)},  {mm(m.length)} long,  bent {t.bending}", size=6, color=SOFT)


# ------------------------------------------------------------------------------- part sheets


def radius_ticks(limit: float):
    """Curvature ticks at round radii, both ways from straight."""
    radii = [r for r in (20.0, 10.0, 5.0, 3.0, 2.0, 1.5, 1.0, 0.75, 0.5, 0.3, 0.2) if limit * 0.22 <= 1.0 / r <= limit * 1.05]
    radii = radii[-5:] if len(radii) > 5 else radii
    ticks = [0.0] + [1.0 / r for r in radii] + [-1.0 / r for r in radii]
    labels = ["straight"] + [mm(r) for r in radii] * 2
    return ticks, labels


STUB_M = 0.25  # in-place views: how far a joining member is drawn either side of the joint
MOST_NUMBERED = 16  # a piece with more joints than this has them counted, not numbered
IN_PLACE_SCALES = (2, 5, 10, 20, 25, 50, 75, 100, 150, 200)
NEIGHBOUR = "#8f8f8f"


def joins(snap: Snapshot, m) -> list[dict]:
    """Every joint a member has with another member, in order along it: where, with which, and what it is in words."""
    out = []
    for j in snap.joints:
        for side, far in (("a", "b"), ("b", "a")):
            other = snap.by_id.get(j[f"member_{far}"])
            if j[f"member_{side}"] != m.id or other is None or other.id == m.id:
                continue
            where = np.array([float(j["x_m"]), float(j["y_m"]), float(j["z_m"])])
            i, k = int(np.linalg.norm(m.P - where, axis=1).argmin()), int(np.linalg.norm(other.P - where, axis=1).argmin())
            share = ""
            operation, depth, skew = j[f"{side}_operation"], float(j[f"{side}_depth_m"] or 0.0), abs(float(j[f"{side}_skew_deg"] or 0.0))
            if j["kind"] == "cross_lap":
                share = "half" if not depth or abs(depth / m.depth - 0.5) <= 0.08 else "two thirds" if depth > m.depth / 2.0 else "a third"
                words = "half lap" if share == "half" else f"lap {mm(depth)} deep"
                if "splayed" in (j.get("review") or ""):
                    words = "splayed " + words
                if skew > 0.5:
                    words += f", {skew:.0f}° off square"
            elif j["kind"] == "housing":
                words = "this piece's end is let into it" if operation == "shoulder" else "its end is let into this piece"
            elif j["kind"] == "crown_seat":
                words = "its head is seated under this piece" if operation == "housing" else "this piece's head is seated under it"
            elif j["kind"] == "paired_heads":
                words = "its head lies beside this one's"
            else:
                words = JOINT_WORDS.get(j["kind"], (j["kind"],))[0].lower()
            out.append({"at": float(m.s[i]), "i": i, "other": other, "k": k, "where": where, "words": words, "share": share})
    out.sort(key=lambda r: r["at"])
    return out


def stub(snap: Snapshot, index: int, other, k: int, half: float = STUB_M):
    """A short length of a member either side of one of its stations, ready to draw: its finished timber where the snapshot has it."""
    p, t = other.P[k], other.T[k] / np.linalg.norm(other.T[k])
    if not snap.milled:
        keep = np.flatnonzero(np.abs(other.s - other.s[k]) <= half)
        return hidden.solid(index, other.corners()[:, keep], False) if len(keep) > 1 else None
    part = hidden.mesh_solid(index, *snap.milled[other.id], snap.edges[other.id])
    for point, normal in ((p - half * t, t), (p + half * t, -t)):
        part, _ = hidden.slice_solid(part, point, normal)
        if part is None:
            return None
    reach = 2.0 * half + max(other.width, other.depth)  # a member that bends round comes back between the two planes: keep what is near
    near = [n for n, e in enumerate(part.edges) if np.linalg.norm(e.mean(axis=0) - p) <= reach]
    part.edges, part.sides = [part.edges[n] for n in near], [part.sides[n] for n in near]
    part.tris = part.tris[np.linalg.norm(part.tris.mean(axis=1) - p, axis=1) <= reach]
    return part if len(part.tris) else None


def tag(ax, at, n) -> None:
    ax.text(at[0], at[1], str(n), fontsize=5.2, ha="center", va="center", color=INK, zorder=6, bbox=dict(boxstyle="circle,pad=0.22", fc="white", ec=INK, lw=0.35))


def part_sheet(book: Book, t: PartType, top_view: hidden.Drawing) -> None:
    snap, m = book.snapshot, t.rep
    u, v, w = m.frame()
    lay = m.layout()
    box = lay["box"]
    found = joins(snap, m)
    numbered = 0 < len(found) <= MOST_NUMBERED
    # The piece on its face and on its edge, and the piece in place with what joins it: under the face view where the
    # piece is long and low, and at the right of it where it is tall.
    beside = fit_scale(box[0] * 1.12 + 0.2, max(box[1] * 1.18 + 0.15, box[2] * 2.2), 146.0, 118.0)
    below = next((n for n in SCALES if box[0] * 1.12 + 0.2 <= 0.262 * n and box[2] * 2.2 <= 0.118 * n and box[1] * 1000.0 / n + 36.0 <= 68.0), None)
    under = below is not None and below <= beside
    scale = below if under else beside
    if under:
        tall = box[1] * 1000.0 / scale + 36.0  # the face view's height on the sheet
        fx, fy, fw, fh = 14.0, 278.0 - tall, 266.0, tall
        px, py, pw, ph = 14.0, 154.0, 186.0, 115.0 - tall
        hx, hy, lx, ly = 14.0, 273.0 - tall, 206.0, 266.0 - tall
    else:
        fx, fy, fw, fh = 14.0, 152.0, 150.0, 126.0
        px, py, pw, ph = 170.0, 150.0, 110.0, 126.0
        hx, hy, lx, ly = 170.0, 284.0, 170.0, 144.0
    s = Sheet(book, f"{t.mark}  {FAMILY_NAME[t.family]}", f"1:{scale}")
    part = [hidden.mesh_solid(0, *snap.milled[m.id], snap.edges[m.id]) if snap.milled else hidden.solid(0, m.corners(0.04), m.closed)]
    origin = m.P[0]

    def local(points):
        return np.asarray(points) - origin

    part[0].edges = [local(e) for e in part[0].edges]
    part[0].tris = local(part[0].tris)
    centre = local(m.P)

    def inked(drawing: hidden.Drawing) -> float:
        return sum(float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum()) for line in drawing.lines)

    side = 1.0
    face_view = hidden.View(w, up=v)
    face = hidden.draw(part, face_view, 2600)
    if snap.milled:  # seen from the side that shows more of what is cut into it: an arch's housings are all in one face
        other_view = hidden.View(-w, up=v)
        other = hidden.draw(part, other_view, 2600)
        if inked(other) > 1.05 * inked(face):
            side, face_view, face = -1.0, other_view, other
    edge_view = hidden.View(-v, up=side * w)
    cx, cy = (face.bounds[0] + face.bounds[2]) / 2.0, (face.bounds[1] + face.bounds[3]) / 2.0
    ax = s.viewport(fx, fy, fw, fh, scale, (cx, cy + 4.0 * scale / 1000.0))
    lines(ax, face)
    line = face_view.xy(centre)
    ax.plot(line[:, 0], line[:, 1], color=SOFT, lw=0.3, dashes=(10, 3, 2, 3))
    start, end = line[0], line[-1]
    if not m.closed:
        dim(ax, *((start, end) if start[0] <= end[0] else (end, start)), 10 + (box[1] - lay["rise"]) * 500.0 / scale, side=-1.0)
        high = line[np.abs(line[:, 1] - start[1]).argmax()]
        foot = start + (end - start) * ((high - start) @ (end - start)) / ((end - start) @ (end - start))
        if lay["rise"] * 1000.0 / scale > 6.0:
            dim(ax, foot, high, 0.0, label=f"rise {mm(lay['rise'])}")
        first, last = ("left", "right") if start[0] <= end[0] else ("right", "left")
        for at, word, text, align in ((start, "START", m.ends[0], first), (end, "END", m.ends[1], last)):
            ax.text(at[0], face.bounds[3] + 9.0 * ax.paper, f"{word}: {text}", fontsize=6.5, ha=align, va="bottom", color=SOFT)
    else:
        dim(ax, (face.bounds[0], face.bounds[1]), (face.bounds[2], face.bounds[1]), 7, side=-1.0)
        dim(ax, (face.bounds[2], face.bounds[1]), (face.bounds[2], face.bounds[3]), 7, side=-1.0)
    for at, _ in m.scarfs:
        p = line[np.abs(m.s - at).argmin()]
        ax.plot(*p, marker="x", ms=5, mew=0.8, color=INK)
        ax.text(p[0], p[1] + 3.0 * ax.paper, "splice", fontsize=6, ha="center", va="bottom", color=SOFT)
    tight = [(np.nanargmax(np.abs(m.kd_gauge)), m.r_depth, "o", SERIES[0], "h"), (np.nanargmax(np.abs(m.kw_gauge)), m.r_width, "s", SERIES[1], "b")]
    for i, r, marker, colour, axis in tight:
        if np.isfinite(r):
            ax.plot(*line[i], marker=marker, ms=4.5, mfc=colour, mec="white", mew=0.6)
    if numbered:  # each joint's number, on the piece's outer side, clear of what is cut into it
        for n, r in enumerate(found, 1):
            i = r["i"]
            along = line[min(i + 2, len(line) - 1)] - line[max(i - 2, 0)]
            across = np.array([-along[1], along[0]]) / max(float(np.linalg.norm(along)), 1e-9)
            outward = float(across @ face_view.xy(-m.D[i]))
            if outward < -0.35 or (abs(outward) <= 0.35 and across[1] < 0):  # the outer side where the view shows it, else above
                across = -across
            half = abs(float(across @ face_view.xy(m.D[i]))) * m.depth / 2.0 + abs(float(across @ face_view.xy(m.W[i]))) * m.width / 2.0
            tag(ax, line[i] + across * (half + 4.5 * ax.paper), n)
    s.heading(14, 284, "On its face: seen square to the plane the piece lies nearest to")
    for mx, my, marker, colour, words in ((158.0, 282.4, "o", SERIES[0], "tightest bend in the depth direction (h)"), (211.0, 282.4, "s", SERIES[1], "tightest bend in the width direction (b)")) if under else (
        (15.5, 277.2, "o", SERIES[0], "tightest bend in the depth direction (h)"),
        (72.0, 277.2, "s", SERIES[1], "tightest bend in the width direction (b)"),
    ):
        s.page.plot([mx], [my], marker=marker, ms=4.5, mfc=colour, mec="white", mew=0.6)
        s.text(mx + 2.5, my + 1.2, words, size=6.5, color=SOFT)

    edge = hidden.draw(part, edge_view, 2600)
    ey = (edge.bounds[1] + edge.bounds[3]) / 2.0
    ax = s.viewport(fx, 96, fw, 50, scale, (cx, ey))
    lines(ax, edge)
    line = edge_view.xy(centre)
    ax.plot(line[:, 0], line[:, 1], color=SOFT, lw=0.3, dashes=(10, 3, 2, 3))
    s.heading(14, 150, "On its edge: the same piece seen from below the first view")
    metres = next(m for m in (2.0, 1.0, 0.5, 0.2, 0.1) if m * 1000.0 / scale <= 55.0 or m == 0.1)  # a bar that stays in the drawing's panel
    s.scale_bar(fx + fw - (48 if metres * 1000.0 / scale <= 42.0 else 66), 99, scale, metres=metres)

    # in place: the piece with a short length of every member that joins it, seen from the side most of its joints are cut in
    outer, inner = int(m.row["laps_cut_on_outer_face"]), int(m.row["laps_cut_on_inner_face"])
    run = side * u  # the same way round as the face view
    if outer + inner:
        out = -m.D.mean(axis=0) / np.linalg.norm(m.D.mean(axis=0))
        eye, seen = (out, "from outside") if outer >= inner else (-out, "from inside the room")
    else:
        eye, seen = side * w, "from the side its joints are cut in"
    aside = np.cross(eye, run)
    toward = eye + 0.5 * aside / max(float(np.linalg.norm(aside)), 1e-9) + 0.15 * run
    view = hidden.View(toward, up=np.cross(toward, run))
    here = list(part)
    for n, r in enumerate(found, 1):
        piece = stub(snap, n, r["other"], r["k"])
        if piece is not None:
            piece.edges, piece.tris = [local(e) for e in piece.edges], local(piece.tris)
            here.append(piece)
    placed = hidden.draw(here, view, 2400)
    order = sorted(range(len(placed.lines)), key=lambda k: placed.member[k] == 0)  # the piece's own lines last, on top
    placed = hidden.Drawing([placed.lines[k] for k in order], [placed.member[k] for k in order], [placed.profile[k] for k in order], placed.bounds)
    x0, y0, x1, y1 = placed.bounds
    if numbered:
        rows = [(str(n), r["other"].mark, r["words"]) for n, r in enumerate(found, 1)]
    else:  # counted: a lap that is not a half lap is a third or two thirds deep, give or take what the curve does to it

        def broadly(r):
            words = r["words"].split(",")[0]
            if " deep" in words:
                words = words.split("lap")[0] + "lap, " + ("two thirds" if "two" in r["share"] else "a third") + " deep"
            return words

        counts = Counter((r["other"].mark, broadly(r)) for r in found)
        rows = [(f"{c} ×", mark, words) for (mark, words), c in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    rows = rows[:MOST_NUMBERED]
    splay = any("splayed" in r["words"] for r in found)
    if not under:  # beside the face view: the view at the top of its panel, as large as leaves room for the list under it
        top, floor = 272.0, 98.0
        ph = top - floor - (len(rows) * 3.1 + (9.0 if splay else 0.0) + 5.0)
    scale_p = next((n for n in IN_PLACE_SCALES if (x1 - x0) * 1000.0 / n <= pw - 14.0 and (y1 - y0) * 1000.0 / n <= ph - 14.0), IN_PLACE_SCALES[-1])
    if not under:
        ph = min(ph, (y1 - y0) * 1000.0 / scale_p + 16.0)
        py, ly = top - ph, top - ph - 4.0
    ax = s.viewport(px, py, pw, ph, scale_p, ((x0 + x1) / 2.0, (y0 + y1) / 2.0))
    lines(ax, placed, heavy=0.65, fine=0.22, colour=lambda k: INK if k == 0 else NEIGHBOUR)
    if numbered:  # each number beyond the end of the member that joins there
        for n, r in enumerate(found, 1):
            way = view.xy(r["other"].T[r["k"]] / np.linalg.norm(r["other"].T[r["k"]]))
            reach = float(np.linalg.norm(way))
            if reach < 0.2:  # seen end on: set the number off across the piece
                along = view.xy(m.T[r["i"]])
                way, reach = np.array([-along[1], along[0]]) / max(float(np.linalg.norm(along)), 1e-9), 0.4
            way = way / np.linalg.norm(way) * (1.0 if way[1] >= 0 else -1.0)
            tag(ax, view.xy(local(r["where"])) + way * (STUB_M * reach + (4.0 + 3.4 * (n % 2)) * ax.paper), n)  # every other one further out, so that neighbours do not sit on each other
    s.heading(hx, hy, "In place, with what joins it cut short", 8.5 if under else 10)
    if under:
        s.text(hx, hy - 3.6, f"Seen {seen}. This piece black, a short length of each member that joins it grey.  1:{scale_p}", size=6.5, color=SOFT)
    else:
        s.text(hx, hy - 5.6, f"Seen {seen}.  1:{scale_p}", size=6.5, color=SOFT)
        s.text(hx, hy - 8.6, "This piece black, a short length of each member that joins it grey.", size=6.5, color=SOFT)
    for a_, b_, c_ in rows:
        s.text(lx, ly, a_, size=6, fontweight="bold")
        s.text(lx + 7, ly, b_, size=6)
        s.text(lx + 16, ly, c_, size=6, color=SOFT)
        ly -= 3.1
    if splay:
        s.paragraph(lx, ly - 0.8, "Splayed: opened by 40 at each mouth, so that a plant's stem is not held in a slot. See the last sheet.", width=56, size=5.8, leading=2.7, color=SOFT)

    # how it bends, and how its section turns, along its length
    limit = max(float(np.nanmax(np.abs(m.kd_gauge))), float(np.nanmax(np.abs(m.kw_gauge))), 0.12)
    ax = s.fig.add_axes([30 / PAGE_W, 34 / PAGE_H, 118 / PAGE_W, 48 / PAGE_H])
    ax.axhline(0.0, color=FAINT, lw=0.6)
    ax.plot(m.s, m.kd_gauge, color=SERIES[0], lw=1.4, label="in the depth direction (h)")
    ax.plot(m.s, m.kw_gauge, color=SERIES[1], lw=1.4, dashes=(4, 1.5), label="in the width direction (b)")
    ticks, labels = radius_ticks(limit)
    ax.set_yticks(ticks, labels)
    ax.set_ylim(-limit * 1.15, limit * 1.15)
    ax.set_xlim(0, m.length)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=6.5, frameon=False, handlelength=3, borderaxespad=0.2)
    ax.set_ylabel("bending radius, mm\n(tighter away from the middle)", fontsize=6.5, color=SOFT)
    twist = m.twist_deg
    bx = s.fig.add_axes([172 / PAGE_W, 34 / PAGE_H, 106 / PAGE_W, 48 / PAGE_H])
    bx.axhline(0.0, color=FAINT, lw=0.6)
    bx.plot(m.s, twist, color=INK, lw=1.4)
    span = max(5.0, float(np.abs(twist).max()) * 1.15)
    bx.set_ylim(-span, span)
    bx.set_xlim(0, m.length)
    bx.set_ylabel("turn of the section, degrees", fontsize=6.5, color=SOFT)
    for a in (ax, bx):
        a.set_xlabel("distance along the centre line from START, m", fontsize=6.5, color=SOFT)
        a.tick_params(labelsize=6.5, colors=SOFT, length=2, width=0.4)
        a.grid(True, color="#e7e7e7", lw=0.4)
        a.set_axisbelow(True)
        for side in a.spines.values():
            side.set_color(FAINT)
            side.set_linewidth(0.5)
    s.heading(14, 92, "How it bends along its length", 8.5)
    s.heading(160, 92, "How its section turns along its length (twist)", 8.5)

    # what it is, at the right
    x = 288
    s.page.plot([x - 4, x - 4], [EDGE + STRIP, PAGE_H - EDGE], color=INK, lw=0.4)
    s.text(x, 281, t.mark, size=26, fontweight="bold")
    s.text(x + 34, 279.5, FAMILY_NAME[t.family], size=12)
    y = s.paragraph(x, 266, FAMILY_ROLE[t.family], width=68, size=7, leading=3.3, color=SOFT)
    hands = [n for h, n in sorted(t.hands.items()) if h]
    pieces = m.pieces()
    cuts = t.cuts()
    volume = m.width * m.depth * m.length
    twisting = float(np.abs(twist).max())
    facts = [
        ("Quantity", f"{t.quantity}" + (f": {hands[0]} as drawn and {hands[1]} mirrored" if len(hands) == 2 else ", all alike")),
        ("Finished section", f"{mm(m.width)} × {mm(m.depth)}  (b × h), the same all along"),
        ("Length, centre line", mm(m.length)),
        ("Made in", "one piece" if len(pieces) == 1 else f"{len(pieces)} pieces as modelled: " + " + ".join(mm(p) for p in pieces) + f", each with a {mm(m.scarfs[0][1])} scarf lap; where to splice is open"),
        ("Bent", t.bending),
        (f"Tightest radius,", f"{mm(m.r_depth)} in the depth direction (h)"),
        (f"read over {mm(GAUGE_M)}", f"{mm(m.r_width)} in the width direction (b)"),
        ("Tightest at a point", f"{mm(m.r_point)}" + ("" if snap.fair else " as modelled: see the schedule's note")),
        ("Twist", "none" if twisting < 1.0 else f"{twisting:.0f}° at most from START, up to {m.twist_rate_deg:.0f}° in any {mm(GAUGE_M)}"),
    ]
    if m.closed:
        facts += [("Size as laid flat", f"{mm(box[0])} × {mm(box[1])} × {mm(box[2])}")]
    else:
        facts += [("Chord and rise", f"{mm(lay['chord'])} and {mm(lay['rise'])}"), ("Out of its plane", f"{mm(lay['out_of_plane'])} on the centre line"), ("Box that holds it", f"{mm(box[0])} × {mm(box[1])} × {mm(box[2])}")]
    facts += [
        ("Net volume", f"{volume:.3f} m³ each, {volume * t.quantity:.2f} m³ in all"),
        ("Cuts in each", f"{cuts['laps'][0]} half laps, {cuts['housings'][0]} housings, {cuts['other'][0]} end cuts and others"),
    ]
    if cuts["laps"][0]:  # the two hands cross the same members, but one lies outside them where the other lies inside
        by_hand = {}
        for one in t.members:
            by_hand.setdefault(one.hand, Counter())[(int(one.row["laps_cut_on_outer_face"]), int(one.row["laps_cut_on_inner_face"]))] += 1
        own = by_hand[m.hand].most_common(1)[0][0]
        others = [c.most_common(1)[0][0] for hand, c in by_hand.items() if hand != m.hand]
        facts += [("Laps by face", f"{own[0]} in the outer face, {own[1]} in the room-side face" + (f"; the mirrored hand {others[0][0]} and {others[0][1]}" if others and others[0] != own else ""))]
    y = s.rows(x, y - 3, facts, split=31, size=7, leading=4.2, width=50)

    # its section, to scale
    section_scale = 5 if max(m.width, m.depth) <= 0.26 else 10
    sw, sh = m.width * 1000.0 / section_scale, m.depth * 1000.0 / section_scale
    sx, sy = x + 14, y - 12 - sh
    s.page.add_patch(plt.Rectangle((sx, sy), sw, sh, fc="#efefef", ec=INK, lw=0.7))
    s.text(sx + sw / 2, sy - 1.5, f"b {mm(m.width)}", size=6.5, ha="center")
    s.text(sx - 1.5, sy + sh / 2, f"h {mm(m.depth)}", size=6.5, ha="right", va="center")
    s.text(x, y - 3, f"Finished section, 1:{section_scale}", size=7, color=SOFT)

    place(s, emphasised(top_view, snap, t, m.id), x + 50, EDGE + STRIP + 3, 68, 62, heavy=0.5, fine=0.15, colour=highlight(snap, t, m.id))
    s.text(x + 50, EDGE + STRIP + 70.5, "Where it is, seen from above", size=7, fontweight="bold")
    s.text(x + 50, EDGE + STRIP + 67.2, "The one drawn here orange, the others of its type black.", size=6, color=SOFT)


# --------------------------------------------------------------------------------- schedules


def table(sheet: Sheet, x, y, widths, header, body, size=6.5, row_h=5.6, bold_last=False, align=None) -> float:
    """A ruled table at the top left corner (x, y). Returns the y below it."""
    p, total = sheet.page, sum(widths)
    align = align or ["left"] * len(widths)
    head_h = row_h * (1 + max(h.count("\n") for h in header)) * 0.8 + 1.5
    p.add_patch(plt.Rectangle((x, y - head_h), total, head_h, fc="#efefef", ec="none"))
    cx = x
    for wd, h, a in zip(widths, header, align):
        sheet.text(cx + (wd - 1.2 if a == "right" else 1.2), y - head_h / 2, h, size=size - 0.5, color=SOFT, va="center", ha=a, linespacing=1.1)
        cx += wd
    p.plot([x, x + total], [y, y], color=INK, lw=0.6)
    p.plot([x, x + total], [y - head_h, y - head_h], color=INK, lw=0.6)
    y -= head_h
    for n, row in enumerate(body):
        last = bold_last and n == len(body) - 1
        cx = x
        for wd, cell, a in zip(widths, row, align):
            sheet.text(cx + (wd - 1.2 if a == "right" else 1.2), y - row_h / 2, str(cell), size=size, va="center", ha=a, fontweight="bold" if last or cx == x else "normal")
            cx += wd
        y -= row_h
        p.plot([x, x + total], [y, y], color=INK if last or n == len(body) - 1 else FAINT, lw=0.6 if n == len(body) - 1 else 0.3)
    return y


def schedule_sheet(book: Book) -> None:
    snap = book.snapshot
    s = Sheet(book, "Schedule of part types")
    header = ["Mark", "Part", "Qty", "as drawn\n+ mirrored", "b", "h", "Length", "Pieces\neach", "Chord", "Rise", "Out of\nplane", "Tightest R,\ndepth dir. (h)", "Tightest R,\nwidth dir. (b)", "Tightest R\nat a point", "Twist,\ndeg", "Bent", "Net vol.\neach, m³", "Net vol.\nall, m³", "Half laps\neach", "Housings\neach", "Other\ncuts each"]
    widths = [13, 29, 9, 18, 11, 11, 16, 12, 15, 13, 13, 21, 21, 18, 12, 40, 17, 17, 15, 15, 15]
    align = ["left", "left"] + ["right"] * 13 + ["left"] + ["right"] * 5
    body, volume, count, pieces, length = [], 0.0, 0, 0, 0.0
    for t in snap.types:
        m, lay, cuts = t.rep, t.rep.layout(), t.cuts()
        hands = [n for h, n in sorted(t.hands.items()) if h]
        each = m.width * m.depth * m.length
        twist = float(np.abs(m.twist_deg).max())
        body.append([
            t.mark, FAMILY_NAME[t.family], t.quantity, f"{hands[0]} + {hands[1]}" if len(hands) == 2 else "–", mm(m.width), mm(m.depth), mm(m.length), len(m.pieces()),
            "ring" if m.closed else mm(lay["chord"]), mm(lay["rise"]), mm(lay["out_of_plane"]), mm(m.r_depth), mm(m.r_width), mm(m.r_point), "–" if twist < 1 else f"{twist:.0f}",
            t.bending, f"{each:.3f}", f"{each * t.quantity:.2f}", cuts["laps"][0], cuts["housings"][0], cuts["other"][0],
        ])
        volume += sum(x.width * x.depth * x.length for x in t.members)
        length += sum(x.length for x in t.members)
        count += t.quantity
        pieces += sum(len(x.pieces()) for x in t.members)
    body.append(["Total", "", count, "", "", "", f"{length:.1f} m", pieces, "", "", "", "", "", "", "", "", "", f"{volume:.2f}", "", "", ""])
    y = table(s, 14, 280, widths, header, body, bold_last=True, align=align)
    notes = [
        "Dimensions in millimetres. Length is on the centre line. Rise is measured in the plane the piece lies nearest to, from its chord; out of plane is how far its centre line leaves that plane, in all. For a ring, rise is its size across.",
        f"Tightest R, depth direction: the smallest radius at which the centre line bends toward the section's depth, h, read over any {mm(GAUGE_M)} of the piece as a template would read it. Width direction: the same toward its width, b. A piece with both is bent two ways. Twist is the most its section turns about its centre line, from its start.",
        (f"Tightest R at a point: the tightest radius anywhere along the centre line, both directions together. Along every piece the bend changes gradually and the section turns gradually: nowhere does one radius give way to another at once. The radius read over {mm(GAUGE_M)} is close to it, and is the one a template would show."
         if snap.fair else
         f"Tightest R at a point: the model's curves are chains of short segments and the bend steps where two meet, so at single points the radius is tighter than the piece is as a whole. This is that figure, both directions together. We would fair these steps out before fabrication; the radius read over {mm(GAUGE_M)} is the one to price from."),
        "Mirrored: the two hands are mirror images of each other and want a mirrored form. AR1: the twelve arch halves are one flat shape; six are machined as the mirror of the other six.",
        "Pieces: members over 12 m, and closed rings, are spliced with scarf joints in the model. Where the splices are is open, and yours to advise. RG2 and CR1 are flat rings with the section set at a constant angle; RG1 is a flat ring whose section turns as it goes round.",
        "Volumes are net (b × h × length). Cuts are counted from the model's joint schedule: see the next sheet.",
    ]
    arch = next((t for t in snap.types if t.family == "arch"), None)
    if arch and (arch.rep.width, arch.rep.depth) == (0.26, 0.4):
        slim = 0.18 * 0.30 * sum(x.length for x in arch.members)
        full = sum(x.width * x.depth * x.length for x in arch.members)
        notes.append(f"Alternative we are considering: AR1 at 180 × 300 in place of 260 × 400, with nothing else changed. Net volume of the arches {slim:.2f} m³ in place of {full:.2f}, and of the whole {volume - full + slim:.2f} m³ in place of {volume:.2f}. A price for both would help us. Neither size has been checked by an engineer, and the smaller is much the weaker.")
    y -= 6
    for n, note in enumerate(notes, 1):
        s.text(14, y, f"{n}", size=7, color=SOFT)
        y = s.paragraph(19, y, note, width=235, size=7, leading=3.5) - 1.2


JOINT_WORDS = {
    "cross_lap": ("Half lap", "Two flush lattice members cross and each is notched where the other passes, so that both faces stay flush."),
    "housing": ("Housing", "The squared end of a rib is let into the room-side face of an arch, or into the side of a roof ring."),
    "crown_seat": ("Crown seat", "The head of a rib, cut level, is let into the underside of the crown ring."),
    "paired_heads": ("Paired heads", "Two ribs arrive side by side at one point of the crown ring. No cut of its own."),
    "mitre": ("Apex mitre", "The two halves of an arch meet at the apex of the bay."),
    "pier_mitre": ("Pier mitre", "The two arch legs at a pier are mitred to each other over the height of the pier."),
    "scarf": ("Scarf", "A splice in a closed ring, or in a member longer than 12 m."),
    "base": ("Base", "A foot cut square to stand on its footing. The footing is not part of this set."),
    "alongside": ("Alongside", "Two members run beside each other. No joint is set out yet."),
}


LEAN_M = 0.020  # the most a lap's wall is taken to lean over its depth, where the joints sheet counts the pieces a lattice would come in


def joint_sheet(book: Book) -> None:
    snap = book.snapshot
    s = Sheet(book, "Joints and machining")
    kinds = Counter(j["kind"] for j in snap.joints)
    body = []
    for kind, (name, words) in JOINT_WORDS.items():
        if not kinds[kind]:
            continue
        found = [j for j in snap.joints if j["kind"] == kind]
        depths = sorted({round(float(j[f"{side}_depth_m"]) * 1000) for j in found for side in "ab" if j.get(f"{side}_depth_m") and j[f"{side}_operation"] in ("lap", "housing", "scarf", "mitre") and float(j[f"{side}_depth_m"]) > 0})
        spans = [float(j[f"{side}_length_m"]) * 1000 for j in found for side in "ab" if j.get(f"{side}_length_m") and float(j[f"{side}_length_m"]) > 0]
        spans = [x for x in spans if x <= 10 * float(np.median(spans))]  # a lap on a closed ring is now and then scheduled as long as the ring
        skews = [abs(float(j["a_skew_deg"])) for j in found if j.get("a_skew_deg")]
        size = []
        if depths:
            size.append("deep " + (" / ".join(str(d) for d in depths) if len(depths) <= 4 else f"{depths[0]} to {depths[-1]}"))
        if spans:
            size.append(f"long {min(spans):.0f}" + (f" to {max(spans):.0f}" if max(spans) - min(spans) > 1 else ""))
        if skews and max(skews) > 0.5 and kind in ("cross_lap", "housing"):
            size.append(f"up to {max(skews):.0f}° off square")
        body.append([name, kinds[kind], "; ".join(size) or "–", words])
    body.append(["Total", sum(kinds.values()), "", ""])
    y = table(s, 14, 280, [28, 14, 62, 150], ["Joint", "Number", "Cut in each member, mm", "What it is"], body, bold_last=True, row_h=6.2, align=["left", "right", "left", "left"])
    joints = snap.manifest["model"]["joints"]
    detail = snap.design["timber"]["joints"].get("plant_detail", {})
    splayed = (
        f"{joints['splayed_laps']} of the laps are cut splayed, because a climbing plant's stem reaches them: each wall bears on the crossing member over {detail.get('land_m', 0.03) * 1000:.0f} "
        f"at its middle and opens by {detail.get('mouth_m', 0.04) * 1000:.0f} to either side, so that a stem lies in an open pocket and is not held in a slot. On the plan they are the laps whose notch is wider than the member in it.\n \n"
        if joints.get("splayed_laps")
        else ""
    )
    entry = snap.entry(LEAN_M)
    together = ""
    if entry["members"] and entry["free"] < entry["members"]:
        few = "none" if not entry["free"] else f"only {entry['free']}"
        order = "The members can be placed one after another, inner ones first: nowhere do they lie over each other in a loop. " if entry["ordered"] else ""
        which = f" ({', '.join(entry['marks'])})" if entry["marks"] else ""
        together = (
            f"How the lattice goes together. {order}The laps are drawn with their walls square to the roof where each is cut, and the roof curves: as drawn, "
            f"{few} of the {entry['members']} members that are lowered on to two or more others goes on along one straight line within the clearance. "
            f"Between the laps of one member the roof turns by up to {entry['turn_deg']:.0f}°.\n \n"
            "What we intend, and the model does not yet show: the lattice stays flush, on one layer, and its laps are milled after bending, with their walls leaned to the one line "
            "along which each piece goes on. The lean is taken inside the joint, off the member that crosses, so that a lap stays tight at both faces. "
            f"For no wall to lean by more than {LEAN_M * 1000:.0f} over its depth, the longer members come in up to {entry['most']} pieces, which meet over a crossing: "
            f"{entry['pieces']} pieces in place of the {entry['of']} members that are lowered on to others{which}, with {entry['pieces'] - entry['of']} butt joints between them. "
            "The housed ends of those members want the same lean. None of this is drawn or scheduled yet: the schedule counts whole members.\n \n"
        )
    y = s.paragraph(
        14,
        y - 6,
        f"A half lap is cut to half the depth of the section (110 in a section 220 deep). Where a member is crossed on both faces at one place it keeps the middle third and the two laps are a third deep: {joints.get('third_depth_laps', 0)} of the laps. "
        "The walls of a lap follow the sides of the member that crosses, which is itself curved, with a clearance of 3. The model treats every joint as machined to the true shape of what it receives.\n \n"
        + splayed
        + together
        + "The joints are set out by the model and are provisional. They locate the members. How each is fixed (screws, bolts, steel) is not designed, and nothing here is a structural check.",
        width=170,
        size=7.5,
    )
    s.heading(14, y - 8, "How we have assumed it is made")
    steps = [
        "Each member is one glue-laminated piece of one rectangular section all along. The section on every sheet, b × h, is the finished section after planing, not a blank and not a lamination: b is its width in the surface of the roof, h its depth square to that surface.",
        "It is laid up and bent to its main curve first: in the depth direction (h) for the arches, hoops and ribs, in the width direction (b) for the rings, which lie flat.",
        "Where it also bends the other way and twists, as the hoops and ribs do, it is given that shape next: bent again, or milled out of the bent blank, whichever you advise (question 2).",
        "Every lap, housing and end cut is milled last, into the finished shape, so that each joint is true to the members as they are and the faces of the lattice come flush.",
        "The volumes are the finished section along the centre line. Nothing is added for the blank, for planing or for waste.",
    ]
    ys = y - 17
    for n, step in enumerate(steps, 1):
        s.text(14, ys, f"{n}", size=8, fontweight="bold")
        ys = s.paragraph(20, ys, step, width=164, size=7.5) - 2.0
    x = 280
    s.page.plot([x - 6, x - 6], [EDGE + STRIP, PAGE_H - EDGE], color=INK, lw=0.4)
    s.heading(x, 280, "What we would like your view on")
    questions = [
        "At these sections, which radii can you bend with your usual laminations, and where does the price step up as the radius tightens?",
        "The lattice members bend two ways and twist. Would you bend them to shape, or bend a simpler blank and mill the rest? What does each cost?",
        "Which of these joints would you machine, and which would you rather we changed or left to site? How would you want the lattice to go together?",
        "The longest piece you would make and deliver, and where and how you would splice the hoops and rings: glued in your works, or joined on site.",
        "Species, glue and treatment for a structure that stands outdoors uncovered and is grown over by climbing plants, so that the timber stays damp and water can lie in the joints. Should the laps drain? What life would you expect of it?",
        "What you would change in this geometry to bring the price down the most.",
    ]
    yq = 271
    for n, q in enumerate(questions, 1):
        s.text(x, yq, f"{n}", size=8, fontweight="bold")
        yq = s.paragraph(x + 6, yq, q, width=68, size=7.5) - 2.5
    s.heading(x, yq - 3, "Machining in all")
    laps = sum(int(m.row["laps_cut_on_outer_face"]) + int(m.row["laps_cut_on_inner_face"]) for m in snap.members)
    housings = sum(int(m.row["housings"]) for m in snap.members)
    other = sum(int(m.row["other_cuts"]) for m in snap.members)
    s.rows(x, yq - 10, [("Lap notches", laps), ("Housing pockets", housings), ("End cuts and others", other), ("Pieces", sum(len(m.pieces()) for m in snap.members))], split=44)


def build(snapshot: Snapshot, path: Path, date: str, pictures: list[tuple[Path, str]], files: list[str], log=print, previews: Path | None = None) -> int:
    book = Book(snapshot, date)
    log("  drawing the whole room")
    axon = whole(snapshot, hidden.axonometric(205.0, 28.0), 3200)
    top_view = whole(snapshot, hidden.axonometric(205.0, 55.0), 2200, facet=0.3, simplify=0.02, shortest=0.12)  # drawn small, on every part sheet: coarse, to keep the file small
    titles = ["Cover, notes and list of sheets"] + (["Views of the 3D model"] if pictures else []) + ["Plan", "South elevation and section A-A", "Part types: where each one is"]
    titles += [f"{t.mark}  {FAMILY_NAME[t.family]}" for t in snapshot.types] + ["Schedule of part types", "Joints and machining"]
    contents = [f"{book.prefix}-{n:02d}   {title}" for n, title in enumerate(titles, 1)]
    cover(book, axon, files, contents)
    if pictures:
        model_views(book, pictures)
    plan_sheet(book)
    elevation_sheet(book)
    key_sheet(book, top_view)
    for t in snapshot.types:
        log(f"  part sheet {t.mark}")
        part_sheet(book, t, top_view)
    schedule_sheet(book)
    joint_sheet(book)
    return book.save(path, previews)
