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
from bower import voices  # noqa: E402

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


def test_a_stage_reads_as_made_by_older_checks_when_a_file_its_voice_brings_in_changed():
    from types import SimpleNamespace
    from bower import voices as V
    with tempfile.TemporaryDirectory() as tmp:
        folder, code = _copy(tmp), Path(tmp) / "code"
        code.mkdir()
        (code / "helper.mjs").write_text("export const a = 1;\n", encoding="utf-8")
        entry = code / "voice.mjs"
        entry.write_text("import { a } from './helper.mjs';\nconsole.log(a);\n", encoding="utf-8")
        voice = {"id": "x", "run": ["node", str(entry)]}
        answer = {"voice": "x", "of": N.state(folder), "made_by": V.made_by(voice), "notes": []}
        V.file_of(folder, "x").write_text(json.dumps(answer), encoding="utf-8")
        V.code_file_of(folder, "x").write_text(json.dumps({"of": answer["of"], "code": V.code_of(voice)}), encoding="utf-8")
        one = SimpleNamespace(folder=folder, registry={"x": voice}, code_newer=False)
        assert not Y.Try._older(one, "x.check", ["x"])
        (code / "helper.mjs").write_text("export const a = 22;\n", encoding="utf-8")  # only the file it brings in: its own stamp is as it was
        assert V.made_by(voice) == answer["made_by"] and Y.Try._older(one, "x.check", ["x"])


def test_a_stage_whose_voice_the_last_look_never_heard_says_not_asked_before_and_lists_nothing_as_came():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        for p in folder.glob("voice.*.json"):
            p.unlink()
        voice = {"id": "plants", "run": ["node", "nothing-such.mjs"]}
        one = Y.Try(folder, [], "nothing", 1, registry={"plants": voice})
        one.stages = [{"check": "plants", "title": "The plants", "state": "asking", "before": None, "after": None, "came": [], "went": []}]
        one.before = [n for n in one.before if not str(n.get("check", "")).startswith("plants")]
        notes = [{"check": "plants.x", "about": [f"S{k}"], "says": "unknown", "text": "not known"} for k in range(3)]
        one._said("plants", [{"id": "plants.x"}], notes)
        st = one.stages[0]
        assert st.get("unheard") and st["came"] == [] and st["after"]["unknown"] == 3 and "3 open after the move, none set against a before" in st["aside"], st
        (folder / "voice.plants.json").write_text(json.dumps({"voice": "plants", "of": one.of, "checks": [], "notes": []}), encoding="utf-8")
        one._said("plants", [{"id": "plants.x"}], notes)
        assert not one.stages[0].get("unheard") and len(one.stages[0]["came"]) == 3  # heard, and nothing open then: these came with the move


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


def test_every_stage_of_a_try_goes_through_the_work_given_one_at_a_time():
    class Counted:  # the server's work, each job it is asked for written down
        def __init__(self):
            self.work, self.asked = S.Work(), []

        def __call__(self, what, *a, **k):
            self.asked.append((what, k.get("kind"), k.get("try")))
            return self.work(what, *a, **k)

    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        counted = Counted()
        tries = Y.Tries(folder, registry={}, work=counted)
        one = tries.start([_move(folder)], "the nudge")
        one.thread.join(600)
        rec = tries.record()
        said = [st for st in rec["stages"] if st["state"] == "said" and not st.get("failed")]
        assert said and counted.asked, "stages said and jobs asked: an empty list would pass the next lines on nothing"
        assert counted.asked[0][0] == "trying the nudge: making the move on a copy" and all(kind == "try" and of == one.id for _, kind, of in counted.asked), counted.asked
        words = [w for w, _, _ in counted.asked]
        assert all(f"trying the nudge: {st['title'][:1].lower() + st['title'][1:]}" in words for st in said), (words, [st["title"] for st in said])
        assert counted.work.most == 1 and counted.work.inside == 0 and not counted.work.held() and counted.work.done == len(counted.asked)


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
            assert "cures" in checks and checks.index("cures") > checks.index("making.send") > checks.index("making") and checks[-1] == "cures", checks  # the maker's send first without its cures, then every cure once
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


def test_against_older_checks_a_note_about_a_part_the_move_touched_is_the_move_s_own():
    """Set against notes made by older checks, a row is the move's where it is about what the move touched: the binding itself (B2a.bound, which the move bolted), the timber it is on, or no one thing."""
    mine = Y.mine_of({"B2a.bound"})
    assert mine({"about": ["B2a.bound"]}) and mine({"about": ["B2a"]}) and mine({"about": ["T2", "B2a.bound"]})  # the very binding a bolt cures, never hidden as "not touched"
    assert mine({"about": []}) and not mine({"about": ["T3"]}) and not mine({"about": ["B2b"]})
    assert Y.mine_of({"T3"})({"about": ["T3.start.foot"]}) and not Y.mine_of(set())({"about": ["T3"]})
    bound = {"check": "timber.meet", "about": ["B2a.bound"], "says": "no", "text": "B2a.bound: no bolt is stated."}
    far = {"check": "plants.route", "about": ["P10"], "says": "no", "text": "P10's route stops."}
    said = Y.changes([bound], [far], touched={"B2a.bound"}, older=True)
    assert said["went"] == ["[no] B2a.bound: no bolt is stated."] and said["came"] == [], said  # the cure is the move's own
    assert said["aside"].startswith("and 1 more about what the move did not touch"), said  # P10 is the checks' change: counted, not listed
    assert Y.changes([bound], [far], touched={"B2a.bound"})["came"] == ["[no] P10: P10's route stops."]  # against a before made by these checks, every row is listed


def test_what_a_check_asked_again_says_is_said_apart_from_the_move():
    """A check apart that had not answered for the state before (changed since it answered, so asked again) answers after the move: by its note's fields ("unanswered",
    "left_out_checks") what it says is not the move's. A check still working after the move: its notes from before neither went nor stayed."""
    holder = lambda voice, how, checks: {"check": f"voice.{voice}", "about": [], "says": "unknown", "text": "x", "voice": voice, "unanswered": how, "left_out_checks": checks}
    carbon = {"check": "gives.carbon", "about": ["n1"], "says": "unknown", "text": "n1: its carbon is not known."}
    wind = {"check": "standing.wind", "about": ["T1"], "says": "no", "text": "T1 bends too far in the wind."}
    said = Y.changes([holder("gives", "changed", ["gives.carbon"]), wind], [carbon, holder("standing", "waiting", ["standing.wind"])])
    assert said["came"] == [] and said["went"] == [] and said["changed"] == [], said
    assert [(a["how"], a["rows"]) for a in said["also"]] == [("changed", ["[unknown] n1: its carbon is not known."])], said
    assert said["also"][0]["named"] == voices.named("gives") and said["waiting"] == [voices.named("standing")], said  # named by the question each answers
    assert Y.changes([wind], [carbon])["came"] == ["[unknown] n1: its carbon is not known."]  # with no such field the row is the move's
    hold = lambda says: {"check": "wants.held", "about": ["hold", "T3.start.foot"], "says": says, "text": f"hold: {says}.", "figures": {"from": "standing.feet"}}
    said = Y.changes([holder("standing", "waiting", ["standing.feet"]), hold("unknown")], [hold("fine")])
    assert said["went"] == [] and said["changed"] == [] and said["also"] == [], said  # a want that read a check still working answered with it: not the move's, and fine is not listed
    said = Y.changes([hold("fine")], [hold("unknown"), holder("standing", "waiting", ["standing.feet"])])
    assert said["came"] == [] and said["changed"] == [], said  # and it waits with the check after


def test_a_sentence_that_only_introduces_a_command_goes_with_it():
    said = Y.page_words("Accepted the cost of T1 (care.reach): a tower once a year. To take the yes back: python -m bower.table unaccept f 3.\n"
                        "What it says, once it has finished:\n  python -m bower.table said f\nB1 was refused; to see why: python -m bower.table look f. Look again.\nNow: 3 open.\nTry 1: python -m bower.table try f 1")
    assert said == "Accepted the cost of T1 (care.reach): a tower once a year.\nB1 was refused. Look again.\nNow: 3 open.", said
    assert "python -m" not in Y.page_words("Moved P3 (python -m bower.table back f takes it back).") and "back" not in Y.page_words("Moved P3 (python -m bower.table back f takes it back).")


def test_what_a_try_changes_that_the_model_draws_no_body_for_is_named_by_the_table_s_words():
    was = {("meetings", "B2a.bound"): {"id": "B2a.bound", "what": "bound"}, ("plants", "P3"): {"id": "P3"}}
    now = {("meetings", "B2a.bound"): {"id": "B2a.bound", "what": "bound", "with": "M10", "count": 2}, ("plants", "n1"): {"id": "n1"}}
    assert Y._undrawn(was, now) == [{"id": "B2a.bound", "kind": "meetings", "changed": ["bolts", "bolt count"]}, {"id": "P3", "kind": "plants", "changed": ["gone"]},
                                    {"id": "n1", "kind": "plants", "changed": ["made"]}], Y._undrawn(was, now)


def test_a_note_newer_checks_give_a_kind_is_the_note_the_older_look_named_by_its_short_name():
    """The folder's last look, made by older checks, keyed a note by its short name; the newer checks give it a kind of its own, so table.note_key differs. Never listed as came and went."""
    old = {"check": "place.tend", "about": ["C1"], "phase": "y5", "says": "costs", "short": "a container tended from steps", "text": "C1 is tended at 2.61 m above the ground."}
    new = {**old, "kind": "container_tended_from_steps"}
    assert T.note_key(old) != T.note_key(new)  # the table's key differs (said to the table's builder)
    came, went, changed = Y._paired([old], [new])
    assert came == [] and went == [] and changed == [], (came, went, changed)
    came, went, changed = Y._paired([old], [{**new, "says": "no"}])
    assert came == [] and went == [] and len(changed) == 1  # its answer moved: one note, worse
    came, went, _ = Y._paired([old], [{**new, "about": ["C2"]}])
    assert len(came) == 1 and len(went) == 1  # about another box: another note


def test_a_row_says_a_name_once():
    assert Y._words({"about": ["S12"], "says": "unknown", "text": "S12: its fixing is not stated"}) == "[unknown] S12: its fixing is not stated"
    assert Y._words({"about": ["S12", "B2"], "says": "no", "text": "S12, spanned between P3 and P4, runs through B2. More."}) == "[no] S12, B2: spanned between P3 and P4, runs through B2."
    assert Y._words({"about": ["P3", "P4", "B2"], "says": "no", "text": "P3, P4 and B2 cross."}) == "[no] P3, P4, B2: P3, P4 and B2 cross."  # a list of names is the words, kept
    assert Y._words({"about": [], "says": "no", "text": "S12: x"}) == "[no] S12: x"
    assert Y._words({"about": ["P3.c1", "B2.c1", "S11"], "says": "no", "text": "P3.c1, B2.c1 and S11: each has a fixing too near its end"}) == "[no] P3.c1, B2.c1, S11: each has a fixing too near its end"
    assert Y._changed_words({"about": ["S1"], "says": "costs", "text": "S1: a hole"}, {"about": ["S1"], "says": "no", "text": "S1: two holes"}) == "worse: now no, was costs: S1: two holes"


def test_a_came_no_carries_its_cures_and_the_move_is_tried_and_taken_with_one():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        first = _move(folder)
        line = first.split()[1]
        tries = Y.Tries(folder, registry={})
        one = Y.Try(folder, [first], first, 1, {})
        one.scratch = Path(tmp) / "bower-try-x" / folder.name  # a copy's name, as the checks give it in a cure's command
        one.stages = [{"check": "room", "title": "Room", "state": "asking"}]
        cure = {"do": "nudge", "words": f"Nudge {line} back: python -m bower.table nudge {one.scratch} {line} 0 0 0 -0.02", "command": f"python -m bower.table nudge {one.scratch} {line} 0 0 0 -0.02"}
        one.looking_in = {"room"}
        one._said("room", [{"id": "room.clear"}], [{"check": "room.clear", "about": [line], "says": "no", "text": f"{line}: too near", "moves": [cure]},
                                                   {"check": "room.clear", "about": ["X"], "says": "no", "text": "X: too near"}])
        st = one.stages[0]
        assert st["came_cures"][0] == [{"k": 0, "words": f"Nudge {line} back", "moves": [f"nudge {line} 0 0 0 -0.02"]}], st["came_cures"]
        assert st["came_cures"][1] == [] and st["came_looking"] == [False, True]  # the one with no cure yet: a way out is still being looked for
        assert str(one.scratch) not in json.dumps(one.record())
        tries.current = one
        what, words = tries.with_cure(one.id, 0, S.move_args)
        assert what == [first, f"nudge {line} 0 0 0 -0.02"] and words == f"{first} then nudge {line} 0 0 0 -0.02", (what, words)
        for bad in (5, "x", True):
            try:
                tries.with_cure(one.id, bad, S.move_args)
                raise AssertionError(f"cure {bad!r} is refused")
            except Y.TryError:
                pass
        one.cures.append({"moves": ["nudge ../other P 0 0 0 0.1"], "words": "x"})  # a cure naming a path: the typed move's own guard refuses it
        try:
            tries.with_cure(one.id, 1, S.move_args)
            raise AssertionError("a cure naming a path is refused")
        except S.Refused as error:
            assert error.status == 400
        both = tries.start(what, words)
        both.thread.join(300)
        assert tries.record()["what"] == words and tries.record()["done"]
        count = len(T.journal(folder))
        said = tries.take(both.id)
        assert len(T.journal(folder)) == count + 2 and said.startswith(f"Made 2 moves, in order: {first}; then nudge {line}"), said  # both made, in order, and said so
        assert next(h["at"] for h in H.handles(T.read(folder)) if h["line"] == line and h["anchor"] == int(first.split()[2]))  # still there
        second = f"nudge {line} 0 0 0 0.02"
        later = tries.start([_move(folder), second], "two")
        later.thread.join(300)
        count, real, calls = len(T.journal(folder)), T._move, []

        def refusing(args, by=None):  # the second refused as it is made (the folder changed under it, say), though the try made it
            calls.append(args)
            if len(calls) == 2:
                raise T.TableError("refused for the test")
            return real(args, by=by)
        T._move = refusing
        try:
            tries.take(later.id)
            raise AssertionError("a take whose second move is refused says so")
        except Y.TryError as error:
            assert str(error).startswith("Made 1 of 2: ") and f"Not made: {second}, because {second} was refused: refused for the test" in str(error), error
        finally:
            T._move = real
        assert len(T.journal(folder)) == count + 1  # the first stands, as said
        refused = tries.start([_move(folder), "nudge NOSUCH 0 0 0 0.05"], "the second refused in the try")
        refused.thread.join(300)
        assert tries.record()["would_keep"] is False and "Move 2 was refused" in tries.record()["answer"]  # the card says so before any take


def test_the_maker_is_asked_first_without_its_cures_and_whole_once_in_the_cures_stage():
    """The maker's two checks (making, and could it be sent) are asked first with cures off, their rows marked that a cure has not been looked for yet; the cures stage asks each whole, once."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_table import a_book

    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        move = _move(folder)
        T.want(folder, "w1", "largest-piece", "structure", most=1.0)  # two wants that cannot hold: a try reads them, and trials none of them for offers
        T.want(folder, "w2", "glue-lines", "structure", most=1.0)
        trials = dict(T.wants_module.WORK) if T.wants_module is not None and hasattr(T.wants_module, "WORK") else None
        tries = Y.Tries(folder, registry={}, book=a_book())
        one = tries.start([move], "a nudge")
        one.thread.join(600)
        if trials is not None:
            assert T.wants_module.WORK["tried"] == trials["tried"], (trials, T.wants_module.WORK)  # 0 want trials in a try
        wants = next((st for st in tries.record()["stages"] if st["check"] == "wants"), None)
        assert wants and wants["state"] == "said" and not any("being looked for" in x for x in wants["came"] + wants["changed"]), wants
        asks = [tuple(x) for x in one.maker_asks]
        print(f"    the maker's asks in one try (check, cures on): {asks}")
        rec = tries.record()
        assert rec["done"] and not rec["answer"].startswith("the try stopped"), rec["answer"]
        assert asks.count(("making", True)) <= 1 and asks.count(("making.send", True)) <= 1, asks  # whole once at most
        if Y.cures_apart() and Y._takes(T.making.check, "cures"):
            assert asks[:2] == [("making", False), ("making.send", False)] and set(asks[2:]) <= {("making", True), ("making.send", True)}, asks  # first without, then whole in the cures stage
            stages = {st["check"]: st for st in rec["stages"]}
            assert list(stages)[-1] == "cures" and all("came_gained" in stages[c] for c in Y.CURED_AGAIN if c in stages), list(stages)


def test_a_tried_plant_is_drawn_by_its_bed_and_what_it_climbs():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _copy(tmp)
        s = T.read(folder)
        bed, cable = s.beds[0]["id"], s.lines[0].id  # it climbs a timber
        taxon = next(iter(p.get("taxon") for p in s.plants if p.get("taxon")), "akebia-quinata")
        ghost = Y.ghost_of(folder, [f"plant pz9 {taxon} {bed} {cable}"])
        assert ghost["plants"] == [{"id": "pz9", "taxon": taxon, "bed": bed, "climbs": [cable]}], ghost["plants"]
        ids = {b["id"] for b in ghost["bodies"] if b.get("context")}
        assert ids == {f"{bed}:bed", cable} and all("year" not in b for b in ghost["bodies"] if b.get("context")), ids
        marker = Y.bed_body({"id": "bed9", "at_m": [1, 2, 0]})
        assert marker["kind"] == "plant" and marker["of"] == "bed9" and len(marker["positions"]) == 24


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
    # A stage reads as "made by older checks" where the key the look kept differs from the key the try makes, and that key holds every bower/*.py by its bytes
    # (table._sources_key): another builder saving a module between this look and these tries marked every stage older, so no new no was judged. A clean copy has
    # nobody saving files: the sources are held as they stood when the test began.
    real_key, held = T._sources_key, T._sources_key(T._sources_stamp())
    T._sources_key = lambda stamp: held
    try:
        _card_and_take(s, _started, a_book)
    finally:
        T._sources_key = real_key


def _card_and_take(s, _started, a_book):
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
        assert [x for x in room_row["changed"] if not x.startswith("and ")] == room_row["moved"][:len([x for x in room_row["changed"] if not x.startswith("and ")])]  # every moved note kept whole for the card's head, the stage's own short list its first
        assert not any("X" in x and "Q.2" in x for x in room_row["came"] + room_row["went"]), room_row
        assert cards["1.0"]["would_keep"] is False and "W.1" in cards["1.0"]["answer"], cards["1.0"]
        assert "would take" in T.try_moves(working, [f"python -m bower.table restring {working} X --to=T.2@1.0"], wait_s=0.0, book=a_book())


T3_ARBOUR = REPO / "work" / "t3-grown" / "arbour"  # the third trial's arbour (not in git: skipped, and said, where it is not here)


def test_a_note_an_older_look_wrote_without_its_kind_is_never_listed_as_both_came_and_went():
    """The same note listed as both came and went in a stage of the plants, the sun or what it gives: the plants', sun's and gives' real notes of the arbour, set against themselves as an
    older look wrote them (neither kind nor short name), came and went the same words (1, 1 and 4 rows before the fix). Now none is listed as both, and a note that is in truth new still
    comes, and one in truth gone still goes."""
    if not (T3_ARBOUR / "voice.plants.json").exists():
        print(f"    skipped: no {T3_ARBOUR.parent.name}/{T3_ARBOUR.name} working copy here")
        return
    for v in ("plants", "sun", "gives"):
        notes = json.loads((T3_ARBOUR / f"voice.{v}.json").read_text(encoding="utf-8"))["notes"]
        older = [{k: x for k, x in n.items() if k not in ("kind", "short")} for n in notes]
        ch = Y.changes(older, json.loads(json.dumps(notes)))
        assert not [c for c in ch["came"] if c in ch["went"]] and not ch["came"] and not ch["went"], (v, ch["came"][:2], ch["went"][:2])
        shown = [n for n in notes if n.get("says") != "fine"]
        if shown:
            new, gone = shown[0], shown[-1]
            ch = Y.changes([n for n in older if n["text"] != new["text"]], json.loads(json.dumps(notes)))
            assert Y._words(new) in ch["came"] or len(ch["came"]) > Y.SHOWN_MOST, (v, ch["came"])
            ch = Y.changes(older, [n for n in notes if n["text"] != gone["text"]])
            assert Y._words({**gone, "kind": None, "short": None}) in ch["went"] or len(ch["went"]) > Y.SHOWN_MOST, (v, ch["went"])


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
