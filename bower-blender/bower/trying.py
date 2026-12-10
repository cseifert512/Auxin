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
import re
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
MOVED_MOST = 60  # notes whose answer or figures moved, kept whole for the card's "What changed" (the page shows a handful, the rest one click away)
CURES_MOST = 3  # the cures shown under one row that came
CURED = ("no", "unknown")  # the rows that came whose cures are shown, and tried with the move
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


def no_work(*_, **__):
    """Where no server holds the work one at a time (a try made from code alone): nothing to wait for."""
    return contextlib.nullcontext()


TRYING_PRIORITY = 1  # serve.TRYING: a try's checks go after the model, the ghost and a move, before a look


# --- the ghost ---------------------------------------------------------------------------------


def _made_on(folder, scratch, what) -> None:
    """Each move made on the scratch copy, as `table.trying` makes it (an offer's folder word is never used: the copy stands in)."""
    for command, offer in T._commands_for(folder, what):
        for one in (offer or {}).get("commands") or [command]:
            args = T._command_args(folder, one, offered=offer is not None)
            T._move([args[0], str(scratch)] + list(args[2:]))


GONE_TINT = [0.85, 0.35, 0.3]  # what a move would take away, drawn faint in this tint beside the violet of what it makes


def _body_key(b: dict) -> str:
    """A body told apart by where it is: its positions and faces, hashed (two bodies of one id that differ by a micron differ)."""
    return hashlib.sha1(json.dumps([[round(float(v), 6) for v in b.get("positions") or []], list(b.get("indices") or [])], separators=(",", ":")).encode()).hexdigest()


BED_MARKER_M = (0.15, 0.15)  # a bed with no plant yet, drawn as the model draws a plant's marker at its bed: across, up


def bed_body(bed: dict, bid: str | None = None) -> dict | None:
    """A bed's marker as a body of bower.model/1, of kind "plant" and of the bed (as the model draws a planted bed's), for a bed the model draws nothing at."""
    at = bed.get("at_m") if isinstance(bed, dict) else None
    if not isinstance(at, (list, tuple)) or len(at) < 3:
        return None
    x, y, z = (float(v) for v in at[:3])
    a, h = BED_MARKER_M
    x0, y0, x1, y1, z1 = x - a / 2, y - a / 2, x + a / 2, y + a / 2, z + h
    return {"id": bid or f"{bed['id']}:bed", "kind": "plant", "of": bed["id"], "color": [0.55, 0.42, 0.3],
            "positions": [x0, y0, z, x1, y0, z, x1, y1, z, x0, y1, z, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1],
            "indices": [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7]}


def _planted(before, after, now: list, made: list) -> dict:
    """Each plant a move plants or changes ({"id", "bed", "climbs"}), and the bodies that show where it goes: its bed's marker and what it climbs, as they are
    after the move, of no one year (marked "context"), those already in the ghost left out. The plant's own leaves come from the plants' check, not drawn here."""
    was = {p.get("id"): p for p in before.plants if isinstance(p, dict)}
    plants = [p for p in after.plants if isinstance(p, dict) and was.get(p.get("id")) != p]
    have = {b.get("id") for b in made}
    out, seen = [], set()
    beds = {b.get("id"): b for b in after.beds if isinstance(b, dict)}

    def put(body):
        if body is None or body.get("id") in have or body.get("id") in seen:
            return
        seen.add(body["id"])
        out.append({k: v for k, v in body.items() if k not in ("year", "from", "until")} | {"context": True})
    for p in plants:
        marker = next((b for b in now if b.get("kind") == "plant" and b.get("of") == p.get("bed")), None)
        put({**marker, "id": f"{p.get('bed')}:bed"} if marker else bed_body(beds[p["bed"]]) if p.get("bed") in beds else None)
        for c in p.get("climbs") or []:
            put(next((b for b in now if b.get("id") == c), None))
    return {"plants": [{k: p[k] for k in ("id", "taxon", "bed", "climbs") if k in p} for p in plants], "bodies": out}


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
        planted = _planted(s, T.read(scratch), now, made)  # a plant new or changed draws nothing of its own until the plants' check answers: its bed and what it climbs are drawn
        record["bodies"] = made + gone + planted["bodies"]
        record["lines"] = [b["id"] for b in made if b.get("kind") == "timber"]
        record["gone"] = [b["id"] for b in gone]
        record["plants"] = planted["plants"]
        record["made_s"] = round(time.perf_counter() - began, 3)
        return record
    finally:
        shutil.rmtree(scratch.parent, ignore_errors=True)


# --- one try -------------------------------------------------------------------------------------


def _counts(notes: list) -> dict:
    return {w: sum(1 for n in notes if n.get("says") == w) for w in ("no", "costs", "unknown", "fine")}


def _heard(answer: dict | None, of: str) -> bool:
    """Whether a voice's answer about the folder is of its present state and whole: a before the try can be set against."""
    return bool(answer) and answer.get("of") == of and not answer.get("failed") and isinstance(answer.get("notes"), list)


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
    went = [n for n in went if id(n) not in paired]
    # a note asked by newer checks carries a kind of its own where the folder's older note had only its short name: table.note_key keys one by its kind and the
    # other by its short, so the same note would be listed as came and went. Matched here by its short name (its check, about and year the same), never by its words
    loose: dict = {}
    for n in went:
        if _loose_key(n):
            loose.setdefault(_loose_key(n), []).append(n)
    came = []
    for n in still:
        mine = loose.get(_loose_key(n)) if _loose_key(n) else None
        if mine:
            old = mine.pop(0)
            paired.add(id(old))
            if old.get("says") != n.get("says") or _figures_of(old) != _figures_of(n):
                changed.append((old, n))
        else:
            came.append(n)
    return came, [n for n in went if id(n) not in paired], changed


def _loose_key(n: dict) -> tuple | None:
    """A note by its check, what it is about, its year and its short name, its own kind and group set aside (an older look gave neither): None where it has no short name."""
    short = n.get("short")
    if not isinstance(short, str) or not short:
        return None
    return (n.get("check"), tuple(sorted(str(a) for a in n.get("about") or [])), n.get("phase"), short.strip().lower())


def _has_cure(n: dict) -> bool:
    """Whether a note offers a move to take (a command), not only words."""
    return any(isinstance(m, dict) and (m.get("command") or m.get("commands")) for m in n.get("moves") or [])


RANK = {"fine": 0, "costs": 1, "unknown": 2, "no": 3}  # how pressing an answer is: a note moving up is worse, down better


def _changed_words(old: dict, new: dict) -> str:
    """A matched note that moved, in the table's words for a standing note (table._how_changed): "stays: [no] S11, B1, P2: 24 mm where it was 27 mm"."""
    about = ", ".join(new.get("about") or []) or str(new.get("check") or "").split(".")[-1].replace("_", " ")  # a note about no one thing is named by what it judges ("wind")
    head = f"[{new.get('says')}] " + (f"{about}: " if about else "")
    how = T._how_changed(old.get("text", ""), new.get("text", ""))
    if how.startswith("now: "):
        how = "now: " + unnamed(how[len("now: "):], new.get("about"))
    if old.get("says") == new.get("says"):
        return f"stays: {head}{how}"
    way = "worse" if RANK.get(new.get("says"), 0) > RANK.get(old.get("says"), 0) else "better"
    return f"{way}: now {new.get('says')}, was {old.get('says')}: " + (f"{about}: " if about else "") + (how[len("now: "):] if how.startswith("now: ") else how if how != "its words the same" else unnamed(T._first_sentence(new.get("text", "")), new.get("about")))


def unnamed(text: str, about) -> str:
    """A note's words without the names the row already gives at their head: "S12: its fixing is not stated" under "S12:" reads "its fixing is not stated"."""
    names = sorted({str(a) for a in about or [] if a}, key=len, reverse=True)
    text = str(text)
    if names:  # "P3.c1, B2.c1 and S11: each has..." under "P3.c1, B2.c1, S11:" reads "each has..."
        one = "(?:" + "|".join(re.escape(a) for a in names) + ")"
        listed = re.match(rf"{one}(?:(?:, and |, | and ){one})+: (?=\S)", text)
        if listed:
            text = text[listed.end():]
    while names:
        cut = next((len(a) + 2 for a in names if text.startswith(a) and text[len(a) + 2:].strip()
                    and (text[len(a):len(a) + 2] == ": " or (text[len(a):len(a) + 2] == ", " and text[len(a) + 2:len(a) + 3].islower()))), None)  # "S12, spanned..." loses its name; "P3, P4 and B2 cross" keeps it
        if cut is None:
            break
        text = text[cut:]
    return text


def _words(n: dict) -> str:
    about = ", ".join(n.get("about") or [])
    sentence = T._first_sentence(str(n.get("text", "")))
    return f"[{n.get('says')}] " + (f"{about}: {unnamed(sentence, n.get('about'))}" if about else sentence)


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

    def __init__(self, folder, what: list, words: str, number: int, registry: dict | None = None, book=None, changed=None, work=None):
        self.folder = Path(folder)
        self.what, self.words = list(what), words
        self.id = f"try-{number}"
        self.work = work or no_work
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
        self.cures: list = []  # each cure the try found, as the card numbers it: {"moves": [the table's moves, short], "words"}; /try {"try", "cure"} tries the move with one
        self.came_of: dict = {}  # each stage's came notes, as listed: the cures stage lays its cures under them
        self.went_of: dict = {}
        self.looking_in: set = set()  # the stages whose cures are looked for later, in the cures stage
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

    def _working(self, doing: str):
        """One stage's work, through the server's one-at-a-time work: between stages (and while the voices answer apart) the model, a move or a look may go."""
        return self.work(f"trying {self.words}: {doing}", TRYING_PRIORITY, of=self.of, kind="try", short="this try", **{"try": self.id})

    def _set(self, check: str, **what) -> None:
        with self.lock:
            for stage in self.stages:
                if stage["check"] == check:
                    stage.update(what)
        self.changed()

    def _older(self, check: str, voices_of=()) -> bool:
        """Whether the folder's notes for this stage were made by older code than the try's (a builder changed a check, or a voice, since the folder's last look)."""
        if voices_of:
            return any(voices.changed_since(voices.answer_of(self.folder, v), self.registry[v], self.folder) for v in voices_of if v in self.registry)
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
        extra["unheard"] = bool(voices_of) and not before and not any(_heard(voices.answer_of(self.folder, v), self.of) for v in voices_of if v in self.registry)
        if extra["unheard"]:  # the folder's last look had no answer from this stage's voices for its state: nothing to set the try against, which is not "nothing open"
            if came:  # nor did they come with the move: there was nothing to come against
                extra["aside"] = f"{len(came)} open after the move, none set against a before: Look again, then try it, to see which the move makes"
                came = []
        if older and self.touched:  # against an older before, what came and went about things the move did not touch is the checks' change, not the move's: counted, not listed
            mine = lambda n: not n.get("about") or any(a.split(".")[0] in self.touched for a in n.get("about") or [])  # T3.start.foot is about T3; a note about no one thing is of the whole (the wind on the screen), which every move touches
            aside = [n for n in came + went if not mine(n)] + [b for a, b in changed if not mine(b)]
            came, went, changed = [n for n in came if mine(n)], [n for n in went if mine(n)], [(a, b) for a, b in changed if mine(b)]
            if aside:
                extra["aside"] = f"and {len(aside)} more about what the move did not touch, likely the checks' change since the last look"
        if unasked:
            extra["not_asked"] = self.shown(f"{len(unasked)} rest on a check a try does not ask: " + ", ".join(sorted({a for n in unasked for a in n.get("about") or []})))
        if check == "cures":  # meetings and room said again with their cures: what the rows above already list is not listed twice, its cures go under them
            above = {_key(n) for c in ("meetings", "room") for n in self.came_of.get(c, []) + self.went_of.get(c, [])}
            came = [n for n in came if _key(n) not in above]
            went = [n for n in went if _key(n) not in above]
        listed = came[:SHOWN_MOST]
        self.came_of[check], self.went_of[check] = listed, went[:SHOWN_MOST]
        extra["came_cures"] = [self._cures_for(n) for n in listed]
        extra["came_looking"] = [check in self.looking_in and n.get("says") in CURED and not _has_cure(n) for n in listed]
        self._set(check, state="said", before=_counts(before), after=_counts(notes_), came=[self.shown(x) for x in _listed(came)], went=[self.shown(x) for x in _listed(went)],
                  changed=[self.shown(_changed_words(a, b)) for a, b in changed[:SHOWN_MOST]] + ([f"and {len(changed) - SHOWN_MOST} more"] if len(changed) > SHOWN_MOST else []),
                  moved=[self.shown(_changed_words(a, b)) for a, b in changed[:MOVED_MOST]], **extra, **more)  # every note whose answer or figures moved, for the card's "What changed" at its head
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

    def _cures_for(self, n: dict) -> list:
        """The cures a note that came with a no or an unknown offers, each numbered on this try ({"k", "words", "moves"}): its moves as the table takes them, short
        (the copy's folder word left out), so /try can try the move with one. A cure the table would not read as one of its moves is left out."""
        if n.get("says") not in CURED:
            return []
        out = []
        for m in (n.get("moves") or [])[:CURES_MOST]:
            if not isinstance(m, dict):
                continue
            commands = [c for c in (m.get("commands") or [m.get("command")]) if isinstance(c, str) and c]
            try:
                moves = []
                for c in commands:
                    args = T._command_args(self.folder, self.shown(c), offered=True)
                    moves.append(" ".join(shlex.quote(a) for a in [args[0]] + list(args[2:])))
            except T.TableError:
                continue
            if not moves:
                continue
            words = str(m.get("words") or "; ".join(moves))
            words = self.shown(re.sub(r"[\s:]*python -m bower\.table .*$", "", words, flags=re.S).strip() or "; ".join(moves))  # the command is in "moves", not in its words
            with self.lock:
                self.cures.append({"moves": moves, "words": words})
                k = len(self.cures) - 1
            out.append({"k": k, "words": words, "moves": moves})
        return out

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
            with contextlib.ExitStack() as copy:
                with self._working("making the move on a copy"):  # the copy made and the moves made in it, in the work; removing it after is not
                    if self.stopping.is_set():  # stopped while it waited for the work
                        return
                    scratch = copy.enter_context(T.trying(self.folder, self.what, told))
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
                    if any(stage.get("came_looking") or []):  # stopped before the cures stage: no way out is coming
                        stage["came_looking"] = [False] * len(stage["came_looking"])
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

        titles = {c: t[:1].lower() + t[1:] for c, t, _ in STAGES}

        def run(check, ask, into=None):
            if self.stopping.is_set():
                return False
            with self._working(titles.get(check, check)):  # one stage in the work at a time: what a person is looking at may go between two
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
        self.looking_in = ({"meetings"} | ({"room"} if room_apart else set())) if apart else set()  # their cures come later, in the cures stage: their rows say a way out is being looked for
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
                rm = kept("room", lambda: T.room.check(s, scratch, tried=True), extra=True) if room_apart else ([], said.get("room", []), {})  # each cure tried, as a look tries it: a cure that is a move to take
                neighbours = [n for n in said.get("room", []) if str(n.get("check", "")).startswith("site.")]  # the neighbours, asked with room: kept for the wants
                said["meetings"], said["room"] = met[1], rm[1] + [n for n in neighbours if n not in rm[1]]
                return met[0] + rm[0], met[1] + rm[1]
            if not run("cures", cures, into="cures"):
                return
            said.pop("cures", None)
            with self._working("laying each way out under its row"):
                self._lay_cures(said)
        if book is not None and T.MORE_MAKING and callable(T.MORE_MAKING[0]):  # in this process, while the voices answer apart
            def send_and_travel():  # with how each module travels, as the look asks it: what a want of the largest piece reads
                send = kept("making.send", lambda: T.MORE_MAKING[0](s, book, scratch), extra=book_key)
                trav = kept("travel", lambda: T.travel.check(s, T.travel.book(T._book_path("travel.json", T.TRAVEL_BOOK_VARIABLE)), met_now.get("met"), folder=scratch))
                return send[0] + trav[0], send[1] + trav[1]
            if not run("making.send", send_and_travel):
                return
        elif any(st["check"] == "making.send" for st in self.stages):
            self._set("making.send", state="said", failed="no book of making figures in this checkout")
        self._after_quick(scratch, kept, here, due, said, s, everything, run)

    def _lay_cures(self, said: dict) -> None:
        """After the cures stage: how many no have a cure, and each row that came under meetings and room with its cures under it now."""
        cured = sum(1 for n in said["meetings"] + said["room"] if n.get("says") == "no" and _has_cure(n))  # a move to take, not words saying a look would offer one
        noes = sum(1 for n in said["meetings"] + said["room"] if n.get("says") == "no")
        self._set("cures", cured=f"{cured} of {noes} no have a cure to offer" if noes else "no no to cure")
        cured_by_key = {}
        for n in said["meetings"] + said["room"]:
            if _has_cure(n):
                cured_by_key.setdefault(_key(n), n)
        self.looking_in = set()
        for check in ("meetings", "room"):  # each row that came there, its cures under it now
            rows = self.came_of.get(check, [])
            self._set(check, pending=None, came_cures=[self._cures_for(cured_by_key.get(_key(n), n)) for n in rows], came_looking=[False] * len(rows))

    def _after_quick(self, scratch: Path, kept, here: list, due: dict, said: dict, s, everything, run) -> None:
        """The voices' stages as each voice answers (the voice runs as a process of its own, out of the work; what is made of its answer is in it), then what it is for."""
        kept.save()
        now = N.state(scratch)
        left = [(c, v) for c, _, v in here if v]
        titles = {c: t[:1].lower() + t[1:] for c, t, _ in STAGES}
        while left:
            if self.stopping.is_set():
                return
            voices.collect(scratch, self.jobs, wait=False, timeout_s=VOICE_MOST_S)
            for c, v in list(left):
                mine = [x for x in v if x in due]
                if any(x in self.jobs for x in mine):
                    self._set(c, state="asking")
                    continue
                with self._working(titles.get(c, c)):
                    self._voice_said(scratch, now, c, mine, said, s)
                left.remove((c, v))
            if left:
                time.sleep(0.1)
        if s.wants and T.wants_module is not None:
            run("wants", lambda: T.wants_module.check(s, everything(), scratch)[:2])
        elif s.wants:
            self._set("wants", state="said", failed="bower/wants.py is not in this checkout")

    def _voice_said(self, scratch: Path, now: str, c: str, mine: list, said: dict, s) -> None:
        """One stage said from its voices' answers, as a look reads them."""
        checks, notes, failed, asked, missing = [], [], [], [], []
        for x in mine:  # each voice asked whole, as a look asks it (its own command, its every check): what it answered, how long it took, and any check it answered for the folder and not here
            answer = voices.answer_of(scratch, x) or {}
            if answer.get("of") == now and not answer.get("failed") and not voices._out_of_shape(x, answer):
                checks += answer["checks"]
                notes += [{"figures": {}, "rests_on": [], "moves": [], **n} for n in answer["notes"]]
                took = answer.get("took_s")
                asked.append(f"{x}: {len(answer['checks'])} checks" + (f" in {took:.0f} s" if isinstance(took, (int, float)) else ""))
                was = {k.get("id") for k in ((voices.answer_of(self.folder, x) or {}).get("checks") or []) if isinstance(k, dict)}
                missing += sorted(was - {k.get("id") for k in answer["checks"]})
            else:
                failed.append(f"the {x} voice did not answer: {answer.get('failed') or 'nothing came'}")
        if c == "sun" and T.places_check is not None and s.places:
            more = T.places_check(s)
            checks, notes = checks + more[0], notes + more[1]
        said[c] = notes
        self._said(c, checks, notes, "; ".join(failed) or None, asked="asked whole, as a look asks: " + "; ".join(asked) if asked else None,
                   **({"unanswered": "answered for the folder, not here: " + ", ".join(missing)} if missing else {}))


# --- the tries of one folder --------------------------------------------------------------------


class Tries:
    """The one try of a folder at a time: a newer one stops the one before it."""

    def __init__(self, folder, registry: dict | None = None, book=None, work=None):
        self.folder = Path(folder)
        self.registry, self.book = registry, book
        self.work = work or no_work  # the server's one-at-a-time work (bower/serve.py Work): each stage's checks go through it, a stage at a time
        self.current: Try | None = None
        self.count = 0
        self.mark = 0  # moves on as anything said changes: part of /state's version
        self.lock = threading.Lock()
        self.taken_now = None  # the last take's "now" (table.now_fields), as its answer ends on it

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

    def with_cure(self, try_id, k, move_args) -> tuple[list, str]:
        """(the moves, the words) of the try on the card with one of its cures after it, in order, on one copy: {"try": <id>, "cure": <its number on the card>}.
        Each of the cure's moves goes through `move_args`, the same guard a typed move does. Refused, in words, where that try is gone or the folder has changed."""
        current = self.current
        if current is None or current.id != try_id:
            raise TryError(f"there is no try {try_id} now: a newer one, or none, is on the card")
        if isinstance(k, str) and k.strip().isdigit():
            k = int(k)
        if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k < len(current.cures):
            raise TryError("a cure is tried by its number on the card: {\"try\": \"try-3\", \"cure\": 0}")
        if N.state(self.folder) != current.of:
            raise TryError("the folder has changed since this was tried: try the move again")
        moves = []
        for m in current.cures[k]["moves"]:
            args = move_args(str(self.folder), m)
            moves.append(" ".join(shlex.quote(a) for a in [args[0]] + list(args[2:])))
        return list(current.what) + moves, " then ".join([current.words] + moves)

    def start(self, what: list, words: str) -> Try:
        T._commands_for(self.folder, what)  # refused, in words, before any thread is begun
        with self.lock:
            if self.current is not None:
                self.current.cancel()
            self.count += 1
            self.current = Try(self.folder, what, words, self.count, self.registry, self.book, self._changed, work=self.work)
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

    def take(self, try_id, by: str = "hand", keep: bool = False) -> str:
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
        self.taken_now = None
        made: list = []  # the moves made so far, in order: where a later one is refused, the words say which were made

        def every():  # each tried move made in order, as one move of the table's: one report after the last
            last = None
            for item in current.what:
                if isinstance(item, int):
                    last = ("take", T.take_offers(folder, [item], by=by, keep=keep))
                else:
                    args = T._command_args(folder, T._whole_command(folder, item))
                    last = (args[0], T._move(args, by=by))
                made.append(f"offer {item}" if isinstance(item, int) else str(item))
            return last
        try:
            with contextlib.redirect_stdout(printed):
                said = T._made(folder, every, False, 0.0)
            self.taken_now = said.get("now") if isinstance(said, dict) else None  # what the answer ends on, as fields (table.now_fields): the page shows its offers to press
        except (T.TableError, structure.StructureError) as error:
            for name, data in kept.items():
                path = self.folder / name
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(data)
            if made:  # some were made: said exactly which, and which not
                left = [f"offer {x}" if isinstance(x, int) else str(x) for x in current.what[len(made):]]
                raise TryError(f"Made {len(made)} of {len(current.what)}: {'; '.join(made)}. Not made: {'; '.join(left)}, because {left[0]} was refused: {error} "
                               "What was made stands (Back takes back the last of it); Look again to see what the checks say of it.") from None
            raise
        words = printed.getvalue().rstrip("\n")
        if len(made) > 1:  # the table's words say the last change; which were made, in order, first
            words = f"Made {len(made)} moves, in order: {'; then '.join(made)}.\n" + words
        if waiting:
            words = f"Taken before these had answered: {', '.join(waiting)}.\n" + words
        return words
