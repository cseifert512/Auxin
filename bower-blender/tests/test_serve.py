"""The table served to a page: bower/serve.py.

    python tests/test_serve.py

A server on port 0 in a thread, asked as a page would ask it. No time is asserted.
"""
from __future__ import annotations

import contextlib
import json
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BOOKS_GIVEN = any(__import__("os").environ.get(v) for v in ("BOWER_MAKING_BOOK_DIR", "BOWER_CARE_BOOK_DIR", "BOWER_TRAVEL_BOOK_DIR", "BOWER_DETAILS_BOOK_DIR", "BOWER_STANDING_BOOK_DIR"))  # as the run was started (a test module sets some on import): a real growth run is made only where none was given
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bower import serve, table  # noqa: E402
from bower import notes as N  # noqa: E402
from test_cables import _files  # noqa: E402
from test_table import _started, a_book  # noqa: E402


class Served:
    def __init__(self, folder):
        self.server, self.live = serve.serve(folder, 0)
        self.base = f"http://127.0.0.1:{self.live.port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()

    def get(self, path, token=True, host=None, whole=False):
        url = self.base + path + ((("&" if "?" in path else "?") + f"t={self.live.token}") if token else "")
        req = urllib.request.Request(url, headers={"Host": host} if host else {})
        try:
            r = urllib.request.urlopen(req)
            return (r.status, r.read(), r.headers) if whole else (r.status, r.read())
        except urllib.error.HTTPError as e:
            return (e.code, e.read(), e.headers) if whole else (e.code, e.read())

    def post(self, path, body=None, token=True, origin=True, host=None):
        headers = {"Content-Type": "application/json", **({"Host": host} if host else {})}
        if origin is True:
            headers["Origin"] = self.base
        elif origin:
            headers["Origin"] = origin
        url = self.base + path + (f"?t={self.live.token}" if token is True else f"?t={token}" if token else "")
        req = urllib.request.Request(url, data=json.dumps(body or {}).encode(), headers=headers, method="POST")
        try:
            r = urllib.request.urlopen(req)
            return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())


def test_state_is_said_from_the_notes_and_follows_a_move_made_from_the_shell():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            code, page, headers = s.get("/", token=False, whole=True)
            assert code == 200 and b"<html" in page.lower() and b"__NONCE__" not in page
            nonce = headers["Content-Security-Policy"].split("'nonce-")[1].split("'")[0]
            assert f'nonce="{nonce}"'.encode() in page and "frame-ancestors 'none'" in headers["Content-Security-Policy"]
            assert headers["X-Frame-Options"] == "DENY" and headers["X-Content-Type-Options"] == "nosniff" and headers["Referrer-Policy"] == "no-referrer"
            assert nonce != s.get("/", token=False, whole=True)[2]["Content-Security-Policy"].split("'nonce-")[1].split("'")[0]  # fresh each answer
            code, out = s.get("/state", token=False)
            assert code == 403 and b"no token" in out
            code, out = s.get("/taxa", token=False)
            assert code == 403 and b"no token" in out  # the library's kinds, guarded as the rest
            code, out = s.get("/taxa", host="evil.example:80")
            assert code != 200
            code, out = s.get("/taxa")
            kinds = json.loads(out)
            assert code == 200 and set(kinds) == {"taxa", "answer"} and all(set(k) == {"id", "words"} for k in kinds["taxa"]), kinds
            assert kinds["taxa"] or kinds["answer"]  # a list, or the table's words for why there is none
            code, raw = s.get("/state")
            state = json.loads(raw)
            assert code == 200 and state["schema"] == "bower.live/1" and state["state"] == N.state(working) and state["name"] == "posts"
            held = N.read(working)
            if hasattr(table, "_settle_unanswered"):
                table._settle_unanswered(held, working)
            held_groups = table.stops(held)
            held_groups.pop("unanswered", None), held_groups.pop("echoes", None)
            assert state["stops"]["line"] == table.headline(held, None, held_groups, folder=working)["line"], state["stops"]["line"]  # the line is the table's own headline, word for word, not a start of a sentence
            assert isinstance(state["offers"], dict) and isinstance(state["journal"], list), (type(state["offers"]), type(state["journal"]))
            assert state["stops"]["groups"] and state["offers"], "rows and offers to hold to their shape: none would pass the next lines on nothing"
            assert all(set(r) >= {"short", "count", "about", "check", "word", "text", "offers"} for g in state["stops"]["groups"] for r in g["rows"])
            strays = [sorted(set(o) - {"words", "commands", "check", "about", "unjudged", "tried_before", "makes_noes", "named"}) for o in state["offers"].values()]
            assert all(o.get("named", "") == table._offer_named(kept_o) for n, o in state["offers"].items() for kept_o in (N.read(working) or {}).get("offers") or [] if str(kept_o.get("n")) == n)  # the lead `look --stops` gives the offer's line
            assert all({"words", "commands", "check"} <= set(o) for o in state["offers"].values()) and not any(strays), strays  # the page passes on only the fields it reads; a new field of the table's stays out until the page uses it
            kept = {str(o["n"]): o for o in (N.read(working) or {}).get("offers") or [] if o.get("n")}
            assert all(bool(o.get("unjudged")) == bool(kept[n].get("unjudged")) and o.get("makes_noes") == kept[n].get("makes_noes")
                       and bool(o.get("tried_before")) == bool(kept[n].get("tried_before") and not kept[n].get("unjudged")) for n, o in state["offers"].items())  # the mark as the look kept it
            assert state["model"] is None and state["model_state"].startswith(state["state"] + ":") and isinstance(state["model_ready"], bool)  # of this state, and of what the checks have said of it
            code, raw = s.get("/model")
            model = json.loads(raw)
            assert code == 200 and model["state"] == state["state"] and model["model"]["schema"] == "bower.model/1" and model["model"]["bodies"]
            if (REPO / "bower" / "handles.py").exists():
                assert isinstance(model["handles"], list)
            else:
                assert "handles" not in model
            ready = json.loads(s.get(f"/state?since={state['version']}")[1])  # the model made is a change: the page hears it
            assert ready["model_ready"] is True and ready["state"] == state["state"]
            state = ready
            code, _ = s.get(f"/state?since={state['version']}")
            assert code == 304  # nothing changed
            table.sense(working, "SN.1", "P.1", at_m=1.0, reads="movement")  # a move made beside it, as an agent makes one from the shell
            code, raw = s.get(f"/state?since={state['version']}")
            after = json.loads(raw)
            assert code == 200 and after["state"] == N.state(working) != state["state"] and after["journal"][-1]["did"] == "sense", after["journal"][-1]
            assert not after["fresh"] and "earlier state" in after["stops"]["line"]  # never runs a check unasked: it says the notes are old
            assert state["stops"]["since"] is None  # the first notes the page shows: nothing to say what changed since
            if hasattr(table, "headline"):  # the line is the table's own headline, the designer's count first; the old "Of N things open" is not said
                assert state["stops"]["line"].startswith(("Yours", "Nothing")) and "things open" not in state["stops"]["line"], state["stops"]["line"]
            page_seen = table.seen_of(working, key="page")
            assert page_seen and page_seen["of"] == state["state"]  # the page kept its own last look
            table.look(working, a_book(), registry={})
            assert table.seen_of(working, key="page") == page_seen  # a look from the command line leaves the page's own alone
            again = json.loads(s.get("/state")[1])
            # the page keeps what it compares against apart from the command line's, and says what changed since the notes it last showed
            assert again["stops"]["since"] and again["stops"]["since"].startswith("Since the last look"), again["stops"]
            assert json.loads(s.get("/state")[1])["stops"]["since"] == again["stops"]["since"]  # said alike at every poll of the same notes
            assert table.seen_of(working, key="page")["of"] == again["state"]
            costs = next((g for g in again["stops"]["groups"] if g["who"] == "costs"), None)
            if costs and costs["rows"][0].get("accept"):  # a yes to a cost changes no note and no state, but what is open: the since line says it
                code, said = s.post("/accept", {"n": costs["rows"][0]["accept"][0]})
                assert code == 200, said
                assert "python -m" not in said["answer"] and "take the yes back" not in said["answer"].lower(), said["answer"]  # its way back is the page's own button: no command, nor the words that only introduced one
                yes = json.loads(s.get("/state")[1])
                assert yes["state"] == again["state"] and "gone or accepted" in (yes["stops"]["since"] or ""), yes["stops"]["since"]
            also = [g for g in again["stops"]["groups"] if g["who"] == "also_offered"]
            want = table.stops(N.read(working) or {}).get("also_offered") or []
            assert len(also) == (1 if want else 0) and (not also or (also[0]["count"] == len(want) and also[0]["title"].startswith("Also offered")))
            assert [g["who"] for g in again["stops"]["groups"]][-1:] == ["also_offered"] or not also  # said last, after every open group


def test_another_design_is_listed_opened_and_served_from_then_on():
    """GET /designs lists the folders under work/ (to DESIGNS_DEPTH) whose name is their structure's own, newest first, a search narrowing them; work/grove and a folder of another
    name are never listed. POST /open {"path"} serves that design from then on, with the same token: its state, model and moves. A path outside work/, too deep or not listed is
    refused in words. A move made after opening lands in the opened folder, never the first."""
    with tempfile.TemporaryDirectory() as tmp:
        first = _started(tmp)
        work = Path(tmp) / "work"
        for rel in ["first/posts", "second/posts", "a/b/posts", "deep/a/b/posts", "grove/posts", "renamed/other"]:
            shutil.copytree(first, work / rel)
        time.sleep(0.05)
        (work / "second" / "posts" / "journal.jsonl").touch()  # the newest
        serve._DESIGNS_KEPT.clear()
        with Served(work / "first" / "posts") as s:
            s.server.box["work"] = work
            s.live.work_base = work
            assert s.get("/designs", token=False)[0] == 403  # guarded as every request is
            listed = json.loads(s.get("/designs")[1])
            assert [d["path"] for d in listed["designs"]][0] == "second/posts" and sorted(d["path"] for d in listed["designs"]) == ["a/b/posts", "first/posts", "second/posts"], listed
            assert listed["open"] == "first/posts" and listed["count"] == 3 and all(d["name"] == "posts" and d["changed"] for d in listed["designs"])
            assert [d["path"] for d in json.loads(s.get("/designs?q=second")[1])["designs"]] == ["second/posts"]
            some = json.loads(s.get("/designs?most=1")[1])
            assert len(some["designs"]) == 1 and some["count"] == 3 and some["designs"][0]["moves"] == 0 and some["designs"][0]["grown"] is False, some  # the newest at once; moves and grown tell copies apart
            assert json.loads(s.get("/state")[1])["opened"] == "first/posts"
            for path, code in [("../working/posts", 400), ("renamed/other", 400), ("grove/posts", 403), ("deep/a/b/posts", 400), ("nowhere/posts", 404), (str(first), 400)]:
                got, out = s.post("/open", {"path": path})
                assert got == code and out["ok"] is False and out["answer"] and str(tmp) not in out["answer"], (path, got, out)
            assert s.post("/open", {"path": "second/posts"}, origin="http://example.com")[0] == 403
            journal_of = lambda rel: (work / rel / "journal.jsonl").read_text(encoding="utf-8") if (work / rel / "journal.jsonl").exists() else ""  # noqa: E731
            first_journal = journal_of("first/posts")
            code, out = s.post("/open", {"path": "second/posts"})
            assert code == 200 and out["ok"] and out["path"] == "second/posts", out
            live = s.server.box["live"]
            assert live is not s.live and live.token == s.live.token and live.folder == work / "second" / "posts"
            state = json.loads(s.get("/state")[1])
            assert state["opened"] == "second/posts" and state["state"] == N.state(work / "second" / "posts"), state["opened"]
            assert json.loads(s.get("/model")[1])["model"]["bodies"]
            live.start_judging = False
            code, out = s.post("/move", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200, out
            assert "nudge" in journal_of("second/posts")  # the move landed in the design opened
            assert journal_of("first/posts") == first_journal  # and not in the first
            assert json.loads(s.get("/designs")[1])["open"] == "second/posts"


def test_an_offer_of_several_moves_is_tried_one_by_one_with_the_moves_before_it():
    """/try {"n", "upto": k}: the first k moves of an offer of several alone, from the notes' own commands (numbered by the last look), each through the guard a typed move goes
    through; a k past its moves, or a command the guard refuses, is refused in words and nothing is tried. The folder is never touched."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        whole = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        cmd = lambda rest: f"python -m bower.table nudge {working} {rest}"  # noqa: E731
        whole["offers"] = list(whole.get("offers") or []) + [
            {"n": 900, "command": cmd("P.1 1 0 0 0.05"), "commands": [cmd("P.1 1 0 0 0.05"), cmd("P.1 1 0 0 0.02")], "words": "two nudges", "check": "test.several", "about": ["P.1"]},
            {"n": 901, "command": cmd("P.1 1 0 0 0.05"), "commands": [cmd("P.1 1 0 0 0.05"), cmd("P.1 1 0 0 0.02 && echo x")], "words": "a hostile second", "check": "test.several", "about": ["P.1"]}]
        (working / N.NOTES_FILE).write_text(json.dumps(whole), encoding="utf-8")
        with Served(working) as s:
            before = _files(working)
            s.live.tries.registry = {}
            assert json.loads(s.get("/state")[1])["offers"]["900"]["commands"] == whole["offers"][-2]["commands"]  # what the page lists, one row a move
            code, out = s.post("/try", {"n": 900, "upto": 1})
            assert code == 200 and out["ok"] and out["what"] == "the first move of offer 900's 2: nudge P.1 1 0 0 0.05" and "P.1" in out["ghost"]["lines"], out
            assert str(working) not in out["what"]
            code, out = s.post("/try", {"n": 900, "upto": 2})
            assert code == 200 and out["ok"] and out["what"].startswith("moves 1 to 2 of offer 900's 2: nudge P.1 1 0 0 0.05; nudge P.1 1 0 0 0.02"), out
            code, out = s.post("/try", {"n": 900, "upto": 3})
            assert out["ok"] is False and "offer 900 has 2 moves" in out["answer"], out
            code, out = s.post("/try", {"n": 7777, "upto": 1})
            assert out["ok"] is False and "no offer 7777" in out["answer"], out
            code, out = s.post("/try", {"n": 901, "upto": 2})
            assert code != 200 or out["ok"] is False, out  # the guard of a typed move holds for an offer's moves too
            if s.live.tries.current is not None:
                s.live.tries.cancel(s.live.tries.current.id)
                s.live.tries.current.thread.join(300)
            assert _files(working) == before


def test_take_try_back_and_look_go_through_the_table():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry={})
        n = found["offers"][0]["n"]
        with Served(working) as s:
            before = _files(working)
            s.live.tries.registry = {}  # no voice: the checks in this process alone
            code, out = s.post("/try", {"n": n})
            assert code == 200 and out["ok"] and out["trying"] and _files(working) == before, out
            assert out["ghost"] is not None and "bodies" in out["ghost"] and "lines" in out["ghost"]
            first = out["trying"]
            code, out = s.post("/try", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200 and out["ok"] and "P.1" in out["ghost"]["lines"] and out["ghost"]["bodies"], out
            assert s.live.tries.current.id == out["trying"] != first  # a newer try stops the one before it
            s.live.tries.current.thread.join(300)
            trying = json.loads(s.get("/state")[1])["trying"]
            assert trying["done"] and trying["quick_done"] and [st["check"] for st in trying["stages"]][:3] == ["meetings", "room", "making"], trying
            assert _files(working) == before
            code, out = s.post("/try/cancel", {"id": "try-99"})
            assert code == 200 and out["ok"] is False
            code, out = s.post("/try/cancel", {"id": first}, origin="http://example.com")
            assert code == 403
            code, out = s.post("/ghost", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200 and out["ok"] and "P.1" in out["ghost"]["lines"] and out["ghost"]["bodies"] and _files(working) == before, out
            print(f"    /ghost made in {out['ghost']['made_s']} s")
            code, out = s.post("/ghost", {"move": "nudge ../x P.1 1 0 0 0.05"})
            assert code == 400 and "never names a path" in out["answer"]
            with s.live.long("a move being made, held by the test", serve.SEEN, kind="move"):  # a ghost changes nothing: it is drawn while a move is being made
                assert s.post("/ghost", {"move": "nudge P.1 1 0 0 0.05"})[0] == 200
            shown = json.loads(s.get("/state")[1])["offers"][str(n)]["commands"]  # what the page shows under the number, and sends back with the take
            code, out = s.post("/take", {"n": n, "expect": ["python -m bower.table nudge x P.1 1 0 0 0.05"]})
            assert code == 409 and "numbered again" in out["answer"] and _files(working) == before, out  # another move under that number now: nothing taken
            code, out = s.post("/take", {"n": n, "expect": shown})
            assert code == 200 and out["ok"] and _files(working) != before and out["state"] == N.state(working), out
            assert set(out["changes"]) == {"came", "went", "changed", "waiting", "also", "aside"}, out  # said as the try card says it, the table's words in "answer"; a check asked again said apart
            assert table.journal(working)[-1]["by"] == "hand"  # taken at the page: by a person, never "agent"
            state = json.loads(s.get("/state")[1])
            assert state["answer"] == out["answer"] and state["now"] == out["now"]
            now = out["now"]
            assert now and now["offers"], ("a take's answer ends on offers to press: none would pass the next lines on nothing", now)
            assert "python -m" not in out["answer"] and not any("python -m" in g["title"] for g in state["stops"]["groups"]), out["answer"]  # no shell words in what a move's answer shows, nor in a heading
            read = _now_reads(now, state)
            assert [r["n"] for r in read["rows"]] == [o["n"] for o in now["offers"]] and all(str(r["n"]) in state["offers"] for r in read["rows"]), (read, sorted(state["offers"]))  # each offer in the tail is one the list holds, read as the list reads it
            assert all(r["words"] and "python -m" not in r["words"] for r in read["rows"]) and read["line"] == now["line"] and "undefined" not in json.dumps(read), read
            code, out = s.post("/back")
            assert code == 200 and out["ok"] and out["answer"].startswith("Took back the last change") and _files(working) == before, out
            code, out = s.post("/move", {"move": "sense SN.2 P.1 --at=1.0 --reads=movement"})
            assert code == 200, out
            assert table.journal(working)[-1]["by"] == "hand" and "changes" in out
            s.live.start_judging = False  # the page's look asks for the judging apart; its process counts what it would start, and starts none from a test
            code, out = s.post("/look")
            asked = s.live.judged
            assert code == 200 and out["ok"] and out["answer"].startswith(("Of ", "Nothing", "Yours")), out  # the table's first line leads with what is the designer's
            unjudged = (N.read(working) or {}).get("unjudged")
            assert asked == ([N.state(working)] if unjudged else []), (asked, unjudged)
            state = json.loads(s.get("/state")[1])
            costs = next((g for g in state["stops"]["groups"] if g["who"] == "costs"), None)
            assert costs and all(r.get("accept") and len(r["accept"]) == r["count"] for r in costs["rows"]), costs  # each row the numbers accept takes
            k = costs["rows"][0]["accept"][0]
            assert s.post("/accept", {"n": "1; rm"})[0] == 400 and s.post("/accept", {"n": k, "why": "two\nlines"})[0] == 400 and s.post("/unaccept", {"k": True})[0] == 400
            code, out = s.post("/accept", {"n": k, "why": "the client wants it"})
            assert code == 200 and out["ok"] and table.journal(working)[-1]["by"] == "hand" and table.journal(working)[-1]["did"] == "accept", out
            state = json.loads(s.get("/state")[1])
            yes = next((g for g in state["stops"]["groups"] if g["who"] == "accepted"), {"rows": [[g["who"] for g in state["stops"]["groups"]], state["stops"]["line"], out]})["rows"]
            assert len(yes) == 1 and yes[0]["k"] == 1 and yes[0]["by"] == "hand" and yes[0]["why"] == "the client wants it", yes
            code, out = s.post("/unaccept", {"k": 1})
            assert code == 200 and out["ok"] and table.journal(working)[-1]["did"] == "unaccept", out
            assert not any(g["who"] == "accepted" for g in json.loads(s.get("/state")[1])["stops"]["groups"])


def test_a_post_without_the_token_from_another_page_naming_a_path_or_while_busy_is_refused_in_words():
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            before = _files(working)
            code, out = s.post("/back", token=False)
            assert code == 403 and "no token" in out["answer"] and "another page" in out["answer"], out
            code, out = s.post("/back", token="guess")
            assert code == 403 and "not this server's" in out["answer"]
            code, out = s.post("/back", origin="http://example.com")
            assert code == 403 and "came from http://example.com" in out["answer"], out
            code, out = s.post("/back", origin=False)
            assert code == 403 and "no page" in out["answer"]
            code, out = s.post("/move", {"move": "nudge ../other P.1 1 0 0 0.05"})
            assert code == 400 and "never names a path" in out["answer"], out
            code, out = s.post("/move", {"move": "start somewhere else"})
            assert code == 400 and "this server works in one folder only" in out["answer"], out
            code, out = s.post("/move", {"move": "python -m bower.table nudge x P.1 1 0 0 0.05"})
            assert code == 400 and "give the move alone" in out["answer"]
            code, out = s.post("/move", {"move": "rm -rf"})
            assert code == 400 and "not a move" in out["answer"]
            code, out = s.post("/move", {"move": "nudge P.1 1 0 0 0.05; rm x"})
            assert code == 400 and "never handed to a shell" in out["answer"], out
            code, out = s.post("/back", host="evil.example:%d" % s.live.port)
            assert code == 403 and "addressed to evil.example" in out["answer"], out
            code, out = s.get("/state", host="evil.example:%d" % s.live.port)
            assert code == 403 and b"addressed to evil.example" in out
            code, out = s.get("/", token=False, host="evil.example:%d" % s.live.port)
            assert code == 403
            code, out = s.post("/move", {"move": "x" * (70 * 1024)})
            assert code == 413 and "at most 64 KB" in out["answer"], out
            most, serve.MOVES_MOST = serve.MOVES_MOST, 1
            try:
                with s.live.long("a move being made, held by the test", serve.SEEN, kind="move"):  # as many moves as may wait: one more is refused
                    code, out = s.post("/back")
                    assert code == 409 and out["answer"].startswith("busy"), out
                    assert json.loads(s.get("/state")[1])["busy"] is True
            finally:
                serve.MOVES_MOST = most
            assert _files(working) == before


def test_a_server_started_under_one_name_takes_an_offer_written_under_another_and_says_no_absolute_path():
    import os

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry={})  # its offers name the folder by its absolute path
        offer = next(o for o in found["offers"] if str(working) in o["command"])
        name = os.path.relpath(working) if not Path(os.path.relpath(working)).is_absolute() else str(working)
        with Served(name) as s:
            assert str(s.live.folder) == name
            code, out = s.post("/try", {"n": offer["n"]})
            assert code == 200 and out["ok"], out
            code, out = s.post("/take", {"n": offer["n"]})
            assert code == 200 and out["ok"], out
            raw = s.get("/state")[1].decode("utf-8")
            state = json.loads(raw)
            if name != str(working):
                assert str(working.resolve()) not in out["answer"] and json.dumps(str(working.resolve()))[1:-1] not in raw
            assert state["offers"], "a take leaves the offers numbered: an empty list would pass the next lines on nothing"
            assert all("python -m bower.table" not in o["words"] for o in state["offers"].values()), [o["words"] for o in state["offers"].values() if "python -m" in o["words"]]
            assert all(str(working.resolve()) not in o["words"] and name not in o["words"] for o in state["offers"].values())  # no folder path in an offer's words
            assert all(not o["words"].rstrip().endswith(":") for o in state["offers"].values())
            assert all("python -m bower.table" in c for o in state["offers"].values() for c in o["commands"] if c)
            assert state["journal"] and all("at" in e for e in state["journal"]), state["journal"][-1]


PAGE_READS = r"""
import { readFileSync } from "node:fs";
const L = await import(process.argv[2]);
const said = JSON.parse(readFileSync(process.argv[3], "utf8"));
const out = {};
const model = L.modelFrom(said.model);
out.handles = (model && model.handles || []).length;
out.plants = (model && model.plants || []).length;
out.taken = (model && model.taken || []).length;
out.coverLabels = ((model && model.bodies) || []).filter((b) => b.kind === "cover").map((b) => L.infoFrom({ ...said.state, model })[b.id].label);
out.bodies = (model && model.bodies || []).length;
out.through = ((model && model.bodies) || []).map((b) => L.throughOf(b, model).length).reduce((a, b) => a + b, 0);
const info = L.infoFrom({ ...said.state, model });
out.labelled = Object.keys(info).length;
out.rows = said.state.stops.groups.flatMap((g) => g.rows.map(L.rowWords));
out.offers = Object.values(said.state.offers).map((o) => L.offerParts(o).words);
out.busy = L.busyLine(said.state);
out.wants = L.wantsInOrder(said.state.wants).length;
const t = said.state.trying;
out.stages = t.stages.map(L.stageLine).concat(t.stages.map(L.stageMood));
out.stageRows = t.stages.flatMap(L.stageRows).map((r) => r.text + r.cures.map((c) => " / " + c.words).join(""));
out.foot = L.tryingLine(t, 12);
console.log(JSON.stringify(out));
"""


WORK_READS = r"""
import { readFileSync } from "node:fs";
const L = await import(process.argv[2]);
const said = JSON.parse(readFileSync(process.argv[3], "utf8"));
const w = said.state.work;
console.log(JSON.stringify({ work: L.workLine(w), workMine: L.workLine(w, (j) => j.kind === "model"), nothing: L.workLine({ doing: w.doing, waiting: [] }),
  gone: L.workLine({ doing: { ...w.doing, gone: true }, waiting: w.waiting }) }));
"""


def _page_reads(answers: dict, script: str | None = None) -> dict:
    """What the live page's own functions (bower/live.html's live block) make of these answers, under node."""
    import os
    import subprocess
    import tempfile as _t

    page = (REPO / "bower" / "live.html").read_text(encoding="utf-8")
    block = page[page.index("/* live: begins */"):page.index("/* live: ends */")]
    with _t.TemporaryDirectory() as tmp:
        live, reads, said = Path(tmp) / "live.mjs", Path(tmp) / "reads.mjs", Path(tmp) / "said.json"
        live.write_text(block, encoding="utf-8")
        reads.write_text(script or PAGE_READS, encoding="utf-8")
        said.write_text(json.dumps(answers), encoding="utf-8")
        run = subprocess.run(["node", str(reads), live.resolve().as_uri(), str(said)], capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stderr
        return json.loads(run.stdout)


def test_the_page_reads_the_server_s_own_answers_and_the_stub_is_shaped_as_they_are():
    """The page and the server, each tested against a shape of its own, can drift apart (the handles beside the model were once never read): here the page's functions read the real answers, and the stub the page is tried against is held to their keys."""
    from test_report import STATE as STUB_STATE, _trying_now, model_answer

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        found = table.look(working, a_book(), registry={})
        with Served(working) as s:
            s.live.tries.registry = {}
            code, tried = s.post("/try", {"n": found["offers"][0]["n"]})
            assert code == 200 and set(tried) == {"ok", "trying", "what", "ghost", "state"}, tried
            s.live.tries.current.thread.join(300)
            model = json.loads(s.get("/model")[1])
            state = json.loads(s.get("/state")[1])
        assert set(model) == set(model_answer()), (sorted(model), sorted(model_answer()))
        assert set(state) == set(STUB_STATE) | {"trying"}, sorted(set(state) ^ (set(STUB_STATE) | {"trying"}))
        stub_try = _trying_now({"n": 1, "at": 0.0, "what": "x", "cancelled": False}, now=99.0)["trying"]
        assert set(stub_try) <= set(state["trying"]) and set(stub_try["stages"][0]) <= set(state["trying"]["stages"][0]) | {"failed"}, (sorted(stub_try), sorted(state["trying"]))
        reads = _page_reads({"model": model, "state": state})
        assert reads["handles"] == len(model["handles"]) > 0, reads  # the view gets the handles the server sends beside the model
        assert reads["plants"] == len(model["plants"]), reads  # and the plants, so a click on a cover says whose it is
        assert reads["taken"] == len(model["taken"]) > 0 and all(b["id"].split(":")[0] in model["taken"] for b in model["model"]["bodies"] if b["kind"] == "timber"), reads  # and every name in use, so a move begun at the page is named the next free one
        taxa = {p["id"]: p.get("taxon") for p in model["plants"]}
        assert all(any(f"{pid}, {taxon}" in label for pid, taxon in taxa.items()) for label in reads["coverLabels"]), reads["coverLabels"][:3]
        planted = {b["of"] for b in model["model"]["bodies"] if b["kind"] == "plant"}
        empty = [b for b in model["beds"] if b["of"] not in planted]
        assert reads["bodies"] == len(model["model"]["bodies"]) + len(empty) and reads["labelled"] == reads["bodies"], (reads["bodies"], len(empty))  # every bed drawn, a planted one by the model's own marker
        assert len(model["beds"]) == len(table.read(working).beds) and all(b["kind"] == "plant" and b["positions"] for b in model["beds"])
        assert all("came_cures" in st and "came_looking" in st for st in state["trying"]["stages"] if st["state"] == "said" and not st.get("failed")), state["trying"]["stages"]  # each row that came carries its cures, read by stageRows
        assert reads["through"] >= sum(1 for b in model["model"]["bodies"] if b["kind"] == "cable") and set(model["on"]) >= {c["id"] for c in table.read(working).cables}, reads  # a cable reaches the timber it is on
        words = reads["rows"] + reads["offers"] + reads["stages"] + reads["stageRows"] + [reads["foot"], reads["busy"]]
        assert all(isinstance(w, str) for w in words) and not any("undefined" in w or "[object" in w for w in words), words
        assert reads["stages"][:3] == [line for line in reads["stages"][:3] if line.startswith(("Where timbers meet", "Room", "The maker's"))]


HOSTILE = "<img src=x onerror=alert(1)>"
STUB = r"""
const made = [];
function node(tag){ const n = {tag, children: [], className: '', listeners: {}, appendChild(c){ this.children.push(c); }, addEventListener(k, f){ this.listeners[k] = f; } };
  Object.defineProperty(n, 'textContent', {set(v){ n.text = v; }, get(){ return n.text; }});
  Object.defineProperty(n, 'innerHTML', {set(v){ throw new Error('innerHTML set: ' + v); }});
  made.push(n); return n; }
const kept = {};
globalThis.document = {createElement: node, getElementById(id){ if (!['name', 'line', 'busy', 'groups', 'answer'].includes(id)) return null; return kept[id] || (kept[id] = Object.assign(node('div'), {replaceChildren(...c){ this.children = c; }})); }};
globalThis.location = {search: ''};
"""


def test_the_plain_page_puts_text_from_the_design_in_as_text_only():
    import re
    import shutil
    import subprocess

    page = serve.PLAIN
    for writer in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "onclick="):
        assert writer not in page, writer
    assert '<script nonce="__NONCE__">' in page
    node = shutil.which("node")
    if node is None:
        print("    (node is not on the path: the page's script was read, not run)")
        return
    script = re.search(r'<script nonce="__NONCE__">(.*?)</script>', page, re.S).group(1)
    state = {"name": HOSTILE, "busy": False, "stops": {"line": HOSTILE, "groups": [{"title": HOSTILE, "count": 1, "rows": [
        {"short": HOSTILE, "count": 1, "about": [HOSTILE], "check": HOSTILE, "word": "no", "text": HOSTILE, "offers": [1]}]}]},
        "offers": {"1": {"words": HOSTILE, "commands": [], "check": HOSTILE}}}
    run = STUB + script + "\nshow(" + json.dumps(state) + ");\nconst texts = made.map(n => n.text).filter(t => t !== undefined);\n" \
        "if (!texts.some(t => t.includes('<img src=x onerror=alert(1)>'))) throw new Error('not shown as text');\nconsole.log('text nodes', texts.length);\n"
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "page.js"
        f.write_text(run, encoding="utf-8")
        done = subprocess.run([node, str(f)], capture_output=True, text=True)
    assert done.returncode == 0 and "text nodes" in done.stdout, done.stderr


ORDER_READS = r"""
const L = await import(process.argv[2]);
const said = JSON.parse((await import("node:fs")).readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify(L.orderLines(said.order)));
"""


def test_the_order_of_putting_up_is_the_assembly_voice_s_kept_answer_read_by_the_page():
    """The assembly voice's real answer, kept beside the folder as the voices keep it, through the server's /state, read by the page's own orderLines: one line a lift, in the check's words, with its timbers."""
    import subprocess

    from bower import assembly, voices

    from bower import book as books
    from test_assembly import FIGURES

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        with Served(working) as s:  # no answer kept yet: no order said
            assert json.loads(s.get("/state")[1])["order"] is None
        standing = Path(tmp) / "standing.json"  # the test's own book of standing figures, so the voice gives an order on a clean copy too
        standing.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's standing", "figures": {k: {"value": v, "unit": "a test's", "status": "guess", "source": "made up for a test", "read": False} for k, v in FIGURES.items()}}), encoding="utf-8")
        was, assembly.S.BOOK_PATH = assembly.S.BOOK_PATH, standing
        try:
            answer = assembly.answer(working)
        finally:
            assembly.S.BOOK_PATH = was
        voices.file_of(working, "assembly").write_text(json.dumps(answer), encoding="utf-8")
        steps = next((n["figures"]["steps"] for n in answer["notes"] if n.get("check") == assembly.CHECK and isinstance((n.get("figures") or {}).get("steps"), list)), None)
        assert steps, answer["notes"]
        with Served(working) as s:
            state = json.loads(s.get("/state")[1])
        page = (REPO / "bower" / "live.html").read_text(encoding="utf-8")
        block = page[page.index("/* live: begins */"):page.index("/* live: ends */")]
        live, reads, said = Path(tmp) / "live.mjs", Path(tmp) / "reads.mjs", Path(tmp) / "said.json"
        live.write_text(block, encoding="utf-8")
        reads.write_text(ORDER_READS, encoding="utf-8")
        said.write_text(json.dumps(state), encoding="utf-8")
        run = subprocess.run(["node", str(reads), live.resolve().as_uri(), str(said)], capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stderr
        read = json.loads(run.stdout)
        assert state["order"]["fresh"] and len(read["lines"]) == len(steps) > 0, read
        assert [x["pieces"] for x in read["lines"]] == [list(st["pieces"]) for st in steps]  # the timbers a lift lights are the check's own
        for k, x in enumerate(read["lines"]):
            assert x["words"] and not x["words"][0].isdigit() and all(p in x["words"] for p in steps[k]["pieces"]), x  # its own sentence, its number taken off (the list numbers it)
        assert str(Path(working).resolve()) not in run.stdout


BENCH_READS = r"""
const L = await import(process.argv[2]);
const said = JSON.parse((await import("node:fs")).readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify(L.orderLines(said.order).lines.map((x) => x.bench)));
"""


def test_a_lift_made_in_the_shop_says_the_order_its_timbers_are_laid_on_the_bench_read_by_the_page():
    """The assembly voice's real answer for a shop piece of three lapped timbers (a beam between two posts that stand on opposite faces of it), through /state, read by the page's own orderLines:
    one line a timber in the bench order, each lighting the timbers down by then, and the check's sentence about the beam's notches facing opposite ways beside the beam."""
    import subprocess

    from bower import assembly, structure, voices
    from bower import book as books
    from test_assembly import FIGURES, a_beam_before_two_posts

    s = a_beam_before_two_posts(y2=-0.08)
    for f, at in zip(s.feet, ([0.0, 0.08, 0.0], [3.0, -0.08, 0.0])):
        f["at_m"] = at
    with tempfile.TemporaryDirectory() as tmp:
        frozen = Path(tmp) / "frozen" / s.name
        structure.write(s, frozen)
        working = Path(tmp) / "working" / "between"
        table.start(frozen, working)
        standing = Path(tmp) / "standing.json"
        standing.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's standing", "figures": {k: {"value": v, "unit": "a test's", "status": "guess", "source": "made up for a test", "read": False} for k, v in FIGURES.items()}}), encoding="utf-8")
        was, assembly.S.BOOK_PATH = assembly.S.BOOK_PATH, standing
        try:
            answer = assembly.answer(working)
        finally:
            assembly.S.BOOK_PATH = was
        voices.file_of(working, "assembly").write_text(json.dumps(answer), encoding="utf-8")
        benches = [x["bench"] for n in answer["notes"] for x in ((((n.get("figures") or {}).get("laps") or {}).get("shop")) or []) if isinstance(x.get("bench"), dict)]  # kept on the order's note
        assert benches and benches[0]["order"], [n["text"] for n in answer["notes"]]  # a bench order to read: none would pass the rest on nothing
        with Served(working) as srv:
            state = json.loads(srv.get("/state")[1])
        page = (REPO / "bower" / "live.html").read_text(encoding="utf-8")
        live, reads, said = Path(tmp) / "live.mjs", Path(tmp) / "reads.mjs", Path(tmp) / "said.json"
        live.write_text(page[page.index("/* live: begins */"):page.index("/* live: ends */")], encoding="utf-8")
        reads.write_text(BENCH_READS, encoding="utf-8")
        said.write_text(json.dumps(state), encoding="utf-8")
        run = subprocess.run(["node", str(reads), live.resolve().as_uri(), str(said)], capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stderr
        lines = [b for b in json.loads(run.stdout) if b]
        assert len(lines) == 1 and [b["piece"] for b in lines[0]] == benches[0]["order"] and benches[0]["order"] in (["P1", "B", "P2"], ["P2", "B", "P1"]), (lines, benches[0]["order"])  # B can never be laid after both posts
        assert [b["down"] for b in lines[0]] == [benches[0]["order"][:k + 1] for k in range(3)]  # each step lights itself and the timbers already down
        beam = next(b for b in lines[0] if b["piece"] == "B")
        assert beam["said"].startswith("B's notches for MT.1 and MT.2 face opposite ways") and "In this order it goes onto" in beam["said"], beam
        assert beam["words"].startswith("B onto ") and all(not b["said"] for b in lines[0] if b["piece"] != "B")


def test_an_offer_s_words_lose_its_command_whatever_stands_before_it():
    cmd = "python -m bower.table join work\\pw\\a MT.P.1+Q.1.1 P.1@2.635 Q.1@2.635 --what=lap"
    did = "Accepted the cost of facade (a lorry load to arrange): it needs a low-loader. To take the yes back: python -m bower.table unaccept work\\pw\\a 53. Kept beside it."
    assert serve.no_commands(did) == "Accepted the cost of facade (a lorry load to arrange): it needs a low-loader. Kept beside it.", serve.no_commands(did)  # the journal's words as the page shows them: no command, no folder
    assert serve.offer_words(f"State what this meeting is: a lap. The choice is the designer's to change. {cmd}", [cmd]) == "State what this meeting is: a lap. The choice is the designer's to change."
    assert serve.offer_words(f"Move it 42 mm: {cmd}", [cmd]) == "Move it 42 mm"
    assert serve.offer_words(f"Give P.bench as a box. {cmd.replace('work', 'other')}", [cmd]) == "Give P.bench as a box."  # listed otherwise: cut where the command starts
    assert serve.offer_words("Grow it (a heavy job of some minutes)", []) == "Grow it (a heavy job of some minutes)"


def test_the_grown_stems_are_read_on_asking_said_stale_when_grown_from_another_state_and_missing_said():
    from test_report import STEMS
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        stems = Path(tmp) / "stems.json"
        phase = {"phase": "y5", "year": 5, "day": 1760, "counts": {"stems": 1, "points": 2}, "stems": [{"plant": "p1", "order": 0, "points": [[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]]}]}
        was = serve.stems_path
        serve.stems_path = lambda folder: stems
        try:
            with Served(working) as s:
                assert s.get("/stems?phase=y5", token=False)[0] == 403  # guarded as /model is
                code, out = s.get("/stems?phase=y5")
                out = json.loads(out)
                assert code == 200 and out["ok"] is False and out["missing"] and out["answer"] == serve.NO_STEMS, out  # no run kept stems: said, nothing drawn
                stems.write_text(json.dumps({"what": "w", "of": N.state(working), "run": "as_modelled", "frame": "design", "not_drawn": ["the low and high runs", "thickness", "leaves"], "phases": [phase]}), encoding="utf-8")
                out = json.loads(s.get("/stems?phase=y5")[1])
                assert out["ok"] and out["stale"] is False and out["phase"] == phase and out["phases"] == ["y5"] and "says" not in out, out
                stems.write_text(json.dumps({"what": "w", "of": "an earlier state", "run": "as_modelled", "frame": "design", "not_drawn": ["leaves"], "phases": [phase]}), encoding="utf-8")
                out = json.loads(s.get("/stems?phase=y5")[1])
                assert out["stale"] is True and out["says"] == serve.STALE_STEMS and "python" not in out["says"], out
                assert set(out) == set(STEMS), (sorted(out), sorted(STEMS))  # the page's stub answers as the server does
                out = json.loads(s.get("/stems?phase=y3")[1])
                assert out["ok"] is False and "has y5" in out["answer"], out  # only the run's own phases
                assert s.get("/stems?phase=../x")[0] == 400
        finally:
            serve.stems_path = was


ADDRESS_READS = r"""
import { readFileSync } from "node:fs";
const L = await import(process.argv[2]);
const said = JSON.parse(readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify(said.asks.map(([path, extra]) => L.tokenUrl(path, said.token, extra || ""))));
"""


def test_every_address_the_page_asks_is_built_as_the_page_builds_it_and_answered():
    """The page's own tokenUrl builds each address (this test's get() once added "&" itself, so /stems answered 403 on the page and 200 here): /stems with its phase, /model,
    /state with since, /taxa; and each is let through the token guard (not 403), the stems one as the server's own stems answer."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        was = serve.stems_path
        serve.stems_path = lambda folder: Path(tmp) / "no-stems.json"
        try:
            with Served(working) as s:
                asks = [["/stems?phase=y1"], ["/model"], ["/state", "&since=x1"], ["/state"], ["/taxa"]]
                urls = _page_reads({"token": s.live.token, "asks": asks}, ADDRESS_READS)
                codes = {u: s.get(u, token=False)[0] for u in urls}
                assert all(c == 200 for c in codes.values()), codes
                out = json.loads(s.get(urls[0], token=False)[1])
                assert out["ok"] is False and out["answer"] == serve.NO_STEMS, out
                assert s.get("/stems?phase=y1?t=" + s.live.token, token=False)[0] == 403  # the address the page once built
        finally:
            serve.stems_path = was
    page = (REPO / "bower" / "live.html").read_text(encoding="utf-8")
    script = page[page.index("/* live: ends */"):]
    asked = re.findall(r"fetch\(withToken\(([^)]*)\)", script)
    assert len(asked) == script.count("fetch("), asked  # every request goes through withToken
    paths = {re.match(r"""[`"']([^`"'?$]*)""", a).group(1) if re.match(r"""[`"']""", a) else a for a in asked}
    assert {"/stems", "/model", "/state", "/taxa"} <= paths, paths  # the GETs this test asks; the rest are the POSTs, by the path given (post_words' guarded paths)


def test_a_check_with_no_answer_is_said_to_be_worked_on_only_while_a_process_asks_it():
    """/state stops.unanswered[i].asking: whether a process is in fact asking that check of the design as it stands (voices.asking). A check the table says "has not finished for
    this change" that nothing asks is not marked as working on the page (the page said so for as long as one waited)."""
    from bower import voices
    busy_line = "import { readFileSync } from 'node:fs'; const L = await import(process.argv[2]); console.log(JSON.stringify(L.busyLine(JSON.parse(readFileSync(process.argv[3], 'utf8')).state)));"
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        whole = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        whole["notes"].append({"check": "voice.plants", "voice": "plants", "about": [], "says": "unknown", "text": "The check of plants has not finished.", "unanswered": "waiting",
                               "left_out": 1, "left_out_checks": ["plants.reach"]})
        (working / N.NOTES_FILE).write_text(json.dumps(whole), encoding="utf-8")
        with Served(working) as s:
            s.live.start_judging = False
            state = json.loads(s.get("/state")[1])
            u = state["stops"]["unanswered"]
            assert [x["voice"] for x in u] == ["plants"] and u[0]["asking"] is False and u[0]["tool_changed"] is False and state["busy"] is False, (u, state["busy"])  # no answer kept: not the tool's change
            assert _page_reads({"state": state}, busy_line) == "", _page_reads({"state": state}, busy_line)  # nothing working on it: no working mark
            voices._asking_file(working, "plants").write_text(json.dumps({"of": N.state(working), "began": time.time()}), encoding="utf-8")
            state = json.loads(s.get("/state")[1])
            assert state["stops"]["unanswered"][0]["asking"] is True and state["busy"] is True, state["stops"]["unanswered"]
            busy = _page_reads({"state": state}, busy_line)
            assert busy == f"Still working: the check of {state['stops']['unanswered'][0]['named']} has not finished yet.", busy


REAL_STEMS = REPO / "work" / "pl11" / "hedgescreen-pl11"  # a working copy whose growth run kept its stems (drawings-in-code/scenes/hedgescreen-pl11/bonds/stems.json); not in git: skipped, and said
SEGMENTS_READS = r"""
import { readFileSync } from "node:fs";
const V = await import(process.argv[2]);
const said = JSON.parse(readFileSync(process.argv[3], "utf8"));
const sets = V.stemSegments(said.stems, said.plants);
const t0 = Date.now(), tubes = V.stemTubes(said.stems, said.plants), took = Date.now() - t0;
console.log(JSON.stringify({ segments: sets.reduce((t, x) => t + x.pos.length / 6, 0), order0: sets.filter((x) => x.order0).reduce((t, x) => t + x.pos.length / 6, 0), sets: sets.length,
  tubes: tubes.length, triangles: tubes.reduce((t, x) => t + x.indices.length / 3, 0), tube_ms: took }));
"""


def test_the_real_stems_of_a_grown_folder_are_served_phase_by_phase_and_drawn_as_lines():
    """On a copy of a folder whose growth run kept its stems: /stems answers each of the run's phases as the file holds it (its counts), not stale where the run is of this state; the
    view's stemSegments makes one line segment for each pair of points along a stem. Prints the time each phase took and the segments at the last phase."""
    import subprocess

    if not (REAL_STEMS / "structure.json").exists() or not serve.stems_path(REAL_STEMS).exists():
        print(f"    skipped: no {REAL_STEMS.name} working copy or no stems kept by its growth run here")
        return
    whole = json.loads(serve.stems_path(REAL_STEMS).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / REAL_STEMS.name
        shutil.copytree(REAL_STEMS, working)
        assert serve.stems_path(working) == serve.stems_path(REAL_STEMS)  # by the structure's own name, wherever the copy is
        with Served(working) as s:
            s.live.start_judging = False
            took, last = [], None
            for p in whole["phases"]:
                t0 = time.time()
                code, raw = s.get(f"/stems?phase={p['phase']}")
                took.append(f"{p['phase']} {time.time() - t0:.2f} s, {len(raw) // 1024} KB")
                out = json.loads(raw)
                assert code == 200 and out["ok"] and out["phase"]["counts"] == p["counts"] and len(out["phase"]["stems"]) == p["counts"]["stems"], (p["phase"], out.get("answer"))
                assert out["stale"] is (whole["of"] != N.state(working)) and out["phases"] == [x["phase"] for x in whole["phases"]], out["stale"]
                last = out
    plants = sorted({x["plant"] for x in last["phase"]["stems"]})
    with tempfile.TemporaryDirectory() as tmp:
        reads, said = Path(tmp) / "reads.mjs", Path(tmp) / "said.json"
        reads.write_text(SEGMENTS_READS, encoding="utf-8")
        said.write_text(json.dumps({"stems": last["phase"]["stems"], "plants": plants}), encoding="utf-8")
        run = subprocess.run(["node", str(reads), (REPO / "bower" / "view3d.mjs").resolve().as_uri(), str(said)], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    seg = json.loads(run.stdout)
    stems = last["phase"]["stems"]
    assert seg["segments"] == sum(max(len(x["points"]) - 1, 0) for x in stems), seg  # each stem of n points gives n - 1 segments
    print(f"    /stems: {'; '.join(took)}; at {last['phase']['phase']}: {seg['segments']} line segments ({seg['order0']} of stems from the bed, drawn instead as {seg['tubes']} solid tubes of {seg['triangles']} triangles, made in {seg['tube_ms']} ms), {seg['sets']} sets; the run "
          f"{'is' if not last['stale'] else 'is not'} of this state")


REAL_GROWN = REPO /"work" / "live" / "hedgescreen"  # a working copy whose state the growth run in drawings-in-code/scenes/hedgescreen/bonds is of (not in git: skipped, and said, where it is not here)


def test_the_model_s_grown_layer_follows_a_look_on_a_real_grown_folder():
    """On a real folder grown by the simulator: the model made before its notes held the grown run (they are taken out here, as a look before the run left them) gives no grown
    supports; after Look again, once the plants check has answered, /model gives every support of the grown run, with its points. The model is kept by the design's state AND by what
    the checks have said of it, so a look that changes only the notes makes it again (the page once kept the old model, and the grown switch never showed)."""
    bonds = REPO.parent / "drawings-in-code" / "scenes" / "hedgescreen" / "bonds" / "bonds.json"
    if not (REAL_GROWN / N.NOTES_FILE).exists() or not bonds.exists():
        print(f"    skipped: no {REAL_GROWN.name} working copy or no growth run beside it here")
        return
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "hedgescreen"
        shutil.copytree(REAL_GROWN, working)
        if json.loads(bonds.read_text(encoding="utf-8")).get("of") != N.state(working):
            print("    skipped: the growth run beside it is of another state of the folder")
            return
        whole = json.loads((working / N.NOTES_FILE).read_text(encoding="utf-8"))
        grown = sum(1 for n in whole["notes"] if n.get("check") == serve.GROWN_COVER)
        if not grown:
            print(f"    skipped: {REAL_GROWN.name}'s notes hold no grown run now (looked again since, and the plants check has not given it)")
            return
        whole["notes"] = [n for n in whole["notes"] if n.get("check") != serve.GROWN_COVER]
        (working / N.NOTES_FILE).write_text(json.dumps(whole), encoding="utf-8")
        with Served(working) as s:
            before = json.loads(s.get("/state")[1])["model_state"]
            assert json.loads(s.get("/model")[1])["grown"]["supports"] == []
            s.live.start_judging = False
            assert s.post("/look")[0] == 200
            for _ in range(60):  # the plants check answers apart: asked again until it has, at most this many times
                m = json.loads(s.get("/model")[1])
                if m["grown"]["supports"]:
                    break
                time.sleep(5)
            after = json.loads(s.get("/state")[1])["model_state"]
        supports = m["grown"]["supports"]
        assert len(supports) == grown == 18 and all(len(x["points"]) >= 2 and x["phases"] for x in supports), (len(supports), grown)
        assert after != before and after.split(":")[0] == before.split(":")[0], (before, after)  # the same design, what was said of it changed: the page fetches the model again


def test_the_grown_layer_is_the_plants_check_s_own_note_of_each_support():
    said = [{"plant": "p1", "run": "as_modelled", "kind": "no_way_on", "years": [1, 3], "words": "Of p1 at c1, the simulator had a stem find no way on there.", "in_text": False},
            {"plant": "p1", "run": "low", "kind": "stopped", "years": [2, 2]}]  # an entry with no words is not one to say
    note = {"check": "grown.cover", "about": ["c1", "p1"], "says": "fine", "text": "c1 ...", "figures": {"support": "nowhere", "length_m": 2.0, "plants": ["p1"],
            "by_phase": {"y5": {"year": 5, "as_modelled_m": 1.5, "low_m": 0.9, "high_m": 1.8}, "y1": {"year": 1, "as_modelled_m": 0.2, "low_m": 0.1, "high_m": 0.2}},
            "falls": [{"run": "as_modelled", "plant": "p1", "from_phase": "y5", "phase": "y10", "from_m": 1.5, "to_m": 0, "why": ["trim_to_bounds"], "words": "p1's stem on c1 was trimmed back to its bounds."}],
            "simulator_said": said}}
    with tempfile.TemporaryDirectory() as tmp:
        g = serve.grown_of([note, {"check": "plants.cover", "figures": {}}], table.read(_started(tmp)))
    assert len(g) == 1 and [p["phase"] for p in g[0]["phases"]] == ["y1", "y5"] and g[0]["points"] == [] and g[0]["falls"][0]["why"] == ["trim_to_bounds"], g  # year order; a support the design does not hold is drawn as nothing
    assert g[0]["falls"][0]["words"] == "p1's stem on c1 was trimmed back to its bounds." and g[0]["said"] == said[:1], g  # the fall's words and what the simulator said, passed through as the note gives them


def test_a_take_taken_back_carries_the_table_s_own_fields_to_the_page():
    """The table's TableError of a take taken back carries {"taken_back", "keep_n"}: the move's process passes them on, so "keep it anyway" is offered from keep_n alone."""
    was = serve.child_answer

    def taken_back(spec):
        error = table.TableError("offer 4 was taken back: after it, a check says no of what it touched")
        error.fields = {"taken_back": 4, "keep_n": spec.get("keep_n")}
        raise error
    serve.child_answer = taken_back
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for keep_n in (4, None):
                answers = Path(tmp) / f"a{keep_n}.jsonl"
                serve._child([str(answers), json.dumps({"keep_n": keep_n})])
                out = json.loads(answers.read_text(encoding="utf-8"))
                assert out == {"error": "offer 4 was taken back: after it, a check says no of what it touched", "fields": {"taken_back": 4, "keep_n": keep_n}}, out
    finally:
        serve.child_answer = was


def test_what_a_move_touched_is_read_from_its_journal_entry():
    bolt = {"did": "join", "thing": "B2a.bound", "lines": {}, "things": {"B2a.bound": {"kind": "meetings", "was": {"joins": [{"line": "T2"}, {"line": "B2a"}]}, "now": {"joins": [{"line": "T2"}, {"line": "B2a"}], "with": "M10"}}}}
    two = {"did": "string, then plant", "thing": "", "steps": [{"did": "string", "cable": "T1.c2"}, {"did": "plant", "things": {"n1": {"kind": "plants"}}}]}
    assert serve.touched_of([bolt]) == {"B2a.bound", "T2", "B2a"} and serve.touched_of([two]) == {"T1.c2", "n1"} and serve.touched_of([]) == set()


NOW_READS = r"""
const L = await import(process.argv[2]);
const said = JSON.parse((await import("node:fs")).readFileSync(process.argv[3], "utf8"));
const p = L.nowParts(said.now, said.state);
console.log(JSON.stringify({ ...p, rows: p.rows.map((r) => ({ n: r.n, words: L.offerParts(r.offer).words, mark: L.offerMark(r.offer) })) }));
"""


def _now_reads(now: dict, state: dict) -> dict:
    """What the live page's own nowParts makes of a move's answer's tail and the state beside it, under node."""
    import subprocess

    page = (REPO / "bower" / "live.html").read_text(encoding="utf-8")
    block = page[page.index("/* live: begins */"):page.index("/* live: ends */")]
    with tempfile.TemporaryDirectory() as tmp:
        live, reads, said = Path(tmp) / "live.mjs", Path(tmp) / "reads.mjs", Path(tmp) / "said.json"
        live.write_text(block, encoding="utf-8")
        reads.write_text(NOW_READS, encoding="utf-8")
        said.write_text(json.dumps({"now": now, "state": state}), encoding="utf-8")
        run = subprocess.run(["node", str(reads), live.resolve().as_uri(), str(said)], capture_output=True, text=True, encoding="utf-8")
        assert run.returncode == 0, run.stderr
        return json.loads(run.stdout)


def test_the_notes_whose_ways_out_are_still_looked_for_are_the_table_s_own_group_under_plain_words():
    from bower import meetings

    found = {"of": "s1", "notes": [
        {"check": "room.spans", "says": "no", "about": ["S8", "B5"], "text": "S8 runs through B5.", "moves": [], meetings.CURES_KEY: meetings.CURES_NOT_YET},
        {"check": "making.send", "says": "costs", "about": ["P1"], "text": "A cost.", "accept_n": 1}], "offers": []}
    groups = table.stops(found)
    assert groups["designer_cures_pending"] and not groups["designer_no_move"], groups  # the table's group, one source: the page has no count of its own
    titles = {key: serve.group_title(key, words) for key, words in table.STOPS}
    assert titles["designer_cures_pending"] == "Yours, cures not looked for yet" and not any("python -m" in t for t in titles.values()), titles  # the table's own words, as `look --stops` heads it
    assert not hasattr(serve, "_cures_for_a_look") and not hasattr(serve, "_later_notes")  # the stand-in is gone where the table's group says it
    read = _now_reads(table.now_fields(found, None), {"offers": {}, "stops": {"groups": [{"who": "costs", "rows": [{"accept": [1], "count": 1}]}]}})
    assert read["untried"].startswith("1 of yours has its ways out still being worked out (S8, B5)") and read["costs"] == "1 cost to accept or change" and read["rows"] == [], read
    marked = _now_reads({"line": "x", "offers": [{"n": 4, "words": "Run it on.", "about": ["B1"], "unjudged": False, "tried_before": True}, {"n": 5, "words": "Lap it.", "about": ["B1"], "unjudged": True, "tried_before": False}],
                         "more_offers": 0, "costs": None, "untried": None, "numbered": True}, {"offers": {}})
    assert [r["mark"] for r in marked["rows"]] == ["tried before the last change elsewhere: being tried again", "not yet tried against the other checks"], marked  # each mark the table gives, as the list says it


ROW_READS = r"""
const L = await import(process.argv[2]);
const said = JSON.parse((await import("node:fs")).readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify(said.rows.map((r) => [L.rowWords(r), L.eachLines(r)])));
"""


def test_the_page_folds_and_counts_rows_as_look_stops_does():
    """Notes of one check, kind and short name are one row, as table._row_of folds them for `look --stops`: its count, its names, the figures the book lacks and the ranges its notes
    differ in, said by the page's own rowWords, and it opens to each note. A group's count of what waits on others is its rows."""
    named = {"angle_deg": {"words": "angle off square", "unit": "degrees"}}  # a range is printed only for a figure its check names (figures_said), in the check's words
    notes = [{"check": "making.send", "says": "no", "about": [f"S{k}"], "kind": "hole_off_square", "short": "a hole far off square or long", "figures": {"angle_deg": a, "raw": a * 2},
              "figures_said": named, "text": f"S{k}: a hole {a} degrees off square. The book lacks the drill's longest reach."} for k, a in ((1, 7), (2, 30), (3, 62))]
    notes.append({"check": "making.send", "says": "no", "about": ["S4"], "kind": "other_kind", "short": "a hole far off square or long", "figures": {"angle_deg": 5}, "text": "S4: another kind."})
    found = {"of": "s1", "notes": notes, "offers": []}
    groups = table.stops(found)
    key = next(k for k, _ in table.STOPS if len(groups.get(k) or []) == 4)  # a group by the table's own list of group names, never by shape ("by_words", "unanswered" are not groups)
    rows = serve._rows(groups[key], key)
    assert len(rows) == len(table._row_of(groups[key])) == 2 and [r["count"] for r in rows] == [3, 1], rows  # one kind folded, the other kind alone
    assert rows[0]["about"] == ["S1", "S2", "S3"] and rows[0]["ranges"] == "angle off square: 7 to 62 degrees" and len(rows[0]["each"]) == 3, rows[0]  # the check's own name for the figure; the unnamed "raw" figure is never printed
    assert "ranges" not in rows[1], rows[1]  # a row with no named figure has no ranges, and the page shows none
    read = _page_reads({"rows": rows}, ROW_READS)
    assert read[0][0].startswith("3: a hole far off square or long (S1, S2 and S3)") and read[0][0].endswith("; angle off square: 7 to 62 degrees"), read[0][0]
    assert "angle" not in read[1][0] and "degrees" not in read[1][0], read[1][0]
    assert read[0][1] == ["S1: a hole 7 degrees off square.", "S2: a hole 30 degrees off square.", "S3: a hole 62 degrees off square."], read[0][1]
    lib = [{"says": "unknown", "about": [f"p{k}"], "check": "plants.cover", "text": f"Cover {k} is not said. More.", "missing": ["bend"] + (["leaf"] if k == 1 else [])} for k in (1, 2)]
    said_lib = [x.strip() for x in table.stops_words({"of": "s1", "notes": [{**x, "waits_on": "library"} for x in lib], "offers": []}).splitlines()]
    page_lib = serve.library_lines(lib)
    assert page_lib == ["bend: 2 notes wait on it", "[unknown] p1: Cover 1 is not said."], page_lib  # a figure one note waits on is said as that note, as look --stops says it
    assert said_lib and all(any(x.startswith(line) for x in said_lib) for line in page_lib), (page_lib, said_lib)  # each line as the command line prints it (its check in brackets after)
    quiet = [{"n": [k], "about": ["T1.c1"], "check": "plants.cover", "says": "fine", "text": "T1.c1 is covered.", "words": f"move {k}"} for k in (30, 31, 32)] + [{"n": [40], "about": [], "check": "standing.wind", "says": "fine", "text": "A wind.", "words": "w"}]
    also = serve.also_rows(quiet)
    assert [r.get("moves_said") for r in also] == ["T1.c1: 3 moves, numbered " + table._spans([30, 31, 32]), None] and also[0]["offers"] == [30, 31, 32], also  # one row a thing, as look --stops folds "Also offered"
    with tempfile.TemporaryDirectory() as tmp:  # on a real folder: every group's rows as look --stops counts them
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            state = json.loads(s.get("/state")[1])
        real = table.stops(N.read(working))
        assert state["stops"]["groups"], "groups to count: none would pass on nothing"
        for g in state["stops"]["groups"]:
            if g["who"] in ("accepted", "also_offered"):
                continue
            assert len(g["rows"]) == len(table._row_of(real[g["who"]])) and sum(r["count"] for r in g["rows"]) == len(real[g["who"]]), g["who"]
            assert g["count"] == (len(g["rows"]) if g["who"] in table.OTHERS_SAID else len(real[g["who"]])), g


UNLED_READS = r"""
const L = await import(process.argv[2]);
const said = JSON.parse((await import("node:fs")).readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify({ lines: L.unledLines(said.unled), wants: said.wants.map(L.wantLine) }));
"""


def test_a_stem_the_grown_run_could_not_lead_on_is_said_in_the_plants_words_and_is_no_finding():
    """A grown 0 on a support the simulator could not lead a stem onto (the note's figures "not_led_onto") is not a reading of the design: the page says the plants' own
    sentence about it under the view, learnt from the field, and the want keeps its own verdict and words, never a bare 0 m."""
    led = "The simulator did not lead q6 onto B2.c1: it joins supports only where they touch (26 mm for these two) and P3.c1 passes 86 mm away; a gardener ties across such a gap, so the grown 0.00 m leaves q6 out and is not a reading of the design."
    notes = [{"check": "grown.cover", "says": "fine", "about": ["B2.c1", "q6", "n3"], "measure": True,
              "figures": {"support": "B2.c1", "not_led_onto": {"q6": {"after": "P3.c1", "gap_m": 0.086, "joins_within_m": 0.026}, "n3": {"after": "P3.c1", "gap_m": 0.086, "joins_within_m": 0.026, "words": "n3: the check's own words."}}},
              "text": f"B2.c1 (a cable 2.04 m long), climbed by q6 and n3: grown, by y3 0.00 m. By y3 the run leaves out q6 and n3, which the simulator did not lead onto it. {led}"},
             {"check": "grown.cover", "says": "fine", "about": ["P1.c1", "p1"], "figures": {"support": "P1.c1"}, "text": "P1.c1: grown, by y3 3.01 m."},
             {"check": "plants.cover", "says": "fine", "about": ["q6", "P3.c1", "B2.c1"], "figures": {"not_led_onto": [{"after": "P3.c1", "onto": "B2.c1"}]}, "text": "q6 climbs."}]
    rows = serve.unled_of(notes)
    assert rows, "a row to read: none would pass the lines below on nothing"
    assert rows == [{"support": "B2.c1", "plants": ["q6", "n3"], "said": [led, "n3: the check's own words."]}], rows  # the field says which; the words are the check's own, its "words" first
    assert serve.unled_of(notes[1:]) == []  # no field, no row: a grown figure alone is never read as a stem left out
    want = {"id": "covB2", "words": "cover of B2.c1 by y3, at least 1", "answer": "not known", "why": "x",
            "said": "not known: the grown run could not lead q6 onto B2.c1 from P3.c1 (the simulator joins supports only where they touch), so it does not judge this"}
    read = _page_reads({"unled": rows, "wants": [want]}, UNLED_READS)
    assert read["lines"] == [led, "n3: the check's own words."], read
    assert read["wants"][0].startswith("not known: cover of B2.c1") and "does not judge this" in read["wants"][0] and "0 m" not in read["wants"][0] and "0.00" not in read["wants"][0], read["wants"]


LIST_READS = r"""
const L = await import(process.argv[2]);
const said = JSON.parse((await import("node:fs")).readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify({ list: L.listLines(said.state), now: said.now ? L.nowParts(said.now, said.state) : null }));
"""
HEAD = r"^(\S.*) \((\d+)\):"


def test_the_page_s_list_says_what_look_stops_says_group_by_group():
    """The server's real /state read by the page's own functions (listLines, groupHead, rowWords): the same groups, in the same order, with the same counts, as `look --stops` heads
    them for the same folder, and the line over them the table's headline. Then a decision between two wants, a blank only the designer can fill, an offer named under two rows and a
    row of costs, each as the command line says it."""
    import re

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            state = json.loads(s.get("/state")[1])
        found = N.read(working)
        heads = [(m.group(1), int(m.group(2))) for line in table.stops_words(found, None).splitlines() if (m := re.match(HEAD, line)) and "not listed above" not in line]
        assert heads, "groups to set beside each other: none would pass on nothing"
        page = _page_reads({"state": state}, LIST_READS)["list"]
        said = [(re.match(r"^(.*) \((\d+)\)", g["head"]).group(1), int(re.match(r"^(.*) \((\d+)\)", g["head"]).group(2))) for g in page]
        assert said == heads, (said, heads)
        assert state["stops"]["line"].endswith(table.headline(found, folder=working)["line"]), state["stops"]["line"]
    notes = [{"check": "room.spans", "says": "no", "about": ["S8"], "text": "S8 is too thin for its span.", "moves": [{"command": "python -m bower.table restring x S8 --diameter=<mm>"}]},
             {"check": "plants.cover", "says": "no", "about": ["P1.c1"], "text": "P1.c1 asks a cover covP1 cannot keep.", "decision": {"between": ["P1.c1", "covP1"], "want": "covP1", "least_m": 3.05, "would_m": 3.01}},
             {"check": "plants.reach", "says": "no", "about": ["P5"], "text": "P5 stops short.", "short": "a route stopped short", "kind": "short"},
             {"check": "plants.reach", "says": "no", "about": ["P6"], "text": "P6 stops short.", "short": "a route stopped short", "kind": "other"},
             *({"check": "making.send", "says": "costs", "about": [f"MT.{k}"], "text": f"MT.{k} is made on site.", "short": "a meeting made on site", "kind": "site", "accept_n": k} for k in (1, 2, 3))]
    found = {"of": "s1", "notes": notes, "offers": [{"n": 1, "notes": [2, 3], "words": "Stop both routes.", "command": "python -m bower.table plant x P5 --stop=1"}]}
    groups = table.stops(found)
    assert groups["designer_blank"] and groups["designer_decision"], {k: len(v) for k, v in groups.items() if isinstance(v, list)}
    state = {"offers": {"1": {"words": "Stop both routes.", "commands": []}}, "stops": {"groups": [{"who": k, "title": serve.group_title(k, dict(table.STOPS)[k]), "count": len(groups[k]), "rows": serve._rows(groups[k], k)}
                                                                                               for k in serve.group_order(groups) if groups.get(k)]}}
    read = _page_reads({"state": state, "now": table.now_fields(found, None)}, LIST_READS)
    lines = {g["who"]: g["lines"] for g in read["list"]}
    assert "Fill in the blank: restring S8 --diameter=<mm>" in lines["designer_blank"], lines
    assert table._decision_words(notes[1]["decision"]) in lines["designer_decision"], lines
    assert lines["designer"].count("1. Stop both routes.") == 1 and "1, as above" in lines["designer"], lines["designer"]  # as `look --stops` says an offer under a later row
    assert lines["costs"][0] == "accept 1 to 3: 3: a meeting made on site (MT.1, MT.2 and MT.3)", lines["costs"]  # three names are all named, never "and 1 more"
    assert [r["button"] for r in read["now"]["costRows"]] == ["accept 1 to 3"] and read["now"]["costRows"][0]["words"] == "3: a meeting made on site (MT.1, MT.2 and MT.3)", read["now"]  # the table's words


STAND_IN = r"""
import json, os, sys, time
answers, gate, log = sys.argv[1], sys.argv[2], sys.argv[3]
with open(log, "a") as f: f.write("begin\n")
while os.path.exists(gate): time.sleep(0.02)
with open(log, "a") as f: f.write("end\n")
said = {"error": "refused by the stand-in, as a move that breaks a want is. More words."} if len(sys.argv) > 4 else {"words": "made by a stand-in", "now": None}
with open(answers, "ab") as f: f.write((json.dumps(said) + "\n").encode())
"""


def test_a_move_waiting_behind_one_refused_is_not_made_and_says_so():
    """A move asked for while another is being made was asked on the state before that one's answer: where that one is refused, the one behind it is not made (its process never
    begins), and says so in words; behind one that is made, it is made. A folder half written is said so, never as a trace."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            gate, log = _stand_in(s.live, tmp)
            plain = s.live.child_argv
            s.live.child_argv = lambda answers, spec: plain(answers, spec) + (["refuse"] if spec["path"] == "/move" else [])  # the typed move is refused; back would be made
            answers = {}
            first = threading.Thread(target=lambda: answers.__setitem__("move", s.post("/move", {"move": "sense SN.2 P.1 --at=1.0 --reads=movement"})), daemon=True)
            second = threading.Thread(target=lambda: answers.__setitem__("back", s.post("/back")), daemon=True)
            first.start()
            assert _until(lambda: len(_running(s.live)) == 1 and log.exists())
            second.start()
            assert _until(lambda: len((s.live.long.said() or {}).get("waiting") or []) == 1)
            gate.unlink()
            first.join(300)
            second.join(300)
            assert answers["move"][1]["ok"] is False and "refused by the stand-in" in answers["move"][1]["answer"], answers
            assert answers["back"][1]["ok"] is False and answers["back"][1]["answer"] == ("Not made: taking the last change back, because the move before it was refused "
                                                                                          "(refused by the stand-in, as a move that breaks a want is.). Make it again if you still want it."), answers["back"]
            assert s.live.long.started == 1 and log.read_text(encoding="utf-8") == "begin\nend\n"  # the second's process never began
            code, out = s.post("/back")  # asked after the refusal was said: made
            assert code == 200 and out["ok"] and s.live.long.started == 2, out
            from bower import structure
            timber = Path(working) / structure.TIMBER_FILE
            timber.write_bytes(timber.read_bytes() + b" ")  # a pair half written, held so: the timber is not the one the structure was written with
            code, out = s.post("/ghost", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200 and out["ok"] is False and out["answer"] == serve.Y.BEING_WRITTEN, out


def test_a_take_of_a_try_waiting_behind_a_move_that_changes_the_design_is_not_made_and_says_why():
    """A try is on the card, done; a move is being made (a stand-in held on a file) and the take of the try is pressed behind it. The move changes the design (here made beside it,
    as from the command line, while the stand-in holds the queue). When the take's turn comes it is refused before any process begins: the journal gains nothing from it, and the
    page's answer says why in words a person can act on."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            s.live.tries.registry = {}
            code, out = s.post("/try", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200 and out["ok"], out
            s.live.tries.current.thread.join(300)
            assert s.live.tries.current.quick_done, s.live.tries.record()
            started = s.live.long.started  # the try's own checks
            gate, log = _stand_in(s.live, tmp)
            answers = {}
            first = threading.Thread(target=lambda: answers.__setitem__("move", s.post("/move", {"move": "sense SN.2 P.1 --at=1.0 --reads=movement"})), daemon=True)
            second = threading.Thread(target=lambda: answers.__setitem__("take", s.post("/take", {"trying": out["trying"]})), daemon=True)
            first.start()
            assert _until(lambda: len(_running(s.live)) == 1 and log.exists()), "the move's process began"
            second.start()
            assert _until(lambda: len((s.live.long.said() or {}).get("waiting") or []) == 1), "the take waits behind the move"
            table._move(serve.move_args(str(working), "sense SN.2 P.1 --at=1.0 --reads=movement"), by="agent")  # the design changed while the take waited
            journal = len(table.journal(working))
            gate.unlink()
            first.join(300)
            second.join(300)
            assert answers["move"][1]["ok"], answers
            code, took = answers["take"]
            assert code == 200 and took["ok"] is False and took["answer"] == serve.Y.TAKE_CHANGED, took
            assert len(table.journal(working)) == journal and s.live.long.started == started + 1, (journal, s.live.long.started)  # the take made nothing and began no process
            assert json.loads(s.get("/state")[1])["answer"] == serve.Y.TAKE_CHANGED  # the page says it


def _stand_in(live, tmp):
    """A move's process stood in for: it waits while the test holds a file (the gate), then answers; each begin and end written to a log."""
    gate, log = Path(tmp) / "gate", Path(tmp) / "log.txt"
    gate.write_text("held", encoding="utf-8")
    live.child_argv = lambda answers, spec: [sys.executable, "-c", STAND_IN, str(answers), str(gate), str(log)]
    return gate, log


def _running(live) -> list:
    return [p for p in live.long.processes if p.poll() is None]


def _until(test, most=6000):
    import time
    for _ in range(most):  # counted, never timed
        if test():
            return True
        time.sleep(0.05)
    return False


def test_a_move_is_a_process_of_its_own_and_a_ghost_or_the_model_never_waits_behind_it():
    """A move's process (a stand-in that waits on a file the test holds) runs; a ghost and the model are asked meanwhile and answered while it still runs; a second move posted beside it
    waits, and goes after it: one process at a time, begun and ended in order; /state says what is being made and what waits."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            gate, log = _stand_in(s.live, tmp)
            answers = {}
            first = threading.Thread(target=lambda: answers.__setitem__("move", s.post("/move", {"move": "sense SN.2 P.1 --at=1.0 --reads=movement"})), daemon=True)
            second = threading.Thread(target=lambda: answers.__setitem__("back", s.post("/back")), daemon=True)
            first.start()
            assert _until(lambda: len(_running(s.live)) == 1 and log.exists()), "the move's process began"
            second.start()
            assert _until(lambda: len((s.live.long.said() or {}).get("waiting") or []) == 1), "the second move waits behind the first"
            code, out = s.post("/ghost", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200 and out["ok"] and "P.1" in out["ghost"]["lines"], out
            code, raw = s.get("/model")
            assert code == 200 and json.loads(raw)["model"]["bodies"]
            assert len(_running(s.live)) == 1 and s.live.long.held() and log.read_text(encoding="utf-8") == "begin\n", "the ghost and the model answered while the move's process still ran"
            state = json.loads(s.get("/state")[1])
            assert state["busy"] and state["work"]["doing"]["kind"] == "move" and [w["kind"] for w in state["work"]["waiting"]] == ["move"], state["work"]
            reads = _page_reads({"state": state}, WORK_READS)  # the page's own words for it
            assert reads["work"].startswith('Making "sense SN.2 P.1') and reads["work"].endswith("then taking the last change back."), reads
            gate.unlink()
            first.join(300)
            second.join(300)
            assert log.read_text(encoding="utf-8") == "begin\nend\nbegin\nend\n"  # one after the other, never two at once
            assert all(code == 200 and a["ok"] and a["answer"] == "made by a stand-in" for code, a in answers.values()) and len(answers) == 2, answers
            assert s.live.long.started == 2 and s.live.long.most == 1 and not _running(s.live) and not s.live.long.held()
            assert json.loads(s.get("/state")[1])["work"] is None  # nothing being worked out: nothing said


def test_a_left_try_s_process_is_stopped_at_once_and_a_newer_move_stops_the_try_it_replaces():
    """A try's checks run as a process of their own (stood in for by one that never ends): left, it is killed at once and its copy removed; a newer move stops a try's process the same way."""
    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            s.live.tries.registry = {}
            s.live.tries.child_argv = lambda scratch, answers, spec: [sys.executable, "-c", "import time; time.sleep(600)"]
            code, out = s.post("/try", {"move": "nudge P.1 1 0 0 0.05"})
            assert code == 200 and out["ok"], out
            one = s.live.tries.current
            assert _until(lambda: len(_running(s.live)) == 1 and one.scratch is not None), "the try's checks began as a process"
            scratch = one.scratch
            assert json.loads(s.get("/state")[1])["work"]["doing"]["kind"] == "try"
            code, left = s.post("/try/cancel", {"id": out["trying"]})
            assert code == 200 and left["ok"], left
            one.thread.join(120)
            assert not one.thread.is_alive() and not _running(s.live) and not s.live.long.held(), ("stopped at once, nothing of it left", one.thread.is_alive(), _running(s.live), s.live.long.said())
            assert not scratch.parent.exists(), [str(p) for p in scratch.parent.rglob("*")]
            code, out = s.post("/try", {"move": "nudge P.1 1 0 0 0.02"})
            two = s.live.tries.current
            assert _until(lambda: len(_running(s.live)) == 1 and two.scratch is not None)
            gate, log = _stand_in(s.live, tmp)
            gate.unlink()  # the move's stand-in goes straight through
            code, made = s.post("/move", {"move": "sense SN.2 P.1 --at=1.0 --reads=movement"})
            assert code == 200 and made["ok"], made
            two.thread.join(120)
            assert two.cancelled and not _running(s.live) and log.read_text(encoding="utf-8") == "begin\nend\n" and s.live.long.started == 3, s.live.long.started


def test_a_job_that_raises_lets_the_work_go_and_what_a_person_looks_at_goes_first():
    work = serve.Work()
    try:
        with work("a job that breaks"):
            raise RuntimeError("broken on purpose")
    except RuntimeError:
        pass
    assert not work.held() and work.inside == 0 and work.done == 1
    with work("outer"):
        with work("inner, the same thread"):  # re-entrant
            assert work.inside == 1
    order, holding, let_go = [], threading.Event(), threading.Event()

    def hold():
        with work("holding", serve.SEEN):
            holding.set()
            let_go.wait(120)

    def job(name, priority):
        with work(name, priority):
            order.append(name)

    holder = threading.Thread(target=hold, daemon=True)
    holder.start()
    assert holding.wait(120)
    waiters = []
    for name, priority in (("a look", serve.LOOKING), ("a try's stage", serve.TRYING), ("the model", serve.SEEN)):
        waiters.append(threading.Thread(target=job, args=(name, priority), daemon=True))
        waiters[-1].start()
        for _ in range(2400):  # each queued before the next comes: counted, never timed
            if len(work.said()["waiting"]) == len(waiters):
                break
            let_go.wait(0.05)
    assert [w["what"] for w in work.said()["waiting"]] == ["the model", "a try's stage", "a look"]  # said in the order they will go
    let_go.set()
    for t in [holder] + waiters:
        t.join(120)
    assert order == ["the model", "a try's stage", "a look"] and work.most == 1 and not work.held(), order
    with tempfile.TemporaryDirectory() as tmp:  # a look that raises, through the server: the work is let go and the next job goes
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        with Served(working) as s:
            s.live.child_argv = lambda answers, spec: [sys.executable, "-c", "import sys; sys.stderr.write('the look broke on purpose'); sys.exit(3)"]  # its process ends with no answer
            code, said = s.post("/look")
            assert code == 200 and said["ok"] is False and "broke on purpose" in said["answer"] and "exit code 0x3" in said["answer"], said
            assert not s.live.long.held() and s.live.long.inside == 0 and s.live.long.done == 1 and s.live.long.started == 1
            code, raw = s.get("/model")
            assert code == 200 and json.loads(raw)["model"]["bodies"] and s.live.work.done == 1  # the model went after it, in this process


T3_ARBOUR = REPO / "work" / "t3-grown" / "arbour"  # the third trial's arbour, grown on today's code with stems (not in git: skipped, and said, where it is not here)
GROW_STAND_IN = r"""
import pathlib, subprocess, sys, time
gate, pids, top, code = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
print("Growing the stand-in: a heavy job.", flush=True)
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])  # as node runs the simulator under the table's grow: a stop must take it too
pids.write_text(str(child.pid))
print("  1 s  y1 grown", flush=True)
while gate.exists():
    time.sleep(0.05)
print("Grown from the folder as it stood in 1 s, written to " + top + "/drawings-in-code/scenes/x/bonds.", flush=True)
child.kill()
sys.exit(code)
"""
GROW_READS = r"""
import { readFileSync } from "node:fs";
const L = await import(process.argv[2]);
const said = JSON.parse(readFileSync(process.argv[3], "utf8"));
console.log(JSON.stringify(L.growWords(said.state.growing, said.now)));
"""


def _alive(pid: int) -> bool:
    import os
    import subprocess
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out.split()
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _grow_stand_in(live, tmp, code=0):
    """The table's grow stood in for: it prints, starts a process of its own under it (as node runs the simulator), and waits while the test holds a file (the gate)."""
    gate, pids = Path(tmp) / "growgate", Path(tmp) / "grandchild.pid"
    gate.write_text("held", encoding="utf-8")
    live.grow_argv = lambda check: [sys.executable, "-c", GROW_STAND_IN, str(gate), str(pids), str(serve.REPO_TOP), str(code)]
    return gate, pids


def test_growing_from_the_page_is_guarded_one_at_a_time_stoppable_and_honours_the_lock():
    """POST /grow on a copy of a real planted folder, the table's grow stood in for: refused without the token, from another page, with a body it does not take, where the design has no
    plants, while one is going, and while another holds the environment's lock (which is then left as it was); its lines in /state as they come, no absolute path in them; stopped, the
    process under it is killed too, the lock it made removed, and the answer says the last run's files are as they were; a lock that is not its own is never removed; with no lock named
    none is made, and a run that ends is timed, the checks asked again by a look, and the page's sentence before the button says how long the last run took."""
    import os

    if not (T3_ARBOUR / "structure.json").exists():
        print(f"    skipped: no {T3_ARBOUR.parent.name}/{T3_ARBOUR.name} working copy here")
        return
    kept_var = os.environ.pop(serve.HEAVY_LOCK_VAR, None)
    try:
        with tempfile.TemporaryDirectory() as bare_tmp:
            bare = _started(bare_tmp)
            whole = json.loads((bare / "structure.json").read_text(encoding="utf-8"))
            whole["plants"] = []  # the two posts with their vine taken out
            (bare / "structure.json").write_text(json.dumps(whole), encoding="utf-8")
            with Served(bare) as s:
                s.live.grow_argv = lambda check: [sys.executable, "-c", "raise SystemExit('never started')"]
                code, out = s.post("/grow")
                assert code == 409 and "no plants" in out["answer"] and s.live.long.started == 0, out
        with tempfile.TemporaryDirectory() as tmp:
            working = Path(tmp) / "arbour"
            shutil.copytree(T3_ARBOUR, working)
            lock = Path(tmp) / "heavy.lock"
            with Served(working) as s:
                s.live.start_judging = False
                assert s.post("/grow", token=False)[0] == 403 and s.post("/grow", origin="http://elsewhere.example")[0] == 403
                assert s.post("/grow", {"check": "yes"})[0] == 400 and s.post("/grow", {"folder": "../x"})[0] == 400
                said = json.loads(s.get("/state")[1])["growing"]
                assert said == {"plants": len(table.read(working).plants), "lock": False, "last_at": None, "last_s": None, "run": None} and said["plants"] > 0, said
                gate, pids = _grow_stand_in(s.live, tmp)
                look_gate, log = _stand_in(s.live, tmp)
                look_gate.unlink()  # the look after a run goes straight through
                os.environ[serve.HEAVY_LOCK_VAR] = str(lock)
                lock.write_text("collage\n", encoding="utf-8")
                code, out = s.post("/grow")
                assert code == 409 and "names collage" in out["answer"] and lock.read_text(encoding="utf-8") == "collage\n" and s.live.long.started == 0, out
                lock.unlink()
                code, out = s.post("/grow")
                assert code == 200 and out["ok"] and out["growing"], out
                assert _until(lambda: len((json.loads(s.get("/state")[1])["growing"]["run"] or {}).get("lines") or []) >= 2 and pids.exists())
                assert lock.read_text(encoding="utf-8").splitlines()[0] == serve.HEAVY_LOCK_WHO
                code, again = s.post("/grow")
                assert code == 409 and "already going" in again["answer"], again
                assert s.post("/grow", {"check": True})[0] == 409
                raw = s.get("/state")[1].decode("utf-8")
                state = json.loads(raw)
                assert state["work"]["doing"]["kind"] == "grow" and state["growing"]["run"]["phase"] == "growing" and state["growing"]["lock"] is True, state["work"]
                assert str(serve.REPO_TOP) not in raw and serve.REPO_TOP.as_posix() not in raw and str(working.resolve()) not in raw
                reads = _page_reads({"state": state, "now": time.time()}, GROW_READS)
                assert reads["show"] and reads["busy"] and reads["line"].startswith("Growing (") and "holds this machine's lock" in reads["before"] and len(reads["lines"]) == 2, reads
                grandchild = int(pids.read_text())
                assert _alive(grandchild)
                code, stopped = s.post("/grow/stop")
                assert code == 200 and stopped["ok"] and "as they were" in stopped["answer"], stopped
                ended = json.loads(s.get("/state")[1])["growing"]["run"]["ended"]
                assert ended["stopped"] and not ended["ok"] and not _running(s.live) and not s.live.long.held(), ended
                assert _until(lambda: not _alive(grandchild)), "the process under the grow was killed with it"
                assert not lock.exists()
                pids.unlink()
                code, out = s.post("/grow")  # a lock someone else wrote over this run's while it ran is theirs: never removed
                assert code == 200 and _until(lambda: pids.exists())
                lock.write_text("collage\n", encoding="utf-8")
                assert s.post("/grow/stop")[0] == 200 and lock.read_text(encoding="utf-8") == "collage\n"
                lock.unlink()
                pids.unlink()
                del os.environ[serve.HEAVY_LOCK_VAR]
                before_files = {p.name for p in working.iterdir()}
                code, out = s.post("/grow")  # no lock named: none made; let through, and looked at
                assert code == 200 and _until(lambda: pids.exists()) and not lock.exists()
                gate.unlink()
                assert _until(lambda: (json.loads(s.get("/state")[1])["growing"]["run"] or {}).get("ended") is not None)
                state = json.loads(s.get("/state")[1])
                ended = state["growing"]["run"]["ended"]
                assert ended["ok"] and ended["grown"] and not ended["stopped"] and log.read_text(encoding="utf-8") == "begin\nend\n", (ended, log.read_text(encoding="utf-8"))
                assert state["growing"]["last_s"] is None and not [p.name for p in working.iterdir() if p.name not in before_files] and state["answer"].startswith("Grown in "), state["growing"]  # the page keeps no record of its own: the table's grow writes it
                (working / table.GROWN_FILE).write_text(json.dumps({"at": "2026-12-10T18:35:00+00:00", "rows": 0, "wants_before": {}, "seconds": 41.6}), encoding="utf-8")  # as the table keeps it
                state = json.loads(s.get("/state")[1])
                assert state["growing"]["last_s"] == 42 and state["growing"]["last_at"].startswith("2026-12-10"), state["growing"]
                assert not any(serve.REPO_TOP.as_posix() in x or str(serve.REPO_TOP) in x for x in state["growing"]["run"]["lines"]), state["growing"]["run"]["lines"]
                reads = _page_reads({"state": state, "now": time.time()}, GROW_READS)
                assert not reads["busy"] and reads["grown"] and "run nothing else heavy on this machine meanwhile" in reads["before"] and "took 42 s" in reads["before"] and reads["ended"].startswith("Grown in "), reads
                _grow_stand_in(s.live, tmp, code=1)[0].unlink()  # a run that ends without one
                assert s.post("/grow")[0] == 200 and _until(lambda: (json.loads(s.get("/state")[1])["growing"]["run"] or {}).get("ended") is not None)
                ended = json.loads(s.get("/state")[1])["growing"]["run"]["ended"]
                assert not ended["ok"] and ended["said"].startswith("Not grown") and "exit code 1" in ended["said"], ended
                print(f"    the sentence before the button: {reads['before']}")
    finally:
        os.environ.pop(serve.HEAVY_LOCK_VAR, None)
        if kept_var is not None:
            os.environ[serve.HEAVY_LOCK_VAR] = kept_var


INFLATE_READS = r"""
import { readFileSync } from "node:fs";
const V = await import(process.argv[2]);
const bodies = JSON.parse(readFileSync(process.argv[3], "utf8"));
const area = (p, ix) => { let t = 0; for (let k = 0; k < ix.length; k += 3) { const P = (i) => [p[3 * i], p[3 * i + 1], p[3 * i + 2]]; const a = P(ix[k]), b = P(ix[k + 1]), c = P(ix[k + 2]);
  const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]]; t += Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]) / 2; } return t; };
console.log(JSON.stringify(bodies.filter((b) => V.THIN.has(b.kind)).map((b) => ({ id: b.id, kind: b.kind, grows: area(V.inflate(b.positions, b.indices, 0.002), b.indices) / area(b.positions, b.indices) }))));
"""


def test_a_tried_span_s_ghost_on_a_real_folder_is_drawn_fatter_never_thinner():
    """The thirteenth builder's suspicion (a 4 mm span's ghost drawn thinner: inflate taking its outward sign wrongly): the ghost of a span typed on a copy of the third trial's arbour,
    each thin body in it (the cable) grown by 2 mm all round as the view grows it, has a greater surface than before, so it is drawn fatter."""
    import subprocess

    if not (T3_ARBOUR / "structure.json").exists():
        print(f"    skipped: no {T3_ARBOUR.parent.name}/{T3_ARBOUR.name} working copy here")
        return
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / "arbour"
        shutil.copytree(T3_ARBOUR, working)
        with Served(working) as s:
            code, out = s.post("/ghost", {"move": "span S9 R1@1.0 R2@1.0"})
        assert code == 200 and out["ok"], out
        bodies = [b for b in out["ghost"]["bodies"] if b.get("positions")]
        said = Path(tmp) / "bodies.json"
        said.write_text(json.dumps(bodies), encoding="utf-8")
        reads = Path(tmp) / "reads.mjs"
        reads.write_text(INFLATE_READS, encoding="utf-8")
        run = subprocess.run(["node", str(reads), (REPO / "bower" / "view3d.mjs").resolve().as_uri(), str(said)], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    grows = json.loads(run.stdout)
    assert [g["id"] for g in grows] == ["S9"] and all(g["grows"] > 1.2 for g in grows), grows
    print(f"    the span's ghost grown by 2 mm all round: its surface x{grows[0]['grows']:.2f}")


SHARED_LOCK = REPO.parents[1] / "Auxin-collage" / ".heavy.lock"  # the lock the sessions on this laptop take turns at heavy jobs by (where that checkout is here)
GROWN_NAME = "arbour-pg14"  # the copy's own structure name, so its run is written to drawings-in-code/scenes/arbour-pg14 and never over the arbour's


def _growth_runs(within: str = "") -> list:
    """The growth runs going on this machine: node processes running grow.mjs or bonds.mjs (only those naming `within` in their command line, where given)."""
    import os
    import subprocess
    if os.name == "nt":
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"name='node.exe'\" | ForEach-Object { $_.CommandLine }"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    else:
        out = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
    return [x for x in out.splitlines() if re.search(r"(grow|bonds)\.mjs", x) and within.lower() in x.lower()]


def test_a_real_growth_run_from_the_page_grows_a_copy_of_the_arbour_draws_it_and_a_stop_leaves_the_last_run_as_it_was():
    """The table's own grow, run from the page on a copy of the third trial's arbour under a name of its own: the quick check answers first; the run holds the machine's shared lock
    while it runs and lets it go; once it ends the checks are asked again and /model carries the grown layer of this very state; a second run stopped while the simulator grows leaves
    the first run's files byte for byte as they were, and no growth process of the copy behind. Made once, in the run with the book, and only where no other heavy job is going."""
    import os

    if not (T3_ARBOUR / "structure.json").exists():
        print(f"    skipped: no {T3_ARBOUR.parent.name}/{T3_ARBOUR.name} working copy here")
        return
    if BOOKS_GIVEN:
        print("    skipped: a real growth run is made once, in the run with the book")
        return
    if shutil.which("node") is None or not table.PLANT_LIBRARY.exists():
        print("    skipped: Node or the plant library is not installed here")
        return
    if SHARED_LOCK.exists():
        print(f"    skipped: the shared lock for heavy jobs is held ({SHARED_LOCK.read_text(encoding='utf-8', errors='replace').strip()[:60]!r}); try later")
        return
    if _growth_runs():
        print(f"    skipped: another growth run is going on this machine ({len(_growth_runs())}); try later")
        return
    kept_var = os.environ.pop(serve.HEAVY_LOCK_VAR, None)
    with tempfile.TemporaryDirectory() as tmp:
        working = Path(tmp) / GROWN_NAME
        shutil.copytree(T3_ARBOUR, working)
        whole = json.loads((working / "structure.json").read_text(encoding="utf-8"))
        whole["name"] = GROWN_NAME
        (working / "structure.json").write_text(json.dumps(whole, indent=1), encoding="utf-8")
        lock = SHARED_LOCK if SHARED_LOCK.parent.exists() else Path(tmp) / "heavy.lock"
        os.environ[serve.HEAVY_LOCK_VAR] = str(lock)
        s = Served(working)
        try:
            s.live.start_judging = False
            code, out = s.post("/grow", {"check": True})
            assert code == 200 and out["ok"] and "accepts" in out["answer"] and not lock.exists(), out  # the check is no heavy job: no lock
            t0 = time.time()
            code, out = s.post("/grow")
            assert code == 200 and out["ok"], out
            held = []
            assert _until(lambda: held.append(lock.exists()) or (json.loads(s.get("/state")[1])["growing"]["run"] or {}).get("ended") is not None, most=12000), "the run ended"
            took = time.time() - t0
            state = json.loads(s.get("/state")[1])
            run = state["growing"]["run"]
            assert run["ended"]["ok"] and run["ended"]["grown"], run
            assert any(held) and not lock.exists(), "the shared lock was held while it ran, and let go"
            stems = json.loads(serve.stems_path(working).read_text(encoding="utf-8"))
            assert stems["of"] == N.state(working) == state["state"], "the run is of this very state"
            model = json.loads(s.get("/model")[1])
            assert model["grown"]["fresh"] and model["grown"]["supports"], model["grown"]
            reads = _page_reads({"state": state, "now": time.time()}, GROW_READS)
            assert state["growing"]["last_at"] and ("took" in reads["before"] or "was made on" in reads["before"]) and reads["grown"] and "holds this machine's lock" in reads["before"], reads  # when, from the table's own record
            before = serve.run_files(working)
            code, out = s.post("/grow")
            assert code == 200 and out["ok"], out
            growing = lambda: any(re.match(r"\s*\d+ s\s", x) for x in (json.loads(s.get("/state")[1])["growing"]["run"] or {}).get("lines") or [])  # noqa: E731 - the simulator saying how far it has grown
            assert _until(growing, most=6000), json.loads(s.get("/state")[1])["growing"]["run"]["lines"][-5:]
            code, stopped = s.post("/grow/stop")
            assert code == 200 and "as they were" in stopped["answer"], stopped
            assert serve.run_files(working) == before, "the first run's files untouched by the stopped one"
            assert _until(lambda: not _growth_runs(tmp)), _growth_runs(tmp)
            assert not lock.exists()
            print(f"    grown from the page in {took:.0f} s (its lines: {run['count']}), {len(model['grown']['supports'])} supports in the grown layer; written to "
                  f"drawings-in-code/scenes/{GROWN_NAME}; a second run stopped while it grew: {stopped['answer']}")
        finally:
            s.live.long.stop(lambda j: j.get("kind") == "grow")
            s.__exit__()
            os.environ.pop(serve.HEAVY_LOCK_VAR, None)
            if kept_var is not None:
                os.environ[serve.HEAVY_LOCK_VAR] = kept_var
            with contextlib.suppress(OSError):  # never left behind by a test that broke: only where it is this process's own
                if f"process {os.getpid()})" in lock.read_text(encoding="utf-8"):
                    lock.unlink()


if __name__ == "__main__":
    from test_structure import run_all

    run_all(globals())
