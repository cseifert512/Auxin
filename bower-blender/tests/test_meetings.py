"""Where the timbers meet (bower/meetings.py). No Blender needed: python tests/test_meetings.py

The last two tests read snapshots from ../releases; the grove is ignored by git and is passed
over where it is not on this machine.
"""
import json
import math
import re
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


def test_lifted_further_than_a_section_depth_they_do_not_meet():
    s = crossed(lift=SIDE + M.NEAR_DEPTHS * SIDE + 0.01)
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
    assert [m["word"] for m in found] == ["crossing", "crossing"], found  # the bow stays within a section's depth of A between the two: that goes with the crossings, and never makes them one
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
    assert offer["what"] == "lap" and offer["meeting"] == "MT.X+Y.1"  # named from the pair, so that what one meeting is offered never turns on another
    assert offer["command"] == "python -m bower.table join work MT.X+Y.1 X@1.0000 Y@1.0000 --what=lap"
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
    assert [n["says"] for n in bound] == ["no"] and "they lie at 90 degrees to each other" in bound[0]["text"]  # bound is side by side: square across, it is not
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


WAS = {"crossed-willows-v1": "7bcaa0bde1535867", "trial-grove-stop1": "9d6a328ec8f6449f"}  # meetings.at_table's checks, notes and paint, taken before lines could come and go; the grove's retaken when offers came to be tried against the check (only its offered joins changed), and again when a gap came to be the larger of the pieces' and the fine boxes' (two near meetings, 3.5 mm apart now 3.8 mm), and again when timbers passing within a section's depth came to be asked about, each with its tried nudges, and again when bound came to mean side by side, and again when the nudges came to say what they do once and plainly, and again when each note came to say who it waits on (waits_on, nothing else changed), and both again when each open note came to carry a short name (short, nothing else changed), and again when a nudge came to be tried against the maker's bending rule, measured as the table makes it, and to offer the statement to make after it, and the willows again when an offered meeting came to be named from its pair (MT.R.A+R.B.1, not MT.1), and the grove with it (nothing else changed), and both when each note came to carry its kind (kind, nothing else changed), and the grove when an offer of two commands came to say so first and to carry both (commands), a near miss at an end came to be offered that end brought onto the other's face, and where every nudge bends a timber too tight the words came to name the least bad; the grove again when "did you mean them to meet?" came to offer stating a pass (42 near misses each gained that one move; with those moves taken out the answer is 28597ea956a41675, as before)


def test_with_no_line_phases_the_answer_is_as_it_was():
    was_book = M._making_book
    M._making_book = lambda: None  # taken with no book of making (book/ is not in git): the same answer on every machine, whatever another test has set
    try:
        for name, was in WAS.items():
            folder = RELEASES / name
            if folder.exists():
                assert answers(M.at_table(structure.read(folder, sound=False), "here")[:3]) == was, name
    finally:
        M._making_book = was_book


def test_a_nudge_that_would_bend_a_rib_tighter_than_it_can_be_made_is_not_offered_and_the_words_say_so():
    sys.path.insert(0, str(REPO / "tests"))
    from test_making import a_book

    up, h = (0.0, 0.0, 1.0), 0.15
    anchors = [Anchor((x, 0.0, 1.0), (x - h, 0.0, 1.0), (x + h, 0.0, 1.0), up) for x in (0.0, 1.0, 2.0)]
    s = Structure("kinked", [Member("X", "primary", SIDE, SIDE, BezierPath(tuple(anchors)), family="rib")])
    trial, moved = M._nudged(s, "X", 1, (0.0, 0.0, 0.4))  # its middle thrown up 400 mm on short handles: a bend no lamella takes
    was_book = M._making_book
    M._making_book = lambda: a_book()
    try:
        kinks = M._kinks(s, trial, moved)
        assert kinks and all(M.KINK in k and "the least it can be made to is" in k for k in kinks), kinks
        assert not M._kinks(s, s, moved)  # as drawn: nothing new
    finally:
        M._making_book = was_book
    M._making_book = lambda: None
    try:
        assert not M._kinks(s, trial, moved)  # no book: no kink weighed, none said
    finally:
        M._making_book = was_book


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
    pairs = sum(1 for i, a in enumerate(s.lines) for b in s.lines[i:] if M.together(s, a.id, b.id))
    was = dict(M.WORK)
    M.at_table(structure.read(folder, sound=False), "here")  # read again, as the table does after every move: nothing changed
    assert M.WORK["searched"] == was["searched"] and M.WORK["tried"] == was["tried"], "nothing changed: nothing is searched or tried again"
    for k, dz in enumerate((0.01, 0.02, 0.03)):  # a second look after one line is nudged, each time a new nudge
        s = structure.read(folder, sound=False)
        moved = nudged(s, s.lines[k].id, dz)
        was = dict(M.WORK)
        t0 = time.perf_counter()
        M.find(moved)
        searched = M.WORK["searched"] - was["searched"]
        with_it = sum(1 for b in moved.lines if M.together(moved, moved.lines[k].id, b.id))  # the pairs with the moved line, itself among them
        assert searched == with_it, f"after one line moved, only the pairs with that line are searched again: {searched} of {pairs}, not {with_it}"
        M.at_table(moved, "here")
        near = sum(1 for m in M.find(moved) if m["word"] == "near")
        assert M.WORK["tried"] - was["tried"] <= 2 * near  # what is tried again: at most the near misses' two nudges each (the grove is one tight bundle, so a moved line reaches most of them)
        print(f"    the grove looked at again after {moved.lines[k].id} moved: {searched} of {pairs} pairs searched, {M.WORK['tried'] - was['tried']} nudges tried, in {time.perf_counter() - t0:.1f} s (printed, not asserted)")
    assert M.at_table(structure.read(folder, sound=False), "here")[:3] == first


def test_the_grove_search_does_no_more_work_than_it_did():
    """Counts the work, not the time: every pair of the grove's lines is looked at once, and each searched once; the near misses are tried once each, and their copies' not again."""
    folder = RELEASES / "trial-grove-stop1"
    if not folder.exists():
        print(f"    passed over: no {folder.name} on this machine")
        return
    s = structure.read(folder)
    assert len(s.lines) == 24
    M.find(s)  # the first look works out each line's facing once
    M._PAIRS.clear(), M._NUDGES.clear()  # every pair measured afresh
    was = dict(M.WORK)
    began = time.perf_counter()
    found = M.find(s)
    _, notes, _ = M.check(s, found, "here")
    pairs = sum(1 for i, a in enumerate(s.lines) for b in s.lines[i:] if M.together(s, a.id, b.id))
    searched, tried = M.WORK["searched"] - was["searched"], M.WORK["tried"] - was["tried"]
    near = sum(1 for m in found if m["word"] == "near")
    print(f"    {len(found)} meetings among 24 lines: {searched} of {pairs} pairs searched, {tried} nudges tried for {near} near misses, in {time.perf_counter() - began:.1f} s (printed, not asserted)")
    assert searched == pairs
    assert tried <= 2 * near  # at most a nudge to touch and one onto one layer for each, and none again for a copy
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
    for s in (crossed(), crossed(lift=SIDE + 0.03), side):  # an end into a side is not here: seen along a bolt the two do not face each other, so no join is offered (the next test)
        _, notes, _ = M.check(s, folder="work")
        offers = [mv for n in notes for mv in n["moves"] if mv.get("do") == "join"]
        assert offers, s.name
        s.meetings = [{"id": mv["meeting"], "what": mv["what"], "joins": mv["joins"], **({"over_m": mv["over_m"]} if "over_m" in mv else {})} for mv in offers]
        _, again, _ = M.check(s, folder="work")
        told = [n for n in again if n["about"][0] in {mv["meeting"] for mv in offers}]
        assert told and all(n["says"] == "costs" for n in told), [(n["says"], n["text"]) for n in told]
        assert not [mv for n in again for mv in n["moves"] if mv.get("do") == "join"]


def without_extend(test):
    """A test of the offer as made before the table could run a timber on (a nudge of its end anchor): the table's list of moves without extend while it runs."""
    import functools

    @functools.wraps(test)
    def run():
        from bower import table as T
        was = T.MOVES
        T.MOVES = tuple(x for x in T.MOVES if x != "extend")
        try:
            test()
        finally:
            T.MOVES = was
    return run


@without_extend
def test_an_end_run_into_the_side_of_another_is_offered_running_on_and_a_lap_not_a_cut_to_a_bolt():
    """Cut back, the post's end would butt the beam's side, and seen along a bolt the two would not face each other: the cure is the house rule's flush lap, the end run on past the beam."""
    for into in (0.06, 0.0005):
        s = end_into_side(into)
        (m,) = M.find(s)
        assert m["ends"] == ["P"], m
        _, notes, _ = M.check(s, folder="work")
        (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
        assert not [mv for mv in note["moves"] if mv.get("do") in ("join", "reshape")], note["moves"]  # neither a bolt nor the cut to one
        (run,) = [mv for mv in note["moves"] if mv.get("then") == "lap"]
        assert run["command"].startswith("python -m bower.table nudge work P 1 ") and run["and_then"].endswith("--what=lap --cut=half") and run["proud_mm"] >= 20
        moved, _ = M._nudged(s, "P", 1, run["by_m"])
        joins = [{"line": end.split("@")[0], "at_m": float(end.split("@")[1])} for end in run["and_then"].split()[6:8]]
        moved.meetings = [{"id": run["and_then"].split()[5], "joins": joins, "what": "lap", "cut_share": 0.5}]
        told = [n for n in M.check(moved, folder="work")[1] if n["about"][0] == moved.meetings[0]["id"]]
        assert [n["says"] for n in told] == ["costs"], [(n["says"], n["text"]) for n in told]


def test_the_cut_is_found_by_the_search_even_where_the_box_test_calls_the_end_clear_and_refused_where_it_leaves_no_bolt():
    """On the seat the box test called both ends of T.1 clear (a cut of nothing): the cut is measured by the search. Cut back, the post would butt the beam's side, which leaves room for no bolt, so it is told why and not offered."""
    was = M._stop_short, M._run_on, M._nudges
    M._stop_short = lambda s, m, line_id: 0.0
    M._run_on = lambda *a, **k: [{"words": "No run on here."}]
    M._nudges = lambda *a, **k: [{"words": "No nudge here."}]
    try:
        _, notes, _ = M.check(end_into_side(0.06), folder="work")
    finally:
        M._stop_short, M._run_on, M._nudges = was
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    last = note["moves"][-1]["words"]
    assert not [mv for mv in note["moves"] if mv.get("do") == "reshape"] and "would leave it butting B's side" in last and "room for no bolt" in last, last
    mm = int(last.split("stopping the end of P ")[1].split(" mm")[0])
    assert 60 <= mm <= 62, last


def test_a_sensor_near_the_end_does_not_stop_the_run_on_offered_for_an_end_in_a_side():
    s = end_into_side(0.06)
    s.sensors = [{"id": "SN.1", "on": "P", "at_m": 1.99, "reads": "movement", "note": ""}]  # near the top of the post, where a cut would have gone
    assert not structure.faults(s), structure.faults(s)
    _, notes, _ = M.check(s, folder="work")
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    assert [mv["line"] for mv in note["moves"] if mv.get("then") == "lap" and "command" in mv] == ["P"] and not [mv for mv in note["moves"] if "short_mm" in mv]


def test_where_no_cut_parts_them_the_offer_says_why_and_does_not_stop_at_no_kind_fits():
    _, notes, _ = M.check(end_into_side(0.06), folder="work")
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    assert any(mv.get("do") == "nudge" for mv in note["moves"])  # as drawn, the nudge apart passes: a cure beside the cut
    was = M._cut_most, M._stop_short, M._nudges
    M._cut_most = lambda s, end_line, other: 0.004  # no cut it is allowed parts them
    M._stop_short = lambda s, m, line_id: 0.0  # and the box test is no help, as on the seat
    M._nudges = lambda *a, **k: [{"words": "No nudge of one anchor of either timber that parts them passes the trial: none here."}]  # nor any nudge
    try:
        _, notes, _ = M.check(end_into_side(0.06), folder="work")
    finally:
        M._cut_most, M._stop_short, M._nudges = was
    (note,) = [n for n in notes if "P" in n["about"] and "B" in n["about"]]
    last = note["moves"][-1]["words"]
    assert "No cure passes its trial" in last and "does not take it out of B, so stopping it short does not part them" in last and "none here" in last, last
    assert last.endswith("then state how they are held."), last


def test_a_stated_meeting_says_its_place_without_brackets():
    s = crossed(lift=SIDE + 0.003)
    s.meetings = [{"id": "MT.1", "what": "bolted", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}]
    _, notes, _ = M.check(s)
    (note,) = [n for n in notes if n["about"][0] == "MT.1"]
    assert "(" not in note["text"].split("bolted through")[0] and ", 1.00 m along X and 1.00 m along Y," in note["text"], note["text"]


def butted(reverse=False):
    """A post X along x and a rail Y square to it whose end stops against X's side, flush in height: seen along a bolt (upright) the two do not face each other."""
    up = (0.0, 0.0, 1.0)
    ends = ((1.0, -1.0, 1.0), (1.0, -SIDE / 2.0, 1.0))
    y = straight("Y", *(ends[::-1] if reverse else ends), up)
    s = Structure("butted", [straight("X", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up), y])
    s.meetings = [{"id": "MT.1", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 0.0 if reverse else round(y.path.length, 4)}], "what": "bolted"}]
    return s


@without_extend
def test_bolted_where_the_two_do_not_face_each_other_is_a_no_cured_by_running_on_and_lapping():
    s = butted()
    (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
    assert note["says"] == "no" and "do not face each other at all" in note["text"] and note["figures"]["facing_m"] < M.BOLT_FACE_LEAST_M and note["waits_on"] == "designer", note["text"]
    (move,) = note["moves"]
    assert move["command"].startswith("python -m bower.table nudge here Y 1 ") and move["and_then"].startswith("python -m bower.table join here MT.1 X@") and move["and_then"].endswith("--what=lap --cut=half")
    assert move["proud_mm"] >= M.RUN_ON_MARGIN_M * 1000.0 and f"stands {move['proud_mm']} mm proud" in move["words"]
    trial, _ = M._nudged(s, "Y", 1, move["by_m"])  # taken, as offered, and restated a lap
    joins = [{"line": end.split("@")[0], "at_m": float(end.split("@")[1])} for end in move["and_then"].split()[6:8]]
    trial.meetings = [{"id": "MT.1", "joins": joins, "what": "lap", "cut_share": 0.5}]
    (after,) = [n for n in M.check(trial, folder="here")[1] if "MT.1" in n["about"]]
    assert after["says"] == "costs" and "stated a lap" in after["text"], after["text"]


@without_extend
def test_a_timber_run_on_at_its_start_names_what_the_table_would_leave_behind_and_is_not_offered_to_take():
    s = butted(reverse=True)
    s.lines.append(straight("Z", (0.0, -0.6, 1.0), (2.0, -0.6, 1.0), (0.0, 0.0, 1.0)))
    y_len = s.lines[1].path.length
    s.meetings.append({"id": "MT.2", "joins": [{"line": "Y", "at_m": round(y_len - 0.6 + SIDE / 2.0, 4)}, {"line": "Z", "at_m": 1.0}], "what": "lap"})
    (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
    (move,) = [mv for mv in note["moves"] if mv.get("shifts")]  # the run on; the end brought onto the other's face is offered beside it
    assert "command" not in move and move["shifts"]["things"] == ["MT.2"] and "MT.2" in move["words"], move


def _faulty_structures():
    """Structures that between them give every kind of fault structure.faults gives, as read off it: the name and no lines; a field of the wrong shape (it stops there);
    things with no id (it stops there); and one structure with a fault in each kind of thing it looks at."""
    up = (0.0, 0.0, 1.0)
    line = lambda: straight("L", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0), up)  # noqa: E731
    yield Structure("bad name", [])
    yield Structure("shapeless", [line()], places="not a list", site=[])
    yield Structure("idless", [line(), line()], cables=[{"kind": "along"}, "not a thing"])
    from dataclasses import replace
    bad = replace(line(), id="LB", role="nothing", width=0.0)
    yield Structure(
        "all", [line(), bad, straight("L2", (0.0, 1.0, 0.0), (2.0, 1.0, 0.0), up)],
        places=[{"id": "PL1"}, {"id": "PL2", "size": "big"}, {"id": "PL3", "word": "seat", "level_m": 0.0, "clear_above_m": -1, "solids": [{"x": 1}]}],
        feet=[{"id": "F1", "line": "L2", "end": "start", "at_m": [0.0, 1.5, 0.0]}, {"id": "F2", "line": "nowhere"}, {"id": "F3", "line": "L2", "end": "end", "at_m": [2.0, 1.0, 0.0], "detail": {"holds": "?"}}],
        beds=[{"id": "B1"}, {"id": "B2", "at_m": [0, 0, 0], "radius_m": 1.0, "depth_m": -1}],
        cables=[{"id": "C1", "kind": "zigzag"}, {"id": "C2", "kind": "along", "line": "nowhere", "through": ["ghost"]}],
        plants=[{"id": "PT1", "bed": "nowhere"}, {"id": "PT2", "taxon": "x", "bed": "B1", "climbs": ["ghost"]}],
        modules=[{"id": "MO1"}, {"id": "MO2", "type": "t", "origin_m": [0, 0, 0], "members": ["ghost", "L2", "MO1"]}, {"id": "MO3", "type": "t", "origin_m": [0, 0, 0], "members": ["L2"], "turn_deg": "x"}],
        views=[{"id": "V1"}, {"id": "V2", "projection": "persp", "location_m": [0, 0, 0], "target_m": [0, 0, 0], "year": -1, "season": 3}],
        phases=[{"x": 1, "id": "PH1"}], living_members=[{"id": "LM1"}], bonds=[{"id": "BO1"}], meetings=[{"id": "MT1"}], sensors=[{"id": "SE1"}],
        blocks=[{"id": "BL1"}], ties=[{"id": "TI1"}], containers=[{"id": "CO1"}], routes=[{"id": "RO1"}], line_phases={"ghost": {"from": "nowhere"}},
        site={"ground": {"type": "hill"}, "latitude_deg": 100, "north_deg": 400, "standing": {"x": "y"}},
        dressing={"colours": {"x": 9}}, standing={"status": "?"}, planted_on="soon", sample_spacing_m=0)


def test_the_tables_faults_are_the_words_of_its_fault_notes_each_with_a_kind_and_about_and_no_figure_in_its_kind():
    kinds = set()
    for s in _faulty_structures():
        notes = structure.fault_notes(s)
        assert notes, s.name  # the list is not empty
        assert structure.faults(s) == [n["words"] for n in notes]  # one source: the words never part from the notes
        for n in notes:
            assert set(n) == {"kind", "about", "words"} and n["about"] == sorted(n["about"]) and n["kind"], n
            assert not re.search(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])", n["kind"]), n  # a figure in the words is "#" in the kind; digits only inside names
            kinds.add(n["kind"])
    assert len(kinds) >= 40, sorted(kinds)  # the many kinds read off structure.faults
    print(f"    {len(kinds)} kinds of the table's own faults built (printed, not asserted beyond 40)")


def _footed():
    """A timber L with two feet: F1 at its start, already 0.5 m off it (a fault of the design as drawn); F2 at its end, where it should be."""
    up = (0.0, 0.0, 1.0)
    return Structure("footed", [straight("L", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0), up)],
                     feet=[{"id": "F1", "line": "L", "end": "start", "at_m": [0.0, 0.5, 0.0]}, {"id": "F2", "line": "L", "end": "end", "at_m": [2.0, 0.0, 0.0]}])


def _anchors(start, end):
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    return [[start, [p - t for p, t in zip(start, third)], [p + t for p, t in zip(start, third)], [0.0, 0.0, 1.0]],
            [end, [p - t for p, t in zip(end, third)], [p + t for p, t in zip(end, third)], [0.0, 0.0, 1.0]]]


def test_a_fault_whose_figures_only_change_in_a_trial_no_longer_refuses_it_but_a_new_fault_still_does():
    from dataclasses import replace
    s = _footed()
    (was,) = structure.faults(s)
    assert was.startswith("F1: is 0.500 m"), was
    moved_start = _anchors((0.0, -0.2, 0.0), (2.0, 0.0, 0.0))  # F1 is then 0.700 m off: the same fault in other figures
    assert M._in_the_way(s, "L", moved_start) == []  # by its words it would have been refused
    moved_end = _anchors((0.0, 0.0, 0.0), (2.0, 0.3, 0.0))  # F2 is then off its end: a fault the design did not have
    refused = M._in_the_way(s, "L", moved_end)
    assert len(refused) == 1 and refused[0].startswith("F2: is 0.300 m"), refused
    trial = replace(s, feet=[{**f, "at_m": [0.0, 0.9, 0.0]} if f["id"] == "F1" else f for f in s.feet])
    assert M.new_faults(s, trial) == [] and M.new_faults(M._faults_of(s), trial) == []  # the same by identity, read or kept


def _maker_no(meeting_id, words, kind="bolt_wood", nth=1):
    """One no of a fake maker's check about a meeting, as `_maker_nos` gives it: its identity and its words."""
    return {"identity": ["making.send", kind, [meeting_id], nth], "text": words}


def test_the_makers_whole_words_are_matched_to_its_first_pass_by_identity_never_by_text_and_the_trial_is_judged_the_same():
    from bower import table as T
    s = butted(reverse=True)
    s.lines.append(straight("Z", (0.0, -0.6, 1.0), (2.0, -0.6, 1.0), (0.0, 0.0, 1.0)))
    s.meetings.append({"id": "MT.2", "joins": [{"line": "Y", "at_m": round(s.lines[1].path.length - 0.6 + SIDE / 2.0, 4)}, {"line": "Z", "at_m": 1.0}], "what": "lap"})
    was = T.MOVES, M._maker_nos
    T.MOVES = tuple(T.MOVES) + ("extend",)
    answers = []
    try:
        for whole_words in ("MT.1: the bolt has too little wood", "MT.1: the bolt has too little wood; a wider section of 140 mm was tried and does not hold it either"):
            def maker(s_, mid, cures=False, whole_words=whole_words):
                first = [_maker_no(mid, "MT.1: the bolt has too little wood")]
                if not cures:
                    return first  # the first pass: what decides the trial
                return [_maker_no(mid, "MT.1: a hole lands where the maker cured it", kind="hole_in_notch", nth=1), _maker_no(mid, whole_words)]  # the whole answer: other words, and one no more
            M._FACES_SEEN.clear()  # a new fake maker: nothing it did not say is served
            M._maker_nos = maker
            (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
            refused = [mv for mv in note["moves"] if "not the maker's with any bolt in the catalogue" in mv["words"]]
            assert refused, note["moves"]  # the list is not empty
            assert not [mv for mv in refused if "command" in mv]  # judged refused either way
            assert whole_words in refused[0]["words"] and "a hole lands" not in refused[0]["words"], refused[0]["words"]  # the same no in the whole answer's words; no other
            answers.append([sorted(k for k in mv if k != "words") for mv in note["moves"]])
        assert answers[0] == answers[1], answers  # the trial judged the same whichever words the whole answer uses
        assert M._said_as([_maker_no("MT.1", "first words")], []) == ["first words"]  # a no the whole answer cures keeps its first-pass words
    finally:
        T.MOVES, M._maker_nos = was
        M._FACES_SEEN.clear()


def test_once_the_table_can_run_a_timber_on_the_lap_offer_is_two_commands_tried_by_the_maker_too():
    from bower import table as T
    s = butted(reverse=True)
    s.lines.append(straight("Z", (0.0, -0.6, 1.0), (2.0, -0.6, 1.0), (0.0, 0.0, 1.0)))
    s.meetings.append({"id": "MT.2", "joins": [{"line": "Y", "at_m": round(s.lines[1].path.length - 0.6 + SIDE / 2.0, 4)}, {"line": "Z", "at_m": 1.0}], "what": "lap"})
    was = T.MOVES, M._maker_nos
    T.MOVES = tuple(T.MOVES) + ("extend",)
    asked = []
    try:
        M._FACES_SEEN.clear()  # a new fake maker: nothing it did not say is served
        M._maker_nos = lambda s_, mid, cures=False: asked.append(mid) or []
        (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
        (move,) = note["moves"]
        assert move["do"] == "extend" and move["command"].startswith("python -m bower.table extend here Y --start=") and move["and_then"].endswith("--what=lap --cut=half") and asked == ["MT.1"]
        assert f"stands {move['proud_mm']} mm proud" in move["words"] and "maker's check" in move["words"]
        M._FACES_SEEN.clear()  # a new fake maker: nothing it did not say is served
        M._maker_nos = lambda s_, mid, cures=False: [_maker_no(mid, "MT.1: no hole fits")]
        (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
        (ran,) = [mv for mv in note["moves"] if "not the maker's with any bolt in the catalogue" in mv["words"]]  # the run on refused by the maker; the end brought onto the face may be offered beside it
        assert "command" not in ran and "MT.1: no hole fits" in ran["words"]
        from bower import pieces
        was_book = pieces.details_book
        pieces.details_book = lambda: {"bolts": {"M10": {}, "M12": {}}}  # a catalogue of two, so that the test needs no book of details
        s.meetings[0].update({"with": "M12", "count": 2})
        M._FACES_SEEN.clear()  # a new fake maker: nothing it did not say is served
        M._maker_nos = lambda s_, mid, cures=False: [] if s_.meetings[0].get("with") == "M10" else [_maker_no(mid, "MT.1: an M12 has too little wood")]  # the maker's check: M12 too big, M10 fits
        (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
        (move,) = note["moves"]
        assert move["and_then"].endswith("--with=M10 --count=2") and "held with 2 M10, not the stated 2 M12" in move["words"]
        pieces.details_book = was_book
    finally:
        T.MOVES, M._maker_nos = was


def test_fewer_of_a_bolt_the_maker_says_not_one_of_fits_are_not_asked_and_the_answer_is_the_same():
    from bower import pieces
    from bower import table as T
    s = butted(reverse=True)
    s.lines.append(straight("Z", (0.0, -0.6, 1.0), (2.0, -0.6, 1.0), (0.0, 0.0, 1.0)))
    s.meetings.append({"id": "MT.2", "joins": [{"line": "Y", "at_m": round(s.lines[1].path.length - 0.6 + SIDE / 2.0, 4)}, {"line": "Z", "at_m": 1.0}], "what": "lap"})
    s.meetings[0].update({"with": "M12", "count": 2})
    was = T.MOVES, M._maker_nos, pieces.details_book
    T.MOVES = tuple(T.MOVES) + ("extend",)
    pieces.details_book = lambda: {"bolts": {"M10": {}, "M12": {}}}  # a catalogue of two, so that the test needs no book of details
    answers, asks = [], []
    try:
        for none_fits in (False, True):  # the same maker, its no on M12 saying (or not) that not even one M12 fits
            asked = []

            def maker(s_, mid, cures=False, none_fits=none_fits, asked=asked):
                st = next(x for x in s_.meetings if x.get("id") == mid)
                asked.append((st.get("with"), st.get("count")))
                if st.get("with") == "M10":
                    return []
                return [{**_maker_no(mid, "MT.1: an M12 wants more wood across than the timber has"), **({"no_count_fits": True} if none_fits else {})}]
            M._FACES_SEEN.clear()  # a new fake maker: nothing it did not say is served
            M._maker_nos = maker
            (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
            answers.append(note["moves"])
            asks.append(asked)
        assert asks[0] and asks[0][:3] == [("M12", 2), ("M12", 1), ("M10", 2)], asks[0]
        assert ("M12", 1) not in asks[1] and asks[1][:2] == [("M12", 2), ("M10", 2)] and len(asks[1]) == len(asks[0]) - 1, asks[1]  # one ask less, counted
        assert answers[0] == answers[1] and answers[0][0]["and_then"].endswith("--with=M10 --count=2"), answers  # the same offer, to the byte
    finally:
        T.MOVES, M._maker_nos, pieces.details_book = was
        M._FACES_SEEN.clear()


def test_a_check_never_crashes_on_an_odd_design_it_says_it_cannot_work_out_a_cure():
    s = butted()
    def broken(*_a, **_k):
        raise KeyError(0.0)
    was = M._offer, M._cures, M._run_on
    M._offer = M._cures = M._run_on = broken
    try:
        notes = M.check(s, folder="here")[1]
    finally:
        M._offer, M._cures, M._run_on = was
    said = [mv["words"] for n in notes for mv in n["moves"] if "could not work out a cure" in mv["words"]]
    assert said and all("command" not in mv for n in notes for mv in n["moves"] if "could not work out" in mv["words"])


def test_a_nudge_search_that_lands_on_no_nudge_at_all_offers_none():
    # the first try overshoots far: the nearer side of the jump is no nudge at all, so the far side is given, never a nudge of nothing
    assert M._solve(lambda d: 0.0 if d == 0 else 10.0, 0.0, 0.5, 0.001, 0.004, 1e-6) > 0.0


def test_every_open_note_has_a_short_name_with_no_ids_or_figures():
    import re
    s = butted()
    for n in M.check(s, folder="here")[1]:
        if n["says"] != "fine":
            assert n.get("short") and len(n["short"].split()) <= 8 and not re.search(r"\d", n["short"]) and not any(x in n["short"] for x in n["about"]), n


def test_how_near_finds_the_true_nearest_of_two_that_run_alongside_and_two_that_near_at_one_end():
    up = (0.0, 0.0, 1.0)
    for gap, far in ((0.0007, 2.0), (0.3, 2.0), (0.9, 2.0)):  # side by side, 0.7 mm apart, then further: the search where it reaches, the boxes beyond
        s = Structure("alongside", [straight("A", (0.0, 0.0, 1.0), (4.0, 0.0, 1.0), up), straight("B", (far, SIDE + gap, 1.0), (far + 3.0, SIDE + gap, 1.0), up)])
        near = M.how_near(s, "A", "B")
        assert abs(near["clear_m"] - gap) < 2e-3 and far - 1e-3 <= near["at_m"] <= 4.0 + 1e-3 and near["other_at_m"] <= 2.0 + 1e-3, (gap, near)
    s = Structure("ends", [straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), up), straight("B", (3.4, 0.0, 1.0), (5.0, 1.6, 1.0), up)])  # B starts 0.4 m past A's end, and turns away
    near = M.how_near(s, "A", "B")
    assert abs(near["at_m"] - 3.0) < 1e-3 and near["other_at_m"] < 1e-3 and 0.25 < near["clear_m"] < 0.4, near




# --- a near miss, and the cure for every no ---------------------------------------------------------


def test_a_near_miss_within_a_section_depth_is_asked_about_with_which_way_and_the_limit_said():
    s = crossed(lift=SIDE + 0.07)  # 70 mm apart: more than a hand, within the 100 mm depth
    (m,) = M.find(s)
    assert m["word"] == "near" and abs(m["gap_m"] - 0.07) < 1e-6
    _, notes, _ = M.check(s, None, "work/crossed")
    (note,) = [n for n in notes if n["about"] == ["X", "Y"]]
    assert note["says"] == "unknown"
    assert note["text"].startswith("X and Y pass 70 mm apart, Y above, 1.00 m along X and 1.00 m along Y") and "did you mean them to meet?" in note["text"]
    assert "a limit of its own choosing" in note["text"] and note["figures"]["reach_m"] == SIDE and "choice of this tool" in note["figures"]["reach_is"]
    assert note["figures"]["lies"]["up_down"] == "above"
    nudges = [mv for mv in note["moves"] if mv.get("do") == "nudge"]
    assert [mv["then"] for mv in nudges] == ["bolted", "lap"], nudges  # brought to touch, then bolted; brought onto one layer, then a lap
    touch, layer = nudges
    assert abs(touch["found"]["gap_m"]) <= M.TOUCH_M and touch["command"].startswith("python -m bower.table nudge work/crossed ")
    assert layer["found"]["word"] == "crossing" and layer["found"]["gap_m"] < -0.9 * SIDE  # centre to centre: the whole depth in, as a lap takes (more, the nudged one tilted)
    assert not any(mv.get("do") == "join" for mv in note["moves"])  # too far apart for a spacer: the nudges are the offers


def test_a_near_miss_nudge_is_tried_by_taking_it_on_the_structure():
    s = crossed(lift=SIDE + 0.07)
    _, notes, _ = M.check(s, None, "work/crossed")
    touch = next(mv for n in notes for mv in n["moves"] if mv.get("do") == "nudge" and mv["then"] == "bolted")
    moved, _ = M._nudged(s, touch["line"], touch["anchor"], touch["by_m"])
    (m,) = M.find(moved)
    assert m["word"] == "touching" and abs(m["gap_m"]) <= M.TOUCH_M, m


def test_how_near_gives_the_clear_distance_the_stations_and_which_way_the_other_lies():
    near = M.how_near(crossed(lift=SIDE + 0.07), "X", "Y")
    assert abs(near["clear_m"] - 0.07) < 1e-6 and near["word"] == "near" and near["measured"] == "search"
    assert abs(near["at_m"] - 1.0) < 1e-3 and abs(near["other_at_m"] - 1.0) < 1e-3
    assert near["lies"]["up_down"] == "above"
    into = M.how_near(crossed(), "X", "Y")
    assert abs(into["clear_m"] + SIDE) < 1e-6 and into["word"] == "crossing"  # less than nought: how far into each other
    far = M.how_near(crossed(lift=2.0), "Y", "X")
    assert far["word"] == "apart" and far["measured"] == "boxes" and abs(far["clear_m"] - (2.0 - SIDE)) < 0.01 and far["lies"]["up_down"] == "below"
    side = M.how_near(Structure("side", [straight("A", (0, 0, 1), (2, 0, 1), (0, 0, 1)), straight("B", (0, 0.3, 1), (2, 0.3, 1), (0, 0, 1))]), "A", "B")
    assert side["lies"] == {"up_down": "level", "compass": "north"} and abs(side["clear_m"] - 0.2) < 1e-6


def test_a_stated_bolt_in_each_others_space_is_offered_a_tried_nudge_apart_and_a_lap():
    s = crossed(lift=0.04)  # 60 mm into each other, crossing clear of either end
    s = Structure(s.name, s.lines, meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}])
    _, notes, _ = M.check(s, None, "work/crossed")
    (note,) = [n for n in notes if "MT.1" in n["about"]]
    assert note["says"] == "no"
    lap = next(mv for mv in note["moves"] if mv.get("do") == "join")
    assert lap["what"] == "lap" and lap["command"] == "python -m bower.table join work/crossed MT.1 X@1.0000 Y@1.0000 --what=lap" and "Tried" in lap["words"]
    apart = next(mv for mv in note["moves"] if mv.get("do") == "nudge")
    assert apart["then"] == "bolted" and abs(apart["found"]["gap_m"]) <= M.TOUCH_M
    moved, _ = M._nudged(s, apart["line"], apart["anchor"], apart["by_m"])
    _, after, _ = M.check(moved, None, "work/crossed")
    assert next(n for n in after if "MT.1" in n["about"])["says"] == "costs"  # taken, the bolt holds


def test_a_stated_no_with_no_cure_says_why():
    s = crossed()
    s = Structure(s.name, s.lines, meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}])
    was = M._nudges, M._kinds
    M._nudges = lambda *a, **k: [{"words": "No nudge of one anchor of either timber that parts them passes the trial: none tried here."}]
    M._kinds = lambda m, s=None: []  # and no other kind fits
    try:
        _, notes, _ = M.check(s, None, "work/crossed")
    finally:
        M._nudges, M._kinds = was
    (note,) = [n for n in notes if "MT.1" in n["about"]]
    (move,) = note["moves"]
    assert "command" not in move and move["words"].startswith("No cure for MT.1 passes its trial") and "none tried here" in move["words"]


def test_an_end_that_cutting_back_cannot_free_is_offered_the_tried_sideways_nudge():
    # the hedge screen's B3 on P4: the end starts inside the post, leaving it at about 50 degrees; a cut found by the box test alone said 760 mm would not free it
    up = (0.0, 0.0, 1.0)
    post = straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 2.0), (0.0, 1.0, 0.0))
    brace = straight("B", (0.02, 0.0, 1.0), (1.2, 0.0, 2.4), (0.0, 1.0, 0.0))
    s = Structure("end", [post, brace])
    (m,) = [x for x in M.find(s) if x["gap_m"] < -M.TOUCH_M]
    assert m["ends"] == ["B"]
    _, notes, _ = M.check(s, None, "work/end")
    (note,) = [n for n in notes if n["about"] == ["P", "B"] or n["about"] == ["B", "P"]]
    nudge = next(mv for mv in note["moves"] if mv.get("do") == "nudge" and "found" in mv)
    assert abs(nudge["found"]["gap_m"]) <= M.TOUCH_M and nudge["then"] == "bolted"
    moved, _ = M._nudged(s, nudge["line"], nudge["anchor"], nudge["by_m"])
    assert all(x["gap_m"] >= -M.TOUCH_M for x in M.find(moved))
    assert not [mv for mv in note["moves"] if mv.get("do") == "reshape"]  # cut back, it would butt the post's side, with room for no bolt


def test_an_end_that_runs_along_the_other_is_offered_laying_them_flank_to_flank_not_cutting_back():
    a = straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), (0.0, 0.0, 1.0))
    b = straight("B", (1.0, 0.0, 1.06), (4.0, 0.0, 1.2), (0.0, 0.0, 1.0))  # its start lies 40 mm into A and runs along it, rising away at under 3 degrees
    s = Structure("along", [a, b])
    _, notes, _ = M.check(s, None, "work/along")
    (note,) = [n for n in notes if set(n["about"]) == {"A", "B"}]
    assert not any(mv.get("do") == "reshape" for mv in note["moves"]), [mv["words"] for mv in note["moves"]]
    (nudge,) = [mv for mv in note["moves"] if mv.get("do") == "nudge"]
    assert nudge["then"] == "bound" and abs(nudge["found"]["gap_m"]) <= M.TOUCH_M  # out of each other's space, flank to flank: then they can be bound


def test_a_bound_offer_over_a_near_run_is_reported_over_that_run_once_stated():
    a = straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), (0.0, 0.0, 1.0))
    b = straight("B", (0.5, 0.0, 1.0 + SIDE + 0.004), (2.5, 0.0, 1.0 + SIDE + 0.004), (0.0, 0.0, 1.0))  # 4 mm apart all along
    s = Structure("run", [a, b])
    _, notes, _ = M.check(s, None, "work/run")
    join = next(mv for n in notes for mv in n["moves"] if mv.get("do") == "join")
    assert join["what"] == "bound" and join["over_m"] > 1.9
    stated = Structure("run", [a, b], meetings=[{"id": join["meeting"], "what": "bound", "over_m": join["over_m"], "joins": join["joins"]}])
    _, notes, _ = M.check(stated, None, "work/run")
    (note,) = [n for n in notes if join["meeting"] in n["about"]]
    assert "found together over 0.00 m" not in note["text"] and f"found together over {join['over_m']:.2f} m" in note["text"], note["text"]


def test_a_nudge_offered_is_kept_and_never_served_stale():
    s = crossed(lift=SIDE + 0.07)
    first = M._nudges(s, "work/crossed", M.find(s)[0], "touch")
    assert M._nudges(s, "work/crossed", M.find(s)[0], "touch") == first  # kept: the same to the figure
    far = Structure(s.name, s.lines + [straight("Z", (5.0, 5.0, 0.0), (6.0, 5.0, 0.0), (0.0, 0.0, 1.0))])
    assert M._nudge_key(far, "work/crossed", M.find(s)[0], "touch", None) == M._nudge_key(s, "work/crossed", M.find(s)[0], "touch", None)  # a line far out of reach: no trial reads it
    near = Structure(s.name, s.lines + [straight("Z", (1.3, -1.0, 1.1), (1.3, 1.0, 1.1), (0.0, 0.0, 1.0))])  # beside Y, where a nudge of it would go
    key = M._nudge_key(near, "work/crossed", M.find(s)[0], "touch", None)
    moved = Structure(s.name, s.lines + [straight("Z", (1.25, -1.0, 1.1), (1.25, 1.0, 1.1), (0.0, 0.0, 1.0))])
    assert M._nudge_key(moved, "work/crossed", M.find(s)[0], "touch", None) != key  # a line within reach that moves is in the key


def test_two_timbers_that_meet_at_an_angle_but_lie_parallel_where_closest_are_measured_without_failing():
    # the table's two posts, each nudged 1 m up at its foot (found by the table builder: a TypeError where no square to both could be had)
    from test_table import small

    s, _ = M._nudged(small(), "P.1", 0, (0.0, 0.0, 1.0))
    s, _ = M._nudged(s, "P.2", 0, (0.0, 0.0, 1.0))
    checks, notes, _ = M.check(s, None, "work/posts")
    assert checks and all(n["says"] in N.SAYS for n in notes)
    near = M.how_near(s, "P.1", "P.2")
    assert near["clear_m"] > -1.0 and near["lies"]["up_down"] in ("above", "below", "level")


def test_what_is_kept_on_disk_is_the_same_to_the_figure_and_never_stale():
    import tempfile

    s = crossed(lift=SIDE + 0.07)  # a near miss: searched, and its nudges tried
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "crossed"
        structure.write(s, folder)
        s = structure.read(folder, sound=False)
        M._PAIRS.clear(), M._NUDGES.clear()
        fresh = M.at_table(s, "elsewhere")  # no working folder there: nothing kept on disk
        M._PAIRS.clear(), M._NUDGES.clear()
        first = M.at_table(s, folder)
        assert M.at_table.asked > 0 and (folder / M.KEPT_FILE).exists()
        M._PAIRS.clear(), M._NUDGES.clear()  # a new process: only the disk remembers
        again = M.at_table(structure.read(folder, sound=False), folder)
        assert M.at_table.asked == 0
        strip = lambda out: json.dumps(out, sort_keys=True).replace(json.dumps(str(folder))[1:-1], "F").replace("elsewhere", "F")  # noqa: E731  (the folder as a move's command names it)
        assert strip(first) == strip(again) == strip(fresh)
        M._PAIRS.clear(), M._NUDGES.clear()
        moved = nudged(structure.read(folder, sound=False), "Y", 0.01)
        assert strip(M.at_table(moved, folder)) == strip(M.at_table(moved, "elsewhere"))
        M._PAIRS.clear(), M._NUDGES.clear()
        M.at_table(moved, folder)
        assert M.at_table.asked == 0
        M.at_table(structure.read(folder, sound=False), folder)
        assert M.at_table.asked > 0  # what changed is worked out again: the file keeps only what the last look used


def test_a_binding_into_each_other_at_an_angle_is_a_no_with_the_nudge_and_the_restatement():
    s = crossed(lift=0.04)  # 60 mm into each other, square
    s = Structure(s.name, s.lines, meetings=[{"id": "MT.1", "what": "bound", "over_m": 0.1, "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}])
    _, notes, _ = M.check(s, None, "work/crossed")
    (note,) = [n for n in notes if "MT.1" in n["about"]]
    assert note["says"] == "no" and "not side by side" in note["text"] and "60 mm into each other" in note["text"] and "this tool's own choice" in note["text"]
    lap = next(mv for mv in note["moves"] if mv.get("do") == "join")
    assert lap["what"] == "lap" and "X notched 30 mm deep and Y 30 mm" in lap["words"]
    nudge = next(mv for mv in note["moves"] if mv.get("do") == "nudge")
    assert nudge["and_then"] == "python -m bower.table join work/crossed MT.1 X@1.0000 Y@1.0000 --what=bolted" and "so it would be a bolted meeting, not a bound one" in nudge["words"] and "Restate it then: " in nudge["words"]


def test_a_binding_flank_to_flank_holds_and_one_a_few_degrees_apart_does_not():
    a = straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), (0.0, 0.0, 1.0))
    flank = straight("B", (0.5, 0.0, 1.0 + SIDE - 0.001), (2.5, 0.0, 1.0 + SIDE - 0.001), (0.0, 0.0, 1.0))  # 1 mm into it all along: within the tolerance
    stated = {"id": "MT.1", "what": "bound", "over_m": 1.0, "joins": [{"line": "A", "at_m": 0.6}, {"line": "B", "at_m": 0.1}]}
    _, notes, _ = M.check(Structure("run", [a, flank], meetings=[stated]), None, "work/run")
    assert next(n for n in notes if "MT.1" in n["about"])["says"] == "costs"
    tilted = straight("B", (0.5, 0.0, 1.0 + SIDE - 0.001), (2.5, 0.0, 1.0 + SIDE - 0.001 + 2.0 * math.tan(math.radians(10.0))), (0.0, 0.0, 1.0))  # rising away at 10 degrees
    _, notes, _ = M.check(Structure("run", [a, tilted], meetings=[stated]), None, "work/run")
    note = next(n for n in notes if "MT.1" in n["about"])
    assert note["says"] == "no" and "degrees to each other" in note["text"] and note["moves"]


def test_a_bolt_says_how_far_in_it_takes_for_touching():
    s = crossed(lift=0.04)
    s = Structure(s.name, s.lines, meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}])
    (note,) = [n for n in M.check(s, None, "work/crossed")[1] if "MT.1" in n["about"]]
    assert "more than 1.0 mm in, this tool's own tolerance for touching" in note["text"]


def test_asked_about_one_timber_it_gives_the_whole_answers_notes_on_it_to_the_byte_and_counts_fewer_pairs():
    import json
    from pathlib import Path
    from bower import structure
    up = (0.0, 0.0, 1.0)
    kept = [Path(__file__).parents[2] / "releases" / name for name in ("crossed-willows-v1", "trial-grove-stop1")]  # a trial snapshot is this machine's own: passed over where it is not there
    cases = [structure.read(folder, sound=False) for folder in kept if (folder / structure.STRUCTURE_FILE).exists()]
    cases.append(Structure("three", [straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), up), straight("B", (1.0, -1.0, 1.0 + SIDE), (1.0, 1.0, 1.0 + SIDE), up), straight("C", (2.5, -1.0, 1.05), (2.5, 1.0, 1.05), up)]))
    for s in cases:
        whole = M.check(s, folder="here")
        M.WORK["pairs"] = 0
        M.find(s)
        all_pairs = M.WORK["pairs"]
        for lid in [x.id for x in s.lines][:3]:
            M.WORK["pairs"] = 0
            part = M.check(s, folder="here", only=(lid,))
            assert json.dumps(part[1], sort_keys=True) == json.dumps([n for n in whole[1] if lid in n["about"]], sort_keys=True), (s.name, lid)
            assert part[2] == {k: v for k, v in whole[2].items() if k == lid}
            assert M.WORK["pairs"] <= all_pairs and (len(s.lines) < 3 or M.WORK["pairs"] < all_pairs or s.made), (s.name, lid, M.WORK["pairs"], all_pairs)


def test_a_first_pass_without_cures_says_the_same_and_marks_what_is_to_come_and_the_cures_give_the_whole_answer(tmp_path):
    import json
    from bower import structure
    up = (0.0, 0.0, 1.0)
    s = stated(Structure("cures", [straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), up), straight("B", (1.0, -1.0, 1.05), (1.0, 1.0, 1.05), up),
                                   straight("C", (2.0, -1.0, 1.0), (2.0, 1.0, 1.0), up)]),
               {"id": "MT.1", "what": "bolted", "joins": joins("A", 1.0, "B", 1.0)})  # B passes 50 mm into A: no bolt holds that
    whole = M.check(s, folder="w")
    first = M.check(s, folder="w", cures=False)
    assert [(n["about"], n["says"], n["text"], n["figures"]) for n in first[1]] == [(n["about"], n["says"], n["text"], n["figures"]) for n in whole[1]]
    late = [n for n in first[1] if n.get(M.CURES_KEY) == M.CURES_NOT_YET]
    assert late and not any("command" in mv for n in first[1] for mv in n["moves"])
    assert any(n["says"] == "no" for n in late) and all(M.CURES_KEY not in n for n in whole[1])
    then = M.check(s, folder="w", cures=True)
    assert json.dumps(then, sort_keys=True) == json.dumps(whole, sort_keys=True)
    M._DISK.clear()
    folder = tmp_path / "cures"  # kept answers: a first pass is never kept as the whole one, and the whole look after it has its cures
    structure.write(s, folder)
    s = structure.read(folder, sound=False)
    M._PAIRS.clear(), M._NUDGES.clear()
    M.at_table(s, folder)
    kept = json.loads((folder / M.KEPT_FILE).read_text(encoding="utf-8"))
    M._PAIRS.clear(), M._NUDGES.clear()
    M.at_table(s, folder, cures=False)
    assert set(json.loads((folder / M.KEPT_FILE).read_text(encoding="utf-8"))["nudges"]) >= set(kept["nudges"])
    M._PAIRS.clear(), M._NUDGES.clear()
    again = M.at_table(s, folder)
    assert M.at_table.asked == 0 and any("command" in mv for n in again[1] for mv in n["moves"]) and all(M.CURES_KEY not in n for n in again[1])


def test_every_note_has_a_kind_and_check_kind_about_names_it_once_and_stays_while_figures_change():
    from collections import Counter
    from pathlib import Path
    from bower import room, structure, places, travel, reach
    up = (0.0, 0.0, 1.0)

    def bowed(lift):  # B bows across A twice, passing `lift` into it each time: two faults of one kind about the same two timbers
        pts = [(0.5, -0.6, 1.0 + SIDE - lift), (1.5, 0.6, 1.0 + SIDE - lift), (2.5, -0.6, 1.0 + SIDE - lift)]
        anchors = []
        for k, p in enumerate(pts):
            q, r = pts[max(k - 1, 0)], pts[min(k + 1, 2)]
            d = tuple((b - a) / 6.0 for a, b in zip(q, r))
            anchors.append(Anchor(p, tuple(c - e for c, e in zip(p, d)), tuple(c + e for c, e in zip(p, d)), up))
        return Structure("bowed", [straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), up), Member("B", "primary", SIDE, SIDE, BezierPath(tuple(anchors)), family="rib")])

    def keys(notes):
        return [(n["check"], n["kind"], tuple(sorted(n["about"]))) for n in notes]

    one, other = M.check(bowed(0.03), folder="w")[1], M.check(bowed(0.04), folder="w")[1]
    pair = [k for k in keys(one) if k[2] == ("A", "B")]
    assert len(pair) >= 2 and len(set(keys(one))) == len(one), keys(one)
    assert keys(one) == keys(other) and [n["text"] for n in one] != [n["text"] for n in other]  # figures changed, identities did not
    assert all(n["kind"] and not any(c.isdigit() for c in n["kind"].split(".")[0]) for n in one)
    work = Path(__file__).parents[1] / "work"
    for name in ("finish-1/hedgescreen", "facade-1/facade", "check-d9-fable-24/trial-d9-seat"):  # the screen, the facade and the seat, where they are
        if not (work / name / "structure.json").exists():
            continue
        s = structure.read(work / name, sound=False)
        notes = M.check(s, folder="w")[1] + room.check(s, "w")[1] + (places.check(s)[1] if s.places else []) + travel.check(s, None, None, folder="w")[1] + reach.check(s, None, "w")[1]
        assert all("kind" in n for n in notes) and not [k for k, c in Counter(keys(notes)).items() if c > 1], name


def test_a_stated_meeting_that_costs_waits_on_the_engineer_and_a_fault_on_the_designer():
    up = (0.0, 0.0, 1.0)
    s = stated(Structure("w", [straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), up), straight("B", (1.0, -1.0, 1.05), (1.0, 1.0, 1.05), up)]),
               {"id": "MT.1", "what": "lap", "joins": joins("A", 1.0, "B", 1.0)})
    (lap,) = [n for n in M.check(s, folder="w")[1] if "MT.1" in n["about"]]
    assert lap["says"] == "costs" and lap["waits_on"] == "engineer" and "nobody has asked whether what is left" in lap["text"]
    s.meetings[0]["what"] = "bolted"
    (bolt,) = [n for n in M.check(s, folder="w")[1] if "MT.1" in n["about"]]
    assert bolt["says"] == "no" and bolt["waits_on"] == "designer"


def test_two_timbers_with_a_third_between_them_meeting_both_are_not_asked_about_as_a_near_miss():
    up = (0.0, 0.0, 1.0)
    thin = 0.06
    s = Structure("stack", [straight("A", (0.0, 0.0, 1.0), (3.0, 0.0, 1.0), up), straight("M", (0.5, SIDE / 2 + thin / 2, 1.0), (2.5, SIDE / 2 + thin / 2, 1.0), up, side=thin),
                            straight("C", (1.0, SIDE + thin, 1.0), (2.0, SIDE + thin, 1.0), up)])  # M laid along A, C along M: A and C 60 mm apart, M between
    (ac,) = [n for n in M.check(s, folder="w")[1] if sorted(n["about"]) == ["A", "C"]]
    assert ac["says"] == "fine" and "with M between them" in ac["text"] and ac["figures"]["between"] == "M" and not ac["moves"]
    s.lines = [x for x in s.lines if x.id != "M"]
    (ac,) = [n for n in M.check(s, folder="w")[1] if sorted(n["about"]) == ["A", "C"]]
    assert ac["says"] == "unknown" and "did you mean them to meet" in ac["text"]


# --- the end brought onto the other's face; two steps as one; the wants an offer breaks ------------


def test_an_end_that_nearly_meets_another_is_offered_run_on_onto_it_and_says_how_far_the_end_moves():
    up = (0.0, 0.0, 1.0)
    s = Structure("ends", [straight("A", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up), straight("B", (2.06, 0.0, 1.0), (4.0, 0.0, 1.0), up)])
    (m,) = [x for x in M.find(s) if x["word"] == "near"]
    move, why_not = M._end_moves(s, "here", m, "touch")
    assert move is not None, why_not
    assert move["do"] == "extend" and move["command"].startswith("python -m bower.table extend here ") and move["and_then"].startswith("python -m bower.table join here MT."), move
    assert f"The end moves {move['end_mm']} mm, within the 100 mm this tool calls a change to the design." in move["words"] and abs(move["end_mm"] - m["gap_m"] * 1000.0) <= 2, (m["gap_m"], move["words"])
    taken = M._apply(M._apply(s, move["command"]), move["and_then"])
    (after,) = [x for x in M.find(taken) if {e["line"] for e in x["between"]} == {"A", "B"}]
    assert abs(after["gap_m"]) <= M.TOUCH_M + M.NUDGE_TOL_M and any(st["id"].startswith("MT.") for st in taken.meetings), after


def test_where_every_nudge_bends_a_timber_too_tight_the_words_name_the_least_bad():
    why = ["nudging anchor 1 of A 80 mm would do it, but A would be bent tighter than it can be made: bent to a 0.30 m radius in its width, where the least it can be made to is 0.80 m",
           "nudging anchor 2 of B 50 mm would do it, but B would be bent tighter than it can be made: bent to a 0.60 m radius in its depth, where the least it can be made to is 0.80 m"]
    assert M._least_kinked(why) == "the least bad, nudging anchor 2 of B 50 mm, bends B to a 0.60 m radius in its depth, where the least it can be made to is 0.80 m"
    assert M._least_kinked(["no nudge of anchor 1 of A up to 300 mm does it"]) is None


def test_an_offer_of_two_commands_carries_both_and_says_first_it_is_two_moves():
    up = (0.0, 0.0, 1.0)
    s = Structure("ends", [straight("A", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up)])
    notes = [{"moves": [{"words": "Only words."}, {"command": "python -m bower.table nudge here A 1 0 0 0.01", "and_then": "python -m bower.table join here MT.1 A@1 A@1.5 --what=lap", "words": "Nudge it."}]}]
    M._finish(s, "here", notes)
    words, move = notes[0]["moves"]
    assert move["commands"] == [move["command"], move["and_then"]] and move["command"].endswith("0.01"), move
    assert move["words"] == "Two moves, made as one change and judged once at the end: nudge A, then join MT.1. Nudge it." and "commands" not in words


def test_an_offer_that_breaks_a_want_names_it_in_its_own_words_and_comes_after_the_clean_ones():
    up = (0.0, 0.0, 1.0)
    s = Structure("ends", [straight("A", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up)])
    want = {"id": "glue", "what": "glue-lines", "of": "structure", "by": None, "least": None, "most": 500}

    def readings(x, wants, folder):  # a made-up measure: 547 glue lines once A is raised more than 50 mm, else 400
        high = max(a.co[2] for line in x.lines for a in line.path.anchors) > 1.05
        return {"glue": {"lo": 547.0 if high else 400.0, "hi": 547.0 if high else 400.0, "words": f"its ribs take {547 if high else 400} glue lines"}}

    was = M._wants_of, M._want_readings
    M._wants_of, M._want_readings = (lambda s_, f: [want]), readings
    try:
        M._WANTS_MEMO.clear()
        notes = [{"moves": [{"command": "python -m bower.table nudge here A 1 0 0 0.1", "words": "Raise it far."}, {"command": "python -m bower.table nudge here A 1 0 0 0.01", "words": "Raise it a little."}]}]
        M._finish(s, "here", notes)
        clean, breaks = notes[0]["moves"]
        assert clean["words"] == "Raise it a little." and "breaks_wants" not in clean, clean
        assert breaks["breaks_wants"] == ["glue"] and breaks["words"] == "It breaks a want: glue (glue-lines, at most 500 glue lines): after it its ribs take 547 glue lines. Raise it far.", breaks["words"]
    finally:
        M._wants_of, M._want_readings = was
        M._WANTS_MEMO.clear()


def test_a_restring_made_in_memory_moves_the_cables_copies_with_it_as_the_table_does():
    up = (0.0, 0.0, 1.0)
    s = Structure("twins", [straight("A", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up), straight("A2", (0.0, 3.0, 1.0), (2.0, 3.0, 1.0), up)])
    s.modules = [{"id": "M1", "members": ["A"], "origin_m": [0.0, 0.0, 0.0], "turn_deg": 0.0}, {"id": "M2", "members": ["A2"], "origin_m": [0.0, 3.0, 0.0], "turn_deg": 0.0}]
    held = {"side": "width+", "off_m": 0.05, "diameter_mm": 5, "standing": {"status": "guess", "source": "made up for a test"}}
    s.cables = [{"id": "C1", "kind": "along", "line": "A", "from_m": 0.5, "to_m": 1.5, **held}, {"id": "C2", "kind": "along", "line": "A2", "from_m": 0.5, "to_m": 1.5, **held}]
    s.made = {"table": {"copies": {"A": [["A2", 1]], "A2": [["A", 1]], "C1": [["C2", 1]], "C2": [["C1", 1]]}}}  # A2 is A's copy, C2 is C1's
    after = M._apply(s, "python -m bower.table restring here C1 --from=0.7000")
    assert after is not None
    moved = {c["id"]: c for c in after.cables}
    assert moved["C1"]["from_m"] == 0.7 and moved["C2"]["from_m"] == 0.7 and moved["C2"]["line"] == "A2", moved  # the copy moves with it, on its own line


def test_a_two_move_offers_want_trial_reads_the_places_check_first_pass_and_solves_no_nudge():
    from bower import places
    up = (0.0, 0.0, 1.0)
    s = Structure("posts", [Member("R", "primary", SIDE, SIDE, BezierPath((Anchor((-1.0, 0.0, 2.0), (-1.5, 0.0, 2.0), (-0.5, 0.0, 2.0), up),
                                                                          Anchor((0.0, 0.0, 2.0), (-0.3, 0.0, 2.0), (0.3, 0.0, 2.0), up),
                                                                          Anchor((1.0, 0.0, 2.0), (0.5, 0.0, 2.0), (1.5, 0.0, 2.0), up))), family="rib")])
    s.places = [{"id": "PL.1", "at": [0.0, 0.0], "size": [0.6, 0.6], "turned": 0, "headroom_m": 2.2, "note": ""}]  # R comes into its headroom: a nudge out would be looked for
    s.wants = [{"id": "head", "what": "clear-height", "of": "PL.1", "by": None, "least": 2.2, "most": None}]
    read, was = [], M._want_readings

    def counted(x, wants, folder):
        read.append([w["id"] for w in wants])
        return was(x, wants, folder)

    M._want_readings = counted
    M._WANTS_MEMO.clear()
    asked = len(places.NUDGE_ASK)
    try:
        notes = [{"moves": [{"command": "python -m bower.table nudge here R 1 0 0 0.01", "and_then": "python -m bower.table nudge here R 1 0 0 0.005", "words": "Raise it a little, twice."}]}]
        M._finish(s, "here", notes)
    finally:
        M._want_readings = was
        M._WANTS_MEMO.clear()
    assert read and all(r == ["head"] for r in read), read  # the want was tried, as drawn and after the offer: the list is not empty
    assert len(places.NUDGE_ASK) == asked, places.NUDGE_ASK[asked:]  # and no nudge out of the place was solved inside that trial
    (move,) = notes[0]["moves"]
    assert move["commands"] and move["words"].startswith("Two moves, made as one change"), move


def test_an_offer_that_would_cut_a_lap_where_a_cable_is_fixed_is_not_offered_to_take():
    s = crossed()
    s.cables = [{"id": "C1", "kind": "along", "line": "X", "from_m": 1.02, "to_m": 1.04, "side": "width+", "off_m": 0.05, "diameter_mm": 5}]  # both its fixings in the cut: its start cannot move clear without passing its end
    assert M.fixings_in_notches(s) == []  # nothing stated a lap yet
    notes = [{"moves": [{"command": "python -m bower.table join here MT.1 X@1 Y@1 --what=lap --cut=half", "words": "Lap them."}]}]
    M._finish(s, "here", notes)
    (move,) = notes[0]["moves"]
    assert "No move of that fixing along its timber clears the notch with the rest of this holding, tried." in move["words"], move["words"]
    assert "command" not in move and move["notch"] == [["C1", "X", 1.02, "MT.1"], ["C1", "X", 1.04, "MT.1"]] and move["words"].startswith("Not offered to take as it stands: C1's fixing 1.02 m along X would be in MT.1's notch (the notch 0.95 to 1.05 m along X, approximated, the lap not stated yet, and 30 mm clear each side): it would have to move "), move
    lap = M._apply(s, "python -m bower.table join here MT.1 X@1 Y@1 --what=lap --cut=half")
    to_m, far = M.notch_clear_place(lap, "X", 1.02)
    (lo, hi, _), = M.notches(lap)["X"]
    assert abs(to_m - hi) < 0.002 and abs(far - (hi - 1.02)) < 0.002 and f"to {to_m:.2f} m along X, to clear the cut" in move["words"], (to_m, far, move["words"])


def test_a_stated_lap_says_in_its_own_note_which_cable_is_fixed_in_its_notch_and_how_far_it_would_move():
    s = crossed()
    s.meetings = [{"id": "MT.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}]
    s.cables = [{"id": "C1", "kind": "along", "line": "X", "from_m": 1.02, "to_m": 1.8, "side": "width+", "off_m": 0.05, "diameter_mm": 5}]
    (note,) = [n for n in M.check(s, folder="here", cures=False)[1] if n["about"][0] == "MT.1"]
    assert "C1's fixing 1.02 m along X is in MT.1's notch (the notch 0.95 to 1.05 m along X, the maker's notch, and 30 mm clear each side): it would have to move " in note["text"] and note["figures"]["fixings_in_notch"][0]["cable"] == "C1", note["text"]
    s.cables[0]["from_m"] = 1.5  # clear of the cut: nothing said
    (note,) = [n for n in M.check(s, folder="here", cures=False)[1] if n["about"][0] == "MT.1"]
    assert "notch:" not in note["text"] and "fixings_in_notch" not in note["figures"]


def test_a_run_on_and_lap_whose_notch_would_hold_a_fixing_is_offered_as_three_moves_tried_whole():
    up = (0.0, 0.0, 1.0)
    s = Structure("short", [straight("X", (0.0, 0.0, 1.0), (0.9, 0.0, 1.0), up), straight("Y", (1.0, -1.0, 1.0), (1.0, 1.0, 1.0), up)])  # X stops 100 mm short of Y
    s.cables = [{"id": "C1", "kind": "along", "line": "Y", "from_m": 1.02, "to_m": 1.8, "side": "width+", "off_m": 0.05, "diameter_mm": 5}]  # fixed where Y's notch would be cut
    run_on, lap = "python -m bower.table extend here X --end=0.25", "python -m bower.table join here MT.1 X@1.0000 Y@1.0000 --what=lap --cut=half"
    notes = [{"moves": [{"command": run_on, "and_then": lap, "words": "Run X on 250 mm past Y and lap it."}]}]
    tried, asked = M.THREE_WORK["tried"], len(M.MOVED_FIXING_ASK)
    M._finish(s, "here", notes)
    (move,) = notes[0]["moves"]
    assert M.THREE_WORK["tried"] == tried + 1 and "and_then" not in move and move["moved_fixings"] == ["C1"]
    assert M.MOVED_FIXING_ASK[asked:] == [(("C1",), "room"), (("C1",), "reach")]  # the moved fixing put to the room and reach checks before it is offered
    first = move["commands"][0]
    assert move["commands"][1:] == [run_on, lap] and move["command"] == first and first.startswith("python -m bower.table restring here C1 --from="), move["commands"]
    assert move["words"].startswith("Three moves, made as one change and judged once at the end: restring C1, then extend X, then join MT.1. First move C1's fixing on Y from 1.02 m to "), move["words"]
    assert ("(the maker's notch, worked out with the lap made), so the lap is not cut where a cable is fixed; tried whole, every move made, and the room and reach checks say nothing new "
            "against the moved fixing. Run X on 250 mm past Y and lap it.") in move["words"], move["words"]
    was = M._moved_fixing_harm
    M._moved_fixing_harm = lambda *a: ["the reach check would then say: C1 is fixed 3.10 m up, beyond reach"]  # a made-up harm: the offer is then not made
    try:
        refused = [{"moves": [{"command": run_on, "and_then": lap, "words": "Run X on 250 mm past Y and lap it."}]}]
        M._finish(s, "here", refused)
    finally:
        M._moved_fixing_harm = was
    (no,) = refused[0]["moves"]
    assert "command" not in no and "commands" not in no and "The fixing moved clear of the notch was tried, but the reach check would then say: C1 is fixed 3.10 m up, beyond reach." in no["words"], no["words"]
    taken = s
    for c in move["commands"]:  # taken by hand, as offered: the lap stated, no fixing in its notch
        taken = M._apply(taken, c)
    assert taken is not None and M.fixings_in_notches(taken) == [] and any(m.get("id") == "MT.1" for m in taken.meetings)
    moved = float(first.split("--from=")[1])
    assert abs(moved - M.notch_clear_place(M._apply(M._apply(s, run_on), lap), "Y", 1.02)[0]) < 1e-3  # the least move that clears the maker's notch


def test_a_stated_laps_notch_is_the_makers_asked_once_a_lap_and_timber_and_a_trial_of_a_join_is_approximated_and_says_so():
    from bower import pieces

    s = crossed()
    s.meetings = [{"id": "MT.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}]}]
    s.cables = [{"id": "C1", "kind": "along", "line": "X", "from_m": 1.02, "to_m": 1.8, "side": "width+", "off_m": 0.05, "diameter_mm": 5}]
    M._NOTCH_KEPT.clear()
    asked = len(M.NOTCH_ASK)
    (note,) = [n for n in M.check(s, folder="here", cures=False)[1] if n["about"][0] == "MT.1"]
    assert M.NOTCH_ASK[asked:] == [("MT.1", "X")]  # only the timber a fixing is on, once however many times the look asks
    cut = pieces.lap_notch(s, s.meetings[0], "X", samples=False)
    assert f"(the notch {cut['at_m'] - cut['length_m'] / 2:.2f} to {cut['at_m'] + cut['length_m'] / 2:.2f} m along X, the maker's notch, and 30 mm clear each side)" in note["text"], note["text"]
    assert note["figures"]["fixings_in_notch"][0]["notch"] == "maker"
    M.check(s, folder="here", cures=False)
    assert M.NOTCH_ASK[asked:] == [("MT.1", "X")]  # a second look asks nothing again
    up = (0.0, 0.0, 1.0)  # a skew crossing: the maker's slot slants across X's width, wider along X than the approximation
    k = Structure("skew", [straight("X", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up), straight("Y", (0.6, -1.0, 1.0), (1.4, 1.0, 1.0), up)])
    k.meetings = [{"id": "MT.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.077}]}]
    made, guessed = M.notch_of(k, k.meetings[0], "X"), M.notch_of(k, k.meetings[0], "X", trials={"MT.1"})
    assert made[2] == "maker" and guessed[2] == "approximated" and guessed[3] == "approximated, the lap not stated yet" and made[1] - made[0] > guessed[1] - guessed[0]
    t = crossed()
    t.cables = [dict(s.cables[0], to_m=1.04)]  # both fixings in the cut, so no move of one clears it: the screening's words stand
    notes = [{"moves": [{"command": "python -m bower.table join here MT.1 X@1 Y@1 --what=lap --cut=half", "words": "Lap them."}]}]
    M._NOTCH_KEPT.clear()
    asked = len(M.NOTCH_ASK)
    M._finish(t, "here", notes)
    assert "approximated, the lap not stated yet" in notes[0]["moves"][0]["words"], notes[0]["moves"][0]["words"]  # the screening of a trial of a join is approximated
    assert M.NOTCH_ASK[asked:] == [("MT.1", "X")]  # only building the cure asks the maker, once, of the timber the fixing is on, with the lap made


def test_two_ends_meeting_end_to_end_over_a_few_millimetres_are_offered_a_splice_not_a_binding():
    up = (0.0, 0.0, 1.0)
    s = Structure("e2e", [straight("X", (0.0, 0.0, 1.0), (1.0, 0.0, 1.0), up), straight("Y", (1.003, 0.0, 1.0), (2.0, 0.08, 1.0), up)])
    (note,) = [n for n in M.check(s, folder="here")[1] if set(n["about"]) == {"X", "Y"}]
    joins = [mv for mv in note["moves"] if mv.get("do") == "join"]
    assert joins and joins[0]["what"] == "splice" and not [mv for mv in note["moves"] if "bound together" in mv["words"]], note["moves"]


def _run_on_lap(s, folder="here"):
    """The run-on-and-lap offer for MT.1, with a maker's check that says no to nothing (so that the test needs no book of details)."""
    was = M._maker_nos
    M._FACES_SEEN.clear()
    M._maker_nos = lambda s_, mid, cures=False: []
    try:
        (note,) = [n for n in M.check(s, folder=folder)[1] if "MT.1" in n["about"]]
    finally:
        M._maker_nos = was
        M._FACES_SEEN.clear()
    return note


def _taken(s, move):
    for c in move["commands"]:
        s = M._apply(s, c)
    return s


def test_an_end_stopping_square_at_a_post_is_offered_the_shortest_run_on_and_lap_as_one_change():
    s = butted()
    note = _run_on_lap(s)
    (move,) = [mv for mv in note["moves"] if mv.get("do") == "extend"]
    assert len(move["commands"]) == 2 and move["commands"][0].startswith("python -m bower.table extend here Y --end=") and "--what=lap" in move["commands"][1]
    assert SIDE <= move["by_m"] <= SIDE + M.RUN_ON_MARGIN_M + 0.03, move["by_m"]  # the shortest: just through the post and the margin
    assert f"stands proud of X by up to {move['stub_mm']} mm" in move["words"] and "how it looks is the designer's to judge" in move["words"], move["words"]
    after = _taken(s, move)
    (told,) = [n for n in M.check(after, folder="here", cures=False)[1] if n["about"][0] == "MT.1"]
    assert told["says"] == "costs" and "stated a lap" in told["text"], told["text"]


def slanted():
    """A post X along x and a rail Y arriving at 40 degrees whose end stops against X's side, flush in height: stated bolted, room for no bolt."""
    up = (0.0, 0.0, 1.0)
    a = math.radians(40.0)
    end = (1.0, -SIDE / 2.0 - SIDE / 2.0 / math.tan(a), 1.0)  # its nearer edge just at X's face
    start = (end[0] - 1.0 * math.cos(a), end[1] - 1.0 * math.sin(a), 1.0)
    y = straight("Y", start, end, up)
    s = Structure("slanted", [straight("X", (0.0, 0.0, 1.0), (2.0, 0.0, 1.0), up), y])
    s.meetings = [{"id": "MT.1", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": round(y.path.length, 4)}], "what": "bolted"}]
    return s


def test_an_end_arriving_at_a_slant_is_offered_a_longer_run_on_and_a_lap_that_holds():
    s = slanted()
    note = _run_on_lap(s)
    (move,) = [mv for mv in note["moves"] if mv.get("do") == "extend"]
    assert move["by_m"] > SIDE / math.sin(math.radians(40.0)) * 0.9 and move["by_m"] <= M.RUN_ON_MOST_M, move["by_m"]  # across the post at a slant takes more than its width
    assert move["stub_mm"] > move["proud_mm"], move  # at a slant the longer edge runs on past the post further than the middle of the end
    after = _taken(s, move)
    (told,) = [n for n in M.check(after, folder="here", cures=False)[1] if n["about"][0] == "MT.1"]
    assert told["says"] == "costs", told["text"]


def test_a_third_timber_in_the_way_of_the_run_on_is_named_and_nothing_is_offered_to_take():
    s = butted()
    s.lines.append(straight("Z", (0.0, SIDE + 0.01, 1.0), (2.0, SIDE + 0.01, 1.0), (0.0, 0.0, 1.0)))  # beside X, 10 mm off its far face
    note = _run_on_lap(s)
    assert not [mv for mv in note["moves"] if mv.get("do") == "extend"], note["moves"]
    (said,) = [mv for mv in note["moves"] if "Running Y on past X to lap them" in mv["words"]]
    assert "passes at no length" in said["words"] and "Y and Z would then pass into each other" in said["words"], said["words"]


def test_a_run_on_trial_asks_the_maker_a_first_pass_with_no_cure_of_the_makers_own_tried_inside_it():
    from bower import making, pieces
    s = butted()
    tried, asked = [], len(M.MAKER_ASKED)
    kept = {(making, n): getattr(making, n) for n in ("turn_to_square", "_cable_note", "_either_way", "_ends_together")}
    kept.update({(pieces, n): getattr(pieces, n) for n in ("_across", "lap_notch", "clear_place")})

    def counted(mod, n, f):
        def g(*a, **k):
            if n == "_across" and (a[8] if len(a) > 8 else k.get("trying")):  # a wider section asked inside a try: not a cure
                return f(*a, **k)
            if n == "lap_notch" and not (isinstance(a[1], dict) and a[1].get("fit") == pieces.FIT_CURVE):  # the notch as stated: not a cure
                return f(*a, **k)
            if n == "_ends_together" and len([x for x in a[1] if x.get("kind") == "cable_in_way"]) < 2:  # nothing to move together: no trial made
                return f(*a, **k)
            tried.append(n)
            return f(*a, **k)
        return g

    try:
        for (mod, n), f in kept.items():
            setattr(mod, n, counted(mod, n, f))
        M._FACES_SEEN.clear()  # nothing served from an earlier ask: every ask counted
        (note,) = [n for n in M.check(s, folder="here")[1] if "MT.1" in n["about"]]
    finally:
        for (mod, n), f in kept.items():
            setattr(mod, n, f)
        M._FACES_SEEN.clear()
    asks = M.MAKER_ASKED[asked:]
    assert asks, "the run on was never put to the maker"  # the list is not empty
    assert all(not cures for _, cures in asks), asks  # whether it says no is asked of its first pass
    assert tried == [], tried  # and none of the maker's own cures ran inside this check's trial
    assert any(mv.get("do") == "extend" for mv in note["moves"]) or any("Running Y on" in mv["words"] for mv in note["moves"]), note["moves"]


def _leaning(line_id, start, end, deg):
    """A straight 0.1 x 0.14 m timber, its section turned `deg` about its run (its side faces lean that much)."""
    a = math.radians(deg)
    return Member(line_id, "primary", 0.1, 0.14, straight(line_id, start, end, (0.0, math.sin(a), math.cos(a))).path, family="rib")


def test_a_notch_is_read_off_the_whole_design_so_a_check_of_one_timber_gives_the_whole_answers_note_and_searches_no_order_of_its_own():
    from bower import assembly as A
    from bower import pieces as P
    s = Structure("pair", [_leaning("A1", (0.0, -0.6, 0.0), (2.0, -0.6, 0.0), 10.0), _leaning("A2", (0.0, 0.6, 0.0), (2.0, 0.6, 0.0), 5.0), _leaning("P", (1.0, -1.0, 0.07), (1.0, 1.0, 0.07), 0.0)])
    s.meetings = [{"id": "L.1", "what": "lap", "joins": [{"line": "A1", "at_m": 1.0}, {"line": "P", "at_m": 0.4}], "cut_share": 0.5},
                  {"id": "L.2", "what": "lap", "joins": [{"line": "A2", "at_m": 1.0}, {"line": "P", "at_m": 1.6}], "cut_share": 0.5}]
    s.cables = [{"id": "S1", "kind": "along", "line": "P", "from_m": 0.4, "to_m": 0.9, "side": "width+"}]  # fixed in L.1's notch on P
    whole_cut = P.lap_notch(s, s.meetings[0], "P", samples=False)  # the whole design's cut, as the maker reads it: from here on, any order worked out is of some other design than this one
    alone = P.lap_notch(s, s.meetings[0], "P", samples=False, way=P.ALONE)
    assert whole_cut.get("motion") and whole_cut["motion"]["laps"] == ["L.1", "L.2"] and whole_cut["way_in_off_square_deg"] > alone.get("way_in_off_square_deg", 0.0) + 1.0, (whole_cut, alone)  # P makes both laps in one motion
    benches, grouped = A.WORK["benches"], P.LAP_WORK["grouping"]
    M._NOTCH_KEPT.clear()
    (whole,) = [n for n in M.check(s, folder="here")[1] if "L.1" in n["about"]]
    assert "S1" in whole["text"] and whole["figures"]["fixings_in_notch"], whole["text"]
    M._NOTCH_KEPT.clear()  # nothing of this check's own kept: only the maker's cut, kept by the whole design's state
    (part,) = [n for n in M.check(s, folder="here", only=["P"])[1] if "L.1" in n["about"]]
    assert json.dumps(part, sort_keys=True) == json.dumps(whole, sort_keys=True), (part, whole)
    assert (A.WORK["benches"], P.LAP_WORK["grouping"]) == (benches, grouped), (A.WORK, P.LAP_WORK)  # neither check worked out an order of its own (no grouping, no bench): each read the whole design's cut


def _arbour_ribs():
    """R1 and R4 of the third designer's arbour as they stood before its first meeting was stated (60 by 140 mm ribs, curved): the end of R1 runs 43 mm into R4 at 38 degrees."""
    def rib(line_id, anchors):
        return Member(line_id, "primary", 0.06, 0.14, BezierPath(tuple(Anchor(*a) for a in anchors)), family="rib")
    r1 = [((-0.5, -0.5, 0.0), (-0.4, -0.4, -0.51667), (-0.6, -0.6, 0.51667), (-0.682019, -0.682019, -0.264007)),
          ((-0.8, -0.8, 1.55), (-0.65833, -0.65833, 1.14167), (-0.94167, -0.94167, 1.95833), (-0.634813, -0.634813, -0.440483)),
          ((-1.35, -1.35, 2.45), (-1.15, -1.15, 2.25833), (-1.55, -1.55, 2.64167), (-0.39667, -0.39667, -0.827832)),
          ((-2.0, -2.0, 2.7), (-1.78333, -1.78333, 2.61667), (-2.21667, -2.21667, 2.78333), (-0.185567, -0.185567, -0.964951))]
    r4 = [((-3.0, -2.5, 0.0), (-3.05633, -2.52633, -0.442), (-2.94367, -2.47367, 0.442), (0.897351, 0.41875, -0.139316)),
          ((-2.831, -2.421, 1.326), (-2.87983, -2.44383, 1.028), (-2.78217, -2.39817, 1.624), (0.891717, 0.416116, -0.17801)),
          ((-2.707, -2.363, 1.788), (-2.76183, -2.38867, 1.65133), (-2.65217, -2.33733, 1.92467), (0.828556, 0.386577, -0.405034)),
          ((-2.502, -2.267, 2.146), (-2.5835, -2.305, 2.03867), (-2.4205, -2.229, 2.25333), (0.694741, 0.323902, -0.642202)),
          ((-2.218, -2.135, 2.432), (-2.32217, -2.18367, 2.3515), (-2.11383, -2.08633, 2.5125), (0.519733, 0.242558, -0.819172)),
          ((-1.877, -1.975, 2.629), (-1.99667, -2.03083, 2.57767), (-1.75733, -1.91917, 2.68033), (0.328529, 0.152801, -0.932052)),
          ((-1.5, -1.8, 2.74), (-1.62567, -1.85833, 2.703), (-1.37433, -1.74167, 2.777), (0.233986, 0.108736, -0.96614))]
    return Structure("arbour", [rib("R1", r1), rib("R4", r4)])


def test_every_command_this_check_offers_is_taken_by_the_table_as_printed_and_puts_no_timber_under_the_ground(tmp_path):
    import shutil
    from bower import table as T
    M._making_book = lambda: None
    up = (0.0, 0.0, 1.0)
    cases = [_arbour_ribs(), crossed(lift=SIDE + 0.07), Structure("butt", [straight("Y", (0.0, 0.0, 1.0), (2.5, 0.0, 1.0), up), straight("X", (-0.56, -1.22, 1.04), (1.02, 0.01, 1.04), up)])]
    taken = 0
    for s in cases:
        folder = tmp_path / s.name
        structure.write(s, folder)
        s = structure.read(folder, sound=False)
        notes = M.check(s, folder=folder)[1]
        for n in notes:
            for mv in n.get("moves") or []:
                commands = mv.get("commands") or ([mv["command"]] + ([mv["and_then"]] if mv.get("and_then") else []) if mv.get("command") else [])
                if not commands:
                    continue
                assert not any("--anchors=" in c for c in commands), commands  # a cut is given as the table's extend, never a list of anchors and handles
                copy = tmp_path / "copy" / s.name
                shutil.rmtree(copy, ignore_errors=True)
                shutil.copytree(folder, copy)
                for c in commands:
                    T._move(T._command_args(copy, c, offered=True))  # raises, in words, where the table would refuse it
                made = structure.read(copy, sound=False)
                low = min(st.point[2] for x in made.lines for st in x.path.stations(0.02))
                was = min(st.point[2] for x in s.lines for st in x.path.stations(0.02))
                assert low >= -M.UNDER_GROUND_M or low >= was - M.UNDER_GROUND_M, (commands, low, was)
                taken += 1
    assert taken >= 3, taken
    print(f"    {taken} offered commands taken by the table as printed")


def test_the_arbour_end_running_into_a_rib_is_offered_its_cut_along_its_curve_and_the_bolt_and_taken_it_holds(tmp_path):
    import shutil
    from bower import table as T
    M._making_book = lambda: None
    folder = tmp_path / "arbour"
    structure.write(_arbour_ribs(), folder)
    s = structure.read(folder, sound=False)
    (note,) = [n for n in M.check(s, folder=folder)[1] if n["about"] == ["R1", "R4"] and n["says"] == "unknown"]
    (cut,) = [mv for mv in note["moves"] if mv.get("do") == "extend" and mv.get("by_m", 0) < 0]
    assert cut["command"].split()[3:] == ["extend", str(folder), "R1", f"--end={cut['by_m']:g}"] and 0.08 < -cut["by_m"] < 0.16, cut["command"]
    assert "--what=bolted" in cut["and_then"] and "along its own curve" in cut["words"] and "Two moves, made as one change" in cut["words"], cut["words"]
    copy = tmp_path / "taken" / "arbour"  # a folder keeps its structure's name
    shutil.copytree(folder, copy)
    for c in cut["commands"]:
        T._move(T._command_args(copy, c, offered=True))
    after = [n for n in M.check(structure.read(copy, sound=False), folder=copy)[1] if set(n["about"]) >= {"R1", "R4"}]
    assert after and all(n["says"] in ("fine", "costs") for n in after), [(n["says"], n["text"]) for n in after]


def test_an_offer_that_would_put_a_timber_under_the_ground_loses_its_command_and_says_why():
    up = (0.0, 0.0, 1.0)
    s = Structure("g", [straight("X", (0.0, 0.0, 0.2), (1.0, 0.0, 0.2), up)])
    trial = M._nudged(s, "X", 0, (0.0, 0.0, -0.3))[0]
    (under,) = M._under_ground(s, trial)
    assert under[0] == "X" and abs(under[1] - 0.1) < 0.002, under
    assert M._under_ground(s, s) == [] and M._under_ground(trial, trial) == []  # only what the trial makes worse


def test_did_you_mean_them_to_meet_can_be_answered_no_by_stating_a_pass_with_its_clear_gap():
    M._making_book = lambda: None
    s = crossed(lift=SIDE + 0.07)  # X and Y pass 70 mm clear
    (near,) = [n for n in M.check(s, folder="F")[1] if n["about"] == ["X", "Y"]]
    assert "did you mean them to meet?" in near["text"]
    was = M._table_has
    try:
        M._table_has = lambda move: move != "pass"  # a table that does not take it yet: said, never a command
        (offer,) = [mv for mv in M.check(s, folder="F")[1][0]["moves"] if "on purpose" in mv["words"]]
        assert "command" not in offer and "waits on the tool" in offer["words"] and "70 mm clear" in offer["words"], offer
        M._table_has = lambda move: True
        (offer,) = [mv for mv in M.check(s, folder="F")[1][0]["moves"] if "on purpose" in mv["words"]]
    finally:
        M._table_has = was
    assert offer["command"] == "python -m bower.table pass F PS.X+Y.1 X@1.0000 Y@1.0000" and "they pass 70 mm clear there" in offer["words"] and abs(offer["clear_m"] - 0.07) < 1e-6, offer
    s.passes = [{"id": "PS.X+Y.1", "joins": [{"line": "X", "at_m": 1.0}, {"line": "Y", "at_m": 1.0}], "why": "the rail runs over the beam"}]
    (held,) = [n for n in M.check(s, folder="F")[1] if "PS.X+Y.1" in n["about"]]
    assert held["says"] == "fine" and held["about"] == ["PS.X+Y.1", "X", "Y"] and "70 mm clear" in held["text"] and "the rail runs over the beam" in held["text"] and abs(held["figures"]["clear_m"] - 0.07) < 1e-6, held
    assert not [n for n in M.check(s, folder="F")[1] if "did you mean them to meet?" in n["text"]]
    cut = crossed()  # they cross through each other: a pass stated there is refused
    cut.passes = s.passes
    (refused,) = [n for n in M.check(cut, folder="F")[1] if "PS.X+Y.1" in n["about"]]
    assert refused["says"] == "no" and "run 100 mm into each other" in refused["text"] and "they do not pass" in refused["text"], refused["text"]
    far = crossed(lift=1.0)  # a metre apart: nothing found there, and the pass holds
    far.passes = s.passes
    (clear,) = [n for n in M.check(far, folder="F")[1] if "PS.X+Y.1" in n["about"]]
    assert clear["says"] == "fine" and clear["figures"]["clear_m"] > 0.8, clear


if __name__ == "__main__":
    import inspect
    import tempfile

    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        if "tmp_path" in inspect.signature(fn).parameters:  # as pytest gives it: a fresh folder of its own
            with tempfile.TemporaryDirectory() as tmp:
                fn(Path(tmp))
        else:
            fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
