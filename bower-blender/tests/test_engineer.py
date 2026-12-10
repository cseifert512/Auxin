"""Tests for bower/engineer.py: the model the standing sieve solves, written for an engineer.

The model is rebuilt here into a stiffness matrix by a small assembler of the test's own (not
the sieve's), from nothing but what the file says, and solved: its greatest movement must be the
sieve's. Run with: python tests/test_engineer.py. Reads releases/crossed-willows-v1, and is
passed over where that is absent. Writes its own book of figures, as tests/test_standing.py does.
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

import test_standing as TS  # noqa: E402  (its book is put in place on import)
from bower import engineer, structure  # noqa: E402

WILLOWS = TS.WILLOWS


def _beam(L, A, Iy, Iz, J, E, G, shape) -> np.ndarray:
    """A Timoshenko beam's 12 by 12 stiffness in its own axes (x along, bending about y and z), written out afresh."""
    k = np.zeros((12, 12))
    k[0, 0] = k[6, 6] = E * A / L
    k[0, 6] = k[6, 0] = -E * A / L
    k[3, 3] = k[9, 9] = G * J / L
    k[3, 9] = k[9, 3] = -G * J / L
    for I, (v, t, sgn) in ((Iz, (1, 5, 1.0)), (Iy, (2, 4, -1.0))):  # bending in the x-y plane about z; in the x-z plane about y
        phi = 12 * E * I / (G * shape * A * L * L)
        c = E * I / ((1 + phi) * L**3)
        a, b = v, t
        idx = [a, b, a + 6, b + 6]
        m = np.array([[12, 6 * L * sgn, -12, 6 * L * sgn],
                      [6 * L * sgn, (4 + phi) * L * L, -6 * L * sgn, (2 - phi) * L * L],
                      [-12, -6 * L * sgn, 12, -6 * L * sgn],
                      [6 * L * sgn, (2 - phi) * L * L, -6 * L * sgn, (4 + phi) * L * L]]) * c
        for r in range(4):
            for q in range(4):
                k[idx[r], idx[q]] += m[r, q]
    return k


def rebuild(model: dict, case: str = "own weight") -> float:
    """The greatest movement of the model's nodes under one load case, from the file alone."""
    ids = {n["id"]: i for i, n in enumerate(model["nodes"])}
    X = np.array([[n["x"], n["y"], n["z"]] for n in model["nodes"]])
    n = len(X)
    K = np.zeros((6 * n, 6 * n))
    F = np.zeros(6 * n)
    loads = {q["member"]: np.array(q["n_per_m"]) for q in model["loads"][case]["per_m_of_chord"]}
    for m in model["members"]:
        i, j = (ids[x] for x in m["nodes"])
        mat = model["materials"][m["material"]]
        ex = X[j] - X[i]
        L = np.linalg.norm(ex)
        ex /= L
        ey = np.array(m["width_axis"])
        ez = np.cross(ex, ey)
        R = np.array([ex, ey, ez])
        T = np.kron(np.eye(4), R)
        k = T.T @ _beam(L, m["area_m2"], m["I_about_width_axis_m4"], m["I_about_depth_axis_m4"], m["torsion_constant_m4"], mat["E_n_per_m2"], mat["G_n_per_m2"], m["shear_shape"]) @ T
        d = np.r_[6 * i : 6 * i + 6, 6 * j : 6 * j + 6]
        K[np.ix_(d, d)] += k
        w = R @ loads[m["id"]]  # an even load in the member's own axes: half at each end, and the end moments
        f = np.zeros(12)
        f[0:3] = f[6:9] = w * L / 2
        f[5], f[11] = w[1] * L * L / 12, -w[1] * L * L / 12
        f[4], f[10] = -w[2] * L * L / 12, w[2] * L * L / 12
        F[d] += T.T @ f
    for q in model["loads"][case]["at_nodes"]:
        F[6 * ids[q["node"]] : 6 * ids[q["node"]] + 3] += q["n"]
        if "nm" in q:  # a moment at the node: what hanging something off the centre line turns it by
            F[6 * ids[q["node"]] + 3 : 6 * ids[q["node"]] + 6] += q["nm"]
    kmax = K.diagonal().max()
    big = 1e6 * kmax
    for jn in model["joins"]:  # a rigid join as a very stiff spring across it, with the arm between its nodes
        a, b = (ids[x] for x in jn["nodes"])
        r = X[b] - X[a]
        rows = []
        for d, f in enumerate(engineer.FREEDOMS):
            if jn["stiffness"][f] != "rigid":
                continue
            row = np.zeros(6 * n)
            if d < 3:
                row[6 * b + d], row[6 * a + d] = 1.0, -1.0
                row[6 * a + 3 : 6 * a + 6] -= np.cross(r, np.eye(3)[d])  # the shift at b from a's turn across the arm: (turn x r)_d = turn . (r x e_d)
            else:
                row[6 * b + d], row[6 * a + d] = 1.0, -1.0
            rows.append(row)
        for row in rows:
            K += big * np.outer(row, row)
    held = np.zeros(6 * n, dtype=bool)
    for sup in model["supports"]:
        for f in sup["held"]:
            held[6 * ids[sup["node"]] + engineer.FREEDOMS.index(f)] = True
    free = ~held
    Kf = K[np.ix_(free, free)] + np.eye(free.sum()) * 1e-12 * kmax  # a whisker for a timber left free to spin about its own length
    u = np.zeros(6 * n)
    u[free] = np.linalg.solve(Kf, F[free])
    return float(np.linalg.norm(u.reshape(n, 6)[:, :3], axis=1).max())


def _pair(folder: Path) -> Path:
    s = structure.Structure("pass", [TS.bar("A", (0, 0, 0), (1.0, 0, 3)), TS.bar("B", (2.0, 0.14, 0), (1.0, 0.14, 3))], feet=[TS.foot("A", 0.0), TS.foot("B", 2.0, 0.14)],
                            meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": 3.1623}, {"line": "B", "at_m": 3.1623}]}])
    structure.write(s, folder / "pass", replace=True, sound=False)
    return folder / "pass"


def test_the_model_rebuilt_gives_the_sieve_s_movement():
    with tempfile.TemporaryDirectory() as tmp:
        m = engineer.model(_pair(Path(tmp)))
    theirs, ours = rebuild(m), m["ours"]["greatest_movement_m"]
    assert abs(theirs / ours - 1) < 0.01, (theirs, ours)
    assert m["joins"] and all(j["states"] == "stated" for j in m["joins"])  # the structure states its bolt
    print(f"    two posts bolted at the top: {theirs * 1000:.4f} mm rebuilt, {ours * 1000:.4f} mm the sieve's")
    up = sum(f["by_load"]["own weight"][2] for f in m["ours"]["feet"])
    assert len(m["ours"]["feet"]) == 2 and up > 0 and [f["join"] for f in m["ours"]["forces"]] and m["ours"]["forces"][0]["by_case"]
    pushed = rebuild(m, "own weight, pushed east")
    assert pushed > 0 and "sideways" in m["loads"]["own weight, pushed east"]
    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    w = engineer.model(WILLOWS)
    theirs, ours = rebuild(w), w["ours"]["greatest_movement_m"]
    assert abs(theirs / ours - 1) < 0.01, (theirs, ours)
    assert [j["states"] for j in w["joins"]] == ["assumed"]  # where the ribs cross nothing states a joint: the sieve assumed it
    print(f"    crossed willows: {theirs * 1000:.4f} mm rebuilt, {ours * 1000:.4f} mm the sieve's")
    hoped = engineer.model(WILLOWS, "y10", "hoped", plants=TS.GREEN)  # the trees at their most: stems, ties (shifts only) and the bond
    assert abs(rebuild(hoped) / hoped["ours"]["greatest_movement_m"] - 1) < 0.01 and any(j["kind"].startswith("tie") for j in hoped["joins"])


def test_the_wind_cases_rebuilt_give_the_sieve_s_movement():
    with tempfile.TemporaryDirectory() as tmp:
        m = engineer.model(_pair(Path(tmp)))
    names = [k for k in m["loads"] if k.startswith("own weight and wind")]
    assert len(names) == 16 and names[0] == "own weight and wind bare from the east" and names[1] == "own weight and wind as a sheet from the east"
    for name in ("own weight and wind bare from the north", "own weight and wind as a sheet from the north"):
        case = m["loads"][name]
        assert case["wind"]["pressure_pa"] == TS.BOOK.value("wind.pressure_pa") and case["wind"]["how"] and case["wind"]["from_book"]["status"] == "guess"
        theirs, ours = rebuild(m, name), m["ours"]["wind"][name]["greatest_movement_m"]
        assert abs(theirs / ours - 1) < 0.01, (name, theirs, ours)
        print(f"    two posts bolted at the top, {name}: {theirs * 1000:.3f} mm rebuilt, {ours * 1000:.3f} mm the sieve's")
    assert any("Wind as a steady pressure" in a for a in m["assumed"]) and m["ours"]["wind_leaves_out"]


def test_every_material_figure_names_its_source():
    with tempfile.TemporaryDirectory() as tmp:
        m = engineer.model(_pair(Path(tmp)))
    for name, mat in m["materials"].items():
        for key in ("E", "G", "density"):
            said = mat[f"{key}_from"]
            assert said["source"] and said["status"] in ("measured", "book", "given", "guess") and isinstance(said["read"], bool), (name, key)
    assert m["assumed"] and all(isinstance(a, str) and a for a in m["assumed"]) and "rough sieve" in m["ours"]["words"]
    assert m["counts"]["supports"] == 2 and all(s["held"] == engineer.FREEDOMS for s in m["supports"])
    assert math.isclose(m["members"][0]["area_m2"], 0.08 * 0.12)


def test_cables_are_in_what_is_assumed():
    import json

    with tempfile.TemporaryDirectory() as tmp:
        folder = _pair(Path(tmp))
        path = folder / structure.STRUCTURE_FILE
        record = json.loads(path.read_text(encoding="utf-8"))
        record["cables"] = [{"id": "CB.1", "kind": "span"}]  # by hand: only its being there matters here
        path.write_text(json.dumps(record), encoding="utf-8")
        m = engineer.model(folder)
    assert sum("cable" in a for a in m["assumed"]) == 1 and any("no part in holding anything up" in a for a in m["assumed"])


def test_a_model_of_the_trees_as_grown():
    s, _ = TS._leaning_pair()
    grown = dict(TS.GREEN, stems={"LM.L": {"y10": {"low_mm": 55.0, "high_mm": 60.0, "from": "grown"}}, "LM.R": {"y10": {"low_mm": 50.0, "high_mm": 50.0, "from": "grown"}}})
    with tempfile.TemporaryDirectory() as tmp:
        structure.write(s, Path(tmp) / s.name, replace=True, sound=False)
        m = engineer.model(Path(tmp) / s.name, "y10", "grown", plants=grown)
    sizes = sorted({x["section"]["diameter_m"] for x in m["members"] if x["section"]["shape"] == "round"})
    assert sizes == [0.05, 0.055] and m["bound"] == "grown" and any("simulator grew" in a and "flatters" in a for a in m["assumed"])
    assert abs(rebuild(m) / m["ours"]["greatest_movement_m"] - 1) < 0.01


def test_a_tie_is_a_support_named():
    with tempfile.TemporaryDirectory() as tmp:
        s = TS._post_by_a_wall([{"id": "T1", "line": "P", "at_m": 2.4, "to": "wall", "holds": "pin"}])
        structure.write(s, Path(tmp) / "post", replace=True, sound=False)
        m = engineer.model(Path(tmp) / "post")
    (tie,) = [x for x in m["supports"] if x.get("tie")]
    assert tie["tie"] == "T1" and tie["to"] == "wall" and tie["held"] == engineer.FREEDOMS[:3] and "rigid" in tie["why"], tie
    assert m["counts"]["supports"] == 2
    theirs, ours = rebuild(m), m["ours"]["greatest_movement_m"]
    assert abs(theirs / ours - 1) < 0.01, (theirs, ours)
    print(f"    a post tied to a wall: {theirs * 1000:.4f} mm rebuilt, {ours * 1000:.4f} mm the sieve's")



def test_the_worst_people_cases_rebuilt():
    with tempfile.TemporaryDirectory() as tmp:
        m = engineer.model(_pair(Path(tmp)))
    names = [k for k in m["loads"] if "one person" in k]
    assert len(names) == 2 and any("hung from" in k for k in names) and any("leaned on" in k for k in names), names
    for name in names:
        case = m["loads"][name]
        assert case["person"]["node"] and case["person"]["why"].startswith("the worst of every station")
        theirs, ours = rebuild(m, name), m["ours"]["people"][name]["greatest_movement_m"]
        assert abs(theirs / ours - 1) < 0.01, (name, theirs, ours)
        print(f"    two posts bolted at the top, {name}: {theirs * 1000:.3f} mm rebuilt, {ours * 1000:.3f} mm the sieve's")
    assert any("People: the worst one person" in a for a in m["assumed"])



def test_a_container_is_a_named_load():
    with tempfile.TemporaryDirectory() as tmp:
        s = TS._post_with_a_container()
        structure.write(s, Path(tmp) / "post", replace=True, sound=False)
        folder = Path(tmp) / "post"
        record = json.loads((folder / "structure.json").read_text(encoding="utf-8"))
        if "containers" not in record:  # until the structure has the kind, written by hand
            record["containers"] = s.__dict__["containers"]
            (folder / "structure.json").write_text(json.dumps(record), encoding="utf-8")
        try:
            m = engineer.model(folder)
        except Exception as error:  # noqa: BLE001
            if "no shape for yet" in str(error):
                print("    passed over: the structure has no shape for containers yet")
                return
            raise
    (c,) = m["loads"]["own weight"]["containers"]
    assert c["id"] == "C1" and abs(c["arm_m"] - 0.19) < 1e-6 and c["years"] is None
    theirs, ours = rebuild(m), m["ours"]["greatest_movement_m"]
    assert abs(theirs / ours - 1) < 0.01, (theirs, ours)
    print(f"    a post with a container: {theirs * 1000:.3f} mm rebuilt, {ours * 1000:.3f} mm the sieve's")



def test_the_page_names_what_is_asked_of_the_engineer():
    # each tie by name with what it puts into its block, each foot's footing, each joint stated stiff, each guessed figure
    with tempfile.TemporaryDirectory() as tmp:
        s = TS._post_by_a_wall([{"id": "T1", "line": "P", "at_m": 2.4, "to": "wall", "holds": "pin"}])
        s.meetings = []
        structure.write(s, Path(tmp) / "post", replace=True, sound=False)
        items = engineer.asked(Path(tmp) / "post")
        page = engineer.page(Path(tmp) / "post")
        wind = next(n for n in TS.standing.answer(Path(tmp) / "post", part="is")["notes"] if n["check"] == TS.standing.WIND and n["kind"] == "wind")
    (tie,) = [i for i in items if i["of"] == "T1"]
    most = max(wind["figures"]["ties"]["T1"][b]["sheared_kn"] for b in ("bare", "sheet"))
    assert abs(tie["figures"]["sheared_kn"] - most) < 0.01 and "into the wall" in tie["asks"] and "kN in shear" in tie["asks"], tie
    assert any(i["of"] == "P.foot" and "its footing" in i["asks"] for i in items), items
    assert any(i["of"] == "wind.pressure_pa" for i in items) and "T1, P at 2.40 m into the wall" in page and page.startswith("post: what is asked of the engineer"), page


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
