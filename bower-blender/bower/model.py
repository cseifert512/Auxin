"""The model as solids, from the same source as the pieces output: to be seen in 3D.

    python -m bower.pieces <folder> --model=<out.glb>     binary glTF 2.0, one mesh a body
    python -m bower.pieces <folder> --model=<out.json>    the same bodies as plain JSON (bower.model/1)

A body is one thing, in site coordinates, metres:

    timber   a piece's section swept along its centre line with its true faces and turn, ends closed,
             at stations no further apart than STEP_M and closer where it curves (TURN_DEG)
    notch    a lap's slot volume in one piece: the slot's width, across the piece along the other
             timber's run, from the floor of the cut to the piece's face; both halves of a lap share
             the floor, so they are seen to meet
    hole     a cylinder through (or into) its piece, along its axis
    tie      a thin rod from where the tie leaves its timber to the block's point
    end_cut  a thin plate on the plane of a stated end cut
    shoe     a marker box at a foot whose shoe is stated
    cable    a thin tube along a cable or across a span
    block    a block (a wall) as its box
    place    a place as its box, up to its headroom
    container  soil hung on a timber, as its box out from the face it hangs on (`from`, `until` where given)
    route    a thin tube along each stretch of a route: in its groove, along the middle, or on the face
    channel  a route's groove down a face, as its volume (a cut, shown as the cuts are)

Where the design has phases, the model holds its years (`years`: id, year, name, and `covered_m`,
how far the plants' routes are covered that year when slow, where that is known). A body of a line
the file gives a life says `from` and `until` (phase ids), and these belong to one year (`year`):

    cover    a plant's route as far as it is covered that year: as broad and deep as the plants' voice says
             it stands (`breadth_m`, `depth_m`): its base figure along the first `bearing_m` metres from its
             bed (wood old enough for side shoots), tapering to its tip figure by the end, its tip figure all
             along where `bearing_m` is 0; opening at the bed from its tip figure to its base figure over as many
             metres as it is broad (this tool's own drawing of shoots leaving one crown); else a thin tube COVER_RADIUS_M round it. Nothing of it goes below
             the ground under it, or below the underside of the container it grows in unless its route does.
             It says the plant's kind (`taxon`) and what it climbs first (`climbs`). `pace` slow, and fast
             where that differs (the plants' voice's plants.cover, as the sketch's --years reads it; where
             there is none, no cover, and `extras` says so)
    stem     a trained stem swept at its thickness that year (the notes' figure, else as bought)
    plant    a small marker at each bed with a plant

Cuts are shown as volumes, not cut from the timber: there is no boolean cutting, and the file says
so. Positions are rounded to 0.1 mm, triangles are indexed; a body is written the same, to the byte,
each time it is written from the same structure.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

from . import structure
from .structure import Structure

SCHEMA = "bower.model/1"
STEP_M = 0.25  # a timber is swept through stations no further apart than this
TURN_DEG = 3.0  # and closer where its centre line turns more than this between two
ROUTE_RADIUS_M = 0.008  # a route whose diameter is not stated is drawn this thick
ROUND_M = 4  # positions to 0.1 mm
ROD_SIDES = 8  # a hole, a tie or a cable is a prism of this many sides
CABLE_RADIUS_M = 0.003  # the least a cable's tube is drawn, where its diameter is smaller or not given
TIE_RADIUS_M = 0.005  # a tie's rod
HOLE_RADIUS_M = 0.006  # a hole whose diameter is not stated
COVER_RADIUS_M = 0.04  # a plant's cover, drawn as a tube this far round its route
COVER_CHECK = "plants.cover"  # the plants' voice's measure of how far each plant's route is covered by each year (what the sketch's --years reads)
OFF_CHECK = "plants.off"  # the plants' voice's word on what a plant in a container lives on once the container comes off
STEM_STEP_M = 0.05  # a trained stem is sampled this far apart
STEM_SIDES = 8
COVER_SIDES = 6
FOLIAGE_SIDES = 12  # a cover drawn as broad as it stands is an ellipse of this many sides
THIN_M = 0.1  # a cover or a stem keeps a point of its run no closer than this to the last kept, unless its run turns there
THIN_TURN_DEG = 8.0
PLANT_MARKER_M = (0.15, 0.15)  # a plant's marker at its bed: across, up
PLATE_M = 0.002  # an end cut's plate
SHOE_M = (0.12, 0.12, 0.05)  # a shoe's marker box: across, across, up
COLOURS = {  # fixed per kind: a pale wood, cuts dark, cables steel, blocks and places pale grey
    "timber": [0.86, 0.74, 0.55],
    "notch": [0.22, 0.16, 0.12],
    "hole": [0.12, 0.10, 0.09],
    "end_cut": [0.30, 0.22, 0.16],
    "tie": [0.55, 0.57, 0.60],
    "shoe": [0.35, 0.36, 0.38],
    "cable": [0.62, 0.65, 0.68],
    "block": [0.82, 0.82, 0.80],
    "place": [0.90, 0.90, 0.88],
    "cover": [0.30, 0.62, 0.25],
    "stem": [0.45, 0.33, 0.20],
    "plant": [0.20, 0.50, 0.20],
    "container": [0.55, 0.42, 0.30],
    "route": [0.20, 0.45, 0.75],
    "channel": [0.22, 0.16, 0.12],
}
MORE = ("from", "until", "year", "pace", "length_m", "breadth_m", "depth_m", "bearing_m", "taxon", "climbs", "diameter_mm", "ends", "fit", "name", "threaded", "diameter_stated")  # what a body may say beyond its shape, where it says it
SHAPE = ("id", "kind", "of", "color", "positions", "indices")  # what every body says: with MORE, every key a body may carry (a test holds bodies() to it)
EXTRAS = {"schema": SCHEMA, "units": "m", "frame": "site", "cuts": "cuts are shown as volumes, not cut from the timber"}


# --- shapes ---------------------------------------------------------------------------------

def _unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else v


def _volume(positions: np.ndarray, tris: np.ndarray) -> float:
    a, b, c = positions[tris[:, 0]], positions[tris[:, 1]], positions[tris[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _closed(rings: list) -> tuple[np.ndarray, np.ndarray]:
    """A closed solid through rings of points (each ring the same count, in the same turning order): its sides, and its two ends capped.
    The triangles are turned so they face outward."""
    k = len(rings[0])
    pts = np.array([p for ring in rings for p in ring], dtype=float)
    tris = []
    for r in range(len(rings) - 1):
        for i in range(k):
            a, b = r * k + i, r * k + (i + 1) % k
            c, d = a + k, b + k
            tris += [(a, b, d), (a, d, c)]
    first, last = 0, (len(rings) - 1) * k
    for i in range(1, k - 1):  # a fan over each end
        tris.append((first, first + i + 1, first + i))
        tris.append((last, last + i, last + i + 1))
    tris = np.array(tris, dtype=np.int64)
    if _volume(pts, tris) < 0.0:
        tris = tris[:, [0, 2, 1]]
    return pts, tris


def _box(corners) -> tuple[np.ndarray, np.ndarray]:
    """A box from its eight corners: four of one end in turning order, then the four of the other."""
    c = [np.asarray(x, dtype=float) for x in corners]
    return _closed([c[:4], c[4:]])


def _prism(a, b, radius: float, sides: int = ROD_SIDES) -> tuple[np.ndarray, np.ndarray] | None:
    """A thin prism from point a to point b."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    t = b - a
    if np.linalg.norm(t) < 1e-6:
        return None
    t = _unit(t)
    u = _unit(np.cross(t, [0.0, 0.0, 1.0] if abs(t[2]) < 0.9 else [1.0, 0.0, 0.0]))
    v = np.cross(t, u)
    ring = [radius * (math.cos(2 * math.pi * i / sides) * u + math.sin(2 * math.pi * i / sides) * v) for i in range(sides)]
    return _closed([[a + r for r in ring], [b + r for r in ring]])


def _tube(points: list, radius: float, sides: int = ROD_SIDES) -> tuple[np.ndarray, np.ndarray] | None:
    """A thin tube along a polyline, its rings square to the bisector at each point."""
    pts = [np.asarray(p, dtype=float) for p in points]
    pts = [p for k, p in enumerate(pts) if k == 0 or np.linalg.norm(p - pts[k - 1]) > 1e-6]
    if len(pts) < 2:
        return None
    rings, u = [], None
    for k, p in enumerate(pts):
        t = _unit((pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]))
        if u is None:
            u = _unit(np.cross(t, [0.0, 0.0, 1.0] if abs(t[2]) < 0.9 else [1.0, 0.0, 0.0]))
        u = _unit(u - np.dot(u, t) * t)  # carried along, so the tube does not twist
        v = np.cross(t, u)
        rings.append([p + radius * (math.cos(2 * math.pi * i / sides) * u + math.sin(2 * math.pi * i / sides) * v) for i in range(sides)])
    return _closed(rings)


def timber_stations(line) -> list:
    """Where a timber is swept: each end, every STEP_M at most, and closer where its centre line turns more than TURN_DEG between two."""
    path = line.path
    out, s_ = [0.0], 0.0
    while s_ < path.length - 1e-9:
        step = min(STEP_M, path.length - s_)
        t0 = np.asarray(path.station_at(s_).tangent)
        while step > 0.005 and math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(t0, path.station_at(s_ + step).tangent)))))) > TURN_DEG:
            step /= 2.0
        s_ = min(path.length, s_ + step)
        out.append(s_)
    return out


def timber_body(line) -> tuple[np.ndarray, np.ndarray]:
    """A timber's section swept along its centre line, with the faces and turn its stations give (the frame the features use), ends closed."""
    filed = structure.as_filed(line)
    rings = []
    for s_ in timber_stations(filed):
        st = filed.path.station_at(s_)
        p, w, d = np.asarray(st.point), np.asarray(st.width_axis) * filed.width / 2.0, np.asarray(st.depth_axis) * filed.depth / 2.0
        rings.append([p + w + d, p - w + d, p - w - d, p + w - d])
    return _closed(rings)


# --- the bodies -----------------------------------------------------------------------------

def _site(place: dict):
    r, o = np.asarray(place["rotation"], dtype=float), np.asarray(place["origin_m"], dtype=float)
    return (lambda p_mm: r @ (np.asarray(p_mm, dtype=float) / 1000.0) + o), (lambda v: r @ np.asarray(v, dtype=float))


def notch_said(f: dict) -> dict:
    """What a notch's body says it is: cut to the curve (drawn from its walls) or a straight slot (a box as wide as the slot the check measures, the shadow it drops through included)."""
    curve = f.get("fit") == "curve" and (f.get("rows") or 0) >= 2
    return {"fit": "curve" if curve else "slot", "name": "notch (cut to the curve)" if curve else "notch (straight slot)"}


def _feature_bodies(f: dict, at, way, line, flip: bool) -> list:
    """The bodies of one feature of a piece, put where one copy of it stands (`at`: a point in mm in the piece's frame to site; `way`: a direction)."""
    out = []
    walls, rows, per = f.get("walls") or {}, f.get("rows") or 0, f.get("per_row") or 0
    if f["kind"] == "notch" and f.get("fit") == "curve" and rows >= 2 and per >= 2 and len(walls.get("plus") or []) == len(walls.get("minus") or []) == rows * per:
        # cut to the curve: drawn from the walls its record carries, station by station; each ring runs up the plus wall from the floor, across the top and down the minus wall,
        # so the rings make the two walls, the floor and the top, and the first and last close its ends: every wall sample is a corner of it
        rings = [[at(p) for p in walls["plus"][r * per:(r + 1) * per]] + [at(p) for p in reversed(walls["minus"][r * per:(r + 1) * per])] for r in range(rows)]
        out.append(("notch", _closed(rings)))
    elif f["kind"] == "notch":
        q, n, run = at(f["bottom_centre_mm"]), _unit(way(f["normal"])), _unit(way(f["run"]))
        e2 = _unit(np.cross(n, run))
        depth = (f["depth_mm"] if f["depth_mm"] is not None else f["pass_mm"] / 2.0) / 1000.0
        half_run = f["across_mm"] / 2000.0 / max(1e-6, abs(math.cos(math.radians(f["skew_deg"]))))
        lo, hi = -half_run, half_run
        if not f["through"] and f.get("ends_at_mm") is not None:
            end = f["ends_at_mm"] / 1000.0
            lo, hi = (-half_run, end) if end > 0 else (end, half_run)
        w = f["slot_mm"] / 2000.0
        foot = [q + a * run + b * e2 for a, b in ((lo, -w), (hi, -w), (hi, w), (lo, w))]
        out.append(("notch", _box(foot + [c + depth * n for c in foot])))
    elif f["kind"] in ("hole", "tie", "hanger") and f.get("centre_mm") is not None and f.get("axis") is not None and (f["kind"] != "hanger" or f.get("diameter_mm")):
        axis = _unit(way(f["axis"]))
        if f["kind"] == "tie":
            start = at(f["entry_mm"])
            out.append(("tie", _prism(start, start + axis * f["length_mm"] / 1000.0, TIE_RADIUS_M)))
        else:
            radius = (f["diameter_mm"] / 2000.0) if f.get("diameter_mm") else HOLE_RADIUS_M
            if f.get("entry_mm") is not None:  # a fixing's hole: in from its face, through or to its depth
                entry = at(f["entry_mm"])
                length = f["depth_mm"] / 1000.0 if f.get("depth_mm") else 2.0 * float(np.linalg.norm(entry - at(f["centre_mm"])))
                out.append(("hole", _prism(entry, entry + axis * length, radius)))
            else:  # a bolt's hole: through the piece, centred on its middle
                c, half = at(f["centre_mm"]), (f.get("depth_mm") or 100.0) / 2000.0
                out.append(("hole", _prism(c - axis * half, c + axis * half, radius)))
    elif f["kind"] == "end_cut":
        filed = structure.as_filed(line)
        s_ = 0.0 if f["end"] == "start" else filed.path.length
        st = filed.path.station_at(s_)
        n = _unit(way(f["normal"]))
        u = _unit(np.cross(n, st.depth_axis)) if np.linalg.norm(np.cross(n, st.depth_axis)) > 1e-6 else _unit(st.width_axis)
        v = np.cross(n, u)
        size = 0.6 * max(filed.width, filed.depth)
        p = np.asarray(st.point)
        sq = [p + a * size * u + b * size * v for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append(("end_cut", _box(sq + [c + PLATE_M * n for c in sq])))
    elif f["kind"] == "foot" and f.get("shoe"):
        filed = structure.as_filed(line)
        st = filed.path.station_at(0.0 if f["end"] == "start" else filed.path.length)
        p = np.asarray(st.point)
        a, b, h = SHOE_M
        sq = [p + np.array([x * a / 2.0, y * b / 2.0, -h]) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        out.append(("shoe", _box(sq + [c + np.array([0.0, 0.0, h]) for c in sq])))
    return [(k, mesh) for k, mesh in out if mesh is not None]


def _container(c: dict, lines: dict):
    """A container's box: its size (across, out, up, mm) where given, else a cube of its volume, out from the face of its timber it hangs on (else on top of it)."""
    on = c.get("on")
    if not isinstance(on, dict) or on.get("line") not in lines or not isinstance(on.get("at_m"), (int, float)):
        return None
    line = lines[on["line"]]
    st = line.path.station_at(min(max(float(on["at_m"]), 0.0), line.path.length))
    if isinstance(c.get("size_mm"), list) and len(c["size_mm"]) == 3:
        w, d, h = (float(x) / 1000.0 for x in c["size_mm"])
    elif isinstance(c.get("volume_l"), (int, float)) and c["volume_l"] > 0:
        w = d = h = (float(c["volume_l"]) / 1000.0) ** (1.0 / 3.0)
    else:
        return None
    side = on.get("side")
    if side in structure.SIDES:
        which, sign = structure.SIDES[side]
        out = np.asarray(st.depth_axis if which == "depth" else st.width_axis) * sign
        half = (line.depth if which == "depth" else line.width) / 2.0
    else:
        out, half = np.array([0.0, 0.0, 1.0]), max(line.width, line.depth) / 2.0
    up = np.array([0.0, 0.0, 1.0]) if abs(float(np.dot(out, [0.0, 0.0, 1.0]))) < 0.9 else _unit(np.asarray(st.tangent))
    across = _unit(np.cross(up, out))
    up = np.cross(out, across)
    base = np.asarray(st.point) + out * half
    foot = [base + a * w / 2.0 * across + b * h / 2.0 * up for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return _box(foot + [q + out * d for q in foot])


def _route_stretch(r: dict, leg: dict, lines: dict) -> list:
    """A route's stretch along a timber: a tube in its groove (and the groove as a volume) for a channel, along the middle for a bore, on the face for a clipped run."""
    line = lines.get(leg.get("line")) if isinstance(leg, dict) else None
    if line is None:
        return []
    length = line.path.length
    a = 0.0 if leg.get("from_m") is None else min(max(float(leg["from_m"]), 0.0), length)
    b = length if leg.get("to_m") is None else min(max(float(leg["to_m"]), 0.0), length)
    if abs(b - a) < 1e-4:
        return []
    radius = float(r["diameter_mm"]) / 2000.0 if isinstance(r.get("diameter_mm"), (int, float)) else ROUTE_RADIUS_M
    face, as_ = leg.get("face"), leg.get("as")
    n = max(2, int(math.ceil(abs(b - a) / 0.1)) + 1)
    sts = [line.path.station_at(a + (b - a) * k / (n - 1)) for k in range(n)]
    if as_ == "bore" or face not in structure.SIDES:
        mesh = _tube([np.asarray(st.point) for st in sts], radius)
        return [("route", mesh)] if mesh is not None else []
    which, sign = structure.SIDES[face]
    half = (line.depth if which == "depth" else line.width) / 2.0
    outs = [np.asarray(st.depth_axis if which == "depth" else st.width_axis) * sign for st in sts]
    if as_ == "channel":
        g = radius + 0.002
        mesh = _tube([np.asarray(st.point) + o * (half - g) for st, o in zip(sts, outs)], radius)
        rings = []
        for st, o in zip(sts, outs):
            x = np.asarray(st.width_axis if which == "depth" else st.depth_axis) * g
            q = np.asarray(st.point) + o * half
            rings.append([q + x, q - x, q - x - o * 2.0 * g, q + x - o * 2.0 * g])
        out = [("route", mesh)] if mesh is not None else []
        return out + [("channel", _closed(rings))]
    mesh = _tube([np.asarray(st.point) + o * (half + radius) for st, o in zip(sts, outs)], radius)
    return [("route", mesh)] if mesh is not None else []


def _cable_points(s: Structure, cable: dict, lines: dict) -> list | None:
    if cable.get("kind") == "span":
        ends = cable.get("ends") or []
        pts = []
        for e in ends:
            if isinstance(e, dict) and e.get("line") in lines and isinstance(e.get("at_m"), (int, float)):
                pts.append(lines[e["line"]].path.station_at(float(e["at_m"])).point)
            elif isinstance(e, (list, tuple)) and len(e) == 3:
                pts.append(e)
        return pts if len(pts) == 2 else None
    line = lines.get(cable.get("line"))
    if line is None:
        return None
    a = 0.0 if cable.get("from_m") is None else float(cable["from_m"])
    b = line.path.length if cable.get("to_m") is None else float(cable["to_m"])
    side, off = cable.get("side"), float(cable.get("off_m") or 0.0)
    out = []
    n = max(2, int(math.ceil(abs(b - a) / 0.1)) + 1)
    for k in range(n):
        st = line.path.station_at(a + (b - a) * k / (n - 1))
        p = np.asarray(st.point)
        if side in structure.SIDES:
            which, sign = structure.SIDES[side]
            axis = np.asarray(st.depth_axis if which == "depth" else st.width_axis) * sign
            p = p + axis * ((line.depth if which == "depth" else line.width) / 2.0 + off)
        out.append(p)
    return out


class Bodies(list):
    """The bodies of a model, a list as before, carrying the design's years (`years`, [] where it has none) and what is said once of them all (`extras`)."""

    years: list
    extras: dict


def _life(s: Structure, line_id) -> dict:
    """When a line is there, where the file gives it a life: {"from": phase} and/or {"until": phase}; {} where it is there always."""
    stay = (s.line_phases or {}).get(line_id) if isinstance(s.line_phases, dict) else None
    stay = stay.get("phases", stay) if isinstance(stay, dict) else None
    if not isinstance(stay, dict):
        return {}
    return {k: stay[k] for k in ("from", "until") if isinstance(stay.get(k), str)}


def _phases(s: Structure) -> list:
    """The design's phases in order of year: [(id, year, name)]."""
    years = structure.phase_years(s)
    named = {p["id"]: p.get("name") for p in s.phases if isinstance(p, dict) and isinstance(p.get("id"), str)}
    return sorted(((pid, y, named.get(pid) or pid) for pid, y in years.items()), key=lambda t: t[1])


def _route_points(s: Structure, route: list, upto: float) -> tuple[list, float]:
    """A plant's route (the plants' voice's legs) as points from its bed, as far as `upto` metres along it, each leg measured by its own figures; and how far that is."""
    from . import sketch

    pts, done = [], 0.0
    for leg in route:
        if not isinstance(leg, dict) or done >= upto - 1e-9:
            break
        a, b = float(leg.get("from_m") or 0.0), float(leg.get("to_m") or 0.0)
        ends = leg.get("between")
        if leg.get("on") is None and isinstance(ends, list) and len(ends) == 2:
            p0, p1 = (np.asarray(e, dtype=float) for e in ends)
            run = [p0, p1]
        else:
            run = [np.asarray(q, dtype=float) for q in sketch._along(s, leg.get("on"), a, b)]
        if len(run) < 2:
            continue
        chord = np.concatenate([[0.0], np.cumsum([np.linalg.norm(q - p) for p, q in zip(run, run[1:])])])
        nominal = abs(b - a) if abs(b - a) > 1e-9 else float(chord[-1])
        if nominal <= 1e-9 or chord[-1] <= 1e-9:
            continue
        take = min(nominal, upto - done)
        cut = take / nominal * chord[-1]
        k = int(np.searchsorted(chord, cut, side="right"))
        part = run[:k]
        if k < len(run) and cut > chord[k - 1] + 1e-9:
            f = (cut - chord[k - 1]) / (chord[k] - chord[k - 1])
            part = part + [run[k - 1] + f * (run[k] - run[k - 1])]
        pts += part
        done += take
    return pts, done


def _span_of(figure, pace: str) -> dict | None:
    """A cover's breadth or depth for a pace, {"base", "tip"} metres, where the plants' voice gives both; else None."""
    x = figure.get(pace) if isinstance(figure, dict) else None
    if isinstance(x, dict) and all(isinstance(x.get(k), (int, float)) and not isinstance(x.get(k), bool) and x[k] >= 0 for k in ("base", "tip")):
        return {"base": round(float(x["base"]), 4), "tip": round(float(x["tip"]), 4)}
    return None


def _bearing_of(reach: dict, pace: str) -> float:
    """How many metres from its bed a plant's wood is old enough to carry side shoots that year, at a pace (the plants' voice's bearing_m); 0 where it gives none."""
    x = (reach.get("bearing_m") or {}).get(pace) if isinstance(reach.get("bearing_m"), dict) else None
    return max(0.0, float(x)) if isinstance(x, (int, float)) and not isinstance(x, bool) else 0.0


def _air_first(route: list) -> float:
    """How far a route runs across the air from its bed before it first takes hold of something (its leading legs on nothing), in metres."""
    air = 0.0
    for leg in route or []:
        if not isinstance(leg, dict) or leg.get("on") is not None:
            break
        air += abs(float(leg.get("to_m") or 0.0) - float(leg.get("from_m") or 0.0))
    return air


def _cover_says(s: Structure, plant, route: list) -> dict:
    """What a cover body says of whose it is: the plant's kind (`taxon`, as the structure holds it) and what it climbs first (`climbs`, the cable or timber its route first follows)."""
    pl = next((p for p in s.plants if isinstance(p, dict) and p.get("id") == plant), None)
    first = next((leg.get("on") for leg in route or [] if isinstance(leg, dict) and isinstance(leg.get("on"), str)), None)
    if first is None and pl is not None and isinstance(pl.get("climbs"), list) and pl["climbs"]:
        first = pl["climbs"][0]
    return {"taxon": pl.get("taxon") if pl is not None else None, "climbs": first}


def _cover_floor(s: Structure, plant, pts: list, boxes: dict, lines: dict) -> float | None:
    """The least height a plant's cover may come down to: for a plant in a container, the box's underside, or lower where its route itself goes lower; for one in the ground,
    the site's ground (one flat level in this version), else its bed's own height. None where none of these is known."""
    pl = next((p for p in s.plants if isinstance(p, dict) and p.get("id") == plant), None)
    bed = pl.get("bed") if pl is not None else None
    if bed in boxes:
        mesh = _container(boxes[bed], lines)
        if mesh is None:
            return None
        under = float(np.asarray(mesh[0], dtype=float)[:, 2].min())
        low = min((float(p[2]) for p in pts), default=under)
        return min(under, low)
    ground = s.site.get("ground") if isinstance(s.site, dict) else None
    if isinstance(ground, dict) and ground.get("type") == "flat" and isinstance(ground.get("level_m"), (int, float)) and not isinstance(ground.get("level_m"), bool):
        return float(ground["level_m"])
    at = next((b.get("at_m") for b in s.beds if isinstance(b, dict) and b.get("id") == bed), None)
    return float(at[2]) if isinstance(at, (list, tuple)) and len(at) == 3 else None


def _stood(span: dict, at: float, bearing: float, total: float) -> float:
    """How far a cover stands (to each side, or out) `at` metres along its run: its base figure along the first `bearing` metres from its bed (wood old enough to carry
    side shoots), then a straight taper to its tip figure at the end of the run (young growth); its tip figure all along where `bearing` is 0."""
    if bearing <= 1e-9:
        return span["tip"]
    if at <= bearing or total <= bearing + 1e-9:
        return span["base"]
    return span["base"] + (span["tip"] - span["base"]) * (at - bearing) / (total - bearing)


def _floored(mesh, floor: float | None):
    """A cover's solid with no point below `floor` (the ground under it, or a container's underside): leaves do not go underground."""
    if mesh is None or floor is None:
        return mesh
    pts, tris = mesh
    pts = np.array(pts, dtype=float)
    pts[:, 2] = np.maximum(pts[:, 2], floor)
    return pts, tris


def _foliage(pts: list, broad: dict, deep: dict, centres, bearing: float = 0.0, air: float = 0.0) -> tuple[np.ndarray, np.ndarray] | None:
    """A plant's cover as it stands: along its run, an ellipse `broad` to each side across the face it climbs and `deep` out from it, each its base figure along the first
    `bearing` metres from its bed and tapering to its tip figure by the end (_stood), with a ring where the base ends. Out from the face is away from the nearest timber's centre
    line; where that cannot be told (on the middle, or no timber near), the way it was at the last point, else upward. The first `air` metres, from its bed across the air to
    what it climbs, stand as it stands where it first takes hold: a plant's shoots rise from its bed, they do not lie along the air between."""
    pts = [np.asarray(p, dtype=float) for p in pts]
    if len(pts) < 2:
        return None
    run = np.concatenate([[0.0], np.cumsum([np.linalg.norm(q - p) for p, q in zip(pts, pts[1:])])])
    total = max(float(run[-1]), 1e-9)
    if 1e-6 < bearing < total - 1e-6:  # a ring where the older wood ends, so the body turns there
        k = int(np.searchsorted(run, bearing))
        if abs(run[k] - bearing) > 1e-6 and abs(run[k - 1] - bearing) > 1e-6:
            f = (bearing - run[k - 1]) / (run[k] - run[k - 1])
            pts.insert(k, pts[k - 1] + f * (pts[k] - pts[k - 1]))
            run = np.insert(run, k, bearing)
    frames, out_was = [], None
    for k, p in enumerate(pts):
        t = _unit(pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)])
        out = None
        if centres is not None and len(centres):
            near = centres[int(np.argmin(((centres - p) ** 2).sum(axis=1)))]
            o = (p - near) - np.dot(p - near, t) * t
            if np.linalg.norm(o) > 1e-4:
                out = _unit(o)
        if out is None:
            out = out_was if out_was is not None else _unit(np.array([0.0, 0.0, 1.0]) - t[2] * t) if abs(t[2]) < 0.99 else np.array([1.0, 0.0, 0.0])
        out = _unit(out - np.dot(out, t) * t)
        out_was = out
        frames.append((out, np.cross(t, out)))
    hold = next((k for k in range(len(pts)) if run[k] >= air - 1e-6), len(pts) - 1)  # where it first takes hold
    if air > 1e-6:
        if hold == 0 or hold >= len(pts) - 1:
            hold = min(max(hold, 1), len(pts) - 1)
        nxt = min(hold + 1, len(pts) - 1)
        t = _unit(pts[nxt] - pts[hold]) if nxt != hold else _unit(pts[hold] - pts[hold - 1])  # the way it climbs from there, not the way it came across the air
        out = frames[hold][0]
        out = _unit(out - np.dot(out, t) * t) if np.linalg.norm(out - np.dot(out, t) * t) > 1e-4 else frames[min(nxt, len(frames) - 1)][0]
        frames[hold] = (out, np.cross(t, out))
        for k in range(hold):
            frames[k] = frames[hold]
    rise = min(broad["base"], bearing)  # this tool's own drawing: shoots leave the bed from one crown, so the cover opens from its tip figure there to its base figure as far up as it is broad (side shoots at about 45 degrees)
    if rise > 1e-6 and not any(abs(r - rise) < 1e-6 for r in run):
        k = int(np.searchsorted(run, rise))
        if 0 < k < len(pts):
            f = (rise - run[k - 1]) / (run[k] - run[k - 1])
            pts.insert(k, pts[k - 1] + f * (pts[k] - pts[k - 1]))
            frames.insert(k, frames[k - 1])
            run = np.insert(run, k, rise)

    def opened(span: dict, at: float) -> float:
        full = _stood(span, at, bearing, total)
        return full if rise <= 1e-6 or at >= rise else span["tip"] + (full - span["tip"]) * at / rise

    rings = []
    for k, p in enumerate(pts):
        out, across = frames[k]
        b = max(opened(broad, float(run[k])), COVER_RADIUS_M)
        d = max(opened(deep, float(run[k])), COVER_RADIUS_M)
        rings.append([p + out * (d / 2.0) + b * math.cos(2 * math.pi * i / FOLIAGE_SIDES) * across + (d / 2.0) * math.sin(2 * math.pi * i / FOLIAGE_SIDES) * out for i in range(FOLIAGE_SIDES)])
    return _closed(rings)


def _thin(pts: list) -> list:
    """A run's points, those closer than THIN_M to the last kept dropped unless the run turns there by more than THIN_TURN_DEG: on the run still, and as long to within a hair."""
    pts = [np.asarray(p, dtype=float) for p in pts]
    pts = [p for k, p in enumerate(pts) if k == 0 or np.linalg.norm(p - pts[k - 1]) > 1e-6]
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        a, b = _unit(pts[k] - out[-1]), _unit(pts[k + 1] - pts[k])
        turn = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(a, b))))))
        if np.linalg.norm(pts[k] - out[-1]) >= THIN_M or turn > THIN_TURN_DEG:
            out.append(pts[k])
    return out + [pts[-1]]


def _cover_notes(cover: dict | None) -> list:
    if not isinstance(cover, dict) or not any(isinstance(c, dict) and c.get("id") == COVER_CHECK for c in cover.get("checks") or []):
        return []
    return [n for n in cover.get("notes") or [] if isinstance(n, dict) and n.get("check") == COVER_CHECK and isinstance((n.get("figures") or {}).get("by_phase"), dict)
            and (n.get("figures") or {}).get("route")]


def _read_beside(folder):
    """The notes and the plants' voice beside a folder, each None where there is none or it is stale for the folder, by the sketch's own rule for its years."""
    from . import notes as N
    from . import sketch

    if folder is None:
        return None, None, "no folder was given, so no notes or plants' voice were read"
    path = Path(folder) / N.NOTES_FILE
    found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    cover = sketch._cover(folder)
    stale = found is not None and not N.fresh(folder, found)
    if stale or (cover is not None and cover.get("of") not in (None, N.state(folder))):
        return (None if stale else found), None, "the notes or the plants' voice are stale for this state of the folder, so they were not read"
    return found, cover, None


def _container_top(c: dict, lines: dict):
    """The top centre of a container's box: where a plant in it is drawn from (the plants' voice steps a container's plants out to the middle of the box, inside its soil; a plant stands on the soil)."""
    mesh = _container(c, lines)
    if mesh is None:
        return None
    pts = np.asarray(mesh[0], dtype=float)
    top = pts[:, 2].max()
    return np.array([pts[:, 0].mean(), pts[:, 1].mean(), top])


def _in_containers(s: Structure, cover: dict | None) -> dict:
    """Each plant whose bed is a container: {plant id: {"container", "until" (the phase it comes off, or None), "ends": True where its plant, stems and cover go with it, "words"}}.
    Whether they go with it is the plants' voice's to say (plants.off): a no there (nothing joins it to a plant that stays) ends them; a bond to one that stays keeps them on.
    Where the voice has not answered, they end with the box, and say so."""
    boxes = {c.get("id"): c for c in s.containers if isinstance(c, dict)}
    offs = {}
    for n in (cover or {}).get("notes") or []:
        if isinstance(n, dict) and n.get("check") == OFF_CHECK and len(n.get("about") or []) >= 2:
            offs[(n["about"][0], n["about"][1])] = n
    out = {}
    for pl in s.plants:
        if not isinstance(pl, dict) or pl.get("bed") not in boxes:
            continue
        c = boxes[pl["bed"]]
        until = c.get("until") if isinstance(c.get("until"), str) else None
        said = offs.get((c.get("id"), pl.get("id")))
        if until is None:
            ends, words = False, f"{c.get('id')} is not said to come off at a phase" + (f" (it waits on {c['until_bond']})" if c.get("until_bond") else "")
        elif cover is None:
            ends, words = True, f"ends with {c.get('id')}: the plants' voice has not answered, so whether anything joins {pl.get('id')} to a plant that stays is not known"
        elif said is None or said.get("says") == "no":
            ends, words = True, f"ends with {c.get('id')} at {until}: nothing joins {pl.get('id')} to a plant that stays (plants.off)"
        else:
            ends, words = False, f"lives on after {c.get('id')} comes off at {until}, through " + ", ".join(map(str, (said.get("figures") or {}).get("bonds") or [])) + ", if it has taken (plants.off)"
        out[pl.get("id")] = {"container": c.get("id"), "until": until, "ends": ends, "words": words}
    return out


def bodies(s: Structure, details: dict | None = None, folder=None, found: dict | None = None, cover: dict | None = None) -> Bodies:
    """Every body of the model, in a fixed order: timbers by line, each piece's features on each of its copies, cables, blocks, places; then, where the design has
    phases, for each year its plants' cover, its trained stems and a marker at each bed with a plant. A body of a line with a life says `from` and `until`;
    a body of one year says `year`. `folder` is where the notes and the plants' voice are read from, where `found` and `cover` are not given."""
    from . import pieces

    lines = {m.id: structure.as_filed(m) for m in s.lines}
    out = Bodies()
    out.years, out.extras = [], {}

    def add(ident: str, kind: str, of, mesh, **more) -> None:
        pts, tris = mesh
        out.append({"id": ident, "kind": kind, "of": of, "color": COLOURS[kind], "positions": pts, "indices": tris} | {k: v for k, v in more.items() if v is not None})

    for m in s.lines:
        add(m.id, "timber", None, timber_body(m), **_life(s, m.id))
    try:
        made = pieces.of(s, details=details)
    except Exception as error:  # noqa: BLE001 - the pieces' features cannot be worked out: every other body is still drawn, and what is left out said
        if pieces.CUT_RAISES:
            raise
        made = []
        out.extras["features"] = f"no piece's notches, holes or fixings are drawn: this tool could not work them out ({type(error).__name__}: {str(error)[:200]}), its own fault"
    unworked = [x["text"] for p in made for x in ((p.get("making") or {}).get("features") or {}).get("faults") or [] if x.get("short") == pieces.SHORT["cut_unknown"]]
    if unworked:  # one lap the tool could not work out: drawn as cut for itself, or not at all, and said
        out.extras["notches"] = "drawn as this tool could, not as the order cuts them: " + "; ".join(unworked)
    for p in made:
        feats = ((p.get("making") or {}).get("features") or {}).get("features") or []
        for place in p["places"]:
            at, way = _site(place)
            seen = {}
            for f in feats:
                for kind, mesh in _feature_bodies(f, at, way, lines[place["line"]], place["sense"] != "as drawn"):
                    base = f"{place['line']}:{kind}:{f.get('for') or f.get('end') or ''}"
                    seen[base] = seen.get(base, 0) + 1
                    add(base + (f":{seen[base]}" if seen[base] > 1 else ""), kind, place["line"], mesh, **_life(s, place["line"]), **(notch_said(f) if kind == "notch" else {}),
                        **({"threaded": True, "diameter_stated": f.get("diameter_mm") is not None} if f.get("threaded") else {}))  # a cable threaded through: drawn at the model's own radius where the book gives no diameter
    for c in s.cables:
        if not isinstance(c, dict):
            continue
        pts = _cable_points(s, c, lines)
        mesh = _tube(pts, max(CABLE_RADIUS_M, float(c.get("diameter_mm") or 0.0) / 2000.0)) if pts else None
        if mesh is not None:
            add(str(c.get("id")), "cable", None, mesh)
    for c in s.containers:
        mesh = _container(c, lines) if isinstance(c, dict) else None
        if mesh is not None:
            add(str(c.get("id")), "container", c["on"].get("line"), mesh, **{k: c[k] for k in ("from", "until") if isinstance(c.get(k), str)})
    for r in s.routes:
        for k, leg in enumerate((r.get("along") or []) if isinstance(r, dict) else []):
            for kind, mesh in _route_stretch(r, leg, lines):
                add(f"{r.get('id')}:{k + 1}" + (":groove" if kind == "channel" else ""), kind, leg.get("line"), mesh, **_life(s, leg.get("line")))
    for b in s.blocks:
        if isinstance(b, dict) and b.get("at") is not None and b.get("size") is not None:
            add(str(b.get("id")), "block", None, _box(structure.block_box(s, b)))
    for pl in s.places:
        if isinstance(pl, dict) and pl.get("at") is not None and pl.get("size") is not None:
            add(str(pl.get("id")), "place", None, _box(structure.place_box(s, pl)))
    phases = _phases(s)
    if not phases:
        return out
    from . import sketch

    said = None
    if found is None and cover is None:
        found, cover, said = _read_beside(folder)
    covers = _cover_notes(cover)
    centres = np.array([st.point for m in lines.values() for st in (m.path.station_at(m.path.length * k / max(1, int(m.path.length / 0.05))) for k in range(max(1, int(m.path.length / 0.05)) + 1))], dtype=float) if covers else None
    if not covers:
        out.extras["cover"] = "no cover is drawn: " + (said or "the plants' voice gives no cover measure (plants.cover) for this design")
    beds = {b.get("id"): b for b in s.beds if isinstance(b, dict)}
    planted = list(dict.fromkeys(pl.get("bed") for pl in s.plants if isinstance(pl, dict) and pl.get("bed") in beds))
    potted = _in_containers(s, cover)
    boxes = {c.get("id"): c for c in s.containers if isinstance(c, dict)}
    order = {p: k for k, (p, _, _) in enumerate(phases)}

    def gone(plant, pid) -> dict | None:
        """None where a plant in a container is drawn this year; else nothing to draw. Where it is drawn: {} for a plant in the ground, else what to say of its end."""
        life = potted.get(plant)
        if life is None:
            return {}
        c = boxes[life["container"]]
        if isinstance(c.get("from"), str) and c["from"] in order and order[pid] < order[c["from"]]:
            return None
        if life["ends"] and life["until"] in order and order[pid] >= order[life["until"]]:
            return None
        return {"until": life["until"], "ends": life["words"]} if life["until"] else {"ends": life["words"]}

    unsized = []
    for pid, year, name in phases:
        covered = 0.0
        for note in covers:
            figures = note["figures"]
            reach = figures["by_phase"].get(pid)
            if not isinstance(reach, dict):
                continue
            plant = next((a for a in note.get("about") or [] if isinstance(a, str)), "?")
            life = gone(plant, pid)
            if life is None:
                continue
            slow, fast = (float(reach.get(k) or 0.0) for k in ("slow_m", "fast_m"))
            for pace, upto in (("slow", slow), ("fast", fast)):
                if upto <= 0.0 or (pace == "fast" and abs(fast - slow) < 1e-6):
                    continue
                pts, got = _route_points(s, figures["route"], upto)
                if pace == "slow":
                    covered += got
                broad, deep = _span_of(reach.get("breadth_m"), pace), _span_of(reach.get("depth_m"), pace)
                floor = _cover_floor(s, plant, pts, boxes, lines)
                if broad and deep and len(pts) >= 2:  # how broad and deep it stands: a flattened tube, out from the face it climbs
                    bearing = _bearing_of(reach, pace)
                    mesh = _foliage(_thin(pts), broad, deep, centres, bearing=min(bearing, got), air=_air_first(figures["route"]))
                    more = {"breadth_m": broad, "depth_m": deep, "bearing_m": round(bearing, 4)}
                else:
                    mesh, more = (_tube(_thin(pts), COVER_RADIUS_M, COVER_SIDES) if len(pts) >= 2 else None), {}
                if mesh is not None:
                    add(f"{plant}:cover:{pid}:{pace}", "cover", plant, _floored(mesh, floor), year=pid, pace=pace, length_m=round(got, 4), **more,
                        **_cover_says(s, plant, figures["route"]), **life)
        panel = sketch.thickness(s, found, pid)
        for member in s.living_members:
            if not isinstance(member, dict) or not isinstance(member.get("id"), str):
                continue
            life = gone(member.get("plant"), pid)
            if life is None:
                continue
            d, _, _ = sketch._thickness(s, found, pid, member, panel)
            if not d:
                if member["id"] not in unsized:
                    unsized.append(member["id"])
                continue
            try:
                pts = [np.asarray(q[1], dtype=float) for q in structure.stem_points(s, member, d, STEM_STEP_M)]
            except structure.StructureError:
                continue
            mesh = _tube(_thin(pts), d / 2000.0, STEM_SIDES)
            if mesh is not None:
                add(f"{member['id']}:{pid}", "stem", member.get("plant"), mesh, year=pid, diameter_mm=round(float(d), 1), **life)
        for bed_id in planted:
            x, y, z = (float(v) for v in beds[bed_id].get("at_m") or (0.0, 0.0, 0.0))
            a, h = PLANT_MARKER_M
            sq = [np.array([x + i * a / 2.0, y + j * a / 2.0, z]) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            add(f"{bed_id}:plant:{pid}", "plant", bed_id, _box(sq + [c + np.array([0.0, 0.0, h]) for c in sq]), year=pid)
        for plant, life in potted.items():  # a plant in a container: on the top of its box, the soil, there while the box is (and goes with it, whatever lives on)
            c = boxes[life["container"]]
            if isinstance(c.get("from"), str) and c["from"] in order and order[pid] < order[c["from"]]:
                continue
            if life["until"] in order and order[pid] >= order[life["until"]]:
                continue
            top = _container_top(c, lines)
            if top is None:
                continue
            a, h = PLANT_MARKER_M
            sq = [top + np.array([i * a / 2.0, j * a / 2.0, 0.0]) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            add(f"{plant}:plant:{pid}", "plant", life["container"], _box(sq + [q + np.array([0.0, 0.0, h]) for q in sq]), year=pid,
                **({"until": life["until"]} if life["until"] else {}), ends=f"on {life['container']}'s top, its soil; goes with it" + (f" at {life['until']}" if life["until"] else ""))
        out.years.append({"id": pid, "year": year, "name": name} | ({"covered_m": round(covered, 3)} if covers else {}))
    if unsized:
        out.extras["stems"] = f"not drawn, as nothing gives their thickness: {', '.join(unsized)}"
    return out


def at_year(record: dict, phase: str) -> list:
    """The bodies of a model (bower.model/1, as written) to be seen in one year: those there then (from its `from` until its `until`), and of the bodies of one year, that year's."""
    years = {y["id"]: y["year"] for y in record.get("years") or []}
    y = years[phase]
    out = []
    for b in record.get("bodies") or []:
        if "year" in b:
            if b["year"] == phase:
                out.append(b)
            continue
        if b.get("from") in years and years[b["from"]] > y:
            continue
        if b.get("until") in years and years[b["until"]] <= y:
            continue
        out.append(b)
    return out


# --- writing --------------------------------------------------------------------------------

def _rounded(body: dict) -> tuple[np.ndarray, np.ndarray]:
    """A body's points rounded to 0.1 mm, those that round together merged, and its triangles over them (none lost to rounding)."""
    pts = np.round(np.asarray(body["positions"], dtype=float), ROUND_M) + 0.0
    keys, index = np.unique(pts, axis=0, return_inverse=True)
    tris = index.reshape(-1)[np.asarray(body["indices"], dtype=np.int64)]
    keep = (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    return keys, tris[keep]


def as_json(bs: list) -> dict:
    out = []
    for b in bs:
        pts, tris = _rounded(b)
        out.append({"id": b["id"], "kind": b["kind"], "of": b["of"], "color": b["color"]} | {k: b[k] for k in MORE if k in b}
                   | {"positions": [round(float(x), ROUND_M) + 0.0 for x in pts.reshape(-1)], "indices": [int(i) for i in tris.reshape(-1)]})
    record = {"schema": SCHEMA, "units": "m", "frame": "site", "extras": dict(EXTRAS) | dict(getattr(bs, "extras", None) or {}), "colors": COLOURS}
    if getattr(bs, "years", None):
        record["years"] = [dict(y) for y in bs.years]
    record["bodies"] = out
    return record


def write_json(bs: list, path) -> dict:
    record = as_json(bs)
    from pathlib import Path

    Path(path).write_text(json.dumps(record, separators=(",", ":")), encoding="utf-8")
    return record


def glb_bytes(bs: list) -> bytes:
    """Binary glTF 2.0, written by hand: one mesh a body (a node named by its id), flat normals (each triangle its own three points), one material a kind."""
    kinds = list(COLOURS)
    blob = bytearray()
    views, accessors, meshes, nodes = [], [], [], []

    def view(data: bytes, target: int) -> int:
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        blob.extend(data)
        return len(views) - 1

    for b in bs:
        pts, tris = _rounded(b)
        corners = pts[tris.reshape(-1)].astype(np.float32)  # each triangle its own points, so its normal is its own
        a, bb, c = corners[0::3].astype(float), corners[1::3].astype(float), corners[2::3].astype(float)
        nrm = np.cross(bb - a, c - a)
        nrm = (nrm / np.maximum(1e-12, np.linalg.norm(nrm, axis=1))[:, None]).astype(np.float32)
        normals = np.repeat(nrm, 3, axis=0)
        index = np.arange(len(corners), dtype=np.uint32)
        pv, nv, iv = view(corners.tobytes(), 34962), view(normals.tobytes(), 34962), view(index.tobytes(), 34963)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": len(corners), "type": "VEC3",
                          "min": [float(x) for x in corners.min(axis=0)], "max": [float(x) for x in corners.max(axis=0)]})
        accessors.append({"bufferView": nv, "componentType": 5126, "count": len(normals), "type": "VEC3"})
        accessors.append({"bufferView": iv, "componentType": 5125, "count": len(index), "type": "SCALAR"})
        k = len(accessors)
        meshes.append({"name": b["id"], "primitives": [{"attributes": {"POSITION": k - 3, "NORMAL": k - 2}, "indices": k - 1, "material": kinds.index(b["kind"])}]})
        nodes.append({"name": b["id"], "mesh": len(meshes) - 1, "extras": {"kind": b["kind"], "of": b["of"]} | {k: b[k] for k in MORE if k in b}})
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "bower.model"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
           "materials": [{"name": k, "pbrMetallicRoughness": {"baseColorFactor": COLOURS[k] + [1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}} for k in kinds],
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
           "extras": dict(EXTRAS) | dict(getattr(bs, "extras", None) or {}) | ({"years": [dict(y) for y in bs.years]} if getattr(bs, "years", None) else {})}
    if not nodes:
        doc.pop("buffers")
        doc.pop("bufferViews")
    text = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<I4s", len(text), b"JSON") + text
    if blob:
        chunks += struct.pack("<I4s", len(blob), b"BIN\x00") + bytes(blob)
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def write_glb(bs: list, path) -> int:
    from pathlib import Path

    data = glb_bytes(bs)
    Path(path).write_bytes(data)
    return len(data)


def write(s: Structure, path, details: dict | None = None, folder=None) -> dict:
    """Write the model to `path`: .glb as binary glTF, anything else as JSON. Gives what was written: bodies by kind, triangles, bytes."""
    from pathlib import Path

    bs = bodies(s, details, folder)
    if str(path).lower().endswith(".glb"):
        size = write_glb(bs, path)
    else:
        write_json(bs, path)
        size = Path(path).stat().st_size
    by_kind = {}
    for b in bs:
        by_kind[b["kind"]] = by_kind.get(b["kind"], 0) + 1
    return {"bodies": len(bs), "by_kind": by_kind, "triangles": int(sum(len(_rounded(b)[1]) for b in bs)), "bytes": size}
