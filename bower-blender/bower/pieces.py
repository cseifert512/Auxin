"""What one piece of timber is, in its own coordinates, for whoever forms and cuts it.

    python -m bower.pieces <folder> [--piece=<line id>] [--json]
    python -m bower.pieces <folder> --schedule [--json]     the whole set, one row a piece, and totals (`schedule`)

Worked out every time from the structure, never stored (`of`). For each line of each module
type (a line and its copies in the other modules of its type are one piece, made as many
times as there are copies):

    id, word, section_mm, length_m   the line, what kind of line it is (its family, else its
                     role), its section (width by depth), its length along the centre line
    frame            the piece's own: origin at its start, x along the chord to its end, z the
                     normal of the plane its centre line lies nearest (y is z cross x)
    flat             the centre line's points in that frame, every FLAT_STEP_M, and
                     out_of_plane_mm, the most any of them leaves the plane: one flat bed forms
                     a piece whose centre line leaves its plane by no more than FLAT_BED_MM
    twist_deg        at stations along it, how far the section's depth turns about the centre
                     line from the plane's normal: the frames the solids and structure.faces use
    making           what the making check says of it, from its own functions and book
                     (bower/making.py): the radius each way, the lamellae, the bed
    features         in the piece's own measure (m along, the face by name and in words, length
                     and depth in mm): its stated meetings, its feet, the fixings and runs of
                     the cables on it, the ties of the stems trained along it, its sensors and
                     the bonds that join a stem to it. A lap's depth is null ("unknown") unless
                     the structure states it: the overlap is fixed by the geometry, how it is
                     shared between the two pieces is not
    open             meetings the meetings check finds on it that nothing states: never features
    places           for each copy, the origin and rotation that take the piece's frame to the
                     site, so the pieces put back together are the structure
    mass_kg          only where the travel book gives a density (which, and its status)

The features are those of the piece's first line; its copies carry copies of them. What the
structure does not hold is left out and counted, and nothing here is a tolerance, a machine's
format or a make of fixing.

Needs numpy (for the plane through a centre line and the rotation of each copy).
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np

from . import meetings as M
from . import structure
from .book import Book, BookError, read as read_book
from .structure import Structure, StructureError

FLAT_STEP_M = 0.1  # how far apart a piece's flat points are given
TWIST_STEP_M = 0.5  # and its twist
FLAT_BED_MM = 2.0  # a centre line that leaves its plane by no more than this is formed on one flat bed: a choice of this tool, not a figure from the making line
BOOKS = Path(__file__).resolve().parents[1] / "book"
MAKING_BOOK_VARIABLE = "BOWER_MAKING_BOOK_DIR"  # as bower/table.py: where making.json is, instead of bower-blender/book
NOT_HERE = "Not here: no tolerances, no machine's format, no make of fixing."


class PiecesError(ValueError):
    """Pieces that cannot be told as asked, in words."""


# --- the books ----------------------------------------------------------------------------


def making_book() -> Book | None:
    """The book of making figures, where this checkout has one (as bower/table.py finds it)."""
    folder = os.environ.get(MAKING_BOOK_VARIABLE)
    path = (Path(folder) if folder else BOOKS) / "making.json"
    return read_book(path) if path.exists() else None


def travel_book() -> Book | None:
    from . import travel

    return travel.book()


# --- one line in its own frame ------------------------------------------------------------


def _stations(line, step: float):
    filed = structure.as_filed(line)
    return filed, filed.path.stations(step)


def frame(line) -> tuple[np.ndarray, np.ndarray]:
    """A line's own frame: its origin (its start) and the rotation whose rows are x (along the chord), y and z (the normal of its best plane), in site coordinates."""
    filed, sts = _stations(line, FLAT_STEP_M)
    pts = np.array([st.point for st in sts], dtype=float)
    origin, end = pts[0], pts[-1]
    x = end - origin
    if np.linalg.norm(x) < 1e-9:
        x = np.asarray(sts[0].tangent, dtype=float)
    x = x / np.linalg.norm(x)
    centred = pts - pts.mean(axis=0)
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    z = vt[-1] - np.dot(vt[-1], x) * x  # the plane's normal, square to the chord
    if np.linalg.norm(z) < 1e-9:  # a straight line: its plane is the one its section's depth is square to
        z = np.asarray(sts[0].width_axis, dtype=float)
        z = z - np.dot(z, x) * x
    z = z / np.linalg.norm(z)
    depth = np.mean([st.depth_axis for st in sts], axis=0)
    if np.dot(z, depth) < 0 or (abs(np.dot(z, depth)) < 1e-9 and np.dot(np.cross(x, z), depth) < 0):
        z = -z  # the normal on the side its depth faces, so a piece is always told the same way up
    y = np.cross(z, x)
    return origin, np.vstack([x, y, z])


def _flat(line, origin, rot) -> np.ndarray:
    _, sts = _stations(line, FLAT_STEP_M)
    return (np.array([st.point for st in sts], dtype=float) - origin) @ rot.T


def _twist(line, rot) -> list:
    """How far the section's depth turns about the centre line from the plane's normal, at stations along it: [m along, degrees]."""
    _, sts = _stations(line, TWIST_STEP_M)
    z = rot[2]
    out = []
    for st in sts:
        t, d = np.asarray(st.tangent), np.asarray(st.depth_axis)
        zt = z - np.dot(z, t) * t
        if np.linalg.norm(zt) < 1e-9:
            out.append([round(st.s, 3), None])
            continue
        zt = zt / np.linalg.norm(zt)
        out.append([round(st.s, 3), round(math.degrees(math.atan2(np.dot(np.cross(zt, d), t), np.dot(zt, d))), 2)])
    return out


def _place(flat: np.ndarray, line, sense: int, ss: list) -> dict:
    """The rigid move that takes a piece's flat points to where a copy stands: origin, rotation (rows), and how far any point is then from the copy's centre line, mm."""
    filed = structure.as_filed(line)
    length = filed.path.length
    ss = [min(length, x * length / ss[-1]) for x in ss]  # the same fractions of its length: a copy is as long, to rounding
    site = np.array([filed.path.station_at(s if sense > 0 else length - s).point for s in ss], dtype=float)
    a, b = flat.mean(axis=0), site.mean(axis=0)
    h = (flat - a).T @ (site - b)
    u, _, vt = np.linalg.svd(h)
    d = np.sign(np.linalg.det(vt.T @ u.T)) or 1.0
    r = vt.T @ np.diag([1.0, 1.0, d]) @ u.T  # site = r @ piece + origin
    origin = b - r @ a
    off = float(np.linalg.norm(flat @ r.T + origin - site, axis=1).max())
    return {"line": line.id, "sense": "as drawn" if sense > 0 else "from its other end", "origin_m": [round(float(c), 6) + 0.0 for c in origin],
            "rotation": [[round(float(c), 9) + 0.0 for c in row] for row in r], "off_mm": round(off * 1000.0, 4)}


# --- what the making check says -----------------------------------------------------------


def _making(line, book: Book | None) -> dict | None:
    if book is None:
        return None
    from . import making

    along = making.bends(line)
    found = making.laminate(line, book, along)
    turned, fastest = making.twist(along)
    bed = book.value("bed.length_m")
    out = {"says": found["says"], "bed_m": bed, "fits_bed": line.path.length <= bed, "swing_deg": round(turned, 1), "fastest_turn_deg_per_m": round(fastest, 1)}
    for way, side, _, word in making.WAYS:
        w = found[way]
        out[way] = {"says": w["says"], "radius_m": None if w["radius_m"] is None else round(w["radius_m"], 3), "at_m": round(w["at_m"], 2), word: w["count"], "mm": None if w["mm"] is None else round(w["mm"], 1), "own": w["default"]}
    out["plan"] = making.plan(line, book)  # how it is laminated: the stack, the press form, what the book does not say (bower/making.py)
    return out


# --- features -----------------------------------------------------------------------------


def _face(s: Structure, line_id: str, at: float, face: str) -> dict:
    told = structure.faces(s, line_id, at)
    return {"face": face, "looks": told["faces"][face]["word"]}


def _face_towards(s: Structure, line_id: str, at: float, direction) -> dict:
    """The face of a line at a place whose outward normal is most along a direction."""
    st = structure.as_filed(next(m for m in s.lines if m.id == line_id)).path.station_at(at)
    normals = {"width+": st.width_axis, "width-": tuple(-c for c in st.width_axis), "depth+": st.depth_axis, "depth-": tuple(-c for c in st.depth_axis)}
    face = max(normals, key=lambda f: float(np.dot(normals[f], direction)))
    return _face(s, line_id, at, face)


def _stated_meetings(s: Structure, found: list, line_id: str) -> tuple[list, set]:
    out, claimed = [], set()
    filed = {m.id: structure.as_filed(m) for m in s.lines}
    for st in s.meetings:
        if not isinstance(st, dict) or structure.meeting_faults(st, filed):
            continue
        ends = [(e["line"], float(e["at_m"])) for e in st["joins"]]
        here = [m for m in found if M._at_place(ends, m)]
        match = min(here, key=lambda m: sum(abs(at - e["at_m"]) for (_, at), e in zip(ends, m["between"]))) if here else None
        if match is not None:
            claimed.add(match["id"])
        if line_id not in (ends[0][0], ends[1][0]):
            continue
        mine = 0 if ends[0][0] == line_id else 1
        other_id, other_at = ends[1 - mine]
        at = ends[mine][1]
        pa = np.asarray(filed[line_id].path.station_at(at).point)
        pb = np.asarray(filed[other_id].path.station_at(other_at).point)
        feature = {"kind": "meeting", "id": st["id"], "what": st["what"], "with": other_id, "at_m": round(at, 4)}
        if st["what"] == "lap" and match is not None and match["word"] == "crossing" and "lap" in match:
            lap = match["lap"]
            n = np.asarray(lap["normal"], dtype=float)
            side = np.dot(pb - pa, n)
            towards = (n if mine == 0 else -n) if abs(side) <= M.TOUCH_M else (pb - pa)  # flush: the two cut faces face each other across the lattice
            which = 0 if match["between"][0]["line"] == line_id else 1
            feature.update(_face_towards(s, line_id, at, towards))
            feature["length_mm"] = round(lap["slot_m"][which] * 1000.0, 1)
            feature["overlap_mm"] = round(-match["gap_m"] * 1000.0, 1)
            share = st.get("cut_share")
            if isinstance(share, (int, float)) and not isinstance(share, bool) and 0.0 <= share <= 1.0 and feature["overlap_mm"] > 0:
                mine_share = float(share) if mine == 0 else 1.0 - float(share)  # the share is of the first timber the meeting names
                feature["depth_mm"] = round(mine_share * feature["overlap_mm"], 1)
                feature["depth"] = f"stated: {mine_share:.0%} of the {feature['overlap_mm']:.0f} mm pass is cut from this piece, the rest ({feature['overlap_mm'] - feature['depth_mm']:.0f} mm) from {other_id}"
            else:
                feature["depth_mm"] = None
                feature["depth"] = "unknown: the structure fixes how far the two pass into each other, not how that is shared between them; the cut faces face each other, and which is cut from which side is not stated"
        else:
            feature.update(_face_towards(s, line_id, at, pb - pa if np.linalg.norm(pb - pa) > 1e-6 else filed[line_id].path.station_at(at).depth_axis))
            feature["length_mm"] = round(st["over_m"] * 1000.0, 1) if st.get("over_m") else None
            feature["depth_mm"] = None
            if st["what"] == "lap":
                feature["depth"] = "unknown: the meetings check finds no crossing here to lap"
        out.append(feature)
    return out, claimed


def foot_stated(foot: dict) -> bool:
    """Whether a foot states its detail: `{"holds": "stiff" | "pin", "what": words}`."""
    d = foot.get("detail") if isinstance(foot, dict) else None
    return isinstance(d, dict) and d.get("holds") in ("stiff", "pin") and isinstance(d.get("what"), str) and bool(d["what"].strip())


def _detail_words(d) -> str:
    if isinstance(d, dict):
        return f"holds {'stiff' if d.get('holds') == 'stiff' else 'as a pin'}: {d.get('what')}"
    return f"its detail {d}"


def _features(s: Structure, found: list, line) -> tuple[list, list, list]:
    """What is on a line, in its own measure: its features, the found meetings nothing states, and what the structure does not hold, in words."""
    lid, length = line.id, structure.as_filed(line).path.length
    feats, missing = [], []
    stated, claimed = _stated_meetings(s, found, lid)
    feats += stated
    for foot in s.feet:
        if isinstance(foot, dict) and foot.get("line") == lid:
            at = 0.0 if foot.get("end") == "start" else length
            feats.append({"kind": "foot", "id": foot.get("id"), "at_m": round(at, 4), "face": f"its {foot.get('end')} end", "looks": None,
                          "detail": foot.get("detail") if foot_stated(foot) else "not stated"})
    for cable in s.cables:
        if not isinstance(cable, dict):
            continue
        if cable.get("kind") == "along" and cable.get("line") == lid:
            a, b = cable.get("from_m"), cable.get("to_m")
            a = 0.0 if a is None else float(a)
            b = length if b is None else float(b)
            looks = _face(s, lid, (a + b) / 2.0, cable["side"]) if cable.get("side") in structure.SIDES else {"face": None, "looks": None}
            feats.append({"kind": "cable run", "id": cable["id"], "from_m": round(a, 4), "to_m": round(b, 4), **looks, "off_mm": round(cable["off_m"] * 1000.0, 1) if isinstance(cable.get("off_m"), (int, float)) else None,
                          "length_mm": round(abs(b - a) * 1000.0, 1), "fixings_at_m": [round(a, 4), round(b, 4)]})
        elif cable.get("kind") == "span":
            for end in cable.get("ends") or []:
                if isinstance(end, dict) and end.get("line") == lid and isinstance(end.get("at_m"), (int, float)):
                    feats.append({"kind": "cable fixing", "id": cable["id"], "at_m": round(float(end["at_m"]), 4), "face": None, "looks": None, "face_unknown": "a span is fixed on the centre line: which face its fixing is on is not stated"})
    from .reach import ON_TIP_M

    for member in s.living_members:
        if not isinstance(member, dict) or member.get("along") != lid:
            continue
        every = member.get("tie_every_m")
        start, end = structure.run_ends(member, length)
        run, way = abs(end - start), 1.0 if end >= start else -1.0
        if not isinstance(every, (int, float)) or isinstance(every, bool) or every <= 0:
            missing.append(f"how far apart {member['id']} is tied is not stated, so its ties are not listed")
            continue
        k = 1
        while k * every < run - ON_TIP_M:
            at = start + way * k * every
            feats.append({"kind": "tie", "id": f"{member['id']}.tie{k}", "of": member["id"], "at_m": round(at, 4), **_face(s, lid, at, member["side"])})
            k += 1
    for bond in s.bonds:
        if isinstance(bond, dict):
            for j in bond.get("joins") or []:
                if isinstance(j, dict) and j.get("line") == lid:
                    feats.append({"kind": "bond", "id": bond.get("id"), "at_m": round(float(j["at_m"]), 4), "held_by": bond.get("held_by"), "face": None, "looks": None})
    for sensor in s.sensors:
        if isinstance(sensor, dict) and sensor.get("on") == lid:
            feats.append({"kind": "sensor", "id": sensor.get("id"), "at_m": sensor.get("at_m"), "reads": sensor.get("reads")})
    opened = []
    for m in found:
        lines = [e["line"] for e in m["between"]]
        if lid in lines and m["id"] not in claimed:
            mine = m["between"][lines.index(lid)]
            opened.append({"id": m["id"], "with": [x for x in lines if x != lid] or [lid], "word": m["word"], "at_m": mine["at_m"], "from_m": mine["from_m"], "to_m": mine["to_m"], "gap_mm": round(m["gap_m"] * 1000.0, 1)})
    if opened:
        missing.insert(0, f"{len(opened)} meeting{'s' if len(opened) != 1 else ''} on this piece {'are' if len(opened) != 1 else 'is'} not stated")
    feats.sort(key=lambda f: f.get("at_m", f.get("from_m", 0.0)) or 0.0)
    return feats, opened, missing


# --- the pieces ---------------------------------------------------------------------------


def of(s: Structure, found: list | None = None, book: Book | None = None, making: Book | None = None) -> list:
    """Every piece of a structure: one for each line of each module type, with its copies. `found` is meetings.find's answer where it has been worked out; `book` the travel book (for a density), `making` the making book."""
    found = M.find(s) if found is None else found
    copies = structure.copies(s)
    lines = {m.id: m for m in s.lines}
    done, out = set(), []
    density = book.get("timber.density_kg_m3") if book is not None and "timber.density_kg_m3" in book else None
    for line in s.lines:
        if line.id in done:
            continue
        group = [(line.id, 1)] + [(other, sense) for other, sense in copies.get(line.id, []) if other in lines and other not in done]
        done.update(x for x, _ in group)
        origin, rot = frame(line)
        flat = _flat(line, origin, rot)
        length = structure.as_filed(line).path.length
        feats, opened, missing = _features(s, found, line)
        out_mm = float(np.abs(flat[:, 2]).max()) * 1000.0
        piece = {
            "id": line.id,
            "word": line.family or line.role,
            "copies": [x for x, _ in group],
            "section_mm": [round(line.width * 1000.0, 1), round(line.depth * 1000.0, 1)],
            "length_m": round(length, 4),
            "frame": {"origin_m": [round(float(c), 6) + 0.0 for c in origin], "x": [round(float(c), 6) + 0.0 for c in rot[0]], "y": [round(float(c), 6) + 0.0 for c in rot[1]], "z": [round(float(c), 6) + 0.0 for c in rot[2]]},
            "flat": [[round(float(c), 6) + 0.0 for c in p] for p in flat],
            "out_of_plane_mm": round(out_mm, 2),
            "one_flat_bed": out_mm <= FLAT_BED_MM,
            "twist_deg": _twist(line, rot),
            "making": _making(line, making),
            "features": feats,
            "open": opened,
            "not_held": missing,
            "places": [_place(flat, lines[x], sense, [st.s for st in _stations(line, FLAT_STEP_M)[1]]) for x, sense in group],
            "mass_kg": None,
        }
        if density is not None:
            piece["mass_kg"] = round(line.width * line.depth * length * density.value, 1)
            piece["density"] = {"value": density.value, "unit": density.unit, "status": density.status, "source": density.source}
        out.append(piece)
    return out


# --- in words -----------------------------------------------------------------------------


def _feature_words(f: dict) -> str:
    where = f"{f['at_m']:.3f} m" if f.get("at_m") is not None else (f"{f['from_m']:.3f} to {f['to_m']:.3f} m" if "from_m" in f else "where not stated")
    face = f" on {f['face']} ({f['looks']})" if f.get("face") and f.get("looks") else (f" on {f['face']}" if f.get("face") else "")
    if f["kind"] == "foot":
        face = f" at {f['face']}"
    what = {"meeting": lambda: f"{f['what']} with {f['with']} ({f['id']})", "foot": lambda: f"foot ({f['id']}, {_detail_words(f.get('detail'))})", "cable run": lambda: f"cable {f['id']} along it, {f.get('off_mm')} mm off",
            "cable fixing": lambda: f"fixing of cable {f['id']}", "tie": lambda: f"tie of {f['of']}", "bond": lambda: f"bond {f['id']} ({f.get('held_by')})", "sensor": lambda: f"sensor {f['id']} ({f.get('reads')})"}[f["kind"]]()
    size = []
    if f.get("length_mm") is not None:
        size.append(f"{f['length_mm']:.0f} mm long")
    if f["kind"] == "meeting" and f.get("what") == "lap":
        if f.get("depth_mm") is not None:
            size.append(f"passing {f['overlap_mm']:.0f} mm into the other, cut {f['depth_mm']:.0f} mm deep on this piece, {f['overlap_mm'] - f['depth_mm']:.0f} mm on {f['with']}")
        else:
            size.append(f"passing {f['overlap_mm']:.0f} mm into the other, depth of cut not stated" if f.get("overlap_mm") is not None else "depth of cut not stated")
    return f"{where}: {what}{face}" + (f", {', '.join(size)}" if size else "")


def words(pieces: list) -> str:
    out = []
    for p in pieces:
        w, d = p["section_mm"]
        lines = [f"{p['id']} ({p['word']}), {w:.0f} by {d:.0f} mm, {p['length_m']:.3f} m along its centre line; made {len(p['copies'])} time{'s' if len(p['copies']) != 1 else ''}: {', '.join(p['copies'])}"]
        bed = "one flat bed forms it" if p["one_flat_bed"] else "one flat bed does not form it"
        lines.append(f"  its centre line leaves its own plane by at most {p['out_of_plane_mm']:.1f} mm: {bed} (within {FLAT_BED_MM:g} mm, a choice of this tool)")
        twists = [t for _, t in p["twist_deg"] if t is not None]
        if twists and max(twists) - min(twists) < 1.0:
            lines.append(f"  its section's depth stands {twists[0]:.0f} degrees from the plane's normal all along: it does not twist")
        elif twists:
            lines.append(f"  its section's depth turns from {twists[0]:.0f} to {twists[-1]:.0f} degrees from the plane's normal along it, {min(twists):.0f} to {max(twists):.0f} at the extremes")
        mk = p["making"]
        if mk is None:
            lines.append("  making: no making book in this checkout, so nothing is said of lamellae or bed")
        else:
            deep, wide = mk["deep"], mk["wide"]
            r = lambda x: "straight" if x["radius_m"] is None else f"radius {x['radius_m']:.2f} m at {x['at_m']:.1f} m"  # noqa: E731
            lines.append(f"  making says {mk['says']}: in its depth {r(deep)}, {deep['lamellae']} lamellae of {deep['mm']} mm; in its width {r(wide)}, {wide['layers']} layers of {wide['mm']} mm; "
                         f"{'fits' if mk['fits_bed'] else 'does not fit'} the {mk['bed_m']:g} m bed")
            from . import making

            lines += making.plan_words(mk["plan"])
        for f in p["features"]:
            lines.append(f"  {_feature_words(f)}")
        for o in p["open"]:
            lines.append(f"  open (found, not stated): {o['word']} with {', '.join(o['with'])} at {o['at_m']:.3f} m ({o['id']})")
        if p["mass_kg"] is not None:
            lines.append(f"  about {p['mass_kg']:.0f} kg at {p['density']['value']:g} {p['density']['unit']} ({p['density']['status']}), laps not taken off")
        else:
            lines.append("  its mass is not given: the travel book has no density")
        worst = max(x["off_mm"] for x in p["places"])
        lines.append(f"  placed {len(p['places'])} time{'s' if len(p['places']) != 1 else ''} on site, each within {worst:.3f} mm of its line")
        for x in p["not_held"]:
            lines.append(f"  {x[0].upper() + x[1:]}.")
        out.append("\n".join(lines))
    unstated = sum(len(p["open"]) for p in pieces)
    flat = sum(p["one_flat_bed"] for p in pieces)
    out.append(f"{len(pieces)} pieces, {flat} of them formed on one flat bed; {unstated} meeting{'s' if unstated != 1 else ''} on them not stated. {NOT_HERE}")
    return "\n\n".join(out)


# --- the schedule: the whole set, for whoever prices and makes it ---------------------------

SCHEDULE_SCHEMA = "bower.schedule/1"
MAKER_CHECKS = ("making.", "timber.meet", "make.travel", "file.sound")  # the checks a maker depends on: what one of them cannot say, a maker needs before making
ENGINEER_CHECKS = ("standing.",)  # the standing sieve: what it cannot say is an engineer's to answer, never a maker's
VERDICTS = ("not fit to send", "fit to ask a price of, not to make from", "fit to make from")
NOT_HERE_SCHEDULE = ["no prices", "no supplier", "no times", "no machine's format", "no tolerances", "no make of fixing"]


def schedule(s: Structure, pieces: list, folder=None) -> dict:
    """The whole set from `of`'s pieces: one row a distinct piece (a module's copies are one row made n times), totals, and a verdict, the first of VERDICTS that applies.

    The owner's rule: a maker's work is right first time, so no set is called ready with a fault
    in it, and nothing unmakeable goes out.

        not fit to send     any check in the folder's notes says no of anything (the stems' room
                            too: a stem with no room means a rib or a stem will move); a meeting on
                            a piece is found and not stated; a piece has no stack; or the notes are
                            stale for the folder's state, or there are none (said so, and then only
                            what the structure itself shows is judged). Each by name, with the move
                            its note offers to clear it
        fit to ask a price of, not to make from
                            nothing says no, but something a maker needs is unknown: a maker
                            check's unknown, a lap whose depth of cut is not stated, a foot whose
                            detail is not stated. By kind, with a count and the first names
        fit to make from    none of the above
    What the standing sieve cannot say is an engineer's, listed apart and never in the verdict.
    Worked out each time, never stored.
    """
    from . import notes as N

    rows, lamella_m, in_way = [], {}, []
    for p in pieces:
        n, mk = len(p["copies"]), p["making"]
        plan = mk["plan"] if mk else None
        counted = {}
        for f in p["features"]:
            key = f.get("what") if f["kind"] == "meeting" else f["kind"]
            counted[key] = counted.get(key, 0) + 1
        turns = [x for _, x in p["twist_deg"] if x is not None]
        lam, lay = (plan["stack"]["lamellae"], plan["stack"]["layers"]) if plan else (None, None)
        rows.append({"id": p["id"], "word": p["word"], "section_mm": p["section_mm"], "length_m": p["length_m"], "made": n, "copies": p["copies"],
                     "stack": None if plan is None else {"lamellae": lam["count"], "lamella_mm": lam["thickness_mm"], "layers": lay["count"], "layer_mm": lay["thickness_mm"]},
                     "glue_lines": None if plan is None else plan["glue"]["lines"], "glued_area_m2": None if plan is None else plan["glue"]["area_m2"],
                     "tightest_radius_m": None if plan is None else plan["tightest"]["radius_m"], "one_flat_bed": p["one_flat_bed"], "twists": bool(turns) and max(turns) - min(turns) >= 1.0,
                     "mass_kg": p["mass_kg"], "density_status": (p.get("density") or {}).get("status"), "features": counted, "open_meetings": [o["id"] for o in p["open"]]})
        if plan is not None and lam["lengths_mm"]:
            key = f"{lam['thickness_mm']:.1f}"
            lamella_m[key] = round(lamella_m.get(key, 0.0) + n * sum(lam["lengths_mm"]) / 1000.0, 3)
        elif plan is not None:
            in_way.append(f"no rule in the book allows the bend of {p['id']}, so it has no stack")
    if not any(p["making"] for p in pieces):
        in_way.append("there is no book of making figures, so no piece has a stack")
    opened = {}
    for p in pieces:
        for o in p["open"]:
            opened.setdefault(o["id"], sorted({p["id"], *o["with"]}))
    in_way += [f"the meeting {mid} of {' and '.join(between)} is not stated" for mid, between in sorted(opened.items())]
    notes = N.read(folder) if folder is not None else None
    state = "none" if notes is None else "fresh" if N.fresh(folder, notes) else "stale"
    if state == "stale":
        in_way.insert(0, "the notes are stale for this state of the folder (look again): only what the structure itself shows is judged")
    elif state == "none":
        in_way.insert(0, "there are no notes beside it (look first): only what the structure itself shows is judged")
    unknown, engineer = {}, {}

    def add(kind: dict, key: str, names) -> None:
        kind.setdefault(key, [])
        kind[key] += [x for x in names if x not in kind[key]] or ([] if kind[key] else ["the whole"])

    if state == "fresh":
        for x in notes["notes"]:
            about = ", ".join(x["about"]) or "the whole"
            if x["says"] == "no":
                move = next((m for m in x.get("moves", []) if m.get("command")), None) or next((m for m in x.get("moves", []) if m.get("words")), None)
                clear = "" if move is None else f" (could: {move.get('command') or move['words']})"
                in_way.append(f"{x['check']} says no of {about}{clear}")
            elif x["says"] == "unknown" and x["check"].startswith(ENGINEER_CHECKS):
                add(engineer, x["check"], x["about"])
            elif x["says"] == "unknown" and x["check"].startswith(MAKER_CHECKS):
                add(unknown, f"{x['check']} unknown", x["about"])
    for p in pieces:
        for f in p["features"]:
            if f["kind"] == "meeting" and f.get("what") == "lap" and f.get("depth_mm") is None:
                add(unknown, "lap whose depth of cut is not stated", [f"{f['id']} on {p['id']}"])
            elif f["kind"] == "foot" and not isinstance(f.get("detail"), dict):
                add(unknown, "foot whose detail is not stated", [f["id"]])
    made = [r["made"] for r in rows]
    masses = [(r["mass_kg"], r["made"]) for r in rows]
    totals = {"pieces": sum(made), "distinct_pieces": len(rows),
              "timber_m3": round(sum(p["section_mm"][0] * p["section_mm"][1] / 1e6 * p["length_m"] * len(p["copies"]) for p in pieces), 4),
              "lamella_m_by_mm": dict(sorted(lamella_m.items(), key=lambda kv: float(kv[0]))),
              "glue_lines": None if any(r["glue_lines"] is None for r in rows) else sum(r["glue_lines"] * r["made"] for r in rows),
              "glued_area_m2": None if any(r["glued_area_m2"] is None for r in rows) else round(sum(r["glued_area_m2"] * r["made"] for r in rows), 3),
              "mass_kg": None if any(m is None for m, _ in masses) else round(sum(m * k for m, k in masses), 1)}
    for kind in (unknown, engineer):
        for key, names in kind.items():
            if len(names) > 1 and "the whole" in names:
                names.remove("the whole")
    verdict = VERDICTS[0] if in_way else VERDICTS[1] if unknown else VERDICTS[2]
    return {"schema": SCHEDULE_SCHEMA, "of": s.name, "verdict": verdict, "in_the_way": in_way, "unknown": unknown, "for_an_engineer": engineer, "notes": state, "rows": rows, "totals": totals, "not_here": list(NOT_HERE_SCHEDULE)}


def schedule_words(sc: dict) -> str:
    def some(names: list) -> str:
        return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")

    if sc["verdict"] == VERDICTS[0]:
        head = f"Not fit to send: {'; '.join(sc['in_the_way'])}."
    elif sc["verdict"] == VERDICTS[1]:
        many = {"lap whose depth of cut is not stated": "laps whose depth of cut is not stated", "foot whose detail is not stated": "feet whose detail is not stated"}
        head = "Fit to ask a price of, not to make from: " + "; ".join(f"{len(v)} {many.get(k, k) if len(v) != 1 else k} ({some(v)})" for k, v in sc["unknown"].items()) + "."
    else:
        head = "Fit to make from."
    lines = [head, ""]
    for r in sc["rows"]:
        st = r["stack"]
        stack = "no stack" if not st or st["lamellae"] is None else f"{st['lamellae']} x {st['lamella_mm']:.1f} mm lamellae, {st['layers']} x {st['layer_mm']:.1f} mm layers, {r['glue_lines']} glue lines"
        bend = "straight" if r["tightest_radius_m"] is None else f"tightest {r['tightest_radius_m']:.2f} m"
        mass = "mass not given" if r["mass_kg"] is None else f"{r['mass_kg']:.0f} kg ({r['density_status']})"
        feats = ", ".join(f"{k} {v}" for k, v in sorted(r["features"].items())) or "nothing on it"
        lines.append(f"{r['id']} ({r['word']}) {r['section_mm'][0]:.0f} x {r['section_mm'][1]:.0f} mm, {r['length_m']:.3f} m, made {r['made']}: {stack}; {bend}; "
                     f"{'one flat bed' if r['one_flat_bed'] else 'not one flat bed'}{', twists' if r['twists'] else ''}; {mass}; {feats}" + (f"; open: {', '.join(r['open_meetings'])}" if r["open_meetings"] else ""))
    t = sc["totals"]
    buy = ", ".join(f"{m:.1f} m of {mm} mm" for mm, m in t["lamella_m_by_mm"].items()) or "none"
    glue = "glue lines not counted" if t["glue_lines"] is None else f"{t['glue_lines']} glue lines"
    area = "glued area not counted" if t["glued_area_m2"] is None else f"{t['glued_area_m2']:.1f} m2 glued"
    mass = "mass not given (the travel book has no density)" if t["mass_kg"] is None else f"{t['mass_kg']:.0f} kg"
    lines += ["", f"{t['pieces']} pieces, {t['distinct_pieces']} distinct; {t['timber_m3']:.3f} m3 of timber; lamellae: {buy}; {glue}, {area}; {mass}."]
    sizes = len(t["lamella_m_by_mm"])
    if sizes > 1:
        lines.append(f"{sizes} different lamella thicknesses: the book names no stock sizes, so each depth is divided evenly; a line that stocks a few sizes would re-cut these.")
    lines.append("Not here: " + ", ".join(sc["not_here"]) + ".")
    if sc["for_an_engineer"]:
        lines.append("For an engineer, unknown: " + "; ".join(f"{k} of {some(v)}" for k, v in sc["for_an_engineer"].items()) + ".")
    return "\n".join(lines)


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    opts = dict((a[2:].split("=", 1) + [""])[:2] for a in argv if a.startswith("--"))
    wrong = sorted(set(opts) - {"piece", "json", "schedule"})
    if len(args) != 1 or wrong:
        print(f"bower.pieces does not know {', '.join('--' + w for w in wrong)}." if wrong else __doc__.split("\n\n")[1])
        return 2
    try:
        s = structure.read(args[0], sound=False)
        pieces = of(s, book=travel_book(), making=making_book())
    except (StructureError, BookError) as error:
        print(error)
        return 1
    if opts.get("piece"):
        pieces = [p for p in pieces if opts["piece"] in p["copies"]]
        if not pieces:
            print(f"There is no line {opts['piece']!r} in {s.name}.")
            return 1
    if "schedule" in opts:
        sc = schedule(s, pieces, args[0])
        print(json.dumps(sc, indent=1) if "json" in opts else schedule_words(sc))
        return 0
    print(json.dumps(pieces, indent=1) if "json" in opts else words(pieces))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
