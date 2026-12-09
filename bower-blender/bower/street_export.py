"""A street building as a .glb file, for a three.js scene on the web.

    data, summary = export(spec, tier="full")     # or build_glb(spec) for the bytes alone

The building is made with bower/street.py (any registered type), its timber swept through each
member's centreline and its other faces (panels, slabs, glass, leaves) taken from the generator's
preview_faces. The file is glTF 2.0 binary, written here by hand: no Blender, no glTF library.

What is in the file:

- One node per timber family ("C_basket-timber-rib" and so on), each one mesh of every member in
  that family merged. Normals are smooth along a member and sharp at the corners of its section,
  so a curved rib reads as curved and its arrises stay crisp. One PBR material per family, coloured
  as in scripts/street_preview.py, roughness 0.8.
- "<id>-faces": the building's other opaque faces, one primitive per colour. A face the generator
  gives twice (once in each winding, to be seen from both sides) is written once, in a primitive
  whose material is double sided.
- "<id>-glass": faces in a glass tone, translucent (alphaMode BLEND), double sided.
- "<id>-leaves": plant faces, one primitive, double sided, with a colour on every vertex (COLOR_0)
  so the varied greens and flowers need no material each.

Names are joined with "-" because three.js's loader strips "/", "." and ":" from node names. Every
node also carries its building, part and family in its extras (userData in three.js).

Coordinates are the model's metres, turned from z up to glTF's y up as (x, z, -y). Nothing is moved
or centred: the building stands where its spec puts it.

Tiers. "full" sweeps the timber with stations about 0.2 m apart. "phone" sweeps at about 0.6 m and
keeps every third leaf, each grown so the planting covers about the same area; it comes in at
roughly a third of the full tier's triangles.

Pure Python with numpy (no bpy).
"""
from __future__ import annotations

import json
import math
import struct

import numpy as np

from . import street
from .member import sweep

# Timber colours by family, as scripts/street_preview.py draws them (tests/test_street_export.py
# checks the two tables still agree).
TONE = {"arch": (150, 104, 66), "inner": (166, 118, 76), "ridge": (140, 98, 62), "crown": (130, 92, 58), "sill": (130, 92, 58), "ring": (176, 128, 84)}
TIMBER = (196, 150, 102)

# Colours a generator uses for glass. A face in one of these goes to the translucent glass material.
# The window glass and shopfront glass of bower/clt_block.py; a generator module may add its own
# by defining GLASS (one rgb) or GLASS_TONES (several).
GLASS_TONES = ((104, 116, 120), (150, 166, 170))
GLASS_ALPHA = 0.35

# A colour is taken for a plant colour (leaves, flowers) when every face drawn in it is small: under
# this area and with no side longer than this. Building parts in a colour always include some
# larger face (a panel, a long strip), so they stay opaque.
LEAF_MAX_AREA_M2 = 0.06
LEAF_MAX_SIDE_M = 0.6

ROUGHNESS = 0.8

TIERS = {
    "full": {"spacing_m": 0.2, "leaf_every": 1},
    "phone": {"spacing_m": 0.6, "leaf_every": 3},
}

# glTF numbers
_FLOAT, _UBYTE, _USHORT, _UINT = 5126, 5121, 5123, 5125
_ARRAY, _ELEMENTS = 34962, 34963
_SIZE = {_FLOAT: 4, _UBYTE: 1, _USHORT: 2, _UINT: 4}
_WIDTH = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}


def build_glb(spec: dict, tier: str = "full", built=None) -> bytes:
    """The building as .glb bytes. `built`, if given, is street.build(spec) already done."""
    return export(spec, tier, built)[0]


def export(spec: dict, tier: str = "full", built=None):
    """The building as (.glb bytes, summary). The summary gives triangles and bytes per part."""
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}; known: {', '.join(TIERS)}")
    members, _joints, report = built if built is not None else street.build(spec)
    faces = street.preview_faces(spec, members, report)
    return glb_from_parts(spec, members, report, faces, tier, glass_tones=_glass_tones(spec))


def _glass_tones(spec: dict) -> set:
    import importlib

    tones = {tuple(t) for t in GLASS_TONES}
    entry = street.GENERATORS.get(spec.get("type"))
    if entry:
        module = importlib.import_module(entry[0])
        if getattr(module, "GLASS", None):
            tones.add(tuple(module.GLASS))
        tones.update(tuple(t) for t in getattr(module, "GLASS_TONES", ()) or ())
    return tones


# ---- colour ---------------------------------------------------------------------------------------

def _linear(rgb) -> list:
    """An sRGB colour (0 to 255) as glTF's linear 0 to 1."""
    out = []
    for c in rgb[:3]:
        c = max(0.0, min(1.0, c / 255.0))
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb[:3])


# ---- timber ---------------------------------------------------------------------------------------

def _unit_rows(v: np.ndarray, fallback=(0.0, 0.0, 1.0)) -> np.ndarray:
    length = np.linalg.norm(v, axis=-1, keepdims=True)
    bad = length[..., 0] < 1e-12
    out = v / np.where(length < 1e-12, 1.0, length)
    if bad.any():
        out[bad] = fallback
    return out


def _flat_faces(verts, faces):
    """Any polygon mesh as flat-shaded triangles: (positions, normals, indices)."""
    pos, nor, idx = [], [], []
    for f in faces:
        pts = np.asarray([verts[i] for i in f], dtype=np.float64)
        n = _newell(pts)
        if n is None:
            continue
        base = len(pos)
        pos.extend(pts)
        nor.extend([n] * len(pts))
        idx.extend((base, base + k, base + k + 1) for k in range(1, len(pts) - 1))
    return np.asarray(pos, np.float64).reshape(-1, 3), np.asarray(nor, np.float64).reshape(-1, 3), np.asarray(idx, np.int64).reshape(-1, 3)


def _member_mesh(member, spacing: float):
    """One member's swept section: (positions, normals, triangles), z up.

    bower/member.py's sweep gives four corners per ring, the rings in order, then the quads between
    them and, on an open member, a cap at each end. Each side of the section gets its own copy of
    the corners so its normal is its own (sharp at the arrises); along the member a side's normal at
    a ring is the average of the two quads that meet there (smooth along the length).
    """
    verts, faces = sweep(member, member.path.stations(spacing))
    count = len(verts) // 4
    closed = len(faces) == 4 * count
    expected = 4 * count if closed else 4 * (count - 1) + 2
    if len(verts) % 4 or count < 2 or len(faces) != expected or tuple(faces[0]) != (0, 1, 5, 4):
        return _flat_faces(verts, faces)  # not the layout this was written for: plain flat shading
    rings = np.asarray(verts, dtype=np.float64).reshape(count, 4, 3)
    nxt = (np.arange(count) + 1) % count
    segs = count if closed else count - 1
    k1 = np.arange(4)
    k2 = (k1 + 1) % 4
    # quad normal per segment and side, twice its area: cross of the diagonals
    p0, p1 = rings[:segs][:, k1], rings[:segs][:, k2]
    p2, p3 = rings[nxt[:segs]][:, k2], rings[nxt[:segs]][:, k1]
    quad = np.cross(p2 - p0, p3 - p1)  # (segs, 4, 3)
    at_ring = np.zeros((count, 4, 3))
    at_ring[:segs] += quad
    at_ring[nxt[:segs]] += quad
    side_n = _unit_rows(at_ring)
    # side vertices: ring j, side k, corner c (0 is corner k, 1 is corner k + 1)
    pos = np.stack([rings[:, k1], rings[:, k2]], axis=2)  # (count, 4, 2, 3)
    nor = np.repeat(side_n[:, :, None, :], 2, axis=2)
    j = np.arange(segs)[:, None]
    k = np.arange(4)[None, :]
    a0, a1 = (j * 4 + k) * 2, (j * 4 + k) * 2 + 1
    b0, b1 = (nxt[:segs][:, None] * 4 + k) * 2, (nxt[:segs][:, None] * 4 + k) * 2 + 1
    tris = np.concatenate([np.stack([a0, a1, b1], -1).reshape(-1, 3), np.stack([a0, b1, b0], -1).reshape(-1, 3)])
    pos, nor = pos.reshape(-1, 3), nor.reshape(-1, 3)
    if not closed:
        caps_p, caps_n, caps_t = [], [], []
        base = len(pos)
        for cap in (rings[0][::-1], rings[-1]):  # sweep's caps: (3, 2, 1, 0) and (end, ..., end + 3)
            n = _newell(cap)
            if n is None:
                continue
            caps_p.append(cap)
            caps_n.append(np.repeat(n[None, :], 4, axis=0))
            caps_t += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
            base += 4
        if caps_p:
            pos = np.concatenate([pos] + caps_p)
            nor = np.concatenate([nor] + caps_n)
            tris = np.concatenate([tris, np.asarray(caps_t, np.int64)])
    return pos, nor, tris.astype(np.int64)


def _newell(pts: np.ndarray):
    """The unit normal of a polygon (Newell's method), or None if it has no area."""
    nxt = np.roll(pts, -1, axis=0)
    n = np.array([
        np.sum((pts[:, 1] - nxt[:, 1]) * (pts[:, 2] + nxt[:, 2])),
        np.sum((pts[:, 2] - nxt[:, 2]) * (pts[:, 0] + nxt[:, 0])),
        np.sum((pts[:, 0] - nxt[:, 0]) * (pts[:, 1] + nxt[:, 1])),
    ])
    length = float(np.linalg.norm(n))
    return None if length < 1e-12 else n / length


def _merge(parts):
    pos, nor, idx, base = [], [], [], 0
    for p, n, t in parts:
        pos.append(p)
        nor.append(n)
        idx.append(t + base)
        base += len(p)
    if not pos:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    return np.concatenate(pos), np.concatenate(nor), np.concatenate(idx)


# ---- other faces ----------------------------------------------------------------------------------

def _canon(q: list) -> tuple:
    start = q.index(min(q))
    return tuple(q[start:] + q[:start])


def _measure(pts) -> tuple:
    """A polygon's area (half its Newell vector) and longest side, in plain Python: faster than
    numpy for a few corners at a time."""
    nx = ny = nz = 0.0
    longest = 0.0
    count = len(pts)
    for i in range(count):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[(i + 1) % count]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
        longest = max(longest, math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2))
    return 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz), longest


def sort_faces(faces, glass_tones=GLASS_TONES):
    """Sort the generator's (corners, rgb) faces into what the file draws them with.

    Returns {"opaque": {(rgb, double_sided): [corners]}, "glass": {rgb: [corners]}, "leaves": [(corners, rgb)]},
    every face in the order given, its corners a tuple of (x, y, z). A face given twice, once in each
    winding and in the same colour, comes back once and double sided. Faces with no area are left out.
    """
    glass_tones = {tuple(int(c) for c in t) for t in glass_tones}
    items = []  # [corners, colour, double sided, kept, area, longest side]
    waiting = {}  # a face's rounded corners and colour: faces not yet paired
    for corners, rgb in faces:
        if len(corners) < 3:
            continue
        pts = tuple(tuple(float(c) for c in p[:3]) for p in corners)
        area, longest = _measure(pts)
        if area < 1e-12:
            continue
        rgb = tuple(int(c) for c in rgb[:3])
        q = [(round(x * 1e5), round(y * 1e5), round(z * 1e5)) for x, y, z in pts]
        partner = waiting.get((_canon(q[::-1]), rgb))  # the same face in the other winding, given earlier
        if partner:
            items[partner.pop()][2] = True
            continue
        waiting.setdefault((_canon(q), rgb), []).append(len(items))
        items.append([pts, rgb, False, True, area, longest])
    # plant colours: every face drawn in them is small
    small = {}
    for _, rgb, _, _, area, longest in items:
        small[rgb] = small.get(rgb, True) and area < LEAF_MAX_AREA_M2 and longest < LEAF_MAX_SIDE_M
    out = {"opaque": {}, "glass": {}, "leaves": []}
    for pts, rgb, double, *_ in items:
        if rgb in glass_tones:
            out["glass"].setdefault(rgb, []).append(pts)
        elif small[rgb]:
            out["leaves"].append((pts, rgb))
        else:
            out["opaque"].setdefault((rgb, double), []).append(pts)
    return out


def _polygons(polys, colours=None):
    """Flat-shaded fan triangles of convex polygons: (positions, normals, triangles, colours or None).

    Polygons are taken together by their number of corners (triangles, then quads, and so on),
    keeping their order within each count."""
    by_count = {}
    for i, pts in enumerate(polys):
        by_count.setdefault(len(pts), []).append(i)
    pos, nor, idx, col = [], [], [], []
    base = 0
    for count in sorted(by_count):
        chosen = by_count[count]
        p = np.asarray([polys[i] for i in chosen], dtype=np.float64)  # (faces, corners, 3)
        q = np.roll(p, -1, axis=1)
        n = np.stack([
            np.sum((p[..., 1] - q[..., 1]) * (p[..., 2] + q[..., 2]), axis=1),
            np.sum((p[..., 2] - q[..., 2]) * (p[..., 0] + q[..., 0]), axis=1),
            np.sum((p[..., 0] - q[..., 0]) * (p[..., 1] + q[..., 1]), axis=1),
        ], axis=1)
        n = _unit_rows(n)
        faces = len(chosen)
        pos.append(p.reshape(-1, 3))
        nor.append(np.repeat(n, count, axis=0))
        first = base + np.arange(faces)[:, None] * count  # (faces, 1)
        k = np.arange(1, count - 1)[None, :]
        idx.append(np.stack([np.broadcast_to(first, (faces, count - 2)), first + k, first + k + 1], axis=-1).reshape(-1, 3))
        if colours is not None:
            col.append(np.repeat(np.asarray([colours[i] for i in chosen], np.float64), count, axis=0))
        base += faces * count
    if not pos:
        return None
    return np.concatenate(pos), np.concatenate(nor), np.concatenate(idx).astype(np.int64), (np.concatenate(col) if colours is not None else None)


def _grow(pts, factor: float) -> tuple:
    """A polygon scaled about the mean of its corners."""
    count = len(pts)
    centre = [sum(p[k] for p in pts) / count for k in range(3)]
    return tuple(tuple(centre[k] + (p[k] - centre[k]) * factor for k in range(3)) for p in pts)


# ---- the file -------------------------------------------------------------------------------------

def _y_up(v: np.ndarray) -> np.ndarray:
    """z-up model coordinates as glTF's y up: (x, y, z) becomes (x, z, -y)."""
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)


class _Writer:
    """Collects the binary buffer and the JSON's views, accessors, meshes and materials."""

    def __init__(self):
        self.blob = bytearray()
        self.views, self.accessors, self.meshes, self.materials, self.nodes = [], [], [], [], []
        self.part_bytes = 0
        self.building = ""

    def _view(self, raw: bytes, target: int) -> int:
        while len(self.blob) % 4:
            self.blob.append(0)
        self.views.append({"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(raw), "target": target})
        self.blob.extend(raw)
        self.part_bytes += len(raw)
        return len(self.views) - 1

    def accessor(self, array: np.ndarray, component: int, kind: str, target: int, normalized=False, bounds=False) -> int:
        view = self._view(array.tobytes(), target)
        acc = {"bufferView": view, "componentType": component, "count": int(array.shape[0]), "type": kind}
        if normalized:
            acc["normalized"] = True
        if bounds:
            acc["min"] = [float(x) for x in array.min(axis=0)]
            acc["max"] = [float(x) for x in array.max(axis=0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def primitive(self, pos, nor, tris, material: int, colours=None) -> dict:
        """One triangle list: positions and normals (z up, float64), triangles, optional linear rgb per vertex."""
        attributes = {
            "POSITION": self.accessor(_y_up(pos).astype("<f4"), _FLOAT, "VEC3", _ARRAY, bounds=True),
            "NORMAL": self.accessor(_unit_rows(_y_up(nor)).astype("<f4"), _FLOAT, "VEC3", _ARRAY),
        }
        if colours is not None:
            rgba = np.concatenate([np.clip(np.round(colours * 255.0), 0, 255), np.full((len(colours), 1), 255.0)], axis=1)
            attributes["COLOR_0"] = self.accessor(rgba.astype(np.uint8), _UBYTE, "VEC4", _ARRAY, normalized=True)
        flat = tris.reshape(-1)
        small = len(pos) < 65535
        indices = self.accessor(flat.astype("<u2" if small else "<u4"), _USHORT if small else _UINT, "SCALAR", _ELEMENTS)
        return {"attributes": attributes, "indices": indices, "material": material, "mode": 4}

    def material(self, name: str, rgb, roughness=ROUGHNESS, alpha=None, double=False, vertex_colours=False) -> int:
        colour = [1.0, 1.0, 1.0] if vertex_colours else _linear(rgb)
        m = {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [round(c, 6) for c in colour] + [alpha if alpha is not None else 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": roughness,
            },
        }
        if alpha is not None:
            m["alphaMode"] = "BLEND"
        if double:
            m["doubleSided"] = True
        self.materials.append(m)
        return len(self.materials) - 1

    def mesh_node(self, name: str, primitives: list, extras: dict) -> int:
        self.meshes.append({"name": name, "primitives": primitives})
        self.nodes.append({"name": name, "mesh": len(self.meshes) - 1, "extras": {"building": self.building, **extras}})
        return len(self.nodes) - 1


def _report_numbers(report) -> dict:
    """The report's headline figures: its plain values, and small tables and lists of plain values."""
    plain = (int, float, str, bool)
    out = {}
    for key, value in (report or {}).items():
        if isinstance(value, plain) or value is None:
            out[key] = value
        elif isinstance(value, dict) and len(value) <= 16 and all(isinstance(v, plain) for v in value.values()):
            out[key] = {str(k): v for k, v in value.items()}
        elif isinstance(value, (list, tuple)) and len(value) <= 16 and all(isinstance(v, plain) for v in value):
            out[key] = list(value)
    return out


def glb_from_parts(spec: dict, members, report, faces, tier: str = "full", glass_tones=GLASS_TONES):
    """Write the .glb from a building already made: (bytes, summary)."""
    settings = TIERS[tier]
    bid, kind = spec.get("id", "building"), spec.get("type", "")
    w = _Writer()
    w.building = bid
    parts = {}

    def record(name, tris, start_bytes):
        parts[name] = {"triangles": int(tris), "bytes": w.part_bytes - start_bytes}

    # timber, one node per family
    families = {}
    for m in members:
        families.setdefault(m.family or "timber", []).append(m)
    for family in sorted(families):
        start = w.part_bytes
        pos, nor, tris = _merge([_member_mesh(m, settings["spacing_m"]) for m in families[family]])
        if not len(tris):
            continue
        tone = TONE.get(family, TIMBER)
        mat = w.material(f"timber-{family}", tone)
        name = f"{bid}-timber-{family}"
        w.mesh_node(name, [w.primitive(pos, nor, tris, mat)], {"part": "timber", "family": family, "members": len(families[family]), "colour": _hex(tone)})
        record(name, len(tris), start)

    sorted_faces = sort_faces(faces, glass_tones)

    # opaque faces, a primitive per colour (and per one side or both)
    start, count, prims = w.part_bytes, 0, []
    for (rgb, double), polys in sorted(sorted_faces["opaque"].items(), key=lambda kv: (kv[0][0], kv[0][1])):
        pos, nor, tris, _ = _polygons(polys)
        mat = w.material(f"face-{_hex(rgb)}" + ("-both" if double else ""), rgb, double=double)
        prims.append(w.primitive(pos, nor, tris, mat))
        count += len(tris)
    if prims:
        name = f"{bid}-faces"
        w.mesh_node(name, prims, {"part": "faces", "colours": len(prims)})
        record(name, count, start)

    # glass
    start, count, prims = w.part_bytes, 0, []
    for rgb, polys in sorted(sorted_faces["glass"].items()):
        pos, nor, tris, _ = _polygons(polys)
        mat = w.material(f"glass-{_hex(rgb)}", rgb, roughness=0.1, alpha=GLASS_ALPHA, double=True)
        prims.append(w.primitive(pos, nor, tris, mat))
        count += len(tris)
    if prims:
        name = f"{bid}-glass"
        w.mesh_node(name, prims, {"part": "glass"})
        record(name, count, start)

    # leaves: on the phone tier every so many, each grown so the planting keeps its area
    leaves = sorted_faces["leaves"]
    every = settings["leaf_every"]
    if every > 1:
        leaves = [(_grow(p, math.sqrt(every)), rgb) for p, rgb in leaves[::every]]
    if leaves:
        start = w.part_bytes
        pos, nor, tris, col = _polygons([p for p, _ in leaves], [_linear(rgb) for _, rgb in leaves])
        mat = w.material("leaves", None, double=True, vertex_colours=True)
        name = f"{bid}-leaves"
        w.mesh_node(name, [w.primitive(pos, nor, tris, mat, colours=col)], {"part": "leaves", "leaves": len(leaves), "of": len(sorted_faces["leaves"])})
        record(name, len(tris), start)

    triangles = sum(p["triangles"] for p in parts.values())
    root = {"name": bid, "children": list(range(len(w.nodes))), "extras": {"building": bid, "type": kind}}
    w.nodes.append(root)
    gltf = {
        "asset": {"version": "2.0", "generator": "bower-blender bower/street_export.py"},
        "scene": 0,
        "scenes": [{
            "name": bid,
            "nodes": [len(w.nodes) - 1],
            "extras": {
                "building": bid,
                "type": kind,
                "tier": tier,
                "station_spacing_m": settings["spacing_m"],
                "units": "metres, y up (the model's z up, written as x, z, -y)",
                "triangles": triangles,
                "parts": {name: p["triangles"] for name, p in parts.items()},
                "report": _report_numbers(report),
            },
        }],
        "nodes": w.nodes,
        "meshes": w.meshes,
        "materials": w.materials,
        "accessors": w.accessors,
        "bufferViews": w.views,
        "buffers": [{"byteLength": len(w.blob)}],
    }
    data = _pack(gltf, bytes(w.blob))
    summary = {"building": bid, "type": kind, "tier": tier, "triangles": triangles, "bytes": len(data), "parts": parts}
    return data, summary


def _pack(gltf: dict, blob: bytes) -> bytes:
    """The glb container: 12-byte header, the JSON chunk padded with spaces, the BIN chunk with zeros."""
    text = json.dumps(gltf, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")
    text += b" " * (-len(text) % 4)
    blob = blob + b"\0" * (-len(blob) % 4)
    total = 12 + 8 + len(text) + 8 + len(blob)
    return b"".join([
        struct.pack("<4sII", b"glTF", 2, total),
        struct.pack("<I4s", len(text), b"JSON"), text,
        struct.pack("<I4s", len(blob), b"BIN\0"), blob,
    ])


def summary_text(summary: dict) -> str:
    """The summary as a few lines for a terminal."""
    lines = [f"{summary['building']} ({summary['type']}), tier {summary['tier']}: {summary['triangles']:,} triangles, {summary['bytes']:,} bytes"]
    for name, p in summary["parts"].items():
        lines.append(f"  {name:<36} {p['triangles']:>10,} triangles {p['bytes']:>12,} bytes")
    return "\n".join(lines)
