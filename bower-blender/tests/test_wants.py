"""Is it doing what it is for? (bower/wants.py), on made-up notes. No Blender needed: python tests/test_wants.py"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import notes as N  # noqa: E402
from bower import wants  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

SIDE = 0.1


def straight(line_id, start, end, depth_axis=(0.0, 0.0, 1.0)):
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), depth_axis)
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), depth_axis)
    return Member(line_id, "primary", SIDE, SIDE, BezierPath((a, b)), family="rib")


def frame(*want_list) -> Structure:
    """A beam B 4 m long, 3 m up, over a place PL.1; a foot F.1; years 0, 2 and 10; the wants given."""
    s = Structure("frame", [straight("B", (-2.0, 0.0, 3.0), (2.0, 0.0, 3.0))])
    s.places = [{"id": "PL.1", "at": [0.0, 0.0], "size": [2.0, 1.0], "turned": 0, "headroom_m": 2.2, "note": ""}]
    s.feet = [{"id": "F.1", "line": "B", "end": "start", "at_m": [-2.0, 0.0, 0.0], "detail": None}]
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y2", "name": "Year 2", "year": 2}, {"id": "y10", "name": "Year 10", "year": 10}]
    s.wants = list(want_list)
    return s


def want(wid, what, of, by=None, least=None, most=None, note=""):
    return {"id": wid, "what": what, "of": of, "by": by, "least": least, "most": most, "note": note}


COVER = {"check": "plants.cover", "about": ["P.1", "B"], "says": "fine", "measure": True, "text": "Words that are never read.", "rests_on": [{"id": "x", "status": "guess"}],
         "figures": {"route_m": 4.5, "route": [{"on": None, "from_m": 0, "to_m": 0.5, "between": [[0, 0, 0], [-2, 0, 3]]}, {"on": "B", "from_m": 0, "to_m": 4.0}],
                     "by_phase": {"y0": {"slow_m": 0.5, "fast_m": 0.5}, "y2": {"slow_m": 2.0, "fast_m": 5.0}, "y10": {"slow_m": 4.5, "fast_m": 4.5}}}}
SUN = {"check": "sun.place", "about": ["PL.1"], "says": "fine", "measure": True, "text": "Words.", "rests_on": [],
       "figures": {"at": [0.0, 0.0], "sit_m": 1.2, "midsummer_h": 10.0, "afternoon_shaded_share": 0.18, "leaves_counted": False}}


def living(phase, lower_mm, lower_hz, upper_mm=None, upper_hz=None):
    def side(mm, hz):
        return {"cases": [{"stands": True, "move_m": mm / 1000.0}, {"stands": True, "move_m": 2 * mm / 1000.0}, {"stands": False}], "frequency_hz": hz}
    f = {"phase": phase, "lower": side(lower_mm, lower_hz)}
    if upper_mm is not None:
        f["upper"] = side(upper_mm, upper_hz)
    return {"check": "standing.living", "about": [], "says": "unknown", "text": "Words.", "figures": f, "phase": phase}


def one(s, notes):
    checks, out, paint = wants.check(s, notes)
    assert paint == {} and checks[0]["id"] == wants.CHECK and N.checks_out_of_shape(checks) in ("", None)
    return {n["about"][0]: n for n in out}


def test_cover_a_band_either_side_is_unknown_a_ceiling_short_of_it_is_no_and_never_fine():
    s = frame(want("end", "cover", "B", "y2", least=4.0), want("some", "cover", "B", "y2", least=1.0),
              want("first", "cover", "B", "y0", least=4.0), want("under", "cover", "B", "y10", most=5.0))
    got = one(s, [COVER])
    assert got["end"]["says"] == "unknown" and "1.50 m and 4.00 m, fall either side" in got["end"]["text"], got["end"]["text"]
    assert got["end"]["figures"]["band"] == [1.5, 4.0] and got["end"]["about"] == ["end", "B"] and got["end"]["phase"] == "y2"
    assert got["some"]["says"] == "unknown" and "not known: at the library's pace the stems can get to the end of B by year 2 (the most they can do, so not a promise); a growth run settles it" in got["some"]["text"], got["some"]["text"]  # the slow end gets there, but both are the furthest the figures allow
    assert "the furthest the plants' figures allow" in got["some"]["text"] and "rest on guesses" in got["some"]["text"]
    assert got["first"]["says"] == "no" and "short even at the fastest pace: 0.00 m of 4.00 m by year 0" in got["first"]["text"], got["first"]["text"]  # by year 0 not a metre of B: even the furthest is short
    assert got["under"]["says"] == "fine"  # a ceiling can hold a most
    assert got["some"]["figures"]["verdict"].startswith("not known: at the library's pace") and "verdict" not in got["under"]["figures"]  # its own words carried for the page's short line; held needs none
    assert abs(got["end"]["at"][0] - 2.0) < 1e-3  # at the furthest it reaches along B: its far end


def test_cover_not_held_where_a_plant_is_stopped_by_choice_says_so_and_keeps_its_verdict():
    s = frame(want("end", "cover", "B", "y10", least=4.0), want("under", "cover", "B", "y10", most=5.0))
    stopped = {**COVER, "figures": {**COVER["figures"], "stop": {"on": "B", "at_m": 3.1, "short_m": 0.9}, "by_phase": {**COVER["figures"]["by_phase"], "y10": {"slow_m": 3.6, "fast_m": 3.6}}}}
    got = one(s, [stopped])
    assert got["end"]["says"] == "no" and "P.1's route is stopped 3.10 m along B (plant --stop), 0.90 m short of its end" in got["end"]["text"], got["end"]["text"]
    assert got["end"]["text"].split(":")[1].strip().startswith("short even at the fastest pace")  # the verdict as it was
    assert got["under"]["says"] == "fine" and "plant --stop" not in got["under"]["text"]  # held: nothing to explain
    other = {**stopped, "figures": {**stopped["figures"], "stop": {"on": "S3", "at_m": 1.0, "short_m": 0.5}}}
    assert "plant --stop" not in one(s, [other])["end"]["text"]  # stopped on another support: not this want's reason


def test_shade_is_a_floor_and_sun_a_ceiling():
    s = frame(want("shady", "shade", "PL.1", least=0.5), want("not-dark", "shade", "PL.1", most=0.1),
              want("sunny", "sun", "PL.1", least=12.0), want("not-baked", "sun", "PL.1", most=12.0))
    got = one(s, [SUN])
    assert got["shady"]["says"] == "unknown" and "The timber alone shades 18% of a midsummer afternoon" in got["shady"]["text"]
    assert "what leaves add is not known" in got["shady"]["text"] and got["shady"]["at"] == [0.0, 0.0, 1.2]
    assert got["not-dark"]["says"] == "no"  # the timber alone already shades more than is wanted
    assert got["sunny"]["says"] == "no" and got["not-baked"]["says"] == "fine"


def test_shade_by_a_year_reads_that_years_figures_and_says_how_much_is_a_neighbours():
    phase = lambda share, blocks, timber, h: {"hours_midsummer": h, "hours_march": 8.0, "hours_september": 9.0, "afternoon_shaded_share": share, "afternoon_shaded_by_blocks": blocks, "afternoon_shaded_by_timber": timber}  # noqa: E731
    note = {"check": "sun.place", "about": ["PL.1"], "says": "fine", "measure": True, "text": "Words.", "rests_on": [],
            "figures": {"at": [0.0, 0.0], "sit_m": 1.2, **phase(0.40, 0.10, 0.30, 9.0), "blocks_counted": ["WALL"], "by_phase": {"y2": phase(0.40, 0.10, 0.30, 9.0), "y10": phase(0.28, 0.0, 0.28, 11.0)}}}
    s = frame(want("late", "shade", "PL.1", "y10", least=0.5), want("early", "shade", "PL.1", "y2", most=0.2), want("lit", "sun", "PL.1", "y10", most=10.0))
    got = one(s, [note])
    assert got["late"]["says"] == "unknown" and "not ruled out" in got["late"]["text"] and "The timber alone shades 28%" in got["late"]["text"] and "what leaves add is not known" in got["late"]["text"], got["late"]["text"]
    assert got["early"]["says"] == "no" and "the neighbours 10%, the timber 30% more" in got["early"]["text"], got["early"]["text"]
    assert got["lit"]["says"] == "unknown"  # 11 h is the most it gets: at most 10 is not ruled out


def test_flowerless_months_count_and_wait_on_months_not_known():
    cal = lambda unknown: {"check": "gives.calendar", "about": ["P.1"], "says": "fine", "measure": True, "text": "Words.", "figures": {"months_in_flower": [6, 7, 8], "months_nothing_in_flower": [1, 2, 3, 4, 5, 9, 10, 11, 12], "months_flower_not_known": unknown, "months_nothing_in_leaf": [], "months_leaf_not_known": []}}  # noqa: E731
    s = frame(want("bloom", "flowerless-months", "structure", most=6))
    assert one(s, [cal([])])["bloom"]["says"] == "no" and "9 months of the year (January" in one(s, [cal([])])["bloom"]["text"]
    got = one(s, [cal([9, 10])])["bloom"]
    assert got["says"] == "unknown" and "September and October" in got["text"]


def test_a_frequency_band_straddling_the_want_says_both_ends_and_a_floor_of_movement_says_no_above_it():
    s = frame(want("lively", "hums", "structure", "y10", least=2.0), want("stiff", "moves", "timber-alone", "y10", most=10.0),
              want("easy", "moves", "timber-alone", "y10", most=20.0), want("trees", "hums", "trees-at-most", "y10", least=3.0),
              want("early", "hums", "structure", "y0", least=3.0))
    got = one(s, [living("y0", 11.7, 3.9), living("y10", 11.7, 1.7, 9.0, 3.2)])
    assert got["lively"]["says"] == "unknown" and "1.7 Hz and 3.2 Hz, fall either side" in got["lively"]["text"], got["lively"]["text"]
    assert got["stiff"]["says"] == "no" and "11.7 mm with timber alone" in got["stiff"]["text"]  # the kindest case that stands, and a floor
    assert got["easy"]["says"] == "unknown" and "not ruled out" in got["easy"]["text"]
    assert got["trees"]["says"] == "fine" and "nothing says they will" in got["trees"]["text"]
    assert got["early"]["says"] == "fine" and "the trees add nothing" in got["early"]["text"]  # no stem counts by year 0: one bound


def test_exact_figures_judge_both_ways():
    making = {"check": "making.count", "about": [], "says": "fine", "measure": True, "text": "Words.", "figures": {"glue_lines": 50, "glue_lines_straight": 40, "not_counted": []}}
    clear = {"check": "place.clear", "about": ["PL.1"], "says": "fine", "text": "Words.", "figures": {"headroom_m": 2.2, "enters": [], "clear_m": 2.95, "clear_under": "B"}, "at": [0, 0, 2.95]}
    s = frame(want("few", "glue-lines", "structure", most=60), want("fewer", "glue-lines", "structure", most=45), want("tall", "clear-height", "PL.1", least=2.4))
    got = one(s, [making, clear])
    assert got["few"]["says"] == "fine" and got["fewer"]["says"] == "no" and "50 glue lines (40 glue lines if they were straight)" in got["few"]["text"]
    assert got["tall"]["says"] == "fine" and got["tall"]["at"] == [0, 0, 2.95]


def test_a_measure_not_answered_names_the_voice_to_wait_for():
    voice = {"check": "voice.sun", "about": [], "says": "unknown", "text": "The sun voice (Does each plant get the light?) has not yet answered for the structure as it now stands, so nothing is known. More.", "figures": {}}
    s = frame(want("shady", "shade", "PL.1", least=0.5), want("few", "glue-lines", "structure", most=60))
    got = one(s, [voice])
    assert got["shady"]["says"] == "unknown" and "waiting for the sun voice: The sun voice" in got["shady"]["text"]
    assert got["few"]["says"] == "unknown" and "making.count has given nothing" in got["few"]["text"]
    got = one(s, [])
    assert "the sun voice has given no sun.place" in got["shady"]["text"]


def test_a_want_of_something_not_there_is_refused_in_words():
    s = frame(want("a", "shade", "PL.9", least=0.5), want("b", "cover", "B", "y7", least=1.0), want("c", "loveliness", "structure", least=1),
              want("d", "cover", "B", least=1.0), want("e", "sun", "PL.1", least=5, most=2), want("f", "sun", "PL.1"), want("g", "shade", "PL.1", least=50),
              want("h", "hums", "B", "y2", least=1.0))
    said = wants.problems(s)
    assert "a: there is no place 'PL.9' in the structure" in said
    assert "b: there is no phase 'y7': the phases are y0, y2, y10" in said
    assert any(p.startswith("c: no measure gives 'loveliness'") for p in said)
    assert "d: cover is measured year by year, so it needs a year (by)" in said
    assert "e: its least (5) is more than its most (2)" in said
    assert "s: its least (60%) is more than its most (20%)" in wants.problems(frame(want("s", "shade", "PL.1", least=0.6, most=0.2)))
    assert "f: it gives neither a least nor a most, so it asks for nothing" in said
    assert "g: shade is a share of the afternoon, from 0% to 100%, not 5000%" in said
    assert any(p.startswith("h: hums is of a bound") for p in said)
    assert wants.problems(frame(want("ok", "shade", "PL.1", least=0.5))) == []
    got = one(s, [SUN])
    assert got["a"]["says"] == "unknown" and "a cannot be judged: there is no place 'PL.9'" in got["a"]["text"]


def test_a_want_that_says_no_outlines_what_it_is_of_in_the_sketch():
    from bower import sketch

    s = frame(want("not-dark", "shade", "PL.1", most=0.1))
    _, out, _ = wants.check(s, [SUN])
    assert sketch._alarmed({"notes": out}, {}, None, None) >= {"PL.1"}


MAKING = {"check": "making.count", "about": [], "says": "fine", "measure": True, "text": "Words.", "figures": {"glue_lines": 969, "not_counted": []}}


def laminate(line, would, command=True):
    move = {"do": "reshape", "line": line, "words": f"Turn its section 40 degrees about its centre line: made up.", "would": {"glue-lines": would}}
    if command:
        move["command"] = f"python -m bower.table reshape work/frame {line} --turn=40.0"
    return {"check": "making.laminate", "about": [line], "says": "costs", "text": "Words.", "figures": {}, "moves": [move]}


def test_a_want_that_says_no_carries_the_offers_that_would_bring_it_back_best_first():
    s = frame(want("glue", "glue-lines", "structure", most=800))
    notes = [MAKING, laminate("R1", -58), laminate("R3", -281), laminate("R2", -105), laminate("R4", -102), laminate("R5", None), laminate("R6", 12)]
    got = one(s, notes)["glue"]
    assert got["says"] == "no" and "Offered moves that would bring it down, most first: R3: turn its section 40 degrees about its centre line (281 glue lines fewer); R2" in got["text"], got["text"]
    assert "The first (R3) alone would bring it to 688 glue lines, under the 800 glue lines wanted." in got["text"]
    assert [m["line"] for m in got["moves"]] == ["R3", "R2", "R4"] and got["moves"][0]["command"] == notes[2]["moves"][0]["command"]  # the same command, so the table numbers it once
    assert "n" not in notes[2]["moves"][0]  # the offer itself is left as it was
    from bower import table
    numbered = table._numbered(notes + [got])
    assert len(numbered) == 6 and sorted(len(o["notes"]) for o in numbered) == [1, 1, 1, 2, 2, 2]  # one number each, under both notes
    hard = frame(want("glue", "glue-lines", "structure", most=600))
    text = one(hard, notes)["glue"]["text"]
    assert "The first 2 together would bring it to about 583 glue lines, under the 600 glue lines wanted, if what each does adds up: not tried together, so try them." in text, text
    words = one(frame(want("glue", "glue-lines", "structure", most=800)), [MAKING, laminate("R3", -281, command=False)])["glue"]["text"]
    assert "None of them has a command yet" in words


def test_until_offers_say_what_they_would_do_the_feeding_check_s_are_gathered_unranked_and_nothing_is_said_so():
    s = frame(want("glue", "glue-lines", "structure", most=800))
    bare = laminate("R1", None)
    bare["moves"][0].pop("would")
    got = one(s, [MAKING, bare])["glue"]
    assert "not ranked, since none says what it would do to glue-lines: R1: turn its section" in got["text"] and len(got["moves"]) == 1, got["text"]
    got = one(s, [MAKING, laminate("R6", 12)])["glue"]
    assert got["text"].endswith("Nothing offered would bring it down: the one offered move that says what it would do to glue-lines moves it the wrong way.") and got["moves"] == [], got["text"]
    assert one(s, [MAKING])["glue"]["text"].endswith("Nothing offered would bring it down.")
    assert one(frame(want("glue", "glue-lines", "structure", most=1000)), [MAKING, laminate("R3", -281)])["glue"]["moves"] == []  # held: nothing gathered


def test_a_want_of_cover_carries_only_offers_about_its_own_cable_and_what_is_on_it_each_once_else_names_what_it_rests_on():
    s = frame(want("end", "cover", "B", "y2", least=4.0))
    lead = lambda plant, on, words: {"check": "plants.lead", "about": [plant, on], "says": "unknown", "text": "Words.", "moves": [{"words": words}]}  # noqa: E731
    elsewhere = "A figure for how far a shoot of Lonicera henryi stands out unsupported would answer this."
    other_cable = {"check": "plants.cover", "about": ["C.9", "P.1"], "says": "fine", "text": "Words.", "moves": [{"words": "Or end P.1's route on C.9."}]}
    got = one(s, [COVER, lead("Q.1", "C.2", elsewhere), lead("Q.3", "C.4", elsewhere), other_cable])["end"]
    assert "Lonicera" not in got["text"] and "C.9" not in got["text"] and got["moves"] == [], got["text"]  # another plant's, another cable's: not this want's
    assert "No offered move is about B or what is on it (P.1)." in got["text"] and "It rests on these guessed figures, as the plants' notes give them: x." in got["text"], got["text"]
    mine = "A figure for how far a shoot of the climber stands out unsupported would answer this."
    got = one(s, [COVER, lead("P.1", "B", mine), lead("P.1", "B", mine), lead("Q.1", "C.2", elsewhere)])["end"]
    assert len(got["moves"]) == 1 and got["moves"][0]["words"] == mine and got["text"].count("the climber") == 1, got["text"]  # its own plant's, said once
    bare = dict(COVER, rests_on=[])
    got = one(s, [dict(bare, guess=True)])["end"]
    assert got["text"].endswith("It rests on guesses, and plants.cover names no figure: ask the plants' voice note for which."), got["text"]


GROWN = {"check": "grown.cover", "about": ["B", "P.1"], "says": "fine", "measure": True, "waits_on": "growth", "text": "B (a line 4.00 m long), climbed by P.1: grown, ...",
          "rests_on": [{"id": "lonicera-periclymenum.model.extension.leaderMPerSeason", "status": "guess", "value": 0.8}, {"id": "the simulator", "status": "provisional"}],
          "figures": {"support": "B", "kind": "line", "length_m": 4.0, "plants": ["P.1"], "falls": [], "not_given": [],
                      "by_phase": {"y2": {"year": 2, "low_m": 2.1, "as_modelled_m": 2.6, "high_m": 3.0, "plants": {"P.1": {"low_m": 2.1, "as_modelled_m": 2.6, "high_m": 3.0}}, "estimate": {"slow_m": 2.0, "fast_m": 4.0}},
                                   "y10": {"year": 10, "low_m": None, "as_modelled_m": 3.8, "high_m": None, "plants": {"P.1": {"low_m": None, "as_modelled_m": 3.8, "high_m": None}}}}}}
GROWN_OLD = {"check": "grown.cover", "about": ["B"], "says": "unknown", "short": "the grown run predates the cover measure", "text": "The grown run for this folder was made before ... Grow it again.",
             "figures": {}, "rests_on": [], "moves": [{"do": "grow", "command": "python -m bower.table grow f", "words": "Grow it."}]}


def test_cover_judged_by_a_grown_run_of_this_state_held_no_either_side_bound_and_a_run_from_before_the_measure():
    s = frame(want("held", "cover", "B", "y2", least=2.0), want("short", "cover", "B", "y2", least=3.5), want("between", "cover", "B", "y2", least=2.95),
              want("bound", "cover", "B", "y10", least=3.5), dict(want("half", "cover", "B", "y2", least=0.5), **{"as": "share"}))
    lead = {"check": "plants.lead", "about": ["P.1", "B"], "says": "unknown", "text": "Words.", "moves": [{"words": "Lead P.1 up B sooner.", "command": "python -m bower.table plant P.1 x"}]}
    got = one(s, [COVER, GROWN, lead])
    assert len(got) == 5, sorted(got)
    for k, n in got.items():  # judged by the grown figure of this state, never waiting on a growth run, carrying what it rests on
        assert "growth run settles it" not in n["text"] and n.get("waits_on") != "growth" and "grown run of this state" in n["text"], (k, n["text"])
        assert any(r.get("id") == "lonicera-periclymenum.model.extension.leaderMPerSeason" for r in n["rests_on"]), (k, n["rests_on"])
    assert got["held"]["says"] == "fine" and "held by the grown run of this state: grown, 2.10 m to 3.00 m by year 2, the least to the most of the grown runs (2.60 m as modelled); the want is at least 2.00 m" in got["held"]["text"], got["held"]["text"]
    assert got["short"]["says"] == "no" and got["short"]["waits_on"] == "designer" and "not held by the grown run of this state" in got["short"]["text"], got["short"]["text"]
    assert got["short"]["moves"] and got["short"]["moves"][0]["words"] == "Lead P.1 up B sooner.", got["short"]["moves"]  # the offers the estimate's no carries, where they still apply
    between = got["between"]
    assert between["says"] == "unknown" and "not known: grown, 2.10 m to 3.00 m by year 2, the least to the most of the grown runs (2.60 m as modelled); the want is at least 2.95 m" in between["text"], between["text"]
    assert "What would narrow it: the plant library's range for a year's growth (lonicera-periclymenum), not another run" in between["text"] and between["waits_on"] == "library"
    assert between["missing"] == ["lonicera-periclymenum.model.extension.leaderMPerSeason"] and between["short"] == "cover wanted, grown band either side of it"
    bound = got["bound"]
    assert bound["says"] == "unknown" and "grown, 3.80 m by year 10 as modelled, from one run with no slow and fast ends (the stems are bound" in bound["text"], bound["text"]
    assert bound["short"] == "cover wanted, one grown figure only" and bound["waits_on"] == "library"
    assert got["half"]["says"] == "fine" and "52% to 75% of its length by year 2" in got["half"]["text"], got["half"]["text"]  # a share: the grown metres over the support's length
    from bower import table as T
    groups = T.stops({"of": "s", "notes": list(got.values()), "offers": []})
    assert any(x["about"][0] == "between" for x in groups.get("library") or []) and not any(x["about"][0] in got for x in groups.get("growth") or []), {k: [x["about"] for x in v] for k, v in groups.items() if isinstance(v, list)}
    before = one(s, [COVER, lead])
    after = one(s, [COVER, GROWN_OLD, lead])  # a run of this state made before cover was measured: the wants read exactly as before
    assert before and all(after[k]["text"] == before[k]["text"] and after[k]["says"] == before[k]["says"] and after[k].get("waits_on") == before[k].get("waits_on") for k in before), [(k, after[k]["text"]) for k in before]
    assert before["held"]["says"] == "unknown" and "grown run" not in before["held"]["text"] and "the furthest the plants' figures allow" in before["held"]["text"]  # the estimate alone, as it was


def test_cover_by_grown_runs_judges_the_least_and_the_most_of_the_runs_whichever_run_covers_more():
    def grown(**y2):
        return {**GROWN, "figures": {**GROWN["figures"], "by_phase": {"y2": {"year": 2, **y2}}}}
    s = frame(want("held", "cover", "B", "y2", least=2.0), want("between", "cover", "B", "y2", least=2.95), want("short", "cover", "B", "y2", least=3.5))
    swapped = grown(low_m=3.0, as_modelled_m=2.6, high_m=2.1)  # the slow run covered MORE than the fast one: low and high name runs, not ends; no least_m or most_m (an older note)
    got = one(s, [COVER, swapped])
    assert got["between"]["says"] == "unknown" and "grown, 2.10 m to 3.00 m by year 2, the least to the most of the grown runs (2.60 m as modelled)" in got["between"]["text"], got["between"]["text"]
    assert got["held"]["says"] == "fine" and got["short"]["says"] == "no", (got["held"]["text"], got["short"]["text"])
    assert "slow" not in got["between"]["text"] and "fast" not in got["between"]["text"], got["between"]["text"]
    given = grown(low_m=2.4, as_modelled_m=2.6, high_m=2.2, least_m=2.0, most_m=3.0)  # least_m and most_m, where the note gives them, are read as given
    got = one(s, [COVER, given])
    assert got["held"]["says"] == "fine" and got["between"]["says"] == "unknown" and "2.00 m to 3.00 m by year 2" in got["between"]["text"], got["between"]["text"]
    every = one(frame(want("p4", "cover", "B", "y2", least=2.55)), [COVER, grown(low_m=2.59, as_modelled_m=2.59, high_m=2.59, least_m=2.59, most_m=2.59)])["p4"]
    assert every["says"] == "fine" and "2.59 m by year 2 in every grown run" in every["text"], every["text"]


def feet_note(**cases):
    return {"check": "standing.feet", "about": ["F.1"], "says": "fine", "measure": True, "text": "Words.", "figures": cases}


def test_hold_down_reads_a_pull_up_as_a_pull_and_the_worst_of_own_weight_and_wind_bare_a_floor_sheet_a_ceiling():
    weight = {"up_kn": 1.0, "down_kn": -2.0, "side_kn": 0.1, "side_way": "west"}  # pulled up 2 kN under its own weight
    s = frame(want("hd", "hold-down", "F.1", "y10", most=1.0), want("ok", "hold-down", "F.1", "y10", most=3.0))
    got = one(s, [feet_note(**{"y10.timber alone": weight})])
    assert got["hd"]["says"] == "no" and "F.1 must be held down by 2.000 kN under own weight (y10.timber alone)" in got["hd"]["text"], got["hd"]["text"]
    assert got["ok"]["says"] == "unknown"  # no wind in it: a floor only
    calm = one(s, [feet_note(**{"y10.timber alone": {"up_kn": 1.0, "down_kn": 0.0}})])
    assert calm["ok"]["says"] == "unknown" and "never pulled up under its own weight" in calm["ok"]["text"]
    windy = {"y10.timber alone": dict(weight, down_kn=0.0), "y10.wind bare": {"down_kn": -2.0, "side_kn": 0.5, "side_way": "east", "up_from": "north"},
             "y10.wind as a sheet": {"down_kn": -5.0, "side_kn": 1.5, "side_way": "east", "up_from": "north-east"}}
    s = frame(want("under", "hold-down", "F.1", "y10", most=1.0), want("between", "hold-down", "F.1", "y10", most=3.0), want("over", "hold-down", "F.1", "y10", most=6.0))
    got = one(s, [feet_note(**windy)])
    assert got["under"]["says"] == "no" and got["over"]["says"] == "fine", (got["under"]["text"], got["over"]["text"])  # the bare bound breaks it; the sheet holds it
    assert got["between"]["says"] == "unknown" and "2.000 kN and 5.000 kN, fall either side" in got["between"]["text"], got["between"]["text"]
    assert "held down by 2.000 kN under own weight and wind bare from the north (bare timber, a floor) up to held down by 5.000 kN under own weight and wind as a sheet from the north-east" in got["between"]["text"]


def test_cover_as_a_share_is_held_against_the_cable_s_own_length():
    s = frame(dict(want("end", "cover", "B", "y2", least=1.0), **{"as": "share"}), dict(want("half", "cover", "B", "y10", least=0.5), **{"as": "share"}))
    got = one(s, [COVER])
    assert got["end"]["says"] == "unknown" and "at least 100% of its length" in got["end"]["text"] and "1.50 m to 4.00 m (slow to fast growth) of B (4.00 m long): 37% to 100% of its length" in got["end"]["text"], got["end"]["text"]
    assert got["end"]["figures"]["band"] == [0.375, 1.0] and got["end"]["figures"]["length_m"] == 4.0 and got["end"]["figures"]["want"]["as"] == "share"
    assert got["half"]["says"] == "unknown" and "100% of its length" in got["half"]["text"]  # the furthest the figures allow: a ceiling, never fine
    said = wants.problems(frame(dict(want("x", "cover", "B", "y2", least=1.5), **{"as": "share"}), dict(want("y", "sun", "PL.1", least=0.5), **{"as": "share"})))
    assert "x: a share of its length is from 0% to 100%, not 150%" in said and "y: only a want of cover can be a share (of the cable's or line's own length)" in said


def hides(eye, floor, june, january, year="y2"):
    leaves = {"midsummer": june, "midwinter": january} if june is not None else {"midsummer": None, "midwinter": None}
    return {"check": "grown.hides", "about": ["WALL", eye], "says": "fine", "measure": True, "text": "Words.",
            "figures": {"from": eye, "block": "WALL", "hidden_share_by_year": {year: floor}, "hidden_with_leaves_by_year": {year: leaves}, "hidden_by_timber_by_year": {year: floor}}}


def walled(*want_list):
    s = frame(*want_list)
    s.blocks = [{"id": "WALL", "at": [0.0, 3.0], "size": [6.0, 0.3], "turned": 0, "height_m": 3.0}]
    return s


def test_hidden_a_floor_reaching_it_is_fine_a_guess_short_is_no_a_guess_reaching_it_is_unknown():
    w = want("screen", "hidden", "WALL", "y2", least=0.6)
    fine = one(walled(w), [hides("PL.1", 0.62, 0.9, 0.7), hides("view:front", 0.65, 0.8, 0.7)])["screen"]
    assert fine["says"] == "fine" and "held: the floor alone reaches it" in fine["text"], fine["text"]
    no = one(walled(w), [hides("PL.1", 0.2, 0.64, 0.41), hides("view:front", 0.3, 0.9, 0.8)])["screen"]
    assert no["says"] == "no" and "not by the one grown run: from PL.1 in January falls short" in no["text"], no["text"]
    assert "from PL.1: 64% in June, 41% in January, at least 20% by timber and stems alone" in no["text"]
    maybe = one(walled(w), [hides("PL.1", 0.2, 0.9, 0.7)])["screen"]
    assert maybe["says"] == "unknown" and "the one grown run suggests it would hold; a scenario on provisional assumptions, so not shown" in maybe["text"], maybe["text"]
    bare = one(walled(w), [hides("PL.1", 0.2, None, None)])["screen"]
    assert bare["says"] == "unknown" and "only the floor is known" in bare["text"]
    over = one(walled(want("open", "hidden", "WALL", "y2", most=0.5)), [hides("PL.1", 0.55, 0.9, 0.7)])["open"]
    assert over["says"] == "no" and "even by the floor (from PL.1)" in over["text"], over["text"]
    assert one(walled(want("open", "hidden", "WALL", "y2", most=0.95)), [hides("PL.1", 0.2, 0.9, 0.7)])["open"]["says"] == "unknown"  # never fine on a guess


def test_hidden_with_no_grown_run_says_the_plants_own_words_on_growing_it():
    said = {"check": "grown.hides", "about": ["WALL"], "says": "unknown", "text": "No grown run for this folder, so nothing says what the grown planting hides or shades. Grow it: node drawings-in-code/table/grow.mjs work/frame.", "figures": {}}
    got = one(walled(want("screen", "hidden", "WALL", "y2", least=0.6)), [said])["screen"]
    assert got["says"] == "unknown" and "the plants' voice says: No grown run for this folder" in got["text"] and "Grow it: node drawings-in-code/table/grow.mjs" in got["text"], got["text"]
    assert any(p.startswith("x: hidden is a share of the neighbour's face") for p in wants.problems(walled(want("x", "hidden", "WALL", "y2", least=60))))
    assert "y: there is no block 'NOPE' in the structure" in wants.problems(walled(want("y", "hidden", "NOPE", "y2", least=0.6)))


def test_shade_by_a_year_takes_the_grown_leaves_by_the_same_rule_beside_the_timber_floor():
    grown = lambda share: {"check": "grown.shade", "about": ["PL.1"], "says": "fine", "measure": True, "text": "Words.",  # noqa: E731
                           "figures": {"place": "PL.1", "afternoon_shaded_share_with_leaves_by_year": {"y2": share}, "afternoon_shaded_share_without_leaves_by_year": {"y2": 0.2}}}
    sun = {**SUN, "figures": {**SUN["figures"], "by_phase": {"y2": {"afternoon_shaded_share": 0.18, "hours_midsummer": 10.0}}}}
    s = frame(want("shady", "shade", "PL.1", "y2", least=0.5))
    short = one(s, [sun, grown(0.4)])["shady"]
    assert short["says"] == "no" and "not by the one grown run: with the grown leaves falls short" in short["text"] and "The timber alone shades 18%" in short["text"] and "with the grown leaves 40% by the one grown run (20% without them)" in short["text"], short["text"]
    assert one(s, [sun, grown(0.7)])["shady"]["says"] == "unknown"
    assert "suggests it would hold" in one(s, [sun, grown(0.7)])["shady"]["text"]
    assert one(frame(want("shady", "shade", "PL.1", "y2", least=0.1)), [sun, grown(0.7)])["shady"]["says"] == "fine"  # the timber floor alone reaches it
    assert one(s, [sun])["shady"]["says"] == "unknown" and "grown" not in one(s, [sun])["shady"]["text"]  # no grown figure: as before


def test_a_want_s_note_carries_the_kind_of_its_trouble_in_eight_plain_words_and_who_it_waits_on():
    from bower import wants as W
    cover = {"what": "cover", "of": "P1.c1"}
    fed = [{"check": "plants.cover", "about": ["P1.c1"], "says": "fine", "waits_on": "growth", "text": "it climbs all of P1.c1"}]
    who = W.waits_on(cover, "unknown", fed, None)
    assert who == "growth" and W.short_of(cover, "unknown", who) == "cover not shown without a growth run"
    assert W.short_of(cover, "no", W.waits_on(cover, "no", [], None)) == "cover wanted and not held" and W.waits_on(cover, "no", [], None) == "designer"
    assert W.waits_on(cover, "unknown", [], "waiting for the plants voice: nothing until a growth run") == "growth"
    assert W.short_of(cover, "fine", None) is None and W.waits_on(cover, "fine", fed, None) is None
    hold = {"what": "hold-down", "of": "T3.start.foot"}
    feet = [{"check": "standing.feet", "about": ["T3.start.foot"], "says": "fine", "rests_on": [{"id": "wood.density", "status": "guess"}], "text": "at most 0.15 kN up"}]
    assert W.waits_on(hold, "no", feet, None) == "designer" and W.waits_on(hold, "unknown", feet, None) == "engineer"  # a wood's guessed weight is not the plant library's
    assert W.waits_on(cover, "unknown", [dict(fed[0], waits_on=None, rests_on=[{"status": "guess"}], text="")], None) == "library"
    for what in W.WHAT:
        for says, waits in (("no", "designer"), ("unknown", "growth"), ("unknown", None), ("unknown", "library")):
            words = W.short_of({"what": what}, says, waits)
            assert len(words.split()) <= 8 and not any(ch.isdigit() for ch in words), words


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print("ok", name)
    print(f"{len(tests)} passed")
