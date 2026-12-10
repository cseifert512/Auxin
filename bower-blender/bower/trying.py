"""A try that answers in stages, for the page: the timbers a move changes drawn at once, then each check's answer as it comes.

A try at the table (`table.try_moves`) answers when every check has: a minute or more. Here the
same try is made on a copy in a thread of its own, and said a check at a time:

    ghost_of(folder, what)     every body the move would make or change, of any kind, and every one it takes away
                               (marked gone), made on a copy with no check and no voice: drawn while the checks are asked
    Tries(folder).start(what)  a try in a thread, on a copy; a newer try stops the one before it
    Tries.record()             what /state carries as "trying": each stage waiting, asking or said
    Tries.cancel(id)           stops it before its next check, stops any voice it started, removes its copy
    Tries.take(id)             makes the tried move in the folder itself, once the quick stages have said

The stages, quickest and likeliest to say no first: where timbers meet, room, the maker's, then
how it stands (and the order of putting up), the plants, the sun, what the planting gives, what it
is for, and the maker's send last. The checks are the ones `table.look` runs, called the same way;
the voices are asked as `voices.start` asks them, in processes this module holds, so a cancel can
stop them. Not asked in a try: whether a gardener can reach every tie, how a module travels, the
neighbours and the counts (a look after the move asks them). bower/serve.py calls it for /try,
/try/cancel and /take {"trying"}.
"""

from __future__ import annotations

import contextlib
import io
import hashlib
import json
import shlex
import shutil
import tempfile
import threading
import time
from pathlib import Path

from . import structure
from . import notes as N
from . import table as T
from . import voices

QUICK = ("meetings", "room", "making")  # once these have said, the move may be taken
VOICE_MOST_S = 600.0  # how long a voice may take in a try before it is stopped and said not to have answered
SHOWN_MOST = 6  # notes that came or went, said by name in each stage; the rest counted
STAGES = (  # (check, title, the voices it waits for)
    ("meetings", "Where timbers meet", ()),
    ("room", "Room", ()),
    ("making", "The maker's", ()),
    ("standing", "How it stands", ("standing", "standing.would", "assembly")),
    ("plants", "The plants", ("plants",)),
    ("sun", "Sun", ("sun",)),
    ("gives", "What it gives", ("gives",)),
    ("wants", "What it is for", ()),
    ("cures", "Looking for cures", ()),  # only where meetings and room can answer without their cures first (cures=False)
    ("making.send", "The maker's send", ()),
)
UNLOOKED = "a cure has not been looked for yet"
NOT_ASKED = {"care.reach": "whether a gardener can reach each thing to be tended", "counts": "the counts of pieces and plants"}  # checks a try does not ask: a look after the move asks them
OLDER_WORDS = "Some rows set the move against the folder's last look, made by older checks than these (marked *): what came and went there may be the checks' change, not the move's. Look again for a fair before."
OLDER_UNKNOWN_WORDS = "Some rows (marked *) set the move against the folder's last look, which keeps no mark of which checks made it: it may be older than these, and what came and went there the checks' change, not the move's. Look again for a fair before."
NOT_ASKED_WORDS = "A try does not ask " + " or ".join(NOT_ASKED.values()) + ": a look after the move does."  # said beside a quick no, so a no without a cure never reads as one that has none


def _takes(function, name: str) -> bool:
    """Whether a check takes this keyword (meetings and room take `cures` once their builders give it)."""
    import inspect

    try:
        return name in inspect.signature(function).parameters
    except (TypeError, ValueError):
        return False


def cures_apart() -> bool:
    """Whether the cures of where timbers meet can be asked after the answer, as a stage of their own."""
    return _takes(T.meetings.at_table, "cures")


class TryError(Exception):
    """A try refused, or a take refused, said in words."""


# --- the ghost ---------------------------------------------------------------------------------


def _made_on(folder, scratch, what) -> None:
    """Each move made on the scratch copy, as `table.trying` makes it (an offer's folder word is never used: the copy stands in)."""
    for command, offer in T._commands_for(folder, what):
        for one in (offer or {}).get("commands") or [command]:
            args = T._command_args(folder, one, offered=offer is not None)
            T._move([args[0], str(scratch)] + list(args[2:]))


GONE_TINT = [0.85, 0.35, 0.3]  # what a move would take away, drawn faint in this tint beside the blue of what it makes


def _body_key(b: dict) -> str:
    """A body told apart by where it is: its positions and faces, hashed (two bodies of one id that differ by a micron differ)."""
    return hashlib.sha1(json.dumps([[round(float(v), 6) for v in b.get("positions") or []], list(b.get("indices") or [])], separators=(",", ":")).encode()).hexdigest()


def ghost_of(folder, what, before_model: dict | None = None) -> dict:
    """What these moves would change, as bower.model/1, made on a scratch copy with no check and no voice: every body of the tried copy's model that is not
    in the folder's or differs from it, of any kind (a box, a route, a cable, a plant as much as a timber), and every body gone, marked "gone": true and
    tinted. Bodies are matched by id and by a hash of their positions, never by kind. With "lines" (the timbers changed), "gone" (the ids) and "made_s".
    `before_model` is the folder's model where one is already made (bower.model/1). Refused, in words (TryError), where the table refuses the move."""
    from . import model

    began = time.perf_counter()
    folder = Path(folder)
    s = T.read(folder)
    scratch = Path(tempfile.mkdtemp(prefix="bower-ghost-")) / s.name
    try:
        scratch.mkdir()
        for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE):
            shutil.copyfile(folder / name, scratch / name)
        try:
            _made_on(folder, scratch, list(what))
        except (T.TableError, structure.StructureError) as error:
            raise TryError(str(error).replace(str(scratch), str(folder))) from None
        was = (before_model or {}).get("bodies") if before_model and not before_model.get("error") else None
        if was is None:
            was = model.as_json(model.bodies(s))["bodies"]
        now = model.as_json(model.bodies(T.read(scratch)))["bodies"]
        keys = {(b.get("id"), _body_key(b)) for b in was}
        here = {b.get("id") for b in now}
        made = [b for b in now if (b.get("id"), _body_key(b)) not in keys]
        gone = [{**b, "gone": True, "color": GONE_TINT} for b in was if b.get("id") not in here]
        record = model.as_json([])
        record["bodies"] = made + gone
        record["lines"] = [b["id"] for b in made if b.get("kind") == "timber"]
        record["gone"] = [b["id"] for b in gone]
        record["made_s"] = round(time.perf_counter() - began, 3)
        return record
    finally:
        shutil.rmtree(scratch.parent, ignore_errors=True)


# --- one try -------------------------------------------------------------------------------------


def _counts(notes: list) -> dict:
    return {w: sum(1 for n in notes if n.get("says") == w) for w in ("no", "costs", "unknown", "fine")}


def _key(n: dict) -> tuple:
    """Which note a note is, by the table's own rule (table.note_key: check, kind, what it is about in any order, year; never its words), so the card and `take` never disagree."""
    return T.note_key(n)


def _figures_of(n: dict) -> list:
    return T._FIGURE.findall(T._first_sentence(str(n.get("text", ""))))


def _paired(before: list, after: list) -> tuple[list, list, list]:
    """(came, went, changed): notes matched by table.note_key, in order where several share one; a matched note whose answer or figures moved is changed, (before, after); one whose words alone moved is the same note, not shown."""
    was: dict = {}
    for n in before:
        was.setdefault(_key(n), []).append(n)
    came, changed = [], []
    for n in after:
        mine = was.get(_key(n))
        if not mine:
            came.append(n)
            continue
        old = mine.pop(0)
        if old.get("says") != n.get("says") or _figures_of(old) != _figures_of(n):
            changed.append((old, n))
    went = [n for left in was.values() for n in left]
    # a note whose answer alone moved (costs to no, unknown to fine) is one note: paired by table.note_key with its answer set aside, which a note with no kind of its own falls back on
    spare: dict = {}
    for n in went:
        spare.setdefault(T.note_key({**n, "says": "note"}), []).append(n)
    still = []
    for n in came:
        mine = spare.get(T.note_key({**n, "says": "note"}))
        if mine:
            changed.append((mine.pop(0), n))
        else:
            still.append(n)
    paired = {id(a) for a, _ in changed}
    return still, [n for n in went if id(n) not in paired], changed


RANK = {"fine": 0, "costs": 1, "unknown": 2, "no": 3}  # how pressing an answer is: a note moving up is worse, down better


def _changed_words(old: dict, new: dict) -> str:
    """A matched note that moved, in the table's words for a standing note (table._how_changed): "stays: [no] S11, B1, P2: 24 mm where it was 27 mm"."""
    about = ", ".join(new.get("about") or [])
    head = f"[{new.get('says')}] " + (f"{about}: " if about else "")
    if old.get("says") == new.get("says"):
        return f"stays: {head}{T._how_changed(old.get('text', ''), new.get('text', ''))}"
    way = "worse" if RANK.get(new.get("says"), 0) > RANK.get(old.get("says"), 0) else "better"
    how = T._how_changed(old.get("text", ""), new.get("text", ""))
    return f"{way}: now {new.get('says')}, was {old.get('says')}: " + (f"{about}: " if about else "") + (how[len("now: "):] if how.startswith("now: ") else how if how != "its words the same" else T._first_sentence(new.get("text", "")))


def _words(n: dict) -> str:
    about = ", ".join(n.get("about") or [])
    return f"[{n.get('says')}] " + (f"{about}: " if about else "") + T._first_sentence(str(n.get("text", "")))


def _listed(notes: list) -> list:
    shown = [_words(n) for n in notes[:SHOWN_MOST]]
    return shown + ([f"and {len(notes) - SHOWN_MOST} more"] if len(notes) > SHOWN_MOST else [])



def changes(before: list, after: list) -> dict:
    """What a move made changed in the notes, as the try's card says it: came, went, and "stays" with the figures that moved (words alone moved: not shown)."""
    waiting = sorted({n.get("voice") for n in after if isinstance(n, dict) and n.get("unanswered") and n.get("voice")})
    plain = lambda notes: [n for n in notes if isinstance(n, dict) and not n.get("unanswered")]  # a voice still working is not a change of the move's: said apart, as waiting
    came, went, changed = _paired(plain(before), plain(after))
    came = [n for n in came if n.get("says") != "fine"]
    went = [n for n in went if n.get("says") != "fine"]
    changed = [(a, b) for a, b in changed if "fine" not in (a.get("says"), b.get("says")) or a.get("says") != b.get("says")]
    return {"came": _listed(came), "went": _listed(went), "changed": [_changed_words(a, b) for a, b in changed[:SHOWN_MOST]] + ([f"and {len(changed) - SHOWN_MOST} more"] if len(changed) > SHOWN_MOST else []), "waiting": waiting}

class Try:
    """One try in a thread of its own, on a copy of the folder. Read its record(); stop it with cancel()."""

    def __init__(self, folder, what: list, words: str, number: int, registry: dict | None = None, book=None, changed=None):
        self.folder = Path(folder)
        self.what, self.words = list(what), words
        self.id = f"try-{number}"
        self.began = time.time()
        self.of = N.state(self.folder)
        self.registry = voices.VOICES if registry is None else registry
        self.book = book
        self.changed = changed or (lambda: None)
        self.stopping = threading.Event()
        self.lock = threading.Lock()
        self.stages: list[dict] = []
        self.quick_done = self.done = self.cancelled = False
        self.would_keep = None
        self.answer = ""
        self.scratch: Path | None = None
        self.jobs: dict = {}  # the voices it started, as voices.start gives them
        self.harvest: dict = {}  # the kept answers of the copy (file name -> bytes), for take
        self.touched: set = set()
        found = N.read(self.folder) or {"notes": []}
        self.before = [n for n in found.get("notes") or [] if isinstance(n, dict)]
        self.before_fresh = bool(found.get("of")) and N.fresh(self.folder, found)
        try:  # the folder's last look was made by older checks where the key it kept for where timbers meet (every source and book in it) is not the key these checks would make now
            kept0 = T._Kept(self.folder, line_ids=[m.id for m in T.read(self.folder).lines])
            had = (kept0.store.get("meetings") or {}).get("key")
            self.code_newer = had != kept0.key("meetings") and bool(self.before)
            self.older_words = OLDER_WORDS if had else OLDER_UNKNOWN_WORDS
        except (OSError, ValueError, T.TableError, structure.StructureError):
            self.code_newer, self.older_words = False, OLDER_WORDS
        self.thread = threading.Thread(target=self._run, daemon=True)

    # what is said

    def shown(self, text: str) -> str:
        text = str(text)
        if self.scratch is not None:
            text = text.replace(str(self.scratch), str(self.folder))
        return text

    def record(self) -> dict:
        with self.lock:
            out = {"id": self.id, "what": self.words, "since_s": round(time.time() - self.began, 1), "of": self.of,
                   "stages": json.loads(json.dumps(self.stages)), "quick_done": self.quick_done, "done": self.done,
                   "would_keep": self.would_keep, "answer": self.answer, "before_fresh": self.before_fresh, "not_asked": NOT_ASKED_WORDS}
            if self.cancelled:
                out["cancelled"] = True
            if any(st.get("older") for st in self.stages):
                out["older"] = self.older_words
        return out  # every word in it was put through shown() as it was said: the copy is never named

    def _set(self, check: str, **what) -> None:
        with self.lock:
            for stage in self.stages:
                if stage["check"] == check:
                    stage.update(what)
        self.changed()

    def _older(self, check: str, voices_of=()) -> bool:
        """Whether the folder's notes for this stage were made by older code than the try's (a builder changed a check, or a voice, since the folder's last look)."""
        if voices_of:
            return any(voices.changed_since(voices.answer_of(self.folder, v), self.registry[v]) for v in voices_of if v in self.registry)
        return self.code_newer

    def _said(self, check: str, checks: list, notes: list, failed: str | None = None, **more) -> None:
        """A stage said: its notes set against the folder's notes of the same checks (only those asked here: what a try leaves out is never a change), each note matched by what it is about, not by its words."""
        ids = {c.get("id") for c in checks if isinstance(c, dict)} | {n.get("check") for n in notes}
        before = [n for n in self.before if n.get("check") in ids]
        unasked = [n for n in notes if (n.get("figures") or {}).get("from") in NOT_ASKED]  # a want resting on a check a try does not ask: neither came nor went
        notes_ = [n for n in notes if n not in unasked]
        before = [n for n in before if (n.get("figures") or {}).get("from") not in NOT_ASKED]
        came, went, changed = _paired(before, notes_)
        came = [n for n in came if n.get("says") != "fine"]
        went = [n for n in went if n.get("says") != "fine"]
        changed = [(a, b) for a, b in changed if "fine" not in (a.get("says"), b.get("says")) or a.get("says") != b.get("says")]
        extra = {"failed": self.shown(failed)} if failed else {}
        voices_of = next((v for c, _, v in STAGES if c == check), ())
        older = self._older(check, voices_of)
        if older and self.touched:  # against an older before, what came and went about things the move did not touch is the checks' change, not the move's: counted, not listed
            mine = lambda n: any(a.split(".")[0] in self.touched for a in n.get("about") or [])  # T3.start.foot is about T3
            aside = [n for n in came + went if not mine(n)] + [b for a, b in changed if not mine(b)]
            came, went, changed = [n for n in came if mine(n)], [n for n in went if mine(n)], [(a, b) for a, b in changed if mine(b)]
            if aside:
                extra["aside"] = f"and {len(aside)} more about what the move did not touch, likely the checks' change since the last look"
        if unasked:
            extra["not_asked"] = self.shown(f"{len(unasked)} rest on a check a try does not ask: " + ", ".join(sorted({a for n in unasked for a in n.get("about") or []})))
        self._set(check, state="said", before=_counts(before), after=_counts(notes_), came=[self.shown(x) for x in _listed(came)], went=[self.shown(x) for x in _listed(went)],
                  changed=[self.shown(_changed_words(a, b)) for a, b in changed[:SHOWN_MOST]] + ([f"and {len(changed) - SHOWN_MOST} more"] if len(changed) > SHOWN_MOST else []), **extra, **more)
        if older:
            self._set(check, older=True)  # said once, at the card's foot (OLDER_WORDS)
            return  # no `take` judgement from a before that is not this code's
        new, _ = T.noes_set_against(before, notes_)  # the table's own rule for a new no: what `take` judges by
        theirs = [n for n in new if set(n.get("about") or []) & self.touched]
        if theirs and self.would_keep is not False:
            with self.lock:
                self.would_keep = False
                self.answer = self.shown(f"`take` would take it back: after it, {len(theirs)} new no of what it touched ({check}): " + " ".join(_listed(theirs)[:3]))
            self.changed()

    def cancel(self) -> None:
        """Stop before the next check; the thread stops its voices and removes its copy as it leaves."""
        self.cancelled = True
        self.stopping.set()
        self._stop_voices()

    def _stop_voices(self) -> None:
        for job in list(self.jobs.values()):
            process = job.get("process")
            if process is not None and process.poll() is None:
                with contextlib.suppress(OSError):
                    process.kill()
            reader = job.get("reader")
            if reader is not None:
                reader.join(5.0)

    def _harvest(self) -> dict:
        """The copy's kept answers (each check's, each voice's), to be laid in the folder when the move is taken, so the look after it asks nothing already answered."""
        out = {}
        if self.scratch is None:
            return out
        names = list(T.KEPT_FILES) + [p.name for p in self.scratch.glob("voice.*.json")]
        for name in names:
            with contextlib.suppress(OSError):
                out[name] = (self.scratch / name).read_bytes()
        return out

    # the work

    def _run(self) -> None:
        told = {}
        try:
            with T.trying(self.folder, self.what, told) as scratch:
                self.scratch = scratch
                self._stages(scratch, told)
                self.harvest = self._harvest()
        except Exception as error:  # noqa: BLE001 - a try that breaks is said, and the server goes on
            with self.lock:
                self.answer = self.shown(f"the try stopped: {error}")
        finally:
            self._stop_voices()
            with self.lock:
                self.done = True
                if self.would_keep is None and not self.cancelled and not self.answer:
                    self.would_keep = True
                for stage in self.stages:
                    if stage["state"] != "said":
                        stage["state"] = "not asked"
            self.changed()

    def _stages(self, scratch: Path, told: dict) -> None:
        if told["refused"]:
            with self.lock:
                self.answer, self.would_keep = self.shown(" ".join(told["refused"])), False
            return
        if told["faulty"]:
            with self.lock:
                self.answer, self.would_keep = self.shown("`take` would take it back at once: it would leave the description faulty (" + "; ".join(f for n in told["faulty"].values() for f in n) + ")."), False
        self.touched = {t for n in told["touched"].values() for t in n}
        s = T.read(scratch)
        due = voices.due(s, self.registry)
        book = self.book if self.book is not None else T.book_of_making()
        apart = cures_apart()
        here = [(c, t, v) for c, t, v in STAGES if (not v or any(x in due for x in v)) and (c != "wants" or s.wants) and (c != "cures" or apart)]
        with self.lock:
            self.stages = [{"check": c, "title": t, "state": "waiting", "before": None, "after": None, "came": [], "went": []} for c, t, _ in here]
        self.changed()
        if self.stopping.is_set():
            return
        self.jobs = voices.start(scratch, {v: due[v] for v in due}, s)  # asked at once, in processes held here: they answer while the checks below are made
        kept = T._Kept(scratch, line_ids=[m.id for m in s.lines])
        book_key = None if book is None else [book.name, sorted((k, repr(v)) for k, v in book.figures.items())]
        said: dict = {}  # each check's notes as last said: the cures stage says meetings and room again, whole

        def everything():
            return [n for notes in said.values() for n in notes]

        def run(check, ask, into=None):
            if self.stopping.is_set():
                return False
            self._set(check, state="asking")
            checks, notes = ask()
            said[into or check] = notes
            self._said(check, checks, notes)
            return True

        def unlooked(check):  # beside a quick no: what has not been looked for yet
            noes = [n for n in said.get(check, []) if n.get("says") == "no"]
            if noes:
                self._set(check, pending=f"{len(noes)} no: {UNLOOKED} (see looking for cures, below)")

        def making_check():
            if book is None:
                return T._no_book(s)[:2]
            return kept("making", lambda: T.making.check(s, book, folder=scratch), extra=book_key)[:2]

        room_apart = apart and _takes(T.room.check, "cures")
        met_now: dict = {}

        def _with_blocks(answer):  # the neighbours, as the look asks them, with room: what a want of distance reads
            if T.blocks_check is not None and s.blocks:
                more = kept("blocks", lambda: T.blocks_check(s, scratch))
                return answer[0] + more[0], answer[1] + more[1]
            return answer

        def _meetings_quick():
            out = T.meetings.at_table(s, scratch, cures=False)
            met_now["met"] = out[3]
            return out[:2]
        def _meetings_whole():
            out = kept("meetings", lambda: T.meetings.at_table(s, scratch))
            met_now["met"] = out[3]
            return out[:2]

        quick = {"meetings": _meetings_quick if apart else _meetings_whole,
                 "room": lambda: _with_blocks((T.room.check(s, scratch, tried=False, cures=False)[:2]) if room_apart else kept("room", lambda: T.room.check(s, scratch, tried=False), extra=False)[:2]),
                 "making": making_check}
        for check in QUICK:
            if not run(check, quick[check]):
                return
        if apart:
            unlooked("meetings")
            if room_apart:
                unlooked("room")
        with self.lock:
            self.quick_done = True
        self.changed()
        if apart:  # in this process, while the voices answer apart: the cures, each tried, as a stage of its own
            def cures():
                met = kept("meetings", lambda: T.meetings.at_table(s, scratch))
                rm = kept("room", lambda: T.room.check(s, scratch, tried=False), extra=False) if room_apart else ([], said.get("room", []), {})
                neighbours = [n for n in said.get("room", []) if str(n.get("check", "")).startswith("site.")]  # the neighbours, asked with room: kept for the wants
                said["meetings"], said["room"] = met[1], rm[1] + [n for n in neighbours if n not in rm[1]]
                return met[0] + rm[0], met[1] + rm[1]
            if not run("cures", cures, into="cures"):
                return
            said.pop("cures", None)
            cured = sum(1 for n in said["meetings"] + said["room"] if n.get("says") == "no" and n.get("moves"))
            noes = sum(1 for n in said["meetings"] + said["room"] if n.get("says") == "no")
            self._set("cures", cured=f"{cured} of {noes} no have a cure to offer" if noes else "no no to cure")
            for check in ("meetings", "room"):
                self._set(check, pending=None)
        if book is not None and T.MORE_MAKING and callable(T.MORE_MAKING[0]):  # in this process, while the voices answer apart
            def send_and_travel():  # with how each module travels, as the look asks it: what a want of the largest piece reads
                send = kept("making.send", lambda: T.MORE_MAKING[0](s, book, scratch), extra=book_key)
                trav = kept("travel", lambda: T.travel.check(s, T.travel.book(T._book_path("travel.json", T.TRAVEL_BOOK_VARIABLE)), met_now.get("met"), folder=scratch))
                return send[0] + trav[0], send[1] + trav[1]
            if not run("making.send", send_and_travel):
                return
        elif any(st["check"] == "making.send" for st in self.stages):
            self._set("making.send", state="said", failed="no book of making figures in this checkout")
        kept.save()
        now = N.state(scratch)
        left = [(c, v) for c, _, v in here if v]
        while left:
            if self.stopping.is_set():
                return
            voices.collect(scratch, self.jobs, wait=False, timeout_s=VOICE_MOST_S)
            for c, v in list(left):
                mine = [x for x in v if x in due]
                if any(x in self.jobs for x in mine):
                    self._set(c, state="asking")
                    continue
                checks, notes, failed, asked, missing = [], [], [], [], []
                for x in mine:  # each voice asked whole, as a look asks it (its own command, its every check): what it answered, how long it took, and any check it answered for the folder and not here
                    answer = voices.answer_of(scratch, x) or {}
                    if answer.get("of") == now and not answer.get("failed") and not voices._out_of_shape(x, answer):
                        checks += answer["checks"]
                        notes += [{"figures": {}, "rests_on": [], "moves": [], **n} for n in answer["notes"]]
                        took = answer.get("took_s")
                        asked.append(f"{x}: {len(answer['checks'])} checks" + (f" in {took:.0f} s" if isinstance(took, (int, float)) else ""))
                        was = {c.get("id") for c in ((voices.answer_of(self.folder, x) or {}).get("checks") or []) if isinstance(c, dict)}
                        missing += sorted(was - {c.get("id") for c in answer["checks"]})
                    else:
                        failed.append(f"the {x} voice did not answer: {answer.get('failed') or 'nothing came'}")
                if c == "sun" and T.places_check is not None and s.places:
                    more = T.places_check(s)
                    checks, notes = checks + more[0], notes + more[1]
                said[c] = notes
                self._said(c, checks, notes, "; ".join(failed) or None, asked="asked whole, as a look asks: " + "; ".join(asked) if asked else None,
                           **({"unanswered": "answered for the folder, not here: " + ", ".join(missing)} if missing else {}))
                left.remove((c, v))
            if left:
                time.sleep(0.1)
        if s.wants and T.wants_module is not None:
            run("wants", lambda: T.wants_module.check(s, everything(), scratch)[:2])
        elif s.wants:
            self._set("wants", state="said", failed="bower/wants.py is not in this checkout")


# --- the tries of one folder --------------------------------------------------------------------


class Tries:
    """The one try of a folder at a time: a newer one stops the one before it."""

    def __init__(self, folder, registry: dict | None = None, book=None):
        self.folder = Path(folder)
        self.registry, self.book = registry, book
        self.current: Try | None = None
        self.count = 0
        self.mark = 0  # moves on as anything said changes: part of /state's version
        self.lock = threading.Lock()

    def _changed(self) -> None:
        self.mark += 1

    def what_of(self, body: dict, move_args=None) -> tuple[list, str]:
        """(the moves, as the table tries them; the words said) for {"n"} or {"move"}; refused in words."""
        if "n" in body:
            n = body.get("n")
            if isinstance(n, str) and n.strip().isdigit():
                n = int(n)
            if not isinstance(n, int) or isinstance(n, bool):
                raise TryError("an offer is tried by its number: {\"n\": 3}")
            return [n], f"offer {n}"
        if move_args is None:
            raise TryError("a move is tried as {\"move\": \"nudge B1 0 0 0.05 0\"}")
        args = move_args(str(self.folder), body.get("move"))
        words = " ".join(shlex.quote(a) for a in [args[0]] + list(args[2:]))
        return [words], words

    def start(self, what: list, words: str) -> Try:
        T._commands_for(self.folder, what)  # refused, in words, before any thread is begun
        with self.lock:
            if self.current is not None:
                self.current.cancel()
            self.count += 1
            self.current = Try(self.folder, what, words, self.count, self.registry, self.book, self._changed)
            self.current.thread.start()
        self._changed()
        return self.current

    def cancel(self, try_id) -> bool:
        with self.lock:
            if self.current is None or self.current.id != try_id:
                return False
            self.current.cancel()
        self._changed()
        return True

    def record(self) -> dict | None:
        current = self.current
        return None if current is None else current.record()

    def take(self, try_id, by: str = "hand") -> str:
        """Make the tried move in the folder itself, as /move or /take makes it, and give back what was said.
        Refused, in words, before its quick stages have said, or where the folder has changed since it was tried."""
        current = self.current
        if current is None or current.id != try_id:
            raise TryError(f"there is no try {try_id} now: a newer one, or none, is on the card")
        if current.cancelled:
            raise TryError(f"{try_id} was cancelled: try it again")
        if not current.quick_done:
            raise TryError("not yet: where timbers meet, room and the maker's have not all said")
        if N.state(self.folder) != current.of:
            raise TryError("the folder has changed since this was tried: try it again")
        if current.would_keep is False and current.answer.startswith("Move 1 was refused"):
            raise TryError(current.answer)
        harvest = current.harvest or current._harvest()
        waiting = [st["title"] for st in current.record()["stages"] if st["state"] != "said"]
        current.cancel()
        kept = {}
        for name, data in harvest.items():  # laid in before the move, so the look after it finds them; put back if the move is refused
            path = self.folder / name
            kept[name] = path.read_bytes() if path.exists() else None
            text = data.decode("utf-8", "replace")
            if current.scratch is not None:
                text = text.replace(json.dumps(str(current.scratch))[1:-1], json.dumps(str(self.folder))[1:-1]).replace(str(current.scratch), str(self.folder))
            part = path.with_name(name + ".part")
            part.write_bytes(text.encode("utf-8"))
            structure._put_in_place(part, path)
        folder = str(self.folder)
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed):
                n = current.what[0]
                if isinstance(n, int):
                    T._made(folder, lambda: ("take", T.take_offers(folder, [n], by=by)), False, 0.0)
                else:
                    args = T._command_args(folder, T._whole_command(folder, n))
                    T._made(folder, lambda: (args[0], T._move(args)), False, 0.0)
        except (T.TableError, structure.StructureError):
            for name, data in kept.items():
                path = self.folder / name
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(data)
            raise
        words = printed.getvalue().rstrip("\n")
        if waiting:
            words = f"Taken before these had answered: {', '.join(waiting)}.\n" + words
        return words
