"""The table: a line drawn fresh, a line taken away, where it stands, two movers at once, and a checkout with no book.

    python tests/test_drawing.py

Needs no Blender.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import making, structure, table, travel, voices
from bower import notes as N  # noqa: E402
from bower.book import BookError  # noqa: E402
from bower.table import TableError  # noqa: E402
from test_cables import FAKE, _files, _refused, _started  # noqa: E402
from test_table import a_book  # noqa: E402

# Every test here carries its own books or none: bower-blender/book/ is not in git, so no test reads it.
BOOK_VARIABLES = (table.MAKING_BOOK_VARIABLE, table.CARE_BOOK_VARIABLE, table.TRAVEL_BOOK_VARIABLE, "BOWER_STANDING_BOOK_DIR")
NO_BOOKS = tempfile.mkdtemp(prefix="no-books-")
os.environ.update({var: NO_BOOKS for var in BOOK_VARIABLES})


def _lines(folder) -> dict:
    return {m.id: m for m in table.read(folder).lines}


def _bezier(m, by=(0.0, 0.0, 0.0)) -> list:
    return [[[c + d for c, d in zip(p, by)] for p in (a.co, a.handle_left, a.handle_right)] for a in structure.as_filed(m).path.anchors]


def test_a_line_drawn_in_a_module_is_drawn_in_each_copy_and_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)  # P, its mirror image Q, and T turned 70 degrees and standing half a metre up
        before = _files(working)
        first = _lines(working)["P.1"]
        made = table.draw(working, "P.3", "P.1", _bezier(first, (0.3, 0.2, 0.0)), module="P", facing_like=True)
        assert made == ["P.3", "P.3.start.foot", "Q.3", "Q.3.start.foot", "T.3", "T.3.start.foot", "P", "Q", "T"], made
        s = table.read(working)
        assert structure.faults(s) == []  # the three posts are still copies, every foot on its end
        lines = _lines(working)
        drawn = lines["P.3"]
        assert (drawn.family, drawn.width, drawn.depth, drawn.role, drawn.parent) == (first.family, first.width, first.depth, first.role, "P")
        # drawn running the way P.1 runs and --facing-like, it faces as P.1 does at each anchor
        assert "faced like P.1 (--facing-like)" in table.did_words(table.journal(working)[-1])
        assert all(math.dist(a.depth_axis, b.depth_axis) < 1e-6 for a, b in zip(drawn.path.anchors, structure.as_filed(first).path.anchors))
        modules = {m["id"]: m for m in s.modules}
        for copy_id, module in (("Q.3", "Q"), ("T.3", "T")):
            into, _ = structure._into(modules["P"])
            out, _ = structure._out_of(modules[module])
            for k in range(9):
                p, q = (lines[i].path.station_at(lines[i].path.length * k / 8).point for i in ("P.3", copy_id))
                assert math.dist(out(into(p)), q) < 1e-4, (copy_id, k)
            assert copy_id in modules[module]["members"] and f"{copy_id}.start.foot" in modules[module]["members"]
        feet = {f["id"]: f for f in s.feet}
        assert abs(feet["T.3.start.foot"]["at_m"][2] - 0.5) < 1e-6  # the copy's foot follows the first's, at its module's level
        pairs = s.made["table"]["copies"]
        assert sorted(pairs["P.3"]) == [["Q.3", 1], ["T.3", 1]]
        # a line in no module, with its own section and word, and no foot where no end is on the ground
        assert table.draw(working, "free", "P.2", [[0.0, -2.0, 1.0], [1.0, -2.0, 1.5], [2.0, -2.0, 1.0]], section="80x200", word="rim") == ["free"]
        free = _lines(working)["free"]
        assert (free.width, free.depth, free.family, free.parent) == (0.08, 0.2, "rim", None)
        assert all(abs(sum(p * q for p, q in zip(a.depth_axis, table._direction(free.path.anchors, i)))) < 1e-4 for i, a in enumerate(free.path.anchors))  # square to the curve, to what a filed handle holds
        # a moved copy moves the new line too
        assert sorted(table.nudge(working, "Q.3", -1, (0.0, 0.0, 0.1))) == ["P.3", "Q.3", "T.3"] and structure.faults(table.read(working)) == []
        for _ in range(3):
            table.back(working)
        assert _files(working) == before


def test_a_line_is_drawn_only_where_it_can_be():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = _files(working)
        good = _bezier(_lines(working)["P.1"], (0.3, 0.0, 0.0))
        _refused(lambda: table.draw(working, "P.2", "P.1", good), "'P.2' is already the name of something")
        _refused(lambda: table.draw(working, "P.bed", "P.1", good), "already the name of something", "beds")
        _refused(lambda: table.draw(working, "N", "P.9", good), "'P.9' is not a line")
        _refused(lambda: table.draw(working, "N", "P.1", good, module="Z"), "'Z' is not a module", "P, Q, T")
        _refused(lambda: table.draw(working, "N", "P.1", [[0, 0, 0]]), "a list of two or more")
        _refused(lambda: table.draw(working, "N", "P.1", [[0, 0, 1], [0, 0, 1]]), "anchors 0 and 1 are in one place")
        _refused(lambda: table.draw(working, "N", "P.1", [[[0, 0, 1], [0, 0, 1], [0, 0, 1]], [[1, 0, 1], [0.5, 0, 1], [1, 0, 1]]]), "do not make a curve", "stands still")
        _refused(lambda: table.draw(working, "N", "P.1", "[[0, 0"), "not JSON")
        _refused(lambda: table.draw(working, "N", "P.1", [["a", 1, 2], [0, 0, 1]]), "anchor 0 is not")
        _refused(lambda: table.draw(working, "N", "P.1", good, section="60 by 140"), "width and depth in millimetres")
        assert _files(working) == before and table.journal(working) == []


def test_a_line_with_things_on_it_is_removed_only_with_them():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        for phase_id, year in (("y0", 0), ("y10", 10)):
            table.phase(working, phase_id, year, f"Year {year}")
        table.string(working, "P.1", cable_id="P.1.c1")
        table.plant(working, "P.vine", "a-vine", "P.bed", "P.1,P.2", unknown_kind=True)  # climbs the line itself, and another
        table.plant(working, "P.willow", "salix-alba", "P.bed", "-", stock={"diameter_mm": 30, "length_m": 3.0, "age_years": 3})
        table.train(working, "P.LM1", "P.willow", "P.1", side="width+", counts=(60, "y10"))
        table.train(working, "P.LM2", "P.willow", "P.2", from_m=0.5, after="P.LM1", counts=(60, "y10"))
        plan = [{"state": "held", "by": "y0"}]
        table.bond(working, "P.BD1", [{"living": "P.LM1", "at_m": 1.0}, {"living": "P.LM2", "at_m": 0.8}], "crossed", "tied", "left", plan)
        assert structure.faults(table.read(working)) == []
        before, entries = _files(working), len(table.journal(working))
        said = _refused(lambda: table.remove(working, "P.1"), "P.1 cannot be removed while things hang on it", "cables strung on it: P.1.c1", "living members along it: P.LM1", "P.LM2",
                        "bonds to it or to those members: P.BD1", "plants that climb it: P.vine", "it is in module P", "(Q.1, T.1)", "--with")
        assert "foot" not in said and _files(working) == before
        changed = table.remove(working, "P.1", take_with=True)
        s = table.read(working)
        ids = set(structure.things(s))
        for gone in ("P.1", "Q.1", "T.1", "P.1.foot", "Q.1.foot", "T.1.foot", "P.1.c1", "Q.1.c1", "T.1.c1", "P.LM1", "Q.LM1", "T.LM1", "P.LM2", "Q.LM2", "T.LM2", "P.BD1", "Q.BD1", "T.BD1"):
            assert gone not in ids, gone
            assert gone in changed, gone
        assert {p["id"]: p["climbs"] for p in s.plants}["P.vine"] == ["P.2"]  # left climbing the rest of what it climbed
        assert all("P.1" not in m["members"] and "Q.1" not in m["members"] for m in s.modules)
        assert not any(x in s.made["table"]["copies"] for x in ("P.1", "Q.1", "P.LM1", "P.1.c1"))
        assert [f for f in structure.faults(s) if "is not a copy" in f] == []  # the modules are still copies of each other
        assert len(table.journal(working)) == entries + 1 and table.journal(working)[-1]["did"] == "remove"
        table.back(working)
        assert _files(working) == before
        # a line in no module with nothing on it is simply removed, its feet with it
        table.draw(working, "lone", "P.1", [[6.0, 6.0, 0.0], [6.0, 6.2, 2.0]])
        assert sorted(table.remove(working, "lone")) == ["lone", "lone.start.foot"]
        table.back(working)
        table.back(working)
        assert _files(working) == before
        _refused(lambda: table.remove(working, "nothing"), "'nothing' is not a line")


def test_where_it_stands_is_given_with_its_standing_and_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = _files(working)
        assert table.site(working) == table.read(working).site and table.journal(working) == []
        now = table.site(working, latitude=51.5, by="a test")
        assert now["latitude_deg"] == 51.5 and "north_deg" not in now and now["standing"] == {"latitude_deg": {"status": "given", "source": "given at the table by a test"}}
        now = table.site(working, north=-20)
        assert now["north_deg"] == 340.0 and now["latitude_deg"] == 51.5 and set(now["standing"]) == {"latitude_deg", "north_deg"}
        assert table.read(working).site == now and structure.faults(table.read(working)) == []
        _refused(lambda: table.site(working, latitude=91), "from -90 (the south pole) to 90")
        table.back(working)
        table.back(working)
        assert _files(working) == before
        s = table.read(working)
        s.site = {**s.site, "north_deg": 400.0, "standing": {"north_deg": {"status": "hearsay", "source": "?"}}}
        found = structure.faults(s)
        assert any("north_deg is the way true north lies" in f for f in found) and any("its standing says of each thing" in f for f in found)


def test_a_lock_holds_movers_apart_and_one_left_by_a_dead_process_is_broken():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        lock = working / table.LOCK_FILE
        held = {"by": "a hand", "did": "move", "pid": 999999, "host": "elsewhere", "since": "2026-01-01T00:00:00+00:00", "since_s": time.time(), "token": "theirs"}
        lock.write_text(json.dumps(held), encoding="utf-8")
        wait = table.LOCK_WAIT_S
        table.LOCK_WAIT_S = 0.3
        try:
            _refused(lambda: table.phase(working, "y0", 0, "Planted"), "is being changed by a hand (move, process 999999 on elsewhere)", "Try again", "broken")
        finally:
            table.LOCK_WAIT_S = wait
        assert lock.exists() and table.read(working).phases == []
        found = table.look(working, a_book(), registry={})  # look does not wait long on a lock, and reads without it
        assert found["of"] == structure.hashlib.sha256((working / structure.STRUCTURE_FILE).read_bytes() + (working / structure.TIMBER_FILE).read_bytes()).hexdigest()
        held["since_s"] = time.time() - table.LOCK_STALE_S - 5  # its holder died long ago
        lock.write_text(json.dumps(held), encoding="utf-8")
        table.phase(working, "y0", 0, "Planted", by="a test")
        assert not lock.exists() and [p["id"] for p in table.read(working).phases] == ["y0"]
        everything = table.journal(working, everything=True)
        assert [e["did"] for e in everything] == [table.LOCK_BROKEN, "phase"] and everything[0]["held_by"]["by"] == "a hand" and "taken to have died" in everything[0]["why"]
        assert [e["did"] for e in table.journal(working)] == ["phase"]  # no change, so not one of the changes
        table.back(working)
        assert table.read(working).phases == [] and [e["did"] for e in table.journal(working, everything=True)] == [table.LOCK_BROKEN]
        _refused(lambda: table.back(working), "nothing has been changed")


MOVER = r'''
import sys, time
sys.path.insert(0, sys.argv[1])
from bower import table
folder, kind, go, count = sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5])
while time.time() < go:
    time.sleep(0.001)
for i in range(count):
    if kind == "phase":
        table.phase(folder, f"a{i}", 100 + i, f"Year {100 + i}", by="mover a")
    else:
        table.string(folder, "P.1", by="mover b", cable_id=f"b{i}", from_m=0.01 * i)
'''


def test_two_movers_at_once_lose_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        script = Path(tmp) / "mover.py"
        script.write_text(MOVER, encoding="utf-8")
        count, rounds = 10, 3
        for round_ in range(rounds):
            go = time.time() + 1.5
            movers = [subprocess.Popen([sys.executable, str(script), str(REPO), str(working), kind, str(go), str(count)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for kind in ("phase", "cable")]
            for mover in movers:
                out, err = mover.communicate(timeout=120)
                assert mover.returncode == 0, err
            s = table.read(working)
            assert len([p for p in s.phases if p["id"].startswith("a")]) == count, round_  # every move of both is in the file
            assert len([c for c in s.cables if c["id"].startswith("b") or ".b" in c["id"]]) == 3 * count  # each cable and its copies on Q and T
            assert sorted(e["by"] for e in table.journal(working)) == ["mover a"] * count + ["mover b"] * count  # and in the journal
            assert structure.faults(s) == [] and not (working / table.LOCK_FILE).exists()
            while table.journal(working):
                table.back(working)
            assert table.read(working).phases == [] and table.read(working).cables == []


def test_a_checkout_with_no_book_still_answers():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        books = Path(tmp) / "no-books"
        books.mkdir()
        was = {var: os.environ.get(var) for var in BOOK_VARIABLES}
        os.environ.update({var: str(books) for var in BOOK_VARIABLES})
        try:
            assert table.book_of_making() is None
            found = table.look(working, registry={})
            told = [n for n in found["notes"] if n["check"] in making.ASKS]
            assert sorted(n["check"] for n in told) == sorted(making.ASKS) and all(n["says"] == "unknown" and n["about"] == [] for n in told)
            assert all("There is no book of making figures in this checkout (bower-blender/book/making.json)" in n["text"] for n in told)
            assert any("whether the line can make each rib" in n["text"] for n in told)
            assert not any(c["id"] == "standing.timber" for c in found["checks"])  # the standing sieve is a voice, never run in this process
            table.plant(working, "P.willow", "salix-alba", "P.bed", "-", stock={"diameter_mm": 30, "length_m": 3.0, "age_years": 3})
            table.train(working, "P.LM1", "P.willow", "P.1", side="width+", tie_every_m=0.5)
            found = table.look(working, registry={})  # a trained tree: the gardener's reach is asked, and with no book of care says so
            assert any(n["check"] == "care.reach" and n["says"] == "unknown" and "There is no book of care figures" in n["text"] for n in found["notes"])
            assert found["checks"][-1]["id"] == table.SOUND and found["checks"][0]["lines"]["unknown"] == len(table.read(working).lines)
            assert "There is no book" in table.in_words(found)
            (books / "making.json").write_text(json.dumps({"schema": "bower.book/1", "name": "faulty", "figures": {"a": {"value": 1}}}), encoding="utf-8")
            _refused(lambda: table.look(working, registry={}), error=BookError)  # a book that is there and faulty is still refused
        finally:
            for var, value in was.items():
                os.environ[var] = value


def test_the_commands_say_what_they_did_in_words():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        env = {**os.environ, "PYTHONPATH": str(REPO)}

        def run(*args):
            done = subprocess.run([sys.executable, "-m", "bower.table", *args], cwd=REPO, capture_output=True, text=True, env=env)
            return done.returncode, done.stdout + done.stderr

        code, said = run("draw", str(working), "P.3", "--like=P.1", "--module=P", "--anchors=" + json.dumps([[0.3, 0.0, 0.0], [0.4, 0.1, 1.5], [0.8, 0.2, 2.5]]))
        assert code == 0 and said.startswith("Drew P.3, and its copies Q.3, T.3; P.3: its section and when it is there are P.1's, its facing its own: ") and "(--facing-like faces it as P.1 does)" in said and "; put feet where ends stand on the ground (P.3.start.foot, Q.3.start.foot, T.3.start.foot)." in said.splitlines()[0], said
        code, said = run("remove", str(working), "P.3")
        assert code == 1 and "P.3 cannot be removed while things hang on it: it is in module P" in said and "Traceback" not in said, said
        code, said = run("remove", str(working), "P.3", "--with")
        assert code == 0 and said.startswith("Took away P.3, Q.3, T.3, with their feet (P.3.start.foot, Q.3.start.foot, T.3.start.foot)."), said
        assert ("went: P.1, P.3 (Where do the timbers meet" in said or " more: python -m bower.table said " in said) and "Now: " in said and "could" not in said, said  # only what changed, a line a note (past eight, counted)
        code, said = run("site", str(working), "--latitude=52.2", "--north=12")
        assert code == 0 and said.startswith("Said where it stands: latitude_deg 52.2, north_deg 12.0.") and table.read(working).site["north_deg"] == 12.0, said
        code, said = run("draw", str(working), "P.3", "--like=P.1")
        assert code == 1 and "draw is given --anchors=" in said and "Traceback" not in said, said


def test_the_table_needs_no_scipy():
    done = subprocess.run([sys.executable, "-c", "import sys, bower.table; print([m for m in sys.modules if 'scipy' in m or m == 'bower.standing'])"], cwd=REPO, capture_output=True, text=True)
    assert done.stdout.strip() == "[]", done.stdout + done.stderr  # Blender's own Python has no scipy


def test_look_writes_where_the_timbers_meet_beside_its_notes():
    from bower import meetings

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry={})
        assert meetings.CHECK in [c["id"] for c in found["checks"]]
        filed = json.loads((working / "notes.json").read_text(encoding="utf-8"))
        assert filed["meetings"] == found["meetings"] == meetings.find(table.read(working))
        told = {n["figures"].get("id") for n in found["notes"] if n["check"] == meetings.CHECK}
        assert found["meetings"] and all(m["id"] in told for m in found["meetings"])  # its notes are about the very meetings written


VOICE_WITH_MORE = r'''
import hashlib, json, sys
mode, folder = sys.argv[1], sys.argv[2]
h = hashlib.sha256()
for name in ("structure.json", "centrelines.json"):
    h.update(open(folder + "/" + name, "rb").read())
more = ["Every answer here rests on one trial of six stems.", "None of them was cut open."] if mode == "good" else "not a list"
print(json.dumps({"schema": "bower.voice/1", "voice": "plants", "of": h.hexdigest(), "took_s": 0.01,
    "checks": [{"id": "plants.reach", "asks": "Can each plant reach what it is given?", "book": None, "more": more}],
    "notes": [{"check": "plants.reach", "about": ["P.vine"], "says": "unknown", "text": "Nothing known."}], "paint": {},
    "green_wood": {"P.1": {"held_by": "a test", "years": [1, 2]}} if mode == "good" else ["not", "an", "object"]}))
'''


def test_a_check_may_say_once_what_all_its_answers_rest_on():
    from bower import notes as N

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        script = Path(tmp) / "voice.py"
        script.write_text(VOICE_WITH_MORE, encoding="utf-8")
        registry = {"plants": {"asks": "What do the plants say of it?", "run": [sys.executable, str(script), "good"], "when": lambda s: True}}
        found = table.look(working, a_book(), registry=registry)
        reach = next(c for c in found["checks"] if c["id"] == "plants.reach")
        assert reach["more"] == ["Every answer here rests on one trial of six stems.", "None of them was cut open."]
        filed = json.loads((working / "notes.json").read_text(encoding="utf-8"))
        assert filed["checks"] == found["checks"] and filed["green_wood"] == {"P.1": {"held_by": "a test", "years": [1, 2]}}  # copied unchanged
        plain, more = table.in_words(found).splitlines(), table.in_words(found, more=True).splitlines()
        assert "one trial of six stems" not in "\n".join(plain)
        at = next(k for k, line in enumerate(more) if line.startswith("Can each plant reach what it is given?"))
        assert more[at + 1 : at + 3] == ["      Every answer here rests on one trial of six stems.", "      None of them was cut open."]
        registry["plants"]["run"][-1] = "bad"
        found = table.look(working, a_book(), registry=registry)  # a check's more out of shape: the voice is told as failed, never heard
        (note,) = [n for n in found["notes"] if n["check"] == "voice.plants"]
        assert note["says"] == "unknown" and "the more of check plants.reach is a list of plain sentences" in note["text"]
        try:
            N.record(working, [{"id": "a", "asks": "?", "more": [3]}], [], {}, 0.0)
        except ValueError as error:
            assert "is a list of plain sentences" in str(error)
        else:
            raise AssertionError("was not refused")


def test_a_stated_meeting_comes_back_and_its_faults_are_named():
    from test_structure import small

    with tempfile.TemporaryDirectory() as tmp:
        bare = Path(tmp) / "a" / "two-posts"
        structure.write(small(), bare)
        s = small()
        s.meetings = [{"id": "MT.1", "joins": [{"line": "P.1", "at_m": 1.0}, {"line": "P.2", "at_m": 1.2}], "what": "bound", "over_m": 0.5}]
        assert structure.faults(s) == []
        folder = Path(tmp) / "b" / "two-posts"
        record = structure.write(s, folder)
        (meeting,) = record["meetings"]
        assert len(meeting["ends_m"]) == 2 and isinstance(meeting["gap_mm"], float) and 0.0 <= meeting["angle_deg"] <= 90.0
        back = structure.read(folder)
        assert back.meetings == s.meetings  # what is worked out is not read back
        again = Path(tmp) / "c" / "two-posts"
        structure.write(back, again)
        assert _files(again) == _files(folder)
        assert "meetings" not in json.loads((bare / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))  # a structure with none is written as before
        for wrong, words in (({"joins": [{"line": "P.9", "at_m": 1.0}, {"line": "P.2", "at_m": 1.0}]}, "'P.9', which is not a line"),
                             ({"joins": [{"line": "P.1", "at_m": 9.0}, {"line": "P.2", "at_m": 1.0}]}, "is off P.1"),
                             ({"what": "glued"}, "one of lap, bolted, bound, splice"),
                             ({"joins": [{"line": "P.1", "at_m": 1.0}, {"line": "P.1", "at_m": 1.0}]}, "both its ends are at one place on P.1"),
                             ({"joins": [{"line": "P.1", "at_m": 1.0}]}, "joins exactly two ends")):
            s.meetings = [{**{"id": "MT.1", "joins": [{"line": "P.1", "at_m": 1.0}, {"line": "P.2", "at_m": 1.2}], "what": "lap"}, **wrong}]
            assert any(f.startswith("MT.1: ") and words in f for f in structure.faults(s)), (words, structure.faults(s))
        s.meetings = [{"id": "P.1", "joins": [{"line": "P.1", "at_m": 1.0}, {"line": "P.2", "at_m": 1.2}], "what": "lap"}]
        assert "P.1: 2 things have this id" in structure.faults(s)
        s.meetings = [{"id": "far", "joins": [{"line": "P.1", "at_m": 0.1}, {"line": "Q.1", "at_m": 0.1}], "what": "bolted"}]
        assert structure.faults(s) == []  # far apart is the meetings check's to say, not a fault


def test_a_meeting_joined_in_a_module_is_joined_in_each_copy_and_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = _files(working)
        made = table.join(working, "P.MT1", [{"line": "P.1", "at_m": 0.6}, {"line": "P.2", "at_m": 0.4}], "bolted")
        assert made == ["P.MT1", "Q.MT1", "T.MT1"], made
        s = table.read(working)
        stated = {m["id"]: m for m in s.meetings}
        length = next(m for m in s.lines if m.id == "T.2").path.length
        assert stated["T.MT1"]["joins"] == [{"line": "T.1", "at_m": 0.6}, {"line": "T.2", "at_m": round(length - 0.4, 6)}]  # T.2 is drawn from its other end
        filed = {m["id"]: m for m in json.loads((working / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))["meetings"]}
        modules = {m["id"]: m for m in s.modules}
        into, _ = structure._into(modules["P"])
        out, _ = structure._out_of(modules["T"])
        assert all(math.dist(out(into(a)), b) < 1e-3 for a, b in zip(filed["P.MT1"]["ends_m"], filed["T.MT1"]["ends_m"]))
        _refused(lambda: table.join(working, "bad", [{"line": "P.1", "at_m": 0.6}, {"line": "P.2", "at_m": 0.4}], "glued"), "bad: what holds it is one of")
        _refused(lambda: table.remove(working, "P.1"), "meetings stated with it: P.MT1")
        changed = table.remove(working, "P.1", take_with=True)
        assert all(i in changed for i in ("P.MT1", "Q.MT1", "T.MT1")) and table.read(working).meetings == []
        table.back(working)
        assert table.take(working, "meetings", "Q.MT1") == ["Q.MT1", "P.MT1", "T.MT1"] and table.read(working).meetings == []
        table.back(working)
        table.back(working)
        assert _files(working) == before
        # begun again from a frozen copy, the table knows which meeting is whose copy
        table.join(working, "P.MT1", [{"line": "P.1", "at_m": 0.6}, {"line": "P.2", "at_m": 0.4}], "bolted")
        frozen = Path(tmp) / "frozen" / "posts-met"
        table.freeze(working, frozen)
        again = Path(tmp) / "working" / "again"
        table.start(frozen, again)
        assert sorted(o for o, _ in table.read(again).made["table"]["copies"]["P.MT1"]) == ["Q.MT1", "T.MT1"]
        found = table.look(again, a_book(), registry={})
        assert any(c["id"] == "timber.meet" for c in found["checks"]) and len(found["meetings"]) > 0

VOICE_PAINTING = r"""
import hashlib, json, sys
mode, folder = sys.argv[1], sys.argv[2]
h = hashlib.sha256()
for name in ("structure.json", "centrelines.json"):
    h.update(open(folder + "/" + name, "rb").read())
paint = {"P.1": {"step_m": 1.0, "says": "fnf"}, "P.2": {"step_m": 1.0, "says": "uu"}}
if mode == "named":
    paint["P.1"]["check"], paint["P.2"]["check"] = "plants.reach", "plants.hold"
print(json.dumps({"schema": "bower.voice/1", "voice": "plants", "of": h.hexdigest(), "took_s": 0.01,
    "checks": [{"id": "plants.reach", "asks": "Can each plant reach?", "book": None}, {"id": "plants.hold", "asks": "Is each held?", "book": None}],
    "notes": [], "paint": paint}))
"""


def test_each_check_s_paint_is_kept_apart_as_well_as_merged():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        script = Path(tmp) / "voice.py"
        script.write_text(VOICE_PAINTING, encoding="utf-8")
        registry = {"plants": {"asks": "What do the plants say of it?", "run": [sys.executable, str(script), "named"], "when": lambda s: True}}
        found = table.look(working, a_book(), registry=registry)
        by_check = json.loads((working / "notes.json").read_text(encoding="utf-8"))["paint_by_check"]
        assert by_check == found["paint_by_check"]
        assert set(by_check["making"]) == {m.id for m in table.read(working).lines}  # the making checks share one paint, kept under one name
        assert by_check["plants.reach"] == {"P.1": {"step_m": 1.0, "says": "fnf"}} and by_check["plants.hold"] == {"P.2": {"step_m": 1.0, "says": "uu"}}
        assert "check" not in found["paint"]["P.1"]  # the merged paint is as it was
        registry["plants"]["run"][-1] = "one"
        table.nudge(working, "P.2", -1, (0.0, 0.0, 0.01))
        found = table.look(working, a_book(), registry=registry)
        assert found["paint_by_check"]["voice.plants"]["P.2"] == {"step_m": 1.0, "says": "uu"} and "plants.reach" not in found["paint_by_check"]


def test_an_offered_move_is_taken_by_its_number_or_its_command():
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "working" / "willows"
        table.start(REPO.parent / "releases" / "crossed-willows-v1", working)
        before = _files(working)
        found = table.look(working, a_book(), registry={})
        offers = found["offers"]
        assert [o["n"] for o in offers] == list(range(1, len(offers) + 1)) and all("<" not in o["command"] for o in offers)
        joined = next(o for o in offers if " join " in o["command"])
        note = found["notes"][joined["note"]]
        assert note["check"] == "timber.meet" and any(m.get("n") == joined["n"] for m in note["moves"])
        words = table.in_words(found, folder=working)
        many = "moves are" if len(offers) != 1 else "move is"  # however many the checks offer
        assert (f"could [{joined['n']}]: " in words or f"could [{joined['n']}]{table.UNJUDGED_SAID}: " in words) and words.splitlines()[-1] == f"{len(offers)} {many} offered: python -m bower.table take {working} <n>"
        offered = joined["command"].split()[5]  # the meeting the offer names, by its pair: two offers taken one after the other can never restate each other's
        assert offered.startswith("MT.") and all(line in offered for line in note["about"] if line in {m.id for m in table.read(working).lines}), (offered, note["about"])
        assert table.take(working, joined["n"]) == [offered] and [(m["id"], m["what"]) for m in table.read(working).meetings] == [(offered, "lap")]
        assert table.journal(working)[-1]["did"] == "join"
        assert N.fresh(working) and not N.read(working).get("unnumbered") and all(o["command"] != joined["command"] for o in N.read(working)["offers"])  # the take leaves its notes numbered afresh, and what it made is offered no more
        table.back(working)
        assert _files(working) == before
        command = joined["command"]
        other = command.replace(str(working), str(Path(tmp) / "elsewhere"))
        _refused(lambda: table.take(working, other), "is for", "not for this folder")
        _refused(lambda: table.take(working, command + " ; rm -rf /"), "would make a shell do more than one table move")
        _refused(lambda: table.take(working, command + " > out.txt"), "would make a shell do more")
        _refused(lambda: table.take(working, command.replace("python -m bower.table", "node -e")), "only a table move")
        _refused(lambda: table.take(working, f"python -m bower.table freeze {working} x"), "'freeze' is not a move that changes the folder")
        assert _files(working) == before
        assert table.take(working, command) == [offered]  # a command, as a note gives it, is taken without a number
        again = table.look(working, a_book(), registry={})
        second = next((o for o in again["offers"] if " join " in o["command"] and o["command"].split()[5] != offered), None)  # one that restates this meeting (its cut) is named by it
        if second is not None:  # a second offer, of another pair, taken after it makes a second meeting, not the first restated
            table.take(working, second["n"])
            assert len({m["id"] for m in table.read(working).meetings}) == 2
            table.look(working, a_book(), registry={})
        _refused(lambda: table.take(working, 99), "no move 99 is offered")



def _cli(*args) -> tuple[int, str]:
    done = subprocess.run([sys.executable, "-m", "bower.table", *map(str, args)], cwd=REPO, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(REPO)})
    return done.returncode, done.stdout + done.stderr


def test_said_runs_no_check_and_look_and_said_print_only_what_is_asked():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        code, said = _cli("said", working)
        assert code == 1 and "nothing has been looked at" in said and not (working / N.NOTES_FILE).exists(), said
        table.look(working, registry={})
        written = (working / N.NOTES_FILE).read_bytes()
        code, said = _cli("said", working)
        assert code == 0 and not said.startswith("These notes are of an earlier state"), said
        table.phase(working, "PH.1", 2030, "first")
        code, said = _cli("said", working)
        assert code == 0 and said.startswith("These notes are of an earlier state of the folder") and (working / N.NOTES_FILE).read_bytes() == written, said  # printed as they are, no check run
        code, about = _cli("said", working, "--about=P.1")
        assert code == 0 and all("P.1" in line for line in about.splitlines() if line.startswith("[")) and len(about) < len(said), about
        code, one = _cli("said", working, "--check=timber.meet")
        assert code == 0 and one.splitlines()[1].startswith("Where do the timbers meet") and not any(line.startswith("Can our line") for line in one.splitlines()), one
        code, wrong = _cli("look", working, "--check=no.such")
        assert code == 1 and "'no.such' is not a check that answered here" in wrong


def test_a_move_says_only_what_changed_and_all_says_everything():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        _cli("look", working, "--wait=all")  # the voices answer, as they will after the move
        code, quiet = _cli("phase", working, "PH.1", "2030", "first")
        assert code == 0 and quiet.splitlines()[0] == "Added the phase PH.1 (first, year 2030)." and "\nNow: " in quiet and len(quiet.splitlines()) < 20, quiet
        code, loud = _cli("back", working, "--all")
        assert code == 0 and loud.startswith("Took back the last change: added the phase PH.1") and "[costs]" in loud and len(loud.splitlines()) > 12, loud
        before, after = {"checks": [{"id": "c", "asks": "Is it?", "lines": {"fine": 1}}], "notes": [N.note("c", ["X"], "fine", "fine as it is")]}, None
        after = {"checks": [{"id": "c", "asks": "Is it?", "lines": {"no": 1}}], "notes": [N.note("c", ["X"], "no", "it is not"), N.note("c", ["Y"], "unknown", "new")], "offers": []}
        said = table.changes_in_words(before, after, "F").splitlines()
        assert said[0] == "Is it?  1 fine -> 1 no, 1 unknown under them" and said[1] == "changed: X (Is it?): [fine] fine as it is -> [no] it is not" and said[2] == "came: Y (Is it?): [unknown] new" and said[-1].startswith("2 notes and 0 offered moves in all")


def test_a_measure_is_shown_and_counted_apart_and_paints_nothing():
    measured = N.note("plants.leaf", ["P.1"], "fine", "In leaf from April to October.")
    measured["measure"] = True
    found = {"checks": [{"id": "plants.leaf", "asks": "When is it in leaf?", "plants": {"fine": 1}}], "notes": [measured, N.note("plants.leaf", ["P.2"], "unknown", "Not known.")], "offers": []}
    words = table.in_words(found)
    assert "When is it in leaf?  1 measured, 1 unknown" in words and "[measure] P.1: In leaf" in words and "[fine]" not in words
    later = {**found, "notes": [{**measured, "text": "In leaf from May to October."}, found["notes"][1]]}
    assert "-> [measure] In leaf from May to October." in table.changes_in_words(found, later)  # a measure whose text changed is changed
    assert table.changes_in_words(found, found).splitlines()[0] == "Nothing the checks say has changed."


def test_several_offers_are_taken_from_one_look_as_one_change_and_one_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "working" / "willows"
        table.start(REPO.parent / "releases" / "crossed-willows-v1", working)
        table.plant(working, "T.oak", "quercus-robur", "bed.A", "-", stock={"diameter_mm": 40, "length_m": 3.0, "age_years": 4}, unknown_kind=True)  # a tree waiting for its first stem: one more offer
        table.journal(working)  # its plant is the first entry
        before = _files(working)
        found = table.look(working, a_book(), registry={})
        joins = [o["n"] for o in found["offers"] if " join " in o["command"]]
        firsts = [o["n"] for o in found["offers"] if " train " in o["command"]][:1]
        assert joins and firsts, found["offers"]
        made = table.take(working, firsts + joins[:1])
        assert [n for n, _ in made] == firsts + joins[:1] and len(table.journal(working)) == 2 and len(table.journal(working)[-1]["steps"]) == 2  # one take, one change: one row with its steps
        table.back(working)  # one back takes the take back whole
        assert _files(working) == before
        found = table.look(working, a_book(), registry={})
        written = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        written["offers"].append({"n": 99, "note": 0, "command": f"python -m bower.table train {working} T.oak.S9 T.oak no.such.line"})  # an offer that will be refused
        (working / N.NOTES_FILE).write_text(json.dumps(written), encoding="utf-8")
        _refused(lambda: table.take_offers(working, [firsts[0], 99, joins[0]]), "taken as one change, are none of them made: move 99")
        assert len(table.journal(working)) == 1  # all or none: the first went back with it
        found = table.look(working, a_book(), registry={})
        made = table.take_offers(working, check="timber.meet")
        assert [n for n, _ in made] == joins
        _refused(lambda: table.take_offers(working, check="timber.meet"), "no move is offered by timber.meet")  # the take left its notes numbered afresh: what it made is offered no more


def test_parts_says_what_is_there_and_a_face_is_taken_by_its_word():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        told = table.parts(working)
        p1 = next(line for line in told["lines"] if line["id"] == "P.1")
        assert p1["module"] == "P" and set(p1["faces"]) == set(structure.SIDES) and p1["copies"] and p1["ends"][0]["bed"] == "P.bed"
        words = table.parts_in_words(told)
        assert "Modules:" in words and "    faces: " in words and "at bed P.bed" in words
        one = table.parts(working, "P.1")
        assert one["kind"] == "lines" and one["copies"] and table.parts_in_words(one).startswith("P.1: one of the lines")
        code, printed = _cli("parts", working, "--json")
        assert code == 0 and json.loads(printed)["name"] == told["name"]
        table.plant(working, "P.willow", "salix-alba", "P.bed", "-", stock={"diameter_mm": 30, "length_m": 3.0, "age_years": 3})
        planted = {p["id"]: p["bed"] for p in table.read(working).plants}
        assert planted == {"P.vine": "P.bed", "P.willow": "P.bed", "Q.willow": "Q.bed", "T.willow": "T.bed"}, planted  # a tree is copied at once
        code, said = _cli("train", working, "P.LM1", "P.willow", "P.1", "--side=towards-middle")
        side = structure.face_named(table.read(working), "P.1", "towards-middle")
        assert code == 0 and "changed" not in said.splitlines()[0] and said.startswith(f"Trained P.LM1 along P.1 on its {side} face (towards the middle, ") and "and its copies Q.LM1 along Q.1, T.LM1 along T.1" in said, said
        assert next(m for m in table.read(working).living_members if m["id"] == "P.LM1")["side"] == side
        _refused(lambda: table.train(working, "P.LM2", "P.willow", "P.1", side="sideways"), "'sideways' is not a face")
        climbed = table.plant(working, "P.ivy", "hedera-helix", "P.bed", "P.1")
        assert climbed == ["P.ivy", "Q.ivy", "T.ivy"] and "planted on each copy of P as well: Q.ivy in Q.bed, climbing Q.1; T.ivy in T.bed, climbing T.1" in table.did_words(table.journal(working)[-1])
        table.back(working)
        assert table.plant(working, "P.ivy", "hedera-helix", "P.bed", "P.1", only=True) == ["P.ivy"] and "planted in P only (--only)" in table.did_words(table.journal(working)[-1])



def test_how_a_module_travels_is_asked_in_the_look_and_a_calendar_is_printed_as_it_is():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, registry={})
        told = [c for c in found["checks"] if c["id"] == travel.CHECK]
        assert told and any(n["check"] == travel.CHECK for n in found["notes"])  # with no book of travel it still answers, in words
    calendar = {**N.note("gives.calendar", ["P.1"], "fine", "In flower in May."), "measure": True, "rows": ["        J F M", "leaf    . L L", "flower  . . F"], "more": ["        J F M", "leaf    . L L", "flower  . . F", "L in leaf."]}
    found = {"checks": [{"id": "gives.calendar", "asks": "When?", "plants": {"fine": 1}}], "notes": [calendar], "offers": []}
    words = table.in_words(found).splitlines()
    assert words[1] == table.LEGEND and words[2] == "[measure] P.1: In flower in May." and words[3:6] == ["              J F M", "      leaf    . L L", "      flower  . . F"]
    assert table.in_words(found, more=True).count("leaf    . L L") == 1  # with more, the rows are in the evidence once
    assert "gives" in voices.VOICES and voices.VOICES["gives"]["run"][-1].endswith("gives.mjs")


def test_when_a_line_is_there_is_said_on_it_and_its_copies_and_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        _refused(lambda: table.stays(working, "P.1", until="PH.9"), "'PH.9' (--until) is not a phase", "none: add one")
        table.phase(working, "PH.1", 3, "established")
        table.phase(working, "PH.2", 10, "thinned")
        before = _files(working)
        _refused(lambda: table.stays(working, "P.9", until="PH.2"), "'P.9' is not a line")
        _refused(lambda: table.stays(working, "P.1", start="PH.2", until="PH.1"), "not later than PH.2")
        _refused(lambda: table.stays(working, "P.1"), "--always")
        assert table.stays(working, "P.1", until="PH.2") == ["line_phases"]
        s = table.read(working)
        assert {k: v for k, v in s.line_phases.items()} == {i: {"from": None, "until": "PH.2"} for i in ("P.1", "Q.1", "T.1")}
        assert not structure.present(s, "Q.1", "PH.2") and structure.present(s, "Q.1", "PH.1")
        assert table.did_words(table.journal(working)[-1]) == "P.1 is there from the start and is taken away at year 10 (thinned), and so are its copies Q.1, T.1."
        line = next(x for x in table.parts(working)["lines"] if x["id"] == "Q.1")
        assert line["stays"] == {"from": None, "until": "PH.2"} and "taken away at year 10" in table.parts_in_words(table.parts(working))
        _refused(lambda: table.take_thing(working, "phases", "PH.2"), "PH.2 cannot be taken away while lines say they come or go with it: P.1, Q.1, T.1")
        code, said = _cli("stays", working, "P.1", "--always")
        assert code == 0 and said.startswith("P.1 is there always, and so are its copies Q.1, T.1.") and table.read(working).line_phases == {}, said
        table.back(working)
        table.back(working)
        assert _files(working) == before
        table.stays(working, "P.2", start="PH.1")
        table.remove(working, "P.2", take_with=True)
        assert all(not k.endswith(".2") for k in table.read(working).line_phases)  # when a line is there goes with it
        table.back(working)
        assert table.read(working).line_phases["P.2"] == {"from": "PH.1", "until": None}


def test_a_sensor_is_put_on_its_copies_too_and_goes_with_what_it_is_on():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = _files(working)
        _refused(lambda: table.sense(working, "SN.1", "P.1", "smell", at_m=1.0), "reads 'smell'")
        _refused(lambda: table.sense(working, "SN.1", "P.9", "strain", at_m=1.0), "'P.9' is not in")
        assert table.sense(working, "SN.1", "P.1", "strain", at_m=1.0, note="at the foot") == ["SN.1", "Q.SN.1", "T.SN.1"]
        on = {x["id"]: (x["on"], x["at_m"]) for x in table.read(working).sensors}
        assert on == {"SN.1": ("P.1", 1.0), "Q.SN.1": ("Q.1", 1.0), "T.SN.1": ("T.1", 1.0)}, on
        assert table.did_words(table.journal(working)[-1]) == "Put the sensor SN.1, reading strain, on P.1 at 1 m, and its copies Q.SN.1, reading strain, on Q.1 at 1 m, T.SN.1, reading strain, on T.1 at 1 m."
        assert "SN.1  reads strain, on P.1 at 1 m" in table.parts_in_words(table.parts(working)) and "SN.1" in table.parts(working, "P.1")["hangs"]["sensors"]
        _refused(lambda: table.remove(working, "P.1"), "sensors on it or on those: SN.1")
        code, said = _cli("unsense", working, "SN.1")
        assert code == 0 and said.startswith("Took away SN.1, Q.SN.1, T.SN.1."), said
        table.back(working)
        table.back(working)
        assert _files(working) == before
        table.plant(working, "P.willow", "salix-alba", "P.bed", "-", stock={"diameter_mm": 30, "length_m": 3.0, "age_years": 3})
        table.train(working, "P.LM1", "P.willow", "P.1", side="width+")
        code, said = _cli("sense", working, "SN.2", "P.LM1", "--at=0.5", "--reads=sap")
        assert code == 0 and [x["on"] for x in table.read(working).sensors] == ["P.LM1", "Q.LM1", "T.LM1"], said
        table.take_thing(working, "living_members", "P.LM1")
        assert table.read(working).sensors == [] and "SN.2" in table.did_words(table.journal(working)[-1])  # it went with its stem, and the line says so


def test_the_command_line_waits_a_little_for_a_slow_voice_and_leaves_it_answering():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        script = Path(tmp) / "slow_voice.py"
        script.write_text(FAKE.replace("print(json.dumps(answer))", "time.sleep(2.0)\nopen(folder + '/../runs.txt', 'a').write('x')\nprint(json.dumps(answer))"), encoding="utf-8")
        registry = {"plants": {"asks": "What do the plants say of it?", "run": [sys.executable, str(script), "good"], "when": lambda s: True}}
        began = time.perf_counter()
        found = table.look(working, registry=registry, wait_s=0.3)
        print(f"    a look that waits 0.3 s for a voice that takes 2 s came back in {time.perf_counter() - began:.2f} s")  # how long is printed, never asserted: a busy laptop is slower
        assert not found["voices"]["plants"]["answered"] and found["voices"]["plants"]["why"].startswith("still working")
        assert any("has not finished" in n["text"] for n in found["notes"] if n["check"] == "voice.plants")
        assert "Not finished: the check of what the plants can climb and how far they get. Its answer will be in the next said" in table.changes_in_words(None, found, working)
        table.look(working, registry=registry, wait_s=0.0)  # asked again while it works: not started twice
        deadline = time.perf_counter() + 600  # until it has answered, however long a busy laptop takes; a bound only so that a broken voice cannot hang the run
        while ((voices.answer_of(working, "plants") or {}).get("of") != N.state(working) or (working / "voice.plants.asking").exists()) and time.perf_counter() < deadline:
            time.sleep(0.05)
        found = table.look(working, registry=registry, wait_s=0.0)
        assert found["voices"]["plants"]["answered"] and (working.parent / "runs.txt").read_text() == "x" and not (working / "voice.plants.asking").exists()



RIB_1, RIB_2 = [[2, 0, 0], [1.2, 0, 2.4], [0, 0, 3.2]], [[-1, 1.732, 0], [-0.6, 1.039, 2.4], [0, 0, 3.2]]


def test_a_structure_is_begun_from_nothing_and_drawn_bedded_and_seen():
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "working" / "ribs"
        table.new(working, name="two ribs", latitude=51.5)
        _refused(lambda: table.new(working), "is there already")
        found = table.look(working, registry={})
        (empty,) = [n for n in found["notes"] if n["check"] == table.EMPTY]
        assert "nothing here yet" in empty["text"] and [m["do"] for m in empty["moves"]] == ["draw", "bed", "view"] and not any(n["check"] == table.SOUND for n in found["notes"])
        before = _files(working)
        _refused(lambda: table.draw(working, "R.1", None, RIB_1), "is given its section", "and its word")
        assert table.draw(working, "R.1", None, RIB_1, section="60x140", word="rib") == ["R.1", "R.1.start.foot"]
        line = table.read(working).lines[0]
        assert (line.width, line.depth, line.family) == (0.06, 0.14, "rib")
        said = table.did_words(table.journal(working)[-1])
        assert "its depth+ face on the inside of the bend" in said and "its depth+ face looks" in said, said
        table.draw(working, "R.2", None, RIB_2, section="60x140", word="rib", depth_towards="up")
        assert "its depth turned up at its start" in table.did_words(table.journal(working)[-1])
        _refused(lambda: table.draw(working, "R.3", None, RIB_2, section="60x140", word="rib", depth_towards="sideways"), "--depth-towards is x,y,z or up or middle")
        assert table.bed(working, "bed.1", "2,0", 0.3) == ["bed.1"]
        assert next(x for x in table.parts(working)["lines"] if x["id"] == "R.1")["ends"][0]["bed"] == "bed.1"
        table.plant(working, "P.ivy", "hedera-helix", "bed.1", "R.1")
        _refused(lambda: table.unbed(working, "bed.1"), "plants are in it or in its copies: P.ivy")
        table.back(working)
        assert table.unbed(working, "bed.1") == ["bed.1"]
        table.back(working)
        table.phase(working, "PH.1", 5, "grown")
        assert table.view(working, "front", "6,-7,1.6", "0,0,1.6", lens_mm=30, phase="PH.1", note="from the path") == ["front"]
        v = table.read(working).views[0]
        assert v == {"id": "front", "projection": "persp", "location_m": [6.0, -7.0, 1.6], "target_m": [0.0, 0.0, 1.6], "lens_mm": 30.0, "year": 5, "note": "from the path"}
        assert "front  from (6, -7, 1.6) towards (0, 0, 1.6), 30 mm, year 5" in table.parts_in_words(table.parts(working))
        _refused(lambda: table.view(working, "side", "0,0,1", "0,0,1"), "looks at the place it stands")
        assert table.unview(working, "front") == ["front"]
        for _ in range(6):
            table.back(working)
        assert _files(working) == before


def test_lines_are_made_a_module_with_what_hangs_on_them_and_its_copies_placed():
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "working" / "pair"
        table.new(working)
        table.draw(working, "R.1", None, RIB_1, section="60x140", word="rib")
        table.draw(working, "R.2", None, RIB_2, section="60x140", word="rib")
        table.bed(working, "bed.1", "2,0", 0.3)
        table.sense(working, "SN.1", "R.1", "strain", at_m=1.0)
        before = _files(working)
        _refused(lambda: table.module(working, "tripod", ["R.1", "R.9"], []), "R.9 is not lines of")
        made = table.module(working, "tripod", ["R.1", "R.2"], [{"id": "B", "at": [8, 0, 0], "turned": 60}])
        assert {"A", "B", "B.R.1", "B.R.2", "B.bed.1", "B.SN.1", "B.R.1.start.foot"} <= set(made)
        s = table.read(working)
        assert structure.faults(s) == [] and {m["id"]: m["type"] for m in s.modules} == {"A": "tripod", "B": "tripod"}
        assert structure.copies(s)["R.1"] == [("B.R.1", 1)] and table._pairs(s)["SN.1"] == [["B.SN.1", 1]]
        assert table.did_words(table.journal(working)[-1]).startswith("Made R.1, R.2 module A, of the type tripod, standing at (0.5, 0.866), with its copy B.")
        _refused(lambda: table.module(working, "other", ["R.1"], []), "R.1 is in a module already (A)")
        table.draw(working, "R.3", None, [[0.5, -1.2, 0], [0.4, -0.6, 2.4], [0, 0, 3.2]], section="60x140", word="rib", module="A")  # drawn in the module, drawn in its copy
        assert "B.R.3" in {m.id for m in table.read(working).lines}
        table.back(working)
        table.back(working)
        assert _files(working) == before


# --- round 7: take leaves nothing worse unsaid, spans, what changed, check ids, compass, places, changing what is drawn ---------


def run(*args):
    """The table's command line, as a person runs it: its exit code and all it printed."""
    done = subprocess.run([sys.executable, "-m", "bower.table", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": str(REPO)})
    return done.returncode, done.stdout + done.stderr


def _posts(tmp):
    import test_table
    return test_table._started(tmp)  # P.1, P.2 and their copies Q.1, Q.2; P.2 bends two ways


def _note(check, about, says, text, *commands):
    return N.note(check, about, says, text, moves=[{"do": "x", "command": c, "words": f"do {c}"} for c in commands])


def test_offers_are_numbered_once_and_a_blank_or_refused_one_only_said():
    notes = [_note("c.one", ["P.1"], "costs", "a", "python -m bower.table untrain F P.1"),
             _note("c.two", ["P.1"], "no", "b", "python -m bower.table untrain F P.1"),  # the same command from a second check: one number
             _note("c.one", ["Q.1"], "costs", "c", "python -m bower.table untrain F Q.1"),  # the copy's own: not numbered
             _note("c.one", ["P.2"], "costs", "d", "python -m bower.table bond F <bond id> P.2@1 P.1@1"),
             N.note("c.one", ["P.2"], "costs", "e", moves=[{"do": "x", "command": "python -m bower.table untrain F P.2", "words": "this is refused: it would leave a fault"}])]
    offers = table._numbered(notes, {"P.1": [["Q.1", 1]]})
    numbered = [o for o in offers if o.get("n")]
    assert [o["n"] for o in numbered] == [1] and numbered[0]["notes"] == [0, 1] and {notes[i]["check"] for i in numbered[0]["notes"]} == {"c.one", "c.two"}
    assert not any("<" in o["command"] for o in numbered) and not any("refused" in o["words"] for o in numbered)
    words = table.in_words({"checks": [], "notes": notes, "offers": offers, "of": ""})
    assert "could [1]:" in words and "its copy" in words and "<bond id>" in words


def test_two_offers_that_begin_with_one_command_have_two_numbers_and_a_move_of_several_is_taken_whole():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        one = f"python -m bower.table reshape {working} P.1 --section=60x160"
        two = f"python -m bower.table reshape {working} P.2 --section=60x160"
        notes = [N.note("standing.wind", ["P.1", "P.2"], "no", "Both blow over.", moves=[{"do": "reshape", "command": one, "commands": [one, two], "words": "2 timbers, each deeper"}]),
                 N.note("standing.wind", ["P.1"], "no", "P.1 blows over.", moves=[{"do": "reshape", "command": one, "words": "P.1 deeper"}]),
                 N.note("standing.feet", ["P.1"], "no", "Its foot lifts.", moves=[{"do": "reshape", "command": one, "words": "P.1 deeper"}])]  # the same one move again: one number
        offers = [o for o in table._numbered(notes) if o.get("n")]
        assert [(o["n"], o["notes"], o.get("commands")) for o in offers] == [(1, [0], [one, two]), (2, [1, 2], None)], offers
        found = table.look(working, a_book(), registry={})  # then these three notes stand as the look's, numbered as it numbers them
        N.write(working, found["checks"], notes, found["paint"], 0.0)
        kept = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        kept["offers"] = table._numbered(kept["notes"])
        (working / N.NOTES_FILE).write_text(json.dumps(kept), encoding="utf-8")
        before = _files(working)
        rows = len(table.journal(working))
        table.take(working, next(o["n"] for o in kept["offers"] if o.get("commands")), keep=True)
        lines = _lines(working)
        assert (lines["P.1"].width, lines["P.1"].depth) == (lines["P.2"].width, lines["P.2"].depth) == (0.06, 0.16), (lines["P.1"].depth, lines["P.2"].depth)
        row = table.journal(working)[-1]
        assert len(table.journal(working)) == rows + 1 and [s["thing"] for s in row["steps"]] == ["P.1", "P.2"], row["did"]  # one change: one row
        assert table.did_words(row).startswith("2 moves, made as one change"), table.did_words(row)
        table.back(working)  # and one back takes both back
        assert _files(working) == before and len(table.journal(working)) == rows


def test_an_offer_that_says_it_breaks_a_want_is_refused_unless_kept_and_a_want_broken_late_leads_the_look():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        one = f"python -m bower.table reshape {working} P.1 --section=60x160"
        notes = [N.note("plants.cover", ["P.1"], "no", "Too much of it.", moves=[{"do": "reshape", "command": one, "words": "P.1 deeper; so cov-P1 cannot hold.", "stop": {"breaks": ["cov-P1"]}}])]
        found = table.look(working, a_book(), registry={})
        N.write(working, found["checks"], notes, found["paint"], 0.0)
        kept = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        kept["offers"] = table._numbered(kept["notes"])
        assert kept["offers"][0]["breaks_wants"] == ["cov-P1"]
        (working / N.NOTES_FILE).write_text(json.dumps(kept), encoding="utf-8")
        before = _files(working)
        _refused(lambda: table.take(working, 1), "Nothing was made: none of 1. Move 1 would break cov-P1, as the offer says: so cov-P1 cannot hold.", "--keep")  # the sentence that says so, and what was made
        assert _files(working) == before, "nothing was made"
        table.take(working, 1, keep=True)
        assert "it breaks cov-P1 (the offer said so): kept because it was taken saying keep; back undoes it" in table.did_words(table.journal(working)[-1])
        rows = table.journal(working, everything=True)  # a want that held before the change, and says no once a voice answers late
        rows[-1]["wants_before"] = {"cov-P1": "fine"}
        (working / table.JOURNAL_FILE).write_text("".join(json.dumps(r) + chr(10) for r in rows), encoding="utf-8")
        late = table._late_broken_wants(working, {"notes": [N.note(table.WANTS_CHECK, ["cov-P1"], "no", "Only 40% of P.1 is covered by year 5.")]})
        assert len(late) == 1 and "cov-P1 no longer holds: Only 40% of P.1 is covered by year 5." in late[0] and "Before it, it held." in late[0] and f"back {working}" in late[0], late
        assert table._late_broken_wants(working, {"notes": [N.note(table.WANTS_CHECK, ["cov-P1"], "fine", "Held.")]}) == []


def test_an_older_offer_of_a_command_and_one_to_make_then_is_two_moves_said_and_numbered_as_one():
    one, two = "python -m bower.table reshape F P.1 --section=60x160", "python -m bower.table reshape F P.2 --section=60x160"
    notes = [N.note("timber.meet", ["P.1"], "no", "a", moves=[{"do": "reshape", "command": one, "and_then": two, "words": "Deepen both."}])]
    offers = [o for o in table._numbered(notes) if o.get("n")]
    assert offers[0]["commands"] == [one, two] and table.offer_commands(notes[0]["moves"][0]) == [one, two]
    assert offers[0]["words"].startswith("2 moves, made as one change and judged once at the end: reshape P.1, then reshape P.2."), offers[0]["words"]
    notes = [N.note("timber.meet", ["P.1"], "no", "a", moves=[{"do": "reshape", "command": one, "commands": [one, two], "words": "Two moves, made as one change and judged once at the end: deepen both."}])]
    assert table._numbered(notes)[0]["words"].startswith("Two moves, made as one"), "the check that offered it said so already: not said twice"


def test_commands_given_in_quotes_to_take_are_one_change_and_one_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.look(working, a_book(), registry={})
        before, rows = _files(working), len(table.journal(working))
        commands = [f"python -m bower.table reshape {working} P.1 --section=60x160", f"python -m bower.table reshape {working} P.2 --section=60x160"]
        table.take_offer(working, commands, keep=True, book=a_book())
        assert len(table.journal(working)) == rows + 1 and _lines(working)["P.2"].depth == 0.16
        table.back(working)
        assert _files(working) == before
        _refused(lambda: table.take_offer(working, commands[:1] + [commands[1].replace("P.2", "NO.SUCH")], keep=True, book=a_book()), "2 moves, as one change", "none of them is made")
        assert _files(working) == before and len(table.journal(working)) == rows
        table.take_offer(working, ["reshape P.1 --section=60x160", "reshape P.2 --section=60x160"], keep=True, book=a_book())  # short, as try takes them
        assert len(table.journal(working)) == rows + 1 and _lines(working)["P.2"].depth == 0.16
        table.back(working)
        found = table.look(working, a_book(), registry={})
        n = next(o["n"] for o in found["offers"] if o.get("n"))
        table.take_offers(working, [n, "reshape P.2 --section=60x160"], keep=True, book=a_book())  # a number and a typed move: one change
        assert len(table.journal(working)) == rows + 1 and len(table.journal(working)[-1]["steps"]) >= 2
        table.back(working)
        assert len(table.journal(working)) == rows


def test_an_offer_take_would_take_back_says_so_and_comes_after_the_clean_ones():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={})
        tight = f"python -m bower.table nudge {working} P.1 1 0 0 -1"  # a bend the laminate check says no of
        clean = f"python -m bower.table sense {working} SN.9 P.1 --reads=movement --at=1.0"
        notes = found["notes"] + [N.note("c.one", ["P.1"], "costs", "a cost", moves=[{"do": "nudge", "command": tight, "words": "Bend it."}, {"do": "sense", "command": clean, "words": "Watch it."},
                                                                                     {"do": "nudge", "command": tight.replace("-1", "-1.2"), "words": "Bend it further."}])]
        table._refused_offers(working, notes, a_book(), judge=True)
        table._sorted_offers(notes)
        moves = notes[-1]["moves"]
        printed = [table._first_sentence(m["words"]) for m in moves]
        assert len(set(printed)) == len(printed) == 3, printed  # no two offers under one row read the same
        assert all(table._first_sentence(m["words"]).startswith(m["words_before_judging"].rstrip(".")) for m in moves), moves  # each begins with its own words as its check gave them
        moves = [m for m in moves if m["words_before_judging"] != "Bend it further."]
        assert [m["words"] for m in moves][0] == "Watch it." and re.match(r"Bend it: (this stays a no, and it|cures this;) makes (a new no|\d+ new noes): ", moves[1]["words"]), moves  # the move in its own words leads, its verdict follows; P.1 and its copy Q.1: a no each
        assert moves[1]["makes_noes"] and not moves[0].get("makes_noes") and any("P.1" in x["about"] for x in moves[1]["makes_noes"])
        offers = table._numbered(notes)
        assert next(o for o in offers if o["command"] == tight).get("makes_noes")
        assert (working / table.OFFERS_KEPT_FILE).exists()  # judged once for this state: a second look does not make them again


def test_an_offer_that_breaks_a_want_says_the_wants_own_figure_even_from_a_kept_verdict_and_a_take_of_it_taken_back_says_by_what_number():
    broken = N.note(table.WANTS_CHECK, ["piece"], "no", "piece (largest piece as it travels): 7.40 m, over the 6.00 m allowed. It travels on a lorry.")

    def breaks_piece(before, after, touched):  # every trial breaks the want "piece"
        return [broken]
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={})
        sense = f"python -m bower.table sense {working} SN.9 P.1 --reads=movement --at=1.0"
        notes = found["notes"] + [N.note("c.one", ["P.1"], "costs", "a cost", moves=[{"do": "sense", "command": sense, "words": "Watch it."}])]
        was = table._counted_against
        table._counted_against = breaks_piece
        try:
            table._refused_offers(working, notes, a_book(), judge=True)
        finally:
            table._counted_against = was
        said = notes[-1]["moves"][0]["words"]
        want = "it breaks piece (piece (largest piece as it travels): 7.40 m, over the 6.00 m allowed), so a take of it is taken back unless it is kept anyway."
        assert said.startswith("Watch it: ") and want in said, said  # the move leads; the want's own first sentence, with its figure, follows
        again = found["notes"] + [N.note("c.one", ["P.1"], "costs", "a cost", moves=[{"do": "sense", "command": sense, "words": "Watch it."}])]
        table._refused_offers(working, again, a_book())  # nothing judged now: the verdict is read from offers.kept.json, which holds no note
        assert want in again[-1]["moves"][0]["words"], again[-1]["moves"][0]["words"]
        # judged: a take of it is refused, saying the want's figure, and the error says by what number to take it kept
        table._counted_against = breaks_piece
        try:
            n = next(o["n"] for o in table.look(working, a_book(), registry={})["offers"] if o.get("n"))
            try:
                table.take(working, n)
                raise AssertionError("taken, though it breaks a want")
            except TableError as error:
                assert "would break piece (largest piece as it travels): 7.40 m" in str(error) and getattr(error, "fields", None) == {"taken_back": n, "keep_n": n}, (str(error), getattr(error, "fields", None))
            (working / table.OFFERS_KEPT_FILE).unlink()  # not yet judged: made, then taken back by take's own guard
            n = next(o["n"] for o in table.look(working, a_book(), registry={})["offers"] if o.get("n"))
            try:
                table.take(working, n)
                raise AssertionError("kept, though it broke a want")
            except TableError as error:
                assert "was taken back" in str(error) and getattr(error, "fields", None) == {"taken_back": n, "keep_n": n}, (str(error), getattr(error, "fields", None))
        finally:
            table._counted_against = was


def test_a_look_judges_no_offer_before_it_answers_and_the_judging_apart_is_picked_up_and_kept():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        asked, was = [], table.judge_apart
        table.judge_apart = lambda folder, of: asked.append(of) or True  # no process started from a test: what it would do is done below, in this one
        try:
            count = table.JUDGED["offers"]
            found = table.look(working, a_book(), registry={}, judge="apart")
            assert table.JUDGED["offers"] == count, "a look of a fresh state judges nothing before it answers"
            assert found.get("unjudged") and asked == [N.state(working)], (found.get("unjudged"), asked)
            n = found["unjudged"][0]
            assert "could [%d] (not yet tried against the other checks)" % n in table.in_words(found), "an offer not yet judged says so"
            numbers = [(o["n"], o["command"]) for o in found["offers"]]
            done = table.judge_offers(working, a_book())
            assert done == len({tuple(o.get("commands") or [o["command"]]) for o in found["offers"]}) and table.JUDGED["offers"] == count + done
            again = N.read(working)
            assert not again.get("unjudged") and [(o["n"], o["command"]) for o in again["offers"]] == numbers, "the answers are in the notes, every offer keeping its number"
            table.look(working, a_book(), registry={}, judge="apart")
            assert table.JUDGED["offers"] == count + done and len(asked) == 1, "judged once for a state: kept, and used again"
        finally:
            table.judge_apart = was


def test_a_cost_accepted_is_not_open_and_lapses_when_its_figures_change():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={})
        cost = next(n for n in found["notes"] if n["check"] == making.LAMINATE and "P.1" in n["about"])
        assert cost["says"] == "costs" and cost.get("accept_n")
        open_before = sum(len(v) for k, v in table.stops(found).items() if k not in ("accepted", "unanswered", "echoes"))
        _refused(lambda: table.accept(working, note="make.travel:how_travels_cannot_said:P,Q"), "unknown, not a cost", "nothing yet says what it costs")
        _refused(lambda: table.accept(working, 99), "no cost is numbered 99")
        before, state, asked = _files(working), N.state(working), dict(table.JUDGED)
        table.accept(working, cost["accept_n"], why="the line can make it.")
        (kept,) = table.accepted_of(working)
        assert table._key_of(kept["note"]) == table.note_key(cost) and kept["why"] == "the line can make it." and "accepted the cost of P.1" in table.journal(working)[-1]["words"]
        assert table.did_words(table.journal(working)[-1]).endswith(f"Why: the line can make it. To take the yes back: python -m bower.table unaccept {working} 1.")
        assert N.state(working) == state and N.fresh(working) and table.JUDGED == asked  # a yes is not a fact of the building: no answer goes stale, nothing is asked again
        others = sorted({n["accept_n"] for n in found["notes"] if n.get("accept_n")} - {cost["accept_n"]})
        assert others, "another cost to accept"
        _refused(lambda: table.accept(working, [others[0], 99]), "none was accepted", "99: no cost is numbered 99")  # the lot refused, naming which
        assert len(table.accepted_of(working)) == 1
        table.accept(working, others[:2])  # the last look's numbers still take: several as one change
        assert len(table.accepted_of(working)) == 1 + len(others[:2]) and table.journal(working)[-1]["words"].startswith(f"accepted {len(others[:2])} costs as one change")
        table.back(working)  # one back takes the several back
        assert len(table.accepted_of(working)) == 1
        found = table.look(working, a_book(), registry={})
        groups = table.stops(found)
        assert [x["about"] for x in groups["accepted"]] == [cost["about"]] and not any(x["about"] == cost["about"] and x["check"] == making.LAMINATE for x in groups["costs"])
        assert sum(len(v) for k, v in groups.items() if k not in ("accepted", "unanswered", "echoes")) == open_before - 1
        words = table.stops_words(found, working)
        assert "1 cost accepted, not counted." in words and "Costs accepted, not counted as open (1):" in words and "(accepted 1, by agent: the line can make it.)" in words, words
        table.back(working)
        assert _files(working) == before
        table.look(working, a_book(), registry={})
        table.accept(working, note=f"{making.LAMINATE}:{cost['kind']}:{','.join(cost['about'])}")  # by its name: check, kind, about
        table.reshape(working, "P.1", section="60x160")  # a deeper section: the same cost, its figures changed
        table.ACCEPTED_BY_WORDS.clear()
        found = table.look(working, a_book(), registry={})
        now = next(n for n in found["notes"] if table.note_key(n) == table.note_key(cost))
        assert now["says"] == "costs" and not now.get("accepted") and "accept again?" in now.get("accepted_lapsed", ""), now
        assert re.search(r"^[A-Z][^:]+: accepted at [\d.]+ [a-z ]+; it is [\d.]+ [a-z ]+ now", now["accepted_lapsed"]), now["accepted_lapsed"]  # by the figures its check names, by name and value
        assert cost.get("figures_said") and not table.ACCEPTED_BY_WORDS.get(making.LAMINATE), table.ACCEPTED_BY_WORDS  # never told from its words where it names its figures
        assert any(x.get("lapsed") for x in table.stops(found)["costs"])
        table.unaccept(working, 1)
        assert table.accepted_of(working) == []
        _refused(lambda: table.unaccept(working, 1), "no cost has been accepted")


def test_who_made_a_move_is_written_with_its_row():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table._move(["sense", str(working), "SN.1", "P.1", "--reads=movement", "--at=0.5"])
        assert table.journal(working)[-1]["by"] == "hand"  # the move's own default
        table._move(["sense", str(working), "SN.2", "P.1", "--reads=movement", "--at=0.6"], by="agent")
        assert table.journal(working)[-1]["by"] == "agent"
        _refused(lambda: table._move(["sense", str(working), "SN.3", "P.1", "--reads=movement", "--at=0.7"], by="elbow"), "by hand or by an agent")
        table.take_offer(working, [f"python -m bower.table reshape {working} P.1 --section=60x160", f"python -m bower.table reshape {working} P.2 --section=60x160"], keep=True, by="hand", book=a_book())
        row = table.journal(working)[-1]
        assert row["by"] == "hand" and {s["by"] for s in row["steps"]} == {"hand"}, row["by"]
        result = subprocess.run([sys.executable, "-m", "bower.table", "unsense", str(working), "SN.2", "--by=agent"], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1])
        assert result.returncode == 0 and table.journal(working)[-1]["by"] == "agent", result.stdout + result.stderr


def test_a_move_made_while_offers_are_judged_is_not_held_up_and_the_judging_stops():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={}, judge="kept")
        offers = len({tuple(o.get("commands") or [o["command"]]) for o in found["offers"]})
        assert offers >= 2, offers
        made, was = [], table._counted_against

        def meanwhile(*args):  # while the first offer is judged, a person makes a move in the folder
            if not made:
                table.sense(working, "SN.8", "P.1", at_m=0.5, reads="movement")  # refused, in words, if the judge held the folder's lock
                made.append(True)
            return was(*args)
        table._counted_against = meanwhile
        try:
            count = table.JUDGED["offers"]
            table.judge_offers(working, a_book())
        finally:
            table._counted_against = was
        assert made and any(x.get("id") == "SN.8" for x in table.read(working).sensors), "the move was made while the judge worked"
        assert table.JUDGED["offers"] - count == 1, "the judge stopped once the folder had moved on"
        assert not N.fresh(working, N.read(working)), "and did not make the notes again for a state that is gone"
        assert table.look(working, a_book(), registry={}).get("unjudged") and table.JUDGED["offers"] - count == 1, "a look in a test judges nothing, and starts no judging, unless asked"


def test_take_is_refused_after_a_move_and_a_move_that_leaves_a_fault_or_a_new_no_is_taken_back():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={})
        assert found["offers"]
        table.sense(working, "SN.1", "P.1", at_m=round(_lines(working)["P.1"].path.length - 0.01, 3), reads="movement")
        table.look(working, a_book(), registry={}, numbered=False)  # a move's own look prints no numbers
        _refused(lambda: table.take(working, 1), "look whose numbers these are", "look again")
        before = _files(working)
        a, b = (structure.as_filed(_lines(working)["P.1"]).path.anchors[i].co for i in (-1, -2))
        by = " ".join(f"{(q - p) * 0.3:.4f}" for p, q in zip(a, b))
        _refused(lambda: table.take(working, f"python -m bower.table nudge {working} P.1 -1 {by}"), "taken back at once", "faulty", "SN.1")
        assert _files(working) == before
        table.take(working, "sensors", "SN.1")
        before = _files(working)
        table.look(working, a_book(), registry={})
        tight = f"python -m bower.table nudge {working} P.1 1 0 0 -1"  # a bend the laminate check says no of
        _refused(lambda: table.take(working, tight, book=a_book()), "was taken back", "[no] P.1", "--keep")
        assert _files(working) == before and N.read(working).get("offers")  # the numbered notes are put back with it
        table.take(working, tight, keep=True, book=a_book())
        assert _files(working) != before


def _kept_take(working, offers, book):
    """Take the first of these offers that take keeps (one that makes a new no is taken back, and the numbered notes put back with it): its number."""
    for o in offers:
        try:
            table.take_offers(working, [o["n"]], book=book)
            return o["n"]
        except TableError:
            continue
    raise AssertionError("no offer here is kept by take")


def test_a_take_leaves_the_notes_numbered_for_the_next_take_or_accept_with_no_look_between():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.look(working, a_book(), registry={})
        looks, real = [], table.look
        table.look = lambda folder, *a, **k: (looks.append(Path(folder) == Path(working)), real(folder, *a, **k))[1]
        try:
            _kept_take(working, N.read(working)["offers"], a_book())
            assert looks.count(True) == 1, looks  # the take's own guard is the only look of the folder: no check is run again to number its notes
        finally:
            table.look = real
        after = N.read(working)
        assert N.fresh(working, after) and not after.get("unnumbered") and after["offers"], "the notes the take left are of this state, and numbered"
        assert [o["n"] for o in after["offers"]] == list(range(1, len(after["offers"]) + 1))
        assert all(o.get("unjudged") for o in after["offers"] if o["n"] in after.get("unjudged", [])), "an offer not yet judged is marked as after a look"
        line = table.headline(after)["line"]
        again = table.look(working, a_book(), ask=False)  # the same checks apart, none asked: those the take left unfinished are unfinished here too
        assert table.headline(again)["line"] == line and [o["command"] for o in again["offers"]] == [o["command"] for o in after["offers"]], "a look straight after says what the take left"
        _kept_take(working, after["offers"], a_book())  # by a number the first take's notes carry, with no look between
        cost = next((n for n in N.read(working)["notes"] if n.get("accept_n")), None)
        assert cost is not None, "a cost to accept"
        table.accept(working, cost["accept_n"])  # by number, straight after a take
        assert len(table.accepted_of(working)) == 1
        marked = N.read(working)
        assert N.fresh(working, marked) and next(n for n in marked["notes"] if table.note_key(n) == table.note_key(cost)).get("accepted"), "the yes is marked in the notes at once"
        assert table.headline(marked)["accepted"] == 1, table.headline(marked)["line"]
        others = [n["accept_n"] for n in marked["notes"] if n.get("accept_n")]
        assert len(others) == len(set(others)) and cost["accept_n"] not in others, "the accepted cost gives up its number; the rest keep theirs"
        table.unaccept(working, 1)
        assert next(n for n in N.read(working)["notes"] if table.note_key(n) == table.note_key(cost)).get("accept_n"), "open again, and numbered again at once"


def test_a_take_at_the_command_line_ends_on_what_is_now_yours_by_number():
    import re

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:  # the voices a move asks apart may still be writing when the test ends
        working = _posts(tmp)
        code, said = run("look", str(working), "--no-judging")
        assert code == 0, said
        firsts = [o["n"] for o in N.read(working)["offers"]]
        for n in firsts:
            code, said = run("take", str(working), str(n))
            if code == 0:
                break
        assert code == 0, said
        tail = said.rstrip().splitlines()
        assert any(line.startswith("Now: Yours:") or line.startswith("Now: Nothing here is yours") for line in tail[-12:]), said
        numbers = [int(x) for x in re.findall(r"take \S+ (\d+)\b", "\n".join(tail[-12:]))] or [int(x) for x in re.findall(r"\[(\d+)\]", "\n".join(tail[-12:]))]
        assert numbers, said
        assert "python -m bower.table take" in said, said  # the command line's own answer names the command to type next
        code, again = run("take", str(working), str(numbers[0]))
        assert "look again" not in again, again  # the number the answer printed is taken, kept or taken back, with no look between


def test_a_take_from_code_says_no_command_line_and_gives_its_tail_as_fields():
    import contextlib
    import io

    from bower import voices

    real_voices = dict(voices.VOICES)
    voices.VOICES.clear()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            working = _posts(tmp)
            table.look(working, a_book(), registry={})
            offers = N.read(working)["offers"]
            for o in offers:
                printed = io.StringIO()
                try:
                    with contextlib.redirect_stdout(printed):
                        said = table._made(working, lambda o=o: ("take", table.take_offers(working, [o["n"]], book=a_book())), False, 0.0)  # as the page calls it
                except TableError:
                    table.look(working, a_book(), registry={})
                    continue
                break
            text = printed.getvalue()
            assert text and "python -m bower.table" not in text, text
            assert text.rstrip().splitlines()[-1].startswith("Now: "), text  # it ends at the headline
            now = said["now"]
            assert now["line"] == table.headline(N.read(working))["line"] and now["numbered"], now
            assert set(now) == {"line", "unfinished", "offers", "more_offers", "costs", "cost_rows", "more_cost_rows", "untried", "numbered"}, now
            listed = {o["n"] for o in N.read(working)["offers"]}
            assert all(set(o) == {"n", "words", "about", "unjudged", "tried_before"} and o["n"] in listed and "python -m" not in o["words"] for o in now["offers"]), now
            assert now["costs"] is None or now["costs"][0] <= now["costs"][1], now
    finally:
        voices.VOICES.update(real_voices)


def test_a_span_is_strung_across_a_gap_restrung_and_its_diameter_is_millimetres():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        code, said = run("string", str(working), "P.1", "--to=P.2")
        assert code == 1 and "is a span: python -m bower.table span" in said, said
        code, said = run("span", str(working), "SP.1", "P.1@2.5", "P.2@2.0", "--diameter=80")
        assert code == 1 and "from 1 to 60" in said, said
        code, said = run("span", str(working), "SP.1", "P.1@2.5", "P.2@2.0", "--diameter=5", "--wait=0")
        assert code == 0 and said.startswith("Strung SP.1 between P.1 and P.2"), said
        cable = next(c for c in table.read(working).cables if c["id"] == "SP.1")
        assert cable["kind"] == "span" and cable["diameter_mm"] == 5
        code, said = run("restring", str(working), "SP.1", "--diameter=0.5")
        assert code == 1 and "from 1 to 60" in said
        assert table.journal(working)[-1]["did"] == "span" and "SP.1" in run("parts", str(working))[1]


def test_what_changed_is_said_a_line_a_note_and_at_most_eight():
    before = {"checks": [{"id": "c", "asks": "Is it?", "lines": {"fine": 1}}], "notes": []}
    after = {"checks": [{"id": "c", "asks": "Is it?", "lines": {"no": 12}}], "notes": [N.note("c", [f"X{k}"], "no", f"no {k}. More.") for k in range(12)], "offers": []}
    said = table.changes_in_words(before, after, "F").splitlines()
    assert said[0] == "Is it?  1 fine -> 12 no" and sum(line.startswith("came: ") for line in said) == table.CHANGED_LINES and "and 4 more" in said[-2]
    assert "came: X0 (Is it?): [no] no 0." in said


def test_a_check_is_named_by_its_id_or_a_unique_ending():
    found = {"checks": [{"id": "make.travel"}, {"id": "making.laminate"}, {"id": "making.twist"}]}
    assert table._check_id(found, "travel") == "make.travel" and table._check_id(found, "making.twist") == "making.twist"
    _refused(lambda: table._check_id(found, "making"), "make.travel", "making.laminate")
    _refused(lambda: table._check_id(found, "nothing"), "make.travel, making.laminate, making.twist")


def test_faces_are_said_by_the_compass_and_taken_by_it():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        s = table.read(working)
        told = structure.faces(s, "P.1")
        assert all(f["compass"] in structure.COMPASS + ("up", "down") for f in told["faces"].values())
        level = [side for side, f in told["faces"].items() if f["compass"] not in ("up", "down")]
        word = told["faces"][level[0]]["compass"]
        if word in ("north", "south", "east", "west"):
            assert structure.face_named(s, "P.1", word) == level[0]
        table.site(working, north=90.0)
        turned = structure.faces(table.read(working), "P.1")["faces"][level[0]]["compass"]
        assert turned != word  # the same face, said against another north
        missing = next(w for w in ("north", "south", "east", "west") if not structure.face_named(table.read(working), "P.1", w))
        _refused(lambda: table.string(working, "P.1", side=missing), "no face", "within 45")


def test_a_place_is_a_box_from_the_ground_to_its_headroom():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        code, said = run("place", str(working), "SEAT", "--at=1,2", "--size=2x1", "--turned=90", "--headroom=2.4", "--wait=0")
        assert code == 0, said
        (seat,) = [x for x in table.read(working).places if x["id"] == "SEAT"]
        assert seat == {"id": "SEAT", "at": [1.0, 2.0], "size": [2.0, 1.0], "turned": 90.0, "headroom_m": 2.4}
        box = structure.place_box(table.read(working), seat)
        assert len(box) == 8 and all(abs(c[2] - box[0][2]) < 1e-9 for c in box[:4]) and all(abs(c[2] - box[0][2] - 2.4) < 1e-9 for c in box[4:])
        assert max(abs(c[0] - 1.0) for c in box) == 0.5 and max(abs(c[1] - 2.0) for c in box) == 1.0  # turned, its width runs along y
        assert "SEAT  2 by 1 m at (1, 2), turned 90 deg, 2.4 m of headroom" in run("parts", str(working))[1]
        _refused(lambda: table.place(working, "P.1", "0,0", "1x1"), "already the name")
        assert table.unplace(working, "SEAT") and [x["id"] for x in table.read(working).places] == ["P.bench"]


def test_a_turn_the_making_check_offers_does_what_it_tried():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.nudge(working, "P.2", -1, (0.3, 0.0, 0.0))
        found = table.look(working, a_book(), registry={})
        offer = next(o for o in found["offers"] if o.get("n") and "--turn=" in o["command"])
        move = next(m for n in found["notes"] for m in n["moves"] if m.get("command") == offer["command"])
        made = table.take(working, offer["n"], keep=True, book=a_book())
        assert "P.2" in made
        after = making.check(table.read(working), a_book())[1]
        (note,) = [n for n in after if n["check"] == making.LAMINATE and move["line"] in n["about"]]
        assert note["figures"]["glue_lines"] == move["then"]["glue_lines"], (note["figures"], move["then"])
        said = table.journal(working)[-1]
        assert "turned" in said["facing"] and "looks" in said["faces"]
        _refused(lambda: table.reshape(working, "P.2", turn=10, depth_towards="up"), "give it alone")


def test_reshape_turns_a_section_alone_and_keeps_what_is_on_its_faces():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.string(working, "P.1", side="depth+")
        code, said = run("reshape", str(working), "P.1", "--depth-towards=up", "--wait=0")
        assert code == 0 and "stays on its depth+ face, which now looks" in said, said
        assert [a.co for a in _lines(working)["P.1"].path.anchors] == [a.co for a in table.read(Path(tmp) / "frozen" / "two-posts").lines[0].path.anchors]  # the curve is the same


def test_a_stem_is_retrained_in_place_and_a_bond_off_its_new_run_goes():
    from test_cables import _with_willow

    with tempfile.TemporaryDirectory() as tmp:
        working = _with_willow(tmp)
        table.train(working, "P.LM1", "P.willow", "P.1")
        table.bond(working, "P.BD1", [{"living": "P.LM1", "at_m": 2.0}, {"line": "P.1", "at_m": 2.0}], "crossed", "tied", "left", [{"state": "held", "by": "y0"}])
        assert table.retrain(working, "P.LM1", gap_m=0.01)  # its bond still lies on it
        assert {b["id"] for b in table.read(working).bonds} >= {"P.BD1"}
        table.retrain(working, "P.LM1", to_m=1.0)
        said = table.journal(working)[-1]
        assert "P.BD1" in said["words"] and "went" in said["words"] and not any(b["id"] == "P.BD1" for b in table.read(working).bonds)
        members = {m["id"]: m for m in table.read(working).living_members}
        assert members["P.LM1"]["to_m"] == 1.0 and members["Q.LM1"]["to_m"] == 1.0  # its copies too
        _refused(lambda: table.retrain(working, "P.LM1", plant="x"), "not plant")
        _refused(lambda: table.retrain(working, "nothing", side="up"), "is not a living member")
        _refused(lambda: table.unplant(working, "P.willow"), "while stems are trained from it", "P.LM1")


def test_a_meeting_says_where_it_is_made_and_parts_says_how_near_each_line_comes():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.join(working, "MT.1", [{"line": "P.1", "at_m": 2.8474}, {"line": "Q.1", "at_m": 2.8474}], "lap", made="shop")
        assert table.read(working).meetings[0]["made"] == "shop"
        _refused(lambda: table.join(working, "MT.2", [{"line": "P.2", "at_m": 2.7}, {"line": "Q.2", "at_m": 2.7}], "lap", made="factory"), "shop, site")
        told = table.parts(working, "P.1")
        assert [x["line"] for x in told["nearest"]][0] == "Q.1" and told["nearest"][0]["gap_m"] < 0 and {x["line"] for x in told["nearest"]} == {"P.2", "Q.1", "Q.2"}
        assert "How near it comes to each other line" in run("parts", str(working), "P.1")[1]


def test_a_voice_whose_code_has_changed_since_it_answered_is_asked_again():
    with tempfile.TemporaryDirectory() as tmp:
        entry = Path(tmp) / "voice.py"
        entry.write_text("print('one')\n")
        voice = {"run": [sys.executable, str(entry)], "asks": "?"}
        answer = {"of": "x", "made_by": voices.made_by_of(entry)}
        assert not voices.changed_since(answer, voice) and not voices.changed_since({"of": "x"}, voice)  # no made_by: as before
        entry.write_text("print('two')\n")
        assert voices.changed_since(answer, voice)
    with tempfile.TemporaryDirectory() as tmp:  # in a look: an answer of this very state, made by older code, is asked again and said so
        working = _posts(tmp)
        entry = Path(tmp) / "voice.py"
        entry.write_text("import time\ntime.sleep(5)\n")
        registry = {"plain": {"asks": "Is it plain?", "run": [sys.executable, str(entry)], "when": lambda s: True}}
        (working / "voice.plain.json").write_text(json.dumps({"of": N.state(working), "made_by": "0" * voices.MADE_BY_CHARS, "checks": [], "notes": []}))
        found = table.look(working, a_book(), registry=registry, wait_s=0.0)
        assert "changed since it answered: asked again" in found["voices"]["plain"]["why"], found["voices"]
        assert "The check of plain has changed since it finished: asked again." in table.changes_in_words({"checks": [], "notes": []}, found, working)


# --- round 8: try, neighbours, wants, untried offers after a move, unmodule, taxa -------------------------------------


def _bytes(folder) -> dict:
    return {p.name: p.read_bytes() for p in sorted(Path(folder).iterdir()) if p.is_file()}


def test_a_try_says_what_moves_would_do_and_leaves_the_folder_to_the_byte():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.nudge(working, "P.2", -1, (0.3, 0.0, 0.0))
        found = table.look(working, a_book(), registry={})
        turn = next(o for o in found["offers"] if o.get("n") and "--turn=" in o["command"])
        before, entries = _bytes(working), len(table.journal(working, everything=True))
        said = table.try_moves(working, [turn["n"], f"python -m bower.table nudge {working} P.1 1 0 0 -1"], wait_s=0.0, book=a_book())
        assert _bytes(working) == before and len(table.journal(working, everything=True)) == entries  # untouched, nothing journalled
        lines = said.splitlines()
        k = next(i for i, line in enumerate(lines) if line.startswith("Tried on a copy"))
        assert lines[0] == "What it hangs on:" and lines[1].startswith("  [costs] P.2 (making.laminate): it stays costs") and "where it was" not in lines[1], said  # each note it hangs on on its own line; no figure without its name
        assert "new noes: P.1 (making.laminate); Q.1 (making.laminate)" in lines[k - 1] and lines[k].startswith("Tried on a copy; the folder is as it was. The 2 moves were made in order, each on top of the last. If made: P.2: its section turned") and "Moved P.1" in lines[k], said
        assert any(line.startswith("`take` would take these 2 moves back, as one change: the new no first comes after move 2 (nudge P.1):") and "[no] P.1" in line for line in lines), said  # the tight bend, laid at the move that made it
        told = {}
        with table.trying(working, [f"python -m bower.table nudge {working} P.1 1 0 0 -1"], told) as scratch:  # what the sketch draws a tried move from
            assert scratch.name == "posts" and scratch != working and math.dist(_lines(scratch)["P.1"].path.anchors[1].co, _lines(working)["P.1"].path.anchors[1].co) > 0.99
        assert not scratch.exists() and told["did"] == ["Moved P.1 (its anchor 2 of 3, 1.00 m down), and its copy Q.1."] and _bytes(working) == before
        assert "What it would weigh, before -> after:" in lines and any("glue lines" in line and " -> " in line for line in lines), said
        assert str(working) not in said.replace(f"nudge {working}", "") or "bower-try-" not in said
        table.take(working, turn["n"], keep=True, book=a_book())  # the numbers are still good after a try
        _refused(lambda: table.try_moves(working, [1]), "look again")
        _refused(lambda: table.try_moves(working, ["python -m bower.table nudge elsewhere P.1 1 0 0 1"]), "not for this folder")


def test_a_neighbour_is_a_box_that_is_never_ours():
    from bower import blocks

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)  # modules P, Q, T
        code, said = run("block", str(working), "WALL", "--at=4,0", "--size=10x0.3", "--height=3", "--turned=90", "--base=0.5", "--wait=0")
        assert code == 0, said
        s = table.read(working)
        (wall,) = s.blocks
        assert wall == {"id": "WALL", "at": [4.0, 0.0], "size": [10.0, 0.3], "turned": 90.0, "height_m": 3.0, "base_m": 0.5}
        box = structure.block_box(s, wall)
        assert box[0][2] == 0.5 and box[4][2] == 3.0 and abs(max(c[1] for c in box) - 5.0) < 1e-6 and abs(max(c[0] for c in box) - 4.15) < 1e-6  # turned, it runs along y
        assert blocks.box(s, wall) == box  # the check reads the same corners
        assert "WALL  10 by 0.3 m at (4, 0), turned 90 deg, from 0.5 to 3 m up" in run("parts", str(working))[1]
        assert not any("WALL" in (m.get("members") or []) for m in s.modules) and "WALL" not in table._pairs(s)
        assert any(c["id"] == blocks.CHECK for c in table.look(working, a_book(), registry={})["checks"])
        _refused(lambda: table.block(working, "P.1", "0,0", "1x1", 2.0), "already the name")
        _refused(lambda: table.block(working, "W2", "0,0", "1x1", 2.0, base_m=3.0), "base_m")
        table.freeze(working, Path(tmp) / "frozen" / "kept")
        assert structure.read(Path(tmp) / "frozen" / "kept", sound=False).blocks == [wall]  # freeze keeps it
        assert table.unblock(working, "WALL") and table.read(working).blocks == []


def test_a_want_is_refused_where_it_wants_what_is_not_there_and_its_answer_is_said_first():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        _refused(lambda: table.want(working, "W.sun", "sun", "NOWHERE", least=6), "W.sun")
        code, said = run("want", str(working), "W.glue", "glue-lines", "structure", "--most=400", "--note=a budget", "--wait=0")
        assert code == 0, said
        assert table.read(working).wants == [{"id": "W.glue", "what": "glue-lines", "of": "structure", "by": None, "least": None, "most": 400.0, "note": "a budget"}]
        found = table.look(working, a_book(), registry={})
        theirs = [n for n in found["notes"] if n["check"] == table.WANTS_CHECK]
        assert theirs and found["checks"][-2]["id"] == table.WANTS_CHECK  # judged last, before the soundness of the description
        words = table.in_words(found).splitlines()
        assert words[0] == "What it is for:" and "W.glue" in words[1]
        assert "W.glue  glue-lines of structure, at most 400; a budget" in run("parts", str(working))[1]
        assert table.unwant(working, "W.glue") and table.read(working).wants == []


def test_a_first_look_and_the_judging_of_offers_make_no_trial_of_a_want_and_a_whole_look_does():
    if table.wants_module is None:
        print("    skipped: bower/wants.py is not in this checkout")
        return
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.want(working, "W.glue", "glue-lines", "structure", most=1)  # not held
        asked, real = [], table.wants_module.check

        def counted(s, notes, folder=None, cures=True):
            asked.append(cures)
            return real(s, notes, folder, cures=cures)
        table.wants_module.check = counted
        try:
            table.look(working, a_book(), registry={}, judge="apart")  # the command line's first look
            assert asked and not any(asked), asked  # asked, and never with its trials
            del asked[:]
            found = table.look(working, a_book(), registry={}, ask=False, numbered=True, judge="kept", send_cures=False)  # a move's own look
            assert asked and not any(asked), asked
            del asked[:]
            table._refused_offers(working, found["notes"], a_book(), judge=True)  # each offer judged on a scratch copy
            assert not any(asked), asked
            table.look(working, a_book(), registry={}, judge="now")  # --wait=all: the whole look, trials and all
            assert asked.count(True) == 1, asked  # its own wants trialled once; the scratch looks that judge its offers (after it) never trial them
        finally:
            table.wants_module.check = real


def test_without_the_wants_module_a_want_is_said_unjudged():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.want(working, "W.glue", "glue-lines", "structure", most=400)
        was, table.wants_module = table.wants_module, None
        try:
            found = table.look(working, a_book(), registry={})
        finally:
            table.wants_module = was
        (note,) = [n for n in found["notes"] if n["check"] == table.WANTS_CHECK]
        assert note["says"] == "unknown" and table.WANTS_UNJUDGED in note["text"]


def test_after_a_move_the_room_check_does_not_try_its_offers_and_a_look_does():
    from bower import room

    asked = []
    real = room.check

    def spy(s, folder=None, tried=True):
        asked.append(tried)
        return real(s, folder, tried=tried)
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        room.check = spy
        try:
            table.look(working, a_book(), registry={})
            table._said_after("nudge", working, None, [], None, wait_s=0.0)
        finally:
            room.check = real
    assert asked == [True, False]


def test_a_module_is_undone_and_its_copies_stay():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        before = _files(working)
        code, said = run("unmodule", str(working), "Q", "--wait=0")
        assert code == 0 and said.startswith("Undid module Q: Q.1, Q.2 and what hangs on them now stand by themselves; P, T stay."), said
        s = table.read(working)
        assert [m["id"] for m in s.modules] == ["P", "T"] and structure.faults(s) == []
        pairs = table._pairs(s)
        assert not any(k.startswith("Q.") for k in pairs) and pairs["P.1"] == [["T.1", 1]]
        assert all(m.parent is None for m in s.lines if m.id.startswith("Q."))
        table.back(working)
        assert _files(working) == before
        _refused(lambda: table.unmodule(working, "Z"), "is not a module", "P, Q, T")


def test_what_the_reader_does_not_know_is_kept_through_a_move_and_back_to_the_byte():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        path = working / structure.STRUCTURE_FILE
        record, by_hand = json.loads(path.read_text(encoding="utf-8")), {}
        for key, value in record.items():  # a kind put in by hand, in its place, before any move knows it
            by_hand[key] = value
            if key == "site":
                by_hand["hedges"] = [{"id": "H1", "made_up": True}]
        by_hand.setdefault("lines", {})["P.1"] = {"made_up_note": "by hand"}
        path.write_bytes((json.dumps(by_hand, indent=1) + "\n").encode("utf-8"))
        hand = path.read_bytes()
        table.nudge(working, "P.2", -1, (0.1, 0.0, 0.0))
        moved = json.loads(path.read_text(encoding="utf-8"))
        assert moved["hedges"] == by_hand["hedges"] and list(moved).index("hedges") == list(by_hand).index("hedges") and moved["lines"]["P.1"] == {"made_up_note": "by hand"}
        table.back(working)
        assert path.read_bytes() == hand
        notes = [n["text"] for n in table.look(working, a_book(), registry={})["notes"] if n["check"] == table.SOUND]
        assert "the file holds 'hedges', which this table does not read yet: kept as it is, and no check of ours has seen it" in notes
        assert any(t.startswith("P.1 holds 'made_up_note'") for t in notes) and structure.faults(table.read(working)) == []


def test_when_a_voice_answers_later_the_notes_are_made_again_with_it():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.look(working, a_book(), registry={}, numbered=False)
        assert not any(n["check"] == "voice.test" for n in N.read(working)["notes"])
        answer = {"schema": voices.SCHEMA, "voice": "standing", "of": N.state(working), "checks": [{"id": "test.late", "asks": "Late?", "lines": {"fine": 1}}], "notes": [N.note("test.late", ["P.1"], "fine", "came late")]}
        (working / "voice.standing.json").write_text(json.dumps(answer), encoding="utf-8")  # as the voice's own process writes it
        voices._heard(working)  # what that process does once its answers are in
        assert any(n["text"] == "came late" for n in N.read(working)["notes"]) and N.fresh(working)


def test_a_share_is_typed_and_said_as_a_percent():
    assert table._share_or_number("50%") == 0.5 and table._share_or_number("0.25") == 0.25
    _refused(lambda: table._share_or_number("half%"), "50%")
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        code, said = run("want", str(working), "W.shade", "shade", "P.bench", "--most=30%", "--wait=0")
        if code != 0:  # the posts' bench is the old form of a place, which the sun does not read
            assert "W.shade" in said, said
            table.place(working, "SEAT", "1,1", "2x1")
            code, said = run("want", str(working), "W.shade", "shade", "SEAT", "--most=30%", "--wait=0")
        assert code == 0 and "at most 30%" in said, said
        assert next(w for w in table.read(working).wants if w["id"] == "W.shade")["most"] == 0.3
        assert "at most 30%" in run("parts", str(working))[1]


def test_a_lap_says_how_its_pass_is_shared_and_never_in_millimetres():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        code, said = run("join", str(working), "MT.1", "P.1@2.8474", "Q.1@2.8474", "--what=lap", "--cut=first", "--wait=0")
        assert code == 0, said
        assert table.read(working).meetings[0]["cut_share"] == 1.0
        table.join(working, "MT.1", [{"line": "P.1", "at_m": 2.8474}, {"line": "Q.1", "at_m": 2.8474}], "lap", cut_share=table._cut_share("0.3"))
        assert "MT.1  lap, P.1@2.8474 and Q.1@2.8474, cut 30% out of P.1 and 70% out of Q.1" in run("parts", str(working))[1]
        assert table._cut_share("half") == 0.5 and table._cut_share("second") == 0.0
        _refused(lambda: table._cut_share("1.5"), "from 0 to 1")
        _refused(lambda: table._cut_share("none"), "half, first, second")
        _refused(lambda: table.join(working, "MT.2", [{"line": "P.2", "at_m": 2.7}, {"line": "Q.2", "at_m": 2.7}], "bolted", cut_share=0.5), "only a lap is cut")


def test_a_thing_restated_in_place_keeps_what_is_not_given_again_and_says_so():
    book = {"bolts": [{"id": "M12"}], "fixings": [], "shoes": []}
    was = os.environ.get(table.DETAILS_BOOK_VARIABLE)
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        books = Path(tmp) / "details-book"  # a book of details of the test's own, read by this process and by the command line it runs: the building's is not in git
        books.mkdir()
        (books / "details.json").write_text(json.dumps(book), encoding="utf-8")
        try:
            os.environ[table.DETAILS_BOOK_VARIABLE] = str(books)
            ends = [{"line": "P.1", "at_m": 2.8474}, {"line": "Q.1", "at_m": 2.8474}]
            table.join(working, "MT.1", ends, "lap", cut_share=0.5, with_="M12", count=2, why="a branch lapped into a post")
            code, said = run("join", str(working), "MT.1", "P.1@2.8474", "Q.1@2.8474", "--what=lap", "--holds=stiff", "--wait=0")  # as the offer to state the joints stiff gives it
            assert code == 0, said
            lap = table.read(working).meetings[0]
            assert lap["cut_share"] == 0.5 and lap["with"] == "M12" and lap["count"] == 2 and lap["holds"] == "stiff" and lap["why"], lap
            assert "kept as it was: cut half and half, bolts 2 x M12, why" in table.journal(working)[-1].get("kept_as_was", ""), table.journal(working)[-1]
            assert "kept as it was" in said, said
            table.join(working, "MT.1", list(reversed(ends)), "lap")  # named the other way round: the share is still of the same timber
            assert table.read(working).meetings[0]["cut_share"] == 0.5
            run("join", str(working), "MT.1", "P.1@2.8474", "Q.1@2.8474", "--what=lap", "--cut=-", "--with=-", "--wait=0")  # given as "-": taken away
            lap = table.read(working).meetings[0]
            assert "cut_share" not in lap and "with" not in lap and lap["holds"] == "stiff", lap
            code, said = run("join", str(working), "MT.1", "P.1@2.8474", "Q.1@2.8474", "--what=lap", "--fit=curve", "--wait=0")
            assert code == 0 and "its notch cut to the crossing timber's curve" in said, said
            table.join(working, "MT.1", ends, "lap", cut_share=0.5)
            assert table.read(working).meetings[0]["fit"] == "curve"  # kept as the cut is
            _refused(lambda: table.join(working, "MT.1", ends, "bolted", fit="curve"), "only a lap has a notch")
            _refused(lambda: table.join(working, "MT.1", ends, "lap", fit="round"), "curve, slot")
            table.block(working, "W", "0,-1", "6x0.3", 3.0, turned=10, note="the wall")
            table.block(working, "W", "0,-1", "6x0.3", 3.2)
            wall = next(b for b in table.read(working).blocks if b["id"] == "W")
            assert wall["turned"] == 10 and wall["note"] == "the wall" and wall["height_m"] == 3.2, wall
            table.tie(working, "T1", "P.1", 2.0, "W", holds="stiff", why="the screen leans on the wall")
            table.tie(working, "T1", "P.1", 2.1, "W")
            t1 = next(t for t in table.read(working).ties if t["id"] == "T1")
            assert t1["holds"] == "stiff" and t1["why"] and t1["at_m"] == 2.1, t1
            code, said = run("back", str(working))
            assert code == 0 and "Took back the last change: T1:" in said, said  # a name first keeps its capital
        finally:
            if was is None:
                os.environ.pop(table.DETAILS_BOOK_VARIABLE, None)
            else:
                os.environ[table.DETAILS_BOOK_VARIABLE] = was


def test_a_binding_with_nothing_cut_and_a_tie_with_its_anchor_are_stated_kept_and_refused_in_words():
    book = {"bolts": [{"id": "M12"}], "fixings": [], "shoes": [], "anchors": [{"id": "AN-M10", "what": "a resin anchor", "holes": [{"hole_mm": 12, "count": 1, "through": True}]}]}
    was = os.environ.get(table.DETAILS_BOOK_VARIABLE)
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        books = Path(tmp) / "details-book"
        books.mkdir()
        (books / "details.json").write_text(json.dumps(book), encoding="utf-8")
        try:
            os.environ[table.DETAILS_BOOK_VARIABLE] = str(books)
            assert making.join_takes_uncut(), "the maker reads join's argument by name"
            ends = [{"line": "P.1", "at_m": 2.8474}, {"line": "Q.1", "at_m": 2.8474}]
            code, said = run("join", str(working), "MT.b", "P.1@2.8474", "Q.1@2.8474", "--what=bound", "--uncut=yes", "--wait=0")
            assert code == 0, said
            bound = table.read(working).meetings[0]
            assert bound["cut"] == "none" and "with" not in bound, bound
            table.join(working, "MT.b", ends, "bound", why="a strap")  # given again: kept, and said
            assert table.read(working).meetings[0]["cut"] == "none" and "nothing cut" in table.journal(working)[-1].get("kept_as_was", ""), table.journal(working)[-1]
            _refused(lambda: table.join(working, "MT.b", ends, "bound", with_="M12", count=2, uncut="yes"), "nothing cut", "no bolt")
            _refused(lambda: table.join(working, "MT.b", ends, "lap", uncut="yes"), "only a binding")
            _refused(lambda: table.join(working, "MT.b", ends, "bound", uncut="maybe"), "--uncut is yes or clear")
            table.join(working, "MT.b", ends, "bolted", with_="M12", count=2)  # no longer bound: the nothing-cut goes, and is said
            assert "cut" not in table.read(working).meetings[0] and "nothing cut" in table.journal(working)[-1].get("kept_as_was", ""), table.journal(working)[-1]
            table.join(working, "MT.b", ends, "bound", uncut="yes", clear={"with"})
            table.join(working, "MT.b", ends, "bound", uncut="clear")
            assert "cut" not in table.read(working).meetings[0]
            table.block(working, "W", "0,-1", "6x0.3", 3.0)
            code, said = run("tie", str(working), "T1", "P.1@2.0", "--to=W", "--with=AN-M10", "--wait=0")
            assert code == 0, said
            assert next(t for t in table.read(working).ties if t["id"] == "T1")["with"] == "AN-M10"
            _refused(lambda: table.tie(working, "T1", "P.1", 2.0, "W", with_="AN-M1"), "'AN-M1' is not an anchor the book of details holds", "AN-M10")  # the nearest names
            table.tie(working, "T1", "P.1", 2.1, "W")  # given again: its anchor kept
            assert next(t for t in table.read(working).ties if t["id"] == "T1")["with"] == "AN-M10"
            table.tie(working, "T1", "P.1", 2.1, "W", clear={"with"})
            assert "with" not in next(t for t in table.read(working).ties if t["id"] == "T1")
            assert "--with=<anchor id>" in table.__doc__ and "--uncut=yes|clear" in table.__doc__
        finally:
            if was is None:
                os.environ.pop(table.DETAILS_BOOK_VARIABLE, None)
            else:
                os.environ[table.DETAILS_BOOK_VARIABLE] = was


def test_a_foot_states_what_holds_it_and_its_copies_follow():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)  # P, Q, T: each post's foot a copy of the others
        feet = [f["id"] for f in table.read(working).feet]
        first = next(f for f in feet if f.startswith("P."))
        code, said = run("foot", str(working), first, "--holds=pin", "--what=a steel shoe on a pad", "--wait=0")
        assert code == 0 and said.startswith(f"{first} and its copies"), said
        details = {f["id"]: f["detail"] for f in table.read(working).feet}
        copied = [f for f in feet if f.split(".", 1)[1] == first.split(".", 1)[1]]
        assert len(copied) == 3 and all(details[f] == {"holds": "pin", "what": "a steel shoe on a pad"} for f in copied)
        assert "holds as a pin: a steel shoe on a pad" in run("parts", str(working))[1]
        table.foot(working, copied[-1], unstated=True)  # a copy changed changes the first and the others
        assert all(table.read(working).feet[feet.index(f)]["detail"] is None for f in copied)
        _refused(lambda: table.foot(working, first, holds="glued"), "--holds=stiff or --holds=pin")
        _refused(lambda: table.foot(working, "nothing", holds="pin"), "is not a foot")


def test_the_order_of_putting_up_is_a_voice_of_its_own():
    voice = voices.VOICES["assembly"]
    assert voice["run"][-1].endswith("assembly.py") and "put up" in voice["asks"]
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        done = subprocess.run([*voice["run"], str(working)], capture_output=True, text=True, encoding="utf-8", timeout=300)
        if done.returncode == 1 and "numpy and scipy" in done.stderr:
            print(f"    (skipped: {done.stderr.strip()})")
            return
        answer = json.loads(done.stdout)
        assert voices._out_of_shape("assembly", answer) == "" and [c["id"] for c in answer["checks"]] == ["site.order"]


def test_a_move_says_how_a_lap_is_cut():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        for cut, words in (("half", ", cut half and half"), ("first", ", cut all out of P.1"), ("second", ", cut all out of Q.1"), ("0.3", ", cut 0.3 out of P.1, the rest out of Q.1")):
            code, said = run("join", str(working), "MT.1", "P.1@2.8474", "Q.1@2.8474", "--what=lap", f"--cut={cut}", "--wait=0")
            assert code == 0 and words + "." in said.splitlines()[0], said.splitlines()[0]


def test_a_line_is_given_a_new_section_on_its_copies():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)  # P, Q, T
        before = {m.id: [a.co for a in structure.as_filed(m).path.anchors] for m in table.read(working).lines}
        code, said = run("reshape", str(working), "P.1", "--section=50x120", "--wait=0")
        assert code == 0 and "P.1 and its copies Q.1, T.1: its section is now 50 x 120 mm" in said, said
        lines = _lines(working)
        assert all((round(lines[i].width, 6), round(lines[i].depth, 6)) == (0.05, 0.12) for i in ("P.1", "Q.1", "T.1"))
        assert all([a.co for a in structure.as_filed(m).path.anchors] == before[m.id] for m in lines.values())  # the curve kept
        _refused(lambda: table.reshape(working, "P.2", section="60x0"), "above nothing")
        _refused(lambda: table.reshape(working, "P.2", section="60x80", turn=10), "give it alone")


def test_needs_says_only_what_a_designer_reads_between_moves():
    notes = [N.note(table.WANTS_CHECK, ["W.1"], "no", "W.1: not held."), N.note("c", ["A"], "no", "A is not."), N.note("c", ["B"], "fine", "B is."),
             N.note("c", ["C"], "unknown", "C is not known.", moves=[{"do": "x", "command": "python -m bower.table stays F C --always", "words": "Say when C is there."}]),
             N.note("c", ["D"], "unknown", "D is not known either.")]
    found = {"checks": [{"id": "c", "asks": "Is it?", "lines": {"no": 1, "fine": 1, "unknown": 2}}], "notes": notes}
    found["offers"] = table._numbered(notes)
    said = table.needs_words(found, "F").splitlines()
    assert said[:2] == ["What it is for:", "[no] W.1: W.1: not held."] and "Else, says no (1):" in said and "[no] A: A is not." in said
    alone = table.needs_words({"checks": [], "notes": notes[:1], "offers": []}, "F").splitlines()
    assert "Nothing else says no." in alone and "Nothing says no." not in alone  # a want said no just above
    assert "[unknown] C: C is not known." in said and not any("B is." in line or "D is not" in line for line in said)
    assert "  Is it?  1 no, 1 fine, 2 unknown  [c]" in said and said[-1] == "  [1] Say when C is there."


def test_the_standing_sieve_is_two_voices_and_each_part_is_stamped_as_it_stamps_itself():
    assert voices.VOICES["standing"]["run"][-1] == "--part=is" and voices.VOICES["standing.would"]["run"][-1] == "--part=would"
    import hashlib
    entry = voices.VOICES["standing"]["run"][-2]
    assert voices.made_by(voices.VOICES["standing.would"]) == hashlib.sha256(Path(entry).read_bytes() + b"would").hexdigest()[:voices.MADE_BY_CHARS]


def test_taxa_lists_the_plant_library_or_says_why_not():
    said = table.taxa("clematis")
    if "is not there" in said or "could not be asked" in said:
        print(f"    (skipped: the plant library is not installed here: {said})")
        return
    lines = said.splitlines()
    assert lines and all(line.split()[0].startswith("clematis") for line in lines), said[:300]


# --- round 11 -------------------------------------------------------------------------------


def _tangent_deg(a, b) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))


def test_a_branch_runs_flank_to_flank_then_peels_away_and_its_stretch_is_stated_bound():
    from bower import meetings

    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        before = _files(working)
        made = table.branch(working, "P.f", "P.1@1.8", "0.9,0.6,3.0")
        assert "P.f" in made and "Q.f" in made and "P.f.bound" in made, made  # in each copy of the module, its meeting with it
        said = table.did_words(table.journal(working)[-1])
        assert said.startswith("Branched P.f from P.1: flank to flank on its ") and "from 1.20 to 1.80 m along it, faced as P.1 there, then away with no kink to (0.9, 0.6, 3)" in said, said
        assert "stated the stretch as P.f.bound, bound over 0.6 m, made in the shop" in said and "no book of making figures" in said, said
        s = table.read(working)
        assert structure.faults(s) == []
        stated = next(m for m in s.meetings if m["id"] == "P.f.bound")
        assert stated["what"] == "bound" and stated["over_m"] == 0.6 and stated["made"] == "shop"
        _, notes, _ = meetings.check(s)
        theirs = [n for n in notes if "P.f.bound" in n["about"]]
        assert theirs and all(n["says"] == "costs" and "is stated bound" in n["text"] for n in theirs), [n["text"] for n in theirs]  # the meetings check finds it fitting
        near = meetings.how_near(s, "P.1", "P.f")
        assert 0.0 <= near["clear_m"] <= 0.002, near  # flank within 2 mm, never into it
        branch, parent = (structure.as_filed(next(m for m in s.lines if m.id == i)) for i in ("P.f", "P.1"))
        shared = stated["joins"][1]["at_m"] * 2.0
        assert _tangent_deg(branch.path.station_at(shared).tangent, parent.path.station_at(1.8).tangent) < 2.0
        assert _tangent_deg(branch.path.station_at(0.3).depth_axis, parent.path.station_at(1.5).depth_axis) < 2.0  # the parent's facing over the shared stretch
        table.remove(working, "P.f", take_with=True)
        s = table.read(working)
        assert not any(m.id in ("P.f", "Q.f") for m in s.lines) and not any(m.get("id", "").endswith("f.bound") for m in s.meetings)
        table.back(working)
        table.back(working)
        assert _files(working) == before
        code, printed = run("branch", str(working), "P.g", "P.1@0.3", "--to=1,1,1", "--wait=0")
        assert code == 1 and "starts -0.3 m along it, which is off it" in printed and "Traceback" not in printed, printed


def test_a_branch_lengthens_a_departure_tighter_than_its_laminate_rule_and_says_so():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        p = structure.as_filed(_lines(working)["P.1"])
        st = p.path.station_at(1.8)
        to = ",".join(f"{st.point[k] + 1.0 * (1.0 * st.tangent[k] + st.width_axis[k]):.3f}" for k in range(3))
        book = table.read_book(table.BOOKS / "making.json") if (table.BOOKS / "making.json").exists() else a_book()
        table.branch(working, "P.f", "P.1@1.8", to, side="width+", book=book)
        said = table.did_words(table.journal(working)[-1])
        assert "its departure was lengthened" in said or "tighter than its own laminate rule allows" in said or "within its own laminate rule" in said, said
        assert structure.faults(table.read(working)) == []


def test_take_of_several_checks_faults_move_by_move_and_looks_once():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.look(working, a_book(), registry={})
        found = table.look(working, a_book(), registry={})
        numbers = [o["n"] for o in found["offers"] if o.get("n")][:2]
        calls = []
        real = table.look
        table.look = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
        try:
            try:
                table.take_offers(working, numbers, book=a_book())
            except TableError:
                pass  # taken back is fine: what is counted is how often the checks ran
        finally:
            table.look = real
        assert len(calls) <= 1, calls


def test_try_takes_a_short_move_each_alone_and_waits_for_all_as_long_as_each_takes():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        assert table._whole_command(working, "nudge P.1 1 0 0 -1") == f"python -m bower.table nudge {working} P.1 1 0 0 -1" or table._whole_command(working, "nudge P.1 1 0 0 -1").endswith("P.1 1 0 0 -1")
        said = table.try_moves(working, ["reshape P.1 --turn=10", "reshape P.2 --turn=10"], wait_s=0.0, book=a_book())
        assert said.splitlines()[1].startswith("Tried on a copy; the folder is as it was. The 2 moves were made in order, each on top of the last. If made: P.1: its section turned"), said
        each = table.try_moves(working, ["reshape P.1 --turn=10", "reshape P.2 --turn=10"], wait_s=0.0, book=a_book(), each=True).splitlines()
        assert each[0] == "Tried each alone, on a copy of its own; the folder is as it was." and each[1].startswith("Move 1 (reshape P.1) alone: ") and "It cures no no" not in each[1] and each[2].startswith("  If made: P.1: its section turned") and each[4].startswith("Move 2 (reshape P.2) alone: "), each  # each move its own lines
        table.nudge(working, "P.2", -1, (0.3, 0.0, 0.0))
        found = table.look(working, a_book(), registry={})
        n = max(o["n"] for o in found["offers"] if o.get("n"))
        each = table.try_moves(working, [n], wait_s=0.0, book=a_book(), each=True).splitlines()
        assert each[1].startswith(f"Move {n} alone: "), each  # an offer is named by its own number, as look printed it
        assert table._cures([{"check": "c", "about": ["MT.2"], "says": "no", "text": "They pass into each other."}], [{"check": "c", "about": ["MT.2"], "says": "costs", "text": "A lap to cut. More."}]) == ["the no on MT.2 (c), which becomes a cost: A lap to cut"]
        assert table._timeout_for(None) >= 600 and table._timeout_for(2.0) == voices.TIMEOUT_S  # --wait=all never stops a voice at 20 s


def test_what_a_try_weighs_is_the_figure_its_note_states():
    timber = {"cases": [{"joints": "stiff", "feet": "fixed", "stands": True, "move": {"m": 0.0088}}, {"joints": "pinned", "feet": "fixed", "stands": True, "move": {"m": 0.0548}},
                        {"joints": "stiff", "feet": "pinned", "stands": False}], "kindest": ["stiff", "fixed"]}
    assert table._weighed(timber) == {"movement at best, mm": 8.8}
    living = {"lower": {"cases": [{"joints": "stiff", "feet": "fixed", "stands": True, "move_m": 0.0178}, {"joints": "pinned", "feet": "fixed", "stands": True, "move_m": 0.0301}], "frequency_hz": 1.2},
              "upper": {"cases": [{"joints": "stiff", "feet": "fixed", "stands": True, "move_m": 0.0136}]}}
    weighed = table._weighed(living)
    assert abs(weighed["movement, timber alone, mm"] - 17.8) < 1e-9 and abs(weighed["movement, trees at their most, mm"] - 13.6) < 1e-9 and weighed["first frequency, timber alone, Hz"] == 1.2


def test_parts_says_how_near_with_the_meetings_measure_and_which_way():
    from bower import meetings

    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        told = table.parts(working, "P.1")
        s = table.read(working)
        for x in told["nearest"]:
            assert x["gap_m"] == meetings.how_near(s, "P.1", x["line"])["clear_m"]  # no measure of the table's own
        words = table.parts_in_words(told)
        line = next(w for w in words.splitlines() if w.startswith("  P.2: "))
        assert ("mm clear" in line or "into each other" in line) and " m along this and " in line and " m along P.2" in line, line
        assert any(", to the " in w or "above it" in w or "below it" in w for w in words.splitlines() if " clear, " in w), words


def test_start_says_where_it_renames_the_structure():
    with tempfile.TemporaryDirectory() as tmp:
        s = table.read(_posts(tmp))
        frozen = Path(tmp) / "frozen2" / "posts"
        structure.write(s, frozen)
        code, said = run("start", str(frozen), str(Path(tmp) / "w2" / "other"))
        assert code == 0 and said.startswith("Began a working copy of posts, named other after its folder: the structure is renamed from posts to other"), said
        code, said = run("start", str(frozen), str(Path(tmp) / "w3" / "posts"))
        assert code == 0 and said.startswith("Began a working copy of posts, under the same name."), said


def test_a_percent_on_cover_is_kept_as_a_share():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.string(working, "P.1", cable_id="P.1.c1")
        code, said = run("want", str(working), "W.c", "cover", "P.1.c1", "--least=60%", "--wait=0")
        if code == 0:
            w = next(x for x in table.read(working).wants if x["id"] == "W.c")
            assert w["as"] == "share" and abs(w["least"] - 0.6) < 1e-9 and "60%" in table._want_words(w), (w, said)
        else:
            assert "Traceback" not in said, said
        _refused(lambda: table.want(working, "W.d", "glue-lines", "P.1", least=0.5, as_share=True), "given on cover")


def test_draw_like_gives_section_and_stay_but_not_facing_unless_asked():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        first = _lines(working)["P.1"]
        table.stays(working, "P.1", always=True) if "always" in table.stays.__code__.co_varnames else None
        stay = table.read(working).line_phases.get("P.1")
        table.draw(working, "X.1", "P.1", [[2.0, 3.0, 0.5], [2.5, 3.0, 1.5], [3.5, 3.2, 2.0]])
        drawn = _lines(working)["X.1"]
        said = table.did_words(table.journal(working)[-1])
        assert (drawn.width, drawn.depth) == (first.width, first.depth) and "its section and when it is there are P.1's, its facing its own" in said, said
        assert table.read(working).line_phases.get("X.1") == stay
        table.draw(working, "X.2", "P.1", [[2.0, 4.0, 0.5], [2.5, 4.0, 1.5], [3.5, 4.2, 2.0]], facing_like=True)
        assert "faced like P.1 (--facing-like)" in table.did_words(table.journal(working)[-1])


def test_reshape_flat_lays_a_line_in_one_plane_by_the_making_rule():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        _refused(lambda: table.reshape(working, "P.2", flat=True), "no book of making figures")
        _refused(lambda: table.reshape(working, "P.2", flat=True, turn=10), "give it alone")
        real = making.in_one_plane
        old = structure.as_filed(_lines(working)["P.2"])
        making.in_one_plane = lambda line, book: {"member": old, "laid": True, "square": True, "out_of_plane_mm": 120.0, "moved_mm": 45.0}
        try:
            made = table.reshape(working, "P.2", flat=True, book=a_book())
        finally:
            making.in_one_plane = real
        said = table.did_words(table.journal(working)[-1])
        assert "Q.2" in made and "laid in one plane (it left it by 120 mm)" in said and "its width in that plane" in said and "moved 45 mm" in said and "try it and look" in said, said


def test_grow_is_refused_in_words_without_node_and_changes_nothing():
    import shutil as _shutil

    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        before, entries = _bytes(working), len(table.journal(working, everything=True))
        real = _shutil.which
        _shutil.which = lambda name: None
        try:
            _refused(lambda: table.grow(working), "Node is not installed")
        finally:
            _shutil.which = real
        assert _bytes(working) == before and len(table.journal(working, everything=True)) == entries and "grow" not in table.MOVES


def test_grow_check_asks_the_simulator_and_grows_nothing_and_asks_no_voice():
    import io
    import shutil as _shutil

    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        stand_in = Path(tmp) / "grow_stand_in.py"  # in place of node drawings-in-code/table/grow.mjs: says its words and exits as the test asks
        stand_in.write_text("import os, sys\nprint('stand-in: ' + ' '.join(sys.argv[2:]))\nsys.exit(int(os.environ['STAND_IN_EXIT']))\n", encoding="utf-8")
        real = (_shutil.which, table.GROW_SCRIPT, table.PLANT_LIBRARY, table.voices.ask)
        asked = []
        _shutil.which, table.GROW_SCRIPT, table.PLANT_LIBRARY = (lambda name: sys.executable), stand_in, Path(tmp)
        table.voices.ask = lambda *a, **k: asked.append(a)
        try:
            for code, said in ((0, "would accept"), (1, None), (3, "Not checked")):
                os.environ["STAND_IN_EXIT"] = str(code)
                out = io.StringIO()
                assert table.grow(working, ["--check"], out=out) == code
                words = out.getvalue()
                assert words.startswith(f"Checking {working.name}'s planting with the simulator: nothing is grown.") and "stand-in: --check" in words, words
                assert "Growing" not in words and "The grow stopped" not in words and "heavy job" not in words, words
                assert said is None and words.strip().endswith("stand-in: --check") or said in words, words  # a refusal's own words are the last said
            assert asked == [], "no voice is asked after a check"
        finally:
            _shutil.which, table.GROW_SCRIPT, table.PLANT_LIBRARY, table.voices.ask = real
            os.environ.pop("STAND_IN_EXIT", None)
    assert "--check" in table.__doc__ and "python -m" not in dict(table.STOPS)["growth"]  # a heading says whose; stops_words prints grow --check on a line of its own


def test_the_making_check_kept_answers_go_with_a_try_and_are_cleared_by_start():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        for kept in (making.KEPT_FILE, "meetings.kept.json", "meetings.kept.json.part", "travel.kept.json"):
            (working / kept).write_text("{}", encoding="utf-8")
        with table.trying(working, ["nudge P.1 1 0 0 -1"]) as scratch:
            assert (scratch / making.KEPT_FILE).exists() and (scratch / "meetings.kept.json").exists()
        table.freeze(working, Path(tmp) / "fz" / "posts")
        assert not any((Path(tmp) / "fz" / "posts" / kept).exists() for kept in table.KEPT_FILES)  # kept answers stay out of a frozen structure
        s = table.read(working)
        frozen = Path(tmp) / "f" / "posts"
        structure.write(s, frozen)
        table.start(frozen, working, replace=True)
        assert not any((working / kept).exists() for kept in (making.KEPT_FILE, "meetings.kept.json", "meetings.kept.json.part", "travel.kept.json"))


def test_a_reshape_that_changes_a_line_length_keeps_what_is_stated_along_it_by_its_share():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        old = structure.as_filed(_lines(working)["P.1"])
        end = round(old.path.length, 4) - 0.0001
        table.sense(working, "SN.1", "P.1", at_m=end, reads="movement")
        table.string(working, "P.1", cable_id="P.1.c1", from_m=0.3, to_m=end)
        shorter = [[list(a.co), list(a.handle_left), list(a.handle_right)] for a in old.path.anchors]
        last = shorter[-1]
        shorter[-1] = [[c - 0.2 * d for c, d in zip(p, (0.6, 0.0, 0.8))] for p in last]  # the far end drawn 0.2 m back
        table.reshape(working, "P.1", anchors=shorter)
        s = table.read(working)
        assert structure.faults(s) == []
        now = structure.as_filed(next(m for m in s.lines if m.id == "P.1")).path.length
        sensor = next(x for x in s.sensors if x["id"] == "SN.1")
        cable = next(c for c in s.cables if c["id"] == "P.1.c1")
        assert abs(sensor["at_m"] - now) < 0.001 and sensor["at_m"] <= now and abs(cable["from_m"] - 0.3 * now / old.path.length) < 1e-3
        said = table.did_words(table.journal(working)[-1])
        assert said.startswith("P.1: ") and "keep their place as a share of its length" in said and "moved most" in said and "changed SN.1" not in said, said  # what was done leads, the rest one clause
        assert "changed SN.1" in table.did_words(table.journal(working)[-1], everything=True)  # listed with --all


def test_a_frozen_bench_given_as_a_box_keeps_its_word_and_its_solids():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)  # P.bench is frozen as a word, a level and a ring, with no box
        was = next(x for x in table.read(working).places if x["id"] == "P.bench")
        table.place(working, "P.bench", "0,0", "2.2x2.2", headroom_m=2.0)
        s = table.read(working)
        bench = next(x for x in s.places if x["id"] == "P.bench")
        assert bench["word"] == "bench" and bench["solids"] == was["solids"] and bench["level_m"] == 0.45 and bench["size"] == [2.2, 2.2] and bench["headroom_m"] == 2.0
        assert structure.faults(s) == []  # a module whose bench this is stays a copy of the others: the word is what the copy check counts


def test_hardware_is_named_from_the_book_of_details_and_refused_where_it_holds_no_such_one():
    book = {"bolts": [{"id": "B10"}, {"id": "B12"}], "fixings": [{"id": "eye-1", "what": "an eye"}], "shoes": [{"id": "shoe-1", "what": "a pin shoe", "holds": "pin"}]}
    real = table.details_book
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        try:
            table.details_book = lambda: None
            before = _files(working)
            _refused(lambda: table.string(working, "P.1", fixing="eye-1"), "no book of details", "nothing was written")
            assert _files(working) == before and "There is no book of details" in table.details_words()
            table.details_book = lambda: book
            made = table.string(working, "P.1", cable_id="P.1.c1", fixing="eye-1")
            assert all(c["fixing"] == "eye-1" for c in table.read(working).cables if c["id"] in made)
            _refused(lambda: table.restring(working, "P.1.c1", fixing="nope"), "'nope' is not a cable fixing the book of details holds: it holds eye-1")
            table.span(working, "P.1", 1.0, "P.2", 1.0, cable_id="P.s1", fixing="eye-1")
            assert next(c for c in table.read(working).cables if c["id"] == "P.s1")["fixing"] == "eye-1"
            ends = [{"line": "P.1", "at_m": 0.05}, {"line": "P.2", "at_m": 0.05}]
            table.join(working, "MT.b", ends, "bolted", with_="B12", count=2)
            stated = next(m for m in table.read(working).meetings if m["id"] == "MT.b")
            assert stated["with"] == "B12" and stated["count"] == 2 and structure.faults(table.read(working)) == []
            _refused(lambda: table.join(working, "MT.c", ends, "bolted", with_="M99"), "it holds B10, B12")
            _refused(lambda: table.join(working, "MT.c", ends, "bolted", count=2), "give that too")
            foot_id = table.read(working).feet[0]["id"]
            table.foot(working, foot_id, shoe="shoe-1")
            detail = next(f for f in table.read(working).feet if f["id"] == foot_id)["detail"]
            assert detail == {"holds": "pin", "what": "a pin shoe", "shoe": "shoe-1"}
            _refused(lambda: table.foot(working, foot_id, shoe="x"), "it holds shoe-1")
            assert "B10; B12" in table.details_words() and "eye-1 (an eye)" in table.details_words()
        finally:
            table.details_book = real


def test_take_refuses_every_move_before_making_any_where_one_is_not_a_move():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={})
        first = next(o for o in found["offers"] if o.get("n"))
        path = working / N.NOTES_FILE
        said = json.loads(path.read_text(encoding="utf-8"))
        said["offers"].append({**first, "n": 99, "command": f"python -m bower.table grow {working}", "words": "Grow it."})
        path.write_text(json.dumps(said), encoding="utf-8")
        before = _files(working)
        _refused(lambda: table.take_offers(working, [first["n"], 99], book=a_book()), "move 99 cannot be taken", "None were made")
        assert _files(working) == before


def test_a_span_is_changed_in_place_and_a_stating_move_says_what_it_stated():
    book = {"bolts": [{"id": "M12"}], "fixings": [{"id": "eye-1"}], "shoes": [{"id": "shoe-1", "what": "a pin shoe", "holds": "pin"}]}
    real = table.details_book
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        try:
            table.details_book = lambda: book
            table.span(working, "P.1", 1.0, "P.2", 1.0, cable_id="S9", diameter_mm=6.0, fixing="eye-1", why="holds the rose off the post")
            said = table.did_words(table.journal(working)[-1])
            assert "Now stated: S9: a span from P.1 at 1.00 m to P.2 at 1.00 m, 6 mm, fixed with eye-1 (why: holds the rose off the post)" in said, said
            table.plant(working, "P.rose", "rosa", "P.bed", "S9", only=True, unknown_kind=True)
            _refused(lambda: table.span(working, "P.1", 1.02, "P.2", 1.0, cable_id="S9"), "S9 is already there: `restring` changes it in place")
            code, printed = run("restring", str(working), "S9", "--from=P.1@1.02", "--wait=0")
            assert code == 0 and "Now stated: S9: a span from P.1 at 1.02 m to P.2 at 1.00 m, 6 mm, fixed with eye-1" in printed, printed
            s = table.read(working)
            s9 = next(c for c in s.cables if c["id"] == "S9")
            assert s9["diameter_mm"] == 6.0 and s9["why"] == "holds the rose off the post" and next(p for p in s.plants if p["id"] == "P.rose")["climbs"] == ["S9"]
            ends = [{"line": "P.1", "at_m": 0.05}, {"line": "P.2", "at_m": 0.05}]
            table.join(working, "MT.3", ends, "bolted", with_="M12", count=2, holds="stiff", why="a moment joint at the base")
            said = table.did_words(table.journal(working)[-1])
            assert said.endswith("Now stated: MT.3: bolted, 2 x M12, holds stiff; P.1 at 0.05 m, P.2 at 0.05 m (why: a moment joint at the base)."), said
            stated = next(m for m in table.read(working).meetings if m["id"] == "MT.3")
            assert stated["holds"] == "stiff" and structure.faults(table.read(working)) == []
            table.join(working, "MT.3", ends, "bolted", holds="unstated")
            stated = next(m for m in table.read(working).meetings if m["id"] == "MT.3")
            assert "holds" not in stated and stated["with"] == "M12" and stated["why"] == "a moment joint at the base"  # all else kept
            _refused(lambda: table.join(working, "MT.4", ends, "bolted", holds="glued"), "--holds is stiff or pin")
            foot_id = table.read(working).feet[0]["id"]
            table.foot(working, foot_id, shoe="shoe-1", why="the pad is cast first")
            assert f"Now stated: {foot_id}: holds as a pin, a pin shoe, shoe shoe-1 (why: the pad is cast first)" in table.did_words(table.journal(working)[-1])
            table.string(working, "P.2", cable_id="P.2.c1", fixing="eye-1", why="for the clematis")
            assert "Now stated: P.2.c1: along P.2 from" in table.did_words(table.journal(working)[-1])
            assert "Why: a moment joint at the base" in table.parts_in_words(table.parts(working, "MT.3"))
        finally:
            table.details_book = real


def test_a_making_check_beyond_making_check_has_a_place_to_be_registered():
    assert table.MORE_MAKING == () or all(callable(x) for x in table.MORE_MAKING)


def test_stops_sorts_what_is_open_under_who_must_answer_it():
    def note(check, about, says, text, *commands, **more):
        return {**N.note(check, about, says, text, moves=[{"do": "x", "command": c, "words": f"do {c}"} for c in commands]), **more}
    notes = [note("timber.meet", ["MT.1"], "no", "MT.1 is stated bound, but they are apart. More.", "python -m bower.table unjoin F MT.1"),
             note("grown.hides", ["wall"], "unknown", "No grown run for this folder, so nothing says what it hides.", "python -m bower.table grow F"),
             note("living.bend", ["LM.1"], "unknown", "Its tightest bend is 1.3 m; how tightly a 30 mm stem of this kind bends is not known."),
             note("living.bend", ["LM.2"], "unknown", "Its tightest bend is 1.0 m; how tightly a 30 mm stem of this kind bends is not known."),
             note("plants.cover", ["p1"], "unknown", "Cover is not said.", missing=["mechanics.tendril_reach_mm"]),
             note("making.twist", ["R1"], "unknown", "It swings. The book has no figure for how the line gives a rib twist, so nothing can be said."),
             note("standing.timber", [], "unknown", "It falls whenever its joints are pins."),
             note("place.clear", ["bench"], "unknown", "bench is not given as a box on the ground."),
             note("room.stems", ["LM.5"], "unknown", "What then holds it up is not this check's to say."),
             note("standing.timber", ["R2"], "unknown", "Stamped otherwise.", waits_on="site"),
             note("reach.tend", ["R3"], "unknown", "Nobody can reach it.", moves_words=True),
             note("c", ["A"], "fine", "All is well.")]
    notes[-2]["moves"] = [{"do": "x", "words": "Say how it is reached."}]
    found = {"checks": [], "notes": notes}
    found["offers"] = table._numbered(notes)
    groups = table.stops(found)
    assert [x["check"] for x in groups["designer"]] == ["timber.meet"] and groups["designer"][0]["n"] == [1]
    assert [x["check"] for x in groups["growth"]] == ["grown.hides"]
    assert len(groups["library"]) == 3 and groups["library"][2]["missing"] == ["mechanics.tendril_reach_mm"]
    assert [x["check"] for x in groups["maker"]] == ["making.twist"] and groups["maker"][0]["missing"] == ["how the line gives a rib twist, so nothing can be said"]
    assert [x["text"] for x in groups["engineer"]] == ["It falls whenever its joints are pins."]
    assert [x["about"] for x in groups["site"]] == [["bench"], ["R2"]]  # waits_on wins over the rule
    assert [x["check"] for x in groups["designer_no_move"]] == ["reach.tend"] and [x["check"] for x in groups["unsorted"]] == ["room.stems"]
    words = table.stops_words(found, "F").splitlines()
    assert words[0] == "Yours: 2 (1 with a move, 1 with none). Waiting on others: 8 (3 the plant library, 2 the site or client, 1 a growth run, 1 the fabricator, 1 an engineer). Not sorted: 1.", words[0]  # yours first, then the largest first; never a group of none
    assert [w for w in words if not w.startswith(" ")][1:5] == ["Yours, with a move (1):", "Yours, with no move the table can make (the tool's own gaps) (1):", "The plant library (3):", "The site or the client (2):"]
    assert "  how tightly a stem of this kind bends: 2 notes wait on it" in words and "  [unknown] p1: Cover is not said.  [plants.cover]" in words, words  # a figure one note waits on is printed as that note
    assert not any("note waits on it" in w for w in words), words
    assert "  [1] [no] MT.1: MT.1 is stated bound, but they are apart.  [timber.meet]" in words
    assert "  [unknown] LM.5: What then holds it up is not this check's to say.  [room.stems]" in words  # never dropped
    assert table.stops_words({"checks": [], "notes": [notes[-1]]}) == "Nothing is open: no check says no or unknown, and every want is held."
    code, printed = run("said", str(Path(tempfile.gettempdir()) / "no-such-folder"), "--stops")
    assert "Traceback" not in printed


def test_a_want_goes_where_what_it_rests_on_goes_and_a_voice_not_answered_is_said_plainly():
    def want(wid, of, source, says="unknown", **more):
        return {**N.note("wants.held", [wid, of], says, f"{wid} (cover of {of}): not shown ({source}).", {"want": {"what": "cover", "of": of}, "from": source}), **more}
    notes = [N.note("plants.cover", ["p1", "P1.c1"], "fine", "p1 climbs all of P1.c1.") | {"waits_on": "growth"},
             N.note("plants.cover", ["p2", "P2.c1"], "fine", "p2 climbs all of P2.c1.") | {"waits_on": "growth"},
             want("covP1", "P1.c1", "plants.cover"), want("covP2", "P2.c1", "plants.cover"),
             N.note("making.count", ["structure"], "unknown", "The book has no figure for a glue line's cost."),
             want("glue", "structure", "making.count"),  # by the end of its words alone
             want("tall", "P3", "sun.place", "no"),  # says no, and a move is offered: yours, with it
             want("shady", "P4", "place.clear"),  # its check has said nothing, and is no voice's: nobody to send it to
             want("covS", "S1", "standing.reach"),  # its check is the standing voice's, which has not answered: left out with it
             N.note("voice.standing", [], "unknown", "The standing voice (Does it stand?) is still working, so its answer will be in the next said or look.")
             | {"voice": "standing", "unanswered": "waiting", "left_out": 4, "left_out_checks": ["standing.reach", "standing.timber"]},
             N.note("voice.sun", [], "unknown", "The sun voice (Where is the sun?) is still working.") | {"voice": "sun", "unanswered": "waiting", "left_out": 0, "left_out_checks": ["sun.light"]},
             N.note("voice.gives", [], "unknown", "The gives voice (What does it give?) is still working.") | {"voice": "gives", "unanswered": "waiting", "left_out": 0, "left_out_checks": []}]
    del notes[5]["figures"]["from"]
    notes[6]["moves"] = [{"do": "x", "command": "python -m bower.table reshape F P3 --turn=10", "words": "Turn P3."}]
    found = {"checks": [], "notes": notes}
    found["offers"] = table._numbered(notes)
    groups = table.stops(found)
    assert [x["about"][0] for x in groups["growth"]] == ["covP1", "covP2"], groups["growth"]
    assert [x["about"][0] for x in groups["maker"]] == ["structure", "glue"]
    assert [x["about"][0] for x in groups["designer"]] == ["tall"]
    assert [x["about"][0] for x in groups["unsorted"]] == ["shady"]
    assert not any(x["check"].startswith("voice.") for g in groups.values() if g and isinstance(g[0], dict) and "check" in g[0] for x in g)
    assert [(u["voice"], u["left_out"], u["wants"]) for u in groups["unanswered"]] == [("standing", 4, ["covS"]), ("sun", 0, []), ("gives", 0, [])]
    words = table.stops_words(found, "F").splitlines()
    assert words[0] == ("Yours: at least 1 (1 with a move, 0 with none); not yet counted: whether it stands up (its weight and a steady wind); sun and shade; what the planting gives through the year"
                        " (these checks have not finished for this change). Waiting on others: 4 (2 a growth run, 2 the fabricator). Not sorted: 1."), words[0]  # never a bare count where a check has not finished
    assert words[1] == "The check of whether it stands up (its weight and a steady wind) has not finished for this change: 4 notes from before are left out, and 1 want that rests on it (covS) waits with it.", words[1]
    assert words[2] == "The checks of sun and shade and of what the planting gives through the year have not finished for this change; they had nothing open before.", words[2]
    assert words[3:5] == ["What they say, once they have finished:", "  python -m bower.table said F"], words[3:5]  # a command on its own line
    assert not any("voice" in w for w in words), words
    # with nothing of yours open, the largest leads and says what they do
    only = {"checks": [], "notes": notes[:4] + notes[9:10]}
    assert table.stops_words(only).splitlines()[0] == "Nothing counted yet is yours to do; not yet counted: whether it stands up (its weight and a steady wind) (this check has not finished for this change). Waiting on others: 2 (2 a growth run)."
    told = table.headline({**found, "not_finished": ["standing", "sun", "gives"]})
    assert told["unfinished"] == ["standing", "sun", "gives"] and "at least" in told["line"] and not re.search(r"Yours: \d", told["line"]), told
    now = table.now_fields({**found, "not_finished": ["standing"]}, None)
    assert now["unfinished"] == ["standing"] and now["line"].startswith("Yours: at least 1 ") and "whether it stands up" in now["line"], now
    assert table.headline({"checks": [], "notes": notes[:4], "not_finished": ["standing"]})["line"].startswith("Nothing counted yet is yours to do; not yet counted: whether it stands up")
    assert table.stops_words({"checks": [], "notes": [notes[9]]}).splitlines()[0] == "Nothing else is open."


def test_a_move_that_breaks_a_want_says_so_first():
    def want(wid, says, text):
        return N.note("wants.held", [wid, "P1.c1"], says, text)
    before = {"notes": [want("covP1", "unknown", "covP1 (cover of P1.c1, at least 3.05 m by year 3): not ruled out, and not shown. More."),
                        want("covP2", "fine", "covP2 (cover of P2.c1, at least 2.75 m by year 3): held."),
                        want("glue", "no", "glue (glue lines, at most 500): no. 520."), want("still", "no", "still (x): no.")]}
    after = {"notes": [want("covP1", "no", "covP1 (cover of P1.c1, at least 3.05 m by year 3): no: the cable is now 3.01 m long. More."),
                       want("covP2", "no", "covP2 (cover of P2.c1, at least 2.75 m by year 3): no: the cable is now 2.71 m long."),
                       want("glue", "fine", "glue (glue lines, at most 500): held. 480."), want("still", "no", "still (x): no.")]}
    words = table.wants_moved_words(before, after, "F")
    assert words[0] == "2 wants no longer hold: covP1, covP2. Take the change back with `back` (python -m bower.table back F).", words[0]  # never an offer to change the want
    assert words[1] == "  covP1 (cover of P1.c1, at least 3.05 m by year 3): no: the cable is now 3.01 m long." and words[2].startswith("  covP2 ")
    assert words[3] == "1 want that said no holds now, or is no longer ruled out: glue." and len(words) == 5
    assert table.wants_moved_words(before, before, "F") == [] and table.wants_moved_words(None, after) == []
    # broken only because the cable it covers got shorter: the cover as a share of it did not fall, said as a fact, never as a want restated
    asked = {"what": "cover", "of": "P1.c1", "by": "y3", "least": 3.05, "most": None}
    before["notes"][0]["figures"] = {"want": asked, "from": "plants.cover", "low": 0.0, "high": 3.099}
    after["notes"][0]["figures"] = {"want": asked, "from": "plants.cover", "low": 0.0, "high": 3.01}
    before["notes"][1]["figures"] = {"want": {**asked, "of": "P2.c1", "least": 2.75}, "high": 2.8}
    after["notes"][1]["figures"] = {"want": {**asked, "of": "P2.c1", "least": 2.75}, "high": 2.0}  # the cover fell more than the cable: no offer
    words = table.wants_moved_words({**before, "_lengths": {"P1.c1": 3.099, "P2.c1": 2.8}}, {**after, "_lengths": {"P1.c1": 3.01, "P2.c1": 2.71}, "_want_notes": {"covP1": "the hedge face"}}, "F")
    assert words[2] == "    P1.c1 is 0.09 m shorter than it was (3.10 m long, now 3.01 m), and the cover as a share of it did not fall: it was 100%, it is 100%. covP1 asks 3.05 m of it.", words[2]
    assert words[3].startswith("  covP2 ") and not any("P2.c1 is" in w for w in words)
    assert not any("python -m bower.table want" in w for w in words)
    after["notes"][1]["figures"]["high"] = 2.41
    words = table.wants_moved_words({**before, "_lengths": {"P1.c1": 3.099, "P2.c1": 2.8}}, {**after, "_lengths": {"P1.c1": 3.01, "P2.c1": 2.41}}, "F")
    said = next(w for w in words if "P2.c1 is" in w)
    assert said == "    P2.c1 is 0.39 m shorter than it was (2.80 m long, now 2.41 m), and the cover as a share of it did not fall: it was 100%, it is 100%. covP2 asks 2.75 m of it." and not any("python -m bower.table want" in w for w in words), said
    # a want whose voice has not answered for this state is judged once it has: not yet known, never flipped and flipped back within one move
    waiting = {**after, "notes": after["notes"] + [{"check": "voice.plants", "about": [], "says": "unknown", "text": "still working", "voice": "plants", "unanswered": "waiting", "left_out": 3, "left_out_checks": ["plants.cover"]}]}
    words = table.wants_moved_words(before, waiting, "F")
    assert not any("covP1" in w and "no longer hold" in w for w in words) and words[-1].startswith("Not yet known, until the check that feeds it has finished for the design as it stands: covP1"), words


def test_costs_fold_into_rows_to_accept_from_and_no_heading_carries_a_command():
    def note(check, about, says, text, *commands, **more):
        return {**N.note(check, about, says, text, moves=[{"do": "x", "command": c, "words": f"Do {c.split()[-1]}. More."} for c in commands]), **more}
    notes = [note("make.travel", [f"MT.{k}"], "costs", f"MT.{k} is made on site.", short="a meeting made on site") for k in range(1, 23)]
    notes += [note("make.travel", ["facade"], "costs", "1 of its pieces fits no lorry. More."),
              note("grown.hides", ["house"], "unknown", "No grown run for this folder, so nothing says what it hides."),
              note("making.send", ["B2a"], "unknown", "B2a.bound: what to cut for it is not stated.", "python -m bower.table join F B2a.bound --with=M12 --count=2", waits_on="designer"),  # carries a move: never "no move"
              note("making.send", ["B2b"], "unknown", "B2b.bound: what to cut for it is not stated.", waits_on="designer"),  # carries none: the tool's own gap
              note("making.send", ["R1"], "unknown", "R1: its diameter is not stated.", "python -m bower.table route F R1 --diameter=<mm>", waits_on="designer")]  # a blank only the designer can fill
    found = {"checks": [], "notes": notes}
    found["offers"] = table._numbered(notes)
    for n in notes:
        n.update({"accept_n": k for k, m in enumerate([m for m in notes if m["says"] == "costs"], 1) if m is n})
    groups = table.stops(found)
    assert [x["about"] for x in groups["designer_no_move"]] == [["B2b"]] and ["B2a"] in [x["about"] for x in groups["designer"]], groups
    unnumbered = {**found, "offers": []}  # numbered or not, a note that carries a move is not filed as having none
    assert [x["about"] for x in table.stops(unnumbered)["designer_no_move"]] == [["B2b"]]
    assert [x["about"] for x in groups["designer_blank"]] == [["R1"]] and table.headline(found)["yours_blank"] == 1, groups["designer_blank"]
    assert "      python -m bower.table route F R1 --diameter=<mm>" in table.stops_words(found, "F").splitlines()
    rows = table.cost_rows(groups)
    assert rows, groups["costs"]
    assert rows[0]["line"] == "accept 1 to 22: 22: a meeting made on site (MT.1, MT.2 and 20 more)  [make.travel]" and rows[0]["accept"] == list(range(1, 23)), rows[0]
    assert rows[1]["accept"] == [23] and rows[1]["line"] == "accept 23: facade: 1 of its pieces fits no lorry.  [make.travel]", rows[1]
    now = table.now_fields(found, "F")
    assert now["cost_rows"] == rows and now["more_cost_rows"] == 0, now
    words = table.stops_words(found, "F")
    assert "  accept 1 to 22: 22: a meeting made on site (MT.1, MT.2 and 20 more)  [make.travel]" in words.splitlines(), words
    headings = [w for w in words.splitlines() if w and not w.startswith(" ")]
    assert headings and not any("python -m" in w for w in headings), headings  # a command only on its own line
    assert all(w.strip().startswith("python -m bower.table ") for w in words.splitlines() if "python -m" in w), words


def test_a_cure_that_would_break_a_want_is_a_decision_of_yours_read_off_its_field():
    restring = "python -m bower.table restring F P1.c1 --from=0.3"
    n = {**N.note("making.send", ["P1.c1"], "no", "P1.c1's fixings are too near P1's ends.", moves=[{"do": "x", "command": restring, "words": "Restring P1.c1 from 0.3 m: it breaks covP1."}]),
         "decision": {"between": ["P1.c1", "covP1"], "want": "covP1", "least_m": 3.05, "would_m": 3.01}}
    plain = N.note("making.send", ["P2.c1"], "no", "P2.c1's fixings are too near P2's ends.", moves=[{"do": "x", "command": restring.replace("P1", "P2"), "words": "Restring P2.c1."}])
    found = {"checks": [], "notes": [n, plain]}
    found["offers"] = table._numbered(found["notes"])
    groups = table.stops(found)
    assert [x["about"] for x in groups["designer_decision"]] == [["P1.c1"]] and [x["about"] for x in groups["designer"]] == [["P2.c1"]], groups
    assert groups["designer_decision"][0]["n"], "its one offer keeps its number"
    told = table.headline(found)
    assert told["yours"] == 2 and told["yours_decision"] == 1 and "1 a decision between two things asked for" in told["line"], told["line"]
    words = table.stops_words(found, "F").splitlines()
    assert "Yours, a decision between two things asked for (1):" in words and "    A decision: P1.c1 as it asks, or covP1 keeps its 3.05 m: 3.01 m would be left." in words, words
    assert not any("no move the table can make" in w for w in words), words


def test_offers_where_nothing_is_open_fold_one_row_a_thing_and_say_why_once():
    plant = "python -m bower.table plant F P{k} {kind} --bed=bed1 --climbs=T1.c1"
    fine = N.note("plants.cover", ["T1.c1"], "fine", "T1.c1: 2.8 m of its 5.2 m is on no plant's route. More.",
                  moves=[{"do": "plant", "command": plant.format(k=k, kind=kind), "words": f"Plant {kind} in bed1. Long words."} for k, kind in ((1, "a"), (2, "b"), (3, "c"))])
    found = {"checks": [], "notes": [fine]}
    found["offers"] = table._numbered(found["notes"])
    assert len(found["offers"]) == 3
    short = table.stops_words(found, "F").splitlines()
    assert "  T1.c1: 3 moves, numbered 1 to 3: T1.c1: 2.8 m of its 5.2 m is on no plant's route.  [plants.cover] (--all says each)" in short, short
    assert sum("on no plant's route" in w for w in short) == 1 and not any("Plant a" in w for w in short), short  # why once, the moves' words only with --all
    every = table.stops_words(found, "F", everything=True).splitlines()
    assert [w for w in every if w.startswith("    could [")] == ["    could [1]: Plant a in bed1.", "    could [2]: Plant b in bed1.", "    could [3]: Plant c in bed1."], every


def test_a_fact_the_sorting_reads_off_words_is_counted_and_one_given_as_a_field_never_is():
    by_field = [{**N.note("making.send", ["B1"], "unknown", "The book has no figure for drill.longest_mm."), "missing": ["drill.longest_mm"], "kind": "drilled"},
                {**N.note("plants.cover", ["p1"], "unknown", "How far it reaches is not known."), "missing": ["mechanics.reach_mm"], "kind": "reach"},
                {**N.note("wants.held", ["cov", "S1"], "unknown", "cov: not shown, waiting for the plants voice."), "waits_for_check": "plants", "figures": {"from": "plants.cover"}, "missing": []}]
    by_words = [{**N.note("making.send", ["B2"], "unknown", "The book has no figure for drill.longest_mm."), "kind": "drilled"},
                {**N.note("plants.cover", ["p2"], "unknown", "How far it reaches is not known."), "kind": "reach"}]
    assert table.stops({"checks": [], "notes": by_field})["by_words"] == []  # each fact read off a field: nothing counted
    counted = table.stops({"checks": [], "notes": by_words})["by_words"]
    assert counted and {(x["check"], x["learnt"]) for x in counted} == {("making.send", "waits_on:maker"), ("making.send", "missing"), ("plants.cover", "waits_on:library"), ("plants.cover", "missing")}, counted
    said = table.how_sorted_words({"checks": [], "notes": by_words})
    assert "making.send  missing" in said and "by_words" not in table.stops_words({"checks": [], "notes": by_words}), said


def test_every_offer_number_a_look_prints_has_its_words_in_the_same_text():
    def note(check, about, says, text, *commands, **more):
        return {**N.note(check, about, says, text, moves=[{"do": "x", "command": c, "words": f"Do {c.split()[-1]}. More."} for c in commands]), **more}
    widen = "python -m bower.table reshape F B4c --section=120x100"
    notes = [note("wants.held", ["hold", "T3.start.foot"], "no", "hold (hold-down of T3.start.foot): not held.", widen),
             note("standing.wind", ["B4c"], "unknown", "Bent to 18% of the strength bare.", widen),  # the same offer on a second row
             note("making.send", ["MT.2"], "costs", "MT.2: the curve leaves its slot loose.", "python -m bower.table join F MT.2 --fit=curve", short="a curve leaves its slot loose"),
             note("making.send", ["MT.3"], "costs", "MT.3: the curve leaves its slot loose.", "python -m bower.table join F MT.3 --fit=curve", short="a curve leaves its slot loose")]
    found = {"checks": [], "notes": notes}
    found["offers"] = table._numbered(notes)
    for everything in (False, True):
        words = table.stops_words(found, "F", everything=everything)
        named = sorted({int(k) for k in re.findall(r"\[(\d+)\]", words)})
        assert named, words  # the list is not empty
        for k in named:
            assert f"could [{k}]: " in words or f"could [{k}]{table.UNJUDGED_SAID}: " in words, (k, words)
        assert words.count(f"could [{named[0]}], as above") == (1 if "[no] hold" in words and "[unknown] B4c" in words else 0), words  # said once, then "as above"


def test_a_tie_holds_a_line_to_a_block_and_is_kept_through_every_move():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.block(working, "WALL", "4,0", "10x0.3", 3.0, turned=90.0)  # a wall along y, its face at x = 3.85
        lines = _lines(working)
        station = structure.as_filed(lines["P.1"]).path.station_at(2.4).point
        _refused(lambda: table.tie(working, "T1", "P.9", 2.4, "WALL"), "'P.9' is not a line")
        _refused(lambda: table.tie(working, "T1", "P.1", 2.4, "HOUSE"), "'HOUSE' is not a block", "WALL")
        _refused(lambda: table.tie(working, "T1", "P.1", 99.0, "WALL"), "99.0 m is not along P.1")
        _refused(lambda: table.tie(working, "T1", "P.1", 2.4, "WALL", at="0,0,1"), "off WALL's faces")
        made = table.tie(working, "T1", "P.1", 2.4, "WALL", why="the wind")
        assert "T1" in made and len(made) == 2, made  # and its copy on Q.1
        s = table.read(working)
        t1 = next(t for t in s.ties if t["id"] == "T1")
        assert t1["to"] == "WALL" and t1["holds"] == "pin" and abs(t1["point"][0] - 3.85) < 1e-6 and abs(t1["point"][1] - station[1]) < 1e-4 and abs(t1["point"][2] - station[2]) < 1e-4, t1
        far = 3.85 - station[0]
        said = table.did_words(table.journal(working)[-1])
        assert said.startswith(f"T1: P.1 at 2.40 m held to WALL, {far:.2f} m away, as a pin (the wind)"), said
        copy_id = next(i for i in made if i != "T1")
        assert next(t for t in s.ties if t["id"] == copy_id)["line"] == "Q.1"
        listed = table.parts_in_words(table.parts(working))
        assert f"T1  P.1 at 2.40 m to WALL, {far:.2f} m long, as a pin; why: the wind" in listed, listed
        assert structure.faults(s) == []
        # a move keeps it; back takes it away; the file carries it
        was = structure.as_filed(lines["P.1"]).path.length
        table.nudge(working, "P.1", -1, (0.0, 0.0, 0.3))  # a longer curve, as a reshape would draw it
        longer = _lines(working)["P.1"].path
        now = structure.as_filed(_lines(working)["P.1"]).path.length
        table.back(working)
        things, _ = table._kept_along(table.read(working), {"P.1": longer})  # what a reshape carries: the tie's station keeps its share of the length
        assert abs(things["T1"][1]["at_m"] - round(2.4 * now / was, 4)) < 1e-4 and things["T1"][1]["point"] == t1["point"], (was, now, things.get("T1"))
        _refused(lambda: table.unblock(working, "WALL"), "ties to it: T1")
        _refused(lambda: table.remove(working, "P.9"), "is not a line")
        assert "ties holding it to a block: T1" in _refused(lambda: table.remove(working, "P.1"), "cannot be removed")
        table.untie(working, "T1")
        assert table.read(working).ties == []
        table.back(working)
        assert {t["id"] for t in table.read(working).ties} == {"T1", copy_id}
        table.tie(working, "T2", "P.2", 1.0, "WALL", at=f"3.85,{station[1]:.4f},1.0", holds="stiff")
        assert next(t for t in table.read(working).ties if t["id"] == "T2")["holds"] == "stiff"
        table.unblock(working, "WALL", take_with=True)
        assert table.read(working).ties == [] and table.read(working).blocks == []
        x = {"id": "T9", "line": "P.1", "at_m": 1.0, "to": "nowhere", "point": [0, 0], "holds": "glued", "colour": "red"}
        faults = structure.tie_faults(x, {m.id: structure.as_filed(m) for m in table.read(working).lines}, set())
        assert len(faults) == 4 and "not a block" in faults[0] and "x, y, z" in faults[1] and "holds is one of" in faults[2] and "'colour'" in faults[3], faults


def test_a_timber_run_on_at_either_end_leaves_everything_stated_along_it_where_it_was():
    def placed(folder):
        """Where every stated thing is in space: each cable's points, each meeting's, tie's and sensor's station."""
        s = table.read(folder)
        lines = {m.id: structure.as_filed(m) for m in s.lines}
        out = {}
        for c in s.cables:
            out[c["id"]] = structure.cable_points(s, c, 0.05)
        for m in s.meetings:
            out[m["id"]] = [lines[e["line"]].path.station_at(e["at_m"]).point for e in m["joins"]]
        for t in s.ties:
            out[t["id"]] = [lines[t["line"]].path.station_at(t["at_m"]).point, tuple(t["point"])]
        for x in s.sensors:
            out[x["id"]] = [lines[x["on"]].path.station_at(x["at_m"]).point]
        return out

    def same(a, b):
        assert set(a) == set(b), (set(a), set(b))
        for k in a:
            assert len(a[k]) == len(b[k]) and max(math.dist(p, q) for p, q in zip(a[k], b[k])) < 1e-4, (k, max(math.dist(p, q) for p, q in zip(a[k], b[k])))

    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.string(working, "P.1", side="depth+", from_m=0.5)  # to its end: it must not grow with the timber
        table.span(working, "P.1", 2.0, "P.2", 1.5, cable_id="SP", diameter_mm=5.0)
        table.sense(working, "SN.1", "P.1", at_m=1.0, reads="movement")
        table.block(working, "WALL", "4,0", "10x0.3", 3.0, turned=90.0)
        table.tie(working, "T1", "P.1", 2.4, "WALL")
        before, files = placed(working), _files(working)
        length = structure.as_filed(_lines(working)["P.1"]).path.length
        old = structure.as_filed(_lines(working)["P.1"]).path  # a curved line (the posts bend)
        table.extend(working, "P.1", start_m=0.32)
        said = table.did_words(table.journal(working)[-1])
        assert said.startswith(f"P.1 runs on 320 mm at its start, straight on along the way its end points, now {length + 0.32:.2f} m; the timber that was there keeps its curve (no point of it moves more than 0.") and "keep their place (" in said and "SP" in said and "T1" in said, said
        assert abs(structure.as_filed(_lines(working)["P.1"]).path.length - (length + 0.32)) < 1e-6
        now = structure.as_filed(_lines(working)["P.1"]).path
        assert max(math.dist(  # no point of what was there moves more than 1 mm: each is 0.32 m further along than it was
old.station_at(old.length * k / 60).point, now.station_at(old.length * k / 60 + 0.32).point) for k in range(61)) < 0.001
        same(before, placed(working))
        table.back(working)
        assert _files(working) == files  # back takes it back to the byte
        table.extend(working, "P.1", end_m=0.2)
        same(before, placed(working))
        table.back(working)
        # cut back: what would fall off is named, and taken only with --with
        _refused(lambda: table.extend(working, "P.1", end_m=-(length - 2.2)), "would leave off the piece", "T1")
        table.extend(working, "P.1", end_m=-(length - 2.2), take_with=True)
        assert "T1" not in {t["id"] for t in table.read(working).ties}
        table.back(working)
        assert _files(working) == files
        # through try, the folder untouched
        said = table.try_moves(working, ["extend P.1 --start=0.3"], wait_s=0.0, book=a_book())
        assert "P.1 runs on 300 mm at its start" in said and _files(working) == files, said
        _refused(lambda: table.extend(working, "P.1"), "--start=<m> or --end=<m>")


def test_stops_groups_notes_by_their_short_name_and_counts_an_echo_once():
    def note(check, about, text, short=None, *commands, **more):
        n = N.note(check, about, "no", text, moves=[{"do": "x", "command": c, "words": f"Move {c.split()[-1]}. More."} for c in commands])
        return {**n, **({"short": short} if short else {}), **more}
    hole = "a hole too near a timber's end"
    notes = [note("making.send", [c], f"{c}: the hole is 0 mm from its end. More.", hole, f"python -m bower.table restring F {c} --from=0.044") for c in ("B2.c1", "B3.c1", "P1.c1", "P2.c1")]
    notes += [note("making.send", ["S9"], "S9: the hole is 2 mm from a notch.", "a hole too near a notch"),
              note("timber.meet", ["MT.1"], "MT.1 is stated bound, but they are apart."),
              note("making.send", ["MT.1"], "MT.1: no room for the bolt.", "no room for a bolt", echo_of="timber.meet"),  # the meetings check owns it, and says it: not counted
              note("making.send", ["MT.9"], "MT.9: no room for the bolt.", "no room for a bolt", echo_of="timber.meet")]  # its owner says nothing of MT.9: it counts as itself
    found = {"checks": [], "notes": notes}
    found["offers"] = table._numbered(notes)
    words = table.stops_words(found, "F").splitlines()
    assert words[0] == "Yours: 4 (4 with a move, 0 with none). Not sorted: 3.", words[0]  # the echo of MT.1 is not counted
    assert "  4: a hole too near a timber's end (B2.c1, B3.c1 and 2 more)  [making.send]" in words, words
    assert words[words.index("  4: a hole too near a timber's end (B2.c1, B3.c1 and 2 more)  [making.send]") + 1] in ("    could [1]: Move --from=0.044.", "    could [1]: B2.c1: Move --from=0.044.")  # what it acts on, where its words do not say
    assert sum(1 for w in words if w.startswith("    could [")) == 4
    assert "  [no] S9: S9: the hole is 2 mm from a notch.  [making.send]" in words  # one of its kind: as today
    assert words[-1] == "1 note repeats one above and is not counted (making.send of timber.meet).", words[-1]
    assert any("MT.9: no room for the bolt." in w for w in words) and not any("MT.1: no room" in w for w in words)
    every = table.stops_words(found, "F", everything=True).splitlines()
    assert sum(1 for w in every if "the hole is 0 mm from its end" in w) == 4  # --all prints each in full


def test_a_branch_is_put_through_the_meetings_check_before_it_is_written():
    import test_table

    with tempfile.TemporaryDirectory() as tmp:
        working = test_table._started(tmp)
        table.branch(working, "B1", "P.1@2.0", (0.5, -1.0, 2.6), book=a_book())
        before = _files(working)
        # the same fork again sits on B1 on every face and station near, as both go to the same point: refused, the nearest offered, nothing written
        said = _refused(lambda: table.branch(working, "B2", "P.1@2.0", (0.5, -1.0, 2.6), book=a_book()), "B2 would cut into B1 by", "no other face, nor any station within 0.3 m, is clear", "The nearest: python -m bower.table branch")
        assert _files(working) == before, said
        # asked where B1 already is, it is drawn on the first face and station near that is clear, and says which and why
        table.branch(working, "B2", "P.1@2.0", (0.9, -1.4, 3.1), book=a_book())
        words = table.journal(working)[-1]["words"]
        assert "it was asked on P.1's width+ face at 2 m, where it would cut into B1 by" in words and "the first place near that is clear" in words, words
        s = table.read(working)
        for made in [m for m in s.lines if m.id in ("B2", "Q.B2")]:  # it and its copy in the mirrored module cut into nothing
            assert table._branch_clashes(s, structure.as_filed(made), "P.1") == [], made.id


def test_parts_of_one_line_says_what_plain_parts_says_of_two_that_run_together():
    import test_table

    with tempfile.TemporaryDirectory() as tmp:
        working = test_table._started(tmp)
        table.branch(working, "B1", "P.1@2.0", (1.2, -1.0, 2.6), book=a_book())
        plain = next(x for x in table.parts(working)["near"] if set(x["lines"]) == {"P.1", "B1"})
        one = next(x for x in table.parts(working, "P.1")["nearest"] if x["line"] == "B1")
        assert one["measured"] == "search" and abs(one["gap_m"] * 1000.0 - plain["gap_mm"]) < 0.05, (one, plain)
        mine = plain["at_m"][plain["lines"].index("P.1")]
        assert abs(one["at_m"] - mine) < 1e-6, (one, plain)


SLOW_VOICE = """import json, os, sys, time
sys.path.insert(0, {repo!r})
from bower import notes as N
folder = sys.argv[-1]
while os.path.exists(os.path.join(folder, "hold.flag")):  # held by the test: a check apart that has not finished for the folder as it stands
    time.sleep(0.05)
print(json.dumps({{"schema": "bower.voice/1", "voice": "slow", "of": N.state(folder), "checks": [{{"id": "slow.says", "asks": "Is P.1 slow?"}}], "paint": {{}},
                  "notes": [{{"check": "slow.says", "about": ["P.1"], "says": "no", "text": "P.1 is too slow.", "kind": "slow"}}]}}))
"""


def test_a_try_after_a_take_never_calls_an_old_no_new_where_its_check_has_not_finished_for_the_folder():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        registry = {"slow": {"asks": "Is P.1 slow?", "run": [sys.executable, "-c", SLOW_VOICE.format(repo=str(REPO))], "when": lambda s: True}}
        was = dict(voices.VOICES)
        voices.VOICES.clear()
        voices.VOICES.update(registry)
        try:
            found = table.look(working, a_book(), wait_s=None)
            assert [n["text"] for n in found["notes"] if n["check"] == "slow.says"] == ["P.1 is too slow."]  # the old no, before any move
            table.take_offer(working, "nudge P.2 1 0.01 0 0", book=a_book())  # the check apart has not answered for the state the take left: take's own look says so
            (working / "hold.flag").write_text("held")
            r = table._tried(working, ["nudge P.1 1 0 0 0.01"], 10.0, a_book(), ["move 1 (nudge P.1)"])  # on the copy the check answers at once; for the folder it is held
            assert r["untold"], r  # the list of noes that cannot yet be told new or old is not empty
            assert [x["check"] for x in r["untold"]] == ["slow.says"]
            words = " ".join(r["cannot"] + r["guard"] + [r["cures"]])
            assert "Cannot yet tell whether [no] P.1 (slow.says) is new: the check of is P.1 slow has not finished for the design as it stands." in words, words
            assert "where none did before" not in words and r["cures"] == "No new no." and "would keep it" in " ".join(r["guard"]), words
            assert r["waited"] and "For the design as it stands, not finished (the wait ended after 10 s): the check of is P.1 slow." in r["waited"][0], r["waited"]
        finally:
            voices.VOICES.clear()
            voices.VOICES.update(was)
            (working / "hold.flag").unlink(missing_ok=True)
            for _ in range(600):  # the check apart let go: its process ends before the folder goes (counted, not timed)
                if not voices.asking(working, "slow", N.state(working)):
                    break
                time.sleep(0.05)


def test_a_try_says_what_happens_to_each_note_an_offer_hangs_on_whatever_it_says():
    want = {"check": "wants.held", "about": ["hold", "T3.start.foot"], "says": "unknown", "text": "hold (hold-down of T3.start.foot, at most 5.000 kN): not known.",
            "figures": {"want": {"what": "hold-down", "of": "T3.start.foot", "least": None, "most": 5}, "low": 3.0, "high": 8.8}}
    settled = dict(want, says="fine", text="hold (hold-down of T3.start.foot, at most 5.000 kN): held.", figures=dict(want["figures"], low=3.0, high=4.1))
    answered = {"wants.held", "standing.wind", "make.trip"}
    assert table._hung_words(want, [settled], answered) == "[unknown] hold, T3.start.foot (wants.held): it becomes fine: hold (hold-down of T3.start.foot, at most 5.000 kN): held"  # an unknown it settles
    worse = dict(want, figures=dict(want["figures"], high=9.6))
    assert table._hung_words(want, [worse], answered) == "[unknown] hold, T3.start.foot (wants.held): it stays unknown, and its figure moves 8.8 to 9.6 (at most 5): worse"
    row = {"of": "T3", "what": "bending in the wind as a sheet", "limit": 1.0, "worse": "higher", "unit": "share"}
    wind = {"check": "standing.wind", "about": ["structure"], "says": "unknown", "text": "Bent to 18% of the strength bare and 123% as a sheet.", "figures": {"weighed": [dict(row, value=1.23)]}}
    windier = dict(wind, text="Bent to 18% of the strength bare and 152% as a sheet.", figures={"weighed": [dict(row, value=1.52)]})
    assert table._hung_words(wind, [windier], answered) == "[unknown] structure (standing.wind): it stays unknown, and T3's bending in the wind as a sheet: 123% to 152% of its strength: worse, still past it"  # one it makes worse
    calmer = dict(wind, text="Bent to 18% of the strength bare and 90% as a sheet.", figures={"weighed": [dict(row, value=0.9)]})
    assert table._hung_words(wind, [calmer], answered).endswith("123% to 90% of its strength: better, now within it")
    assert table._figure_moves({"figures": {"bare": {"share_of_strength": 0.2}}}, {"figures": {"bare": {"share_of_strength": 0.4}}}) == []  # a check that weighs nothing: never guessed at
    cost = {"check": "make.trip", "about": ["P.1"], "says": "costs", "text": "It needs a van.", "figures": {"long_m": 3.1}}
    assert table._hung_words(cost, [], answered) == "[costs] P.1 (make.trip): it goes"  # one hung on a cost
    assert table._hung_words(cost, [dict(cost)], answered) == "[costs] P.1 (make.trip): it stays as it was"
    assert table._hung_words(cost, [], {"wants.held"}) == "[costs] P.1 (make.trip): cannot yet tell: its check has not finished on the copy"
    longer = dict(cost, text="It needs a lorry.", figures={"long_m": 4.0})
    assert table._hung_words(cost, [longer], answered) == "[costs] P.1 (make.trip): it stays costs: now: It needs a lorry"  # a figure with no plain name never appears as a number
    named = {"long_m": {"words": "its longest piece", "unit": "m", "worse": "higher", "limit": 3.5}}
    assert table._hung_words(dict(cost, figures_said=named), [dict(longer, figures_said=named)], answered) == "[costs] P.1 (make.trip): it stays costs, and its longest piece: 3.1 to 4 m: worse, now past 3.5 m"
    assert table._weighed({"want": {"what": "largest-piece", "of": "structure", "most": 9}, "low": 9.52, "high": 9.52}) == {"largest-piece of structure (a want)": 9.52}  # a want's figure is weighed: never "none moved" beside a want that holds after
    assert table._weighed({"pieces": [{"box_m": [8.6, 1.5, 4.4]}, {"box_m": [3.0, 1.0, 1.0]}]}) == {"largest piece as it travels, m long": 8.6}
    with tempfile.TemporaryDirectory() as tmp:  # a form refused: the refusal, and nothing above or below it
        working = _posts(tmp)
        said = table.try_moves(working, ["nudge NOPE 1 0 0 0"], wait_s=0.0, book=a_book())
        assert len(said.splitlines()) == 1 and "was refused" in said and "No new no" not in said and "cures" not in said, said


def test_a_want_by_a_phase_is_taken_at_the_command_line_and_who_made_it_too():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        code, said = run("phase", str(working), "y3", "3", "Year 3", "--wait=0")
        assert code == 0, said
        code, said = run("want", str(working), "W.c", "cover", "P.1", "--least=60%", "--by=y3", "--by=agent", "--wait=0")  # the want's year, and who made it
        assert code == 0, said
        assert next(w for w in table.read(working).wants if w.get("id") == "W.c").get("by") == "y3" and table.journal(working)[-1]["by"] == "agent"
        code, said = run("phase", str(working), "hand", "4", "Year 4", "--wait=0")
        assert code != 0 and "a phase cannot be called hand or agent" in said, said


def test_a_want_broken_because_its_cable_got_shorter_is_said_as_a_fact_and_no_want_command_is_printed():
    asked = {"what": "cover", "of": "P.1", "least": 1.2, "most": 2.0, "by": "y3"}
    def found(says, high, length):
        return {"notes": [N.note(table.WANTS_CHECK, ["W.c"], says, f"W.c (cover of P.1): {says}.", figures={"want": asked, "high": high})], "_lengths": {"P.1": length}, "_want_notes": {"W.c": "my own words"}}
    lines = table.wants_moved_words(found("fine", 1.5, 3.0), found("no", 1.5, 2.9), folder="F")  # P.1 0.1 m shorter, its cover as a share no less
    assert "    P.1 is 0.10 m shorter than it was (3.00 m long, now 2.90 m), and the cover as a share of it did not fall: it was 50%, it is 52%. W.c asks 1.2 m of it." in lines, lines
    assert not any("bower.table want" in line or "restate" in line for line in lines), lines  # nothing offers changing a want
    assert "python -m bower.table want " not in table.__doc__.replace("    python -m bower.table want <working folder>", "")  # the usage line is the only want command the table holds


def test_forms_a_designer_guessed_are_taken_as_the_tool_prints_them():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        found = table.look(working, a_book(), registry={})
        cost = N.note("make.trip", ["P.1"], "costs", "As stated, it travels as 2 pieces; the largest is 3.10 m long and needs a van. Nothing else is said.", figures={"largest_m": 3.1}) | {"short": "a long piece to carry"}
        bare = N.note("make.trip", ["P.2"], "unknown", "Nothing says how P.2 travels.")
        N.write(working, found["checks"], [cost, bare], found["paint"], 0.0)
        kept = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        kept["notes"][0]["accept_n"] = 1
        (working / N.NOTES_FILE).write_text(json.dumps(kept), encoding="utf-8")
        table.accept(working, 1, why="a van is at hand")
        said = table.did_words(table.journal(working)[-1])
        assert "As stated, it travels as 2 pieces; the largest is 3.10 m long and needs a van." in said and "Nothing else" not in said, said  # what was accepted, in the note's own first sentence
        assert "Accepted the cost of P.1 (a long piece to carry): As stated" in said and "--note=" not in said and said.endswith(f"To take the yes back: python -m bower.table unaccept {working} 1."), said  # the thing in its own short words, its first sentence, the way back by number
        table.unaccept(working, note="make.trip:costs:P.1")  # as it is printed: [costs] P.1: ... [make.trip]
        assert table.accepted_of(working) == []
        table.accept(working, note="make.trip:cost:P.1")
        table.unaccept(working, note="make.trip:a_long_piece_to_carry:P.1")  # and by its own kind
        assert table.accepted_of(working) == []
        _refused(lambda: table.unaccept(working, note="make.trip:costs:P.9"), "no cost has been accepted here")
        table.accept(working, note="make.trip:costs:P.1")
        _refused(lambda: table.unaccept(working, note="make.trip:fine:P.1"), "there are --note=make.trip:a_long_piece_to_carry:P.1")
        more = table.in_words(N.read(working), more=True, folder=working)
        assert "Its figures: largest m 3.1." in more and "Its check gives no evidence for it beyond these words." in more, more  # --more gives evidence for every note, or says it has none
    assert table._command_args("F", table._whole_command("F", "tie TY21 T3@1.0 --to=house --why=the foot; it holds"))[-1] == "--why=the foot; it holds"  # words, not a second command
    assert table._command_args("F", table._whole_command("F", "join B2b.bound --note=lashed on site --made=site"))[-2:] == ["--note=lashed on site", "--made=site"]
    _refused(lambda: table._options(["--why=a", "word"], {"why": "why"}), "words with spaces go in quotes")
    assert table._nudged_words({"anchor": 1, "of": 3, "by_m": [0.12, 0.0, -0.03]}) == " (its anchor 2 of 3, 0.12 m towards +X and 0.03 m down)"
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.nudge(working, "P.1", -1, (0.0, 0.2, 0.0))
        assert table.did_words(table.journal(working)[-1]).startswith("Moved P.1 (its end, 0.20 m towards +Y)"), table.did_words(table.journal(working)[-1])


def test_a_block_nothing_may_be_fixed_to_refuses_a_tie_and_says_so_in_parts():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.block(working, "WALL", "4,0", "10x0.3", 3.0, turned=90.0, fixing="none", note="the neighbour's")
        table.block(working, "HOUSE", "-4,0", "10x0.3", 3.0, turned=90.0)
        assert next(b for b in table.read(working).blocks if b["id"] == "WALL")["fixing"] == "none"
        assert "nothing of ours to be fixed to it" in table.did_words(table.journal(working)[-2])
        _refused(lambda: table.tie(working, "T1", "P.1", 2.4, "WALL"), "Nothing of ours may be fixed to WALL: it was stated so", "may be fixed to are HOUSE")
        assert "WALL  10 by 0.3 m at (4, 0), turned 90 deg, from 0 to 3 m up; nothing of ours may be fixed to it" in table.parts_in_words(table.parts(working))
        assert next(b for b in table.parts(working)["blocks"] if b["id"] == "WALL")["fixing"] == "none"  # the field, as the page reads it
        table.block(working, "WALL", "4,0", "10x0.3", 3.0)  # given again without it: kept
        assert next(b for b in table.read(working).blocks if b["id"] == "WALL")["fixing"] == "none"
        assert not [n for n in table.look(working, None, registry={})["notes"] if "'fixing'" in n["text"]]  # read, never "a key this table does not read"
        table.tie(working, "T2", "P.1", 2.4, "HOUSE")
        _refused(lambda: table.block(working, "HOUSE", "-4,0", "10x0.3", 3.0, fixing="none"), "while ties are fixed to it: T2")
        _refused(lambda: table.block(working, "WALL", "4,0", "10x0.3", 3.0, fixing="glued"), "fixing is 'none'")
        code, said = run("block", str(working), "WALL", "--at=4,0", "--size=10x0.3", "--height=3", "--fixing=-", "--wait=0")
        assert code == 0 and "fixing" not in next(b for b in table.read(working).blocks if b["id"] == "WALL"), said
        table.tie(working, "T1", "P.1", 2.0, "WALL")
        assert structure._block_faults({"id": "B", "at": [0, 0], "size": [1, 1], "height_m": 2, "fixing": "none"}) == []


def test_a_take_of_two_moves_making_the_same_new_id_is_refused_whole_naming_both():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.look(working, a_book(), registry={})
        before, rows = _files(working), len(table.journal(working))
        two = [f"python -m bower.table plant {working} n1 a-vine P.bed P.1 --only --unknown-kind", f"python -m bower.table plant {working} n1 a-vine Q.bed Q.1 --only --unknown-kind"]
        _refused(lambda: table.take_offer(working, two, keep=True, book=a_book()), "would both make a plant called n1, so the second would change the first. Take one, or give the second its own id")
        _refused(lambda: table.take_offers(working, two, keep=True, book=a_book()), "would both make a plant called n1")
        _refused(lambda: table.take_offers(working, ["bed B9 --at=1,1 --radius=0.3", "bed B9 --at=2,2 --radius=0.3"], keep=True, book=a_book()), "would both make a bed called B9")
        assert _files(working) == before and len(table.journal(working)) == rows  # nothing made
        table.take_offers(working, [two[0], two[1].replace(" n1 ", " n2 ")], keep=True, book=a_book())  # its own id: both made
        assert {"n1", "n2"} <= {p["id"] for p in table.read(working).plants}
        _refused(lambda: table.take_offer(working, [two[0].replace("P.1", "P.2"), two[0]], keep=True, book=a_book()), "would both change n1 (a plant already there), so the second would undo what the first did")
        assert table._new_id_of(["string", "F", "P.1", "--id=c9"], set()) == ("c9", "a cable") and table._new_id_of(["reshape", "F", "P.1"], set()) is None


def test_what_a_growth_run_changed_is_hung_on_the_run_never_on_the_last_move():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        table.phase(working, "y5", 5, "Year 5")
        rows = len(table.journal(working))
        table._grown_kept(working)  # as grow keeps it once a run has finished
        kept = json.loads((working / table.GROWN_FILE).read_text(encoding="utf-8"))
        assert kept["rows"] == rows and isinstance(kept["wants_before"], dict), kept
        kept.update({"at": "2026-12-11T00:20:00+00:00", "wants_before": {"W.s": "unknown"}})
        (working / table.GROWN_FILE).write_text(json.dumps(kept), encoding="utf-8")
        found = {"notes": [N.note(table.WANTS_CHECK, ["W.s"], "no", "W.s (shade of P.bed, at least 60% by y5): no, 11%. More words.")]}
        said = table._late_broken_wants(working, found)
        assert said == ["Since the growth run of 11 December 2026 at 00:20 (UTC), W.s no longer holds: W.s (shade of P.bed, at least 60% by y5): no, 11%. Before the run, it was not yet known. The run changed nothing in the design: this is what it grew on it."], said
        assert not any("last change" in x or "back" in x for x in said)
        table.phase(working, "y6", 6, "Year 6")  # a change after the run: the run is no longer what came last
        assert not any("growth run" in x for x in table._late_broken_wants(working, found))


def test_two_timbers_stated_to_pass_on_purpose_are_kept_apart_from_the_meetings_copied_and_carried():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        made = table.pass_(working, "X1", [{"line": "P.1", "at_m": 1.0}, {"line": "P.2", "at_m": 0.8}], why="they cross by design")
        s = table.read(working)
        assert "X1" in made and s.meetings == [] and next(p for p in s.passes if p["id"] == "X1")["joins"] == [{"line": "P.1", "at_m": 1.0}, {"line": "P.2", "at_m": 0.8}]
        copy_id = next(i for i in made if i != "X1")  # on each copy of the module, as a meeting is
        assert {e["line"] for e in next(p for p in s.passes if p["id"] == copy_id)["joins"]} == {"Q.1", "Q.2"}
        said = table.did_words(table.journal(working)[-1])
        assert said.startswith("X1: P.1 at 1.00 m and P.2 at 0.80 m pass each other on purpose, not joined (why: they cross by design)"), said
        assert "Passing on purpose, not joined" in table.parts_in_words(table.parts(working)) and table.parts(working)["passes"]
        raw = json.loads((working / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        assert [p["id"] for p in raw["passes"]] and "meetings" not in raw  # written as its own field, never a meeting
        _refused(lambda: table.pass_(working, "X2", [{"line": "P.9", "at_m": 1.0}, {"line": "P.2", "at_m": 0.8}]), "'P.9', which is not a line")
        _refused(lambda: table.pass_(working, "X2", [{"line": "P.1", "at_m": 99.0}, {"line": "P.2", "at_m": 0.8}]), "off P.1")
        table.join(working, "M1", [{"line": "P.1", "at_m": 2.0}, {"line": "P.2", "at_m": 1.5}], "bolted")
        _refused(lambda: table.pass_(working, "X3", [{"line": "P.2", "at_m": 1.55}, {"line": "P.1", "at_m": 2.05}]), "are stated to meet there, in M1")
        assert "passes stated with it: X1" in _refused(lambda: table.remove(working, "P.1"), "cannot be removed")
        table.pass_(working, "X1", [{"line": "P.1", "at_m": 1.1}, {"line": "P.2", "at_m": 0.8}])  # given again: its why kept
        assert next(p for p in table.read(working).passes if p["id"] == "X1")["why"] == "they cross by design"
        table.extend(working, "P.1", start_m=0.2)  # a timber run on at its start: the pass keeps its place in space
        assert abs(next(p for p in table.read(working).passes if p["id"] == "X1")["joins"][0]["at_m"] - 1.3) < 1e-6
        code, said = run("unpass", str(working), "X1", "--wait=0")
        assert code == 0 and not [p for p in table.read(working).passes if p["id"] in ("X1", copy_id)], said
        code, said = run("pass", str(working), "X4", "P.1@1.0", "P.2@0.8", "--why=on purpose", "--wait=0")
        assert code == 0 and "pass each other on purpose" in said, said


def test_a_bed_given_again_is_moved_with_its_plants_and_its_copies():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        s = table.read(working)
        bed = next(b for b in s.beds if b["id"] == "P.bed")
        copies = {b["id"]: b["at_m"] for b in s.beds if b["id"] != "P.bed"}
        assert copies, s.beds  # never vacuous: the bed has a copy in another module
        table.plant(working, "P.vine", "a-vine", "P.bed", "P.1", unknown_kind=True, only=True)
        x, y = bed["at_m"][0] + 0.12, bed["at_m"][1]
        made = table.bed(working, "P.bed", f"{x},{y}", None)
        s = table.read(working)
        moved = {b["id"]: b for b in s.beds}
        assert moved["P.bed"]["at_m"][:2] == [x, y] and moved["P.bed"]["radius_m"] == bed["radius_m"], moved
        assert all(math.dist(moved[c]["at_m"], at) > 0.1 for c, at in copies.items()), (copies, moved)  # each copy moved with it, in its own module
        assert next(p for p in s.plants if p["id"] == "P.vine")["bed"] == "P.bed" and "P.bed" in made
        said = table.did_words(table.journal(working)[-1])
        assert said.startswith("Moved P.bed 0.12 m, its middle from") and "Its plants stay in it, their routes worked out again from where it now is: P.vine" in said, said
        table.bed(working, "P.bed", None, 0.5)
        assert next(b for b in table.read(working).beds if b["id"] == "P.bed")["radius_m"] == 0.5
        _refused(lambda: table.bed(working, "P.bed", f"{x},{y}", 0.5), "is there already", "--at=<x,y> to move it")
        _refused(lambda: table.bed(working, "P.new", None, None), "bed is given --at=<x,y> and --radius=<m>")
        code, said = run("bed", str(working), "P.bed", f"--at={x - 0.12},{y}", "--wait=0")
        assert code == 0 and "Moved P.bed 0.12 m" in said, said
        assert len(table.read(working).plants) == 1  # nothing unplanted on the way


def test_a_want_takes_an_opening_and_months_and_a_refused_one_prints_the_measures_not_the_whole_usage():
    with tempfile.TemporaryDirectory() as tmp:
        working = _posts(tmp)
        code, said = run("want", str(working), "side-gate", "gate", "structure", "--opening=0.9x2", "--note=everything through the side gate", "--wait=0")
        if "no measure gives 'gate'" in said:
            return  # the wants check of this checkout has no gate yet
        assert code == 0 and "an opening 0.90 m wide and 2.00 m high" in said, said
        w = next(w for w in table.read(working).wants if w["id"] == "side-gate")
        assert w["opening_m"] == {"width": 0.9, "height": 2.0} and w["least"] is None and w["most"] is None, w
        code, said = run("want", str(working), "side-gate", "gate", "structure", "--note=the gate", "--wait=0")  # given again without it: kept
        assert code == 0 and next(w for w in table.read(working).wants if w["id"] == "side-gate")["opening_m"] == {"width": 0.9, "height": 2.0}, said
        code, said = run("want", str(working), "side-gate", "gate", "structure", "--opening=wide", "--wait=0")
        assert code != 0 and "an opening is its width and height in metres" in said and "The measures:" in said, said
        code, said = run("want", str(working), "x", "whatever", "P.1", "--wait=0")
        assert code != 0 and "no measure gives 'whatever'" in said and "The measures:" in said and "python -m bower.table take" not in said and "bower/wants.py" not in said, said
        code, said = run("want", str(working))
        assert code != 0 and "The measures:" in said and "python -m bower.table draw" not in said, said
        if getattr(table.wants_module, "months_from", None) and "in-flower" in table.wants_module.WHAT:
            assert run("phase", str(working), "y3", "3", "Year 3", "--wait=0")[0] == 0
            code, said = run("want", str(working), "winter-flower", "in-flower", "structure", "--months=Dec-Feb", "--by=y3", "--wait=0")
            assert code == 0 and "in December, January and February" in said, said
            assert next(w for w in table.read(working).wants if w["id"] == "winter-flower")["months"] == [12, 1, 2]
    assert "python -m bower.table want" in table.__doc__ and "bower/wants.py" not in table.__doc__.split("python -m bower.table want ", 1)[1].split("\n", 1)[0]


if __name__ == "__main__":  # at the end, so that every test above is run
    from test_structure import run_all

    run_all(globals())
