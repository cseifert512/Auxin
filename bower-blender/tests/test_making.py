"""The making check: what a curve takes, what would take less and keep it, and the measure of it all.

    python tests/test_making.py

Needs no Blender. The figures in the book used here are made up for these tests.
"""
from __future__ import annotations

import json
import math
import re
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import book as books  # noqa: E402
from bower import making, pieces  # noqa: E402
from bower.centreline import Anchor, BezierPath, arc_path, cross, dot  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure, path_of  # noqa: E402

MADE_UP = "made up for a test"
FIGURES = {"bend.fine_ratio": 200, "bend.least_ratio": 125, "bend.full_strength_ratio": 240, "lamella.standard_mm": 25, "lamella.thinnest_mm": 6, "layer.standard_mm": 50, "bed.length_m": 22}


def a_book(**changed):
    figures = {f: {"value": v, "unit": "a test's", "status": "guess", "source": MADE_UP, "read": False} for f, v in {**FIGURES, **changed}.items()}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "making.json"
        path.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's making", "figures": figures}), encoding="utf-8")
        return books.read(path)


def _arc(radius: float = 2.4, length: float = 3.0, turned: bool = False, name: str = "a") -> Member:
    """A 60 by 140 timber on an arc in the plane y = 0, its depth in that plane (drawn right), or square to it where `turned` (drawn 90 degrees wrong)."""
    path = arc_path((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), radius, length)
    if turned:
        path = BezierPath(Anchor(a.co, a.handle_left, a.handle_right, (0.0, 1.0, 0.0)) for a in path.anchors)
    return Member(name, "primary", 0.06, 0.14, path, family="rib")


def _off_its_plane(by_m: float = 0.08, name: str = "o") -> Member:
    """The arc drawn right, its middle anchor (with its handles) moved square out of the arc's plane."""
    anchors = list(_arc(name=name).path.anchors)
    assert len(anchors) == 3
    m = anchors[1]
    shift = lambda p: (p[0], p[1] + by_m, p[2])  # noqa: E731
    anchors[1] = Anchor(shift(m.co), shift(m.handle_left), shift(m.handle_right), m.depth_axis)
    return replace(_arc(name=name), path=path_of(anchors))


def _alone(*lines) -> Structure:
    return Structure(name="alone", lines=list(lines))


def _laminate_note(found: list, line_id: str) -> dict:
    (note,) = [n for n in found if n["check"] == making.LAMINATE and line_id in n["about"]]
    return note


def _applied(line: Member, move: dict) -> Member:
    """A reshape move made on a line, as the table's reshape makes it: `--turn=<degrees>` read off its command, the section turned by that at every anchor (`making.turned`); or, for the plane offer (in words until reshape keeps each anchor's facing), the curve and its facings given anchor by anchor."""
    if "anchors" in move:
        return replace(line, path=path_of(Anchor(*(tuple(p) for p in a)) for a in move["anchors"]))
    (turn,) = re.findall(r" --turn=(-?[0-9]+\.[0-9])$", move["command"])
    return making.turned(line, float(turn))


def test_a_section_drawn_turned_wrong_is_offered_the_turn_and_the_turn_does_what_it_says():
    book = a_book()
    wrong = _arc(turned=True)
    _, found, _ = making.check(_alone(wrong), book, folder="work/a")
    note = _laminate_note(found, "a")
    assert note["says"] == "costs" and "In its width (60 mm)" in note["text"]
    turns = [m for m in note["moves"] if m["do"] == "reshape" and "turn_deg" in m and "anchors" not in m]
    assert len(turns) == 1, note["moves"]
    (turn,) = turns
    assert abs(abs(turn["turn_deg"]) - 90.0) < 1e-9
    assert note["moves"][0] is turn  # what keeps the curve comes before the easing
    assert turn["command"] == f"python -m bower.table reshape work/a a --turn={turn['turn_deg']:.1f}" and "depth-towards" not in turn["words"] + turn["command"]
    # turned so, its depth lies in the arc's plane, square to the curve: as the arc drawn right faces
    right = _arc()
    assert abs(abs(dot(_applied(wrong, turn).path.station_at(0.0).depth_axis, right.path.station_at(0.0).depth_axis)) - 1.0) < 1e-6
    assert all(math.dist(making.turned(making.turned(wrong, 30.0), -30.0).path.station_at(s).depth_axis, wrong.path.station_at(s).depth_axis) < 1e-6 for s in (0.0, 1.5, 3.0))  # the sign: -deg undoes deg
    assert "13 lamellae of 11 mm in its depth" in turn["words"] and "this check would say costs" in turn["words"]
    # made, the check says what the offer said it would
    for after in (_applied(wrong, turn), right):
        then = making.laminate(after, book)
        w = making.weigh(then)
        assert (then["says"], w["glue_lines"], w["thinnest_mm"]) == (turn["then"]["says"], turn["then"]["glue_lines"], turn["then"]["thinnest_mm"])
        assert then["deep"]["count"] == 13 and then["wide"]["says"] == "fine"
        text = _laminate_note(making.check(_alone(after), book)[1], "a")["text"]
        assert "13 of them" in text and "In its width" not in text
    ease = [m for m in note["moves"] if m["do"] == "ease"]
    assert ease and all(m["words"].startswith("Or ease the bend") for m in ease)
    assert note["text"].index("All told") < note["text"].index("Turned 90 degrees") < note["text"].index("Or the bend can be eased")


def test_a_section_drawn_right_is_offered_no_turn():
    _, found, _ = making.check(_alone(_arc()), a_book())
    note = _laminate_note(found, "a")
    assert not [m for m in note["moves"] if m["do"] == "reshape"], note["moves"]
    assert "Turned" not in note["text"] and "leaves its own plane" not in note["text"]
    assert [m["do"] for m in note["moves"]] == ["ease"] and note["moves"][0]["words"].startswith("Ease the bend")


def test_a_rib_that_leaves_its_plane_says_by_how_much():
    book = a_book()
    line = _off_its_plane(0.08)
    out_mm, _, _ = making.off_plane(line)
    assert 10.0 < out_mm < 40.0, out_mm
    note = _laminate_note(making.check(_alone(line), book, folder="w")[1], "o")
    assert f"leaves its own plane by up to {out_mm:.0f} mm, and a rib in one plane bends one way only" in note["text"]
    assert note["figures"]["ways_bent"] == 2
    laid = [m for m in note["moves"] if m["do"] == "reshape" and "anchors" in m]
    assert len(laid) == 1 and laid[0]["words"].startswith("Lay its curve in one plane") and laid[0]["flat"]
    assert ("command" in laid[0]) == making._reshape_takes("flat") and laid[0].get("command", "python -m bower.table reshape w o --flat") == "python -m bower.table reshape w o --flat"
    # the line as `reshape --flat` makes it (the table calls making.flattened on the line as filed) is what the offer tried
    from bower import structure

    flat = making.flattened(structure.as_filed(line), book)
    then_flat = making.laminate(flat, book)
    assert making.weigh(then_flat)["glue_lines"] == laid[0]["then"]["glue_lines"] and then_flat["says"] == laid[0]["then"]["says"]
    assert making.off_plane(flat)[0] < 0.5 and abs(making.in_one_plane(line, book)["moved_mm"] - laid[0]["moved_mm"]) < 0.05
    after = _applied(line, laid[0])
    assert making.off_plane(after)[0] < 0.5  # it now lies in one plane
    assert math.dist(after.path.anchors[0].co, line.path.anchors[0].co) < 2e-5 and math.dist(after.path.anchors[-1].co, line.path.anchors[-1].co) < 2e-5  # its ends kept, to the hundredth of a millimetre a command gives
    then = making.laminate(after, book)
    assert then["wide"]["says"] == "fine" and making.weigh(then)["glue_lines"] == laid[0]["then"]["glue_lines"]
    # a rib in its plane says nothing of it
    assert making.off_plane(_arc())[0] < 0.01


def test_the_whole_structure_is_measured_in_glue_lines():
    book = a_book()
    lines = [_arc(name="a"), _arc(turned=True, name="b"), _off_its_plane(name="o"), _arc(radius=30.0, name="straight-ish")]
    checks, found, paint = making.check(_alone(*lines), book)
    (measure,) = [n for n in found if n["check"] == making.COUNT]
    assert measure["measure"] is True and measure["says"] == "fine" and measure["about"] == []
    assert [c for c in checks if c["id"] == making.COUNT][0]["asks"] == making.ASKS_COUNT
    weighed = {m.id: making.weigh(making.laminate(m, book)) for m in lines}
    glue = sum(w["glue_lines"] for w in weighed.values())
    straight = sum(w["glue_lines_straight"] for w in weighed.values())
    assert straight == 4 * (6 * 1 + 2 * 5) and glue > straight  # a straight 60 by 140 is 6 lamellae of 23 mm by 2 layers of 30
    assert (measure["figures"]["glue_lines"], measure["figures"]["glue_lines_straight"]) == (glue, straight)
    assert measure["figures"]["bend_two_ways"] == ["o"]
    assert measure["text"].startswith(f"The 4 ribs take {glue} glue lines where straight ribs of the same sections would take {straight}; 1 of them bends two ways; the thinnest ")
    assert not re.search(r"faults?", " ".join([n["text"] for n in found] + [m["words"] for n in found for m in n["moves"]]), re.I)
    assert "making.count" not in paint
    # each rib's own note carries its measure
    note = _laminate_note(found, "a")
    assert note["figures"]["glue_lines"] == weighed["a"]["glue_lines"] and note["figures"]["glue_lines_straight"] == 16 and note["figures"]["ways_bent"] == 1
    assert f"All told it takes {weighed['a']['glue_lines']} glue lines, where a straight rib of its section would take 16" in note["text"]
    # one line alone is measured in its own note, and the structure has no measure apart
    assert not [n for n in making.check(_alone(_arc()), book)[1] if n["check"] == making.COUNT]


def test_a_bend_no_rule_allows_is_still_no_and_hard_work_is_still_said():
    book = a_book()
    found = making.check(_alone(_arc(radius=0.7, length=1.5)), book)[1]
    note = _laminate_note(found, "a")
    assert note["says"] == "no" and "No rule in the book allows that" in note["text"] and "cannot be counted" in note["text"]
    found = making.check(_alone(_arc(radius=1.0)), book)[1]
    assert "Only the loosest rule in the book allows that" in _laminate_note(found, "a")["text"] and "hard work" in _laminate_note(found, "a")["text"]


def test_a_bend_in_the_width_is_offered_the_turn_into_the_depth_first_and_says_what_it_would_do():
    book = a_book()
    wide = _arc(radius=1.2, length=1.5, turned=True)  # 60 by 140, bent to 1.2 m in its 60 mm width
    note = _laminate_note(making.check(_alone(wide), book, folder="f")[1], "a")
    assert [m["do"] for m in note["moves"]] == ["reshape", "ease"] and note["moves"][0]["turn_deg"] in (90.0, -89.0, 89.0)
    turn = note["moves"][0]
    assert "which puts the bend in its width into its depth" in note["text"] and turn["command"] == f"python -m bower.table reshape f a --turn={turn['turn_deg']:.1f}"
    now, then = making.weigh(making.laminate(wide, book)), making.weigh(making.laminate(making.turned(wide, turn["turn_deg"]), book))
    assert turn["would"] == {"glue-lines": then["glue_lines"] - now["glue_lines"]} and turn["would"]["glue-lines"] < 0  # the check on the turned rib says what the offer said
    # a module's copies are changed with it: the whole structure's change counts each
    s = _alone(wide)
    s.made = {"table": {"copies": {"a": [["a2", 1], ["a3", 1]]}}}
    turn = _laminate_note(making.check(s, book, folder="f")[1], "a")["moves"][0]
    assert turn["would"]["glue-lines"] == 3 * (then["glue_lines"] - now["glue_lines"])
    # bent past every rule in its width, the turn is tried and said not to help, and only easing is offered
    hooked = _arc(radius=0.69, length=1.5, turned=True)
    note = _laminate_note(making.check(_alone(hooked), book, folder="f")[1], "a")
    assert [m["do"] for m in note["moves"]] == ["ease", "ease"] and "Turning its section 90 degrees to put the bend in its width into its depth does not help" in note["text"]


def test_a_slimmer_section_is_offered_and_the_check_then_says_what_it_said():
    book = a_book()
    # 45 by 60 on a radius of 3.6 m: its own lamellae are 3 of 20 mm, which want 4 m; 45 by 35 takes its own 2 of 17.5 mm, which want 3.5 m
    slender = replace(_arc(radius=3.6), width=0.045, depth=0.06)
    note = _laminate_note(making.check(_alone(slender), book, folder="f")[1], "a")
    (slim,) = [m for m in note["moves"] if m.get("section_mm")]
    assert slim["do"] == "reshape" and slim["section_mm"] == [45.0, 35.0] and [m["do"] for m in note["moves"]][-1] == "ease"
    assert "The standing sieve has not seen it: a slimmer rib moves more: try it and read what the sieve says." in slim["words"]
    assert "the book has no least depth for a rib, so no section under half its present depth (30 mm) is offered" in slim["words"].lower()
    assert ("command" in slim) == making.reshape_takes_section()  # a command only once the table's reshape takes --section
    then = [n for n in making.check(_alone(replace(slender, depth=0.035)), book)[1] if n["check"] == making.LAMINATE and "a" in n["about"]]  # no note: the bend is fine
    found = making.laminate(replace(slender, depth=0.035), book)
    assert found["deep"]["says"] == "fine" and making.weigh(found)["glue_lines"] == slim["then"]["glue_lines"] and slim["then"]["says"] == found["says"]
    assert not then
    # with the table's move there, the offer is a command
    was = making.reshape_takes_section
    making.reshape_takes_section = lambda: True
    try:
        note = _laminate_note(making.check(_alone(slender), book, folder="f")[1], "a")
        (slim,) = [m for m in note["moves"] if m.get("section_mm")]
        assert slim["command"] == "python -m bower.table reshape f a --section=45x35"
    finally:
        making.reshape_takes_section = was
    # a book's least depth above it: no section is offered, and the two ribs are told in words
    note = _laminate_note(making.check(_alone(slender), a_book(**{"section.least_depth_mm": 40}))[1], "a")
    assert not [m for m in note["moves"] if m.get("section_mm")] and [m for m in note["moves"] if m["do"] == "slimmer"]
    # 140 deep has no shallower section down to half its depth whose own lamellae bend that tight
    note = _laminate_note(making.check(_alone(_arc(radius=3.6)), book)[1], "a")
    assert not [m for m in note["moves"] if m.get("section_mm") or m["do"] == "slimmer"]


def test_no_offer_is_given_that_the_check_would_not_then_be_better_for():
    book = a_book()
    twisted = _arc(name="t")
    twisted = replace(twisted, path=path_of(Anchor(a.co, a.handle_left, a.handle_right, tuple(math.cos(k * 0.5) * d + math.sin(k * 0.5) * w for d, w in zip(a.depth_axis, cross(a.depth_axis, _tangent(twisted, k)))))
                                             for k, a in enumerate(twisted.path.anchors)))
    lines = [_arc(name="a"), _arc(turned=True, name="b"), _off_its_plane(name="o"), _off_its_plane(0.12, name="p"), twisted, _arc(radius=1.6, turned=True, name="c"), _arc(radius=3.6, name="d")]
    offered = 0
    for line in lines:
        before = making.laminate(line, book)
        for note in making.check(_alone(line), book)[1]:
            for move in note["moves"]:
                assert not re.search(r"faults?", move["words"], re.I)
                if move["do"] != "reshape":
                    continue
                offered += 1
                then = making.laminate(_applied(line, move), book)
                assert making._key(making.weigh(then)) < making._key(making.weigh(before)), (line.id, move["words"])
                assert then["says"] == move["then"]["says"] and making.weigh(then)["glue_lines"] == move["then"]["glue_lines"], (line.id, move["words"])
                assert f"this check would say {then['says']}" in move["words"]
    assert offered >= 4


def _in_frame(plan: dict, point) -> tuple:
    """A point where the structure stands, in a plan's own frame, in mm."""
    f = plan["frame"]
    d = [a - b for a, b in zip(point, f["origin_m"])]
    return tuple(sum(a * b for a, b in zip(d, f[k])) * 1000.0 for k in ("x", "y", "z"))


def test_a_straight_piece_has_lamellae_all_one_length_and_its_form_on_a_line():
    book = a_book()
    straight = Member("s", "primary", 0.06, 0.14, path_of([Anchor((0.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)), Anchor((0.0, 0.0, 3.0), (0.0, 0.0, 2.0), (0.0, 0.0, 4.0), (1.0, 0.0, 0.0))]), family="rib")
    p = making.plan(straight, book)
    assert p["schema"] == "bower.making-plan/1" and p["stack"]["lamellae"]["count"] == 6 and p["stack"]["layers"]["count"] == 2
    assert p["stack"]["lamellae"]["lengths_mm"] == [3000] * 6 and p["tightest"]["radius_m"] is None
    assert p["form"]["flat"] and [s["at_m"] for s in p["form"]["stations"]][:3] == [0.0, 0.25, 0.5] and p["form"]["stations"][-1]["at_m"] == 3.0
    assert all(abs(s["inside_xy_mm"][1] - p["form"]["stations"][0]["inside_xy_mm"][1]) < 0.11 and abs(s["tangent_deg"]) < 0.01 for s in p["form"]["stations"])  # on a line along x
    assert any("end trim" in x for x in p["not_here"]) and "no machine's format" in p["not_here"] and any("springback" in x for x in p["not_here"])
    assert "cut_lengths_mm" not in p["stack"]["lamellae"]
    trimmed = making.plan(straight, a_book(**{"lamella.end_trim_mm": 50}))
    assert trimmed["stack"]["lamellae"]["cut_lengths_mm"] == [3100] * 6 and not any("end trim" in x for x in trimmed["not_here"])


def test_an_arc_has_lamellae_longer_outside_and_its_form_on_two_concentric_arcs():
    book = a_book()
    radius, length = 2.4, 3.0
    p = making.plan(_arc(radius, length), book)
    lam = p["stack"]["lamellae"]
    t = lam["thickness_mm"] / 1000.0
    angle = length / radius
    # lengths run from the depth- face (outside: the depth+ face of an arc drawn right is on the inside) to the depth+ face, each along its lamella's middle
    assert abs((lam["lengths_mm"][0] - lam["lengths_mm"][-1]) - angle * (0.14 - t) * 1000.0) <= 1.0, lam["lengths_mm"]
    assert abs(lam["lengths_mm"][len(lam["lengths_mm"]) // 2] - length * 1000.0) < 10.0
    assert p["form"]["flat"] and abs(p["tightest"]["radius_m"] - radius) < 0.01
    centre = _in_frame(p, (radius, 0.0, 0.0))
    for s in p["form"]["stations"]:
        assert s["inside_face"] == "depth+"
        assert abs(math.dist(s["inside_xy_mm"], centre[:2]) - (radius - 0.07) * 1000.0) < 1.0
        assert abs(math.dist(s["outside_xy_mm"], centre[:2]) - (radius + 0.07) * 1000.0) < 1.0


def test_a_twisting_piece_says_a_flat_bed_cannot_form_it():
    book = a_book()
    line = _arc(name="t")
    line = replace(line, path=path_of(Anchor(a.co, a.handle_left, a.handle_right, tuple(math.cos(k * 0.5) * d + math.sin(k * 0.5) * w for d, w in zip(a.depth_axis, cross(a.depth_axis, _tangent(line, k)))))
                                      for k, a in enumerate(line.path.anchors)))
    p = making.plan(line, book)
    assert not p["form"]["flat"] and p["form"]["says"].startswith("A flat bed cannot form it: its section turns")
    assert "Nothing in the book says how a form out of one plane is made." in p["form"]["says"]
    assert all(len(s["centre_mm"]) == 3 and s["turn_deg"] is not None for s in p["form"]["stations"])
    assert any(x.startswith("  A flat bed cannot form it") for x in making.plan_words(p))


def test_a_turn_offer_names_what_is_on_the_rib_and_short_stretches_are_points():
    book = a_book()
    wrong = _arc(turned=True)
    s = _alone(wrong)
    s.meetings = [{"id": "MT.4", "what": "bolted", "joins": [{"line": "a", "at_m": 1.0}, {"line": "z", "at_m": 0.5}]}]
    s.living_members = [{"id": "PN.1.S1", "along": "a", "side": "depth-"}]
    s.cables = [{"id": "a.c1", "kind": "along", "line": "a", "side": "width+"}]
    (turn,) = [m for m in _laminate_note(making.check(s, book)[1], "a")["moves"] if m["do"] == "reshape" and "anchors" not in m]
    assert turn["words"].endswith("Turning it moves what is on it: it is in MT.4, PN.1.S1 is trained on its depth- face and cable a.c1 runs on its width+: each would have to be looked at again."), turn["words"]
    (bare,) = [m for m in _laminate_note(making.check(_alone(wrong), book)[1], "a")["moves"] if m["do"] == "reshape" and "anchors" not in m]
    assert "Turning it moves" not in bare["words"]  # only what is there
    assert making._spans([(0.0, 0.0), (3.0, 3.2)], 5.66) == "at its start and 3.0 to 3.2 m along it"
    assert making._spans([(1.8, 1.82), (5.6, 5.66)], 5.66) == "at 1.8 m and at its end"


def _scheduled(s, book):
    ps = pieces.of(s, making=book)
    return ps, pieces.schedule(s, ps)


def test_a_module_s_copies_are_one_row_made_twice_and_count_twice_in_the_totals():
    from test_structure import small

    book = a_book()
    ps, sc = _scheduled(small(), book)
    assert sc["schema"] == "bower.schedule/1" and [(r["id"], r["made"]) for r in sc["rows"]] == [("P.1", 2), ("P.2", 2)]
    t = sc["totals"]
    assert (t["pieces"], t["distinct_pieces"]) == (4, 2)
    assert abs(t["timber_m3"] - 2 * sum(r["section_mm"][0] * r["section_mm"][1] / 1e6 * r["length_m"] for r in sc["rows"])) < 1e-3
    assert t["glue_lines"] == 2 * sum(r["glue_lines"] for r in sc["rows"])
    # lamella metres are the sum of the plans' lengths, each made as many times as the piece
    plans = [p["making"]["plan"]["stack"]["lamellae"] for p in ps]
    assert abs(sum(t["lamella_m_by_mm"].values()) - 2 * sum(sum(x["lengths_mm"]) for x in plans) / 1000.0) < 1e-6
    for x in plans:
        assert abs(t["lamella_m_by_mm"][f"{x['thickness_mm']:.1f}"] - sum(2 * sum(y["lengths_mm"]) for y in plans if y["thickness_mm"] == x["thickness_mm"]) / 1000.0) < 1e-6
    assert "no prices" in sc["not_here"] and "no supplier" in sc["not_here"] and "no times" in sc["not_here"]


def _with_notes(tmp, s, notes: list) -> Path:
    """A folder holding the structure and fresh notes about it: made-up notes, as the table would write them."""
    from bower import notes as N
    from bower import structure

    folder = Path(tmp) / s.name
    structure.write(s, folder)
    N.write(folder, [{"id": n["check"], "asks": "a test's"} for n in notes], [{"figures": {}, "rests_on": [], "moves": [], **n} for n in notes], {}, 0.0)
    return folder


def _verdict(s, folder, book):
    sc = pieces.schedule(s, pieces.of(s, making=book), folder)
    return sc, pieces.schedule_words(sc).splitlines()


LAP = {"id": "MT.1", "what": "lap", "joins": [{"line": "X", "at_m": 2.3}, {"line": "Y", "at_m": 2.3}]}
BOLT = {"id": "MT.1", "what": "bolted", "joins": [{"line": "X", "at_m": 2.3}, {"line": "Y", "at_m": 2.3}]}


def test_an_unstated_meeting_or_any_no_or_stale_notes_make_the_set_not_fit_to_send():
    from test_pieces import crossed

    book = a_book()
    sc, said = _verdict(crossed(), None, book)
    assert sc["verdict"] == "not fit to send" and sc["notes"] == "none"
    assert said[0].startswith("Not fit to send: there are no notes beside it") and "the meeting " in said[0] and "of X and Y is not stated" in said[0]
    with tempfile.TemporaryDirectory() as tmp:
        s = crossed(BOLT)
        stem = {"check": "room.stems", "about": ["PN.1.S1"], "says": "no", "text": "no room", "moves": [{"do": "bond", "command": "python -m bower.table bond f BD.1", "words": "Bond them."}]}
        folder = _with_notes(tmp, s, [stem])
        sc, said = _verdict(s, folder, book)
        assert sc["verdict"] == "not fit to send" and said[0] == "Not fit to send: room.stems says no of PN.1.S1 (could: python -m bower.table bond f BD.1)."  # any check's no, the stems' room too
        filed = json.loads((folder / "notes.json").read_text(encoding="utf-8"))
        (folder / "notes.json").write_text(json.dumps({**filed, "of": "another state"}), encoding="utf-8")  # notes about another state of the folder: stale
        sc, said = _verdict(s, folder, book)
        assert sc["notes"] == "stale" and said[0].startswith("Not fit to send: the notes are stale for this state of the folder") and "room.stems" not in said[0]


def test_what_a_maker_needs_and_is_not_stated_makes_it_fit_to_ask_a_price_of_only():
    from test_pieces import crossed

    with tempfile.TemporaryDirectory() as tmp:
        s = crossed(LAP)
        folder = _with_notes(tmp, s, [{"check": "making.twist", "about": ["X"], "says": "unknown", "text": "no figure"}, {"check": "standing.timber", "about": ["Y"], "says": "unknown", "text": "no figure"}])
        sc, said = _verdict(s, folder, a_book())
        assert sc["verdict"] == "fit to ask a price of, not to make from"
        assert said[0] == "Fit to ask a price of, not to make from: 1 making.twist unknown (X); 2 laps whose depth of cut is not stated (MT.1 on X, MT.1 on Y)."
        assert "standing" not in said[0] and said[-1] == "For an engineer, unknown: standing.timber of Y."


def test_a_made_up_set_with_nothing_unknown_to_a_maker_is_fit_to_make_from():
    from test_pieces import crossed

    with tempfile.TemporaryDirectory() as tmp:
        s = crossed(BOLT)
        folder = _with_notes(tmp, s, [{"check": "standing.joins", "about": [], "says": "unknown", "text": "no figure"}, {"check": "timber.meet", "about": ["X", "Y"], "says": "costs", "text": "a bolt"}])
        sc, said = _verdict(s, folder, a_book())
        assert sc["verdict"] == "fit to make from" and said[0] == "Fit to make from." and sc["rows"][0]["features"] == {"bolted": 1}
        assert said[-1] == "For an engineer, unknown: standing.joins of the whole."  # never in the verdict
        assert not any("different lamella thicknesses" in x for x in said)  # both pieces take the same lamellae


def test_a_screen_with_every_lap_cut_and_every_foot_stated_is_fit_to_make_from():
    from test_pieces import crossed

    with tempfile.TemporaryDirectory() as tmp:
        s = crossed({**LAP, "cut_share": 0.25})
        s.feet = [{"id": f"{m.id}.foot", "line": m.id, "end": "start", "at_m": list(m.path.anchors[0].co), "detail": {"holds": "pin", "what": "a steel shoe on a pin"}} for m in s.lines]
        folder = _with_notes(tmp, s, [{"check": "standing.joins", "about": [], "says": "unknown", "text": "no figure"}])
        ps = pieces.of(s, making=a_book())
        laps = {p["id"]: next(f for f in p["features"] if f["kind"] == "meeting") for p in ps}
        assert laps["X"]["depth_mm"] == round(0.25 * laps["X"]["overlap_mm"], 1) and laps["Y"]["depth_mm"] == round(0.75 * laps["Y"]["overlap_mm"], 1)  # the share is of the first timber named
        sc, said = _verdict(s, folder, a_book())
        assert sc["verdict"] == "fit to make from" and said[0] == "Fit to make from.", said
        text = pieces.words(ps)
        assert "foot (X.foot, holds as a pin: a steel shoe on a pin)" in text and "mm deep on this piece" in text
        # a foot with nothing stated, or a lap with no share, is a maker's unknown again
        s.feet[1]["detail"] = None
        s.meetings = [LAP]
        sc, said = _verdict(s, folder, a_book())
        assert sc["verdict"] == "fit to ask a price of, not to make from" and "foot whose detail is not stated (Y.foot)" in said[0] and "depth of cut is not stated" in said[0], said[0]


def test_each_line_s_answer_is_kept_and_asked_again_only_when_what_it_reads_changes():
    from test_structure import small

    from bower import structure

    book = a_book()
    with tempfile.TemporaryDirectory() as tmp:
        s = small()
        s.made = {**s.made, "table": {"copies": {"P.1": [["Q.1", -1]], "P.2": [["Q.2", -1]]}}}  # which line is whose copy, as the table keeps it once a folder is begun
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        first = making.check(s, book, folder=folder)
        assert sorted(making.check.asked) == sorted(m.id for m in s.lines) and (folder / making.KEPT_FILE).exists()
        again = making.check(structure.read(folder, sound=False), book, folder=folder)
        assert making.check.asked == [] and json.dumps(again) == json.dumps(first)  # served from what was kept, the same to the word
        # one line changed: that line is asked again, and no other
        changed = structure.read(folder, sound=False)
        changed.lines[1] = replace(changed.lines[1], depth=0.12)
        making.check(changed, book, folder=folder)
        assert making.check.asked == ["P.2"], making.check.asked
        # another book, or other code: every line again
        making.check(changed, a_book(**{"lamella.standard_mm": 20}), folder=folder)
        assert sorted(making.check.asked) == sorted(m.id for m in s.lines)
        was = making._CODE
        making._CODE = "other code"
        try:
            making.check(changed, a_book(**{"lamella.standard_mm": 20}), folder=folder)
            assert sorted(making.check.asked) == sorted(m.id for m in s.lines)
        finally:
            making._CODE = was
        making.check(changed, a_book(**{"lamella.standard_mm": 20}), folder=folder)  # kept again for this code
        # something hung on a line that its answer names: that line again
        changed.meetings = [{"id": "MT.9", "what": "lap", "joins": [{"line": "P.1", "at_m": 1.0}, {"line": "Q.1", "at_m": 1.0}]}]
        making.check(changed, a_book(**{"lamella.standard_mm": 20}), folder=folder)
        assert sorted(making.check.asked) == ["P.1", "Q.1"], making.check.asked
    # with no working folder, nothing is kept and every line is asked
    making.check(small(), book)
    assert len(making.check.asked) == 4


def _notches_in_space(s):
    """Every notch of every piece, rebuilt in site coordinates from its feature and the piece's own place alone."""
    out = {}
    for p in pieces.of(s):
        place = next(pl for pl in p["places"] if pl["line"] == p["id"])
        r, o = np.asarray(place["rotation"]), np.asarray(place["origin_m"])
        for f in p["making"]["features"]["features"]:
            if f["kind"] != "notch":
                continue
            q = r @ (np.asarray(f["bottom_centre_mm"]) / 1000.0) + o
            nrm, al, ac = (r @ np.asarray(f[k]) for k in ("normal", "along", "across"))
            sk = math.radians(f["skew_deg"])
            e1 = math.cos(sk) * ac + math.sin(sk) * al
            out.setdefault(f["for"], {})[p["id"]] = {"q": q, "n": nrm, "e1": e1, "e2": np.cross(nrm, e1), "f": f}
    return out


def test_every_notch_rebuilt_in_space_holds_its_meeting_lies_along_the_other_and_the_two_make_one_cut():
    from bower import structure

    folder = Path(__file__).resolve().parents[1] / "work" / "check-d9-fable-19" / "trial-d9-screen"
    if not folder.exists():
        print("    passed over: no check-d9-fable-19/trial-d9-screen on this machine")
        return
    s = structure.read(folder, sound=False)
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    built = _notches_in_space(s)
    laps = [m for m in s.meetings if m["what"] == "lap"]
    assert laps and sorted(built) == sorted(m["id"] for m in laps)
    tol = 0.0005
    for m in laps:
        (a, at_a), (b, at_b) = ((e["line"], e["at_m"]) for e in m["joins"])
        sa, sb = lines[a].path.station_at(at_a), lines[b].path.station_at(at_b)
        point = (np.asarray(sa.point) + np.asarray(sb.point)) / 2.0  # the meeting's point, from the structure alone
        na, nb = built[m["id"]][a], built[m["id"]][b]
        for me, other, st_me, st_other, line_me in ((na, nb, sa, sb, lines[a]), (nb, na, sb, sa, lines[b])):
            f = me["f"]
            assert f["depth_mm"] is not None and f["other"] == (b if me is na else a)
            # it holds the meeting's point: within the other timber's width across, and between the two bottoms' far faces along the normal
            assert abs(float(np.dot(point - me["q"], me["e2"]))) <= f["width_mm"] / 2000.0 + tol, (m["id"], f)
            up = float(np.dot(point - me["q"], me["n"]))
            assert -other["f"]["depth_mm"] / 1000.0 - tol <= up <= f["depth_mm"] / 1000.0 + tol, (m["id"], up)
            # it lies along the other timber within a degree
            cosang = abs(float(np.dot(me["e1"], st_other.tangent)))
            assert math.degrees(math.acos(min(1.0, cosang))) <= 1.0, (m["id"], f)
            # its depth reaches this timber's face on the other's side
            top = me["q"] + f["depth_mm"] / 1000.0 * me["n"]
            reach = float(np.dot(top - np.asarray(st_me.point), me["n"]))
            assert abs(reach - pieces._extent(st_me, (line_me.width, line_me.depth), me["n"])) <= tol, (m["id"], reach)
        # the two make one cut: normals opposed, one bottom plane, depths adding to the pass with no gap and no overlap over 0.5 mm
        assert float(np.dot(na["n"], nb["n"])) <= -math.cos(math.radians(1.0)), m["id"]
        assert abs(float(np.dot(na["q"] - nb["q"], na["n"]))) <= tol, (m["id"], float(np.dot(na["q"] - nb["q"], na["n"])))
        assert abs(na["f"]["pass_mm"] - nb["f"]["pass_mm"]) <= 0.5 and abs(na["f"]["depth_mm"] + nb["f"]["depth_mm"] - na["f"]["pass_mm"]) <= 0.5
        share = m["cut_share"]
        assert abs(na["f"]["depth_mm"] - share * na["f"]["pass_mm"]) <= 0.1  # the first named takes the stated share
    # the CLI gives the same, under making.features, and nothing stated is left in not_here for the laps
    for p in pieces.of(s):
        fs = p["making"]["features"]
        assert fs["schema"] == "bower.features/1" and not any("cut_share" in x for x in fs["not_here"])
        assert all(f["detail"] for f in fs["features"] if f["kind"] == "foot")


def test_a_set_of_several_lamella_thicknesses_says_why():
    from test_structure import small

    _, said = _verdict(small(), None, a_book())
    assert "2 different lamella thicknesses: the book names no stock sizes, so each depth is divided evenly; a line that stocks a few sizes would re-cut these." in said

def _tangent(line: Member, k: int):
    path = line.path
    return path.station_at(path._lengths[k * BezierPath.TABLE_STEPS]).tangent


def main() -> None:
    tests = [(name, f) for name, f in sorted(globals().items()) if name.startswith("test_") and callable(f)]
    for name, f in tests:
        f()
        print(f"  {name}")
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    main()
