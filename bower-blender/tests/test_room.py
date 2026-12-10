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
        (note,) = [n for n in room.check(s, "here")[1] if n["says"] == "no" and n["check"] == room.CHECK]  # the bond, drawn apart on the side face, is room.bonds' to tell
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
    REPO.parent / "releases" / "crossed-willows-v1": "a8057bf43c1bbcff",  # retaken when room.bonds came to tell whether a bond's two touch (room.stems' answer unchanged), and when each note came to say who it waits on
    REPO.parent / "releases" / "trial-grove-stop1": "f8898481b7116f14",
    REPO / "work" / "room-slow" / "grove-trees-1": "18eaf785371cf12b",  # retaken when each open note came to carry a short name (short, nothing else changed), and when each note came to say who it waits on (waits_on, nothing else changed); before that when offers came to be tried against the check (only the offers and a together_m figure changed). The grove with a stem on each line: a working folder, not in git, passed over where absent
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
    assert [n["about"] for n in room.check(s)[1] if n["says"] == "no" and n["check"] == room.CHECK] == [["LM.A", "R.B"]]  # the bond, drawn apart, is room.bonds' to tell
    s.line_phases = {"R.B": {"from": None, "until": "y10"}}  # R.B taken away in year 10, the year LM.A is to be 80 mm by
    checks, notes, _ = room.check(s)
    assert not any(n["says"] == "no" for n in notes if n["check"] == room.CHECK) and checks[0]["stems"] == {"fine": 2, "costs": 0, "no": 0, "unknown": 0}
    gone = [n for n in notes if n["says"] == "unknown"]
    assert [n["about"] for n in gone] == [["LM.B"]] and gone[0]["text"].startswith("From year 10 LM.B has no timber along it: R.B is taken away then.") and gone[0]["phase"] == "y10"
    assert gone[0]["waits_on"] == "engineer" and all(n["waits_on"] == "designer" for n in notes if n is not gone[0])  # what then holds it up is the engineer's
    s.line_phases = {"R.B": {"from": None, "until": None}, "R.A": {"from": "y5", "until": None}}  # there in year 10: the clash stands, and nothing is named
    assert [n["about"] for n in room.check(s)[1] if n["says"] != "fine" and n["check"] == room.CHECK] == [["LM.A", "R.B"]]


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


# --- room.bonds: do a bond's two come together where it says ----------------------------------------------------------

def bond_notes(s, tried=True):
    return [n for n in room.check(s, "here", tried=tried)[1] if n["check"] == room.BONDS]


def test_a_bond_whose_two_touch_when_tied_is_fine_with_both_gaps_given():
    sys.path.insert(0, str(REPO / "tests"))
    from test_structure import crossed

    (note,) = bond_notes(crossed())  # LM.B stands its stock's 30 mm off the face, so their barks touch when tied in y0
    assert note["says"] == "fine" and note["about"] == ["BD.1", "LM.A", "LM.B"] and note["phase"] == "y0"
    assert note["figures"]["first"] == "y0" and note["figures"]["last"] == "y10" and abs(note["figures"]["gap_mm"]["first"]) <= 1.0 and note["figures"]["gap_mm"]["last"] < -1.0
    assert "when tied in y0 (both at their stock's 30 mm)" in note["text"] and "by y10 (both at the 80 mm asked of them)" in note["text"]


def test_a_bond_drawn_apart_is_a_no_with_a_tried_gap_that_taken_brings_them_together():
    sys.path.insert(0, str(REPO / "tests"))
    from test_structure import crossed

    s = crossed()
    s.living_members[1]["gap_m"] = 0.08  # LM.B stood 50 mm too far off its face
    (note,) = bond_notes(s)
    assert note["says"] == "no" and "50 mm apart when tied in y0" in note["text"], note["text"]
    gaps = [mv for mv in note["moves"] if mv.get("do") == "retrain"]
    assert gaps and all(mv["command"].startswith(f"python -m bower.table retrain here {mv['living']}") and f"--gap={mv['gap_m']:g}" in mv["command"] for mv in gaps)
    for mv in gaps:  # each taken, as offered: the bond holds, and room says no new no
        moved = crossed()
        moved.living_members[1]["gap_m"] = 0.08
        for m in moved.living_members:
            if m["id"] == mv["living"]:
                m["side"], m["gap_m"] = mv["side"], mv["gap_m"]
        assert [n["says"] for n in bond_notes(moved)] == ["fine"] and not [n for n in room.check(moved, "here")[1] if n["says"] == "no"], mv


def test_a_bond_stated_away_from_where_its_two_meet_is_offered_restated_where_they_touch():
    sys.path.insert(0, str(REPO / "tests"))
    from test_structure import crossed

    s = crossed()
    s.bonds[0]["joins"][0]["at_m"] = round(s.bonds[0]["joins"][0]["at_m"] - 0.4, 4)  # 0.4 m down LM.A from where they cross
    (note,) = bond_notes(s)
    assert note["says"] == "no" and "do not come together where it says" in note["text"]
    (restate,) = [mv for mv in note["moves"] if mv.get("do") == "bond"]
    assert restate["command"].startswith("python -m bower.table bond here BD.1 LM.A@") and "--plan=held@y0,grown_over@y5,tested@y10" in restate["command"]
    s.bonds[0]["joins"] = restate["joins"]
    assert [n["says"] for n in bond_notes(s)] == ["fine"]


def test_a_bond_whose_two_pass_into_each_other_when_tied_is_told_once_by_room_bonds():
    sys.path.insert(0, str(REPO / "tests"))
    from test_structure import crossed

    s = crossed()
    s.living_members[1]["gap_m"] = 0.0
    notes = room.check(s, "here")[1]
    told = [n for n in notes if "BD.1" in n["about"]]
    assert [(n["check"], n["says"], n["phase"]) for n in told] == [(room.BONDS, "no", "y0")] and "30 mm into each other when tied in y0" in told[0]["text"]


def test_untried_bond_cures_are_not_offered():
    sys.path.insert(0, str(REPO / "tests"))
    from test_structure import crossed

    s = crossed()
    s.living_members[1]["gap_m"] = 0.08
    (note,) = bond_notes(s, tried=False)
    assert note["says"] == "no" and not [mv for mv in note["moves"] if "command" in mv] and note["moves"][-1]["words"] == room.LOOK_TRIES


def test_a_stem_bonded_to_a_timber_is_not_told_it_runs_into_that_timber_at_the_bond():
    sys.path.insert(0, str(REPO / "tests"))
    from test_structure import crossed

    s = crossed()
    s.living_members[0]["side"] = "width+"  # LM.A on a side face meets the rib R.B that crosses
    (no,) = [n for n in room.check(s, "here")[1] if n["check"] == room.CHECK and n["says"] == "no"]
    at = no["figures"]["meets"][0]["at_m"]
    s.bonds = [{"id": "BD.9", "joins": [{"living": "LM.A", "at_m": at}, {"line": "R.B", "at_m": 1.0}], "how": "crossed", "held_by": "tied", "bark": "left", "plan": [{"state": "held", "by": "y0"}]}]
    assert not [n for n in room.check(s, "here")[1] if n["check"] == room.CHECK and n["says"] == "no"]  # meant to meet it there


# --- room.spans: does a span run clear between its ends -------------------------------------------------------------

def three_ribs(middle_to: float = 3.0, outer_z: float = 1.0):
    """Three ribs along x, 0.2 m apart, the middle one running to `middle_to`, and a span from the first to the third across it."""
    from bower.structure import Structure
    up = (0.0, 0.0, 1.0)

    def rib(line_id, y, z, to):
        a = Anchor((0.0, y, z), (-1.0, y, z), (to / 3.0, y, z), up)
        b = Anchor((to, y, z), (to * 2.0 / 3.0, y, z), (to + 1.0, y, z), up)
        return Member(line_id, "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")
    return Structure(name="ribs", lines=[rib("R.A", 0.0, outer_z, 3.0), rib("R.B", 0.2, 1.0, middle_to), rib("R.C", 0.4, outer_z, 3.0)],
                     phases=[{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Year 10", "year": 10}],
                     cables=[{"id": "S1", "kind": "span", "ends": [{"line": "R.A", "at_m": 1.0}, {"line": "R.C", "at_m": 2.0}], "diameter_mm": 6.0,
                              "standing": {"status": "guess", "source": "made up for a test"}}])


def span_notes(s):
    return [n for n in room.check(s, "here")[1] if n["check"] == room.SPANS]


def test_a_span_through_a_timber_says_where_and_how_far_off_its_centre_line_and_offers_an_end_moved():
    s = three_ribs(middle_to=1.6)
    (note,) = span_notes(s)
    assert note["says"] == "no" and note["about"] == ["S1", "R.B"] and "a hole to drill there" in note["text"], note["text"]
    (hit,) = note["figures"]["runs_through"]
    assert hit["what"] == "R.B" and hit["through"] and abs(hit["along_m"] - 1.5) < 0.05 and hit["off_centre_mm"] < 30.0
    moves = [mv for mv in note["moves"] if mv.get("do") == "restring"]
    assert moves and all(mv["command"].startswith("python -m bower.table restring here S1 --") for mv in moves)
    for mv in moves:  # each taken, as offered: the span runs clear
        moved = three_ribs(middle_to=1.6)
        if "through" in mv:  # kept where it is, threaded through the rib
            moved.cables[0]["through"] = mv["through"]
        else:
            k = 0 if "from_end" in mv else 1
            moved.cables[0]["ends"][k] = mv["from_end" if k == 0 else "to_end"]
        assert [n["says"] for n in span_notes(moved)] == ["fine"], mv


def test_a_span_through_several_timbers_has_one_note_for_each_and_one_more_timber_adds_one_note_leaving_the_others_as_they_were():
    def with_ribs(ys):
        s = three_ribs()
        for n, y in enumerate(ys):
            extra = three_ribs().lines[1]
            third = 3.0 / 3.0
            a = Anchor((0.0, y, 1.0), (-1.0, y, 1.0), (third, y, 1.0), (0.0, 0.0, 1.0))
            b = Anchor((3.0, y, 1.0), (2.0, y, 1.0), (4.0, y, 1.0), (0.0, 0.0, 1.0))
            s.lines.append(Member(f"R.X{n}", "primary", extra.width, extra.depth, BezierPath((a, b)), family="rib"))
        return [n for n in room.check(s, "here", tried=False, cures=False)[1] if n["check"] == room.SPANS]

    import json
    own = lambda n: json.dumps({k: n.get(k) for k in ("about", "says", "text", "figures", "kind", "short", "at")}, sort_keys=True)  # noqa: E731 - all but the shared moves
    before, after = with_ribs([0.1]), with_ribs([0.1, 0.3])
    assert before and all(n["says"] == "no" for n in before), before  # the list is not empty
    assert sorted(n["about"][1] for n in before) == ["R.B", "R.X0"] and all(len(n["about"]) == 2 for n in before)  # one note per timber run through
    assert len(after) == len(before) + 1 and {own(n) for n in before} <= {own(n) for n in after}  # one more timber: one more note, the others byte for byte
    (new,) = [n for n in after if own(n) not in {own(m) for m in before}]
    assert new["about"] == ["S1", "R.X1"] and [r["what"] for r in new["figures"]["runs_through"]] == ["R.X1"]
    assert all("also runs through" in n["more"][0] for n in after)  # each says the others a move of the cable clears with it


def test_a_span_no_end_can_clear_says_so_and_a_clear_one_is_fine():
    (note,) = span_notes(three_ribs())  # the middle rib runs the whole way: no end along its own timber clears it, and it may be stated through
    assert note["says"] == "no" and not [mv for mv in note["moves"] if mv.get("do") == "restring" and "along it, from" in mv["words"]]
    (thread,) = [mv for mv in note["moves"] if mv.get("through")]  # kept where it is and threaded through the rib it passes inside: a command, offered first
    assert thread is note["moves"][0] and thread["command"].split()[-1] == "--through=R.B" and "nothing that shows moves" in thread["words"], thread
    s = three_ribs()
    s.cables[0]["through"] = thread["through"]  # taken as offered: the span then runs clear
    assert [n["says"] for n in span_notes(s)] == ["fine"]


def test_a_thread_through_a_timber_the_maker_refuses_is_said_and_not_offered():
    was = room._maker_cable_nos
    room._maker_cable_nos = lambda s, cid, keep=False: {} if not any(c.get("through") for c in s.cables if isinstance(c, dict)) else {("making.send", "thread_clash", ("S1",), 1): "S1: a hole inside a notch"}
    try:
        (note,) = span_notes(three_ribs())
    finally:
        room._maker_cable_nos = was
    assert not [mv for mv in note["moves"] if mv.get("through")], note["moves"]
    (said,) = [mv for mv in note["moves"] if "maker's check does not allow it" in mv["words"]]
    assert "command" not in said and "S1: a hole inside a notch" in said["words"]
    (fine,) = span_notes(three_ribs(middle_to=0.5))
    assert fine["says"] == "fine"


def _threaded_offer(tmp_path, eye: dict):
    """The thread offered for three_ribs()'s span, with fixing eye-10 named, read against a book of details of the test's own whose eye-10 is `eye`."""
    import json
    import os

    from bower import pieces

    folder = tmp_path / f"details-{len(list(tmp_path.iterdir()))}"
    folder.mkdir()
    (folder / "details.json").write_text(json.dumps({"schema": pieces.DETAILS_SCHEMA, "name": "a test's details", "bolts": [],
                                                     "fixings": [{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": "made up for a test", **eye}]}), encoding="utf-8")
    was = os.environ.get(pieces.DETAILS_BOOK_VARIABLE)
    os.environ[pieces.DETAILS_BOOK_VARIABLE] = str(folder)
    try:
        s = three_ribs()
        s.cables[0]["fixing"] = "eye-10"
        asked, holes = len(room.MAKER_ASK), len(room.HOLE_ASK)
        (note,) = span_notes(s)
        (thread,) = [mv for mv in note["moves"] if mv.get("through")]
        return thread, len(room.MAKER_ASK) - asked, len(room.HOLE_ASK) - holes, s
    finally:
        if was is None:
            os.environ.pop(pieces.DETAILS_BOOK_VARIABLE, None)
        else:
            os.environ[pieces.DETAILS_BOOK_VARIABLE] = was


def test_a_thread_whose_hole_the_maker_cannot_size_says_so_with_the_makers_own_record_of_the_hole(tmp_path):
    from bower import pieces

    thread, asked, holes, s = _threaded_offer(tmp_path, {})  # the book names eye-10 but gives no figure for a hole a cable passes through
    assert thread is not None and thread["command"].endswith("--through=R.B") and asked == 2 and holes == 1  # the maker asked once of the design and once of the trial; the hole read once
    (rec,) = thread["figures"]["holes"]
    s.cables[0]["through"] = ["R.B"]
    (hole,) = [f for f in pieces.machine_features(s, s.lines[1], details=pieces.read_details(tmp_path / "details-0" / "details.json"))["features"] if f.get("for") == "S1"]
    assert rec["from_square_deg"] == hole["from_square_deg"] and rec["length_mm"] == hole["length_mm"] and rec["diameter_mm"] is None  # the maker's own record, not worked out again
    words = thread["words"]
    assert "It trades this no for 1 unknown of the maker's" in words and "no new fault" not in words, words
    assert (f"The maker cannot yet say the hole's size: the book gives no figure for a hole a cable passes through (thread_hole_mm, or thread_clearance_mm, on fixing eye-10); "
            f"drilled {hole['from_square_deg']:.0f} degrees off square through {hole['length_mm']:.0f} mm of R.B.") in words, words
    assert thread["maker_unknowns"] and "thread_hole_mm" in thread["maker_unknowns"][0]


def test_a_thread_whose_hole_the_book_sizes_says_the_size_and_trades_nothing(tmp_path):
    thread, asked, holes, s = _threaded_offer(tmp_path, {"thread_clearance_mm": 2})  # the cable's 6 mm and 2 mm clearance: an 8 mm hole
    words = thread["words"]
    (rec,) = thread["figures"]["holes"]
    assert rec["diameter_mm"] == 8.0 and "the hole's size" not in words, words  # sized by the book: no size is asked
    # the hole is drilled far off square (the span crosses R.B at a slant), so the maker's one unknown of kind "drilled", whether a drill can make it, is the one trade, and said
    assert thread["figures"]["maker_unknowns"] == 1 and "It trades this no for 1 unknown of the maker's" in words and f"drilled {rec['from_square_deg']:.0f} degrees off square" in words, words
    from bower import making, pieces
    s.cables[0]["through"] = ["R.B"]
    details = pieces.read_details(tmp_path / "details-0" / "details.json")
    (drilled,) = [n for n in making.send_check(s, details=details, cures=False)[1] if n["says"] == "unknown" and "S1" in n["about"] and "R.B" in n["about"]]
    assert drilled["kind"] == "drilled" and rec["from_square_deg"] > 5.0, drilled
    assert asked == 2 and holes == 1


def test_a_span_through_a_stem_is_a_no():
    s = three_ribs(outer_z=1.12)  # the span runs 50 mm over the middle rib's top, clear of it
    assert [n["says"] for n in span_notes(s)] == ["fine"]
    counts = {"diameter_mm": 80, "by": "y10", "standing": {"status": "given", "source": "a target made up for a test"}}
    s.living_members = [{"id": "LM.B", "plant": "PL.B", "along": "R.B", "from_m": 0.0, "to_m": None, "side": "depth+", "gap_m": 0.0, "after": None, "tie_every_m": None, "counts": counts}]
    (note,) = span_notes(s)
    assert note["says"] == "no" and note["about"] == ["S1", "LM.B"] and note["figures"]["runs_through"][0]["kind"] == "stem", note



def test_a_span_no_end_along_its_own_timber_clears_is_offered_an_end_on_another_and_one_stated_through_is_fine():
    s = three_ribs()
    s.lines = s.lines + [three_ribs().lines[2].__class__("R.D", "primary", 0.06, 0.14, BezierPath((Anchor((3.6, 0.2, 1.0), (3.6, 0.2, 0.7), (3.6, 0.2, 1.3), (1.0, 0.0, 0.0)), Anchor((3.6, 0.2, 2.0), (3.6, 0.2, 1.7), (3.6, 0.2, 2.3), (1.0, 0.0, 0.0)))), family="rib")]
    (note,) = span_notes(s)
    moves = [mv for mv in note["moves"] if mv.get("do") == "restring" and "through" not in mv]  # the thread through R.B is offered first, beside it
    assert len(moves) == 1 and moves[0]["moved_mm"] > 0 and "from where it is" in moves[0]["words"], note["moves"]
    k = 0 if "from_end" in moves[0] else 1
    s.cables[0]["ends"][k] = moves[0]["from_end" if k == 0 else "to_end"]
    assert [n["says"] for n in span_notes(s)] == ["fine"]
    s = three_ribs()
    s.cables[0]["through"] = ["R.B"]  # stated to pass through it: drilled, and fine there
    (fine,) = span_notes(s)
    assert fine["says"] == "fine" and "stated to pass through" in fine["text"] and "R.B" in fine["text"]


# --- room.ties: does each tie run clear to its neighbour, and land on it ----------------------------------------------

def tied(between=False, cable=False):
    """An upright post at the origin tied at 1.5 m up to a wall whose face is 1 m north of it; `between` puts a rail across the tie's way, `cable` a span across it."""
    from bower.structure import Structure

    def straight(line_id, a, b, depth_axis):
        third = tuple((q - p) / 3.0 for p, q in zip(a, b))
        return Member(line_id, "primary", 0.08, 0.08, BezierPath((Anchor(a, tuple(p - d for p, d in zip(a, third)), tuple(p + d for p, d in zip(a, third)), depth_axis),
                                                                  Anchor(b, tuple(p - d for p, d in zip(b, third)), tuple(p + d for p, d in zip(b, third)), depth_axis))), family="rib")
    lines = [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 2.5), (1.0, 0.0, 0.0)), straight("Q", (2.0, 0.0, 0.0), (2.0, 0.0, 2.5), (1.0, 0.0, 0.0))]
    if between:
        lines.append(straight("R", (-0.5, 0.5, 1.5), (0.5, 0.5, 1.5), (0.0, 0.0, 1.0)))
    s = Structure(name="tied", lines=lines, blocks=[{"id": "wall", "at": [0.0, 1.15], "size": [6.0, 0.3], "turned": 0.0, "height_m": 3.0}],
                  ties=[{"id": "T1", "line": "P", "at_m": 1.5, "to": "wall", "point": [0.0, 1.0, 1.5], "holds": "pin"}])
    if cable:
        s.lines.append(straight("S", (-0.5, 0.6, 0.0), (-0.5, 0.6, 2.5), (1.0, 0.0, 0.0)))
        s.lines.append(straight("U", (0.5, 0.6, 0.0), (0.5, 0.6, 2.5), (1.0, 0.0, 0.0)))
        s.cables = [{"id": "C1", "kind": "span", "ends": [{"line": "S", "at_m": 1.5}, {"line": "U", "at_m": 1.5}], "diameter_mm": 6.0, "standing": {"status": "guess", "source": "made up for a test"}}]
    return s


def tie_notes(s, tried=True):
    return [n for n in room.check(s, "here", tried=tried)[1] if n["check"] == room.TIES]


def test_a_clear_square_tie_is_measured_and_judged_fine():
    (measure,) = tie_notes(tied())
    assert measure["says"] == "fine" and measure.get("measure") and abs(measure["figures"]["length_m"] - 0.96) < 0.005 and measure["figures"]["angle_deg"] < 0.5, measure


def test_a_tie_through_a_timber_or_a_cable_is_a_no_with_a_tried_place_on_the_wall_that_clears():
    for s, what in ((tied(between=True), "R"), (tied(cable=True), "C1")):
        room.TIE_WORK["runs"] = 0
        notes = tie_notes(s)
        (no,) = [n for n in notes if n["says"] == "no"]
        assert no["about"] == ["T1", what] and no["waits_on"] == "designer" and no["figures"]["runs_through"][0]["what"] == what, no
        (move,) = [mv for mv in no["moves"] if mv.get("do") == "tie"]
        assert move["command"].startswith("python -m bower.table tie here T1 P@1.5 --to=wall --at=") and abs(move["point"][1] - 1.0) < 1e-6  # on the wall's face
        assert room.TIE_WORK["runs"] > 1  # the place offered was tried
        s.ties[0]["point"] = move["point"]
        assert not [n for n in tie_notes(s) if n["says"] == "no"]
        (measure,) = tie_notes(s)
        assert measure["figures"]["angle_deg"] > 1.0 and f"{measure['figures']['angle_deg']:.0f} degrees from square" in measure["text"]


def test_a_tie_off_its_block_is_a_no_saying_this_tools_figure_and_untried_offers_are_not_given():
    s = tied()
    s.ties[0]["point"] = [0.0, 0.98, 1.5]  # 20 mm short of the wall's face
    (no,) = [n for n in tie_notes(s) if n["says"] == "no"]
    assert "20 mm off wall's nearest face" in no["text"] and "within 5 mm of a face (this tool's own figure)" in no["text"]
    (move,) = no["moves"]
    assert move["point"] == [0.0, 1.0, 1.5] and "--at=0,1,1.5" in move["command"]
    (untried,) = [n for n in tie_notes(s, tried=False) if n["says"] == "no"]
    assert not [mv for mv in untried["moves"] if "command" in mv]


def test_a_tie_through_a_stem_at_its_thickest_is_a_no():
    s = tied()
    counts = {"diameter_mm": 80, "by": "y10", "standing": {"status": "given", "source": "a target made up for a test"}}
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Year 10", "year": 10}]
    s.living_members = [{"id": "LM.P", "plant": "PL.P", "along": "P", "from_m": 0.0, "to_m": None, "side": "width+", "gap_m": 0.0, "after": None, "tie_every_m": None, "counts": counts}]
    faces = structure.faces(s, "P", 1.5)["faces"]
    if faces["width-"]["normal"][1] > faces["width+"]["normal"][1]:  # the face towards the wall
        s.living_members[0]["side"] = "width-"
    (no,) = [n for n in tie_notes(s) if n["says"] == "no"]
    assert no["about"] == ["T1", "LM.P"] and no["figures"]["runs_through"][0]["kind"] == "stem"


def test_open_notes_of_the_room_checks_carry_a_short_name():
    s = tied(between=True)
    s.ties[0]["point"] = [0.0, 0.98, 1.5]
    shorts = {n["short"] for n in room.check(s, "here")[1] if n["says"] != "fine"}
    assert "a tie that misses its block" in shorts and all(len(x.split()) <= 8 for x in shorts)


# --- room.containers and room.routes ------------------------------------------------------------------------------------

def hung(**c):
    """The tied post and its neighbour, with a container C1 hung on P at 1.5 m on its width+ face (60 l, 400 x 300 x 300 mm) from year 0 to year 5, and what `c` changes."""
    s = tied()
    s.ties = []
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y5", "name": "Five", "year": 5}, {"id": "y10", "name": "Ten", "year": 10}]
    s.containers = [{"id": "C1", "on": {"line": "P", "at_m": 1.5, "side": "width+"}, "volume_l": 60, "size_mm": [400, 300, 300], "from": "y0", "until": "y5", "until_bond": None, **c}]
    return s


def of(s, check, tried=True):
    return [n for n in room.check(s, "here", tried=tried)[1] if n["check"] == check]


def test_a_clear_container_is_measured_by_how_high_it_hangs_and_a_box_with_no_size_is_said_to_be_taken():
    (measure,) = of(hung(), room.CONTAINERS)
    assert measure["says"] == "fine" and measure["figures"]["bottom_m"] == 1.35 and measure["figures"]["top_m"] == 1.65 and "1.35 m to 1.65 m above the ground" in measure["text"]
    (measure,) = of(hung(size_mm=None), room.CONTAINERS)
    side = (0.06 / 2.0) ** (1 / 3)
    assert "no size given: taken as a box of its 60 l, as deep as it is tall and twice as long, this tool's choice" in measure["text"] and abs(measure["figures"]["size_m"][0] - 2 * side) < 1e-3


def test_a_timber_through_a_container_is_a_no_with_a_tried_commanded_place_that_clears():
    from bower import table as T
    was = T.MOVES
    T.MOVES = tuple(T.MOVES) + ("container",) if "container" not in T.MOVES else T.MOVES  # as the table takes it once its container move is in, whether or not it is in this checkout
    try:
        _timber_through_a_container()
    finally:
        T.MOVES = was


def test_a_container_with_no_face_is_judged_on_the_first_face_that_clears_and_one_missing_a_thing_names_it():
    s = hung(size_mm=None)
    s.containers[0]["on"] = {"line": "P", "at_m": 1.5}
    (measure,) = of(s, room.CONTAINERS)
    assert measure["says"] == "fine" and "no face given in the file: judged on its depth+ face, the first of the four where it is clear" in measure["text"]
    s.containers[0]["on"] = {"line": "P"}
    (unknown,) = of(s, room.CONTAINERS)
    assert unknown["says"] == "unknown" and "has no distance along P (at_m)" in unknown["text"]


def _timber_through_a_container():
    s = hung()
    box = room.container_box(s, s.containers[0])
    x, y, z = box["centre"]
    s.lines.append(Member("R", "primary", 0.08, 0.08, BezierPath((Anchor((x, y - 1.0, z), (x, y - 1.3, z), (x, y - 0.7, z), (1.0, 0.0, 0.0)), Anchor((x, y + 1.0, z), (x, y + 0.7, z), (x, y + 1.3, z), (1.0, 0.0, 0.0)))), family="rib"))
    room.CONTAINER_WORK["boxes"] = 0
    (no,) = [n for n in of(s, room.CONTAINERS) if n["says"] == "no"]
    assert no["about"] == ["C1", "R"] and no["short"] == "something comes into a container's box" and no["waits_on"] == "designer"
    (move,) = no["moves"]
    assert room.CONTAINER_WORK["boxes"] > 1 and move["command"].startswith("python -m bower.table container here C1 P@") and "--volume=60 --size=400x300x300 --from=y0 --until=y5" in move["command"]
    s.containers[0]["on"] = move["on"]
    assert not [n for n in of(s, room.CONTAINERS) if n["says"] == "no"]
    assert not [mv for n in of(hung(), room.CONTAINERS, tried=False) for mv in n["moves"] if "command" in mv]


def test_a_container_over_a_place_below_its_headroom_is_a_no():
    s = hung()
    s.places = [{"id": "path", "at": [0.0, 0.0], "size": [4.0, 4.0], "turned": 0, "headroom_m": 2.2, "note": ""}]
    (no,) = [n for n in of(s, room.CONTAINERS, tried=False) if n["says"] == "no"]
    assert no["short"] == "a container over a place, below its headroom" and "below the place's headroom" in no["text"]


def test_a_stem_counts_at_the_thickness_it_has_in_the_years_the_container_hangs():
    s = hung()
    s.plants = [{"id": "PL.P", "bed": "bed1", "climbs": [], "taxon": "x", "stock": {"diameter_mm": 10, "length_m": None, "age_years": None, "standing": {"status": "given", "source": "made up for a test"}}}]
    s.living_members = [{"id": "LM.Q", "plant": "PL.P", "along": "P", "from_m": 0.0, "to_m": None, "side": "depth+", "gap_m": 0.0, "after": None, "tie_every_m": None,
                         "counts": {"diameter_mm": 120, "by": "y10", "standing": {"status": "given", "source": "a target made up for a test"}}}]
    clear = [n for n in of(s, room.CONTAINERS, tried=False) if n["says"] == "no" and "LM.Q" in n["about"]]
    s.containers[0]["until"] = None  # hangs on past year 10, when the stem is 120 mm
    grown = [n for n in of(s, room.CONTAINERS, tried=False) if n["says"] == "no" and "LM.Q" in n["about"]]
    assert not clear and grown and "the stem LM.Q" in grown[0]["text"]


def test_a_plant_whose_cable_starts_far_from_its_container_is_a_no_saying_this_tools_figure():
    s = hung()
    s.cables = [{"id": "Q.c", "kind": "along", "line": "Q", "from_m": 0.0, "to_m": None, "side": "width+", "off_m": 0.05, "diameter_mm": 4.0, "standing": {"status": "guess", "source": "made up"}}]
    s.plants = [{"id": "PL.C", "bed": "C1", "climbs": ["Q.c"], "taxon": "x"}]
    (no,) = [n for n in of(s, room.CONTAINERS) if n["says"] == "no"]
    assert no["short"] == "a container's plant far from what it climbs" and "0.3 m (this tool's own figure)" in no["text"]


def routed(*along, serves=("C1",)):
    s = hung()
    s.routes = [{"id": "R1", "what": "water", "from": [0.0, 0.0, 0.0], "along": list(along), "serves": list(serves), "diameter_mm": 16}]
    return s


def test_a_route_is_measured_by_length_kind_and_the_meetings_it_crosses():
    s = routed({"line": "P", "from_m": 0.0, "to_m": 1.4, "as": "channel", "face": "width+"})
    s.meetings = [{"id": "MT.1", "what": "bolted", "joins": [{"line": "P", "at_m": 0.8}, {"line": "Q", "at_m": 0.8}]}]
    notes = of(s, room.ROUTES)
    (measure,) = notes
    assert measure["says"] == "fine" and measure["figures"]["length_m"] == 1.4 and measure["figures"]["channel_m"] == 1.4 and measure["figures"]["meetings_crossed"] == ["MT.1"]
    assert "each a joint in the pipe there" in measure["text"]


def test_a_route_that_does_not_follow_on_ends_far_or_is_clipped_under_a_cable_is_a_no_of_each_kind():
    s = routed({"line": "P", "from_m": 0.0, "to_m": 1.0, "as": "clipped", "face": "width-"}, {"line": "Q", "from_m": 0.0, "to_m": 0.5, "as": "bore"})
    s.cables = [{"id": "P.c", "kind": "along", "line": "P", "from_m": 0.5, "to_m": None, "side": "width-", "off_m": 0.05, "diameter_mm": 4.0, "standing": {"status": "guess", "source": "made up"}}]
    shorts = {n["short"] for n in of(s, room.ROUTES) if n["says"] == "no"}
    assert shorts == {"a clipped pipe under a cable or stem", "a conduit's stretches do not follow on", "a conduit ends far from what it serves"}
    assert all(n["waits_on"] == "designer" for n in of(s, room.ROUTES))


def test_a_route_on_a_face_another_timber_lies_on_is_a_no():
    s = routed({"line": "P", "from_m": 0.0, "to_m": 1.45, "as": "channel", "face": "width+"})
    face, n, _ = room._face_point(s, "P", 0.5, "width+")
    c = tuple(a + b * 0.04 for a, b in zip(face, n))  # a rail lying on that face, across it
    across = room._cross3(n, (0.0, 0.0, 1.0))
    a, b = tuple(p - q * 0.5 for p, q in zip(c, across)), tuple(p + q * 0.5 for p, q in zip(c, across))
    third = tuple((q - p) / 3.0 for p, q in zip(a, b))
    s.lines.append(Member("R", "primary", 0.08, 0.08, BezierPath((Anchor(a, tuple(p - d for p, d in zip(a, third)), tuple(p + d for p, d in zip(a, third)), n),
                                                                  Anchor(b, tuple(p - d for p, d in zip(b, third)), tuple(p + d for p, d in zip(b, third)), n))), family="rib"))
    (no,) = [x for x in of(s, room.ROUTES) if x["says"] == "no"]
    assert no["short"] == "a conduit runs where a timber meets" and "R" in no["about"]




def test_asked_about_one_timber_room_gives_the_whole_answers_notes_touching_it_to_the_byte():
    import json
    from pathlib import Path
    from bower import structure
    cases = [structure.read(Path(__file__).parents[2] / "releases" / "crossed-willows-v1", sound=False), hung(), routed()]
    for s in cases:
        whole = room.check(s, "here")[1]
        for lid in [x.id for x in s.lines][:3]:
            ids = room.touching(s, {lid})
            part = room.check(s, "here", only=(lid,))[1]
            assert json.dumps(part, sort_keys=True) == json.dumps([n for n in whole if ids & set(n["about"])], sort_keys=True), (s.name, lid)


def test_clear_face_gives_the_first_face_where_a_container_is_clear_by_the_containers_test():
    s = hung(size_mm=None)
    face, words = room.clear_face(s, "P", 1.5, volume_l=60)
    s.containers[0]["on"] = {"line": "P", "at_m": 1.5}
    (measure,) = [n for n in of(s, room.CONTAINERS) if n["says"] == "fine"]
    assert face in structure.SIDES and f"{face} face" in words and f"judged on its {face} face" in measure["text"]
    face, words = room.clear_face(s, "P", 1.5)
    assert face is None and ("volume" in words or "size" in words), words
    assert room.clear_face(s, "nowhere", 1.0, volume_l=60) == (None, "There is no timber nowhere.")


def test_asked_about_one_timber_the_thread_is_put_to_the_maker_in_the_whole_design_and_reads_the_same():
    import json

    from bower import making
    s = three_ribs()
    for lid, y in (("R.F", 5.0), ("R.G", 5.4)):
        s.lines.append(Member(lid, "primary", 0.06, 0.14, BezierPath((Anchor((0.0, y, 1.0), (-1.0, y, 1.0), (1.0, y, 1.0), (0.0, 0.0, 1.0)),
                                                                     Anchor((3.0, y, 1.0), (2.0, y, 1.0), (4.0, y, 1.0), (0.0, 0.0, 1.0)))), family="rib"))
    s.cables.append({"id": "S9", "kind": "span", "ends": [{"line": "R.F", "at_m": 1.0}, {"line": "R.G", "at_m": 2.0}], "diameter_mm": 6.0,
                     "standing": {"status": "guess", "source": "made up for a test"}})  # far from R.B: a part about R.B leaves it out
    seen, was = [], making.send_check

    def asked(x, *a, **k):
        seen.append(sorted(c.get("id") for c in x.cables if isinstance(c, dict)))
        return was(x, *a, **k)

    making.send_check = asked
    room._MAKER_LAST.clear()
    room._MAKER_TRIAL.clear()
    try:
        (whole,) = [n for n in room.check(s, "here")[1] if n["check"] == room.SPANS and "S1" in n["about"]]
        room._MAKER_LAST.clear()
        room._MAKER_TRIAL.clear()
        start = len(seen)
        (part,) = [n for n in room.check(s, "here", only=["R.B"])[1] if n["check"] == room.SPANS and "S1" in n["about"]]
    finally:
        making.send_check = was
    assert seen[start:], "the narrowed check never asked the maker"  # the list is not empty
    assert all("S9" in cables for cables in seen[start:]), seen  # asked of the whole design, never of the part
    assert any(mv.get("through") for mv in part["moves"]) and json.dumps(part, sort_keys=True) == json.dumps(whole, sort_keys=True), (part, whole)


if __name__ == "__main__":
    import inspect
    import tempfile
    from pathlib import Path as _Path

    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        if "tmp_path" in inspect.signature(fn).parameters:  # as pytest gives it: a fresh folder of its own
            with tempfile.TemporaryDirectory() as tmp:
                fn(_Path(tmp))
        else:
            fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
