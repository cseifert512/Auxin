"""Cables and plants in a structure, the moves that put them there, and the voices that answer about them at the table.

    python tests/test_cables.py

Needs no Blender and no Node: the voices here are small Python scripts that stand in for
the real ones. The figures in them are made up for these tests.
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import structure, table, voices  # noqa: E402
from bower import notes as N  # noqa: E402
from bower.member import Member  # noqa: E402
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

        assert table.plant(working, "P.ivy", "hedera-helix", "P.bed", "P.1.c1, P.2", by="a test") == ["P.ivy"]
        planted = {p["id"]: p for p in table.read(working).plants}
        assert planted["P.ivy"] == {"id": "P.ivy", "taxon": "hedera-helix", "bed": "P.bed", "climbs": ["P.1.c1", "P.2"]}
        assert structure.home(table.read(working))["P.ivy"]["id"] == "P"
        table.plant(working, "P.ivy", "hedera-helix", "P.bed", ["P.1.c1"], note="only the cable")  # changed in place
        assert [p["id"] for p in table.read(working).plants] == ["P.vine", "P.ivy"]
        _refused(lambda: table.plant(working, "P.rose", "rosa", "P.1", ["P.1.c1"]), "is not a bed")
        _refused(lambda: table.plant(working, "P.rose", "rosa", "P.bed", ["P.1.c7"]), "climbs 'P.1.c7'")
        _refused(lambda: table.plant(working, "P.1.c1", "rosa", "P.bed", ["P.1"]), "not a plant")

        # a cable a plant climbs is taken away all the same: the plant is then told of, not refused
        assert sorted(table.unstring(working, "T.1.c1")) == ["P.1.c1", "Q.1.c1", "T.1.c1"]
        s = table.read(working)
        assert s.cables == [] and all(i not in s.made["table"]["copies"] for i in made)
        found = table.look(working, a_book(), ask=False, registry={})
        told = [n for n in found["notes"] if n["check"] == table.SOUND]
        assert any("P.ivy: climbs 'P.1.c1', which is not a cable or a line" in n["text"] and n["about"] == ["P.ivy"] and n["says"] == "no" for n in told)
        assert table.unplant(working, "P.ivy") == ["P.ivy"]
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
        assert len(paint) == 32 and set(paint[11:21]) == {"n"} and "n" not in paint[:8] + paint[-8:], paint
        assert found["paint"]["P.vine.only"] == {"step_m": 0.5, "says": "uu"}
        words = table.in_words(found)
        assert "It cannot reach P.1 from its bed.  (rests on a guess)" in words and "Its stem is thick here." in words and "Not answered" not in words
        # asked nothing, the answer already there is still for this state, and is heard
        assert table.look(working, a_book(), ask=False, registry=_registry(tmp, "fail"))["voices"]["plants"]["answered"]
        # once the structure changes, it is not
        table.nudge(working, "P.2", -1, (0.0, 0.0, 0.1))
        found = table.look(working, a_book(), ask=False, registry=_registry(tmp, "good"))
        (note,) = _unknown(found)
        assert note["says"] == "unknown" and note["about"] == [] and "has not yet answered for the structure as it now stands" in note["text"]
        assert not found["voices"]["plants"]["answered"] and "plants.reach" not in [c["id"] for c in found["checks"]]
        assert "Not answered: plants" in table.in_words(found)


def test_a_voice_that_does_not_answer_is_unknown_and_never_fine():
    for mode, words in (("stale", "has not yet answered"), ("fail", "stopped with exit code 3: the plant library is not there"), ("rubbish", "did not print one JSON object"), ("other", "answered as 'birds'")):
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


def test_a_voice_that_hangs_is_stopped_at_its_time():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        began = time.perf_counter()
        found = table.look(working, a_book(), registry=_registry(tmp, "hang"), timeout_s=1.0)
        took = time.perf_counter() - began
        assert took < 8.0, took
        (note,) = _unknown(found)
        assert "did not answer within 1 s" in note["text"]
        # started without waiting, it is still running when first asked, and stopped once past its time
        running = voices.start(working, _registry(tmp, "hang"))
        assert voices.collect(working, running, timeout_s=1.0) == [] and "plants" in running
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
        assert voices.due(s) == {} and list(voices.due(three())) == ["plants"]  # the registry the table uses: plants, when there are plants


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


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    if "SIDES_FOUND" in globals():
        for (cable_id, module), (side, start, end, far) in sorted(SIDES_FOUND.items()):
            print(f"    {cable_id} in {module}: {side}, {start} to {end}, {far} mm from where the module transforms carry it")
    print(f"{len(tests)} passed")
