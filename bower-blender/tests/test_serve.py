"""The table served to a page: bower/serve.py.

    python tests/test_serve.py

A server on port 0 in a thread, asked as a page would ask it. No time is asserted.
"""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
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
            assert state["stops"]["line"].startswith(("Of ", "Nothing", "Yours")) and isinstance(state["offers"], dict) and isinstance(state["journal"], list)
            assert state["stops"]["groups"] and state["offers"], "rows and offers to hold to their shape: none would pass the next lines on nothing"
            assert all(set(r) >= {"short", "count", "about", "check", "word", "text", "offers"} for g in state["stops"]["groups"] for r in g["rows"])
            assert all({"words", "commands", "check"} <= set(o) <= {"words", "commands", "check", "unjudged", "tried_before", "makes_noes"} for o in state["offers"].values())
            kept = {str(o["n"]): o for o in (N.read(working) or {}).get("offers") or [] if o.get("n")}
            assert all(bool(o.get("unjudged")) == bool(kept[n].get("unjudged")) and o.get("makes_noes") == kept[n].get("makes_noes")
                       and bool(o.get("tried_before")) == bool(kept[n].get("tried_before") and not kept[n].get("unjudged")) for n, o in state["offers"].items())  # the mark as the look kept it
            assert state["model"] is None and state["model_state"] == state["state"] and isinstance(state["model_ready"], bool)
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
                yes = json.loads(s.get("/state")[1])
                assert yes["state"] == again["state"] and "gone or accepted" in (yes["stops"]["since"] or ""), yes["stops"]["since"]
            also = [g for g in again["stops"]["groups"] if g["who"] == "also_offered"]
            want = table.stops(N.read(working) or {}).get("also_offered") or []
            assert len(also) == (1 if want else 0) and (not also or (also[0]["count"] == len(want) and also[0]["title"].startswith("Also offered")))
            assert [g["who"] for g in again["stops"]["groups"]][-1:] == ["also_offered"] or not also  # said last, after every open group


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
            s.live.making.acquire()  # a ghost changes nothing: it is drawn while a move is being made
            try:
                assert s.post("/ghost", {"move": "nudge P.1 1 0 0 0.05"})[0] == 200
            finally:
                s.live.making.release()
            shown = json.loads(s.get("/state")[1])["offers"][str(n)]["commands"]  # what the page shows under the number, and sends back with the take
            code, out = s.post("/take", {"n": n, "expect": ["python -m bower.table nudge x P.1 1 0 0 0.05"]})
            assert code == 409 and "numbered again" in out["answer"] and _files(working) == before, out  # another move under that number now: nothing taken
            code, out = s.post("/take", {"n": n, "expect": shown})
            assert code == 200 and out["ok"] and _files(working) != before and out["state"] == N.state(working), out
            assert set(out["changes"]) == {"came", "went", "changed", "waiting"}, out  # said as the try card says it, the table's words in "answer"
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
            asked, apart = [], table.judge_apart
            table.judge_apart = lambda folder, of: asked.append(of) or False  # the page's look asks for the judging apart; no process is started from a test
            try:
                code, out = s.post("/look")
            finally:
                table.judge_apart = apart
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
            s.live.making.acquire()  # a move being made
            try:
                code, out = s.post("/back")
                assert code == 409 and out["answer"].startswith("busy"), out
                assert json.loads(s.get("/state")[1])["busy"] is True
            finally:
                s.live.making.release()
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
    assert serve.offer_words(f"State what this meeting is: a lap. The choice is the designer's to change. {cmd}", [cmd]) == "State what this meeting is: a lap. The choice is the designer's to change."
    assert serve.offer_words(f"Move it 42 mm: {cmd}", [cmd]) == "Move it 42 mm"
    assert serve.offer_words(f"Give P.bench as a box. {cmd.replace('work', 'other')}", [cmd]) == "Give P.bench as a box."  # listed otherwise: cut where the command starts
    assert serve.offer_words("Grow it (a heavy job of some minutes)", []) == "Grow it (a heavy job of some minutes)"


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
    assert titles["designer_cures_pending"] == "Yours: ways out being worked out" and not any("python -m" in t for t in titles.values()), titles
    assert not hasattr(serve, "_cures_for_a_look") and not hasattr(serve, "_later_notes")  # the stand-in is gone where the table's group says it
    read = _now_reads(table.now_fields(found, None), {"offers": {}, "stops": {"groups": [{"who": "costs", "rows": [{"accept": [1], "count": 1}]}]}})
    assert read["untried"].startswith("1 of yours has its ways out still being worked out (S8, B5)") and read["costs"] == "1 cost to accept or change" and read["rows"] == [], read
    marked = _now_reads({"line": "x", "offers": [{"n": 4, "words": "Run it on.", "about": ["B1"], "unjudged": False, "tried_before": True}, {"n": 5, "words": "Lap it.", "about": ["B1"], "unjudged": True, "tried_before": False}],
                         "more_offers": 0, "costs": None, "untried": None, "numbered": True}, {"offers": {}})
    assert [r["mark"] for r in marked["rows"]] == ["tried before the last change elsewhere: being tried again", "not yet tried against the other checks"], marked  # each mark the table gives, as the list says it


def test_one_thread_at_a_time_is_inside_the_work_and_the_state_answers_while_it_is_held():
    """A look holds the work (a stand-in that waits on an event the test holds), a model is asked for meanwhile: it waits, /state answers and says so, and the most inside at once is 1."""
    from bower import model

    count = {"in": 0, "most": 0, "entered": []}
    guard = threading.Lock()

    def inside(what):
        with guard:
            count["in"] += 1
            count["most"] = max(count["most"], count["in"])
            count["entered"].append(what)

    def outside():
        with guard:
            count["in"] -= 1

    looking, let_go = threading.Event(), threading.Event()
    real_look, real_bodies = table.look, model.bodies

    def look_stand_in(folder, *_, **__):
        inside("look")
        looking.set()
        let_go.wait(120)
        outside()
        return N.read(folder) or {"notes": [], "offers": [], "checks": []}

    def bodies_counted(*a, **k):
        inside("model")
        try:
            return real_bodies(*a, **k)
        finally:
            outside()

    with tempfile.TemporaryDirectory() as tmp:
        working = _started(tmp)
        table.look(working, a_book(), registry={})
        now = N.state(working)
        table.look, model.bodies = look_stand_in, bodies_counted
        try:
            with Served(working) as s:
                asked = []
                looker = threading.Thread(target=lambda: asked.append(s.post("/look")), daemon=True)
                looker.start()
                assert looking.wait(120), "the look began"
                making = s.live.start_model(now)
                assert making is not None
                for _ in range(2400):  # until the model is seen waiting behind the look: counted, never timed
                    said = s.live.work.said(now)
                    if said and [w["kind"] for w in said["waiting"]] == ["model"]:
                        break
                    let_go.wait(0.05)
                assert [w["kind"] for w in s.live.work.said(now)["waiting"]] == ["model"]
                code, raw = s.get("/state")
                assert code == 200 and s.live.work.held(), "the state is answered while the work is held"
                state = json.loads(raw)
                assert state["work"]["doing"]["kind"] == "look" and [w["kind"] for w in state["work"]["waiting"]] == ["model"], state["work"]
                assert count["entered"] == ["look"] and state["model_ready"] is False  # the model waits: nothing of it was made beside the look
                reads = _page_reads({"state": state}, WORK_READS)  # the page's own words for it
                assert reads["work"] == "Looking at the whole design first, then drawing the model of the design as it now stands.", reads["work"]
                assert reads["workMine"] == "Looking at the whole design first, then drawing the model of your change.", reads["workMine"]
                assert reads["nothing"] == "" and reads["gone"].startswith("Finishing looking at the whole design, for the design as it was before your last change (what it finds will not be used); then drawing"), reads
                let_go.set()
                looker.join(120)
                making.join(300)
                assert asked and asked[0][0] == 200 and s.live.model_ready(now)
                assert count["entered"] == ["look", "model"] and count["most"] == 1 and s.live.work.most == 1 and s.live.work.inside == 0, count
                assert json.loads(s.get("/state")[1])["work"] is None  # nothing being worked out: nothing said
        finally:
            table.look, model.bodies = real_look, real_bodies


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
        real = table.look

        def broken(*_, **__):
            raise table.TableError("the look broke on purpose")
        table.look = broken
        try:
            with Served(working) as s:
                code, said = s.post("/look")
                assert code == 200 and said["ok"] is False and "broke on purpose" in said["answer"], said
                assert not s.live.work.held() and s.live.work.inside == 0 and s.live.work.done == 1
                code, raw = s.get("/model")
                assert code == 200 and json.loads(raw)["model"]["bodies"] and s.live.work.done == 2  # the model went after it
        finally:
            table.look = real


if __name__ == "__main__":
    from test_structure import run_all

    run_all(globals())
