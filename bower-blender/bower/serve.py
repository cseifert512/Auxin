"""The table, for a person: one working folder served to a page in the browser on this machine.

    python -m bower.serve <working folder> [--port=5311]

It prints the page's address, with a token in it (http://127.0.0.1:5311/?t=<token>). The page
shows what stops the design and what is offered, and makes the table's own moves: take an offer,
try one, take the last change back, look again, or make a move typed as the table takes it.

    GET  /                 the page: bower/live.html where it is there, else a plain page of this module's own.
                           Open (it holds nothing of the design). The page's script tag must read
                           <script nonce="__NONCE__">: the server writes a fresh nonce there on each answer, and
                           its Content-Security-Policy runs no other script (no inline onclick either). The page
                           puts text from the design in with textContent, never as HTML
    GET  /state?t=[&since=]   what the table has said of the folder as it stands (bower.live/1), from the notes
                           already written: no check is ever run to answer it. 304 where nothing changed since
                           `since` (the version, or the state id, it last had), so a page can ask every two
                           seconds, and a move an agent makes from the shell in the same folder shows here too.
                           Its "model" is null: "model_state" says which state the model is of, "model_ready"
                           whether it is made yet
    GET  /model?t=         the model as bower.model/1, of the state as it stands ({"state", "model", "plants", "handles", "along"}: plants as the structure names them; handles where
                           bower/handles.py is there, else left out); made once
                           a state, in a thread of its own, so /state never waits for it; fetch it when
                           model_state changes. Beside them "taken": every id the structure uses, for naming a new one
    GET  /stems?t=&phase=  one phase of the grown run's stems (bonds/stems.json beside bonds.json), "stale" where it was grown from another state; read only on asking
    GET  /taxa?t=          the kinds the plant library holds ({"taxa": [{"id", "words"}], "answer"}), as the table's taxa move gives them; asked once
    POST /take {"n"}       take an offer, as `take <folder> <n>` does
    POST /try {"n"} | {"move": "<a move>"} | {"try": <id>, "cure": <k>}   try one on a copy, in a thread (bower/trying.py); the folder is not touched.
                           {"try", "cure"}: the try on the card again with the cure it numbered k after it (each of the cure's moves
                           guarded as a typed move is). Answers at once with "trying" (its id), "what" (all it tries, in words) and "ghost" (what the moves would change); /state's
                           "trying" then says each check as it answers, quickest first. A newer try stops the one before it
    POST /try/cancel {"id"}   stop a try: its thread stops before its next check, its voices are stopped, its copy removed
    POST /take {"trying": <id>}   make the tried move in this folder, once where timbers meet, room and the maker's have said
    POST /ghost {"move"}   the bodies of the timbers a move would change, made on a copy with no checks and no voices,
                           to draw while the real try runs; same guard, parser and refusals as /try; never busy
    POST /back             take the last change back
    POST /look             run the checks again
    POST /move {"move": "nudge B1 0 0 0.05 0"}   a table move, its folder left out: this folder's, always

Each POST goes through the table's own functions and its own parser. A move (and its look), a look
and a try's checks are each made as a process of its own (`python -m bower.serve --child`,
`python -m bower.trying`), one at a time in the order a person asked for them; a newer move or a
left try stops a try's process at once. Only what answers in about a second is worked out in this
process (the model, the ghost, the handles), so a drag never waits behind a move. While
MOVES_MOST moves are being made or waiting, one more is refused, busy. A move is a table move and nothing else:
it is never handed to a shell, it is always made in this one folder, and `start`, `new`, `freeze`
and anything that names a path are refused.

Why a token and an Origin. The server listens on 127.0.0.1 only, but any page open in the same
browser can send a request to 127.0.0.1. Without a check, a page from anywhere could take moves
in this design. So every POST must carry the token printed at start (it is in the page's address,
which only the person who started the server has), and an Origin header that is this server's own
(a browser always sends one with a page's POST, and another site's page cannot pretend to be
this one). Either missing or wrong: 403, said in words. /state and /model need the token too: the
design is its owner's. Every request, GET or POST, must be addressed to 127.0.0.1:<port> or
localhost:<port> (its Host header), so a page that points a name of its own at 127.0.0.1 (DNS
rebinding) gets nothing. A POST's body is at most 64 KB (413). Every answer says nosniff, may not
be framed (another page must not lay this one under its own and have a click land on take), and
sends no referrer (the token is in the address).

Standard library only (http.server, threads); the model, where bower/model.py is there, uses numpy.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import secrets
import shlex
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import structure
from . import notes as N
from . import table as T
from . import trying as Y
from . import voices

SCHEMA = "bower.live/1"
PORT = 5311
JOURNAL_SHOWN = 20  # the last moves said in /state
BODY_MOST = 64 * 1024  # the longest body a POST may carry
REFUSED_MOVES = ("start", "new", "freeze", "back")  # never taken as a typed move: back has its own POST
PAGE = Path(__file__).with_name("live.html")


class Refused(Exception):
    """A request the server will not do, said in words, with its HTTP status."""

    def __init__(self, status: int, words: str):
        super().__init__(words)
        self.status = status


def _quiet(run):
    """Run a table function as the command line would, and give back (what it gave back, what it printed)."""
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        result = run()
    return result, printed.getvalue().rstrip("\n")


def move_args(folder, text: str) -> list:
    """The words of a typed move for this folder, as the table's parser takes them: the move's name, this folder, the rest.
    Refused, in words, for anything that is not one table move made here: start, new, freeze, back, a path, or shell signs."""
    if not isinstance(text, str) or not text.strip():
        raise Refused(400, "a move is the table's own words, as `nudge B1 0 0 0.05 0`: the folder left out")
    try:
        words = shlex.split(text, posix=True)
    except ValueError as error:
        raise Refused(400, f"the move cannot be read ({error}): {text}") from None
    if words[:3] == ["python", "-m", "bower.table"] or words[0] in ("python", "py", "python3"):
        raise Refused(400, "give the move alone, as `nudge B1 0 0 0.05 0`: the table and the folder are this server's own")
    signs = sorted({c for w in words for c in w if c in T.SHELL_SIGNS})
    if signs:
        raise Refused(400, f"the move has {' '.join(signs)} in it, which a shell would do more with: a move here is one table move, never handed to a shell")
    name = words[0]
    if name in REFUSED_MOVES:
        raise Refused(400, f"{name!r} is not taken here: " + ("back has its own button (POST /back)" if name == "back" else "it makes or names another folder, and this server works in one folder only"))
    if name not in T.MOVES:
        raise Refused(400, f"{name!r} is not a move that changes the folder: the moves taken are {', '.join(sorted(m for m in T.MOVES if m not in REFUSED_MOVES))}")
    pathlike = [w for w in words[1:] if "/" in w or "\\" in w or ".." in w or (len(w) > 1 and w[1] == ":" and w[0].isalpha())]
    if pathlike:
        raise Refused(400, f"a move here never names a path, and {', '.join(pathlike)} looks like one: the folder is this server's own, {folder}")
    command = " ".join(["python", "-m", "bower.table", name, shlex.quote(str(folder))] + [shlex.quote(w) for w in words[1:]])
    try:
        return T._command_args(folder, command)
    except T.TableError as error:
        raise Refused(400, str(error)) from None


COMMAND_SIGN = "python -m bower.table "


def offer_words(words: str, commands=()) -> str:
    """An offer's words without its command (the command stays in "commands", for a person who wants it): each of the offer's own commands taken out where the words hold it,
    whatever stands before it; else cut at the last command left; what is left tidied of a dangling colon. No folder path goes through in the words."""
    text = str(words or "")
    for c in sorted((str(c) for c in commands or () if c), key=len, reverse=True):
        text = text.replace(c, " ")
    while COMMAND_SIGN in text:  # a command the offer does not list (or listed otherwise): everything from it on is the command
        text = text[:text.rfind(COMMAND_SIGN)]
    return " ".join(text.split()).rstrip(" :;,-")


ALSO_OFFERED = "Also offered, where nothing is open"  # as `look --stops` heads them; never counted as open


def typed_move(command) -> str | None:
    """A table command as a person types it at the page: the move's name and the rest, "python -m bower.table" and the folder left out ("string B1 --diameter=<mm>"). A blank (<mm>) stays bare."""
    try:
        words = shlex.split(str(command or ""), posix=True)
    except ValueError:
        return None
    if words[:3] == ["python", "-m", "bower.table"]:
        words = words[3:4] + words[5:]
    if not words:
        return None
    return " ".join(w if not any(c.isspace() or c in "'\"" for c in w) else shlex.quote(w) for w in words)


def _rows(items: list, key: str | None = None) -> list:
    """A group's notes as rows, folded as `look --stops` folds them (table._row_of: one check, one kind, one short name is one row): each row with its count, the first thing each note is
    about, the figures the book lacks (the fabricator's), the ranges its notes differ in ("7 to 62 degrees off square"), and "each": every note of a folded row, to open to. A cost accepted is
    a row of its own (one unaccept each)."""
    fold = getattr(T, "_row_of", None)
    if fold is None or key == "accepted":
        return _rows_alone(items)
    rows = []
    for r in fold(items):
        group = r if isinstance(r, list) else [r]
        x = group[0]
        lacks = list(dict.fromkeys(f for y in group for f in y.get("missing") or [])) if key == "maker" else []
        row = {"short": x.get("short"), "count": len(group), "check": x["check"], "kind": x.get("kind"), "word": x["says"], "text": T._first_sentence(x["text"]),
               "about": sorted(dict.fromkeys(next(iter(y["about"]), "?") for y in group), key=T._natural) if len(group) > 1 else list(x["about"]),
               "offers": list(dict.fromkeys(n for y in group for n in y["n"])), **({"lacks": lacks} if lacks else {})}
        accept = [y["accept"] for y in group if y.get("accept")]
        if accept:
            row["accept"] = sorted(accept)  # the cost numbers accept takes, every one of the row
            row["accept_words"] = T._spans(row["accept"]) if hasattr(T, "_spans") else ", ".join(str(a) for a in row["accept"])  # as `look --stops` says them: "accept 1 to 22"
        blanks = list(dict.fromkeys(typed_move(c) for y in group for c in y.get("blanks") or () if typed_move(c)))
        if blanks:
            row["blanks"] = blanks  # each move with its blank (<mm>), as typed at the page: the figure only the designer can give, then the move is made
        decided = [T._decision_words(y["decision"]) for y in group if isinstance(y.get("decision"), dict)] if hasattr(T, "_decision_words") else []
        if decided:
            row["decision"] = list(dict.fromkeys(decided))  # the two things asked for and the two figures, in the table's own words
        if len(group) > 1:
            ranges = T._range_words(group) if hasattr(T, "_range_words") else ""
            if ranges:
                row["ranges"] = ranges
            row["each"] = [{"about": list(y["about"]), "word": y["says"], "text": Y.unnamed(T._first_sentence(y["text"]), y["about"]), "offers": list(y["n"])} for y in group]  # its names said once, at its head
        rows.append(row)
    return rows


def also_rows(items: list) -> list:
    """The offers where nothing is open as `look --stops` folds them: one row a thing (the first it is about), its moves by number and why once ("T1.c1: 3 moves, numbered 30 to 32");
    a thing with one move is its own row as before. "moves_said" is the fold's lead, in the table's words; the page opens the row to each move."""
    by_thing: dict = {}
    for x in items:
        by_thing.setdefault(next(iter(x.get("about") or []), ""), []).append(x)
    rows = []
    for thing, theirs in by_thing.items():
        x, ns = theirs[0], list(dict.fromkeys(n for y in theirs for n in y.get("n") or ()))
        row = {"short": None, "count": len(theirs), "check": x.get("check"), "kind": x.get("kind"), "word": x.get("says"), "text": x.get("text", ""), "about": list(x.get("about") or []), "offers": ns}
        if len(ns) > 1:
            row["moves_said"] = f"{thing or 'the structure'}: {len(ns)} moves, numbered " + (T._spans(sorted(ns)) if hasattr(T, "_spans") else ", ".join(str(n) for n in sorted(ns)))
        rows.append(row)
    return rows


def _rows_alone(items: list) -> list:
    """Rows folded by check and short name alone (a table with no _row_of), each yes its own row."""
    rows = []
    for x in items:
        same = next((r for r in rows if x.get("short") and not x.get("k") and r["short"] == x["short"] and r["check"] == x["check"]), None)
        if same is not None:
            same["count"] += 1
            same["about"] += [a for a in x["about"][:1] if a not in same["about"]]
            same["offers"] += [n for n in x["n"] if n not in same["offers"]]
            if x.get("accept"):
                same.setdefault("accept", []).append(x["accept"])  # the cost numbers accept takes, every one of the row
            continue
        rows.append({"short": x.get("short"), "count": 1, "about": list(x["about"]), "check": x["check"], "word": x["says"], "text": T._first_sentence(x["text"]), "offers": list(x["n"]),
                     **({"accept": [x["accept"]]} if x.get("accept") else {}), **({"k": x["k"], "by": x.get("by"), "why": x.get("why")} if x.get("k") else {})})
        if x.get("k"):
            rows[-1]["short"] = None  # each yes its own row, with who and why: one unaccept each
    return rows


PAGE_TITLES: dict = {}  # a group's heading where the page must say it otherwise than the table (table.STOPS): none now, the page says what `look --stops` says
DESIGNER_GROUPS = ("designer", "designer_cures_pending", "designer_decision", "designer_blank", "designer_no_move")


def group_order(groups: dict) -> list:
    """The groups in the order `look --stops` says them (table.stops_words): the designer's own first, then what waits on others with the most notes first, then the costs and those accepted."""
    order = [key for key, _ in T.STOPS]
    rest = sorted((k for k in order if k not in DESIGNER_GROUPS + ("costs", "accepted") and groups.get(k)), key=lambda k: (-len(groups[k]), order.index(k)))
    return [k for k in DESIGNER_GROUPS if k in order] + rest + ["costs", "accepted"]


def library_lines(items: list) -> list:
    """The plant library's group as `look --stops` says it: each figure the library lacks once, with how many notes wait on it."""
    counted: dict = {}
    alone: dict = {}
    for x in items:
        for figure in x.get("missing") or []:
            counted[figure] = counted.get(figure, 0) + 1
            alone.setdefault(figure, x)
    def one(x):  # a figure only one note waits on, as that note, as look --stops says it
        about = list(x.get("about") or [])
        return f"[{x.get('says')}] " + (", ".join(about[:3]) + ": " if about else "") + T._first_sentence(x.get("text", ""))
    return [f"{figure}: {k} notes wait on it" if k > 1 else one(alone[figure]) for figure, k in counted.items()]
PENDING_TAILS = {True: "they will show here with nothing to press", False: "Look again works them out"}  # after the heading of the notes whose ways out are not looked for yet: being looked for apart, or not


def group_title(key: str, words: str) -> str:
    """A group's heading for the page: its own words where PAGE_TITLES has them, else the table's, any bracket that names a command taken out."""
    if key in PAGE_TITLES:
        return PAGE_TITLES[key]
    words = " ".join(part for part in str(words).split(" (") if "python -m" not in part) if "python -m" in str(words) else str(words)
    return words[:1].upper() + words[1:]


def _sentences(text: str) -> list:
    return [x.strip() for x in re.split(r"(?<=[.?!])\s+(?=[A-Z(])", str(text or "")) if x.strip()]


def bench_of(answer: dict, pieces: list) -> list | None:
    """The order a lift's timbers are laid on the bench, from the assembly check's note of that shop piece (figures "bench", as assembly.bench_order gives it): one row a timber, in order,
    with what it is laid onto, its laps, whether it comes up from below, and the check's own sentences about it (its notches facing opposite ways); None where the answer has none."""
    group = set(pieces)
    for n in (answer or {}).get("notes") or []:
        fig = n.get("figures") if isinstance(n.get("figures"), dict) else {}
        shops = [fig] + [x for x in ((fig.get("laps") or {}).get("shop") or []) if isinstance(x, dict)]  # the shop pieces, kept on the order's note (figures "laps" "shop") or on a note of their own
        fig = next((x for x in shops if isinstance(x.get("bench"), dict) and x["bench"].get("order") and set(x.get("pieces") or []) == group), None)
        if fig is None:
            continue
        bench = fig["bench"]
        said = [x for line in [n.get("text")] + [m for m in n.get("more") or [] if isinstance(m, str)] for x in _sentences(line)]
        steps = {st.get("piece"): st for st in bench.get("steps") or [] if isinstance(st, dict)}
        out = []
        for k, piece in enumerate(bench["order"]):
            st = steps.get(piece) or {}
            about = []
            for i, x in enumerate(said):  # the check's own words about this timber: its notches facing opposite ways, and what that means in the order found
                if x.startswith(f"{piece}'s notches for "):
                    about.append(x)
                    if i + 1 < len(said) and said[i + 1].startswith(("In this order it", "In the order found it")):
                        about.append(said[i + 1])
                elif x.startswith(f"{piece} comes up into "):
                    about.append(x)
            out.append({"n": k + 1, "piece": str(piece), "onto": [str(x) for x in st.get("with") or []], "laps": [str(x) for x in st.get("laps") or []],
                        "from_below": bool(st.get("from_below")), "down": [str(x) for x in bench["order"][:k + 1]], "said": " ".join(about)})
        return out
    return None


def no_commands(text: str) -> str:
    """Words for the page with every sentence that carries a shell command taken out ("To take the yes back: python -m bower.table unaccept <folder> 53."): the page never shows one, nor
    the folder; what it says is done there by its own buttons. A sentence that only introduces a command goes whole with it (trying.page_words)."""
    return " ".join(x for x in _sentences(Y.page_words(text)) if "python -m " not in x)


def touched_of(entries: list) -> set:
    """What moves changed, from their journal entries' own fields: the ids under "lines" and "things", the lines a meeting joins (its "was" and "now"), and "thing", "line" and "cable";
    the same of each step of a move made of several."""
    out: set = set()
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        for key in ("lines", "things"):
            for k, v in (e.get(key) or {}).items() if isinstance(e.get(key), dict) else []:
                out.add(str(k))
                for side in ("was", "now"):
                    joins = (v.get(side) or {}).get("joins") if isinstance(v, dict) and isinstance(v.get(side), dict) else None
                    out |= {str(j["line"]) for j in joins or [] if isinstance(j, dict) and j.get("line")}
        out |= {str(e[k]) for k in ("thing", "line", "cable") if isinstance(e.get(k), str) and e.get(k)}
        out |= touched_of(e.get("steps") if isinstance(e.get("steps"), list) else [])
    return out


GROWN_COVER = "grown.cover"  # the plants' check's cover from a grown run of this very state, one note a support


def unled_of(notes: list) -> list:
    """The stems the grown run could not lead from one support onto the next, one row a support: {"support", "plants", "said"}. The fact is the note's field (figures
    "not_led_onto": {plant: {after, gap_m, joins_within_m}}, as drawings-in-code/table/plants.mjs gives it); "said" is the plants' own words about it: the entry's "words" where the
    check gives them, else each sentence of the note that names that plant onto that support. Never a figure of the page's: a grown 0 there is not a reading of the design."""
    out = []
    for n in notes or []:
        f = n.get("figures") if isinstance(n, dict) and isinstance(n.get("figures"), dict) else {}
        unled = f.get("not_led_onto")
        if n.get("check") != GROWN_COVER or not isinstance(unled, dict) or not unled:
            continue
        support = str(f.get("support") or (n.get("about") or [""])[0])
        sentences = [x for line in [n.get("text")] + [m for m in n.get("more") or [] if isinstance(m, str)] for x in _sentences(line)]
        said = []
        for plant, v in unled.items():
            own = v.get("words") if isinstance(v, dict) and isinstance(v.get("words"), str) else None
            said += [own] if own else [x for x in sentences if f"{plant} onto {support}" in x and x not in said]
        out.append({"support": support, "plants": [str(p) for p in unled], "said": said})
    return out


def grown_of(notes: list, s) -> list:
    """What the grown run of this design says of each support, for the view's grown layer, from the plants check's own note of it (grown.cover, one a support): {"support",
    "length_m", "plants", "points" (down the support, to 0.01 m), "phases": [{"phase", "year", "as_modelled_m", "low_m", "high_m"}] in year order (only the run's own phases),
    "falls": the note's figures "falls" (each {"run", "plant", "from_phase", "phase", "from_m", "to_m", "why", "words"}: "words" the plants check's own sentence, said instead of the
    "why" codes), "said": its figures "simulator_said" (each {"plant", "run", "kind", "years": [first, last], "words", "in_text"}: what the simulator said of a plant there;
    in_text false where the note's text does not hold it, so the page is the only place it is read), "unled": unled_of's row, or None}. Metres covered, never where along."""
    from . import sketch

    out = []
    for n in notes or []:
        f = n.get("figures") if isinstance(n, dict) and isinstance(n.get("figures"), dict) else {}
        if n.get("check") != GROWN_COVER or not isinstance(f.get("by_phase"), dict) or not f.get("support"):
            continue
        support, length = str(f["support"]), f.get("length_m")
        try:
            points = [[round(float(v), 2) for v in p] for p in sketch._along(s, support, 0.0, float(length) if isinstance(length, (int, float)) else 1e6)]
        except Exception:  # noqa: BLE001 - a support the design no longer holds is drawn as nothing
            points = []
        phases = sorted(({"phase": str(pid), "year": v.get("year"), **{k: v.get(k) for k in ("as_modelled_m", "low_m", "high_m")}} for pid, v in f["by_phase"].items() if isinstance(v, dict)),
                        key=lambda x: x["year"] if isinstance(x["year"], (int, float)) else 1e9)
        out.append({"support": support, "length_m": length, "plants": [str(p) for p in f.get("plants") or []], "points": points, "phases": phases,
                    "falls": [x for x in f.get("falls") or [] if isinstance(x, dict)], "said": [x for x in f.get("simulator_said") or [] if isinstance(x, dict) and isinstance(x.get("words"), str)],
                    "unled": next(iter(unled_of([n])), None)})
    return out


def stems_path(folder) -> Path:
    """Where the grown run of a folder keeps its stems: drawings-in-code/scenes/<the structure's name>/bonds/stems.json, beside its bonds.json (as table/grow.mjs bondsOut names it)."""
    try:
        name = json.loads((Path(folder) / structure.STRUCTURE_FILE).read_text(encoding="utf-8")).get("name") or Path(folder).name
    except (OSError, ValueError):
        name = Path(folder).name
    return Path(__file__).resolve().parents[2] / "drawings-in-code" / "scenes" / Path(str(name)).name / "bonds" / "stems.json"


NO_STEMS = "No grown stems for this design: a growth run has not been made, or was made before stems were kept. Nothing grown is drawn."
STALE_STEMS = "This growth run is of the design as it stood before your last changes: grow again to see it as it is now."


def stems_answer(path: Path, phase: str | None, now: str) -> dict:
    """GET /stems: one phase of the grown run's stems file, as the file gives it, with its "of", "run", "not_drawn" and "what"; "stale" where its "of" is not the folder's state now;
    "phases" (the ids the run has). Where there is no file, {"ok": False, "missing": True, "answer"}; where the phase is not one of the run's, refused in words."""
    try:
        whole = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"ok": False, "missing": True, "answer": NO_STEMS}
    except (OSError, ValueError) as error:
        return {"ok": False, "answer": f"the grown stems could not be read: {type(error).__name__}"}
    entries = [p for p in whole.get("phases") or [] if isinstance(p, dict)]
    ids = [str(p.get("phase")) for p in entries]
    entry = next((p for p in entries if str(p.get("phase")) == str(phase)), None) if phase else (entries[-1] if entries else None)
    head = {"of": whole.get("of"), "run": whole.get("run"), "not_drawn": [str(x) for x in whole.get("not_drawn") or []], "what": whole.get("what"), "phases": ids,
            "stale": whole.get("of") != now}
    if entry is None:
        return {"ok": False, **head, "answer": f"the growth run has no phase {phase}: it has {', '.join(ids) or 'none'}"}
    return {"ok": True, **head, "phase": entry, **({"says": STALE_STEMS} if head["stale"] else {})}


def _kill(process) -> None:
    if process.poll() is None:
        with contextlib.suppress(OSError):
            process.kill()


MOVES_MOST = 3  # moves being made or waiting at once: one more is refused, busy
STATE_MOVES = ("/take", "/move", "/back")  # the moves that change the design itself (an accept changes what is kept beside it)


def move_label(path: str, body: dict) -> str:
    """A move in the person's own words, for "Not made: ...": the typed move, the offer's number, back, the cost."""
    if path == "/move":
        return f"\"{str(body.get('move') or '').strip()[:120]}\""
    if path == "/take":
        return "the tried move" if "trying" in body else f"offer {body.get('n')}"
    if path == "/accept":
        return f"accepting cost {', '.join(str(x) for x in (body.get('n') if isinstance(body.get('n'), list) else [body.get('n')]))}"
    if path == "/unaccept":
        return f"opening accepted cost {body.get('k')} again"
    return "taking the last change back" if path == "/back" else path


def _short_why(text: str) -> str:
    """A refusal in short: its first sentence, at most 160 letters."""
    first = T._first_sentence(str(text or "")).strip() or "it was not made"
    return first if len(first) <= 160 else first[:157].rstrip() + "..."


def child_answer(spec: dict) -> dict:
    """A move or a look, made in this process as the server once made them in its own: {"words": the answer as the page shows it, "now": its tail as fields}. Run by `--child`."""
    folder, path, keep = spec["folder"], spec["path"], bool(spec.get("keep"))
    if path == "/take-tried":
        words, now = Y.make_tried(folder, spec["what"], "hand", keep)
        return {"words": words, "now": now}
    if path == "/look":
        judged: list = []
        if not spec.get("judge", True):  # counted, not started (a test)
            T.judge_apart = lambda f, of: judged.append(of) or False
        found = T.look(folder, wait_s=0.0, timeout_s=T._timeout_for(0.0), judge="apart")  # the offers judged in a process of their own; a later poll carries the verdicts
        words = Y.page_words(T.stops_words(found, folder))  # no command line for a person at the page, nor the line that introduces one
        return {"words": words, "now": T.now_fields(found, folder) if hasattr(T, "now_fields") else None, "judged": judged}
    if path == "/take":
        run = lambda: ("take", T.take_offers(folder, [spec["n"]], by="hand", keep=keep))  # noqa: E731
    elif path == "/accept":
        numbers = spec["numbers"]
        run = lambda: ("accept", T.accept(folder, numbers if len(numbers) > 1 else numbers[0], why=spec.get("why"), by="hand"))  # noqa: E731
    elif path == "/unaccept":
        run = lambda: ("unaccept", T.unaccept(folder, spec["k"], by="hand"))  # noqa: E731
    elif path == "/back":
        run = lambda: ("back", T.back(folder, by="hand"))  # noqa: E731
    elif path == "/move":
        args = spec["args"]
        run = lambda: (args[0], T._move(args, by="hand"))  # noqa: E731
    else:
        raise T.TableError(f"no such move here: {path}")
    said, words = _quiet(lambda: T._made(folder, run, False, 0.0, shell=True))  # printed as the command line prints it; every command taken out here, the words that introduce it with it
    return {"words": Y.page_words(words), "now": said.get("now") if isinstance(said, dict) else None}


def _child(argv: list) -> int:
    """`python -m bower.serve --child <answers> <spec>`: one move or look made apart from the server, its answer written as one JSON line."""
    write = Y.child_lines(argv[0])
    try:
        out = child_answer(json.loads(argv[1]))
    except (Y.TryError, T.TableError, structure.StructureError, T.R.RecordError, T.BookError) as error:
        out = {"error": str(error)}
        fields = getattr(error, "fields", None)
        if isinstance(fields, dict) and "taken_back" in fields:  # a take taken back: which, and the number to take again saying keep (None: it cannot be)
            out["fields"] = {"taken_back": fields.get("taken_back"), "keep_n": fields.get("keep_n")}
    except Exception as error:  # noqa: BLE001 - said in words, as the server said a move that broke
        out = {"error": f"the move stopped: {type(error).__name__}: {error}"}
    write(out)
    return 0


SEEN, TRYING, LOOKING = 0, 1, 2  # who goes first where jobs wait for the work: what a person is looking at (the model, the ghost, a try begun, a move), then a try's checks, then a look


class Work:
    """One thread at a time inside the table's computing code, in this process.

    The table's Python was written for one thread: much of what it keeps while it looks is kept at
    the top of its modules (meetings._DISK, room._MAKER_LAST, assembly._BUILT and more), filled and
    read mid-look, so two threads inside it at once can give a wrong answer with no error. Threads
    buy no speed here (it is all Python under one interpreter lock), so every call from the server
    into bower code that works something out goes through one of these: the model, a look, a move,
    a try's checks, the ghost, the handles. Reading kept files and answering /state never do, so the
    page always answers. Re-entrant: a job may call another. Where jobs wait, the one of the lowest
    priority number goes first (SEEN, TRYING, LOOKING), then the one that came first. What runs as a
    process of its own (the voices, the judging apart, the plant library's list) needs none of this.

    The server keeps two. `work`: what is worked out in this process, only what answers in about a
    second (the model, the ghost, a try's copy, what is said of a stage). `long`: what takes longer,
    each job a process of its own (a move and its look, a look, a try's checks), one at a time in the
    same order; a job's process can be stopped at once (stop), so a newer move or a left try never
    waits for a check to end, and nothing a person touches waits behind a long job.

        with work("drawing the model", SEEN, of=state, kind="model") as job: ...
        work.said(state)   what is being done and what waits behind it, for /state's "work"
        long.stop(lambda job: job.get("try") == "try-3")   stopped: waiting, it never begins; running, its process is killed
    """

    def __init__(self):
        self._cond = threading.Condition(threading.Lock())
        self._owner = None  # the thread inside, or None
        self._depth = 0
        self._doing = None  # the job inside: {"what", "short", "kind", "of", "at", ...}
        self._waiting: list = []
        self._seq = 0
        self.inside = 0  # threads inside the work now (never more than one)
        self.most = 0  # the most there have been at once
        self.done = 0  # jobs finished, raised or not
        self.mark = 0  # moves on whenever what is said changes: part of /state's version
        self.started = 0  # processes started for long jobs (attach)
        self.processes: list = []  # every one, to count those still running

    @contextlib.contextmanager
    def __call__(self, what: str, priority: int = SEEN, of: str | None = None, kind: str = "", short: str | None = None, **more):
        me = threading.get_ident()
        with self._cond:
            if self._owner == me:  # a job inside a job: already in
                self._depth += 1
                job = self._doing
            else:
                self._seq += 1
                job = {"what": what, "short": short or what, "kind": kind, "of": of, "at": time.time(), "priority": priority, "seq": self._seq, "stopped": False, **more}
                self._waiting.append(job)
                self.mark += 1
                while not job["stopped"] and (self._owner is not None or min(self._waiting, key=lambda j: (j["priority"], j["seq"])) is not job):
                    self._cond.wait()
                self._waiting.remove(job)
                self.mark += 1
                if job["stopped"]:  # stopped while it waited: it never begins
                    self._cond.notify_all()
                    raise Y.Stopped()
                self._owner, self._depth = me, 1
                job["waited_s"] = round(time.time() - job["at"], 1)
                job["at"] = time.time()
                self._doing = job
                self.inside += 1
                self.most = max(self.most, self.inside)
        try:
            yield job
        finally:
            with self._cond:
                self._depth -= 1
                if self._depth == 0:
                    self.inside -= 1
                    self.done += 1
                    self._owner, self._doing = None, None
                    self.mark += 1
                    self._cond.notify_all()

    def held(self) -> bool:
        with self._cond:
            return self._owner is not None

    def attach(self, job: dict, process) -> None:
        """The process a long job runs as: stopped at once where the job already was."""
        with self._cond:
            job["process"] = process
            self.started += 1
            self.processes.append(process)
            if job.get("stopped"):
                _kill(process)

    def stop(self, test) -> int:
        """Stop every job for which test(job) holds: one waiting never begins; the one running has its process killed at once (its runner then says Stopped). Gives back how many."""
        with self._cond:
            hit = [j for j in self._waiting + ([self._doing] if self._doing else []) if not j.get("stopped") and test(j)]
            for j in hit:
                j["stopped"] = True
                if j.get("process") is not None:
                    _kill(j["process"])
            if hit:
                self.mark += 1
                self._cond.notify_all()
            return len(hit)

    def count(self, kind: str) -> int:
        """Jobs of this kind waiting or being done."""
        with self._cond:
            return sum(1 for j in self._waiting + ([self._doing] if self._doing else []) if j.get("kind") == kind and not j.get("stopped"))

    def said(self, now: str | None = None) -> dict | None:
        """{"doing": the job inside, "waiting": the jobs behind it in the order they will go}, each {"what", "short", "kind", "at", "gone"?, "try"?}: "gone" where it works for a state
        the folder has moved on from. None where nothing is being worked out. Never waits on the work itself."""
        with self._cond:
            doing, waiting = self._doing, sorted(self._waiting, key=lambda j: (j["priority"], j["seq"]))
            if doing is None and not waiting:
                return None

            def one(j):
                return {"what": j["what"], "short": j["short"], "kind": j["kind"], "at": round(j["at"], 1), **({"gone": True} if now and j.get("of") and j["of"] != now else {}),
                        **({"try": j["try"]} if j.get("try") else {})}
            return {"doing": one(doing) if doing else None, "waiting": [one(j) for j in waiting]}


def post_words(path: str, body: dict) -> tuple[str, str, int]:
    """(what a POST does, as the page says what waits behind what; the person's own short words for it; its priority)."""
    after = " and looking at the design after it"
    if path == "/take" and "trying" in body:
        return "taking the tried move" + after, "your move", SEEN
    if path == "/take":
        return f"taking offer {body.get('n')}" + after, "your move", SEEN
    if path == "/move":
        return f"making \"{str(body.get('move') or '').strip()[:80]}\"" + after, "your move", SEEN
    if path == "/look":
        return "looking at the whole design", "the look you asked for", LOOKING
    return {"/back": "taking the last change back", "/accept": "accepting the cost", "/unaccept": "opening the accepted cost again"}.get(path, f"answering {path}"), "your change", SEEN


class Live:
    """One folder, served: what /state says, kept by version, and the POSTs, one at a time."""

    def __init__(self, folder, port: int = PORT, token: str | None = None):
        self.folder = Path(folder)  # as it was given: no absolute path is ever said (the server never changes its directory)
        self.resolved = str(self.folder.resolve())
        T.read(self.folder)  # refused, in words, where it is not a working folder
        self.port = port
        self.token = token or secrets.token_urlsafe(18)
        self.answer = ""
        self.work_base = WORK  # where designs are opened from (POST /open): the open one's path is said from it
        self.start_judging = True  # a look's offers judged in a process of its own after it (the table's judging apart): a test turns it off and counts what would have started
        self.judged: list = []  # what the last look's process said it started judging, or would have
        self.moves_ended = 0  # moves finished, made or not
        self.last_made = {"made": True, "why": ""}  # whether the last move to finish was made, and why not in short
        self.now = None  # the last move's answer's tail, as fields (table.now_fields), or None
        self.now_of = None  # the state that move left: while it stands, the tail is said again from the notes as they come (ways out found apart turn into offers)
        self.posted = 0  # how many POSTs have been answered: part of the version
        self.cache = {}  # version -> the /state record
        self.models = {}  # state id -> the model (one kept: the last)
        self.model_making = {}  # state id -> the thread making it
        self.model_lock = threading.Lock()
        self.work = Work()  # one thread at a time inside the table's computing code in this process, for what answers in about a second: the model, the ghost, a try's copy
        self.long = Work()  # one process at a time for what takes longer (a move and its look, a look, a try's checks), each stopped at once where it is no longer wanted
        self.tries = Y.Tries(self.folder, work=self.work, long=self.long)  # the one try in stages at a time: its mark is part of the version; its checks a process of its own in the long work
        self.since_said = {}  # {"of": the notes' state, "since": what changed since the notes before, as said for them}

    # --- what is said ------------------------------------------------------------------------

    def _busy(self, s=None) -> bool:
        """Whether a move is being made, or a voice has not yet answered for the folder as it stands."""
        if self.long.count("move") or self.long.count("look"):
            return True
        try:
            s = s or T.read(self.folder)
            now = N.state(self.folder)
        except (structure.StructureError, T.TableError, OSError, ValueError):
            return False
        for v in voices.due(s, voices.VOICES):
            answer = voices.answer_of(self.folder, v) or {}
            if answer.get("of") != now and voices.asking(self.folder, v, now):
                return True
        return False

    def opened(self) -> str | None:
        """The design's folder by its path from work/ (as the list of designs names it), or None where it is not under work/."""
        base, here = Path(self.work_base).resolve(), self.folder.resolve()
        return here.relative_to(base).as_posix() if base in here.parents else None

    def _asking(self, voice_id: str, now: str) -> bool:
        """Whether a process of its own is in fact asking this check of the folder as it stands now (voices.asking): the page marks a check as being worked on only then."""
        try:
            return bool(voices.asking(self.folder, voice_id, now))
        except (OSError, ValueError, TypeError):
            return False

    def _older_checks(self, s, said_unfinished=frozenset()) -> list:
        """The checks whose code changed since the notes were written (a voice's, as voices.changed_since says; where timbers meet, as the kept key says): the notes may offer fewer moves than a look would now.
        A check the table's own headline already says has not finished for this change (its stops "unanswered") is left out: its notes are left out too, and Look again would not settle it."""
        older = []
        for v in voices.due(s, voices.VOICES):
            if v in said_unfinished:
                continue
            try:
                if voices.changed_since(voices.answer_of(self.folder, v), voices.VOICES[v], self.folder):
                    older.append(voices.named(v) if hasattr(voices, "named") else str(v).split(".")[0])  # the check as a person names it, never its id
            except (KeyError, OSError, ValueError, TypeError):
                continue
        try:
            kept = T._Kept(self.folder, line_ids=[m.id for m in s.lines])
            had = (kept.store.get("meetings") or {}).get("key")
            if had and had != kept.key("meetings"):
                older.append("where timbers meet")
        except (AttributeError, OSError, ValueError, T.TableError, structure.StructureError):
            pass
        return list(dict.fromkeys(older))

    def _order(self, s, now: str) -> dict | None:
        """The order of putting up, from the assembly voice's kept answer: each lift (a step) in the check's own words (assembly.step_words) with the timbers it puts up.
        Nothing is worked out here: where the answer is of an earlier state, it says so; where there is none, None."""
        try:
            from . import assembly
            answer = voices.answer_of(self.folder, "assembly") or {}
        except (ImportError, OSError, ValueError):
            return None
        note = next((n for n in answer.get("notes") or [] if n.get("check") == assembly.CHECK and isinstance((n.get("figures") or {}).get("steps"), list)), None)
        if note is None:
            return None
        fig = note["figures"]
        stated = None
        with contextlib.suppress(AttributeError, KeyError, TypeError, ValueError, structure.StructureError):
            if fig.get("feet") and fig.get("feet_stated") == fig.get("feet"):
                stated = {line: holds for (line, _), holds in assembly.stated_feet(s).items()}  # as the check says a stated foot (its step_words' `stated`)
        steps = []
        for k, st in enumerate(fig["steps"]):
            try:
                words = assembly.step_words(k + 1, st, fig.get("most_movement_mm"), len(fig["steps"]), stated)
            except (KeyError, TypeError, ValueError):
                words = f"{k + 1}. {', '.join(st.get('pieces') or [])}"
            pieces = [str(p) for p in st.get("pieces") or []]
            steps.append({"n": k + 1, "words": self.shown(words), "pieces": pieces, **({"bench": b} if (b := bench_of(answer, pieces)) else {})})
        return {"head": self.shown(note.get("text") or ""), "steps": steps, "fresh": answer.get("of") == now}

    def version(self) -> tuple[str, str, bool]:
        """(the version of what /state would say, the state id, busy): the state, the notes as written, the journal and the last answer."""
        now = N.state(self.folder)
        busy = self._busy()
        marks = []
        for name in (N.NOTES_FILE, "journal.jsonl"):
            p = self.folder / name
            marks.append(f"{p.stat().st_mtime_ns}:{p.stat().st_size}" if p.exists() else "-")
        return hashlib.sha256(json.dumps([now, marks, self.said_key(), busy, self.posted, self.model_ready(now), self.tries.mark, self.work.mark, self.long.mark]).encode()).hexdigest()[:20], now, busy

    def _since(self, found: dict, groups: dict, head: dict) -> str | None:
        """What changed since the notes the page last showed, by whose it is (table.headline's "since"), kept apart from the command line's (key="page") where the table takes a key.
        Worked out once for each set of open things (the state, and whose each open thing is: so a look again of the same state, or a yes to a cost, counts too), then held:
        every poll of the same says the same, and a server started again says nothing until something open changes."""
        of = found.get("of")
        if not of:
            return None
        mark = hashlib.sha256(json.dumps([of, head.get("seen", {}).get("whose")], sort_keys=True).encode()).hexdigest()
        if self.since_said.get("mark") == mark:
            return self.since_said.get("since")
        import inspect
        try:
            keyed = "key" in inspect.signature(T.seen_of).parameters and "key" in inspect.signature(T.remember_seen).parameters
        except (AttributeError, TypeError, ValueError):
            keyed = False
        if not keyed:  # without a key of its own the page would reset what the command line compares against: no since line until the table takes one
            return None
        seen = T.seen_of(self.folder, key="page")
        was = json.loads(json.dumps(head.get("seen", {}).get("whose")))  # as the file keeps it, to set beside what it kept
        since = T.headline(found, seen, groups, folder=self.folder).get("since") if isinstance(seen, dict) and (seen.get("of") != of or seen.get("whose") != was) else None
        T.remember_seen(self.folder, head, key="page")
        self.since_said = {"mark": mark, "since": since}
        return since

    def state(self) -> dict:
        version, now, busy = self.version()
        if version in self.cache:
            return self.cache[version]
        s = T.read(self.folder)
        found = N.read(self.folder) or {"checks": [], "notes": [], "offers": []}
        fresh = N.fresh(self.folder, found) if found.get("of") else False
        try:  # a yes to a cost said at once, as the next look would mark it: accept changes no note, only what is kept beside the structure
            given = T.accepted_of(self.folder)
            for n in found.get("notes") or []:
                n.pop("accepted", None), n.pop("accepted_lapsed", None)
            T._accepted_marks(given, found.get("notes") or [])
        except (T.TableError, structure.StructureError, OSError, ValueError):
            pass
        if hasattr(T, "_settle_unanswered"):  # a check that answered for this state by code since changed, with nothing asking it: said as that in the groups too, never as not finished
            with contextlib.suppress(OSError, ValueError, TypeError, KeyError):
                T._settle_unanswered(found, self.folder)
        groups = T.stops(found)
        unanswered, echoes = groups.pop("unanswered", []), groups.pop("echoes", [])
        head = T.headline(found, None, groups, folder=self.folder) if hasattr(T, "headline") else None  # the designer's own count first, then costs, then who else is waited on
        line = head["line"] if head else T.stops_words(found, self.folder).splitlines()[0]
        tool_changed = {str(v) for v in (head or {}).get("tool_changed") or []}
        since = self._since(found, groups, head) if head else None
        if not fresh:
            line = "These notes are of an earlier state of the folder (look runs the checks again). " + line
        elif found.get("unnumbered"):  # a move's own look: its cures are not numbered, so none can be tried or taken until a look numbers them
            k = sum(1 for n in found.get("notes") or [] for m in n.get("moves") or [] if isinstance(m, dict) and m.get("command"))
            line = (f"{k} move{'s are' if k != 1 else ' is'} offered but not yet numbered, so none shows below: Look again numbers them, to try or take. " if k else
                    "These notes are from the move's own look, which numbers no move: Look again to see the moves offered. ") + line
        if fresh and not found.get("unnumbered") and not busy and (older := self._older_checks(s, {u.get("voice") for u in unanswered if isinstance(u, dict)})):  # a voice still answering is not older; a check changed since the notes is, and may offer more
            line = (f"These notes were made by older checks ({', '.join(older)}): Look again runs the checks as they are now, "
                    "and may offer moves not shown below. ") + line
        titles = dict(T.STOPS)
        out_groups = [{"who": key, "title": group_title(key, titles[key]), "count": len(_rows(groups[key], key)) if key in getattr(T, "OTHERS_SAID", {}) else len(groups[key]), "rows": _rows(groups[key], key)}
                      for key in group_order(groups) if key in titles and groups.get(key)]  # in the order `look --stops` says them; what waits on others counted as it is met, a row a question
        for g in out_groups:
            if g["who"] == "library":
                g["figures"] = library_lines(groups["library"])  # as `look --stops` says the library's group: each figure it lacks, with how many notes wait on it
        for g in out_groups:
            if g["who"] == "designer_cures_pending":  # the table's own group: the ways out of these are being looked for apart (they come by themselves), or a look looks for them
                judging = False
                with contextlib.suppress(AttributeError, OSError, ValueError, TypeError):
                    judging = bool(fresh and T._judging(self.folder, now))
                g["tail"] = PENDING_TAILS[judging]
        if groups.get("also_offered"):  # offers on things not open (a measure, a fine): said last, never counted as open
            out_groups.append({"who": "also_offered", "title": ALSO_OFFERED, "count": len(groups["also_offered"]), "rows": also_rows(groups["also_offered"])})
        offers = {str(o["n"]): {"words": offer_words(o.get("words", ""), o.get("commands") or [o.get("command")]),"commands": o.get("commands") or [o.get("command")], "check": o.get("check"), "about": list(o.get("about") or []),
                       **({"unjudged": True} if o.get("unjudged") else {}), **({"tried_before": True} if o.get("tried_before") and not o.get("unjudged") else {}), **({"makes_noes": o["makes_noes"]} if o.get("makes_noes") else {}),
                       **({"named": nm} if hasattr(T, "_offer_named") and (nm := T._offer_named(o)) else {})} for o in found.get("offers") or [] if o.get("n")}  # "named": what it acts on, as `look --stops` leads its line ("B2a.bound: "), where its words do not name it
        if self.now is not None and self.now_of == now and fresh and hasattr(T, "now_fields"):  # the state the move left still stands: its tail from the notes as they are now, so offers found apart since show in it
            with contextlib.suppress(T.TableError, structure.StructureError, OSError, ValueError, TypeError, KeyError):
                self.now = json.loads(self.shown(json.dumps(T.now_fields(found, self.folder))))
        elif self.now is not None and self.now_of != now:  # a change made since (from the shell, or Back): that answer's offers are not this state's
            self.now = None
        said = {next(iter(n.get("about") or []), ""): n for n in found.get("notes") or [] if n.get("check") == T.WANTS_CHECK}
        wants = []
        for w in s.wants:
            if not isinstance(w, dict):
                continue
            n = said.get(w.get("id"))
            answer = "fine" if n and n.get("says") == "fine" else "no" if n and n.get("says") == "no" else "not known"
            wants.append({"id": w.get("id"), "words": T._want_words(w), "answer": answer, "why": (n or {}).get("text", "nothing has judged it yet: look"),
                          **({"said": v} if (v := ((n or {}).get("figures") or {}).get("verdict")) else {})})
        record = {
            "schema": SCHEMA,
            "name": s.name,
            "opened": self.opened(),
            "state": now,
            "version": version,
            "busy": busy,
            "fresh": fresh,
            "stops": {"line": line, "since": since, "groups": out_groups, "echoes": len(echoes),
                      "unanswered": [{"voice": u["voice"], "named": voices.named(u["voice"]) if hasattr(voices, "named") else u["voice"], "how": u["how"], "left_out": u["left_out"],
                                      "asking": self._asking(u["voice"], now), "tool_changed": u["voice"] in tool_changed} for u in unanswered]},
            # asking: a process is in fact working on it now, only then does the page say it is; tool_changed: it answered for this state, but the tool's code changed since (table.headline's
            # "tool_changed"), so Look again is what answers it
            "offers": offers,
            "wants": wants,
            "unled": unled_of(found.get("notes") or []) if fresh else [],  # where the grown run could not lead a stem on, in the plants' own words: said under the view, never a finding
            "model": None,  # apart, at GET /model: fetched only when model_state changes
            "model_state": self.model_id(now),  # the state and what the checks have said of it: a look changes it, and the page fetches the model again
            "model_ready": self.model_ready(now),
            "journal": [{"did": e.get("did"), "words": self.shown(no_commands(T.did_words(e))), "by": e.get("by"), **({"at": e["at"]} if e.get("at") else {})} for e in T.journal(self.folder)[-JOURNAL_SHOWN:]],  # "at" left out where the journal does not hold it
            "answer": self.answer,
            "now": self.now,  # the last answer's tail as things to press (table.now_fields), or null
            "trying": self.tries.record(),  # the try in stages, or null
            "order": self._order(s, now),  # the order of putting up, from the assembly voice's kept answer, or null
            "work": self.long.said(now) or self.work.said(now),  # what is being worked out and what waits behind it (one at a time), or null: the long work where there is any
        }
        record = json.loads(json.dumps(record).replace(json.dumps(self.resolved)[1:-1], json.dumps(str(self.folder))[1:-1]))  # no absolute path in anything said
        self.cache = {version: record}  # one kept: the last
        self.start_model(now)  # made apart, so /state never waits for it
        return record

    def said_key(self) -> str:
        """What the checks have said of the folder, as a key: the notes and every check apart's kept answer, by their size and time written. A look, or a check apart answering,
        changes it while the design's state stays the same: the model reads both (the plants' cover by year, the grown run's cover), so it is made again."""
        marks = []
        for f in sorted([Path(self.folder) / N.NOTES_FILE, *Path(self.folder).glob("voice.*.json")]):
            if f.name.endswith(".code.json"):
                continue
            with contextlib.suppress(OSError):
                st = f.stat()
                marks.append((f.name, st.st_mtime_ns, st.st_size))
        return hashlib.sha256(json.dumps(marks).encode()).hexdigest()[:12]

    def model_id(self, now: str) -> str:
        """Which model the page should have: of this state and of what the checks have said of it (said_key)."""
        return f"{now}:{self.said_key()}"

    def model_ready(self, now: str) -> bool:
        with self.model_lock:
            made = self.models.get(now)
        return bool(made) and made[2] == self.said_key()

    def start_model(self, now: str) -> threading.Thread | None:
        """Begin making the model of the state `now` in a thread of its own, once a state and once again whenever what the checks say of it changes (a look); the one being made is given back."""
        said = self.said_key()
        with self.model_lock:
            if now in self.models and self.models[now][2] == said:
                return None
            if now not in self.model_making or not self.model_making[now].is_alive():  # a maker that left without one (its state went by while it waited) is begun again
                self.model_making = {now: threading.Thread(target=self._make_model, args=(now,), daemon=True)}
                self.model_making[now].start()
            return self.model_making[now]

    def _make_model(self, now: str) -> None:
        """The model of the state `now`, with what the page draws beside it (the handles, the points along each timber, every bed's marker), made in the work, first among what waits."""
        with self.work("drawing the model of the design as it now stands", SEEN, of=now, kind="model", short="drawing the model of your change"):
            if N.state(self.folder) != now:  # gone by while it waited: the model of the state that stands is asked for by the next poll
                return
            said = self.said_key()  # taken before anything is read: an answer written meanwhile makes the model again at the next ask
            extra: dict = {}
            try:
                s = Y.steady(lambda: T.read(self.folder))  # a move in a process of its own may be writing the folder this instant: read whole
            except (T.TableError, structure.StructureError, OSError, ValueError, Y.TryError) as error:
                s, record = None, {"schema": "bower.model/1", "bodies": [], "error": f"the model could not be made: {self.shown(str(error))}"}
            try:
                from . import model
            except ImportError:
                record = None
            else:
                if s is not None:
                    try:
                        record = model.as_json(model.bodies(s, folder=self.folder))  # the folder given, so the plants' cover is read from its voice and drawn by year
                    except Exception as error:  # noqa: BLE001 - a model that cannot be made is said, and the rest is served
                        record = {"schema": "bower.model/1", "bodies": [], "error": f"the model could not be made: {error}"}
            if s is not None:
                extra["beds"] = [b for b in (Y.bed_body(bed) for bed in getattr(s, "beds", None) or [] if isinstance(bed, dict) and bed.get("id")) if b]  # every bed's marker, so one with no plant yet can be picked to plant in
                found = N.read(self.folder) or {}
                extra["grown"] = {"supports": grown_of(found.get("notes") or [], s), "fresh": bool(found.get("of")) and N.fresh(self.folder, found)}  # the grown run's cover, from the plants check's own notes
                try:
                    from . import handles
                except ImportError:
                    handles = None
                if handles is not None:  # where a person may drag a timber's anchor (bower/handles.py), for /try {"move": "nudge <line> <anchor> dx dy dz"}
                    with contextlib.suppress(Exception):  # handles that cannot be found leave the model drawn without them
                        extra["handles"] = handles.handles(s)
                        if hasattr(handles, "along"):  # how far along each timber a click falls, for "hang soil here"
                            extra["along"] = handles.along(s)
        with self.model_lock:
            if N.state(self.folder) == now:  # not a state already gone by
                self.models = {now: (record, extra, said)}

    def _model_of(self, now: str) -> dict | None:
        """The model already made of the state `now`, where it is the state that stands (a ghost sets the change against it rather than make it again); else None."""
        with self.model_lock:
            made = self.models.get(now)
        return made[0] if made and made[0] and N.state(self.folder) == now else None

    def model(self) -> tuple[str, dict | None, dict]:
        """(the state id, the model as bower.model/1 (None where bower/model.py is not there), what is drawn beside it: handles, along, beds), waiting for it where it is being made."""
        while True:
            now = N.state(self.folder)
            making = self.start_model(now)
            if making is not None:
                making.join()
            with self.model_lock:
                made = self.models.get(now)
            if made:  # an answer written while it was made: the model as made is given, the next ask makes it again
                return (now, made[0], made[1])

    # --- what is done ------------------------------------------------------------------------

    def post(self, path: str, body: dict) -> dict:
        if path == "/ghost":  # changes nothing: never busy; waits only for the work, first among what waits
            of = N.state(self.folder)
            try:
                with self.work("drawing what the dragged move would change", SEEN, of=of, kind="ghost", short="drawing what it would change"):
                    what, _ = self.tries.what_of({"move": body.get("move")}, move_args)
                    return {"ok": True, "ghost": Y.ghost_of(self.folder, what, self._model_of(of)), "state": N.state(self.folder)}  # the same ghost as /try's: every body that would change, of any kind
            except (Y.TryError, T.TableError, structure.StructureError) as error:
                return {"ok": False, "answer": self.shown(str(error)), "state": N.state(self.folder)}
        if path == "/try":  # changes nothing in the folder: begun in a thread, answered once the move is made on a copy for the ghost
            of = N.state(self.folder)
            label = f"the first moves of offer {body.get('n')}" if "upto" in body else f"offer {body.get('n')}" if "n" in body else "the move with a way out after it" if "cure" in body else f"\"{str(body.get('move') or '').strip()[:80]}\""
            try:
                with self.work(f"beginning the try of {label}: making it on a copy to draw what it would change", SEEN, of=of, kind="try", short="this try"):
                    if "cure" in body:  # the move on the card with one of the cures its try found, in order, on one copy: each cure's move guarded as a typed move is
                        what, words = self.tries.with_cure(body.get("try"), body.get("cure"), move_args)
                    elif "upto" in body:  # the first moves of an offer of several alone: its commands from the notes as they stand (numbered by the last look, as "n" is)
                        found = N.read(self.folder) or {}
                        offer = next((o for o in found.get("offers") or [] if str(o.get("n")) == str(body.get("n"))), None)
                        commands = [c for c in (offer.get("commands") or [offer.get("command")]) if isinstance(c, str)] if offer else []  # as /state's offers give them
                        what, words = self.tries.what_of({"n": body.get("n"), "upto": body.get("upto"), "commands": commands}, move_args)
                    else:
                        what, words = self.tries.what_of({k: v for k, v in body.items() if k != "commands"}, move_args)
                    ghost = Y.ghost_of(self.folder, what, self._model_of(of))
                    current = self.tries.start(what, words)
            except (Y.TryError, T.TableError, structure.StructureError) as error:
                return {"ok": False, "answer": self.shown(str(error)), "state": N.state(self.folder)}
            return {"ok": True, "trying": current.id, "what": self.shown(words), "ghost": ghost, "state": N.state(self.folder)}
        if path == "/try/cancel":
            ok = self.tries.cancel(body.get("id"))
            return {"ok": ok, "answer": "Stopped." if ok else f"there is no try {body.get('id')} now", "state": N.state(self.folder)}
        spec = self._spec(path, body)  # refused, in words, before anything waits or is stopped
        what_, short_, priority = post_words(path, body)
        kind = "look" if path == "/look" else "move"
        if kind == "move" and self.long.count("move") >= MOVES_MOST:
            raise Refused(409, f"busy: {MOVES_MOST} moves are being made or waiting already; ask again when they are done")
        if path in STATE_MOVES and "trying" not in body:  # a newer move: the try of the state it replaces is stopped at once, its process killed and its copy removed, never left to end its check
            current = self.tries.current
            if current is not None and not current.done:
                self.tries.cancel(current.id)
        said = None  # what the move's process gave back: {"words", "now": the answer's tail as fields (table.now_fields)}
        prepared = None
        seen = self.moves_ended  # the moves finished when this one was asked for: one that finishes while it waits was ahead of it
        made, why = False, "it was not made"
        taken_back = None
        try:
            with self.long(what_, priority, of=N.state(self.folder) if kind == "look" else None, kind=kind, short=short_) as job:  # one long process at a time, in the order a person did things
                if kind == "move" and self.moves_ended > seen and not self.last_made["made"]:  # asked for on the state before that move's answer: never made on a state its maker did not expect
                    raise Y.TryError(f"Not made: {move_label(path, body)}, because the move before it was refused ({self.last_made['why']}). Make it again if you still want it.")
                notes_before = (N.read(self.folder) or {}).get("notes") or []
                older = Y.older_code(self.folder, notes_before)[0] if path in STATE_MOVES else False  # the notes before made by older checks: what came about things the move did not touch is theirs
                entries_before = T.journal(self.folder, everything=True) if path in STATE_MOVES else []
                last_before = T.journal(self.folder)[-1:] if path == "/back" else []  # the change back takes back
                if path == "/take" and "trying" in body:
                    prepared = self.tries.prepare_take(body.get("trying"))  # the try's kept answers laid in first; put back where the move is refused
                    spec["what"] = prepared["what"]
                elif path == "/take":
                    self._still_offered(spec["n"], body.get("expect"))  # after any move before it in the queue: what stands now
                said = self.made_apart(job, spec)
            if "error" in said:
                taken_back = said.get("fields") if isinstance(said.get("fields"), dict) else None  # the table's own fields of a take taken back
                raise Y.TryError(said["error"])
            words = said.get("words") or ""
            if prepared is not None:
                words = Y.taken_words(words, prepared["waiting"])
                self.tries.taken_now = said.get("now")
            if path == "/look":
                self.judged = said.get("judged") or []
            made = True
            self.answer = self.shown(words)
            out = {"ok": True, "answer": self.answer}
            now = said.get("now")
            if isinstance(now, dict):  # the answer's tail as things to press: the headline, the first offers, how many more, the costs and the ways out still being looked for
                out["now"] = json.loads(self.shown(json.dumps(now)))
            self.now, self.now_of = out.get("now"), N.state(self.folder)
            if path in STATE_MOVES:  # what the move changed (a yes to a cost changes no note: its words say it), said as the try's card says it; the table's words stay in "answer"
                entries = last_before if path == "/back" else T.journal(self.folder, everything=True)[len(entries_before):]  # what the move changed, by its journal entry (back: the entry it took back)
                out["changes"] = json.loads(self.shown(json.dumps(Y.changes(notes_before, (N.read(self.folder) or {}).get("notes") or [], touched_of(entries), older))))
        except (Y.TryError, T.TableError, structure.StructureError, T.R.RecordError, T.BookError, Y.Stopped) as error:
            if prepared is not None:
                self.tries.put_back(prepared)
            self.answer = self.shown(Y.page_words(str(error)) or "Stopped before it began.")  # a refusal names no command either
            self.now = None
            out = {"ok": False, "answer": self.answer}
            if taken_back is not None and path == "/take":  # a take the checks took back: "keep it anyway" is offered from keep_n alone, never from the words
                out.update({"taken_back": taken_back.get("taken_back"), "keep_n": taken_back.get("keep_n")})
            why = _short_why(self.answer)
        except Refused as error:  # refused as it began (the offers numbered again): said with its status
            why = _short_why(str(error))
            raise
        finally:
            self.posted += 1
            if kind == "move":  # what a move waiting behind this one reads when it begins
                self.last_made = {"made": made, "why": "" if made else why}
                self.moves_ended += 1
        out["state"] = N.state(self.folder)
        current = self.tries.current
        if current is not None and not current.done and current.of != out["state"]:  # a try of a state gone by is stopped: its voices and its copy with it
            self.tries.cancel(current.id)
        return out

    def _spec(self, path: str, body: dict) -> dict:
        """What the move's process is to do, every part of the body checked here first: refused, in words, before anything waits or is stopped."""
        keep = body.get("keep") is True  # "keep it anyway": a take the checks would take back, made all the same
        if path == "/take" and "trying" in body:
            return {"path": "/take-tried", "keep": keep}
        if path == "/take":
            return {"path": "/take", "n": self._number(body), "keep": keep}
        if path == "/accept":  # a yes to costs, by their numbers in the last look (several as one change), with why if given
            numbers = body.get("n") if isinstance(body.get("n"), list) else [body.get("n")]
            if not numbers or len(numbers) > 200 or not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in numbers):
                raise Refused(400, "accept takes the number of a cost, or a list of them, as the last look gave them")
            why = body.get("why")
            if why is not None and (not isinstance(why, str) or len(why) > 500 or any(c in why for c in "\r\n\0")):
                raise Refused(400, "why is a line of words, at most 500 letters")
            return {"path": "/accept", "numbers": numbers, "why": (why or "").strip() or None}
        if path == "/unaccept":
            k = body.get("k")
            if not isinstance(k, int) or isinstance(k, bool) or k < 1:
                raise Refused(400, "unaccept takes the number of a cost accepted")
            return {"path": "/unaccept", "k": k}
        if path == "/back":
            return {"path": "/back"}
        if path == "/look":
            return {"path": "/look", "judge": self.start_judging}
        if path == "/move":
            return {"path": "/move", "args": move_args(str(self.folder), body.get("move"))}
        raise Refused(404, f"there is no {path}: the POSTs are /take, /try, /try/cancel, /ghost, /back, /look, /move, /accept and /unaccept")

    def child_argv(self, answers: Path, spec: dict) -> list:
        """The command of a move's process: this module, run apart, with what to do (a test puts a stand-in here)."""
        return [sys.executable, "-m", "bower.serve", "--child", str(answers), json.dumps({**spec, "folder": str(self.folder)})]

    def made_apart(self, job: dict, spec: dict) -> dict:
        """A move, or a look, made as a process of its own inside the long job: its answer {"words", "now"} or {"error"}. Raises Y.Stopped where the job was stopped."""
        import tempfile

        place = Path(tempfile.mkdtemp(prefix="bower-move-"))
        try:
            answers = place / "answer.jsonl"
            said = None
            try:
                for line in Y.run_child(self.long, job, self.child_argv(answers, spec), answers):
                    said = line
            except Y.TryError as error:  # it ended without an answer
                return {"error": str(error)}
            return said if isinstance(said, dict) else {"error": "the move's process ended without an answer"}
        finally:
            import shutil

            shutil.rmtree(place, ignore_errors=True)

    def shown(self, text: str) -> str:
        """Words as a person sees them: the folder named as it was given, never by its absolute path."""
        return str(text).replace(self.resolved, str(self.folder))

    def _still_offered(self, n: int, expect) -> None:
        """Refuse a take of offer n where the page saw another move under that number (`expect`: the commands it showed): the offers may have been numbered again since (a pass apart that found more)."""
        if expect is None:
            return
        if not isinstance(expect, list) or not all(isinstance(c, str) for c in expect) or len(expect) > 50:
            raise Refused(400, "expect is the list of the offer's commands, as /state gave them")
        offer = next((o for o in (N.read(self.folder) or {}).get("offers") or [] if o.get("n") == n), None)
        now = [c for c in ((offer.get("commands") or [offer.get("command")]) if offer else []) if c]
        if self.shown("\n".join(now)) != self.shown("\n".join(c for c in expect if c)):
            raise Refused(409, f"offer {n} is not the move you saw: the offers have been numbered again since. Nothing was taken; the list now shows each offer under its new number."
                          if offer else f"there is no offer {n} now: the offers have been numbered again since. Nothing was taken; the list now shows each offer under its new number.")

    @staticmethod
    def _number(body: dict) -> int:
        n = body.get("n")
        if isinstance(n, str) and n.strip().isdigit():
            n = int(n)
        if not isinstance(n, int) or isinstance(n, bool):
            raise Refused(400, "an offer is taken or tried by its number: {\"n\": 3}")
        return n

    # --- the guard ---------------------------------------------------------------------------

    def host(self, headers) -> None:
        """Refuse any request whose Host is not this server by name: a page elsewhere may point a name of its own at 127.0.0.1 (DNS rebinding) and read what it gets as its own."""
        mine = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        if headers.get("Host") not in mine:
            raise Refused(403, f"refused: the request was addressed to {headers.get('Host') or 'no host'}, not to this server ({sorted(mine)[0]}); a page elsewhere must not be able to read or move a design by pointing its own name here")

    def token_given(self, headers, query: dict) -> None:
        """Refuse a request without this server's token (in the address, ?t=, or the X-Bower-Token header)."""
        given = (query.get("t") or [None])[0] or headers.get("X-Bower-Token")
        if not given or not secrets.compare_digest(str(given), self.token):
            raise Refused(403, "refused: no token, or not this server's. The token is in the address printed when the server started (?t=...); another page in the same browser must not be able to read or move a design")

    def guard(self, headers, query: dict) -> None:
        """Refuse a POST without this server's token, or from a page that is not this server's (see the top of this module)."""
        self.token_given(headers, query)
        origin = headers.get("Origin")
        mine = {f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"}
        if origin not in mine:
            raise Refused(403, f"refused: the request came from {origin or 'no page'}, not from this server ({sorted(mine)[0]}); another page in the same browser must not be able to move a design")


PLAIN = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Bower table</title>
<style>body{font:15px/1.45 system-ui,sans-serif;margin:2em;max-width:60em;color:#222}h1{font-size:1.2em}h2{font-size:1em}
.row{margin:.2em 0 .2em 1.2em}.offer{margin:.2em 0 .2em 2.4em}button{margin-right:.5em}pre{white-space:pre-wrap;background:#f4f2ee;padding:.8em}
#busy{color:#a60}</style></head>
<body><h1 id="name">Bower table</h1><p id="line"></p><p id="busy"></p><div id="groups"></div>
<p><button id="look">Look again</button><button id="back">Back</button>
<input id="move" size="40" placeholder="a move, as: nudge B1 0 0 0.05 0"><button id="make">Make it</button></p>
<pre id="answer"></pre>
<script nonce="__NONCE__">
// Everything from the design (ids, notes, reasons) goes in as text: createElement and textContent only.
const token = new URLSearchParams(location.search).get('t') || '';
let version = '';
function el(tag, text, cls){ const e = document.createElement(tag); if (text !== undefined) e.textContent = String(text); if (cls) e.className = cls; return e; }
function button(text, path, body){ const b = el('button', text); b.addEventListener('click', () => post(path, body)); return b; }
function groups(s){
  const out = [];
  for (const g of s.stops.groups){
    out.push(el('h2', g.title + ' (' + g.count + ')'));
    for (const row of g.rows){
      out.push(el('div', (row.count > 1 ? row.count + ': ' + row.short + ' (' + row.about.join(', ') + ')' : '[' + row.word + '] ' + row.text) + ' [' + row.check + ']', 'row'));
      for (const n of row.offers){
        const o = s.offers[n] || {}; const d = el('div', undefined, 'offer');
        d.appendChild(button('Take ' + n, '/take', {n: n})); d.appendChild(button('Try', '/try', {n: n})); d.appendChild(el('span', o.words || ''));
        out.push(d);
      }
    }
  }
  return out;
}
function show(s){
  document.getElementById('name').textContent = s.name;
  document.getElementById('line').textContent = s.stops.line;
  const left = ((s.stops && s.stops.unanswered) || []).map((u) => u.named).filter(Boolean);
  document.getElementById('busy').textContent = s.busy ? 'Still working' + (left.length ? ': the check of ' + left.join('; the check of ') + ' has not finished yet.' : '.') : '';
  document.getElementById('groups').replaceChildren(...groups(s));
}
async function post(path, body){
  const r = await fetch(path + '?t=' + encodeURIComponent(token), {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const j = await r.json(); document.getElementById('answer').textContent = j.answer || ''; poll();
}
async function poll(){
  const r = await fetch('/state?t=' + encodeURIComponent(token) + (version ? '&since=' + version : ''));
  if (r.status !== 200) return;
  const s = await r.json(); version = s.version; show(s);
}
if (typeof document !== 'undefined' && document.getElementById('look')){
  document.getElementById('look').addEventListener('click', () => post('/look', {}));
  document.getElementById('back').addEventListener('click', () => post('/back', {}));
  document.getElementById('make').addEventListener('click', () => post('/move', {move: document.getElementById('move').value}));
  poll(); setInterval(poll, 2000);
}
</script></body></html>
"""


def taken(s) -> list:
    """Every id the structure uses (lines, cables, meetings, ties, plants, beds, containers, routes, blocks, places, sensors), so the page can name a new one."""
    out = set()
    for field_name in ("lines", "cables", "meetings", "ties", "plants", "beds", "containers", "routes", "blocks", "places", "sensors"):
        for item in getattr(s, field_name, None) or []:
            name = item.get("id") if isinstance(item, dict) else getattr(item, "id", None)
            if name:
                out.add(str(name))
    return sorted(out)


def on_what(s) -> dict:
    """{id: [the timbers it is on]} for each cable (along one, or spanned between two), container and run, in the structure's own order."""
    out = {}
    for c in getattr(s, "cables", None) or []:
        if isinstance(c, dict) and c.get("id"):
            lines = [c["line"]] if c.get("line") else [e.get("line") for e in c.get("ends") or [] if isinstance(e, dict)]
            out[str(c["id"])] = {"how": "along" if c.get("kind") == "along" else "spanned", "lines": [str(x) for x in lines if x]}
    for c in getattr(s, "containers", None) or []:
        line = ((c.get("on") or {}) if isinstance(c, dict) else {}).get("line")
        if isinstance(c, dict) and c.get("id") and line:
            out[str(c["id"])] = {"how": "hung on", "lines": [str(line)]}
    for r in getattr(s, "routes", None) or []:
        if isinstance(r, dict) and r.get("id"):
            lines = list(dict.fromkeys(str(a.get("line")) for a in r.get("along") or [] if isinstance(a, dict) and a.get("line")))
            if lines:
                out[str(r["id"])] = {"how": "run along", "lines": lines}
    return out


_TAXA: dict = {}


def taxa_list() -> dict:
    """The plant library's kinds, {"taxa": [{"id", "words"}], "answer": the table's words where it gave no list}; asked once, then kept."""
    if "said" not in _TAXA:
        text = T.taxa()
        rows = []
        for row in text.splitlines():
            name, _, words = row.partition("  ")
            if name and " " not in name and words:
                rows.append({"id": name, "words": words.strip()})
        _TAXA["said"] = {"taxa": rows, "answer": "" if rows else text}
    return _TAXA["said"]


def page(nonce: str) -> bytes:
    """The page, its script's nonce written where it carries the marker __NONCE__ (bower/live.html must carry it too)."""
    text = PAGE.read_text(encoding="utf-8") if PAGE.exists() else PLAIN
    return text.replace("__NONCE__", nonce).encode("utf-8")


def csp(nonce: str) -> str:
    return f"default-src 'none'; connect-src 'self'; img-src data:; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; frame-ancestors 'none'; base-uri 'none'"


WORK = Path(__file__).resolve().parents[1] / "work"  # the only place a design is opened from: bower-blender/work
DESIGNS_DEPTH = 3  # folders this deep under work/ are looked in (work/a, work/a/b, work/a/b/c)
DESIGNS_MOST = 200  # at most this many listed, newest first; a search narrows them
DESIGNS_LEFT_OUT = {"grove"}  # work/grove is the user's own: never listed, never opened from here
_SKIP_DIRS = {"node_modules", "__pycache__", "runs", "films"}


def _changed_of(folder: Path) -> float:
    """When a design last changed: the newest of its structure, notes and journal."""
    return max((p.stat().st_mtime for p in (folder / structure.STRUCTURE_FILE, folder / N.NOTES_FILE, folder / "journal.jsonl") if p.exists()), default=0.0)


def designs(work: Path = WORK, q: str = "", most: int = DESIGNS_MOST) -> dict:
    """The designs the page can open: each folder under work/ (to DESIGNS_DEPTH) that holds a structure file whose name is the folder's own name, newest first:
    {"designs": [{"name", "path" (from work/, with /), "changed" (local time, to the minute)}], "count": how many match, "depth", "most"}. A search keeps those whose name or path holds it."""
    base = Path(work)
    kept = _DESIGNS_KEPT.get(str(base))
    if kept and time.time() - kept[0] < DESIGNS_KEPT_S:  # the walk takes seconds over a few hundred folders: kept a little while, so a search as one types is quick
        found = list(kept[1])
    else:
        found = _designs_walk(base)
        _DESIGNS_KEPT[str(base)] = (time.time(), list(found))
    q = str(q or "").strip().lower()
    if q:
        found = [d for d in found if q in d["name"].lower() or q in d["path"].lower()]
    found.sort(key=lambda d: (-d["at"], d["path"]))
    return {"designs": [{"name": d["name"], "path": d["path"], "changed": time.strftime("%Y-%m-%d %H:%M", time.localtime(d["at"])) if d["at"] else "not known"} for d in found[:most]],
            "count": len(found), "depth": DESIGNS_DEPTH, "most": most}


DESIGNS_KEPT_S = 20.0
_DESIGNS_KEPT: dict = {}


def _designs_walk(base: Path) -> list:
    found = []
    if base.is_dir():
        for root, dirs, files in os.walk(base):
            here = Path(root)
            depth = len(here.relative_to(base).parts)
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in _SKIP_DIRS and not (depth == 0 and d in DESIGNS_LEFT_OUT)] if depth < DESIGNS_DEPTH else []
            if depth == 0 or structure.STRUCTURE_FILE not in files:
                continue
            try:
                name = json.loads((here / structure.STRUCTURE_FILE).read_text(encoding="utf-8")).get("name")
            except (OSError, ValueError, AttributeError):
                continue
            if name != here.name:
                continue
            found.append({"name": name, "path": here.relative_to(base).as_posix(), "at": _changed_of(here)})
    return found


def design_folder(path, work: Path = WORK) -> Path:
    """The folder of a design the page asks to open, by its path from work/; refused, in words, for anything not listed by designs(): outside work/, too deep, the user's
    own work/grove, or a folder whose name is not its structure's name."""
    if not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_.\-]+(/[A-Za-z0-9_.\-]+){0,%d}" % (DESIGNS_DEPTH - 1), path) or any(p in (".", "..") for p in path.split("/")):
        raise Refused(400, "a design is opened by its path from work/, as the list gives it (for example t3-grown/arbour)")
    base = Path(work).resolve()
    folder = (base / path).resolve()
    if base not in folder.parents or path.split("/")[0] in DESIGNS_LEFT_OUT:
        raise Refused(403, "only a design under work/ is opened from here")
    try:
        name = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError, AttributeError):
        raise Refused(404, f"there is no design at work/{path}") from None
    if name != folder.name:
        raise Refused(400, f"work/{path} holds a design called {name!r}: a design opens only from a folder of its own name")
    return Path(work) / path


def open_design(box: dict, body: dict, work: Path = WORK) -> dict:
    """POST /open {"path"}: from now on the server serves that design: a new Live for it, with the same port and token. What was running for the design before: a try is stopped
    (it changes nothing but its own copy); while a move or a look is being made the open is refused (409), never cut short, for it writes the folder."""
    old = box["live"]
    folder = design_folder(body.get("path"), work)
    if old.long.count("move") or old.long.count("look"):
        raise Refused(409, "busy: a move or a look is being made on this design; open another once it has finished")
    try:
        new = Live(folder, old.port, old.token)
    except (T.TableError, structure.StructureError, OSError, ValueError) as error:
        raise Refused(400, f"work/{body.get('path')} could not be opened: {error}") from None
    new.start_judging, new.work_base = old.start_judging, Path(work)
    current = old.tries.current
    if current is not None and not current.done:
        old.tries.cancel(current.id)
    box["live"] = new
    return {"ok": True, "name": T.read(folder).name, "path": body.get("path"), "answer": f"Opened {T.read(folder).name} (work/{body.get('path')})."}


def handler_for(live):
    box = live if isinstance(live, dict) else {"live": live}  # which design is served: changed by POST /open

    class Handler(BaseHTTPRequestHandler):
        server_version = "bower-serve"

        def log_message(self, *_):  # quiet: the table's words are the answer, not the server's log
            pass

        def _headers(self, status: int, extra: dict | None = None) -> None:
            """Every answer: never sniffed as another kind, never framed by another page (a click must not land on take), never sending its address (the token is in it) on."""
            self.send_response(status)
            for key, value in {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store", **(extra or {})}.items():
                self.send_header(key, value)

        def _send(self, status: int, body, kind: str = "application/json", extra: dict | None = None) -> None:
            data = body if isinstance(body, bytes) else (json.dumps(body) if not isinstance(body, str) else body).encode("utf-8")
            self._headers(status, {"Content-Type": kind + "; charset=utf-8", "Content-Length": str(len(data)), **(extra or {})})
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            live = box["live"]  # the design served now (a POST /open changes it)
            url = urlparse(self.path)
            query = parse_qs(url.query)
            try:
                live.host(self.headers)
                if url.path == "/":  # open: it holds nothing of the design
                    nonce = secrets.token_urlsafe(16)
                    self._send(200, page(nonce), "text/html", {"Content-Security-Policy": csp(nonce)})
                    return
                if url.path not in ("/state", "/model", "/taxa", "/stems", "/designs"):
                    raise Refused(404, f"there is no {url.path}: GET /, /state, /model, /taxa, /stems or /designs")
                live.token_given(self.headers, query)
                if url.path == "/designs":  # the designs the page can open, newest first; ?q= narrows them
                    q = (query.get("q") or [""])[0]
                    if len(q) > 80:
                        raise Refused(400, "a search is at most 80 characters")
                    self._send(200, {**designs(box.get("work", WORK), q), "open": live.folder.resolve().relative_to(Path(box.get("work", WORK)).resolve()).as_posix()
                                     if Path(box.get("work", WORK)).resolve() in live.folder.resolve().parents else None})
                    return
                if url.path == "/stems":  # the grown run's stems of one phase, read only on asking: never in every /model
                    phase = (query.get("phase") or [None])[0]
                    if phase is not None and not re.fullmatch(r"[A-Za-z0-9_.\-]{1,40}", phase):
                        raise Refused(400, "phase is a phase's id, as the model's years give it")
                    self._send(200, stems_answer(stems_path(live.folder), phase, N.state(live.folder)))
                    return
                if url.path == "/taxa":  # the kinds the plant library holds, for "plant here": asked once a server, as the table's taxa move gives them
                    self._send(200, taxa_list())
                    return
                if url.path == "/model":
                    now, record, extra = live.model()  # made in the work with the handles, along and beds beside it: this request only waits for it, never works anything out
                    out = {"state": now, "model": record}
                    s_now = T.read(live.folder)
                    out["plants"] = [{k: p[k] for k in ("id", "taxon", "bed", "climbs") if k in p}  # who each plant is, so a click on its cover can say so
                                     for p in getattr(s_now, "plants", None) or [] if isinstance(p, dict) and "id" in p]
                    out["taken"] = taken(s_now)  # every name in use, so a move begun at the page is given the next free one
                    out["beds"] = extra.get("beds") or []
                    out["on"] = on_what(s_now)  # what each cable, box and run is fixed to, so a pick of one can reach the timber under it
                    out["grown"] = extra.get("grown") or {"supports": [], "fresh": False}
                    for key in ("handles", "along"):  # left out where bower/handles.py is not there
                        if key in extra:
                            out[key] = extra[key]
                    self._send(200, out)
                    return
                since = (query.get("since") or [None])[0]
                version, now, busy = live.version()
                if since and (since == version or (since == now and version in live.cache)):
                    self._headers(304)
                    self.end_headers()
                    return
                self._send(200, live.state())
            except Refused as error:
                self._send(error.status, {"ok": False, "answer": str(error)})
            except (T.TableError, structure.StructureError, OSError, ValueError) as error:
                self._send(500, {"ok": False, "answer": live.shown(str(error))})

        def do_POST(self):
            live = box["live"]
            url = urlparse(self.path)
            try:
                live.host(self.headers)
                live.guard(self.headers, parse_qs(url.query))
                try:
                    size = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    raise Refused(400, "the body's length is not a number") from None
                if size > BODY_MOST:
                    raise Refused(413, f"the body is {size} bytes: a move is at most {BODY_MOST // 1024} KB")
                raw = self.rfile.read(size) if size > 0 else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                except ValueError:
                    raise Refused(400, "the body is JSON, as {\"n\": 3}") from None
                if not isinstance(body, dict):
                    raise Refused(400, "the body is a JSON object, as {\"n\": 3}")
                if url.path == "/open":  # another design served from now on
                    with box.setdefault("lock", threading.Lock()):
                        self._send(200, open_design(box, body, box.get("work", WORK)))
                    return
                self._send(200, live.post(url.path, body))
            except Refused as error:
                self.close_connection = True  # a body left unread is not read as the next request
                self._send(error.status, {"ok": False, "answer": str(error)})

    return Handler


def serve(folder, port: int = PORT, token: str | None = None) -> tuple[ThreadingHTTPServer, Live]:
    """A server for one folder on 127.0.0.1 (port 0: any free one), not yet serving: call serve_forever on it."""
    live = Live(folder, port, token)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_for(box := {"live": live, "work": WORK}))
    server.box = box  # which design is served now: box["live"] (POST /open changes it); box["work"] where designs are opened from (a test points it at a folder of its own)
    live.port = server.server_address[1]
    return server, live


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if sys.argv[1:2] == ["--child"]:
        sys.exit(_child(sys.argv[2:]))
    args = [a for a in sys.argv[1:] if not a.startswith("--port=")]
    ports = [a[len("--port="):] for a in sys.argv[1:] if a.startswith("--port=")]
    if len(args) != 1:
        sys.exit("python -m bower.serve <working folder> [--port=5311]")
    try:
        server, live = serve(args[0], int(ports[-1]) if ports else PORT)
    except (T.TableError, structure.StructureError, ValueError, OSError) as error:
        sys.exit(str(error))
    print(f"Serving {live.folder} at http://127.0.0.1:{live.port}/?t={live.token}  (this machine only; Ctrl+C stops it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
