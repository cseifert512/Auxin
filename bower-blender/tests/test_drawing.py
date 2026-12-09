"""The table: a line drawn fresh, a line taken away, where it stands, two movers at once, and a checkout with no book.

    python tests/test_drawing.py

Needs no Blender.
"""
from __future__ import annotations

import json
import math
import os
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
        made = table.draw(working, "P.3", "P.1", _bezier(first, (0.3, 0.2, 0.0)), module="P")
        assert made == ["P.3", "P.3.start.foot", "Q.3", "Q.3.start.foot", "T.3", "T.3.start.foot", "P", "Q", "T"], made
        s = table.read(working)
        assert structure.faults(s) == []  # the three posts are still copies, every foot on its end
        lines = _lines(working)
        drawn = lines["P.3"]
        assert (drawn.family, drawn.width, drawn.depth, drawn.role, drawn.parent) == (first.family, first.width, first.depth, first.role, "P")
        # drawn running the way P.1 runs, it faces as P.1 does at each anchor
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
        table.plant(working, "P.vine", "a-vine", "P.bed", "P.1,P.2")  # climbs the line itself, and another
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
        assert code == 0 and said.startswith("Drew P.3, and its copies Q.3, T.3; P.3: its depth+ face looks ") and "; put feet where ends stand on the ground (P.3.start.foot, Q.3.start.foot, T.3.start.foot)." in said.splitlines()[0], said
        code, said = run("remove", str(working), "P.3")
        assert code == 1 and "P.3 cannot be removed while things hang on it: it is in module P" in said and "Traceback" not in said, said
        code, said = run("remove", str(working), "P.3", "--with")
        assert code == 0 and said.startswith("Took away P.3, Q.3, T.3, with their feet (P.3.start.foot, Q.3.start.foot, T.3.start.foot)."), said
        assert ("went: P.1, P.3 (Where do the timbers meet" in said or " more: python -m bower.table said " in said) and said.rstrip().endswith("to take.") and "could" not in said, said  # only what changed, a line a note (past eight, counted)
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
        assert f"could [{joined['n']}]: " in words and words.splitlines()[-1] == f"{len(offers)} {many} offered: python -m bower.table take {working} <n>"
        assert table.take(working, joined["n"]) == ["MT.1"] and [m["what"] for m in table.read(working).meetings] == ["lap"]
        assert table.journal(working)[-1]["did"] == "join"
        _refused(lambda: table.take(working, joined["n"]), "the folder has changed since the look whose numbers these are", "look again")  # the notes are now stale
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
        assert table.take(working, command) == ["MT.1"]  # a command, as a note gives it, is taken without a number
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
        assert code == 0 and quiet.splitlines()[0] == "Added the phase PH.1 (first, year 2030)." and quiet.rstrip().endswith("numbered, to take.") and len(quiet.splitlines()) < 12, quiet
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


def test_several_offers_are_taken_from_one_look_and_taken_back_one_at_a_time():
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "working" / "willows"
        table.start(REPO.parent / "releases" / "crossed-willows-v1", working)
        table.plant(working, "T.oak", "quercus-robur", "bed.A", "-", stock={"diameter_mm": 40, "length_m": 3.0, "age_years": 4})  # a tree waiting for its first stem: one more offer
        table.journal(working)  # its plant is the first entry
        before = _files(working)
        found = table.look(working, a_book(), registry={})
        joins = [o["n"] for o in found["offers"] if " join " in o["command"]]
        firsts = [o["n"] for o in found["offers"] if " train " in o["command"]][:1]
        assert joins and firsts, found["offers"]
        made = table.take(working, firsts + joins[:1])
        assert [n for n, _ in made] == firsts + joins[:1] and [e["did"] for e in table.journal(working)[-2:]] != [] and len(table.journal(working)) == 3  # each journalled by itself
        table.back(working)
        assert len(table.journal(working)) == 2
        table.back(working)
        assert _files(working) == before
        found = table.look(working, a_book(), registry={})
        written = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        written["offers"].append({"n": 99, "note": 0, "command": f"python -m bower.table train {working} T.oak.S9 T.oak no.such.line"})  # an offer that will be refused
        (working / N.NOTES_FILE).write_text(json.dumps(written), encoding="utf-8")
        _refused(lambda: table.take_offers(working, [firsts[0], 99, joins[0]]), "move 99 was refused", "The rest were not made", f"Made before it: {firsts[0]}")
        assert len(table.journal(working)) == 2  # the first was made, and stays
        table.back(working)
        found = table.look(working, a_book(), registry={})
        made = table.take_offers(working, check="timber.meet")
        assert [n for n, _ in made] == joins
        _refused(lambda: table.take_offers(working, check="timber.meet"), "the folder has changed")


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
        assert climbed == ["P.ivy"] and "not planted in Q, T" in table.did_words(table.journal(working)[-1])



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
        assert time.perf_counter() - began < 1.9 and not found["voices"]["plants"]["answered"] and found["voices"]["plants"]["why"].startswith("still working")
        assert any("is still working" in n["text"] for n in found["notes"] if n["check"] == "voice.plants")
        assert "Still working: the plants voice. Its answer will be in the next said" in table.changes_in_words(None, found, working)
        table.look(working, registry=registry, wait_s=0.0)  # asked again while it works: not started twice
        for _ in range(300):
            if (voices.answer_of(working, "plants") or {}).get("of") == N.state(working):
                break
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
        assert "The plain voice has changed since it answered: asked again." in table.changes_in_words({"checks": [], "notes": []}, found, working)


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
        assert lines[0].startswith("Tried on a copy; the folder is as it was. If made: Moved P.2") and "Moved P.1" in lines[0], said
        assert any(line.startswith("`take` would take move 2 back, and make none after it:") and "[no] P.1" in line for line in lines), said  # the tight bend
        told = {}
        with table.trying(working, [f"python -m bower.table nudge {working} P.1 1 0 0 -1"], told) as scratch:  # what the sketch draws a tried move from
            assert scratch.name == "posts" and scratch != working and math.dist(_lines(scratch)["P.1"].path.anchors[1].co, _lines(working)["P.1"].path.anchors[1].co) > 0.99
        assert not scratch.exists() and told["did"] == ["Moved P.1, and its copy Q.1."] and _bytes(working) == before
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
    assert said[:2] == ["What it is for:", "[no] W.1: W.1: not held."] and "Says no (1):" in said and "[no] A: A is not." in said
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


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
