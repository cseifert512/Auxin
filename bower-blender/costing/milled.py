"""The snapshot's finished timbers: each member's mesh with its joints cut, as the building model made it.

A snapshot's bower.glb holds what the model's renders show: every member swept along its centre
line, its ends cut to the planes they meet on, and every lap, housing, seat and mitre milled out
of it. The line drawings and the CAD files are made from these meshes, so that they show the
same timbers as the renders do and nothing about a joint is worked out a second time here.

glTF is metres with +Y up; everything returned here is in the snapshot's own axes, Z up and Y north.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

SHARP_DEG = 30.0  # an edge whose two faces turn by more than this is drawn: the model's own rule for a sharp edge
WELD_M = 1e-5

_DTYPE = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(path: Path) -> dict:
    """Every member's mesh in a glb, by member ID: (vertices n x 3, triangles m x 3), vertices welded."""
    data = Path(path).read_bytes()
    magic, _, _ = struct.unpack("<4sII", data[:12])
    if magic != b"glTF":
        raise ValueError(f"{path} is not a glb file")
    size, kind = struct.unpack("<I4s", data[12:20])
    document = json.loads(data[20 : 20 + size])
    start = 20 + size
    size, kind = struct.unpack("<I4s", data[start : start + 8])
    binary = data[start + 8 : start + 8 + size]

    def accessor(index: int) -> np.ndarray:
        a = document["accessors"][index]
        view = document["bufferViews"][a["bufferView"]]
        width, kind = _WIDTH[a["type"]], np.dtype(_DTYPE[a["componentType"]])
        offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = view.get("byteStride", 0)
        if stride and stride != width * kind.itemsize:
            rows = np.ndarray((a["count"], width), dtype=kind, buffer=binary, offset=offset, strides=(stride, kind.itemsize))
            return np.array(rows)
        return np.frombuffer(binary, dtype=kind, count=a["count"] * width, offset=offset).reshape(a["count"], width)

    out = {}
    for node in document["nodes"]:
        if "mesh" not in node or any(k in node for k in ("matrix", "translation", "rotation", "scale")):
            if "mesh" in node:
                raise ValueError(f"{path}: the mesh {node.get('name')} is moved by its node, which is not read here")
            continue
        member = (node.get("extras") or {}).get("bower_id") or document["meshes"][node["mesh"]]["name"]
        vertices, faces = [], []
        for primitive in document["meshes"][node["mesh"]]["primitives"]:
            if primitive.get("mode", 4) != 4:
                continue
            points = accessor(primitive["attributes"]["POSITION"]).astype(np.float64)
            index = accessor(primitive["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in primitive else np.arange(len(points)).reshape(-1, 3)
            faces.append(index + sum(len(v) for v in vertices))
            vertices.append(points)
        points = np.vstack(vertices)
        points = np.stack([points[:, 0], -points[:, 2], points[:, 1]], axis=1)  # glTF's +Y up to the snapshot's +Z up
        out[member] = weld(points, np.vstack(faces))
    return out


def weld(points: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One vertex for every place: an exported mesh repeats a vertex for each face that meets at it."""
    keys = np.round(points / WELD_M).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    faces = inverse.reshape(-1)[faces]
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    return points[first], faces


def normals(points: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each triangle's unit normal and its area."""
    n = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    size = np.linalg.norm(n, axis=1)
    return n / np.maximum(size, 1e-30)[:, None], size / 2.0


def volume(points: np.ndarray, faces: np.ndarray) -> float:
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    return float(abs(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)


def open_edges(faces: np.ndarray) -> int:
    """How many edges of a mesh do not have exactly two triangles: none, for a closed solid."""
    pairs = np.sort(np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
    _, counts = np.unique(pairs, axis=0, return_counts=True)
    return int((counts != 2).sum())


def outward(points: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """The triangles wound so that their normals point out of the solid."""
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    return faces if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() >= 0.0 else faces[:, ::-1]


def edges(points: np.ndarray, faces: np.ndarray, sharp_deg: float = SHARP_DEG) -> tuple[list, list]:
    """The edges of a mesh that are drawn: where its surface turns sharply, or is open.

    Returns (lines, sides). Each line is a run of points. Triangles that lie in one face of a
    timber share an edge that is not drawn, and edges are joined end to end into the longest
    lines they make, so that an arris is one line and not hundreds. For each line, `sides` holds
    the outward normals of the two faces that meet along each of its segments (segments x 2 x 3):
    an edge can be seen only from where one of them can.
    """
    faces = outward(points, faces)
    unit, area = normals(points, faces)
    sound = area > 1e-12
    faces, unit = faces[sound], unit[sound]
    pairs = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    owner = np.tile(np.arange(len(faces)), 3)
    pairs = np.sort(pairs, axis=1)
    order = np.lexsort((pairs[:, 1], pairs[:, 0]))
    pairs, owner = pairs[order], owner[order]
    new = np.r_[True, (pairs[1:] != pairs[:-1]).any(axis=1)]
    starts = np.flatnonzero(new)
    counts = np.diff(np.r_[starts, len(pairs)])
    two = starts[counts == 2]
    turn = np.einsum("ij,ij->i", unit[owner[two]], unit[owner[two + 1]])
    sharp = two[turn < np.cos(np.radians(sharp_deg))]
    loose = starts[counts != 2]  # an open edge, or one more than two faces share: drawn whichever way it is seen
    drawn = np.vstack([pairs[sharp], pairs[loose]])
    beside = np.concatenate([np.stack([unit[owner[sharp]], unit[owner[sharp + 1]]], axis=1), np.stack([unit[owner[loose]], -unit[owner[loose]]], axis=1)])
    if not len(drawn):
        return [], []
    # join them into lines: walk from every vertex where a line must end (not exactly two edges meet there)
    at = {}
    for k, (a, b) in enumerate(drawn.tolist()):
        at.setdefault(a, []).append(k)
        at.setdefault(b, []).append(k)
    used = np.zeros(len(drawn), dtype=bool)
    lines, sides = [], []

    def walk(vertex: int, edge: int) -> None:
        line, along = [vertex], []
        while True:
            used[edge] = True
            along.append(edge)
            a, b = drawn[edge]
            vertex = int(b if a == vertex else a)
            line.append(vertex)
            onward = [k for k in at[vertex] if not used[k]]
            if len(at[vertex]) != 2 or not onward:
                break
            edge = onward[0]
        lines.append(points[line])
        sides.append(beside[along])

    for vertex, meeting in at.items():
        if len(meeting) != 2:
            for edge in meeting:
                if not used[edge]:
                    walk(vertex, edge)
    for edge in range(len(drawn)):  # what is left is closed loops
        if not used[edge]:
            walk(int(drawn[edge][0]), edge)
    return lines, sides
