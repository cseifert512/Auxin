"""What one piece of timber is, in its own coordinates (bower/pieces.py). No Blender needed: python tests/test_pieces.py

The snapshots are read from ../releases; the grove is ignored by git and is passed over where it is not on this machine.
"""
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import pieces as P  # noqa: E402
from bower import structure  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

RELEASES = REPO.parent / "releases"
WILLOWS, GROVE = RELEASES / "crossed-willows-v1", RELEASES / "trial-grove-stop1"


def straight(line_id, start, end, depth_axis=(0.0, 0.0, 1.0), side=0.1):
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), depth_axis)
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), depth_axis)
    return Member(line_id, "primary", side, side, BezierPath((a, b)), family="rib")


def crossed(*meetings):
    """Two square timbers 4.6 m long crossing flush at the middle of each, 2.3 m along both."""
    s = Structure("crossed", [straight("X", (0.0, 0.0, 1.0), (4.6, 0.0, 1.0)), straight("Y", (2.3, -2.3, 1.0), (2.3, 2.3, 1.0))])
    s.meetings = list(meetings)
    return s


def back_on_site(s, piece) -> float:
    """The most any flat point, taken through each copy's place, is from that copy's centre line where it should be, mm."""
    flat = np.array(piece["flat"])
    worst = 0.0
    lines = {m.id: m for m in s.lines}
    first = structure.as_filed(lines[piece["id"]])
    ss = [st.s for st in first.path.stations(P.FLAT_STEP_M)]
    for place in piece["places"]:
        path = structure.as_filed(lines[place["line"]]).path
        length = path.length
        site = np.array([path.station_at(x * length / ss[-1] if place["sense"] == "as drawn" else length - x * length / ss[-1]).point for x in ss])
        moved = flat @ np.array(place["rotation"]).T + np.array(place["origin_m"])
        worst = max(worst, float(np.linalg.norm(moved - site, axis=1).max()) * 1000.0)
    return worst


def test_flat_points_put_back_through_each_place_are_the_site_centre_line():
    for folder in (WILLOWS, GROVE):
        if not folder.exists():
            continue
        s = structure.read(folder, sound=False)
        for piece in P.of(s):
            assert back_on_site(s, piece) < 0.1, (folder.name, piece["id"])
            assert abs(piece["flat"][0][0]) < 1e-9 and abs(piece["flat"][-1][1]) < 1e-6 and abs(piece["flat"][-1][2]) < 1e-6  # its start at the origin, its end on x


def test_a_module_s_copies_share_one_piece():
    if not GROVE.exists():
        return
    s = structure.read(GROVE, sound=False)
    pieces = P.of(s)
    assert len(pieces) == 12 and sorted(x for p in pieces for x in p["copies"]) == sorted(m.id for m in s.lines)
    assert next(p for p in pieces if p["id"] == "A.E.1")["copies"] == ["A.E.1", "B.W.1"]


def test_a_lap_at_2_3_m_is_at_2_3_m_on_both_pieces_on_faces_that_face_each_other():
    s = crossed({"id": "MT.1", "what": "lap", "joins": [{"line": "X", "at_m": 2.3}, {"line": "Y", "at_m": 2.3}]})
    pieces = {p["id"]: p for p in P.of(s)}
    laps = {lid: next(f for f in pieces[lid]["features"] if f["kind"] == "meeting") for lid in ("X", "Y")}
    for lid, lap in laps.items():
        assert lap["what"] == "lap" and abs(lap["at_m"] - 2.3) < 1e-9 and lap["depth_mm"] is None and lap["depth"].startswith("unknown")
        assert abs(lap["overlap_mm"] - 100.0) < 1.0 and not pieces[lid]["open"]
    normal = {lid: np.array(structure.faces(s, lid, 2.3)["faces"][laps[lid]["face"]]["normal"]) for lid in ("X", "Y")}
    assert float(np.dot(normal["X"], normal["Y"])) < -0.99, laps  # the two cut faces face each other


def test_a_found_meeting_nothing_states_is_open_and_not_a_feature():
    pieces = P.of(crossed())
    for p in pieces:
        assert [o["word"] for o in p["open"]] == ["crossing"] and not [f for f in p["features"] if f["kind"] == "meeting"]
        assert p["not_held"][0] == "1 meeting on this piece is not stated"
    said = P.words(pieces)
    assert "open (found, not stated): crossing" in said and said.endswith(P.NOT_HERE)


def test_a_straight_piece_lies_on_one_flat_bed_and_its_mass_needs_a_density():
    p = P.of(crossed())[0]
    assert p["out_of_plane_mm"] < 1e-6 and p["one_flat_bed"] and p["mass_kg"] is None and abs(p["length_m"] - 4.6) < 1e-6


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
