"""Is it doing what it is for? Each want of the structure, held against the figures that measure it.

A want (`s.wants`) says what the design is for, as a figure some measure gives:

    id      its name
    what    which figure (WHAT below)
    of      what it is a figure of: a cable or line, a place, a block, a foot, a bound, or the
            structure (WHAT says which)
    by      the phase (by id) it is wanted by, or null where it is wanted always
    least   the least that will do, or null
    most    the most that will do, or null
    note    words, for whoever reads it
    as      "share" on a want of cover: least and most are shares of the cable's or line's own
            length (1 is to its end), and the covered length is said against that length

A want is judged only from a measure's `figures`, never from its words: the figures every other
check and voice has already given for this state of the folder (the table passes them; this reads
nothing else of theirs). Each answers:

    fine     every value the figures allow is inside what is wanted
    no       every value the figures allow is outside it
    unknown  the figures allow both: a band (slow and fast) either side of it, or a one-sided
             figure on the side that cannot settle it. A floor (the timber alone shades 18% of the
             afternoon; leaves add to it by an amount not known) can say no to a most and never
             fine to a least; a ceiling (the furthest a plant can get) can say no to a least and
             never fine: "not ruled out". Also unknown where the measure has not answered for this
             state, naming the voice to wait for

Each answer is one line: the figure, where it came from, and the measure's own caveat. A want of
something that is not there (no such place, year or figure) is refused in words by `problems`,
which the table can call when the want is put in; `check` says unknown of it, with the same words.

The structure does not yet read wants (the table is to add the kind); until it does, `of_` reads
them from the folder's structure.json where a folder is given, as bower/blocks.py does.

A want that says no or unknown gathers, from the notes it is handed, the offered moves that would move
its figure the right way: those whose move carries `"would": {"<what>": <change if made, for the whole
structure>}` with the want's own `what` as the key, ranked by how far, the best three carried as its
own moves (the same command, so the table numbers each once), with what the first alone, or the first
few together, would bring the figure to (a sum, not tried together). Until an offer carries `would`,
the offers of the checks that feed the figure are gathered unranked, and said to be. A want is never
offered changed.

Answers in the form every check speaks (bower/notes.py): (checks, notes, paint), with no paint.
Each note is `about` the want's id and what it is of, and `at` where that has a place, so a sketch
outlines what a want that says no is of, as it does for any other no.

Pure Python (no bpy).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import notes as N
from . import structure
from .structure import Structure

CHECK = "wants.held"
ASKS = "Is it doing what it is for?"
EPS = 1e-6  # how far past a wanted figure a value may be and still be said to meet it: rounding only

BOUNDS = {"timber-alone": "lower", "trees-at-most": "upper", "structure": None}  # what `moves` and `hums` may be of: a bound, or the structure as it will be (between the two)

# each what: the measure that gives it, the voice that measure is in (None: the table's own), what it is of, its unit, and whether it needs a year
WHAT = {
    "cover": {"check": "plants.cover", "voice": "plants", "of": "cable or line", "unit": "m", "by": True,
              "reads": "how far along it the plants' routes reach by a year, slow and fast growth (by_phase slow_m, fast_m, laid on route)"},
    "sun": {"check": "sun.place", "voice": "sun", "of": "place", "unit": "h",
            "reads": "hours of direct sun at its middle on a clear midsummer day (hours_midsummer, that year's in by_phase)"},
    "shade": {"check": "sun.place", "voice": "sun", "of": "place", "unit": "share",
              "reads": "the share of a midsummer afternoon shaded at its middle, by neighbours and timber (afternoon_shaded_share, that year's in by_phase)"},
    "glue-lines": {"check": "making.count", "voice": None, "of": "structure", "unit": "glue lines",
                   "reads": "glue lines in all its ribs (glue_lines)"},
    "moves": {"check": "standing.living", "voice": "standing", "of": "bound", "unit": "mm", "by": True,
              "reads": "how far it moves at most in the kindest case that stands (lower or upper cases, move_m)"},
    "hums": {"check": "standing.living", "voice": "standing", "of": "bound", "unit": "Hz", "by": True,
             "reads": "its first natural frequency (lower or upper frequency_hz)"},
    "largest-piece": {"check": "make.travel", "voice": None, "of": "structure", "unit": "m",
                      "reads": "the longest side of its largest piece as it travels (pieces box_m)"},
    "clear-height": {"check": "place.clear", "voice": None, "of": "place", "unit": "m",
                     "reads": "the height of the lowest thing over it (clear_m)"},
    "apart": {"check": "site.blocks", "voice": None, "of": "block", "unit": "m",
              "reads": "how near the structure comes to it (nearest apart_m, or 0 where anything enters)"},
    "hold-down": {"check": "standing.feet", "voice": "standing", "of": "foot", "unit": "kN",
                  "reads": "how hard the foot must be held down at most: the worst of its own weight and of a wind (down_kn, negative where it is pulled up; the wind bare a floor, as a sheet a ceiling)"},
    "hidden": {"check": "grown.hides", "voice": "plants", "of": "block", "unit": "share", "by": True,
               "reads": "the share of the neighbour's face hidden from each eye by a year, from one grown run: with leaves in June and in January (a guess), by timber and stems alone (a floor)"},
    "flowerless-months": {"check": "gives.calendar", "voice": "gives", "of": "structure", "unit": "months",
                          "reads": "months of the year with nothing in flower (months_nothing_in_flower)"},
}


# --- reading the wants ---------------------------------------------------------------------

def of_(s: Structure, folder=None) -> list:
    """The structure's wants: its own `wants` where it has them, else those in the folder's structure.json, else none."""
    own = getattr(s, "wants", None)
    if isinstance(own, list):
        return list(own)
    if folder is not None:
        try:
            record = json.loads((Path(folder) / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return list(record.get("wants") or [])
    return []


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _things(s: Structure, kind: str) -> set:
    if kind == "cable or line":
        return {m.id for m in s.lines} | {c.get("id") for c in s.cables if isinstance(c, dict)}
    if kind == "place":
        return {p.get("id") for p in s.places if isinstance(p, dict)}
    if kind == "block":
        from . import blocks
        return {b.get("id") for b in blocks.of(s)}
    if kind == "foot":
        return {f.get("id") for f in s.feet if isinstance(f, dict)}
    if kind == "bound":
        return set(BOUNDS)
    return {"structure", s.name}


def problems(s: Structure, wants: list | None = None) -> list[str]:
    """What is wrong with the structure's wants, each in words: a want of something that is not there, a year that is not one of its phases, a figure no measure gives. Empty where nothing is."""
    wants = of_(s) if wants is None else wants
    out, seen = [], set()
    for k, want in enumerate(wants):
        wid = want.get("id") if isinstance(want, dict) else None
        name = wid if isinstance(wid, str) and wid else f"want {k + 1}"
        out += [f"{name}: {p}" for p in _faults(s, want, seen)]
        if isinstance(wid, str):
            seen.add(wid)
    return out


def _faults(s: Structure, want, seen: set = frozenset()) -> list[str]:
    if not isinstance(want, dict):
        return ["a want is an object: id, what, of, by, least, most, note"]
    out = []
    wid = want.get("id")
    if not isinstance(wid, str) or not wid:
        out.append("it has no id")
    elif wid in seen:
        out.append("another want has the same id")
    what = want.get("what")
    kind = WHAT.get(what)
    if kind is None:
        out.append(f"no measure gives {what!r}: a want is one of {', '.join(WHAT)}")
    else:
        of = want.get("of")
        if of not in _things(s, kind["of"]):
            if kind["of"] == "bound":
                out.append(f"{what} is of a bound: timber-alone, trees-at-most or structure (between the two), not {of!r}")
            elif kind["of"] == "structure":
                out.append(f"{what} is of the structure: give of as \"structure\", not {of!r}")
            else:
                out.append(f"there is no {kind['of']} {of!r} in the structure" + (": a want of cover is of one cable or line, and none is of every cable at once, so give one for each" if what == "cover" else ""))
    years = structure.phase_years(s)
    by = want.get("by")
    if by is not None and by not in years:
        out.append(f"there is no phase {by!r}: the phases are {', '.join(years) or 'none'}")
    elif by is None and kind is not None and kind.get("by"):
        out.append(f"{what} is measured year by year, so it needs a year (by)" + ("" if years else ", and the structure has no phases"))
    least, most = want.get("least"), want.get("most")
    unit = kind["unit"] if kind is not None else ""
    said = lambda v: _fmt(v, "share") if unit == "share" else f"{v:g}"  # noqa: E731 - a share said as a percent
    for word, v in (("least", least), ("most", most)):
        if v is not None and not _num(v):
            out.append(f"its {word} is a number or null, not {v!r}")
    if least is None and most is None:
        out.append("it gives neither a least nor a most, so it asks for nothing")
    elif _num(least) and _num(most) and least > most:
        out.append(f"its least ({said(least)}) is more than its most ({said(most)})")
    if want.get("as") is not None:
        if want.get("as") != "share":
            out.append(f"as is \"share\" or left out, not {want.get('as')!r}")
        elif what != "cover":
            out.append("only a want of cover can be a share (of the cable's or line's own length)")
        elif any(_num(v) and not 0.0 <= v <= 1.0 for v in (least, most)):
            out.append(f"a share of its length is from 0% to 100%, not {', '.join(f'{v * 100:g}%' for v in (least, most) if _num(v) and not 0.0 <= v <= 1.0)}")
    if unit == "share" and what == "hidden" and any(_num(v) and not 0.0 <= v <= 1.0 for v in (least, most)):
        out.append(f"hidden is a share of the neighbour's face, from 0% to 100%, not {', '.join(f'{v * 100:g}%' for v in (least, most) if _num(v) and not 0.0 <= v <= 1.0)}")
    elif unit == "share" and any(_num(v) and not 0.0 <= v <= 1.0 for v in (least, most)):
        out.append(f"{what} is a share of the afternoon, from 0% to 100%, not {', '.join(f'{v * 100:g}%' for v in (least, most) if _num(v) and not 0.0 <= v <= 1.0)}")
    if want.get("note") is not None and not isinstance(want.get("note"), str):
        out.append("its note is words, or left out")
    return out


# --- words ---------------------------------------------------------------------------------

def _fmt(v: float, unit: str) -> str:
    if v is None:
        return "?"
    if math.isinf(v):
        return "no end" if v > 0 else "nothing"
    if unit == "share":
        return f"{v * 100:.0f}%"
    if unit in ("glue lines", "months"):
        return f"{v:.0f} {unit}" if v != 1 else f"1 {unit[:-1]}"
    if unit == "mm":
        return f"{v:.1f} mm"
    if unit == "Hz":
        return f"{v:.1f} Hz"
    if unit == "kN":
        return f"{v:.3f} kN"
    if unit == "h":
        return f"{v:.1f} h"
    return f"{v:.2f} {unit}"


def _wanted(want: dict, unit: str) -> str:
    least, most = want.get("least"), want.get("most")
    if least is not None and most is not None:
        return f"between {_fmt(least, unit)} and {_fmt(most, unit)}"
    return f"at least {_fmt(least, unit)}" if least is not None else f"at most {_fmt(most, unit)}"


def _year(s: Structure, by) -> str:
    if by is None:
        return ""
    p = next((p for p in s.phases if isinstance(p, dict) and p.get("id") == by), {})
    return f" by year {p.get('year')}" + (f" ({p['name']})" if p.get("name") and p.get("name") != f"Year {p.get('year')}" else "")


def _first(text: str) -> str:
    text = str(text or "").strip()
    cut = text.find(". ")
    return (text[:cut] if cut > 0 else text.rstrip("."))


def _judge(lo: float, hi: float, want: dict) -> str:
    least, most = want.get("least"), want.get("most")
    if (least is not None and hi < least - EPS) or (most is not None and lo > most + EPS):
        return "no"
    if (least is None or lo >= least - EPS) and (most is None or hi <= most + EPS):
        return "fine"
    return "unknown"


# --- what each measure's figures say -------------------------------------------------------
# A reading: {"lo", "hi"} the values the figures allow; "words" the figure; "band" (slow, fast) where it is
# one; "caveat"; "at". Or a string: why nothing can be read.

def _guessed(note: dict) -> bool:
    return bool(note.get("guess")) or N.rests_on_a_guess(note)


def _length_and_point(s: Structure, thing: str, along: float | None = None):
    """A line's or cable's length, and the point `along` metres along it (None where not asked or not found)."""
    lines = {m.id: m for m in s.lines}
    try:
        if thing in lines:
            path = structure.as_filed(lines[thing]).path
            if along is None:
                return path.length, None
            return path.length, [round(float(c), 4) for c in path.station_at(min(max(along, 0.0), path.length)).point]
        cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == thing), None)
        if cable is None:
            return None, None
        pts = structure.cable_points(s, cable, 0.05)
        total, at = 0.0, None
        for a, b in zip(pts, pts[1:]):
            step = math.dist(a, b)
            if along is not None and at is None and total + step >= along:
                t = (along - total) / step if step else 0.0
                at = [round(float(p + (q - p) * t), 4) for p, q in zip(a, b)]
            total += step
        if along is not None and at is None and pts:
            at = [round(float(c), 4) for c in pts[-1]]
        return total, at
    except Exception:  # noqa: BLE001 - a thing whose geometry cannot be read has no length to say
        return None, None


def _union(spans: list) -> float:
    total, end = 0.0, -math.inf
    for a, b in sorted(spans):
        if b > end:
            total += b - max(a, end)
            end = b
    return total


def _cover(s, want, mine):
    thing, by = want["of"], want["by"]
    spans = {"slow": [], "fast": []}
    runs, guess, stopped, rests, chosen = [], False, [], [], []
    for n in mine:
        f = n.get("figures") or {}
        route = f.get("route") if isinstance(f.get("route"), list) else []
        start, legs = 0.0, []
        for leg in route:
            if not isinstance(leg, dict) or not _num(leg.get("from_m")) or not _num(leg.get("to_m")):
                continue
            length = abs(leg["to_m"] - leg["from_m"])
            if leg.get("on") == thing:
                legs.append((start, length, leg["from_m"], 1.0 if leg["to_m"] >= leg["from_m"] else -1.0))
            start += length
        if not legs:
            continue
        b = (f.get("by_phase") or {}).get(by)
        if not isinstance(b, dict) or not _num(b.get("slow_m")) or not _num(b.get("fast_m")):
            return f"{n['about'][0] if n.get('about') else 'a plant'}'s route runs along {thing}, but plants.cover gives no figure for it{_year(s, by)}"
        runs.append(n["about"][0] if n.get("about") else "?")
        guess = guess or _guessed(n)
        rests += [r for r in n.get("rests_on") or [] if isinstance(r, dict) and r.get("status") == "guess" and r.get("id")]
        if _num(f.get("stops_at_m")):
            stopped.append(runs[-1])
        stop = f.get("stop") if isinstance(f.get("stop"), dict) else None  # a route stopped partway by choice (plant --stop): said, so a chosen stop is never read as a plant that fails
        if stop and stop.get("on") == thing and _num(stop.get("at_m")):
            short = f", {_fmt(stop['short_m'], 'm')} short of its end" if _num(stop.get("short_m")) and stop["short_m"] > 0.0005 else ""
            chosen.append(f"{runs[-1]}'s route is stopped {_fmt(stop['at_m'], 'm')} along {thing} (plant --stop){short}")
        for end, reach in (("slow", b["slow_m"]), ("fast", b["fast_m"])):
            for c, length, origin, way in legs:
                got = min(max(reach - c, 0.0), length)
                if got > 0:
                    spans[end].append(tuple(sorted((origin, origin + way * got))))
    length, _ = _length_and_point(s, thing)
    long = f" ({_fmt(length, 'm')} long)" if length else ""
    if not runs:
        return {"lo": 0.0, "hi": 0.0, "words": f"no plant's route runs along {thing}{long}, so nothing covers it", "caveat": "", "at": None, "length": length}
    slow, fast = _union(spans["slow"]), _union(spans["fast"])
    reach = max((b for _, b in spans["fast"]), default=0.0)
    _, at = _length_and_point(s, thing, reach)
    got = _fmt(slow, "m") if abs(fast - slow) < 0.0005 else f"{_fmt(slow, 'm')} to {_fmt(fast, 'm')} (slow to fast growth)"
    caveat = "these are the furthest the plants' figures allow: nothing is taken off for shade or for the turns round the support" + (", and they rest on guesses" if guess else "")
    if stopped:
        caveat += f"; by those figures {', '.join(stopped)} {'does' if len(stopped) == 1 else 'do'} not get across the air from {'its bed' if len(stopped) == 1 else 'their beds'}, so {'it stops' if len(stopped) == 1 else 'they stop'} there"
    whose = f"the route of {runs[0]}" if len(runs) == 1 else f"the routes of {', '.join(runs)}"
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == thing), None)
    on = [thing] + ([cable["line"]] if cable and isinstance(cable.get("line"), str) else []) + runs  # what the want rests on: the thing, the line it hangs on, the plants on it
    return {"lo": 0.0, "hi": fast, "band": (slow, fast), "words": f"{_year(s, by).strip() or 'in time'} {whose} {'covers' if len(runs) == 1 else 'cover'} {got} of {thing}{long}", "caveat": caveat, "at": at, "ceiling": True, "length": length,
            "on": on, "rests": rests, **({"stopped": "; ".join(chosen)} if chosen else {})}


def _cover_verdict(s, want: dict, reading: dict, says: str):
    """A cover want's verdict in words that keep what is known: the plants' figures are the most a stem can do (a ceiling),
    so short of the want even at the fastest pace is a plain no, and reaching it is not a promise. None where it does not apply."""
    if reading.get("judged") or not reading.get("ceiling") or not reading.get("band") or want.get("least") is None or want.get("most") is not None:
        return None
    slow, fast = reading["band"]
    least, length, year = want["least"], reading.get("length"), _year(s, want.get("by"))
    if says == "no":
        return f"short even at the fastest pace: {_fmt(fast, 'm')} of {_fmt(least, 'm')}{year}"
    if says == "unknown":
        if slow < least - EPS:
            return None  # the ends fall either side of it: said so as it was
        whole = _num(length) and fast >= length - 0.005
        got = f"to the end of {want['of']}" if whole else f"{_fmt(fast, 'm')} along {want['of']}"
        return f"not known: at the library's pace the stems can get {got}{year} (the most they can do, so not a promise); a growth run settles it"
    return None


GROWN_COVER = "grown.cover"  # the plants' voice's cover from a grown run of this very state (drawings-in-code/table/plants.mjs)
NARROWS = "the plant library's range for a year's growth"  # what would narrow a grown band that straddles a want: its slow and fast ends are the library's


def _grown_cover(s, want: dict, notes: list, estimate) -> dict | None:
    """A cover want judged by the grown run of this state (the plants' grown.cover note for its support, that year's band): held where the low end meets it, a no where the
    high end misses it, else unknown saying the band; with no ends (the stems bound: one run only) unknown on the as-modelled figure alone. None where no such note gives that
    year (no run, a stale run, or a run made before cover was measured): the library's estimate stands."""
    thing, by = want["of"], want.get("by")
    note = next((n for n in notes if isinstance(n, dict) and n.get("check") == GROWN_COVER and (n.get("about") or [None])[0] == thing
                 and isinstance((n.get("figures") or {}).get("by_phase"), dict) and isinstance(n["figures"]["by_phase"].get(by), dict)), None)
    if note is None:
        return None
    f, b = note["figures"], note["figures"]["by_phase"][by]
    length = f.get("length_m") if _num(f.get("length_m")) else (estimate.get("length") if isinstance(estimate, dict) else None)
    share = want.get("as") == "share"
    if share and (not _num(length) or length <= 0):
        return None
    unit = "share" if share else "m"
    scaled = lambda v: (min(v / length, 1.0) if share else float(v)) if _num(v) else None  # noqa: E731 - metres of the support, or a share of its length
    runs = [b.get(k) for k in ("low_m", "as_modelled_m", "high_m") if _num(b.get(k))]  # low and high name the slow and fast RUNS, not the ends: the slow run may cover more
    least_m = b.get("least_m") if _num(b.get("least_m")) else (min(runs) if len(runs) > 1 else None)
    most_m = b.get("most_m") if _num(b.get("most_m")) else (max(runs) if len(runs) > 1 else None)
    lo, mid, hi = scaled(least_m), scaled(b.get("as_modelled_m")), scaled(most_m)
    if mid is None and (lo is None or hi is None):
        return None
    year = _year(s, by)
    rests = [r for r in note.get("rests_on") or [] if isinstance(r, dict)]
    taxa = list(dict.fromkeys(str(r["id"]).split(".model.")[0] for r in rests if r.get("id") and ".model." in str(r["id"])))
    plants = [p for p in (note.get("about") or [])[1:]]
    long = f" ({_fmt(length, 'm')} long)" if _num(length) else ""
    of_len = " of its length" if share else ""
    caveat = ("the grown figure is of this state, from one grown run, and rests on the growth figures' guesses" + (f" ({', '.join(taxa)})" if taxa else "")
              + "; covered means a stretch a stem is held on in the simulator's own record, a stretch two stems share counted once")
    target = _wanted(want, unit) + of_len
    if lo is None or hi is None:  # the stems bound: one run only, no slow and fast ends
        says = "unknown"
        verdict = f"not known: grown, {_fmt(mid, unit)}{of_len}{year} as modelled, from one run with no slow and fast ends (the stems are bound, so the growth models' ends were not grown); the want is {target}"
        lo_v, hi_v, band = mid, mid, None
        words = f"{year.strip()} the grown run of this state covers {_fmt(mid, unit)} of {thing}{long} as modelled"
    else:
        says = _judge(lo, hi, want)
        band = (lo, hi)
        got = (f"{_fmt(lo, unit)} to {_fmt(hi, unit)}{of_len}{year}, the least to the most of the grown runs" + (f" ({_fmt(mid, unit)} as modelled)" if mid is not None else "")
               if hi - lo > 0.0005 else f"{_fmt(lo, unit)}{of_len}{year} in every grown run")
        verdict = {"fine": f"held by the grown run of this state: grown, {got}; the want is {target}",
                   "no": f"not held by the grown run of this state: grown, {got}; the want is {target}"}.get(says) or f"not known: grown, {got}; the want is {target}"
        lo_v, hi_v = lo, hi
        words = (f"{year.strip()} the grown run of this state covers {_fmt(lo, unit)} to {_fmt(hi, unit)} of {thing}{long}" if hi - lo > 0.0005
                 else f"{year.strip()} the grown run of this state covers {_fmt(lo, unit)} of {thing}{long}")
    if says == "unknown":
        verdict += f". What would narrow it: {NARROWS}" + (f" ({', '.join(taxa)})" if taxa else "") + ", not another run"
    on = list(estimate.get("on") or []) if isinstance(estimate, dict) else []
    on = list(dict.fromkeys(on + [thing] + plants))
    return {"lo": lo_v, "hi": hi_v, **({"band": band} if band else {}), "judged": (says, verdict), "words": words, "caveat": caveat, "at": estimate.get("at") if isinstance(estimate, dict) else None,
            "length": length, "on": on, "rests": [r for r in rests if r.get("status") == "guess"], "grown": True, "rests_on": rests, "unit": unit}


def _as_share(want: dict, reading):
    """A reading of cover in metres as shares of the cable's or line's own length, with both said; words where its length is not known."""
    if isinstance(reading, str):
        return reading
    length = reading.get("length")
    if not _num(length) or length <= 0:
        return f"the length of {want['of']} cannot be read, so how much of it is covered cannot be said as a share"
    share = lambda v: v if math.isinf(v) else min(v / length, 1.0)  # noqa: E731 - a route may run on past the end it is measured to
    out = {**reading, "lo": share(reading["lo"]), "hi": share(reading["hi"])}
    if reading.get("band"):
        out["band"] = tuple(share(x) for x in reading["band"])
        got = _fmt(out["band"][0], "share") if abs(out["band"][1] - out["band"][0]) < 0.005 else f"{_fmt(out['band'][0], 'share')} to {_fmt(out['band'][1], 'share')}"
    else:
        got = _fmt(out["hi"], "share")
    out["words"] = f"{reading['words']}: {got} of its length"
    return out


def _gone_by(s: Structure, by) -> list:
    """The lines not there in phase `by` (taken away, or not yet put up): a measure of every line drawn is not of that year."""
    if by is None or not s.line_phases:
        return []
    try:
        return [m.id for m in s.lines if not structure.present(s, m.id, by)]
    except (KeyError, TypeError):
        return []


def _sun(s, want, mine, shade: bool):
    thing, by = want["of"], want.get("by")
    note = next((n for n in mine if (n.get("about") or [None])[0] == thing), None)
    if note is None:
        return f"sun.place said nothing of {thing}"
    top = note.get("figures") or {}
    f = top
    years = (top.get("by_phase") or {}) if isinstance(top.get("by_phase"), dict) else {}
    if by is not None and isinstance(years.get(by), dict):
        f = years[by]  # that year's, with the timber there that year
    else:
        gone = _gone_by(s, by)
        if gone:
            return f"sun.place gives no figure for that year, and counts every line drawn, while {', '.join(gone)} {'is' if len(gone) == 1 else 'are'} not there{_year(s, by)}; wait for the sun voice to answer for the years"
    at = (list(top["at"][:2]) + [top.get("sit_m") or 0.0]) if isinstance(top.get("at"), list) and len(top["at"]) >= 2 else note.get("at")
    neighbours = top.get("blocks_counted") or []
    off = ((f"the neighbour {neighbours[0]} is counted" if len(neighbours) == 1 else f"the neighbours {', '.join(map(str, neighbours))} are counted") + " and nothing else off the structure is"
           if neighbours else "nothing off the structure is counted")
    if shade:
        v = f.get("afternoon_shaded_share")
        if not _num(v):
            return f"sun.place could not read how much of a midsummer afternoon is shaded at {thing}: {_first(note.get('text'))}"
        by_blocks, by_timber = f.get("afternoon_shaded_by_blocks"), f.get("afternoon_shaded_by_timber")
        if neighbours and _num(by_blocks) and by_blocks > 0:
            words = (f"the neighbours and the timber shade {_fmt(v, 'share')} of a midsummer afternoon (noon to six by the sun) at {thing}: "
                     f"the neighbours {_fmt(by_blocks, 'share')}, the timber {_fmt(by_timber, 'share') if _num(by_timber) else 'the rest'} more")
        else:
            words = f"the timber alone shades {_fmt(v, 'share')} of a midsummer afternoon (noon to six by the sun) at {thing}"
        return {"lo": float(v), "hi": 1.0, "words": words, "caveat": f"what leaves add is not known, and {off}, so this is a floor", "at": at, "floor": True}
    v = f.get("hours_midsummer", f.get("midsummer_h"))
    if not _num(v):
        return f"sun.place gives no hours of sun at {thing}: {_first(note.get('text'))}"
    return {"lo": 0.0, "hi": float(v), "words": f"{thing} gets {_fmt(v, 'h')} of direct sun on a clear midsummer day, with {'the neighbours and ' if neighbours else ''}the timber in the way",
            "caveat": f"leaves are not counted and {off}, so this is the most it gets", "at": at, "ceiling": True}


def _glue(s, want, mine):
    note = mine[0]
    f = note.get("figures") or {}
    if not _num(f.get("glue_lines")):
        return f"making.count gives no count of glue lines: {_first(note.get('text'))}"
    v = float(f["glue_lines"])
    straight = f" ({_fmt(f['glue_lines_straight'], 'glue lines')} if they were straight)" if _num(f.get("glue_lines_straight")) else ""
    left = [x for x in f.get("not_counted") or []]
    if left:
        return {"lo": v, "hi": math.inf, "words": f"the ribs counted take {_fmt(v, 'glue lines')}{straight}", "caveat": f"{', '.join(map(str, left))} {'is' if len(left) == 1 else 'are'} not counted, so this is a floor", "at": None, "floor": True}
    return {"lo": v, "hi": v, "words": f"its ribs take {_fmt(v, 'glue lines')}{straight}", "caveat": "", "at": None}


def _living(s, want, mine, hums: bool):
    by, bound = want["by"], want["of"]
    note = next((n for n in mine if n.get("phase") == by), None)
    if note is None:
        return f"standing.living said nothing of{_year(s, by)}"
    f = note.get("figures") or {}
    sides = {"lower": f.get("lower"), "upper": f.get("upper") if isinstance(f.get("upper"), dict) else None}
    no_trees = sides["upper"] is None
    if no_trees:
        sides["upper"] = sides["lower"]  # no stem counts by then: the trees add nothing, and the two bounds are one
    want_sides = ["lower", "upper"] if BOUNDS[bound] is None else [BOUNDS[bound]]
    values = {}
    for side in want_sides:
        got = sides[side] if isinstance(sides[side], dict) else {}
        if hums:
            v = got.get("frequency_hz")
            if not _num(v):
                return f"standing.living gives no frequency{' for the trees at their most' if side == 'upper' else ' with timber alone'}{_year(s, by)}"
            values[side] = float(v)
        else:
            standing = [c["move_m"] for c in got.get("cases") or [] if isinstance(c, dict) and c.get("stands") and _num(c.get("move_m"))]
            values[side] = min(standing) * 1000.0 if standing else math.inf
    name = {"lower": "with timber alone", "upper": "with the trees at their most"}
    hope = "" if no_trees or "upper" not in values else "; the trees at their most is if every stem reaches its thickness and every join carries, which nothing says they will"
    trees = "; no stem counts as structure by then, so the trees add nothing" if no_trees else ""
    if hums:
        lo, hi = min(values.values()), max(values.values())
        words = "; ".join(f"{_fmt(v, 'Hz')} {name[k]}" for k, v in values.items())
        band = (lo, hi) if len(values) > 1 and hi - lo > EPS else None
        return {"lo": lo, "hi": hi, "band": band, "words": f"{_year(s, by).strip()} its first frequency is {words}", "caveat": "from lumped masses, as the standing voice models it" + trees + hope, "at": note.get("at")}
    lo = min(values.values())
    if math.isinf(lo):
        return {"lo": math.inf, "hi": math.inf, "words": f"{_year(s, by).strip()} it falls in every case {' and '.join(name[k] for k in values)}", "caveat": "", "at": note.get("at")}
    words = "; ".join(f"{_fmt(v, 'mm')} {name[k]}" if not math.isinf(v) else f"it falls {name[k]}" for k, v in values.items())
    return {"lo": lo, "hi": math.inf, "words": f"{_year(s, by).strip()} it moves at least {words}", "floor": True, "at": note.get("at"),
            "caveat": "the kindest case that stands, under its own weight and the sideways share alone: no wind, snow or people, so a floor under the real figure" + trees + hope}


def _piece_words(lines: list) -> str:
    """A piece by its timbers: "T2" alone, else "the piece of 16 timbers (T2, T3, ...)", every timber named."""
    lines = [str(x) for x in lines or []]
    return lines[0] if len(lines) == 1 else f"the piece of {len(lines)} timbers ({', '.join(lines)})"


def _travel(s, want, mine):
    whole, least_end, pieces, biggest, unmade = 0.0, 0.0, True, None, []
    for n in mine:
        f = n.get("figures") or {}
        if isinstance(f.get("pieces"), list) and f["pieces"]:
            got = [p for p in f["pieces"] if isinstance(p, dict)]
            top = max(got, key=lambda p: max(p.get("box_m") or [0.0]))
            longest = max(top.get("box_m") or [0.0])
            if biggest is None or longest > max(biggest.get("box_m") or [0.0]):
                biggest = top
            whole, least_end = max(whole, longest), max(least_end, longest)
            unmade += [str(x) for x in f.get("unmade") or [] if str(x) not in unmade]
        else:
            pieces = False
            w = max((f.get("whole") or {}).get("box_m") or [0.0])
            t = max((f.get("largest_timber") or {}).get("box_m") or [0.0])
            if not w or not t:
                return f"make.travel gives no size of what travels: {_first(n.get('text'))}"
            whole, least_end = max(whole, w), max(least_end, t)
    if pieces:
        lines = list((biggest or {}).get("lines") or [])
        named = f", {_piece_words(lines)}," if lines else ""
        caveat = "make.travel's reading as stated, with every stated meeting kept shut, not opened for the road"
        if unmade:
            caveat += f"; {', '.join(unmade)} {'does' if len(unmade) == 1 else 'do'} not say where {'it is' if len(unmade) == 1 else 'they are'} made, and {'is' if len(unmade) == 1 else 'are'} taken as made in the shop"
        return {"lo": whole, "hi": whole, "words": f"as stated, its largest piece{named} is {_fmt(whole, 'm')} along its longest side", "caveat": caveat, "at": None, "lines": lines}
    return {"lo": least_end, "hi": whole, "band": (least_end, whole), "at": None,
            "words": f"its largest piece as it travels is between {_fmt(least_end, 'm')} (its largest timber) and {_fmt(whole, 'm')} (the whole) along its longest side",
            "caveat": "nothing says how all its timbers are held to each other"}


def _by_phase(s: Structure, notes: list, by) -> dict | None:
    """Of notes about one thing, some for the year each starts at: the one that holds `by` (the latest starting at or before it), or the only one."""
    if len(notes) <= 1 or by is None:
        return notes[0] if len(notes) == 1 else None
    years = structure.phase_years(s)
    held = [n for n in notes if n.get("phase") in years and years[n["phase"]] <= years.get(by, -1)]
    return max(held, key=lambda n: years[n["phase"]]) if held else None


def _clear(s, want, mine):
    thing = want["of"]
    note = _by_phase(s, [n for n in mine if (n.get("about") or [None])[0] == thing], want.get("by"))
    if note is None:
        return f"place.clear said nothing of {thing}" + ("" if want.get("by") is None else _year(s, want["by"]))
    f = note.get("figures") or {}
    if "clear_m" not in f:
        return f"place.clear gives no clear height over {thing}: {_first(note.get('text'))}"
    if f["clear_m"] is None:
        return {"lo": math.inf, "hi": math.inf, "words": f"nothing of the structure is over {thing}", "caveat": "", "at": note.get("at")}
    enters = f" ({len(f.get('enters') or [])} {'thing comes' if len(f.get('enters') or []) == 1 else 'things come'} into it)" if f.get("enters") else ""
    return {"lo": float(f["clear_m"]), "hi": float(f["clear_m"]), "words": f"the lowest thing over {thing} is {_fmt(f['clear_m'], 'm')} up ({f.get('clear_under')}){enters}", "caveat": "", "at": note.get("at")}


def _apart(s, want, mine):
    thing = want["of"]
    note = _by_phase(s, [n for n in mine if (n.get("figures") or {}).get("block") == thing or (n.get("about") or [None])[0] == thing], want.get("by"))
    if note is None:
        return f"site.blocks said nothing of {thing}"
    f = note.get("figures") or {}
    if f.get("enters"):
        e = f["enters"][0]
        return {"lo": 0.0, "hi": 0.0, "words": f"{e.get('what')} comes {_fmt(e.get('into_m'), 'm')} into {thing}", "caveat": "", "at": e.get("at")}
    near = f.get("nearest") or {}
    if not _num(near.get("apart_m")):
        return f"site.blocks gives no distance from {thing}: {_first(note.get('text'))}"
    return {"lo": float(near["apart_m"]), "hi": float(near["apart_m"]), "words": f"the structure comes {_fmt(near['apart_m'], 'm')} from {thing} at its nearest ({near.get('what')})", "caveat": "", "at": near.get("at")}


def _feet(s, want, mine):
    thing, by = want["of"], want.get("by")
    note = next((n for n in mine if (n.get("about") or [None])[0] == thing), None)
    if note is None:
        return f"standing.feet said nothing of {thing}"
    years = structure.phase_years(s)
    cases = {k: v for k, v in (note.get("figures") or {}).items() if isinstance(v, dict) and _num(v.get("down_kn")) and k not in FEET_SUMMARY}  # each case; the foot's summary of the worst is not a case of its own
    if by is not None:
        starts = {k: k.split(".", 1)[0] for k in cases}
        held = [years[p] for p in starts.values() if p in years and years[p] <= years[by]]
        cases = {k: v for k, v in cases.items() if held and years.get(starts[k]) == max(held)}
    if not cases:
        return f"standing.feet gives no figure for {thing}" + _year(s, by)
    # down_kn is the push down the foot gives, negative where it must hold the structure down: the pull to hold is its opposite
    def pull(c):
        return max(-float(c["down_kn"]), 0.0)
    wind = {b: {k: c for k, c in cases.items() if k.split(".", 1)[-1] == f"wind {w}"} for b, w in WIND_CASES.items()}
    own = {k: c for k, c in cases.items() if not any(k in w for w in wind.values())}
    k_own = max(own, key=lambda k: pull(own[k]), default=None)
    own_v = pull(own[k_own]) if k_own else 0.0
    when = f"{_year(s, by).strip()} " if by else ""

    def said(v, k, c):
        if not v:
            return "never pulled up"
        case = f"own weight and wind {WIND_CASES.get(next((b for b, w in wind.items() if k in w), ''), '')} from the {c.get('up_from')}" if any(k in w for w in wind.values()) else f"own weight ({k})"
        return f"held down by {_fmt(v, 'kN')} under {case}"
    if not wind["bare"] and not wind["sheet"]:
        words = f"{thing} must be {said(own_v, k_own, own.get(k_own) or {})}" if own_v > 0 else f"{thing} is never pulled up under its own weight"
        return {"lo": own_v, "hi": math.inf, "words": f"{when}{words}", "caveat": "no wind, snow or people, so a floor", "at": note.get("at"), "floor": True}
    ends = []
    for b in ("bare", "sheet"):  # each bound with its own weight: the worse of the two
        k_w = max(wind[b], key=lambda k: pull(wind[b][k]), default=None)
        if k_w is not None and pull(wind[b][k_w]) > own_v:
            ends.append((pull(wind[b][k_w]), k_w, wind[b][k_w]))
        else:
            ends.append((own_v, k_own, (own.get(k_own) or {}) if k_own else {}))
    if not wind["sheet"]:
        return f"standing.feet gives {thing}'s pull in a wind bare but not as a sheet{_year(s, by)}, so there is no ceiling to hold it against"
    (lo, k_lo, c_lo), (hi, k_hi, c_hi) = ends if wind["bare"] else ((own_v, k_own, own.get(k_own) or {}), ends[1])
    if abs(hi - lo) < EPS and k_lo == k_hi:
        words = f"{thing} must be {said(lo, k_lo, c_lo)}"
    else:
        words = f"{thing} must be {said(lo, k_lo, c_lo)} (bare timber, a floor) up to {said(hi, k_hi, c_hi)} (as a solid sheet, a ceiling)"
    return {"lo": lo, "hi": hi, "band": (lo, hi), "words": f"{when}{words}", "caveat": "a steady wind (standing.wind), no snow or people; in leaf it is between the two", "at": note.get("at")}


FEET_SUMMARY = ("hold_down",)  # standing.feet's own summary of a foot's worst case ({"down_kn", "by"}), beside the cases: read as a case, it was said as "own weight (hold_down)"
WIND_CASES = {"bare": "bare", "sheet": "as a sheet"}  # the wind's cases standing.feet carries for each foot, by the words ending their keys (standing's WIND_BOUND_WORDS)


def _calendar(s, want, mine):
    if len(mine) > 1:
        return "gives.calendar speaks of more than one planting, and the want is of the structure"
    note = mine[0]
    f = note.get("figures") or {}
    unknown = f.get("months_flower_not_known")
    if unknown:
        return f"gives.calendar does not know whether anything is in flower in {_month_names(unknown)}"
    if f.get("not_known"):  # an older answer: plants whose flowering is not known
        return f"gives.calendar does not know when {', '.join(map(str, f['not_known']))} flowers"
    months = f.get("months_nothing_in_flower")
    if not isinstance(months, list):
        return f"gives.calendar gives no months: {_first(note.get('text'))}"
    v = float(len(months))
    return {"lo": v, "hi": v, "words": f"nothing is in flower in {_fmt(v, 'months')} of the year" + (f" ({_month_names(months)})" if months else ""), "caveat": "the flowering months as the plant library gives them", "at": None}


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _month_names(months: list) -> str:
    names = [MONTHS[m - 1] for m in months if isinstance(m, int) and 1 <= m <= 12]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else "some months"


# --- offered moves that would bring a figure back ------------------------------------------

TRIED = ()  # the figures measured again here with an offer made on a copy (filled in below, once trials are whole)
OFFERED = 3  # how many offered moves a want carries as its own, best first
FEEDS = {"glue-lines": ("making.",), "moves": ("standing.",), "hums": ("standing.",), "largest-piece": ("make.", "making."), "hold-down": ("standing.",),
         "cover": ("plants.", "living."), "sun": ("sun.",), "shade": ("sun.",), "clear-height": ("place.",), "apart": ("site.",), "flowerless-months": ("gives.",)}  # the checks whose offers feed each figure, by the start of their ids


def _way(want: dict, reading: dict) -> int:
    """Which way the figure must go: -1 down, +1 up, 0 where neither is asked."""
    least, most = want.get("least"), want.get("most")
    if most is not None and (least is None or reading["hi"] > most + EPS):
        return -1
    if least is not None:
        return 1
    return 0


def _short(move: dict, about: list) -> str:
    """An offered move in a few words: its own words up to the first bracket, colon or comma, and the thing it is of where they do not name it."""
    words = str(move.get("words") or move.get("do") or "a move").strip()
    cut = min([k for k in (words.find(" ("), words.find(":"), words.find(",")) if k > 0] or [len(words)])
    short = words[:cut].strip().rstrip(".")
    if short[1:2].islower():  # a word, lowered; an id ("B4c at 120x100 mm") kept as it is written
        short = short[:1].lower() + short[1:]
    thing = move.get("line") or move.get("thing") or move.get("plant") or (about[0] if about else None)
    return short if not thing or str(thing) in short else f"{thing}: {short}"


def _change(v: float, unit: str) -> str:
    counted = unit in ("glue lines", "months")
    word = ("fewer" if counted else "less") if v < 0 else "more"
    return f"{_fmt(abs(v), unit)} {word}"


def offered(want: dict, reading, notes: list, s: Structure | None = None, folder=None) -> tuple[str, list]:
    """The offered moves that would move a want's figure the right way, as words and as moves to carry (each a copy of the offer, its command unchanged).
    Where the figure can be measured again here (TRIED) and the folder is given, each offer is tried against it (`_tried`): only those that move it are said.
    Else ranked by how far, where offers carry `would`; else the feeding checks' offers, unranked; else words saying nothing offered moves it."""
    if isinstance(reading, str) or not isinstance(want, dict):
        return "", []
    if want.get("what") in TRIED and s is not None and folder is not None and _way(want, reading):
        return _tried(want, reading, notes, s, folder)
    what, kind = want["what"], WHAT[want["what"]]
    unit, way = kind["unit"], _way(want, reading)
    scale = 1.0
    if want.get("as") == "share" and _num(reading.get("length")) and reading["length"] > 0:  # a change in metres, said and summed as a share of the length
        unit, scale = "share", 1.0 / reading["length"]
    if not way:
        return "", []
    own = set(reading.get("on") or [])  # where a reading names what it rests on, only offers about those are its own; else (a figure of the whole) every feeding check's
    ranked, plain, seen, against = [], [], set(), 0
    for n in notes:
        if not isinstance(n, dict) or n.get("check") == CHECK:
            continue
        for move in n.get("moves") or []:
            if not isinstance(move, dict) or move.get("do") == "want" or " want " in str(move.get("command") or ""):
                continue
            subject = {str(x) for x in (n.get("about") or [])[:1]} | {str(move.get(x)) for x in ("line", "thing", "cable") if move.get(x)}  # what the note or move is of: its first about
            if own and not own & subject:
                continue
            key = move.get("command") or move.get("words")
            said = (move.get("words"), tuple(sorted(subject)))  # the same words of the same thing are said once, whichever note offers them
            if not key or key in seen or (move.get("words") and said in seen):
                continue
            seen.add(key)
            seen.add(said)
            would = move.get("would") if isinstance(move.get("would"), dict) else {}
            v = would.get(what)
            if _num(v):
                v = v * scale
                seen.add(key)
                if v * way > EPS:
                    ranked.append((abs(v), v, move, n))
                else:
                    against += 1
            elif any(str(n.get("check", "")).startswith(f) for f in FEEDS.get(what, ())):
                plain.append((move, n))
    ranked.sort(key=lambda r: -r[0])
    down = "bring it down" if way < 0 else "bring it up"
    if ranked:
        best = ranked[:OFFERED]
        listed = "; ".join(f"{_short(m, n.get('about') or [])} ({_change(v, unit)})" for _, v, m, n in best)
        text = f"Offered moves that would {down}, most first: {listed}."
        start = reading["lo"] if way < 0 else reading["hi"]
        limit = want.get("most") if way < 0 else want.get("least")
        if _num(start) and limit is not None:
            total, k = start, 0
            for _, v, _, _ in best:
                total, k = total + v, k + 1
                if (total - limit) * way >= -EPS:
                    break
            got = (total - limit) * way >= -EPS
            about = "about " if reading.get("floor") or reading.get("ceiling") or reading.get("band") else ""
            side = "under" if way < 0 else "over"
            first = best[0][2].get("line") or best[0][2].get("thing") or ((best[0][3].get("about") or [None])[0])
            if k == 1 and got:
                text += f" The first{f' ({first})' if first else ''} alone would bring it to {about}{_fmt(total, unit)}, {side} the {_fmt(limit, unit)} wanted."
            elif got:
                text += f" The first {k} together would bring it to about {_fmt(total, unit)}, {side} the {_fmt(limit, unit)} wanted, if what each does adds up: not tried together, so try them."
            else:
                text += f" All {k} together would bring it only to about {_fmt(total, unit)}, if what each does adds up (not tried together): short of the {_fmt(limit, unit)} wanted."
        carried = [{**{x: y for x, y in m.items() if x not in ("n", "copy_of", "copies")}, "from_check": n.get("check")} for _, _, m, n in best]
        bare = sum(not isinstance(m.get("command"), str) for m in carried)
        if bare:
            text += f" {'None of them has' if bare == len(carried) else f'{bare} of them ' + ('has' if bare == 1 else 'have')} a command yet: words only, until the table can make {'them' if bare != 1 else 'it'}."
        return text, carried
    if plain:
        best = plain[:OFFERED]
        listed = "; ".join(_short(m, n.get("about") or []) for m, n in best)
        text = f"Offered moves of the checks that feed it, not ranked, since none says what it would do to {what}: {listed}."
        return text, [{**{x: y for x, y in m.items() if x not in ("n", "copy_of", "copies")}, "from_check": n.get("check")} for m, n in best]
    if own:
        text = f"No offered move is about {want['of']} or what is on it ({', '.join(x for x in reading['on'] if x != want['of'])})."
        rests = reading.get("rests") or []
        if rests:
            by_kind = {}
            for r in rests:
                kind_of, cut, figure = str(r["id"]).partition(".model.")
                kind_of = kind_of if cut else ""
                said = f"{figure or r['id']} {_fmt(r['value'], str(r.get('unit') or ''))}" if _num(r.get("value")) else (figure or r["id"])
                if said not in by_kind.setdefault(kind_of, []):
                    by_kind[kind_of].append(said)
            text += " It rests on these guessed figures, as the plants' notes give them: " + "; ".join(f"{k}: {', '.join(v)}" if k else ", ".join(v) for k, v in by_kind.items()) + "."
        elif "guesses" in str(reading.get("caveat") or ""):
            text += f" It rests on guesses, and {WHAT[what]['check']} names no figure: ask the plants' voice note for which."
        return text, []
    if against:
        said = "the one offered move that says what it would do to {w} moves it" if against == 1 else f"the {against} offered moves that say what they would do to {{w}} all move it"
        return f"Nothing offered would {down}: {said.format(w=what)} the wrong way.", []
    return f"Nothing offered would {down}.", []


# --- what one grown run says: a floor that may settle it, a guess that may only say no -----------

GROWN_SHADE = "grown.shade"
GUESS_WORDS = "a scenario on provisional assumptions, so not shown"


def _by_guess(want: dict, floors: list, guesses: list) -> tuple[str, str]:
    """The rule for one grown run: (says, verdict). `floors` and `guesses` are (who, value): a floor reaching what is wanted is fine; a floor past a most is no;
    a guess falling short is no, "not by the one grown run", naming who fell short; a guess reaching it is unknown, never fine."""
    least, most = want.get("least"), want.get("most")
    past = [w for w, v in floors if most is not None and v > most + EPS]
    if past:
        return "no", f"not held, even by the floor ({', '.join(past)})"
    if floors and most is None and all(v >= least - EPS for _, v in floors):
        return "fine", "held: the floor alone reaches it"
    if not guesses:
        return "unknown", "not known: only the floor is known, and it does not settle it"
    short = [w for w, v in guesses if (least is not None and v < least - EPS) or (most is not None and v > most + EPS)]
    if short:
        return "no", f"not by the one grown run: {', '.join(short)} {'falls' if len(short) == 1 else 'fall'} {'short' if least is not None and most is None else 'outside it'}"
    return "unknown", f"the one grown run suggests it would hold; {GUESS_WORDS}"


def _grown_unknown(notes: list, check: str, thing: str) -> str | None:
    """The plants' own words where they give no figures for a thing (no run, or a stale one): their note's text, how to grow it included."""
    said = next((n for n in notes if n.get("check") == check and n.get("says") == "unknown" and not n.get("figures") and (thing in (n.get("about") or []) or not n.get("about"))), None)
    return str(said.get("text") or "").strip().rstrip(".") if said else None


def _hidden(s, want, mine):
    thing, by = want["of"], want["by"]
    rows = [n for n in mine if isinstance(n.get("figures"), dict) and (n["figures"].get("block") == thing)]
    if not rows:
        said = _grown_unknown(mine, "grown.hides", thing)
        return f"the plants' voice says: {said}" if said else f"grown.hides said nothing of {thing}"
    floors, guesses, words = [], [], []
    for n in rows:
        f = n["figures"]
        eye = f.get("from") or ((n.get("about") or [None, "?"]) + [None])[1]
        floor = (f.get("hidden_share_by_year") or {}).get(by)
        leaves = (f.get("hidden_with_leaves_by_year") or {}).get(by)
        if not _num(floor) and not isinstance(leaves, dict):
            continue
        said = []
        if isinstance(leaves, dict):
            for season, month in (("midsummer", "June"), ("midwinter", "January")):
                if _num(leaves.get(season)):
                    guesses.append((f"from {eye} in {month}", float(leaves[season])))
                    said.append(f"{_fmt(leaves[season], 'share')} in {month}")
        if _num(floor):
            floors.append((f"from {eye}", float(floor)))
            said.append(f"at least {_fmt(floor, 'share')} by timber and stems alone")
        words.append(f"from {eye}: {', '.join(said)}")
    if not words:
        return f"grown.hides gives no figure for {thing}{_year(s, by)}"
    says, verdict = _by_guess(want, floors, guesses)
    lo = min((v for _, v in floors), default=0.0)
    return {"lo": lo, "hi": 1.0, "judged": (says, verdict), "at": None, "guess_low": min((v for _, v in guesses), default=None),
            "words": f"{_year(s, by).strip()} {thing} is hidden {'; '.join(words)}",
            "caveat": "with leaves is a guess from one grown run (each leaf a disc of the library's size); timber and stems alone are a floor"}


def _with_leaves(s, want: dict, reading, notes: list):
    """Shade of a place by a year, where the plants' grown.shade gives that year's figure with leaves: judged by the one-grown-run rule beside the timber-alone floor, both said."""
    if isinstance(reading, str) or want.get("by") is None:
        return reading
    note = next((n for n in notes if n.get("check") == GROWN_SHADE and isinstance(n.get("figures"), dict) and n["figures"].get("place") == want["of"]), None)
    f = note["figures"] if note else {}
    guess = (f.get("afternoon_shaded_share_with_leaves_by_year") or {}).get(want["by"])
    if not _num(guess):
        return reading
    bare = (f.get("afternoon_shaded_share_without_leaves_by_year") or {}).get(want["by"])
    says, verdict = _by_guess(want, [("the timber alone", reading["lo"])], [("with the grown leaves", float(guess))])
    more = f"; with the grown leaves {_fmt(guess, 'share')} by the one grown run" + (f" ({_fmt(bare, 'share')} without them)" if _num(bare) else "")
    return {**reading, "judged": (says, verdict), "words": reading["words"] + more,
            "caveat": reading["caveat"] + "; with leaves is a guess from one grown run (each leaf a disc of the library's size)"}


READ = {"cover": _cover, "sun": lambda s, w, m: _sun(s, w, m, False), "shade": lambda s, w, m: _sun(s, w, m, True), "glue-lines": _glue,
        "moves": lambda s, w, m: _living(s, w, m, False), "hums": lambda s, w, m: _living(s, w, m, True), "largest-piece": _travel,
        "clear-height": _clear, "apart": _apart, "hold-down": _feet, "flowerless-months": _calendar, "hidden": _hidden}


def _waiting(kind: dict, notes: list) -> str:
    """Why a measure has given nothing: the voice to wait for, in its own first words, or that the measure has not answered."""
    voice = kind["voice"]
    if voice:
        said = next((n for n in notes if n.get("check") == f"voice.{voice}"), None)
        if said is not None:
            return f"waiting for the {voice} voice: {_first(said.get('text'))}"
        return f"the {voice} voice has given no {kind['check']} for this state of the folder: wait for it, or look again"
    return f"{kind['check']} has given nothing for this state of the folder"


# --- the kind of trouble, and who it waits on ---------------------------------------------

MEASURE_WORDS = {"cover": "cover", "sun": "sun", "shade": "shade", "glue-lines": "few glue lines", "moves": "little movement",
                 "hums": "a safe frequency", "largest-piece": "pieces that travel", "clear-height": "headroom", "apart": "room from neighbours",
                 "hold-down": "feet held down", "hidden": "a neighbour hidden", "flowerless-months": "something in flower"}  # what a want asks for, in plain words
WAITERS = ("designer", "growth", "library", "maker", "engineer", "site")


def short_of(want: dict, says: str, waits: str | None) -> str | None:
    """The kind of trouble a want's note is, in at most eight plain words, no ids and no figures; None where nothing is open."""
    if says not in ("no", "unknown"):
        return None
    words = MEASURE_WORDS.get(want.get("what"), str(want.get("what") or "it"))
    if says == "no":
        return f"{words} wanted and not held"
    if waits == "growth":
        return f"{words} not shown without a growth run" if len(words.split()) <= 2 else f"{words} waits on a growth run"  # the plants' voice's own words for cover
    return f"{words} wanted, not known yet" if waits != "library" else f"{words} wanted, no library figure"


def waits_on(want: dict, says: str, mine: list, waiting: str | None) -> str | None:
    """Who a want's open note waits on, from what it rests on: the notes of the measure about its thing (their own waits_on, the most of them), else
    a growth run where the figures wait for one, the plant library where they rest on its guesses, the designer where it is not held."""
    if says not in ("no", "unknown"):
        return None
    kind = WHAT.get(want.get("what"), {})
    plants = kind.get("voice") == "plants" or str(kind.get("check", "")).startswith(("plants.", "grown."))
    near = [n for n in mine if want.get("of") in (n.get("about") or [])] or (mine if want.get("of") == "structure" else [])
    votes = [n.get("waits_on") for n in near if n.get("waits_on") in WAITERS and (plants or n.get("waits_on") != "library")]
    if votes:
        return max(WAITERS, key=votes.count)
    said = " ".join([waiting or ""] + [str(n.get("text") or "") for n in near])
    if plants and ("growth run" in said or "grown run" in said or str(kind.get("check", "")).startswith("grown.")):
        return "growth"
    if says == "no":
        return "designer"  # not held: the design must change to hold it
    if plants and any(r.get("status") == "guess" for n in near for r in n.get("rests_on") or [] if isinstance(r, dict)):
        return "library"  # the plant library's guessed figures; a structural measure's guesses (a wood's weight) are not the plant library's
    return "engineer" if kind.get("voice") == "standing" else None


# --- the check -----------------------------------------------------------------------------

def check(s: Structure, notes: list, folder=None) -> tuple[list, list, dict]:
    """Each want held against the figures in `notes` (every other check's and voice's notes for this state): the check run, its notes, no paint."""
    wants = of_(s, folder)
    if not wants:
        return [], [], {}
    counts = {word: 0 for word in N.SAYS}
    out, seen = [], set()
    for k, want in enumerate(wants):
        wid = want.get("id") if isinstance(want, dict) and isinstance(want.get("id"), str) and want.get("id") else f"want {k + 1}"
        faults = _faults(s, want, seen)
        seen.add(wid)
        if faults:
            note = N.note(CHECK, [wid], "unknown", f"{wid} cannot be judged: {'; '.join(faults)}.") | {"short": "a want that cannot be judged", "waits_on": "designer"}
            out.append(note)
            counts["unknown"] += 1
            continue
        kind = WHAT[want["what"]]
        about = [wid, want["of"]]
        mine = [n for n in notes if isinstance(n, dict) and n.get("check") == kind["check"]]
        reading = READ[want["what"]](s, want, mine) if mine else _waiting(kind, notes)
        unit = kind["unit"]
        grown = _grown_cover(s, want, notes, reading) if want["what"] == "cover" else None  # a grown run of this very state settles what the library's pace cannot
        if grown is not None:
            reading, unit = grown, grown["unit"]
        elif want.get("as") == "share":  # cover as a share of its own length
            reading, unit = _as_share(want, reading), "share"
        if want["what"] == "shade":
            reading = _with_leaves(s, want, reading, notes)
        head = f"{wid} ({want['what']} of {want['of']}, {_wanted(want, unit)}{' of its length' if want.get('as') == 'share' else ''}{_year(s, want.get('by'))})"
        carried = []
        if isinstance(reading, str):
            says, text, figures, at = "unknown", f"{head}: not known, {reading}.", {}, None
        else:
            says = _judge(reading["lo"], reading["hi"], want)
            verdict = {"fine": "held", "no": "not held"}.get(says)
            if reading.get("judged"):  # judged by the one-grown-run rule: its own word and verdict
                says, verdict = reading["judged"]
            cover_words = _cover_verdict(s, want, reading, says) if want["what"] == "cover" and want.get("as") != "share" else None
            if cover_words:  # where no growth run is made: what the library's pace does tell, never fine from a ceiling
                verdict = cover_words
            if verdict is None:
                band = reading.get("band")
                edges = [x for x in (want.get("least"), want.get("most")) if x is not None]
                if band and any(band[0] + EPS < x < band[1] - EPS or (reading.get("ceiling") and band[0] < x - EPS <= band[1]) for x in edges):
                    verdict = f"not known: the ends, {_fmt(band[0], unit)} and {_fmt(band[1], unit)}, fall either side of it"
                else:
                    verdict = "not ruled out, and not shown"
            caveat = f"; {reading['caveat']}" if reading.get("caveat") else ""
            if reading.get("stopped") and says != "fine":  # not held where a plant on it is stopped by choice: said why, the verdict as it is
                caveat = f"; {reading['stopped']}" + caveat
            text = f"{head}: {verdict}. {reading['words'][0].upper()}{reading['words'][1:]}{caveat} ({kind['check']})."
            figures = {"want": {k2: want.get(k2) for k2 in ("what", "of", "by", "least", "most", "as") if k2 != "as" or want.get("as") is not None}, "from": kind["check"],
                       "low": None if math.isinf(reading["lo"]) else round(reading["lo"], 6), "high": None if math.isinf(reading["hi"]) else round(reading["hi"], 6)}
            if reading.get("band"):
                figures["band"] = [round(x, 6) for x in reading["band"]]
            if verdict not in ("held", "not held"):
                figures["verdict"] = verdict  # its own words, for a line too short for the whole text (the page's want line)
            if reading.get("guess_low") is not None:
                figures["guess_low"] = round(reading["guess_low"], 6)
            if want.get("as") == "share" and _num(reading.get("length")):
                figures["length_m"] = round(reading["length"], 4)
            at = reading.get("at")
            if says in ("no", "unknown"):
                said, carried = offered(want, reading, notes, s, folder)
                text += f" {said}" if said else ""
        note = N.note(CHECK, about, says, text, figures, phase=want.get("by"), moves=carried)
        grown_here = isinstance(reading, dict) and reading.get("grown")
        who = waits_on(want, says, mine, reading if isinstance(reading, str) else None)
        if grown_here:  # judged by a grown run: never waits on a growth run; a no is the designer's; a band either side waits on the library's range for a year's growth
            note["rests_on"] = reading["rests_on"]
            who = {"no": "designer", "unknown": "library"}.get(says)
        if who:
            note["waits_on"] = who
        if grown_here and says == "unknown":
            guessed = [str(r["id"]) for r in reading.get("rests") or [] if r.get("id")]
            if guessed:  # what would narrow it, listed with the plant library's other figures to find
                note["missing"] = guessed
            note["short"] = "cover wanted, grown band either side of it" if reading.get("band") else "cover wanted, one grown figure only"
        elif short_of(want, says, who):
            note["short"] = short_of(want, says, who)
        if at is not None:
            note["at"] = at
        if isinstance(want.get("note"), str) and want["note"]:
            note["more"] = [want["note"]]
        out.append(note)
        counts[says] += 1
    out.sort(key=lambda n: N.PRESSING.index(n["says"]))
    more = ["A want is judged only from a measure's figures, never from its words. Where the figures allow values on both sides of what is wanted (a band, or a floor or ceiling on the side that cannot settle it), it says unknown, never fine.",
            "\"figures\": low and high are the values the figures allow (null where there is no end), band the slow and fast ends where there are two."]
    return [{"id": CHECK, "asks": ASKS, "book": None, "wants": counts, "more": more}], out, {}
