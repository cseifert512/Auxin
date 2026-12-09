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

from bower import making, structure, table  # noqa: E402
from bower.book import BookError  # noqa: E402
from bower.table import TableError  # noqa: E402
from test_cables import _files, _refused, _started  # noqa: E402
from test_table import a_book  # noqa: E402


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
        books = table.BOOKS
        table.BOOKS = Path(tmp) / "no-books"
        table.BOOKS.mkdir()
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
            (table.BOOKS / "making.json").write_text(json.dumps({"schema": "bower.book/1", "name": "faulty", "figures": {"a": {"value": 1}}}), encoding="utf-8")
            _refused(lambda: table.look(working, registry={}), error=BookError)  # a book that is there and faulty is still refused
        finally:
            table.BOOKS = books


def test_the_commands_say_what_they_did_in_words():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        env = {**os.environ, "PYTHONPATH": str(REPO)}

        def run(*args):
            done = subprocess.run([sys.executable, "-m", "bower.table", *args], cwd=REPO, capture_output=True, text=True, env=env)
            return done.returncode, done.stdout + done.stderr

        code, said = run("draw", str(working), "P.3", "--like=P.1", "--module=P", "--anchors=" + json.dumps([[0.3, 0.0, 0.0], [0.4, 0.1, 1.5], [0.8, 0.2, 2.5]]))
        assert code == 0 and said.startswith("changed: P.3, P.3.start.foot, Q.3"), said
        code, said = run("remove", str(working), "P.3")
        assert code == 1 and "P.3 cannot be removed while things hang on it: it is in module P" in said and "Traceback" not in said, said
        code, said = run("remove", str(working), "P.3", "--with")
        assert code == 0 and "changed: " in said, said
        code, said = run("site", str(working), "--latitude=52.2", "--north=12")
        assert code == 0 and json.loads(said)["north_deg"] == 12.0, said
        code, said = run("draw", str(working), "P.3", "--like=P.1")
        assert code == 1 and "draw is given --like" in said and "Traceback" not in said, said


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
        at = more.index("Can each plant reach what it is given?")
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
        assert f"could [{joined['n']}]: " in words and words.splitlines()[-1] == f"{len(offers)} moves are offered: python -m bower.table take {working} <n>"
        assert table.take(working, joined["n"]) == ["MT.1"] and [m["what"] for m in table.read(working).meetings] == ["lap"]
        assert table.journal(working)[-1]["did"] == "join"
        _refused(lambda: table.take(working, joined["n"]), "the folder has changed since its notes were written", "look again")  # the notes are now stale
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


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
