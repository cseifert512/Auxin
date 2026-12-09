"""Is each place clear to its headroom? (bower/places.py). No Blender needed: python tests/test_places.py"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import notes as N  # noqa: E402
from bower import places  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

SIDE = 0.1


def straight(line_id, start, end, depth_axis=(0.0, 0.0, 1.0)):
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), depth_axis)
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), depth_axis)
    return Member(line_id, "primary", SIDE, SIDE, BezierPath((a, b)), family="rib")


def beam_at(height: float) -> Structure:
    """A beam 4 m long across over a 2 by 1 m place at the origin, its centre `height` above the ground; the place's headroom 2.2 m."""
    s = Structure("beam", [straight("B", (-2.0, 0.0, height), (2.0, 0.0, height))])
    s.places = [{"id": "PL.1", "at": [0.0, 0.0], "size": [2.0, 1.0], "turned": 0, "headroom_m": 2.2, "note": ""}]
    return s


def test_a_beam_above_the_headroom_leaves_the_place_clear_and_says_the_clear_height():
    checks, notes, paint = places.check(beam_at(3.0))
    (note,) = notes
    assert checks[0]["id"] == places.CHECK and checks[0]["asks"] == places.ASKS and checks[0]["places"]["fine"] == 1
    assert note["says"] == "fine" and note["figures"]["clear_m"] == 2.95 and note["figures"]["clear_under"] == "B" and paint == {}
    assert "2.95 m, under B" in note["text"]
    assert N.checks_out_of_shape(checks) in ("", None)


def test_a_beam_in_the_headroom_says_no_how_far_in_and_where():
    checks, notes, paint = places.check(beam_at(2.0))
    (note,) = notes
    assert note["says"] == "no" and note["about"] == ["PL.1", "B"]
    (e,) = note["figures"]["enters"]
    assert e["what"] == "B" and e["kind"] == "timber" and abs(e["into_m"] - 0.25) < 1e-6 and abs(e["lowest_m"] - 1.95) < 1e-6  # its underside at 1.95 m, 0.25 m under 2.2
    assert abs(note["at"][2] - 1.95) < 1e-6 and abs(note["at"][1]) <= SIDE / 2 + 1e-9  # at the beam's underside, over the place
    assert "0.25 m in" in note["text"] and "1.95 m, under B" in note["text"]
    letters = paint["B"]["says"]
    assert "n" in letters and letters[0] == "f" and letters[-1] == "f"  # painted only where it is over the place


def test_a_turned_place_turns_its_box():
    s = beam_at(2.0)
    s.lines = [straight("B", (2.0, -2.0, 2.0), (2.0, 2.0, 2.0))]  # a beam running north-south at x = 2: beside the place as laid, over it once turned a quarter
    assert places.check(s)[1][0]["says"] == "fine"
    s.places[0]["size"], s.places[0]["at"] = [5.0, 1.0], [0.0, 0.0]
    assert places.check(s)[1][0]["says"] == "no"
    s.places[0]["turned"] = 90.0
    assert places.check(s)[1][0]["says"] == "fine"


def test_a_stem_at_its_planned_thickness_comes_in_where_its_bare_line_does_not():
    s = beam_at(2.4)  # the beam clear: underside at 2.35 m
    s.living_members = [{"id": "LM.1", "plant": "PL.A", "along": "B", "from_m": 0.0, "to_m": None, "side": "depth-", "gap_m": 0.0, "after": None, "tie_every_m": None,
                         "counts": {"diameter_mm": 400, "by": "y10", "standing": {"status": "given", "source": "a target made up for a test"}}}]
    (note,) = places.check(s)[1]
    assert note["says"] == "no" and [e["what"] for e in note["figures"]["enters"]] == ["LM.1"]
    (e,) = note["figures"]["enters"]
    assert e["kind"] == "stem" and abs(e["lowest_m"] - 1.95) < 0.01  # hung under the beam: 2.35 less 0.4 m of stem


def test_where_a_line_is_taken_away_each_year_has_its_own_note():
    s = beam_at(2.0)
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Ten", "year": 10}]
    s.line_phases = {"B": {"from": None, "until": "y10"}}
    notes = places.check(s)[1]
    assert [(n["phase"], n["says"]) for n in notes] == [("y0", "no"), ("y10", "fine")]
    assert notes[0]["text"].startswith("From year 0 until year 10:") and notes[1]["text"].startswith("From year 10:")
    assert "Nothing of the structure is over it" in notes[1]["text"]


def test_no_places_no_check():
    s = beam_at(2.0)
    s.places = []
    assert places.check(s) == ([], [], {})


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for name, fn in tests:
        fn()
        print("ok ", name)
    print(f"{len(tests)} passed")
