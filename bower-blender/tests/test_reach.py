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
    assert whole["figures"]["above_ground"] == 5 and whole["says"] == "fine" and whole["measure"]  # the tally is a measure; each place's own note judges
    assert member["short"] == "a place to tend out of reach" and member["waits_on"] == "designer" and all(n.get("waits_on") for n in found)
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


def off_stem(s: Structure, member_id: str, point) -> float:
    """How far a point is from a stem's centre, read every centimetre by structure.stem_points, the evaluation its solid and its places are drawn from."""
    member = next(m for m in s.living_members if m["id"] == member_id)
    return min(math.dist(point, p) for _, p, _ in structure.stem_points(s, member, spacing=0.01))


def test_each_place_too_high_and_each_move_is_at_its_place_on_the_stem():
    s = post()
    _, found, _ = reach.check(s, book())
    member = next(n for n in found if n["about"] == ["LM0"])
    assert off_stem(s, "LM0", member["at"]) < 1e-6 and math.isclose(member["at"][2], member["figures"]["highest_m"], abs_tol=1e-6)  # its highest place, on the stem
    for move in member["moves"]:  # where the run would end: on the stem, at the reach figure's height
        assert off_stem(s, "LM0", move["at"]) < 1e-6 and math.isclose(move["at"][2], float(move["command"].split("--to=")[1].split()[0]), abs_tol=0.002)
    s = post(n=2)
    s.lines[1] = _straight("P1", (0.0, -0.16, 0.0), (0.0, -0.16, 4.0))
    s.living_members[1]["side"] = "depth+"
    s.bonds = [{"id": "BD.1", "joins": [{"living": "LM0", "at_m": 3.0}, {"living": "LM1", "at_m": 3.0}], "how": "side_by_side", "held_by": "tied", "bark": "left", "plan": [{"state": "held", "by": "y0"}]}]
    _, found, _ = reach.check(s, book())
    note = next(n for n in found if n["about"][:1] == ["BD.1"])
    size = 0.03 + 0.1  # a stem's thickness and a post's section: the join is between the two stems
    assert off_stem(s, "LM0", note["at"]) <= size and off_stem(s, "LM1", note["at"]) <= size and math.isclose(note["at"][2], 3.0, abs_tol=1e-6)
    (move,) = note["moves"]
    assert off_stem(s, "LM0", move["at"]) <= size and off_stem(s, "LM1", move["at"]) <= size and move["at"][2] < 0.1
    assert "at" not in next(n for n in found if n["about"] == [])  # the whole has no one place


def answers(found) -> str:
    """A short fingerprint of a check's whole answer, to hold it unchanged."""
    import hashlib

    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()[:16]


WAS = {  # reach.check's checks, notes and paint with the real book of care, taken before lines could come and go; retaken when the check came to say the heights it used (its more only), and when each note came to say who it waits on and the short name of its trouble, and the tally came to be a measure, and each cable's high fixings came to be told; retaken when each length along a stem came to name the stem and say it is from its start (words only)
    REPO.parent / "releases" / "crossed-willows-v1": "79f4eb8bf4b172a3",
    REPO.parent / "releases" / "trial-grove-stop1": "f8898481b7116f14",
    REPO / "work" / "room-slow" / "grove-trees-1": "199be6c12bbca14c",  # a working folder, not in git, passed over where absent
}


def test_with_no_line_phases_the_answer_is_as_it_was():
    care = reach.book_of_care()
    if care is None:
        return
    for folder, was in WAS.items():
        if folder.exists():
            assert answers(reach.check(structure.read(folder, sound=False), care, "here")) == was, folder


def test_a_tie_on_a_post_taken_away_is_not_tended_after():
    s = post(n=2)
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Ten", "year": 10}]
    whole = next(n for n in reach.check(s, book())[1] if n["about"] == [])
    assert "by_year" not in whole["figures"] and "In year" not in whole["text"]  # with no line phases, as before
    s.line_phases = {"P1": {"from": None, "until": "y10"}}
    whole = next(n for n in reach.check(s, book())[1] if n["about"] == [])
    assert whole["figures"]["by_year"] == [[0, 18], [10, 11]] and whole["text"].endswith("In year 0 there are 18 to tend and in year 10, 11: a tie on timber that is not there is not tended (P1).")
    assert whole["figures"]["places"] == 18  # the rest of the answer is as it was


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


def test_it_does_no_more_work_than_one_measure_of_each_place_it_tends():
    s, given = post(n=24), book()
    reach.WORK["places"] = 0
    tended = reach.tended(s)
    once = reach.WORK["places"]
    assert once == len(tended) > 24  # each place measured once: a stem's places and its timber's, for 24 lines
    reach.WORK["places"] = 0
    for _ in range(5):
        reach.check(s, given)
    assert reach.WORK["places"] == 5 * once, reach.WORK  # a check measures each place once, never again for each line or note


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


def test_the_check_says_the_heights_it_used_and_their_status():
    if not WILLOWS.exists():
        return
    bk = book()
    (check,) = reach.check(structure.read(WILLOWS, sound=False), bk)[0]
    (line,) = [x for x in check["more"] if x.startswith("The heights used")]
    for f in reach.FIGURES:
        assert f"{bk.get(f).value:g} m ({bk.get(f).status})" in line, line
    assert "from the ground" in line and "from steps" in line and "beyond reach" in line


def test_a_cable_with_both_ends_high_says_both_once_and_plainly():
    cable = {"id": "C1", "kind": "along", "line": "P0", "from_m": 2.3, "to_m": 3.2, "side": "width+", "off_m": 0.08, "diameter_mm": 4, "standing": {"status": "guess", "source": MADE_UP}}
    (note,) = [n for n in reach.check(post(cables=[cable], climbs=["C1"]), book())[1] if n["about"] == ["C1"]]
    assert note["text"] == "C1's ends are fixed 3.20 m up (from a tower or a lift) and 2.30 m up (from steps): a climber is tied to it there.", note["text"]
    cable["from_m"] = 3.0
    (note,) = [n for n in reach.check(post(cables=[cable], climbs=["C1"]), book())[1] if n["about"] == ["C1"]]
    assert note["text"] == "C1's ends are fixed 3.20 m and 3.00 m up, both from a tower or a lift: a climber is tied to it there.", note["text"]


def test_a_cable_fixed_out_of_reach_is_offered_its_end_moved_down_as_a_restring_tried():
    cable = {"id": "C1", "kind": "along", "line": "P0", "from_m": 0.5, "to_m": 3.9, "side": "width+", "off_m": 0.08, "diameter_mm": 4, "standing": {"status": "guess", "source": MADE_UP}}
    s, care = post(cables=[cable], climbs=["C1"]), book(limit=3.4, tower=3.4)
    (note,) = [n for n in reach.check(s, care, "work/posts")[1] if n["about"] == ["C1"]]
    assert note["says"] == "no"
    (move,) = note["moves"]
    assert move["command"] == f"python -m bower.table restring work/posts C1 --to={move['to_m']:g}" and 3.398 <= move["to_m"] <= 3.4, move["command"]
    assert "within the 3.4 m planned limit" in move["words"] and "leaving 2.90 m of cable C1, of its 3.40 m," in move["words"], move["words"]
    assert f"from 3.90 m to {move['to_m']:.2f} m along the timber P0, measured from P0's start" in move["words"], move["words"]  # every length says what it is along and from where
    taken = structure.Structure(**{**s.__dict__, "cables": [{**cable, "to_m": move["to_m"]}]})
    (after,) = [n for n in reach.check(taken, care, "work/posts")[1] if n["about"] == ["C1"]]
    assert after["says"] != "no", after["text"]
    cable_low = {**cable, "to_m": 3.0}  # within reach already: no move
    (note,) = [n for n in reach.check(post(cables=[cable_low], climbs=["C1"]), care, "work/posts")[1] if n["about"] == ["C1"]]
    assert note["says"] != "no" and not note["moves"]


def _high_cable(**more) -> dict:
    return {"id": "C1", "kind": "along", "line": "P0", "from_m": 0.5, "to_m": 3.9, "side": "width+", "off_m": 0.08, "diameter_mm": 4, "standing": {"status": "guess", "source": MADE_UP}, **more}


def _offer(s, care) -> dict:
    (note,) = [n for n in reach.check(s, care, "work/posts")[1] if n["about"] == ["C1"]]
    (move,) = note["moves"]
    return move


def test_a_shortening_that_leaves_a_route_s_stop_past_the_cable_s_end_carries_the_move_that_sets_it_to_the_new_end():
    from bower import table as T

    s, care = post(cables=[_high_cable()], climbs=["C1"]), book(limit=3.4, tower=3.4)
    s.plants[0]["stop_m"] = 3.2  # told to stop 3.2 m along C1, which is to be cut to about 2.9 m
    move = _offer(s, care)
    plant, restring = move["commands"]
    assert move["command"] == plant and plant.startswith("python -m bower.table plant work/posts PL0 salix-alba bed0 C1 --stop=") and restring.startswith("python -m bower.table restring work/posts C1 --to=")
    assert move["words"].startswith("2 moves, made as one change: the plant's stop first, then the cable.") and "PL0's route is told to stop 3.20 m along C1, from C1's start, past the cable's new end" in move["words"]
    stop = float(plant.split("--stop=")[1])
    taken = structure.Structure(**{**s.__dict__, "cables": [{**_high_cable(), "to_m": move["to_m"]}], "plants": [{**s.plants[0], "stop_m": stop}] + s.plants[1:]})
    assert 0.0 < T._climb_length(taken, "C1") - stop < 0.001  # taken together, the stop is at the cable's new end, never past it
    s.plants[0]["stop_m"] = 1.0  # a stop the shortened cable still holds: the cable alone, and the words say the stop stays
    move = _offer(s, care)
    assert "commands" not in move and "PL0's route stops 1.00 m along C1, from C1's start: still on the cable" in move["words"], move["words"]


def test_a_shortening_at_the_start_keeps_a_route_s_stop_where_it_is_on_the_timber():
    s, care = post(cables=[_high_cable(from_m=0.1, to_m=3.5)], climbs=["C1"]), book(limit=3.4, tower=3.4)
    s.lines = [_straight("P0", (0.0, 0.0, 4.0), (0.0, 0.0, 0.0))]  # the post drawn downwards: the cable's start, 0.1 m along it, is its high end
    s.feet = structure.ground_ends(s.lines)
    s.plants[0]["stop_m"] = 2.0
    move = _offer(s, care)
    plant, _ = move["commands"]
    assert abs(float(plant.split("--stop=")[1]) - (2.0 - 0.5)) < 0.02 and "the same place on the timber" in move["words"], move["words"]


def test_a_shortening_says_what_a_want_of_cover_on_the_cable_asks_and_that_no_least_length_is_given():
    s, care = post(cables=[_high_cable()], climbs=["C1"]), book(limit=3.4, tower=3.4)
    s.wants = [{"id": "cov-C1", "what": "cover", "of": "C1", "by": "y0", "least": 0.6, "most": None, "as": "share"}, {"id": "cov-m", "what": "cover", "of": "C1", "by": "y0", "least": 3.0, "most": None}]
    words = _offer(s, care)["words"]
    assert "cov-C1 asks 60% of C1's length covered by y0: 2.04 m of 3.40 m now, 1.74 m of 2.90 m after." in words, words
    assert "cov-m asks 3.00 m of C1 covered by y0; 2.90 m of cable would be left, less than it asks." in words, words
    assert "PL0's route ends on C1, climbing it to its end: 2.90 m of cable after this, of 3.40 m." in words
    assert "no note of the plants' gives the least length of cable a plant can use, so this does not judge" in words and "unstring" in words


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
