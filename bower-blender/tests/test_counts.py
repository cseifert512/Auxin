"""What counts as structure in each year, as planned and as recorded, and the day it was planted.

    python tests/test_counts.py

Needs no Blender.
"""
from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import counts as C  # noqa: E402
from bower import structure, table  # noqa: E402
from bower import notes as N  # noqa: E402
from bower.table import TableError  # noqa: E402
from test_structure import crossed  # noqa: E402
from test_table import a_book  # noqa: E402

TEST = {"what": "pulled apart", "result": "held", "source": "a test"}


def _notes(s, lines=()) -> dict:
    checks, notes, table_ = C.check(s, lines=list(lines))
    return {n["about"][0] if n["about"] else "": n for n in notes}


def _refused(call, *said, error=TableError) -> None:
    try:
        call()
    except error as found:
        assert all(words in str(found) for words in said), f"{said} not in {found}"
        return
    raise AssertionError("was not refused")


def test_as_planned_a_member_counts_once_it_is_due_and_its_bonds_are_tested():
    s = crossed()
    assert C.planned(s) == {"y0": [], "y3": [], "y5": [], "y10": ["LM.A", "LM.B"]}
    said = _notes(s)
    assert said["LM.A"]["says"] == "fine" and said["LM.A"]["phase"] == "y10" and "counts as structure from y10" in said["LM.A"]["text"]
    assert C.HOPE in said["LM.A"]["text"] and "As recorded it counts in no year yet" in said["LM.A"]["text"]
    s.bonds[0]["plan"] = [{"state": "held", "by": "y0"}, {"state": "tested", "by": "y5", "test": {"what": "pulled"}}]
    for m in s.living_members:
        m["counts"]["by"] = "y3"
    assert C.planned(s)["y3"] == [] and C.planned(s)["y5"] == ["LM.A", "LM.B"]  # due by y3, but the bond is tested only by y5
    s.bonds[0]["plan"].append({"state": "parted", "by": "y10"})
    assert C.planned(s)["y10"] == [] and C.planned(s)["y5"] == ["LM.A", "LM.B"]  # a bond planned to part stops counting there
    s = crossed()
    s.bonds[0]["plan"] = [{"state": "held", "by": "y0"}, {"state": "grown_over", "by": "y5"}]
    said = _notes(s)
    assert said["LM.A"]["says"] == "no" and "BD.1 is never planned as tested" in said["LM.A"]["text"] and "phase" not in said["LM.A"]
    assert all(v == [] for v in C.planned(s).values())


def test_a_member_joined_to_nothing_counts_for_nothing_and_one_with_no_target_is_unknown():
    s = crossed()
    s.bonds = []
    said = _notes(s)
    assert said["LM.A"]["says"] == "no" and "joined to nothing, so nothing can pass load to it" in said["LM.A"]["text"] and C.HOPE in said["LM.A"]["text"]
    assert said["LM.A"]["moves"][0]["do"] == "bond" and "python -m bower.table bond crossed <bond id> LM.A@<at_m>" in said["LM.A"]["moves"][0]["words"]
    assert all(v == [] for v in C.planned(s).values())
    s = crossed()
    s.living_members[0]["counts"] = None
    said = _notes(s)
    assert said["LM.A"]["says"] == "unknown" and said["LM.B"]["says"] == "fine"
    checks, _, _ = C.check(s, lines=[])
    assert checks[0]["id"] == C.PLANNED and checks[0]["stems"] == {"fine": 1, "costs": 0, "no": 0, "unknown": 1}


def test_as_recorded_needs_a_planting_date_a_tested_bond_and_a_stem_measured_thick_enough():
    s = crossed()
    tested = {"on": "2036-09-01", "about": "BD.1", "state": "tested", "by": "pull", "test": TEST}
    thick = {"on": "2036-09-01", "about": "LM.A", "at_m": 0.3, "diameter_mm": 85, "by": "tape"}
    assert all(v == [] for v in C.recorded(s, [tested, thick]).values())  # no planting date: nothing can be set against a year
    told = _notes(s, [tested, thick])[""]
    assert told["check"] == C.RECORDED and told["says"] == "unknown" and "No planting date is given" in told["text"] and "planted crossed YYYY-MM-DD" in told["moves"][0]["words"]
    s.planted_on = "2027-03-01"
    assert C.phase_dates(s)["y10"].isoformat() == "2037-03-01" and "" not in _notes(s)
    assert C.recorded(s, [tested, thick]) == {"y0": [], "y3": [], "y5": [], "y10": ["LM.A"]}
    assert C.recorded(s, [thick]) == {p: [] for p in ("y0", "y3", "y5", "y10")}  # the bond never tested
    assert C.recorded(s, [tested]) == {p: [] for p in ("y0", "y3", "y5", "y10")}  # never measured
    thinner = dict(thick, on="2037-01-10", diameter_mm=70)  # the last day it was measured, it was short of its 80 mm
    assert C.recorded(s, [tested, thick, thinner])["y10"] == []
    parted = {"on": "2036-12-01", "about": "BD.1", "state": "parted", "by": "seen"}
    assert C.recorded(s, [tested, thick, parted])["y10"] == []
    later = dict(tested, on="2037-06-01")
    assert C.recorded(s, [later, thick])["y10"] == []  # tested after the phase's date
    assert "As recorded it counts from y10" in _notes(s, [tested, thick])["LM.A"]["text"]
    s.planted_on = "2024-02-29"
    assert C.phase_dates(s)["y3"].isoformat() == "2027-02-28"


def test_a_planting_date_is_read_written_checked_and_taken_back():
    s = crossed()
    for wrong in ("2027-13-01", "1 March 2027", 2027):
        found = structure.faults(replace(s, planted_on=wrong))
        assert any("planted_on" in fault and "YYYY-MM-DD" in fault for fault in found), found
    with tempfile.TemporaryDirectory() as tmp:
        frozen = Path(tmp) / "frozen" / "crossed"
        structure.write(s, frozen)
        assert "planted_on" not in json.loads((frozen / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))  # written only where given
        assert N.record_state(frozen) is None
        working = Path(tmp) / "working" / "willows"
        table.start(frozen, working)
        before = (working / structure.STRUCTURE_FILE).read_bytes()
        assert table.planted(working, "2027-03-01") == ["planted_on"]
        assert table.read(working).planted_on == "2027-03-01" and json.loads((working / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))["planted_on"] == "2027-03-01"
        _refused(lambda: table.planted(working, "2027-02-30"), "is not a day written as YYYY-MM-DD")
        table.record(working, {"on": "2036-09-01", "about": "BD.1", "state": "tested", "by": "pull", "test": TEST})
        found = table.look(working, a_book(), registry={})
        assert N.fresh(working) and found["record_of"] == N.record_state(working) and found["counts"]["y10"]["recorded"] == []
        table.record(working, {"on": "2036-09-01", "about": "LM.B", "at_m": 0.2, "diameter_mm": 81, "by": "tape"})
        assert not N.fresh(working)  # a changed record leaves the notes stale, though the structure has not changed
        found = table.look(working, a_book(), registry={})
        assert N.fresh(working)
        assert found["counts"]["y10"] == {"planned": ["LM.A", "LM.B"], "recorded": ["LM.B"], "on": "2037-03-01"} and found["counts"]["y5"]["on"] == "2032-03-01"
        assert [c["stems"] for c in found["checks"] if c["id"] == C.PLANNED] == [{"fine": 2, "costs": 0, "no": 0, "unknown": 0}]
        words = C.in_words(table.read(working), found["counts"])
        assert C.HOPE in words and "Planted on 2027-03-01." in words and "as planned (hoped for)" in words
        assert any(row.startswith("10") and "LM.A, LM.B" in row and row.rstrip().endswith("LM.B") for row in words.splitlines())
        table.back(working)
        assert table.read(working).planted_on is None and (working / structure.STRUCTURE_FILE).read_bytes() == before
        found = table.look(working, a_book(), registry={})
        assert found["counts"]["y10"]["recorded"] == [] and any(n["check"] == C.RECORDED for n in found["notes"])
        frozen_again = Path(tmp) / "frozen" / "willows-planted"
        table.planted(working, "2027-03-01")
        table.freeze(working, frozen_again)
        assert structure.read(frozen_again).planted_on == "2027-03-01"


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
