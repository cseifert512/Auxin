"""What one piece of timber is, in its own coordinates, for whoever forms and cuts it.

    python -m bower.pieces <folder> [--piece=<line id>] [--json]
    python -m bower.pieces <folder> --schedule [--json]     the whole set, one row a piece, and totals (`schedule`)
    python -m bower.pieces <folder> --model=<out.glb|out.json>   the model as solids, to be seen in 3D (bower/model.py)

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


DETAILS_SCHEMA = "bower.details/1"
DETAILS_BOOK_VARIABLE = "BOWER_DETAILS_BOOK_DIR"  # where details.json is, instead of bower-blender/book (tests point it at their own)
DETAIL_KINDS = {"bolts": ("hole_mm", "washer_mm"), "fixings": ("what", "hole_mm", "through"), "shoes": ("what", "holds"),
                "anchors": ("what", "holes"), "hangers": ("what", "holds_kg", "holes"), "clips": ("what", "every_m")}  # the last three may be left out: a catalogue that holds none says so where one is asked for


def read_details(path) -> dict:
    """The catalogue of hardware a design may name: {"name", "bolts": {id: entry}, "fixings": {...}, "shoes": {...}}. Refused, with every fault named, where an entry lacks what it must say.

    bolts    hole_mm, washer_mm, and edge_mm (the least distance from a hole's centre to a side of
             the timber) where the source gives one; end_mm (to an end of the timber: edge_mm where not
             given) and spacing_mm (between two bolts' centres: twice edge_mm where not given)
    fixings  what it is, hole_mm, through (true) or blind (false, with depth_mm)
    shoes    what it is, holds (stiff or pin), holes: [{"hole_mm", "count", "through"}]
    anchors  what fixes a timber to a block (a wall, a building) for a tie: what it is, the holes it asks
             of the timber [{"hole_mm", "count", "through", "depth_mm" where blind}], and load_kn where given
    hangers  what hangs a container on a timber: what it is, holds_kg (the most it is made to carry), holes
    clips    what holds a route on a face: what it is, every_m (how far apart), hole_mm where it is screwed
    Each entry carries its status and source, as every figure in a book does.
    """
    record = json.loads(Path(path).read_text(encoding="utf-8"))
    faults = []
    if not isinstance(record, dict) or record.get("schema") != DETAILS_SCHEMA:
        raise BookError(f"{Path(path).name}: not a {DETAILS_SCHEMA} file")
    out = {"name": record.get("name") or Path(path).stem}
    for kind, needs in DETAIL_KINDS.items():
        out[kind] = {}
        for entry in record.get(kind) or []:
            if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
                faults.append(f"an entry of {kind} has no id")
                continue
            missing = [k for k in needs + ("status", "source") if entry.get(k) is None]
            if kind == "fixings" and entry.get("through") is False and not isinstance(entry.get("depth_mm"), (int, float)):
                missing.append("depth_mm (it is blind)")
            if kind == "shoes" and entry.get("holds") not in ("stiff", "pin"):
                missing.append("holds as stiff or pin")
            if missing:
                faults.append(f"{kind} {entry['id']}: says no {', '.join(missing)}")
            out[kind][entry["id"]] = entry
    if faults:
        raise BookError(f"{Path(path).name}: " + "; ".join(faults))
    return out


def details_book() -> dict | None:
    """The catalogue of hardware, where this checkout has one (book/details.json)."""
    folder = os.environ.get(DETAILS_BOOK_VARIABLE)
    path = (Path(folder) if folder else BOOKS) / "details.json"
    return read_details(path) if path.exists() else None


def travel_book() -> Book | None:
    from . import travel

    return travel.book()  # travel.book_path() is the one place that decides where it is read from


# --- one line in its own frame ------------------------------------------------------------


def _stations(line, step: float):
    filed = structure.as_filed(line)
    return filed, filed.path.stations(step)


STRAIGHT_SPREAD_M = 1e-6  # a line whose points stray less than this (rms) from its chord, square to it, is taken as straight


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
    _, sv, vt = np.linalg.svd(centred, full_matrices=False)
    z = vt[-1] - np.dot(vt[-1], x) * x  # the plane's normal, square to the chord
    if np.linalg.norm(z) < 1e-9 or sv[1] <= STRAIGHT_SPREAD_M * math.sqrt(len(pts)):  # a straight line has no plane of its own: its plane is the one its section's depth is square to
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


PLACE_DEPTH_M = 0.1  # a place is fitted to the centre line and to points this far along the section's depth from it, so a straight piece is placed the right way up


def _place(flat: np.ndarray, line, sense: int, ss: list, depth: np.ndarray | None = None) -> dict:
    """The rigid move that takes a piece's flat points to where a copy stands: origin, rotation (rows), and how far any point is then from the copy's centre line, mm.

    `depth` is the section's depth at each flat point, in the piece's frame: with it the move also turns the piece's depth onto the copy's, which a straight piece needs."""
    filed = structure.as_filed(line)
    length = filed.path.length
    ss = [min(length, x * length / ss[-1]) for x in ss]  # the same fractions of its length: a copy is as long, to rounding
    sts = [filed.path.station_at(s if sense > 0 else length - s) for s in ss]
    site = np.array([st.point for st in sts], dtype=float)
    fit_flat, fit_site = flat, site
    if depth is not None:
        fit_flat = np.vstack([flat, flat + PLACE_DEPTH_M * depth])
        fit_site = np.vstack([site, site + PLACE_DEPTH_M * np.array([st.depth_axis for st in sts], dtype=float)])
    a, b = fit_flat.mean(axis=0), fit_site.mean(axis=0)
    h = (fit_flat - a).T @ (fit_site - b)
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


def foot_detail(foot: dict, details: dict | None = None) -> dict | None:
    """A foot's detail as it stands with its shoe: what is stated on it, with `holds` and `what` from the catalogue's shoe where it names one and does not state them. None where it states nothing."""
    d = foot.get("detail") if isinstance(foot, dict) else None
    if not isinstance(d, dict):
        return None
    shoe = (details or {}).get("shoes", {}).get(d.get("shoe")) if d.get("shoe") else None
    if shoe is None:
        return dict(d)
    return {"holds": shoe.get("holds"), "what": shoe.get("what"), **{k: v for k, v in d.items() if v is not None}, "shoe_entry": shoe}


def foot_stated(foot: dict, details: dict | None = None) -> bool:
    """Whether a foot states its detail: `{"holds": "stiff" | "pin", "what": words}`, or `{"shoe": <a shoe in the catalogue>}` that says both."""
    d = foot_detail(foot, details)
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


# --- what a machine cuts in it, in the piece's own frame -----------------------------------

FEATURES_SCHEMA = "bower.features/2"


def _unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def _extent(st, size: tuple, u) -> float:
    """Half the extent of a line's rectangular section along a direction, at a station: (width, depth) in m."""
    return abs(float(np.dot(u, st.width_axis))) * size[0] / 2.0 + abs(float(np.dot(u, st.depth_axis))) * size[1] / 2.0


_LAP_KEPT: dict = {}
LAP_WORK = {"notch": 0, "walls": 0, "way": 0, "motion": 0, "along": 0, "grouping": 0}  # notches worked out (not served from what is kept), curve walls swept, ways in searched, one-motion searches, lap_play_along calls, the order's grouping asked afresh: counted, so a test can hold a promise of no work


CUT, ALONE = "as the order cuts it", "the lap alone"  # the way a notch is asked to be cut for: as the order makes its lap (the default: cut_ways), or as if the lap were made by itself


def lap_notch(s: Structure, meeting: dict, line_id: str, samples: bool = True, way=CUT) -> dict | None:
    """The notch a stated lap cuts in one of its two timbers (see _lap_notch), kept by all it reads: both timbers' own geometry, the stated joins and cut share, which timber,
    and the way in it is cut for; a changed timber is a new key, never a stale answer.
    `way`: CUT (the default) is the way its timber really comes in, as the order makes the lap (cut_ways: alone, or one motion with the timber's other laps); ALONE, the lap's own
    least-play way; or a site direction out of the first named timber's notch. Only the order's grouping reads the rest of the structure, so a move elsewhere that leaves the order as
    it was is served from what is kept. With `samples` false a notch cut to the curve gives its figures (play, the way in) without the wall samples a machine follows."""
    joins = meeting.get("joins") or []
    named = {e.get("line") for e in joins if isinstance(e, dict)}
    filed = {m.id: structure.as_filed(m) for m in s.lines if m.id in named}
    shared = None
    if isinstance(way, str) and way == CUT:
        shared = cut_ways(s).get(meeting.get("id"))
        way = None if shared is None else shared["way"]
    elif isinstance(way, str):
        way = None
    samples = samples or meeting.get("fit") != FIT_CURVE  # a straight slot has no samples either way: one key
    try:
        key = (tuple((e["line"], round(float(e["at_m"]), 9)) for e in joins), meeting.get("cut_share"), meeting.get("fit"), line_id, samples, tuple(_line_key(filed[k]) for k in sorted(filed)),
               None if way is None else tuple(float(x) for x in way))
    except (KeyError, TypeError, ValueError):
        return _with_motion(_lap_notch(s, meeting, line_id, samples, way), shared)
    found = None
    if not samples:  # the figures only: served from the whole notch where that is already kept
        whole = (key[0], key[1], key[2], key[3], True, key[5], key[6])
        if whole in _LAP_KEPT:
            found = _LAP_KEPT[whole]
            return _with_motion(found, shared)
    if key not in _LAP_KEPT:
        if len(_LAP_KEPT) >= FACE_KEPT_MOST:
            _LAP_KEPT.pop(next(iter(_LAP_KEPT)))
        _LAP_KEPT[key] = _lap_notch(s, meeting, line_id, samples, way)
    return _with_motion(_LAP_KEPT[key], shared)


def _with_motion(found: dict | None, shared: dict | None) -> dict | None:
    """A kept notch, copied, with the one motion it is cut for where its lap is made in one motion with others (`motion`: the timber that moves, the laps, the way)."""
    if found is None:
        return None
    out = dict(found)
    if shared is not None:
        out["motion"] = {k: v for k, v in shared.items() if k != "way"} | {"way": shared["way"]}
    return out


def _lap_notch(s: Structure, meeting: dict, line_id: str, samples: bool = True, way=None) -> dict | None:
    """The notch a stated lap cuts in one of its two timbers, in site coordinates, or None where the two run together (no crossing to cut) or do not pass into each other.

    Both timbers are taken as straight through the meeting (their stations at the stated
    places). `normal` is the lap's normal (square to both centre lines), pointing out of this
    timber towards the other. The PASS is how deep the two notches are together: from this
    timber's face on the other's side to the other's face on this side, along the normal (where
    the other is thinner and lies within this one's thickness, more than the overlap: it then
    stands below this face, by `other_below_face_m`);
    the stated `cut_share` of the pass is cut from the first timber the meeting names, the rest
    from the second, so the two notches' bottoms are one plane square to the normal. A notch is a
    box: its bottom centre (where the other's centre line crosses this one's, seen along the
    normal, on the bottom plane), the normal, the other timber's way across this one in the
    bottom plane, the other's width across that way, and how deep it is (null where no share is
    stated: never guessed).
    """
    if meeting.get("fit") == FIT_CURVE:  # cut to the curve: the straight slot's notch (kept), with walls brought in the way that leaves least play, chosen once for the lap so both notches are cut for the same motion
        base = lap_notch(s, {k: v for k, v in meeting.items() if k != "fit"}, line_id, way=ALONE)
        if base is None:
            return None
        lines = {m.id: structure.as_filed(m) for m in s.lines}
        n = np.asarray(base["normal"])
        up, off, along = None, 0.0, []
        if way is not None:  # one motion with the timber's other laps, as the order makes them: the walls are swept along it
            up = _unit(way) if float(np.dot(way, n)) > 0.0 else -_unit(way)
            off = math.degrees(math.acos(min(1.0, float(np.dot(up, n)))))
            off = off if off >= 0.05 else 0.0
        else:
            found = _way_in(s, meeting)
            if found is not None and found["off_square_deg"] > 0.0:
                up = found["way"] if float(np.dot(found["way"], n)) > 0.0 else -found["way"]
                off, along = found["off_square_deg"], found["along_faces_of"]
        walls = dict(_walls(lines[line_id], lines[base["other"]], base["to_start_m"], base["crossing_at_m"], base["reach_m"], np.asarray(base["crossing_centre"]), n, base["wall_depth_m"], up, samples=samples),
                     square_play_m=base["square_play_m"], off_square_deg=off, along_faces_of=along, one_motion=way is not None)
        return dict(base, walls=walls, fit=FIT_CURVE)
    LAP_WORK["notch"] += 1
    ends = [(e["line"], float(e["at_m"])) for e in meeting["joins"]]
    mine = 0 if ends[0][0] == line_id else 1
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    a_line, b_line = lines[ends[mine][0]], lines[ends[1 - mine][0]]
    sa, sb = a_line.path.station_at(ends[mine][1]), b_line.path.station_at(ends[1 - mine][1])
    pa, pb, ta, tb = (np.asarray(x, dtype=float) for x in (sa.point, sb.point, sa.tangent, sb.tangent))
    cross = np.cross(ta, tb)
    if np.linalg.norm(cross) < math.sin(math.radians(M.RUNNING_DEG)):
        return None
    n = _unit(cross)
    side = float(np.dot(pb - pa, n))
    if abs(side) <= M.TOUCH_M:  # flush: the first named is cut from the normal's side
        n = n if mine == 0 else -n
    elif side < 0:
        n = -n
    ha, hb = _extent(sa, (a_line.width, a_line.depth), n), _extent(sb, (b_line.width, b_line.depth), n)
    c = float(np.dot(pb - pa, n))
    pass_m = ha + hb - c
    if pass_m <= M.TOUCH_M:
        return None
    along = _unit(ta - np.dot(ta, n) * n)
    across = np.cross(n, along)
    other = _unit(tb - np.dot(tb, n) * n)
    if np.dot(other, across) < 0:
        other = -other
    skew = math.degrees(math.atan2(float(np.dot(other, along)), float(np.dot(other, across))))  # 0 where the other runs square across this one
    e2 = np.cross(n, other)
    wide_b = 2.0 * _extent(sb, (b_line.width, b_line.depth), e2)
    wide_a = 2.0 * _extent(sa, (a_line.width, a_line.depth), across)
    # where the other's centre line crosses this one's, seen along the normal
    d = pb - pa
    denom = float(np.dot(other, across))
    u = float(np.dot(d, along)) - float(np.dot(d, across)) / denom * float(np.dot(other, along))
    share = meeting.get("cut_share")
    stated = isinstance(share, (int, float)) and not isinstance(share, bool) and 0.0 <= share <= 1.0
    mine_share = (float(share) if mine == 0 else 1.0 - float(share)) if stated else None
    depth = None if mine_share is None else mine_share * pass_m
    bottom_at = ha - (depth if depth is not None else pass_m / 2.0)  # along the normal from this centre line; where no share is stated, the middle of the pass stands in for the bottom's place only
    face_normals = {"width+": sa.width_axis, "width-": tuple(-x for x in sa.width_axis), "depth+": sa.depth_axis, "depth-": tuple(-x for x in sa.depth_axis)}
    face = max(face_normals, key=lambda f: float(np.dot(face_normals[f], n)))
    # does the other run on past both edges of this one, or end inside it (a stopped housing)?
    half_run = wide_a / 2.0 / max(1e-9, abs(float(np.dot(other, across))))  # from the middle of this piece to each edge, along the other's run
    to_start = ends[1 - mine][1] + float(np.dot(pa + u * along - pb, tb))  # how far along the other the crossing is (straight through the meeting)
    sign = 1.0 if float(np.dot(other, tb)) > 0 else -1.0
    room = {+1.0: (b_line.path.length - to_start) if sign > 0 else to_start, -1.0: to_start if sign > 0 else (b_line.path.length - to_start)}  # how far the other runs on each way along `other`
    stops = end_at = None
    if room[+1.0] < half_run or room[-1.0] < half_run:
        end_at = room[+1.0] if room[+1.0] < half_run else -room[-1.0]  # its end, along the run from where the centre lines cross (its body on the other side)
        stops = [half_run + end_at, half_run - end_at]  # from its end to this piece's edge on the run's minus side, and on its plus side
    # the slot holds the other timber as it truly runs: its two sides from the envelope, square to the run, of where the two solids
    # share room on the other's side of this floor, found from both timbers' real curves and sections at stations through the crossing
    centre0 = pa + u * along
    floor = centre0 + bottom_at * n
    lo = hi = None
    narrowest = None
    reach_m = half_run + wide_b

    def shares(x, inside_of, s_in):
        return float(np.dot(x - floor, n)) >= 0.0 and _inside_line(inside_of, x, s_in)

    for line, s_mid, inside_of, s_in in ((b_line, to_start, a_line, ends[mine][1] + u), (a_line, ends[mine][1] + u, b_line, to_start)):
        before = None
        grid = [s_mid - reach_m + k * ENVELOPE_STEP_M for k in range(int(math.ceil(2.0 * reach_m / ENVELOPE_STEP_M)) + 1)]
        grid = sorted({min(max(x, 0.0), line.path.length) for x in grid})  # a timber that ends here is looked at on its end too
        if lo is None:  # first, the station nearest the crossing, whose shared room is surely part of the answer: what is found there need not be looked for again
            st = line.path.station_at(min(grid, key=lambda x: abs(x - s_mid)))
            ring = _ring(st, line)
            ys = [float(y) for x, y, h in zip(ring, (ring - centre0) @ e2, (ring - floor) @ n) if h >= 0.0 and _inside_line(inside_of, x, s_in)]
            if ys:
                lo, hi = min(ys), max(ys)
        for s_ in grid:
            st = line.path.station_at(s_)
            ring = _ring(st, line)
            ys_ring = ((ring - centre0) @ e2).tolist()
            hts = ((ring - floor) @ n).tolist()
            flags = {}

            def flag(i, ring=ring, hts=hts, flags=flags):
                if i not in flags:
                    flags[i] = hts[i] >= 0.0 and _inside_line(inside_of, ring[i], s_in)
                return flags[i]

            def beyond(y):  # only a place outside what is found so far can change the slot: whether a point inside it shares room is not asked
                return lo is None or y < lo or y > hi

            found = [ring[i] for i in range(len(ring)) if beyond(ys_ring[i]) and flag(i)]
            if before is not None:  # where a line along this timber's surface goes into or out of the shared room between stations, find the place
                for i in range(len(ring)):
                    if not (beyond(before[2][i]) or beyond(ys_ring[i])):  # the place lies between the two, on a straight line: inside what is found
                        continue
                    f0, f1 = before[1](i), flag(i)
                    if f0 != f1:
                        x0, x1 = before[0][i], ring[i]
                        a_, b_ = (x0, x1) if f0 else (x1, x0)
                        for _ in range(ENVELOPE_HALVINGS):
                            mid_ = (a_ + b_) / 2.0
                            a_, b_ = (mid_, b_) if shares(mid_, inside_of, s_in) else (a_, mid_)
                        found.append(a_)
            before = (ring, flag, ys_ring)
            if found:
                ys = [float(np.dot(x - centre0, e2)) for x in found]
                lo, hi = (min(ys) if lo is None else min(lo, min(ys))), (max(ys) if hi is None else max(hi, max(ys)))
            if line is b_line and _inside_line(a_line, np.asarray(st.point), s_in):  # the other's own width above the floor, where its middle is inside this timber
                up = [y for y, h in zip(ys_ring, hts) if h >= 0.0]
                if up:
                    narrowest = (max(up) - min(up)) if narrowest is None else min(narrowest, max(up) - min(up))
    if lo is None:
        lo, hi = -wide_b / 2.0, wide_b / 2.0
    up = None
    if way is not None:  # one motion with the timber's other laps: the straight slot keeps its square walls, but is cut wide enough for the timber's shadow along that motion
        up = _unit(way) if float(np.dot(way, n)) > 0.0 else -_unit(way)
    shadow = _walls(a_line, b_line, to_start, ends[mine][1] + u, reach_m, floor, n, ha - bottom_at, up, samples=False, bound=(centre0, e2, lo, hi))
    ys = [float(np.dot(np.asarray(x) - centre0, e2)) for x in shadow["plus"] + shadow["minus"]]
    if ys:  # a straight slot the other can drop into square to the floor holds its shadow along that way, which a timber leaning across the notch makes wider
        lo, hi = min(lo, min(ys)), max(hi, max(ys))
    slot = hi - lo
    mid = (hi + lo) / 2.0
    if shadow["narrowest_m"] is not None:  # the timber's own width between its side faces, at a height in the notch: what a leaning timber's projected width overstates
        narrowest = shadow["narrowest_m"] if narrowest is None else min(narrowest, shadow["narrowest_m"])
    play = max(0.0, slot - (narrowest if narrowest is not None else slot))
    centre = centre0 + mid * e2
    return {"walls": None, "fit": FIT_SLOT, "way_in": None if up is None else -up, "way_in_off_square_deg": 0.0 if up is None else math.degrees(math.acos(min(1.0, float(np.dot(up, n))))), "to_start_m": to_start, "wall_depth_m": ha - bottom_at, "reach_m": reach_m, "square_play_m": shadow["play_m"],
            "at_m":ends[mine][1] + u + mid * float(np.dot(e2, along)), "crossing_at_m": ends[mine][1] + u, "centre": centre + bottom_at * n, "crossing_centre": floor, "normal": n, "along": along, "across": across, "skew_deg": skew, "run": other,
            "through": stops is None, "stops_m": stops, "end_at_m": end_at, "half_run_m": half_run,
            "length_m": slot / max(1e-9, math.cos(math.radians(skew))), "width_m": slot, "width_at_crossing_m": wide_b, "play_m": play, "across_m": wide_a, "pass_m": pass_m, "depth_m": depth, "share": mine_share,
            "face": face, "other_below_face_m": max(0.0, ha - (c + hb)), "bottom_tilt_deg": math.degrees(math.acos(min(1.0, abs(float(np.dot(face_normals[face], n)))))), "other": b_line.id}


FIT_SLOT, FIT_CURVE = "slot", "curve"  # a lap's notch: a straight-sided slot (unstated: the default), or cut to the other timber's curve, its walls following that timber's real faces


def way_words(walls: dict) -> str:
    """How the timber a notch cut to the curve holds comes into it, in words that follow "as it": square, or slid in at an angle (along whose faces)."""
    off = walls.get("off_square_deg") or 0.0
    if off <= 0.0:
        return "drops in square to the floor"
    whose = walls.get("along_faces_of") or []
    if walls.get("one_motion"):
        return f"is slid in {off:.1f} degrees off square, the one motion that makes its laps together"
    along = (f", along {whose[0]}'s faces" if len(whose) == 1 else ", along the faces of both" if whose else ", the way that leaves least play")
    return f"is slid in {off:.1f} degrees off square{along}"


BOTH_WAYS_WORDS = "Both notches of the lap are cut for this one way in. "  # said after a way in off square


def _walls(a_line, b_line, s_mid: float, s_in: float, reach_m: float, floor, n, depth_m: float, up=None, samples: bool = True, bound=None) -> dict:
    """The walls of a notch cut to the curve in `a_line`, where `b_line` (the timber it holds) is brought in along -up (square to the floor, -n, where `up` is not given) as the two come together.
    The walls are not b_line's faces but its shadow along that way in: what of b_line stands between the floor and the face of a_line (`depth_m` above the floor),
    swept along `up`, so the timber can be slid in. Where b_line's sides lie along the way in the two are one; where they lean from it or twist across the depth
    of the notch the shadow is wider and leaves play beside it. At every ENVELOPE_STEP_M along b_line through the crossing: on each side ("plus" and "minus",
    across its run) the shadow's edge, with points up it from the floor to a_line's face at ENVELOPE_EDGE + 1 heights, in site coordinates. Every height of a station is kept
    where any of them is inside a_line, so each side is a grid: `rows` stations of ENVELOPE_EDGE + 1 points, floor first (`stations_m`: each row's place along b_line).
    `play_m`: the most the slot is wider than b_line at any height in it; `lean_deg`: the most b_line's sides lean from square to the floor there, `lean_off_way_deg` from the way in;
    `sag_m`: the most a surface laid straight between two rows of points can stand off the true wall (the step squared, times the bend, over eight).
    With `samples` false only play_m and narrowest_m are worked out (the same figures), each side giving just the edges of the stations that set them; `bound` =
    (origin, direction, lo, hi): the edges' place along direction from origin already known to be held (a station inside it cannot change them, so is not asked about)."""
    if samples:
        LAP_WORK["walls"] += 1
    out = {"plus": [], "minus": []}
    rows = []
    sag = play = lean = lean_way = 0.0
    narrowest = None
    n = np.asarray(n, dtype=float)
    u = n if up is None else np.asarray(up, dtype=float) / float(np.dot(up, n))  # one step up the way in rises one metre above the floor
    levels = [depth_m * i / ENVELOPE_EDGE for i in range(ENVELOPE_EDGE + 1)]
    grid = sorted({min(max(s_mid - reach_m + k * ENVELOPE_STEP_M, 0.0), b_line.path.length) for k in range(int(math.ceil(2.0 * reach_m / ENVELOPE_STEP_M)) + 1)})

    def height(x):
        return float(np.dot(x - floor, n))

    def clip(poly, keep):
        got = []
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            fa, fb = keep(a), keep(b)
            if fa >= 0.0:
                got.append(a)
            if (fa >= 0.0) != (fb >= 0.0):
                got.append(a + (b - a) * (fa / (fa - fb)))
        return got

    if not samples:  # from the crossing outward, so the figures are settled by the stations surely inside before those beyond are asked about (a most or least is the same in any order)
        grid = sorted(grid, key=lambda x: abs(x - s_mid))
    for s_ in grid:
        st = b_line.path.station_at(s_)
        o, t = np.asarray(st.point), np.asarray(st.tangent)
        across = np.cross(n, t)
        if np.linalg.norm(across) < 1e-9:
            continue
        across = _unit(across)
        w, d = np.asarray(st.width_axis) * b_line.width / 2.0, np.asarray(st.depth_axis) * b_line.depth / 2.0
        rect = [o - w - d, o + w - d, o + w + d, o - w + d]
        slab = clip(clip(rect, height), lambda x: depth_m - height(x))  # what of its section stands in the notch's depth
        if len(slab) < 2:
            continue
        on_floor = [x - height(x) * u for x in slab]  # each point of the slab carried down the way in to the floor
        cs = [float(np.dot(x - floor, across)) for x in on_floor]
        edges = {"plus": on_floor[int(np.argmax(cs))], "minus": on_floor[int(np.argmin(cs))]}
        got = {word: [v + h * u for h in levels] for word, v in edges.items()}
        wide_sides = abs(float(np.dot(st.width_axis, across))) >= abs(float(np.dot(st.depth_axis, across)))  # which pair of faces stands across the floor: the side faces
        side, half, along_face = (np.asarray(st.width_axis), w, d) if wide_sides else (np.asarray(st.depth_axis), d, w)
        widths = []
        for h in levels:  # between b_line's two side faces at each height in the notch where both are there (not across a corner above or below them)
            at = []
            for face in (o + half, o - half):
                dh = float(np.dot(along_face, n))
                if abs(dh) < 1e-12:
                    break
                r = (h - height(face)) / dh
                if not -1.0 - 1e-9 <= r <= 1.0 + 1e-9:
                    break
                at.append(float(np.dot(face + r * along_face - floor, across)))
            if len(at) == 2:
                widths.append(abs(at[0] - at[1]))
        tops = (0,) if up is None else (0, -1)  # swept off square, the shadow's edge leans: its top stands across from its foot, and a straight slot must hold both
        if not samples:  # only the figures are wanted: a station that cannot change one is not asked whether it is in a_line
            ys = [float(np.dot(got[word][i] - bound[0], bound[1])) for word in ("plus", "minus") for i in tops] if bound is not None else []
            if not (any(y < bound[2] or y > bound[3] for y in ys) or (widths and ((max(cs) - min(cs)) - min(widths) > play or narrowest is None or min(widths) < narrowest))):
                continue
        if not any(_inside_line(a_line, x, s_in) for xs in got.values() for x in xs):
            continue
        if samples:
            for word, xs in got.items():
                out[word].extend(xs)
            rows.append(float(s_))
        else:
            for word in ("plus", "minus"):
                out[word].extend(got[word][i] for i in tops)
            if bound is not None:
                bound = (bound[0], bound[1], min(bound[2], min(ys)), max(bound[3], max(ys)))
        if widths:
            play = max(play, (max(cs) - min(cs)) - min(widths))
            narrowest = min(widths) if narrowest is None else min(narrowest, min(widths))
        lean = max(lean, math.degrees(math.asin(min(1.0, abs(float(np.dot(side, n)))))))
        lean_way = max(lean_way, math.degrees(math.asin(min(1.0, abs(float(np.dot(side, _unit(u))))))))
        seg, tt = b_line.path._locate(s_)
        k = b_line.path.curvature(seg, min(max(tt, 1e-6), 1.0 - 1e-6))
        sag = max(sag, ENVELOPE_STEP_M ** 2 * (k / (1.0 - min(0.5, k * max(b_line.width, b_line.depth) / 2.0))) / 8.0)  # on the inside face the bend is tighter than the centre line's
    if not samples:  # the figures only: the edges of the stations that set them, and nothing of the walls' shape
        return {**out, "play_m": max(0.0, play), "narrowest_m": narrowest, "way_in": -_unit(u)}
    return {**out, "rows": len(rows), "stations_m": rows, "play_m": max(0.0, play), "narrowest_m": narrowest, "lean_deg": lean, "lean_off_way_deg": lean_way, "sag_m": sag,
            "step_m": ENVELOPE_STEP_M, "way_in": -_unit(u)}


WAY_SEARCH_LEAST_M = 1e-5  # a way in off square is chosen only where it leaves at least this much less play than square to the floor (a hundredth of a millimetre)
WAY_SEARCH_MOST_DEG = 60.0  # and never more than this off square: a choice of this tool
WAY_FACES_DEG = 0.2  # a way in within this angle of a timber's mean side faces is said to run along them
_WAY_KEPT: dict = {}


def _slabs(a_line, b_line, s_mid: float, s_in: float, reach_m: float, floor, n, depth_m: float) -> dict | None:
    """What of b_line stands in a_line's notch, station by station through the crossing, held as arrays so the play any way in leaves can be found quickly (see _play_along):
    each station's slab points (their place across b_line's run, from the floor, and their height above it), its across direction, b_line's least width between its side faces
    at any height in the notch, and the mean of its side faces' normals there. Only stations whose slab dropped square to the floor reaches into a_line are kept."""
    n = np.asarray(n, dtype=float)
    grid = sorted({min(max(s_mid - reach_m + k * ENVELOPE_STEP_M, 0.0), b_line.path.length) for k in range(int(math.ceil(2.0 * reach_m / ENVELOPE_STEP_M)) + 1)})
    levels = [depth_m * i / ENVELOPE_EDGE for i in range(ENVELOPE_EDGE + 1)]
    A, H, ACR, MINW = [], [], [], []
    sides = np.zeros(3)
    for s_ in grid:
        st = b_line.path.station_at(s_)
        o, t = np.asarray(st.point), np.asarray(st.tangent)
        across = np.cross(n, t)
        if np.linalg.norm(across) < 1e-9:
            continue
        across = _unit(across)
        w, d = np.asarray(st.width_axis) * b_line.width / 2.0, np.asarray(st.depth_axis) * b_line.depth / 2.0
        hs = lambda x: float(np.dot(x - floor, n))  # noqa: E731
        slab = []
        rect = [o - w - d, o + w - d, o + w + d, o - w + d]
        for keep in (hs, lambda x: depth_m - hs(x)):
            got = []
            for i, p in enumerate(rect):
                q = rect[(i + 1) % len(rect)]
                fp, fq = keep(p), keep(q)
                if fp >= 0.0:
                    got.append(p)
                if (fp >= 0.0) != (fq >= 0.0):
                    got.append(p + (q - p) * (fp / (fp - fq)))
            rect = got
        slab = rect
        if len(slab) < 2:
            continue
        cs = [float(np.dot(x - floor, across)) for x in slab]
        edges = [slab[int(np.argmax(cs))], slab[int(np.argmin(cs))]]
        if not any(_inside_line(a_line, v + (h - hs(v)) * n, s_in) for v in edges for h in (levels[0], levels[-1])):
            continue
        wide_sides = abs(float(np.dot(st.width_axis, across))) >= abs(float(np.dot(st.depth_axis, across)))
        side, half, along_face = (np.asarray(st.width_axis), w, d) if wide_sides else (np.asarray(st.depth_axis), d, w)
        widths = []
        for h in levels:
            at = []
            for face in (o + half, o - half):
                dh = float(np.dot(along_face, n))
                if abs(dh) < 1e-12:
                    break
                r = (h - hs(face)) / dh
                if not -1.0 - 1e-9 <= r <= 1.0 + 1e-9:
                    break
                at.append(float(np.dot(face + r * along_face - floor, across)))
            if len(at) == 2:
                widths.append(abs(at[0] - at[1]))
        if not widths:
            continue
        sides += side if float(np.dot(side, sides)) >= 0.0 else -side
        pad = slab + [slab[-1]] * (6 - len(slab))
        A.append(cs + [cs[-1]] * (6 - len(cs)))
        H.append([hs(x) for x in pad])
        ACR.append(across)
        MINW.append(min(widths))
    if not A:
        return None
    return {"a": np.asarray(A), "h": np.asarray(H), "across": np.asarray(ACR), "least": np.asarray(MINW), "faces": _unit(sides), "n": n}


def _play_along(sl: dict, up) -> float:
    """The most play a notch leaves, swept along `up` (out of the notch), from its slabs: at each station the slab's width across, carried down the way in to the floor, less b_line's least width there."""
    k = (sl["across"] @ up) / float(np.dot(up, sl["n"]))
    cs = sl["a"] - sl["h"] * k[:, None]
    return max(0.0, float(np.max(cs.max(axis=1) - cs.min(axis=1) - sl["least"])))


def _way_in(s: Structure, meeting: dict) -> dict | None:
    """The one way a lap's two timbers come together that leaves least play in its two notches, both cut to the curve: in site coordinates, pointing out of the first named
    timber's notch (the second is brought in against it). Tried: square to the floor; along the second timber's mean side faces through the first's notch, and the first's through
    the second's (each the direction in those faces nearest square); along both at once (where the two sets of faces cross); then a small search about the best. Square is kept
    unless another leaves at least WAY_SEARCH_LEAST_M less. `off_square_deg`; `along_faces_of`: the timbers whose mean side faces it runs along; `play_m` (each notch, first named first) and `square_play_m`."""
    joins = meeting.get("joins") or []
    try:
        names = [e["line"] for e in joins]
        filed = {m.id: structure.as_filed(m) for m in s.lines if m.id in names}
        key = (tuple((e["line"], round(float(e["at_m"]), 9)) for e in joins), meeting.get("cut_share"), tuple(_line_key(filed[k]) for k in sorted(filed)))
    except (KeyError, TypeError, ValueError):
        return None
    if key in _WAY_KEPT:
        return _WAY_KEPT[key]
    LAP_WORK["way"] += 1
    plain = {k: v for k, v in meeting.items() if k != "fit"}
    found = None
    sides = []
    for k, lid in enumerate(names):
        notch = lap_notch(s, plain, lid, way=ALONE)  # its geometry only: the slot cut square
        if notch is None:
            break
        sides.append(_slabs(filed[lid], filed[notch["other"]], notch["to_start_m"], notch["crossing_at_m"], notch["reach_m"], notch["crossing_centre"], notch["normal"], notch["wall_depth_m"]))
    if len(sides) == 2 and all(sl is not None for sl in sides):
        n0 = sides[0]["n"]

        def plays(way):
            return [_play_along(sides[0], way), _play_along(sides[1], -way)]

        def cost(way):
            p = plays(way)
            return max(p) + 1e-3 * sum(p)

        def lay(way):
            way = _unit(way)
            return way if float(np.dot(way, n0)) > 0.0 else -way

        tries = [n0]
        for faces in (sides[0]["faces"], sides[1]["faces"]):  # the faces of the timber each notch holds
            tries.append(lay(n0 - float(np.dot(n0, faces)) * faces))
        both = np.cross(sides[0]["faces"], sides[1]["faces"])
        if np.linalg.norm(both) > 1e-9:
            tries.append(lay(both))
        most = math.cos(math.radians(WAY_SEARCH_MOST_DEG))
        tries = [w for w in tries if float(np.dot(w, n0)) >= most]
        best = min(tries, key=cost)
        e1 = _unit(np.cross(n0, sides[0]["across"][0]))
        e2 = np.cross(n0, e1)
        step = 0.02
        while step > 1e-5:  # a pattern search about the best, in the slope of the way in across the floor
            moved = False
            for dv in (e1, -e1, e2, -e2):
                w = lay(best / float(np.dot(best, n0)) + step * dv)
                if float(np.dot(w, n0)) >= most and cost(w) < cost(best) - 1e-9:
                    best, moved = w, True
                    break
            if not moved:
                step /= 2.0
        square = plays(n0)
        if cost(n0) - cost(best) < WAY_SEARCH_LEAST_M:
            best = n0
        off = math.degrees(math.acos(min(1.0, float(np.dot(best, n0)))))
        along = [names[1 - k] for k in (0, 1) if off > 0.0 and abs(float(np.dot(best, sides[k]["faces"]))) <= math.sin(math.radians(WAY_FACES_DEG))]
        found = {"way": best, "off_square_deg": off if off >= 0.05 else 0.0, "along_faces_of": along, "play_m": plays(best), "square_play_m": square}
    if len(_WAY_KEPT) >= FACE_KEPT_MOST:
        _WAY_KEPT.pop(next(iter(_WAY_KEPT)))
    _WAY_KEPT[key] = found
    return found


_SIDES_KEPT: dict = {}


def _lap_normal(s: Structure, meeting: dict, line_id: str):
    """A lap's normal out of one timber's notch, as _lap_notch finds it (square to both centre lines, towards the other; flush, the first named is cut from the normal's side),
    without the envelope: None where the two run together or do not pass into each other."""
    try:
        ends = [(e["line"], float(e["at_m"])) for e in meeting["joins"]]
        mine = 0 if ends[0][0] == line_id else 1
        lines = {m.id: structure.as_filed(m) for m in s.lines if m.id in (ends[0][0], ends[1][0])}
        a_line, b_line = lines[ends[mine][0]], lines[ends[1 - mine][0]]
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    sa, sb = a_line.path.station_at(ends[mine][1]), b_line.path.station_at(ends[1 - mine][1])
    pa, pb, ta, tb = (np.asarray(x, dtype=float) for x in (sa.point, sb.point, sa.tangent, sb.tangent))
    cross = np.cross(ta, tb)
    if np.linalg.norm(cross) < math.sin(math.radians(M.RUNNING_DEG)):
        return None
    n = _unit(cross)
    side = float(np.dot(pb - pa, n))
    if abs(side) <= M.TOUCH_M:
        n = n if mine == 0 else -n
    elif side < 0:
        n = -n
    if _extent(sa, (a_line.width, a_line.depth), n) + _extent(sb, (b_line.width, b_line.depth), n) - float(np.dot(pb - pa, n)) <= M.TOUCH_M:
        return None
    return n


MADE_WHY = {
    "stated": "as stated",
    "shop": "not stated, so taken as the travel check takes it: in the shop, as it joins two timbers of one travel piece",
    "site": "not stated, so taken as the travel check takes it: on site, as it joins two pieces that travel apart",
}


MADE_SAID = {  # where a meeting is made, said as both things a designer means by it: where it is cut (every notch and hole is cut in the shop) and where it is put together
    "shop": "cut and put together in the shop, so its timbers travel joined",
    "site": "cut in the shop and put together on site, so its timbers travel apart",
}


def joined_piece(s: Structure, meeting_id: str) -> dict | None:
    """The piece a meeting's timbers travel in, as the structure says where its meetings are made (made_all: those put together in the shop hold their timbers together):
    {"lines", "box_m": [longest, middle, shortest] of the travel check's own box, "words"}; None where the meeting is not one of two timbers."""
    from . import travel as T

    where = made_all(s)
    m = next((x for x in s.meetings if isinstance(x, dict) and x.get("id") == meeting_id), None)
    if m is None or len(m.get("joins") or []) != 2:
        return None
    shop = {k for k, v in where.items() if v["made"] == "shop"}  # made_all's answer, read here as everywhere else
    pairs = [tuple(e["line"] for e in x["joins"]) for x in s.meetings if isinstance(x, dict) and len(x.get("joins") or []) == 2 and x.get("id") in shop]
    group = next(g for g in T._groups([x.id for x in s.lines], pairs) if m["joins"][0]["line"] in g)
    box = T._measured(s, {"lines": group}, None)["box"]
    dims = sorted((box["length_m"], box["width_m"], box["height_m"]), reverse=True)
    names = group[0] if len(group) == 1 else ", ".join(group[:-1]) + " and " + group[-1]
    return {"lines": group, "box_m": [round(x, 3) for x in dims],
            "words": f"{names} then travel as one piece, {dims[0]:.2f} by {dims[1]:.2f} by {dims[2]:.2f} m (the travel check's box)"}


def made_all(s: Structure) -> dict:
    """Where each meeting is made, by its id: the one answer every reader in the maker's files asks (made_where for one). Each {"made": "shop" or "site", "stated": bool,
    "why": words}. As the meeting states (`made`); where it does not say, as the travel check takes it: within one travel piece (travel.units), in the shop; between two, on site."""
    from . import travel as T

    units, _ = T.units(s)
    unit_of = {lid: k for k, u in enumerate(units) for lid in u["lines"]}
    out = {}
    for m in s.meetings:
        if isinstance(m, dict):
            out[m.get("id")] = made_where(s, m, unit_of)
    return out


UNCUT = "none"  # a binding stated with nothing cut ("cut": "none" on the meeting, the table's join --uncut): the two bound as they lie, by a strap or a lashing


def bound_uncut(meeting: dict) -> bool:
    """Whether a meeting is a binding stated with nothing cut: neither timber is cut for it, whatever binds them."""
    return isinstance(meeting, dict) and meeting.get("what") == "bound" and meeting.get("cut") == UNCUT and meeting.get("with") is None


def made_where(s: Structure, meeting: dict, unit_of: dict | None = None) -> dict:
    """Where one meeting is made: {"made": "shop" or "site", "stated": bool, "why": words}. `unit_of` (line id -> travel piece) where the caller has it, else worked out."""
    from . import travel as T

    stated = meeting.get("made")
    if stated in T.MADE:
        return {"made": stated, "stated": True, "why": MADE_WHY["stated"]}
    if unit_of is None:
        units, _ = T.units(s)
        unit_of = {lid: k for k, u in enumerate(units) for lid in u["lines"]}
    ends = [j.get("line") for j in meeting.get("joins") or [] if isinstance(j, dict)]
    one = len(ends) == 2 and ends[0] in unit_of and unit_of.get(ends[0]) == unit_of.get(ends[1])
    return {"made": "shop" if one else "site", "stated": False, "why": MADE_WHY["shop" if one else "site"]}


def lap_way(s: Structure, meeting: dict) -> dict | None:
    """The way a stated lap's two timbers come together, as its notches are cut: `way` (site, pointing out of the first named timber's notch, so the second comes in
    along -way and the first, coming to a standing second, along +way), `first` and `second`, the `fit`, and how far off square. A notch cut to the curve is cut for the
    way _way_in chooses; a straight slot for square to its floor (the lap's normal). None where the lap cuts no notch."""
    names = [e.get("line") for e in meeting.get("joins") or [] if isinstance(e, dict)]
    if len(names) != 2:
        return None
    n0 = _lap_normal(s, meeting, names[0])
    if n0 is None:
        return None
    if meeting.get("fit") == FIT_CURVE:
        way = _way_in(s, meeting)
        if way is not None and way["off_square_deg"] > 0.0:
            return {"way": np.asarray(way["way"]), "first": names[0], "second": names[1], "fit": FIT_CURVE, "off_square_deg": way["off_square_deg"]}
    return {"way": n0, "first": names[0], "second": names[1], "fit": meeting.get("fit") or FIT_SLOT, "off_square_deg": 0.0}


def lap_play_along(s: Structure, meeting: dict, way) -> float | None:
    """The most play a lap's two notches would leave if both were cut for the timbers to come together along `way` (site, out of the first named timber's notch):
    the measure a notch cut to the curve is chosen by. Infinite where `way` does not come out of the first's notch at all; None where the lap cuts no notch."""
    LAP_WORK["along"] += 1
    sides = _lap_sides(s, meeting)
    if sides is None:
        return None
    return _along_sides(sides, way)


def _along_sides(sides: list, way) -> float:
    """lap_play_along from a lap's two slabs already at hand."""
    way = _unit(way)
    if float(np.dot(way, sides[0]["n"])) <= 1e-6:
        return math.inf
    return max(_play_along(sides[0], way), _play_along(sides[1], -way))


def _lap_sides(s: Structure, meeting: dict) -> list | None:
    """A lap's two notches' slabs (_slabs), each cut square in its timber, first named first: kept by the lap's own key. None where the lap cuts no notch."""
    joins = meeting.get("joins") or []
    names = [e.get("line") for e in joins if isinstance(e, dict)]
    filed = {m.id: structure.as_filed(m) for m in s.lines if m.id in names}
    try:
        key = (tuple((e["line"], round(float(e["at_m"]), 9)) for e in joins), meeting.get("cut_share"), tuple(_line_key(filed[k]) for k in sorted(filed)))
    except (KeyError, TypeError, ValueError):
        return None
    if key not in _SIDES_KEPT:
        plain = {k: v for k, v in meeting.items() if k != "fit"}
        sides = []
        for lid in names:
            notch = lap_notch(s, plain, lid, way=ALONE)  # its geometry only: the slot cut square
            sides.append(None if notch is None else _slabs(filed[lid], filed[notch["other"]], notch["to_start_m"], notch["crossing_at_m"], notch["reach_m"], notch["crossing_centre"],
                                                           notch["normal"], notch["wall_depth_m"]))
        if len(_SIDES_KEPT) >= FACE_KEPT_MOST:
            _SIDES_KEPT.pop(next(iter(_SIDES_KEPT)))
        _SIDES_KEPT[key] = sides if len(sides) == 2 and all(x is not None for x in sides) else None
    return _SIDES_KEPT[key]


def _record_play(notch: dict | None) -> float | None:
    """The play a notch's record carries: its walls' where it is cut to the curve, else the straight slot's."""
    if notch is None:
        return None
    return notch["walls"]["play_m"] if notch.get("walls") is not None else notch["play_m"]


def lap_play(s: Structure, meeting: dict, way=ALONE) -> float | None:
    """The most play a lap's two notches leave as their records would carry it, both cut for `way` (ALONE: the lap's own way; or a site direction out of the first named timber's
    notch): what "loose" is judged on and what the order says. None where the lap cuts no notch, or the way cannot enter it."""
    names = [e.get("line") for e in meeting.get("joins") or [] if isinstance(e, dict)]
    if way is not ALONE and not (isinstance(way, str) and way == ALONE):
        n0 = _lap_normal(s, meeting, names[0]) if names else None
        if n0 is None or float(np.dot(_unit(way), n0)) <= 1e-6:
            return None
    got = [_record_play(lap_notch(s, meeting, lid, samples=False, way=way)) for lid in names]
    return None if len(got) != 2 or any(g is None for g in got) else max(got)


def lap_fit_m(s: Structure, meeting: dict) -> float:
    """A lap's fit, for one motion that makes it with others: PLAY_POOR_MM (this tool's own figure), or a tenth of a millimetre over what its own way leaves where that is more."""
    own = lap_play(s, meeting, ALONE)
    return PLAY_POOR_MM / 1000.0 if own is None else max(PLAY_POOR_MM / 1000.0, own + 1e-4)


_MOTION_KEPT: dict = {}


def _laps_key(s: Structure, laps: list) -> tuple | None:
    """What a set of laps' notches turn on: each lap's stated joins, cut share and fit, and both its timbers' own geometry."""
    names = sorted({e.get("line") for _, m in laps for e in m.get("joins") or [] if isinstance(e, dict)})
    filed = {m.id: structure.as_filed(m) for m in s.lines if m.id in names}
    try:
        return (tuple((mid, tuple((e["line"], round(float(e["at_m"]), 9)) for e in m["joins"]), m.get("cut_share"), m.get("fit")) for mid, m in sorted(laps, key=lambda x: x[0])),
                tuple(_line_key(filed[k]) for k in names))
    except (KeyError, TypeError, ValueError):
        return None


def one_motion(s: Structure, piece: str, laps: list, records: bool = True) -> dict:
    """The one motion in which `piece` makes several laps at once, the timbers it laps standing still: `laps` = [(meeting id, meeting)]. Chosen for the least worst play over
    each lap's fit (lap_fit_m): tried along each lap's own way and their mean, then a pattern search, measured by lap_play_along (both notches cut for that motion); then each lap's
    play as its records would carry it, cut for that motion (lap_play). Gives {motion (site), ways: {lap: the way out of its first named timber's notch}, play_m, alone_m, fit_m,
    over_m (the most any lap's play passes its fit: 0 where all are within)}. One search a set of laps and its timbers' geometry: kept, and counted in LAP_WORK["motion"].
    With `records` false (the order's search, many candidates) no notch is worked out: plays and fits are the shadow's (lap_play_along, along the motion and along each lap's
    own way), which a straight slot can only make wider; the order then asks again with records for the motions it chose."""
    laps = sorted(laps, key=lambda x: x[0])
    key = _laps_key(s, laps)
    key = None if key is None else (piece, records, key)
    if key is not None and key in _MOTION_KEPT:
        return _MOTION_KEPT[key]
    LAP_WORK["motion"] += 1
    own = {mid: lap_way(s, m) for mid, m in laps}
    if records:
        fit = {mid: lap_fit_m(s, m) for mid, m in laps}
        alone = {mid: lap_play(s, m, ALONE) for mid, m in laps}
    else:
        alone = {}
        for mid, m in laps:
            v = None if own[mid] is None else lap_play_along(s, m, own[mid]["way"])
            alone[mid] = None if v is None or math.isinf(v) else v
        fit = {mid: PLAY_POOR_MM / 1000.0 if v is None else max(PLAY_POOR_MM / 1000.0, v + 1e-4) for mid, v in alone.items()}

    def motion(w):
        return np.asarray(w["way"]) if piece == w["first"] else -np.asarray(w["way"])

    def way_of(mid, d):
        return d if piece == own[mid]["first"] else -d

    sides = {mid: _lap_sides(s, m) for mid, m in laps}  # the slabs once: the search asks along many motions

    def worst(d):
        got = []
        for mid, m in laps:
            LAP_WORK["along"] += 1
            v = None if sides[mid] is None else _along_sides(sides[mid], way_of(mid, d))
            got.append(math.inf if v is None else v - fit[mid])
        return max(got)

    ways = [motion(own[mid]) for mid, _ in laps if own[mid] is not None]
    best = None
    if len(ways) == len(laps) and ways:
        tries = ways + ([_unit(sum(ways))] if np.linalg.norm(sum(ways)) > 1e-6 else [])
        best = min(tries, key=worst)  # ties to the first: the laps in the order of their names
        north = np.asarray([0.0, 1.0, 0.0])
        e1 = _unit(np.cross(best, north if abs(float(np.dot(best, north))) < 0.9 else np.asarray([0.0, 0.0, 1.0])))
        e2 = np.cross(best, e1)
        stride = 0.05
        while stride > 1e-3 and math.isfinite(worst(best)):
            moved = False
            for dv in (e1, -e1, e2, -e2):
                c = _unit(best + stride * dv)
                if worst(c) < worst(best) - 1e-6:
                    best, moved = c, True
                    break
            if not moved:
                stride /= 2.0
    if records and best is not None and worst(best) <= 0.0:  # within every fit by the shadow: the plays as the records would carry them, cut for this motion
        play, measured = {mid: lap_play(s, m, way_of(mid, best)) for mid, m in laps}, "records"
    else:  # past a fit already by the shadow along it, which a notch cut for it can only leave wider: no record is worked out for a motion that will not be cut
        play = {mid: (None if best is None else lap_play_along(s, m, way_of(mid, best))) for mid, m in laps}
        play = {mid: (None if v is None or math.isinf(v) else v) for mid, v in play.items()}
        measured = "shadow"
    over = max((math.inf if v is None else max(0.0, v - fit[mid])) for mid, v in play.items()) if laps else 0.0
    out = {"motion": best, "ways": {mid: (None if best is None else way_of(mid, best)) for mid, _ in laps}, "play_m": play, "alone_m": alone, "fit_m": fit, "over_m": over, "measured": measured}
    if key is not None:
        if len(_MOTION_KEPT) >= FACE_KEPT_MOST:
            _MOTION_KEPT.pop(next(iter(_MOTION_KEPT)))
        _MOTION_KEPT[key] = out
    return out


def ways_in(s: Structure, together: list) -> dict:
    """The way in of every lap the order makes in one motion with others, by lap: `together` = [{piece, laps: [ids], where, motion (site, or None to be searched)}], as
    assembly.together gives it. A lap not named, or in a motion whose search leaves any lap past its fit, is cut for its own way (absent here): a record never carries a motion
    nobody chose. Each {way (out of the first named timber's notch), piece, laps, with, where, play_m, alone_m}."""
    meetings = {m.get("id"): m for m in s.meetings if isinstance(m, dict)}
    out = {}
    for g in together:
        laps = [(mid, meetings[mid]) for mid in sorted(g["laps"]) if mid in meetings]
        if len(laps) < 2:
            continue
        found = one_motion(s, g["piece"], laps)
        d = g.get("motion")
        d = found["motion"] if d is None else np.asarray(d, dtype=float)
        if d is None or found["over_m"] > 1e-9:
            continue
        with_ = sorted(e["line"] for _, m in laps for e in m["joins"] if e["line"] != g["piece"])
        for mid, m in laps:
            first = m["joins"][0]["line"]
            out[mid] = {"way": d if g["piece"] == first else -d, "piece": g["piece"], "laps": [x for x, _ in laps], "with": with_, "where": g.get("where"),
                        "play_m": found["play_m"], "alone_m": found["alone_m"]}
    return out


_CUT_KEPT: dict = {}
class _Asking(__import__("threading").local):
    """Who is asking for the order's grouping right now, in THIS thread: the page makes the model in a thread of its own while a look works out the order in another,
    and one thread's search must never refuse another's cut. A list per thread (append, pop, [-1], truth)."""

    def __init__(self):
        self.who = []

    def append(self, x):
        self.who.append(x)

    def pop(self):
        return self.who.pop()

    def __getitem__(self, k):
        return self.who[k]

    def __len__(self):
        return len(self.who)


_GROUPING = _Asking()  # the guard against asking for the cut while the order's grouping is worked out, one thread at a time
CUT_RAISES = False  # where the cut of a lap cannot be worked out (the guard, or a fault in one lap's notch): False, that lap is cut for its own way and said so, the rest made;
# True (the tests), it raises, so a circle is found where it is


class CutAsked(RuntimeError):
    """The cut of a lap asked for while the order that decides it is being worked out (a circle in the code, the tool's own fault)."""


def _state_key(s: Structure) -> tuple:
    """What the order's grouping turns on: every timber's own geometry, the meetings as stated, the stated travel and feet, and which books are read."""
    import json
    import os

    return (tuple((m.id, _line_key(structure.as_filed(m))) for m in s.lines), json.dumps(s.meetings, sort_keys=True, default=str),
            json.dumps([getattr(s, "units", None), getattr(s, "made", None), s.feet, getattr(s, "axes", None)], sort_keys=True, default=str),
            tuple(os.environ.get(v) for v in ("BOWER_TRAVEL_BOOK_DIR", "BOWER_STANDING_BOOK_DIR")))


def cut_ways(s: Structure) -> dict:
    """The way in of every lap as the order makes it (ways_in of assembly.together): the one answer the records, the send check, the model and the order read. Laps made alone are
    absent (each cut for its own way). Kept by the state it turns on; asked for while the order is itself being worked out, it refuses with a plain error naming the caller,
    as the order's search must read only plays along given motions (lap_play_along, lap_play), never the cut."""
    import sys

    if _GROUPING:
        caller = sys._getframe(1).f_code.co_name
        caller = sys._getframe(2).f_code.co_name if caller == "lap_notch" else caller
        raise CutAsked(f"The cut of a lap (pieces.cut_ways) was asked for by {caller} while the order's grouping is being worked out by {_GROUPING[-1]}: "
                           "the order's search must read plays along given motions only, never the cut it decides")
    try:
        key = _state_key(s)
    except (KeyError, TypeError, ValueError):
        key = None
    if key is not None and key in _CUT_KEPT:
        return _CUT_KEPT[key]
    from . import assembly as A

    LAP_WORK["grouping"] += 1
    _GROUPING.append("assembly.together")
    try:
        found = ways_in(s, A.together(s))
    finally:
        _GROUPING.pop()
    if key is not None:
        if len(_CUT_KEPT) >= FACE_KEPT_MOST:
            _CUT_KEPT.pop(next(iter(_CUT_KEPT)))
        _CUT_KEPT[key] = found
    return found


def together_words(mid: str, motion: dict) -> str:
    """The sentence a lap made in one motion with others carries: which timber comes onto which, that its laps are cut for that one way in, and what each is left with
    against what each cut for itself would leave."""
    laps = motion["laps"]
    mm = lambda v: "no way in" if v is None else f"{v * 1000.0:.1f}"  # noqa: E731
    names = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]  # noqa: E731
    return (f"{motion['piece']} comes onto {names(motion['with'])} in one motion ({'on the bench' if motion.get('where') == 'shop' else 'on site'}), so {names(laps)} are cut for that one way in: "
            f"{' and '.join(mm(motion['play_m'][k]) for k in laps)} mm of play, where each cut for itself would leave {' and '.join(mm(motion['alone_m'][k]) for k in laps)}. ")


ENVELOPE_STEP_M = 0.004  # both timbers' solids are looked at this often along them, through a crossing, to size the slot that holds the other
ENVELOPE_HALVINGS = 10  # and where a line along a surface goes into the shared room between two looks, its place is found to 1/2**10 of the step
ENVELOPE_EDGE = 8  # and at this many points along each side of its section
PLAY_POOR_MM = 2.0  # a straight slot that leaves more than this beside a curved timber is said to be a poor fit: a choice of this tool, not a rule from the making line


_RING_W = np.asarray([2.0 * i / ENVELOPE_EDGE - 1.0 for i in range(ENVELOPE_EDGE + 1) for _ in (0, 1)] + [sw for _ in range(1, ENVELOPE_EDGE) for sw in (-1.0, 1.0)])
_RING_D = np.asarray([sd for _ in range(ENVELOPE_EDGE + 1) for sd in (-1.0, 1.0)] + [2.0 * i / ENVELOPE_EDGE - 1.0 for i in range(1, ENVELOPE_EDGE) for _ in (0, 1)])


def _ring(st, line) -> np.ndarray:
    """Points around a line's section at a station, one to a row: its corners and ENVELOPE_EDGE steps along each side."""
    w, dp, o = np.asarray(st.width_axis) * line.width / 2.0, np.asarray(st.depth_axis) * line.depth / 2.0, np.asarray(st.point)
    return o + _RING_W[:, None] * w + _RING_D[:, None] * dp


FINE_STEP_M = 0.001  # a timber's stations are kept this far apart for asking, many times over, whether a point is inside it; between two, the frame is drawn straight (a millionth of a metre off on a 1 m bend)
_FINE_KEPT: dict = {}
_FINE_BY_OBJECT: dict = {}


class _Fine:
    """A timber's stations every FINE_STEP_M, each worked out the first time it is asked for and kept, as plain tuples."""

    def __init__(self, line):
        self.path, self.length = line.path, line.path.length
        self.n = max(1, int(math.ceil(self.length / FINE_STEP_M)))
        self.step = self.length / self.n
        self.rows = {}

    def row(self, k: int):
        if k not in self.rows:
            st = self.path.station_at(min(self.length, k * self.step))
            self.rows[k] = (tuple(st.point), tuple(st.tangent), tuple(st.width_axis), tuple(st.depth_axis))
        return self.rows[k]


def _fine(line) -> _Fine:
    """A timber's fine stations, kept by the line object while it lives (one envelope asks thousands of times) and by its own geometry across looks."""
    held = _FINE_BY_OBJECT.get(id(line))
    if held is not None and held[0] is line:
        return held[1]
    key = _line_key(line)
    if key not in _FINE_KEPT:
        if len(_FINE_KEPT) >= 64:
            _FINE_KEPT.pop(next(iter(_FINE_KEPT)))
        _FINE_KEPT[key] = _Fine(line)
    if len(_FINE_BY_OBJECT) >= 256:
        _FINE_BY_OBJECT.pop(next(iter(_FINE_BY_OBJECT)))
    _FINE_BY_OBJECT[id(line)] = (line, _FINE_KEPT[key])
    return _FINE_KEPT[key]


def _frame_at(fine: _Fine, s_: float):
    t = min(max(s_, 0.0), fine.length) / fine.step
    k = min(int(t), fine.n - 1)
    f = t - k
    a, b = fine.row(k), fine.row(k + 1)
    return tuple(tuple(p + (q - p) * f for p, q in zip(u, v)) for u, v in zip(a, b))


def _inside_line(line, x, s0: float) -> bool:
    """Whether a point is inside a line's uncut solid (its rectangle swept along it), its nearest station found from `s0` by stepping along it."""
    fine = _fine(line)
    length, step_m, last = fine.length, fine.step, fine.n - 1
    x0, x1, x2 = (float(v) for v in x)
    s_ = s0
    for _ in range(5):
        t = min(max(s_, 0.0), length) / step_m
        k = min(int(t), last)
        f = t - k
        (p, tg, _w, _d), (q, tq, _w2, _d2) = fine.row(k), fine.row(k + 1)
        px, py, pz = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f
        tx, ty, tz = tg[0] + (tq[0] - tg[0]) * f, tg[1] + (tq[1] - tg[1]) * f, tg[2] + (tq[2] - tg[2]) * f
        step = (x0 - px) * tx + (x1 - py) * ty + (x2 - pz) * tz
        s_ += step
        if abs(step) < 1e-7:
            break
    if s_ < 0.0 or s_ > length:
        return False
    pt, _t, w, dp = _frame_at(fine, s_)
    d0, d1, d2 = x0 - pt[0], x1 - pt[1], x2 - pt[2]
    return abs(d0 * w[0] + d1 * w[1] + d2 * w[2]) <= line.width / 2.0 and abs(d0 * dp[0] + d1 * dp[1] + d2 * dp[2]) <= line.depth / 2.0


def _in_frame(origin, rot, p=None, v=None) -> list:
    if p is not None:
        return [round(float(x) * 1000.0, 3) + 0.0 for x in rot @ (np.asarray(p, dtype=float) - origin)]
    return [round(float(x), 6) + 0.0 for x in rot @ np.asarray(v, dtype=float)]


def _closest_mid(pa, ta, pb, tb) -> np.ndarray:
    """The middle of the shortest join between two straight lines through pa and pb."""
    w = pa - pb
    aa, bb, ab = float(np.dot(ta, ta)), float(np.dot(tb, tb)), float(np.dot(ta, tb))
    d, e = float(np.dot(ta, w)), float(np.dot(tb, w))
    den = aa * bb - ab * ab
    if abs(den) < 1e-12:
        return (pa + pb) / 2.0
    sa, sb = (ab * e - bb * d) / den, (aa * e - ab * d) / den
    return ((pa + sa * ta) + (pb + sb * tb)) / 2.0


_OTHERS_KEPT: dict = {}
FINE_MM_M = 0.001  # a bolt layout moved to clear something is tried on whole millimetres along the stretch, as every place a note gives
BOLT_WORK = {"others": 0, "cleared": 0}  # what lies on a piece besides bolts, worked out afresh for a bolt layout to keep clear of; layouts moved off the even spread to clear something: counted, as the rest


def _bolt_others(s: Structure, meeting: dict, details: dict | None) -> dict:
    """What already lies on each of a bolted meeting's two timbers besides any meeting's bolts (notches, cable, tie and hanger holes: machine_features with bolts false),
    for its bolts to be laid clear of by the rule `clashes` judges them by: {line id: (length, features, origin, rot)}. Kept by the state, its cables, ties, containers,
    routes and the catalogue. Bolts of two meetings are not laid clear of each other here: where they meet, `clashes` says so."""
    import json

    out = {}
    try:
        key0 = (_state_key(s), json.dumps([s.cables, getattr(s, "ties", None), s.containers, s.routes, details], sort_keys=True, default=str))
    except (KeyError, TypeError, ValueError):
        key0 = None
    for e in meeting.get("joins") or []:
        line = next((m for m in s.lines if m.id == e.get("line")), None)
        if line is None:
            continue
        key = None if key0 is None else (key0, line.id)
        if key is not None and key in _OTHERS_KEPT:
            out[line.id] = _OTHERS_KEPT[key]
            continue
        BOLT_WORK["others"] += 1
        origin, rot = frame(line)
        feats = machine_features(s, line, origin, rot, details=details, cures=False, bolts=False)["features"]
        got = (structure.as_filed(line).path.length, [f for f in feats if f.get("for") != meeting.get("id")], origin, rot)
        if key is not None:
            if len(_OTHERS_KEPT) >= FACE_KEPT_MOST:
                _OTHERS_KEPT.pop(next(iter(_OTHERS_KEPT)))
            _OTHERS_KEPT[key] = got
        out[line.id] = got
    return out


def _bolts_in_way(meeting: dict, bolt: dict, axis, pts: list, ends: list, others: dict, details: dict | None) -> list:
    """What a set of bolt points, through both timbers along `axis`, comes too near on either timber, by `clashes`' own rule (the catalogue's edge, end and spacing
    distances): the names of what is in the way, none where the layout is clear. `ends` = [(line id, station, at_m)] of the meeting on each timber."""
    said = []
    for lid, st, at in ends:
        if lid not in others:
            continue
        length, feats, origin, rot = others[lid]
        here, t = np.asarray(st.point), np.asarray(st.tangent)
        holes = []
        for p in pts:
            centre = p + axis * float(np.dot(here - p, axis))  # where the bolt's line crosses this piece's middle, as machine_features lays it
            holes.append({"kind": "hole", "for": meeting.get("id"), "at_m": round(at + float(np.dot(centre - here, t)), 4), "through": "a bolt", "bolt": bolt["id"], "diameter_mm": bolt["hole_mm"],
                          "centre_mm": _in_frame(origin, rot, p=centre), "axis": _in_frame(origin, rot, v=axis)})
        for x in clashes(lid, length, feats + holes, details):
            if x["for"] == meeting.get("id") or x.get("with") == meeting.get("id"):
                other = x["with"] if x["for"] == meeting.get("id") else x["for"]
                said.append(f"{other} on {lid}" if other else f"{lid}'s end")
    return list(dict.fromkeys(said))


def bolt_holes(s: Structure, meeting: dict, details: dict | None, trying: bool = False, extend: bool | None = None) -> dict:
    """Where a stated bolted meeting's bolts go, in site coordinates, worked out the same whichever timber asks: one line each, square through both timbers.

    Crossing timbers are bolted square to both (along the common normal) within the patch the
    two share, the bolts in a row along its longer diagonal, evenly spread. Timbers that run
    together (a flank lap, a bound stretch) are bolted along the run, through both, over the
    stated length (`over_m`). Each bolt is held to the catalogue's least edge distance (to a side
    of either timber, or an end), where it gives one. Gives {"axis", "points", "edge_mm": the
    least distance found, "edge_least_mm": the book's or None, "fits", "would": what would fit,
    "why": why none are given (or None)}.
    """
    bolt = (details or {}).get("bolts", {}).get(meeting.get("with"))
    count = meeting.get("count")
    out = {"axis": None, "points": [], "edge_mm": None, "edge_least_mm": None if bolt is None else bolt.get("edge_mm"), "fits": None, "would": None, "why": None, "bolt": bolt}
    if meeting.get("with") is None or not isinstance(count, int) or isinstance(count, bool) or count < 1:
        out["why"] = "which bolt and how many are not stated (`with`, `count`)"
        return out
    if bolt is None:
        out["why"] = f"the catalogue holds no bolt {meeting.get('with')!r}" if details is not None else "there is no catalogue of hardware (book/details.json)"
        return out
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    (a_id, at_a), (b_id, at_b) = ((e["line"], float(e["at_m"])) for e in meeting["joins"])
    la, lb = lines[a_id], lines[b_id]
    sa, sb = la.path.station_at(at_a), lb.path.station_at(at_b)
    pa, pb, ta, tb = (np.asarray(x, dtype=float) for x in (sa.point, sb.point, sa.tangent, sb.tangent))
    crossing = np.linalg.norm(np.cross(ta, tb)) >= math.sin(math.radians(M.RUNNING_DEG))
    edge = bolt.get("edge_mm")
    others = _bolt_others(s, meeting, details) if edge is not None else {}
    others = {k: v for k, v in others.items() if v[1]}  # only a timber with something else on it asks a layout to keep clear
    ends_here = [(a_id, sa, at_a), (b_id, sb, at_b)]
    out["clear"] = None  # True: laid clear of everything else on both timbers; False: the wood takes them but no layout of that count is clear (in_way names what); None: nothing else to clear

    def in_way(pts_: list, b_: dict = bolt) -> list:
        return _bolts_in_way(meeting, b_, out["axis"], pts_, ends_here, others, details) if others and pts_ else []

    if crossing:
        axis = _unit(np.cross(ta, tb))
        if float(np.dot(pb - pa, axis)) < 0:
            axis = -axis
        c0 = _closest_mid(pa, ta, pb, tb)
        out["axis"] = axis
        if edge is None:
            out["fits"] = None
            out["points"] = [c0]
            return out
        fs = _crossing_face(la, lb, at_a, at_b, axis, c0)
        face, end_line, from_end, inside = fs["face"], fs["end_line"], fs["from_end"], fs["face"]["inside"]
        out["face_m"], out["end_line"] = fs["face_m"], None if end_line is None else end_line.id

        def pick(b_: dict, n: int, clear: bool = False) -> tuple[list, float]:
            """`n` places for bolt `b_` the wood takes (each kept the catalogue's edge, end and spacing distances); with `clear`, each also clear of everything else on
            both timbers by `clashes`' rule, and the set clear together. Fewer where that many do not fit."""
            e_, en_, sp_ = b_["edge_mm"] / 1000.0, b_.get("end_mm", b_["edge_mm"]) / 1000.0, b_.get("spacing_mm", 2.0 * b_["edge_mm"]) / 1000.0
            ok = inside & (face["side"] >= e_ - 1e-9) & (face["end"] >= en_ - 1e-9)
            idx = np.flatnonzero(ok)
            if clear and len(idx):
                idx = np.asarray([i for i in idx if not in_way([face["q"][i]], b_)], dtype=int)
            if not len(idx):
                return [], 0.0
            if from_end is not None:  # an end meeting: from the end inward, each as near the middle of the stretch across as it can be
                order = idx[np.lexsort((-face["side"][idx], np.round(from_end[idx] / FACE_STEP_M)))]
            else:  # a crossing in the run of both: from the middle of the patch outward
                mid = face["q"][idx].mean(axis=0)
                order = idx[np.argsort(np.linalg.norm(face["q"][idx] - mid, axis=1) - 1e-3 * face["side"][idx])]
            chosen = []
            if from_end is None and n > 1:  # in the run of both: first try a row through the middle of the room, along its longest way, evenly spaced
                q_ok = face["q"][idx]
                mid = q_ok.mean(axis=0)
                _, _, vt = np.linalg.svd(q_ok - mid, full_matrices=False)
                row = [mid + vt[0] * (sp_ + 2.0 * FACE_STEP_M) * (j - (n - 1) / 2.0) for j in range(n)]  # a grid step over the spacing each side, so the nearest looks keep it
                near = [int(idx[np.argmin(np.linalg.norm(q_ok - x, axis=1))]) for x in row]
                if all(np.linalg.norm(face["q"][i] - x) <= FACE_STEP_M for i, x in zip(near, row)) and all(np.linalg.norm(face["q"][i] - face["q"][j]) >= sp_ - 1e-9 for i in near for j in near if i != j):
                    chosen = near
            for i in ([] if chosen else order):
                q = face["q"][i]
                if all(np.linalg.norm(q - face["q"][j]) >= sp_ - 1e-9 for j in chosen):
                    chosen.append(i)
                    if len(chosen) == n:
                        break
            least = min([float(min(face["side"][i], face["end"][i])) for i in chosen] + ([min(np.linalg.norm(face["q"][i] - face["q"][j]) for i in chosen for j in chosen if i != j) / 2.0] if len(chosen) > 1 else []))
            return [face["q"][i] for i in chosen], least

        pts, least = pick(bolt, count)
        if others and len(pts) == count:  # the wood takes them: laid clear of what else is on both timbers where any layout of that count is
            if in_way(pts):
                got = pick(bolt, count, clear=True)
                if len(got[0]) == count and not in_way(got[0]):
                    pts, least = got
                    out["clear"] = True
                    BOLT_WORK["cleared"] += 1
                else:
                    out["clear"], out["in_way"] = False, in_way(pts)
                    out["clear_count"] = next((k for k in range(count - 1, 0, -1) if len(pick(bolt, k, clear=True)[0]) == k and not in_way(pick(bolt, k, clear=True)[0])), None)
            else:
                out["clear"] = True
        out["points"], out["edge_mm"] = pts, round(least * 1000.0, 1)
        out["room"] = len(pts)
        out["fits"] = len(pts) == count
        if not out["fits"]:
            smaller = sorted((b_ for b_ in details["bolts"].values() if b_.get("edge_mm") is not None and b_["hole_mm"] < bolt["hole_mm"] and len(pick(b_, count)[0]) == count), key=lambda b_: -b_["hole_mm"])
            sp = bolt.get("spacing_mm", 2.0 * edge)
            need = (bolt.get("end_mm", edge) if end_line is not None else edge) + (count - 1) * sp + edge
            # A PROMISE others lean on: "count" None means NO count of this bolt fits across this timber (not one, not any): the narrow no carries it as figures.would.count,
            # and meetings.py skips asking for fewer of that bolt on the strength of it. Held by test_making's test_a_narrow_bolt_no_whose_would_count_is_none_means_...;
            # change this meaning only after telling the meetings builder.
            out["would"] = {"count": len(pts) or None, "bolt": smaller[0]["id"] if smaller else None, "face_mm": float(math.ceil(need - 1e-6))}
            out["fails"] = _bolt_fails(face, la, lb, bolt, count)
            if out["fails"]["distance"] == "end":  # the wood is there across, but every place for a bolt is too near an end: a longer facing stretch is not the cure, a timber run on at that end is
                out["would"]["face_mm"] = None
                out["would"]["extend"] = _bolt_extend(s, meeting, details, out["fails"]) if (not trying if extend is None else extend) else None  # geometry alone: the piece's own features ask it on either pass
            most = float(face["side"][inside].max()) if inside.any() else 0.0
            if inside.any() and fs["face_m"] >= BOLT_FACE_ECHO_M and most < edge / 1000.0 - 1e-9:  # too narrow across, seen along the bolt: no longer stretch makes room
                out["would"]["face_mm"] = None
                out["would"]["across"] = _across(s, meeting, details, (la, sa), (lb, sb), axis, most, edge, trying)
        return out
    else:
        d = pb - pa
        axis = d - np.dot(d, ta) * ta
        if np.linalg.norm(axis) < 1e-6:
            out["why"] = "the two centre lines run on one another, so which way a bolt goes through both is not known"
            return out
        axis = _unit(axis)
        over = meeting.get("over_m")
        if not isinstance(over, (int, float)) or over <= 0:
            out["why"] = "how far along they are bolted is not stated (`over_m`)"
            return out
        c0 = (pa + pb) / 2.0
        row, half = _unit(ta - np.dot(ta, axis) * axis), float(over) / 2.0
        e = np.cross(axis, row)
        sides = [(e, min(_extent(sa, (la.width, la.depth), e), _extent(sb, (lb.width, lb.depth), e)))]
    out["axis"] = axis

    def lay_at(ts: list) -> tuple[list, float]:
        """Bolts at offsets `ts` along the run from the middle of the stretch: their points, and the least wood any keeps (to a side, an end, half the way to the next)."""
        ts = sorted(ts)
        pts = [c0 + row * t for t in ts]
        least = math.inf
        for p in pts:
            for u, h in sides:
                least = min(least, h - abs(float(np.dot(p - c0, u))))
            for line, st, at in ((la, sa, at_a), (lb, sb, at_b)):  # to an end of either timber
                along = at + float(np.dot(p - np.asarray(st.point), np.asarray(st.tangent)))
                least = min(least, along, line.path.length - along)
        if len(ts) > 1:
            least = min(least, min(b_ - a_ for a_, b_ in zip(ts[:-1], ts[1:])) / 2.0)  # half the spacing: to the next bolt's share of the wood
        return pts, least

    def lay(n: int) -> tuple[list, float]:
        step = 2.0 * half / n
        return lay_at([-half + step * (k + 0.5) for k in range(n)])

    def lay_clear(n: int) -> tuple[list, float] | None:
        """`n` bolts within the stated stretch, each the catalogue's edge and end distances from the wood's sides and ends and its spacing from the next, clear of everything
        else on both timbers by `clashes`' rule: as near the even spread as the places that are clear allow (each even place taken to the nearest clear millimetre after
        the last), else packed from the start of the stretch. None where no layout of that count is clear."""
        e_ = edge / 1000.0
        gap = max(2.0 * e_, bolt.get("spacing_mm", 2.0 * edge) / 1000.0)
        even, _ = lay(n)
        if lay(n)[1] >= e_ - 1e-9 and not in_way(even):
            return lay(n)
        grid = [-half + FINE_MM_M * k for k in range(int(round(2.0 * half / FINE_MM_M)) + 1)]
        ok = [t for t in grid if lay_at([t])[1] >= e_ - 1e-9 and not in_way(lay_at([t])[0])]
        step = 2.0 * half / n
        tries = []
        chosen = []
        for k in range(n):  # nearest the even spread
            want = -half + step * (k + 0.5)
            after = [t for t in ok if not chosen or t >= chosen[-1] + gap - 1e-9]
            if not after:
                break
            chosen.append(min(after, key=lambda t: (abs(t - want), t)))
        tries.append(chosen)
        packed = []
        for t in ok:  # packed from the start: finds a layout wherever one exists
            if not packed or t >= packed[-1] + gap - 1e-9:
                packed.append(t)
            if len(packed) == n:
                break
        tries.append(packed)
        for ts in tries:
            if len(ts) == n:
                pts_, least_ = lay_at(ts)
                if least_ >= e_ - 1e-9 and not in_way(pts_):
                    return pts_, least_
        return None

    pts, least = lay(count)
    if others and edge is not None and least * 1000.0 >= edge - 1e-6:  # the wood takes them: laid clear of what else is on both timbers where any layout of that count is
        got = lay_clear(count)
        if got is not None:
            if in_way(pts):
                BOLT_WORK["cleared"] += 1
            pts, least = got
            out["clear"] = True
        else:
            out["clear"], out["in_way"] = False, in_way(pts)
            out["clear_count"] = next((k for k in range(count - 1, 0, -1) if lay_clear(k) is not None), None)
    out["points"], out["edge_mm"] = pts, round(least * 1000.0, 1)
    out["fits"] = None if edge is None else least * 1000.0 >= edge - 1e-6
    if out["fits"] is False:
        fewer = next((n for n in range(count - 1, 0, -1) if lay(n)[1] * 1000.0 >= edge - 1e-6), None)
        smaller = sorted((b for b in details["bolts"].values() if b.get("edge_mm") is not None and b["edge_mm"] <= least * 1000.0 and b["hole_mm"] < bolt["hole_mm"]), key=lambda b: -b["hole_mm"])
        out["would"] = {"count": fewer, "bolt": smaller[0]["id"] if smaller else None}
    return out


BOLT_EXTEND_MOST_M = 0.3  # a timber is tried run on at most this far at one end to give a bolt its end distance: this tool's own limit on what it calls a small change
BOLT_EXTEND_STEP_M = 0.005  # and in steps this long past the first try, which is the shortfall itself
BOLT_DISTANCE_WORDS = {"end": "end distance", "edge": "edge distance", "spacing": "spacing between bolts"}
BOLT_DISTANCE_FIGURE = {"end": "end_mm", "edge": "edge_mm", "spacing": "spacing_mm"}


def _bolt_fails(face: dict, la, lb, bolt: dict, count: int) -> dict:
    """Which of the catalogue's distances leaves no room for `count` of `bolt` where two crossing timbers face each other (`face`, _facing's): {"distance": "face" (they do not
    face each other), "edge" (no place keeps the edge distance to both timbers' sides), "end" (places keep it, but none keeps the end distance), or "spacing" (some fit, not
    `count` with the spacing between them), "bolt", "figure": the catalogue's field, "wants_mm", "has_mm": the most any place keeps, and for "end", "line" and "end" ("start" or
    "end"): the timber and the end of it nearest that best place}. Figures in whole millimetres, the shortfall never rounded away (has_mm rounded down)."""
    edge = float(bolt["edge_mm"])
    end_mm = float(bolt.get("end_mm", edge))
    inside = face["inside"]
    out = {"bolt": bolt["id"]}
    if not inside.any():
        return out | {"distance": "face", "figure": None, "wants_mm": None, "has_mm": 0}
    side_ok = inside & (face["side"] >= edge / 1000.0 - 1e-9)
    if not side_ok.any():
        return out | {"distance": "edge", "figure": "edge_mm", "wants_mm": edge, "has_mm": math.floor(float(face["side"][inside].max()) * 1000.0 + 1e-6)}
    if not (side_ok & (face["end"] >= end_mm / 1000.0 - 1e-9)).any():
        idx = np.flatnonzero(side_ok)
        i = int(idx[np.argmax(face["end"][idx])])
        ends = [min(float(face["s"][k][i]), line.path.length - float(face["s"][k][i])) for k, line in enumerate((la, lb))]
        k = 0 if ends[0] <= ends[1] else 1
        line = (la, lb)[k]
        return out | {"distance": "end", "figure": "end_mm", "wants_mm": end_mm, "has_mm": math.floor(float(face["end"][i]) * 1000.0 + 1e-6), "line": line.id,
                      "end": "start" if float(face["s"][k][i]) < line.path.length / 2.0 else "end"}
    return out | {"distance": "spacing", "figure": "spacing_mm", "wants_mm": float(bolt.get("spacing_mm", 2.0 * edge)), "has_mm": None, "count": count}


def _bolt_extend(s: Structure, meeting: dict, details: dict, fails: dict) -> dict | None:
    """The least run-on of the timber whose end leaves a bolt short of its end distance (`fails`, _bolt_fails' "end") that makes room for the meeting's bolts as stated, tried on a
    copy as the table's `extend` makes it (everything stated along the timber kept in its place): {"line", "end", "by_mm"}, or None where none up to BOLT_EXTEND_MOST_M does."""
    at_start = fails["end"] == "start"
    first = max(0.001, (fails["wants_mm"] - fails["has_mm"] + 1.0) / 1000.0)
    k = 0
    while True:
        by = math.ceil((first + BOLT_EXTEND_STEP_M * k) * 1000.0 - 1e-6) / 1000.0
        if by > BOLT_EXTEND_MOST_M + 1e-9:
            return None
        BOLT_WORK["extend"] = BOLT_WORK.get("extend", 0) + 1
        s2, _, fallen = M._extended(s, fails["line"], at_start, by)
        m2 = next((x for x in s2.meetings if isinstance(x, dict) and x.get("id") == meeting.get("id")), None)
        if m2 is not None and not fallen:
            h = bolt_holes(s2, m2, details, trying=True)
            if h["fits"] and h.get("clear") is not False:
                return {"line": fails["line"], "end": fails["end"], "by_mm": round(by * 1000.0)}
        k += 1


def _across(s: Structure, meeting: dict, details: dict, a, b, axis, most: float, edge_mm: float, trying: bool) -> dict:
    """Where a bolt has too little wood to each side, seen along it: each timber too narrow that way (narrowest first) and how wide it is so, what the bolt has
    and wants, and the sections of those timbers that would take the bolts as stated, tried, each first as wide as the bolt's two edge distances, then widened together 5 mm at a time
    (`widen`: [{"line", "section_mm"}], None where none up to twice their size does, or where this is itself a try)."""
    import copy
    from dataclasses import replace

    sides = []
    for line, st in (a, b):
        n = _unit(np.cross(axis, np.asarray(st.tangent)))
        h = _extent(st, (line.width, line.depth), n)
        dim = "width" if abs(float(np.dot(n, st.width_axis))) >= abs(float(np.dot(n, st.depth_axis))) else "depth"
        sides.append((h, line, dim))
    sides.sort(key=lambda t: t[0])
    narrow = [t for t in sides if t[0] < edge_mm / 1000.0 - 1e-9] or sides[:1]
    out = {"line": narrow[0][1].id, "dim": narrow[0][2], "band_mm": round(2000.0 * narrow[0][0], 0), "has_mm": round(most * 1000.0, 0), "wants_mm": edge_mm,
           "narrow": [{"line": line.id, "dim": dim, "band_mm": round(2000.0 * h, 0)} for h, line, dim in narrow], "widen": None}
    if trying:
        return out
    now = {line.id: round((line.width if dim == "width" else line.depth) * 1000.0) for _, line, dim in narrow}
    for k in range(1, int(max(now.values()) / 5) + 1):
        size = {lid: max(int(math.ceil(mm / 5.0) * 5) + 5, int(math.ceil(2.0 * edge_mm / 5.0) * 5)) + 5 * (k - 1) for lid, mm in now.items()}  # from wide enough for one bolt's two sides
        if any(size[lid] > 2 * now[lid] for lid in now):
            break
        dims = {line.id: dim for _, line, dim in narrow}
        s2 = copy.copy(s)
        s2.lines = [replace(m, **{dims[m.id]: size[m.id] / 1000.0}) if m.id in size else m for m in s.lines]
        if bolt_holes(s2, meeting, details, trying=True)["fits"]:
            out["widen"] = [{"line": line.id, "section_mm": [size[line.id], round(line.depth * 1000.0)] if dim == "width" else [round(line.width * 1000.0), size[line.id]]}
                            for _, line, dim in narrow]
            break
    return out


SOIL_WET_KG_PER_L = 1.6  # how heavy a container's soil is when wet, kg a litre: this tool's own guess, until a figure is given
CHANNEL_CLEAR_MM = 2.0  # a channel is cut this much wider and deeper than the pipe each way: this tool's own guess
CHANNEL_SHARE_GUESS = 0.10  # a channel taking more of the section than this is said to be the engineer's to judge: this tool's own guess
CLIP_EVERY_M = 0.5  # a clipped route is held this often where the catalogue gives no clip: this tool's own guess
BORE_DRILLED_M = 0.6  # a bore longer than this, or down a curved piece, is not a drill's work: this tool's own guess
FACES_NEAR = {"width+": ("depth+", "depth-", "width-"), "width-": ("depth+", "depth-", "width+"), "depth+": ("width+", "width-", "depth-"), "depth-": ("width+", "width-", "depth+")}  # the faces beside first, then the one opposite


def tie_fixing(tie: dict):
    """What a tie is fixed to its block with, as the catalogue names it: its `with` (the table's key), or `fixing` as first written; None where not stated."""
    return tie.get("with") or tie.get("fixing") or None


def fixing_end_m(details: dict | None, fixing: str | None) -> float | None:
    """How far a fixing's hole is kept from an end of its timber, m, by the rule the clash check uses: the catalogue's end_mm (else its edge_mm) where it gives one,
    else FIXING_EDGE_D diameters of its hole (this tool's own figure); None where the catalogue does not hold it. The table's `string` with no --to stops a cable short by this."""
    entry = ((details or {}).get("fixings") or {}).get(fixing) if fixing else None
    if entry is None:
        return None
    if entry.get("edge_mm") is not None:
        return entry.get("end_mm", entry["edge_mm"]) / 1000.0
    return FIXING_EDGE_D * entry["hole_mm"] / 1000.0


def _face_out(st, side):
    which, sign = structure.SIDES[side]
    return np.asarray(tuple(sign * x for x in (st.depth_axis if which == "depth" else st.width_axis)), dtype=float)


def _hanger(c: dict, filed, size, origin, rot, details) -> dict:
    """A container's hanger as a feature of its timber: where, on which face, the weight it carries (its soil wet, a guess), and the catalogue's hanger that carries it, with the holes it asks."""
    on = c["on"]
    at = min(max(float(on["at_m"]), 0.0), filed.path.length)
    st = filed.path.station_at(at)
    side = on.get("side")
    mass = float(c["volume_l"]) * SOIL_WET_KG_PER_L if isinstance(c.get("volume_l"), (int, float)) else None
    hangers = sorted(((details or {}).get("hangers") or {}).values(), key=lambda h: h["holds_kg"])
    entry = next((h for h in hangers if mass is not None and h["holds_kg"] >= mass), None)
    f = {"kind": "hanger", "for": c.get("id"), "at_m": round(at, 4), "face": side if side in structure.SIDES else None, "volume_l": c.get("volume_l"),
         "mass_kg": None if mass is None else round(mass, 1), "hanger": None if entry is None else entry["id"], "centre_mm": _in_frame(origin, rot, p=st.point),
         "entry_mm": None, "axis": None, "diameter_mm": None, "depth_mm": None, "goes_through": None,
         "stated": ["where it hangs"], "not_stated": [], "guess": f"its soil wet at {SOIL_WET_KG_PER_L:g} kg a litre, this tool's own guess"}
    if side in structure.SIDES:
        out = _face_out(st, side)
        f.update(entry_mm=_in_frame(origin, rot, p=np.asarray(st.point) + out * _extent(st, size, out)), axis=_in_frame(origin, rot, v=-out))
        f["stated"].append("the face it hangs on")
    else:
        f["not_stated"].append("the face it hangs on (`side`)")
    if entry is not None:
        hole = (entry.get("holes") or [{}])[0]
        f.update(what=entry["what"], holds_kg=entry["holds_kg"], diameter_mm=hole.get("hole_mm"), goes_through=hole.get("through"), holes=hole.get("count", 1),
                 depth_mm=hole.get("depth_mm") if hole.get("through") is False else (round(2000.0 * _extent(st, size, _face_out(st, side)), 1) if side in structure.SIDES else None))
        f["stated"].append(f"hanger {entry['id']}, made to carry {entry['holds_kg']:g} kg")
    elif mass is None:
        f["not_stated"].append("how much it holds (`volume_l`), so what it weighs")
    else:
        f["not_stated"].append(f"a hanger made to carry {mass:.0f} kg (the catalogue holds " + ("none" if not hangers else f"none above {hangers[-1]['holds_kg']:g} kg") + ")")
    return f


def _stretch(r: dict, k: int, leg: dict, filed, size, origin, rot, details) -> list:
    """A route's stretch along this timber as features: a channel (a groove down a face, the pipe's width and depth and a clearance), a bore (a hole along the middle), or clips on a face every so often."""
    length = filed.path.length
    a = 0.0 if leg.get("from_m") is None else min(max(float(leg["from_m"]), 0.0), length)
    b = length if leg.get("to_m") is None else min(max(float(leg["to_m"]), 0.0), length)
    lo, hi = min(a, b), max(a, b)
    d = float(r["diameter_mm"]) if isinstance(r.get("diameter_mm"), (int, float)) else None
    as_, face = leg.get("as"), leg.get("face")
    base = {"for": r.get("id"), "stretch": k, "what": r.get("what"), "from_m": round(lo, 4), "to_m": round(hi, 4), "at_m": round((lo + hi) / 2.0, 4),
            "length_mm": round((hi - lo) * 1000.0, 1), "face": face if face in structure.SIDES else None, "diameter_mm": d, "not_stated": []}
    if d is None:
        base["not_stated"].append("the pipe's diameter (`diameter_mm` on the route)")
    if as_ == "channel":
        w = None if d is None else d + 2.0 * CHANNEL_CLEAR_MM
        f = dict(base, kind="channel", width_mm=w, depth_mm=w, share=None, guess=f"{CHANNEL_CLEAR_MM:g} mm clear of the pipe each way, this tool's own guess")
        if face not in structure.SIDES:
            f["not_stated"].append("the face it runs down (`face`)")
        if w is not None:
            f["share"] = round((w / 1000.0) ** 2 / (size[0] * size[1]), 4)
        return [f]
    if as_ == "bore":
        curve = max(abs(float(np.degrees(np.arccos(np.clip(np.dot(filed.path.station_at(lo).tangent, filed.path.station_at(hi).tangent), -1.0, 1.0))))), 0.0)
        return [dict(base, kind="bore", turns_deg=round(curve, 1), drilled=(hi - lo) <= BORE_DRILLED_M and curve < 1.0,
                     hole_mm=None if d is None else d + 2.0 * CHANNEL_CLEAR_MM)]
    clip = next(iter(sorted(((details or {}).get("clips") or {}).values(), key=lambda c: c["id"])), None)
    every = float(clip["every_m"]) if clip else CLIP_EVERY_M
    n = max(2, int(math.ceil((hi - lo) / every)) + 1)
    return [dict(base, kind="clip", clip=None if clip is None else clip["id"], every_m=every, points_m=[round(lo + (hi - lo) * j / (n - 1), 4) for j in range(n)],
                 guess=None if clip else f"every {CLIP_EVERY_M:g} m, this tool's own guess")]


def _crosses_face(f: dict, filed, rot, face: str) -> bool:
    """Whether a hole (a bolt's, a fixing's, a tie's or a hanger's) comes out through a face, so a groove down that face runs into it."""
    if f.get("axis") is None:
        return False
    st = filed.path.station_at(min(max(float(f["at_m"]), 0.0), filed.path.length))
    n = rot @ _face_out(st, face)
    along = abs(float(np.dot(_unit_v(f["axis"]), _unit_v(n))))
    if along < 0.5:
        return False
    if f.get("goes_through") or f.get("through") == "a bolt":
        return True
    entry = f.get("face") or f.get("face_in")
    return entry == face


def _route_in_way(f: dict, feats: list, filed, rot, face) -> list:
    """What a channel down `face`, or a bore, would run into on this piece: a notch cut in that face (a lap's face: a channel across it is a no), and every hole that comes out through it (a bore: every hole through the middle)."""
    out = []
    lo, hi = f["from_m"], f["to_m"]
    for g in feats:
        if g is f or g.get("for") == f["for"]:
            continue
        if g["kind"] == "notch":
            a, b = g["at_m"] - g["length_mm"] / 2000.0, g["at_m"] + g["length_mm"] / 2000.0
            if min(b, hi) - max(a, lo) > 1e-6 and (f["kind"] == "bore" and g.get("depth_mm") is not None or g.get("face") == face):
                out.append((g, "notch"))
        elif g["kind"] in ("hole", "tie", "hanger") and g.get("axis") is not None:
            r = (g.get("diameter_mm") or 0.0) / 2000.0 + (f.get("width_mm") or f.get("hole_mm") or 0.0) / 2000.0
            if not (lo - r <= g["at_m"] <= hi + r):
                continue
            if f["kind"] == "bore" and (g.get("goes_through") or g.get("through") == "a bolt"):
                out.append((g, "hole"))
            elif f["kind"] == "channel" and _crosses_face(g, filed, rot, face):
                out.append((g, "hole"))
    return out


def route_faults(lid: str, filed, size, origin, rot, feats: list, cures: bool = True) -> list:
    """A channel or bore against every notch, hole and bolt on its piece: each a no, with the nearest face that clears, tried; a channel across a lap's face is a no;
    how much of the section a channel takes, a cost the engineer is to judge above CHANNEL_SHARE_GUESS; a bore that is not a drill's work, the maker's to say how.
    With `cures` false no other face is tried: the no says what it runs into and nothing of a face that clears ("clear" None, "cures_tried" False)."""
    out = []
    for f in feats:
        if f["kind"] not in ("channel", "bore"):
            continue
        face = f.get("face")
        if f["kind"] == "channel" and face is None:
            continue
        hits = _route_in_way(f, feats, filed, rot, face)
        if hits:
            clear = None if not cures else next((x for x in (FACES_NEAR.get(face) or ("width+", "width-", "depth+", "depth-")) if not _route_in_way(dict(f, kind="channel", face=x, width_mm=f.get("width_mm") or f.get("hole_mm")), feats, filed, rot, x)), None)
            names = ", ".join(dict.fromkeys(f"the {g['kind']} for {g['for']} at {g['at_m']:.3f} m" for g, _ in hits))
            lap = any(why == "notch" for _, why in hits)
            out.append({"for": f["for"], "with": hits[0][0]["for"], "says": "no", "route": f["for"], "stretch": f["stretch"], "piece": lid, "clear": clear,
                        "short": SHORT["lap_face"] if f["kind"] == "channel" and lap else SHORT["route_hole"],
                        "text": f"{f['for']} on {lid} ({f['from_m']:.2f} to {f['to_m']:.2f} m, a {f['kind']}" + (f" down its {face} face" if f["kind"] == "channel" else " along its middle") + f") runs into {names}"
                        + (": a channel across a lap's face leaves the lap no face to bear on" if f["kind"] == "channel" and lap else "")
                        + (f"; down its {clear} face it clears them, tried" if clear else "; no face of it clears them" if cures else "")} | ({} if cures else {"cures_tried": False}))
        if f["kind"] == "channel" and f.get("share") is not None and f["share"] > CHANNEL_SHARE_GUESS:
            out.append({"for": f["for"], "says": "costs", "route": f["for"], "stretch": f["stretch"], "piece": lid, "waits_on": "engineer", "short": SHORT["channel_share"],
                        "text": f"{f['for']}'s channel down {lid} takes {f['share'] * 100.0:.0f}% of its section ({f['width_mm']:g} mm square in {size[0] * 1000.0:.0f} x {size[1] * 1000.0:.0f} mm), more than {CHANNEL_SHARE_GUESS * 100.0:.0f}% (this tool's own guess): whether the timber still carries what it must is the engineer's to judge"})
        if f["kind"] == "bore" and not f.get("drilled"):
            out.append({"for": f["for"], "says": "unknown", "route": f["for"], "stretch": f["stretch"], "piece": lid, "waits_on": "maker", "short": SHORT["bore"],
                        "text": f"{f['for']} runs as a bore {f['length_mm'] / 1000.0:.2f} m along {lid}" + (f", which turns {f['turns_deg']:g} degrees on the way" if f["turns_deg"] >= 1.0 else "")
                        + ": a long bore down a glulam is not a drill's work. How to make it, perhaps a groove in a lamella before it is glued, is the maker's to say"})
    return out


FIXING_EDGE_D = 4.0  # a fixing's hole whose catalogue entry gives no edge distance is kept this many diameters from an edge, an end or another hole: this tool's own figure


def _keeps(f: dict, details: dict | None) -> dict | None:
    """How far a hole asks to be kept from a side or notch ("edge"), an end ("end") and another hole ("spacing"), m; None for a hole with no place on the piece."""
    if f["kind"] not in ("hole", "tie", "hanger") or f.get("centre_mm") is None or (f["kind"] == "hanger" and not f.get("diameter_mm")):  # a hanger whose holes are not known asks nothing yet
        return None
    if f.get("through") == "a bolt":
        b = ((details or {}).get("bolts") or {}).get(f.get("bolt")) or {}
        if b.get("edge_mm") is None:
            return None
        return {"edge": b["edge_mm"] / 1000.0, "end": b.get("end_mm", b["edge_mm"]) / 1000.0, "spacing": b.get("spacing_mm", 2.0 * b["edge_mm"]) / 1000.0, "why": f"the catalogue's {b['id']}"}
    entry = ((details or {}).get("fixings") or {}).get(f.get("fixing")) or {}
    if entry.get("edge_mm") is not None:
        e = entry["edge_mm"] / 1000.0
        return {"edge": e, "end": entry.get("end_mm", entry["edge_mm"]) / 1000.0, "spacing": entry.get("spacing_mm", 2.0 * entry["edge_mm"]) / 1000.0, "why": f"the catalogue's {entry['id']}"}
    if f.get("diameter_mm") is None:  # its size not stated: only a place inside another feature is in the way
        return {"edge": 0.0, "end": 0.0, "spacing": 0.0, "why": "its size not stated, so only being inside counts"}
    e = FIXING_EDGE_D * f["diameter_mm"] / 1000.0
    return {"edge": e, "end": e, "spacing": e, "why": f"{FIXING_EDGE_D:g} diameters, this tool's own figure"}


SHORT = {  # the kind of each trouble the maker's check finds, in plain words: the same for every note of that kind
    "end": "a hole too near a timber's end",
    "inside": "a hole inside a notch",
    "near_notch": "a hole too near a notch",
    "holes": "two holes too near each other",
    "notches": "two notches overlapping",
    "loose": "a curve leaves its slot loose",
    "curve_fit": "a notch cut to the curve",
    "no_face": "bolted with nothing to bolt through",
    "short_face": "too short an overlap for its bolts",
    "bolt_end": "a bolt too near a timber's end",
    "edge": "bolts too near an edge or each other",
    "narrow": "a timber too narrow for its bolts",
    "lap_face": "a channel across a lap's face",
    "route_hole": "a route running into a hole or notch",
    "channel_share": "a channel taking much of the section",
    "bore": "a long bore that is not a drill's work",
    "cut_unknown": "a notch this tool could not work out",
    "drilled": "a hole far off square or long",
}
HOLE_SQUARE_SAY_DEG = 5.0  # a hole more than this off square to the face it enters by is said to be skew: a few degrees, this tool's own figure
HOLE_LONG_SAY_MM = 1.0  # and one this much longer than the timber is deep across that face is said to be long: this tool's own figure, a millimetre for rounding
DRILL_FIGURES = ("drill.most_off_square_deg", "drill.longest_mm")  # what the making book would hold for a drill: how far off square it may enter, and its longest reach


def _drilled_said(f: dict, line, book) -> dict | None:
    """Whether a hole (or a tie's hole) is skew (more than HOLE_SQUARE_SAY_DEG off square to its face) or long (more than the timber is deep across that face), and what is
    said of it: {"says", "text" (from the verb on, without the timber and hole), "figures"}; None where it is neither. Judged by the making book's drill figures where it holds
    them; where it does not, an unknown naming each figure it lacks, by the name the book would hold it under."""
    if f.get("kind") not in ("hole", "tie"):
        return None
    deg = f.get("from_square_deg")
    face = f.get("face")
    long_mm = f.get("depth_mm") if f.get("goes_through") or f.get("threaded") else None
    across = None if not isinstance(face, str) else (line.width if face.startswith("width") else line.depth) * 1000.0
    skew = isinstance(deg, (int, float)) and deg > HOLE_SQUARE_SAY_DEG
    long_ = isinstance(long_mm, (int, float)) and across is not None and long_mm > across + HOLE_LONG_SAY_MM
    if not skew and not long_:
        return None
    book = book() if callable(book) else book  # read only where a hole is skew or long
    held = {k: (book.value(k) if book is not None and k in book else None) for k in DRILL_FIGURES}
    what = []
    if skew:
        what.append(f"is drilled {deg:.0f} degrees off square to its {face} face")
    if long_:
        what.append(f"runs {long_mm:.0f} mm through wood {across:.0f} mm deep, longer than the timber is deep")
    figures = {"off_square_deg": deg if skew else None, "length_mm": long_mm if long_ else None, "deep_mm": round(across, 1) if long_ else None, "book": {k: v for k, v in held.items() if v is not None}}
    past = ([f"more than the {held[DRILL_FIGURES[0]]:g} degrees off square the making book allows a drill"] if skew and held[DRILL_FIGURES[0]] is not None and deg > held[DRILL_FIGURES[0]] else []) + \
           ([f"longer than a drill's {held[DRILL_FIGURES[1]]:g} mm reach in the making book"] if long_mm is not None and held[DRILL_FIGURES[1]] is not None and long_mm > held[DRILL_FIGURES[1]] else [])
    if past:
        return {"says": "no", "text": " and ".join(what) + ": " + " and ".join(past) + ".", "figures": figures, "missing": []}
    lacking = [k for k, v in held.items() if v is None]  # a skew hole is a long one too: both are named where the book lacks them
    if not lacking:
        return None  # within what the book allows a drill
    names = {DRILL_FIGURES[0]: f"how far off square a hole may be drilled ({DRILL_FIGURES[0]})", DRILL_FIGURES[1]: f"a drill's longest reach ({DRILL_FIGURES[1]})"}
    return {"says": "unknown", "figures": figures, "missing": lacking,  # the making book's figures it lacks, by name: a field, never read off the words
            "text": " and ".join(what) + ": the making book holds no figure for " + " or for ".join(names[k] for k in lacking)
                    + f", so whether a drill can make it is the maker's to say (a hole more than {HOLE_SQUARE_SAY_DEG:g} degrees off square is said to be skew: this tool's own figure)."}
BOLT_FACE_ECHO_M = 0.02  # under this the meetings check says a bolted meeting has nothing to bolt through (its BOLT_FACE_LEAST_M): the fact is its own
PARALLEL_COS = 0.1  # a hole whose axis is within this cosine of square to a notch's floor runs beside the floor, not into it


def _beside_floor(h: dict, f: dict, edge: float) -> bool:
    """Whether a hole runs beside a notch's floor, below it by its edge distance at least, so the two do not meet wherever they are along the piece:
    a hole whose axis lies along the floor (entering by another pair of faces), its centre line far enough into the wood beneath."""
    if h.get("axis") is None or h.get("centre_mm") is None or f.get("normal") is None or f.get("bottom_centre_mm") is None:
        return False
    n = np.asarray(f["normal"], dtype=float)
    if abs(float(np.dot(_unit_v(h["axis"]), _unit_v(n)))) > PARALLEL_COS:
        return False
    below = -float(np.dot(np.asarray(h["centre_mm"], dtype=float) - np.asarray(f["bottom_centre_mm"], dtype=float), _unit_v(n))) / 1000.0
    radius = (h.get("diameter_mm") or 0.0) / 2000.0
    return below - radius >= edge - 1e-6


def _unit_v(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    return v / max(1e-12, float(np.linalg.norm(v)))


def _mm_up(m: float) -> float:
    """A distance in metres rounded up to the whole millimetre: a move said in whole millimetres that is enough, never one short of it."""
    return math.ceil(m * 1000.0 - 1e-6) / 1000.0


def clashes(lid: str, length: float, feats: list, details: dict | None) -> list:
    """Features of one piece that are in each other's way, or too near its ends: a hole inside or within its edge distance of a notch,
    within its spacing of another hole or its end distance of an end; two notches overlapping. Each a no, naming both and how far to move one."""
    out = []

    def name(f):
        return f"the {f['kind']} for {f['for']} at {f['at_m']:.3f} m"

    def say(a, b_words, gap, need, b_for=None, end=False, b_at=None, short=None):
        move = _mm_up(need - gap)  # rounded up: the figure said, moved by, clears
        away = (1.0 if a["at_m"] < length / 2.0 else -1.0) if end else (1.0 if b_at is None or a["at_m"] >= b_at else -1.0)
        out.append({"for": a["for"], "with": b_for, "says": "no", "clash": True, "move_mm": round(move * 1000.0, 0), "piece": lid, "at_m": a["at_m"], "away": away, **({"threaded": True} if a.get("threaded") else {}),
                    "short": short or (SHORT["end"] if end else SHORT["inside"] if gap < 0 else SHORT["near_notch"]),
                    "text": f"{lid}: {name(a)} " + (f"is inside {b_words}" if gap < 0 else f"is {gap * 1000.0:.0f} mm from {b_words}") + f", where {need * 1000.0:.0f} mm is asked ({keeps[id(a)]['why']}): "
                    + (f"move it {move * 1000.0:.0f} mm in from the end" if end else f"move one {move * 1000.0:.0f} mm along {lid}")})

    notches = [(f, f["at_m"] - f["length_mm"] / 2000.0, f["at_m"] + f["length_mm"] / 2000.0) for f in feats if f["kind"] == "notch"]
    holes = [f for f in feats if _keeps(f, details) is not None]
    keeps = {id(f): _keeps(f, details) for f in holes}
    for i, h in enumerate(holes):
        k = keeps[id(h)]
        for f, a, b in notches:
            if f["for"] == h["for"]:
                continue
            gap = (a - h["at_m"]) if h["at_m"] < a else (h["at_m"] - b) if h["at_m"] > b else -min(h["at_m"] - a, b - h["at_m"])
            if gap < k["edge"] - 1e-6 and not _beside_floor(h, f, k["edge"]):
                say(h, f"{name(f)} ({a:.3f} to {b:.3f} m)", gap, k["edge"], f["for"], b_at=f["at_m"])
        for h2 in holes[i + 1:]:
            if h2["for"] == h["for"]:
                continue
            need = max(k["spacing"], keeps[id(h2)]["spacing"])
            gap = abs(h2["at_m"] - h["at_m"])
            if gap < need - 1e-6:
                say(h, name(h2), gap, need, h2["for"], b_at=h2["at_m"], short=SHORT["holes"])
        to_end = max(0.0, min(h["at_m"], length - h["at_m"]))  # at_m is rounded to 0.1 mm
        if to_end < k["end"] - 1e-6:
            say(h, "its start" if h["at_m"] < length / 2.0 else "its end", to_end, k["end"], end=True)
    for i, (f, a, b) in enumerate(notches):
        for g, a2, b2 in notches[i + 1:]:
            over = min(b, b2) - max(a, a2)
            if over > 1e-6:
                out.append({"for": f["for"], "with": g["for"], "says": "no", "clash": True, "move_mm": round(_mm_up(over) * 1000.0, 0), "piece": lid, "at_m": f["at_m"], "away": -1.0, "short": SHORT["notches"],
                            "text": f"{lid}: {name(f)} ({a:.3f} to {b:.3f} m) and {name(g)} ({a2:.3f} to {b2:.3f} m) overlap by {_mm_up(over) * 1000.0:.0f} mm: move one {_mm_up(over) * 1000.0:.0f} mm along {lid}"})
    return out


def clear_place(lid: str, length: float, feats: list, details: dict | None, hole: dict, lo: float = 0.0, hi: float | None = None, step: float = 0.001) -> float | None:
    """The nearest place along a piece, within [lo, hi], where one of its holes clears every other feature and the ends by the same rule as `clashes`; None where there is none.
    The places tried are whole millimetres along the piece, each tried as that figure: what is returned, printed to the millimetre and put back, passes the same rule."""
    hi = length if hi is None else hi
    at0 = hole["at_m"]
    rest = [f for f in feats if f is not hole]

    def clear(x: float) -> bool:
        moved = dict(hole, at_m=x)
        return not any((f.get("for") == hole["for"] and abs(f.get("at_m", -9) - moved["at_m"]) < 1e-9) or f.get("with") == hole["for"]
                       for f in clashes(lid, length, rest + [moved], details))

    first, last = int(math.ceil(lo / step - 1e-6)), int(math.floor(hi / step + 1e-6))
    for k in sorted(range(first, last + 1), key=lambda k: (abs(k * step - at0), k)):
        x = round(k * step, 3)
        if clear(x):
            return x
    return None


def ties_of(s: Structure) -> list:
    """The ties a structure states (`ties` in structure.json): each a timber held at a station to a point of a block beside it.
    Read from the structure's own field where it has one, else from what it carries through unread."""
    own = getattr(s, "ties", None)
    if isinstance(own, list):
        return [t for t in own if isinstance(t, dict)]
    kept = getattr(s, "kept", None)
    top = kept.get("top") if isinstance(kept, dict) else None
    ties = top.get("ties") if isinstance(top, dict) else None
    return [t for t in ties if isinstance(t, dict)] if isinstance(ties, list) else []


def tie_geometry(line, tie: dict) -> dict | None:
    """Where a tie leaves its timber for its block, in site coordinates: the station, the way out to the block's point ("out"), the face it
    leaves by and its angle from square to that face, the point on that face, and the length from the face to the block. None where it cannot be placed."""
    point, at = tie.get("point"), tie.get("at_m")
    if not (isinstance(point, (list, tuple)) and len(point) == 3 and isinstance(at, (int, float)) and not isinstance(at, bool)):
        return None
    filed = structure.as_filed(line)
    if not 0.0 <= float(at) <= filed.path.length:
        return None
    st = filed.path.station_at(float(at))
    d = np.asarray(point, dtype=float) - np.asarray(st.point)
    if np.linalg.norm(d) < 1e-6:
        return None
    out = _unit(d)
    faces = {"width+": np.asarray(st.width_axis), "width-": -np.asarray(st.width_axis), "depth+": np.asarray(st.depth_axis), "depth-": -np.asarray(st.depth_axis)}
    face = max(faces, key=lambda f: float(np.dot(faces[f], out)))
    chord = min(line.width / 2.0 / max(1e-9, abs(float(np.dot(out, st.width_axis)))), line.depth / 2.0 / max(1e-9, abs(float(np.dot(out, st.depth_axis)))))
    return {"station": st, "out": out, "face": face, "from_square_deg": math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(faces[face], out)))))),
            "entry": np.asarray(st.point) + out * chord, "through_m": 2.0 * chord, "length_m": max(0.0, float(np.linalg.norm(d)) - chord)}


def _span_leaves(s: Structure, cable: dict, k: int):
    """The direction a span leaves its end k by: toward its next point, or toward its other end where it has no points."""
    pts = cable.get("points_m")
    if isinstance(pts, list) and len(pts) >= 2:
        a, b = (pts[0], pts[1]) if k == 0 else (pts[-1], pts[-2])
        return np.asarray(b, dtype=float) - np.asarray(a, dtype=float)
    ends = cable.get("ends") or []
    if len(ends) != 2:
        return None
    lines = {m.id: m for m in s.lines}
    try:
        here, there = (np.asarray(lines[e["line"]].path.station_at(float(e["at_m"])).point, dtype=float) if isinstance(e, dict) and e.get("line") in lines else np.asarray(e, dtype=float) for e in (ends[k], ends[1 - k]))
    except (KeyError, TypeError, ValueError):
        return None
    return there - here


END_MEETING_M = 0.01  # a meeting this near a timber's end is that timber's end meeting the other
FACE_STEP_M = 0.002  # where two crossing timbers face each other, seen along a bolt, is looked at on a grid this fine
FACE_REACH_M = 0.5  # and over this much of each timber either side of the meeting


def _crossing_face(la, lb, at_a, at_b, axis, c0) -> dict:
    """Where two crossing timbers face each other along `axis`, and over how much: along the timber that ends at the meeting (from its end) where one does, else the room's longest way."""
    at_end = [x for x, (line, at) in enumerate(((la, at_a), (lb, at_b))) if min(at, line.path.length - at) <= END_MEETING_M]
    face = _facing(la, lb, at_a, at_b, axis, c0)
    end_line = (la, lb)[at_end[0]] if at_end else None
    from_end = None
    if end_line is not None:  # measured along the timber that ends here, from its end
        k = at_end[0]
        from_end = face["s"][k] if (at_a, at_b)[k] <= end_line.path.length / 2.0 else end_line.path.length - face["s"][k]
    inside = face["inside"]
    face_m = float(from_end[inside].max() - from_end[inside].min()) if (end_line is not None and inside.any()) else (_spread(face["q"][inside]) if inside.any() else 0.0)
    return {"face": face, "end_line": end_line, "from_end": from_end, "face_m": face_m}


def facing_stretch(s: Structure, meeting: dict) -> tuple[float | None, dict]:
    """How far two crossing timbers truly face each other, seen square to both (the way a bolt goes through them), metres; and where:
    {"axis", "end_line": the timber that ends at the meeting or None, "from_end_m": [least, most] along it from its end where they face,
    "middle_m": the middle of the shared room, site coordinates}. 0 where they do not face each other at all; None, with "why", where the two
    run together (no crossing) or the meeting is not one of two timbers."""
    joins = meeting.get("joins") or []
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    if len(joins) != 2 or any(not isinstance(e, dict) or e.get("line") not in lines for e in joins):
        return None, {"why": "the meeting is not stated between two timbers"}
    (a_id, at_a), (b_id, at_b) = ((e["line"], float(e["at_m"])) for e in joins)
    la, lb = lines[a_id], lines[b_id]
    sa, sb = la.path.station_at(at_a), lb.path.station_at(at_b)
    pa, pb, ta, tb = (np.asarray(x, dtype=float) for x in (sa.point, sb.point, sa.tangent, sb.tangent))
    if np.linalg.norm(np.cross(ta, tb)) < math.sin(math.radians(M.RUNNING_DEG)):
        return None, {"why": "the two run together: they face each other along the run, not across it"}
    axis = _unit(np.cross(ta, tb))
    if float(np.dot(pb - pa, axis)) < 0:
        axis = -axis
    fs = _crossing_face(la, lb, at_a, at_b, axis, _closest_mid(pa, ta, pb, tb))
    inside = fs["face"]["inside"]
    where = {"axis": [round(float(x), 6) for x in axis], "end_line": None if fs["end_line"] is None else fs["end_line"].id,
             "from_end_m": [round(float(fs["from_end"][inside].min()), 4), round(float(fs["from_end"][inside].max()), 4)] if fs["from_end"] is not None and inside.any() else None,
             "middle_m": [round(float(x), 4) for x in fs["face"]["q"][inside].mean(axis=0)] if inside.any() else None}
    return round(fs["face_m"], 4), where


def _spread(q: np.ndarray) -> float:
    if len(q) < 2:
        return 0.0
    c = q - q.mean(axis=0)
    _, _, vt = np.linalg.svd(c, full_matrices=False)
    t = c @ vt[0]
    return float(t.max() - t.min())


FACE_WINDOW = 3  # the nearest station to a point is found by stepping along the timber from where its projection falls, then looked for exactly this many stations either side
_FACE_KEPT: dict = {}  # what _facing gave, kept by everything it reads (both lines' own geometry, the stations, the axis, the plane): a changed line is a new key, never a stale answer
_BAND_KEPT: dict = {}
FACE_KEPT_MOST = 512  # and at most this many kept, the oldest let go first


def _line_key(line) -> tuple:
    """A line's own geometry, as a key, to the last bit: its section, and its path as it is defined (each anchor's point, handles and how its section faces);
    a path of another kind, by where it is and how it faces at seventeen stations along it. Two paths that draw the same curve another way are two keys, since
    a grid point on a timber's very edge can fall either side of it by a millionth of a millimetre."""
    path = line.path
    anchors = getattr(path, "anchors", None)
    if anchors is not None:
        shape = tuple((tuple(map(float, a.co)), tuple(map(float, a.handle_left)), tuple(map(float, a.handle_right)), None if a.depth_axis is None else tuple(map(float, a.depth_axis))) for a in anchors)
    else:
        shape = tuple(tuple(float(x) for x in (*st.point, *st.width_axis)) for k in range(17) for st in [path.station_at(path.length * k / 16.0)])
    return (line.id, float(line.width), float(line.depth), type(path).__name__, float(path.length), shape)


def _curve_key(line) -> tuple:
    """A line's curve and turn without its section: a timber tried wider has the same stations."""
    k = _line_key(line)
    return (k[0],) + k[3:]  # the id, the kind of path, its length and its shape


def _band(line, at: float):
    """A timber's stations within FACE_REACH_M of a meeting, every FACE_STEP_M: along, points, tangents, and each one's section, kept by the line's geometry."""
    key = (_curve_key(line), round(float(at), 9))
    if key in _BAND_KEPT:
        return _BAND_KEPT[key]
    lo, hi = max(0.0, at - FACE_REACH_M), min(line.path.length, at + FACE_REACH_M)
    ss = np.linspace(lo, hi, max(2, int(math.ceil((hi - lo) / FACE_STEP_M)) + 1))
    sts = [line.path.station_at(float(x)) for x in ss]
    out = (ss, np.array([st.point for st in sts], dtype=float), np.array([st.tangent for st in sts], dtype=float),
           np.array([st.width_axis for st in sts], dtype=float), np.array([st.depth_axis for st in sts], dtype=float))
    for v in out:
        v.setflags(write=False)
    if len(_BAND_KEPT) >= FACE_KEPT_MOST:
        _BAND_KEPT.pop(next(iter(_BAND_KEPT)))
    _BAND_KEPT[key] = out
    return out


def _nearest(G: np.ndarray, P2: np.ndarray, T2: np.ndarray) -> np.ndarray:
    """For each point of G, the index of the nearest of the stations P2 (in order along a smooth curve): stepped from where it falls along the chord, then found exactly within FACE_WINDOW;
    the same as the nearest of all of them for a point near the curve, which is all that is asked of it."""
    n = len(P2)
    if n == 1:
        return np.zeros(len(G), dtype=int)
    chord = P2[-1] - P2[0]
    span = float(np.dot(chord, chord))
    k = np.clip(np.rint(((G - P2[0]) @ chord) / max(span, 1e-18) * (n - 1)), 0, n - 1).astype(int) if span > 1e-18 else np.zeros(len(G), dtype=int)
    ds = np.linalg.norm(np.diff(P2, axis=0), axis=1).mean()
    live = np.arange(len(G))
    for _ in range(6):  # step along the tangent to the foot, each point until it stops moving
        kl = k[live]
        step = np.rint(((G[live] - P2[kl]) * T2[kl]).sum(axis=1) / max(ds, 1e-12)).astype(int)
        k_new = np.clip(kl + step, 0, n - 1)
        moved = k_new != kl
        k[live] = k_new
        live = live[moved]
        if not len(live):
            break
    best, bd = k.copy(), ((G - P2[k]) ** 2).sum(axis=1)
    for off in range(-FACE_WINDOW, FACE_WINDOW + 1):
        if off == 0:
            continue
        kk = np.clip(k + off, 0, n - 1)
        d = ((G - P2[kk]) ** 2).sum(axis=1)
        better = d < bd
        best[better], bd[better] = kk[better], d[better]
    return best


def _facing(la, lb, at_a, at_b, axis, c0) -> dict:
    """Where two timbers face each other seen along `axis`: the points of a grid in the plane through c0 square to it that are inside both, each with how far it is
    inside both timbers' sides ("side", least of the two), from either's ends ("end", least), along each ("s": [along a, along b]); "inside" is true of each.
    The grid is FACE_STEP_M square, laid from the corner of the room the two bands' boxes share; points outside either timber are not given (no caller asks of them).
    Each timber's stations are worked out once and kept; the answer is kept by both lines' own geometry and where it is asked, so a look that asks again is answered at once."""
    axis = np.asarray(axis, dtype=float)
    c0 = np.asarray(c0, dtype=float)
    key = (_line_key(la), _line_key(lb), round(float(at_a), 9), round(float(at_b), 9), tuple(np.round(axis, 12)), tuple(np.round(c0, 12)))
    if key in _FACE_KEPT:
        return _FACE_KEPT[key]
    u1 = _unit(np.cross(axis, [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0]))
    u2 = np.cross(axis, u1)
    bands = []
    for line, at in ((la, at_a), (lb, at_b)):
        ss, P, T, W, D = _band(line, at)
        P2 = np.stack([(P - c0) @ u1, (P - c0) @ u2], axis=1)
        T2 = np.stack([T @ u1, T @ u2], axis=1)
        T2 = T2 / np.maximum(1e-12, np.linalg.norm(T2, axis=1))[:, None]
        N2 = np.stack([-T2[:, 1], T2[:, 0]], axis=1)
        n3 = N2[:, :1] * u1 + N2[:, 1:] * u2
        n3 = n3 / np.maximum(1e-12, np.linalg.norm(n3, axis=1))[:, None]
        h = np.abs((n3 * W).sum(axis=1)) * line.width / 2.0 + np.abs((n3 * D).sum(axis=1)) * line.depth / 2.0  # _extent, for every station at once
        bands.append((line, ss, P2, T2, N2, h))
    boxes = [(b[2] - b[5].max()).min(axis=0) for b in bands], [(b[2] + b[5].max()).max(axis=0) for b in bands]
    lo2, hi2 = np.maximum(*boxes[0]), np.minimum(*boxes[1])
    empty = {"q": np.zeros((0, 3)), "side": np.zeros(0), "end": np.zeros(0), "s": [np.zeros(0), np.zeros(0)], "inside": np.zeros(0, dtype=bool)}
    if np.any(hi2 <= lo2):
        return _keep_face(key, empty)
    g1, g2 = np.arange(lo2[0], hi2[0] + FACE_STEP_M, FACE_STEP_M), np.arange(lo2[1], hi2[1] + FACE_STEP_M, FACE_STEP_M)
    G = np.stack(np.meshgrid(g1, g2, indexing="ij"), axis=-1).reshape(-1, 2)
    side, end, alongs = np.full(len(G), np.inf), np.full(len(G), np.inf), []
    keep = np.arange(len(G))
    for line, ss, P2, T2, N2, h in bands:  # each timber narrows the grid to its own band, first by a strip round its chord wide enough to hold all of it (and what lies just past its ends), then exactly
        chord = P2[-1] - P2[0]
        e = chord / max(float(np.linalg.norm(chord)), 1e-12)
        nrm = np.array([-e[1], e[0]])
        dev = float(np.abs((P2 - P2[0]) @ nrm).max())
        strip = 2.0 * float(h.max()) + 2.0 * dev + 3.0 * FACE_STEP_M
        keep = keep[np.abs((G[keep] - P2[0]) @ nrm) <= strip]
        g = G[keep]
        k = _nearest(g, P2, T2)
        d = g - P2[k]
        across = np.abs((d * N2[k]).sum(axis=1))
        along = ss[k] + (d * T2[k]).sum(axis=1)
        m_side = h[k] - across
        m_end = np.minimum(along, line.path.length - along)
        ok = (m_side >= 0.0) & (m_end >= 0.0)
        side[keep] = np.minimum(side[keep], m_side)
        end[keep] = np.minimum(end[keep], m_end)
        mine = np.full(len(G), np.nan)
        mine[keep] = along
        alongs.append(mine)
        keep = keep[ok]
    q = c0 + G[keep, :1] * u1 + G[keep, 1:] * u2
    return _keep_face(key, {"q": q, "side": side[keep], "end": end[keep], "s": [a[keep] for a in alongs], "inside": np.ones(len(keep), dtype=bool)})


def _keep_face(key, face: dict) -> dict:
    for v in (face["q"], face["side"], face["end"], face["inside"], *face["s"]):
        v.setflags(write=False)  # kept, so shared by every caller: none may change it
    if len(_FACE_KEPT) >= FACE_KEPT_MOST:
        _FACE_KEPT.pop(next(iter(_FACE_KEPT)))
    _FACE_KEPT[key] = face
    return face


def _hardware_words(what: str, entry: dict) -> str:
    return f"{what} {entry['id']} ({entry.get('status')}, from {entry.get('source')})"


SHORT.update({"thread_miss": "a cable stated through a timber it misses", "thread_hole": "a threaded cable's hole not sized", "thread_edge": "a threaded cable's hole too near a side"})
THREAD_STEP_M = 0.01  # a threaded cable's crossing of its timber is first looked for at stations this far apart, then found to a tenth of a millimetre


def threaded_hole(s: Structure, cable: dict, line, origin, rot, details: dict | None) -> tuple[dict | None, list]:
    """The hole a span stated `through` this timber needs (structure.json: the span's "through"): where the cable's straight line between its two ends passes through the
    piece. Gives (the feature, faults). The feature (kind "hole", through "a cable threaded through", threaded True): where along the piece, the centre where the cable
    crosses, the entry and exit points and faces, the axis in the piece's own frame, how far off the centre line, the length through the wood, and the diameter where the
    book of details gives one: on the cable's fixing, `thread_hole_mm`, or `thread_clearance_mm` added to the cable's diameter. Never a made-up diameter: where the book
    gives none, an unknown that waits on the maker. Where the line does not pass through the timber at all, no feature and a no saying by how much it misses."""
    try:
        run = structure.cable_points(s, cable, 1.0)
    except StructureError:
        return None, []  # a cable that does not hold together: the structure's own check says so
    a, b = np.asarray(run[0], dtype=float), np.asarray(run[-1], dtype=float)
    span = float(np.linalg.norm(b - a))
    if span < 1e-6:
        return None, []
    d = (b - a) / span
    filed = structure.as_filed(line)
    lid, length = line.id, filed.path.length
    hw, hd = line.width / 2.0, line.depth / 2.0

    grid = [length * k / max(2, int(math.ceil(length / THREAD_STEP_M))) for k in range(max(2, int(math.ceil(length / THREAD_STEP_M))) + 1)]
    sts = [filed.path.station_at(x) for x in grid]
    pts = np.asarray([st.point for st in sts], dtype=float)
    tans = np.asarray([st.tangent for st in sts], dtype=float)

    def local(p):
        """How far a point is out of the timber (m; at most 0 inside it), the station nearest it, and its place in that station's section."""
        k = int(np.argmin(((pts - p) ** 2).sum(axis=1)))
        x = grid[k] + float(np.dot(p - pts[k], tans[k]))
        for _ in range(2):
            st = filed.path.station_at(min(max(x, 0.0), length))
            x = min(max(x, 0.0), length) + float(np.dot(p - np.asarray(st.point), np.asarray(st.tangent)))
        x = min(max(x, 0.0), length)
        st = filed.path.station_at(x)
        q = p - np.asarray(st.point)
        along, x_, y_ = (float(np.dot(q, v)) for v in (st.tangent, st.width_axis, st.depth_axis))
        return max(abs(x_) - hw, abs(y_) - hd, abs(along) - 1e-6), x, x_, y_, st

    step = 0.005
    us = np.linspace(0.0, span, max(3, int(math.ceil(span / step)) + 1))
    vals = [local(a + u * d)[0] for u in us]
    k = int(np.argmin(vals))
    lo, hi = float(us[max(0, k - 1)]), float(us[min(len(us) - 1, k + 1)])
    for _ in range(40):  # golden section on how far out of the timber, about the best point along the cable
        m1, m2 = lo + (hi - lo) * 0.382, lo + (hi - lo) * 0.618
        if local(a + m1 * d)[0] <= local(a + m2 * d)[0]:
            hi = m2
        else:
            lo = m1
    u0 = (lo + hi) / 2.0
    out_m, where, _, _, _ = local(a + u0 * d)
    cid = cable.get("id")
    if out_m > 0.0:
        return None, [{"for": cid, "with": lid, "piece": lid, "at_m": round(where, 4), "says": "no", "short": SHORT["thread_miss"], "threaded": True, "miss_mm": round(out_m * 1000.0, 1),
                       "text": f"{cid} is stated to pass through {lid} (a hole drilled in it), but its straight line between its ends misses it by {math.ceil(out_m * 1000.0 - 1e-6):.0f} mm, "
                               f"nearest {where:.2f} m along {lid}: no hole is given there."}]

    def edge(sign: float) -> float:
        """Where along the cable it comes out of the timber, from the point inside toward one end."""
        inside, outside = u0, (span if sign > 0 else 0.0)
        for kk in (range(k + 1, len(us)) if sign > 0 else range(k - 1, -1, -1)):
            if vals[kk] > 0.0:
                outside = float(us[kk])
                break
        for _ in range(50):
            mid = (inside + outside) / 2.0
            inside, outside = (mid, outside) if local(a + mid * d)[0] <= 0.0 else (inside, mid)
        return (inside + outside) / 2.0

    entry, exit_ = a + edge(-1.0) * d, a + edge(1.0) * d
    p = (entry + exit_) / 2.0
    _, where, x_, y_, st = local(p)
    w, dp = np.asarray(st.width_axis), np.asarray(st.depth_axis)
    dw, dd = float(np.dot(d, w)), float(np.dot(d, dp))

    def face_at(q):
        _, _, qx, qy, _ = local(q)
        return f"width{'+' if qx > 0 else '-'}" if abs(qx) - hw >= abs(qy) - hd else f"depth{'+' if qy > 0 else '-'}"

    entry_face, exit_face = face_at(entry), face_at(exit_)
    face_n = (w if entry_face.startswith("width") else dp) * (1.0 if entry_face.endswith("+") else -1.0)
    square = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(-d, face_n))))))
    through_m = float(np.linalg.norm(exit_ - entry))
    fixing = cable.get("fixing")
    entry_ = ((details or {}).get("fixings") or {}).get(fixing) if fixing else None
    dia = None
    said = []
    if entry_ is not None and isinstance(entry_.get("thread_hole_mm"), (int, float)):
        dia, said = float(entry_["thread_hole_mm"]), [f"its diameter, fixing {fixing}'s thread_hole_mm"]
    elif entry_ is not None and isinstance(entry_.get("thread_clearance_mm"), (int, float)) and isinstance(cable.get("diameter_mm"), (int, float)):
        dia, said = float(cable["diameter_mm"]) + float(entry_["thread_clearance_mm"]), [f"its diameter, the cable's {cable['diameter_mm']:g} mm and fixing {fixing}'s thread_clearance_mm"]
    f = {"kind": "hole", "for": cid, "at_m": round(where, 4), "through": "a cable threaded through", "threaded": True, "face": entry_face, "exit_face": exit_face,
         "from_square_deg": round(square, 1), "centre_mm": _in_frame(origin, rot, p=p), "entry_mm": _in_frame(origin, rot, p=entry), "exit_mm": _in_frame(origin, rot, p=exit_),
         "axis": _in_frame(origin, rot, v=d), "off_centre_mm": round(math.hypot(x_, y_) * 1000.0, 1), "length_mm": round(through_m * 1000.0, 1), "depth_mm": round(through_m * 1000.0, 1),
         "fixing": fixing, "diameter_mm": dia, "goes_through": True,
         "stated": ["where it is: where the cable's straight line between its ends passes through the piece", "the faces it enters and leaves by"] + said, "not_stated": []}
    faults = []
    if dia is None:
        f["not_stated"].append("its diameter")
        whence = (f"fixing {fixing} in the book of details gives no thread_hole_mm, nor a thread_clearance_mm to add to the cable's {cable.get('diameter_mm')} mm" if entry_ is not None else
                  f"{cid} names no fixing in the book of details to read it from" if not fixing or details is None or fixing not in ((details or {}).get("fixings") or {}) else "")
        faults.append({"for": cid, "with": lid, "piece": lid, "at_m": f["at_m"], "says": "unknown", "waits_on": "maker", "short": SHORT["thread_hole"], "threaded": True,
                       "missing": [f"fixings.{fixing}.thread_hole_mm"] if entry_ is not None else [],  # the book of details' field it lacks, by name; no fixing named, none to name
                       "text": f"{lid}: the hole for {cid}, threaded through it {where:.2f} m along, has no diameter: {whence}. The maker names the hole a cable passes through."})
    else:
        k = _keeps(f, details)
        cover = (hd - abs(y_)) if abs(dw) >= abs(dd) else (hw - abs(x_))  # wood beside the hole, across its way through the section
        left = cover - dia / 2000.0
        if k is not None and left < k["edge"] - 1e-6:
            faults.append({"for": cid, "with": lid, "piece": lid, "at_m": f["at_m"], "says": "no", "short": SHORT["thread_edge"], "threaded": True,
                           "text": f"{lid}: the hole for {cid}, threaded through it {where:.2f} m along, leaves {max(0.0, left) * 1000.0:.0f} mm of wood to the side, where {k['edge'] * 1000.0:.0f} mm is asked ({k['why']}): "
                                   f"the cable passes {math.hypot(x_, y_) * 1000.0:.0f} mm off {lid}'s centre line."})
    return f, faults


def _notch_or_alone(s: Structure, st: dict, lid: str) -> tuple[dict | None, dict | None]:
    """A lap's notch in one timber as the order cuts it, or, where that cannot be worked out (the order's guard, or a fault inside the notch), the notch cut for the lap
    alone and a fault that says so: (notch, None) or (notch or None, fault). With CUT_RAISES (the tests) the fault is raised, so a circle is found where it is."""
    try:
        return lap_notch(s, st, lid), None
    except Exception as error:  # noqa: BLE001 - one lap the tool cannot work out is said, never the whole piece or model lost
        if CUT_RAISES:
            raise
        why = f"{type(error).__name__}: {str(error)[:300]}"
    try:
        alone = lap_notch(s, st, lid, way=ALONE)
    except Exception as error:  # noqa: BLE001
        if CUT_RAISES:
            raise
        alone, why = None, why + f"; cut for the lap alone, {type(error).__name__}: {str(error)[:200]}"
    said = ("its notch is given as cut for the lap alone, which may not be the way its timber comes in as the pieces are put together" if alone is not None
            else "no notch is given for it")
    return alone, {"for": st.get("id"), "says": "unknown", "waits_on": "maker", "short": SHORT["cut_unknown"], "piece": lid, "cut_fault": why,
                   "text": f"{st.get('id')} on {lid}: this tool could not work out how the order brings its timbers together ({why}): {said}. That is this tool's own fault, not the design's: "
                           "what the maker is sent for this lap waits on it being mended"}


def machine_features(s: Structure, line, origin=None, rot=None, details: dict | None = None, cures: bool = True, bolts: bool = True) -> dict:
    """Everything to cut in or fix to one piece, each in the piece's own frame (bower.features/2): laps' notches, holes (with their diameter, depth and direction where the catalogue of hardware gives them), end cuts, its feet. What is not stated is said in `not_here`, never guessed; a fixing that does not fit is said in `faults`.
    With `cures` false nothing is tried for a fault's cure (a loose slot cut to the curve, wider sections for a bolt, another face for a route): the features are the same, and so is each fault but for what a trial would have added to it.
    With `bolts` false no meeting's bolt holes are laid: what else is on the piece, which a bolt layout keeps clear of (bolt_holes asks it so, never laying a bolt while it lays another)."""
    if origin is None:
        origin, rot = frame(line)
    filed = structure.as_filed(line)
    lid, length = line.id, filed.path.length
    feats, not_here, faults = [], [], []
    lines = {m.id: m for m in s.lines}
    filed_all = {m.id: structure.as_filed(m) for m in s.lines}
    size = (line.width, line.depth)
    for st in s.meetings:
        if not isinstance(st, dict) or not any(isinstance(j, dict) and j.get("line") == lid for j in st.get("joins") or []):
            continue
        if structure.meeting_faults(st, filed_all):
            not_here.append(f"{st.get('id')}: the meeting is not stated soundly, so nothing is cut for it")
            continue
        ends = [(e["line"], float(e["at_m"])) for e in st["joins"]]
        other = ends[1] if ends[0][0] == lid else ends[0]
        here_at = ends[0][1] if ends[0][0] == lid else ends[1][1]
        if st["what"] == "lap":
            notch, fault = _notch_or_alone(s, st, lid)
            if fault is not None:  # the tool's own fault in this one lap: said, and the lap cut for its own way where that can be had
                faults.append(fault | {"other": other[0]})
                if notch is None:
                    not_here.append(f"{st['id']}: this tool could not work out its notch, so nothing is cut for it here")
                    continue
            if notch is None:
                not_here.append(f"{st['id']}: a lap with {other[0]} where the two run together or do not pass into each other: no notch is given")
                continue
            feats.append({"kind": "notch", "for": st["id"], "other": other[0], "at_m": round(notch["at_m"], 4), "face": notch["face"],
                          "crossing_at_m": round(notch["crossing_at_m"], 4), "slot_mm": round(notch["width_m"] * 1000.0, 2), "play_mm": round(notch["play_m"] * 1000.0, 2),
                          "length_mm": round(notch["length_m"] * 1000.0, 1), "across_mm": round(notch["across_m"] * 1000.0, 1),
                          "run": _in_frame(origin, rot, v=notch["run"]), "through": notch["through"], "stops_mm": None if notch["stops_m"] is None else [round(x * 1000.0, 1) for x in notch["stops_m"]],
                          "ends_at_mm": None if notch["end_at_m"] is None else round(notch["end_at_m"] * 1000.0, 1),
                          "depth_mm": None if notch["depth_m"] is None else round(notch["depth_m"] * 1000.0, 1),
                          "skew_deg": round(notch["skew_deg"], 2), "bottom_tilt_deg": round(notch["bottom_tilt_deg"], 2), "pass_mm": round(notch["pass_m"] * 1000.0, 1), "other_below_face_mm": round(notch["other_below_face_m"] * 1000.0, 1),
                          "bottom_centre_mm": _in_frame(origin, rot, p=notch["centre"]), "normal": _in_frame(origin, rot, v=notch["normal"]), "along": _in_frame(origin, rot, v=notch["along"]), "across": _in_frame(origin, rot, v=notch["across"])})
            shared = notch.get("motion")
            together = "" if shared is None else together_words(st["id"], shared)
            if shared is not None:  # made in one motion with the timber's other laps: cut for that one way in (each piece's record in its own frame: how the OTHER arrives)
                up = np.asarray(shared["way"]) if float(np.dot(shared["way"], notch["normal"])) > 0.0 else -np.asarray(shared["way"])
                feats[-1].update({"way_in": _in_frame(origin, rot, v=-_unit(up)), "way_in_off_square_deg": round(math.degrees(math.acos(min(1.0, float(np.dot(_unit(up), notch["normal"]))))), 1),
                                  "one_motion": {"piece": shared["piece"], "laps": shared["laps"], "with": shared["with"], "where": shared.get("where")}})
            walls = notch.get("walls")
            if walls is not None:  # cut to the curve: its walls, the other's shadow along the way in, for a machine to follow
                feats[-1].update({"fit": FIT_CURVE, "way_in": _in_frame(origin, rot, v=walls["way_in"]), "way_in_off_square_deg": round(walls["off_square_deg"], 1),
                                  "play_mm": round(walls["play_m"] * 1000.0, 2), "lean_deg": round(walls["lean_deg"], 1),
                                  "walls": {side: [_in_frame(origin, rot, p=x) for x in walls[side]] for side in ("plus", "minus")}, "rows": walls["rows"], "per_row": ENVELOPE_EDGE + 1,
                                  "sample_mm": round(walls["step_m"] * 1000.0, 1), "tolerance_mm": round(walls["sag_m"] * 1000.0, 4),
                                  "not_stated": ["the fit of the timber in the notch (how much gap): the maker's to say"]})
                way = way_words(walls)
                rest = walls["play_m"] * 1000.0
                if rest < 0.05:
                    lean = "; it leaves no play beside it"
                elif walls["off_square_deg"] > 0.0:
                    lean = f"; {other[0]} curves and twists through the notch, so at most {rest:.1f} mm of play remains beside it"
                else:
                    lean = f"; {other[0]} leans up to {walls['lean_deg']:.0f} degrees across the notch, so at most {rest:.1f} mm of play remains beside it"
                faults.append({"for": st["id"], "says": "unknown", "waits_on": "maker", "short": SHORT["curve_fit"], "piece": lid, "other": other[0],
                               "text": f"{st['id']} on {lid}: its notch is cut to {other[0]}'s curve, not straight sides, its walls following {other[0]} as it {way}{lean}. "
                                       + (BOTH_WAYS_WORDS if walls["off_square_deg"] > 0.0 else "") + together +
                                       "That is five-axis work: the book holds no figure for it, so the fabricator must confirm they can cut it, and to what fit"})
            elif notch["play_m"] * 1000.0 > PLAY_POOR_MM:
                tried = lap_notch(s, dict(st, fit=FIT_CURVE), lid, samples=False) if cures else None  # the cure, tried before it is offered: what a notch cut to the curve would leave, and the way in it would be cut for
                curve = {} if tried is None or tried.get("walls") is None else {"curve_play_mm": round(tried["walls"]["play_m"] * 1000.0, 1), "curve_way": way_words(tried["walls"])}
                faults.append({"for": st["id"], "says": "costs", "short": SHORT["loose"], "piece": lid, "other": other[0], **curve, "text": f"{st['id']} on {lid}: {other[0]} curves {notch['play_m'] * 1000.0:.1f} mm through it, so a straight slot cut to hold it leaves up to that beside it: a poor fit (more than {PLAY_POOR_MM:g} mm, this tool's own figure)" + ("" if not together else ". " + together.strip().rstrip("."))})
            if notch["depth_m"] is None:
                not_here.append(f"{st['id']}: how the {notch['pass_m'] * 1000.0:.0f} mm pass with {other[0]} is shared between the two is not stated (cut_share), so the notch's depth is not given")
        if (st["what"] == "bolted" or st.get("with") is not None) and not bolts:
            continue  # what lies on the piece besides any meeting's bolts: what a bolt layout keeps clear of (_bolt_others)
        if st["what"] == "bolted" or st.get("with") is not None:
            holes = bolt_holes(s, st, details, trying=not cures, extend=True)  # the run-on that gives a bolt its end distance is geometry, worked out on either pass; whether it makes a new no is the send check's trial  # without cures, no wider section is tried for a bolt short of wood
            if holes["why"]:
                not_here.append(f"{st['id']}: {holes['why']}, so its holes are not given")
                continue
            axis, here = holes["axis"], filed.path.station_at(here_at)
            through = 2.0 * _extent(here, size, axis)
            bolt = holes["bolt"]
            for k, p in enumerate(holes["points"]):
                centre = p + axis * float(np.dot(np.asarray(here.point) - p, axis))  # where the bolt's line crosses this piece's middle
                along_here = here_at + float(np.dot(centre - np.asarray(here.point), np.asarray(here.tangent)))
                feats.append({"kind": "hole", "for": st["id"], "other": other[0], "at_m": round(along_here, 4), "through": "a bolt", "bolt": bolt["id"], "of": [k + 1, len(holes["points"])],
                              "diameter_mm": bolt["hole_mm"], "depth_mm": round(through * 1000.0, 1), "goes_through": True, "washer_mm": bolt["washer_mm"],
                              "centre_mm": _in_frame(origin, rot, p=centre), "axis": _in_frame(origin, rot, v=axis), "edge_mm": holes["edge_mm"], "edge_least_mm": holes["edge_least_mm"],
                              "stated": [f"bolt {bolt['id']}, {len(holes['points'])} of them"], "not_stated": [] if bolt.get("edge_mm") is not None else ["the least edge distance (the catalogue's bolt gives none)"]})
            if holes["fits"] is False and "room" in holes and holes["would"].get("across"):
                would, x = holes["would"], holes["would"]["across"]
                fits_ = ([f"{st['count']} {would['bolt']}"] if would["bolt"] else []) + ([" with ".join(f"{w_['line']} at {w_['section_mm'][0]:g} x {w_['section_mm'][1]:g} mm" for w_ in x["widen"])] if x["widen"] else [])
                widths = " and ".join(f"{n_['line']} {n_['band_mm']:.0f} mm" for n_ in x["narrow"][1:])
                faults.append({"for": st["id"], "says": "no", "short": SHORT["narrow"], "lines": [e["line"] for e in st["joins"]], "would": would,
                               "text": f"{st['id']}: {x['line']} is {x['band_mm']:.0f} mm across" + (f" (and {widths})" if widths else "") + ", seen along the bolt:" + f" {'an' if bolt['id'][:1].upper() in 'AEFHILMNORSX' else 'a'} {bolt['id']} wants {x['wants_mm']:g} mm of wood from its middle to each side "
                               f"(the catalogue's) and has {x['has_mm']:.0f}, however long the two face each other" + (f"; would fit, tried: {' or '.join(fits_)}" if fits_ else "; no smaller bolt in the catalogue fits")})
            elif holes["fits"] is False and "room" in holes and (holes.get("fails") or {}).get("distance") == "end":
                would, fl = holes["would"], holes["fails"]
                n_, plural = st["count"], st["count"] != 1
                ext = would.get("extend")
                cure = (f". Run {ext['line']} on {ext['by_mm']} mm at its {ext['end']} and {n_} {bolt['id']} {'fit' if plural else 'fits'}, tried for the bolt"
                        + ("" if cures else " (whether that makes another no is tried when the whole design is looked at)") if ext else
                        f". Run on up to {BOLT_EXTEND_MOST_M * 1000.0:.0f} mm at its {fl['end']} (this tool's own limit), {fl['line']} still gives {n_} {bolt['id']} no room")
                faults.append({"for": st["id"], "says": "no", "short": SHORT["bolt_end"], "face_m": round(holes["face_m"], 4), "fails": fl,
                               "lines": [e["line"] for e in st["joins"]], "would": would,
                               "text": (f"{st['id']}: the best place for its {bolt['id']} is {fl['has_mm']} mm from {fl['line']}'s {fl['end']}" if not plural else
                                        f"{st['id']}: no place for its {n_} {bolt['id']} keeps the end distance; the best is {fl['has_mm']} mm from {fl['line']}'s {fl['end']}")
                                       + f", where the catalogue asks {fl['wants_mm']:g} mm to an end for {'an' if bolt['id'][:1].upper() in 'AEFHILMNORSX' else 'a'} {bolt['id']} (end_mm). "
                                       f"Across, the wood is there: the two face each other over {holes['face_m'] * 1000.0:.0f} mm" + cure})
            elif holes["fits"] is False and "room" in holes:
                would = holes["would"]
                face_mm = holes["face_m"] * 1000.0
                where = (f"the two face each other over {face_mm:.0f} mm" + (f" of {holes['end_line']} from its end" if holes["end_line"] else "")) if face_mm > 0 else "the two do not face each other at all, seen along the bolt"
                fits_ = ([f"{would['count']} {bolt['id']}"] if would["count"] else []) + [f"a facing stretch of {would['face_mm']:.0f} mm (a longer overlap)"] + ([f"{st['count']} {would['bolt']}"] if would["bolt"] else [])
                faults.append({"for": st["id"], "says": "no", "short": SHORT["no_face" if holes["face_m"] < BOLT_FACE_ECHO_M else "short_face"], "face_m": round(holes["face_m"], 4),
                               "lines": [e["line"] for e in st["joins"]], "text": f"{st['id']}: {where}: room for {holes['room']} {bolt['id']} at the catalogue's distances, not {st['count']}; would fit: " + ", or ".join(fits_), "would": would})
            elif holes["fits"] is False:
                would = holes["would"]
                cure = " or ".join(x for x in ([f"{would['count']} bolt{'s' if would['count'] != 1 else ''}"] if would and would["count"] else []) + ([f"bolt {would['bolt']}"] if would and would["bolt"] else [])) or "a wider meeting"
                faults.append({"for": st["id"], "says": "no", "short": SHORT["edge"], "text": f"{st['id']}: {st['count']} bolt{'s' if st['count'] != 1 else ''} {bolt['id']} keep{'' if st['count'] != 1 else 's'} only {holes['edge_mm']:.0f} mm from an edge, end or each other, where the catalogue asks {bolt['edge_mm']:g} mm: {cure} would fit", "would": would})
            elif holes["fits"] is None:
                not_here.append(f"{st['id']}: the catalogue's bolt {bolt['id']} gives no least edge distance, so whether {st['count']} fit is not said")
        elif st["what"] not in ("lap",):
            if st["what"] == "bound" and made_where(s, st)["stated"] and made_where(s, st)["made"] == "shop":
                continue  # glued flank to flank in the shop (a binding is glued only where the design says so: an unstated one is not taken as glued): shop work, scheduled with its glued area, nothing to cut
            if bound_uncut(st):
                feats.append({"kind": "binding", "for": st["id"], "other": other[0], "at_m": round(here_at, 4), "over_m": st.get("over_m"), "cut": None,
                              "stated": ["bound as they lie, with nothing cut on either timber (a strap or a lashing)"], "not_stated": ["what binds them, and whether it holds"]})
                continue
            if st["what"] == "bound":
                not_here.append(f"{st['id']}: bound to {other[0]}, not in the shop: what holds them (bolts through both, or nothing cut) is not stated, so what to cut for it is not given")
                continue
            not_here.append(f"{st['id']}: a {st['what']} joint with {other[0]}: what to cut for it is not stated")
    fixings = (details or {}).get("fixings", {})

    def fixing_hole(cable: dict, at: float, side, through_what: str, leaves=None) -> None:
        st_ = filed.path.station_at(at)
        entry = fixings.get(cable.get("fixing")) if cable.get("fixing") else None
        axis = face_point = None
        square_deg = chord = None
        if side not in structure.SIDES and leaves is not None:  # a span: the hole runs along the span where it leaves, entering by the face it leaves from
            out = _unit(leaves)
            faces = {"width+": np.asarray(st_.width_axis), "width-": -np.asarray(st_.width_axis), "depth+": np.asarray(st_.depth_axis), "depth-": -np.asarray(st_.depth_axis)}
            side = max(faces, key=lambda f: float(np.dot(faces[f], out)))
            square_deg = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(faces[side], out))))))
            hw, hd = line.width / 2.0, line.depth / 2.0
            chord = min(hw / max(1e-9, abs(float(np.dot(out, st_.width_axis)))), hd / max(1e-9, abs(float(np.dot(out, st_.depth_axis)))))  # from the middle to where the line leaves the section
            face_point = np.asarray(st_.point) + out * chord
            axis = -out
        elif side in structure.SIDES:
            which, sign = structure.SIDES[side]
            out = np.asarray(tuple(sign * x for x in (st_.depth_axis if which == "depth" else st_.width_axis)), dtype=float)
            face_point = np.asarray(st_.point) + out * _extent(st_, size, out)
            axis = -out  # into the piece from its face
        f = {"kind": "hole", "for": cable["id"], "at_m": round(at, 4), "through": through_what, "face": side if side in structure.SIDES else None, "from_square_deg": None if square_deg is None else round(square_deg, 1),
             "centre_mm": _in_frame(origin, rot, p=st_.point), "entry_mm": None if face_point is None else _in_frame(origin, rot, p=face_point), "axis": None if axis is None else _in_frame(origin, rot, v=axis),
             "fixing": cable.get("fixing"), "diameter_mm": None, "depth_mm": None, "goes_through": None,
             "stated": ["where it is"] + (["the face it is on, from the span's own direction where it leaves"] if square_deg is not None else ["the face it is on"] if axis is not None else []), "not_stated": []}
        if axis is None:
            f["not_stated"].append("the face it is on")
        if entry is not None:
            f.update(diameter_mm=entry["hole_mm"], goes_through=bool(entry["through"]), what=entry["what"])
            through_m = 2.0 * (chord if chord is not None else _extent(st_, size, axis)) if axis is not None else None
            f["depth_mm"] = round(through_m * 1000.0, 1) if entry["through"] and axis is not None else (entry.get("depth_mm") if not entry["through"] else None)
            f["stated"].append(f"fixing {entry['id']}")
            if entry["through"] and axis is None:
                f["not_stated"].append("how deep it goes (it goes through, and the face is not stated)")
        else:
            f["not_stated"] += ["the fixing (`fixing` on the cable)" if not cable.get("fixing") else f"the fixing {cable['fixing']!r}, which the catalogue does not hold", "the hole's diameter and depth"]
        feats.append(f)

    for cable in s.cables:
        if not isinstance(cable, dict):
            continue
        if cable.get("kind") == "along" and cable.get("line") == lid:
            a = 0.0 if cable.get("from_m") is None else float(cable["from_m"])
            b = length if cable.get("to_m") is None else float(cable["to_m"])
            for at in (a, b):
                fixing_hole(cable, at, cable.get("side"), "a cable's fixing")
        elif cable.get("kind") == "span":
            for k_end, end in enumerate(cable.get("ends") or []):
                if isinstance(end, dict) and end.get("line") == lid and isinstance(end.get("at_m"), (int, float)):
                    fixing_hole(cable, float(end["at_m"]), end.get("side"), "a span's end", _span_leaves(s, cable, k_end))
            ends_on = {e.get("line") for e in cable.get("ends") or [] if isinstance(e, dict)}
            if isinstance(cable.get("through"), list) and lid in cable["through"] and lid not in ends_on:  # threaded through this timber: a hole where it passes
                hole, said = threaded_hole(s, cable, line, origin, rot, details)
                if hole is not None:
                    feats.append(hole)
                faults += said
    for tie in ties_of(s):
        if tie.get("line") != lid:
            continue
        g = tie_geometry(line, tie)
        if g is None:
            not_here.append(f"{tie.get('id')}: where it is or the block's point is not stated soundly, so nothing is cut for it")
            continue
        named = tie_fixing(tie)
        anchor = ((details or {}).get("anchors") or {}).get(named) if named else None
        entry = fixings.get(named) if named and anchor is None else None
        if anchor is not None:  # an anchor: the first of the holes it asks of the timber is the tie's own; it says how many
            hole = (anchor.get("holes") or [{}])[0]
            entry = {"id": anchor["id"], "what": anchor["what"], "hole_mm": hole.get("hole_mm"), "through": hole.get("through", True), "depth_mm": hole.get("depth_mm"), "count": hole.get("count", 1)}
        f = {"kind": "tie", "for": tie.get("id"), "to": tie.get("to"), "holds": tie.get("holds"), "at_m": round(float(tie["at_m"]), 4), "face": g["face"], "from_square_deg": round(g["from_square_deg"], 1),
             "axis": _in_frame(origin, rot, v=g["out"]), "centre_mm": _in_frame(origin, rot, p=g["station"].point), "entry_mm": _in_frame(origin, rot, p=g["entry"]),
             "length_mm": round(g["length_m"] * 1000.0, 1), "fixing": named, "diameter_mm": None, "depth_mm": None, "goes_through": None,
             "stated": ["where it is", "the block's point it goes to"], "not_stated": []}
        if entry is not None:
            f.update(diameter_mm=entry["hole_mm"], goes_through=bool(entry["through"]), what=entry["what"], holes=entry.get("count", 1),
                     depth_mm=round(g["through_m"] * 1000.0, 1) if entry["through"] else entry.get("depth_mm"))
            f["stated"].append(f"fixing {entry['id']}")
        else:
            f["not_stated"].append("the fixing's make (`with` on the tie, from the catalogue's anchors)" if not named else f"the fixing {named!r}, which the catalogue does not hold")
        feats.append(f)
    for c in s.containers:
        on = c.get("on") if isinstance(c, dict) else None
        if not isinstance(on, dict) or on.get("line") != lid or not isinstance(on.get("at_m"), (int, float)):
            continue
        feats.append(_hanger(c, filed, size, origin, rot, details))
    for r in s.routes:
        if not isinstance(r, dict):
            continue
        for k, leg in enumerate(r.get("along") or []):
            if isinstance(leg, dict) and leg.get("line") == lid:
                feats.extend(_stretch(r, k, leg, filed, size, origin, rot, details))
    faults += route_faults(lid, filed, size, origin, rot, feats, cures)
    for f in feats:
        if f["kind"] in ("hanger", "channel", "bore", "clip") and f.get("not_stated"):
            not_here.append(f"{f['for']} at {f['at_m']:.2f} m: " + ", ".join(f["not_stated"]) + " not stated")
        if f["kind"] == "tie" and f["not_stated"]:
            not_here.append(f"{f['for']} at {f['at_m']:.2f} m: " + ", ".join(f["not_stated"]) + " not stated")
        if f["kind"] == "hole" and f["through"] != "a bolt" and f["not_stated"] and not f.get("threaded"):  # a threaded hole's missing diameter is a fault of its own, waiting on the maker
            not_here.append(f"{f['for']} at {f['at_m']:.2f} m: " + ", ".join(f["not_stated"]) + " not stated")
    for end, cut in (("start", line.start_cut), ("end", line.end_cut)):
        if cut is None:
            continue
        st_ = filed.path.station_at(0.0 if end == "start" else length)
        nn = rot @ _unit(cut)
        tt = rot @ np.asarray(st_.tangent, dtype=float)
        feats.append({"kind": "end_cut", "at_m": 0.0 if end == "start" else round(length, 4), "end": end, "normal": [round(float(x), 6) + 0.0 for x in nn],
                      "in_plane_deg": round(math.degrees(math.atan2(nn[1], nn[0]) - math.atan2(tt[1], tt[0])), 2), "out_of_plane_deg": round(math.degrees(math.asin(max(-1.0, min(1.0, float(nn[2]))))) - math.degrees(math.asin(max(-1.0, min(1.0, float(tt[2]))))), 2)})
    for foot in s.feet:
        if isinstance(foot, dict) and foot.get("line") == lid:
            at = 0.0 if foot.get("end") == "start" else length
            d = foot_detail(foot, details)
            shoe_id = (foot.get("detail") or {}).get("shoe") if isinstance(foot.get("detail"), dict) else None
            entry = (d or {}).pop("shoe_entry", None) if d else None
            feats.append({"kind": "foot", "for": foot.get("id"), "at_m": round(at, 4), "end": foot.get("end"), "detail": d if foot_stated(foot, details) else None, "shoe": shoe_id})
            if not foot_stated(foot, details):
                not_here.append(f"{foot.get('id')}: how the foot holds and what it is are not stated")
            if shoe_id and entry is None:
                not_here.append(f"{foot.get('id')}: the catalogue holds no shoe {shoe_id!r}")
            elif entry is not None:
                for h in entry.get("holes") or []:
                    feats.append({"kind": "hole", "for": foot.get("id"), "at_m": round(at, 4), "through": f"shoe {entry['id']}", "diameter_mm": h.get("hole_mm"), "count": h.get("count"), "goes_through": h.get("through"),
                                  "centre_mm": None, "axis": None, "stated": [f"shoe {entry['id']}"], "not_stated": ["where on the piece the shoe's holes fall (the shoe's own drawing)"]})
                if entry.get("holes"):
                    not_here.append(f"{foot.get('id')}: where shoe {entry['id']}'s holes fall on the piece is the shoe's own drawing, not held here")
    read = []

    def book():
        if not read:
            read.append(making_book())
        return read[0]
    for f in feats:  # a hole drilled far off square, or longer than the timber is deep: whether a drill can make it is the maker's to say, in the one unknown that hole has
        said = _drilled_said(f, line, book)
        if said is None:
            continue
        f["drilled"] = said["figures"]
        mine = next((x for x in faults if x.get("short") == SHORT["thread_hole"] and x.get("for") == f.get("for") and x.get("piece") == lid), None)
        if mine is not None:  # its size waits on the maker already: one hole, one maker's unknown, said in that note, never a second
            mine["text"] = mine["text"].rstrip(".") + ". It " + said["text"]
            mine["drilled"] = said["figures"]
            mine["missing"] = list(dict.fromkeys((mine.get("missing") or []) + said["missing"]))
        else:  # a tie's hole too: its fixing not stated is the designer's (the tie's own note), the drilling the fabricator's, so two notes
            faults.append({"for": f.get("for"), "with": lid, "piece": lid, "at_m": f["at_m"], "says": said["says"], "waits_on": "maker", "short": SHORT["drilled"], "drilled": said["figures"],
                           "missing": said["missing"], "text": f"{lid}: the {'tie' if f['kind'] == 'tie' else 'hole'} for {f.get('for')} at {f['at_m']:.2f} m " + said["text"]})
    feats.sort(key=lambda f: (f["at_m"], f["kind"]))
    faults += clashes(lid, length, feats, details)
    return {"schema": FEATURES_SCHEMA, "frame": "the piece's own: origin at its start, x along the chord, z the normal of its best plane; points in mm, directions as unit vectors", "features": feats, "not_here": not_here, "faults": faults}


def features_words(piece: dict) -> str:
    fs = (piece.get("making") or {}).get("features") or {}
    out = [f"{piece['id']}: {len(fs.get('features', []))} features to cut or fix"]
    for f in fs.get("features", []):
        if f["kind"] == "notch":
            depth = "depth not stated" if f["depth_mm"] is None else f"{f['depth_mm']:.1f} mm deep"
            how = (f"right across its {f['face']} face ({f['across_mm']:.0f} mm)" if f["through"] else
                   f"stopped in its {f['face']} face ({f['across_mm']:.0f} mm), where {f['other']} ends: {f['stops_mm'][0]:.1f} mm and {f['stops_mm'][1]:.1f} mm from its edges along the slot")
            out.append(f"  {f['at_m']:.3f} m: notch for {f['for']} ({f['other']}) {how}, a slot {f['slot_mm']:.1f} mm wide running {f['skew_deg']:+.1f} degrees from square, so {f['length_mm']:.1f} mm along this piece, {depth} of a {f['pass_mm']:.1f} mm pass"
                       + (f", its bottom {f['bottom_tilt_deg']:.1f} degrees from the face" if f["bottom_tilt_deg"] >= 0.5 else "")
                       + (f"; the other curves {f['play_mm']:.1f} mm through it, and the slot is cut to hold that" if f["play_mm"] >= 0.05 else "")
                       + (f"; {f['other']} stands {f['other_below_face_mm']:.1f} mm below this face" if f["other_below_face_mm"] >= 0.5 else ""))
        elif f["kind"] == "hole":
            size = "" if f.get("diameter_mm") is None else f", {f['diameter_mm']:g} mm" + (" through" if f.get("goes_through") else f" blind, {f['depth_mm']:g} mm deep" if f.get("depth_mm") is not None else "")
            which = f" {f['of'][0]} of {f['of'][1]}" if f.get("of") else (f" x{f['count']}" if f.get("count") else "")
            out.append(f"  {f['at_m']:.3f} m: hole{which} for {f['through']} ({f['for']})" + (f" in its {f['face']} face" if f.get("face") else "")
                       + (f", {f['from_square_deg']:.1f} degrees from square to it, along the span" if f.get("from_square_deg") is not None else "") + size
                       + (f"; not stated: {', '.join(f['not_stated'])}" if f.get("not_stated") else ""))
        elif f["kind"] == "tie":
            size = "" if f.get("diameter_mm") is None else f", {f['diameter_mm']:g} mm" + (" through" if f.get("goes_through") else f" blind, {f['depth_mm']:g} mm deep" if f.get("depth_mm") is not None else "")
            out.append(f"  {f['at_m']:.3f} m: tie {f['for']} to {f['to']}" + (f" ({f['holds']})" if f.get("holds") else "") + f", leaving by its {f['face']} face {f['from_square_deg']:.1f} degrees from square, {f['length_mm']:.0f} mm to the block" + size
                       + (f"; not stated: {', '.join(f['not_stated'])}" if f.get("not_stated") else ""))
        elif f["kind"] == "end_cut":
            out.append(f"  its {f['end']}: cut {f['in_plane_deg']:+.1f} degrees in its plane and {f['out_of_plane_deg']:+.1f} out of it from square")
        elif f["kind"] == "binding":
            out.append(f"  {f['at_m']:.3f} m: bound to {f['other']} ({f['for']})" + (f" over {f['over_m']:g} m" if isinstance(f.get("over_m"), (int, float)) else "") + " as they lie: nothing is cut on this piece for it")
        elif f["kind"] == "foot":
            out.append(f"  its {f['end']}: foot {f['for']}, " + (_detail_words(f["detail"]) if f["detail"] else "its detail not stated"))
    for x in fs.get("faults") or []:
        out.append(f"  [{x['says']}] {x['text']}")
    if fs.get("not_here"):
        out.append("  not here: " + "; ".join(fs["not_here"]))
    return "\n".join(out)


# --- the pieces ---------------------------------------------------------------------------


def of(s: Structure, found: list | None = None, book: Book | None = None, making: Book | None = None, details: dict | None = None, cures: bool = True) -> list:
    """Every piece of a structure: one for each line of each module type, with its copies. `found` is meetings.find's answer where it has been worked out; `book` the travel book (for a density), `making` the making book.
    `cures` false: no fault's cure is tried (machine_features), for the maker's first pass."""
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
        sts_ = _stations(line, FLAT_STEP_M)[1]
        depth_flat = np.array([st.depth_axis for st in sts_], dtype=float) @ rot.T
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
            "making": {**(_making(line, making) or {}), "features": machine_features(s, line, origin, rot, details, cures)},
            "features": feats,
            "open": opened,
            "not_held": missing,
            "places": [_place(flat, lines[x], sense, [st.s for st in sts_], depth_flat) for x, sense in group],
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
    try:
        has_travel_book = travel_book() is not None
    except Exception:  # noqa: BLE001 - a faulty travel book is refused by the travel check, in its own words
        has_travel_book = True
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
        if mk is None or "says" not in mk:  # only the features, where there is no making book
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
            lines.append("  its mass is not given: " + ("the travel book holds no timber density (timber.density_kg_m3)" if has_travel_book else
                                                          "there is no travel book here, so the timber's density (timber.density_kg_m3) is unknown"))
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


def hardware(s: Structure, details: dict | None) -> dict:
    """The hardware a design states, counted by catalogue id, and what is not stated or not in the catalogue: {"count": {id: n}, "words": {id: what it is}, "unstated": {kind: [names]}, "unknown_ids": [words]}."""
    count, words, unstated, unknown_ids = {}, {}, {}, []
    cat = details or {}

    def tally(kind: str, ident: str, n: int, where: str) -> None:
        entry = cat.get(kind, {}).get(ident)
        if entry is None:
            unknown_ids.append(f"{where} names {kind[:-1]} {ident!r}, which " + ("the catalogue does not hold" if details is not None else "no catalogue of hardware (book/details.json) holds"))
            return
        count[ident] = count.get(ident, 0) + n
        words[ident] = {"bolts": "bolt", "fixings": entry.get("what") or "fixing", "shoes": entry.get("what") or "shoe", "anchors": entry.get("what") or "anchor", "hangers": entry.get("what") or "hanger", "clips": entry.get("what") or "clip"}[kind]

    for m in s.meetings:
        if not isinstance(m, dict):
            continue
        if m.get("with") is not None:
            n = m.get("count")
            if isinstance(n, int) and not isinstance(n, bool) and n >= 1:
                tally("bolts", m["with"], n, m.get("id"))
            else:
                unstated.setdefault("bolted meeting whose number of bolts is not stated", []).append(m.get("id"))
        elif m.get("what") == "bolted":
            unstated.setdefault("bolted meeting whose bolt is not stated", []).append(m.get("id"))
    for c in s.cables:
        if not isinstance(c, dict):
            continue
        n = 2 if c.get("kind") == "along" else sum(1 for e in c.get("ends") or [] if isinstance(e, dict) and e.get("line"))
        if not n:
            continue
        if c.get("fixing"):
            tally("fixings", c["fixing"], n, c.get("id"))
        else:
            unstated.setdefault("cable whose fixing is not stated", []).append(c.get("id"))
    for t in ties_of(s):
        named = tie_fixing(t)
        if named and named in (cat.get("anchors") or {}):
            tally("anchors", named, 1, t.get("id"))
        elif named:
            tally("fixings", named, 1, t.get("id"))
        else:
            unstated.setdefault("tie whose fixing is not stated", []).append(t.get("id"))
    for c in s.containers:
        if not isinstance(c, dict) or not isinstance(c.get("on"), dict) or c["on"].get("line") is None:
            continue
        mass = float(c["volume_l"]) * SOIL_WET_KG_PER_L if isinstance(c.get("volume_l"), (int, float)) else None
        entry = next((h for h in sorted((cat.get("hangers") or {}).values(), key=lambda h: h["holds_kg"]) if mass is not None and h["holds_kg"] >= mass), None)
        if entry is not None:
            tally("hangers", entry["id"], 1, c.get("id"))
        else:
            unstated.setdefault("container whose hanger the catalogue does not hold", []).append(c.get("id"))
    for f in s.feet:
        d = f.get("detail") if isinstance(f, dict) else None
        if isinstance(d, dict) and d.get("shoe"):
            tally("shoes", d["shoe"], 1, f.get("id"))
    return {"count": dict(sorted(count.items())), "words": words, "unstated": unstated, "unknown_ids": unknown_ids}


def shop_work(s: Structure) -> list:
    """The stretches bound in the shop (a fork's flank glued to its parent's over a stated run): each with its glued area, the run times the narrower of the two faces that meet."""
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    out = []
    for m in s.meetings:
        if not isinstance(m, dict) or m.get("what") != "bound":
            continue
        where = made_where(s, m)
        if not (where["stated"] and where["made"] == "shop"):  # glued only where the design says so
            continue
        try:
            (a, at_a), (b, at_b) = ((e["line"], float(e["at_m"])) for e in m["joins"])
            la, lb = lines[a], lines[b]
        except (KeyError, TypeError, ValueError):
            continue
        sa, sb = la.path.station_at(at_a), lb.path.station_at(at_b)
        t = np.asarray(sa.tangent, dtype=float)
        d = np.asarray(sb.point, dtype=float) - np.asarray(sa.point, dtype=float)
        d = d - np.dot(d, t) * t
        over = m.get("over_m")
        if np.linalg.norm(d) < 1e-9 or not isinstance(over, (int, float)):
            out.append({"meeting": m.get("id"), "pieces": [a, b], "over_m": over, "glued_area_m2": None, "why": "the run, or which flanks meet, is not stated"})
            continue
        e = _unit(np.cross(t, _unit(d)))
        face = 2.0 * min(_extent(sa, (la.width, la.depth), e), _extent(sb, (lb.width, lb.depth), e))
        out.append({"meeting": m.get("id"), "pieces": [a, b], "over_m": float(over), "face_mm": round(face * 1000.0, 1), "glued_area_m2": round(float(over) * face, 4), "why": None})
    return out


def schedule(s: Structure, pieces: list, folder=None, details: dict | None = None) -> dict:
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

    rows, lamella_m, in_way, costs = [], {}, [], []
    for p in pieces:
        n, mk = len(p["copies"]), p["making"]
        plan = mk.get("plan") if mk else None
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
    if not any((p["making"] or {}).get("plan") for p in pieces):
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
        for x in ((p.get("making") or {}).get("features") or {}).get("faults") or []:
            if x["says"] == "no" and x["text"] not in in_way:
                in_way.append(x["text"])
            elif x["says"] != "no" and x["text"] not in costs:
                costs.append(x["text"])
    kit = hardware(s, details)
    for key, names in kit["unstated"].items():
        add(unknown, key, names)
    if kit["unknown_ids"]:
        add(unknown, "hardware the catalogue does not hold", kit["unknown_ids"])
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
    shop = shop_work(s)
    totals["hardware"] = kit["count"]
    lines_by = {m.id: m for m in s.lines}
    tied = [(t, tie_geometry(lines_by[t["line"]], t) if t.get("line") in lines_by else None) for t in ties_of(s)]
    totals["ties"] = {"count": len(tied), "to": sorted({str(t.get("to")) for t, _ in tied}),
                      "length_m": None if any(g is None for _, g in tied) else round(sum(g["length_m"] for _, g in tied), 3)}
    named = [tie_fixing(t) for t, _ in tied]
    totals["ties"]["fixings"] = {"stated": sum(1 for x in named if x), "not_stated": sum(1 for x in named if not x)}
    hung = [c for c in s.containers if isinstance(c, dict)]
    totals["containers"] = {"count": len(hung), "volume_l": None if any(not isinstance(c.get("volume_l"), (int, float)) for c in hung) else round(sum(float(c["volume_l"]) for c in hung), 1)}
    runs = {}
    for r in s.routes:
        for leg in (r.get("along") or []) if isinstance(r, dict) else []:
            if isinstance(leg, dict) and leg.get("line") in lines_by:
                length = structure.as_filed(lines_by[leg["line"]]).path.length
                a = 0.0 if leg.get("from_m") is None else float(leg["from_m"])
                b = length if leg.get("to_m") is None else float(leg["to_m"])
                runs[leg.get("as") or "not stated"] = runs.get(leg.get("as") or "not stated", 0.0) + abs(b - a)
    totals["routes"] = {"count": len([r for r in s.routes if isinstance(r, dict)]), "length_m_by_as": {k: round(v, 3) for k, v in sorted(runs.items())}}
    totals["shop_glued_area_m2"] = None if any(w["glued_area_m2"] is None for w in shop) else round(sum(w["glued_area_m2"] for w in shop), 4)
    return {"schema": SCHEDULE_SCHEMA, "of": s.name, "verdict": verdict, "in_the_way": in_way, "unknown": unknown, "for_an_engineer": engineer, "notes": state, "rows": rows, "totals": totals,
            "hardware": [{"id": k, "what": kit["words"][k], "count": v} for k, v in kit["count"].items()], "shop_work": shop, "costs": costs, "not_here": list(NOT_HERE_SCHEDULE)}


def schedule_words(sc: dict) -> str:
    def some(names: list) -> str:
        return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")

    if sc["verdict"] == VERDICTS[0]:
        head = f"Not fit to send: {'; '.join(sc['in_the_way'])}."
    elif sc["verdict"] == VERDICTS[1]:
        many = {"lap whose depth of cut is not stated": "laps whose depth of cut is not stated", "foot whose detail is not stated": "feet whose detail is not stated",
                "bolted meeting whose bolt is not stated": "bolted meetings whose bolt is not stated", "bolted meeting whose number of bolts is not stated": "bolted meetings whose number of bolts is not stated",
                "cable whose fixing is not stated": "cables whose fixing is not stated", "tie whose fixing is not stated": "ties whose fixing is not stated"}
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
    mass = "mass not given (no timber density: timber.density_kg_m3 in the travel book)" if t["mass_kg"] is None else f"{t['mass_kg']:.0f} kg"
    lines += ["", f"{t['pieces']} pieces, {t['distinct_pieces']} distinct; {t['timber_m3']:.3f} m3 of timber; lamellae: {buy}; {glue}, {area}; {mass}."]
    for x in sc.get("costs") or []:
        lines.append(f"Costs: {x}.")
    ties = (sc.get("totals") or {}).get("ties") or {}
    if ties.get("count"):
        lines.append(f"Ties: {ties['count']} to {' and '.join(ties['to'])}, " + ("their lengths not all known." if ties["length_m"] is None else f"{ties['length_m']:.2f} m from the timber to the block all told."))
    if ties.get("count") and (ties.get("fixings") or {}).get("not_stated"):
        lines.append(f"  {ties['fixings']['not_stated']} of them with no fixing stated.")
    hung = (sc.get("totals") or {}).get("containers") or {}
    if hung.get("count"):
        lines.append(f"Containers: {hung['count']}, " + ("not all saying how much they hold." if hung["volume_l"] is None else f"{hung['volume_l']:g} litres of soil all told."))
    runs = (sc.get("totals") or {}).get("routes") or {}
    if runs.get("count"):
        lines.append(f"Routes: {runs['count']}, " + ", ".join(f"{v:.2f} m {k}" for k, v in runs["length_m_by_as"].items()) + ".")
    if sc.get("hardware"):
        lines.append("Hardware: " + ", ".join(f"{h['id']} {h['what']} x {h['count']}" if h["what"] != "bolt" else f"{h['id']} bolt x {h['count']}" for h in sc["hardware"]) + ".")
    for w in sc.get("shop_work") or []:
        lines.append(f"Shop work: {w['meeting']}, {' and '.join(w['pieces'])} glued flank to flank" + (f" over {w['over_m']:.2f} m, {w['glued_area_m2']:.3f} m2 glued ({w['face_mm']:.0f} mm face)." if w["glued_area_m2"] is not None else f": {w['why']}."))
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
    wrong = sorted(set(opts) - {"piece", "json", "schedule", "features", "model"})
    if len(args) != 1 or wrong:
        print(f"bower.pieces does not know {', '.join('--' + w for w in wrong)}." if wrong else __doc__.split("\n\n")[1])
        return 2
    if opts.get("model"):  # the model as solids, to be seen in 3D: .glb or .json
        from . import model

        try:
            s = structure.read(args[0], sound=False)
            told = model.write(s, opts["model"], details_book(), folder=args[0])
        except (StructureError, BookError) as error:
            print(error)
            return 1
        print(f"{opts['model']}: {told['bodies']} bodies (" + ", ".join(f"{k} {v}" for k, v in told["by_kind"].items()) + f"), {told['triangles']} triangles, {told['bytes']} bytes")
        return 0
    try:
        s = structure.read(args[0], sound=False)
        pieces = of(s, book=travel_book(), making=making_book(), details=details_book())
    except (StructureError, BookError) as error:
        print(error)
        return 1
    if opts.get("piece"):
        pieces = [p for p in pieces if opts["piece"] in p["copies"]]
        if not pieces:
            print(f"There is no line {opts['piece']!r} in {s.name}.")
            return 1
    if "schedule" in opts:
        sc = schedule(s, pieces, args[0], details_book())
        print(json.dumps(sc, indent=1) if "json" in opts else schedule_words(sc))
        return 0
    if "features" in opts and "json" not in opts:
        print("\n".join(features_words(p) for p in pieces))
        return 0
    print(json.dumps(pieces, indent=1) if "json" in opts else words(pieces))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
