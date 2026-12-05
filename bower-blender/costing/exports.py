"""The costing set's files for CAD and for a spreadsheet, beside the drawings.

    <snapshot>-centrelines.dxf   every centre line as a spline (the snapshot's exact curve) and each
                                 member's edges as 3D lines and polylines (within 0.5 mm of the model's), on a
                                 layer for each part type
    <snapshot>-model.3dm         the same for Rhino: centre lines as curves, and each member as a
                                 solid, named by member
    <snapshot>-schedule.xlsx     part types, every member, and the joints

All in millimetres, Z up, origin on the floor under the crown. Each file needs its own library
and is skipped without it. Where the snapshot has the model's finished timbers (milled.py) a
member's edges and its solid are those: its ends cut and its joints milled, as a mesh. Where it
has not, they are its section swept along its centre line, square-ended and with no joints cut.
"""
from __future__ import annotations

import re
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from .analysis import FAMILY_NAME, FAMILY_ORDER, GAUGE_M, Snapshot
from .hidden import thinned

EDGE_SPACING_M = 0.1
EDGE_WITHIN_M = 0.0005  # a finished timber's edge is written as a polyline that keeps within this of the model's
COLOUR = {"arch": 1, "hoop": 5, "rib": 3, "fill": 4, "fine": 6, "ring": 30, "crown": 2}  # AutoCAD colour index
RGB = {"arch": (200, 60, 50), "hoop": (40, 90, 200), "rib": (30, 140, 60), "fill": (0, 160, 170), "fine": (170, 60, 170), "ring": (220, 130, 20), "crown": (150, 130, 0)}


def _millimetres(metres: float):
    return round(metres * 1000) if np.isfinite(metres) else "straight"


def _control_points(bezier: np.ndarray) -> np.ndarray:
    """A chain of cubics as one spline's control points: anchor, its two handles' neighbours, anchor, ..."""
    points = [bezier[0][0]]
    for a, b in zip(bezier[:-1], bezier[1:]):
        points += [a[2], b[1], b[0]]
    return np.array(points) * 1000.0


def write_dxf(snapshot: Snapshot, path: Path) -> bool:
    try:
        import ezdxf
    except ImportError:
        return False
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # millimetres
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    for t in snapshot.types:
        doc.layers.add(f"CENTRE-{t.mark}", color=COLOUR[t.family])
        doc.layers.add(f"EDGES-{t.mark}", color=COLOUR[t.family])
        for m in t.members:
            control = _control_points(m.bezier)
            spans = len(m.bezier) - 1
            knots = [0.0] * 4 + [float(k) for k in range(1, spans) for _ in range(3)] + [float(spans)] * 4
            msp.add_open_spline([tuple(p) for p in control], degree=3, knots=knots, dxfattribs={"layer": f"CENTRE-{t.mark}"})
            if snapshot.edges:
                for edge in snapshot.edges[m.id][0]:
                    edge = (thinned(edge, EDGE_WITHIN_M) * 1000.0).tolist()
                    if len(edge) == 2:
                        msp.add_line(tuple(edge[0]), tuple(edge[1]), dxfattribs={"layer": f"EDGES-{t.mark}"})
                    else:
                        msp.add_polyline3d([tuple(p) for p in edge], dxfattribs={"layer": f"EDGES-{t.mark}"})
            else:
                corners = m.corners(EDGE_SPACING_M) * 1000.0
                for edge in corners:
                    msp.add_polyline3d([tuple(p) for p in edge], dxfattribs={"layer": f"EDGES-{t.mark}"})
                for end in (0, -1) if not m.closed else ():
                    msp.add_polyline3d([tuple(p) for p in corners[:, end]], close=True, dxfattribs={"layer": f"EDGES-{t.mark}"})
            at = m.P[len(m.P) // 2] * 1000.0
            msp.add_text(f"{t.mark} {m.id}", height=40.0, dxfattribs={"layer": f"CENTRE-{t.mark}"}).set_placement(tuple(at))
    doc.saveas(path)
    return True


def write_3dm(snapshot: Snapshot, path: Path) -> bool:
    try:
        import rhino3dm as r
        from scipy.interpolate import make_interp_spline
    except ImportError:
        return False
    model = r.File3dm()
    model.Settings.ModelUnitSystem = r.UnitSystem.Millimeters
    model.Settings.ModelAbsoluteTolerance = 0.01

    def layer(name: str, family: str) -> int:
        entry = r.Layer()
        entry.Name = name
        entry.Color = (*RGB[family], 255)
        return model.Layers.Add(entry)

    def curve(points: np.ndarray, knots) -> "r.NurbsCurve":
        c = r.NurbsCurve(3, False, 4, len(points))
        for i, p in enumerate(points):
            c.Points[i] = r.Point4d(float(p[0]), float(p[1]), float(p[2]), 1.0)
        for i, k in enumerate(knots):
            c.Knots[i] = float(k)
        return c

    for t in snapshot.types:
        centre, solid = layer(f"Centre lines {t.mark}", t.family), layer(f"Members {t.mark}", t.family)
        for m in t.members:

            def attributes(layer_index: int, name: str):
                a = r.ObjectAttributes()
                a.LayerIndex = layer_index
                a.Name = name
                for key, value in (("mark", t.mark), ("member", m.id), ("part", FAMILY_NAME[t.family]), ("section_mm", f"{round(m.width * 1000)} x {round(m.depth * 1000)}"), ("length_mm", str(round(m.length * 1000)))):
                    a.SetUserString(key, value)
                return a

            spans = len(m.bezier) - 1
            knots = [0.0] * 3 + [float(k) for k in range(1, spans) for _ in range(3)] + [float(spans)] * 3
            model.Objects.AddCurve(curve(_control_points(m.bezier), knots), attributes(centre, m.id))

            if snapshot.milled:  # the finished timber, as the model made it
                points, faces = snapshot.milled[m.id]
                mesh = r.Mesh()
                for x, y, z in (points * 1000.0).tolist():
                    mesh.Vertices.Add(x, y, z)
                for a, b, c in faces.tolist():
                    mesh.Faces.AddFace(a, b, c)
                mesh.Normals.ComputeNormals()
                mesh.Compact()
                model.Objects.AddMesh(mesh, attributes(solid, m.id))
                continue
            corners = m.corners(EDGE_SPACING_M) * 1000.0
            if corners.shape[1] < 4:
                continue
            along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(corners.mean(axis=0), axis=0), axis=1))])
            edges = []
            for k in range(4):  # each edge as a cubic through its stations, all four on the same knots
                fit = make_interp_spline(along, corners[k], k=3)
                edges.append(curve(fit.c, fit.t[1:-1]))
            group = model.Groups.Add(r.Group()) if hasattr(model, "Groups") else None
            for k in range(4):
                face = r.NurbsSurface.CreateRuledSurface(edges[k], edges[(k + 1) % 4])
                if face is None:
                    continue
                a = attributes(solid, m.id)
                if group is not None:
                    a.AddToGroup(group)
                model.Objects.AddSurface(face, a)
    model.Write(str(path), 7)
    return True


def write_xlsx(snapshot: Snapshot, path: Path, date: str) -> bool:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        return False
    book = Workbook()
    plain, bold, soft = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True), Font(name="Arial", size=9, color="666666")
    fill, rule = PatternFill("solid", fgColor="EFEFEF"), Side(style="thin", color="191919")
    cached: dict[str, dict[str, float]] = {}  # formula results, written into the file so that it reads the same before it is recalculated

    def sheet(title: str, header: list[str], widths: list[int]):
        ws = book.create_sheet(title)
        ws.append(header)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
            c = ws.cell(row=1, column=i)
            c.font, c.fill, c.border = bold, fill, Border(bottom=rule)
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if i <= 2 else "right")
        ws.row_dimensions[1].height = 44
        ws.freeze_panes = "C2"
        return ws

    def formula(ws, cell: str, text: str, value: float, number_format: str = "0.000"):
        ws[cell] = text
        ws[cell].number_format = number_format
        cached.setdefault(ws.title, {})[cell] = value

    def finish(ws, total_row: int | None = None):
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = bold if (total_row and c.row == total_row) or c.column == 1 else plain
                if total_row and c.row == total_row:
                    c.border = Border(top=rule)

    gauge = round(GAUGE_M * 1000)
    ws = sheet(
        "Part types",
        ["Mark", "Part", "Quantity", "As drawn", "Mirrored", "b, mm", "h, mm", "Length on centre line, mm", "Pieces each", "Chord, mm", "Rise, mm", "Out of plane, mm",
         f"Tightest radius, depth direction (h), read over {gauge} mm", f"Tightest radius, width direction (b), read over {gauge} mm", "Tightest radius at a point, as modelled, mm",
         "Twist at most, degrees", f"Twist in any {gauge} mm, degrees", "Bent", "Net volume each, m³", "Net volume all, m³", "Half laps each", "Housings each", "Other cuts each", "Start", "End"],
        [8, 16, 9, 9, 9, 8, 8, 13, 8, 10, 10, 10, 16, 16, 14, 10, 10, 24, 11, 11, 9, 9, 9, 34, 34],
    )
    for n, t in enumerate(snapshot.types, 2):
        m, lay, cuts = t.rep, t.rep.layout(), t.cuts()
        hands = [count for hand, count in sorted(t.hands.items()) if hand]
        pair = hands if len(hands) == 2 else [t.quantity, 0]
        twist = float(np.abs(m.twist_deg).max())
        ws.append([
            t.mark, FAMILY_NAME[t.family], t.quantity, pair[0], pair[1], round(m.width * 1000), round(m.depth * 1000), round(m.length * 1000), len(m.pieces()),
            "ring" if m.closed else round(lay["chord"] * 1000), round(lay["rise"] * 1000), round(lay["out_of_plane"] * 1000),
            _millimetres(m.r_depth), _millimetres(m.r_width), _millimetres(m.r_point), round(twist), round(m.twist_rate_deg), t.bending, None, None,
            cuts["laps"][0], cuts["housings"][0], cuts["other"][0], m.ends[0] or "closed ring", m.ends[1] or "closed ring",
        ])
        each = round(m.width * 1000) * round(m.depth * 1000) * round(m.length * 1000) / 1e9
        formula(ws, f"S{n}", f"=F{n}*G{n}*H{n}/1000000000", each)
        formula(ws, f"T{n}", f"=S{n}*C{n}", each * t.quantity, "0.00")
    last = len(snapshot.types) + 1
    total = last + 1
    ws[f"A{total}"] = "Total"
    formula(ws, f"C{total}", f"=SUM(C2:C{last})", sum(t.quantity for t in snapshot.types), "0")
    formula(ws, f"T{total}", f"=SUM(T2:T{last})", sum(cached["Part types"][f"T{n}"] for n in range(2, last + 1)), "0.00")
    finish(ws, total)

    ws = sheet(
        "Members",
        ["Member", "Mark", "Hand", "Part", "b, mm", "h, mm", "Length on centre line, mm", "Pieces", "Net volume, m³", "Half laps, outer face", "Half laps, inner face", "Housings", "Other cuts"],
        [22, 8, 8, 16, 8, 8, 13, 8, 11, 10, 10, 10, 10],
    )
    ordered = [m for family in FAMILY_ORDER for m in sorted((m for m in snapshot.members if m.family == family), key=lambda m: (m.mark, m.id))]
    for n, m in enumerate(ordered, 2):
        ws.append([m.id, m.mark, {"A": "as drawn", "B": "mirrored"}.get(m.hand, ""), FAMILY_NAME[m.family], round(m.width * 1000), round(m.depth * 1000), round(m.length * 1000), len(m.pieces()), None,
                   int(m.row["laps_cut_on_outer_face"]), int(m.row["laps_cut_on_inner_face"]), int(m.row["housings"]), int(m.row["other_cuts"])])
        formula(ws, f"I{n}", f"=E{n}*F{n}*G{n}/1000000000", round(m.width * 1000) * round(m.depth * 1000) * round(m.length * 1000) / 1e9)
    last, total = len(ordered) + 1, len(ordered) + 2
    ws[f"A{total}"] = "Total"
    for column, fmt in (("G", "0"), ("H", "0"), ("I", "0.00"), ("J", "0"), ("K", "0"), ("L", "0"), ("M", "0")):
        values = [cached["Members"][f"I{n}"] if column == "I" else ws[f"{column}{n}"].value for n in range(2, last + 1)]
        formula(ws, f"{column}{total}", f"=SUM({column}2:{column}{last})", sum(values), fmt)
    finish(ws, total)

    ws = sheet("Joints", ["Joint", "Number"], [22, 10])
    kinds = Counter(j["kind"] for j in snapshot.joints)
    for kind, count in kinds.most_common():
        ws.append([kind.replace("_", " "), count])
    total = len(kinds) + 2
    ws[f"A{total}"] = "Total"
    formula(ws, f"B{total}", f"=SUM(B2:B{total - 1})", sum(kinds.values()), "0")
    finish(ws, total)

    ws = book.create_sheet("Notes", 0)
    ws.column_dimensions["A"].width = 120
    notes = [
        "Bower, six-bay room: schedule of timber for budget pricing",
        f"Made from the model snapshot {snapshot.name}. {date}. Goes with the drawing set of the same name.",
        "",
        "Concept geometry, for budget pricing only. Not for fabrication. Sections, joint depths and clearances are provisional; no structural design has been done.",
        "Dimensions in millimetres. Lengths are on the centre line. Volumes are net: b × h × length, with no allowance for oversize blanks or waste.",
        "Section: h is the depth, square to the roof surface; b is the width, in the roof surface. Arch: h is in the plane of the arch. Crown ring: h is vertical.",
        f"Tightest radius, depth direction: the smallest radius at which the centre line bends toward the section's depth, read over any {gauge} mm of the piece, as a template would read it. Width direction: the same toward its width. A piece with both is bent two ways.",
        ("Tightest radius at a point: the tightest radius anywhere along the centre line, both directions together. Along every piece the bend changes gradually: nowhere does one radius give way to another at once."
         if snapshot.fair else
         "Tightest radius at a point: the model's curves are chains of short segments and the bend steps where two meet, so at single points the radius is tighter than the piece is as a whole. This is that figure, both directions together."),
        "Twist: the most the section turns about the centre line, measured from the start of the piece.",
        "As drawn and mirrored: the two hands of a part type are mirror images of each other.",
        "Pieces: members over 12 m, and closed rings, are spliced with scarf joints in the model. Where the splices are is open.",
        "Cuts are counted from the model's joint schedule. Fixings, footings and any steel are not designed and not included.",
        "Sheets: Part types (one row a shape), Members (one row a member), Joints (how many of each kind).",
    ]
    for n, line in enumerate(notes, 1):
        ws[f"A{n}"] = line
        ws[f"A{n}"].font = Font(name="Arial", size=14, bold=True) if n == 1 else soft if n == 2 else plain
        ws[f"A{n}"].alignment = Alignment(wrap_text=True, vertical="top")
    del book["Sheet"]
    book.save(path)
    _cache_formula_values(path, [s.title for s in book.worksheets], cached)
    return True


def _cache_formula_values(path: Path, titles: list[str], cached: dict) -> None:
    """Write each formula's value beside it in the file, so that a viewer that does not calculate shows it.

    openpyxl saves a formula with no value. Excel works it out on opening; a previewer shows nothing.
    """
    parts = {}
    with zipfile.ZipFile(path) as z:
        for item in z.infolist():
            parts[item.filename] = z.read(item.filename)
    for n, title in enumerate(titles, 1):
        name = f"xl/worksheets/sheet{n}.xml"
        xml = parts[name].decode("utf-8")
        for cell, value in cached.get(title, {}).items():
            xml, count = re.subn(rf'(<c r="{cell}"[^>]*>)<f>([^<]*)</f>(?:<v\s*/>|<v></v>)', rf"\g<1><f>\g<2></f><v>{value!r}</v>", xml)
            if count != 1:
                raise RuntimeError(f"{title}!{cell}: formula not found in the saved file")
        parts[name] = xml.encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for filename, data in parts.items():
            z.writestr(filename, data)


def write(snapshot: Snapshot, out: Path, date: str, log=print) -> list[tuple[str, str]]:
    """Write every file that has its library. Returns (file name, what it is) for each one written."""
    wanted = [
        (f"{snapshot.name}-schedule.xlsx", "Schedule: part types, every member, joints", lambda p: write_xlsx(snapshot, p, date), "openpyxl"),
        (f"{snapshot.name}-centrelines.dxf", "3D centre lines and member edges, millimetres (DXF)", lambda p: write_dxf(snapshot, p), "ezdxf"),
        (f"{snapshot.name}-model.3dm", "The same for Rhino: centre lines as curves, " + ("every member as a closed mesh with its joints cut" if snapshot.milled else "members as surfaces"), lambda p: write_3dm(snapshot, p), "rhino3dm"),
    ]
    written = []
    for name, what, make, library in wanted:
        if make(out / name):
            written.append((name, what))
        else:
            log(f"  {name} not written: needs {library}")
    return written
