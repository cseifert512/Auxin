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
    assert "250 mm in" in note["text"] and "1.95 m, under B" in note["text"]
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



def test_into_a_place_by_no_more_than_the_tolerance_is_not_a_no_and_the_tolerance_is_said():
    s = beam_at(2.2 + SIDE / 2 - 0.003)  # its underside 3 mm into the headroom: rounds to nought
    (note,) = places.check(s)[1]
    assert note["says"] == "fine" and note["figures"]["tolerance_m"] == places.CLEAR_TOL_M and "choice of this tool" in note["figures"]["tolerance_is"]
    s = beam_at(2.2 + SIDE / 2 - 0.012)  # 12 mm in: a no, said in mm
    (note,) = places.check(s)[1]
    assert note["says"] == "no" and "12 mm in" in note["text"]
    assert any("5 mm or less is not said to come in" in line for line in places.check(s)[0][0]["more"])


def test_a_place_not_clear_offers_the_tried_nudge_of_the_timber_in_it_and_never_moves_the_place():
    s = Structure("posts", [Member("R", "primary", SIDE, SIDE, BezierPath((
        Anchor((-1.0, 0.0, 2.0), (-1.5, 0.0, 2.0), (-0.5, 0.0, 2.0), (0.0, 0.0, 1.0)),
        Anchor((0.0, 0.0, 2.0), (-0.3, 0.0, 2.0), (0.3, 0.0, 2.0), (0.0, 0.0, 1.0)),
        Anchor((1.0, 0.0, 2.0), (0.5, 0.0, 2.0), (1.5, 0.0, 2.0), (0.0, 0.0, 1.0)))), family="rib")])  # a beam with three anchors, low over the place
    s.places = [{"id": "PL.1", "at": [0.0, 0.0], "size": [0.6, 0.6], "turned": 0, "headroom_m": 2.2, "note": ""}]  # its middle is in the headroom
    from bower import meetings as M
    was_book = M._making_book
    M._making_book = lambda: None  # with no book of making: a 0.48 m lift of a 2 m beam bends it tighter than the real book allows, which is not what this test is of
    try:
        (note,) = places.check(s, "work/posts")[1]
    finally:
        M._making_book = was_book
    assert note["says"] == "no"
    (nudge,) = [mv for mv in note["moves"] if mv.get("do") == "nudge"]
    assert nudge["line"] == "R" and nudge["anchor"] == 1 and nudge["command"].startswith("python -m bower.table nudge work/posts R 1 ")
    assert not any("--size" in mv["words"] or "shrink" in mv["words"] for mv in note["moves"])
    moved, _ = M._nudged(s, "R", 1, nudge["by_m"])
    assert places.check(moved)[1][0]["says"] == "fine"  # taken, the place is clear


def test_a_first_pass_solves_no_nudge_marks_what_is_to_come_and_the_cures_give_the_whole_answer():
    import json

    from bower import meetings as M
    s = beam_at(2.0)  # the beam 250 mm into the place's headroom: a nudge out would be looked for
    s.lines = [Member("B", "primary", SIDE, SIDE, BezierPath((Anchor((-1.0, 0.0, 2.0), (-1.5, 0.0, 2.0), (-0.5, 0.0, 2.0), (0.0, 0.0, 1.0)),
                                                          Anchor((0.0, 0.0, 2.0), (-0.3, 0.0, 2.0), (0.3, 0.0, 2.0), (0.0, 0.0, 1.0)),
                                                          Anchor((1.0, 0.0, 2.0), (0.5, 0.0, 2.0), (1.5, 0.0, 2.0), (0.0, 0.0, 1.0)))), family="rib")]
    s.places[0]["size"] = [0.6, 0.6]  # its middle anchor in the headroom: one nudge takes it out
    was_book = M._making_book
    M._making_book = lambda: None
    try:
        asked = len(places.NUDGE_ASK)
        first = places.check(s, "here", cures=False)
        assert len(places.NUDGE_ASK) == asked  # no nudge solved or tried
        whole = places.check(s, "here")
        assert len(places.NUDGE_ASK) > asked  # the cures pass does look for it
        again = places.check(s, "here", cures=True)
    finally:
        M._making_book = was_book
    (f,), (w,) = first[1], whole[1]
    assert f["says"] == w["says"] == "no" and f["text"] == w["text"] and f["figures"] == w["figures"] and f["about"] == w["about"]
    assert f[M.CURES_KEY] == M.CURES_NOT_YET == "not looked for yet" and M.CURES_KEY not in w
    assert not [mv for mv in f["moves"] if mv.get("do") == "nudge"] and [mv for mv in w["moves"] if mv.get("do") == "nudge"]
    assert json.dumps(whole, sort_keys=True, default=repr) == json.dumps(again, sort_keys=True, default=repr)  # cures on: the whole answer, as it was
    fine = places.check(beam_at(3.0), cures=False)[1]
    assert fine and all(M.CURES_KEY not in n for n in fine)  # a fine note has no cure to come


def test_a_frozen_bench_is_offered_the_place_command_filled_in_from_its_rings():
    s = beam_at(3.0)
    s.places = [{"id": "A.bench", "word": "bench", "level_m": 0.45, "clear_above_m": None,
                 "solids": [{"type": "ring", "part": "seat", "centre_m": [-2.7, 0.0], "inner_m": 0.56, "outer_m": 1.2, "from_m": 0.39, "to_m": 0.45},
                            {"type": "ring", "part": "plinth", "centre_m": [-2.7, 0.0], "inner_m": 0.64, "outer_m": 0.92, "from_m": 0.0, "to_m": 0.39}]}]
    (note,) = places.check(s, "work/beam")[1]
    assert note["says"] == "unknown"
    (move,) = note["moves"]
    assert move["command"] == "python -m bower.table place work/beam A.bench --at=-2.7,0 --size=2.4x2.4" and "2.20 m" in move["words"] and "1.12 m across its middle" in move["words"]


def care(ground=1.6, steps=2.6, tower=3.6, limit=3.6):
    """A book of care figures chosen for a test, as the reach tests make one."""
    import json
    import tempfile

    from bower import book as books
    from bower import reach
    figures = {f: {"value": v, "unit": "m above the ground", "status": "guess", "source": "made up for a test", "read": False} for f, v in zip(reach.FIGURES, (ground, steps, tower, limit))}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "care.json"
        path.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's care", "figures": figures}), encoding="utf-8")
        return reach.book_of_care(path)


def potted(height: float, **c) -> Structure:
    """An upright post with a 60 l container (400 x 300 x 300 mm) hung at `height` on it, from year 0 to year 5."""
    s = Structure("post", [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 4.0), (1.0, 0.0, 0.0))])
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y5", "name": "Five", "year": 5}]
    s.containers = [{"id": "C1", "on": {"line": "P", "at_m": height, "side": "width+"}, "volume_l": 60, "size_mm": [400, 300, 300], "from": "y0", "until": "y5", "until_bond": None, **c}]
    return s


def test_a_container_is_a_place_to_tend_reached_in_the_reach_checks_words_and_taken_off_in_its_year():
    checks, notes = places.tend(potted(2.0), book=care())
    (note,) = notes
    assert checks[0]["id"] == places.TEND and note["says"] == "costs" and note["short"] == "a container tended from steps" and note["waits_on"] == "designer"
    assert "2.15 m above the ground (its top), from steps or a low platform: watered by hand, since no route serves it" in note["text"]
    assert "In year 5 (y5, its until) someone must reach it there, from steps or a low platform, with it in hand: 60 l of soil, wet, to carry down." in note["text"]
    (low,) = places.tend(potted(1.0), book=care())[1]
    assert low["says"] == "fine" and "short" not in low and "from the ground" in low["text"]
    s = potted(2.0, until=None)
    s.routes = [{"id": "R1", "what": "water", "along": [{"line": "P", "from_m": 0.0, "to_m": 2.0, "as": "bore"}], "serves": ["C1"]}]
    (served,) = places.tend(s, book=care())[1]
    assert "watered by R1" in served["text"] and "no until" in served["text"]
    from bower import reach
    was = reach.book_of_care
    reach.book_of_care = lambda path=None: None  # no book of care on the machine
    try:
        (unknown,) = places.tend(potted(2.0))[1]
    finally:
        reach.book_of_care = was
    assert unknown["says"] == "unknown" and unknown["waits_on"] == "site" and unknown["short"] == "how a container is reached is not known"


def test_tending_is_told_with_the_places_and_without_them():
    s = potted(2.0)
    assert [c["id"] for c in places.check(s)[0]] == [places.TEND]
    s.places = [{"id": "PL.1", "at": [5.0, 5.0], "size": [1.0, 1.0], "turned": 0, "headroom_m": 2.2, "note": ""}]
    assert [c["id"] for c in places.check(s)[0]] == [places.CHECK, places.TEND]


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for name, fn in tests:
        fn()
        print("ok ", name)
    print(f"{len(tests)} passed")
