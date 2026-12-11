"""The page that says where a design stands (bower/report.py). Plain Python: python tests/test_report.py

Writes pages for a copy of a frozen snapshot from ../releases in a scratch folder: about a minute, since the checks are run once.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import report  # noqa: E402

WILLOWS = REPO.parent / "releases" / "crossed-willows-v1"
FOLDED = re.compile(r"(?s)<details.*?</details>|<script.*?</script>")  # folded, or the 3D view's own source and data


def note(check, about, text, says="no"):
    return {"check": check, "about": about, "text": text, "says": says}


def test_notes_of_one_kind_are_said_once_with_a_count_and_the_tool_s_names_stay_out_of_what_shows():
    items = [note("making.send", [c], f"{c[:2]}: the hole for {c} at 0.000 m is 0 mm from its start, where 44 mm is asked") for c in ("B2.c1", "B3.c1", "P1.c1", "P2.c1")]
    items.append(note("timber.meet", ["MT.1"], "MT.1 is stated bound, but P1 and B1 are not side by side there"))
    got = report.merged(items)
    assert got[0] == (4, "4: the hole for B2.c1 at 0.000 m is 0 mm from its start (B2.c1, B3.c1 and 2 more)") and got[1][0] == 1, got
    words = "By year 3 it covers 3.10 m (plants.cover). It rests on these guessed figures: clematis-armandi: extension.leaderMPerSeason 2.50 m. Fine  [standing.timber]"
    assert report._plain(words) == "By year 3 it covers 3.10 m. Fine", report._plain(words)


def test_a_summary_line_is_the_note_s_short_else_a_whole_clause_and_an_echo_is_counted_once_under_its_owner():
    items = [dict(note("making.send", [c], f"{c}: the hole sits 12 mm from the end, where 44 mm is asked"), short="a hole too near a timber's end") for c in ("B2.c1", "B3.c1", "B4.c1")]
    items.append(dict(note("standing.timber", ["B2.c1"], "B2.c1: the hole is near the end"), echo_of="making.send"))
    items.append(note("timber.meet", ["MT.1"], "MT.1: the two (P1, B1) are not side by side there. They miss by 40 mm"))
    items.append(note("plants.cover", ["covP1"], "covP1 (cover of P1.c1, at least 3.05 m by year 3): not reached"))
    got = report.merged(items)
    assert got[0] == (3, "3: a hole too near a timber's end (B2.c1, B3.c1 and B4.c1)"), got
    assert (1, "the two (P1, B1) are not side by side there (MT.1)") in got and (1, "cover of P1.c1, at least 3.05 m by year 3 (covP1)") in got, got
    assert sum(c for c, _ in got) == 5 and not any("..." in line for _, line in got)
    assert report.clause("it moves 0.63 mm at most. Then more") == "it moves 0.63 mm at most" and report.clause("held by 2.5 kN; bare") == "held by 2.5 kN"


def test_the_3d_view_s_arithmetic_passes_under_node_and_its_page_carries_the_model_and_the_same_source():
    node = shutil.which("node")
    if not node:
        print("    skipped: no node on this machine, so the 3D view's arithmetic (tests/test_view3d.mjs) is not run")
    else:
        done = subprocess.run([node, "--test", "tests/test_view3d.mjs"], cwd=REPO, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    box = {"id": "P1", "kind": "timber", "of": None, "color": [0.8, 0.7, 0.5], "positions": [0, 0, 0, 1, 0, 0, 0, 1, 0], "indices": [0, 1, 2]}
    hole = dict(box, id="P1:hole:P1.c1", kind="hole", of="P1")
    found = {"notes": [note("making.send", ["P1.c1"], "P1.c1: a hole near the end, by 3 mm", "no"), note("timber.post", ["P1"], "P1: unknown sway", "unknown"),
                       dict(note("standing.timber", ["P1"], "P1: echo", "no"), echo_of="making.send")]}
    info = report.model_info({"bodies": [box, hole]}, found, {"P1": {"word": "post", "section_mm": [80, 110], "length_m": 2.731}})
    assert info["P1"]["label"] == "P1, a post, 80 x 110 mm, 2.73 m: 1 note" and info["P1"]["worst"] == "unknown", info
    assert info["P1:hole:P1.c1"]["label"].startswith("a hole for P1.c1 in P1: 1 note") and info["P1:hole:P1.c1"]["worst"] == "no", info
    page = report.viewer({"bodies": [box, hole]}, info, "<figure>flat</figure>")
    assert report.VIEW_SOURCE.read_text(encoding="utf-8") in page and 'data-g="cuts"' in page and 'data-g="needs"' in page and '<details id="v3flat">' in page
    assert 'id="v3years"' not in page  # no years in the model: no slider
    years = [{"id": "y0", "year": 0, "name": "Planted"}, {"id": "y3", "year": 3, "name": "Year 3"}]
    cover = dict(box, id="cov:c1:y3", kind="cover", of="c1", year="y3", pace="fast")
    grown = {"years": years, "bodies": [dict(box, until="y3"), cover]}
    info = report.model_info(grown, found, {}, {"P1": "branch"})
    assert info["P1"]["label"] == "P1, a branch: 1 note" and info["cov:c1:y3"]["label"].startswith("cover along c1, as far as the plant has got by Year 3 (fast growth)"), info
    page = report.viewer(grown, info, "")
    assert 'id="v3years"' in page and 'max="1"' in page and 'data-g="plants" checked' in page and '"until":"y3"' in page and '"pace":"fast"' in page
    assert report.note_line(note("timber.meet", ["P3"], "P3 is stated bolted, but P1 and P3 are not side by side there (by 40 mm); move one")) == "P3 is stated bolted, but P1 and P3 are not side by side there (by 40 mm)"
    assert report.note_line(dict(note("timber.meet", ["P3"], "P3 is stated bolted, but no"), short="bolted where they do not touch")) == "bolted where they do not touch"


def test_what_shows_is_counted_without_the_folded_parts():
    page = "<html><head><title>x</title></head><body><p>five</p><details><summary>a</summary>" + "y" * 500 + "</details><p>six &amp;</p></body></html>"
    assert report.shown_chars(page) == len("five six &")


def test_a_command_that_fails_is_said_in_one_line_with_its_folder_named_as_the_commands_name_it():
    run = report.Run(WILLOWS)
    ok, said = run("table", "no-such-verb")
    assert not ok and "failed" in said and str(WILLOWS.resolve()) not in said and "\n" not in said, said
    assert run.clean(str(WILLOWS.resolve()).replace("\\", "/") + " and " + str(WILLOWS.resolve()).replace("\\", "\\\\")) == f"{run.shown} and {run.shown}"


def test_the_sentence_at_the_top_is_the_table_s_own_headline_read_from_its_real_words():
    sys.path.insert(0, str(REPO / "tests"))
    from bower import notes as N, table  # noqa: E402
    from test_table import _started, a_book  # noqa: E402
    with tempfile.TemporaryDirectory() as tmp:
        folder = _started(tmp)
        table.look(folder, a_book(), registry={})
        run = report.Run(Path(folder))
        ok_w, words = run("table", "said", "--stops")
        ok_j, as_json = run("table", "said", "--stops", "--json")
        assert ok_w and ok_j, (words, as_json)
        first, groups = report._groups(run, words, as_json)
        found = N.read(folder)
        head = table.headline(found)
        assert first == head["line"] and "things open" not in first, (first, head["line"])
        stops = table.stops(found)
        labels = [label for label, _ in groups]
        heads = [x for x in words.splitlines() if x and not x.startswith(" ")]
        assert sorted(labels) == sorted(label for key, label in report.GROUPS if stops.get(key)), labels
        keys = {label: key for key, label in report.GROUPS}
        place = [next((k for k, h in enumerate(heads) if h.startswith(report.TABLE_HEADS.get(keys[label], label))), len(heads)) for label in labels]
        assert place == sorted(place), (labels, heads)  # in the order the table says them
        assert all(len(items) == len(stops[key]) for key, label in report.GROUPS for la, items in groups if la == label)
        stale = report._groups(run, "These notes are of an earlier state of the folder: it has changed.\n" + head["line"] + "\nSince the last look: nothing open has changed.\n", as_json)[0]
        assert stale.startswith("These notes are of an earlier state") and head["line"] in stale and stale.endswith("nothing open has changed.")  # each line the table leads with, in its order


def test_the_page_s_groups_are_the_table_s_own_list_so_a_new_group_needs_no_change_here():
    from bower import table
    keys = [k for k, _ in report.GROUPS]
    assert [k for k, _ in table.STOPS if k != "accepted"] == keys[:-1] and keys[-1] == "unanswered", keys  # every group the table has, in its order; costs accepted are not open
    titles = dict(table.STOPS)
    assert all(label == report.SHORT_LABELS.get(k, titles[k][:1].upper() + titles[k][1:]) for k, label in report.GROUPS if k in titles)  # the page's short words, else the table's own
    if "tool" in titles:
        assert "not a fault of the design" in dict(report.GROUPS)["tool"]  # the tool's own gaps said plainly as the tool's, not the design's


def test_the_notes_whose_ways_out_are_still_looked_for_are_a_group_of_their_own_in_the_table_s_place():
    """The table's own group for a note whose check has not looked for its cures yet (table.stops "designer_cures_pending"), read from the table's real words: its own row, in the table's order, never under "no move"."""
    import json

    from bower import meetings, table
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        found = {"of": "s1", "notes": [
            {"check": "room.spans", "says": "no", "about": ["S8", "B5"], "text": "S8 runs through B5.", "moves": [], meetings.CURES_KEY: meetings.CURES_NOT_YET},
            {"check": "timber.meet", "says": "no", "about": ["P1"], "text": "P1 and P2 do not meet.", "moves": []},
            {"check": "making.send", "says": "costs", "about": ["P1"], "text": "A cost.", "accept_n": 1}], "offers": []}
        stops = table.stops(found)
        assert stops["designer_cures_pending"] and stops["unsorted"] and stops["costs"], {k: len(v) for k, v in stops.items() if isinstance(v, list)}
        first, groups = report._groups(report.Run(folder), table.stops_words(found, folder), json.dumps(stops))
        labels = [label for label, _ in groups]
        assert labels == ["Yours, ways out being worked out", "Not sorted", "Costs for you to accept"], labels
        assert [n["about"] for n in groups[0][1]] == [["S8", "B5"]] and first == table.headline(found)["line"]


def test_a_page_is_short_with_the_rest_folded_its_pictures_beside_it_nothing_outside_and_one_file_on_asking():
    if not WILLOWS.exists():
        print("    skipped: no releases beside this checkout")
        return
    scratch = Path(tempfile.mkdtemp())
    try:
        folder = scratch / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        began = time.perf_counter()
        path, took, spent = report.report(folder, scratch / "page", quick=True)
        page = path.read_text(encoding="utf-8")
        for heading in report.SECTIONS:
            assert f"<h2>{heading}</h2>" in page, heading
        assert report.shown_chars(page) <= report.SHOWN_CHARS, report.shown_chars(page)
        shown = FOLDED.sub("", page)
        assert not report.LIBRARY_KEY.search(re.sub(r"<[^>]+>", " ", shown)) and not re.search(r"\[[a-z]+\.[a-z.]+\]", shown)
        named = set(re.findall(r'(?:src|href)="([^"]+)"', page))
        assert named and all((path.parent / n).exists() for n in named), [n for n in named if not (path.parent / n).exists()]
        assert not re.search(r"[A-Za-z]:[\\/]|\\\\|/Users/|/home/|file:|https?:", page), re.search(r".{40}(?:[A-Za-z]:[\\/]|/Users/|/home/|file:|https?:).{40}", page)
        scripts = re.findall(r"(?s)<script([^>]*)>(.*?)</script>", page)
        assert all('type="application/json"' in a or 'type="module"' in a for a, _ in scripts) and not re.search(r"import[^;]*from|fetch\(|XMLHttpRequest", "".join(s for _, s in scripts))
        assert ("<canvas" in page) == bool(scripts) and "@import" not in page and "url(" not in page
        alone = report.model_page(folder, scratch / "model")[0].read_text(encoding="utf-8")
        assert "<canvas" in alone and "<h2>" not in alone
        words = report.timber_words(folder)
        assert words and all(w for w in words.values()), words
        assert "a picture of each piece" not in spent  # --quick
        again, took_again, _ = report.report(folder, scratch / "one", quick=True, one_file=True)  # the notes now kept: reused
        single = again.read_text(encoding="utf-8")
        assert "the notes reused" in single and all(src.startswith("data:image/png;base64,") for src in re.findall(r'src="([^"]+)"', single)) and "href=" not in single
        print(f"    {report.shown_chars(page)} characters shown; {took:.0f} s with the checks, {took_again:.0f} s with the notes kept; {time.perf_counter() - began:.0f} s in all")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


HOSTILE = '<img src=x onerror=alert(1)> & "B2"'  # what a design's author could type into an id or a note


def test_no_text_from_the_design_reaches_the_page_as_markup():
    items = [note("making.send", [HOSTILE], f"{HOSTILE}: a hole too near the end, by 3 mm")]
    line = report.merged(items)[0][1]
    assert HOSTILE in line and "<img" not in report._list([line]) and "&amp;" in report._list([line])
    body = {"id": HOSTILE, "kind": "timber", "of": None, "color": [1, 1, 1], "positions": [0, 0, 0, 1, 0, 0, 0, 1, 0], "indices": [0, 1, 2]}
    info = report.model_info({"bodies": [body]}, {"notes": items}, {}, {})
    page = report.viewer({"bodies": [body]}, info, "")
    assert "<img" not in page and "</script><img" not in page and "\\u003cimg" in page, page[-600:]
    assert all("<img src=x" not in x for x in (report._img(HOSTILE, "", HOSTILE), report._img(None, HOSTILE, "")))


# --- a stub of the table's live server (bower/serve.py), with a /state written by hand: the live page tried against it ---

def _stub_head():
    """The stub's headline and since line in the table's own words (table.headline), for the groups the stub shows and a last look that also had a no on B1."""
    from bower import table
    item = lambda check, about, says, short=None: {"n": [], "about": about, "check": check, "says": says, "text": f"{about[0]}: {short or check}.", "short": short}  # noqa: E731
    groups = {"designer": [item("making.send", ["P1.c1"], "no", "a hole too near a timber's end"), item("timber.meet", ["P1"], "unknown")], "growth": [item("wants.held", ["covP1"], "unknown")]}
    before = table.headline({"of": "s0"}, None, {**groups, "designer": groups["designer"] + [item("timber.meet", ["B1"], "no")]})
    head = table.headline({"of": "s1"}, before["seen"], groups)
    return head["line"], head["since"]


STUB_LINE, STUB_SINCE = _stub_head()
STATE = {"schema": "bower.live/1", "name": "stub", "opened": "trials/stub", "state": "s1", "version": "v1", "busy": True, "fresh": True, "model_state": "m1", "model_ready": True, "model": None,
         "stops": {"line": STUB_LINE, "since": STUB_SINCE, "echoes": 1, "older": [],
                   "groups": [{"who": "designer", "title": "Yours, with a move", "count": 2,
                               "rows": [{"short": "a hole too near a timber's end", "count": 2, "about": ["P1.c1", "B1.c1"], "check": "making.send", "word": "no", "text": "", "offers": [1]},
                                        {"short": None, "count": 1, "about": ["P1"], "check": "timber.meet", "word": "unknown", "text": HOSTILE, "offers": [2]}]},
                              {"who": "growth", "title": "A growth run", "count": 1, "rows": [{"short": "cover not shown without a growth run", "count": 1, "about": ["covP1"], "check": "wants.held", "word": "unknown", "text": "", "offers": []}]}],
                   "unanswered": [{"voice": "plants", "named": "what the plants can climb", "how": "waiting", "left_out": [], "asking": True, "tool_changed": False}]},
         "offers": {"1": {"words": "move the hole 44 mm in from the end", "commands": ["nudge P1 ..."], "check": "making.send"}, "2": {"words": HOSTILE, "commands": [], "check": "timber.meet"}},
         "wants": [{"id": "glue", "words": "at most 500 glue lines", "answer": "fine", "why": "held"}, {"id": "covP1", "words": "cover of P1.c1", "answer": "no", "why": HOSTILE}],
         "unled": [{"support": "B2.c1", "plants": ["q6"], "said": [f"The simulator did not lead q6 onto B2.c1: it joins supports only where they touch. {HOSTILE}"]}],
         "journal": [{"did": "restring", "words": "restring S8", "by": "agent"}], "answer": "covP1 no longer holds.\nglue holds.\n\nThe rest of the table's words.",
         "now": {"line": STUB_LINE, "offers": [{"n": 1, "words": "move the hole 44 mm in from the end", "about": ["P1.c1"], "unjudged": False}], "more_offers": 1, "costs": None, "untried": None, "numbered": True},
         "order": {"head": "2 steps; on the feet as stated none needs a prop.", "fresh": True, "steps": [{"n": 1, "words": f"1. P1 on its foot: stands. {HOSTILE}", "pieces": ["P1"]}, {"n": 2, "words": "2. P2 on its foot: stands.", "pieces": ["P2"]}]},
         "work": None,  # what the server is working out and what waits behind it (serve.Work.said), or null
         "growing": {"plants": 2, "lock": False, "last_at": "2026-12-10T18:35:00+00:00", "last_s": 12, "run": None}}  # growing the planting from the page (serve.Live.growing_said): no run in hand


def _box(bid, kind, lo, hi, **more):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    return {"id": bid, "kind": kind, "of": None, "color": [0.86, 0.74, 0.55], "positions": [x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1],
            "indices": [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7], **more}


MODEL = {"schema": "bower.model/1", "units": "m", "frame": "site", "years": [{"id": "y0", "year": 0, "name": "Planted"}, {"id": "y3", "year": 3, "name": "Year 3"}],
         "bodies": [_box("P1", "timber", [-0.05, -0.05, 0], [0.05, 0.05, 3], word="post"), _box("B1", "timber", [0, -0.05, 2], [2, 0.05, 2.1], word="branch", **{"from": "y3"}),
                    _box("cov", "cover", [-0.1, 0.06, 0], [-0.02, 0.12, 1.5], of="P1.c1", year="y3", pace="slow"), _box("WALL", "block", [-2, 0.8, 0], [3, 1.0, 2.6])],
         "handles": [{"line": "P1", "anchor": 0, "at": [0, 0, 0], "kind": "end"}, {"line": "P1", "anchor": 1, "at": [0, 0, 1.5], "kind": "middle"}, {"line": "P1", "anchor": 2, "at": [0, 0, 3], "kind": "end"},
                     {"line": "B1", "anchor": 0, "at": [0, 0, 2.05], "kind": "end"}, {"line": "B1", "anchor": 1, "at": [2, 0, 2.05], "kind": "end"}]}

STUB_STAGES = [("meetings", "Where timbers meet"), ("room", "Room"), ("making", "The maker's"), ("standing", "How it stands"), ("plants", "The plants"), ("sun", "Sun"), ("making.send", "The maker's send")]
STUB_STEP_S = 1.5  # the stub says one stage each this many seconds


def _trying_now(tried: dict, now: float | None = None) -> dict:
    """The stub's "trying" record and version: one stage said each STUB_STEP_S since the try began; the version moves with each."""
    if not tried:
        return {"trying": None}
    k = len(STUB_STAGES) if tried["cancelled"] else int(((now or time.time()) - tried["at"]) / STUB_STEP_S)
    stages = []
    for i, (check, title) in enumerate(STUB_STAGES):
        said = i < k and not tried["cancelled"]
        stages.append({"check": check, "title": title, "state": "said" if said else "asking" if i == k else "waiting",
                       "before": {"no": 0, "costs": 1, "unknown": 0, "fine": 3} if said else None, "after": ({"no": 1, "costs": 1, "unknown": 0, "fine": 2} if check == "meetings" else {"no": 0, "costs": 1, "unknown": 0, "fine": 3}) if said else None,
                       "came": ["[no] B1: " + HOSTILE] if said and check == "meetings" else [], "went": [], "came_open": 1 if said and check == "meetings" else 0, "went_open": 0})
    done = k >= len(STUB_STAGES)
    record = {"id": f"try-{tried['n']}", "what": tried["what"], "since_s": round(time.time() - tried["at"], 1), "stages": stages, "quick_done": k >= 3, "done": done, "would_keep": (False if done else None), "answer": "`take` would take it back: a new no of B1." if done else ""}
    if tried["cancelled"]:
        record["cancelled"] = True
    return {"trying": record, "version": f"v1-{tried['n']}-{min(k, len(STUB_STAGES))}-{int(tried['cancelled'])}"}


def model_answer() -> dict:
    """/model as bower/serve.py answers it: the model, the handles and the points along each timber beside it (tests/test_serve.py holds the real one to this shape)."""
    return {"state": "m1", "model": {k: v for k, v in MODEL.items() if k != "handles"}, "handles": MODEL["handles"],
            "along": {"B1": {"length": 2.0, "points": [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]}},
            "plants": [{"id": "p1", "taxon": "akebia-quinata", "bed": "bed1", "climbs": ["c1"]}], "taken": ["B1", "P1", "bed1", "c1", "p1"],
            "beds": [_box("bed1:bed", "plant", [0.4, -0.3, 0], [0.55, -0.15, 0.15], of="bed1")], "on": {"c1": {"how": "along", "lines": ["P1"]}},
            "grown": {"fresh": True, "supports": [{"support": "c1", "length_m": 2.0, "plants": ["p1"], "points": [[0.4, 0.06, 0.2], [0.4, 0.06, 2.2]],
                                                   "phases": [{"phase": "y5", "year": 5, "as_modelled_m": 1.5, "low_m": 0.9, "high_m": 1.8}], "falls": [],
                                                   "said": [{"plant": "p1", "run": "as_modelled", "kind": "no_way_on", "years": [1, 3], "words": "Of p1 at c1, the simulator had a stem find no way on there.", "in_text": False}],
                                                   "unled": None}]}}


STEMS = {"ok": True, "of": "s0", "run": "as_modelled", "not_drawn": ["the low and high runs", "thickness", "leaves"], "what": "a stub's stems", "phases": ["y5"], "stale": True,
         "says": "This growth run is of the design as it stood before your last changes: grow again to see it as it is now.",
         "phase": {"phase": "y5", "year": 5, "day": 1760, "counts": {"stems": 1, "points": 2}, "stems": [{"plant": "p1", "order": 0, "points": [[0.4, 0.06, 0.2], [0.4, 0.06, 1.6]]}]}}  # /stems as bower/serve.py answers it


def stub(port: int = 0):
    """A server shaped as bower/serve.py's: the page with a fresh nonce and its policy, /state and /model with the token, the POSTs answered in words."""
    import json
    import secrets
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlparse
    token, posted, tried = "stub-token", [], {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, status, body, kind="application/json", headers=()):
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url, query = urlparse(self.path), parse_qs(urlparse(self.path).query)
            if url.path == "/":
                nonce = secrets.token_urlsafe(12)
                page = report.LIVE_PAGE.read_text(encoding="utf-8").replace("__NONCE__", nonce).encode("utf-8")
                return self.send(200, page, "text/html", [("Content-Security-Policy", f"default-src 'self'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'")])
            if (query.get("t") or [""])[0] != token:
                return self.send(403, {"ok": False, "answer": "refused: no token"})
            if url.path == "/state":
                return self.send(200, {**STATE, **_trying_now(tried)})
            if url.path == "/model":
                return self.send(200, model_answer())
            if url.path == "/stems":
                return self.send(200, STEMS)
            self.send(404, {"ok": False, "answer": "no such"})

        def do_POST(self):
            url, query = urlparse(self.path), parse_qs(urlparse(self.path).query)
            if (query.get("t") or [""])[0] != token:
                return self.send(403, {"ok": False, "answer": "refused: no token"})
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            posted.append((url.path, body))
            out = {"ok": True, "answer": f"{url.path[1:]} {json.dumps(body)}: done (a stub)", "state": "s1"}
            if url.path in ("/take", "/move", "/back", "/accept", "/unaccept"):
                out["now"] = STATE["now"]  # the answer's tail as the server gives it (table.now_fields)
            if url.path == "/try":
                out["ghost"] = {"schema": "bower.model/1", "bodies": [_box("B1", "timber", [0, -0.05, 2.3], [2, 0.05, 2.4])], "lines": ["B1"]}
                tried.update({"n": tried.get("n", 0) + 1, "at": time.time(), "what": body.get("move") or f"offer {body.get('n')}", "cancelled": False})
                out["trying"] = f"try-{tried['n']}"
                out["what"] = tried["what"]
            if url.path == "/try/cancel" and body.get("id") == f"try-{tried.get('n')}":
                tried["cancelled"] = True
            self.send(200, out)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return server, token, posted


def test_the_live_page_is_served_with_its_nonce_and_the_stub_answers_as_the_table_s_server_does():
    import json
    import threading
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen
    assert report.live_view(report.LIVE_PAGE.read_text(encoding="utf-8")) == report.VIEW_SOURCE.read_text(encoding="utf-8").strip("\n"), "run python -m bower.report --build-live"
    server, token, posted = stub()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        page = urlopen(f"{base}/?t={token}").read().decode("utf-8")
        assert "__NONCE__" not in page and re.search(r'<script type="module" nonce="[\w-]+">', page)
        try:
            urlopen(f"{base}/state")
            raise AssertionError("a /state without the token was answered")
        except HTTPError as error:
            assert error.code == 403
        assert json.loads(urlopen(f"{base}/state?t={token}").read())["model"] is None and json.loads(urlopen(f"{base}/model?t={token}").read())["model"]["bodies"]
        said = json.loads(urlopen(Request(f"{base}/try?t={token}", data=b'{"n": 1}', headers={"Content-Type": "application/json"})).read())
        assert said["ok"] and said["ghost"]["lines"] == ["B1"] and posted == [("/try", {"n": 1})] and said["trying"] == "try-1"
        rec = json.loads(urlopen(f"{base}/state?t={token}").read())
        assert rec["trying"]["id"] == "try-1" and rec["trying"]["stages"][0]["state"] in ("asking", "said")
        urlopen(Request(f"{base}/try/cancel?t={token}", data=b'{"id": "try-1"}', headers={"Content-Type": "application/json"})).read()
        assert json.loads(urlopen(f"{base}/state?t={token}").read())["trying"]["cancelled"]
        later = _trying_now({"n": 2, "at": 0.0, "what": "x", "cancelled": False}, now=STUB_STEP_S * 3.5)["trying"]
        assert later["quick_done"] and [st["state"] for st in later["stages"]][:5] == ["said", "said", "said", "asking", "waiting"]
    finally:
        server.shutdown()


if __name__ == "__main__" and sys.argv[1:2] == ["--stub"]:  # python tests/test_report.py --stub [port]: the live page against the stub, to try in a browser
    server, token, _ = stub(int(sys.argv[2]) if len(sys.argv) > 2 else 5319)
    print(f"http://127.0.0.1:{server.server_address[1]}/?t={token}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print(f"{len(tests)} passed")
