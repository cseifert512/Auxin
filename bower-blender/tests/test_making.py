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
from bower import assembly as A  # noqa: E402
from bower import making, pieces  # noqa: E402

pieces.CUT_RAISES = True  # in the tests a lap's cut that cannot be worked out raises, so a circle is found where it is
from bower.centreline import Anchor, BezierPath, arc_path, cross, dot, unit  # noqa: E402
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
    assert ease and all(m["words"].startswith("Or ease a's bend") for m in ease)
    assert note["text"].index("All told") < note["text"].index("Turned 90 degrees") < note["text"].index("Or the bend can be eased")


def test_a_section_drawn_right_is_offered_no_turn():
    _, found, _ = making.check(_alone(_arc()), a_book())
    note = _laminate_note(found, "a")
    assert not [m for m in note["moves"] if m["do"] == "reshape"], note["moves"]
    assert "Turned" not in note["text"] and "leaves its own plane" not in note["text"]
    assert [m["do"] for m in note["moves"]] == ["ease"] and note["moves"][0]["words"].startswith("Ease a's bend")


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
    assert not re.search(r"\bfaults?\b", " ".join([n["text"] for n in found] + [m["words"] for n in found for m in n["moves"]]), re.I)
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
    assert note["says"] == "no" and "where no rule in the book allows tighter than" in note["text"] and "cannot be counted" in note["text"]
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
                assert not re.search(r"\bfaults?\b", move["words"], re.I)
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


def a_catalogue(**more):
    """A catalogue of hardware made up for these tests."""
    record = {"schema": pieces.DETAILS_SCHEMA, "name": "a test's details",
              "bolts": [{"id": "M12", "hole_mm": 13, "washer_mm": 36, "edge_mm": 30, "status": "guess", "source": MADE_UP}, {"id": "M8", "hole_mm": 9, "washer_mm": 24, "edge_mm": 20, "status": "guess", "source": MADE_UP}],
              "fixings": [{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP}, {"id": "screw-eye", "what": "a screw eye", "hole_mm": 5, "through": False, "depth_mm": 50, "status": "guess", "source": MADE_UP}],
              "shoes": [{"id": "pin-shoe", "what": "a steel shoe on one pin", "holds": "pin", "holes": [{"hole_mm": 17, "count": 1, "through": True}], "status": "guess", "source": MADE_UP}]}
    for kind, entries in more.items():
        record[kind] = entries
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "details.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        return pieces.read_details(path)


def _verdict(s, folder, book, details=None):
    sc = pieces.schedule(s, pieces.of(s, making=book, details=details), folder, details)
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
        s = crossed({**BOLT, "with": "M12", "count": 1})
        folder = _with_notes(tmp, s, [{"check": "standing.joins", "about": [], "says": "unknown", "text": "no figure"}, {"check": "timber.meet", "about": ["X", "Y"], "says": "costs", "text": "a bolt"}])
        sc, said = _verdict(s, folder, a_book(), a_catalogue())
        assert sc["hardware"] == [{"id": "M12", "what": "bolt", "count": 1}] and "Hardware: M12 bolt x 1." in said
        # with no bolt stated it is a maker's unknown
        s2 = crossed(BOLT)
        folder2 = _with_notes(tmp + "/b", s2, [])
        sc2, said2 = _verdict(s2, folder2, a_book(), a_catalogue())
        assert sc2["verdict"] == "fit to ask a price of, not to make from" and "1 bolted meeting whose bolt is not stated (MT.1)" in said2[0], said2[0]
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
            run = r @ np.asarray(f["run"])
            assert abs(float(np.dot(run, e1))) >= math.cos(math.radians(0.1)), f  # the slot runs as its skew says
            out.setdefault(f["for"], {})[p["id"]] = {"q": q, "n": nrm, "e1": e1, "e2": np.cross(nrm, e1), "run": run, "f": f}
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
            assert abs(float(np.dot(point - me["q"], me["e2"]))) <= f["slot_mm"] / 2000.0 + tol, (m["id"], f)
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
        assert fs["schema"] == "bower.features/2" and not any("cut_share" in x for x in fs["not_here"])
        assert all(f["detail"] for f in fs["features"] if f["kind"] == "foot")


def _inside_solid(line, x, shrink: float) -> bool:
    """Whether a point is inside a line's uncut solid (its rectangle swept along it), more than `shrink` from its surface."""
    s_ = line.path.length / 2.0
    for _ in range(4):  # the nearest station, by stepping along the tangent
        st = line.path.station_at(min(max(s_, 0.0), line.path.length))
        s_ = s_ + float(np.dot(np.asarray(x) - np.asarray(st.point), np.asarray(st.tangent)))
    if s_ < shrink or s_ > line.path.length - shrink:
        return False
    st = line.path.station_at(s_)
    d = np.asarray(x) - np.asarray(st.point)
    return abs(float(np.dot(d, st.width_axis))) < line.width / 2.0 - shrink and abs(float(np.dot(d, st.depth_axis))) < line.depth / 2.0 - shrink


def _in_cut(cut, x, tol: float) -> bool:
    """Whether a point is inside a notch rebuilt from its feature: above its bottom (towards the other timber), within the slot, and on the other's side of its end where the slot is stopped."""
    f = cut["f"]
    d = np.asarray(x) - cut["q"]
    if float(np.dot(d, cut["n"])) < -tol or abs(float(np.dot(d, cut["e2"]))) > f["slot_mm"] / 2000.0 + tol:
        return False
    if not f["through"]:
        along, end = float(np.dot(d, cut["run"])), f["ends_at_mm"] / 1000.0
        return along <= end + tol if end > 0 else along >= end - tol
    return True


def test_the_two_pieces_of_every_lap_go_together():
    from bower import structure

    folder = Path(__file__).resolve().parents[1] / "work" / "check-d9-fable-19" / "trial-d9-screen"
    if not folder.exists():
        print("    passed over: no check-d9-fable-19/trial-d9-screen on this machine")
        return
    s = structure.read(folder, sound=False)
    worst, sampled = _go_together(s, GO_TOGETHER_M)
    assert sampled > 500 and not worst, {k: round(v, 3) for k, v in worst.items()}


GO_TOGETHER_M = 0.00005  # how far the other timber may stand outside the two cuts of a lap, anywhere, for the pieces to be said to go together


def _go_together(s, tol: float, built=None):
    """Where, and by how much (mm), the other timber's solid stands outside both cuts of each lap, sampled along it every 3 mm past both pieces."""
    from bower import structure

    lines = {m.id: structure.as_filed(m) for m in s.lines}
    built = built or _notches_in_space(s)
    worst, sampled = {}, 0
    for m in (m for m in s.meetings if m["what"] == "lap"):
        ids = [e["line"] for e in m["joins"]]
        ats = {e["line"]: e["at_m"] for e in m["joins"]}
        for me, other in (ids, ids[::-1]):
            line, oline = lines[me], lines[other]
            cuts = built[m["id"]]
            a, b = max(0.0, ats[other] - 0.3), min(oline.path.length, ats[other] + 0.3)  # the other timber, well past this piece on both sides, or to its end
            k = 0
            while a + k * 0.003 <= b:
                st = oline.path.station_at(a + k * 0.003)
                k += 1
                w, d = np.asarray(st.width_axis) * oline.width / 2.0, np.asarray(st.depth_axis) * oline.depth / 2.0
                for x in (st.point + sw * w + sd * d for sw, sd in ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))):
                    if not _inside_solid(line, x, tol):
                        continue
                    sampled += 1
                    if not (_in_cut(cuts[me], x, tol) or _in_cut(cuts[other], x, tol)):
                        out = min(max(-float(np.dot(np.asarray(x) - c["q"], c["n"])), abs(float(np.dot(np.asarray(x) - c["q"], c["e2"]))) - c["f"]["slot_mm"] / 2000.0) for c in (cuts[me], cuts[other]))
                        worst[m["id"], me] = max(worst.get((m["id"], me), 0.0), out * 1000.0)
    return worst, sampled


def test_every_bolt_hole_rebuilt_in_space_is_one_line_through_both_timbers_and_the_set_counts_its_hardware():
    import shutil

    from bower import structure

    source = Path(__file__).resolve().parents[1] / "work" / "check-d9-fable-19" / "trial-d9-screen"
    if not source.exists():
        print("    passed over: no check-d9-fable-19/trial-d9-screen on this machine")
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / source.name
        shutil.copytree(source, folder)
        record = json.loads((folder / "structure.json").read_text(encoding="utf-8"))
        bolted = {"MT.1": ("M12", 2), "MT.9": ("M8", 1), "MT.7": ("M12", 3)}
        for m in record["meetings"]:
            if m["id"] in bolted:
                m["with"], m["count"] = bolted[m["id"]]
        for c in record["cables"]:
            c["fixing"] = "eye-10" if c["id"] != "P5.c2" else "screw-eye"
        for f in record["feet"]:
            if f["line"] == "P1":
                f["detail"] = {"shoe": "pin-shoe"}
            if f["line"] == "P2":
                f["detail"] = {"shoe": "a shoe nobody has"}
        (folder / "structure.json").write_text(json.dumps(record), encoding="utf-8")
        s = structure.read(folder, sound=False)
        lines = {m.id: structure.as_filed(m) for m in s.lines}
        cat = a_catalogue()
        holes = {}
        for p in pieces.of(s, details=cat):
            place = next(pl for pl in p["places"] if pl["line"] == p["id"])
            r, o = np.asarray(place["rotation"]), np.asarray(place["origin_m"])
            line = lines[p["id"]]
            for f in p["making"]["features"]["features"]:
                if f["kind"] != "hole" or f.get("centre_mm") is None or f.get("axis") is None:
                    continue
                c, ax = r @ (np.asarray(f["centre_mm"]) / 1000.0) + o, r @ np.asarray(f["axis"])
                st = line.path.station_at(f["at_m"])
                if f["through"] == "a bolt":
                    holes.setdefault((f["for"], f["of"][0]), {})[p["id"]] = (c, ax, f)
                    assert f["diameter_mm"] == {"M12": 13, "M8": 9}[f["bolt"]] and f["goes_through"]
                    assert abs(f["depth_mm"] / 1000.0 - 2 * pieces._extent(st, (line.width, line.depth), ax)) <= 0.0005  # through this timber, along the bolt
                    assert math.dist(c, st.point) <= 0.08 and abs(float(np.dot(np.asarray(c) - np.asarray(st.point), ax))) <= 0.0005  # on this timber's middle
                else:  # a cable's fixing: it enters at its face and goes in square to it
                    entry = r @ (np.asarray(f["entry_mm"]) / 1000.0) + o
                    assert abs(float(np.dot(entry - np.asarray(st.point), -ax)) - pieces._extent(st, (line.width, line.depth), ax)) <= 0.0005
                    assert f["diameter_mm"] == (11 if f["fixing"] == "eye-10" else 5) and f["depth_mm"] == (50 if f["fixing"] == "screw-eye" else f["depth_mm"])
        assert sorted({k[0] for k in holes}) == sorted(bolted) and len(holes) == 2 + 1 + 1  # three M12 have room for one in MT.7: only the bolts that fit are laid out
        for (mid, k), both in holes.items():
            (ca, aa, fa), (cb, ab, fb) = both.values()
            assert math.degrees(math.acos(min(1.0, abs(float(np.dot(aa, ab)))))) <= 1.0, (mid, k)
            off = (cb - ca) - float(np.dot(cb - ca, aa)) * aa
            assert float(np.linalg.norm(off)) <= 0.0005, (mid, k, float(np.linalg.norm(off)))  # one line through both timbers
            assert fa["edge_mm"] > 0
        # three M12 in MT.7 do not keep the catalogue's distances: a no, with what would fit
        sc = pieces.schedule(s, pieces.of(s, details=cat), folder, cat)
        said = pieces.schedule_words(sc)
        assert sc["verdict"] == "not fit to send" and any(re.match(r"MT\.7: the two face each other over \d+ mm: room for 1 M12 at the catalogue's distances, not 3; would fit: 1 M12, or a facing stretch of \d+ mm", x) for x in sc["in_the_way"]), sc["in_the_way"]
        assert {h["id"]: h["count"] for h in sc["hardware"]} == {"M12": 5, "M8": 1, "eye-10": 14, "screw-eye": 2, "pin-shoe": 1}
        assert "M12 bolt x 5" in said and sc["unknown"]["hardware the catalogue does not hold"] == ["P2.start.foot names shoe 'a shoe nobody has', which the catalogue does not hold"]
        p1 = next(p for p in pieces.of(s, details=cat) if p["id"] == "P1")
        foot = next(f for f in p1["making"]["features"]["features"] if f["kind"] == "foot")
        assert foot["detail"]["holds"] == "pin" and foot["shoe"] == "pin-shoe"
        assert not any("the hole's diameter" in x for x in p1["making"]["features"]["not_here"])


def test_a_bound_stretch_is_shop_work_with_its_glued_area():
    from test_pieces import crossed  # noqa: F401  (the helpers' timbers)

    from bower.structure import Structure

    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (0.0, 0.0601, 0.0), (2.0, 0.0601, 0.0))
    s = Structure("fork", [a, b])
    s.meetings = [{"id": "B.bound", "what": "bound", "made": "shop", "over_m": 0.6, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]}]
    (work,) = pieces.shop_work(s)
    assert work["pieces"] == ["A", "B"] and abs(work["glued_area_m2"] - 0.6 * 0.14) < 1e-4  # side by side across their widths: the 140 mm depth faces meet
    sc = pieces.schedule(s, pieces.of(s), None)
    assert sc["shop_work"] == [work] and "Shop work: B.bound, A and B glued flank to flank over 0.60 m, 0.084 m2 glued (140 mm face)." in pieces.schedule_words(sc)


def _old_rule_cuts(s):
    """Each lap's two cuts as the old rule made them: the other's width square to its run at the crossing, centred on the crossing."""
    out = {}
    for m in (m for m in s.meetings if m["what"] == "lap"):
        for e in m["joins"]:
            nt = pieces.lap_notch(s, m, e["line"])
            f = {"slot_mm": nt["width_at_crossing_m"] * 1000.0, "through": nt["through"], "ends_at_mm": None if nt["end_at_m"] is None else nt["end_at_m"] * 1000.0}
            out.setdefault(m["id"], {})[e["line"]] = {"q": nt["crossing_centre"], "n": nt["normal"], "e2": np.cross(nt["normal"], nt["run"]), "run": nt["run"], "f": f}
    return out


def _curved_through_a_skew():
    """A straight 60 x 140 timber along x, and a 140 x 60 timber curving at 3 m radius in the plane of the first's top, through it at 60 degrees from square."""
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    radius, length, sk = 3.0, 1.6, math.radians(60.0)
    t_mid, left = np.array([math.sin(sk), math.cos(sk), 0.0]), np.array([-math.cos(sk), math.sin(sk), 0.0])
    mid = np.array([1.0, 0.0, 0.06])
    centre = mid + radius * left
    phi = length / 2.0 / radius
    rot = np.array([[math.cos(-phi), -math.sin(-phi), 0.0], [math.sin(-phi), math.cos(-phi), 0.0], [0.0, 0.0, 1.0]])
    start, t0 = centre + rot @ (mid - centre), rot @ t_mid
    b = Member("B", "primary", 0.06, 0.14, arc_path(tuple(start), tuple(t0), tuple(centre - start), radius, length), family="rib")
    s = Structure("curved-skew", [a, b])
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": length / 2.0}]}]
    return s


def test_a_curved_timber_through_a_60_degree_skew_is_held_by_its_true_envelope_where_the_old_rule_fails():
    s = _curved_through_a_skew()
    mid = s.lines[1].path.station_at(0.8)
    assert np.allclose(mid.point, (1.0, 0.0, 0.06), atol=1e-6) and abs(float(np.dot(mid.tangent, (math.sin(math.radians(60)), math.cos(math.radians(60)), 0.0)))) > 0.99999
    old, _ = _go_together(s, GO_TOGETHER_M, _old_rule_cuts(s))
    assert max(old.values()) >= 1.0, old  # the slot sized at the crossing leaves the curved timber standing a millimetre or more outside it
    worst, sampled = _go_together(s, GO_TOGETHER_M)
    assert sampled > 100 and not worst, worst
    a = next(p for p in pieces.of(s) if p["id"] == "A")
    (f,) = [f for f in a["making"]["features"]["features"] if f["kind"] == "notch"]
    assert abs(f["skew_deg"]) > 59.0 and f["play_mm"] > pieces.PLAY_POOR_MM and f["at_m"] != f["crossing_at_m"]
    words = pieces.features_words(a)
    assert f"the other curves {f['play_mm']:.1f} mm through it, and the slot is cut to hold that" in words
    assert any(x["says"] == "costs" and "a poor fit (more than 2 mm, this tool's own figure)" in x["text"] for x in a["making"]["features"]["faults"])
    said = pieces.schedule_words(pieces.schedule(s, pieces.of(s), None))
    assert f"Costs: L.1 on A: B curves {f['play_mm']:.1f} mm through it, so a straight slot cut to hold it leaves up to that beside it" in said  # the designer sees it with the set


def test_a_stopped_housing_holds_the_other_timber_to_its_end():
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (1.0, -1.0, 0.07), (1.0, 0.012, 0.07))  # ends 12 mm past A's middle, inside its 60 mm width
    s = Structure("stopped", [a, b])
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": b.path.length}]}]
    worst, sampled = _go_together(s, GO_TOGETHER_M)
    assert sampled > 20 and not worst, worst
    a_piece = next(p for p in pieces.of(s) if p["id"] == "A")
    (f,) = [f for f in a_piece["making"]["features"]["features"] if f["kind"] == "notch"]
    assert not f["through"] and abs(abs(f["ends_at_mm"]) - 12.0) < 0.1 and abs(f["play_mm"]) < 0.01
    assert abs(f["slot_mm"] - 60.0) < 0.05 and sorted(round(x, 1) for x in f["stops_mm"]) == [18.0, 42.0], f  # from its end to A's near edge, and to the far one


HEDGESCREEN = Path(__file__).resolve().parents[1] / "work" / "finish-1" / "hedgescreen"


def a_hedgescreen_catalogue():
    return a_catalogue(fixings=[{"id": x, "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP} for x in ("eye-bolt-10", "eye-10")])


def a_hedgescreen_details():
    """The hardware the hedgescreen's notes are written against, made in the test (a clean copy of the repository has no book of details)."""
    rule = "made up for a test: four diameters to a side, seven to an end, five between bolts"
    return a_catalogue(bolts=[{"id": f"M{d}", "hole_mm": d + 1, "washer_mm": 3 * d, "edge_mm": 4 * d, "end_mm": 7 * d, "spacing_mm": 5 * d, "status": "guess", "source": rule} for d in (10, 12, 16)],
                       fixings=[{"id": "eye-bolt-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP},
                                {"id": "screw-eye-8", "what": "a screw eye", "hole_mm": 6, "through": False, "depth_mm": 60, "status": "guess", "source": MADE_UP}],
                       shoes=[{"id": "pin-shoe-16", "what": "a steel shoe on one pin", "holds": "pin", "holes": [{"hole_mm": 17, "count": 1, "through": True}], "status": "guess", "source": MADE_UP},
                              {"id": "flitch-shoe-12", "what": "a flitch plate", "holds": "stiff", "holes": [{"hole_mm": 13, "count": 4, "through": True}], "status": "guess", "source": MADE_UP}])


def _hedgescreen_copy(tmp, change=None):
    """A copy of the designer's finish-1 hedgescreen, its structure.json changed by `change(record)` where given, read back."""
    import shutil

    from bower import structure

    folder = Path(tmp) / HEDGESCREEN.name
    shutil.copytree(HEDGESCREEN, folder)
    if change is not None:
        record = json.loads((folder / "structure.json").read_text(encoding="utf-8"))
        change(record)
        (folder / "structure.json").write_text(json.dumps(record), encoding="utf-8")
    return folder, structure.read(folder, sound=False)


def _wide(name, start, end, width, depth):
    third = tuple((y - x) / 3.0 for x, y in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), (0.0, 0.0, 1.0))
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), (0.0, 0.0, 1.0))
    return Member(name, "primary", width, depth, BezierPath((a, b)), family="rib")


def _branch_on_a_post(count):
    """A 200 mm wide timber, and a 160 mm wide branch starting on top of it, face to face, leaving at 30 degrees, bolted with `count` M12."""
    a = _wide("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0), 0.2, 0.1)
    b = _wide("B", (1.0, 0.0, 0.1), (1.0 + 1.5 * math.cos(math.radians(30)), 1.5 * math.sin(math.radians(30)), 0.1), 0.16, 0.1)
    s = Structure("branch", [a, b])
    s.meetings = [{"id": "MT.1", "what": "bolted", "with": "M12", "count": count, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 0.0}]}]
    return s


def test_a_branch_bolted_by_its_end_has_its_bolts_where_the_two_face_each_other_held_to_the_catalogue_in_both():
    cat = a_catalogue(bolts=[{"id": "M12", "hole_mm": 13, "washer_mm": 36, "edge_mm": 30, "end_mm": 60, "spacing_mm": 50, "status": "guess", "source": MADE_UP},
                             {"id": "M8", "hole_mm": 9, "washer_mm": 24, "edge_mm": 20, "end_mm": 40, "spacing_mm": 35, "status": "guess", "source": MADE_UP}])
    s = _branch_on_a_post(2)
    lines = {m.id: m for m in s.lines}
    holes = pieces.bolt_holes(s, s.meetings[0], cat)
    assert holes["fits"] and len(holes["points"]) == 2
    for q in holes["points"]:
        for line in lines.values():  # inside both, seen along the bolt, and held to the catalogue's distances
            ss = np.linspace(0.0, line.path.length, 4001)
            pts = np.array([line.path.station_at(float(x)).point for x in ss])
            d = pts - q
            d -= np.outer(d @ holes["axis"], holes["axis"])
            k = int(np.argmin(np.linalg.norm(d, axis=1)))
            st = line.path.station_at(float(ss[k]))
            assert line.width / 2.0 - abs(float(np.dot(q - np.asarray(st.point), st.width_axis))) >= 0.030 - 1e-3
            assert min(ss[k], line.path.length - ss[k]) >= 0.060 - 1e-3
    assert np.linalg.norm(holes["points"][0] - holes["points"][1]) >= 0.050 - 1e-6
    for p in pieces.of(s, details=cat):
        assert all(0.0 <= f["at_m"] <= p["length_m"] for f in p["making"]["features"]["features"] if f["kind"] == "hole")
    s = _branch_on_a_post(8)
    a = next(p for p in pieces.of(s, details=cat) if p["id"] == "A")
    (no,) = [x for x in a["making"]["features"]["faults"] if x["for"] == "MT.1"]
    assert no["text"] == "MT.1: the two face each other over 334 mm of B from its end: room for 7 M12 at the catalogue's distances, not 8; would fit: 7 M12, or a facing stretch of 440 mm (a longer overlap), or 8 M8", no["text"]
    assert 440 == 60 + 7 * 50 + 30  # the end distance, seven spacings and an edge distance


def test_on_the_hedgescreen_no_bolt_hole_falls_past_a_branch_s_end_and_each_end_meeting_says_what_it_has_room_for():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    with tempfile.TemporaryDirectory() as tmp:
        _, s = _hedgescreen_copy(tmp)
        ps = pieces.of(s, details=a_hedgescreen_catalogue())
        for p in ps:
            assert all(0.0 <= f["at_m"] <= p["length_m"] for f in p["making"]["features"]["features"] if f["kind"] == "hole"), p["id"]
        b2 = next(p for p in ps if p["id"] == "B2")
        assert any(x["text"].startswith("MT.3: the two do not face each other at all, seen along the bolt: room for 0 M12 at the catalogue's distances, not 2") for x in b2["making"]["features"]["faults"])
        assert not any("-310" in x["text"] or "keep only -" in x["text"] for p in ps for x in p["making"]["features"]["faults"])


def test_a_span_s_hole_too_near_a_notch_is_a_no_naming_both_and_how_far_to_move():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return

    def s9_at_the_notch(record):
        for c in record["cables"]:
            if c["id"] == "S9":
                c["ends"][0]["at_m"] = 2.65
                c.pop("points_m", None)

    with tempfile.TemporaryDirectory() as tmp:
        _, s = _hedgescreen_copy(tmp, s9_at_the_notch)
        p2 = next(p for p in pieces.of(s, details=a_hedgescreen_catalogue()) if p["id"] == "P2")
        (no,) = [x for x in p2["making"]["features"]["faults"] if x["for"] == "S9" and x.get("with") == "MT.7"]
        assert no["says"] == "no" and re.match(r"P2: the hole for S9 at 2\.650 m is inside the notch for MT\.7 at 2\.651 m \(2\.\d+ to 2\.\d+ m\), where 44 mm is asked \(4 diameters, this tool's own figure\): move one \d+ mm along P2", no["text"]), no["text"]
        assert no["move_mm"] > 44  # out of the notch, and its edge distance past it


def test_two_notches_that_overlap_and_a_hole_at_an_end_are_noes():
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (1.0, -1.0, 0.07), (1.0, 1.0, 0.07))
    c = _straight_for_shop("C", (1.05, -1.0, 0.07), (1.05, 1.0, 0.07))
    s = Structure("two-notches", [a, b, c])
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]},
                  {"id": "L.2", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.05}, {"line": "C", "at_m": 1.0}]}]
    s.cables = [{"id": "C.1", "kind": "along", "line": "A", "from_m": 0.0, "to_m": 1.5, "side": "width+", "fixing": "eye-10"}]
    pa = next(p for p in pieces.of(s, details=a_hedgescreen_catalogue()) if p["id"] == "A")
    texts = [x["text"] for x in pa["making"]["features"]["faults"]]
    assert "A: the notch for L.1 at 1.000 m (0.970 to 1.030 m) and the notch for L.2 at 1.050 m (1.020 to 1.080 m) overlap by 10 mm: move one 10 mm along A" in texts, texts
    assert "A: the hole for C.1 at 0.000 m is 0 mm from its start, where 44 mm is asked (4 diameters, this tool's own figure): move it 44 mm in from the end" in texts, texts


def test_a_span_s_hole_runs_along_the_span_and_enters_by_the_face_it_leaves_from():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    with tempfile.TemporaryDirectory() as tmp:
        _, s = _hedgescreen_copy(tmp)
        s9 = next(c for c in s.cables if c["id"] == "S9")
        for p in pieces.of(s, details=a_hedgescreen_catalogue()):
            if p["id"] not in ("P2", "P3"):
                continue
            place = next(pl for pl in p["places"] if pl["line"] == p["id"])
            r = np.asarray(place["rotation"])
            (f,) = [f for f in p["making"]["features"]["features"] if f["for"] == "S9"]
            k = [e["line"] for e in s9["ends"]].index(p["id"])
            ends = [np.asarray(next(m for m in s.lines if m.id == e["line"]).path.station_at(e["at_m"]).point) for e in s9["ends"]]
            leaves = ends[1 - k] - ends[k]  # the record read back keeps no cable points: the span runs end to end
            axis = r @ np.asarray(f["axis"])
            assert float(np.dot(axis, -leaves / np.linalg.norm(leaves))) > 0.9999  # into the piece, against the span
            line = next(m for m in s.lines if m.id == p["id"])
            st = line.path.station_at(f["at_m"])
            normal = {"width+": st.width_axis, "width-": tuple(-x for x in st.width_axis), "depth+": st.depth_axis, "depth-": tuple(-x for x in st.depth_axis)}[f["face"]]
            assert abs(math.degrees(math.acos(float(np.dot(-axis, normal)))) - f["from_square_deg"]) < 0.1 and f["from_square_deg"] < 45.0
            assert "the face it is on" not in " ".join(f["not_stated"]) and f["depth_mm"] is not None
            assert f"degrees from square to it, along the span" in pieces.features_words(p)


def test_the_maker_s_verdict_is_a_check_at_the_table_with_a_no_for_what_does_not_fit_and_an_unknown_for_what_is_not_stated():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return

    def unstate(record):
        for m in record["meetings"]:
            if m["id"] == "MT.6":
                m.pop("cut_share")
        record["feet"][0].pop("detail")

    with tempfile.TemporaryDirectory() as tmp:
        folder, s = _hedgescreen_copy(tmp, unstate)
        cat = a_hedgescreen_catalogue() | {"shoes": {**a_hedgescreen_catalogue()["shoes"], "flitch-shoe-12": {"id": "flitch-shoe-12", "what": "a flitch", "holds": "stiff", "holes": [], "status": "guess", "source": MADE_UP}}}
        checks, notes, paint = making.send_check(s, None, folder, details=cat)
        assert making.send_check.asked and checks[0]["id"] == making.SEND and checks[0]["asks"] == "Could a maker make each piece from what is stated?" and paint == {}
        assert checks[0]["things"]["no"] >= 5 and checks[0]["things"]["fine"] == 0
        by = {(n["about"][0],): n for n in notes if n["about"]} | {tuple(n["about"]): n for n in notes}  # a meeting's echoed fact names its lines after it
        bolt = by["MT.3",]
        assert bolt["says"] == "no" and "2 M12 at the catalogue's distances want the two to face each other over 120 mm" in bolt["text"] and bolt["echoes"]["check"] == "timber.meet" and any("longer overlap" in m["words"] for m in bolt["moves"])
        clash = by["S10", "MT.8"]  # the span's hole 2 mm from a notch on P4: a commanded move of the span's end
        assert clash["says"] == "no" and clash["moves"][0]["command"].startswith(f"python -m bower.table restring {folder} S10 --from=P4@2.50")
        lap = by["MT.6",]
        assert lap["says"] == "unknown" and lap["moves"][0]["command"] == f"python -m bower.table join {folder} MT.6 B3@1.1063 B4@1.5704 --what=lap --cut=half"
        foot = by["P1.start.foot",]
        assert foot["says"] == "unknown" and [m["command"] for m in foot["moves"]] == [f"python -m bower.table foot {folder} P1.start.foot --shoe={sh}" for sh in ("flitch-shoe-12", "pin-shoe")]
        assert foot["moves"][0]["words"] == "Stand it on flitch-shoe-12: a flitch, holding stiff."
        assert by["MT.1",]["says"] == "unknown" and by["MT.1",]["kind"] == "binding_unstated"  # a bound joint not stated as made in the shop: what holds it is not stated
        assert making.send_check(s, None, folder, details=cat)[1] == notes and not making.send_check.asked  # kept between looks


def _restrung(record, command):
    """A restring offered by the maker's verdict, done to a record as the table would do it: its --from and --to."""
    words = command.split()
    cid = words[words.index("restring") + 2]
    cable = next(c for c in record["cables"] if c["id"] == cid)
    for w in words:
        if w.startswith("--side="):
            cable["side"] = w[len("--side="):]
        for key, field in (("--from=", 0), ("--to=", 1)):
            if w.startswith(key):
                value = w[len(key):]
                if cable["kind"] == "span":
                    line, at = value.split("@")
                    cable["ends"][field] = {"line": line, "at_m": float(at)}
                    cable.pop("points_m", None)
                else:
                    cable["from_m" if field == 0 else "to_m"] = float(value)
    return cid


def test_each_cable_s_offer_is_one_restring_and_passes_the_clash_check_it_answers():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder, s = _hedgescreen_copy(tmp)
        cat = a_hedgescreen_catalogue()
        notes = making.send_check(s, None, folder, details=cat)[1]
        firsts = [next((m for m in n["moves"] if "restring" in (m.get("command") or "")), None) for n in notes]  # a fixing in a notch's way is offered each way: the nearer first
        firsts = list({tuple(m.get("commands") or [m["command"]]): m for m in firsts if m}.values())  # one move shared by several cables' notes (moved together) is one offer
        commands = [c for m in firsts if m for c in (m.get("commands") or [m["command"]]) if "restring" in c]
        cids = [c.split()[c.split().index("restring") + 2] for c in commands]
        assert len(cids) == len(set(cids)) and {"B3.c1", "S10", "S11"} <= set(cids)  # one restring a cable, with both its ends where both move
        b3 = next(c for c in commands if " B3.c1 " in c)
        assert "--from=0.0440" in b3 and "--to=" in b3

        def all_restrung(record):
            for c in commands:
                _restrung(record, c)

        (Path(tmp) / "after").mkdir()
        folder2, s2 = _hedgescreen_copy(Path(tmp) / "after", all_restrung)
        after = making.send_check(s2, None, folder2, details=cat)[1]
        assert not [n["text"] for n in after if set(n["about"]) & set(cids) and n["says"] == "no"], [n["text"] for n in after if set(n["about"]) & set(cids)]


def test_a_hole_with_no_clear_place_in_its_cable_s_run_says_so():
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (0.08, 0.0, 0.0))
    s = Structure("short", [a])
    s.cables = [{"id": "C.1", "kind": "along", "line": "A", "from_m": 0.0, "to_m": None, "side": "width+", "fixing": "eye-10"}]
    notes = making.send_check(s, None, None, details=a_catalogue())[1]
    words = [m["words"] for n in notes if n["about"] == ["C.1"] for m in n["moves"]]
    assert any(w.startswith("No place along A within C.1's run clears its hole of every other feature and the ends") for w in words), words
    assert not any(m.get("command") for n in notes for m in n["moves"])


def test_every_note_says_who_it_waits_on():
    from test_assembly import a_book as a_standing_book, two_posts_and_a_beam

    from bower import assembly

    allowed = {"maker", "designer", "engineer", "site", "tool", None}  # as the rules name them; "tool": a gap of this tool's own, which no one else can answer
    s = _curved_through_a_skew()
    making_notes = making.check(s, a_book())[1]
    send_notes = making.send_check(s, None, None, details=a_catalogue())[1]
    order_notes = assembly.check(two_posts_and_a_beam(), a_standing_book(), most_mm=None)[1] + assembly.check(two_posts_and_a_beam(), None, most_mm=None)[1]
    for n in making_notes + send_notes + order_notes:
        assert "waits_on" in n and n["waits_on"] in allowed, n
        assert (n["waits_on"] is None) == (n["says"] == "fine"), n
    assert {n["waits_on"] for n in send_notes} == {"designer"}  # the poor fit and the lap's cut: both the table's to change
    assert {n["waits_on"] for n in order_notes if n["says"] != "fine" and n["kind"] not in ("lift_unknown", "arrives_sideways")} == {"designer", "engineer"}
    assert {n["waits_on"] for n in order_notes if n["kind"] == "arrives_sideways"} <= {"designer", "tool"}  # the tool's own gap, the designer's where a tried move cures it  # with no travel book, what lifts a piece waits on the site


def test_the_facing_stretch_is_a_plain_measure_the_meetings_check_can_call():
    s = _branch_on_a_post(2)
    metres, where = pieces.facing_stretch(s, s.meetings[0])
    assert abs(metres - 0.334) < 0.002 and where["end_line"] == "B" and where["from_end_m"][0] < 0.002 and len(where["middle_m"]) == 3
    cat = a_catalogue(bolts=[{"id": "M12", "hole_mm": 13, "washer_mm": 36, "edge_mm": 30, "end_mm": 60, "spacing_mm": 50, "status": "guess", "source": MADE_UP}])
    assert abs(pieces.bolt_holes(s, s.meetings[0], cat)["face_m"] - metres) < 1e-3
    run = Structure("run", [_straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0)), _straight_for_shop("B", (0.0, 0.0601, 0.0), (2.0, 0.0601, 0.0))])
    assert pieces.facing_stretch(run, {"joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]})[0] is None
    if HEDGESCREEN.exists():
        with tempfile.TemporaryDirectory() as tmp:
            folder, hs = _hedgescreen_copy(tmp)
            assert pieces.facing_stretch(hs, next(m for m in hs.meetings if m["id"] == "MT.3"))[0] == 0.0
            note = next(n for n in making.send_check(hs, None, folder, details=a_hedgescreen_catalogue())[1] if n["about"][:1] == ["MT.3"])
            assert note["moves"][-1]["words"].endswith("The meetings check offers the move: run B2's end on past P3 and lap it, flush on one layer.")


def _five_ties(fixing=None, extra=()):
    """A change to the hedgescreen that ties each post at 2.4 m to a wall 0.5 m behind it, written by hand as the table's tie move would."""
    from bower import structure

    hs = structure.read(HEDGESCREEN, sound=False)
    points = {m.id: m.path.station_at(2.4).point for m in hs.lines if m.id.startswith("P")}

    def change(record):
        record["ties"] = [{"id": f"T{k}", "line": f"P{k}", "at_m": 2.4, "to": "wall", "point": [points[f"P{k}"][0], points[f"P{k}"][1] + 0.5, points[f"P{k}"][2]], "holds": "pin"} | ({"fixing": fixing} if fixing else {})
                          for k in range(1, 6)] + list(extra)
    return change


def test_a_tie_is_a_feature_of_its_piece_counted_in_the_schedule_and_the_site_s_to_say():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder, s = _hedgescreen_copy(tmp, _five_ties())
        assert len(pieces.ties_of(s)) == 5
        cat = a_hedgescreen_catalogue()
        ps = pieces.of(s, details=cat)
        p4 = next(p for p in ps if p["id"] == "P4")
        (tie,) = [f for f in p4["making"]["features"]["features"] if f["kind"] == "tie"]
        place = next(pl for pl in p4["places"] if pl["line"] == "P4")
        r = np.asarray(place["rotation"])
        line = next(m for m in s.lines if m.id == "P4")
        st = line.path.station_at(2.4)
        want = np.asarray(pieces.ties_of(s)[3]["point"]) - np.asarray(st.point)
        assert float(np.dot(r @ np.asarray(tie["axis"]), want / np.linalg.norm(want))) > 0.99999  # from the timber toward the block's point
        assert tie["to"] == "wall" and tie["face"] in ("width+", "width-", "depth+", "depth-") and 0.0 <= tie["from_square_deg"] < 45.0
        assert 400.0 < tie["length_mm"] < 500.0  # 0.5 m to the block's point, less the timber from its middle to the face
        assert any(x.startswith("T4 at 2.40 m: the fixing's make") for x in p4["making"]["features"]["not_here"])
        assert "tie T4 to wall (pin), leaving by its" in pieces.features_words(p4)
        sc = pieces.schedule(s, ps, folder, cat)
        assert sc["totals"]["ties"]["count"] == 5 and sc["totals"]["ties"]["to"] == ["wall"] and sc["unknown"]["tie whose fixing is not stated"] == [f"T{k}" for k in range(1, 6)]
        assert re.search(r"Ties: 5 to wall, \d\.\d\d m from the timber to the block all told\.", pieces.schedule_words(sc))
        notes = making.send_check(s, None, folder, details=cat)[1]
        site = [n for n in notes if n["waits_on"] == "site"]  # one note a tie
        assert [n["about"] for n in site] == [[f"T{k}"] for k in range(1, 6)] and site[0]["text"] == "Whether T1 may be fixed to wall, and whether it can take it, is the site's to say."
    with tempfile.TemporaryDirectory() as tmp:  # with its fixing stated, the hole has its size; a tie inside a notch is a no like any hole
        inside = {"id": "T6", "line": "P2", "at_m": 2.65, "to": "wall", "point": [-1.8, 0.8, 2.6], "holds": "pin", "fixing": "eye-bolt-10"}
        folder, s = _hedgescreen_copy(tmp, _five_ties("eye-bolt-10", [inside]))
        ps = pieces.of(s, details=a_hedgescreen_catalogue())
        p4 = next(p for p in ps if p["id"] == "P4")
        (tie,) = [f for f in p4["making"]["features"]["features"] if f["kind"] == "tie"]
        assert tie["diameter_mm"] == 11 and tie["goes_through"] and not tie["not_stated"] and tie["depth_mm"] > 0
        p2 = next(p for p in ps if p["id"] == "P2")
        assert any(x.get("clash") and x["for"] == "T6" and x["with"] == "MT.7" for x in p2["making"]["features"]["faults"])
        sc = pieces.schedule(s, ps, folder, a_hedgescreen_catalogue())
        assert {h["id"]: h["count"] for h in sc["hardware"]}["eye-bolt-10"] >= 6 and "tie whose fixing is not stated" not in sc["unknown"]


def _out_of_plane():
    """A 2 m timber whose centre line leaves its plane: it leaves its start bending one way and comes into its end bending the other."""
    a = Anchor((0.0, 0.0, 0.0), (-0.3, -0.3, 0.0), (0.3, 0.3, 0.0), (0.0, 0.0, 1.0))
    b = Anchor((2.0, 0.0, 0.0), (1.7, 0.0, 0.3), (2.3, 0.0, -0.3), (0.0, 0.0, 1.0))
    return Member("Q", "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")


def test_a_bed_set_out_lays_back_onto_the_centre_line_and_says_how_far_a_curve_out_of_its_plane_differs():
    s = _curved_through_a_skew()
    b = s.lines[1]
    pl = making.plan(b, a_book())
    origin, rot = np.asarray(pl["frame"]["origin_m"]), np.array([pl["frame"][k] for k in ("x", "y", "z")])
    (way,) = [w for w in pl["set_out"]["ways"] if w["bent_in"] == "depth"]
    assert way["off_bed_mm"] <= 0.1 and "says" not in way and abs(way["chord_mm"] - 1581.1) < 0.2 and way["rise_mm"] < -100.0
    for at, (x, y), (ix, iy) in zip(way["at_m"], way["centre_mm"], way["inner_mm"]):
        local = (x * np.asarray(way["bed_x"]) + y * np.asarray(way["bed_y"])) / 1000.0
        site = rot.T @ local + origin
        assert np.linalg.norm(site - np.asarray(b.path.station_at(at).point)) * 1000.0 <= 0.1, at  # back on the centre line
        assert abs(math.hypot(ix - x, iy - y) - 70.0) < 0.05  # the inner face half the depth off it
    assert pl["set_out"]["not"] == {"words": "as drawn, with no springback allowance, no overbend and no trim: the book has no figures for them, and they are the maker's to give", "waits_on": "maker"}
    q = _out_of_plane()
    pq = making.plan(q, a_book())
    assert not pq["form"]["flat"]
    origin, rot = np.asarray(pq["frame"]["origin_m"]), np.array([pq["frame"][k] for k in ("x", "y", "z")])
    assert [w["bent_in"] for w in pq["set_out"]["ways"]] == ["depth", "width"]  # set out each way whether or not the book allows a stack
    for w in pq["set_out"]["ways"]:
        normal = rot.T @ np.cross(w["bed_x"], w["bed_y"])
        true_off = max(abs(float(np.dot(np.asarray(q.path.station_at(at).point) - np.asarray(q.path.station_at(0.0).point), normal))) for at in w["at_m"]) * 1000.0
        assert w["off_bed_mm"] > 1.0 and abs(w["off_bed_mm"] - true_off) < 0.05 and w["says"].startswith(f"The true curve stands up to {w['off_bed_mm']:.1f} mm off this bed")
    assert any("set out for its depth bend:" in x for x in making.plan_words(pq))


def _straight_for_shop(name, start, end):
    third = tuple((y - x) / 3.0 for x, y in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), (0.0, 0.0, 1.0))
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), (0.0, 0.0, 1.0))
    return Member(name, "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")


def test_a_set_of_several_lamella_thicknesses_says_why():
    from test_structure import small

    _, said = _verdict(small(), None, a_book())
    assert "2 different lamella thicknesses: the book names no stock sizes, so each depth is divided evenly; a line that stocks a few sizes would re-cut these." in said

def _read_glb(data: bytes) -> dict:
    """A reader of our own: the header, both chunks' lengths, and each mesh's triangles from its index accessor's count."""
    import struct

    magic, version, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2 and length == len(data)
    jlen, jtype = struct.unpack_from("<I4s", data, 12)
    assert jtype == b"JSON" and jlen % 4 == 0
    doc = json.loads(data[20:20 + jlen].decode("utf-8"))
    at = 20 + jlen
    blen, btype = struct.unpack_from("<I4s", data, at)
    assert btype == b"BIN" + bytes(1) and at + 8 + blen == len(data) and blen == doc["buffers"][0]["byteLength"]
    for v in doc["bufferViews"]:
        assert v["byteOffset"] % 4 == 0 and v["byteOffset"] + v["byteLength"] <= blen
    out = {}
    for node in doc["nodes"]:
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        pos, idx = doc["accessors"][prim["attributes"]["POSITION"]], doc["accessors"][prim["indices"]]
        assert doc["bufferViews"][pos["bufferView"]]["byteLength"] == pos["count"] * 12
        assert doc["bufferViews"][idx["bufferView"]]["byteLength"] == idx["count"] * 4 and idx["count"] % 3 == 0
        out[node["name"]] = idx["count"] // 3
    assert "not cut from the timber" in doc["extras"]["cuts"]
    return out


def _model_of(s, details):
    from bower import model

    return model.bodies(s, details)


def test_the_model_s_timbers_are_closed_solids_of_the_schedule_s_volume_holding_their_centre_lines():
    from bower import model, structure

    tries = [_curved_through_a_skew()]
    if HEDGESCREEN.exists():
        tries.append(structure.read(HEDGESCREEN, sound=False))
    for s in tries:
        cat = a_hedgescreen_catalogue()
        record = model.as_json(_model_of(s, cat))
        rows = {line: (p["section_mm"], p["length_m"]) for p in pieces.of(s, details=cat) for line in p["copies"]}
        lines = {m.id: m for m in s.lines}
        timbers = [b for b in record["bodies"] if b["kind"] == "timber"]
        assert sorted(b["id"] for b in timbers) == sorted(lines)
        for b in timbers:
            pts = np.asarray(b["positions"]).reshape(-1, 3)
            tris = np.asarray(b["indices"]).reshape(-1, 3)
            edges = {}
            for a, c, d in tris:
                for e in ((a, c), (c, d), (d, a)):
                    k = tuple(sorted(int(x) for x in e))
                    edges[k] = edges.get(k, 0) + 1
            assert set(edges.values()) == {2}, f"{b['id']} is not closed"
            (w, d), length = rows[b["id"]]
            want = w * d / 1e6 * length
            got = model._volume(pts, tris)
            assert abs(got - want) <= 0.01 * want, f"{b['id']}: {got:.5f} m3 against {want:.5f}"
            lo, hi = pts.min(axis=0) - 1e-4, pts.max(axis=0) + 1e-4
            path = lines[b["id"]].path
            for k in range(21):
                q = np.asarray(path.station_at(path.length * k / 20).point)
                assert np.all(q >= lo) and np.all(q <= hi)
        kinds = {b["kind"] for b in record["bodies"]}
        assert "notch" in kinds and all(b["color"] == model.COLOURS[b["kind"]] for b in record["bodies"])
        notches = [b for b in record["bodies"] if b["kind"] == "notch"]
        assert len({b["of"] for b in notches}) >= 2  # both halves of a lap are seen


def test_the_model_s_glb_reads_back_to_the_json_s_triangles_and_both_are_the_same_each_time():
    from bower import model, structure

    s = structure.read(HEDGESCREEN, sound=False) if HEDGESCREEN.exists() else _curved_through_a_skew()
    cat = a_hedgescreen_catalogue()
    with tempfile.TemporaryDirectory() as tmp:
        written = []
        for k in range(2):
            model.write(s, Path(tmp) / f"m{k}.glb", cat)
            model.write(s, Path(tmp) / f"m{k}.json", cat)
            written.append(((Path(tmp) / f"m{k}.glb").read_bytes(), (Path(tmp) / f"m{k}.json").read_bytes()))
    assert written[0] == written[1]
    glb, text = written[0]
    record = json.loads(text)
    assert record["schema"] == "bower.model/1" and record["units"] == "m" and record["frame"] == "site"
    from_json = {b["id"]: len(b["indices"]) // 3 for b in record["bodies"]}
    assert len(from_json) == len(record["bodies"])  # ids are unique
    assert _read_glb(glb) == from_json
    for b in record["bodies"]:
        assert all(round(x, 4) == x for x in b["positions"])


def test_one_fact_one_note_a_cable_once_and_a_meeting_s_fact_marked_as_the_meetings_check_s():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    from bower import meetings

    with tempfile.TemporaryDirectory() as tmp:
        folder, s = _hedgescreen_copy(tmp)
        _, notes = making._send(s, folder, a_hedgescreen_details())
        _, theirs, _ = meetings.check(s)
    cable_ids = {c["id"] for c in s.cables}
    named = [c for n in notes for c in n["about"] if c in cable_ids and n.get("kind") != "drilled"]
    assert named and len(named) == len(set(named))  # one note a cable for its fixings (a hole drilled skew in a timber is a fact of that hole, about the cable and the timber)
    (p3,) = [n for n in notes if "P3.c1" in n["about"]]
    assert p3["kind"] == "cable_in_way" and p3["about"] == ["P3.c1"] and len(p3["figures"]["together"]) > 1  # its own note, the offer shared with every other cable whose only trouble that is
    (mine,) = [c for c in p3["moves"][0]["commands"] if " P3.c1 " in c]
    assert len(p3["moves"]) == 1 and mine.count("restring") == 1 and "--from=0.0440" in mine
    (p1,) = [n for n in notes if "P1.c1" in n["about"]]
    assert p1["decision"]["want"] == "covP1" and "it breaks covP1, which asks at least 3.05 m" in p1["moves"][0]["words"]  # 3.01 m, where covP1 wants 3.05 m: offered alone, saying what it breaks
    assert all(m.get("command") or "not offered" in m["words"] for n in notes if n["about"][:1] and n["about"][0] in cable_ids for m in n["moves"] if m["do"] == "restring")  # a restring is offered, or it says why not
    echoes = [n for n in notes if n.get("echo_of")]
    assert {n["about"][0] for n in echoes} == {"MT.2", "MT.3", "MT.4", "MT.5"}
    owned = {tuple(n["about"]) for n in theirs if n["says"] == "no"}
    for n in echoes:
        assert n["echo_of"] == meetings.CHECK and tuple(n["about"]) in owned


def test_every_open_note_names_its_kind_of_trouble_in_a_few_plain_words():
    from bower import assembly
    from test_assembly import a_book as a_standing_book

    tries = []
    with tempfile.TemporaryDirectory() as tmp:
        if HEDGESCREEN.exists():
            folder, s = _hedgescreen_copy(tmp)
            tries += making._send(s, folder, a_hedgescreen_details())[1]
            tries += making._send(s, folder, None)[1]
            tries += assembly.check(s, a_standing_book(), folder, most_mm=None)[1] + assembly.check(s, None, folder, most_mm=None)[1]
        tries += making.check(Structure("out-of-plane", [_out_of_plane()]), a_book())[1]
    open_ = [n for n in tries if n["says"] in ("no", "costs", "unknown") and not n.get("measure")]
    assert open_
    kinds = {}
    for n in open_:
        short = n.get("short")
        assert short, n["text"]
        assert len(short.split()) <= 8 and not re.search(r"\d", short) and not re.search(r"\b[A-Z]+\d|\bMT\.", short), short
        kinds.setdefault((n["check"], short), []).append(n)
    assert not HEDGESCREEN.exists() or any(len(v) > 1 for v in kinds.values())  # the same words for each note of a kind; only the trial screen, where it is on this machine, has two notes of one kind


def test_a_hole_that_runs_beside_a_notch_s_floor_deep_enough_is_clear_of_it():
    notch = {"kind": "notch", "for": "L.1", "at_m": 1.0, "length_mm": 100.0, "normal": [0.0, 0.0, 1.0], "bottom_centre_mm": [1000.0, 0.0, 60.0]}
    beside = {"kind": "hole", "for": "c1", "at_m": 1.0, "centre_mm": [1000.0, 0.0, 0.0], "axis": [0.0, 1.0, 0.0], "diameter_mm": 11, "fixing": "eye-10"}
    into = dict(beside, axis=[0.0, 0.0, 1.0])
    shallow = dict(notch, bottom_centre_mm=[1000.0, 0.0, 30.0])
    cat = a_hedgescreen_catalogue()
    assert not pieces.clashes("A", 3.0, [notch, beside], cat)
    assert pieces.clashes("A", 3.0, [notch, into], cat)[0]["short"] == "a hole inside a notch"
    assert pieces.clashes("A", 3.0, [shallow, beside], cat)  # 30 mm under the floor, less a 5.5 mm radius, is short of 44


def test_a_cable_end_moved_far_for_a_hole_is_said_to_be_a_design_change_and_how_much_shorter():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder, s = _hedgescreen_copy(tmp)
        _, notes = making._send(s, folder, a_hedgescreen_details())
    (p2,) = [n for n in notes if n["about"][:1] == ["P2.c1"]]
    words = p2["moves"][0]["words"]
    assert "P2.c1 would run 2.41 m, 0.39 m shorter" in words
    assert "more than 100 mm (this tool's own figure)" in words and "no other face of the timber clears nearer" in words
    (p1,) = [n for n in notes if n["about"][:1] == ["P1.c1"]]
    assert "P1.c1 would run 3.01 m, 0.09 m shorter" in p1["moves"][0]["words"] and "100 mm" not in p1["moves"][0]["words"]


def test_the_model_s_cover_runs_as_far_as_the_plants_voice_says_each_year():
    if not HEDGESCREEN.exists():
        print("    passed over: no finish-1/hedgescreen on this machine")
        return
    from bower import model

    with tempfile.TemporaryDirectory() as tmp:
        folder, s = _hedgescreen_copy(tmp)
        import shutil
        shutil.copy(HEDGESCREEN / "voice.plants.json", folder / "voice.plants.json")
        cover = json.loads((folder / "voice.plants.json").read_text(encoding="utf-8"))
        bs = model.bodies(s, a_hedgescreen_catalogue(), found={}, cover=cover)
    figures = {n["about"][0]: n["figures"] for n in cover["notes"] if n["check"] == "plants.cover" and n["figures"].get("by_phase")}
    covers = [b for b in bs if b["kind"] == "cover"]
    assert covers and [y["id"] for y in bs.years] == ["y1", "y3", "y5", "y10"] and all("covered_m" in y for y in bs.years)
    for b in covers:
        pts = np.asarray(b["positions"]).reshape(-1, model.COVER_SIDES, 3).mean(axis=1)
        run = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
        f = figures[b["of"]]
        want = min(float(f["by_phase"][b["year"]][b["pace"] + "_m"]), sum(abs(float(leg["to_m"]) - float(leg["from_m"])) for leg in f["route"]))
        assert abs(run - want) <= 0.010, (b["id"], run, want)
    for y in bs.years:
        assert abs(y["covered_m"] - sum(b["length_m"] for b in covers if b["year"] == y["id"] and b["pace"] == "slow")) < 0.002


def test_a_body_taken_away_at_a_year_is_not_in_the_model_seen_that_year_and_a_design_without_phases_has_no_years():
    if HEDGESCREEN.exists():
        from bower import model

        def life(record):
            record["lines"] = {"B5": {"phases": {"from": None, "until": "y5"}}}

        with tempfile.TemporaryDirectory() as tmp:
            folder, s = _hedgescreen_copy(tmp, life)
            record = model.as_json(model.bodies(s, a_hedgescreen_catalogue(), found={}, cover={}))
        b5 = [b for b in record["bodies"] if b["id"] == "B5" or b.get("of") == "B5"]
        assert b5 and all(b["until"] == "y5" for b in b5)
        assert not any(b["id"] == "B5" or b.get("of") == "B5" for b in model.at_year(record, "y5"))
        assert any(b["id"] == "B5" for b in model.at_year(record, "y3"))
        assert {b["year"] for b in record["bodies"] if b["kind"] == "plant"} == {"y1", "y3", "y5", "y10"} and "no cover is drawn" in record["extras"]["cover"]
    from bower import model

    record = model.as_json(model.bodies(_curved_through_a_skew()))
    assert "years" not in record and not any("year" in b for b in record["bodies"])


def _narrow_branch_lapped(width=0.06):
    """An 80 x 110 timber along x and a narrower branch lapped over it at 45 degrees, stated with two M12, which a catalogue's edge distance cannot fit across the branch."""
    a = replace(_straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0)), width=0.08, depth=0.11)
    d = np.array([math.cos(math.radians(45.0)), math.sin(math.radians(45.0)), 0.0])
    mid = np.array([1.0, 0.0, 0.06])
    b = replace(_straight_for_shop("B", tuple(mid - 0.5 * d), tuple(mid + 0.5 * d)), width=width, depth=0.08)
    s = Structure("narrow-lap", [a, b])
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "with": "M12", "count": 2, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 0.5}]}]
    return s


def _narrow_catalogue():
    return a_catalogue(bolts=[{"id": "M12", "hole_mm": 13, "washer_mm": 36, "edge_mm": 48, "end_mm": 84, "spacing_mm": 60, "status": "guess", "source": MADE_UP},
                              {"id": "M6", "hole_mm": 7, "washer_mm": 18, "edge_mm": 24, "end_mm": 42, "spacing_mm": 30, "status": "guess", "source": MADE_UP}])


def test_a_bolt_too_wide_for_a_narrow_branch_says_so_across_it_and_offers_what_fits_tried():
    s, cat = _narrow_branch_lapped(), _narrow_catalogue()
    holes = pieces.bolt_holes(s, s.meetings[0], cat)
    x = holes["would"]["across"]
    assert holes["fits"] is False and holes["would"]["face_mm"] is None  # no longer stretch makes room across
    assert x["line"] == "B" and x["band_mm"] == 60 and x["has_mm"] == 30 and x["wants_mm"] == 48
    assert [n["line"] for n in x["narrow"]] == ["B", "A"]  # the 80 mm timber has 40 each side, short of 48 too
    (fault,) = [f for f in pieces.machine_features(s, s.lines[1], details=cat)["faults"] if f["for"] == "L.1"]
    assert fault["text"].startswith("L.1: B is 60 mm across, seen along the bolt: an M12 wants 48 mm of wood from its middle to each side (the catalogue's) and has 30, however long the two face each other; would fit, tried: 2 M6".replace("B is 60 mm across,", "B is 60 mm across (and A 80 mm),"))
    assert fault["short"] == "a timber too narrow for its bolts"
    sizes = {w["line"]: w["section_mm"] for w in x["widen"]}
    wider = Structure("narrow-lap", [replace(m, width=sizes[m.id][0] / 1000.0, depth=sizes[m.id][1] / 1000.0) if m.id in sizes else m for m in s.lines])
    wider.meetings = s.meetings
    assert pieces.bolt_holes(wider, wider.meetings[0], cat)["fits"] is True  # the wider branch offered does take them
    small = dict(s.meetings[0], **{"with": "M6"})
    assert pieces.bolt_holes(s, small, cat)["fits"] is True
    _, notes = making._send(s, None, cat)
    (no,) = [n for n in notes if n["about"][:1] == ["L.1"] and n["says"] == "no"]
    assert any((m.get("commands") or [m.get("command")]) == [f"python -m bower.table reshape narrow-lap {w['line']} --section={w['section_mm'][0]:g}x{w['section_mm'][1]:g}" for w in x["widen"]] for m in no["moves"])  # each taken in turn
    (ask,) = [n for n in notes if n["about"] == ["L.1"] and n["says"] == "unknown"]
    assert ask["waits_on"] == "engineer" and "the catalogue says nothing of how many bolts a notched lap needs" in ask["text"]


def test_a_narrow_bolt_no_whose_would_count_is_none_means_no_count_of_that_bolt_fits_across_the_timber():
    """The promise the meetings check leans on (it asks no fewer of that bolt on the strength of it): figures.would.count None on a narrow no means no count of that bolt fits."""
    s, cat = _narrow_branch_lapped(), _narrow_catalogue()
    _, notes = making._send(s, None, cat)
    (no,) = [n for n in notes if n["about"][:1] == ["L.1"] and n["says"] == "no" and n["short"] == pieces.SHORT["narrow"]]
    assert no["figures"]["would"]["count"] is None
    assert not [k for k in range(1, s.meetings[0]["count"] + 5) if pieces.bolt_holes(s, dict(s.meetings[0], count=k), cat)["fits"]]  # one, two, ... six: none fits


def test_a_laminate_note_opens_on_the_way_that_fails_with_its_figure_and_limit():
    """Third designer's trial [28]: "[no] In its depth (140 mm) it bends to a radius of 1.91 m" hid that the width (60 mm) was what failed, at 0.62 m. The note's first sentence
    and its short name the way that fails, with its radius and the book's limit; the way that only costs comes after; `failing` lists the ways as a field, worst first."""
    a = Anchor((0.0, 0.0, 0.0), (0.0, 0.0, -0.5), (0.0, 0.0, 1.2), (1.0, 0.0, 0.0))
    b = Anchor((0.8, 0.6, 1.6), (0.3, 0.6, 1.4), (1.3, 0.6, 1.8), (0.0, 0.0, 1.0))
    s = Structure("two-ways", [Member("R", "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")])
    book = a_book()
    found = making.laminate(s.lines[0], book)
    assert (found["says"], found["deep"]["says"], found["wide"]["says"]) == ("no", "costs", "no")  # the case: its depth costs, its width fails
    _, notes, _ = making.check(s, book)
    (note,) = [n for n in notes if n["check"] == making.LAMINATE]
    least = math.ceil((book.value("bend.least_ratio") * book.value("lamella.thinnest_mm") / 1000.0 + 0.03) * 100.0 - 1e-6) / 100.0
    first = note["text"].split(". ")[0]
    assert first.startswith(f"In its width (60 mm) it bends to a radius of {found['wide']['radius_m']:.2f} m") and f"no rule in the book allows tighter than {least:.2f} m" in first, first
    assert note["text"].index("In its depth") > note["text"].index("In its width")
    assert note["short"] == "a rib's width bent tighter than layers allow" and note["kind"] == "too_tight"
    assert note["figures"]["failing"] == ["width", "depth"]
    assert making.laminate_short({"says": "costs", "deep": {"says": "costs"}, "wide": {"says": "costs"}}) == "a rib bent costly tight, both ways"
    assert all(len(w.split()) <= 8 for w in making.LAMINATE_SHORT.values())


def test_a_cost_accepted_on_a_laminate_note_stands_when_only_its_words_change_and_lapses_when_a_figure_it_names_moves():
    """A laminate cost is accepted by the figures its note names (figures_said: each way's radius, where it is tightest, glue lines, lamellae, the boards it needs), never by its
    sentence: the same timber with its note reworded keeps the yes; a radius that moves asks again. Each figure named is a plain number in its figures, the limit the fine rule's."""
    from bower import table

    a = Anchor((0.0, 0.0, 0.0), (0.0, 0.0, -0.5), (0.0, 0.0, 0.8), (1.0, 0.0, 0.0))
    b = Anchor((0.8, 0.2, 1.6), (0.3, 0.2, 1.4), (1.3, 0.2, 1.8), (0.0, 0.0, 1.0))
    s = Structure("costs", [Member("R", "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")])
    _, notes, _ = making.check(s, a_book())
    (note,) = [n for n in notes if n["check"] == making.LAMINATE]
    assert note["says"] == "costs"
    said = note["figures_said"]
    assert {"radius_deep_m", "radius_wide_m", "tightest_at_m", "lamellae", "lamella_mm", "layer_mm"} <= set(said), sorted(said)
    _figures_said_hold(note)
    assert all("bend.fine_ratio" in said[k]["words"] for k in ("radius_deep_m", "radius_wide_m"))
    assert "glued face to face, and boards that thick bend without cost to" in note["text"]
    entry = {"note": table._key_dict(note), "says": "costs", "words": "In its depth it bends.", "figures": ["9.99 m"], "said": {k: d["value"] for k, d in table._said_figures(note).items()}, "by": "agent"}
    reworded = dict(note, text="Said another way entirely, with 1.23 m and 4 mm in it.")
    table._accepted_marks([entry], [reworded])
    assert reworded.get("accepted") and not reworded.get("accepted_lapsed"), reworded.get("accepted_lapsed")
    moved = json.loads(json.dumps(note))
    moved["figures"]["radius_deep_m"] = round(moved["figures"]["radius_deep_m"] + 0.2, 4)
    table._accepted_marks([entry], [moved])
    assert moved.get("accepted_lapsed") and not moved.get("accepted")


def test_a_bend_no_rule_allows_is_offered_the_least_easing_that_lets_it_be_laminated_as_a_command_tried():
    """Third designer's trial [33][35][40]: "Ease R2's bend ... to 0.82 m or more" came as words, and the designer eased by trial and error. Where no curve the line's own
    boards take is found, the least easing that lets it be laminated at all is offered as a reshape command: its ends kept, made on a copy, the no gone and no new no
    of the maker's on that line; the words say how far the furthest point moves and the margin past the limit."""
    if not making.has_scipy():
        print("    passed over: this Python has no scipy, so no easing is searched")
        return
    a = Anchor((0.0, 0.0, 0.0), (0.0, 0.0, -0.5), (0.0, 0.0, 1.2), (1.0, 0.0, 0.0))
    b = Anchor((0.8, 0.6, 1.6), (0.3, 0.6, 1.4), (1.3, 0.6, 1.8), (0.0, 0.0, 1.0))
    line = Member("R", "primary", 0.06, 0.14, BezierPath((a, b)), family="rib")
    book = a_book()
    _, notes, _ = making.check(Structure("two-ways", [line]), book)
    (note,) = [n for n in notes if n["check"] == making.LAMINATE]
    eased = [m for m in note["moves"] if m.get("do") == "ease" and m.get("command")]
    assert eased, (note["text"], note["moves"])
    move = eased[0]
    assert move["command"].startswith("python -m bower.table reshape two-ways R --anchors='[[")
    anchors = json.loads(move["command"].split("--anchors=", 1)[1].strip("'"))  # the printed command, read back
    assert anchors[0][0] == list(a.co) and anchors[-1][0] == list(b.co)  # its ends kept
    then = making.laminate(making._reshaped(line, move, book), book)
    assert all(then[w]["says"] != "no" for w, *_ in making.WAYS), then
    assert "moves at most" in move["words"] and "this tool's own margin" in move["words"]
    if "so it can be laminated at all" in move["words"]:
        assert not making._line_noes(making._reshaped(line, move, book), book) - making._line_noes(line, book)


def _bolted_near_an_end(past=0.04):
    """A 100 x 140 timber along x, and another across it on top, ending `past` metres beyond the first's centre line: bolted there with one M12, which asks 84 mm to an end."""
    a = replace(_straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0)), width=0.1)
    b = replace(_straight_for_shop("B", (1.0, -1.0, 0.14), (1.0, past, 0.14)), width=0.1)
    s = Structure("near-an-end", [a, b])
    s.meetings = [{"id": "M.1", "what": "bolted", "with": "M12", "count": 1, "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]}]
    return s


def test_a_bolt_too_near_an_end_names_that_end_and_its_figures_and_offers_the_run_on_that_cures_it_tried():
    """Third designer's trial [57]: "the two face each other over 153 mm: room for 0 M12 ..., would fit: a facing stretch of 96 mm" hid the real cause, the bolt too near R4's
    end. The no names the distance that fails (the end distance, of which timber's end, what it has and what the catalogue asks), as fields, and the run-on that cures it is
    offered as a command, tried on a copy: as printed, it makes the bolt fit."""
    from bower import meetings

    s, cat = _bolted_near_an_end(), _narrow_catalogue()
    holes = pieces.bolt_holes(s, s.meetings[0], cat)
    assert holes["fits"] is False and holes["would"]["face_mm"] is None  # a longer facing stretch is not what is short
    fl = holes["fails"]
    assert (fl["distance"], fl["line"], fl["end"], fl["figure"], fl["wants_mm"]) == ("end", "B", "end", "end_mm", 84.0) and 38 <= fl["has_mm"] <= 42, fl
    ext = holes["would"]["extend"]
    assert ext["line"] == "B" and ext["end"] == "end" and ext["by_mm"] >= 84 - fl["has_mm"], ext
    (fault,) = [f for f in pieces.machine_features(s, s.lines[1], details=cat)["faults"] if f["for"] == "M.1"]
    assert fault["short"] == "a bolt too near a timber's end" and fault["fails"] == fl
    assert fault["text"].startswith(f"M.1: the best place for its M12 is {fl['has_mm']} mm from B's end, where the catalogue asks 84 mm to an end for an M12 (end_mm). Across, the wood is there"), fault["text"]
    assert f"Run B on {ext['by_mm']} mm at its end and 1 M12 fits" in fault["text"]
    _, notes = making._send(s, None, cat)
    (no,) = [n for n in notes if n["about"][:1] == ["M.1"] and n.get("kind") == "bolt_end"]
    assert no["figures"]["fails"] == fl
    (move,) = [m for m in no["moves"] if m.get("do") == "extend"]
    assert move["command"].endswith(f" extend near-an-end B --end={ext['by_mm'] / 1000.0:.3f}"), move
    by = float(move["command"].rsplit("=", 1)[1])  # the printed figure, typed back in
    s2, _, fallen = meetings._extended(s, "B", False, by)
    assert not fallen and pieces.bolt_holes(s2, s2.meetings[0], cat)["fits"] is True
    assert not [n for n in making._send(s2, None, cat)[1] if "M.1" in n["about"] and n["says"] == "no"]
    _, first = making._send(s, None, cat, cures=False)  # the first pass says the figure, offers nothing untried
    (no1,) = [n for n in first if n["about"][:1] == ["M.1"] and n.get("kind") == "bolt_end"]
    assert not [m for m in no1["moves"] if m.get("do") == "extend"] and "whether that makes another no is tried" in no1["text"]
    assert no1.get(making.CURES_KEY) == making.CURES_NOT_YET


def _anchored_catalogue(**more):
    return a_catalogue(anchors=[{"id": "wall-plate-12", "what": "a steel plate to the wall, two coach screws into the timber", "holes": [{"hole_mm": 9, "count": 2, "through": False, "depth_mm": 80}], "status": "guess", "source": MADE_UP}],
                       hangers=[{"id": "hook-150", "what": "a forged hook and plate", "holds_kg": 150, "holes": [{"hole_mm": 11, "count": 1, "through": True}], "status": "guess", "source": MADE_UP}], **more)


def _tied_to_a_wall(fixing=None):
    s = Structure("tied", [_straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))])
    s.blocks = [{"id": "wall", "at": [1.0, 0.6], "size": [4.0, 0.3], "turned": 0.0, "height_m": 3.0}]
    s.ties = [{"id": f"T{k}", "line": "A", "at_m": 0.5 * k, "to": "wall", "point": [0.5 * k, 0.45, 0.0], "holds": "pin"} | ({"with": fixing} if fixing else {}) for k in (1, 2, 3)]
    return s


def test_ties_with_no_fixing_are_one_note_each_the_maker_s_and_an_anchor_named_is_cut_and_counted():
    s = _tied_to_a_wall()
    _, notes = making._send(s, None, a_catalogue())
    asked = [n for n in notes if set(n["about"]) & {"T1", "T2", "T3"} and n.get("short") == "a tie's fixing not stated"]
    assert [n["about"] for n in asked] == [["T1"], ["T2"], ["T3"]] and all(n["waits_on"] == "maker" and "the catalogue holds none for fixing a timber to a wall" in n["text"] for n in asked)
    site = [n for n in notes if n.get("kind") == "site_ties"]
    assert [n["about"] for n in site] == [["T1"], ["T2"], ["T3"]] and all(n["waits_on"] == "site" and "fixed to wall" in n["text"] for n in site)
    _, notes = making._send(s, None, _anchored_catalogue())
    asked = [n for n in notes if n.get("short") == "a tie's fixing not stated"]
    assert len(asked) == 3 and all("--with=<wall-plate-12>" in n["moves"][0]["words"] and f"tie tied {n['about'][0]} " in n["moves"][0]["words"] for n in asked)
    s = _tied_to_a_wall("wall-plate-12")
    cat = _anchored_catalogue()
    ties = [f for f in pieces.machine_features(s, s.lines[0], details=cat)["features"] if f["kind"] == "tie"]
    assert len(ties) == 3 and all(f["diameter_mm"] == 9 and f["holes"] == 2 and f["depth_mm"] == 80 and f["fixing"] == "wall-plate-12" for f in ties)
    assert pieces.hardware(s, cat)["count"] == {"wall-plate-12": 3}
    assert not [n for n in making._send(s, None, cat)[1] if n.get("short") == "a tie's fixing not stated"]


def test_one_more_tie_container_or_bent_line_adds_its_own_notes_and_leaves_every_other_note_to_the_byte():
    """A note is about one thing: adding one more tie, container or line that needs laminating adds one note of each kind it has, about it alone, and every other note stays the same to the byte."""
    def by_identity(notes):
        out = {(n["check"], n.get("kind"), tuple(sorted(map(str, n["about"])))): json.dumps(n, sort_keys=True) for n in notes}
        assert len(out) == len(notes)  # identities unique
        return out

    def one_more(before, after, thing):
        assert before and set(before) <= set(after), sorted(set(before) - set(after))
        assert all(after[k] == before[k] for k in before), [k for k in before if after[k] != before[k]]
        came = [k for k in after if k not in before]
        assert came and all(k[2] == (thing,) for k in came), came
        assert len({(k[0], k[1]) for k in came}) == len(came)  # one of each kind
        return {k[1] for k in came}

    s = _tied_to_a_wall()
    three = list(s.ties)
    for cat in (a_catalogue(), _anchored_catalogue()):
        s.ties = three[:2]
        before = by_identity(making._send(s, None, cat)[1])
        s.ties = three
        kinds = one_more(before, by_identity(making._send(s, None, cat)[1]), "T3")
        assert {"tie_fixing", "site_ties"} <= kinds, kinds
    s, _ = _hung_and_watered()
    s.routes = []
    s.containers = s.containers + [dict(s.containers[0], id="C2", on=dict(s.containers[0]["on"], at_m=0.4), volume_l=80)]
    first, second = list(s.containers)
    s.containers = [first]
    before = by_identity(making._send(s, None, a_catalogue())[1])
    s.containers = [first, second]
    after = making._send(s, None, a_catalogue())[1]
    assert "no_hanger" in one_more(before, by_identity(after), "C2")
    (c2,) = [n for n in after if n.get("kind") == "no_hanger" and n["about"] == ["C2"]]
    assert "C2: the catalogue holds no hanger made to carry it (128 kg" in c2["text"] and c2["figures"]["kg"] == 128.0  # its own weight, not the heaviest of them
    book = a_book()
    bent = [replace(_arc(radius=1.0, name=k), path=arc_path((0.0, 3.0 * y, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 1.0, 3.0)) for y, k in enumerate("abc")]
    before = by_identity(making.check(_alone(*bent[:2]), book, cures=False)[1])
    after = making.check(_alone(*bent), book, cures=False)[1]
    lams = [n for n in after if n["check"] == making.LAMINATE]
    assert len(lams) == 3 and len({n["text"] for n in lams}) == 1  # the same words, a note each
    before.pop((making.COUNT, "measure", ()), None)  # the measure of the whole counts every rib: it changes, by right
    got = by_identity(after)
    got.pop((making.COUNT, "measure", ()), None)
    assert making.LAMINATE in {k[0] for k in got if k[2] == ("c",)} and one_more(before, got, "c")


def test_the_end_distance_a_cable_is_stopped_short_by_is_the_clash_check_s():
    cat = a_catalogue()
    assert abs(pieces.fixing_end_m(cat, "eye-10") - 4 * 11 / 1000.0) < 1e-12 and pieces.fixing_end_m(cat, "nothing") is None
    hole = {"kind": "hole", "for": "c", "at_m": 0.0, "centre_mm": [0, 0, 0], "fixing": "eye-10", "diameter_mm": 11}
    assert abs(pieces._keeps(hole, cat)["end"] - pieces.fixing_end_m(cat, "eye-10")) < 1e-12


def _hung_and_watered(as_="channel", face=None, diameter=16.0):
    s = _curved_through_a_skew()
    notch_face = next(f["face"] for f in pieces.machine_features(s, s.lines[0], details=a_catalogue())["features"] if f["kind"] == "notch")
    s.containers = [{"id": "C1", "on": {"line": "A", "at_m": 1.6, "side": "width+"}, "volume_l": 60, "size_mm": None, "from": None, "until": "y5", "until_bond": None}]
    s.routes = [{"id": "R1", "what": "water", "along": [{"line": "A", "from_m": 0.2, "to_m": 1.5, "as": as_, "face": face or notch_face}], "serves": ["C1"], "diameter_mm": diameter}]
    return s, notch_face


def test_a_container_hangs_by_what_the_catalogue_holds_and_a_channel_across_a_lap_s_face_is_a_no_with_a_face_that_clears():
    s, notch_face = _hung_and_watered()
    cat = _anchored_catalogue()
    feats = pieces.machine_features(s, s.lines[0], details=cat)
    (hanger,) = [f for f in feats["features"] if f["kind"] == "hanger"]
    assert hanger["hanger"] == "hook-150" and hanger["mass_kg"] == 96.0 and hanger["diameter_mm"] == 11
    (channel,) = [f for f in feats["features"] if f["kind"] == "channel"]
    assert channel["width_mm"] == 20.0 and channel["share"] == round(0.02 ** 2 / (0.06 * 0.14), 4)
    (no,) = [x for x in feats["faults"] if x.get("route") == "R1" and x["says"] == "no"]
    assert no["short"] == "a channel across a lap's face" and no["clear"] in pieces.FACES_NEAR[notch_face]
    _, notes = making._send(s, "here", cat)
    (note,) = [n for n in notes if n["about"][:1] == ["R1"] and n["says"] == "no"]
    assert note["moves"][0]["command"] == f"python -m bower.table route here R1 --what=water --along=A:0.2-1.5:channel@{no['clear']} --serves=C1 --diameter=16"
    moved = s
    moved.routes = [dict(s.routes[0], along=[dict(s.routes[0]["along"][0], face=no["clear"])])]
    assert not [x for x in pieces.machine_features(moved, moved.lines[0], details=cat)["faults"] if x.get("route") == "R1" and x["says"] == "no"]  # the face offered does clear
    s2, _ = _hung_and_watered()
    asked = [n for n in making._send(s2, None, a_catalogue())[1] if n.get("short") == "a container with no hanger in the book"]
    assert len(asked) == 1 and asked[0]["waits_on"] == "maker" and "96 kg" in asked[0]["text"]


def test_a_wide_channel_is_the_engineer_s_and_a_long_bore_the_maker_s_to_say_how():
    s, notch_face = _hung_and_watered(face=None, diameter=30.0)
    other = next(f for f in pieces.FACES_NEAR[notch_face] if not f.startswith(notch_face[:5]))
    s.routes[0]["along"][0]["face"] = other
    faults = pieces.machine_features(s, s.lines[0], details=a_catalogue())["faults"]
    (wide,) = [x for x in faults if x.get("short") == "a channel taking much of the section"]
    assert wide["says"] == "costs" and wide["waits_on"] == "engineer" and "14% of its section" in wide["text"] and "this tool's own guess" in wide["text"]
    s, _ = _hung_and_watered(as_="bore")
    _, notes = making._send(s, None, a_catalogue())
    (bore,) = [n for n in notes if n.get("short") == "a long bore that is not a drill's work"]
    assert bore["waits_on"] == "maker" and "perhaps a groove in a lamella before it is glued" in bore["text"]


def test_the_model_shows_a_container_with_its_life_and_a_route_in_its_groove():
    from bower import model

    s, notch_face = _hung_and_watered()
    record = model.as_json(model.bodies(s, _anchored_catalogue()))
    by = {b["id"]: b for b in record["bodies"]}
    assert by["C1"]["kind"] == "container" and by["C1"]["until"] == "y5" and by["C1"]["of"] == "A"
    assert by["R1:1"]["kind"] == "route" and by["R1:1:groove"]["kind"] == "channel"
    for ident in ("C1", "R1:1", "R1:1:groove"):
        tris = np.asarray(by[ident]["indices"]).reshape(-1, 3)
        edges = {}
        for a, b, c in tris:
            for e in ((a, b), (b, c), (c, a)):
                k = tuple(sorted(int(x) for x in e))
                edges[k] = edges.get(k, 0) + 1
        assert set(edges.values()) == {2}, ident


def _covered(broad=True):
    s = Structure("covered", [_straight_for_shop("A", (0.0, 0.0, 0.0), (0.0, 0.01, 2.0))])
    s.phases = [{"id": "y1", "name": "Year 1", "year": 1}]
    reach = {"slow_m": 1.5, "fast_m": 1.5}
    if broad:
        reach |= {"breadth_m": {"slow": {"base": 0.3, "tip": 0.1}, "fast": {"base": 0.3, "tip": 0.1}}, "depth_m": {"slow": {"base": 0.2, "tip": 0.06}, "fast": {"base": 0.2, "tip": 0.06}}, "bearing_m": {"slow": 0.1, "fast": 0.1}}
    cover = {"checks": [{"id": "plants.cover"}], "notes": [{"check": "plants.cover", "about": ["p1"], "says": "fine", "figures": {"route_m": 2.0, "route": [{"on": "A", "from_m": 0.0, "to_m": 2.0}], "by_phase": {"y1": reach}}}]}
    return s, cover


def test_a_cover_stands_as_broad_as_the_plants_voice_says_and_without_its_breadth_is_the_thin_tube_as_before():
    from bower import model

    s, cover = _covered()
    (broad,) = [b for b in model.bodies(s, found={}, cover=cover) if b["kind"] == "cover"]
    rings = np.asarray(broad["positions"]).reshape(-1, model.FOLIAGE_SIDES, 3)
    widest = max(max(np.linalg.norm(r[i] - r[j]) for i in range(len(r)) for j in range(len(r))) for r in rings) / 2.0
    assert abs(widest - 0.3) <= 0.001 and broad["breadth_m"] == {"base": 0.3, "tip": 0.1} and broad["depth_m"] == {"base": 0.2, "tip": 0.06}
    s, thin_cover = _covered(broad=False)
    (thin,) = [b for b in model.bodies(s, found={}, cover=thin_cover) if b["kind"] == "cover"]
    assert model._volume(broad["positions"], broad["indices"]) > model._volume(thin["positions"], thin["indices"])
    pts, _ = model._route_points(s, thin_cover["notes"][0]["figures"]["route"], 1.5)
    as_before = {"id": "p1:cover:y1:slow", "kind": "cover", "of": "p1", "color": model.COLOURS["cover"], "year": "y1", "pace": "slow", "length_m": 1.5, "climbs": "A"}
    pts_, tris_ = model._floored(model._tube(model._thin(pts), model.COVER_RADIUS_M, model.COVER_SIDES), 0.0)  # as before, kept above the ground
    assert "breadth_m" not in thin and json.dumps(model.as_json([thin])) == json.dumps(model.as_json([as_before | {"positions": pts_, "indices": tris_}]))


def _ring_near(body: dict, z: float):
    """The ring of a cover body (FOLIAGE_SIDES points) whose middle stands nearest height z, on an upright route."""
    from bower import model

    rings = np.asarray(body["positions"], dtype=float).reshape(-1, model.FOLIAGE_SIDES, 3)
    return min(rings, key=lambda r: abs(r[:, 2].mean() - z))


def _half_across(ring) -> float:
    return max(np.linalg.norm(a - b) for a in ring for b in ring) / 2.0


def test_a_cover_is_as_broad_as_its_base_only_along_its_older_wood_and_never_goes_below_the_ground():
    from bower import model

    s = Structure("covered", [_straight_for_shop("A", (0.0, 0.0, 0.0), (0.0, 0.01, 2.0))])
    s.phases = [{"id": "y1", "name": "Year 1", "year": 1}]
    s.beds = [{"id": "bed1", "at_m": [0.12, 0.0, 0.0], "radius_m": 0.2}]
    s.plants = [{"id": "p1", "taxon": "lonicera-henryi", "bed": "bed1", "climbs": ["A"]}]
    span = {"base": 0.5, "tip": 0.1}
    reach = {"slow_m": 1.5, "fast_m": 1.5, "bearing_m": {"slow": 0.6, "fast": 0.6}, "breadth_m": {"slow": span, "fast": span}, "depth_m": {"slow": span, "fast": span}}
    route = [{"on": None, "from_m": 0.0, "to_m": 0.12, "between": [[0.12, 0.0, 0.0], [0.0, 0.0, 0.0]]}, {"on": "A", "from_m": 0.0, "to_m": 2.0}]  # across the air from its bed, then up A
    cover = {"checks": [{"id": "plants.cover"}], "notes": [{"check": "plants.cover", "about": ["p1", "A"], "says": "fine", "figures": {"route_m": 2.12, "route": route, "by_phase": {"y1": reach}}}]}
    (body,) = [b for b in model.bodies(s, found={}, cover=cover) if b["kind"] == "cover"]
    pts = np.asarray(body["positions"], dtype=float).reshape(-1, 3)
    assert pts[:, 2].min() >= -1e-9, "no leaf below the ground"
    assert body["bearing_m"] == 0.6 and body["taxon"] == "lonicera-henryi" and body["climbs"] == "A"
    # 0.12 m of air, then up A: 0.55 m along the route is 0.43 m up, inside the older wood (and past where it opens from its crown): its base breadth
    assert abs(_half_across(_ring_near(body, 0.43)) - 0.5) < 0.01
    # 1.2 m along (1.08 m up) is young wood: tapered from 0.5 at 0.6 m to 0.1 at 1.5 m
    assert abs(_half_across(_ring_near(body, 1.08)) - (0.5 + (0.1 - 0.5) * (1.2 - 0.6) / (1.5 - 0.6))) < 0.01
    # with no older wood it is its tip breadth all along, not tapered from a base it does not have
    reach0 = reach | {"bearing_m": {"slow": 0.0, "fast": 0.0}}
    cover["notes"][0]["figures"]["by_phase"]["y1"] = reach0
    (thin,) = [b for b in model.bodies(s, found={}, cover=cover) if b["kind"] == "cover"]
    assert abs(_half_across(_ring_near(thin, 0.43)) - 0.1) < 0.01 and abs(_half_across(_ring_near(thin, 1.08)) - 0.1) < 0.01
    assert np.asarray(thin["positions"]).reshape(-1, 3)[:, 2].min() >= -1e-9


def test_a_cover_from_a_container_starts_at_the_box_and_hangs_no_lower_than_its_underside():
    from bower import model

    s, _ = _potted()
    by = {b["id"]: b for b in model.bodies(s, _anchored_catalogue(), found={}, cover={"checks": [], "notes": []})}
    box = np.asarray(by["C1"]["positions"], dtype=float).reshape(-1, 3)
    middle, under = box.mean(axis=0), box[:, 2].min()
    on_a = next(st.point for st in (s.lines[0].path.station_at(x) for x in (1.6,)))
    span = {"base": 0.4, "tip": 0.4}
    reach = {"slow_m": 0.9, "fast_m": 0.9, "bearing_m": {"slow": 0.9, "fast": 0.9}, "breadth_m": {"slow": span, "fast": span}, "depth_m": {"slow": span, "fast": span}}
    air = float(np.linalg.norm(np.asarray(on_a) - middle))
    route = [{"on": None, "from_m": 0.0, "to_m": air, "between": [list(middle), list(on_a)]}, {"on": "A", "from_m": 1.6, "to_m": 2.4}]
    voice = {"checks": [{"id": "plants.cover"}], "notes": [{"check": "plants.cover", "about": ["p1"], "says": "fine", "figures": {"route_m": 1.0, "route": route, "by_phase": {"y1": reach}}}]}
    (body,) = [b for b in model.bodies(s, _anchored_catalogue(), found={}, cover=voice) if b["id"] == "p1:cover:y1:slow"]
    pts = np.asarray(body["positions"], dtype=float).reshape(-1, 3)
    assert pts[:, 2].min() >= under - 1e-9 and pts[:, 2].min() < middle[2] + 0.01  # it reaches down to the box, no further
    assert body["climbs"] == "A"


def _tangent(line: Member, k: int):
    path = line.path
    return path.station_at(path._lengths[k * BezierPath.TABLE_STEPS]).tangent


# --- where two timbers face each other: the quick search gives what a search of every station gives ------------------

def _facing_by_every_station(la, lb, at_a, at_b, axis, c0) -> dict:
    """The plain way to the same answer, kept here as the measure of the quick one: every station of each timber within reach, every point of the grid,
    the nearest station to each found by looking at all of them."""
    axis = np.asarray(axis, dtype=float)
    u1 = pieces._unit(np.cross(axis, [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0]))
    u2 = np.cross(axis, u1)
    bands = []
    for line, at in ((la, at_a), (lb, at_b)):
        lo, hi = max(0.0, at - pieces.FACE_REACH_M), min(line.path.length, at + pieces.FACE_REACH_M)
        ss = np.linspace(lo, hi, max(2, int(math.ceil((hi - lo) / pieces.FACE_STEP_M)) + 1))
        sts = [line.path.station_at(float(x)) for x in ss]
        P = np.array([st.point for st in sts]) - c0
        P2 = np.stack([P @ u1, P @ u2], axis=1)
        T = np.array([st.tangent for st in sts])
        T2 = np.stack([T @ u1, T @ u2], axis=1)
        T2 = T2 / np.maximum(1e-12, np.linalg.norm(T2, axis=1))[:, None]
        N2 = np.stack([-T2[:, 1], T2[:, 0]], axis=1)
        h = np.array([pieces._extent(st, (line.width, line.depth), pieces._unit(n_[0] * u1 + n_[1] * u2)) for st, n_ in zip(sts, N2)])
        bands.append((line, ss, P2, T2, N2, h))
    boxes = [(b[2] - b[5].max()).min(axis=0) for b in bands], [(b[2] + b[5].max()).max(axis=0) for b in bands]
    lo2, hi2 = np.maximum(*boxes[0]), np.minimum(*boxes[1])
    if np.any(hi2 <= lo2):
        return {"q": np.zeros((0, 3)), "side": np.zeros(0), "end": np.zeros(0), "s": [np.zeros(0), np.zeros(0)]}
    g1, g2 = np.arange(lo2[0], hi2[0] + pieces.FACE_STEP_M, pieces.FACE_STEP_M), np.arange(lo2[1], hi2[1] + pieces.FACE_STEP_M, pieces.FACE_STEP_M)
    G = np.stack(np.meshgrid(g1, g2, indexing="ij"), axis=-1).reshape(-1, 2)
    side, end, s_, inside = np.full(len(G), np.inf), np.full(len(G), np.inf), [], np.ones(len(G), dtype=bool)
    for line, ss, P2, T2, N2, h in bands:
        k = np.empty(len(G), dtype=int)
        for i0 in range(0, len(G), 4096):
            k[i0:i0 + 4096] = ((G[i0:i0 + 4096, None, :] - P2[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        d = G - P2[k]
        across, along = np.abs((d * N2[k]).sum(axis=1)), ss[k] + (d * T2[k]).sum(axis=1)
        m_side, m_end = h[k] - across, np.minimum(along, line.path.length - along)
        side, end = np.minimum(side, m_side), np.minimum(end, m_end)
        inside &= (m_side >= 0.0) & (m_end >= 0.0)
        s_.append(along)
    q = c0 + G[:, :1] * u1 + G[:, 1:] * u2
    return {"q": q[inside], "side": side[inside], "end": end[inside], "s": [x[inside] for x in s_]}


def _asked_of(s, meeting):
    (a, at_a), (b, at_b) = ((e["line"], float(e["at_m"])) for e in meeting["joins"])
    lines = {m.id: m for m in s.lines}
    la, lb = lines[a], lines[b]
    sa, sb = la.path.station_at(at_a), lb.path.station_at(at_b)
    ta, tb = np.asarray(sa.tangent), np.asarray(sb.tangent)
    axis = pieces._unit(np.cross(ta, tb))
    return la, lb, at_a, at_b, axis, pieces._closest_mid(np.asarray(sa.point), ta, np.asarray(sb.point), tb)


def _same_facing(s, meeting) -> int:
    asked = _asked_of(s, meeting)
    want, got = _facing_by_every_station(*asked), pieces._facing(*asked)
    assert got["inside"].all() and len(got["q"]) == len(want["q"]), (meeting["id"], len(got["q"]), len(want["q"]))
    if len(want["q"]):
        assert np.abs(got["q"] - want["q"]).max() < 1e-9
        for k in ("side", "end"):
            assert np.abs(got[k] - want[k]).max() < 5e-4, k
        for x, y in zip(got["s"], want["s"]):
            assert np.abs(x - y).max() < 5e-4
    return len(want["q"])


def _short_of(gap_m=0.3):
    """A timber along x, and one square across it above that stops `gap_m` short of it: seen along the two, they never face each other."""
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (1.0, gap_m + 1.0, 0.14), (1.0, gap_m, 0.14))
    s = Structure("short", [a, b])
    s.meetings = [{"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]}]
    return s


def test_the_quick_search_for_where_two_timbers_face_each_other_gives_what_searching_every_station_gives():
    lap, skew, butt, apart = _narrow_branch_lapped(), _curved_through_a_skew(), _branch_on_a_post(2), _short_of()
    assert _same_facing(lap, lap.meetings[0]) > 1000  # a branch lapped over a timber at 45 degrees
    assert _same_facing(skew, skew.meetings[0]) > 1000  # a curved timber through a straight one at 60 degrees from square
    assert _same_facing(butt, butt.meetings[0]) > 1000  # a branch starting on top of a timber, by its end
    assert _same_facing(apart, apart.meetings[0]) == 0  # one that stops short of the other
    assert pieces.facing_stretch(apart, apart.meetings[0])[0] == 0.0


def test_what_is_kept_of_two_timbers_facing_is_never_served_once_either_has_moved():
    butt = _branch_on_a_post(2)
    first = pieces.facing_stretch(butt, butt.meetings[0])
    assert pieces.facing_stretch(butt, butt.meetings[0]) == first  # asked again, the same
    moved = Structure("branch", [butt.lines[0], _wide("B", (1.0, 0.0, 0.1), (1.0 + 1.5 * math.cos(math.radians(50)), 1.5 * math.sin(math.radians(50)), 0.1), 0.16, 0.1)])
    moved.meetings = butt.meetings
    assert _same_facing(moved, moved.meetings[0]) > 1000
    assert pieces.facing_stretch(moved, moved.meetings[0]) != first
    narrower = Structure("branch", [butt.lines[0], replace(butt.lines[1], width=0.1)])
    narrower.meetings = butt.meetings
    assert _same_facing(narrower, narrower.meetings[0]) > 0
    assert pieces.facing_stretch(narrower, narrower.meetings[0]) != first  # the same curve, a narrower section: a new answer


def _keys(notes) -> list:
    return [(n["check"], n.get("kind"), tuple(sorted(n["about"]))) for n in notes]


def _all_notes(s, cat) -> list:
    _, sent = making._send(s, None, cat)
    _, checked, _ = making.check(s, a_book())
    return sent + checked


def test_every_making_note_has_a_kind_which_with_its_check_and_about_names_it_alone_and_survives_a_change_of_figures():
    lapped = _narrow_branch_lapped()
    lapped.meetings[0]["cut_share"] = None  # and its cut not stated
    for s, cat in ((lapped, _narrow_catalogue()), (_curved_through_a_skew(), a_catalogue()), (_branch_on_a_post(2), a_catalogue()), (_branch_on_a_post(2), None)):
        keys = _keys(_all_notes(s, cat))
        assert all(isinstance(k[1], str) and re.fullmatch(r"[a-z_]+", k[1]) for k in keys), keys
        assert len(keys) == len(set(keys)), keys
    wider = _narrow_branch_lapped(width=0.065)  # the same trouble, other figures
    assert sorted(_keys(_all_notes(wider, _narrow_catalogue()))) == sorted(_keys(_all_notes(_narrow_branch_lapped(), _narrow_catalogue())))
    skew = _curved_through_a_skew()
    loose = [n for n in making._send(skew, None, a_catalogue())[1] if n.get("kind") == "loose"]
    assert [n["about"] for n in loose] == [["L.1", "A"]]  # a slot loose names the piece it is in: where both of a lap's slots are, two notes


def test_the_kinds_are_unique_on_the_designs_in_the_work_folders_where_they_are():
    root = Path(__file__).resolve().parents[1] / "work"
    there = [root / x for x in ("finish-1/hedgescreen", "wants-sun/trial-d9-seat", "facade-1/facade") if (root / x / "centrelines.json").exists()]
    if not there:
        print("    (no work folders here: the made structures above stand for them)")
    from bower import structure
    for folder in there:
        keys = _keys(_all_notes(structure.read(folder, sound=False), a_hedgescreen_details()))
        assert all(k[1] for k in keys) and len(keys) == len(set(keys)), folder.name



def test_a_twist_too_small_for_a_maker_to_answer_for_is_not_asked_and_a_larger_one_waits_on_the_maker():
    def twisted_by(deg):
        a = _straight_for_shop("T", (0.0, 0.0, 0.0), (3.0, 0.0, 0.0))
        anchors = [Anchor(x.co, x.handle_left, x.handle_right, (0.0, -math.sin(math.radians(deg * k)), math.cos(math.radians(deg * k)))) for k, x in enumerate(a.path.anchors)]
        return replace(a, path=path_of(anchors))

    small, large = (making.check(_alone(twisted_by(d)), a_book())[1] for d in (3.0, 20.0))
    assert not [n for n in small if n["check"] == making.TWIST]  # 3 degrees along 3 m: under this tool's guess of what is worth asking
    (ask,) = [n for n in large if n["check"] == making.TWIST]
    assert ask["says"] == "unknown" and ask["waits_on"] == "maker" and "The book has no figure for how much twist the line can give a rib. " in ask["text"]


def _bound_side_by_side():
    """Two 60 x 140 timbers along x, touching side by side, stated bound."""
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (0.0, 0.0601, 0.0), (2.0, 0.0601, 0.0))
    s = Structure("bound", [a, b])
    s.meetings = [{"id": "MT.1", "what": "bound", "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]}]
    return s


def test_a_reshape_that_would_push_a_timber_into_the_one_bound_beside_it_is_not_offered_and_the_note_says_why():
    s = _bound_side_by_side()
    turn = {"do": "reshape", "line": "B", "turn_deg": 30.0, "command": "python -m bower.table reshape bound B --turn=30.0", "words": "Turn its section 30 degrees about its centre line: less glue."}
    ease = {"do": "ease", "words": "Or ease the bend."}
    text, moves = making._tried_on_the_rest(s, s.lines[1], a_book(), "It bends.", [turn, ease])
    assert moves == [dict(ease, words="Ease the bend.")]
    assert text.startswith("It bends. Tried, the move to turn its section 30 degrees about its centre line would make a new no where it meets the others (") and text.endswith("so it is not offered.")
    none = dict(turn, turn_deg=0.0)
    assert making._tried_on_the_rest(s, s.lines[1], a_book(), "It bends.", [none]) == ("It bends.", [none])  # one that changes nothing there is offered


def test_cables_whose_only_trouble_is_an_end_are_one_note_each_and_share_one_offer_tried_together():
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (0.0, 1.0, 0.0), (2.0, 1.0, 0.0))
    s = Structure("two", [a, b])
    s.cables = [{"id": f"{x}.c1", "kind": "along", "line": x, "from_m": 0.0, "to_m": None, "side": "width+", "fixing": "eye-10"} for x in ("A", "B")]
    notes = making.send_check(s, None, None, details=a_catalogue())[1]
    ends = [n for n in notes if n.get("kind") in ("cable_end", "cable_in_way")]
    assert len(ends) == 2 and [n["about"] for n in ends] == [["A.c1"], ["B.c1"]]  # a note is about one thing: one a cable
    assert all(n["kind"] == "cable_in_way" and n["says"] == "no" and n["short"] == pieces.SHORT["end"] and n["figures"]["together"] == ["A.c1", "B.c1"] for n in ends)
    moves = [m for n in ends for m in n["moves"]]
    assert len(moves) == 2 and moves[0] == moves[1]  # the one offer hangs on each, the same commands: the table numbers it once
    move = moves[0]
    assert [c.split()[5] for c in move["commands"]] == ["A.c1", "B.c1"] and move["command"] == move["commands"][0]
    assert move["words"].startswith("This cures A.c1 and B.c1, 2 of the 2 cables with a fixing too near a timber's end. ")
    s3 = Structure("three", s.lines + [_straight_for_shop("C", (0.0, 2.0, 0.0), (2.0, 2.0, 0.0))])
    s3.cables = s.cables + [{"id": "C.c1", "kind": "along", "line": "C", "from_m": 0.0, "to_m": None, "side": "width+", "fixing": "eye-10"}]
    s3.wants = [{"id": "covB", "what": "cover", "of": "B.c1", "least": 1.99}]  # B's would cut it shorter than its cover wants: not in the offer, and said why
    three = [n for n in making.send_check(s3, None, None, details=a_catalogue())[1] if n.get("kind") == "cable_in_way"]
    (a3,) = [n for n in three if n["about"] == ["A.c1"]]
    (b3,) = [n for n in three if n["about"] == ["B.c1"]]
    assert a3["moves"][0]["words"].startswith("This cures A.c1 and C.c1, 2 of the 3 cables with a fixing too near a timber's end; not B.c1, which would then be shorter than covB asks: yours to decide. ")
    assert "together" not in b3["figures"] and b3["decision"]["want"] == "covB" and "it breaks covB" in b3["moves"][0]["words"]  # B.c1 keeps its own note: its restring offered alone, saying what it breaks
    one = {"figures": {"moved_m": {n["about"][0]: n["figures"]["moved_m"] for n in ends}}}
    s2 = Structure("two", s.lines)
    s2.cables = [making._moved_cable(c, one["figures"]["moved_m"][c["id"]], 2.0) for c in s.cables]
    assert not [n for n in making.send_check(s2, None, None, details=a_catalogue())[1] if n["says"] == "no"]  # taken, both clear



def test_a_restring_that_would_cut_a_cable_shorter_than_the_cover_wanted_of_it_says_what_it_breaks_and_the_note_is_a_decision():
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    s = Structure("one", [a])
    s.cables = [{"id": "A.c1", "kind": "along", "line": "A", "from_m": 0.0, "to_m": None, "side": "width+", "fixing": "eye-10"}]
    s.wants = [{"id": "covA", "what": "cover", "of": "A.c1", "least": 1.99}]
    (n,) = [n for n in making.send_check(s, None, None, details=a_catalogue())[1] if n.get("kind") in ("cable_end", "cable_in_way")]
    assert re.search(r"it breaks covA, which asks at least 1\.99 m, by \d\.\d\d m \(the table refuses a take that breaks a want\)", n["moves"][0]["words"]), n["moves"][0]["words"]
    assert n["decision"]["want"] == "covA" and "it is yours to say whether the cable shortens or the want gives" in n["text"]
    s.wants = [dict(s.wants[0], least=1.5)]
    (n,) = [n for n in making.send_check(s, None, None, details=a_catalogue())[1] if n.get("kind") in ("cable_end", "cable_in_way")]
    assert n["moves"][0].get("command")  # within what is wanted, offered



def _potted():
    """C1 on A until y5, two plants in it (p1, p2) with cover in every year, and a plant in the ground (g1); the plants' voice says p1 has nothing to live through once C1 is off and p2 has a bond."""
    s, _ = _hung_and_watered()
    s.phases = [{"id": y, "name": f"Year {k}", "year": k} for k, y in ((1, "y1"), (5, "y5"), (8, "y8"))]
    s.beds = [{"id": "bed1", "at_m": [0.5, 0.5, 0.0], "radius_m": 0.3}]
    s.plants = [{"id": "p1", "bed": "C1", "climbs": ["A"]}, {"id": "p2", "bed": "C1", "climbs": ["A"]}, {"id": "g1", "bed": "bed1", "climbs": ["A"]}]
    reach = {"slow_m": 0.5, "fast_m": 0.5}
    cover_of = lambda pl: {"check": "plants.cover", "about": [pl], "says": "fine", "figures": {"route_m": 1.0, "route": [{"on": "A", "from_m": 1.6, "to_m": 0.6}], "by_phase": {y: reach for y in ("y1", "y5", "y8")}}}  # noqa: E731
    voice = {"checks": [{"id": "plants.cover"}, {"id": "plants.off"}], "notes": [cover_of("p1"), cover_of("p2"), cover_of("g1"),
             {"check": "plants.off", "about": ["C1", "p1"], "says": "no", "figures": {"container": "C1", "plant": "p1", "off": "y5", "bonds": []}},
             {"check": "plants.off", "about": ["C1", "p2", "b1"], "says": "unknown", "figures": {"container": "C1", "plant": "p2", "off": "y5", "bonds": ["b1"]}}]}
    return s, voice


def test_a_plant_in_a_container_is_drawn_on_its_box_and_goes_with_it_unless_the_plants_voice_says_it_lives_on():
    from bower import model

    s, voice = _potted()
    bs = model.bodies(s, _anchored_catalogue(), found={}, cover=voice)
    by = {b["id"]: b for b in bs}
    box = np.asarray(by["C1"]["positions"]).reshape(-1, 3)
    for pl in ("p1", "p2"):
        marker = np.asarray(by[f"{pl}:plant:y1"]["positions"]).reshape(-1, 3)
        assert abs(marker[:, 2].min() - box[:, 2].max()) < 1e-9 and np.allclose(marker[:, :2].mean(axis=0), box[:, :2].mean(axis=0))  # on the box's top centre
        assert by[f"{pl}:plant:y1"]["until"] == "y5" and by[f"{pl}:plant:y1"]["of"] == "C1"
        assert f"{pl}:plant:y5" not in by  # the box is off at y5, and what stands in it with it
    assert "p1:cover:y1:slow" in by and "p1:cover:y5:slow" not in by and by["p1:cover:y1:slow"]["until"] == "y5" and "nothing joins p1" in by["p1:cover:y1:slow"]["ends"]
    assert "p2:cover:y8:slow" in by and "through b1" in by["p2:cover:y8:slow"]["ends"]  # it lives on through its bond
    assert "g1:cover:y8:slow" in by and "until" not in by["g1:cover:y8:slow"] and "bed1:plant:y8" in by  # a plant in the ground, as before
    written = {b["id"]: b for b in model.as_json(bs)["bodies"]}
    assert written["p1:cover:y1:slow"]["until"] == "y5" and written["p1:cover:y1:slow"]["ends"] == by["p1:cover:y1:slow"]["ends"]  # and written so
    alone = {b["id"]: b for b in model.bodies(s, _anchored_catalogue(), found={}, cover={"checks": [], "notes": []})}
    assert "p1:plant:y1" in alone and "p2:plant:y5" not in alone  # no cover measure given: the markers still stand on the box
    unheard = model._in_containers(s, None)
    assert unheard["p2"]["ends"] and "the plants' voice has not answered" in unheard["p2"]["words"]  # where the voice has not answered, all end with the box, and say so



def test_a_bolted_meeting_with_nothing_to_bolt_through_is_the_meetings_check_s_no_and_the_maker_s_note_echoes_it_saying_only_what_it_adds():
    from bower import meetings

    s = _short_of(0.03)  # B ends at A's edge: seen along the bolt they do not face each other
    s.meetings[0].update({"with": "M12", "count": 2})
    _, theirs, _ = meetings.check(s)
    owned = {(n["check"], n.get("kind"), tuple(sorted(n["about"]))) for n in theirs if n["says"] == "no"}
    (echo,) = [n for n in making._send(s, None, a_catalogue())[1] if n.get("echoes")]
    e = echo["echoes"]
    assert (e["check"], e["kind"], tuple(e["about"])) in owned  # names the note the meetings check gives
    assert echo["text"].startswith("MT.1: 2 M12 at the catalogue's distances want the two to face each other over ") and "do not face each other at all" not in echo["text"]


def test_an_echo_of_two_timbers_standing_apart_names_the_note_the_meetings_check_gives_of_them():
    from bower import meetings

    s = _short_of(0.3)  # B stops 0.3 m short of A: the meetings check says the meeting is stated where nothing meets
    s.meetings[0].update({"with": "M12", "count": 2})
    _, theirs, _ = meetings.check(s)
    owned = {(n["check"], n.get("kind"), tuple(sorted(n["about"]))) for n in theirs if n["says"] == "no"}
    echoes = [n["echoes"] for n in making._send(s, None, a_catalogue())[1] if n.get("echoes")]
    assert echoes and all((e["check"], e["kind"], tuple(e["about"])) in owned for e in echoes), (echoes, owned)
    assert any(e["kind"] == meetings.kind_word({"short": "a stated meeting where nothing meets"}) for e in echoes)


def _eased_note(s: Structure, line_id: str) -> dict:
    return _laminate_note(making.check(s, a_book(), folder="work/e")[1], line_id)


def _bent_once() -> Member:
    """A 60 by 140 rib nearly straight, then bent once (to about 2.2 m) towards its end, its depth in the plane of the bend."""
    from bower import table

    anchors = table.anchors_of([[0.0, 0.0, 0.0], [0.02, 0.0, 1.0], [0.12, 0.0, 1.8], [0.4, 0.0, 2.6]])
    return Member("a", "primary", 0.06, 0.14, path_of(Anchor(a.co, a.handle_left, a.handle_right, unit(cross((0.0, 1.0, 0.0), unit(tuple(r - l for l, r in zip(a.handle_left, a.handle_right))))))
                                                    for a in anchors), family="rib")


def test_an_eased_bend_is_offered_as_a_move_beside_the_thinner_boards_its_ends_and_what_holds_it_kept():
    line = _bent_once()  # a circle cannot be eased and keep a point between its ends: a rib bent in one place can
    s = _alone(line)
    s.cables = [{"id": "S1", "kind": "span", "ends": [{"line": "a", "at_m": 0.4}, {"line": "elsewhere", "at_m": 0.4}]}]
    note = _eased_note(s, "a")
    assert note["says"] == "costs"  # the thinner lamellae: the answer stands, the easing is offered beside it
    (ease,) = [m for m in note["moves"] if m["do"] == "ease" and m.get("command")]
    assert ease["command"].startswith("python -m bower.table reshape work/e a --anchors='") and re.match(r"(Ease|Or ease) a's bend: it moves at most (\d+) mm, a change to its curve\. ", ease["words"])
    assert int(re.match(r"\D+(\d+) mm", ease["words"]).group(1)) >= ease["moved_mm"]  # the most it moves, said to the millimetre above
    eased = _applied(line, ease)
    assert making.laminate(eased, a_book())["says"] == "fine" and ease["then"]["says"] == "fine"
    for k in (0, -1):  # its ends kept
        assert math.dist(eased.path.anchors[k].co, line.path.anchors[k].co) < 1e-4
    for at in (0.4,):  # what holds it kept, within EASE_HOLD_MM, at its share of the length (as the table keeps it)
        p, q = line.path.station_at(at).point, eased.path.station_at(at * eased.path.length / line.path.length).point
        assert math.dist(p, q) * 1000.0 <= making.EASE_HOLD_MM + 1e-6, math.dist(p, q)
    moved = making._moved_mm(line, eased)
    assert abs(ease["moved_mm"] - round(moved, 1)) < 0.11 and (f"no point of the line moves more than {moved:.0f} mm" in ease["words"])
    assert ("more than the 100 mm" in ease["words"]) == (moved > 100.0) and "cable S1's end" in ease["words"]


def test_an_easing_that_would_move_what_holds_the_line_is_not_offered_and_the_note_gives_the_least_bad():
    line = _arc(radius=2.4)
    s = _alone(line)
    s.cables = [{"id": f"S{k}", "kind": "span", "ends": [{"line": "a", "at_m": at}, {"line": "a", "at_m": 0.05}]} for k, at in enumerate((0.75, 1.5, 2.25))]  # three holds on the arc
    note = _eased_note(s, "a")
    assert not [m for m in note["moves"] if m["do"] == "ease" and m.get("command")]
    assert "No change of its curve was found that eases it to" in note["text"] and "The least bad found: no point of the line moves more than" in note["text"], note["text"]


def test_a_first_pass_without_cures_gives_the_same_notes_marked_and_the_pass_with_cures_the_whole_answer():
    with tempfile.TemporaryDirectory() as tmp:
        from bower import structure

        shift = lambda p: tuple(c + d for c, d in zip(p, (2.0, 0.0, 0.0)))  # noqa: E731
        s = _alone(_bent_once(), replace(_arc(radius=3.0, name="b"), path=path_of(Anchor(shift(a.co), shift(a.handle_left), shift(a.handle_right), a.depth_axis) for a in _arc(radius=3.0).path.anchors)))
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        quick = making.check(s, a_book(), folder=folder, cures=False)
        assert not (folder / making.KEPT_FILE).exists()  # a first pass keeps nothing
        whole = making.check(s, a_book(), folder=folder)
        again = making.check(s, a_book(), folder=folder, cures=True)
    ident = lambda found: sorted((n["check"], n.get("kind"), tuple(sorted(n["about"]))) for n in found)  # noqa: E731
    assert ident(quick[1]) == ident(whole[1]) and quick[0] == whole[0] and quick[2] == whole[2]
    assert json.dumps(again) == json.dumps(whole)  # with cures: what one whole call gives
    for n in quick[1]:
        assert not [m for m in n["moves"] if m["do"] == "ease" and m.get("command")]
        assert (n.get(making.CURES_KEY) == making.CURES_NOT_YET) == (n["check"] == making.LAMINATE and n["says"] != "fine")
    assert any(m["do"] == "ease" and m.get("command") for n in whole[1] for m in n["moves"]) and not any(making.CURES_KEY in n for n in whole[1])


def test_a_reshape_is_tried_with_the_copies_of_its_line_carried_as_the_table_carries_them():
    from test_structure import small

    from bower import structure, table

    s = small()
    s.made = {**s.made, "table": {"copies": {"P.1": [["Q.1", -1]], "P.2": [["Q.2", -1]]}}}
    p1 = next(m for m in s.lines if m.id == "P.1")
    turned = making.turned(p1, 30.0)
    got = {m.id: m for m in making._with_copies(s, "P.1", turned)}
    homes = structure.home(s)
    want = table._carried(turned.path, homes["P.1"], homes["Q.1"], -1)
    assert got["P.1"].path is turned.path and got["P.2"] is next(m for m in s.lines if m.id == "P.2")
    for a, b in zip(got["Q.1"].path.anchors, want.anchors):
        assert all(math.dist(x, y) < 1e-12 for x, y in zip((a.co, a.handle_left, a.handle_right, a.depth_axis), (b.co, b.handle_left, b.handle_right, b.depth_axis)))


def _clashes_of(s, line_id, cat):
    return [x for x in pieces.machine_features(s, next(m for m in s.lines if m.id == line_id), details=cat)["faults"] if x.get("clash")]


def test_every_place_a_cable_note_names_passes_the_check_when_put_back_as_printed():
    cat = a_catalogue()  # eye-10: 11 mm, so 44 mm from an end, a notch or another hole (this tool's own four diameters)
    for length in (2.0006, 2.0004, 1.9995):  # a timber whose end is not on a whole millimetre: the place said must be rounded inward, not to the nearest
        a = _straight_for_shop("A", (0.0, 0.0, 0.0), (length, 0.0, 0.0))
        s = Structure("ends", [a])
        s.cables = [{"id": "C.1", "kind": "along", "line": "A", "from_m": 0.5, "to_m": length - 0.01, "side": "width+", "fixing": "eye-10"}]
        notes = making.send_check(s, None, None, details=cat)[1]
        (note,) = [n for n in notes if n["about"][0] == "C.1"]
        printed = re.findall(r"A@\d\.\d{3} m to (\d\.\d{3}) m", note["moves"][0]["words"])
        assert printed, note["moves"][0]["words"]
        s.cables[0]["to_m"] = float(printed[0])  # the figure as a designer reads it, typed back
        assert not _clashes_of(s, "A", cat), (length, printed)
        assert f"--to={float(printed[0]):.4f}" in note["moves"][0]["command"]  # the command and the words give one figure
    # a hole inside a notch: the places said each way, typed back, pass
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (1.0003, -1.0, 0.07), (1.0003, 1.0, 0.07))
    s = Structure("notched", [a, b])
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.0003}, {"line": "B", "at_m": 1.0}]}]
    s.cables = [{"id": "C.1", "kind": "along", "line": "A", "from_m": 0.2, "to_m": 1.01, "side": "width+", "fixing": "eye-10"}]
    (note,) = [n for n in making.send_check(s, None, None, details=cat)[1] if n["about"][0] == "C.1"]
    places = re.findall(r"A@(\d\.\d{3}) m toward its (start|end)", note["text"])
    assert {w for _, w in places} == {"start", "end"}, note["text"]
    for at, _ in places:
        s.cables[0]["to_m"] = float(at)
        assert not _clashes_of(s, "A", cat), (at, note["text"])
    # a move said in millimetres is enough, never one short: the hole moved by it clears
    for x in pieces.clashes("A", 2.0, [{"kind": "hole", "for": "C.1", "at_m": 0.0303, "diameter_mm": 11.0, "fixing": "eye-10"}], cat):
        assert x["move_mm"] >= (0.044 - 0.0303) * 1000.0 and f"move it {x['move_mm']:.0f} mm in" in x["text"]


def test_a_hole_in_a_notch_s_way_names_the_nearest_clear_place_each_way_and_offers_each():
    cat = a_catalogue()
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (1.9, -1.0, 0.07), (1.9, 1.0, 0.07))
    s = Structure("near-the-top", [a, b])  # a lap near the top of a post, as MT.7 on P2: no room past it before the end
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.9}, {"line": "B", "at_m": 1.0}]}]
    s.cables = [{"id": "C.1", "kind": "along", "line": "A", "from_m": 0.1, "to_m": 1.92, "side": "width+", "fixing": "eye-10"}]
    s.plants = [{"id": "p1", "taxon": "a climber", "bed": "bed1", "climbs": ["C.1"]}]
    (note,) = [n for n in making.send_check(s, None, None, details=cat)[1] if n["about"][0] == "C.1"]
    assert note["kind"] == "cable_in_way" and note["says"] == "no"
    assert re.search(r"the nearest clear places: A@(\d\.\d{3}) m toward its start \(clear there on any face\); none toward its end before A's end$", note["text"]), note["text"]
    (move,) = note["moves"]
    to = float(re.search(r"A@(\d\.\d{3}) m toward its start", note["text"]).group(1))
    assert move["command"].endswith(f"restring near-the-top C.1 --to={to:.4f}")
    assert re.match(rf"Move C\.1's fixing at A@1\.920 m (\d+) mm toward A's start, to A@{to:.3f} m, clear of L\.1: C\.1 would run \d\.\d\d m, (\d\.\d\d) m shorter, so p1 climbs \2 m less of it\.", move["words"]), move["words"]
    assert int(re.search(r"(\d+) mm toward", move["words"]).group(1)) == round((1.92 - to) * 1000.0)
    # a cover wanted of the cable that the move would leave short: offered alone, saying what it breaks and by how much; the note is the designer's decision, and no want is offered changed
    s.wants = [{"id": "covC", "what": "cover", "of": "C.1", "by": "y3", "least": 1.80, "most": None}]
    (note,) = [n for n in making.send_check(s, None, None, details=cat)[1] if n["about"][0] == "C.1"]
    assert re.search(r"It breaks covC, which asks at least 1\.80 m by y3, by \d\.\d\d m", note["moves"][0]["words"]) and " restring " in note["moves"][0]["command"]
    assert note["decision"]["want"] == "covC" and not any(" want " in (m.get("command") or "") for m in note["moves"])
    # a notch in the middle of the run: one offer each way, the nearer first
    s.wants = []
    s.meetings[0]["joins"][0]["at_m"] = 1.0
    s.lines[1] = _straight_for_shop("B", (1.0, -1.0, 0.07), (1.0, 1.0, 0.07))
    s.cables[0]["to_m"] = 1.01
    (note,) = [n for n in making.send_check(s, None, None, details=cat)[1] if n["about"][0] == "C.1"]
    assert [m["words"].split(" toward ")[1].split(",")[0] for m in note["moves"]] == ["A's end", "A's start"], [m["words"] for m in note["moves"]]
    assert all(m.get("command") for m in note["moves"])


def test_an_ease_offer_names_its_rib_and_how_far_it_moves_in_its_first_words():
    line = _bent_once()
    s = _alone(line)
    note = _eased_note(s, "a")
    for m in note["moves"]:
        if m["do"] == "ease":
            assert re.match(r"(Or e|E)ase a's bend", m["words"]), m["words"]
    radii = [float(x) for m in note["moves"] if m["do"] == "ease" and not m.get("command") for x in re.findall(r"bend in its \w+ to (\d+\.\d\d) m or more", m["words"])]
    for m, r in zip([m for m in note["moves"] if m["do"] == "ease" and not m.get("command")], radii):
        assert r >= m["radius_m"] - 1e-9  # the radius said is enough: rounded up, not to the nearest


def test_a_line_bent_tighter_on_one_side_of_an_anchor_eased_passes_the_check_it_was_eased_for():
    base = _bent_once()
    an = list(base.path.anchors)
    a = an[2]
    an[2] = Anchor(a.co, tuple(c + 0.5 * (h - c) for c, h in zip(a.co, a.handle_left)), a.handle_right, a.depth_axis)  # its left handle half as long: a sharper bend just before it
    line = Member("a", "primary", 0.06, 0.14, BezierPath(tuple(an)), family="rib")
    note = _eased_note(_alone(line), "a")
    (ease,) = [m for m in note["moves"] if m["do"] == "ease" and m.get("command")]
    eased = _applied(line, ease)
    assert making.laminate(eased, a_book())["says"] == "fine"
    assert making.laminate(eased, a_book(), making.bends(eased, 0.002))["says"] == "fine"  # and read every 2 mm: no tight place left between the stations or at an anchor


def _crossing(fit=None, bow=0.6, tilt_deg=0.0, twist_deg=0.0):
    """A straight A, 140 deep, and B lapped across it, bowed in A's plane by `bow` m at its middle (straight where 0) and its section leaning `tilt_deg` across A's run,
    less `twist_deg` at its start and more at its end (so it twists through the notch)."""
    a = replace(_straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0)), width=0.24)  # wide, so a curve across it leaves a straight slot loose
    ax0, ax1 = ((math.sin(math.radians(tilt_deg + k * twist_deg)), 0.0, math.cos(math.radians(tilt_deg + k * twist_deg))) for k in (-1.0, 1.0))
    p0, p1 = (1.0, -1.0, 0.07), (1.0, 1.0, 0.07)
    mid = (1.0 + bow, 0.0, 0.07)
    b = Member("B", "primary", 0.06, 0.14, BezierPath((Anchor(p0, p0, mid, ax0), Anchor(p1, mid, p1, ax1))), family="rib")
    s = Structure("crossing", [a, b])
    s.meetings = [{"id": "L.1", "what": "lap", "cut_share": 0.5, "joins": [{"line": "A", "at_m": 1.0 + 0.75 * bow}, {"line": "B", "at_m": b.path.length / 2.0}]} | ({"fit": fit} if fit else {})]
    return s


def test_a_lap_cut_to_the_curve_is_not_loose_waits_on_the_maker_and_is_offered_where_a_straight_slot_is_loose():
    cat = a_catalogue()
    slot = _crossing()
    notes = making.send_check(slot, None, None, details=cat)[1]
    (loose,) = [n for n in notes if n["kind"] == "loose"]
    (offer,) = [m for m in loose["moves"] if m["do"] == "join"]
    assert offer["words"].startswith("Cut the notch to the curve: its walls follow B's faces as it drops in square to the floor, not straight sides."), offer["words"]  # the crossing timber named
    if making.join_takes_fit():
        assert offer["command"] == "python -m bower.table join crossing L.1 A@1.4500 B@" + offer["command"].split(" B@")[1].split()[0] + " --what=lap --fit=curve"
    curve = _crossing("curve")
    notes = making.send_check(curve, None, None, details=cat)[1]
    assert not [n for n in notes if n["kind"] == "loose"]
    fits = [n for n in notes if n["kind"] == "curve_fit"]
    assert len(fits) == 2 and all(n["says"] == "unknown" and n["waits_on"] == "maker" for n in fits)  # one notch in each timber
    assert all("five-axis work" in n["text"] and "it leaves no play beside it" in n["text"] for n in fits), [n["text"] for n in fits]
    pa = next(p for p in pieces.of(curve, details=cat) if p["id"] == "A")
    (notch,) = [f for f in pa["making"]["features"]["features"] if f["kind"] == "notch"]
    assert notch["fit"] == "curve" and notch["walls"]["plus"] and notch["walls"]["minus"] and notch["tolerance_mm"] < 0.01 and notch["play_mm"] < 0.05
    assert abs(float(np.linalg.norm(notch["way_in"])) - 1.0) < 1e-6 and notch["not_stated"]
    plain = next(p for p in pieces.of(slot, details=cat) if p["id"] == "A")
    assert "walls" not in next(f for f in plain["making"]["features"]["features"] if f["kind"] == "notch")  # unstated: the straight slot, as before


def _stepped_play(b, walls, n, floor, depth):
    """The play a notch cut to the curve leaves, measured another way: at each of its rows, B's span across at heights in the notch found by halving inside B's solid,
    each carried down the way in to the floor; the row's slot is the widest of those, less B's least span there."""
    up = -np.asarray(walls["way_in"])
    up = up / float(np.dot(up, n))
    most = 0.0
    for s_ in walls["stations_m"]:
        st = b.path.station_at(s_)
        o = np.asarray(st.point)
        across = np.cross(n, np.asarray(st.tangent))
        across /= np.linalg.norm(across)
        k = float(np.dot(up, across))
        spans = []
        for h in np.linspace(0.0, depth, ENVELOPE_LEVELS):
            base = o - float(np.dot(o - floor, n)) * n + h * n
            if not pieces._inside_line(b, base, s_):
                continue
            edge = []
            for sign in (1.0, -1.0):
                lo_, hi_ = 0.0, 0.2
                for _ in range(30):
                    m_ = (lo_ + hi_) / 2.0
                    lo_, hi_ = (m_, hi_) if pieces._inside_line(b, base + sign * m_ * across, s_) else (lo_, m_)
                edge.append(sign * lo_ + float(np.dot(base - floor, across)))
            spans.append((edge[1], edge[0], h))
        if spans:
            slot = max(hi - h * k for _, hi, h in spans) - min(lo - h * k for lo, _, h in spans)
            most = max(most, slot - min(hi - lo for lo, hi, _ in spans))
    return most


ENVELOPE_LEVELS = pieces.ENVELOPE_EDGE + 1


def test_a_notch_cut_to_a_leaning_timber_is_slid_in_along_its_faces_and_leaves_no_play():
    from bower.structure import as_filed

    s = _crossing("curve", bow=0.0, tilt_deg=10.0)
    notch = pieces.lap_notch(s, s.meetings[0], "A")
    walls, n = notch["walls"], np.asarray(notch["normal"])
    off = math.degrees(math.acos(float(np.dot(-np.asarray(walls["way_in"]), n))))
    assert abs(off - 10.0) < 0.2 and abs(walls["off_square_deg"] - off) < 1e-6, off  # about 10 degrees off square
    assert walls["play_m"] < 0.0001 and walls["square_play_m"] > 0.005  # under 0.1 mm, where dropped in square it left over 5
    b = as_filed(s.lines[1])
    thin = replace(b, width=b.width - 0.0004, depth=b.depth - 0.0004)  # B less 0.2 mm all round: what a wall sample on its shadow must stay clear of
    mid = b.path.length / 2.0
    floor0 = np.asarray(notch["centre"])
    way = np.asarray(walls["way_in"])
    assert walls["rows"] * ENVELOPE_LEVELS == len(walls["plus"]) == len(walls["minus"])  # a grid: every height of each row
    for side in ("plus", "minus"):
        for p in walls[side]:
            for t in np.linspace(0.0, 0.3, 61):  # B on its way in, t back along the way in from its place: its wood is above the floor (below it, B's own notch is cut away)
                q = np.asarray(p) + t * way
                assert float(np.dot(q - floor0, n)) < 0.0002 or not pieces._inside_line(thin, q, mid), (side, p, t)
    assert abs(walls["play_m"] - _stepped_play(b, walls, n, floor0, notch["wall_depth_m"])) < 0.0005
    # both pieces' records carry the one way in, each in its own frame: B comes into A's notch along it, A into B's the opposite sense
    cat = a_catalogue()
    recs = {p["id"]: p for p in pieces.of(s, details=cat)}
    site = {}
    for lid, line in (("A", s.lines[0]), ("B", s.lines[1])):
        (f,) = [f for f in recs[lid]["making"]["features"]["features"] if f["kind"] == "notch"]
        _o, rot = pieces.frame(as_filed(line))
        site[lid] = np.asarray(rot).T @ np.asarray(f["way_in"])
        assert abs(f["way_in_off_square_deg"] - 10.0) < 0.2 and f["rows"] * f["per_row"] == len(f["walls"]["plus"])
    assert float(np.dot(site["A"], site["B"])) < -0.9999, site
    fits = [n_ for n_ in making.send_check(s, None, None, details=cat)[1] if n_["kind"] == "curve_fit" and "A" in n_["about"]]
    assert fits and "is slid in 10.0 degrees off square, along the faces of both" in fits[0]["text"] and "it leaves no play beside it" in fits[0]["text"], fits[0]["text"]
    assert pieces.BOTH_WAYS_WORDS in fits[0]["text"]
    plain = _crossing(None, bow=0.0, tilt_deg=10.0)
    # stated as a straight slot it is loose, and the offer to cut it to the curve says the way in it would be cut for and what play would remain, as tried
    (loose,) = [n_ for n_ in making.send_check(plain, None, None, details=cat)[1] if n_["kind"] == "loose" and "A" in n_["about"]]
    (offer,) = [m for m in loose["moves"] if m["do"] == "join"]
    assert "as it is slid in 10.0 degrees off square, along the faces of both, not straight sides." in offer["words"] and pieces.BOTH_WAYS_WORDS in offer["words"], offer["words"]
    # the straight slot is as it was: square walls, dropped in square, its true play (the shadow it drops through, not the 0 its faces at rest give)
    assert abs(pieces.lap_notch(plain, plain.meetings[0], "A")["play_m"] - walls["square_play_m"]) < 0.0005


def test_a_loose_slot_offers_the_cut_to_the_curve_first_then_a_turn_that_stands_the_timber_square_tried_and_said():
    s = _crossing(None, bow=0.0, tilt_deg=10.0)  # B straight, its section leaning 10 degrees across A's run: A's straight slot is loose
    s.cables = [{"id": "C1", "kind": "along", "line": "B", "side": "width+"}]
    was = pieces.making_book
    pieces.making_book = a_book  # the turn is tried by laminate: the test's own book, whether or not this checkout has one
    try:
        (loose,) = [n for n in making.send_check(s, None, None, details=a_catalogue())[1] if n["kind"] == "loose" and "A" in n["about"]]
    finally:
        pieces.making_book = was
    assert [m["do"] for m in loose["moves"]][:2] == ["join", "reshape"], loose["moves"]  # first cut it to the curve, then turn it
    turn = loose["moves"][1]
    assert abs(abs(turn["turn_deg"]) - 10.0) < 0.15 and turn["command"] == f"python -m bower.table reshape crossing B --turn={turn['turn_deg']:.1f}"
    words = turn["words"]
    assert words.startswith(f"Turn B's section {abs(turn['turn_deg']):.1f} degrees about its centre line so it sits square in A's notch: it leans 10.0 degrees there now."), words
    assert "That shows: B's faces turn 10.0 degrees at the notch; to the nearest point of the compass each still looks where it did, and its" in words and "face lies on A's notch floor." in words, words  # what shows
    assert "Cable C1 is fixed to B's faces and turns with it." in words and "Tried by laminate and the meetings check." in words
    # the play it says the straight slot is left with is the play measured with B turned as the command turns it
    s2 = _crossing(None, bow=0.0, tilt_deg=10.0)
    s2.lines = [s2.lines[0], making.turned(s2.lines[1], turn["turn_deg"])]
    after = pieces.lap_notch(s2, s2.meetings[0], "A")["play_m"] * 1000.0
    assert after < 0.1 and abs(turn["play_mm"]["A"] - round(after, 1)) < 1e-9 and "L.1 comes within the fit (0.0 mm in A's notch and 0.0 in B's, where it was 6." in words and "A fit is within 2 mm, this tool's own figure." in words, (after, words)
    # a turn that squares it but leaves the lap loose (the play from its curve) is not offered: the one short sentence says why, with the figures, and the cut to the curve stays
    move, why = making.turn_to_square(_crossing(None, bow=0.3, tilt_deg=10.0), "L.1", "A", a_book())
    assert move is None and re.fullmatch(r"Turning B 9\.\d degrees would square it in A's notch but still leave 6\.1 mm in A's notch: not offered \(a fit is within 2 mm, this tool's own figure\)\.", why), why
    # nor one that would make the laminate's word worse: B bowed across its width and leaning 20 degrees takes less bend in its width than it would squared
    move, why = making.turn_to_square(_crossing(None, bow=0.5, tilt_deg=20.0), "L.1", "A", a_book())
    assert move is None and why.endswith("would square it in A's notch but this check would then say no of it where it says costs: not offered."), why
    # without a making book to try it by, it is said and not offered
    move, why = making.turn_to_square(s, "L.1", "A", None)
    assert move is None and "no making book here to try it against" in why


def _twisted_through_two():
    """B straight along y, its section twisting 40 degrees end to end, lapped by A1 and A2 across it 0.6 m either side of its middle: its two notches want different turns."""
    ax0, ax1 = ((math.sin(math.radians(k)), 0.0, math.cos(math.radians(k))) for k in (-20.0, 20.0))
    p0, p1 = (1.0, -1.0, 0.07), (1.0, 1.0, 0.07)
    b = Member("B", "primary", 0.06, 0.14, BezierPath((Anchor(p0, p0, (1.0, -1.0 / 3.0, 0.07), ax0), Anchor(p1, (1.0, 1.0 / 3.0, 0.07), p1, ax1))), family="rib")
    a1 = replace(_straight_for_shop("A1", (0.0, -0.6, 0.0), (2.0, -0.6, 0.0)), width=0.24)
    a2 = replace(_straight_for_shop("A2", (0.0, 0.6, 0.0), (2.0, 0.6, 0.0)), width=0.24)
    s = Structure("twisted", [a1, a2, b])
    s.meetings = [{"id": f"L.{k}", "what": "lap", "cut_share": 0.5, "joins": [{"line": a, "at_m": 1.0}, {"line": "B", "at_m": at}]} for k, a, at in ((1, "A1", 0.4), (2, "A2", 1.6))]
    return s


def test_no_turn_is_offered_where_two_laps_want_different_turns_or_the_timber_stands_square_and_the_note_says_why():
    s = _twisted_through_two()
    move, why = making.turn_to_square(s, "L.1", "A1", a_book())
    assert move is None and "No turn of B's section is offered: to sit square it would turn" in why and "one turn cannot meet both" in why, why
    assert "Twisting it between the two is not offered: the book holds no figure for how fast a rib's section may turn along it (twist.most_deg_per_m)" in why
    square = _crossing(None, bow=0.6)  # B bowed, its section square to A: the slot is loose from the curve alone
    move, why = making.turn_to_square(square, "L.1", "A", a_book())
    assert move is None and why.startswith("Turning B's section would not help: it stands within 1 degree of square in A's notch already"), why


def test_a_notch_cut_to_a_timber_that_leans_and_twists_leaves_the_play_the_stepping_measure_finds():
    from bower.structure import as_filed

    s = _crossing("curve", bow=0.6, tilt_deg=10.0, twist_deg=20.0)
    notch = pieces.lap_notch(s, s.meetings[0], "A")
    walls, n = notch["walls"], np.asarray(notch["normal"])
    assert walls["off_square_deg"] > 5.0 and 0.0005 < walls["play_m"] < walls["square_play_m"], (walls["off_square_deg"], walls["play_m"], walls["square_play_m"])
    measured = _stepped_play(as_filed(s.lines[1]), walls, n, np.asarray(notch["centre"]), notch["wall_depth_m"])
    assert abs(walls["play_m"] - measured) < 0.0005, (walls["play_m"], measured)
    fits = [n_ for n_ in making.send_check(s, None, None, details=a_catalogue())[1] if n_["kind"] == "curve_fit" and "A" in n_["about"]]
    assert fits and f"curves and twists through the notch, so at most {walls['play_m'] * 1000.0:.1f} mm of play remains beside it" in fits[0]["text"], fits[0]["text"]


def test_a_notch_cut_to_the_curve_is_drawn_from_its_walls_closed_and_says_so_and_a_slot_is_a_box_as_wide_as_its_slot():
    from bower import model

    cat = a_catalogue()
    s = _crossing("curve", bow=0.6, tilt_deg=10.0, twist_deg=20.0)
    raw = model.bodies(s, cat)
    record = model.as_json(raw)
    notches = {b["of"]: b for b in record["bodies"] if b["kind"] == "notch"}
    assert set(notches) == {"A", "B"}
    for lid, b in notches.items():
        assert b["name"] == "notch (cut to the curve)" and b["fit"] == "curve"
        pts = np.asarray(b["positions"]).reshape(-1, 3)
        tris = np.asarray(b["indices"]).reshape(-1, 3)
        edges = {}
        for a, c, d in tris:
            for e in ((a, c), (c, d), (d, a)):
                k = tuple(sorted(int(x) for x in e))
                edges[k] = edges.get(k, 0) + 1
        assert set(edges.values()) == {2}, f"{lid}'s notch is not closed"
        assert model._volume(pts, tris) > 0.0
        piece = next(p for p in pieces.of(s, details=cat) if p["id"] == lid)
        (f,) = [f for f in piece["making"]["features"]["features"] if f["kind"] == "notch"]
        at, _way = model._site(piece["places"][0])
        corners = np.asarray(next(r for r in raw if r["kind"] == "notch" and r["of"] == lid)["positions"])  # as drawn, before the record rounds to 0.1 mm
        for side in ("plus", "minus"):
            for p in f["walls"][side]:  # every wall sample is a corner of the body
                assert float(np.min(np.linalg.norm(corners - at(p), axis=1))) < 1e-9, (lid, side, p)
    plain = _crossing(None, bow=0.6)
    b = next(b for b in model.bodies(plain, cat) if b["kind"] == "notch" and b["of"] == "A")
    assert b["name"] == "notch (straight slot)" and b["fit"] == "slot"
    pts = np.asarray(b["positions"]).reshape(-1, 3)
    notch = pieces.lap_notch(plain, plain.meetings[0], "A")
    wide = float(np.ptp(pts @ np.cross(notch["normal"], notch["run"]) / np.linalg.norm(np.cross(notch["normal"], notch["run"]))))
    assert abs(wide - notch["width_m"]) <= 0.5e-5 + 1e-9, (wide, notch["width_m"])  # the box is the slot the check measures (to the record's 0.01 mm), the play beside the curve included


def test_a_move_elsewhere_on_the_structure_works_out_no_lap_notch_again():
    cat = a_catalogue()
    s = _crossing("curve", bow=0.0, tilt_deg=10.0)
    s.lines.append(_straight_for_shop("C", (0.0, 3.0, 0.0), (2.0, 3.0, 0.0)))  # a timber that meets neither
    making.send_check(s, None, None, details=cat)
    before, benches = {k: v for k, v in pieces.LAP_WORK.items() if k != "grouping"}, A.WORK.get("benches", 0)
    moved = Structure("crossing", s.lines[:2] + [_straight_for_shop("C", (0.0, 3.2, 0.0), (2.5, 3.4, 0.1))])  # C moved and lengthened
    moved.meetings = s.meetings
    making.send_check(moved, None, None, details=cat)
    assert {k: v for k, v in pieces.LAP_WORK.items() if k != "grouping"} == before, (before, pieces.LAP_WORK)  # no notch, no wall, no way in, no one motion worked out again
    assert A.WORK.get("benches", 0) == benches  # and no bench order searched again: the order's grouping is put together from what is kept
    b = s.lines[1]
    nudged = Structure("crossing", [s.lines[0], replace(b, width=b.width + 0.002), s.lines[2]])  # the lap's own timber changed: its notches are worked out again
    nudged.meetings = s.meetings
    making.send_check(nudged, None, None, details=cat)
    assert pieces.LAP_WORK["notch"] == before["notch"] + 2 and pieces.LAP_WORK["way"] == before["way"] + 1 and pieces.LAP_WORK["walls"] == before["walls"] + 2, pieces.LAP_WORK


def test_the_tightest_bend_is_found_at_an_anchor_wherever_the_stations_fall():
    # a curve whose two pieces meet at an anchor with unequal handles bends tighter on one side of it: found there whatever the step
    a0 = Anchor((0.0, 0.0, 0.0), (-0.3, 0.0, 0.0), (0.3, 0.0, 0.0), (0.0, 0.0, 1.0))
    a1 = Anchor((1.0, 0.0, 0.3), (0.9, 0.0, 0.27), (1.5, 0.0, 0.45), (0.0, 0.0, 1.0))
    a2 = Anchor((2.0, 0.0, 0.0), (1.7, 0.0, 0.0), (2.3, 0.0, 0.0), (0.0, 0.0, 1.0))
    line = Member("k", "primary", 0.06, 0.14, BezierPath((a0, a1, a2)), family="rib")
    tight = [max(abs(x["kd"]) for x in making.bends(line, step)) for step in (0.1, 0.07, 0.13, 0.002)]
    assert max(tight) - min(tight) < 0.02 * max(tight), tight


def _threaded(z_a=1.0, z_c=1.0, b_from=-1.0, through=("B",)):
    """Three timbers along y at x = 0, 1 and 2 (60 wide across x, 140 deep up z), and a span from the first to the third at y = 0, stated through the middle one."""
    a = _straight_for_shop("A", (0.0, -1.0, z_a), (0.0, 1.0, z_a))
    b = _straight_for_shop("B", (1.0, b_from, 1.0), (1.0, b_from + 2.0, 1.0))
    c = _straight_for_shop("C", (2.0, -1.0, z_c), (2.0, 1.0, z_c))
    d = _straight_for_shop("D", (1.5, -1.0, 1.6), (1.5, 1.0, 1.6))  # well above the span's line
    s = Structure("threaded", [a, b, c, d])
    s.cables = [{"id": "S1", "kind": "span", "ends": [{"line": "A", "at_m": 1.0}, {"line": "C", "at_m": 1.0}], "diameter_mm": 6, "fixing": "eye-10", "through": list(through), "standing": {"status": "given", "source": "made up for a test"}}]
    return s


def test_a_cable_stated_through_a_timber_gives_that_piece_a_hole_where_it_passes_sized_by_the_book_or_waiting_on_the_maker():
    from bower import model

    s = _threaded(z_c=1.08)  # the span climbs 80 mm: it passes B 40 mm above its centre line
    feats = pieces.machine_features(s, s.lines[1], details=a_catalogue())
    (hole,) = [f for f in feats["features"] if f.get("for") == "S1"]
    assert hole["kind"] == "hole" and hole["threaded"] and hole["through"] == "a cable threaded through" and abs(hole["at_m"] - 1.0) < 1e-3, hole
    assert abs(hole["off_centre_mm"] - 40.0) < 0.5 and {hole["face"], hole["exit_face"]} == {"width+", "width-"} and hole["face"] != hole["exit_face"]
    assert abs(hole["length_mm"] - 60.0 / math.cos(math.atan(0.04))) < 0.5 and hole["diameter_mm"] is None and hole["not_stated"] == ["its diameter"]
    v = np.asarray(hole["exit_mm"]) - np.asarray(hole["entry_mm"])
    assert abs(float(np.linalg.norm(v)) - hole["length_mm"]) < 0.06 and float(np.dot(v / np.linalg.norm(v), hole["axis"])) > 0.9999  # entry to exit along its axis, in the piece's own frame
    (wait,) = [x for x in feats["faults"] if x.get("short") == pieces.SHORT["thread_hole"]]
    assert wait["says"] == "unknown" and wait["waits_on"] == "maker" and "thread_hole_mm" in wait["text"] and "6 mm" in wait["text"]  # no made-up diameter
    (note,) = [n for n in making._send(s, None, a_catalogue())[1] if n.get("kind") == "thread_hole"]
    assert note["about"] == ["S1", "B"] and note["waits_on"] == "maker" and note["short"] and "eye-10" in note["moves"][0]["words"]
    sized = a_catalogue(fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "thread_clearance_mm": 2, "status": "guess", "source": MADE_UP}])
    s = _threaded(z_c=1.04)  # 20 mm above B's centre line: 70 - 20 - 4 = 46 mm of wood above the hole, where 32 mm is asked
    feats = pieces.machine_features(s, s.lines[1], details=sized)
    (hole,) = [f for f in feats["features"] if f.get("for") == "S1"]
    assert hole["diameter_mm"] == 8.0 and not [x for x in feats["faults"] if x.get("for") == "S1"], feats["faults"]  # the cable's 6 mm and the fixing's clearance
    bs = model.bodies(s, sized, found={}, cover={})
    (body,) = [b for b in bs if b["id"] == "B:hole:S1"]
    assert body["kind"] == "hole" and body["threaded"] and body["diameter_stated"]
    assert not [f for m in s.lines if m.id != "B" for f in pieces.machine_features(s, m, details=sized)["features"] if f.get("threaded")]  # nothing on the pieces it is not threaded through


def test_every_key_a_body_carries_is_written_to_the_wire_and_a_threaded_hole_says_so_there():
    from bower import model

    sized = a_catalogue(fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "thread_clearance_mm": 2, "status": "guess", "source": MADE_UP}])
    potted, voice = _potted()
    bodies = (model.bodies(_threaded(z_c=1.04), sized, found={}, cover={}) + model.bodies(_threaded(), a_catalogue(), found={}, cover={})
              + model.bodies(_crossing("curve"), a_catalogue()) + model.bodies(_crossing(), a_catalogue()) + model.bodies(potted, _anchored_catalogue(), found={}, cover=voice))
    for b in bodies:  # every key a body sets is the shape's or one MORE writes: none dropped without a word
        assert set(b) <= set(model.SHAPE) | set(model.MORE), (b["id"], sorted(set(b) - set(model.SHAPE) - set(model.MORE)))
    written = model.as_json(bodies)["bodies"]
    for b, w in zip(bodies, written):
        assert {k: w[k] for k in model.MORE if k in w} == {k: b[k] for k in model.MORE if k in b}, b["id"]  # and read back off the wire as set
    holes = {(w["id"], w["diameter_stated"]) for w in written if w["kind"] == "hole" and w.get("threaded")}
    assert holes == {("B:hole:S1", True), ("B:hole:S1", False)}, holes  # sized by the book, and waiting on the maker
    assert {w.get("name") for w in written if w["kind"] == "notch"} == {"notch (cut to the curve)", "notch (straight slot)"}


def test_a_threaded_hole_is_weighed_as_any_hole_and_a_timber_the_cable_misses_is_a_no_saying_by_how_much():
    sized = a_catalogue(fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "thread_clearance_mm": 2, "status": "guess", "source": MADE_UP}])
    near_end = _threaded(b_from=-0.02)  # B starts 20 mm short of where the span passes: an 8 mm hole is kept 32 mm from an end (four diameters, this tool's own figure)
    faults = pieces.machine_features(near_end, near_end.lines[1], details=sized)["faults"]
    (end,) = [x for x in faults if x.get("for") == "S1"]
    assert end["says"] == "no" and end["threaded"] and end["short"] == pieces.SHORT["end"] and "move it 12 mm in from the end" in end["text"], end["text"]
    (note,) = [n for n in making._send(near_end, None, sized)[1] if "S1" in n["about"]]
    assert note["moves"][0]["words"].startswith("Span S1 so it passes B 12 mm further from its start: the hole is drilled where the cable passes") and not any(m.get("command") for m in note["moves"])
    edge = _threaded(z_a=1.05, z_c=1.05)  # 50 mm above B's centre line: 70 - 50 - 4 = 16 mm of wood above the hole, where 32 is asked
    (side,) = [x for x in pieces.machine_features(edge, edge.lines[1], details=sized)["faults"] if x.get("for") == "S1"]
    assert side["short"] == pieces.SHORT["thread_edge"] and "leaves 16 mm of wood to the side, where 32 mm is asked" in side["text"], side["text"]
    missed = _threaded(through=("B", "D"))
    (miss,) = [x for x in pieces.machine_features(missed, missed.lines[3], details=sized)["faults"] if x.get("for") == "S1"]
    assert miss["says"] == "no" and miss["short"] == pieces.SHORT["thread_miss"] and "misses it by 530 mm" in miss["text"], miss["text"]  # D's underside is 600 - 70 mm above the span
    assert not [f for f in pieces.machine_features(missed, missed.lines[3], details=sized)["features"] if f.get("for") == "S1"]
    (note,) = [n for n in making._send(missed, None, sized)[1] if n.get("kind") == "thread_miss"]
    assert note["about"] == ["S1", "D"] and note["moves"][0]["command"].endswith("restring threaded S1 --through=B")


def _loose_and_in_the_way():
    """A's straight slot loose round B leaning 10 degrees (a turn and a cut to the curve to try), C.2's fixing in A's notch (clear places to search), C.1 along B."""
    s = _crossing(None, bow=0.0, tilt_deg=10.0)
    s.cables = [{"id": "C1", "kind": "along", "line": "B", "side": "width+"},
                {"id": "C.2", "kind": "along", "line": "A", "from_m": 0.2, "to_m": 1.01, "side": "width+", "fixing": "eye-10"}]
    return s


def test_the_maker_s_first_pass_tries_no_cure_marks_what_waits_and_the_pass_with_cures_is_the_whole_answer():
    from bower import structure

    cat = a_catalogue()
    tried = {"turn": 0, "clear": 0, "together": 0}
    was = (pieces.making_book, making.turn_to_square, pieces.clear_place, making._ends_together)

    def counted(name, f):
        def g(*a, **k):
            tried[name] += 1
            return f(*a, **k)
        return g
    pieces.making_book = a_book  # the turn is tried by laminate: the test's own book
    making.turn_to_square, pieces.clear_place, making._ends_together = counted("turn", was[1]), counted("clear", was[2]), counted("together", was[3])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            s = _loose_and_in_the_way()
            folder = Path(tmp) / s.name
            cables, s.cables = s.cables, []
            structure.write(s, folder)  # a working folder to keep in (the cables, short of what a file asks, are the structure's in hand)
            s.cables = cables
            walls = pieces.LAP_WORK["walls"]
            quick = making.send_check(s, None, folder, details=cat, cures=False)
            assert making.send_check.asked and tried == {"turn": 0, "clear": 0, "together": 0} and pieces.LAP_WORK["walls"] == walls  # no trial made: no turn, no clear place, no cut to the curve
            assert not (folder / making.SEND_KEPT_FILE).exists() and (folder / making.SEND_FIRST_FILE).exists()  # a first pass is never kept as the whole answer
            whole = making.send_check(s, None, folder, details=cat)
            assert making.send_check.asked and tried["turn"] >= 1 and tried["clear"] >= 1
            served = making.send_check(s, None, folder, details=cat, cures=False)
            assert not making.send_check.asked and json.dumps(served) == json.dumps(whole)  # the whole answer kept for this state: a first pass takes it
            fresh = making._send(s, folder, cat)  # one whole call, nothing kept
    finally:
        pieces.making_book, making.turn_to_square, pieces.clear_place, making._ends_together = was
    assert json.dumps([whole[0], whole[1]]) == json.dumps(list(fresh))  # with cures: what one whole call gives, to the byte
    ident = lambda n: (n["check"], n.get("kind"), tuple(sorted(n["about"])))  # noqa: E731
    pend = [n for n in quick[1] if n.get(making.CURES_KEY) == making.CURES_NOT_YET]
    assert quick[1] and pend and sorted(n["kind"] for n in pend) == ["cable_in_way", "loose"], [n["kind"] for n in pend]
    assert {ident(n) for n in quick[1]} == {ident(n) for n in whole[1]} and quick[0] == whole[0]  # the same notes, by identity
    by = {ident(n): n for n in whole[1]}
    for n in quick[1]:
        w = by[ident(n)]
        assert n["says"] == w["says"] and n.get("short") == w.get("short") and n["waits_on"] == w["waits_on"]
        if n in pend:
            assert not n["moves"] and w["moves"], (n["kind"], n["moves"])  # only its plain moves (here none); the whole answer has its cures
        else:
            assert n == w
    loose = next(n for n in pend if n["kind"] == "loose")
    assert "would square it" not in loose["text"] and "curve_play_mm" not in json.dumps(loose)
    way = next(n for n in pend if n["kind"] == "cable_in_way")
    assert way["text"].startswith("C.2: its fixing at A@1.010 m: ") and "nearest clear places" not in way["text"] and "nearest clear places" in by[ident(way)]["text"]
    assert not any(making.CURES_KEY in n for n in whole[1])
    # cables whose only trouble is an end: each its own note in both passes (a note is about one thing); with the cures, the one move that moves them together hangs on each
    a = _straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0))
    b = _straight_for_shop("B", (0.0, 1.0, 0.0), (2.0, 1.0, 0.0))
    two = Structure("two", [a, b])
    two.cables = [{"id": f"{x}.c1", "kind": "along", "line": x, "from_m": 0.0, "to_m": None, "side": "width+", "fixing": "eye-10"} for x in ("A", "B")]
    firsts = [n for n in making.send_check(two, None, None, details=cat, cures=False)[1] if n["kind"].startswith("cable")]
    assert sorted(n["about"][0] for n in firsts) == ["A.c1", "B.c1"] and all(n["kind"] == "cable_in_way" and not n["moves"] and n[making.CURES_KEY] == making.CURES_NOT_YET for n in firsts)
    assert firsts[0]["text"] == "A.c1: both its fixings sit too near A's ends"
    wholes = [n for n in making.send_check(two, None, None, details=cat)[1] if n["kind"].startswith("cable")]
    assert {ident(n) for n in wholes} == {ident(n) for n in firsts} and all(n["kind"] == "cable_in_way" for n in wholes)
    assert len({tuple(m["commands"]) for n in wholes for m in n["moves"]}) == 1  # one move, the same on each


def test_a_hole_drilled_far_off_square_or_longer_than_its_timber_is_deep_says_the_book_holds_no_figure_in_its_one_unknown():
    unsized, sized = a_catalogue(), a_catalogue(fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "thread_hole_mm": 8, "status": "guess", "source": MADE_UP}])
    was = pieces.making_book
    pieces.making_book = lambda: None  # no making book: neither drill figure is held, whatever this checkout has
    try:
        square = making._send(_threaded(), None, sized)[1]
        assert square and not [n for n in square if "B" in n["about"] and "drill." in n["text"]]  # square through B, and no longer than B is deep: nothing said
        skew = _threaded()
        skew.cables[0]["ends"][1]["at_m"] = 1.8  # the span runs 0.8 m across in 2 m: through B about 22 degrees off square, and longer than B is wide
        (hole,) = [f for f in pieces.machine_features(skew, skew.lines[1], details=sized)["features"] if f.get("for") == "S1"]
        assert abs(hole["from_square_deg"] - math.degrees(math.atan(0.4))) < 0.5 and hole["depth_mm"] > 61.0 and hole["drilled"]["off_square_deg"] == hole["from_square_deg"]
        on_b = [n for n in making._send(skew, None, sized)[1] if "B" in n["about"] and n["says"] in ("unknown", "no")]
        (one,) = on_b  # its one unknown, waiting on the maker: the size is given, so the drilling is it
        assert one["kind"] == "drilled" and one["waits_on"] == "maker" and one["short"] == pieces.SHORT["drilled"]
        assert one["text"].startswith("B: the hole for S1 at 1.40 m is drilled 22 degrees off square to its width+ face and runs 65 mm through wood 60 mm deep") and "drill.most_off_square_deg" in one["text"] and "drill.longest_mm" in one["text"], one["text"]
        assert "this tool's own figure" in one["text"] and one["about"] == ["S1", "B"] and one["figures"]["drilled"]["off_square_deg"] == hole["from_square_deg"]  # about one hole: its cable and its timber
        ends = [n for n in making._send(skew, None, sized)[1] if n["kind"] == "drilled"]
        assert sorted(tuple(n["about"]) for n in ends) == [("S1", "A"), ("S1", "B"), ("S1", "C")]  # the span's two end holes leave A and C skew: each hole its own note, never one note of them all
        (thread,) = [n for n in making._send(skew, None, unsized)[1] if "B" in n["about"] and n["says"] in ("unknown", "no")]  # no size given: the size and the drilling are one unknown
        assert thread["kind"] == "thread_hole" and "has no diameter" in thread["text"] and "It is drilled 22 degrees off square to its width+ face and runs 65 mm through wood 60 mm deep" in thread["text"] and "drill.longest_mm" in thread["text"], thread["text"]
        assert one["missing"] == list(pieces.DRILL_FIGURES) and thread["missing"] == ["fixings.eye-10.thread_hole_mm", *pieces.DRILL_FIGURES]  # what the books lack, as a field (third designer's trial, B5)
        assert all(isinstance(n.get("missing"), list) for n in making._send(skew, None, unsized)[1])  # every note carries it, empty where nothing is lacking
        pieces.making_book = lambda: a_book(**{"drill.most_off_square_deg": 30, "drill.longest_mm": 400})  # a book that allows it: nothing said
        assert not [n for n in making._send(skew, None, sized)[1] if n["kind"] == "drilled"]
        pieces.making_book = lambda: a_book(**{"drill.most_off_square_deg": 10, "drill.longest_mm": 400})  # one that does not: a no, past its figure
        (no,) = [n for n in making._send(skew, None, sized)[1] if n["kind"] == "drilled" and "B" in n["about"]]
        assert no["says"] == "no" and "more than the 10 degrees off square the making book allows a drill" in no["text"], no["text"]
        assert no["missing"] == []
    finally:
        pieces.making_book = was


def test_a_bare_tie_whose_hole_is_skew_is_two_notes_its_fixing_and_its_drilling_each_naming_what_its_book_lacks():
    """Third designer's trial B5: a tie's fixing not stated and the skew hole it needs are two things, two notes, each with `missing` as a field, so the table never reads
    the drill's figures off a tie's words and prints them on the tie's row."""
    s = _tied_to_a_wall()
    for t in s.ties:
        t["point"] = [t["point"][0] + 0.4, t["point"][1], t["point"][2]]  # each tie leaves A about 42 degrees off square
    was = pieces.making_book
    pieces.making_book = lambda: None
    try:
        notes = making._send(s, None, a_catalogue())[1]
    finally:
        pieces.making_book = was
    for tid in ("T1", "T2", "T3"):
        (fix,) = [n for n in notes if n["about"] == [tid] and n["kind"] == "tie_fixing"]
        assert fix["missing"] == ["anchors"] and "drill" not in fix["text"], fix
        drilled = [n for n in notes if tid in n["about"] and n["kind"] == "drilled"]
        assert len(drilled) == 1 and drilled[0]["missing"] == list(pieces.DRILL_FIGURES) and drilled[0]["waits_on"] == "maker", drilled


def _figures_said_hold(n: dict, book_words=("book",)) -> None:
    """Every figure a note names for the table is in its figures, has words and a unit; a limit given is named in the words as a book's."""
    said = n.get("figures_said") or {}
    for k, v in said.items():
        assert k in n["figures"] and isinstance(n["figures"][k], (int, float)), (k, n["figures"])
        assert v.get("words") and v.get("unit") and v.get("worse") in (None, "higher", "lower"), v
        if "limit" in v:
            assert isinstance(v["limit"], (int, float)) and any(w in v["words"] for w in book_words), v


def test_the_figures_a_designer_reads_are_named_for_the_table_and_a_limit_is_always_the_book_s():
    book = a_book()
    found = making.check(_alone(_arc(radius=2.4), _arc(radius=6.0, name="b")), book)[1]
    lam = _laminate_note(found, "a")
    said = lam["figures_said"]
    assert {"radius_deep_m", "glue_lines", "lamellae", "tightest_at_m"} <= set(said) and said["radius_deep_m"]["worse"] == "lower" and "worse" not in said["tightest_at_m"]
    assert said["radius_deep_m"]["limit"] == lam["figures"]["deep"]["fine_from_radius_m"] and lam["figures"]["radius_deep_m"] == lam["figures"]["deep"]["radius_m"]
    (count,) = [n for n in found if n["check"] == making.COUNT]
    for n in [n for n in found if n["check"] == making.LAMINATE] + [count]:
        _figures_said_hold(n)
    assert not [n for n in found if n["check"] not in (making.LAMINATE, making.COUNT) and n.get("figures_said")]  # off everything else
    sized = a_catalogue(fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "thread_hole_mm": 8, "status": "guess", "source": MADE_UP}])
    skew = _threaded()
    skew.cables[0]["ends"][1]["at_m"] = 1.8
    was = pieces.making_book
    try:
        for held, limit in ((None, None), (a_book(**{"drill.most_off_square_deg": 10, "drill.longest_mm": 400}), 10)):
            pieces.making_book = lambda held=held: held
            (one,) = [n for n in making._send(skew, None, sized)[1] if n["kind"] == "drilled" and "B" in n["about"]]
            assert set(one["figures_said"]) == {"off_square_deg", "length_mm"} and one["figures"]["off_square_deg"] == one["figures"]["drilled"]["off_square_deg"]
            assert one["figures_said"]["off_square_deg"].get("limit") == limit  # only the book's figure, never one of this tool's
            _figures_said_hold(one, ("making book",))
    finally:
        pieces.making_book = was


def _two_shop_pieces_and_a_span():
    """Two shop pieces, each a post P (Q) lapped across two leaning beams, 5 m apart, and a span from P to Q: as on the walk's screen after `span S21 P2@1.5 P4@1.5`."""
    import test_assembly as TA

    one, two = TA.a_post_across_two_leaning_beams(), TA.a_post_across_two_leaning_beams()
    shift = lambda p: (p[0] + 5.0, p[1], p[2])  # noqa: E731
    names = {"A1": "B1", "A2": "B2", "P": "Q"}
    moved = [replace(m, id=names[m.id], path=BezierPath(tuple(Anchor(shift(a.co), shift(a.handle_left), shift(a.handle_right), a.depth_axis) for a in m.path.anchors))) for m in two.lines]
    s = Structure("two-pieces", one.lines + moved)
    s.meetings = one.meetings + [dict(m, id=m["id"].replace("L.", "M."), joins=[dict(j, line=names[j["line"]]) for j in m["joins"]]) for m in two.meetings]
    s.cables = [{"id": "S1", "kind": "span", "ends": [{"line": "P", "at_m": 1.0}, {"line": "Q", "at_m": 1.0}]}]
    return s


def test_two_shop_pieces_joined_by_a_span_are_drawn_and_sent_and_one_thread_s_order_never_refuses_another_s_cut():
    import threading

    from bower import model

    s = _two_shop_pieces_and_a_span()
    assert pieces.CUT_RAISES  # the guard raises here: were it reached, this would fail
    bs = model.bodies(s, a_catalogue())
    assert bs and sum(1 for b in bs if b["kind"] == "notch") == 8 and "notches" not in bs.extras  # every lap's two notches, as the order cuts them
    notes = making._send(s, None, a_catalogue())[1]
    assert notes and not [n for n in notes if n.get("kind") == "cut_unknown"]
    # the page makes the model in a thread of its own while a look works out the order in another: the one's guard is not the other's
    held, done = threading.Event(), threading.Event()

    def ordering():
        pieces._GROUPING.append("assembly.together, in another thread")
        held.set()
        done.wait(60)
        pieces._GROUPING.pop()

    other = threading.Thread(target=ordering)
    other.start()
    try:
        held.wait(60)
        pieces._CUT_KEPT.clear()
        assert sum(1 for b in model.bodies(s, a_catalogue()) if b["kind"] == "notch") == 8
    finally:
        done.set()
        other.join()
    assert not pieces._GROUPING


def test_a_lap_whose_cut_cannot_be_worked_out_is_cut_for_itself_and_said_and_the_rest_is_drawn_and_sent():
    from bower import model

    s = _two_shop_pieces_and_a_span()
    was = pieces.cut_ways

    def refuses(s_):
        raise pieces.CutAsked("The cut of a lap (pieces.cut_ways) was asked for by a test while the order's grouping is being worked out")

    pieces.cut_ways = refuses
    try:
        try:
            model.bodies(s, a_catalogue())
            raise AssertionError("inside the tests the guard must raise")
        except pieces.CutAsked:
            pass
        pieces.CUT_RAISES = False  # as at the page
        bs = model.bodies(s, a_catalogue())
        notes = making._send(s, None, a_catalogue())[1]
    finally:
        pieces.cut_ways, pieces.CUT_RAISES = was, True
    kinds = {b["kind"] for b in bs}
    assert {"timber", "notch", "cable"} <= kinds and sum(1 for b in bs if b["kind"] == "timber") == 6  # every timber drawn, and each notch as cut for its lap alone
    assert bs.extras["notches"].startswith("drawn as this tool could, not as the order cuts them: L.1 on A1: this tool could not work out how the order brings its timbers together (CutAsked: ")
    unknown = [n for n in notes if n.get("kind") == "cut_unknown"]
    assert len(unknown) == 8 and all(n["says"] == "unknown" and n["short"] == pieces.SHORT["cut_unknown"] and len(n["about"]) == 2 for n in unknown)
    assert len({(n["check"], n["kind"], tuple(sorted(n["about"]))) for n in unknown}) == 8  # one note a notch, each its own
    assert "its notch is given as cut for the lap alone" in unknown[0]["text"] and "this tool's own fault, not the design's" in unknown[0]["text"]


def test_a_turn_tried_on_one_timber_searches_only_its_own_piece_s_bench_and_works_out_again_only_the_steps_that_lay_it():
    import test_assembly as TA

    one = TA.a_post_across_two_leaning_beams(deg=10.0, fit="slot")
    s = _two_shop_pieces_and_a_span()
    s.lines = one.lines + s.lines[3:]
    s.meetings = [dict(m, fit="slot") for m in s.meetings]
    pieces.cut_ways(s)  # the design's own state worked out first, as the first pass does
    before, searched, was = set(A._STEP_KEPT), [], A.bench_order

    def counted(s_, group, shop, down):
        searched.append((tuple(group), tuple(sorted(m.id for m in s_.lines)) + tuple(sorted(str(m.get("id")) for m in s_.meetings))))
        return was(s_, group, shop, down)
    A.bench_order = counted
    try:
        move, why = making.turn_to_square(s, "L.1", "P", a_book())  # A1 turned: it laps P alone
    finally:
        A.bench_order = was
    assert move is not None or why.startswith("Turning A1"), why  # the trial was made
    whole = tuple(sorted(m.id for m in s.lines)) + tuple(sorted(m["id"] for m in s.meetings))
    assert searched and all("B1" not in g for g, _ in searched)  # the other piece's bench is taken up as it was
    assert len({g for g, lines in searched if lines == whole}) == 1  # on the structure tried, one bench order searched: A1's piece (both ways up); the meetings check's own part of the structure (its meetings of A1 only) is its own
    fresh = [k for k in A._STEP_KEPT if k not in before]
    assert fresh and all(k[0] == "A1" or any(mid == "L.1" for mid, _ in k[1]) for k in fresh), fresh  # only the steps that lay A1 or lay a timber onto it


def _three_bolts_record():
    """The raw book of details the table reads (M10, M12, M16 at the usual rule), made in the test."""
    rule = "made up for a test: four diameters to a side, seven to an end, five between bolts"
    return {"schema": pieces.DETAILS_SCHEMA, "name": "a test's details", "fixings": [], "shoes": [],
            "bolts": [{"id": f"M{d}", "hole_mm": d + 1, "washer_mm": 3 * d, "edge_mm": 4 * d, "end_mm": 7 * d, "spacing_mm": 5 * d, "status": "guess", "source": rule} for d in (10, 12, 16)]}


def _taken(folder, command, record):
    """A command a note offers, taken as the table takes it, with the test's book of details handed to the table."""
    import shlex

    from bower import structure, table

    words = [w.strip("'\"") for w in shlex.split(command, posix=False)]  # a Windows folder keeps its backslashes
    assert words[:3] == ["python", "-m", "bower.table"], command
    was = table.details_book
    table.details_book = lambda: record
    try:
        table._move(words[3:])
    finally:
        table.details_book = was
    return structure.read(folder, sound=False)


def test_a_binding_made_on_site_offers_the_catalogue_s_bolts_that_fit_and_taking_one_leaves_no_note_and_holes_on_both_timbers():
    from bower import structure

    record = _three_bolts_record()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "details.json"
        p.write_text(json.dumps(record), encoding="utf-8")
        details = pieces.read_details(p)
        s = _bound_side_by_side()
        s.lines = [replace(m, depth=0.10) for m in s.lines]  # 100 mm deep: 50 mm of wood each side of a bolt across their widths
        s.meetings = [dict(s.meetings[0], made="site", over_m=0.6)]  # made on site to carry the two apart: nothing is glued there
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        notes = making.send_check(s, folder=folder, details=details)[1]
        (note,) = [n for n in notes if n["kind"] == "binding_unstated"]
        assert note["about"] == ["MT.1"] and note["waits_on"] == "designer" and "made on site" in note["text"] and "nothing is glued but in the shop" in note["text"]
        bolts = [m for m in note["moves"] if m.get("command") and "--with=" in m["command"]]
        assert bolts and all(BOLT in m["words"] for m in bolts for BOLT in ("fit the wood (room for", "the load is an engineer's to say"))
        offered = {re.search(r"--with=(\w+)", m["command"]).group(1) for m in bolts}
        assert offered == {"M10", "M12"}  # M16 wants 64 mm of wood each side of its middle, and has 50
        for bid in offered:  # what is offered fits, tried as the holes are judged; what is not, does not
            assert pieces.bolt_holes(s, dict(s.meetings[0], **{"with": bid, "count": 2}), details)["fits"] is True
        assert not pieces.bolt_holes(s, dict(s.meetings[0], **{"with": "M16", "count": 1}), details)["fits"]
        assert not any(m.get("command") and "--uncut" in m["command"] for m in note["moves"]) or making.join_takes_uncut()
        shop = [m for m in note["moves"] if m.get("command", "").endswith("--made=shop")]
        assert len(shop) == 1 and shop[0]["words"].startswith("Put it together in the shop instead") and "then travel as one piece" in shop[0]["words"], shop  # where it is put together, and what travelling joined makes
        box = shop[0]["piece_box_m"]
        assert len(box) == 3 and box == sorted(box, reverse=True) and f"{box[0]:.2f} by {box[1]:.2f} by {box[2]:.2f} m (the travel check's box)" in shop[0]["words"]
        s2 = _taken(folder, bolts[0]["command"], record)
        assert s2.meetings[0]["made"] == "site" and s2.meetings[0]["with"] in offered and s2.meetings[0]["count"] == 2
        after = making.send_check(s2, folder=folder, details=details)[1]
        assert not [n for n in after if "MT.1" in n["about"] and n["says"] in ("no", "unknown") and n["check"] == making.SEND], [n["text"] for n in after if "MT.1" in n["about"]]
        for piece in pieces.of(s2, details=details):  # what the binding leaves on each timber: its bolts' holes
            holes = [f for f in piece["making"]["features"]["features"] if f["kind"] == "hole" and f["for"] == "MT.1"]
            assert len(holes) == 2 and all(f["through"] == "a bolt" for f in holes)


def test_a_binding_s_bolts_are_laid_clear_of_a_hole_already_in_the_stretch_and_taking_the_offer_makes_no_new_no():
    """A cable's end fixing sits in the stretch where the two are bound: spread evenly, a bolt would fall 20 mm from it. The bolts are laid where they keep the catalogue's
    edge, end and spacing distances from the wood and from that hole, so the offer, taken, leaves no "too near" no (nor any other new no of the maker's)."""
    from bower import structure

    record = dict(_three_bolts_record(), fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP}])
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "details.json"
        p.write_text(json.dumps(record), encoding="utf-8")
        details = pieces.read_details(p)
        s = _bound_side_by_side()
        s.lines = [replace(m, depth=0.10) for m in s.lines]
        s.meetings = [dict(s.meetings[0], made="site", over_m=0.6)]  # bound over B 0.7 to 1.3 m: two bolts spread evenly would go at 0.85 and 1.15 m
        s.cables = [{"id": "C.1", "kind": "along", "line": "B", "from_m": 1.17, "to_m": 1.9, "side": "depth+", "fixing": "eye-10",
                     "off_m": 0.01, "diameter_mm": 5, "standing": {"status": "given", "source": "made up for a test"}}]
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        before = {(n["kind"], tuple(n["about"])) for n in making.send_check(s, folder=folder, details=details, cures=False)[1] if n["says"] == "no"}
        notes = making.send_check(s, folder=folder, details=details)[1]
        (note,) = [n for n in notes if n["kind"] == "binding_unstated"]
        bolts = [m for m in note["moves"] if m.get("command") and "--with=" in m["command"]]
        assert bolts and not [m for m in note["moves"] if "would make a new no" in m["words"]], [m["words"] for m in note["moves"]]
        for m in bolts:
            bid = re.search(r"--with=(\w+)", m["command"]).group(1)
            entry = next(b for b in record["bolts"] if b["id"] == bid)
            h = pieces.bolt_holes(s, dict(s.meetings[0], **{"with": bid, "count": 2}), details)
            assert h["fits"] is True and h["clear"] is True and h["edge_mm"] >= entry["edge_mm"] - 1e-6, h  # still the catalogue's edge and end distances
            on_b = sorted(f["at_m"] for f in pieces.machine_features(replace(s, meetings=[dict(s.meetings[0], **{"with": bid, "count": 2})]), s.lines[1], details=details)["features"] if f["for"] == "MT.1")
            assert len(on_b) == 2 and on_b[1] - on_b[0] >= entry["spacing_mm"] / 1000.0 - 1e-4 and 1.17 - on_b[1] >= entry["spacing_mm"] / 1000.0 - 1e-4, on_b  # its spacing from each other and from the cable's hole
            fresh = Path(tmp) / bid / s.name  # each offer taken on its own copy
            structure.write(s, fresh)
            s2 = _taken(fresh, m["command"].replace(str(folder), str(fresh)), record)
            assert s2.meetings[0]["with"] == bid
            after = {(n["kind"], tuple(n["about"])) for n in making.send_check(s2, folder=fresh, details=details, cures=False)[1] if n["says"] == "no"}
            assert not after - before, after - before
        assert pieces.BOLT_WORK["cleared"] > 0


def test_two_holes_too_near_each_other_offer_the_cable_s_end_or_the_meeting_moved_as_commands_each_tried():
    """Three M10 over the 0.24 m where two timbers are bound, and a cable's fixing at the middle bolt's place: no layout of three keeps clear of it, so the clash stands. Moving
    the cable's end (a restring) or the meeting (a join restated with its places) is each offered as a command, made on a copy first, and taken leaves no clash and no new no."""
    record = dict(_three_bolts_record(), fixings=[{"id": "eye-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP}])
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "details.json"
        p.write_text(json.dumps(record), encoding="utf-8")
        details = pieces.read_details(p)
        s = _bound_side_by_side()
        s.lines = [replace(m, depth=0.10) for m in s.lines]
        s.meetings = [dict(s.meetings[0], made="site", over_m=0.24, **{"with": "M10", "count": 3})]
        s.cables = [{"id": "C.1", "kind": "along", "line": "B", "from_m": 1.0, "to_m": 1.9, "side": "depth+", "fixing": "eye-10", "off_m": 0.01, "diameter_mm": 5, "standing": {"status": "given", "source": MADE_UP}}]
        h = pieces.bolt_holes(s, s.meetings[0], details)
        assert h["fits"] is True and h["clear"] is False and h["in_way"] == ["C.1 on B"] and h["clear_count"] == 2
        was = making.CLASH_WORK["tried"]
        first = [n for n in making._send(s, None, details, cures=False)[1] if n["kind"] == "holes"]
        assert len(first) == 1 and not [m for m in first[0]["moves"] if m.get("command")] and first[0].get(making.CURES_KEY) == making.CURES_NOT_YET and making.CLASH_WORK["tried"] == was  # a first pass tries nothing
        (no,) = [n for n in making._send(s, None, details)[1] if n["kind"] == "holes"]
        assert (no["check"], no["kind"], no["about"]) == (first[0]["check"], first[0]["kind"], first[0]["about"]) and making.CLASH_WORK["tried"] - was >= 2
        commands = [m["command"] for m in no["moves"] if m.get("command")]
        assert commands == ["python -m bower.table restring bound C.1 --from=1.0500", "python -m bower.table join bound MT.1 A@1.0500 B@1.0500 --what=bound"], commands
        for s2 in (replace(s, cables=[dict(s.cables[0], from_m=1.05)]), replace(s, meetings=[dict(s.meetings[0], joins=[{"line": "A", "at_m": 1.05}, {"line": "B", "at_m": 1.05}])])):
            assert not [n for n in making._send(s2, None, details, cures=False)[1] if n["says"] == "no"]  # taken: no clash, and no other no


def test_a_splice_says_plainly_the_tool_cannot_state_its_cut_yet_and_names_the_fabricator_s_three_ways():
    s = Structure("spliced", [_straight_for_shop("P", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), _straight_for_shop("Q", (0.7, 0.0, 0.0), (1.7, 0.0, 0.0))])
    s.meetings = [{"id": "MT.1", "what": "splice", "joins": [{"line": "P", "at_m": 0.85}, {"line": "Q", "at_m": 0.15}]}]
    (n,) = [n for n in making._send(s, None, a_catalogue())[1] if "MT.1" in n["about"]]
    assert n["kind"] == "splice_unstated" and n["says"] == "unknown" and n["waits_on"] == "tool" and not n["moves"]  # a gap of this tool's own: no one else is waited on, no move pretends
    assert "This tool cannot state how a splice is cut yet" in n["text"] and all(w in n["text"] for w in ("a glued scarf", "a halved splice", "plates bolted through", "one plate in a slot")), n["text"]


def _bolted_crossing(width):
    """A crosses under B, square, their faces touching, stated bolted with no bolt named."""
    a = replace(_straight_for_shop("A", (0.0, 0.0, 0.0), (2.0, 0.0, 0.0)), width=width)
    b = replace(_straight_for_shop("B", (1.0, -1.0, 0.1401), (1.0, 1.0, 0.1401)), width=width)
    s = Structure("cross", [a, b])
    s.meetings = [{"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": 1.0}, {"line": "B", "at_m": 1.0}]}]
    return s


def test_a_meeting_whose_bolts_are_not_stated_offers_the_catalogue_s_bolts_that_fit_and_where_none_does_says_what_would():
    from bower import structure

    record = _three_bolts_record()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "details.json"
        p.write_text(json.dumps(record), encoding="utf-8")
        details = pieces.read_details(p)
        s = _bolted_crossing(0.12)  # 60 mm of wood each side of the bolt: M10 (40) and M12 (48) fit, M16 (64) does not
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        (note,) = [n for n in making.send_check(s, folder=folder, details=details)[1] if n["kind"] == "bolts_unstated"]
        bolts = [m for m in note["moves"] if m.get("command")]
        assert bolts and {re.search(r"--with=(\w+)", m["command"]).group(1) for m in bolts} == {"M10", "M12"}
        assert all("<" not in m["command"] and "fits the wood" in m["words"] and "an engineer's to say" in m["words"] for m in bolts)
        assert note["figures"]["bolts_fit"] == [{"bolt": "M10", "most": 1}, {"bolt": "M12", "most": 1}]
        s2 = _taken(folder, bolts[-1]["command"], record)
        assert s2.meetings[0]["with"] == "M12" and s2.meetings[0]["count"] == 1
        after = [n for n in making.send_check(s2, folder=folder, details=details)[1] if "MT.1" in n["about"] and n["says"] in ("no", "unknown")]
        assert not after, [n["text"] for n in after]
        narrow = _bolted_crossing(0.06)  # 30 mm each side: no bolt the book holds fits
        folder = Path(tmp) / "narrow" / narrow.name
        structure.write(narrow, folder)
        first = [n for n in making.send_check(narrow, folder=folder, details=details, cures=False)[1] if n["kind"] == "bolts_unstated"]
        (note,) = [n for n in making.send_check(narrow, folder=folder, details=details)[1] if n["kind"] == "bolts_unstated"]
        assert first and first[0].get(making.CURES_KEY) == making.CURES_NOT_YET  # the wider section is a trial: only in the pass with cures
        assert "No bolt in the book of details fits here: " in note["text"] and "even the smallest bolt the book holds, M10, wants 40 mm" in note["text"], note["text"]
        (widen,) = note["moves"]
        assert widen["commands"][-1].endswith("--with=M10 --count=1") and all(" reshape " in c for c in widen["commands"][:-1])
        s3 = narrow
        for c in widen["commands"]:
            s3 = _taken(folder, c, record)
        after = [n for n in making.send_check(s3, folder=folder, details=details)[1] if "MT.1" in n["about"] and n["says"] in ("no", "unknown")]
        assert not after, [n["text"] for n in after]


def test_a_restring_that_would_leave_a_cable_short_of_its_cover_want_is_offered_alone_saying_what_it_breaks_and_the_note_is_a_decision():
    from bower import structure

    record = _three_bolts_record() | {"fixings": [{"id": "eye-bolt-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP}]}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "details.json"
        p.write_text(json.dumps(record), encoding="utf-8")
        details = pieces.read_details(p)
        s = Structure("post", [_straight_for_shop("P", (0.0, 0.0, 0.0), (3.0, 0.0, 0.0))])
        s.phases = [{"id": "y3", "name": "Year 3", "year": 3}]
        s.cables = [{"id": "P.c1", "kind": "along", "line": "P", "from_m": 0.0, "to_m": None, "side": "width+", "off_m": 0.05, "diameter_mm": 6.0, "fixing": "eye-bolt-10", "standing": {"status": "guess", "source": MADE_UP}}]
        s.wants = [{"id": "covP", "what": "cover", "of": "P.c1", "by": "y3", "least": 3.0, "most": None, "note": "covered to its end"}]  # to its very end: both fixings at the ends
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        s = structure.read(folder, sound=False)
        (note,) = [n for n in making.send_check(s, folder=folder, details=details)[1] if n["kind"] == "cable_in_way"]
        assert not any(" want " in c for m in note["moves"] for c in [m.get("command") or ""] + list(m.get("commands") or []))  # nothing ever offers changing a want
        (move,) = [m for m in note["moves"] if m.get("command")]
        assert " restring " in move["command"] and "commands" not in move
        d = note["decision"]
        assert d["between"] == ["P.c1", "covP"] and d["want"] == "covP" and d["least_m"] == 3.0 and d["would_m"] < 3.0
        assert f"it breaks covP, which asks at least 3.00 m by y3, by {3.0 - d['would_m']:.2f} m" in move["words"], move["words"]
        assert "it is yours to say whether the cable shortens or the want gives; this tool does not offer changing what the design is for" in note["text"]
        assert "states it first with `want`" in note["text"] and "this tool's own figure" in note["text"] and "end_mm" in note["text"]


def test_a_cable_s_fixing_and_a_bolt_the_book_does_not_hold_each_offer_the_book_s_own_as_commands_that_clear_them():
    from bower import structure

    record = _three_bolts_record() | {"fixings": [{"id": "eye-bolt-10", "what": "an eye bolt", "hole_mm": 11, "through": True, "status": "guess", "source": MADE_UP}]}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "details.json"
        p.write_text(json.dumps(record), encoding="utf-8")
        details = pieces.read_details(p)
        s = _bolted_crossing(0.12)
        s.meetings = [dict(s.meetings[0], **{"with": "M14", "count": 1})]  # a bolt the book does not hold
        s.cables = [{"id": "A.c1", "kind": "along", "line": "A", "from_m": 0.3, "to_m": 0.8, "side": "width+", "off_m": 0.05, "diameter_mm": 6.0, "standing": {"status": "guess", "source": MADE_UP}}]
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        s = structure.read(folder, sound=False)
        notes = making.send_check(s, folder=folder, details=details)[1]
        for kind, about in (("bolt_unknown", "MT.1"), ("cable_fixing", "A.c1")):  # a cable with no face cannot be written: its note is for a structure read unsound
            (note,) = [n for n in notes if n["kind"] == kind]
            commands = [m["command"] for m in note["moves"] if m.get("command")]
            assert commands and not any("<" in c for c in commands), (kind, note["moves"])
            s = _taken(folder, commands[0], record)
            notes = making.send_check(s, folder=folder, details=details)[1]
            assert not [n for n in notes if n["kind"] == kind and about in n["about"]], kind
        assert s.meetings[0]["with"] == "M10" and s.cables[0]["fixing"] == "eye-bolt-10"


NO_SCIPY_LOOK = r'''
import sys
sys.modules["scipy"] = None  # as Blender's own Python: no scipy, and nothing the table's own process imports may need it
sys.modules["scipy.optimize"] = None
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from dataclasses import replace
from bower import making, model, pieces, assembly
import test_making as TM, test_assembly as TA
assert not making.has_scipy()
s = TA.a_post_across_two_leaning_beams(made="site")  # a site lap too, so the order is worked out for the cut
s.lines = s.lines + [replace(TM._bent_once(), id="R")]
s.name = "noscipy"
found = making.check(s, TM.a_book(), folder=None)
assert any(making.NO_SCIPY_WORDS in n["text"] for n in found[1]), [n["text"] for n in found[1]]
assert not any(m["do"] == "ease" and m.get("command") for n in found[1] for m in n["moves"])
first, whole = making.send_check(s, details=TM.a_hedgescreen_details(), cures=False), making.send_check(s, details=TM.a_hedgescreen_details())
from bower import meetings
meetings.check(s)  # the meetings check asks each lap's notch as the order cuts it (notch_of -> lap_notch)
assert not any(n.get("kind") == "cut_unknown" for n in whole[1])  # the shop's bench order needs numpy alone: the cut is the same as outside Blender
two = TA.a_post_across_two_leaning_beams()  # P makes both laps on site: which laps one lift makes together is read off the order's solves, which need scipy
two.meetings = [dict(m, made="site") for m in two.meetings]
pieces.CUT_RAISES = False  # as the table runs: a cut that cannot be worked out is said on the note, never an error
said = [n for n in making.send_check(two, details=TM.a_hedgescreen_details())[1] if n.get("kind") == "cut_unknown"]
assert said and all("this Python has none" in n["text"] and "cut for the lap alone" in n["text"] for n in said), [n["text"] for n in said]
assert model.bodies(two, TM.a_hedgescreen_details()) and meetings.check(two)
print(len(found[1]), len(pieces.of(s)), len(model.bodies(s, TM.a_hedgescreen_details())), "loaded:", sorted(k for k in sys.modules if k.startswith("scipy") and sys.modules[k] is not None))
'''


def test_with_no_scipy_as_in_blender_a_look_s_worth_of_the_maker_s_checks_runs_and_says_once_that_no_eased_curve_was_looked_for():
    import subprocess

    out = subprocess.run([sys.executable, "-c", NO_SCIPY_LOOK, str(REPO), str(Path(__file__).resolve().parent)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-3000:]
    assert out.stdout.strip().endswith("loaded: []"), out.stdout  # nothing of scipy was imported by making, pieces, model or assembly's part of the look
    hidden = {k: sys.modules.get(k, "absent") for k in ("scipy", "scipy.optimize")}  # and in this process, for its length: the note says it once, and the offer comes back with scipy
    line = _bent_once()
    with tempfile.TemporaryDirectory() as tmp:
        from bower import structure

        s = _alone(line)
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        try:
            sys.modules["scipy"] = sys.modules["scipy.optimize"] = None
            assert not making.has_scipy()
            note = _laminate_note(making.check(s, a_book(), folder=folder)[1], "a")
        finally:
            for k, v in hidden.items():
                if v == "absent":
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        assert note["text"].count(making.NO_SCIPY_WORDS) == 1 and not [m for m in note["moves"] if m["do"] == "ease" and m.get("command")], note["text"]
        back = _laminate_note(making.check(s, a_book(), folder=folder)[1], "a")  # the answer kept without scipy is not served where scipy is
    assert making.has_scipy() and making.NO_SCIPY_WORDS not in back["text"] and [m for m in back["moves"] if m["do"] == "ease" and m.get("command")]


def main() -> None:
    tests = [(name, f) for name, f in sorted(globals().items()) if name.startswith("test_") and callable(f)]
    for name, f in tests:
        f()
        print(f"  {name}")
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    main()
