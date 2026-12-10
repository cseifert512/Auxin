"""Can each module travel (bower/travel.py)? No Blender needed: python tests/test_travel.py

The book figures here are made up for the tests (book/ is not in git). The last test reads
../releases/trial-grove-stop1, which is ignored by git and passed over where it is absent.
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import book as books  # noqa: E402
from bower import structure, travel  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

MADE_UP = "made up for a test"
FIGURES = {
    "lorry.bed_length_m": 13.6, "lorry.bed_width_m": 2.45, "lorry.load_height_m": 2.6, "lorry.payload_kg": 24000,
    "load.notice_width_m": 2.9, "load.notice_length_m": 18.65, "load.escort_width_m": 3.5,
    "load.largest_width_m": 5.0, "load.largest_length_m": 27.4, "road.bridge_clearance_m": 4.6, "lowloader.deck_height_m": 0.6,
    "timber.density_kg_m3": 500,
    "crane.lorry_lift_kg": 1000, "crane.lorry_reach_m": 8, "crane.site_lift_kg": 1500, "crane.site_reach_m": 15,
}
SIDE = 0.1


def a_book(**changed):
    figures = {f: {"value": v, "unit": "a test's", "status": "guess", "source": MADE_UP, "read": False} for f, v in {**FIGURES, **changed}.items()}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "travel.json"
        path.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's travel", "figures": figures}), encoding="utf-8")
        return travel.book(path)


def straight(name, a, b, depth_axis=(0.0, 0.0, 1.0)):
    third = tuple((q - p) / 3.0 for p, q in zip(a, b))
    anchors = (Anchor(tuple(a), tuple(p - t for p, t in zip(a, third)), tuple(p + t for p, t in zip(a, third)), depth_axis),
               Anchor(tuple(b), tuple(p - t for p, t in zip(b, third)), tuple(p + t for p, t in zip(b, third)), depth_axis))
    return Member(name, "primary", SIDE, SIDE, BezierPath(anchors))


def frame(size: float, prefix: str = "F", at=(0.0, 0.0)) -> list:
    """A flat square frame of four timbers lying on the ground, each running a section past the corner so that they meet."""
    x, y, e = at[0], at[1], SIDE / 2.0
    corners = [(x - e, y, 0.05), (x + size + e, y, 0.05)], [(x + size, y - e, 0.05), (x + size, y + size + e, 0.05)], [(x + size + e, y + size, 0.05), (x - e, y + size, 0.05)], [(x, y + size + e, 0.05), (x, y - e, 0.05)]
    return [straight(f"{prefix}{k}", a, b, (0.0, 0.0, 1.0) if k % 2 == 0 else (0.0, 0.0, 1.0)) for k, (a, b) in enumerate(corners)]


def said(note: dict) -> str:
    """All a note says: its short text and the sentences behind it."""
    return " ".join([note["text"]] + note.get("more", []))


def held(lines: list, what: str) -> list:
    """Meetings stated at a frame's four corners, each `what`."""
    return [{"id": f"MT.{k}", "joins": [{"line": lines[k].id, "at_m": lines[k].path.length - SIDE / 2.0}, {"line": lines[(k + 1) % 4].id, "at_m": SIDE / 2.0}], "what": what} for k in range(4)]


def stated(lines: list, what: str = "lap", made: str | None = None, **more) -> Structure:
    s = Structure("frame", lines, **more)
    s.meetings = held(lines, what) if len(lines) == 4 else [m for k in range(0, len(lines), 4) for m in held(lines[k:k + 4], what)]
    for m in s.meetings if made else ():
        m["made"] = made
    return s


def test_with_no_book_it_says_the_box_and_unknown():
    s = Structure("post", [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 6.0), (1.0, 0.0, 0.0))])
    checks, notes, paint = travel.check(s, None)
    (note,) = notes
    assert note["says"] == "unknown" and paint == {} and checks[0]["book"] is None and note["waits_on"] == "maker"  # the lorry is the maker's figure
    assert "no modules" in said(note) and "without the book" in said(note)
    assert abs(note["figures"]["whole"]["box_m"][0] - 6.0) < 1e-3


def test_a_tall_post_travels_lying_down_on_one_lorry():
    s = Structure("post", [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 6.0), (1.0, 0.0, 0.0))])
    (note,) = travel.check(s, a_book())[1]
    assert note["says"] == "costs" and "lying on its side" in said(note) and "one standard lorry" in said(note) and "one piece" in said(note)
    l, w, h = note["figures"]["whole"]["box_m"]
    assert abs(l - 6.0) < 1e-3 and abs(w - SIDE) < 1e-3 and abs(h - SIDE) < 1e-3
    assert abs(note["figures"]["whole"]["kg"] - 6.0 * SIDE * SIDE * 500) < 0.1 and note["figures"]["whole"]["to_a_load"] == 2 * 24


def test_a_frame_wider_than_the_bed_goes_as_a_wide_or_high_load():
    (note,) = travel.check(stated(frame(3.2)), a_book())[1]
    assert note["says"] == "costs" and "wide, long or high load" in said(note)


def test_a_frame_too_big_for_any_lorry_says_no_and_what_is_over():
    s = stated(frame(7.0))
    for m in s.meetings:
        m["made"] = "shop"  # glued at its corners in the shop: one piece
    (note,) = travel.check(s, a_book())[1]
    assert note["says"] == "no" and "fits no lorry in the book" in said(note) and "over the" in said(note)


def test_meetings_made_on_site_hold_nothing_on_the_lorry_and_unsaid_both_are_given():
    s = stated(frame(7.0))
    for m in s.meetings:
        m["made"] = "site"
    (note,) = travel.check(s, a_book())[1]
    assert note["says"] == "costs" and "4 pieces" in note["text"] and len(note["figures"]["pieces"]) == 4
    s = stated(frame(7.0))  # nothing said of where they are made: both answers, and the word unknown where they differ
    (note,) = travel.check(s, a_book())[1]
    assert note["says"] == "unknown" and "Made in the shop" in note["text"] and "made on site" in note["text"], note["text"]
    assert note["figures"]["unmade"] == ["MT.0", "MT.1", "MT.2", "MT.3"] and note["figures"]["if_made_on_site"]["says"] == "costs"
    assert any("--made=shop" in line for line in note["more"]) and len(note["text"].split(". ")) <= 2


def test_the_piece_a_note_heads_with_is_the_largest_by_size_where_both_go_on_a_standard_lorry_and_says_how_it_is_laid():
    s = stated(frame(3.2))
    for m in s.meetings:
        m["made"] = "shop"
    s.lines.append(straight("LONG", (10.0, 0.0, 0.0), (13.4, 0.0, 0.0), (0.0, 0.0, 1.0)))  # a loose timber longer than the frame's sides, and far smaller than the frame
    (note,) = travel.check(s, a_book())[1]
    (big,) = [p for p in note["figures"]["pieces"] if len(p["lines"]) == 4]
    assert "the largest is 4 timbers joined in the shop (F0, F1, F2, F3), " + f"{big['box_m'][0]:.2f} m long" in note["text"] and "as it travels, " in note["text"], note["text"]


def test_a_long_timber_that_needs_a_long_load_heads_the_note_before_a_bigger_box_on_a_standard_lorry():
    s = stated(frame(3.2))
    for m in s.meetings:
        m["made"] = "shop"
    s.lines.append(straight("LONG", (10.0, 0.0, 0.0), (24.0, 0.0, 0.0), (0.0, 0.0, 1.0)))  # 14 m: longer than a standard bed, far smaller than the frame's box
    (note,) = travel.check(s, a_book())[1]
    assert "the largest is the timber LONG alone" in note["text"] and "0.10 m wide" in note["text"] and "a wide, long or high load" in note["text"], note["text"]  # the long timber, laid as it best goes
    assert note["figures"]["stated"]["largest"]["lines"] == ["LONG"] and note["figures"]["stated"]["largest"]["needs"].startswith("needs a wide, long or high load, by the travel book: ")


def test_the_reading_as_stated_leads_and_names_the_timbers_of_its_largest_piece():
    """A frame too big for a lorry, bolted at its corners in the shop: the note leads with the design as stated (one piece, every timber named, its sizes, weight and what it
    needs), then the reading with the bolts opened, labelled; the figures carry the stated reading's largest piece for another check to read."""
    s = stated(frame(7.0), "bolted", made="shop")
    (note,) = travel.check(s, a_book())[1]
    assert note["text"].startswith("As stated, the structure travels as one piece, 4 timbers joined in the shop (F0, F1, F2, F3), "), note["text"]
    assert note["text"].index("As stated") < note["text"].index("opened for the road") and "it fits no lorry in the travel book" in note["text"]
    big = note["figures"]["stated"]["largest"]
    assert note["figures"]["stated"]["pieces"] == 1 and big["lines"] == ["F0", "F1", "F2", "F3"] and len(big["box_m"]) == 3 and big["says"] == "no"
    assert big["kg"] == round(4 * 7.1 * SIDE * SIDE * 500) and big["needs"].startswith("fits no lorry in the travel book: ")
    (opened,) = note["figures"]["readings"]
    assert opened["reading"] == "bolted and bound opened" and opened["pieces"] == 4 and len(opened["largest"]["lines"]) == 1


def test_making_one_meeting_on_site_changes_the_reading_as_stated_and_the_piece_it_names():
    lines = frame(3.0)
    s = stated(lines, "lap", made="shop")
    (note,) = travel.check(s, a_book())[1]
    assert note["figures"]["stated"]["pieces"] == 1 and note["figures"]["stated"]["largest"]["lines"] == ["F0", "F1", "F2", "F3"]
    s.meetings[0]["made"] = "site"  # F0 and F1 come apart at MT.0: the frame is one bent piece of four timbers still, held at its three other corners
    (note,) = travel.check(s, a_book())[1]
    assert note["figures"]["stated"]["pieces"] == 1 and len(note["figures"]["stated"]["largest"]["lines"]) == 4
    s.meetings[2]["made"] = "site"  # one meeting more, MT.2: two pieces of two timbers each, and the largest named is one of them
    (note,) = travel.check(s, a_book())[1]
    assert note["figures"]["stated"]["pieces"] == 2 and len(note["figures"]["stated"]["largest"]["lines"]) == 2, note["figures"]["stated"]
    named = note["figures"]["stated"]["largest"]["lines"]
    assert note["text"].startswith("As stated, the structure travels as 2 pieces; the largest is 2 timbers joined in the shop (" + ", ".join(named) + "), "), note["text"]


def test_where_unsaid_meetings_are_made_the_reading_as_stated_says_so_and_the_other_follows_labelled():
    s = stated(frame(7.0), "bolted")  # nothing said of where: taken as made in the shop, and said so
    (note,) = travel.check(s, a_book())[1]
    assert note["text"].startswith("As stated (MT.0, MT.1, MT.2, MT.3 not saying where they are made, taken as made in the shop), the structure travels as one piece, 4 timbers"), note["text"]
    assert note["figures"]["stated"]["taken_as_shop"] == ["MT.0", "MT.1", "MT.2", "MT.3"]
    readings = {r["reading"]: r for r in note["figures"]["readings"]}
    assert readings["unsaid made on site"]["pieces"] == 4 and any(line.startswith("If they were made on site instead, it would travel as 4 pieces") for line in note["more"]), note["more"]


def test_timbers_that_meet_with_nothing_stated_are_not_taken_to_be_one_piece():
    (note,) = travel.check(Structure("frame", frame(7.0)), a_book())[1]
    assert note["says"] == "unknown" and "Nothing says how the 4 timbers of the structure are held" in said(note)
    assert "Assembled whole in the workshop" in said(note) and "Its largest timber loose" in said(note) and len(note["figures"]["unsaid"]) == 4


def test_opening_stated_bolted_meetings_says_whether_the_pieces_fit():
    (note,) = travel.check(stated(frame(7.0), "bolted"), a_book())[1]
    assert note["says"] == "costs" and "opened for the road, made on site instead: 4 pieces" in note["text"], said(note)
    (note,) = travel.check(stated(frame(7.0), "lap", made="shop"), a_book())[1]  # laps glued in the shop stay together
    assert note["says"] == "no" and "opened" not in said(note)


def test_modules_of_one_type_are_told_once():
    lines = frame(1.0, "A") + frame(1.0, "B", at=(3.0, 0.0))
    modules = [{"id": m, "type": "square", "origin_m": [x, 0.0, 0.0], "members": [f"{m}{k}" for k in range(4)]} for m, x in (("A", 0.0), ("B", 3.0))]
    checks, notes, _ = travel.check(stated(lines, modules=modules), a_book())
    (note,) = notes
    assert note["about"] == ["A", "B"] and "A and B travel alike" in said(note) and checks[0]["modules"]["costs"] == 2


def test_a_note_is_short_and_the_rest_is_behind_it():
    import re

    for s in (Structure("frame", frame(7.0)), stated(frame(7.0), "bolted"), stated(frame(7.0)), Structure("post", [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 6.0), (1.0, 0.0, 0.0))])):
        checks, notes, _ = travel.check(s, a_book())
        for note in notes:
            assert len(re.findall(r"\.(?: |$)", note["text"])) <= 2 and note["more"], note["text"]
            assert not any("not this check's to promise" in line for line in note["more"]) and any("not this check's to promise" in line for line in checks[0]["more"])


def answers(found) -> str:
    """A short fingerprint of a check's whole answer, to hold it unchanged."""
    import hashlib
    import json

    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()[:16]


WAS = {"crossed-willows-v1": "6d55bbcdf9e84e7d", "trial-grove-stop1": "de61804d7d6e22d1"}  # travel.check's whole answer with the real book, taken before lines could come and go; retaken when each open note came to carry a short name (short, nothing else changed); retaken when the largest piece came to say how it is laid (its words only), and when each note came to say who it waits on (waits_on only)


def test_with_no_line_phases_the_answer_is_as_it_was():
    try:
        real = travel.book()
    except Exception:  # the book of loads is not on this machine
        return
    if real is None:  # the same, said without an error: book/ is not in git, so a fresh clone has none
        return
    for name, was in WAS.items():
        folder = REPO.parent / "releases" / name
        if folder.exists():
            assert answers(travel.check(structure.read(folder, sound=False), real)) == was, name


def test_what_travels_is_what_is_there_in_the_first_year():
    s = Structure("frame", frame(7.0))
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Ten", "year": 10}]
    before = travel.check(s, a_book())
    s.line_phases = {s.lines[0].id: {"from": "y10", "until": None}}  # the first timber comes in year 10
    checks, notes, _ = travel.check(s, a_book())
    assert notes[0]["figures"]["timbers"] == before[1][0]["figures"]["timbers"] - 1
    assert checks[0]["more"][-1] == f"What travels is what is there in year 0: {s.lines[0].id} is not there then, and is left out."
    s.line_phases = {s.lines[0].id: {"from": None, "until": "y10"}}  # taken away later: it travels
    assert travel.check(s, a_book())[1] == before[1]


def test_it_never_says_fine():
    for s in (Structure("post", [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))]), Structure("frame", frame(1.0)), stated(frame(1.0))):
        assert all(n["says"] != "fine" for n in travel.check(s, a_book())[1])


def test_the_grove_is_measured_with_no_more_work_than_it_takes():
    """Counts the work, not the time: one box worked out for each module and each piece, and a bounded number of ways up laid for each."""
    from bower import structure

    folder = REPO.parent / "releases" / "trial-grove-stop1"
    if not folder.exists():
        print(f"    passed over: no {folder.name} on this machine")
        return
    s = structure.read(folder)
    was = dict(travel.WORK)
    began = time.perf_counter()
    _, notes, _ = travel.check(s, a_book())
    boxes, ways = travel.WORK["boxes"] - was["boxes"], travel.WORK["ways"] - was["ways"]
    print(f"    {len(notes)} note(s): {boxes} boxes, {ways} ways up laid, in {time.perf_counter() - began:.1f} s (printed, not asserted)")
    assert [(n["about"], n["says"]) for n in notes] == [(["A", "B"], "unknown")]  # nothing says how a module's blades are held
    assert boxes <= 2 + 2 * len(s.lines) and ways <= boxes * (travel.UPS + 3 + 3 * 8 * 40)  # a module or a piece each; the ways up tried, then the best few turned (at most forty turnings each)




def test_a_box_kept_on_disk_is_the_same_to_the_figure_and_never_stale():
    s = stated(frame(3.0), "lap")
    fresh = travel.check(s, a_book())
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "frame"
        structure.write(s, folder)
        first = travel.check(s, a_book(), folder=folder)
        assert first == fresh and travel.check.asked > 0 and (folder / travel.KEPT_FILE).exists()
        again = travel.check(s, a_book(), folder=folder)
        assert again == fresh and travel.check.asked == 0  # served from disk, to the figure
        moved = stated(frame(3.5), "lap")
        assert travel.check(moved, a_book(), folder=folder) == travel.check(moved, a_book()) and travel.check.asked > 0  # a changed piece is worked out again
        narrow = a_book(**{"lorry.bed_width_m": 2.0})
        assert travel.check(s, narrow, folder=folder) == travel.check(s, narrow)
        travel.check(s, narrow, folder=folder)
        assert travel.check.asked == 0
        travel.check(s, a_book(), folder=folder)
        assert travel.check.asked > 0  # what was kept for other figures is not served: the file keeps only what the last look used


def test_a_first_pass_without_cures_does_not_split_and_says_so_and_the_cures_give_the_whole_answer():
    import json
    from bower import meetings
    s = stated(frame(3.2))
    for m in s.meetings:
        m["made"] = "shop"
    small = {"lorry.bed_width_m": 1.0, "load.largest_width_m": 1.0, "load.escort_width_m": 1.0, "lorry.load_height_m": 1.0, "road.bridge_clearance_m": 1.6}  # the frame, 3.2 m across, fits no lorry any way up
    travel.SPLIT_WORK["tried"] = 0
    whole = travel.check(s, a_book(**small))
    (note,) = whole[1]
    assert note["moves"] and travel.SPLIT_WORK["tried"] > 0, note  # its split tried, each meeting made on site
    travel.SPLIT_WORK["tried"] = 0
    first = travel.check(s, a_book(**small), cures=False)
    assert travel.SPLIT_WORK["tried"] == 0 and first[1][0][meetings.CURES_KEY] == meetings.CURES_NOT_YET and not first[1][0]["moves"]
    assert first[1][0]["says"] == note["says"]
    assert json.dumps(travel.check(s, a_book(**small)), sort_keys=True) == json.dumps(whole, sort_keys=True)


def test_the_book_is_read_from_the_folder_its_variable_names_and_with_none_every_figure_is_unknown_and_named(tmp_path):
    import os

    s = Structure("post", [straight("P", (0.0, 0.0, 0.0), (0.0, 0.0, 6.0), (1.0, 0.0, 0.0))])
    was = os.environ.get(travel.BOOK_VARIABLE)
    try:
        empty = tmp_path / "empty"
        empty.mkdir()
        os.environ[travel.BOOK_VARIABLE] = str(empty)
        assert travel.book_path() == empty / "travel.json" and travel.book() is None  # the building's own book is never read past the variable
        checks, (note,), _ = travel.check(s, travel.book())
        assert checks[0]["unknown_figures"] == list(travel.FIGURES) and note["says"] == "unknown"
        assert "travel.json in the folder BOWER_TRAVEL_BOOK_DIR names" in said(note) and all(f in said(note) for f in travel.FIGURES)
        assert str(tmp_path) not in said(note)  # no absolute path in what a designer reads
        mine = tmp_path / "mine"
        mine.mkdir()
        figures = {f: {"value": v, "unit": "a test's", "status": "guess", "source": MADE_UP, "read": False} for f, v in FIGURES.items() if f != "timber.density_kg_m3"}
        (mine / "travel.json").write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's partial travel", "figures": figures}), encoding="utf-8")
        os.environ[travel.BOOK_VARIABLE] = str(mine)
        bk = travel.book()
        assert bk is not None and bk.name == "a test's partial travel"
        checks, (note,), _ = travel.check(s, bk)
        assert checks[0]["unknown_figures"] == ["timber.density_kg_m3"] and note["says"] == "unknown" and "kg" not in note["figures"]["whole"]  # no default density
        assert "gives no figure for the timber's density (timber.density_kg_m3)" in said(note)
    finally:
        if was is None:
            os.environ.pop(travel.BOOK_VARIABLE, None)
        else:
            os.environ[travel.BOOK_VARIABLE] = was


if __name__ == "__main__":
    import inspect
    import tempfile
    from pathlib import Path as _Path

    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        if "tmp_path" in inspect.signature(fn).parameters:  # as pytest gives it: a fresh folder of its own
            with tempfile.TemporaryDirectory() as tmp:
                fn(_Path(tmp))
        else:
            fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
