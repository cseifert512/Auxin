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

Each POST goes through the table's own functions and its own parser, in this process, one at a
time: a second while one is being made is refused, busy. A move is a table move and nothing else:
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


ALSO_OFFERED = "Also offered, where nothing is open (not counted)"


def _rows(items: list) -> list:
    """A group's notes as rows: those with one short name from one check are one row, as `look --stops` says them."""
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


PAGE_TITLES = {  # a group's heading as the page says it, where the table's own (table.STOPS) names a command to type or says it in the table's shorthand
    "designer_cures_pending": "Yours: ways out being worked out",
    "growth": "A growth run",
    "maker": "The fabricator (the book of making figures)",
    "unsorted": "Not sorted (no rule says who answers it)",
    "costs": "Costs for you to accept, or to change the design for",
}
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

        with work("drawing the model", SEEN, of=state, kind="model"): ...
        work.said(state)   what is being done and what waits behind it, for /state's "work"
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

    @contextlib.contextmanager
    def __call__(self, what: str, priority: int = SEEN, of: str | None = None, kind: str = "", short: str | None = None, **more):
        me = threading.get_ident()
        with self._cond:
            if self._owner == me:  # a job inside a job: already in
                self._depth += 1
                job = None
            else:
                self._seq += 1
                job = {"what": what, "short": short or what, "kind": kind, "of": of, "at": time.time(), "priority": priority, "seq": self._seq, **more}
                self._waiting.append(job)
                self.mark += 1
                while self._owner is not None or min(self._waiting, key=lambda j: (j["priority"], j["seq"])) is not job:
                    self._cond.wait()
                self._waiting.remove(job)
                self._owner, self._depth = me, 1
                self._doing = {**job, "at": time.time(), "waited_s": round(time.time() - job["at"], 1)}
                self.inside += 1
                self.most = max(self.most, self.inside)
                self.mark += 1
        try:
            yield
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
        self.making = threading.Lock()
        self.answer = ""
        self.now = None  # the last move's answer's tail, as fields (table.now_fields), or None
        self.now_of = None  # the state that move left: while it stands, the tail is said again from the notes as they come (ways out found apart turn into offers)
        self.posted = 0  # how many POSTs have been answered: part of the version
        self.cache = {}  # version -> the /state record
        self.models = {}  # state id -> the model (one kept: the last)
        self.model_making = {}  # state id -> the thread making it
        self.model_lock = threading.Lock()
        self.work = Work()  # one thread at a time inside the table's computing code: every job below goes through it
        self.tries = Y.Tries(self.folder, work=self.work)  # the one try in stages at a time: its mark is part of the version; its checks go through the work, a stage at a time
        self.since_said = {}  # {"of": the notes' state, "since": what changed since the notes before, as said for them}

    # --- what is said ------------------------------------------------------------------------

    def _busy(self, s=None) -> bool:
        """Whether a move is being made, or a voice has not yet answered for the folder as it stands."""
        if self.making.locked():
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

    def _older_checks(self, s) -> list:
        """The checks whose code changed since the notes were written (a voice's, as voices.changed_since says; where timbers meet, as the kept key says): the notes may offer fewer moves than a look would now."""
        older = []
        for v in voices.due(s, voices.VOICES):
            try:
                if voices.changed_since(voices.answer_of(self.folder, v), voices.VOICES[v], self.folder):
                    older.append(str(v).split(".")[0])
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
        return hashlib.sha256(json.dumps([now, marks, busy, self.posted, self.model_ready(now), self.tries.mark, self.work.mark]).encode()).hexdigest()[:20], now, busy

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
        since = T.headline(found, seen, groups).get("since") if isinstance(seen, dict) and (seen.get("of") != of or seen.get("whose") != was) else None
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
        groups = T.stops(found)
        unanswered, echoes = groups.pop("unanswered", []), groups.pop("echoes", [])
        head = T.headline(found, None, groups) if hasattr(T, "headline") else None  # the designer's own count first, then costs, then who else is waited on
        line = head["line"] if head else T.stops_words(found, self.folder).splitlines()[0]
        since = self._since(found, groups, head) if head else None
        if not fresh:
            line = "These notes are of an earlier state of the folder (look runs the checks again). " + line
        elif found.get("unnumbered"):  # a move's own look: its cures are not numbered, so none can be tried or taken until a look numbers them
            k = sum(1 for n in found.get("notes") or [] for m in n.get("moves") or [] if isinstance(m, dict) and m.get("command"))
            line = (f"{k} move{'s are' if k != 1 else ' is'} offered but not yet numbered, so none shows below: Look again numbers them, to try or take. " if k else
                    "These notes are from the move's own look, which numbers no move: Look again to see the moves offered. ") + line
        if fresh and not found.get("unnumbered") and not busy and (older := self._older_checks(s)):  # a voice still answering is not older; a check changed since the notes is, and may offer more
            line = (f"These notes were made by older checks ({', '.join(older)}): Look again runs the checks as they are now, "
                    "and may offer moves not shown below. ") + line
        out_groups = [{"who": key, "title": group_title(key, words), "count": len(groups[key]), "rows": _rows(groups[key])} for key, words in T.STOPS if groups.get(key)]
        for g in out_groups:
            if g["who"] == "designer_cures_pending":  # the table's own group: the ways out of these are being looked for apart (they come by themselves), or a look looks for them
                judging = False
                with contextlib.suppress(AttributeError, OSError, ValueError, TypeError):
                    judging = bool(fresh and T._judging(self.folder, now))
                g["tail"] = PENDING_TAILS[judging]
        if groups.get("also_offered"):  # offers on things not open (a measure, a fine): said last, never counted as open
            out_groups.append({"who": "also_offered", "title": ALSO_OFFERED, "count": len(groups["also_offered"]), "rows": _rows(groups["also_offered"])})
        offers = {str(o["n"]): {"words": offer_words(o.get("words", ""), o.get("commands") or [o.get("command")]),"commands": o.get("commands") or [o.get("command")], "check": o.get("check"),
                       **({"unjudged": True} if o.get("unjudged") else {}), **({"tried_before": True} if o.get("tried_before") and not o.get("unjudged") else {}), **({"makes_noes": o["makes_noes"]} if o.get("makes_noes") else {})} for o in found.get("offers") or [] if o.get("n")}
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
            "state": now,
            "version": version,
            "busy": busy,
            "fresh": fresh,
            "stops": {"line": line, "since": since, "groups": out_groups, "echoes": len(echoes), "unanswered": [{"voice": u["voice"], "how": u["how"], "left_out": u["left_out"]} for u in unanswered]},
            "offers": offers,
            "wants": wants,
            "model": None,  # apart, at GET /model: fetched only when model_state changes
            "model_state": now,
            "model_ready": self.model_ready(now),
            "journal": [{"did": e.get("did"), "words": self.shown(T.did_words(e)), "by": e.get("by"), **({"at": e["at"]} if e.get("at") else {})} for e in T.journal(self.folder)[-JOURNAL_SHOWN:]],  # "at" left out where the journal does not hold it
            "answer": self.answer,
            "now": self.now,  # the last answer's tail as things to press (table.now_fields), or null
            "trying": self.tries.record(),  # the try in stages, or null
            "order": self._order(s, now),  # the order of putting up, from the assembly voice's kept answer, or null
            "work": self.work.said(now),  # what is being worked out and what waits behind it (one at a time), or null
        }
        record = json.loads(json.dumps(record).replace(json.dumps(self.resolved)[1:-1], json.dumps(str(self.folder))[1:-1]))  # no absolute path in anything said
        self.cache = {version: record}  # one kept: the last
        self.start_model(now)  # made apart, so /state never waits for it
        return record

    def model_ready(self, now: str) -> bool:
        with self.model_lock:
            return now in self.models

    def start_model(self, now: str) -> threading.Thread | None:
        """Begin making the model of the state `now` in a thread of its own, once a state; the one being made is given back."""
        with self.model_lock:
            if now in self.models:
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
            extra: dict = {}
            try:
                s = T.read(self.folder)
            except (T.TableError, structure.StructureError, OSError, ValueError) as error:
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
                self.models = {now: (record, extra)}

    def model(self) -> tuple[str, dict | None, dict]:
        """(the state id, the model as bower.model/1 (None where bower/model.py is not there), what is drawn beside it: handles, along, beds), waiting for it where it is being made."""
        while True:
            now = N.state(self.folder)
            making = self.start_model(now)
            if making is not None:
                making.join()
            with self.model_lock:
                if now in self.models:
                    return (now, *self.models[now])

    # --- what is done ------------------------------------------------------------------------

    def post(self, path: str, body: dict) -> dict:
        if path == "/ghost":  # changes nothing: never busy; waits only for the work, first among what waits
            of = N.state(self.folder)
            try:
                with self.work("drawing what the dragged move would change", SEEN, of=of, kind="ghost", short="drawing what it would change"):
                    what, _ = self.tries.what_of({"move": body.get("move")}, move_args)
                    return {"ok": True, "ghost": Y.ghost_of(self.folder, what), "state": N.state(self.folder)}  # the same ghost as /try's: every body that would change, of any kind
            except (Y.TryError, T.TableError, structure.StructureError) as error:
                return {"ok": False, "answer": self.shown(str(error)), "state": N.state(self.folder)}
        if path == "/try":  # changes nothing in the folder: begun in a thread, answered once the move is made on a copy for the ghost
            of = N.state(self.folder)
            label = f"offer {body.get('n')}" if "n" in body else "the move with a way out after it" if "cure" in body else f"\"{str(body.get('move') or '').strip()[:80]}\""
            try:
                with self.work(f"beginning the try of {label}: making it on a copy to draw what it would change", SEEN, of=of, kind="try", short="this try"):
                    if "cure" in body:  # the move on the card with one of the cures its try found, in order, on one copy: each cure's move guarded as a typed move is
                        what, words = self.tries.with_cure(body.get("try"), body.get("cure"), move_args)
                    else:
                        what, words = self.tries.what_of(body, move_args)
                    ghost = Y.ghost_of(self.folder, what)
                    current = self.tries.start(what, words)
            except (Y.TryError, T.TableError, structure.StructureError) as error:
                return {"ok": False, "answer": self.shown(str(error)), "state": N.state(self.folder)}
            return {"ok": True, "trying": current.id, "what": self.shown(words), "ghost": ghost, "state": N.state(self.folder)}
        if path == "/try/cancel":
            ok = self.tries.cancel(body.get("id"))
            return {"ok": ok, "answer": "Stopped." if ok else f"there is no try {body.get('id')} now", "state": N.state(self.folder)}
        if not self.making.acquire(blocking=False):
            raise Refused(409, "busy: a move is being made; ask again when it is done")
        notes_before = (N.read(self.folder) or {}).get("notes") or []
        said = None  # what the table's move gave back: {"now": the answer's tail as fields (table.now_fields)}
        work = contextlib.ExitStack()  # the move, its look and what is said of it, in the work: let go in `finally`, whatever is raised
        try:
            what_, short_, priority = post_words(path, body)
            work.enter_context(self.work(what_, priority, of=N.state(self.folder) if path == "/look" else None, kind="look" if path == "/look" else "move", short=short_))
            folder = str(self.folder)
            keep = body.get("keep") is True  # "keep it anyway": a take the checks would take back, made all the same
            if path == "/take" and "trying" in body:
                words = self.tries.take(body.get("trying"), keep=keep)
                said = {"now": self.tries.taken_now}
            elif path == "/take":
                n = self._number(body)
                self._still_offered(n, body.get("expect"))
                said, words = _quiet(lambda: T._made(folder, lambda: ("take", T.take_offers(folder, [n], by="hand", keep=keep)), False, 0.0))
            elif path == "/accept":  # a yes to costs, by their numbers in the last look (several as one change), with why if given
                numbers = body.get("n") if isinstance(body.get("n"), list) else [body.get("n")]
                if not numbers or len(numbers) > 200 or not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in numbers):
                    raise Refused(400, "accept takes the number of a cost, or a list of them, as the last look gave them")
                why = body.get("why")
                if why is not None and (not isinstance(why, str) or len(why) > 500 or any(c in why for c in "\r\n\0")):
                    raise Refused(400, "why is a line of words, at most 500 letters")
                said, words = _quiet(lambda: T._made(folder, lambda: ("accept", T.accept(folder, numbers if len(numbers) > 1 else numbers[0], why=(why or "").strip() or None, by="hand")), False, 0.0))
            elif path == "/unaccept":
                k = body.get("k")
                if not isinstance(k, int) or isinstance(k, bool) or k < 1:
                    raise Refused(400, "unaccept takes the number of a cost accepted")
                said, words = _quiet(lambda: T._made(folder, lambda: ("unaccept", T.unaccept(folder, k, by="hand")), False, 0.0))
            elif path == "/back":
                said, words = _quiet(lambda: T._made(folder, lambda: ("back", T.back(folder, by="hand")), False, 0.0))
            elif path == "/look":
                found = T.look(folder, wait_s=0.0, timeout_s=T._timeout_for(0.0), judge="apart")  # the offers judged in a process of their own; a later poll carries the verdicts
                words = T.for_the_page(T.stops_words(found, folder)) if hasattr(T, "for_the_page") else T.stops_words(found, folder)  # no command line for a person at the page
                said = {"now": T.now_fields(found, folder)} if hasattr(T, "now_fields") else None
            elif path == "/move":
                args = move_args(folder, body.get("move"))
                said, words = _quiet(lambda: T._made(folder, lambda: (args[0], T._move(args, by="hand")), False, 0.0))
            else:
                raise Refused(404, f"there is no {path}: the POSTs are /take, /try, /try/cancel, /ghost, /back, /look, /move, /accept and /unaccept")
            self.answer = self.shown(words)
            out = {"ok": True, "answer": self.answer}
            now = said.get("now") if isinstance(said, dict) else None
            if isinstance(now, dict):  # the answer's tail as things to press: the headline, the first offers, how many more, the costs and the ways out still being looked for
                out["now"] = json.loads(self.shown(json.dumps(now)))
            self.now, self.now_of = out.get("now"), N.state(self.folder)
            if path in ("/take", "/move", "/back"):  # what the move changed (a yes to a cost changes no note: its words say it), said as the try's card says it; the table's words stay in "answer"
                out["changes"] = json.loads(self.shown(json.dumps(Y.changes(notes_before, (N.read(self.folder) or {}).get("notes") or []))))
        except (Y.TryError, T.TableError, structure.StructureError, T.R.RecordError, T.BookError) as error:
            self.answer = self.shown(str(error))
            self.now = None
            out = {"ok": False, "answer": self.answer}
        finally:
            work.close()
            self.posted += 1
            self.making.release()
        out["state"] = N.state(self.folder)
        current = self.tries.current
        if current is not None and not current.done and current.of != out["state"]:  # a try of a state gone by is stopped: its voices and its copy with it
            self.tries.cancel(current.id)
        return out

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
  document.getElementById('busy').textContent = s.busy ? 'Still working: a voice has not answered yet.' : '';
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


def handler_for(live: Live):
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
            url = urlparse(self.path)
            query = parse_qs(url.query)
            try:
                live.host(self.headers)
                if url.path == "/":  # open: it holds nothing of the design
                    nonce = secrets.token_urlsafe(16)
                    self._send(200, page(nonce), "text/html", {"Content-Security-Policy": csp(nonce)})
                    return
                if url.path not in ("/state", "/model", "/taxa"):
                    raise Refused(404, f"there is no {url.path}: GET /, /state, /model or /taxa")
                live.token_given(self.headers, query)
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
                self._send(200, live.post(url.path, body))
            except Refused as error:
                self.close_connection = True  # a body left unread is not read as the next request
                self._send(error.status, {"ok": False, "answer": str(error)})

    return Handler


def serve(folder, port: int = PORT, token: str | None = None) -> tuple[ThreadingHTTPServer, Live]:
    """A server for one folder on 127.0.0.1 (port 0: any free one), not yet serving: call serve_forever on it."""
    live = Live(folder, port, token)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_for(live))
    live.port = server.server_address[1]
    return server, live


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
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
