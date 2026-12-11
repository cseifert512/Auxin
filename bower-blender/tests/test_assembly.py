"""In what order it can be put up, and what is propped meanwhile (bower/assembly.py). No Blender needed: python tests/test_assembly.py

The figures in the book used here are made up for these tests.
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import assembly as A  # noqa: E402
from bower import book as books  # noqa: E402
from bower import pieces as P  # noqa: E402

P.CUT_RAISES = True  # in the tests a lap's cut that cannot be worked out raises, so a circle is found where it is
from bower import structure  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

FIGURES = {"timber.class": 24, "timber.E_mean_n_per_m2": 11.5e9, "timber.G_mean_n_per_m2": 0.65e9, "timber.density_kg_per_m3": 420, "timber.fm_k_n_per_m2": 24e6, "timber.km": 0.7, "gravity_m_per_s2": 9.81}


def a_book(**more):
    figures = {k: {"value": v, "unit": "a test's", "status": "guess", "source": "made up for a test", "read": False} for k, v in {**FIGURES, **more}.items()}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "standing.json"
        path.write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's standing", "figures": figures}), encoding="utf-8")
        return books.read(path)


def straight(line_id, start, end, depth_axis=(0.0, 1.0, 0.0)):
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), depth_axis)
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), depth_axis)
    return Member(line_id, "primary", 0.1, 0.1, BezierPath((a, b)), family="rib")


def foot(line_id):
    return {"id": f"{line_id}.foot", "line": line_id, "end": "start"}


def lap(mid, a, at_a, b, at_b, made=None):
    out = {"id": mid, "what": "lap", "joins": [{"line": a, "at_m": at_a}, {"line": b, "at_m": at_b}]}
    if made:
        out["made"] = made
    return out


def _step(line: str) -> str:
    """A step's words without what the lifted piece is (its box and mass, said last)."""
    return line.split(" Lifted: ")[0]


def two_posts_and_a_beam() -> Structure:
    s = Structure("posts-and-beam", [straight("A.beam", (-0.3, 0.0, 2.0), (3.3, 0.0, 2.0), (0.0, 0.0, 1.0)), straight("P.1", (0.0, 0.0, 0.0), (0.0, 0.0, 2.0)), straight("P.2", (3.0, 0.0, 0.0), (3.0, 0.0, 2.0))])
    s.feet = [foot("P.1"), foot("P.2")]
    s.meetings = [lap("MT.1", "A.beam", 0.3, "P.1", 2.0, "site"), lap("MT.2", "A.beam", 3.3, "P.2", 2.0, "site")]  # made on site: each timber lifted by itself
    return s


def test_two_posts_and_a_beam_need_no_prop_on_stiff_feet_and_on_pins_fall_out_of_their_plane():
    s = two_posts_and_a_beam()
    found = A.order(s, a_book(), None)
    assert all(st["cases"]["fixed"]["stands"] and not st["cases"]["fixed"]["propped"] for st in found["steps"])
    assert sorted(x for st in found["steps"] for x in st["pieces"]) == ["A.beam", "P.1", "P.2"]
    assert found["still_propped"]["fixed"] == [] and found["still_propped"]["pinned"], found["still_propped"]  # feet in one line: on pins it turns about them
    checks, notes, paint = A.check(s, a_book(), most_mm=None)
    order, propped = [n for n in notes if n["kind"] not in ("arrives_sideways", "one_motion", "lift_unknown")]  # the laps made on site: how the beam arrives is the arrivals' tests' own
    assert order["measure"] and order["text"] == "3 steps; with feet holding stiff none needs a prop; on pins 2 do: P.1 until step 2, A.beam to the end, since without it A.beam, P.1 and P.2 fall.", order["text"]
    assert order["more"][0] == "Of the 2 feet, none states how it holds, so each is tried stiff and as a pin." and order["more"][1].startswith("1. P.1 on its foot: stands (alone, moves ")
    assert _step(order["more"][1]).endswith("if its foot holds it stiff; on a foot that only pins it, falls: prop it until step 2.")
    assert any(x.startswith("The order is chosen to need the fewest props with pinned feet, step by step, ties broken by the fixed order") for x in order["more"]) and paint == {}
    assert order["figures"]["props"]["fixed"]["steps_propped"] == 0 and order["figures"]["props"]["pinned"]["steps_propped"] == 2
    # the piece propped to the end has a note of its own, at a foot where it has one, with an offer of a cure in words
    assert propped["about"] == ["A.beam"] and propped["says"] == "unknown" and "at" not in propped  # the beam has no foot
    assert checks[0]["lines"] == {"fine": 1, "costs": 0, "no": 0, "unknown": 2}  # the beam propped, and P.2 coming sideways into MT.2 made on site while landing on its foot
    assert propped["text"].endswith("Could: state a foot of either P.1 or P.2 as holding stiff.") and propped["moves"] == [{"do": "foot", "words": "State a foot of either P.1 or P.2 as holding stiff."}]
    assert A.order(s, a_book(), None) == found  # the same folder gives the same order every time
    s.feet[0]["detail"] = {"holds": "stiff", "what": "a flitch cast in"}
    assert A.order(s, a_book(), None)["still_propped"]["pinned"] == []  # and the cure cures it


def test_an_upright_post_on_a_pin_falls_and_on_a_stated_stiff_foot_stands():
    post = straight("B.post", (0.0, 0.0, 0.0), (0.0, 0.0, 2.5))
    s = Structure("post", [post])
    s.feet = [foot("B.post")]
    (st,) = A.order(s, a_book(), None)["steps"]
    assert st["cases"]["fixed"]["stands"] and not st["cases"]["pinned"]["stands"] and st["cases"]["pinned"]["propped"] and st["cases"]["pinned"]["prop_until"] is None
    order, own = [n for n in A.check(s, a_book(), most_mm=None)[1] if n["kind"] != "lift_unknown"]  # what the travel book lacks for the lift: its own test
    assert _step(order["more"][1]).endswith("on a foot that only pins it, falls: prop it to the end.") and own["about"] == ["B.post"] and own["text"].endswith("Could: state B.post's foot as holding stiff.")
    s.feet[0]["detail"] = {"holds": "stiff", "what": "a steel flitch cast in"}  # a foot that states how it holds is held so in both cases
    (st,) = A.order(s, a_book(), None)["steps"]
    assert st["cases"]["pinned"]["stands"] and not st["cases"]["pinned"]["propped"]
    assert A.check(s, a_book(), most_mm=None)[1][0]["more"][0] == "Its one foot states how it holds, and is held as stated."


def test_where_every_foot_is_stated_each_step_says_the_one_case_that_is():
    s = two_posts_and_a_beam()
    s.feet[0]["detail"] = {"holds": "stiff", "what": "a flitch cast in"}
    s.feet[1]["detail"] = {"holds": "pin", "what": "a pin shoe"}
    order = A.check(s, a_book(), most_mm=None)[1][0]
    steps = [x for x in order["more"] if x[:1].isdigit()]
    assert steps[0].startswith("1. P.1 on its foot, stated stiff: stands alone (moves ") and _step(steps[0]).endswith(") only if its foot holds stiff while it is let go: the feet's own detail is not checked here."), steps[0]
    assert "stands alone" not in steps[1] and "stands alone" not in steps[2]  # each later step is joined to what is up
    assert any("on its foot, stated pin" in x for x in steps)
    assert not any(w in x for x in steps for w in ("if its foot holds it stiff", "on a foot that only pins it", "if the feet hold stiff", "on feet that only pin"))
    assert order["text"].startswith("3 steps; on the feet as stated ") and "on pins" not in order["text"]
    assert "Every foot states how it holds, so each step is said once, on the feet as stated, with every joint stiff. A prop holds a piece's two ends as pins." in order["more"]
    s.feet[1].pop("detail")  # one foot not stated: both cases again
    steps = [x for x in A.check(s, a_book(), most_mm=None)[1][0]["more"] if x[:1].isdigit()]
    assert any("if its foot holds it stiff" in x for x in steps) and not any("stated stiff" in x for x in steps)


def test_a_tie_holds_its_piece_from_the_step_it_goes_up_in_both_cases():
    post = straight("B.post", (0.0, 0.0, 0.0), (0.0, 0.0, 2.5))
    s = Structure("post", [post])
    s.feet = [foot("B.post")]
    (st,) = A.order(s, a_book(), None)["steps"]
    assert not st["cases"]["pinned"]["stands"]  # on a pin it falls
    s.ties = [{"id": "T1", "line": "B.post", "at_m": 2.0, "to": "wall", "point": [0.0, 0.5, 2.0], "holds": "pin"}]
    found = A.order(s, a_book(), None)
    (st,) = found["steps"]
    assert st["cases"]["pinned"]["stands"] and st["cases"]["fixed"]["stands"] and st["ties"] == [{"tie": "T1", "to": "wall", "piece": "B.post"}] and found["ties"] == 1
    assert A.step_words(1, st, None).startswith("1. B.post on its foot, tied to wall (T1): ")


def tripod() -> Structure:
    import math

    turns = [k * 2.0 * math.pi / 3.0 for k in range(3)]
    names = ["A.rib", "B.rib", "C.rib"]
    lines = [straight(n, (1.5 * math.cos(a), 1.5 * math.sin(a), 0.0), (0.05 * math.cos(a), 0.05 * math.sin(a), 2.5)) for n, a in zip(names, turns)]
    s = Structure("tripod", lines)
    s.feet = [foot(n) for n in names]
    ends = {m.id: m.path.length for m in lines}
    s.meetings = [lap("MT.1", "A.rib", ends["A.rib"], "B.rib", ends["B.rib"], "site"), lap("MT.2", "B.rib", ends["B.rib"], "C.rib", ends["C.rib"], "site"), lap("MT.3", "C.rib", ends["C.rib"], "A.rib", ends["A.rib"], "site")]
    return s


def test_a_lone_leaning_rib_on_a_pin_is_propped_until_the_piece_it_laps_to_closes_the_tripod():
    s = tripod()
    steps = A.order(s, a_book(), None)["steps"]
    assert [st["pieces"] for st in steps] == [["A.rib"], ["B.rib"], ["C.rib"]]
    first = steps[0]["cases"]
    assert first["fixed"]["stands"] and not first["fixed"]["propped"]
    assert not first["pinned"]["stands"] and first["pinned"]["prop_until"] == 3  # C.rib, lapped to it, is up at step 3
    assert not any(st["cases"]["pinned"]["propped"] for st in steps[1:])
    notes = A.check(s, a_book(), most_mm=None)[1]
    assert notes[0]["more"][1].startswith("1. A.rib on its foot: stands (alone, moves ") and _step(notes[0]["more"][1]).endswith("on a foot that only pins it, falls: prop it until step 3.")
    props = [n for n in notes if n["kind"] not in ("arrives_sideways", "one_motion", "lift_unknown")]  # made on site, the ribs' sideways ways into their laps are asked about too (the arrivals' own tests)
    assert len(props) == 1 and notes[0]["text"] == "3 steps; with feet holding stiff none needs a prop; on pins 1 does: A.rib until step 3."
    # alone, a rib that leans more than the book allows is propped to the end even on a stiff foot
    alone = Structure("alone", [s.lines[0]])
    alone.feet = [foot("A.rib")]
    found = A.order(alone, a_book(), 0.1)
    (st,) = found["steps"]
    assert st["cases"]["fixed"]["propped"] and st["cases"]["fixed"]["prop_until"] is None and found["still_propped"]["fixed"] == ["A.rib"] and st["cases"]["fixed"]["moves_mm"] > 0.1
    order, own = [n for n in A.check(alone, a_book(), most_mm=0.1)[1] if n["kind"] != "lift_unknown"]
    assert ", more than the book's 0.1 mm) if its foot holds it stiff: prop it to the end;" in order["more"][1]
    assert own["about"] == ["A.rib"] and own["says"] == "costs" and own["at"] == list(alone.lines[0].path.anchors[0].co) and own["text"].startswith("A.rib stays propped to the end even on stiff feet, since without it A.rib moves 1.9 mm, more than the book's 0.1 mm.")


def test_a_piece_taken_away_is_asked_in_both_bounds_and_says_why_the_trees_were_not():
    s = tripod()
    s.lines.append(straight("D.post", (3.0, 0.0, 0.0), (3.0, 0.0, 2.5)))
    s.feet.append(foot("D.post"))
    s.phases = [{"id": "y0", "year": 0}, {"id": "y5", "year": 5}]
    s.line_phases = {"D.post": {"from": None, "until": "y5"}}
    steps = A.order(s, a_book(), None, "it did not answer")["steps"]
    gone = steps[-1]
    assert gone["taken_away"] and gone["pieces"] == ["D.post"] and gone["year"] == 5 and gone["trees"] is None
    assert gone["cases"]["fixed"]["stands"] and gone["cases"]["pinned"]["stands"]  # the tripod is left
    words = A.step_words(len(steps), gone, None)
    assert words.startswith(f"{len(steps)}. D.post taken away in year 5: timber alone stands, moves ") and words.endswith("with the trees at their most, not asked: the plants' voice could not be asked (it did not answer).")


def test_no_note_is_over_four_hundred_characters():
    for folder in (REPO / "work" / "trial-d9-seat", REPO / "work" / "trial-d9-screen", REPO / "work" / "trial-d9-grove"):
        if not folder.exists() or not (REPO / "book" / "standing.json").exists():
            continue
        book = books.read(REPO / "book" / "standing.json")
        notes = A.check(structure.read(folder, sound=False), book, None, most_mm=None, plants="not asked in a test")[1]
        assert all(len(n["text"]) <= 400 for n in notes), [(folder.name, len(n["text"])) for n in notes]
    many = Structure("many", [straight(f"P.{k}", (3.0 * k, 0.0, 0.0), (3.0 * k, 0.0, 2.5)) for k in range(12)])  # twelve lone posts: twelve props on pins
    many.feet = [foot(m.id) for m in many.lines]
    notes = [n for n in A.check(many, a_book(), most_mm=None)[1] if n["kind"] != "lift_unknown"]
    assert all(len(n["text"]) <= 400 for n in notes) and " and 8 more" in notes[0]["text"] and len(notes) == 13


def test_the_voice_answers_in_the_standing_voice_s_shape():
    import subprocess

    folder = REPO / "work" / "trial-d9-screen"
    if not folder.exists() or not (REPO / "book" / "standing.json").exists():
        print("    passed over: no trial-d9-screen or standing book on this machine")
        return
    run = subprocess.run([sys.executable, str(REPO / "bower" / "assembly.py"), str(folder)], capture_output=True, timeout=60)
    out = json.loads(run.stdout.decode("utf-8"))
    assert run.returncode == 0 and set(out) == {"schema", "voice", "of", "made_by", "took_s", "checks", "notes", "paint"}
    assert out["schema"] == "bower.voice/1" and out["voice"] == "assembly" and len(out["made_by"]) == 12 and out["made_by"] == A.MADE_BY
    assert out["checks"][0]["id"] == "site.order" and out["notes"][0]["check"] == "site.order" and str(REPO) not in run.stdout.decode("utf-8")
    assert all(len(n["text"]) <= 400 for n in out["notes"]), [len(n["text"]) for n in out["notes"]]


def test_a_piece_with_nothing_to_bear_on_can_never_be_placed():
    s = two_posts_and_a_beam()
    s.lines.append(straight("Z.loose", (6.0, 0.0, 1.0), (7.0, 0.0, 1.0), (0.0, 0.0, 1.0)))
    checks, notes, _ = A.check(s, a_book(), most_mm=None)
    (no,) = [n for n in notes if n["says"] == "no"]
    assert no["about"] == ["Z.loose"] and no["text"].startswith("Z.loose can never be placed: it has nothing to bear on")
    assert checks[0]["lines"]["no"] == 1 and len(A.order(s, a_book(), None)["steps"]) == 3


def test_pieces_joined_in_the_shop_go_up_as_one_lift():
    s = two_posts_and_a_beam()
    s.meetings[0] = lap("MT.1", "A.beam", 0.3, "P.1", 2.0, made="shop")
    steps = A.order(s, a_book(), None)["steps"]
    assert sorted(map(sorted, (st["pieces"] for st in steps))) == [["A.beam", "P.1"], ["P.2"]], steps
    lift = next(st for st in steps if len(st["pieces"]) == 2)
    assert lift["shop"] == ["MT.1"]
    more = A.check(s, a_book(), most_mm=None)[1][0]["more"]
    assert any("The piece of " in x and "A.beam" in x and "P.1" in x and ", put together in the shop, on P.1's foot" in x for x in more), more
    assert not any("taken as made in the shop" in x for x in more)  # MT.1 states it: nothing taken


def test_a_lap_that_does_not_say_where_it_is_made_goes_up_with_its_travel_piece_and_stated_on_site_each_timber_by_itself():
    s = a_beam_before_two_posts()  # one travel piece (no modules), the two laps unstated: made in the shop, as the travel check takes it
    steps = A.order(s, a_book(), None)["steps"]
    assert [sorted(st["pieces"]) for st in steps] == [["B", "P1", "P2"]] and sorted(steps[0]["shop"]) == ["MT.1", "MT.2"], steps
    more = A.check(s, a_book(), most_mm=None)[1][0]["more"]
    assert more[1].startswith("1. The piece of ") and ", put together in the shop, on the feet of " in more[1], more[1]
    (said,) = [x for x in more if "taken as made in the shop" in x]
    assert said.startswith("The laps MT.1 and MT.2 are taken as made in the shop, since none states where they are made") and "join ... --made=site" in said and "each timber would be lifted by itself" in said and "not worked out here" in said
    site = a_beam_before_two_posts("site")
    steps = A.order(site, a_book(), None)["steps"]
    assert sorted(len(st["pieces"]) for st in steps) == [1, 1, 1] and not any(st["shop"] for st in steps)
    assert not any("taken as made in the shop" in x for x in A.check(site, a_book(), most_mm=None)[1][0]["more"])
    from bower import pieces

    assert pieces.made_where(s, s.meetings[0]) == {"made": "shop", "stated": False, "why": pieces.MADE_WHY["shop"]}
    assert pieces.made_where(site, site.meetings[0])["stated"] is True
    s.modules = [{"id": "U1", "members": ["B", "P1"]}, {"id": "U2", "members": ["P2"]}]  # two travel pieces: the lap between them is made on site
    assert pieces.made_all(s)["MT.2"]["made"] == "site" and pieces.made_all(s)["MT.1"]["made"] == "shop"


def _with_travel_book(figures, run):
    """Run `run()` with the travel book variable pointed at a book made here (None: at an empty folder)."""
    import os

    with tempfile.TemporaryDirectory() as tmp:
        if figures is not None:
            fs = {k: {"value": v, "unit": "a test's", "status": "guess", "source": "made up for a test", "read": False} for k, v in figures.items()}
            (Path(tmp) / "travel.json").write_text(json.dumps({"schema": books.SCHEMA, "name": "a test's travel", "figures": fs}), encoding="utf-8")
        was = os.environ.get(A.TRAVEL_BOOK_VARIABLE)
        os.environ[A.TRAVEL_BOOK_VARIABLE] = tmp
        try:
            return run()
        finally:
            if was is None:
                os.environ.pop(A.TRAVEL_BOOK_VARIABLE)
            else:
                os.environ[A.TRAVEL_BOOK_VARIABLE] = was


def _laid(name, start, end):
    """A straight 0.1 x 0.14 m timber, its depth up: the bench order's tests lay them flat."""
    return Member(name, "primary", 0.1, 0.14, straight(name, start, end, (0.0, 0.0, 1.0)).path, family="rib")


def a_rib_between_two_posts() -> Structure:
    """B lies across A1 and A2, above A1 and below A2: its two notches face opposite ways. Unstated laps of one travel piece: made in the shop."""
    s = Structure("between", [_laid("A1", (0.0, -0.6, 0.0), (2.0, -0.6, 0.0)), _laid("A2", (0.0, 0.6, 0.14), (2.0, 0.6, 0.14)), _laid("B", (1.0, -1.0, 0.07), (1.0, 1.0, 0.07))])
    s.meetings = [dict(lap("L.1", "A1", 1.0, "B", 0.4), cut_share=0.5), dict(lap("L.2", "A2", 1.0, "B", 1.6), cut_share=0.5)]
    return s


def a_woven_triangle() -> Structure:
    """Three timbers flush in one plane, each lapped over the next and under the one before: every timber's two notches face opposite ways."""
    corners = [(0.0, 0.0), (2.0, 0.0), (1.0, 1.732)]
    lines = []
    for i, name in enumerate("ABC"):
        p, q = corners[i], corners[(i + 1) % 3]
        d = ((q[0] - p[0]) * 0.25, (q[1] - p[1]) * 0.25)
        lines.append(_laid(name, (p[0] - d[0], p[1] - d[1], 0.0), (q[0] + d[0], q[1] + d[1], 0.0)))
    s = Structure("woven", lines)
    s.meetings = [dict(lap(f"L.{k + 1}", a, 2.5, b, 0.5), cut_share=0.5) for k, (a, b) in enumerate((("A", "B"), ("B", "C"), ("C", "A")))]
    return s


def test_a_shop_piece_is_laid_in_an_order_where_each_lap_drops_in_and_a_rib_between_two_posts_is_found_to_go_between_them():
    was = A.WORK["bench"]
    notes, fig = A.arrivals(a_rib_between_two_posts(), {"steps": []})
    (laid,) = [n for n in notes if n["kind"] == "laid_for_laps"]
    bench = fig["shop"][0]["bench"]
    assert bench["ok"] and bench["order"] in (["A1", "B", "A2"], ["A2", "B", "A1"]), bench["order"]  # B can never be laid after both posts
    assert bench["opposed"] == [{"piece": "B", "laps": ["L.1", "L.2"], "with": ["A1", "A2"]}]
    assert f"In this order each lap drops in: {', '.join(bench['order'])}." in laid["text"], laid["text"]
    assert "B's notches for L.1 and L.2 face opposite ways (it lies against A1 on one face and A2 on the opposite face), so it cannot be laid after both." in laid["text"]
    assert f"In this order it goes onto {bench['order'][0]}, and {bench['order'][2]} goes onto it from the other side." in laid["text"]
    assert f"({bench['tried']} partial orders tried.)" in laid["text"] and A.WORK["bench"] - was >= bench["tried"] > 0  # counted (both ways up are searched)
    assert not [n for n in notes if n["kind"] == "bench_order"]


def test_a_woven_triangle_has_no_order_and_says_which_timber_fails_where_and_a_capped_search_says_so():
    notes, fig = A.arrivals(a_woven_triangle(), {"steps": []})
    (no,) = [n for n in notes if n["kind"] == "bench_order"]
    assert no["says"] == "no" and no["waits_on"] == "designer" and no["short"] == A.SHORT["bench_order"]
    assert no["text"].startswith("A, B and C: no bench order makes each timber's laps in one motion within their fit (2 mm, this tool's own figure, or what a lap's own way in leaves). Best found, "), no["text"]
    assert "at once: " in no["text"] and "it cannot enter" in no["text"]  # the timber laid last cannot go into one of its two laps on any one motion
    last = fig["shop"][0]["bench"]["order"][-1]
    assert f" {last} lies between timbers lapped on opposite faces." in no["text"] and "So each lap is cut for its own way in." in no["text"]
    assert not P.cut_ways(a_woven_triangle())  # the order gave none: no record carries a motion nobody chose
    assert no["moves"][0]["words"].startswith("Put one of ") and "together on site, still cut in the shop" in no["moves"][0]["words"] and "lies against both the others on the same face" in no["moves"][0]["words"]
    was = A.BENCH_TRIES_MOST
    A.BENCH_TRIES_MOST = 4
    try:
        notes, fig = A.arrivals(a_woven_triangle(), {"steps": []})
    finally:
        A.BENCH_TRIES_MOST = was
    (no,) = [n for n in notes if n["kind"] == "bench_order"]
    assert "The search stopped at its cap of 4 partial orders, so a better one may exist." in no["text"] and fig["shop"][0]["bench"]["tried"] == 4


def _leaned(name, start, end, deg):
    """As _laid, its section turned `deg` about its run: its side faces lean that much."""
    a = math.radians(deg)
    return Member(name, "primary", 0.1, 0.14, straight(name, start, end, (0.0, math.sin(a), math.cos(a))).path, family="rib")


def a_post_across_two_leaning_beams(deg=3.0, fit="curve", made=None) -> Structure:
    """P lies across A1 and A2, both below it, one leaning twice as far as the other: laid by name, P makes both laps at once, and each lap alone would want its own way in."""
    s = Structure("pair", [_leaned("A1", (0.0, -0.6, 0.0), (2.0, -0.6, 0.0), deg), _leaned("A2", (0.0, 0.6, 0.0), (2.0, 0.6, 0.0), deg / 2.0), _laid("P", (1.0, -1.0, 0.07), (1.0, 1.0, 0.07))])
    s.meetings = [dict(lap("L.1", "A1", 1.0, "P", 0.4), cut_share=0.5, fit=fit), dict(lap("L.2", "A2", 1.0, "P", 1.6), cut_share=0.5, fit=fit, **({"made": made} if made else {}))]
    return s


def test_a_timber_making_two_laps_in_one_motion_has_both_notches_cut_for_that_motion_and_the_order_says_what_the_records_carry():
    import numpy as np

    s = a_post_across_two_leaning_beams()
    notes, fig = A.arrivals(s, {"steps": []})
    (st,) = [st for st in fig["shop"][0]["bench"]["steps"] if len(st["laps"]) == 2]
    assert st["piece"] == "P" and st["laps"] == ["L.1", "L.2"]
    cut = P.cut_ways(s)
    assert sorted(cut) == ["L.1", "L.2"] and all(c["piece"] == "P" for c in cut.values())
    d = np.asarray(st["motion"]) / np.linalg.norm(st["motion"])  # the way P comes in
    for m in s.meetings:
        plays = []
        for lid in ("A1", "A2", "P"):
            notch = P.lap_notch(s, m, lid)
            if notch is None or lid not in [e["line"] for e in m["joins"]]:
                continue
            w = notch["walls"]
            assert w["one_motion"] and w["off_square_deg"] > 0.0
            arrives = d if lid != "P" else -d  # how the other timber comes into this one's notch
            assert float(np.dot(w["way_in"], arrives)) > 1.0 - 1e-6, (m["id"], lid, w["way_in"], arrives)
            k = w["rows"] and len(w["plus"]) // w["rows"]
            for side in ("plus", "minus"):  # the walls are swept along it: up each station's row, the samples step along the way in
                row = np.asarray(w[side][:k])
                for a, b in zip(row[:-1], row[1:]):
                    assert abs(abs(float(np.dot((b - a) / np.linalg.norm(b - a), w["way_in"]))) - 1.0) < 1e-6
            plays.append(w["play_m"])
        assert st["play_mm"][m["id"]] == round(max(plays) * 1000.0, 1)  # the order says what the records carry
        assert st["play_mm"][m["id"]] > st["alone_mm"][m["id"]]
    (laid,) = [n for n in notes if n["kind"] == "laid_for_laps"]
    said = f"P comes onto A1 and A2 in one motion (on the bench), so L.1 and L.2 are cut for that one way in: {st['play_mm']['L.1']:.1f} and {st['play_mm']['L.2']:.1f} mm of play, where each cut for itself would leave"
    assert said in laid["text"], laid["text"]
    for piece in P.of(s):
        for f in piece["making"]["features"]["features"]:
            if f["kind"] == "notch":
                assert f["one_motion"] == {"piece": "P", "laps": ["L.1", "L.2"], "with": ["A1", "A2"], "where": "shop"} and "way_in" in f
    faults = [f for lid in ("A1", "P") for f in P.machine_features(s, next(m for m in s.lines if m.id == lid))["faults"] if f.get("for") == "L.1"]
    assert faults and all(said in f["text"] for f in faults), [f["text"] for f in faults]


def test_a_lap_stated_made_on_site_is_no_longer_made_in_the_shared_motion_and_its_record_says_its_own_way():
    s = a_post_across_two_leaning_beams(made="site")
    assert not P.cut_ways(s)  # P makes L.1 alone on the bench; L.2 alone on site
    for lid in ("A1", "P"):
        notch = P.lap_notch(s, s.meetings[0], lid)
        assert not notch["walls"]["one_motion"] and "motion" not in notch
        (f,) = [f for f in P.machine_features(s, next(m for m in s.lines if m.id == lid))["features"] if f["kind"] == "notch" and f["for"] == "L.1"]
        assert "one_motion" not in f
    both = P.lap_notch(a_post_across_two_leaning_beams(), s.meetings[0], "A1")
    alone = P.lap_notch(s, s.meetings[0], "A1")["walls"]
    assert math.degrees(math.acos(min(1.0, sum(x * y for x, y in zip(both["walls"]["way_in"], alone["way_in"]))))) > 0.1  # the way in moved with the order
    assert P.lap_play(s, s.meetings[0], P.ALONE) < P.lap_play(s, s.meetings[0], P.cut_ways(a_post_across_two_leaning_beams())["L.1"]["way"])  # cut for itself, it leaves less


def test_the_order_s_search_may_not_ask_for_the_cut_it_decides():
    s = a_post_across_two_leaning_beams(deg=2.0)
    was = P.lap_play_along

    def sneaks_a_look(s_, m, way):
        P.lap_notch(s_, m, m["joins"][0]["line"])  # the cut, asked for while the order is worked out
        return was(s_, m, way)

    P.lap_play_along = sneaks_a_look
    try:
        P.cut_ways(s)
        raise AssertionError("the order's search asked for the cut and was not refused")
    except RuntimeError as error:
        assert "asked for by sneaks_a_look while the order's grouping is being worked out" in str(error), error
    finally:
        P.lap_play_along = was
    assert not P._GROUPING and sorted(P.cut_ways(s)) == ["L.1", "L.2"]


def test_the_same_structure_listed_in_another_order_is_cut_the_same():
    import numpy as np

    s = a_post_across_two_leaning_beams(deg=2.5)
    turned = a_post_across_two_leaning_beams(deg=2.5)
    turned.lines = turned.lines[::-1]
    turned.meetings = turned.meetings[::-1]
    a, b = P.cut_ways(s), P.cut_ways(turned)
    assert sorted(a) == sorted(b) and all(a[k]["piece"] == b[k]["piece"] and np.allclose(a[k]["way"], b[k]["way"], atol=1e-12) for k in a)
    assert A.arrivals(s, {"steps": []})[1]["shop"][0]["bench"]["order"] == A.arrivals(turned, {"steps": []})[1]["shop"][0]["bench"]["order"]


def two_shop_pieces() -> Structure:
    """Two posts across two leaning beams each, 4 m apart and joined by nothing: two shop pieces, each with a timber making two laps at once."""
    import numpy as np

    s = a_post_across_two_leaning_beams(deg=3.0)
    far = a_post_across_two_leaning_beams(deg=4.0)
    moved = {"A1": "C1", "A2": "C2", "P": "Q"}
    for m in far.lines:
        s.lines.append(Member(moved[m.id], m.role, m.width, m.depth, straight(moved[m.id], *[tuple(np.asarray(a.co) + (0.0, 4.0, 0.0)) for a in (m.path.anchors[0], m.path.anchors[-1])],
                                                                              m.path.anchors[0].depth_axis).path, family="rib"))
    s.meetings += [dict(m, id=m["id"].replace("L.", "M."), joins=[dict(j, line=moved[j["line"]]) for j in m["joins"]]) for m in far.meetings]
    return s


def test_a_trial_that_restates_one_lap_works_out_that_shop_piece_alone_and_takes_up_the_other():
    """The order's grouping is kept a shop piece at a time, by what it reads: a trial that restates one lap in one piece searches that piece's bench and motions again, never the other's;
    and of that piece's bench steps, those that make none of the laps restated are taken up, whichever way up the piece now lies."""
    import copy

    import numpy as np

    s = two_shop_pieces()
    cut = P.cut_ways(s)
    assert sorted(cut) == ["L.1", "L.2", "M.1", "M.2"] and {cut["L.1"]["piece"], cut["M.1"]["piece"]} == {"P", "Q"}  # two pieces, each making two laps in one motion
    benched, moved = [], []
    was_bench, was_motion = A.bench_order, P.one_motion

    def bench_order(s_, group, shop, down):
        benched.append(tuple(group))
        return was_bench(s_, group, shop, down)

    def one_motion(s_, piece, laps, records=True):
        before = P.LAP_WORK["motion"]
        out = was_motion(s_, piece, laps, records)
        if P.LAP_WORK["motion"] > before:
            moved.append(piece)
        return out

    trial = copy.deepcopy(s)
    trial.meetings = [dict(m, fit="slot") if m["id"] == "L.1" else m for m in trial.meetings]  # L.1 restated: a straight slot, so the piece's laps and its lie change
    steps, groupings = A.WORK["steps"], P.LAP_WORK["grouping"]
    A.bench_order, P.one_motion = bench_order, one_motion
    try:
        got = P.cut_ways(trial)
    finally:
        A.bench_order, P.one_motion = was_bench, was_motion
    assert P.LAP_WORK["grouping"] == groupings + 1  # the trial's grouping was asked
    assert benched and set(benched) == {("A1", "A2", "P")}, benched  # its own piece searched again (both ways up), the other taken up
    assert "Q" not in moved, moved  # the other piece's motion taken up: zero searched afresh
    assert got["M.1"]["piece"] == "Q" and np.allclose(got["M.1"]["way"], cut["M.1"]["way"], atol=0.0)
    fresh = A.WORK["steps"] - steps
    for kept in (A._STEP_KEPT, A._BENCH_KEPT, P._MOTION_KEPT, P._CUT_KEPT):
        kept.clear()
    steps = A.WORK["steps"]
    alone = copy.deepcopy(trial)  # the piece searched again, by itself, with nothing kept
    alone.lines = [m for m in alone.lines if m.id in ("A1", "A2", "P")]
    alone.meetings = [m for m in alone.meetings if m["id"].startswith("L.")]
    assert sorted(P.cut_ways(alone)) == sorted(k for k in got if k.startswith("L."))
    cold = A.WORK["steps"] - steps
    assert 0 < fresh < cold, (fresh, cold)  # of the piece searched again, the steps that make no restated lap were taken up


def test_each_lifted_piece_says_its_box_and_mass_and_the_crane_or_what_the_travel_book_lacks():
    s = a_beam_before_two_posts()  # one lift of three 0.1 x 0.1 m timbers: 3.6 + 2 + 2 m, 0.076 m3
    book = {"timber.density_kg_m3": 500, "crane.lorry_lift_kg": 30, "crane.lorry_reach_m": 8, "crane.site_lift_kg": 1000, "crane.site_reach_m": 20}
    notes = _with_travel_book(book, lambda: A.check(s, a_book(), most_mm=None)[1])
    line = notes[0]["more"][1]
    assert " Lifted: 3." in line and "(the travel check's box), about 38 kg (0.076 m3 at the travel book's density, laps not taken off); it needs the small site crane, which lifts it at up to 20 m." in line, line
    assert not [n for n in notes if n["kind"] == "lift_unknown"]
    notes = _with_travel_book(None, lambda: A.check(s, a_book(), most_mm=None)[1])
    assert notes[0]["more"][1].endswith("0.076 m3 of timber; its mass is unknown: there is no travel book here to give the timber's density (timber.density_kg_m3)."), notes[0]["more"][1]
    (wait,) = [n for n in notes if n["kind"] == "lift_unknown"]
    assert wait["says"] == "unknown" and wait["waits_on"] == "site" and "no timber.density_kg_m3" in wait["text"] and wait["short"]


def test_a_structure_that_falls_apart_for_want_of_a_meeting_says_so_and_the_first_piece_up_says_why_it_is_first():
    s = two_posts_and_a_beam()
    s.lines = [m for m in s.lines if m.id != "A.beam"]
    s.meetings = []  # two posts, nothing between them, no modules
    more = A.check(s, a_book(), most_mm=None)[1][0]["more"]
    assert "It goes up as 2 pieces because nothing joins P.1 to P.2: nothing states that they travel together or apart." in more, more
    assert "The first to go up is the piece with the most to bear on (its feet, and joins to what is already up): P.1, on 1 foot." in more
    s.modules = [{"id": "U1", "members": ["P.1"]}, {"id": "U2", "members": ["P.2"]}]  # apart by design: two travel pieces
    assert not any(x.startswith("It goes up as") for x in A.check(s, a_book(), most_mm=None)[1][0]["more"])
    assert not any(x.startswith("It goes up as") for x in A.check(two_posts_and_a_beam(), a_book(), most_mm=None)[1][0]["more"])  # held together by its meetings


def test_no_place_in_the_maker_s_files_reads_where_a_meeting_is_made_but_the_one_function():
    import re

    said = {}
    for name in ("making.py", "pieces.py", "model.py", "assembly.py"):
        text = (REPO / "bower" / name).read_text(encoding="utf-8")
        said[name] = len(re.findall(r"""\.get\(\s*["']made["']""", text)) + len(re.findall(r"""\b(?:m|st|meeting|x|mt)\[\s*["']made["']\s*\]""", text))
    assert said == {"making.py": 0, "pieces.py": 1, "model.py": 0, "assembly.py": 0}, said  # the one is pieces.made_where's own read of the meeting


def _worked(s, book, most_mm=None):
    was = dict(A.WORK)
    found = A.order(s, book, most_mm)
    return found, {k: A.WORK[k] - was[k] for k in was}


def test_each_step_is_assembled_once_and_solved_once_in_each_case_of_the_feet():  # held to the work done, never to a time: a busy laptop is slower
    for s in (two_posts_and_a_beam(), tripod()):
        found, work = _worked(s, a_book())
        steps = len(found["steps"])
        assert work["solved"] <= len(A.FEET) * work["assembled"]  # a part-built timber asked in its other case is not assembled again
        assert work["assembled"] <= steps * (A.TRIED_PER_STEP + 1) + sum(len(v) for v in found["still_propped"].values()) + 1, (work, steps)
    folder, standing_book = REPO / "work" / "trial-d9-grove", REPO / "book" / "standing.json"
    if not folder.exists() or not standing_book.exists():
        print("    passed over for the grove: no trial-d9-grove or standing book on this machine")
        return
    found, work = _worked(structure.read(folder, sound=False), books.read(standing_book))
    assert work["solved"] <= len(A.FEET) * work["assembled"] and work["assembled"] <= len(found["steps"]) * (A.TRIED_PER_STEP + 1)
    print(f"    the grove: {len(found['steps'])} steps, {work['assembled']} part-built frames assembled, {work['solved']} cases solved")


def a_beam_before_two_posts(made=None, y1=0.08, y2=0.08) -> Structure:
    """Two posts on feet and a beam lapped to both at 1.5 m: each post's centre `y1`, `y2` from the beam's (in front of it where positive)."""
    s = Structure("beam-and-posts", [straight("B", (-0.3, 0.0, 1.5), (3.3, 0.0, 1.5), (0.0, 0.0, 1.0)), straight("P1", (0.0, y1, 0.0), (0.0, y1, 2.0)), straight("P2", (3.0, y2, 0.0), (3.0, y2, 2.0))])
    s.feet = [foot("P1"), foot("P2")]
    s.meetings = [lap("MT.1", "B", 0.3, "P1", 1.5, made), lap("MT.2", "B", 3.3, "P2", 1.5, made)]
    for m in s.meetings:
        m["cut_share"] = 0.5
    return s


def _steps(*lifts):
    return {"steps": [{"pieces": [p], "taken_away": False, "feet": [p] if p.startswith("P") else [], "joins_made": [{"meeting": mid, "what": "lap", "piece": p, "with": w} for mid, w in made]} for p, made in lifts]}


def test_a_post_that_must_come_sideways_into_a_lap_made_on_site_while_landing_on_its_foot_is_asked_about():
    s = a_beam_before_two_posts("site")
    notes, figures = A.arrivals(s, _steps(("P1", []), ("B", [("MT.1", "P1")]), ("P2", [("MT.2", "B")])))
    (n,) = notes
    assert n["says"] == "unknown" and n["waits_on"] == "tool" and n["kind"] == "arrives_sideways" and n["about"] == ["P2", "MT.2"], n  # alone, a gap of the tool's own: check() tries a cure
    assert n["text"].startswith("P2 comes into MT.2 sideways, 90 degrees from plumb, moving towards the south, while it lands on its foot (step 3)."), n["text"]
    assert "a gap of this tool's own" in n["text"] and "this tool's own figure" in n["text"] and "MT.2 is put together on site, cut in the shop: as stated" in n["text"] and len(n["text"]) <= 400
    assert n["figures"]["off_vertical_deg"] == 90.0 and n["figures"]["towards"] == "south" and n["figures"]["rises"] is False
    assert {x["lap"]: x["on_foot"] for x in figures["site"]} == {"MT.1": False, "MT.2": True}  # B comes to P1 sideways too, but lands on no foot


def test_an_arrival_more_than_square_from_plumb_is_said_as_rising_into_the_lap_from_below():
    """Third designer's trial [51]: "R1 arrives 152 degrees from plumb into L12": a person pictures 0 to 90 from plumb, and which way. Past 95 the piece rises from below."""
    import numpy as np

    down, north = np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0])
    v = np.array([0.0, -math.sin(math.radians(28.0)), math.cos(math.radians(28.0))])  # up, and a little to the south
    words, towards = A._arrives_words("R1", "L12", v, down, north)
    assert words == "R1 has to rise into L12 from below, 28 degrees from straight up, moving towards the south," and towards == "south", words
    words, _ = A._arrives_words("R1", "L14", np.array([math.sin(math.radians(59.0)), 0.0, -math.cos(math.radians(59.0))]), down, north)
    assert words == "R1 comes down into L14 59 degrees from plumb, moving towards the east,", words


def test_a_piece_landing_on_its_foot_from_the_side_is_offered_its_lap_made_in_the_shop_only_where_the_order_tried_with_it_cures_it():
    """The arrives_sideways no has a move only where making the lap in the shop, tried (the order and the arrivals worked out again on a copy), lands no piece from the side
    into it and asks nothing new; then the note is the designer's. Otherwise it stays the tool's own gap and a move of words says what the trial found."""
    s = a_beam_before_two_posts("site")
    before = A.WORK["shop_tried"]
    _, notes, _ = A.check(s, a_book(), most_mm=None)
    side = [n for n in notes if n.get("kind") == "arrives_sideways"]
    assert side and A.WORK["shop_tried"] - before == len({n["about"][1] for n in side})
    for n in side:
        (move,) = n["moves"]
        piece, mid = n["about"]
        if move.get("command"):
            assert n["waits_on"] == "designer" and move["command"].startswith(f"python -m bower.table join beam-and-posts {mid} ") and move["command"].endswith(" --what=lap --made=shop"), move
            s2 = a_beam_before_two_posts("site")
            s2.meetings = [dict(m, made="shop") if m["id"] == mid else m for m in s2.meetings]
            assert not [x for x in A.check(s2, a_book(), most_mm=None)[1] if x.get("kind") == "arrives_sideways" and x["about"] == [piece, mid]]
        else:
            assert n["waits_on"] == "tool" and move["words"].startswith(f"Making {mid} in the shop was tried: "), move


def test_laps_made_in_the_shop_say_how_the_piece_should_lie_and_count_one_weighing_a_lap():
    s = a_beam_before_two_posts()  # where the laps are made is not stated: one travel piece, so made in the shop, as the travel check takes it
    before = A.WORK["ways"]
    notes, figures = A.arrivals(s, _steps(("P1", []), ("B", [("MT.1", "P1")]), ("P2", [("MT.2", "B")])))
    assert A.WORK["ways"] - before == 2 and figures["site"] == []  # one weighing a lap, no search
    (n,) = notes
    assert n["measure"] and n["says"] == "fine" and n["kind"] == "laid_for_laps"
    assert n["text"].startswith("B, P1 and P2: cut and put together in the shop, travelling as one piece. Laid on its north side, each of its laps drops in within 1 degree of straight down (MT.1 0, MT.2 0)."), n["text"]
    assert "MT.1 and MT.2 are made: not stated, so taken as the travel check takes it: in the shop, as it joins two timbers of one travel piece" in n["text"]
    checks, said, _ = A.check(s, a_book(), most_mm=None)
    assert n["text"] in said[0]["more"] and said[0]["figures"]["laps"]["laps"]["MT.1"]["made"] == "shop"  # said among the order's lines, not a note of its own


def test_a_lift_making_two_laps_at_once_is_met_by_one_motion_or_is_a_no_naming_them():
    s = a_beam_before_two_posts("site")  # both posts behind the beam: one motion meets both laps
    notes, _ = A.arrivals(s, _steps(("P1", []), ("P2", []), ("B", [("MT.1", "P1"), ("MT.2", "P2")])))
    (n,) = notes
    assert n["says"] == "fine" and n["kind"] == "one_motion" and n["figures"]["play_mm"] == {"MT.1": 0.0, "MT.2": 0.0}, n
    woven = a_beam_before_two_posts("site", y1=0.08, y2=-0.08)  # in front of one post and behind the other: their notches face opposite ways
    notes, _ = A.arrivals(woven, _steps(("P1", []), ("P2", []), ("B", [("MT.1", "P1"), ("MT.2", "P2")])))
    (n,) = notes
    assert n["says"] == "no" and n["kind"] == "one_motion" and n["about"] == ["B", "MT.1", "MT.2"] and n["waits_on"] == "designer"
    assert n["text"].startswith("B makes MT.1 and MT.2 at once (step 3), and no one motion meets them"), n["text"]


def main() -> None:
    tests = [(name, f) for name, f in sorted(globals().items()) if name.startswith("test_") and callable(f)]
    for name, f in tests:
        f()
        print(f"  {name}")
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    main()
