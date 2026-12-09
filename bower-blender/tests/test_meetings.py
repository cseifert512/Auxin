"""Where the timbers meet (bower/meetings.py). No Blender needed: python tests/test_meetings.py

The last two tests read snapshots from ../releases; the grove is ignored by git and is passed
over where it is not on this machine.
"""
import math
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import meetings as M  # noqa: E402
from bower import notes as N  # noqa: E402
from bower import structure  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

RELEASES = REPO.parent / "releases"
SIDE = 0.1  # the square timbers of these tests, m


def straight(line_id, start, end, depth_axis, side=SIDE):
    """A straight square timber from start to end, its section's depth facing depth_axis."""
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), depth_axis)
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), depth_axis)
    return Member(line_id, "primary", side, side, BezierPath((a, b)), family="rib")


def crossed(lift=0.0):
    """Two square timbers crossing square to each other in plan, the second lifted by `lift` above the first's level."""
    up = (0.0, 0.0, 1.0)
    return Structure("crossed", [straight("X", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up), straight("Y", (1.0, -1.0, 1.0 + lift), (1.0, 1.0, 1.0 + lift), up)])


def test_two_timbers_crossing_through_each_other_make_one_crossing():
    found = M.find(crossed())
    assert len(found) == 1, found
    m = found[0]
    assert m["word"] == "crossing" and m["id"] == "found.X+Y.1"
    assert abs(m["gap_m"] + SIDE) < 1e-6, m["gap_m"]  # the whole depth of one into the other
    assert abs(m["angle_deg"] - 90.0) < 0.05
    assert math.dist(m["at"], (1.0, 0.0, 1.0)) < 1e-4
    assert [abs(e["at_m"] - 1.0) < 1e-4 for e in m["between"]] == [True, True]
    assert all(SIDE - 1e-9 <= o <= SIDE + 2 * M.FINE_STEP_M for o in m["over_m"]), m["over_m"]
    assert m["lap"]["thick_m"] == [SIDE, SIDE] and m["lap"]["offset_m"] == 0.0


def test_a_crossing_says_it_costs_a_lap_half_each():
    checks, notes, paint = M.check(crossed())
    assert checks[0]["id"] == M.CHECK and checks[0]["lines"]["costs"] == 2 and checks[0]["meetings"]["crossing"] == 1
    (note,) = notes
    assert note["says"] == "costs" and note["about"] == ["X", "Y"]
    assert note["figures"]["notch_m"] == [0.05, 0.05]
    assert "notched 50 mm deep" in note["text"] and "geometry only" in note["text"]
    step, said = N.said_along(paint, "X")
    assert "costs" in said and said[0] == "fine" and said[-1] == "fine"
    assert abs(step * said.index("costs") - 1.0) < 0.1  # painted where they cross, and not along the whole line


def test_the_same_lifted_clear_are_near_by_that_gap():
    found = M.find(crossed(lift=SIDE + 0.03))
    assert len(found) == 1, found
    m = found[0]
    assert m["word"] == "near" and abs(m["gap_m"] - 0.03) < 1e-6, m
    assert m["over_m"] == [0.0, 0.0]
    _, notes, _ = M.check(crossed(lift=SIDE + 0.03))
    assert [n["says"] for n in notes] == ["unknown"] and "30 mm" in notes[0]["text"]


def test_lifted_further_than_near_they_do_not_meet():
    s = crossed(lift=SIDE + M.NEAR_M + 0.01)
    assert M.find(s) == []
    _, notes, paint = M.check(s)
    assert len(notes) == 2 and all("touches no other timber" in n["text"] and n["says"] == "unknown" for n in notes)
    assert paint == {}  # a lone timber keeps its note and is not painted


def test_a_lone_post_is_not_painted():
    post = Structure("post", [straight("POST", (0.0, 0.0, 0.0), (0.0, 0.0, 2.5), (1.0, 0.0, 0.0))])
    checks, notes, paint = M.check(post)
    assert paint == {} and [n["says"] for n in notes] == ["unknown"] and checks[0]["lines"]["unknown"] == 1


def test_parallel_timbers_side_by_side_run_together_over_their_length():
    up = (0.0, 0.0, 1.0)
    s = Structure("side-by-side", [straight("P", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0), up), straight("Q", (0.5, SIDE, 0.0), (2.5, SIDE, 0.0), up)])
    (m,) = M.find(s)
    assert m["word"] in ("running_together", "touching") and abs(m["gap_m"]) <= M.TOUCH_M, m
    assert all(abs(o - 1.5) <= 2 * M.FINE_STEP_M for o in m["over_m"]), m["over_m"]  # they lie side by side from 0.5 to 2.0 m
    assert abs(m["between"][0]["from_m"] - 0.5) <= 2 * M.FINE_STEP_M and abs(m["between"][1]["to_m"] - 1.5) <= 2 * M.FINE_STEP_M
    _, notes, _ = M.check(s)
    assert notes[0]["says"] == "unknown" and "cannot tell a bundle" in notes[0]["text"]


def test_a_line_that_crosses_another_twice_meets_it_twice():
    up = (0.0, 0.0, 1.0)
    a = straight("A", (0.0, 0.0, 0.0), (3.0, 0.0, 0.0), up)
    # a bow lying in the plane of A, crossing it at about 0.5 m and 2.5 m
    bow = Member("B", "primary", SIDE, SIDE, BezierPath((
        Anchor((0.5, -0.5, 0.0), (0.5, -0.8, 0.0), (0.5, 0.4, 0.0), up),
        Anchor((2.5, -0.5, 0.0), (2.5, 0.4, 0.0), (2.5, -0.8, 0.0), up))), family="rib")
    found = M.find(Structure("twice", [a, bow]))
    assert [m["word"] for m in found] == ["crossing", "crossing"], found
    assert [m["id"] for m in found] == ["found.A+B.1", "found.A+B.2"]
    assert found[0]["between"][0]["at_m"] < 1.5 < found[1]["between"][0]["at_m"]


def test_one_search_gives_both_the_answer_and_the_meetings():
    s = crossed()
    checks, notes, paint, found = M.at_table(s)
    assert (checks, notes, paint) == M.check(s, found) == M.check(s)
    assert [m["id"] for m in found] == ["found.X+Y.1"]


def stated(s, *meetings):
    """The structure with meetings stated by the designer (structure.json `meetings`)."""
    s.meetings = list(meetings)
    return s


def joins(a, at_a, b, at_b):
    return [{"line": a, "at_m": at_a}, {"line": b, "at_m": at_b}]


def test_a_found_meeting_with_nothing_stated_offers_the_join_that_would_state_it():
    _, notes, _ = M.check(crossed(), folder="work")
    (offer,) = [mv for mv in notes[0]["moves"] if mv.get("do") == "join"]
    assert offer["what"] == "lap" and offer["meeting"] == "MT.1"
    assert offer["command"] == "python -m bower.table join work MT.1 X@1.0000 Y@1.0000 --what=lap"
    up = (0.0, 0.0, 1.0)
    side = Structure("side", [straight("P", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0), up), straight("Q", (0.5, SIDE, 0.0), (2.5, SIDE, 0.0), up)])
    (offer,) = [mv for mv in M.check(side, folder="work")[1][0]["moves"] if mv.get("do") == "join"]
    assert offer["what"] == "bound" and abs(offer["over_m"] - 1.5) <= 2 * M.FINE_STEP_M and f"--what=bound --over={offer['over_m']:g}" in offer["command"]
    (offer,) = [mv for mv in M.check(crossed(lift=SIDE + 0.03), folder="work")[1][0]["moves"] if mv.get("do") == "join"]
    assert offer["what"] == "bolted"


def test_a_found_meeting_with_one_stated_at_its_place_is_told_as_that():
    lap = M.check(stated(crossed(), {"id": "MT.1", "joins": joins("X", 1.1, "Y", 0.95), "what": "lap"}))[1]
    assert [(n["says"], n["about"][0]) for n in lap] == [("costs", "MT.1")] and "notched 50 mm deep" in lap[0]["text"]
    assert not any(mv.get("do") == "join" for mv in lap[0]["moves"])
    bolted_into = M.check(stated(crossed(), {"id": "MT.1", "joins": joins("Y", 1.0, "X", 1.0), "what": "bolted"}))[1]
    assert [n["says"] for n in bolted_into] == ["no"] and "into each other" in bolted_into[0]["text"]
    spaced = M.check(stated(crossed(lift=SIDE + 0.03), {"id": "MT.1", "joins": joins("X", 1.0, "Y", 1.0), "what": "bolted"}))[1]
    assert [n["says"] for n in spaced] == ["costs"] and "30 mm" in spaced[0]["text"] and "spacer" in spaced[0]["text"]
    bound = M.check(stated(crossed(lift=SIDE + 0.03), {"id": "MT.1", "joins": joins("X", 1.0, "Y", 1.0), "what": "bound", "over_m": 0.3}))[1]
    assert [n["says"] for n in bound] == ["costs"] and "0.3 m stated" in bound[0]["text"]
    no_splice = M.check(stated(crossed(), {"id": "MT.1", "joins": joins("X", 1.0, "Y", 1.0), "what": "splice"}))[1]
    assert [n["says"] for n in no_splice] == ["no"]
    up = (0.0, 0.0, 1.0)
    end_to_end = Structure("ends", [straight("P", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), up), straight("Q", (0.7, SIDE, 0.0), (2.0, SIDE, 0.0), up)])
    splice = M.check(stated(end_to_end, {"id": "MT.1", "joins": joins("P", 0.85, "Q", 0.15), "what": "splice"}))[1]
    assert [n["says"] for n in splice] == ["costs"], splice


def test_a_stated_meeting_with_nothing_found_at_its_place_says_no_and_how_far_apart():
    s = stated(crossed(lift=SIDE + M.NEAR_M + 0.1), {"id": "MT.1", "joins": joins("X", 1.0, "Y", 1.0), "what": "bolted"})
    checks, notes, paint = M.check(s)
    (no,) = [n for n in notes if n["says"] == "no"]
    assert no["about"] == ["MT.1", "X", "Y"] and abs(no["figures"]["apart_m"] - (M.NEAR_M + 0.1)) < 1e-6 and "150 mm" in no["text"]
    assert not any("touches no other timber" in n["text"] for n in notes)  # a line with a meeting stated is not alone
    assert checks[0]["lines"]["no"] == 2 and "n" in paint["X"]["says"]
    missing = M.check(stated(crossed(), {"id": "MT.2", "joins": joins("X", 1.0, "Z", 1.0), "what": "lap"}))[1]
    assert any(n["says"] == "no" and "there is no line Z" in n["text"] for n in missing)


def test_crossed_willows_cross_once_near_two_and_a_half_metres_along_each():
    folder = RELEASES / "crossed-willows-v1"
    s = structure.read(folder)
    found = M.find(s)
    assert [m["word"] for m in found] == ["crossing"], found
    m = found[0]
    assert [e["line"] for e in m["between"]] == ["R.A", "R.B"]
    assert all(abs(e["at_m"] - 2.52) < 0.01 for e in m["between"]), m["between"]
    assert abs(m["gap_m"] + 0.22) < 1e-3  # their whole depth: they lie flush in one layer
    assert not m["ends"]
    _, _, paint = M.check(s)
    for rib in ("R.A", "R.B"):  # painted only around where they cross, and nothing said elsewhere
        step, said = N.said_along(paint, rib)
        painted = [k * step for k, word in enumerate(said) if word != "fine"]
        assert painted and all(abs(at - 2.52) <= M.PAINT_LEAST_M for at in painted), (rib, painted)


def off_centre(s, line_id: str, point) -> float:
    """How far a point is from a line's centre, read on the line as filed, the solids' own evaluation of it, every centimetre."""
    path = structure.as_filed(next(x for x in s.lines if x.id == line_id)).path
    return min(math.dist(point, st.point) for st in path.stations(0.01))


def test_each_meeting_note_and_offered_join_is_at_a_place_on_the_lines_it_names():
    willows = RELEASES / "crossed-willows-v1"
    side = Structure("side", [straight("A", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), (0.0, 0.0, 1.0)), straight("B", (0.0, 0.11, 1.0), (2.0, 0.11, 1.0), (0.0, 0.0, 1.0))])
    for s in [crossed(), crossed(0.05), side] + ([structure.read(willows)] if willows.exists() else []):
        checks, notes, paint = M.check(s, folder="here")
        placed = [n for n in notes if n["figures"].get("between")]
        assert placed and all("at" in n for n in placed)
        for n in placed:
            size = max(max(x.width, x.depth) for x in s.lines)
            for end in n["figures"]["between"]:
                assert off_centre(s, end["line"], n["at"]) <= size + max(n["figures"]["gap_m"], 0.0), (s.name, n["at"], end["line"])
            join = next(m for m in n["moves"] if m.get("do") == "join")
            assert join["at"] == n["at"]
            for point in n.get("from_to", []):
                assert off_centre(s, n["about"][0], point) <= 0.011  # on the first line's centre
    assert [len(n["from_to"]) for n in M.check(side)[1] if "from_to" in n] == [2]


def answers(found) -> str:
    """A short fingerprint of a check's whole answer, to hold it unchanged."""
    import hashlib
    import json

    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()[:16]


WAS = {"crossed-willows-v1": "9936fd1bb638d873", "trial-grove-stop1": "066c5606d266d04a"}  # meetings.at_table's checks, notes and paint, taken before lines could come and go; the grove's retaken when offers came to be tried against the check (only its offered joins changed), and again when a gap came to be the larger of the pieces' and the fine boxes' (two near meetings, 3.5 mm apart now 3.8 mm)


def test_with_no_line_phases_the_answer_is_as_it_was():
    for name, was in WAS.items():
        folder = RELEASES / name
        if folder.exists():
            assert answers(M.at_table(structure.read(folder, sound=False), "here")[:3]) == was, name


def in_years(s, **stays):
    """The structure with phases at years 0, 10 and 20, and each named line there only when told."""
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Ten", "year": 10}, {"id": "y20", "name": "Twenty", "year": 20}]
    s.line_phases = {lid: {"from": a, "until": b} for lid, (a, b) in stays.items()}
    return s


def test_a_meeting_on_a_line_taken_away_says_until_when():
    (note,) = [n for n in M.check(in_years(crossed(), Y=(None, "y10")))[1] if n["figures"].get("between")]
    assert note["text"].endswith(" This meeting is there only until year 10, when Y is taken away.") and note["figures"]["years"] == {"from": None, "until": 10}
    (note,) = [n for n in M.check(in_years(crossed(), X=("y0", "y20"), Y=("y10", None)))[1] if n["figures"].get("between")]
    assert "only from year 10, when Y comes, until year 20, when X is taken away." in note["text"]  # there from the first year is there always
    (plain,) = [n for n in M.check(crossed())[1] if n["figures"].get("between")]
    assert "years" not in plain["figures"] and "This meeting is there only" not in plain["text"]


def test_lines_never_there_together_do_not_meet_and_a_meeting_stated_between_them_is_a_fault():
    s = in_years(crossed(), X=(None, "y10"), Y=("y10", None))
    assert M.find(s) == []
    s = stated(s, {"id": "MT.1", "what": "lap", "joins": joins("X", 1.0, "Y", 1.0)})
    (fault,) = [n for n in M.check(s)[1] if n["says"] == "no"]
    assert fault["about"] == ["MT.1", "X", "Y"] and "never there in the same year: X is there until year 10; Y is there from year 10." in fault["text"]


def nudged(s, line_id: str, dz: float):
    """The structure with one line lifted by dz."""
    from dataclasses import replace

    lines = []
    for m in s.lines:
        if m.id == line_id:
            up = lambda v: (v[0], v[1], v[2] + dz)  # noqa: E731
            m = replace(m, path=structure.path_of([Anchor(up(a.co), up(a.handle_left), up(a.handle_right), a.depth_axis) for a in m.path.anchors]))
        lines.append(m)
    return replace(s, lines=lines)


def test_the_memo_measures_what_moved_and_never_serves_a_stale_answer():
    first = M.at_table(crossed(), "here")[:3]
    lifted = M.at_table(nudged(crossed(), "Y", 0.13), "here")[:3]
    assert lifted != first and [m["word"] for m in M.find(nudged(crossed(), "Y", 0.13))] == ["near"]  # lifted 130 mm: 30 mm clear of the other, near
    assert M.at_table(crossed(), "here")[:3] == first  # nudged back: as the first look, not what the memo kept of the nudge
    folder = RELEASES / "trial-grove-stop1"
    if not folder.exists():
        return
    s = structure.read(folder, sound=False)
    first = M.at_table(s, "here")[:3]
    took = []
    for k, dz in enumerate((0.01, 0.02, 0.03)):  # a second look after one line is nudged, each time a new nudge
        s = structure.read(folder, sound=False)  # read again, as the table does after every move
        moved = nudged(s, s.lines[k].id, dz)
        t0 = time.perf_counter()
        M.at_table(moved, "here")
        took.append(time.perf_counter() - t0)
    print(f"    the grove looked at again after one line moved: {min(took) * 1000:.0f} ms at best of three")
    assert min(took) < 0.1
    assert M.at_table(structure.read(folder, sound=False), "here")[:3] == first


def test_the_grove_search_has_not_become_slow_by_an_order():
    """Guards against the search becoming ten times slower, not against a busy machine: the best of three runs, against a generous limit."""
    folder = RELEASES / "trial-grove-stop1"
    if not folder.exists():
        print(f"    passed over: no {folder.name} on this machine")
        return
    s = structure.read(folder)
    assert len(s.lines) == 24
    M.find(s)  # the first look works out each line's facing once
    took = []
    for _ in range(3):
        M._PAIRS.clear()  # every pair measured afresh: this times the search, not the memo
        began = time.perf_counter()
        found = M.find(s)
        took.append(time.perf_counter() - began)
    print(f"    {len(found)} meetings among 24 lines in {min(took):.3f} s at best of three")
    assert min(took) < 3.0, took
    assert all(m["word"] in ("crossing", "touching", "running_together", "near") for m in found)


def end_into_side(into=0.06):
    """A post whose top end runs `into` metres into the side of a beam crossing over it."""
    up, east = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)
    beam = straight("B", (-1.0, 0.0, 2.0), (1.0, 0.0, 2.0), up)
    post = straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 2.0 - SIDE / 2.0 + into), east)
    return Structure("tee", [beam, post])


def test_no_offered_join_is_refused_when_taken():
    """Every join a note offers, stated as offered, is told as costs, never no; and the offer does not come back."""
    up = (0.0, 0.0, 1.0)
    side = Structure("side", [straight("P", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0), up), straight("Q", (0.5, SIDE, 0.0), (2.5, SIDE, 0.0), up)])
    for s in (crossed(), crossed(lift=SIDE + 0.03), side, end_into_side(0.0005)):
        _, notes, _ = M.check(s, folder="work")
        offers = [mv for n in notes for mv in n["moves"] if mv.get("do") == "join"]
        assert offers, s.name
        s.meetings = [{"id": mv["meeting"], "what": mv["what"], "joins": mv["joins"], **({"over_m": mv["over_m"]} if "over_m" in mv else {})} for mv in offers]
        _, again, _ = M.check(s, folder="work")
        told = [n for n in again if n["about"][0] in {mv["meeting"] for mv in offers}]
        assert told and all(n["says"] == "costs" for n in told), [(n["says"], n["text"]) for n in told]
        assert not [mv for n in again for mv in n["moves"] if mv.get("do") == "join"]


def test_an_end_run_into_the_side_of_another_is_offered_the_cut_that_lets_a_bolt_hold_it():
    s = end_into_side(0.06)
    (m,) = M.find(s)
    assert m["word"] == "crossing" and m["ends"] == ["P"], m
    _, notes, _ = M.check(s, folder="work")
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    assert not [mv for mv in note["moves"] if mv.get("do") == "join"]  # a bolt would be refused, and a lap does not fit an end
    (cut,) = [mv for mv in note["moves"] if mv.get("do") == "reshape"]
    assert cut["line"] == "P" and 60 <= cut["short_mm"] <= 62, cut
    assert f"Stop the end of P {cut['short_mm']} mm short" in cut["words"] and cut["command"].startswith("python -m bower.table reshape work P --anchors='[[")
    import json
    anchors = json.loads(cut["command"].split("--anchors='")[1].rstrip("'"))
    assert abs(anchors[-1][0][2] - (2.0 - SIDE / 2.0 + 0.06 - cut["short_mm"] / 1000.0)) < 1.5e-3 and anchors[0][0] == [0.0, 0.0, 0.0]  # the top end lowered by the cut, the foot left
    shorter = end_into_side(0.06 - cut["short_mm"] / 1000.0)  # cut as offered: now it meets face to face, and bolted is offered and holds
    _, notes, _ = M.check(shorter, folder="work")
    (bolt,) = [mv for n in notes for mv in n["moves"] if mv.get("do") == "join"]
    assert bolt["what"] == "bolted"


def test_the_cut_is_found_by_the_search_even_where_the_box_test_calls_the_end_clear():
    """On the seat, with its two end meetings unstated, the box test called both ends of T.1 clear (a cut of nothing), so no cut was offered: the cut is measured by the search it is offered against."""
    was = M._stop_short
    M._stop_short = lambda s, m, line_id: 0.0
    try:
        _, notes, _ = M.check(end_into_side(0.06), folder="work")
    finally:
        M._stop_short = was
    (cut,) = [mv for n in notes for mv in n["moves"] if mv.get("do") == "reshape"]
    assert 60 <= cut["short_mm"] <= 62, cut


def test_a_cut_the_table_would_refuse_says_what_stands_in_the_way_and_is_not_offered_to_take():
    s = end_into_side(0.06)
    s.sensors = [{"id": "SN.1", "on": "P", "at_m": 1.99, "reads": "movement", "note": ""}]  # near the top of the post, where the cut goes
    assert not structure.faults(s), structure.faults(s)
    _, notes, _ = M.check(s, folder="work")
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    (cut,) = [mv for mv in note["moves"] if "short_mm" in mv]
    assert "do" not in cut and "command" not in cut  # not to be taken as things stand
    assert cut["in_the_way"] and cut["in_the_way"][0].startswith("SN.1") and "SN.1" in cut["words"] and "Move that first" in cut["words"]
    assert "python -m bower.table reshape work P --anchors=" in cut["words"]  # the cut, to make once it is cleared


def test_where_no_cut_parts_them_the_offer_says_why_and_does_not_stop_at_no_kind_fits():
    was = M._cut_most, M._stop_short
    M._cut_most = lambda s, end_line, other: 0.004  # no cut it is allowed parts them
    M._stop_short = lambda s, m, line_id: 0.0  # and the box test is no help, as on the seat
    try:
        _, notes, _ = M.check(end_into_side(0.06), folder="work")
    finally:
        M._cut_most, M._stop_short = was
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    last = note["moves"][-1]["words"]
    assert "does not take it out of B, so stopping it short does not part them" in last and last.endswith("then state how they are held."), last


def test_a_stated_meeting_says_its_place_without_brackets():
    s = crossed(lift=SIDE + 0.003)
    s.meetings = [{"id": "MT.1", "what": "bolted", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}]
    _, notes, _ = M.check(s)
    (note,) = [n for n in notes if n["about"][0] == "MT.1"]
    assert "(" not in note["text"].split("bolted through")[0] and ", 1.00 m along X and 1.00 m along Y," in note["text"], note["text"]


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
