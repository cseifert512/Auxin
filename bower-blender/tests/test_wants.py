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
    assert "No move has been tried" not in got["some"]["text"] and "No move has been tried" in got["end"]["text"]  # even the slow end reaches it: no move is wanting, only a growth run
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
    voice = {"check": "voice.sun", "about": [], "says": "unknown", "text": "The check of sun and shade has not finished for this change, so nothing is known. More.", "figures": {}}
    s = frame(want("shady", "shade", "PL.1", least=0.5), want("few", "glue-lines", "structure", most=60), want("end", "cover", "B", "y2", least=4.0))
    got = one(s, [voice])
    assert got["shady"]["says"] == "unknown" and "waiting for the check of sun and shade, which has not finished: The check of sun and shade has not finished" in got["shady"]["text"], got["shady"]["text"]
    assert got["shady"]["waits_for_check"] == "sun" and got["end"]["waits_for_check"] == "plants" and "waits_for_check" not in got["few"], got["few"]  # the field the table reads, never the words
    assert got["few"]["says"] == "unknown" and "making.count has given nothing" in got["few"]["text"]
    got = one(s, [])
    assert "the check of sun and shade has given no sun.place" in got["shady"]["text"] and got["shady"]["waits_for_check"] == "sun"
    assert "the check of what the plants can climb and how far they get has given no plants.cover" in got["end"]["text"], got["end"]["text"]
    assert all("voice" not in str(n).lower() for n in got.values()), [n["text"] for n in got.values()]  # a designer never reads "voice"
    held = one(s, [COVER, SUN, MAKING])
    assert held and all("voice" not in str(n).lower() for n in held.values()), [n["text"] for n in held.values()]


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
    assert any(p.startswith("g: shade is a share of the afternoon, from 0% to 100%, not 5000%") for p in said)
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


def test_an_offer_that_says_nothing_of_what_it_would_do_is_never_listed_under_a_want():
    s = frame(want("glue", "glue-lines", "structure", most=800))
    bare = laminate("R1", None)
    bare["moves"][0].pop("would")
    got = one(s, [MAKING, bare])["glue"]
    assert got["text"].endswith("No move has been tried against this want yet.") and got["moves"] == [] and "R1" not in got["text"] and "not ranked" not in got["text"], got["text"]
    got = one(s, [MAKING, laminate("R6", 12)])["glue"]
    assert got["text"].endswith("Nothing offered would bring it down: the one offered move that says what it would do to glue-lines moves it the wrong way.") and got["moves"] == [], got["text"]
    assert one(s, [MAKING])["glue"]["text"].endswith("No move has been tried against this want yet.")
    assert one(frame(want("glue", "glue-lines", "structure", most=1000)), [MAKING, laminate("R3", -281)])["glue"]["moves"] == []  # held: nothing gathered


def test_a_want_of_cover_lists_no_offer_not_tried_against_it_and_names_what_it_rests_on():
    s = frame(want("end", "cover", "B", "y2", least=4.0))
    lead = lambda plant, on, words: {"check": "plants.lead", "about": [plant, on], "says": "unknown", "text": "Words.", "moves": [{"words": words}]}  # noqa: E731
    elsewhere = "A figure for how far a shoot of Lonicera henryi stands out unsupported would answer this."
    other_cable = {"check": "plants.cover", "about": ["C.9", "P.1"], "says": "fine", "text": "Words.", "moves": [{"words": "Or end P.1's route on C.9.", "command": "python -m bower.table plant work/frame P.1 --stop=off"}]}
    mine = "A figure for how far a shoot of the climber stands out unsupported would answer this."
    got = one(s, [COVER, lead("Q.1", "C.2", elsewhere), lead("P.1", "B", mine), other_cable])["end"]
    assert "Lonicera" not in got["text"] and "C.9" not in got["text"] and "the climber" not in got["text"] and got["moves"] == [], got["text"]  # an answer from before offers were tried: none listed
    assert "No move has been tried against this want yet." in got["text"] and "It rests on these guessed figures, as the plants' notes give them: x." in got["text"], got["text"]
    assert got["short"] == "cover asked for, not grown yet", got["short"]
    bare = dict(COVER, rests_on=[])
    got = one(s, [dict(bare, guess=True)])["end"]
    assert got["text"].endswith("It rests on guesses, and plants.cover names no figure: the plants' check is to say which."), got["text"]


def cover_offer(command, words, against, before, after, meets, **more):
    return {"do": "plant", "command": command, "words": words,
            "would": {"against": against, "cover_m_before": {"slow": before[0], "fast": before[1]}, "cover_m_after": {"slow": after[0], "fast": after[1]}, "least_m": 4.0, "meets": meets, **more}}


def test_under_a_cover_want_only_the_moves_tried_against_it_in_the_order_given_with_the_figure_and_one_that_breaks_another_want_last():
    s = frame(want("end", "cover", "B", "y2", least=4.0), want("late", "cover", "B", "y10", least=4.5))
    unstop = cover_offer("python -m bower.table plant work/frame P.1 --stop=off", "Take P.1's stop off: it then climbs B to its end.", "end", (1.5, 4.0), (2.8, 4.0), "at the fast end")
    jasmine = cover_offer("python -m bower.table plant work/frame P.2 jasmine bed1 B", "Plant a star jasmine (Trachelospermum jasminoides) in bed1 to climb B: 4.0 m by year 2.", "end", (1.5, 4.0), (4.0, 4.0), "at both ends",
                          breaks=[{"want": "late", "cover_m_before": {"slow": 4.5, "fast": 4.5}, "cover_m_after": {"slow": 3.0, "fast": 3.5}}], leaves=["S5 would then be on no plant's route. More words."])
    nearer = cover_offer("python -m bower.table plant work/frame P.1 --stop=B@3.9", "Stop P.1's route nearer the end of B.", "end", (1.5, 4.0), (1.9, 3.8), "no, nearer")
    theirs = cover_offer("python -m bower.table plant work/frame P.3 ivy bed2 B", "Plant an ivy in bed2 to climb B.", "late", (4.5, 4.5), (4.5, 4.6), "at both ends")
    old = {"words": "Lead P.1 up B sooner.", "command": "python -m bower.table plant work/frame P.1 x"}  # no figure against the want: never listed
    tried = {**COVER, "moves": [jasmine, unstop, theirs, old, nearer]}
    got = one(s, [tried])
    end = got["end"]
    assert end["says"] == "unknown" and [m["command"] for m in end["moves"]] == [unstop["command"], nearer["command"], jasmine["command"]], end["moves"]  # in the order given, the one that breaks a want last
    assert end["moves"][0]["words"].startswith("Take P.1's stop off, tried against end: 1.50 to 4.00 m by year 2 becomes"), end["moves"][0]["words"]  # its name first: the table's line for it is its first sentence
    assert all(m["tried_against"] == "end" for m in end["moves"]) and theirs["command"] not in [m["command"] for m in end["moves"]] and "Lead P.1" not in end["text"], end["text"]
    assert "Take P.1's stop off: 1.50 to 4.00 m by year 2 becomes 2.80 to 4.00 m, meeting the 4.00 m asked at the fast end only" in end["text"], end["text"]
    assert "Stop P.1's route nearer the end of B: 1.50 to 4.00 m by year 2 becomes 1.90 to 3.80 m, nearer, still short of the 4.00 m asked" in end["text"], end["text"]
    assert ("Plant a star jasmine in bed1 to climb B: it breaks late (4.50 m by year 10 becomes 3.00 to 3.50 m, short of the 4.50 m asked); 1.50 to 4.00 m by year 2 becomes 4.00 m, "
            "meeting the 4.00 m asked at both ends; it leaves what was not open before: S5 would then be on no plant's route") in end["text"], end["text"]
    assert end["text"].index("Take P.1's") < end["text"].index("Stop P.1's") < end["text"].index("Plant a star jasmine"), end["text"]
    assert [m["command"] for m in got["late"]["moves"]] == [theirs["command"]], got["late"]["moves"]
    from bower import table
    numbered = table._numbered([tried] + list(got.values()))
    assert numbered and all(len(o["notes"]) == 2 for o in numbered if o["command"] in (unstop["command"], jasmine["command"], theirs["command"])), numbered  # one number, under the offering note and the want
    grown = one(s, [tried, GROWN])["end"]  # judged by the grown run: the offers are the estimate's, said as such
    assert "grown run of this state" in grown["text"] and "Tried against the library's estimate, not a grown run" in grown["text"] and len(grown["moves"]) == 3, grown["text"]
    nothing = one(s, [{**COVER, "wants_tried": {"end": {"tried": 4, "words": "Four moves were tried against it and none moved its cover."}}}])["end"]
    assert nothing["moves"] == [] and "None of the moves tried against it moves it: Four moves were tried against it and none moved its cover." in nothing["text"], nothing["text"]
    short = one(frame(want("end", "cover", "B", "y0", least=4.0)), [COVER])["end"]
    assert short["says"] == "no" and short["short"] == "cover short even growing fastest", short["short"]


def test_a_want_of_movement_lists_only_offers_with_its_own_figure_and_never_standing_s_change_in_another_case():
    s = frame(want("stiff", "moves", "timber-alone", "y10", most=10.0))
    join = {"do": "join", "command": "python -m bower.table join work/frame MT.1 B@0 B@1", "words": "Join MT.1 where B meets itself: they meet.", "would": {"moves": -5.0, "hums": 0.4}}
    joins = {"check": "standing.joins", "about": ["MT.1"], "says": "unknown", "text": "Words.", "figures": {}, "moves": [join]}
    got = one(s, [living("y10", 11.7, 1.7, 9.0, 3.2), joins])["stiff"]
    assert got["says"] == "no" and got["moves"] == [] and got["text"].endswith("No move has been tried against this want yet.") and "MT.1" not in got["text"], got["text"]
    against = {**join, "would": {"against": "stiff", "before": 11.7, "after": {"low": 9.0, "high": 9.0}, "unit": "mm"}}
    got = one(s, [living("y10", 11.7, 1.7, 9.0, 3.2), {**joins, "moves": [against]}])["stiff"]
    assert [m["command"] for m in got["moves"]] == [join["command"]] and "Join MT.1 where B meets itself: 11.7 mm by year 10 becomes 9.0 mm, within the 10.0 mm allowed" in got["text"], got["text"]
    for what, of, least in (("hums", "structure", 3.0), ("sun", "PL.1", 12.0)):
        w = want("w", what, of, "y10" if what == "hums" else None, least=least)
        old = {"check": "standing.joins" if what == "hums" else "sun.place", "about": ["MT.1"], "says": "unknown", "text": "Words.", "figures": {}, "moves": [dict(join, would={what: 1.0})]}
        got = one(frame(w), [living("y10", 11.7, 1.7, 9.0, 3.2), SUN, old])["w"]
        assert got["says"] in ("no", "unknown") and got["moves"] == [] and "No move has been tried against this want yet." in got["text"] and "unranked" not in got["text"], (what, got["text"])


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
    assert got["short"]["moves"] == [] and "No move has been tried against this want yet." in got["short"]["text"], got["short"]["text"]  # an offer with no figure against the want is never listed
    assert got["short"]["short"] == "cover grown, and short", got["short"]["short"]
    between = got["between"]
    assert between["says"] == "unknown" and "not known: grown, 2.10 m to 3.00 m by year 2, the least to the most of the grown runs (2.60 m as modelled); the want is at least 2.95 m" in between["text"], between["text"]
    assert "What would narrow it: the plant library's range for a year's growth (lonicera-periclymenum), not another run" in between["text"] and between["waits_on"] == "library"
    assert between["missing"] == ["lonicera-periclymenum.model.extension.leaderMPerSeason"] and between["short"] == "cover grown, the runs either side of it"
    bound = got["bound"]
    assert bound["says"] == "unknown" and "grown, 3.80 m by year 10 as modelled, from one run with no slow and fast ends (the stems are bound" in bound["text"], bound["text"]
    assert bound["short"] == "cover grown, one run only" and bound["waits_on"] == "library"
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


def test_a_grown_zero_is_never_a_plain_no_and_a_stem_not_led_onto_its_support_leaves_the_estimate_standing():
    s = frame(want("end", "cover", "B", "y2", least=2.0))
    zero = {**GROWN, "text": "B: no stem of P.1 got onto it in the grown run.", "figures": {**GROWN["figures"], "by_phase": {"y2": {"year": 2, "low_m": 0.0, "as_modelled_m": 0.0, "high_m": 0.0}}}}
    got = one(s, [COVER, zero])["end"]
    assert got["says"] == "no" and "The grown run's own words for B: B: no stem of P.1 got onto it in the grown run" in got["text"], got["text"]
    unled = {**zero, "figures": {**zero["figures"], "not_led_onto": {"P.1": {"after": "C.2", "gap_m": 0.086, "joins_within_m": 0.026}}}}
    got = one(s, [COVER, unled])["end"]
    estimate = one(s, [COVER])["end"]
    assert got["says"] == estimate["says"] == "unknown" and "grown run of this state" not in got["text"], got["text"]  # the library's estimate, as before a run
    assert "the grown run could not lead P.1 onto B from C.2 (the simulator joins supports only where they touch), so it does not judge this" in got["text"], got["text"]
    assert got["short"] == "cover grown, a stem not led onto it" and estimate["short"] == "cover asked for, not grown yet", (got["short"], estimate["short"])
    full = {**unled, "figures": {**unled["figures"], "not_led_onto": {"Q.9": {"after": "C.2", "gap_m": 0.09, "joins_within_m": 0.026}},
                                 "by_phase": {"y2": {"year": 2, "low_m": 2.4, "as_modelled_m": 2.4, "high_m": 2.4, "least_m": 2.4, "most_m": 2.4}}}}
    held = one(s, [COVER, full])["end"]  # a stem left out only takes cover away: held without it is held, and said so
    assert held["says"] == "fine" and "Held even without the stems the grown run could not lead on (Q.9 onto B from C.2: the simulator joins supports only where they touch)" in held["text"], held["text"]


def test_under_a_want_only_the_offers_that_move_it_tried_on_a_copy_with_the_figure_and_several_of_a_kind_where_one_is_not_enough():
    import tempfile

    from bower import places, structure
    s = frame(want("room", "clear-height", "PL.1", least=3.2))
    s.feet = []  # the frame's foot is drawn off its beam: not this test's
    with tempfile.TemporaryDirectory() as tmp:
        folder = str(Path(tmp) / s.name)
        structure.write(s, folder)
        nudge = lambda k, dz: f"python -m bower.table nudge {folder} B {k} 0 0 {dz}"  # noqa: E731
        offers = {"check": "place.lift", "about": ["PL.1"], "says": "no", "text": "Words.", "figures": {},
                  "moves": [{"do": "nudge", "line": "B", "words": f"Lift B's {w}.", "command": c} for w, c in (("start down", nudge(0, -0.4)), ("start", nudge(0, 0.4)), ("end", nudge(1, 0.4)))]}
        engineer = {"check": "place.lift", "about": ["PL.1"], "says": "no", "text": "Words.", "figures": {}, "moves": [{"words": "Have an engineer check it."}]}
        notes = places.check(s, cures=False)[1] + [offers, engineer]  # a made-up check of place offers beside the real measure
        assert notes and [n for n in notes if n.get("check") == "place.clear" and n.get("figures")], notes
        before = dict(wants.WORK)
        _, out, _ = wants.check(s, notes, folder)
        got = next(n for n in out if n["about"][0] == "room")
        tried = wants.WORK["tried"] - before["tried"]
        assert got["says"] == "no" and "Offered moves that move it, each tried against it (" in got["text"] and f"at most {wants.TRIALS_MOST} a want" in got["text"], got["text"]
        assert got["moves"], got["text"]
        first = got["moves"][0]
        assert first.get("commands") == [nudge(0, 0.4), nudge(1, 0.4)] or first.get("commands") == [nudge(1, 0.4), nudge(0, 0.4)], first  # one offer of two moves, as the table takes it
        assert first["command"] == first["commands"][0] and "held" in first["words"] and "two moves, made as one change" in first["words"], first["words"]
        assert "start down" not in got["text"] and nudge(0, -0.4) not in [m.get("command") for m in got["moves"]], got["text"]  # it moves the figure the wrong way: not listed here
        assert "still under 3.20 m" in got["text"] and "headroom over PL.1 " in got["text"], got["text"]  # a single lift: the figure, short of it
        assert got["text"].count("engineer") == 1 and "is not a move of the design" in got["text"], got["text"]
        assert 0 < tried <= wants.TRIALS_MOST, tried  # counted work, capped
        again = dict(wants.WORK)
        _, out2, _ = wants.check(s, notes, folder)
        assert wants.WORK["tried"] == again["tried"] and wants.WORK["kept"] - again["kept"] == tried, wants.WORK  # the same state again: every trial kept, none made
        assert next(n for n in out2 if n["about"][0] == "room")["text"] == got["text"]
        (Path(folder) / wants.KEPT_FILE).unlink()  # nothing kept: a first pass must make no trial of its own
        first_pass = dict(wants.WORK)
        _, out4, _ = wants.check(s, notes, folder, cures=False)
        quick = next(n for n in out4 if n["about"][0] == "room")
        assert wants.WORK == first_pass, wants.WORK  # cures off: no trial made, none kept read
        assert quick["says"] == got["says"] and quick.get("cures") == "not looked for yet" and quick["moves"] == [] and wants.LOOKED_FOR in quick["text"], quick
        from bower import table
        assert table._cures_pending(quick)  # the table's own test of a note whose cures are to come
        assert "cures" not in got, got  # cures on: the whole answer, unmarked
        nothing = dict(offers, moves=offers["moves"][:1])
        _, out3, _ = wants.check(s, places.check(s, cures=False)[1] + [nothing], folder)
        text = next(n for n in out3 if n["about"][0] == "room")["text"]
        assert "No offered move was found to move it: the one offered move of the checks that feed it (place.lift) was tried against it" in text and next(n for n in out3 if n["about"][0] == "room")["moves"] == [], text


def test_a_tried_offer_that_breaks_another_want_says_so_first_with_both_figures_and_comes_after_those_that_break_none():
    import tempfile

    from bower import places, structure
    s = frame(want("room", "clear-height", "PL.1", least=3.2), want("low", "clear-height", "PL.1", most=3.3))
    s.feet = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = str(Path(tmp) / s.name)
        structure.write(s, folder)
        nudge = lambda k, dz: f"python -m bower.table nudge {folder} B {k} 0 0 {dz}"  # noqa: E731
        offers = {"check": "place.lift", "about": ["PL.1"], "says": "no", "text": "Words.", "figures": {},
                  "moves": [{"do": "nudge", "line": "B", "words": f"Lift B's {w}.", "command": c} for w, c in (("start", nudge(0, 0.4)), ("end", nudge(1, 0.4)))]}
        notes = places.check(s, cures=False)[1] + [offers]
        assert [n for n in notes if n.get("check") == "place.clear" and n.get("figures")], notes
        before = dict(wants.WORK)
        _, out, _ = wants.check(s, notes, folder)
        room = next(n for n in out if n["about"][0] == "room")
        assert room["moves"] and len(room["moves"]) == 3, room["text"]
        assert [len(m.get("commands") or [m["command"]]) for m in room["moves"]] == [1, 1, 2], room["moves"]  # the two lifts together hold it and break "low": after the single lifts, which break nothing
        assert "it breaks low (headroom over PL.1 2.95 m to 3.35 m, over the 3.30 m allowed)" in room["text"], room["text"]
        assert room["text"].index("it breaks low") > room["text"].index("Lift B's end") and room["moves"][2]["words"].count("it breaks low") == 1, room["text"]
        assert 0 < wants.WORK["others"] - before["others"], wants.WORK  # the other wants measured, counted


def test_a_want_s_note_names_the_figures_a_folded_row_may_range_with_their_words_and_unit():
    s = frame(want("end", "cover", "B", "y2", least=4.0), dict(want("half", "cover", "B", "y2", least=0.9), **{"as": "share"}), want("hd", "hold-down", "F.1", "y10", most=1.0))
    got = one(s, [COVER, feet_note(**{"y10.timber alone": {"kind": "own weight", "case": "under its own weight", "held_down_kn": 2.0}})])
    assert got["end"]["figures_said"] == {"high": {"words": "the most the stems can cover by then", "unit": "m"}}, got["end"]["figures_said"]  # the low end of an estimate is nothing by construction
    assert got["half"]["figures_said"]["high"]["unit"] == "share", got["half"]["figures_said"]
    assert got["hd"]["figures_said"] == {"low": {"words": "least it can be", "unit": "kN"}}, got["hd"]["figures_said"]  # a floor: no high end to range
    grown = one(s, [COVER, GROWN])["end"]["figures_said"]
    assert grown == {"low": {"words": "least of the grown runs", "unit": "m"}, "high": {"words": "most of the grown runs", "unit": "m"}}, grown
    assert all(k in got["end"]["figures"] for k in got["end"]["figures_said"])


def test_the_largest_piece_is_read_as_stated_named_by_its_timbers_and_says_where_travel_s_hardest_is_another():
    s = frame(want("piece", "largest-piece", "structure", most=9.0))
    lines = ["T2", "T3", "B3a"]
    figures = {"pieces": [{"lines": ["T1", "B1a"], "box_m": [8.5, 2.0, 1.0]}, {"lines": lines, "box_m": [9.52, 6.8, 6.0]}],
               "stated": {"pieces": 2, "largest": {"lines": ["T1", "B1a"], "box_m": [8.5, 2.0, 1.0]}, "taken_as_shop": ["MT.1"]},
               "readings": [{"reading": "bolted and bound opened", "pieces": 17, "largest": {"lines": ["B2c"], "box_m": [3.4, 2.4, 1.0]}}]}
    got = one(s, [{"check": "make.travel", "about": ["frame"], "says": "costs", "text": "Words that lead with the road.", "figures": figures}])["piece"]
    assert got["says"] == "no" and "As stated, its largest piece as it travels, the piece of 3 timbers (T2, T3, B3a), is 9.52 m long (the longest side of the box it fills)" in got["text"], got["text"]
    assert "with every stated meeting kept shut, not opened for the road" in got["text"] and "3.40" not in got["text"], got["text"]  # one reading: the design as stated
    assert "the piece make.travel calls hardest to carry is another, the piece of 2 timbers (T1, B1a): 8.50 m long" in got["text"] and "MT.1 does not say where it is made" in got["text"], got["text"]


def test_hold_down_reads_each_case_by_its_kind_in_the_foot_s_own_words_and_never_a_dict_without_a_kind():
    own = {"kind": "own weight", "case": "under its own weight (Year 10, timber alone)", "when": "Year 10, timber alone", "held_down_kn": 0.0, "bears_kn": 0.15, "side_kn": 0.01, "side_way": "east"}
    bare = {"kind": "wind", "case": "in a steady wind bare, with its own weight (Year 10, timber alone)", "when": "Year 10, timber alone", "bound": "bare", "up_from": "south-east", "side_from": "north-west",
            "pressure": 1000, "held_down_kn": 1.282, "bears_kn": 0.0, "side_kn": 0.29, "side_way": "south-east"}
    sheet = dict(bare, case="in a steady wind as a sheet, with its own weight (Year 10, timber alone)", bound="sheet", up_from="south", held_down_kn=8.816)
    summary = {"down_kn": -8.816, "by": "own weight and wind as a sheet from the south"}  # an old summary: no kind, so never a case
    s = frame(want("hold", "hold-down", "F.1", "y10", most=5.0), want("ok", "hold-down", "F.1", "y10", most=9.0))
    got = one(s, [feet_note(**{"y10.timber alone": own, "y10.wind bare": bare, "y10.wind as a sheet": sheet, "hold_down": summary, "held_down_most": "y10.wind as a sheet"})])
    hold = got["hold"]
    assert hold["says"] == "unknown" and "1.282 kN and 8.816 kN, fall either side" in hold["text"], hold["text"]
    assert "in a steady wind bare, with its own weight (Year 10, timber alone), the wind from the south-east" in hold["text"], hold["text"]
    assert "in a steady wind as a sheet, with its own weight (Year 10, timber alone), the wind from the south" in hold["text"], hold["text"]
    assert "under own weight and wind" not in hold["text"] and "hold_down" not in hold["text"], hold["text"]
    assert got["ok"]["says"] == "fine", got["ok"]["text"]
    calm = one(frame(want("hold", "hold-down", "F.1", "y10", most=5.0)), [feet_note(**{"y10.timber alone": own, "hold_down": summary})])["hold"]
    assert calm["says"] == "unknown" and "never pulled up under its own weight" in calm["text"] and "8.816" not in calm["text"], calm["text"]  # only the case with a kind is read


def feet_note(**cases):
    return {"check": "standing.feet", "about": ["F.1"], "says": "fine", "measure": True, "text": "Words.", "figures": cases}


def test_hold_down_reads_a_pull_up_as_a_pull_and_the_worst_of_own_weight_and_wind_bare_a_floor_sheet_a_ceiling():
    when = "Year 10, timber alone"
    own = lambda held: {"kind": "own weight", "case": f"under its own weight ({when})", "when": when, "held_down_kn": held, "bears_kn": 1.0, "side_kn": 0.1, "side_way": "west"}  # noqa: E731
    wind = lambda bound, held, up: {"kind": "wind", "case": f"in a steady wind {bound}, with its own weight ({when})", "when": when, "bound": "sheet" if bound == "as a sheet" else bound, "up_from": up,  # noqa: E731
                                    "held_down_kn": held, "bears_kn": 0.0, "side_kn": 0.5, "side_way": "east"}
    s = frame(want("hd", "hold-down", "F.1", "y10", most=1.0), want("ok", "hold-down", "F.1", "y10", most=3.0))
    got = one(s, [feet_note(**{"y10.timber alone": own(2.0)})])  # pulled up 2 kN under its own weight
    assert got["hd"]["says"] == "no" and f"F.1 must be held down by 2.000 kN under its own weight ({when})" in got["hd"]["text"], got["hd"]["text"]
    assert got["ok"]["says"] == "unknown"  # no wind in it: a floor only
    calm = one(s, [feet_note(**{"y10.timber alone": own(0.0)})])
    assert calm["ok"]["says"] == "unknown" and "never pulled up under its own weight" in calm["ok"]["text"]
    windy = {"y10.timber alone": own(0.0), "y10.wind bare": wind("bare", 2.0, "north"), "y10.wind as a sheet": wind("as a sheet", 5.0, "north-east")}
    s = frame(want("under", "hold-down", "F.1", "y10", most=1.0), want("between", "hold-down", "F.1", "y10", most=3.0), want("over", "hold-down", "F.1", "y10", most=6.0))
    got = one(s, [feet_note(**windy)])
    assert got["under"]["says"] == "no" and got["over"]["says"] == "fine", (got["under"]["text"], got["over"]["text"])  # the bare bound breaks it; the sheet holds it
    assert got["between"]["says"] == "unknown" and "2.000 kN and 5.000 kN, fall either side" in got["between"]["text"], got["between"]["text"]
    assert (f"held down by 2.000 kN in a steady wind bare, with its own weight ({when}), the wind from the north (bare timber, a floor) up to held down by 5.000 kN "
            f"in a steady wind as a sheet, with its own weight ({when}), the wind from the north-east") in got["between"]["text"], got["between"]["text"]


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
    assert got["says"] == "unknown" and "the plants' check says: No grown run for this folder" in got["text"] and "Grow it: node drawings-in-code/table/grow.mjs" in got["text"], got["text"]
    assert any(p.startswith("x: hidden is a share of the neighbour's face") for p in wants.problems(walled(want("x", "hidden", "WALL", "y2", least=60))))
    assert "y: there is no block 'NOPE' in the structure" in wants.problems(walled(want("y", "hidden", "NOPE", "y2", least=0.6)))


def test_shade_by_a_year_takes_the_grown_leaves_by_the_same_rule_beside_the_timber_floor():
    grown = lambda share: {"check": "grown.shade", "about": ["PL.1"], "says": "fine", "measure": True, "text": "Words.",  # noqa: E731
                           "figures": {"place": "PL.1", "afternoon_shaded_share_with_leaves_by_year": {"y2": share}, "afternoon_shaded_share_without_leaves_by_year": {"y2": 0.2}}}
    sun = {**SUN, "figures": {**SUN["figures"], "by_phase": {"y2": {"afternoon_shaded_share": 0.18, "hours_midsummer": 10.0}}}}
    s = frame(want("shady", "shade", "PL.1", "y2", least=0.5))
    short = one(s, [sun, grown(0.4)])["shady"]
    assert short["says"] == "no" and "not by the one grown run: with the grown leaves shade 40% of it, the want is at least 50%" in short["text"] and "with the grown leaves shade 40% of a midsummer afternoon" in short["text"], short["text"]
    assert "and the timber alone 20%" in short["text"] and "The timber alone shades 18%" not in short["text"] and "gives it 18%, which is not used here" in short["text"], short["text"]  # the run's own pair; the sky map's count named as another counting
    assert short["waits_on"] == "designer", short
    real = {**grown(0.206), "figures": {**grown(0.206)["figures"], "afternoon_shaded_share_without_leaves_by_year": {"y2": 0.167}, "without_leaves_is": "the timber, the wires and the neighbours alone",
                                        "with_leaves_is": "the timber, the wires and the neighbours with the grown stems and leaves", "counted_by": {"rays": 180, "step_min": 2}}}
    words = one(s, [sun, real])["shady"]["text"]  # arbour-pl12b's: 18% by the sky map and 17% by the run's rays, once both named "timber alone"
    assert ("the timber, the wires and the neighbours with the grown stems and leaves shade 21% of a midsummer afternoon (noon to six by the sun) at PL.1, and the timber, the wires and the neighbours alone 17%, "
            "counted by 180 rays towards the sun from its middle, one each 2 minutes") in words and words.count("18%") == 1 and "counting the timber another way" in words, words
    assert one(s, [sun, grown(0.7)])["shady"]["says"] == "unknown"
    assert "suggests it would hold" in one(s, [sun, grown(0.7)])["shady"]["text"]
    assert one(frame(want("shady", "shade", "PL.1", "y2", least=0.1)), [sun, grown(0.7)])["shady"]["says"] == "fine"  # the timber floor alone reaches it
    assert one(s, [sun])["shady"]["says"] == "unknown" and "grown" not in one(s, [sun])["shady"]["text"]  # no grown figure: as before


def test_a_want_s_note_carries_the_kind_of_its_trouble_in_eight_plain_words_and_who_it_waits_on():
    from bower import wants as W
    cover = {"what": "cover", "of": "P1.c1"}
    fed = [{"check": "plants.cover", "about": ["P1.c1"], "says": "fine", "waits_on": "growth", "text": "it climbs all of P1.c1"}]
    who = W.waits_on(cover, "unknown", fed, None)
    assert who == "growth" and W.short_of(cover, "unknown", who) == "cover asked for, not grown yet"
    assert W.short_of(cover, "no", W.waits_on(cover, "no", [], None)) == "cover short even growing fastest" and W.waits_on(cover, "no", [], None) == "designer"
    assert W.short_of({"what": "glue-lines"}, "no", "designer") == "few glue lines wanted and not held"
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


EVERY = {"cover": ("B", "y2", {"least": 4.0}), "sun": ("PL.1", None, {"least": 20.0}), "shade": ("PL.1", None, {"least": 0.9}), "glue-lines": ("structure", None, {"most": 10}),
         "moves": ("structure", "y2", {"most": 1.0}), "hums": ("structure", "y2", {"least": 50.0}), "largest-piece": ("structure", None, {"most": 2.0}),
         "clear-height": ("PL.1", None, {"least": 2.5}), "apart": ("WALL", None, {"least": 9.0}), "hold-down": ("F.1", None, {"most": 0.0}),
         "hidden": ("WALL", "y2", {"least": 0.9}), "flowerless-months": ("structure", "y2", {"most": 0}),
         "longest-timber": ("structure", None, {"most": 1.0}), "gate": ("structure", None, {}), "in-flower": ("structure", "y2", {}), "made-on-site": ("structure", None, {"most": 0}), "canopy": ("PL.1", "y2", {"least": 0.9})}  # a want of every measure, each asking what the frame cannot be shown to give


def test_every_open_want_says_who_answers_it_as_a_field_carried_from_the_note_whose_figure_it_reads():
    assert set(EVERY) >= set(wants.WHAT), set(wants.WHAT) - set(EVERY)  # a measure added must be added here
    s = walled(*[dict(want(f"w-{what}", what, of, by, **asks), **extra) for what, (of, by, asks) in EVERY.items() for extra in [EXTRA.get(what, {})]])
    assert not wants.problems(s), wants.problems(s)
    got = one(s, [])  # no measure has answered: each still says who answers it
    for what in EVERY:
        n = got[f"w-{what}"]
        assert n["says"] in ("no", "unknown"), (what, n["says"], n["text"])
        assert n.get("waits_on") or n.get("missing") or n.get("waits_for_check"), (what, n)
        assert n.get("waits_on") in wants.WAITERS + ("tool", None) and (n.get("waits_for_check") is None or n["waits_for_check"] == wants.WHAT[what]["voice"]), (what, n)
    answered = [SUN, MAKING, COVER, travel_note((["B"], [4.0, 2.0, 1.5], [1.5, 2.0])), canopy_note("plants.canopy", {"timber_share": 0.2, "leaf_share": {"low": 0.1, "high": 0.2}, "any_share": {"low": 0.3, "high": 0.4}}),
                canopy_note("grown.canopy", {"timber_share": 0.2, "leaf_share": 0.1, "any_share": 0.3}), calendar({"P.1": [7]})]
    got = one(s, answered)  # with figures to read: every one still open says who answers it, a field
    for what in EVERY:
        n = got[f"w-{what}"]
        if n["says"] in ("no", "unknown"):
            assert n.get("waits_on") or n.get("missing") or n.get("waits_for_check"), (what, n)
    assert got["w-gate"]["says"] == "no" and got["w-gate"]["waits_on"] == "designer" and got["w-canopy"]["says"] == "no" and got["w-canopy"]["waits_on"] == "designer", (got["w-gate"], got["w-canopy"])
    leaf = {"check": "gives.shade", "about": ["P.1"], "says": "unknown", "waits_on": "library", "text": "Words never read.", "figures": {"missing": "organs.leafAreaIndex", "taxa": ["x"]}}
    shade = one(frame(want("shady", "shade", "PL.1", None, least=0.6)), [SUN, leaf])["shady"]  # the trial's leaf-shade: once filed under nobody, though its reason is the library's
    assert shade["says"] == "unknown" and shade["waits_on"] == "library" and shade["missing"] == ["organs.leafAreaIndex"], shade
    plain = one(frame(want("shady", "shade", "PL.1", None, least=0.6)), [SUN])["shady"]
    assert plain["waits_on"] == "growth" and "missing" not in plain, plain  # no note says why: a grown run's leaves answer shade
    held = one(frame(want("lit", "sun", "PL.1", None, most=20.0)), [SUN, leaf])["lit"]
    assert held["says"] == "fine" and not any(k in held for k in ("waits_on", "missing", "waits_for_check"))


def test_a_share_typed_as_a_bare_number_is_refused_in_words_that_say_how_it_was_read_and_how_to_type_it():
    said = wants.problems(frame(want("leaf-shade", "shade", "PL.1", "y2", least=60)))
    assert said == ["leaf-shade: shade is a share of the afternoon, from 0% to 100%, not 6000% (a number without % is a fraction of the whole, so 60 is 6000%; for 60% type 60% or 0.6)"], said
    assert not wants.problems(frame(want("leaf-shade", "shade", "PL.1", "y2", least=0.6)))  # 60% reaches here as 0.6, as 0.6 does


def test_a_refused_want_gets_its_own_usage_and_every_measure_in_one_line_naming_no_source_file():
    text = wants.usage()
    assert text.splitlines()[0].startswith("python -m bower.table want <working folder> <id> <measure> <of>") and "The measures:" in text
    for what in wants.WHAT:
        line = next((x for x in text.splitlines() if x.split()[:1] == [what]), None)
        assert line and " of " in f" {line} ", (what, line)
    assert ".py" not in text and "bower/" not in text and len(text.splitlines()) < 25, text
    assert wants.usage("shade").splitlines()[2].split()[0] == "shade"  # the measure asked about first


def travel_note(*boxes):
    """make.travel's note with these pieces: (lines, box_m) or (lines, box_m, least_section_m)."""
    return {"check": "make.travel", "about": ["frame"], "says": "costs", "text": "Words.",
            "figures": {"pieces": [{"lines": b[0], "says": "costs", "box_m": b[1], **({"least_section_m": b[2]} if len(b) > 2 else {})} for b in boxes]}}


def test_the_largest_piece_says_it_measured_the_box_and_a_timber_s_own_length_is_a_measure_of_its_own():
    s = frame(want("pieces", "largest-piece", "structure", most=4.0), want("long", "longest-timber", "structure", most=4.0))
    laminate_b = {"check": "making.laminate", "about": ["B"], "says": "costs", "text": "Words.", "figures": {"length_m": 4.02}}
    got = one(s, [travel_note((["B"], [3.71, 0.4, 0.1])), laminate_b])  # the trial's [44]: held at 3.71 m while the timber was 4.02 m along its curve
    assert got["pieces"]["says"] == "fine" and "its largest piece as it travels, B, is 3.71 m long (the longest side of the box it fills); B itself is 4.00 m along its own length, which this does not measure (a want of longest-timber does)" in got["pieces"]["text"], got["pieces"]["text"]
    assert got["long"]["says"] == "no" and "Its longest timber, B, is 4.02 m along its own length" in got["long"]["text"] and "(making.laminate)" in got["long"]["text"], got["long"]["text"]
    s.lines.append(straight("C", (-2.0, 1.0, 3.0), (1.0, 1.0, 3.0)))
    floor = one(s, [travel_note((["B"], [3.71, 0.4, 0.1])), {**laminate_b, "figures": {"length_m": 3.9}}])["long"]
    assert floor["says"] == "unknown" and "C has no length from the maker's check, so this is a floor" in floor["text"], floor["text"]
    assert wants.waits_on({"what": "longest-timber", "of": "structure"}, "unknown", [], None) is None and floor["waits_on"] == "designer"


def test_a_gate_wants_every_piece_as_it_travels_through_an_opening_either_way_up_its_length_free():
    assert wants.opening_from("0.9x2") == {"width": 0.9, "height": 2.0} == wants.opening_from("0.9 x 2m")
    for bad in ("0.9", "wide", "0x2", "1x2x3"):
        try:
            wants.opening_from(bad)
            raise AssertionError(bad)
        except ValueError as e:
            assert "opening" in str(e), e
    gate = dict(want("side-gate", "gate", "structure"), opening_m={"width": 0.9, "height": 2.0})
    s = frame(gate)
    assert not wants.problems(s), wants.problems(s)
    assert wants.problems(frame(want("g", "gate", "structure"))) == ["g: a want of gate gives the opening, its width and height in metres (--opening=0.9x2)"]
    assert "g: a want of gate asks for an opening, not a least or a most" in wants.problems(frame(dict(gate, id="g", most=2.0)))
    fits = one(s, [travel_note((["R1"], [3.65, 0.87, 0.10]), (["R4", "B1"], [3.54, 0.73, 1.43]))])["side-gate"]  # on its side, the R4 piece is 1.43 high and 0.73 across
    assert fits["says"] == "fine" and fits["text"].startswith("side-gate (gate of structure, every piece through an opening 0.90 m wide and 2.00 m high): held."), fits["text"]
    assert "every piece as it travels passes an opening 0.90 m wide and 2.00 m high; the tightest is the piece of 2 timbers (R4, B1), 3.54 m long, 1.43 m by 0.73 m across, which passes it with 0.17 m to spare" in fits["text"], fits["text"]
    assert fits["figures"]["want"]["opening_m"] == {"width": 0.9, "height": 2.0} and fits["figures"]["low"] == -0.17
    boxed = one(s, [travel_note((["R1"], [3.65, 0.87, 0.10]), (["F"], [3.0, 2.2, 1.0]))])["side-gate"]  # its box as laid for a lorry does not fit, and nothing yet says whether it passes turned
    assert boxed["says"] == "unknown" and boxed["waits_on"] == "tool" and "F, 3.00 m long, 2.20 m by 1.00 m across as laid for a lorry, does not fit an opening 0.90 m wide and 2.00 m high by its box; whether it passes turned is not worked out yet" in boxed["text"], boxed["text"]
    turned = one(s, [travel_note((["R1"], [3.65, 0.87, 0.10]), (["F"], [3.0, 2.2, 1.0], [0.85, 1.6]))])["side-gate"]
    assert turned["says"] == "fine" and "which passes it turned (carried straight it needs 0.85 m by 1.60 m) with 0.05 m to spare" in turned["text"], turned["text"]
    wide = one(s, [travel_note((["R1"], [3.65, 0.87, 0.10]), (["F"], [3.0, 2.2, 1.0], [1.1, 0.95]))])["side-gate"]
    assert wide["says"] == "no" and "1 of its 2 pieces as they travel does not pass an opening 0.90 m wide and 2.00 m high: not by a straight carry, F needs 1.10 m by 0.95 m and the opening is 0.90 m by 2.00 m, 0.05 m too big" in wide["text"], wide["text"]
    assert wide["waits_on"] == "designer" and wide["short"] == "through the opening wanted and not held"
    unsaid = {"check": "make.travel", "about": ["frame"], "says": "unknown", "waits_on": "designer", "text": "Not every meeting says where it is made. More words.",
              "figures": {"whole": {"box_m": [3.0, 2.5, 2.8]}, "largest_timber": {"box_m": [3.0, 0.3, 0.1], "line": "B"}}}
    open_ = one(s, [unsaid])["side-gate"]  # never judged from the largest timber alone
    assert open_["says"] == "unknown" and open_["waits_on"] == "designer" and "make.travel gives no pieces to pass an opening 0.90 m wide and 2.00 m high: Not every meeting says where it is made" in open_["text"], open_["text"]
    small = one(s, [{**unsaid, "figures": {**unsaid["figures"], "whole": {"box_m": [3.0, 0.5, 0.8]}}}])["side-gate"]
    assert small["says"] == "fine" and "Everything joined, 3.00 m long, 0.80 m by 0.50 m across as laid for a lorry, passes" in small["text"], small["text"]


def test_a_gate_not_passed_lists_only_offers_tried_against_it_with_too_big_and_to_spare():
    import tempfile

    from bower import structure
    s = frame(dict(want("side-gate", "gate", "structure"), opening_m={"width": 0.5, "height": 2.0}))
    s.lines[0] = straight("B", (-2.0, 0.0, 2.2), (2.0, 0.0, 3.0))
    s.feet = []

    def boxed(t, ws, folder):  # a stand-in for the travel check: the piece's two smaller sides grow with how far its ends differ in height
        dz = abs(structure.as_filed(t.lines[0]).path.station_at(0.0).point[2] - structure.as_filed(t.lines[0]).path.station_at(structure.as_filed(t.lines[0]).path.length).point[2])
        note = travel_note((["B"], [4.0, 0.1 + dz, 0.1 + dz], [0.1 + dz, 0.1 + dz]))
        return {w["id"]: wants._gate(t, w, [note]) for w in ws}
    real, wants._quick_readings = wants._quick_readings, boxed
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder = str(Path(tmp) / s.name)
            structure.write(s, folder)
            nudge = lambda dz: f"python -m bower.table nudge {folder} B 0 0 0 {dz}"  # noqa: E731
            offers = {"check": "make.travel", "about": ["frame"], "says": "costs", "text": "Words.", "figures": {},
                      "moves": [{"do": "nudge", "line": "B", "words": f"Move B's start {w}.", "command": nudge(dz)} for w, dz in (("down", -0.2), ("up a little", 0.2), ("up", 0.4))]}
            notes = [travel_note((["B"], [4.0, 0.9, 0.9], [0.9, 0.9])), offers]
            got = next(n for n in wants.check(s, notes, folder)[1] if n["about"][0] == "side-gate")
    finally:
        wants._quick_readings = real
    assert got["says"] == "no" and "B needs 0.90 m by 0.90 m and the opening is 0.50 m by 2.00 m, 0.40 m too big" in got["text"], got["text"]
    assert "Move B's start up: the tightest piece through the opening 0.40 m too big to 0.00 m to spare, held" in got["text"], got["text"]
    assert "0.40 m too big to 0.20 m too big, still does not pass" in got["text"] and "start down" not in got["text"], got["text"]  # only what moves it, and the figure


def test_a_gate_tries_travel_s_meetings_made_on_site_and_says_what_the_pieces_then_need_and_what_it_breaks():
    import tempfile

    from bower import structure
    s = frame(dict(want("gate", "gate", "structure"), opening_m={"width": 0.5, "height": 1.5}), want("little", "made-on-site", "structure", most=0))
    s.lines.append(straight("C", (0.0, 0.0, 3.0), (0.0, 0.0, 1.0), depth_axis=(1.0, 0.0, 0.0)))
    s.meetings = [{"id": "M1", "what": "bolted", "joins": [{"line": "B", "at_m": 2.0}, {"line": "C", "at_m": 0.0}], "made": "shop"}]
    s.feet = []
    order = {"check": "site.order", "about": [], "says": "fine", "text": "Words.", "figures": {"steps": [{"joins_made": [], "shop": ["M1"], "ties": []}]}}
    with tempfile.TemporaryDirectory() as tmp:
        folder = str(Path(tmp) / s.name)
        structure.write(s, folder)
        command = f"python -m bower.table join {folder} M1 B@2 C@0 --what=bolted --made=site"
        site = {"do": "join", "meeting": "M1", "what": "bolted", "made": "site", "piece": ["B", "C"], "cures": "nothing of travel's", "command": command,
                "pieces_after": [{"lines": ["B"], "box_m": [4.0, 0.1, 0.1], "least_section_m": [0.1, 0.1]}, {"lines": ["C"], "box_m": [2.0, 0.1, 0.1], "least_section_m": [0.1, 0.1]}],
                "words": "Make M1 (bolted, B to C) on site: cut in the shop, put together on site."}
        travel = {**travel_note((["B", "C"], [4.0, 2.0, 0.1], [0.1, 2.0])), "moves": []}
        travel["figures"]["site_moves"] = [site]
        got = {n["about"][0]: n for n in wants.check(s, [travel, order], folder)[1]}
        both = got["gate"]
        assert both["says"] == "no" and "not by a straight carry, the piece of 2 timbers (B, C) needs 0.10 m by 2.00 m" in both["text"], both["text"]
        assert [m.get("command") for m in both["moves"]] == [command] and both["moves"][0]["would"] == {"against": "gate", "held": True, "breaks": ["little"]}, both["moves"]
        assert "Make M1 on site: it breaks little (put together on site 0 meetings to 1 meeting, over the 0 meetings allowed); the tightest piece through the opening " in both["text"] and " too big to " in both["text"], both["text"]  # measured again by the travel check itself, on a copy
        assert "held; the pieces it makes then need, carried straight: B 0.10 m by 0.10 m and C 0.10 m by 0.10 m" in both["text"], both["text"]
        assert both["decision"] == {"between": ["gate", "little"], "want": "little"} and "cures" not in both["moves"][0], both  # every move that holds it breaks another want: the designer's choice
        s.wants = s.wants[:1]
        alone = next(n for n in wants.check(s, [travel, order], folder)[1] if n["about"][0] == "gate")
        assert alone["moves"] and "breaks" not in alone["text"] and "decision" not in alone, alone["text"]
    s = frame(want("short", "largest-piece", "structure", most=5.0))  # a piece too long: B and C in one line, 6 m
    s.lines.append(straight("C", (2.0, 0.0, 3.0), (4.0, 0.0, 3.0)))
    s.meetings = [{"id": "M1", "what": "bolted", "joins": [{"line": "B", "at_m": 4.0}, {"line": "C", "at_m": 0.0}], "made": "shop"}]
    s.feet = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = str(Path(tmp) / s.name)
        structure.write(s, folder)
        command = f"python -m bower.table join {folder} M1 B@4 C@0 --what=bolted --made=site"
        site = {"do": "join", "meeting": "M1", "what": "bolted", "made": "site", "command": command, "words": "Make M1 on site.",
                "pieces_after": [{"lines": ["B"], "box_m": [4.0, 0.1, 0.1], "least_section_m": [0.1, 0.1]}, {"lines": ["C"], "box_m": [2.0, 0.1, 0.1], "least_section_m": [0.1, 0.1]}]}
        travel = travel_note((["B", "C"], [6.0, 0.1, 0.1], [0.1, 0.1]))
        travel["figures"]["site_moves"] = [site]
        piece = next(n for n in wants.check(s, [travel], folder)[1] if n["about"][0] == "short")
        assert piece["says"] == "no" and [m.get("command") for m in piece["moves"]] == [command], piece["text"]
        assert "the pieces it makes are then, by the longest side of each one's box: B 4.00 m and C 2.00 m" in piece["text"] and ", held" in piece["text"], piece["text"]


def calendar(stands, replanted=None, not_known=()):
    """gives.calendar's note: months by plant of what stands, of a kind put in new each year, and the plants not known (its months_* rows made from them, as gives.mjs does)."""
    every = {**stands, **(replanted or {})}
    months_in = sorted({m for ms in every.values() for m in ms})
    return {"check": "gives.calendar", "about": sorted(set(every) | set(not_known)), "says": "fine", "text": "Words.",
            "figures": {"months_in_flower": months_in, "months_flower_not_known": list(range(1, 13)) if not_known else [], "months_nothing_in_flower": [] if not_known else [m for m in range(1, 13) if m not in months_in],
                        "flowering_by_plant": stands, "flowering_by_replanted_plant": replanted or {}, "flowering_not_known": list(not_known)},
            "rests_on": [{"id": "cc.taxon.flowering.monthsUK", "value": [3, 4], "status": "book"}]}  # a kind's months it rests on: never read for which plant flowers when


def test_a_want_of_months_in_flower_names_each_month_and_the_plants_in_flower_then():
    assert wants.months_from("Dec-Feb") == [12, 1, 2] == wants.months_from("december, January,feb") == wants.months_from("12,1,2") == wants.months_from("Dec - Feb")
    assert wants.months_from("Mar-May, Jul") == [3, 4, 5, 7]
    try:
        wants.months_from("Decembre")
        raise AssertionError("not a month")
    except ValueError as e:
        assert "'Decembre' is not a month" in str(e), e
    w = dict(want("winter", "in-flower", "structure", "y2"), months=[12, 1, 2])
    s = frame(w)
    s.plants = [{"id": "P.1", "taxon": "cc", "bed": "b"}, {"id": "P.2", "taxon": "ca", "bed": "b"}]
    assert not wants.problems(s), wants.problems(s)
    assert wants.problems(frame(dict(w, months=[13]))) == ["winter: a want of in-flower names the months, 1 to 12 or their names (--months=Dec-Feb)"]
    got = one(s, [calendar({"P.1": [1, 2, 3, 11, 12], "P.2": [3, 4]})])["winter"]
    assert got["says"] == "fine" and got["text"].startswith("winter (in-flower of structure, something in flower in December, January and February by year 2): held. In flower in December (P.1); January (P.1); February (P.1)"), got["text"]
    assert got["figures"]["want"]["months"] == [12, 1, 2]
    spring = one(s, [calendar({"P.1": [11, 12], "P.2": [3, 4]})])["winter"]
    assert spring["says"] == "no" and "In flower in December (P.1); nothing that stands is in flower in January and February" in spring["text"] and spring["waits_on"] == "designer", spring["text"]
    annual = one(s, [calendar({"P.1": [11, 12], "P.2": [3, 4]}, replanted={"P.3": [12, 1]})])["winter"]  # a kind put in new each summer: said beside, never holding a month
    assert annual["says"] == "no" and "In flower in December (P.1; and, put in new each summer, P.3); nothing that stands is in flower in January and February (put in new each summer, P.3 in January, which holds no month by itself)" in annual["text"], annual["text"]
    only = one(s, [calendar({}, replanted={"P.3": [12, 1, 2]})])["winter"]
    assert only["says"] == "no" and "Nothing that stands is in flower in December, January and February (put in new each summer, P.3 in December, January and February, which holds no month by itself)" in only["text"], only["text"]
    maybe = one(s, [calendar({"P.1": [12, 1, 2]}, not_known=["P.2"])])["winter"]
    assert maybe["says"] == "fine"  # what stands flowers in each: a plant not known cannot take it away
    open_ = one(s, [calendar({"P.1": [12, 2]}, not_known=["P.2"])])["winter"]
    assert open_["says"] == "unknown" and open_["waits_on"] == "library" and "not known whether anything that stands is in flower in January: when P.2 flowers is not known" in open_["text"], open_
    old = one(s, [{**calendar({"P.1": [12, 1, 2]}), "figures": {"months_in_flower": [12, 1, 2]}}])["winter"]  # an older calendar with no plant-by-plant fact: never worked out from the kinds
    assert old["says"] == "unknown" and "does not say which plant flowers in which month" in old["text"], old["text"]


def test_a_want_of_little_made_on_site_counts_the_meetings_put_together_there():
    order = {"check": "site.order", "about": [], "says": "fine", "text": "Words.", "figures": {"steps": [
        {"joins_made": [], "shop": ["B1.bound"], "ties": []}, {"joins_made": [{"meeting": "L14"}], "shop": [], "ties": []},
        {"joins_made": [{"meeting": "L12"}, {"meeting": "M24"}], "shop": [], "ties": [{"tie": "TY1"}]}]}}
    s = frame(want("little", "made-on-site", "structure", most=2), want("some", "made-on-site", "structure", most=3))
    got = one(s, [order])
    assert got["little"]["says"] == "no" and "3 meetings are put together on site (L14, L12, M24); 1 tie is fixed there too; made in the shop: B1.bound" in got["little"]["text"], got["little"]["text"]
    assert "what is cast or fixed on site for the feet is not counted" in got["little"]["text"] and got["some"]["says"] == "fine"
    waiting = one(s, [])["little"]
    assert waiting["says"] == "unknown" and waiting["waits_for_check"] == "assembly", waiting


def canopy_note(check, y2, **more):
    return {"check": check, "about": ["PL.1"], "says": "unknown" if check == "plants.canopy" else "fine", "text": "Words never read.",
            "figures": {"place": "PL.1", "points": 200, "grid_m": 0.1, "sit_m": 1.2, "by_phase": {"y2": y2}, **more},
            **({"waits_on": "library", "missing": ["cc.model.sideShoots.lengthM", "cc.model.organs.leafLengthM"]} if check == "plants.canopy" else {})}


def test_canopy_over_a_place_judges_timber_and_leaf_together_says_them_apart_and_a_grown_run_by_the_one_run_rule():
    estimate = canopy_note("plants.canopy", {"timber_share": 0.286, "leaf_share": {"low": 0.239, "high": 0.821}, "any_share": {"low": 0.40, "high": 0.85}})
    s = frame(want("leafy", "canopy", "PL.1", "y2", least=0.6), want("bare", "canopy", "PL.1", "y2", least=0.3), want("dark", "canopy", "PL.1", "y2", least=0.9))
    assert not wants.problems(s) and wants.problems(frame(want("x", "canopy", "PL.1", "y2", least=60)))[0].startswith("x: canopy is a share of the place's area, from 0% to 100%, not 6000%")
    got = one(s, [estimate])
    leafy = got["leafy"]  # the trial's brief 3: "60% of what is over the bench covered", now sayable
    assert leafy["says"] == "unknown" and "the ends, 40% and 85%, fall either side of it" in leafy["text"], leafy["text"]
    assert "timber alone 29%; leaf alone 24% to 82%; timber and leaf together 40% to 85% of its area" in leafy["text"] and "the plant library's guess of how far side shoots and leaves reach" in leafy["text"], leafy["text"]
    assert leafy["waits_on"] == "library" and leafy["missing"] == ["cc.model.sideShoots.lengthM", "cc.model.organs.leafLengthM"], leafy
    assert got["bare"]["says"] == "fine" and got["dark"]["says"] == "no"
    said = "The most one of these adds is 3 to 4 points: PL.1 has 40% to 85% by year 2, leafy wants 60%. Words as the check gives them."
    span = {"do": "string", "command": "python -m bower.table string work/frame S5 B@1 B@3", "words": "String a new span, S5, over PL.1: more.", "would": {"against": "leafy", "before": {"low": 0.40, "high": 0.85}, "after": {"low": 0.43, "high": 0.88}}}
    tried = {**estimate, "moves": [span], "figures": {**estimate["figures"], "wants": {"leafy": {"most_one_gives": {"low": 0.43, "high": 0.88}, "short_words": said}}}}
    text = one(s, [tried])["leafy"]["text"]
    assert text.endswith("becomes 43% to 88%, one end at least 60%, the other not. " + said), text  # the check's own sentence after the moves, as a field, never rebuilt
    assert "Words as the check" not in one(s, [{**estimate, "moves": [span]}])["leafy"]["text"]  # absent: nothing
    grown = canopy_note("grown.canopy", {"timber_share": 0.286, "leaf_share": 0.1, "any_share": 0.35})
    short = one(s, [estimate, grown])["leafy"]
    assert short["says"] == "no" and "not by the one grown run: timber and grown leaf together are over 35% of it, the want is at least 60%" in short["text"], short["text"]
    assert "by the one grown run of this state, what is straight over PL.1 at sitting height: the timber alone 29%; the grown stems and leaves alone 10%; timber and grown leaf together 35% of its area" in short["text"], short["text"]
    assert short["waits_on"] == "designer" and got["dark"]["waits_on"] == "designer", (short, got["dark"])  # a no, even the estimate's top end short of it, is the design's; never the library's
    assert "leaf alone" not in short["text"].replace("stems and leaves alone", ""), short["text"]  # the estimate's leaf and the grown leaf never under one name in one note
    other = canopy_note("grown.canopy", {"timber_share": 0.30, "leaf_share": 0.1, "any_share": 0.35})
    assert "the timber alone 30%" in one(s, [estimate, other])["leafy"]["text"] and "29%" not in one(s, [estimate, other])["leafy"]["text"]  # the run's timber, not the estimate's beside it
    unled = dict(grown, figures={**grown["figures"], "not_led_onto": {"S.2": {"P.4": {"after": "C.4"}}}})
    left = one(s, [estimate, unled])["leafy"]
    assert left["says"] == "unknown" and "could not lead P.4 onto S.2 from C.4" in left["text"] and "timber and leaf together 40% to 85%" in left["text"], left["text"]  # the estimate stands
    hopeful = one(s, [estimate, canopy_note("grown.canopy", {"timber_share": 0.286, "any_share": 0.7})])
    assert hopeful["bare"]["says"] == "unknown" and "suggests it would hold (timber and grown leaf together over 70% of it, the timber alone 29%)" in hopeful["bare"]["text"], hopeful["bare"]["text"]  # a grown leaf is a guess: never held on it alone
    assert hopeful["bare"]["waits_on"] == "library" and left["waits_on"] == "library", (hopeful["bare"], left)  # the run reaching it, or a band either side, waits on the library's figures
    assert one(frame(want("low", "canopy", "PL.1", "y2", least=0.25)), [estimate, canopy_note("grown.canopy", {"timber_share": 0.286, "any_share": 0.7})])["low"]["says"] == "fine"  # the timber alone reaches it


EXTRA = {"gate": {"opening_m": {"width": 0.01, "height": 0.01}}, "in-flower": {"months": [6]}}  # fields a want of a measure needs beyond least and most (an opening, months)


def test_a_grown_figure_judges_nothing_where_the_run_could_not_lead_a_stem_one_rule_for_every_grown_measure():
    unled = {"P.4": {"after": "C.4", "gap_m": 0.31, "joins_within_m": 0.026, "onto": "S.2"}}
    sun = {**SUN, "figures": {**SUN["figures"], "by_phase": {"y2": {"afternoon_shaded_share": 0.18, "hours_midsummer": 10.0}}}}
    shade = {"check": "grown.shade", "about": ["PL.1"], "says": "fine", "measure": True, "text": "Words.",
             "figures": {"place": "PL.1", "afternoon_shaded_share_with_leaves_by_year": {"y2": 0.11}, "afternoon_shaded_share_without_leaves_by_year": {"y2": 0.11}, "not_led_onto": unled}}
    s = frame(want("leaf-shade", "shade", "PL.1", "y2", least=0.6))
    got = one(s, [sun, shade])["leaf-shade"]  # the trial's [96]: a no at 11% from a run that left three spans bare
    assert got["says"] == "unknown" and "not by the one grown run" not in got["text"], got["text"]
    assert "the grown run could not lead P.4 onto S.2 from C.4 (the simulator joins supports only where they touch), so it does not judge this" in got["text"], got["text"]
    assert "The timber alone shades 18%" in got["text"] and got["waits_on"] == "library" and got["short"] == "shade grown, a stem not led on", got
    assert one(s, [sun, {**shade, "figures": {**shade["figures"], "not_led_onto": {}}}])["leaf-shade"]["says"] == "no"  # nothing left out: the grown figure judges
    low = one(frame(want("some", "shade", "PL.1", "y2", least=0.05)), [sun, shade])["some"]
    assert low["says"] == "fine" and "Held even without the stems the grown run could not lead on (P.4 onto S.2 from C.4" in low["text"], low["text"]
    nested = {**shade, "figures": {**shade["figures"], "not_led_onto": {"S.2": {"P.4": {"after": "C.4", "gap_m": 0.12, "words": "Never read."}, "P.5": {"after": "C.1"}}, "S.1": {"P.2": {"after": "C.2"}}}}}
    got = one(s, [sun, nested])["leaf-shade"]  # grown.shade's own shape: by support, then by plant
    assert got["says"] == "unknown" and "could not lead P.4 onto S.2 from C.4, P.5 onto S.2 from C.1 and P.2 onto S.1 from C.2 (" in got["text"], got["text"]
    wall = one(walled(want("screen", "hidden", "WALL", "y2", least=0.6)), [{**hides("PL.1", 0.2, 0.64, 0.41), "figures": {**hides("PL.1", 0.2, 0.64, 0.41)["figures"], "not_led_onto": unled}}])["screen"]
    assert wall["says"] == "unknown" and "could not lead P.4 onto S.2" in wall["text"], wall["text"]  # hidden has no estimate: unknown, saying why
    wants.WHAT["test-grown"], wants.READ["test-grown"] = {"check": "grown.test", "voice": "plants", "of": "structure", "unit": "m"}, \
        lambda s_, w, m: {"lo": 0.0, "hi": 0.0, "words": "grown, nothing", "caveat": "", "at": None, "grown_notes": m}
    try:  # a measure added later, reading a grown run, cannot forget the rule: check() applies it to any reading from a grown note
        new = one(frame(want("new", "test-grown", "structure", least=1.0)), [{"check": "grown.test", "about": [], "says": "fine", "text": "", "figures": {"not_led_onto": unled}}])["new"]
        assert new["says"] == "unknown" and "so it does not judge this" in new["text"], new["text"]
    finally:
        del wants.WHAT["test-grown"], wants.READ["test-grown"]


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print("ok", name)
    print(f"{len(tests)} passed")
