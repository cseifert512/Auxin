"""Checks on the .glb a street building is written to (bower/street_export.py), on the basket.
No Blender needed: python tests/test_street_export.py"""
import importlib.util
import json
import math
import struct
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import street, street_export  # noqa: E402
from bower.member import sweep  # noqa: E402

SPEC = street.load(REPO / "design" / "basket_C.json")
_started = time.time()
BUILT = street.build(SPEC)  # built once; the determinism check builds a second time
BUILD_S = time.time() - _started
FULL, FULL_SUMMARY = street_export.export(SPEC, "full", built=BUILT)
PHONE, PHONE_SUMMARY = street_export.export(SPEC, "phone", built=BUILT)

_COMPONENTS = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def parse(data: bytes):
    """Read a .glb back: its JSON and BIN chunk, checking the container as it goes."""
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, (magic, version)
    assert length == len(data), (length, len(data))
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON" and json_len % 4 == 0, (json_type, json_len)
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    at = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<I4s", data, at)
    assert bin_type == b"BIN\0" and bin_len % 4 == 0, (bin_type, bin_len)
    blob = data[at + 8:at + 8 + bin_len]
    assert at + 8 + bin_len == len(data), "bytes after the BIN chunk"
    assert len(gltf["buffers"]) == 1 and "uri" not in gltf["buffers"][0]
    assert 0 <= bin_len - gltf["buffers"][0]["byteLength"] < 4, "BIN chunk is not the buffer plus padding"
    return gltf, blob


def read(gltf, blob, index: int) -> np.ndarray:
    """An accessor's values, after checking it fits its buffer view and the view fits the buffer."""
    acc = gltf["accessors"][index]
    view = gltf["bufferViews"][acc["bufferView"]]
    code, size = _COMPONENTS[acc["componentType"]]
    width = _WIDTH[acc["type"]]
    element = size * width
    stride = view.get("byteStride", element)
    offset = acc.get("byteOffset", 0)
    assert view["byteOffset"] + view["byteLength"] <= gltf["buffers"][0]["byteLength"], f"view {acc['bufferView']} runs past the buffer"
    assert offset + stride * (acc["count"] - 1) + element <= view["byteLength"], f"accessor {index} runs past its view"
    assert (view["byteOffset"] + offset) % size == 0, f"accessor {index} is not aligned to its component"
    if view.get("target") == 34962:
        assert (view["byteOffset"] + offset) % 4 == 0 and stride % 4 == 0, f"vertex accessor {index} is not 4-byte aligned"
    start = view["byteOffset"] + offset
    raw = np.frombuffer(blob, dtype="<" + code, count=acc["count"] * width, offset=start)
    return raw.reshape(acc["count"], width)


def primitives(gltf):
    for mesh in gltf["meshes"]:
        for prim in mesh["primitives"]:
            yield mesh, prim


def model_extent(members, faces, spacing: float):
    """The building's extent in the model's own z-up metres, from the sweep and the faces directly."""
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for m in members:
        verts = np.asarray(sweep(m, m.path.stations(spacing))[0])
        lo, hi = np.minimum(lo, verts.min(axis=0)), np.maximum(hi, verts.max(axis=0))
    for corners, _ in faces:
        pts = np.asarray(corners)
        lo, hi = np.minimum(lo, pts.min(axis=0)), np.maximum(hi, pts.max(axis=0))
    return lo, hi


def file_extent(gltf, blob):
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for _, prim in primitives(gltf):
        acc = gltf["accessors"][prim["attributes"]["POSITION"]]
        lo, hi = np.minimum(lo, acc["min"]), np.maximum(hi, acc["max"])
    return lo, hi


def triangles(gltf) -> int:
    return sum(gltf["accessors"][prim["indices"]]["count"] // 3 for _, prim in primitives(gltf))


def test_file_parses_back():
    for data in (FULL, PHONE):
        gltf, blob = parse(data)
        assert gltf["asset"]["version"] == "2.0"
        for index in range(len(gltf["accessors"])):
            read(gltf, blob, index)
        for mesh, prim in primitives(gltf):
            attrs = prim["attributes"]
            assert "POSITION" in attrs and "NORMAL" in attrs, mesh["name"]
            pos = read(gltf, blob, attrs["POSITION"])
            acc = gltf["accessors"][attrs["POSITION"]]
            assert np.allclose(pos.min(axis=0), acc["min"], atol=0) and np.allclose(pos.max(axis=0), acc["max"], atol=0), f"{mesh['name']}: POSITION min/max are not the data's"
            nor = read(gltf, blob, attrs["NORMAL"])
            assert len(nor) == len(pos)
            assert np.all(np.abs(np.linalg.norm(nor, axis=1) - 1.0) < 1e-4), f"{mesh['name']}: normals are not unit length"
            idx = read(gltf, blob, prim["indices"])
            assert len(idx) % 3 == 0 and len(idx) > 0
            assert int(idx.max()) < len(pos), f"{mesh['name']}: an index past the last vertex"
            assert gltf["accessors"][prim["indices"]]["componentType"] == (5123 if len(pos) < 65535 else 5125)
            assert prim.get("mode", 4) == 4 and 0 <= prim["material"] < len(gltf["materials"])


def test_extent_matches_model_after_axis_swap():
    members, _, report = BUILT
    lo, hi = model_extent(members, street.preview_faces(SPEC, members, report), street_export.TIERS["full"]["spacing_m"])
    want_lo = np.array([lo[0], lo[2], -hi[1]])
    want_hi = np.array([hi[0], hi[2], -lo[1]])
    got_lo, got_hi = file_extent(*parse(FULL))
    assert np.allclose(got_lo, want_lo, atol=1e-5) and np.allclose(got_hi, want_hi, atol=1e-5), (got_lo, want_lo, got_hi, want_hi)


def test_y_is_up():
    members, _, _ = BUILT
    top = max(max(v[2] for v in sweep(m, m.path.stations(0.2))[0]) for m in members)
    lo, hi = file_extent(*parse(FULL))
    assert abs(hi[1] - top) < 1e-5, (hi, top)
    assert hi[1] > SPEC["top_z_m"] - 1.0 and lo[1] > SPEC["base_z_m"] - 1.0, "the tower does not stand along +y"


def test_phone_under_half_of_full():
    full, phone = triangles(parse(FULL)[0]), triangles(parse(PHONE)[0])
    assert full == FULL_SUMMARY["triangles"] and phone == PHONE_SUMMARY["triangles"]
    assert phone < 0.5 * full, (phone, full)
    assert len(PHONE) < 0.5 * len(FULL), (len(PHONE), len(FULL))


def test_deterministic():
    again = street_export.build_glb(street.load(REPO / "design" / "basket_C.json"), "full")  # a second, separate build
    assert again == FULL, "two builds of the same spec wrote different bytes"


def test_names_and_extras():
    gltf, _ = parse(FULL)
    extras = gltf["scenes"][gltf["scene"]]["extras"]
    assert extras["building"] == SPEC["id"] and extras["type"] == "basket" and extras["tier"] == "full"
    assert extras["report"]["strands_per_hand"] == BUILT[2]["strands_per_hand"]
    assert extras["triangles"] == FULL_SUMMARY["triangles"]
    names = {n["name"] for n in gltf["nodes"]}
    for family in {m.family for m in BUILT[0]}:
        assert f"{SPEC['id']}-timber-{family}" in names, family
    roots = gltf["scenes"][0]["nodes"]
    assert len(roots) == 1 and gltf["nodes"][roots[0]]["name"] == SPEC["id"]
    for mat in gltf["materials"]:
        if mat["name"].startswith("timber-"):
            assert abs(mat["pbrMetallicRoughness"]["roughnessFactor"] - 0.8) < 1e-9


def test_normals_smooth_along_and_sharp_at_corners():
    """On one curved rib, a side's normals turn gradually; each ring's four sides face four ways."""
    member = next(m for m in BUILT[0] if m.family == "rib")
    pos, nor, tris = street_export._member_mesh(member, 0.2)
    rings = (len(pos) - 8) // 8
    side = nor[:rings * 8].reshape(rings, 4, 2, 3)
    assert np.allclose(side[:, :, 0], side[:, :, 1]), "the two corners of one side at a ring differ"
    along = np.einsum("ijk,ijk->ij", side[1:, :, 0], side[:-1, :, 0])
    assert along.min() > math.cos(math.radians(20)), "a side's normal jumps between rings"
    across = np.einsum("ik,ik->i", side[:, 0, 0], side[:, 1, 0])
    assert np.all(np.abs(across) < 0.1), "neighbouring sides are not near square to each other"


def test_winding_agrees_with_normals():
    """Each triangle's winding (counter-clockwise seen from outside, as glTF has it) faces the same way
    as its vertex normals, so back-face culling in three.js keeps the outside of every member."""
    gltf, blob = parse(FULL)
    for mesh, prim in primitives(gltf):
        pos = read(gltf, blob, prim["attributes"]["POSITION"]).astype(np.float64)
        nor = read(gltf, blob, prim["attributes"]["NORMAL"]).astype(np.float64)
        tri = read(gltf, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
        face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
        sized = np.linalg.norm(face, axis=1) > 1e-10
        agree = np.einsum("ij,ij->i", face, nor[tri].sum(axis=1)) > 0
        assert agree[sized].mean() > 0.999, f"{mesh['name']}: {1 - agree[sized].mean():.2%} of triangles face against their normals"


def test_tones_agree_with_street_preview():
    loaded = importlib.util.spec_from_file_location("street_preview", REPO / "scripts" / "street_preview.py")
    preview = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(preview)
    assert preview.TONE == street_export.TONE and preview.TIMBER == street_export.TIMBER


def test_other_faces_sorted_and_written():
    """The basket draws only timber, so the faces are tried on a small made-up set."""
    quad = [(0, 0, 0), (2, 0, 0), (2, 0, 2), (0, 0, 2)]
    glass = [(3, 0, 0), (4, 0, 0), (4, 0, 2), (3, 0, 2)]
    faces = [(quad, (232, 220, 197)), (list(reversed(quad)), (232, 220, 197)),  # one panel seen from both sides
             ([(0, 1, 0), (3, 1, 0), (3, 1, 1)], (232, 220, 197)),  # a big face in the same colour, one side
             (glass, street_export.GLASS_TONES[0])]
    rng = np.random.default_rng(1)
    for i in range(30):  # small leaves in varied greens, and some flowers in a fixed colour
        c = np.array([i * 0.3, 2.0, 1.0])
        leaf = [tuple(c + d) for d in ((-0.1, 0, 0), (0, 0.04, 0.02), (0.1, 0, 0), (0, -0.04, 0.02))]
        faces.append((leaf, (240, 236, 226) if i % 5 == 0 else (60 + int(rng.integers(0, 40)), 100 + int(rng.integers(0, 30)), 50)))
    out = street_export.sort_faces(faces)
    assert {k: len(v) for k, v in out["opaque"].items()} == {((232, 220, 197), True): 1, ((232, 220, 197), False): 1}
    assert len(out["glass"][street_export.GLASS_TONES[0]]) == 1 and len(out["leaves"]) == 30
    spec = {"id": "made_up", "type": "none"}
    for tier, leaves in (("full", 30), ("phone", 10)):
        data, summary = street_export.glb_from_parts(spec, [], {}, faces, tier)
        gltf, blob = parse(data)
        by_name = {m["name"]: m for m in gltf["meshes"]}
        leaf_prim = by_name["made_up-leaves"]["primitives"][0]
        assert "COLOR_0" in leaf_prim["attributes"] and gltf["materials"][leaf_prim["material"]].get("doubleSided")
        assert gltf["accessors"][leaf_prim["indices"]]["count"] == leaves * 6, tier
        glass_mat = gltf["materials"][by_name["made_up-glass"]["primitives"][0]["material"]]
        assert glass_mat["alphaMode"] == "BLEND" and glass_mat["pbrMetallicRoughness"]["baseColorFactor"][3] < 1
        both = [gltf["materials"][p["material"]].get("doubleSided", False) for p in by_name["made_up-faces"]["primitives"]]
        assert sorted(both) == [False, True]
        colours = read(gltf, blob, leaf_prim["attributes"]["COLOR_0"])
        assert len({tuple(c) for c in colours}) > 3, "the leaves' varied colours were lost"
        for index in range(len(gltf["accessors"])):
            read(gltf, blob, index)


if __name__ == "__main__":
    print(f"built {SPEC['id']} in {BUILD_S:.1f} s")
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    for summary in (FULL_SUMMARY, PHONE_SUMMARY):
        print(street_export.summary_text(summary))
    print(f"{len(tests)} passed in {time.time() - _started:.1f} s")
