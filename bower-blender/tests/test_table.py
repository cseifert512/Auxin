"""The table: what a check says, what it rests on, and what every move keeps true.

    python tests/test_table.py

Needs no Blender. The figures in the book used here are made up for these tests.
"""
from __future__ import annotations

import math
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import book as books  # noqa: E402
from bower import making, structure, table  # noqa: E402
from bower import notes as N  # noqa: E402
from bower.book import BookError  # noqa: E402
from bower.centreline import Anchor, BezierPath, arc_path, cross, dot, norm, sub, unit  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure, StructureError  # noqa: E402
from bower.table import TableError  # noqa: E402
from test_structure import _twisted, small  # noqa: E402


def _figure(value, status="guess", source="made up for a test", read=False) -> dict:
    return {"value": value, "unit": "a test's", "status": status, "source": source, "read": read}


def a_book(**more):
    figures = {
        "bend.fine_ratio": _figure(200),
        "bend.least_ratio": _figure(125),
        "bend.full_strength_ratio": _figure(240),
        "lamella.standard_mm": _figure(25),
        "lamella.thinnest_mm": _figure(6),
        "layer.standard_mm": _figure(50),
        "bed.length_m": _figure(22),
        **{key: _figure(value) for key, value in more.items()},
    }
    return books.from_record({"schema": books.SCHEMA, "name": "a test's", "figures": figures})


def _arc(radius: float, length: float = 3.0, turned: bool = False, name: str = "a") -> Member:
    """A 60 by 140 timber on an arc that bends in the plane of its depth, or of its width where `turned`."""
    path = arc_path((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), radius, length)
    if turned:
        path = BezierPath(Anchor(a.co, a.handle_left, a.handle_right, (0.0, 1.0, 0.0)) for a in path.anchors)
    return Member(name, "primary", 0.06, 0.14, path, family="branch")


def _alone(*lines) -> Structure:
    return Structure(name="alone", lines=list(lines))


def _refused(call, *said, error=StructureError) -> None:
    try:
        call()
    except error as found:
        for words in said:
            assert words in str(found), f"{words!r} is not in {found}"
        return
    raise AssertionError("was not refused")


def _started(tmp: str) -> Path:
    frozen = Path(tmp) / "frozen" / "two-posts"
    structure.write(small(), frozen)
    working = Path(tmp) / "working" / "posts"
    table.start(frozen, working)
    return working


def test_a_figure_with_no_source_is_not_used():
    record = {"schema": books.SCHEMA, "name": "thin", "figures": {"a": _figure(3), "b": _figure(4, source=" "), "c": _figure(5, status="hearsay")}}
    _refused(lambda: books.from_record(record), "b: has no source", "c: its status is one of", error=BookError)
    book = a_book()
    assert book.value("bend.fine_ratio") == 200 and "twist.most_deg_per_m" not in book
    _refused(lambda: book.get("twist.most_deg_per_m"), "holds no figure", error=BookError)
    assert book.get("bed.length_m").cited() == {"id": "bed.length_m", "value": 22.0, "unit": "a test's", "status": "guess", "read": False}


def test_a_bend_is_read_off_the_curve_each_of_its_two_ways():
    for radius in (4.8, 2.4, 1.0):  # an arc here is short cubics, whose own bend is within a fifth of a percent of the arc's
        deep, wide = making.bends(_arc(radius)), making.bends(_arc(radius, turned=True))
        assert all(abs(p["deep"] * radius - 1.0) < 2e-3 and p["wide"] < 1e-6 for p in deep), radius
        assert all(abs(p["wide"] * radius - 1.0) < 2e-3 and p["deep"] < 1e-6 for p in wide), radius
        assert all(abs(p["turn"]) < 1e-6 for p in deep + wide)


def test_a_tighter_bend_takes_thinner_lamellae_until_none_will_do():
    book = a_book()
    # at the inside of the bend: 4.73 m is 203 times the line's own 23.3 mm lamellae; 2.33 m takes 11.65 mm or thinner
    # by the careful rule; 0.93 m only by the loosest; 0.63 m is tighter than the thinnest lamella goes by any rule
    for radius, says, count, by in ((4.8, "fine", 6, "bend.fine_ratio"), (2.4, "costs", 13, "bend.fine_ratio"), (1.0, "costs", 19, "bend.least_ratio"), (0.7, "no", None, "bend.least_ratio")):
        found = making.laminate(_arc(radius), book)
        deep = found["deep"]
        assert (found["says"], deep["says"], deep["count"], deep["by"], deep["default"]) == (says, says, count, by, 6), (radius, deep)
        assert abs(deep["radius_m"] - radius) < 2e-3 * radius and abs(deep["radius_m"] - deep["inner_radius_m"] - 0.07) < 1e-9
        assert found["wide"]["says"] == "fine" and found["wide"]["count"] == 2  # 60 mm in two layers of 30
        assert set(found["along"]) == {says}
        if count:
            assert deep["mm"] <= deep["inner_radius_m"] / book.value(by) * 1000.0 + 1e-9 and abs(deep["mm"] * count - 140.0) < 1e-9
    deep = making.laminate(_arc(2.4), book)["deep"]
    assert deep["strength_factor"] == round(0.76 + 0.001 * deep["inner_radius_m"] / (0.14 / 13), 3) and 0.97 < deep["strength_factor"] < 0.98
    # the same arc bent in the plane of its width is a matter for the layers of the second bend
    found = making.laminate(_arc(2.4, turned=True), book)
    assert found["deep"]["says"] == "fine" and (found["wide"]["says"], found["wide"]["count"]) == ("costs", 6)


def test_a_check_says_what_it_rests_on_and_what_would_change_its_answer():
    checks, found, paint = making.check(_alone(_arc(2.4)), a_book())
    assert [c["id"] for c in checks] == [making.LAMINATE, making.TWIST, making.LENGTH]
    assert checks[0]["lines"] == {"fine": 0, "costs": 1, "no": 0, "unknown": 0} and checks[1]["lines"]["fine"] == 1
    (note,) = found
    assert (note["check"], note["about"], note["says"]) == (making.LAMINATE, ["a"], "costs")
    assert "2.40 m" in note["text"] and "13 of them" in note["text"] and "6 of 23 mm" in note["text"]
    assert {f["id"] for f in note["rests_on"]} >= {"bend.fine_ratio", "bend.least_ratio", "lamella.standard_mm"} and all(f["status"] == "guess" for f in note["rests_on"])
    (move,) = note["moves"]
    assert (move["do"], move["line"], move["way"]) == ("ease", "a", "deep") and abs(move["radius_m"] - (200 * 0.14 / 6 + 0.07)) < 1e-3
    # eased to the radius the move names, the answer changes
    assert making.check(_alone(_arc(move["radius_m"] + 0.01)), a_book())[1] == []
    step, said = N.said_along(paint, "a")
    assert abs(step - 0.1) < 1e-9 and said == ["costs"] * 31


def test_twist_is_unknown_until_the_book_says():
    line = replace(_arc(4.8), path=_twisted(_arc(4.8).path, 35.0))
    swing, fastest = making.twist(making.bends(line))
    assert abs(swing - 35.0) < 1.5 and 35.0 / 3.0 - 1.0 < fastest < 35.0, (swing, fastest)
    for more, says, word in (({}, "unknown", "no figure"), ({"twist.most_deg_per_m": 40}, "fine", ""), ({"twist.most_deg_per_m": 5}, "no", "5 a metre at most")):
        checks, found, paint = making.check(_alone(line), a_book(**more))
        assert checks[1]["lines"][says] == 1
        told = [n for n in found if n["check"] == making.TWIST]
        assert len(told) == (says != "fine") and all(n["says"] == says and word in n["text"] for n in told)
        assert ("u" in paint["a"]["says"]) == (says == "unknown")


def test_a_line_longer_than_the_bed_is_made_in_pieces():
    checks, found, _ = making.check(_alone(_arc(30.0, length=25.0)), a_book())
    told = [n for n in found if n["check"] == making.LENGTH]
    assert checks[2]["lines"]["no"] == 1 and len(told) == 1 and told[0]["moves"][0]["pieces"] == 2 and "25.0 m long" in told[0]["text"]


def test_lines_of_one_shape_share_a_note():
    _, found, paint = making.check(small(), a_book())
    about = sorted(sorted(n["about"]) for n in found if n["check"] == making.LAMINATE)
    assert about == [["P.1", "Q.1"], ["P.2", "Q.2"]] and set(paint) == {"P.1", "P.2", "Q.1", "Q.2"}


def test_a_moved_line_keeps_its_facing_as_nearly_as_it_can():
    old = small().lines[1].path
    anchors = list(old.anchors)
    by = (0.15, 0.05, 0.1)
    moved = Anchor(*(tuple(c + d for c, d in zip(p, by)) for p in (anchors[-1].co, anchors[-1].handle_left, anchors[-1].handle_right)), None)
    new = table.faced(old, anchors[:-1] + [moved])
    assert all(a is b for a, b in zip(new[:-1], old.anchors[:-1]))  # what did not move is not touched
    assert math.dist(new[-1].depth_axis, old.anchors[-1].depth_axis) < 1e-9  # moved bodily, it runs the same way and faces the same way
    swung = Anchor(anchors[-1].co, anchors[-1].handle_left, tuple(c + d for c, d in zip(anchors[-1].handle_right, (0.2, 0.0, 0.0))), None)
    new = table.faced(old, anchors[:-1] + [swung])
    way = unit(sub(swung.handle_right, swung.co))
    assert abs(dot(new[-1].depth_axis, way)) < 1e-9 and abs(norm(new[-1].depth_axis) - 1.0) < 1e-9 and dot(new[-1].depth_axis, old.anchors[-1].depth_axis) > 0.9
    # with an anchor added, each takes the facing of the old line where it is nearest
    middle = old.station_at(old.length / 2.0)
    added = table.faced(old, anchors[:1] + [Anchor(middle.point, sub(middle.point, middle.tangent), tuple(p + t for p, t in zip(middle.point, middle.tangent)), None)] + anchors[1:])
    assert len(added) == len(anchors) + 1 and dot(added[1].depth_axis, middle.depth_axis) > 0.999
    _refused(lambda: table.faced(old, [Anchor(a.co, a.co, a.co, None) for a in anchors[:1] * 2]), "two of its anchors are in one place", error=TableError)


def test_a_move_keeps_copies_copies_and_feet_on_their_ends():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        assert table.read(working).made["table"]["begun_from"] == "two-posts"
        assert sorted(table.nudge(working, "P.2", -1, (0.1, 0.0, 0.05))) == ["P.2", "Q.2"]
        assert sorted(table.nudge(working, "Q.1", 0, (0.05, 0.02, 0.0), who="a test")) == ["P.1", "Q.1"]  # a copy moved moves the first
        s = table.read(working)
        assert structure.faults(s) == []  # the two posts are still copies, and every foot is on its end
        lines = {m.id: m for m in s.lines}
        before = {m.id: m for m in small().lines}
        assert math.dist(lines["P.2"].path.anchors[-1].co, tuple(c + d for c, d in zip(before["P.2"].path.anchors[-1].co, (0.1, 0.0, 0.05)))) < 2e-5
        for k in range(9):  # Q is P's mirror image in the plane x = 1.5
            p, q = (lines[i].path.station_at(lines[i].path.length * k / 8) for i in ("P.2", "Q.2"))
            assert math.dist((3.0 - p.point[0], p.point[1], p.point[2]), q.point) < 1e-4
        feet = {f["id"]: f for f in s.feet}
        assert math.dist(feet["P.1.foot"]["at_m"], lines["P.1"].path.anchors[0].co) < 1e-9 and math.dist(feet["P.1.foot"]["at_m"], (-0.05, 0.02, 0.0)) < 2e-5
        assert [(e["by"], e["line"]) for e in table.journal(working)] == [("agent", "P.2"), ("a test", "Q.1")]
        _refused(lambda: table.nudge(working, "P.9", 0, (0, 0, 1)), "is not a line", error=TableError)
        _refused(lambda: table.nudge(working, "P.1", 7, (0, 0, 1)), "has 2 anchors" if len(lines["P.1"].path.anchors) == 2 else "anchors", error=TableError)


def test_notes_are_about_one_state_of_the_structure():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        assert N.read(working) is None and not N.fresh(working)
        first = table.look(working, a_book(), registry={})
        assert N.fresh(working) and first["of"] == N.state(working) and table.looked(working) == first
        assert [c["id"] for c in first["checks"]][-1] == table.SOUND and first["checks"][-1]["faults"] == 0
        table.nudge(working, "P.2", -1, (0.3, 0.0, 0.0))
        assert not N.fresh(working)  # the notes are now about a structure that is no longer there
        second = table.look(working, a_book(), registry={})
        assert N.fresh(working) and second["of"] != first["of"] and second["notes"] != first["notes"]
        words = table.in_words(second)
        assert "Can our line laminate each rib" in words and "[costs] " in words and "    could: Ease the bend" in words
        assert [n["says"] for n in second["notes"]] == sorted((n["says"] for n in second["notes"]), key=N.PRESSING.index)


def test_a_change_is_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = [(working / name).read_bytes() for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)]
        _refused(lambda: table.back(working), "nothing has been changed", error=TableError)
        table.nudge(working, "P.1", -1, (0.2, 0.1, 0.0))
        table.nudge(working, "P.2", -1, (0.0, 0.0, 0.3))
        assert sorted(table.back(working)) == ["P.2", "Q.2"] and len(table.journal(working)) == 1
        assert sorted(table.back(working)) == ["P.1", "Q.1"] and table.journal(working) == []
        assert [(working / name).read_bytes() for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)] == before


def test_a_working_copy_may_be_unsound_and_a_frozen_one_may_not():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        s = table.read(working)
        lone = next(m for m in s.lines if m.id == "Q.2")
        anchors = list(lone.path.anchors)
        anchors[-1] = Anchor(*(tuple(c + d for c, d in zip(p, (0.0, 0.0, 0.2))) for p in (anchors[-1].co, anchors[-1].handle_left, anchors[-1].handle_right)), anchors[-1].depth_axis)
        s.lines = [replace(m, path=BezierPath(anchors)) if m.id == "Q.2" else m for m in s.lines]
        _refused(lambda: structure.write(s, working, replace=True), "Q: is not a copy of P")
        structure.write(s, working, replace=True, sound=False)  # one post changed behind the table's back
        _refused(lambda: structure.read(working), "Q: is not a copy of P")
        found = table.look(working, a_book(), registry={})
        told = [n for n in found["notes"] if n["check"] == table.SOUND]
        assert found["checks"][-1]["faults"] == 1 and len(told) == 1 and told[0]["says"] == "no" and told[0]["about"] == ["Q"] and found["notes"][0]["says"] == "no"
        frozen = Path(tmp) / "frozen" / "posts-2"
        _refused(lambda: table.freeze(working, frozen), "Q: is not a copy of P")
        assert not frozen.exists()
        table.move(working, "P.2", [Anchor(a.co, a.handle_left, a.handle_right, None) for a in next(m for m in table.read(working).lines if m.id == "P.2").path.anchors])
        assert structure.faults(table.read(working)) == []  # P put down again as it is, Q follows it and is its copy once more
        table.freeze(working, frozen)
        kept = structure.read(frozen)
        assert kept.name == "posts-2" and kept.made["table"]["begun_from"] == "two-posts" and "frozen" in kept.made["table"]
        _refused(lambda: table.freeze(working, frozen), "is already there")


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
