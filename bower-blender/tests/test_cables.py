"""Cables and plants in a structure, the moves that put them there, and the voices that answer about them at the table.

    python tests/test_cables.py

Needs no Blender and no Node: the voices here are small Python scripts that stand in for
the real ones. The figures in them are made up for these tests.
"""
from __future__ import annotations

import copy
import json
import math
import sys
import subprocess
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import room, structure, table, voices  # noqa: E402
from bower import notes as N  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.structure import Structure, StructureError  # noqa: E402
from bower.table import TableError  # noqa: E402
from test_structure import _moved, small  # noqa: E402
from test_table import a_book  # noqa: E402

AT = (5.0, 2.0, 0.5)  # where the third post stands


def three() -> Structure:
    """small()'s two posts, P and its mirror image Q, and a third, T: P turned 70 degrees and moved, with T.2 drawn from its other end."""
    s = small()
    more = [_moved(s.lines[0], "T.1", 70.0, AT), _moved(s.lines[1], "T.2", 70.0, AT)]
    more[1] = Member("T.2", "primary", 0.06, 0.14, more[1].path.reversed(), "T", "reach", ("T.2.tip", "T.2.foot"))
    s.lines += more
    s.feet += structure.ground_ends(more, level=0.5)
    s.beds.append({"id": "T.bed", "at_m": [5.0 - 0.1 * math.sin(math.radians(70.0)), 2.0 + 0.1 * math.cos(math.radians(70.0)), 0.5], "radius_m": 0.3, "depth_m": 0.6})
    s.modules.append({"id": "T", "type": "post", "origin_m": list(AT), "mirrored": False, "turn_deg": 70.0, "members": ["T.1", "T.2", "T.1.foot", "T.2.foot", "T.bed"]})
    assert structure.faults(s) == [], structure.faults(s)
    return s


def strung() -> Structure:
    """small() with a cable along P.1, one along part of P.2, a span between them, and the vine climbing the first two."""
    s = small()
    s.cables = [
        {"id": "P.1.c1", "kind": "along", "line": "P.1", "from_m": 0.3, "to_m": None, "side": "depth+", "off_m": 0.05, "diameter_mm": 4.0, "surface": "smooth", "standing": {"status": "guess", "source": "made up for a test"}},
        {"id": "P.2.c1", "kind": "along", "line": "P.2", "from_m": 0.2, "to_m": 2.1, "side": "width-", "off_m": 0.04, "diameter_mm": 3.0, "standing": {"status": "guess", "source": "made up for a test"}},
        {"id": "P.net.1", "kind": "span", "ends": [{"line": "P.1", "at_m": 2.0}, {"line": "P.2", "at_m": 1.5}], "diameter_mm": 4.0, "standing": {"status": "guess", "source": "made up for a test"}},
    ]
    s.plants[0]["climbs"] = ["P.1.c1", "P.net.1", "P.2.c1"]
    assert structure.faults(s) == [], structure.faults(s)
    return s


def _started(tmp: str, s: Structure | None = None) -> Path:
    s = s or three()
    frozen = Path(tmp) / "frozen" / s.name
    structure.write(s, frozen)
    working = Path(tmp) / "working" / "posts"
    table.start(frozen, working)
    return working


def _files(folder: Path) -> list:
    return [(folder / name).read_bytes() for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)]


def _refused(call, *said, error=TableError) -> str:
    try:
        call()
    except error as found:
        for words in said:
            assert words in str(found), f"{words!r} is not in {found}"
        return str(found)
    raise AssertionError("was not refused")


def _cables(folder) -> dict:
    return {c["id"]: c for c in table.read(folder).cables}


# --- where a cable is ---------------------------------------------------------------------


def test_a_cable_along_a_line_is_where_its_side_and_offset_put_it():
    s = small()
    line = structure.as_filed(next(m for m in s.lines if m.id == "P.2"))  # turned along its length, so each axis swings
    for side, (way, sign) in structure.SIDES.items():
        cable = {"id": "c", "kind": "along", "line": "P.2", "from_m": 0.25, "to_m": 2.05, "side": side, "off_m": 0.05, "diameter_mm": 4.0, "standing": {"status": "guess", "source": "a test"}}
        points = structure.cable_points(s, cable, 0.1)
        assert len(points) == 19, len(points)  # 1.8 m in steps of 0.1
        half = (line.depth if way == "depth" else line.width) / 2.0
        for j, point in enumerate(points):
            st = line.path.station_at(0.25 + 1.8 * j / 18)
            axis = st.depth_axis if way == "depth" else st.width_axis
            want = tuple(p + a * sign * (half + 0.05) for p, a in zip(st.point, axis))
            assert math.dist(point, want) < 1e-6, (side, j)
            assert abs(math.dist(point, st.point) - (half + 0.05)) < 1e-6
    # its length: P.1 is an arc of 2.4 m bent in the plane of its depth. Off a depth face the cable is on an arc
    # 0.12 m nearer the centre or further from it; off a width face it is as long as the line
    arc = next(m for m in s.lines if m.id == "P.1")
    full = arc.path.length
    for side in ("depth+", "depth-"):
        length = structure.cable_length(s, {"id": "c", "kind": "along", "line": "P.1", "from_m": 0.0, "to_m": None, "side": side, "off_m": 0.05, "diameter_mm": 4.0, "standing": {"status": "guess", "source": "a test"}})
        assert min(abs(length - full * (2.4 + 0.12) / 2.4), abs(length - full * (2.4 - 0.12) / 2.4)) < 1e-3, (side, length)
    length = structure.cable_length(s, {"id": "c", "kind": "along", "line": "P.1", "from_m": 0.5, "to_m": 2.5, "side": "width+", "off_m": 0.05, "diameter_mm": 4.0, "standing": {"status": "guess", "source": "a test"}})
    assert abs(length - 2.0) < 1e-4, length


def test_a_span_is_the_straight_run_between_its_two_points():
    s = strung()
    span = s.cables[2]
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    a, b = lines["P.1"].path.station_at(2.0).point, lines["P.2"].path.station_at(1.5).point
    points = structure.cable_points(s, span, 0.05)
    assert math.dist(points[0], a) < 1e-12 and math.dist(points[-1], b) < 1e-12
    for p in points:  # every point is on the straight run between them
        assert abs(math.dist(a, p) + math.dist(p, b) - math.dist(a, b)) < 1e-9
    assert all(math.dist(p, q) <= 0.05 + 1e-9 for p, q in zip(points, points[1:]))
    assert abs(structure.cable_length(s, span) - math.dist(a, b)) < 1e-9


# --- what holds together ------------------------------------------------------------------


def test_each_fault_of_a_cable_or_a_plant_is_named():
    def change(act, *words):
        s = strung()
        act(s)
        found = structure.faults(s)
        assert any(all(word in fault for word in words) for fault in found), f"{words} not in {found}"

    change(lambda s: s.cables.append({**s.cables[0]}), "P.1.c1", "2 things have this id")
    change(lambda s: s.cables[0].update(id="P.1"), "P.1", "2 things have this id")
    change(lambda s: s.cables[0].update(kind="loop"), "P.1.c1", "a cable is along or span", "'loop'")
    change(lambda s: s.cables[0].update(line="P.9"), "P.1.c1", "its line 'P.9' is not a line")
    change(lambda s: s.cables[0].update(from_m=-0.2), "P.1.c1", "from_m -0.2 is not on P.1")
    change(lambda s: s.cables[1].update(to_m=9.0), "P.2.c1", "to_m 9.0 is not on P.2")
    change(lambda s: s.cables[1].update(from_m=2.5), "P.2.c1", "from_m before to_m")
    change(lambda s: s.cables[0].update(from_m=None), "P.1.c1", "from_m None is not on P.1")
    change(lambda s: s.cables[2]["ends"][1].update(at_m=40.0), "P.net.1", "at_m 40.0 is not on P.2")
    change(lambda s: s.cables[2]["ends"].pop(), "P.net.1", "a span has two ends")
    change(lambda s: s.cables[2]["ends"][1].update(line="P.1", at_m=2.0), "P.net.1", "its two ends are in one place")
    change(lambda s: s.cables[0].update(side="outside"), "P.1.c1", "side 'outside' is not one of")
    change(lambda s: s.cables[0].update(diameter_mm=0), "P.1.c1", "diameter_mm is a thickness above nothing")
    change(lambda s: s.cables[0].update(off_m=0.001), "P.1.c1", "does not clear", "0.002 m")
    change(lambda s: s.cables[0].update(off_m=-0.01), "P.1.c1", "off_m is how far")
    change(lambda s: s.cables[0].update(surface="rough"), "P.1.c1", "surface is one of")
    change(lambda s: s.cables[0].pop("standing"), "P.1.c1", "standing says")
    change(lambda s: s.cables[0].update(standing={"status": "guess", "source": " "}), "P.1.c1", "standing says")
    change(lambda s: s.cables[0].update(standing={"status": "hearsay", "source": "a test"}), "P.1.c1", "standing says")
    change(lambda s: s.plants[0].pop("taxon"), "P.vine", "a plant has a taxon")
    change(lambda s: s.plants[0].update(bed="P.1.c1"), "P.vine", "is not a bed")
    change(lambda s: s.plants[0].update(climbs=[]), "P.vine", "at least one thing to climb")
    change(lambda s: s.plants[0].update(climbs="P.1.c1"), "P.vine", "at least one thing to climb")
    change(lambda s: s.plants[0].update(climbs=["P.1.c1", "P.bed"]), "P.vine", "climbs 'P.bed', which is not a cable or a line")
    change(lambda s: s.plants[0].update(climbs=["P.1.c9"]), "P.vine", "climbs 'P.1.c9'")
    # the taxon is not looked up: this code holds no plant biology
    s = strung()
    s.plants[0]["taxon"] = "no-such-plant-anywhere"
    assert structure.faults(s) == []


def test_a_cable_and_a_plant_belong_to_the_module_of_what_they_are_on():
    homes = structure.home(strung())
    assert homes["P.1.c1"]["id"] == "P" and homes["P.net.1"]["id"] == "P" and homes["P.vine"]["id"] == "P"
    s = strung()
    s.cables[2]["ends"][1]["line"] = "Q.2"  # a span between two modules is in neither
    assert "P.net.1" not in structure.home(s)
    assert all("P.1.c1" not in m["members"] for m in s.modules)


def test_written_and_read_back_a_structure_with_cables_and_plants_gives_the_same_files():
    s = strung()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / s.name
        structure.write(s, folder)
        record = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        filed = {c["id"]: c for c in record["cables"]}
        assert all(len(c["points_m"]) > 2 and c["length_m"] > 0 for c in filed.values())  # derived, and in the file
        want = structure.cable_points(s, s.cables[0])
        assert len(filed["P.1.c1"]["points_m"]) == len(want) and all(math.dist(p, q) < 1e-4 for p, q in zip(filed["P.1.c1"]["points_m"], want))
        back = structure.read(folder)
        assert back.cables == s.cables and back.plants == s.plants  # in memory, only what defines each
        assert all("points_m" not in c and "length_m" not in c for c in back.cables)
        before = _files(folder)
        structure.write(back, folder, replace=True)
        assert _files(folder) == before
        assert structure.summary(back)["cables"] == 3


def test_a_cable_that_does_not_hold_together_is_written_without_points():
    s = strung()
    s.cables[0]["line"] = "P.9"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / s.name
        try:
            structure.write(s, folder)
        except StructureError as error:
            assert "P.1.c1: its line 'P.9'" in str(error)
        else:
            raise AssertionError("an unsound structure was frozen")
        structure.write(s, folder, replace=True, sound=False)
        record = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        assert record["cables"][0]["points_m"] is None and record["cables"][0]["length_m"] is None
    _refused(lambda: structure.cable_points(s, s.cables[0]), "P.1.c1", "is not a line", error=StructureError)


# --- moves at the table -------------------------------------------------------------------


def _carried_points(s: Structure, cable: dict, there_module: str) -> list:
    """A cable's points, carried into another module of its type by the module transforms alone."""
    modules = {m["id"]: m for m in s.modules}
    into, _ = structure._into(modules[structure.home(s)[cable["id"]]["id"]])
    out, _ = structure._out_of(modules[there_module])
    return [out(into(p)) for p in structure.cable_points(s, cable)]


def test_stringing_a_line_strings_its_copies_straight_reversed_and_mirrored():
    """Q is P's mirror image; T is P turned and moved, with T.2 drawn from its other end."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        sides = {}
        for line, side in (("P.1", "width+"), ("P.2", "width+"), ("P.2", "depth-")):
            made = table.string(working, line, side=side, from_m=0.3, to_m=2.2, by="a test")
            s = table.read(working)
            cables = {c["id"]: c for c in s.cables}
            first = cables[made[0]]
            assert [structure.home(s)[i]["id"] for i in made] == ["P", "Q", "T"], made
            for copy_id in made[1:]:
                copy = cables[copy_id]
                module = structure.home(s)[copy_id]["id"]
                sense = dict((other, sense) for other, sense in s.made["table"]["copies"][first["line"]])[copy["line"]]
                want = _carried_points(s, first, module)
                got = structure.cable_points(s, copy)
                got = got if sense > 0 else got[::-1]
                far = max(math.dist(p, q) for p, q in zip(want, got))
                assert len(want) == len(got) and far < 1e-3, (copy_id, far)
                sides[(first["id"], module)] = (copy["side"], copy["from_m"], copy["to_m"], round(far * 1000, 4))
        # across its width a copy faces the other way where it is mirrored or drawn from its other end, and not where it is only turned;
        # its depth is never turned round
        assert sides[("P.1.c1", "Q")][0] == "width-" and sides[("P.1.c1", "T")][0] == "width+"
        assert sides[("P.2.c1", "Q")][0] == "width-" and sides[("P.2.c1", "T")][0] == "width-"
        assert sides[("P.2.c2", "Q")][0] == "depth-" and sides[("P.2.c2", "T")][0] == "depth-"
        # T.2 is drawn from its other end, so its cable is measured from there
        length = next(m for m in table.read(working).lines if m.id == "T.2").path.length
        assert abs(sides[("P.2.c1", "T")][1] - (length - 2.2)) < 1e-6 and abs(sides[("P.2.c1", "T")][2] - (length - 0.3)) < 1e-6
        global SIDES_FOUND
        SIDES_FOUND = sides


def test_a_copy_strung_is_strung_on_the_first_and_on_every_other():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        made = table.string(working, "T.2", by="a test")  # the whole length, drawn from T.2's own start
        assert sorted(made) == ["P.2.c1", "Q.2.c1", "T.2.c1"]
        cables = _cables(working)
        assert (cables["P.2.c1"]["from_m"], cables["P.2.c1"]["to_m"]) == (0.0, None)  # the whole length either way round
        assert cables["T.2.c1"]["standing"]["status"] == "guess" and "nobody has chosen" in cables["T.2.c1"]["standing"]["source"]
        assert structure.faults(table.read(working)) == []


def test_a_cable_follows_its_line_when_the_line_is_moved():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.string(working, "P.2", side="depth+", off_m=0.06)
        before = structure.cable_points(table.read(working), _cables(working)["P.2.c1"])
        assert sorted(table.nudge(working, "P.2", -1, (0.2, 0.1, 0.1))) == ["P.2", "Q.2", "T.2"]  # no cable is named: they are derived
        s = table.read(working)
        cables = {c["id"]: c for c in s.cables}
        line = structure.as_filed(next(m for m in s.lines if m.id == "P.2"))
        after = structure.cable_points(s, cables["P.2.c1"])
        assert math.dist(before[-1], after[-1]) > 0.1
        for p in after:  # every point is still 0.07 + 0.06 m from the moved line, at its nearest
            nearest = min(math.dist(p, st.point) for st in line.path.stations(0.002))
            assert abs(nearest - 0.13) < 2e-3, nearest
        for copy_id, module in (("Q.2.c1", "Q"), ("T.2.c1", "T")):  # and the copies are still copies
            got = structure.cable_points(s, cables[copy_id])
            want = _carried_points(s, cables["P.2.c1"], module)
            got = got if module == "Q" else got[::-1]
            assert max(math.dist(a, b) for a, b in zip(got, want)) < 1e-3


def test_restring_unstring_plant_unplant_and_each_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        start = _files(working)
        made = table.string(working, "P.1", by="a test")
        strung_files = _files(working)
        assert sorted(table.restring(working, "Q.1.c1", from_m=0.4, side="depth-", surface="textured", by="a test")) == ["P.1.c1", "Q.1.c1", "T.1.c1"]  # a copy changed changes the first
        cables = _cables(working)
        assert all(cables[i]["surface"] == "textured" and cables[i]["from_m"] == 0.4 for i in made)
        assert cables["Q.1.c1"]["side"] == "depth-" and cables["P.1.c1"]["side"] == "depth-"
        assert "from_m, side set at the table by a test" in cables["P.1.c1"]["standing"]["source"]
        _refused(lambda: table.restring(working, "P.1.c1", to_m=0.2), "from_m before to_m")
        _refused(lambda: table.restring(working, "P.1.c1", colour="red"), "not colour")
        _refused(lambda: table.restring(working, "P.1.c9", to_m=0.2), "is not a cable")
        _refused(lambda: table.string(working, "P.1", off_m=0.0005), "does not clear")
        _refused(lambda: table.string(working, "P.9"), "is not a line")
        restrung = _files(working)

        assert table.plant(working, "P.ivy", "hedera-helix", "P.bed", "P.1.c1, P.2", by="a test") == ["P.ivy", "Q.ivy", "T.ivy"]  # planted on each copy of its module
        planted = {p["id"]: p for p in table.read(working).plants}
        assert planted["P.ivy"] == {"id": "P.ivy", "taxon": "hedera-helix", "bed": "P.bed", "climbs": ["P.1.c1", "P.2"]}
        assert planted["Q.ivy"]["climbs"] == ["Q.1.c1", "Q.2"] and planted["Q.ivy"]["bed"] == "Q.bed" and planted["T.ivy"]["climbs"][0] == "T.1.c1"
        said = table.did_words(table.journal(working)[-1])
        assert "climbs P.1.c1, then P.2" in said and "planted on each copy of P as well: Q.ivy in Q.bed, climbing Q.1.c1, Q.2" in said, said
        assert structure.home(table.read(working))["P.ivy"]["id"] == "P"
        table.plant(working, "P.ivy", "hedera-helix", "P.bed", ["P.1.c1"], note="only the cable")  # changed in place
        assert [p["id"] for p in table.read(working).plants] == ["P.vine", "P.ivy", "Q.ivy", "T.ivy"]
        _refused(lambda: table.plant(working, "P.rose", "rosa", "P.1", ["P.1.c1"], unknown_kind=True), "is not a bed")
        _refused(lambda: table.plant(working, "P.rose", "rosa", "P.bed", ["P.1.c7"], unknown_kind=True), "climbs 'P.1.c7'")
        _refused(lambda: table.plant(working, "P.1.c1", "rosa", "P.bed", ["P.1"], unknown_kind=True), "not a plant")

        # a cable a plant climbs is taken away all the same: the plant is then told of, not refused
        assert sorted(table.unstring(working, "T.1.c1")) == ["P.1.c1", "Q.1.c1", "T.1.c1"]
        s = table.read(working)
        assert s.cables == [] and all(i not in s.made["table"]["copies"] for i in made)
        found = table.look(working, a_book(), ask=False, registry={})
        told = [n for n in found["notes"] if n["check"] == table.SOUND]
        assert any("P.ivy: climbs 'P.1.c1', which is not a cable or a line" in n["text"] and n["about"] == ["P.ivy"] and n["says"] == "no" for n in told)
        assert sorted(table.unplant(working, "P.ivy")) == ["P.ivy", "Q.ivy", "T.ivy"]
        assert "took away P.ivy and its copies on the module's copies, Q.ivy, T.ivy" in table.did_words(table.journal(working)[-1])
        _refused(lambda: table.unplant(working, "P.ivy"), "is not a plant")

        for undo in range(3):  # unplant, unstring, the change to the plant
            table.back(working)
        assert {p["id"]: p for p in table.read(working).plants}["P.ivy"]["climbs"] == ["P.1.c1", "P.2"]
        table.back(working)  # the plant
        assert _files(working) == restrung
        table.back(working)  # the restring
        assert _files(working) == strung_files
        table.back(working)  # the stringing
        assert _files(working) == start and table.journal(working) == []


def test_a_journal_written_before_cables_is_still_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = _files(working)
        table.nudge(working, "P.1", -1, (0.1, 0.0, 0.0))
        entries = table.journal(working)
        old = {key: value for key, value in entries[0].items() if key in ("at", "by", "did", "line", "lines")}  # the shape entries had
        (working / table.JOURNAL_FILE).write_text(json.dumps(old) + "\n", encoding="utf-8")
        assert sorted(table.back(working)) == ["P.1", "Q.1", "T.1"] and _files(working) == before


def test_a_span_is_put_between_copies_where_both_its_lines_have_one():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        made = table.span(working, "P.1", 2.0, "P.2", 1.5, by="a test")
        assert made == ["P.net.1", "Q.net.1", "T.net.1"]
        s = table.read(working)
        cables = {c["id"]: c for c in s.cables}
        for copy_id, module in (("Q.net.1", "Q"), ("T.net.1", "T")):
            want, got = _carried_points(s, cables["P.net.1"], module), structure.cable_points(s, cables[copy_id])
            assert len(want) == len(got) and max(math.dist(a, b) for a, b in zip(want, got)) < 1e-3
        assert sorted(table.restring(working, "T.net.1", diameter_mm=5.0)) == made and all(c["diameter_mm"] == 5.0 for c in table.read(working).cables)
        _refused(lambda: table.restring(working, "P.net.1", side="depth+"), "not side")
        # a span from a line in a module to one outside every module has no copies
        s.modules[1]["members"].remove("Q.2")
        s.modules[1]["members"].remove("Q.2.foot")
        structure.write(s, working, replace=True, sound=False)
        assert table.span(working, "Q.1", 1.0, "Q.2", 1.0) == ["Q.net.2"]


def test_a_span_meant_to_pass_through_a_timber_says_so_and_is_refused_where_it_does_not():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        # P.1 at 2.0 m to T.2 at 1.5 m runs through Q.2, its centre line inside it; room.spans says no of it until it is stated
        _refused(lambda: table.span(working, "P.1", 2.0, "T.2", 1.5, cable_id="X", through="Q.1"), "X does not pass within Q.1's section", "runs clear of Q.1")
        _refused(lambda: table.span(working, "P.1", 2.0, "T.2", 1.5, cable_id="X", through="P.1"), "fixed to P.1 at its end")
        _refused(lambda: table.span(working, "P.1", 2.0, "T.2", 1.5, cable_id="X", through="Z.9"), "'Z.9' is not a line")
        table.span(working, "P.1", 2.0, "T.2", 1.5, cable_id="X", through="Q.2", diameter_mm=6.0)
        cables = _cables(working)
        assert cables["X"]["through"] == ["Q.2"], cables["X"]
        assert all("through" not in c or c["through"] for c in cables.values())  # a copy keeps only the timbers it has a copy of
        assert "through Q.2 (a hole drilled in it)" in table.stated_words("cables", cables["X"])
        assert "through Q.2, P.2 and T.2 (a hole drilled in each)" in table.stated_words("cables", {**cables["X"], "through": ["Q.2", "P.2", "T.2"]})
        s = table.read(working)
        lines = {m.id: structure.as_filed(m) for m in s.lines}
        assert not [h for h in room._span_hits(s, cables["X"], lines, {}) if h[0] == "Q.2"]  # the room check reads it: a hole, not a fault
        # moved so that it only grazes Q.2's face, 1 mm in, its centre line outside: refused while it still says through
        _refused(lambda: table.restring(working, "X", from_end=("P.1", 2.05), to_end=("T.2", 1.1)), "X does not pass within Q.2's section", "cuts only 1 mm into Q.2's face")
        table.restring(working, "X", through=[])  # --through=none clears it
        assert "through" not in _cables(working)["X"]
        table.restring(working, "X", through=["Q.2"])
        assert _cables(working)["X"]["through"] == ["Q.2"]
        _refused(lambda: table.restring(working, "P.1.c1" if "P.1.c1" in _cables(working) else table.string(working, "P.1")[0], through=["Q.2"]), "not through")
        # the file says it in its own words, and a fault names a timber that is not there
        s = table.read(working)
        x = next(c for c in s.cables if c["id"] == "X")
        x["through"] = ["Q.2", "nowhere"]
        assert any("X: through names 'nowhere'" in f for f in structure.faults(s)), structure.faults(s)
        x["through"] = "Q.2"
        assert any("X: through is the timbers a span passes through" in f for f in structure.faults(s))


def test_a_working_copy_begun_from_a_strung_structure_knows_which_cable_is_whose_copy():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.string(working, "P.2", side="width+", from_m=0.3, to_m=2.2)
        frozen = Path(tmp) / "frozen" / "posts-strung"
        table.freeze(working, frozen)
        again = Path(tmp) / "working" / "again"
        table.start(frozen, again)
        pairs = table.read(again).made["table"]["copies"]
        assert sorted(other for other, _ in pairs["P.2.c1"]) == ["Q.2.c1", "T.2.c1"]
        assert sorted(table.restring(again, "P.2.c1", off_m=0.08)) == ["P.2.c1", "Q.2.c1", "T.2.c1"]


# --- voices -------------------------------------------------------------------------------

FAKE = '''
import hashlib, json, sys, time
mode, folder = sys.argv[1], sys.argv[2]
h = hashlib.sha256()
for name in ("structure.json", "centrelines.json"):
    h.update(open(folder + "/" + name, "rb").read())
of = h.hexdigest()
guess = {"id": "plant.reach_m", "value": 3.0, "unit": "m", "status": "guess", "read": False}
measured = {"id": "plant.stem_mm", "value": 9.0, "unit": "mm", "status": "measured", "read": True}
answer = {"schema": "bower.voice/1", "voice": "plants", "of": of, "took_s": 0.01,
    "checks": [{"id": "plants.reach", "asks": "Can each plant reach what it is given?", "book": "a test's", "lines": {"fine": 1, "costs": 0, "no": 1, "unknown": 0}}],
    "notes": [{"check": "plants.reach", "about": ["P.vine"], "says": "no", "text": "It cannot reach P.1 from its bed.", "figures": {}, "rests_on": [guess, measured], "moves": []},
              {"check": "plants.reach", "about": ["P.1"], "says": "costs", "text": "Its stem is thick here.", "rests_on": [measured]}],
    "paint": {"P.1": {"step_m": 1.0, "says": "fnf"}, "P.vine.only": {"step_m": 0.5, "says": "uu"}}}
if mode == "stale":
    answer["of"] = "0" * 64
if mode == "other":
    answer["voice"] = "birds"
if mode == "fail":
    sys.stderr.write("the plant library is not there")
    sys.exit(3)
if mode == "rubbish":
    print("Growing...")
if mode == "hang":
    time.sleep(60)
if mode == "marker":
    open(folder + "/../ran.txt", "w").write("ran")
if mode in ("years", "bad-years"):
    answer["checks"].append({"id": "plants.join", "asks": "Can these two stems join here?", "book": None, "bonds": {"fine": 0, "costs": 0, "no": 0, "unknown": 1}})
    answer["notes"].append({"check": "plants.thick", "about": ["P.1"], "says": "no", "text": "Too thin by year 10.", "phase": "y10"})
    answer["notes"].append({"check": "plants.thick", "about": ["P.1"], "says": "unknown", "text": "Nothing known in year 0.", "phase": "y0"})
    answer["paint_by_phase"] = {"y10": {"P.1": {"step_m": 1.0, "says": "nnn"}, "P.BD": {"step_m": 0, "says": "u"}}, "y0": {"P.BD": {"step_m": 0, "says": "f"}}}
    answer["paint"]["P.BD"] = {"step_m": 0, "says": "f"}
    answer["stems"] = {"P.LM": {"y10": {"low_mm": 66, "high_mm": 75, "from": "observed"}, "y0": {"low_mm": 30, "high_mm": 30, "from": "stock"}}, "P.LM2": {"y0": {"low_mm": None, "high_mm": None, "from": None}}}
    answer["notes"][-1]["more"] = ["The one observation is a median of 17 stems.", "None was measured at year 0."]
if mode == "bad-years":
    answer["stems"]["P.LM"]["y10"]["from"] = "hoped"
if mode == "bad-more":
    answer["notes"].append({"check": "plants.thick", "about": ["P.1"], "says": "unknown", "text": "Short.", "more": "not a list"})
print(json.dumps(answer))
'''


def _registry(tmp: str, mode: str, when=lambda s: bool(s.plants)) -> dict:
    script = Path(tmp) / "fake_voice.py"
    script.write_text(FAKE, encoding="utf-8")
    return {"plants": {"asks": "What do the plants say of it?", "run": [sys.executable, str(script), mode], "when": when}}


def _unknown(found: dict) -> list:
    return [n for n in found["notes"] if n["check"] == "voice.plants"]


def test_a_voice_that_answers_for_the_structure_as_it_stands_is_heard():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry=_registry(tmp, "good"))
        assert found["voices"]["plants"]["answered"] and found["voices"]["plants"]["took_s"] == 0.01 and _unknown(found) == []
        assert "plants.reach" in [c["id"] for c in found["checks"]] and found["checks"][-1]["id"] == table.SOUND
        theirs = {n["text"]: n for n in found["notes"] if n["check"] == "plants.reach"}
        assert theirs["It cannot reach P.1 from its bed."]["guess"] is True and theirs["Its stem is thick here."]["guess"] is False
        assert theirs["Its stem is thick here."]["moves"] == [] and theirs["Its stem is thick here."]["figures"] == {}
        assert all(n["guess"] for n in found["notes"] if n["check"] == "making.laminate")  # every figure in the test's book is a guess
        assert found["notes"][0]["says"] == "no"
        said = voices.answer_of(working, "plants")
        assert said["of"] == N.state(working) and not (working / "voice.plants.json.part").exists()
        # the paint of P.1 is the making check's 33 steps and the voice's 3: brought to 33, the middle third says no
        paint = found["paint"]["P.1"]["says"]
        assert len(paint) in (32, 33) and set(paint[11:21]) == {"n"} and "n" not in paint[:8] + paint[-8:], paint
        assert found["paint"]["P.vine.only"] == {"step_m": 0.5, "says": "uu"}
        words = table.in_words(found)
        assert "It cannot reach P.1 from its bed.  (rests on a guess)" in words and "Its stem is thick here." in words and "Not answered" not in words
        # asked nothing, the answer already there is still for this state, and is heard
        assert table.look(working, a_book(), ask=False, registry=_registry(tmp, "fail"))["voices"]["plants"]["answered"]
        # once the structure changes, it is not
        table.nudge(working, "P.2", -1, (0.0, 0.0, 0.1))
        found = table.look(working, a_book(), ask=False, registry=_registry(tmp, "good"))
        (note,) = _unknown(found)
        assert note["says"] == "unknown" and note["about"] == [] and "has not finished for the design as it stands" in note["text"]
        assert not found["voices"]["plants"]["answered"] and "plants.reach" not in [c["id"] for c in found["checks"]]
        assert "Not answered: plants" in table.in_words(found)


def test_a_voice_that_does_not_answer_is_unknown_and_never_fine():
    for mode, words in (("stale", "has not finished for the design as it stands"),("fail", "stopped with exit code 3: the plant library is not there"), ("rubbish", "did not print one JSON object"), ("other", "answered as 'birds'")):
        with tempfile.TemporaryDirectory() as tmp:
            working = _started(tmp)
            found = table.look(working, a_book(), registry=_registry(tmp, mode))
            (note,) = _unknown(found)
            assert note["says"] == "unknown" and words in note["text"], (mode, note["text"])
            assert not found["voices"]["plants"]["answered"] and "plants.reach" not in [c["id"] for c in found["checks"]]
            check = next(c for c in found["checks"] if c["id"] == "voice.plants")
            assert check["answered"] is False and "What do the plants say of it?  has not answered" in table.in_words(found)
            kept = voices.answer_of(working, "plants")
            assert (mode == "stale") == ("failed" not in kept), (mode, kept)
            if mode == "stale":  # what it said before is counted, not sorted: --stops says the voice has not answered, and how many notes are left out
                assert (note["voice"], note["unanswered"], note["left_out"], note["left_out_checks"]) == ("plants", "waiting", 1, ["plants.reach"]), note
                assert "The check of what the plants can climb and how far they get has not finished for this change: 1 note from before is left out" in table.stops_words(found, working)
                assert not [x for g, items in table.stops(found).items() if g != "unanswered" for x in items if isinstance(x, dict) and x["check"] == "voice.plants"]  # offers_unjudged and offers_tried_before are numbers


def test_a_voice_that_hangs_is_stopped_at_its_time():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        began = time.perf_counter()
        found = table.look(working, a_book(), registry=_registry(tmp, "hang"), timeout_s=1.0)
        print(f"    a look with a voice that hangs, stopped at 1 s, took {time.perf_counter() - began:.2f} s")  # printed, never asserted
        (note,) = _unknown(found)
        assert "did not answer within 1 s" in note["text"]
        # started without waiting, it is still running when first asked, and stopped once past its time
        running = voices.start(working, _registry(tmp, "hang"))
        assert voices.collect(working, running, timeout_s=600.0) == [] and "plants" in running  # within its time however slow the laptop: it sleeps a minute
        time.sleep(1.2)
        assert voices.collect(working, running, timeout_s=1.0) == ["plants"] and running == {}
        assert "did not answer" in voices.answer_of(working, "plants")["failed"]


def test_a_voice_with_nothing_to_say_is_not_asked():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry=_registry(tmp, "marker", when=lambda s: False))
        assert not (working.parent / "ran.txt").exists() and not (working / "voice.plants.json").exists()
        assert found["voices"] == {} and _unknown(found) == [] and all(not c["id"].startswith("voice.") for c in found["checks"])
    with tempfile.TemporaryDirectory() as tmp:  # a structure with no plants: a plant voice has nothing to say of it
        s = three()
        s.plants = []
        working = _started(tmp, s)
        found = table.look(working, a_book(), registry=_registry(tmp, "marker"))
        assert not (working.parent / "ran.txt").exists() and found["voices"] == {}
        assert set(voices.due(s)) == ({"standing", "standing.would", "assembly", "sun"} if s.places else {"standing", "standing.would", "assembly"}) and set(voices.due(three())) == {"plants", "sun", "gives", "standing", "standing.would", "assembly"}  # the registry the table uses: the plants' voice when there are plants, the sun's when there are plants or places, the standing sieve and the order of putting up whenever there is timber


def test_a_voice_that_cannot_be_started_is_told_of():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry={"plants": {"asks": "What do the plants say of it?", "run": [str(Path(tmp) / "no-such-program")], "when": lambda s: True}})
        (note,) = _unknown(found)
        assert "could not be started" in note["text"]


def test_paint_keeps_the_most_pressing_answer_at_each_step():
    one = {"a": {"step_m": 0.1, "says": "ffffffffff"}, "b": {"step_m": 0.5, "says": "ff"}}
    two = {"a": {"step_m": 0.45, "says": "fcnu"}, "c": {"step_m": 1.0, "says": "n"}}
    out = table.merged_paint(one, two)
    assert out["a"] == {"step_m": 0.1, "says": "ffcccnnnuu"}, out["a"]
    assert out["b"] == one["b"] and out["c"] == two["c"]
    assert table.merged_paint({"a": {"step_m": 0.1, "says": "fu"}}, {"a": {"step_m": 0.1, "says": "cf"}})["a"]["says"] == "cu"
    assert table.merged_paint({"a": {"step_m": 1.0, "says": "c"}}, {"a": {"step_m": 0.1, "says": "fnf"}})["a"]["says"] == "cnc"


def test_old_answers_go_when_a_table_is_begun_and_are_not_frozen():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry=_registry(tmp, "good"))
        assert (working / "voice.plants.json").exists()
        frozen = Path(tmp) / "frozen" / "posts-3"
        table.freeze(working, frozen)
        assert sorted(p.name for p in frozen.iterdir()) == [structure.TIMBER_FILE, structure.STRUCTURE_FILE]
        table.start(Path(tmp) / "frozen" / "two-posts", working, replace=True)
        assert not (working / "voice.plants.json").exists() and not (working / N.NOTES_FILE).exists()


def test_a_voice_speaks_of_the_years_and_one_that_does_not_is_still_heard():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.phase(working, "y0", 0, "Planted")
        table.phase(working, "y10", 10, "Year 10")
        found = table.look(working, a_book(), registry=_registry(tmp, "years"))
        assert found["voices"]["plants"]["answered"] and found["phases"] == [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Year 10", "year": 10}]
        assert found["stems"]["P.LM"]["y10"] == {"low_mm": 66, "high_mm": 75, "from": "observed"}
        assert {n["text"]: n.get("phase") for n in found["notes"] if n["check"] == "plants.thick"} == {"Too thin by year 10.": "y10", "Nothing known in year 0.": "y0"}
        # what is shown for a year is the paint with that year's merged in, the most pressing kept; a bond is one letter, step 0
        assert table.paint_for(found)["P.BD"] == {"step_m": 0, "says": "f"}
        assert table.paint_for(found, "y10")["P.BD"] == {"step_m": 0, "says": "u"} and table.paint_for(found, "y0")["P.BD"] == {"step_m": 0, "says": "f"}
        assert set(table.paint_for(found, "y10")["P.1"]["says"]) == {"n"} and table.paint_for(found, "y10")["P.1"]["says"] != found["paint"]["P.1"]["says"]
        assert table.merged_paint({"B": {"step_m": 0, "says": "f"}}, {"B": {"step_m": 0.1, "says": "fcu"}})["B"] == {"step_m": 0.1, "says": "fcu"}
        words = table.in_words(found)
        assert "Can these two stems join here?  1 unknown" in words  # a tally under any key
        assert words.index("About Planted (y0, year 0):") < words.index("Nothing known in year 0.") < words.index("About Year 10 (y10, year 10):") < words.index("Too thin by year 10.")
        assert "P.LM 66 to 75 mm (observed)" in words and "P.LM 30 mm (stock)" in words and "P.LM2 not known" in words
        # a note's evidence is carried untouched, and printed only when asked for
        (zero,) = [n for n in found["notes"] if n["text"] == "Nothing known in year 0."]
        assert zero["more"] == ["The one observation is a median of 17 stems.", "None was measured at year 0."]
        assert "median of 17" not in words
        fuller = table.in_words(found, more=True)
        assert fuller.index("Nothing known in year 0.") < fuller.index("      The one observation is a median of 17 stems.") < fuller.index("      None was measured at year 0.")
        assert "median of 17" in table.in_words(found, "y0", more=True) and "median of 17" not in table.in_words(found, "y10", more=True)
        ten = table.in_words(found, "y10")
        assert ten.startswith("Showing Year 10 (y10, year 10)") and "Too thin by year 10." in ten and "Nothing known in year 0." not in ten and "It cannot reach P.1 from its bed." in ten
        _refused(lambda: table.in_words(found, "y7"), "'y7' is not a phase", "y0, y10")
        # a voice that says nothing of the years is heard as before, and its notes are about no one year
        found = table.look(working, a_book(), registry=_registry(tmp, "good"))
        assert found["voices"]["plants"]["answered"] and "stems" not in found and "paint_by_phase" not in found and found["phases"]
        assert "About no one year:" in table.in_words(found)
        # one that says it out of shape is not heard, and says why
        found = table.look(working, a_book(), registry=_registry(tmp, "bad-years"))
        (note,) = _unknown(found)
        assert not found["voices"]["plants"]["answered"] and "its stems for P.LM in y10 are not" in note["text"]
        found = table.look(working, a_book(), registry=_registry(tmp, "bad-more"))
        (note,) = _unknown(found)
        assert not found["voices"]["plants"]["answered"] and "a note's more is a list of plain sentences" in note["text"]


# --- trees on the copies of a line ---------------------------------------------------------


def _with_willow(tmp: str) -> Path:
    working = _started(tmp)
    for phase_id, year in (("y0", 0), ("y5", 5), ("y10", 10)):
        table.phase(working, phase_id, year, f"Year {year}")
    table.plant(working, "P.willow", "salix-alba", "P.bed", "-", stock={"diameter_mm": 30, "length_m": 3.0, "age_years": 3}, cut="not_cut")
    return working


def _members(folder) -> dict:
    return {m["id"]: m for m in table.read(folder).living_members}


def test_a_tree_trained_on_a_line_is_trained_on_its_copies():
    with tempfile.TemporaryDirectory() as tmp:
        working = _with_willow(tmp)
        planted = _files(working)
        made = table.train(working, "P.LM1", "P.willow", "P.1", side="width+", gap_m=0.0, tie_every_m=0.5, counts=(60, "y10"))
        assert made == ["P.LM1", "Q.willow", "Q.LM1", "T.willow", "T.LM1"]
        s = table.read(working)
        assert structure.faults(s) == []
        plants, members = {p["id"]: p for p in s.plants}, _members(working)
        for copy_id, module in (("Q.willow", "Q"), ("T.willow", "T")):  # a plant of the same kind, stock and cut, in the copy's bed
            assert plants[copy_id]["bed"] == f"{module}.bed" and plants[copy_id]["climbs"] == []
            assert all(plants[copy_id][k] == plants["P.willow"][k] for k in ("taxon", "stock", "cut"))
        # the side turned by a cable's rule: across its width a mirrored copy faces the other way, a turned one does not
        assert (members["Q.LM1"]["side"], members["T.LM1"]["side"]) == ("width-", "width+")
        assert all(members[i]["counts"] == members["P.LM1"]["counts"] and members[i]["tie_every_m"] == 0.5 for i in ("Q.LM1", "T.LM1"))
        first = [p for _, p, _ in structure.stem_points(s, members["P.LM1"])]
        for copy_id, module in (("Q.LM1", "Q"), ("T.LM1", "T")):  # each copy's stem is where the module carries the first's
            into, _ = structure._into({m["id"]: m for m in s.modules}["P"])
            out, _ = structure._out_of({m["id"]: m for m in s.modules}[module])
            got = [p for _, p, _ in structure.stem_points(s, members[copy_id])]
            assert len(got) == len(first) and max(math.dist(out(into(a)), b) for a, b in zip(first, got)) < 1e-3, copy_id
        # a second member grows on from the first: each copy grows on from the first's copy, and on T.2, drawn from its other end, it runs against
        # that line from the same end of the timber in space as the first, so it starts where P.LM2 does and bends at the same distance along
        assert table.train(working, "P.LM2", "P.willow", "P.2", from_m=0.5, side="depth+", after="P.LM1", counts=(60, "y10"))[0] == "P.LM2"
        members = _members(working)
        assert (members["Q.LM2"]["after"], members["T.LM2"]["after"], members["T.LM2"]["plant"]) == ("Q.LM1", "T.LM1", "T.willow")
        length = next(m for m in table.read(working).lines if m.id == "T.2").path.length
        assert abs(members["T.LM2"]["from_m"] - (length - 0.5)) < 1e-6 and members["T.LM2"]["to_m"] == 0.0
        s = table.read(working)
        modules = {m["id"]: m for m in s.modules}
        into, _ = structure._into(modules["P"])
        out, _ = structure._out_of(modules["T"])
        first, copied = (structure.stem_points(s, members[i]) for i in ("P.LM2", "T.LM2"))
        assert math.dist(out(into(first[0][1])), copied[0][1]) < 1e-3 and math.dist(out(into(first[-1][1])), copied[-1][1]) < 1e-3
        filed_members = {m["id"]: m for m in json.loads((working / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))["living_members"]}
        assert abs(filed_members["T.LM2"]["tightest_bend_at_m"] - filed_members["P.LM2"]["tightest_bend_at_m"]) < 0.03
        assert structure.faults(s) == []
        # where a copy starts from the member it grows on from, room does not tell of the two meeting there
        assert not any(n["check"] == room.CHECK and "T.LM2" in n["about"] and "T.LM1" in n["about"] for n in table.look(working, a_book(), registry={})["notes"])
        assert len(table.read(working).plants) == 4  # no new plant for a second member
        # a bond between two members is put between their copies, each end where the module carries it
        plan = [{"state": "held", "by": "y0"}, {"state": "tested", "by": "y10", "test": {"what": "pulled apart"}}]
        assert table.bond(working, "P.BD1", [{"living": "P.LM1", "at_m": 1.0}, {"living": "P.LM2", "at_m": 0.8}], "crossed", "tied", "left", plan) == ["P.BD1", "Q.BD1", "T.BD1"]
        filed = {b["id"]: b for b in json.loads((working / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))["bonds"]}
        s = table.read(working)
        for copy_id, module in (("Q.BD1", "Q"), ("T.BD1", "T")):
            into, _ = structure._into({m["id"]: m for m in s.modules}["P"])
            out, _ = structure._out_of({m["id"]: m for m in s.modules}[module])
            assert all(math.dist(out(into(a)), b) < 1e-3 for a, b in zip(filed["P.BD1"]["ends_m"], filed[copy_id]["ends_m"])), copy_id
            assert abs(filed[copy_id]["angle_deg"] - filed["P.BD1"]["angle_deg"]) < 0.1
        assert filed["T.BD1"]["joins"][1] == {"living": "T.LM2", "at_m": 0.8}  # the same distance from where each starts
        assert structure.faults(s) == []
        # a bond between two modules is in neither, and has no copies
        assert table.bond(working, "PQ.BD", [{"living": "P.LM1", "at_m": 2.8}, {"living": "Q.LM1", "at_m": 2.8}], "crossed", "tied", "left", plan) == ["PQ.BD"]
        table.back(working)
        # a copy changed changes the first and every other, keeping their names
        table.train(working, "Q.LM1", "Q.willow", "Q.1", side="width-", gap_m=0.01, tie_every_m=0.4, counts=(60, "y10"))
        members = _members(working)
        assert len(members) == 6 and all(members[i]["gap_m"] == 0.01 and members[i]["tie_every_m"] == 0.4 for i in ("P.LM1", "Q.LM1", "T.LM1"))
        assert members["P.LM1"]["side"] == "width+"
        table.back(working)
        bonded = _files(working)

        # untrain, unbond and unplant take the copies with them, and back puts them all back
        table.take(working, "living_members", "T.LM2")  # a copy taken takes the first and the others
        assert sorted(_members(working)) == ["P.LM1", "Q.LM1", "T.LM1"] and not any(i in table.read(working).made["table"]["copies"] for i in ("P.LM2", "T.LM2"))
        table.back(working)
        table.take(working, "bonds", "P.BD1")
        assert table.read(working).bonds == []
        table.back(working)
        assert _files(working) == bonded
        _refused(lambda: table.unplant(working, "P.willow"), "while stems are trained from it", "P.LM1")
        table.unplant(working, "P.willow", take_with=True)
        assert [p["id"] for p in table.read(working).plants] == ["P.vine"] and table.read(working).living_members == [] and table.read(working).bonds == []
        table.back(working)
        assert _files(working) == bonded
        for undo in range(3):  # the bond, the second member, the first
            table.back(working)
        assert _files(working) == planted


def test_a_tree_on_copies_is_refused_where_nothing_says_which_bed():
    with tempfile.TemporaryDirectory() as tmp:
        working = _with_willow(tmp)
        s = table.read(working)
        s.beds = [b for b in s.beds if b["id"] != "Q.bed"]
        next(m for m in s.modules if m["id"] == "Q")["members"].remove("Q.bed")
        structure.write(s, working, replace=True, sound=False)
        before = _files(working)
        _refused(lambda: table.train(working, "P.LM1", "P.willow", "P.1"), "Q has no bed, so the copy of P.willow", "nowhere to be planted")
        assert _files(working) == before
        s.beds += [{"id": "Q.bed", "at_m": [3.0, 0.1, 0.0], "radius_m": 0.3, "depth_m": 0.6}, {"id": "Q.bed2", "at_m": [3.5, 0.5, 0.0], "radius_m": 0.3, "depth_m": 0.6}, {"id": "X.bed", "at_m": [9.0, 9.0, 0.0], "radius_m": 0.3}]
        next(m for m in s.modules if m["id"] == "Q")["members"] += ["Q.bed", "Q.bed2"]
        structure.write(s, working, replace=True, sound=False)
        table.train(working, "P.LM1", "P.willow", "P.1")  # two beds in Q, but the copy of P.bed is one of them: that says which
        assert {p["id"]: p["bed"] for p in table.read(working).plants}["Q.willow"] == "Q.bed"
        table.back(working)
        table.plant(working, "X.willow", "salix-alba", "X.bed", "-")
        _refused(lambda: table.train(working, "P.LM9", "X.willow", "P.1"), "Q has 2 beds (Q.bed, Q.bed2) and nothing says which the copy of X.willow goes in")


def test_a_working_copy_begun_from_trees_on_copies_knows_which_is_whose():
    with tempfile.TemporaryDirectory() as tmp:
        working = _with_willow(tmp)
        table.train(working, "P.LM1", "P.willow", "P.1", side="width+", counts=(60, "y10"))
        table.train(working, "P.LM2", "P.willow", "P.2", from_m=0.5, after="P.LM1", counts=(60, "y10"))
        plan = [{"state": "held", "by": "y0"}]
        table.bond(working, "P.BD1", [{"living": "P.LM1", "at_m": 1.0}, {"living": "P.LM2", "at_m": 0.8}], "crossed", "tied", "left", plan)
        table.string(working, "P.2")  # and the vine climbs nothing that is gone
        frozen = Path(tmp) / "frozen" / "posts-trained"
        table.freeze(working, frozen)
        again = Path(tmp) / "working" / "again"
        table.start(frozen, again)
        pairs = table.read(again).made["table"]["copies"]
        assert sorted(o for o, _ in pairs["P.LM1"]) == ["Q.LM1", "T.LM1"] and sorted(pairs["T.LM2"]) == [["P.LM2", -1], ["Q.LM2", -1]]
        assert sorted(o for o, _ in pairs["P.willow"]) == ["Q.willow", "T.willow"] and sorted(o for o, _ in pairs["Q.BD1"]) == ["P.BD1", "T.BD1"]
        table.train(again, "P.LM1", "P.willow", "P.1", side="width+", tie_every_m=0.3, counts=(60, "y10"))  # changed, the copies keep their names: none is made twice
        assert len(_members(again)) == 6 and _members(again)["T.LM1"]["tie_every_m"] == 0.3 and len(table.read(again).plants) == 4


def test_a_container_and_a_route_are_stated_carried_and_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.phase(working, "y0", 2026, "Planted")
        table.phase(working, "y5", 2031, "Year 5")
        before = _files(working)
        _refused(lambda: table.container(working, "C1", "P.9@1.0", 60), "'P.9' is not a line")
        _refused(lambda: table.container(working, "C1", "P.1@9.0", 60), "is not along P.1")
        _refused(lambda: table.container(working, "C1", "P.1@1.0", 60, side="up"), "--side is one of")
        _refused(lambda: table.container(working, "C1", "P.1@1.0", 60, until="y9"), "--until=y9 is not a phase")
        _refused(lambda: table.container(working, "C1", "P.1@1.0", 60, until_bond="B9"), "--until-bond=B9 is not a bond")
        assert _files(working) == before
        table.container(working, "C1", "P.1@1.0", 60, side="width+", size="400x300x300", from_phase="y0", until="y5", why="adds a plant at height")
        s = table.read(working)
        c1 = next(c for c in s.containers if c["id"] == "C1")
        assert c1["on"] == {"line": "P.1", "at_m": 1.0, "side": "width+"} and c1["size_mm"] == [400.0, 300.0, 300.0] and c1["from"] == "y0" and c1["until"] == "y5" and "watered_by" not in c1
        copies = [c for c in s.containers if c["id"] != "C1"]
        assert copies and all(c["on"]["line"] != "P.1" for c in copies), copies  # each copy of the line gets its own
        said = table.journal(working)[-1]["words"]
        assert said.startswith("C1: 60 litres (400 x 300 x 300 mm) hung on P.1's width+ face 1.00 m along it, ") and " m above the ground, from Planted, off at Year 5; nothing waters it yet (adds a plant at height)" in said, said
        assert table.did_words(table.journal(working)[-1]).startswith("C1: 60 litres"), table.did_words(table.journal(working)[-1])
        _refused(lambda: table.route(working, "R1", "water", "P.1:0-1.0:channel@width-", "C9"), "it serves 'C9', which is not a container")
        _refused(lambda: table.route(working, "R1", "water", "P.1:0-1.0:channel@width-,P.2:0-1.0:bore", "C1"), "it jumps", "this tool's own figure")
        _refused(lambda: table.route(working, "R1", "gas", "P.1:0-1.0:channel@width-", "C1"), "what it carries is one of")
        _refused(lambda: table.route(working, "R1", "water", "P.1:0-1.0:channel", "C1"), "a channel is on a face")
        table.route(working, "R1", "water", "P.1:0-1.0:channel@width-,P.1:1.0-1.2:clipped@width+", "C1", diameter_mm=16)
        assert table.journal(working)[-1]["words"].startswith("R1: carries water in 16 mm, 1.20 m along the timber (1.00 m channel, 0.20 m clipped): P.1 0.00 to 1.00 m (width-), then P.1 1.00 to 1.20 m (width+); serves C1"), table.journal(working)[-1]["words"]
        table.container(working, "C1", "P.1@1.0", 60, side="width+", from_phase="y0", until="y5")
        s = table.read(working)
        r1 = next(r for r in s.routes if r["id"] == "R1")
        assert r1["along"][0] == {"line": "P.1", "from_m": 0.0, "to_m": 1.0, "as": "channel", "face": "width-"} and r1["serves"] == ["C1"] and r1["diameter_mm"] == 16.0
        assert "watered by R1" in table.journal(working)[-1]["words"]  # said from R1's serves: the one place it is said
        route_copies = [r for r in s.routes if r["id"] != "R1"]
        assert route_copies and all(set(r["serves"]) <= {c["id"] for c in s.containers} - {"C1"} for r in route_copies), route_copies
        told = table.parts(working, "P.1")
        assert "C1" in told["hangs"]["containers"] and "R1" in told["hangs"]["routes"]
        assert "Containers (soil at height):" in table.parts_in_words(table.parts(working))
        _refused(lambda: table.remove(working, "P.1"), "containers hung on it: C1", "routes along it: R1")
        _files_before_extend = _files(working)
        table.extend(working, "P.1", start_m=0.2)
        s = table.read(working)
        assert next(c for c in s.containers if c["id"] == "C1")["on"]["at_m"] == 1.2 and next(r for r in s.routes if r["id"] == "R1")["along"][0]["to_m"] == 1.2
        table.back(working)
        assert _files(working) == _files_before_extend
        table.plant(working, "V.C1", "vitis-vinifera", "C1", "P.1", only=True, unknown_kind=True)
        _refused(lambda: table.uncontainer(working, "C1"), "while plants are planted in it: V.C1")
        table.back(working)
        table.unroute(working, "R1")
        s = table.read(working)
        assert "nothing waters C1, " in table.journal(working)[-1]["words"], table.journal(working)[-1]["words"]
        table.uncontainer(working, "C1")
        assert not table.read(working).containers
        for _ in range(5):
            table.back(working)
        assert _files(working) == before
        assert structure.faults(table.read(working)) == []


def test_a_no_that_was_there_before_is_not_new_and_a_move_that_only_changes_it_is_kept():
    s = three()  # and W.1, a straight upright timber standing where a span moved to T.2 at 1.0 m would also run through it
    co = lambda z: (3.51, 1.937, z)  # noqa: E731
    s.lines.append(Member("W.1", "primary", 0.06, 0.14, BezierPath([Anchor(co(0.5), co(0.5), co(1.2), (1.0, 0.0, 0.0)), Anchor(co(2.6), co(1.9), co(2.6), (1.0, 0.0, 0.0))]), "W", "branch", ("W.1.foot", "W.1.tip")))
    s.feet += structure.ground_ends(s.lines[-1:], level=0.5)
    assert structure.faults(s) == [], structure.faults(s)
    real_voices = dict(voices.VOICES)
    voices.VOICES.clear()  # no voice asked: what the try says is the same whether or not the plants' voice can answer in this checkout
    try:
        _no_new_no_when_it_was_there_before(s)
    finally:
        voices.VOICES.update(real_voices)


def _no_new_no_when_it_was_there_before(s):
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp, s)
        table.span(working, "P.1", 2.0, "T.2", 1.45, cable_id="X")  # through Q.2, about 25 mm into it
        found = table.look(working, a_book(), wait_s=0.0)
        noes = [n for n in found["notes"] if n["check"] == room.SPANS and n["says"] == "no"]
        assert [sorted(n["about"]) for n in noes] == [["Q.2", "X"]], noes
        nudge = f"python -m bower.table restring {working} X --to=T.2@1.5"  # a little: still through Q.2 alone, a little deeper
        said = table.try_moves(working, [nudge], wait_s=0.0, book=a_book())
        assert "`take` would keep it. The no on X, Q.2 stays (room.spans): " in said and " where it was " in said and "No new no." in said and "It cures no no" not in said, said
        assert "would take" not in said, said
        table.take_offer(working, nudge, book=a_book())
        assert _cables(working)["X"]["ends"][1]["at_m"] == 1.5  # kept
        # the words differ, the note is the same: matched by its check, what it is about (in any order) and its kind, never by its words
        before = [{**noes[0], "text": noes[0]["text"].replace("2", "9"), "about": list(reversed(noes[0]["about"]))}]
        new, staying = table.noes_set_against(before, noes)
        assert new == [] and len(staying) == 1
        assert table.noes_set_against([{**noes[0], "short": "another kind of fault", "kind": "another_kind_of_fault"}], noes)[0] == noes
        # into a second timber: the no about X and Q.2 and W.1 is new, as no no said it of W.1 before; taken back, the new no named
        files = _files(working)
        refused = _refused(lambda: table.take_offer(working, f"python -m bower.table restring {working} X --to=T.2@1.0", book=a_book()), "was taken back", "W.1")
        assert "[no] X, Q.2, W.1" in refused or "W.1" in refused.split("[no]", 1)[1], refused
        assert _files(working) == files and _cables(working)["X"]["ends"][1]["at_m"] == 1.5


def test_a_note_whose_cures_are_not_looked_for_yet_is_never_said_to_have_no_move_and_the_pass_apart_numbers_its_offers():
    real_voices = dict(voices.VOICES)
    voices.VOICES.clear()  # no voice asked: only the in-process checks are counted
    real_stamp, table._sources_stamp = table._sources_stamp, lambda: ("sources pinned for this test",)  # another builder saving bower/*.py mid-test would change every key
    try:
        with tempfile.TemporaryDirectory() as tmp:
            working = _started(tmp, three())
            table.span(working, "P.1", 2.0, "T.2", 1.45, cable_id="X")  # through Q.2: room.spans says no of it
            after = table.look(working, a_book(), wait_s=0.0, numbered=True, judge="apart", tried=False)  # a move's own look: room's cures left to come (and nothing started: BOWER_JUDGE_APART=0)
            (note,) = [n for n in after["notes"] if n["check"] == room.SPANS and n["says"] == "no"]
            assert note.get(table.meetings.CURES_KEY) == table.meetings.CURES_NOT_YET and not [m for m in note["moves"] if m.get("n")], note
            groups = table.stops(after)
            assert [x["about"] for x in groups["designer_cures_pending"]] == [note["about"]], groups["designer_cures_pending"]
            assert not [x for x in groups["designer_no_move"] if x["check"] == room.SPANS], groups["designer_no_move"]
            told = table.headline(after)
            assert told["yours_cures_pending"] == 1 and told["yours"] == told["yours_with_move"] + told["yours_no_move"] + 1, told
            assert "1 whose cures are not looked for yet)" in told["line"], told["line"]
            said = table.stops_words(after, working)
            assert "Yours, cures not looked for yet (1):" in said.splitlines() and "  To look for them:" in said.splitlines() and f"    python -m bower.table look {working}" in said.splitlines(), said  # a heading says whose and what; a command is on its own line
            assert "Yours, with no move the table can make" not in said or room.SPANS not in said.split("Yours, with no move the table can make", 1)[1].split("\n\n", 1)[0], said
            assert any("cures not looked for yet" in line for line in table.now_words(after, working)), table.now_words(after, working)
            printed = {tuple(o.get("commands") or [o["command"]]): o["n"] for o in after["offers"]}
            # the pass apart, called here in this process: the cures first, then the judging; no check is asked twice, and only those whose cures were left to come are asked at all
            asked_before, passes = dict(table.CHECKS_ASKED), table.CURES_LOOKED["passes"]
            table.judge_offers(working, a_book())
            here = str(Path(working).resolve())
            asked = {name: k - asked_before.get((f, name), 0) for (f, name), k in table.CHECKS_ASKED.items() if f == here and k - asked_before.get((f, name), 0)}
            assert table.CURES_LOOKED["passes"] == passes + 1, table.CURES_LOOKED
            assert "room" in asked and set(asked) <= {"room", "meetings", "travel", "making", "making.send", "places"} and set(asked.values()) == {1}, asked  # the checks whose first pass the move's own look took (the maker's send and places too), each once
            now = N.read(working)
            assert N.fresh(working, now) and not now.get("unnumbered")
            (cured,) = [n for n in now["notes"] if n["check"] == room.SPANS and n["says"] == "no"]
            assert table.meetings.CURES_KEY not in cured and [m["n"] for m in cured["moves"] if m.get("n")], cured
            assert [x["about"] for x in table.stops(now)["designer"] if x["check"] == room.SPANS] == [cured["about"]] and not table.stops(now)["designer_cures_pending"]
            for o in now["offers"]:  # a number printed before keeps its move; the new offers are numbered after them
                key = tuple(o.get("commands") or [o["command"]])
                assert o["n"] == printed[key] if key in printed else o["n"] > max(printed.values(), default=0), (o, printed)
            assert table.headline(now)["yours_cures_pending"] == 0
            offered = sorted(tuple(o.get("commands") or [o["command"]]) for o in now["offers"] if room.SPANS == o["check"])
            # a move elsewhere, then its own look: X's cures are left to come again, and the pass started again takes up those it found, asking no check for them
            table.block(working, "wall", (0.0, -1.0), "4x0.3", 3.0)
            again = table.look(working, a_book(), wait_s=0.0, numbered=True, judge="apart", tried=False)
            assert [n["about"] for n in again["notes"] if table._cures_pending(n)] == [note["about"]], [n["about"] for n in again["notes"] if table._cures_pending(n)]
            asked_before, passes, taken = dict(table.CHECKS_ASKED), table.CURES_LOOKED["passes"], table.CURES_LOOKED["taken_up"]
            judged = table.JUDGED["offers"]
            table.judge_offers(working, a_book())
            asked = {name: k - asked_before.get((f, name), 0) for (f, name), k in table.CHECKS_ASKED.items() if f == here and k - asked_before.get((f, name), 0)}
            assert table.CURES_LOOKED["taken_up"] == taken + 1 and table.CURES_LOOKED["passes"] == passes + 1 and asked.get("room") == 1, (table.CURES_LOOKED, asked)  # taken up at once, and the check asked once, last, in this state
            later = N.read(working)
            assert N.fresh(working, later) and not table.stops(later)["designer_cures_pending"], "taken up: the note has its offers again"
            assert sorted(tuple(o.get("commands") or [o["command"]]) for o in later["offers"] if room.SPANS == o["check"]) == offered
            spans = [o for o in later["offers"] if o["check"] == room.SPANS]
            assert spans and not [o for o in spans if o.get("unjudged")], "their judging was kept too: a move elsewhere left what it turns on as it was"
            assert not [o for o in later["offers"] if o.get("tried_before")], "every verdict from before the change was tried again in this state"
    finally:
        voices.VOICES.update(real_voices)
        table._sources_stamp = real_stamp


def test_after_a_typed_move_the_pass_apart_keeps_every_number_printed_though_it_names_the_folder_another_way():
    import os as _os

    def bare(o):
        return tuple(" ".join(c.split()[3:4] + c.split()[5:]) for c in (o.get("commands") or [o["command"]]))
    real_voices = dict(voices.VOICES)
    voices.VOICES.clear()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            working = _started(tmp, three())
            typed = Path(_os.path.relpath(working))  # as a person types it at the command line; the pass apart is started with its full path
            table.span(typed, "P.1", 2.0, "T.2", 1.45, cable_id="X")  # through Q.2: the room's cures left to come, and offers to judge
            printed = table.look(typed, a_book(), wait_s=0.0, numbered=True, judge="apart", tried=False)
            assert any(table._cures_pending(n) for n in printed["notes"]) and printed["offers"], "both the cures pass and the judging have work"
            was = {bare(o): o["n"] for o in printed["offers"]}
            table.judge_offers(Path(working).resolve(), a_book())  # the pass apart, cures first, then the judging, then the verdicts put in place
            now = N.read(working)
            mine = {bare(o): o["n"] for o in now["offers"]}
            for key, n in was.items():  # every number printed means the same move, or no move at all
                assert mine.get(key, n) == n, (key, n, mine.get(key))
                assert not [o for o in now["offers"] if o["n"] == n and bare(o) != key], ("given to another move", n)
            new = [n for key, n in mine.items() if key not in was]
            assert new and min(new) > max(was.values()), (new, was)  # the cures found are numbered after the highest printed
            assert now["highest_n"] >= max(mine.values())
    finally:
        voices.VOICES.update(real_voices)


def test_a_verdict_from_before_a_change_elsewhere_is_said_so_and_tried_again_and_a_new_no_found():
    real_voices = dict(voices.VOICES)
    voices.VOICES.clear()
    real_stamp, table._sources_stamp = table._sources_stamp, lambda: ("sources pinned for this test",)  # another builder saving bower/*.py mid-test would change every key
    try:
        with tempfile.TemporaryDirectory() as tmp:
            working = _started(tmp, three())
            table.span(working, "P.1", 2.0, "T.2", 1.45, cable_id="X")  # through Q.2
            table.look(working, a_book(), wait_s=0.0, numbered=True, judge="apart", tried=False)
            table.judge_offers(working, a_book())
            first = N.read(working)
            (to,) = [o for o in first["offers"] if o["check"] == room.SPANS and "--to=T.2@" in o["command"]]
            assert not to.get("makes_noes") and not to.get("unjudged") and not to.get("tried_before"), to
            # elsewhere: a timber W.9 put where X would run if its end were moved as offered; it is not X's record, nor Q.2's, nor P.1's or T.2's
            s = table.read(working)
            lines = {m.id: structure.as_filed(m) for m in s.lines}
            a = lines["P.1"].path.station_at(2.0).point
            b = lines["T.2"].path.station_at(float(to["command"].split("--to=T.2@")[1].split()[0])).point
            mid = tuple((p + q) / 2.0 for p, q in zip(a, b))
            table.draw(working, "W.9", None, [[mid[0], mid[1], 0.5], [mid[0], mid[1], mid[2] + 0.4]], section="60x140", word="branch")  # an upright from the ground, a move of its own
            before_commands = {tuple(table.offer_commands(m)) for n in first["notes"] for m in n.get("moves") or [] if isinstance(m, dict) and m.get("command")}  # copies too: they are tried as well
            again = table.look(working, a_book(), wait_s=0.0, numbered=True, judge="apart", tried=False)  # the change's own look: X's cures left to come again
            assert [n for n in again["notes"] if table._cures_pending(n) and "X" in n["about"]], "X's cures are left to come"
            written, real_put, real_move = [], table._put_notes, table._move
            judged = []
            table._put_notes = lambda folder, out, guard=True: (written.append(copy.deepcopy(out)), real_put(folder, out, guard))[1]
            here = str(Path(working).resolve())
            table._move = lambda args, *x, **k: (judged.append(((args[0],) + tuple(str(w) for w in args[2:]), table.CHECKS_ASKED[(here, "room")])), real_move(args, *x, **k))[1]
            try:
                table.judge_offers(working, a_book())
            finally:
                table._put_notes, table._move = real_put, real_move
            taken = written[0]  # the cures taken up, written at once: said as tried before the change, never as tried
            (shown,) = [o for o in taken["offers"] if tuple(o.get("commands") or [o["command"]]) == tuple(to.get("commands") or [to["command"]])]
            assert shown.get("tried_before") and shown["n"] == to["n"], shown
            assert table.TRIED_BEFORE_SAID in table.stops_words(taken, working) and shown["n"] in table.stops(taken)["offers_tried_before"]
            assert any(o["tried_before"] for o in table.now_fields(taken, working)["offers"]) or shown["n"] not in [o["n"] for o in table.now_fields(taken, working)["offers"]]
            last = N.read(working)
            same = [o for o in last["offers"] if tuple(o.get("commands") or [o["command"]]) == tuple(to.get("commands") or [to["command"]])]
            assert not [o for o in last["offers"] if o.get("tried_before")], "nothing from before the change is left said as from before"
            if same:  # still offered by the check asked in this state: then its trying here found the new no
                assert [x for x in same[0].get("makes_noes") or [] if "W.9" in x["about"]] and same[0]["words"].count("makes a new no") <= 1 and same[0]["n"] == to["n"], same
            else:  # the check, asked in this state, no longer offers it: W.9 is in its way
                assert not [o for o in last["offers"] if o["n"] == to["n"]], "its number is never given to another move"
            # nothing never tried waited behind the trying again: before the check was asked again, every offer not offered before was tried first
            rooms_before = min(k for _, k in judged) if judged else 0
            early = [c for c, k in judged if k == rooms_before]
            offered_before = {(a[0], a[2]) for cmd in before_commands for c in cmd for a in [table._command_args(working, c, offered=True)] if len(a) > 2}  # by move and what it moves: a curve's figures are written afresh each look
            stale_at = [i for i, c in enumerate(early) if c[:2] in offered_before]
            fresh_at = [i for i, c in enumerate(early) if i not in stale_at]
            assert not stale_at or not fresh_at or max(fresh_at) < min(stale_at), ([early[i] for i in fresh_at], sorted(offered_before))
    finally:
        voices.VOICES.update(real_voices)
        table._sources_stamp = real_stamp


def test_a_kind_the_plant_library_does_not_hold_is_refused_with_the_nearest_it_holds():
    held = table._library_taxa()
    if held is None:
        return  # no plant library beside this part: nothing to read the names from
    assert "clematis-armandi" in held  # read from its species folders, nothing written there
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        files = _files(working)
        said = _refused(lambda: table.plant(working, "P.clem", "clematis-armandii", "P.bed", "P.1"), 'The plant library holds no plant called "clematis-armandii".', "The nearest names it holds: clematis-armandi.", "--unknown-kind")
        assert _files(working) == files and table.journal(working) == [], said
        assert table.nearest_taxa("honeysuckle", held)[:1] and all(t.startswith("lonicera") for t in table.nearest_taxa("honeysuckle", held))  # a common name finds its kind
        table.plant(working, "P.clem", "clematis-armandi", "P.bed", "P.1", only=True)
        table.plant(working, "P.clem", "clematis-armandii", "P.bed", "P.1", only=True, unknown_kind=True)  # planted all the same, when asked
        assert {p["id"]: p for p in table.read(working).plants}["P.clem"]["taxon"] == "clematis-armandii"
        table.plant(working, "P.clem", "clematis-armandii", "P.bed", "P.1,P.2", only=True)  # changed in place, its kind kept: not asked again
        # the command line says the same, and makes nothing
        result = subprocess.run([sys.executable, "-m", "bower.table", "plant", str(working), "P.x", "clematis-armandii", "P.bed", "P.1"], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1])
        assert result.returncode != 0 and "The nearest names it holds: clematis-armandi." in result.stdout + result.stderr, result
        assert "P.x" not in {p["id"] for p in table.read(working).plants}


def test_a_container_given_no_face_is_hung_on_the_first_clear_one_and_said_and_tended_with_no_places():
    s = three()
    s.places.clear()  # containers and no places: each container is still said to be tended
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp, s)
        table.container(working, "C1", "P.1@1.0", 60)
        c = next(c for c in table.read(working).containers if c["id"] == "C1")
        face, words = room.clear_face(table.read(working), "P.1", 1.0, 60.0)
        assert face is not None and c["on"].get("side") == face, c  # written into the file
        assert words.rstrip(".") in table.journal(working)[-1]["words"] and f"hung on P.1's {face} face" in table.journal(working)[-1]["words"], table.journal(working)[-1]["words"]
        table.container(working, "C1", "P.1@1.0", 60, side="width-")
        assert next(c for c in table.read(working).containers if c["id"] == "C1")["on"]["side"] == "width-"  # a face given is kept as given
        assert not table.read(working).places
        found = table.look(working, a_book(), registry={}, ask=False)
        assert ["C1"] in [n["about"] for n in found["notes"] if n["check"] == "place.tend"] or table.places_check is None, [n["check"] for n in found["notes"]]  # and its copies, each


def test_a_container_on_a_block_and_the_keys_read_back_the_same():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.block(working, "wall", (0.0, -1.0), "4x0.3", 3.0)
        _refused(lambda: table.container(working, "C2", None, 30, on_block="wall", at="9,9,9"), "off wall's faces")
        _refused(lambda: table.container(working, "C2", None, 30, on_block="fence", at="0,-0.85,1.5"), "'fence' is not a block")
        table.container(working, "C2", None, 30, on_block="wall", at="0,-0.85,1.5")
        s = table.read(working)
        assert s.containers == [{"id": "C2", "on": {"block": "wall", "point": [0.0, -0.85, 1.5]}, "volume_l": 30.0, "size_mm": None, "from": None, "until": None, "until_bond": None}]
        assert "C2: 30 litres hung on wall at (0, -0.85, 1.5), 1.5 m above the ground" in table.journal(working)[-1]["words"] and "for good" in table.journal(working)[-1]["words"]
        structure.write(s, Path(tmp) / "again" / s.name, replace=True)
        assert structure.read(Path(tmp) / "again" / s.name).containers == s.containers


def test_a_stop_on_a_cable_is_measured_along_the_cable_from_its_own_start():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp, strung())  # P.2.c1 runs along P.2 from 0.2 m to 2.1 m: 1.9 m of its own
        own = table._climb_length(table.read(working), "P.2.c1")
        assert abs(own - 1.9) < 0.05, own
        table.plant(working, "P.c", "clematis-armandi", "P.bed", "P.2.c1", only=True, unknown_kind=True, stop=round(own - 0.1, 3))
        assert "along P.2.c1, from P.2.c1's start" in table.journal(working)[-1]["words"]
        _refused(lambda: table.plant(working, "P.c", "clematis-armandi", "P.bed", "P.2.c1", only=True, unknown_kind=True, stop=round(own + 0.1, 3)), "past its end", "from P.2.c1's start", f"P.2.c1 is {own:.2f} m long")  # within P.2's own length from P.2's start, past the cable's


def test_a_plant_changed_in_place_keeps_what_is_not_given_anew():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.plant(working, "P.k", "clematis-armandi", "P.bed", "P.1", only=True, unknown_kind=True, stock={"diameter_mm": 8, "length_m": 1.2, "age_years": 2}, cut=structure.CUTS[0], note="by the door")
        table.plant(working, "P.k", "clematis-armandi", "P.bed", "P.1", only=True, unknown_kind=True, stop=0.5)  # only a stop given
        plant = {p["id"]: p for p in table.read(working).plants}["P.k"]
        assert plant["stock"]["diameter_mm"] == 8 and plant["cut"] == structure.CUTS[0] and plant["note"] == "by the door" and plant["stop_m"] == 0.5, plant
        assert "kept as it was: its stock, cut, note" in table.journal(working)[-1]["words"], table.journal(working)[-1]["words"]


def test_a_plant_route_stops_along_its_last_support_and_is_refused_past_its_end():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        length = table._climb_length(table.read(working), "P.2")
        table.plant(working, "P.st", "clematis-armandi", "P.bed", "P.1,P.2", only=True, unknown_kind=True, stop=round(length / 2, 3))
        plant = {p["id"]: p for p in table.read(working).plants}["P.st"]
        assert plant["stop_m"] == round(length / 2, 3) and "stops" in table.journal(working)[-1]["words"], table.journal(working)[-1]
        files = _files(working)
        _refused(lambda: table.plant(working, "P.st", "clematis-armandi", "P.bed", "P.1,P.2", only=True, unknown_kind=True, stop=length + 1), "past its end", f"{length:.2f} m long")
        _refused(lambda: table.plant(working, "P.st", "clematis-armandi", "P.bed", "P.1,P.2", only=True, unknown_kind=True, stop="half"), "in metres")
        assert _files(working) == files
        table.plant(working, "P.st", "clematis-armandi", "P.bed", "P.1,P.2", only=True, unknown_kind=True)  # changed in place on the same last support: its stop stays
        assert {p["id"]: p for p in table.read(working).plants}["P.st"]["stop_m"] == round(length / 2, 3)
        table.plant(working, "P.st", "clematis-armandi", "P.bed", "P.1,P.2", only=True, unknown_kind=True, stop="-")
        assert "stop_m" not in {p["id"]: p for p in table.read(working).plants}["P.st"] and "cleared" in table.journal(working)[-1]["words"]
        result = subprocess.run([sys.executable, "-m", "bower.table", "plant", str(working), "P.st", "clematis-armandi", "P.bed", "P.1,P.2", "--only", "--unknown-kind", "--stop=0.3"], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1])
        assert result.returncode == 0 and {p["id"]: p for p in table.read(working).plants}["P.st"]["stop_m"] == 0.3, result.stdout + result.stderr



if __name__ == "__main__":
    from test_structure import run_all

    def _sides():
        for (cable_id, module), (side, start, end, far) in sorted(globals().get("SIDES_FOUND", {}).items()):
            print(f"    {cable_id} in {module}: {side}, {start} to {end}, {far} mm from where the module transforms carry it")

    run_all(globals(), after=_sides)

