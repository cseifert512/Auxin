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

Cuts are shown as volumes, not cut from the timber: there is no boolean cutting, and the file says
so. Positions are rounded to 0.1 mm, triangles are indexed; a body is written the same, to the byte,
each time it is written from the same structure.
"""

from __future__ import annotations

import json
import math
import struct

import numpy as np

from . import structure
from .structure import Structure

SCHEMA = "bower.model/1"
STEP_M = 0.25  # a timber is swept through stations no further apart than this
TURN_DEG = 3.0  # and closer where its centre line turns more than this between two
ROUND_M = 4  # positions to 0.1 mm
ROD_SIDES = 8  # a hole, a tie or a cable is a prism of this many sides
CABLE_RADIUS_M = 0.003  # the least a cable's tube is drawn, where its diameter is smaller or not given
TIE_RADIUS_M = 0.005  # a tie's rod
HOLE_RADIUS_M = 0.006  # a hole whose diameter is not stated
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
}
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


def _feature_bodies(f: dict, at, way, line, flip: bool) -> list:
    """The bodies of one feature of a piece, put where one copy of it stands (`at`: a point in mm in the piece's frame to site; `way`: a direction)."""
    out = []
    if f["kind"] == "notch":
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
    elif f["kind"] in ("hole", "tie") and f.get("centre_mm") is not None and f.get("axis") is not None:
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


def bodies(s: Structure, details: dict | None = None) -> list:
    """Every body of the model, in a fixed order: timbers by line, each piece's features on each of its copies, cables, blocks, places."""
    from . import pieces

    lines = {m.id: structure.as_filed(m) for m in s.lines}
    out = []

    def add(ident: str, kind: str, of, mesh) -> None:
        pts, tris = mesh
        out.append({"id": ident, "kind": kind, "of": of, "color": COLOURS[kind], "positions": pts, "indices": tris})

    for m in s.lines:
        add(m.id, "timber", None, timber_body(m))
    for p in pieces.of(s, details=details):
        feats = ((p.get("making") or {}).get("features") or {}).get("features") or []
        for place in p["places"]:
            at, way = _site(place)
            seen = {}
            for f in feats:
                for kind, mesh in _feature_bodies(f, at, way, lines[place["line"]], place["sense"] != "as drawn"):
                    base = f"{place['line']}:{kind}:{f.get('for') or f.get('end') or ''}"
                    seen[base] = seen.get(base, 0) + 1
                    add(base + (f":{seen[base]}" if seen[base] > 1 else ""), kind, place["line"], mesh)
    for c in s.cables:
        if not isinstance(c, dict):
            continue
        pts = _cable_points(s, c, lines)
        mesh = _tube(pts, max(CABLE_RADIUS_M, float(c.get("diameter_mm") or 0.0) / 2000.0)) if pts else None
        if mesh is not None:
            add(str(c.get("id")), "cable", None, mesh)
    for b in s.blocks:
        if isinstance(b, dict) and b.get("at") is not None and b.get("size") is not None:
            add(str(b.get("id")), "block", None, _box(structure.block_box(s, b)))
    for pl in s.places:
        if isinstance(pl, dict) and pl.get("at") is not None and pl.get("size") is not None:
            add(str(pl.get("id")), "place", None, _box(structure.place_box(s, pl)))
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
        out.append({"id": b["id"], "kind": b["kind"], "of": b["of"], "color": b["color"],
                    "positions": [round(float(x), ROUND_M) + 0.0 for x in pts.reshape(-1)], "indices": [int(i) for i in tris.reshape(-1)]})
    return {"schema": SCHEMA, "units": "m", "frame": "site", "extras": dict(EXTRAS), "colors": COLOURS, "bodies": out}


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
        nodes.append({"name": b["id"], "mesh": len(meshes) - 1, "extras": {"kind": b["kind"], "of": b["of"]}})
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "bower.model"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
           "materials": [{"name": k, "pbrMetallicRoughness": {"baseColorFactor": COLOURS[k] + [1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}} for k in kinds],
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}], "extras": dict(EXTRAS)}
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


def write(s: Structure, path, details: dict | None = None) -> dict:
    """Write the model to `path`: .glb as binary glTF, anything else as JSON. Gives what was written: bodies by kind, triangles, bytes."""
    from pathlib import Path

    bs = bodies(s, details)
    if str(path).lower().endswith(".glb"):
        size = write_glb(bs, path)
    else:
        write_json(bs, path)
        size = Path(path).stat().st_size
    by_kind = {}
    for b in bs:
        by_kind[b["kind"]] = by_kind.get(b["kind"], 0) + 1
    return {"bodies": len(bs), "by_kind": by_kind, "triangles": int(sum(len(_rounded(b)[1]) for b in bs)), "bytes": size}
