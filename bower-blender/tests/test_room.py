"""Room for a stem: the arithmetic room.py writes out by hand, held to structure.off_section. No Blender needed: python tests/test_room.py

room.py works out how far a point is outside a timber's section itself, in its inmost loop,
because it is asked hundreds of thousands of times after every move. These tests fail where
structure.off_section is changed and room.py is not, or the other way round.
"""
import math
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import room, structure  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402

SECTIONS = ((0.08, 0.22), (0.06, 0.14), (0.2, 0.05))  # width, depth, m: a lattice rib, a grove blade, a flat board
STEP = 0.02


def bent(width: float, depth: float, twist: float) -> Member:
    """A bent, twisted timber of this section, so that its stations face every way."""
    a = Anchor((0.0, 0.0, 0.0), (-0.3, 0.0, -0.2), (0.3, 0.0, 0.2), (0.0, 0.0, 1.0))
    b = Anchor((1.0, 0.6, 0.8), (0.7, 0.4, 0.8), (1.3, 0.8, 0.8), (math.sin(twist), 0.0, math.cos(twist)))
    return Member(f"T{width}", "primary", width, depth, BezierPath((a, b)))


def made_up_points(rng, line: Member, count: int) -> list:
    """Points near a timber: inside it, on it, and up to a quarter metre off it."""
    out = []
    for _ in range(count):
        st = line.path.station_at(rng.uniform(0.0, line.path.length))
        out.append(tuple(c + rng.uniform(-0.25, 0.25) * w + rng.uniform(-0.25, 0.25) * d + rng.uniform(-0.03, 0.03) * t
                         for c, w, d, t in zip(st.point, st.width_axis, st.depth_axis, st.tangent)))
    return out


def test_off_is_off_section():
    rng = random.Random(1)
    for (width, depth), twist in zip(SECTIONS, (0.0, 0.7, 1.4)):
        line = bent(width, depth, twist)
        for p in made_up_points(rng, line, 150):
            st = line.path.station_at(rng.uniform(0.0, line.path.length))
            u = tuple(a - b for a, b in zip(p, st.point))
            assert abs(room._off(*u, st.width_axis, st.depth_axis, width / 2.0, depth / 2.0) - structure.off_section(p, st, line)) < 1e-12


def test_outside_is_off_section_with_the_step():
    rng = random.Random(2)
    for (width, depth), twist in zip(SECTIONS, (0.3, 1.1, 0.0)):
        line = bent(width, depth, twist)
        for p in made_up_points(rng, line, 150):
            st = line.path.station_at(rng.uniform(0.0, line.path.length))
            u = tuple(a - b for a, b in zip(p, st.point))
            past = abs(sum(x * y for x, y in zip(u, st.tangent))) - STEP / 2.0
            off = structure.off_section(p, st, line)
            want = off if past <= 0 else math.hypot(max(off, 0.0), past)
            got = room._outside(p, (st.point, st.tangent, st.width_axis, st.depth_axis), width / 2.0, depth / 2.0, STEP / 2.0)
            assert abs(got - want) < 1e-12


def test_the_inmost_loop_is_off_section():
    """_into_line's own written-out loop, against every station worked out with structure.off_section."""
    rng = random.Random(3)
    for (width, depth), twist in zip(SECTIONS, (0.9, 0.0, 0.5)):
        line = bent(width, depth, twist)
        stations = line.path.stations(STEP)
        points = made_up_points(rng, line, 120)
        least = []
        for p in points:
            values = []
            for st in stations:
                u = tuple(a - b for a, b in zip(p, st.point))
                past = abs(sum(x * y for x, y in zip(u, st.tangent))) - STEP / 2.0
                off = structure.off_section(p, st, line)
                values.append(off if past <= 0 else math.hypot(max(off, 0.0), past))
            least.append(min(values))
        for k in range(0, len(points), 10):  # each stretch of points, so that each comes out deepest in turn
            some = points[k : k + 10]
            deepest, where = room._into_line(some, line, STEP)
            want = max(-x for x in least[k : k + 10])
            assert abs(deepest - want) < 1e-12 and abs(-least[k + where] - want) < 1e-12


def off_stem(s, member: dict, point, diameter_mm: float) -> float:
    """How far a point is from a stem's centre, read every centimetre by structure.stem_points, the evaluation its solid is drawn from."""
    return min(math.dist(point, p) for _, p, _ in structure.stem_points(s, member, diameter_mm, 0.01))


def off_line(s, line_id: str, point) -> float:
    """How far a point is from a timber's centre, read on the line as filed every centimetre."""
    path = structure.as_filed(next(x for x in s.lines if x.id == line_id)).path
    return min(math.dist(point, st.point) for st in path.stations(0.01))


def test_each_room_note_and_offered_bond_is_at_its_place_on_the_first_stem():
    sys.path.insert(0, str(REPO / "tests"))
    from test_table import crossed

    apart = crossed()
    apart.bonds = []  # two stems that meet unbonded: a note on the pair, and a bond offered
    beside = crossed()
    beside.living_members[0]["side"] = "width+"  # a stem that meets the rib that crosses
    for s in (apart, beside):
        members = {m["id"]: m for m in s.living_members}
        lines = {x.id: x for x in s.lines}
        (note,) = [n for n in room.check(s, "here")[1] if n["says"] == "no"]
        stem = members[note["about"][0]]
        d = note["figures"]["diameter_mm"][0] if isinstance(note["figures"]["diameter_mm"], list) else note["figures"]["diameter_mm"]
        assert off_stem(s, stem, note["at"], d) < 0.006, note["at"]  # on the first stem
        along = lines[stem["along"]]
        assert off_line(s, along.id, note["at"]) <= max(along.width, along.depth) + stem.get("gap_m", 0.0) + d / 1000.0  # beside the timber it is trained on
        for m in note["figures"]["meets"]:
            what = m["with"]
            if what in lines:  # within a section and a stem's thickness of the timber it runs into
                assert off_line(s, what, note["at"]) <= max(lines[what].width, lines[what].depth) + d / 1000.0
        for move in note["moves"]:
            if move.get("do") == "bond":
                first = members[move["joins"][0]["living"]]
                assert off_stem(s, first, move["at"], d) < 0.006 and math.dist(move["at"], note["at"]) < 0.2


def answers(found) -> str:
    """A short fingerprint of a check's whole answer, to hold it unchanged."""
    import hashlib
    import json

    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()[:16]


WAS = {  # room.check's checks, notes and paint, taken before lines could come and go
    REPO.parent / "releases" / "crossed-willows-v1": "bba188213524b4ec",
    REPO.parent / "releases" / "trial-grove-stop1": "f8898481b7116f14",
    REPO / "work" / "room-slow" / "grove-trees-1": "54ed6bafe1d1bb51",  # retaken when offers came to be tried against the check (only the offers and a together_m figure changed). The grove with a stem on each line: a working folder, not in git, passed over where absent
}


def test_with_no_line_phases_the_answer_is_as_it_was():
    for folder, was in WAS.items():
        if folder.exists():
            assert answers(room.check(structure.read(folder, sound=False), "here")) == was, folder


def test_room_is_asked_against_the_timber_there_in_its_year_and_a_stem_whose_timber_goes_is_named():
    sys.path.insert(0, str(REPO / "tests"))
    from test_table import crossed

    s = crossed()
    s.living_members[0]["side"] = "width+"  # on a side face LM.A meets the rib R.B that crosses
    assert [n["about"] for n in room.check(s)[1] if n["says"] == "no"] == [["LM.A"]]
    s.line_phases = {"R.B": {"from": None, "until": "y10"}}  # R.B taken away in year 10, the year LM.A is to be 80 mm by
    checks, notes, _ = room.check(s)
    assert not any(n["says"] == "no" for n in notes) and checks[0]["stems"] == {"fine": 2, "costs": 0, "no": 0, "unknown": 0}
    gone = [n for n in notes if n["says"] == "unknown"]
    assert [n["about"] for n in gone] == [["LM.B"]] and gone[0]["text"].startswith("From year 10 LM.B has no timber along it: R.B is taken away then.") and gone[0]["phase"] == "y10"
    s.line_phases = {"R.B": {"from": None, "until": None}, "R.A": {"from": "y5", "until": None}}  # there in year 10: the clash stands, and nothing is named
    assert [n["about"] for n in room.check(s)[1] if n["says"] != "fine"] == [["LM.A"]]


def side_by_side():
    """Two ribs 3 m long 0.2 m apart, side by side, with a stem on the facing side of each: they run into each other all along."""
    from bower.structure import Structure
    up = (0.0, 0.0, 1.0)

    def rib(line_id, y):
        a = Anchor((0.0, y, 1.0), (-1.0, y, 1.0), (1.0, y, 1.0), up)
        b = Anchor((3.0, y, 1.0), (2.0, y, 1.0), (4.0, y, 1.0), up)
        return Member(line_id, "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")
    counts = {"diameter_mm": 80, "by": "y10", "standing": {"status": "given", "source": "a target made up for a test"}}
    s = Structure(name="beside", lines=[rib("R.A", 0.0), rib("R.B", 0.2)],
                  phases=[{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Year 10", "year": 10}],
                  living_members=[{"id": "LM.A", "plant": "PL.A", "along": "R.A", "from_m": 0.0, "to_m": None, "side": "width+", "gap_m": 0.0, "after": None, "tie_every_m": None, "counts": dict(counts)},
                                  {"id": "LM.B", "plant": "PL.B", "along": "R.B", "from_m": 0.0, "to_m": None, "side": "width-", "gap_m": 0.0, "after": None, "tie_every_m": None, "counts": dict(counts)}])
    faces = structure.faces(s, "R.A", 1.5)["faces"]  # which width face of R.A looks at R.B, along +y
    if faces["width-"]["normal"][1] > faces["width+"]["normal"][1]:
        s.living_members[0]["side"], s.living_members[1]["side"] = "width-", "width+"
    return s


def pair_note(s):
    return [n for n in room.check(s, "here")[1] if n["says"] == "no" and len(n["about"]) == 2]


def test_two_stems_run_together_are_offered_another_face_not_a_bond_and_the_face_clears_them():
    s = side_by_side()
    (note,) = pair_note(s)
    assert note["figures"]["together_m"] > 2.0, note["figures"]
    assert not [mv for mv in note["moves"] if mv.get("do") == "bond"]  # a bond holds one place, not a run
    faces = [mv for mv in note["moves"] if mv.get("do") == "retrain"]
    assert faces and all(mv["command"] == f"python -m bower.table retrain here {mv['living']} --side={mv['side']}" for mv in faces)
    for mv in faces:  # each taken, as offered: the two no longer run into each other, and nothing new is said no of
        moved = side_by_side()
        for m in moved.living_members:
            if m["id"] == mv["living"]:
                m["side"] = mv["side"]
        assert not pair_note(moved) and not [n for n in room.check(moved, "here")[1] if n["says"] == "no"], mv


def test_another_face_is_tried_against_every_stem_it_can_meet_not_only_the_one_it_was_offered_for():
    s = side_by_side()
    third = dict(s.living_members[0], id="LM.C", plant="PL.C", side="depth+")  # on R.A's top face: clear of both as drawn
    s.living_members.append(third)
    assert [n["about"] for n in room.check(s, "here")[1] if n["says"] == "no"] == [["LM.A", "LM.B"]]
    (note,) = pair_note(s)
    faces = [mv for mv in note["moves"] if mv.get("do") == "retrain"]
    assert faces and not [mv for mv in faces if mv["living"] == "LM.A" and mv["side"] == "depth+"], faces  # it clears LM.B, and runs into LM.C
    for mv in faces:  # each taken, as offered: nothing at all is said no of
        moved = side_by_side()
        moved.living_members.append(dict(third))
        for m in moved.living_members:
            if m["id"] == mv["living"]:
                m["side"] = mv["side"]
        assert not [n for n in room.check(moved, "here")[1] if n["says"] == "no"], mv


def test_where_no_face_clears_a_run_together_it_says_so_and_offers_no_bond():
    s = side_by_side()
    up = (0.0, 0.0, 1.0)

    def blocker(line_id, y, z):  # a rib in the way of a stem on one face
        return Member(line_id, "primary", 0.06, 0.14, BezierPath((Anchor((0.0, y, z), (-1.0, y, z), (1.0, y, z), up), Anchor((3.0, y, z), (2.0, y, z), (4.0, y, z), up))), family="rib")
    s.lines = s.lines + [blocker(f"K.{n}", y, z) for n, (y, z) in enumerate(((0.0, 1.2), (0.0, 0.8), (0.2, 1.2), (0.2, 0.8), (-0.12, 1.0), (0.32, 1.0)))]
    assert not [n for n in room.check(s, "here")[1] if n["says"] == "no" and len(n["about"]) == 1]  # as drawn, only the two stems are in each other's way
    (note,) = pair_note(s)
    assert not [mv for mv in note["moves"] if mv.get("do") in ("bond", "retrain")], note["moves"]
    assert any("bundle" in mv["words"] and "run together over" in mv["words"] for mv in note["moves"])


def test_a_bond_is_offered_for_a_crossing_and_taken_it_clears_them():
    sys.path.insert(0, str(REPO / "tests"))
    from test_table import crossed

    s = crossed()
    s.bonds = []
    (note,) = pair_note(s)
    (bond,) = [mv for mv in note["moves"] if mv.get("do") == "bond"]
    s.bonds = [{"id": bond["bond"], "joins": bond["joins"], "how": bond["how"], "held_by": bond["held_by"], "bark": bond["bark"], "plan": bond["plan"]}]
    assert not pair_note(s) and not [n for n in room.check(s, "here")[1] if n["says"] == "no"]


def test_the_memo_of_tried_offers_changes_no_answer_and_a_move_tries_again_only_what_it_touched():
    import time
    folder = REPO / "work" / "room-slow" / "grove-trees-1"
    cases = [side_by_side()]
    if folder.exists():
        cases.append(structure.read(folder, sound=False))
    for s in cases:
        room._TRIED.clear()
        room.TRY_MEMO = False
        try:
            plain = room.check(s, "here")
        finally:
            room.TRY_MEMO = True
        assert room.check(s, "here") == plain and room.check(s, "here") == plain  # the first look fills the memo, the second reads it
        moved = structure.read(folder, sound=False) if s is not cases[0] else side_by_side()
        moved.living_members[0] = dict(moved.living_members[0], gap_m=0.01)
        room.TRY_MEMO = False
        try:
            want = room.check(moved, "here")
        finally:
            room.TRY_MEMO = True
        assert room.check(moved, "here") == want
    if folder.exists():
        s = structure.read(folder, sound=False)
        room.check(s, "here")
        was = dict(room.WORK)
        began = time.perf_counter()
        room.check(s, "here")
        print(f"    room on the grove looked at again: {room.WORK['tried'] - was['tried']} trials worked afresh, {room.WORK['served'] - was['served']} served, in {time.perf_counter() - began:.3f} s (printed, not asserted)")
        assert room.WORK["tried"] == was["tried"]  # nothing changed: no offer is tried again


def test_untried_offers_are_not_offered():
    (note,) = [n for n in room.check(side_by_side(), "here", tried=False)[1] if len(n["about"]) == 2]
    assert not [mv for mv in note["moves"] if "command" in mv] and "A look" in note["moves"][-1]["words"]


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
