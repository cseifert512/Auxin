"""Reach for care: where every tended place is, and what it takes to get to it.

    python tests/test_reach.py

Needs no Blender. The last test reads ../releases/crossed-willows-v1 and is passed over where
that folder is not there. The book figures here are made up for the tests.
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

from bower import notes as N  # noqa: E402
from bower import reach, structure  # noqa: E402
from bower import book as books  # noqa: E402
from bower.book import Book  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

WILLOWS = REPO.parent / "releases" / "crossed-willows-v1"
MADE_UP = "made up for a test"


def book(ground=1.6, steps=2.6, tower=3.6, limit=3.6, leave_out=()) -> Book:
    """A book of care figures chosen for a test, written in the book's form to a folder of its own and read back as the table reads one."""
    values = dict(zip(reach.FIGURES, (ground, steps, tower, limit)))
    figures = {f: {"value": v, "unit": "m above the ground", "status": "guess", "source": MADE_UP, "read": False} for f, v in values.items() if f not in leave_out}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "care.json"
        path.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's care", "figures": figures}), encoding="utf-8")
        return reach.book_of_care(path)


def _straight(name: str, a, b, depth_axis=(0.0, 1.0, 0.0)) -> Member:
    third = tuple((q - p) / 3.0 for p, q in zip(a, b))
    anchors = [
        Anchor(tuple(a), tuple(p - t for p, t in zip(a, third)), tuple(p + t for p, t in zip(a, third)), depth_axis),
        Anchor(tuple(b), tuple(p - t for p, t in zip(b, third)), tuple(p + t for p, t in zip(b, third)), depth_axis),
    ]
    return Member(name, "primary", 0.1, 0.1, BezierPath(anchors), None, "post", (f"{name}.foot", f"{name}.top"))


def post(n: int = 1, tie: float | None = 0.5, height: float = 4.0, bonds=(), cables=(), climbs=()) -> Structure:
    """`n` straight upright posts `height` tall, 1 m apart, a stem tied every `tie` m up the depth- face of each from the ground to the top."""
    lines = [_straight(f"P{k}", (float(k), 0.0, 0.0), (float(k), 0.0, height)) for k in range(n)]
    stock = {"diameter_mm": 30, "length_m": 2.0, "age_years": 2, "standing": {"status": "given", "source": MADE_UP}}
    return Structure(
        name="posts",
        lines=lines,
        feet=structure.ground_ends(lines),
        beds=[{"id": f"bed{k}", "at_m": [float(k), -0.2, 0.0], "radius_m": 0.3, "depth_m": 0.6} for k in range(n)],
        cables=list(cables),
        plants=[{"id": f"PL{k}", "taxon": "salix-alba", "bed": f"bed{k}", "climbs": list(climbs) if k == 0 else [], "stock": dict(stock), "cut": "not_cut"} for k in range(n)],
        phases=[{"id": "y0", "name": "Planted", "year": 0}],
        living_members=[{"id": f"LM{k}", "plant": f"PL{k}", "along": f"P{k}", "from_m": 0.0, "to_m": None, "side": "depth-", "gap_m": 0.0, "after": None, "tie_every_m": tie, "counts": None} for k in range(n)],
        bonds=list(bonds),
        standing={"status": "guess", "source": MADE_UP},
    )


def test_a_stem_up_a_post_is_counted_by_band():
    s = post()
    places = reach.tended(s)
    whats = [p["what"] for p in places]
    assert whats == ["foot_of_stem"] + ["tie"] * 7 + ["tip"], whats  # ties at 0.5 to 3.5: none on the foot, none on the tip
    assert [round(p["height_m"], 3) for p in places] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
    assert places[0]["over"] == "bed0" and places[-1]["over"] == "bed0"  # straight above its bed, seen from above
    checks, found, paint = reach.check(s, book())
    assert checks[0]["id"] == reach.CHECK and not N.checks_out_of_shape(checks)
    assert checks[0]["bands"] == {"ground": 4, "steps": 2, "tower": 2, "beyond": 1}, checks[0]["bands"]
    assert checks[0]["places"] == {"fine": 4, "costs": 4, "no": 1, "unknown": 0}
    member = next(n for n in found if n["about"] == ["LM0"])
    assert member["says"] == "no" and "its tip, 4.00 m up, out of reach" in member["text"], member["text"]
    assert len(member["more"]) >= 9 and all(isinstance(x, str) for x in member["more"])
    assert [m["do"] for m in member["moves"]] == ["train", "train"]
    assert "--to=1.6" in member["moves"][0]["command"] and "--to=2.6" in member["moves"][1]["command"]
    assert "--side=depth-" in member["moves"][0]["command"] and "--tie=0.5" in member["moves"][0]["command"]  # every field given again, or train would put back its defaults
    whole = next(n for n in found if n["about"] == [])
    assert whole["figures"]["above_ground"] == 5 and whole["says"] == "no"
    assert paint["LM0"]["says"][0] == "f" and paint["LM0"]["says"][-1] == "n" and "c" in paint["LM0"]["says"]
    assert len(paint["LM0"]["says"]) == 41 and math.isclose(paint["LM0"]["step_m"], 0.1)
    assert all(n["rests_on"] and n["rests_on"][0]["status"] == "guess" for n in found)


def test_a_tie_on_the_tip_is_the_tip_s_and_no_tie_every_counts_no_ties():
    assert [p["what"] for p in reach.tended(post(tie=1.0))].count("tie") == 3  # 1, 2, 3: the one at 4 is the tip
    s = post(tie=None)
    assert [p["what"] for p in reach.tended(s)] == ["foot_of_stem", "tip"]
    _, found, _ = reach.check(s, book())
    assert "no ties are counted" in next(n for n in found if n["about"] == ["LM0"])["text"]


def test_a_bond_lands_in_its_band():
    for at, says, band in ((1.2, "fine", "ground"), (2.2, "costs", "steps"), (3.0, "costs", "tower"), (3.9, "no", "beyond")):
        s = post(n=2, bonds=[{"id": "BD.1", "joins": [{"living": "LM0", "at_m": at}, {"line": "P1", "at_m": at}], "how": "crossed", "held_by": "tied", "bark": "left", "plan": [{"state": "held", "by": "y0"}]}])
        bond = next(p for p in reach.tended(s) if p["what"] == "bond")
        assert math.isclose(bond["height_m"], at, abs_tol=1e-6), bond  # halfway between the stem and the other post's centre line, at the same height
        checks, found, paint = reach.check(s, book())
        notes = [n for n in found if n["about"][:1] == ["BD.1"]]
        if band == "ground":
            assert not notes  # a bond reached from the ground has no note of its own
        else:
            assert notes and notes[0]["says"] == says and notes[0]["figures"]["band"] == band, (at, notes)


def test_a_lower_place_is_offered_for_a_join_of_two_stems_that_run_together():
    s = post(n=2)
    s.lines[1] = _straight("P1", (0.0, -0.16, 0.0), (0.0, -0.16, 4.0))  # a second post just in front of the first, its stem on the face towards it
    s.living_members[1]["side"] = "depth+"  # so the two stems run side by side all the way up, barks touching
    s.bonds = [{"id": "BD.1", "joins": [{"living": "LM0", "at_m": 3.0}, {"living": "LM1", "at_m": 3.0}], "how": "side_by_side", "held_by": "tied", "bark": "left", "plan": [{"state": "held", "by": "y0"}]}]
    _, found, _ = reach.check(s, book())
    note = next(n for n in found if n["about"][:1] == ["BD.1"])
    assert note["moves"] and note["moves"][0]["do"] == "bond" and note["moves"][0]["joins"][0]["at_m"] < 0.1, note["moves"]
    assert "--plan=held@y0" in note["moves"][0]["command"]


def test_the_ends_of_a_climbed_cable_are_its_fixings():
    cable = {"id": "C1", "kind": "along", "line": "P0", "from_m": 0.3, "to_m": 3.2, "side": "width+", "off_m": 0.08, "diameter_mm": 4, "standing": {"status": "guess", "source": MADE_UP}}
    fixings = [p for p in reach.tended(post(cables=[cable], climbs=["C1"])) if p["what"] == "cable_fixing"]
    assert [p["id"] for p in fixings] == ["C1.end1", "C1.end2"] and [round(p["height_m"], 3) for p in fixings] == [0.3, 3.2]
    assert not [p for p in reach.tended(post(cables=[cable])) if p["what"] == "cable_fixing"]  # a cable nothing climbs is not tended


def test_no_book_or_a_figure_missing_is_unknown():
    s = post()
    for given in (None, book(leave_out=("reach.steps_m",)), book(ground=3.0, steps=2.0)):
        checks, found, paint = reach.check(s, given)
        assert all(n["says"] == "unknown" for n in found), [n["says"] for n in found]
        assert checks[0]["places"]["unknown"] == 9 and checks[0]["book"] is None
        assert set(paint["LM0"]["says"]) == {"u"}
        assert not any(n["moves"] for n in found)


def test_above_a_tower_and_below_the_limit_is_unknown():
    _, found, _ = reach.check(post(), book(limit=5.0))
    member = next(n for n in found if n["about"] == ["LM0"])
    assert member["says"] == "costs" and member["figures"]["by_band"]["between"] == 1  # costs outranks unknown, so the member says costs: the tip says unknown
    assert member["figures"]["by_band"] == {"ground": 4, "steps": 2, "tower": 2, "between": 1}


def test_the_check_says_what_it_does_not_look_at():
    checks, _, _ = reach.check(post(), book())
    more = " ".join(checks[0]["more"])
    for words in ("ground to stand on", "in the way", "slopes", "How often", "plant side"):
        assert words in more, words


def test_it_is_quick_enough_for_the_table():
    s, given = post(n=24), book()
    reach.check(s, given)
    began = time.perf_counter()
    for _ in range(5):
        reach.check(s, given)
    took = (time.perf_counter() - began) / 5
    print(f"    24 lines, a stem on each: {took * 1000:.1f} ms")
    assert took < 0.1, took


def test_the_crossed_willows_answer():
    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1 here")
        return
    s = structure.read(WILLOWS)
    checks, found, paint = reach.check(s, book(ground=1.8, steps=2.7, tower=8.0, limit=8.0))
    assert checks[0]["bands"] == {"ground": 10, "steps": 5, "tower": 4}, checks[0]["bands"]
    assert set(paint) == {"LM.A", "LM.B"}
    for n in found:
        print(f"    {n['says']:7s} {', '.join(n['about']) or 'all'}: {n['text']}")


def _the_real_book(path=None) -> str:
    """Whether book/care.json (or the book at `path`) is well formed, or that there is none here: the one test that reads a book it did not write."""
    found = reach.book_of_care(path)  # refused, in words, where it is there and faulty
    if found is None:
        return "skipped: no book in this checkout"
    assert all(f in found for f in reach.FIGURES), [f for f in reach.FIGURES if f not in found]
    assert reach._figures(found)[0] is not None, reach._figures(found)[1]
    return f"read {len(found.figures)} figures"


def test_the_real_book_is_well_formed_where_there_is_one():
    print(f"    {_the_real_book()}")
    with tempfile.TemporaryDirectory() as tmp:  # and with no book there, it passes and says so
        assert _the_real_book(Path(tmp) / "care.json") == "skipped: no book in this checkout"


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
