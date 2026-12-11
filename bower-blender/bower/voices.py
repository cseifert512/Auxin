"""Voices: checks that live outside this code and answer at the table by command.

A check written here (bower/making.py) runs in the table's own process. A check written
anywhere else, in any language (the plant side is written in Node), is a voice: a command that
is given the working folder, reads it, and prints its answer. The table asks every voice that
has something to say of the structure as it stands, and gathers their answers with its own
(bower/table.py, `look`), so that whatever shows a structure shows every answer the same way.

    <command...> <working folder>

prints exactly one JSON object on stdout and exits 0:

    schema    "bower.voice/1"
    voice     its own id, as the registry names it
    of        the state of the folder it read (bower/notes.py, `state`)
    took_s    how long it took
    checks    as in notes.json
    notes     as bower.notes.note gives them
    paint     for each line or cable, what is said at each step along it, as in notes.json

and may print, about the years (bower/notes.py):

    a note's `phase`   the phase it is about; left out where it is not about one year
    paint_by_phase     {phase: paint}, each as `paint`, for that year alone
    stems              {living member: {phase: {"low_mm": n or null, "high_mm": n or null,
                       "from": "observed", "grown", "stock" or null}}}: how thick it says each stem
                       is ("stock" at a year-0 phase: the structure's own stock diameter)
    a note's `more`    a list of plain sentences: the evidence behind its short text
    tallies            under any key of a check, each {fine, costs, no, unknown: count}

A voice that prints none of these is heard as before.

Anything else is a failure: a command that exits with anything but 0, prints no JSON, or
prints an answer of another schema or another voice. Whatever a voice said on stderr is the
reason given. Each answer, or each failure, is written whole to `voice.<id>.json` in the
working folder. A voice that has not answered for the structure as it now stands is never
taken to have nothing to say: the table says it has not answered.

Pure Python (no bpy).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import notes as N
from . import structure

SCHEMA = "bower.voice/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
STEM_FROM = ("observed", "grown", "stock", None)  # where a voice's figure for a stem's thickness comes from
TIMEOUT_S = 20.0  # how long the table waits for a voice before it stops it and says it did not answer
REASON_CHARS = 2000  # how much of what a voice said on stderr is kept as the reason it failed

def _python_with(module: str) -> list:
    """A Python that has `module`, to run a voice written in Python: this one where it can find it (looked for, never imported, so the table's process stays as it is; Blender's own Python has no scipy), else the `python` on PATH. Where neither is there, a command that starts and says so in words."""
    import importlib.util
    import shutil
    import sys

    if importlib.util.find_spec(module) is not None:
        return [sys.executable]
    found = shutil.which("python") or shutil.which("python3")
    if found:
        return [found]
    return [sys.executable, "-c", f"import sys; sys.exit('This voice needs a Python with {module}: the one the table runs in lacks it, and there is no python on PATH.')"]


VOICES = {
    "standing": {  # what it is: the timber, a piece lost, the living structure, the feet, the forces
        "asks": "Does the timber stand by itself, and how far does it move?",
        "run": [*_python_with("scipy"), str(REPO_ROOT / "bower-blender" / "bower" / "standing.py"), "--part=is"],
        "when": lambda s: bool(s.lines),
    },
    "standing.would": {  # what would change it (joins, sensors, a spare, bonds): the same sieve, heard after what it is
        "asks": "What would change how it stands?",
        "run": [*_python_with("scipy"), str(REPO_ROOT / "bower-blender" / "bower" / "standing.py"), "--part=would"],
        "when": lambda s: bool(s.lines),
    },
    "assembly": {  # the order of putting up (check site.order): it answers as "assembly", so that is its id here
        "asks": "In what order can it be put up, and what has to be propped meanwhile?",
        "run": [*_python_with("scipy"), str(REPO_ROOT / "bower-blender" / "bower" / "assembly.py")],
        "when": lambda s: bool(s.lines),
    },
    "plants": {
        "asks": "What do the plants say of it?",
        "run": ["node", str(REPO_ROOT / "drawings-in-code" / "table" / "plants.mjs")],
        "when": lambda s: bool(s.plants),
    },
    "sun": {
        "asks": "Does each plant get the light its kind needs, where it is put?",
        "run": ["node", str(REPO_ROOT / "drawings-in-code" / "table" / "sun.mjs")],
        "when": lambda s: bool(s.plants) or bool(s.places),  # the light on each plant, and the sun on each place
    },
    "gives": {
        "asks": "What does the planting give back, year by year?",
        "run": ["node", str(REPO_ROOT / "drawings-in-code" / "table" / "gives.mjs")],
        "when": lambda s: bool(s.plants),
    },
}
NAMES = {  # each check that runs apart, as a designer is told of it: by its question as a plain clause ("the check of <long>" in a sentence, bare in a list), never as a "voice"; short for a row
    "standing": {"long": "whether it stands up (its weight and a steady wind)", "short": "stands up"},
    "standing.would": {"long": "what would help it stand", "short": "help to stand"},
    "assembly": {"long": "whether it can be put together, and in what order", "short": "put together"},
    "plants": {"long": "what the plants can climb and how far they get", "short": "plants"},
    "sun": {"long": "sun and shade", "short": "sun and shade"},
    "gives": {"long": "what the planting gives through the year", "short": "what it gives"},
}


def named(voice_id: str, short: bool = False) -> str:
    """A check that runs apart, by its question as a plain clause (the long form; `short` for a row). A check not in NAMES is named by the question it asks, else its id."""
    if voice_id in NAMES:
        return NAMES[voice_id]["short" if short else "long"]
    asks = (VOICES.get(voice_id) or {}).get("asks")
    return (asks[:1].lower() + asks[1:]).rstrip("?") if asks else voice_id


MADE_BY_CHARS = 12  # how much of the sha256 of a voice's entry file its answer carries as `made_by`


def made_by_of(path) -> str:
    """The short hash a voice puts in its answer as `made_by`: the first MADE_BY_CHARS hex digits of the sha256 of its entry file's bytes (for a voice in Python, `made_by_of(__file__)`)."""
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:MADE_BY_CHARS]


def made_by(voice: dict) -> str | None:
    """The `made_by` a voice's entry file has now (the last word of its command that is a file), or None where it has none to hash. A voice that is one part of a file (`--part=<name>` in its command) hashes the file's bytes and the part's name after them, as bower/standing.py stamps its parts."""
    import hashlib
    words = [str(w) for w in voice.get("run", [])]
    part = next((w.split("=", 1)[1] for w in words if w.startswith("--part=")), None)
    for word in reversed(words):
        if word.endswith((".py", ".mjs", ".js")) and Path(word).is_file():
            return made_by_of(word) if part is None else hashlib.sha256(Path(word).read_bytes() + part.encode()).hexdigest()[:MADE_BY_CHARS]
    return None


def changed_since(answer: dict | None, voice: dict, folder=None) -> bool:
    """Whether a voice's code has changed since this answer: where the answer says what made it (its entry file), or, given the folder, where the code the table recorded when it asked
    (the entry file and every file it brings in, `code_of`) is not the code there now. A file a voice brings in, changed, so reads as changed too, though the voice stamps only its entry."""
    said = (answer or {}).get("made_by")
    if isinstance(said, str):
        now = made_by(voice)
        if now is not None and now != said:
            return True
    if folder is None or not answer or answer.get("failed"):
        return False
    try:
        kept = json.loads(code_file_of(folder, str(answer.get("voice"))).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False  # asked before the table kept what code asked it: only its entry file says
    if not isinstance(kept, dict) or kept.get("of") != answer.get("of") or not isinstance(kept.get("code"), str):
        return False
    now = code_of(voice)
    return now is not None and now != kept["code"]


_IMPORTED = __import__("re").compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)['"](\.{1,2}/[^'"]+)['"]""")
_CODE_SEEN: dict = {}  # code_of's answer, by the files it read and their sizes and times: worked out again only where one of them changed


def _brought_in(entry: Path) -> list:
    """An entry file and every file it brings in: for JavaScript, each relative import followed in turn; for Python, every module of the bower package beside it (a voice in Python imports the table's own modules)."""
    if entry.suffix == ".py":
        return [entry] + sorted(x for x in (REPO_ROOT / "bower-blender" / "bower").glob("*.py") if x.resolve() != entry.resolve())
    seen, todo = [], [entry.resolve()]
    while todo:
        f = todo.pop()
        if f in seen or not f.is_file():
            continue
        seen.append(f)
        try:
            stamp = (str(f), f.stat().st_size, f.stat().st_mtime_ns)
            if stamp not in _CODE_SEEN:
                _CODE_SEEN[stamp] = [(f.parent / m).resolve() for m in _IMPORTED.findall(f.read_text(encoding="utf-8", errors="replace"))]
        except OSError:
            continue
        todo += _CODE_SEEN[stamp]
    return seen


def _uses_bower(entry: Path) -> bool:
    """Whether a voice in Python runs the bower package: it is one of its modules, or its text names it (an import of bower, or of a module beside it)."""
    package = REPO_ROOT / "bower-blender" / "bower"
    try:
        if entry.resolve().parent == package.resolve():
            return True
        text = entry.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return True
    return bool(__import__("re").search(r"(?m)^\s*(?:from\s+(?:bower\b|\.)|import\s+(?:[\w.]+\s*,\s*)*bower\b)|import_module\(|runpy|sys\.path", text))  # an import of the package (or of what is beside it), or a way round imports: then the package


# A Python check is stamped with the whole bower folder, not its own imports: standing.py and assembly.py each bring in 22 of the package's modules, table.py among them (through the
# lazy `from . import table` in meetings.py, reach.py, wants.py and sketch.py), so a narrower stamp would not spare them an edit to the table, and a cold scan costs seconds.
def code_of(voice: dict) -> str | None:
    """A short hash of all the code a voice runs: its entry file (and its part's name, where it is one part of a file) and every file it brings in (`_brought_in`). None where it has no file to hash."""
    import hashlib
    words = [str(w) for w in voice.get("run", [])]
    part = next((w.split("=", 1)[1] for w in words if w.startswith("--part=")), "")
    entry = next((Path(w) for w in reversed(words) if w.endswith((".py", ".mjs", ".js")) and Path(w).is_file()), None)
    if entry is None:
        return None
    try:
        if entry.suffix == ".py" and not _uses_bower(entry):  # a script of its own, outside the package, that never names it: its own bytes alone
            files = [entry]
            stamp = (part, str(entry), entry.stat().st_size, entry.stat().st_mtime_ns)
        elif entry.suffix == ".py":  # the bower package, read in one listing of its folder (a listing gives each file's size and time at no cost)
            with os.scandir(REPO_ROOT / "bower-blender" / "bower") as listing:
                found = sorted((e.path, e.stat().st_size, e.stat().st_mtime_ns) for e in listing if e.name.endswith(".py"))
            files = [entry] + [Path(x[0]) for x in found if Path(x[0]).name != entry.name or Path(x[0]).parent != entry.parent]
            stamp = (part, str(entry), tuple(found))
        else:
            files = _brought_in(entry)
            stamp = (part, tuple((str(f), *(lambda st: (st.st_size, st.st_mtime_ns))(f.stat())) for f in files))
    except OSError:
        return None
    if stamp in _CODE_SEEN:
        return _CODE_SEEN[stamp]
    h = hashlib.sha256(part.encode())
    for f in files:
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    _CODE_SEEN[stamp] = h.hexdigest()[:MADE_BY_CHARS]
    return _CODE_SEEN[stamp]


def asked_otherwise(folder, voice_id: str, voice: dict) -> bool:
    """Whether the voice's answer kept in the folder was asked by another command than the one given now (another file, or the same run another way). Unknown (nothing kept of how it was asked): False."""
    try:
        kept = json.loads(code_file_of(folder, voice_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    run = kept.get("run") if isinstance(kept, dict) else None
    return isinstance(run, list) and run != [str(w) for w in voice.get("run", [])]


def code_file_of(folder, voice_id: str) -> Path:
    """Where the table keeps what code it asked a voice with, for the answer beside it: {"of": the state asked of, "code": `code_of`}."""
    return Path(folder) / f"voice.{voice_id}.code.json"


def file_of(folder, voice_id: str) -> Path:
    """Where a voice's last answer about a working folder is kept."""
    return Path(folder) / f"voice.{voice_id}.json"


def answer_of(folder, voice_id: str) -> dict | None:
    """A voice's last answer, or its last failure, or nothing where it has never answered. A file that cannot be read is told as a failure."""
    path = file_of(folder, voice_id)
    if not path.exists():
        return None
    try:
        out = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"schema": SCHEMA, "voice": voice_id, "of": None, "failed": f"its answer in {path.name} cannot be read: {error}"}
    return out if isinstance(out, dict) else {"schema": SCHEMA, "voice": voice_id, "of": None, "failed": f"{path.name} does not hold an answer"}


def due(s, registry: dict | None = None) -> dict:
    """The voices that have something to say of this structure: those whose `when` holds."""
    registry = VOICES if registry is None else registry
    return {voice_id: voice for voice_id, voice in registry.items() if voice["when"](s)}


def _quiet() -> dict:
    """How to start a process so that no console window flashes up on Windows."""
    if os.name != "nt":
        return {}
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = 0  # hidden
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000), "startupinfo": info}


def start(folder, registry: dict | None = None, s=None) -> dict:
    """Ask every voice that has something to say of the folder as it stands, without waiting for any.

    Gives back what is running, for `collect`. Each voice's output is read as it comes, so a
    voice with a long answer is never stopped by a full pipe.
    """
    folder = Path(folder)
    s = structure.read(folder, sound=False) if s is None else s
    of = N.state(folder)
    running = {}
    for voice_id, voice in due(s, registry).items():
        job = {"of": of, "began": time.perf_counter(), "out": None, "process": None, "failed": None, "code": code_of(voice), "run": [str(w) for w in voice.get("run", [])]}
        try:
            job["process"] = subprocess.Popen([*voice["run"], str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_quiet())
        except OSError as error:
            job["failed"] = f"could not be started ({' '.join(voice['run'])}): {error}"
        else:
            job["reader"] = threading.Thread(target=_read, args=(job,), daemon=True)
            job["reader"].start()
        running[voice_id] = job
    return running


def _read(job: dict) -> None:
    out, err = job["process"].communicate()
    job["out"] = (out, err)


def _answer(voice_id: str, job: dict) -> dict:
    """What a finished voice said, as it is to be written: its answer, or why it failed."""
    took = round(time.perf_counter() - job["began"], 3)

    def failed(reason: str) -> dict:
        return {"schema": SCHEMA, "voice": voice_id, "of": job["of"], "took_s": took, "failed": reason}

    if job["failed"]:
        return failed(job["failed"])
    out, err = job["out"]
    said = err.decode("utf-8", "replace").strip()[-REASON_CHARS:]
    tail = f": {said}" if said else ""
    if job["process"].returncode != 0:
        return failed(f"stopped with exit code {job['process'].returncode}{tail}")
    try:
        answer = json.loads(out.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        return failed(f"did not print one JSON object ({error}){tail}")
    wrong = _out_of_shape(voice_id, answer)
    return failed(f"{wrong}{tail}") if wrong else answer


def _out_of_shape(voice_id: str, answer) -> str:
    """Why an answer cannot be gathered, or nothing where it can."""
    if not isinstance(answer, dict) or answer.get("schema") != SCHEMA:
        return f"did not answer in {SCHEMA}"
    if answer.get("voice") != voice_id:
        return f"answered as {answer.get('voice')!r}, not as {voice_id!r}"
    if not isinstance(answer.get("of"), str) or not isinstance(answer.get("checks"), list) or not isinstance(answer.get("notes"), list) or not isinstance(answer.get("paint", {}), dict):
        return "an answer says the state it read (of), its checks, its notes and its paint"
    if not all(isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("asks"), str) for c in answer["checks"]):
        return "each check has an id and the question it asks"
    for n in answer["notes"]:
        if not (isinstance(n, dict) and isinstance(n.get("check"), str) and n.get("says") in N.SAYS and isinstance(n.get("text"), str) and isinstance(n.get("about"), list) and all(isinstance(a, str) for a in n["about"]) and isinstance(n.get("rests_on", []), list) and isinstance(n.get("moves", []), list)):
            return "a note is not as bower.notes.note gives it: check, about (a list of ids), says (one of fine, costs, no, unknown) and text"
    for n in answer["notes"]:
        if n.get("phase") is not None and not isinstance(n["phase"], str):
            return "a note's phase is the id of the phase it is about, or is left out"
        if "more" in n and not (isinstance(n["more"], list) and all(isinstance(x, str) for x in n["more"])):
            return "a note's more is a list of plain sentences, or is left out"
    wrong = _paint_out_of_shape(answer.get("paint", {}))
    if wrong:
        return wrong
    by_phase = answer.get("paint_by_phase", {})
    if not isinstance(by_phase, dict) or not all(isinstance(paint, dict) for paint in by_phase.values()):
        return "its paint_by_phase is, for each phase by id, paint as its paint is"
    for phase_id, paint in by_phase.items():
        wrong = _paint_out_of_shape(paint)
        if wrong:
            return f"{wrong}, in {phase_id}"
    stems = answer.get("stems", {})
    if not isinstance(stems, dict) or not all(isinstance(years, dict) and all(isinstance(entry, dict) for entry in years.values()) for years in stems.values()):
        return "its stems are, for each living member, for each phase, how thick it is (low_mm, high_mm, from)"
    for member, years in stems.items():
        for phase_id, entry in years.items():
            if not all(entry.get(key) is None or (isinstance(entry[key], (int, float)) and not isinstance(entry[key], bool)) for key in ("low_mm", "high_mm")) or entry.get("from") not in STEM_FROM:
                return f"its stems for {member} in {phase_id} are not low_mm and high_mm (each a number or null) and from (observed, grown, stock or null)"
    return ""


def _paint_out_of_shape(paint) -> str:
    if not isinstance(paint, dict):
        return "its paint is, for each thing by id, a step_m and a string of the letters f, c, n and u"
    for thing_id, entry in paint.items():
        if not (isinstance(entry, dict) and isinstance(entry.get("step_m"), (int, float)) and isinstance(entry.get("says"), str) and set(entry["says"]) <= set(N.WORD)):
            return f"its paint for {thing_id} is not a step_m and a string of the letters f, c, n and u"
    return ""


def _keep(folder, voice_id: str, answer: dict) -> None:
    """Write an answer whole: beside itself first, then put in place."""
    path = file_of(folder, voice_id)
    part = path.with_name(path.name + ".part")
    part.write_bytes((json.dumps(answer, indent=1) + "\n").encode("utf-8"))
    structure._put_in_place(part, path)


def collect(folder, running: dict, wait: bool = False, timeout_s: float = TIMEOUT_S) -> list:
    """Write down every voice that has finished, and give back their ids.

    With `wait`, waits for each until it has been running `timeout_s`. A voice still running
    past that, waited for or not, is stopped and written down as having failed. What is
    written down leaves `running`; what is still running stays there for the next call.
    """
    done = []
    for voice_id, job in list(running.items()):
        reader = job.get("reader")
        if reader is not None and reader.is_alive():
            left = timeout_s - (time.perf_counter() - job["began"])
            if wait and left > 0:
                reader.join(left)
            if reader.is_alive():
                if time.perf_counter() - job["began"] < timeout_s:
                    continue  # still within its time: asked again later
                job["process"].kill()
                reader.join(5.0)
                job["failed"] = f"did not answer within {timeout_s:g} s, and was stopped"
        _keep(folder, voice_id, _answer(voice_id, job))
        if job.get("code"):  # the code it was asked with, kept beside its answer: a file it brings in, changed, then reads as a change
            part = code_file_of(folder, voice_id).with_name(code_file_of(folder, voice_id).name + ".part")
            part.write_text(json.dumps({"of": job["of"], "code": job["code"], "run": job.get("run")}), encoding="utf-8")
            structure._put_in_place(part, code_file_of(folder, voice_id))
        del running[voice_id]
        done.append(voice_id)
    return done


def ask(folder, registry: dict | None = None, s=None, timeout_s: float = TIMEOUT_S) -> list:
    """Ask every voice that has something to say, wait for them (no longer than `timeout_s` each), and write their answers down."""
    return collect(folder, start(folder, registry, s), wait=True, timeout_s=timeout_s)


# --- asked from the command line, and left to answer ---------------------------------------

ASKING = "voice.{}.asking"  # beside the folder while a voice is being asked by a process of its own: {"of", "began", "pid"}


def _asking_file(folder, voice_id: str) -> Path:
    return Path(folder) / ASKING.format(voice_id)


def asking(folder, voice_id: str, of: str, timeout_s: float = TIMEOUT_S) -> bool:
    """Whether a process of its own is asking this voice of the folder in the state `of` now, and has not been at it longer than it may be."""
    try:
        said = json.loads(_asking_file(folder, voice_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(said, dict) and said.get("of") == of and time.time() - float(said.get("began", 0)) < timeout_s + 10.0


def ask_apart(folder, wanted: dict, of: str, timeout_s: float = TIMEOUT_S) -> list:
    """Ask these voices ({id: its entry in a registry}) in a process of their own, which outlives the one asking, and writes each answer down as `ask` does. Gives back those started; one already being asked of this state is not asked again."""
    started = {}
    for voice_id, voice in wanted.items():
        if asking(folder, voice_id, of, timeout_s):
            continue
        started[voice_id] = {"asks": voice["asks"], "run": [str(x) for x in voice["run"]]}
    if not started:
        return []
    for voice_id in started:
        part = _asking_file(folder, voice_id).with_suffix(".part")
        part.write_text(json.dumps({"of": of, "began": time.time(), "pid": None}), encoding="utf-8")
        structure._put_in_place(part, _asking_file(folder, voice_id))
    flags = {}
    if os.name == "nt":
        flags["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS, CREATE_NEW_PROCESS_GROUP: it goes on when the asker stops, with no window
    else:
        flags["start_new_session"] = True
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "bower-blender") + os.pathsep + os.environ.get("PYTHONPATH", "")}
    subprocess.Popen([sys.executable, "-m", "bower.voices", str(Path(folder).resolve()), json.dumps(started), str(timeout_s)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     cwd=str(REPO_ROOT / "bower-blender"), env=env, close_fds=True, **flags)
    return list(started)


if __name__ == "__main__":  # python -m bower.voices <folder> '<{id: {asks, run}}>' <timeout_s>: what ask_apart starts
    _folder, _wanted, _timeout = sys.argv[1], json.loads(sys.argv[2]), float(sys.argv[3])
    try:
        ask(_folder, {voice_id: {**voice, "when": lambda s: True} for voice_id, voice in _wanted.items()}, timeout_s=_timeout)
    finally:
        for _voice_id in _wanted:
            try:
                _asking_file(_folder, _voice_id).unlink()
            except OSError:
                pass
    _heard(_folder)


def _heard(folder) -> None:
    """Once answers have come in, the notes beside a folder are made again from them (no voice asked, the in-process checks run again, the wants judged again with what came), so `said` shows them. A number printed before keeps its move, where that move is still offered; a new offer is numbered after the rest (table.keep_numbers)."""
    from . import notes as N
    from . import table

    try:
        before = N.read(folder)
        if before is None or not N.fresh(folder, before):
            return
        first = any(n.get("check") == table.SEND_CHECK and table._cures_pending(n) for n in before.get("notes") or [])  # the maker's cures were left to the pass apart: still left
        after = table.look(folder, ask=False, numbered=not before.get("unnumbered"), send_cures=False if first else None)
        if not before.get("unnumbered") and [o["command"] for o in after.get("offers", [])] != [o["command"] for o in before.get("offers", [])]:
            table.keep_numbers(before, after)  # a number already printed keeps its move; a new offer is numbered after the rest
            (Path(folder) / N.NOTES_FILE).write_bytes((json.dumps(after, indent=1) + "\n").encode("utf-8"))
    except Exception:  # noqa: BLE001 - a folder taken away or changed meanwhile: the next look says what is so
        return
