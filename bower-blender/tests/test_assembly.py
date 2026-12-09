"""In what order it can be put up, and what is propped meanwhile (bower/assembly.py). No Blender needed: python tests/test_assembly.py

The figures in the book used here are made up for these tests.
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import assembly as A  # noqa: E402
from bower import book as books  # noqa: E402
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


def two_posts_and_a_beam() -> Structure:
    s = Structure("posts-and-beam", [straight("A.beam", (-0.3, 0.0, 2.0), (3.3, 0.0, 2.0), (0.0, 0.0, 1.0)), straight("P.1", (0.0, 0.0, 0.0), (0.0, 0.0, 2.0)), straight("P.2", (3.0, 0.0, 0.0), (3.0, 0.0, 2.0))])
    s.feet = [foot("P.1"), foot("P.2")]
    s.meetings = [lap("MT.1", "A.beam", 0.3, "P.1", 2.0), lap("MT.2", "A.beam", 3.3, "P.2", 2.0)]
    return s


def test_two_posts_and_a_beam_need_no_prop_on_stiff_feet_and_on_pins_fall_out_of_their_plane():
    s = two_posts_and_a_beam()
    found = A.order(s, a_book(), None)
    assert all(st["cases"]["fixed"]["stands"] and not st["cases"]["fixed"]["propped"] for st in found["steps"])
    assert sorted(x for st in found["steps"] for x in st["pieces"]) == ["A.beam", "P.1", "P.2"]
    assert found["still_propped"]["fixed"] == [] and found["still_propped"]["pinned"], found["still_propped"]  # feet in one line: on pins it turns about them
    checks, notes, paint = A.check(s, a_book(), most_mm=None)
    order, props = notes
    assert order["measure"] and order["text"].startswith("Of the 2 feet, none states how it holds, so each is tried stiff and as a pin. 1. P.1 on its foot: stands (alone, moves ")
    assert "if its foot holds it stiff; on a foot that only pins it, falls: prop it until step 2." in order["text"]
    assert "The order is chosen to need the fewest props with pinned feet, step by step, ties broken by the fixed order" in order["text"]
    assert props["measure"] and props["text"].startswith("With feet holding stiff, none of the 3 steps needs a prop; with feet that only pin, ") and paint == {}
    assert props["figures"]["fixed"]["steps_propped"] == 0 and props["figures"]["pinned"]["steps_propped"] == 2
    assert A.order(s, a_book(), None) == found  # the same folder gives the same order every time


def test_an_upright_post_on_a_pin_falls_and_on_a_stated_stiff_foot_stands():
    post = straight("B.post", (0.0, 0.0, 0.0), (0.0, 0.0, 2.5))
    s = Structure("post", [post])
    s.feet = [foot("B.post")]
    (st,) = A.order(s, a_book(), None)["steps"]
    assert st["cases"]["fixed"]["stands"] and not st["cases"]["pinned"]["stands"] and st["cases"]["pinned"]["propped"] and st["cases"]["pinned"]["prop_until"] is None
    assert "on a foot that only pins it, falls: prop it to the end." in A.check(s, a_book(), most_mm=None)[1][0]["text"]
    s.feet[0]["detail"] = {"holds": "stiff", "what": "a steel flitch cast in"}  # a foot that states how it holds is held so in both cases
    (st,) = A.order(s, a_book(), None)["steps"]
    assert st["cases"]["pinned"]["stands"] and not st["cases"]["pinned"]["propped"]
    assert A.check(s, a_book(), most_mm=None)[1][0]["text"].startswith("Its one foot states how it holds, and is held so in both cases.")


def tripod() -> Structure:
    import math

    turns = [k * 2.0 * math.pi / 3.0 for k in range(3)]
    names = ["A.rib", "B.rib", "C.rib"]
    lines = [straight(n, (1.5 * math.cos(a), 1.5 * math.sin(a), 0.0), (0.05 * math.cos(a), 0.05 * math.sin(a), 2.5)) for n, a in zip(names, turns)]
    s = Structure("tripod", lines)
    s.feet = [foot(n) for n in names]
    ends = {m.id: m.path.length for m in lines}
    s.meetings = [lap("MT.1", "A.rib", ends["A.rib"], "B.rib", ends["B.rib"]), lap("MT.2", "B.rib", ends["B.rib"], "C.rib", ends["C.rib"]), lap("MT.3", "C.rib", ends["C.rib"], "A.rib", ends["A.rib"])]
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
    assert "1. A.rib on its foot: stands (alone, moves " in notes[0]["text"] and "on a foot that only pins it, falls: prop it until step 3." in notes[0]["text"]
    assert notes[1]["text"] == "With feet holding stiff, none of the 3 steps needs a prop; with feet that only pin, 1 of the 3 steps needs a prop, at most 1 at once (A.rib)."
    # alone, a rib that leans more than the book allows is propped to the end even on a stiff foot
    alone = Structure("alone", [s.lines[0]])
    alone.feet = [foot("A.rib")]
    found = A.order(alone, a_book(), 0.1)
    (st,) = found["steps"]
    assert st["cases"]["fixed"]["propped"] and st["cases"]["fixed"]["prop_until"] is None and found["still_propped"]["fixed"] == ["A.rib"] and st["cases"]["fixed"]["moves_mm"] > 0.1
    assert ", more than the book's 0.1 mm) if its foot holds it stiff: prop it to the end;" in A.check(alone, a_book(), most_mm=0.1)[1][0]["text"]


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
    assert out["checks"][0]["id"] == "site.order" and [n["check"] for n in out["notes"]] == ["site.order", "site.order"] and str(REPO) not in run.stdout.decode("utf-8")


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
    text = A.check(s, a_book(), most_mm=None)[1][0]["text"]
    assert "as one lift (joined in the shop: MT.1)" in text


def test_the_grove_is_ordered_in_under_four_seconds():  # each step solved in two cases, and two removals in two bounds each
    folder = REPO / "work" / "trial-d9-grove"
    standing_book = REPO / "book" / "standing.json"
    if not folder.exists() or not standing_book.exists():
        print("    passed over: no trial-d9-grove or standing book on this machine")
        return
    s = structure.read(folder, sound=False)
    began = time.perf_counter()
    found = A.order(s, books.read(standing_book), None)
    assert time.perf_counter() - began < 4.0 and not found["never"]


def main() -> None:
    tests = [(name, f) for name, f in sorted(globals().items()) if name.startswith("test_") and callable(f)]
    for name, f in tests:
        f()
        print(f"  {name}")
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    main()
