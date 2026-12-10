"""A try in stages (bower/trying.py): the ghost at once, each check as it answers, a cancel that leaves nothing, a take once the quick stages have said. Plain Python: python tests/test_trying.py"""
import json
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import handles as H  # noqa: E402
from bower import notes as N  # noqa: E402
from bower import serve as S  # noqa: E402
from bower import table as T  # noqa: E402
from bower import trying as Y  # noqa: E402

WILLOWS = REPO.parent / "releases" / "crossed-willows-v1"
SLEEPER = {"standing": {"asks": "a voice that never answers in time", "run": [sys.executable, "-c", "import time; time.sleep(120)"], "when": lambda s: True}}


def _copy(tmp) -> Path:
    folder = Path(tmp) / WILLOWS.name
    shutil.copytree(WILLOWS, folder)
    return folder


def _move(folder, d=0.05) -> str:
    first = H.handles(T.read(folder))[0]
    return H.nudge_words(first["line"], first["anchor"], (0.0, 0.0, d))


def _until(test, most_s=300.0):
    end = time.time() + most_s
    while time.time() < end:
        if test():
            return True
        time.sleep(0.05)
    return False


def test_the_ghost_is_any_body_made_changed_or_gone_whatever_its_kind():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        line = T.read(folder).lines[0].id
        made = Y.ghost_of(folder, [f"container C9 {line}@0.5 --volume=20"])
        assert [(b["id"], b["kind"]) for b in made["bodies"]] == [("C9", "container")] and made["lines"] == [] and made["gone"] == []  # a box drawn where it would hang
        T._move(["container", str(folder), "C9", f"{line}@0.5", "--volume=20"])
        gone = Y.ghost_of(folder, ["uncontainer C9"])
        assert gone["gone"] == ["C9"] and [b.get("gone") for b in gone["bodies"]] == [True] and gone["bodies"][0]["color"] == Y.GONE_TINT


def test_the_ghost_is_the_moved_timber_alone_and_asks_no_check():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        move = _move(folder)
        state = N.state(folder)
        asked = []
        real = {name: getattr(T, name) for name in ("look", "try_moves")}
        for name in real:  # the ghost asks no check: counted, not timed
            setattr(T, name, lambda *a, _n=name, **k: asked.append(_n))
        try:
            ghost = Y.ghost_of(folder, [move])
        finally:
            for name, f in real.items():
                setattr(T, name, f)
        assert asked == [], asked
        assert ghost["lines"] == [move.split()[1]], ghost["lines"]
        line = move.split()[1]
        assert any(b["id"] == line and b["kind"] == "timber" for b in ghost["bodies"])
        assert not any(b["kind"] in ("block", "place") for b in ghost["bodies"])  # what moves with it (its cuts, its strings, a stem trained on it), never what stands still
        assert ghost["gone"] == []
        assert N.state(folder) == state  # the folder is not touched
        try:
            Y.ghost_of(folder, ["nudge NOSUCH 0 0 0 0.05"])
            raise AssertionError("a move the table refuses is refused")
        except Y.TryError as error:
            assert "bower-ghost-" not in str(error)


def test_a_cancelled_try_leaves_no_process_and_no_folder():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        tries = Y.Tries(folder, registry=SLEEPER)
        one = tries.start([_move(folder)], "the first")
        assert _until(lambda: one.jobs and one.scratch is not None), "its voice was started on its copy"
        scratch, processes = one.scratch, [j["process"] for j in one.jobs.values()]
        assert scratch.exists() and all(p.poll() is None for p in processes)
        assert tries.cancel(one.id)
        one.thread.join(120)
        assert not one.thread.is_alive()
        assert all(p.poll() is not None for p in processes), "its voice is stopped"
        assert not scratch.parent.exists(), "its copy is removed"
        rec = tries.record()
        assert rec["cancelled"] and rec["done"]
        assert "bower-try-" not in json.dumps(rec)


def test_a_newer_try_cancels_the_old():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        tries = Y.Tries(folder, registry=SLEEPER)
        one = tries.start([_move(folder)], "the first")
        assert _until(lambda: one.jobs and one.scratch is not None)
        scratch, processes = one.scratch, [j["process"] for j in one.jobs.values()]
        two = tries.start([_move(folder, 0.02)], "the second")
        one.thread.join(120)
        assert one.cancelled and not one.thread.is_alive()
        assert all(p.poll() is not None for p in processes) and not scratch.parent.exists()
        assert tries.record()["id"] == two.id
        tries.cancel(two.id)
        two.thread.join(120)
        assert not two.thread.is_alive() and (two.scratch is None or not two.scratch.parent.exists())


def test_stages_fill_in_order_and_take_waits_for_the_quick_ones():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        tries = Y.Tries(folder, registry={})
        move = _move(folder)
        line, anchor = move.split()[1], int(move.split()[2])
        was = next(h["at"] for h in H.handles(T.read(folder)) if h["line"] == line and h["anchor"] == anchor)
        one = tries.start([move], move)
        marks = []
        assert _until(lambda: (marks.append(tries.mark) or True) and one.done)
        rec = tries.record()
        order = [c for c, _, _ in Y.STAGES]
        checks = [st["check"] for st in rec["stages"]]
        assert checks == [c for c in order if c in checks] and checks[:3] == list(Y.QUICK), checks
        assert all(st["state"] == "said" for st in rec["stages"]), rec["stages"]
        assert all(set(st["after"]) == {"no", "costs", "unknown", "fine"} for st in rec["stages"] if not st.get("failed"))
        assert rec["quick_done"] and rec["would_keep"] in (True, False)
        assert tries.mark > len(rec["stages"]), "the mark moves as each stage is said"
        assert "bower-try-" not in json.dumps(rec)
        assert N.state(folder) == one.of  # a try does not touch the folder
        try:
            tries.take("try-99")
            raise AssertionError("an unknown try is refused")
        except Y.TryError:
            pass
        said = tries.take(one.id)
        now = next(h["at"] for h in H.handles(T.read(folder)) if h["line"] == line and h["anchor"] == anchor)
        assert [round(b - a, 6) for a, b in zip(was, now)] == [0.0, 0.0, 0.05], (was, now)
        assert "bower-try-" not in said
        kept = json.loads((folder / "checks.kept.json").read_text(encoding="utf-8"))
        assert "meetings" in kept  # the try's answers were laid in for the look after the take


def test_take_is_refused_before_the_quick_stages():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        tries = Y.Tries(folder, registry=SLEEPER)
        tries.current = Y.Try(folder, [_move(folder)], "a try", 1, SLEEPER)  # not begun: its quick stages have not said
        state = N.state(folder)
        try:
            tries.take("try-1")
            raise AssertionError("refused before the quick stages")
        except Y.TryError as error:
            assert "not yet" in str(error)
        assert N.state(folder) == state


def test_the_server_answers_a_try_at_once():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        live = S.Live(folder, 0)
        live.tries.registry = {}
        v0 = live.state()["version"]
        gate, stages = threading.Event(), Y.Try._stages
        Y.Try._stages = lambda self, *a: (gate.wait(), stages(self, *a))[1]  # the stages held back until /try has answered: it answers before any of them, whatever the machine's speed
        try:
            out = live.post("/try", {"move": _move(folder)})
            assert out["ok"] and out["trying"] and out["ghost"]["lines"], out
            assert all(st["state"] != "said" for st in live.tries.record()["stages"])
        finally:
            gate.set()
            Y.Try._stages = stages
        assert live.state()["trying"]["id"] == out["trying"]
        assert _until(lambda: live.tries.record()["done"])
        assert live.state()["version"] != v0
        assert live.post("/try/cancel", {"id": "try-99"})["ok"] is False
        try:  # the table's own parser for a typed move: refused as /move refuses it (the handler says it with its status)
            live.post("/try", {"move": "start somewhere"})
            raise AssertionError("start is refused")
        except S.Refused as error:
            assert error.status == 400
        bad = live.post("/try", {"move": "nudge NOSUCH 0 0 0 0.05"})
        assert bad["ok"] is False and bad["answer"]
        took_it = live.post("/take", {"trying": out["trying"]})
        assert took_it["ok"], took_it
        assert N.state(folder) != live.tries.current.of


def test_where_meetings_can_leave_their_cures_out_they_are_a_stage_of_their_own():
    """Until meetings.at_table takes cures=, it is stood in for here: the answer without the cures (each no's moves left off), and the whole one later."""
    real = T.meetings.at_table

    def at_table(s, folder=None, cures=True):
        checks, notes, paint, met = real(s, folder)
        if not cures:
            notes = [{**n, "moves": []} for n in notes]
        return checks, notes, paint, met
    T.meetings.at_table = at_table
    try:
        assert Y.cures_apart()
        with tempfile.TemporaryDirectory() as tmp:
            folder = _copy(tmp)
            tries = Y.Tries(folder, registry={})
            seen = []
            one = tries.start([_move(folder, 0.3)], "a big move")
            assert _until(lambda: (seen.append(tries.record()) or True) and one.done)
            rec = tries.record()
            checks = [st["check"] for st in rec["stages"]]
            assert "cures" in checks and checks.index("cures") > checks.index("making") and checks[-1] == "making.send", checks
            meet = [r["stages"][0] for r in seen if r["quick_done"] and r["stages"][checks.index("cures")]["state"] != "said"]
            if any(st["after"] and st["after"]["no"] for st in meet):
                assert all(Y.UNLOOKED in (st.get("pending") or "") for st in meet if st["after"]["no"]), meet
            assert not rec["stages"][0].get("pending") and rec["stages"][checks.index("cures")].get("cured"), rec["stages"]
    finally:
        T.meetings.at_table = real


def test_a_note_is_matched_by_what_it_is_about_never_by_its_words():
    room = lambda mm, says="no": {"check": "room.clear", "about": ["S11", "B1", "P2"], "says": says, "text": f"S11 runs {mm} mm into B1 near P2."}
    gives = lambda words: {"check": "gives.calendar", "about": ["wall"], "says": "unknown", "text": words}
    came, went, changed = Y._paired([room(27), gives("Nothing flowers in May.")], [room(24), gives("No flower is open in May.")])
    assert came == [] and went == [] and len(changed) == 1, (came, went, changed)  # the words alone moved: not shown; the figure moved: one row
    assert Y._changed_words(*changed[0]) == "stays: [no] S11, B1, P2: 24 mm where it was 27 mm"  # the table's words for a standing note
    came, went, changed = Y._paired([room(27, "costs")], [room(27), {**room(5), "about": ["S12"]}])
    assert [n["about"] for n in came] == [["S12"]] and went == [] and len(changed) == 1  # a costs become a no is one note, its answer moved
    assert Y._changed_words(*changed[0]) == "worse: now no, was costs: S11, B1, P2: S11 runs 27 mm into B1 near P2.", Y._changed_words(*changed[0])
    came, went, changed = Y._paired([gives("Not known what flowers in May.")], [{**gives("Something flowers in every month."), "says": "fine"}])
    assert came == [] and went == [] and Y._changed_words(*changed[0]) == "better: now fine, was unknown: wall: Something flowers in every month."
    new, _ = T.noes_set_against([room(27, "costs")], [room(27)])
    assert len(new) == 1  # and `take` still counts it a new no, as the table does


def test_a_want_resting_on_a_check_a_try_does_not_ask_is_neither_came_nor_went():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        one = Y.Try(folder, [_move(folder)], "x", 1, {})
        one.before = [{"check": "wants.held", "about": ["w1"], "says": "fine", "text": "held", "figures": {"from": "care.reach"}}]
        one.stages = [{"check": "wants", "title": "What it is for", "state": "asking"}]
        one._said("wants", [{"id": "wants.held"}], [{"check": "wants.held", "about": ["w1"], "says": "unknown", "text": "not known", "figures": {"from": "care.reach"}}])
        st = one.stages[0]
        assert st["came"] == [] and st["went"] == [] and st["changed"] == [] and "w1" in st["not_asked"], st
        assert "does not ask" in one.record()["not_asked"]


def test_the_card_and_take_agree_on_what_is_a_new_no():
    """The table builder's two cases (tests/test_cables.py): a nudge that stays inside a standing no is kept, the no named as staying; a nudge into another timber is taken back, the new no named. The card says the same."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bower import room, structure
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member
    from test_cables import _started, three
    from test_table import a_book

    s = three()
    co = lambda z: (3.51, 1.937, z)  # noqa: E731
    s.lines.append(Member("W.1", "primary", 0.06, 0.14, BezierPath([Anchor(co(0.5), co(0.5), co(1.2), (1.0, 0.0, 0.0)), Anchor(co(2.6), co(1.9), co(2.6), (1.0, 0.0, 0.0))]), "W", "branch", ("W.1.foot", "W.1.tip")))
    s.feet += structure.ground_ends(s.lines[-1:], level=0.5)
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp, s)
        T.span(working, "P.1", 2.0, "T.2", 1.45, cable_id="X")
        T.look(working, a_book(), wait_s=0.0, registry={})
        tries = Y.Tries(working, registry={}, book=a_book())
        cards = {}
        for to in ("1.5", "1.0"):
            one = tries.start([f"restring X --to=T.2@{to}"], to)
            one.thread.join(300)
            cards[to] = tries.record()
        said = T.try_moves(working, [f"python -m bower.table restring {working} X --to=T.2@1.5"], wait_s=0.0, book=a_book())
        assert "would keep it" in said and cards["1.5"]["would_keep"] is True, (said, cards["1.5"])
        room_row = next(st for st in cards["1.5"]["stages"] if st["check"] == "room")
        assert any(x.startswith("stays: [no] ") and "X" in x and "Q.2" in x and "where it was" in x for x in room_row["changed"]), room_row
        assert not any("X" in x and "Q.2" in x for x in room_row["came"] + room_row["went"]), room_row
        assert cards["1.0"]["would_keep"] is False and "W.1" in cards["1.0"]["answer"], cards["1.0"]
        assert "would take" in T.try_moves(working, [f"python -m bower.table restring {working} X --to=T.2@1.0"], wait_s=0.0, book=a_book())


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
