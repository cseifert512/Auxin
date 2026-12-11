"""One page that says where a design stands, made from its folder (bower/report.py).

    python -m bower.report <folder> --out=<dir> [--quick] [--look] [--one-file]
    python -m bower.report <folder> --model-only --out=<dir> [--one-file]   the model alone, to turn in 3D
    python -m bower.report --build-live   put bower/view3d.mjs into bower/live.html (the table's live page)

writes <dir>/index.html and its pictures beside it: plain HTML and CSS in the one file, no script but the
model's own view (bower/view3d.mjs, put inside the page: WebGL by hand, no library), no web fonts, nothing
fetched, the pictures by relative path, readable on a phone and printable. It is for a person
with two minutes: what shows is short, and the rest is folded. The words are the tool's own, taken from the
notes, the table, the pieces and the assembly; notes of one kind are said once with a count. Every picture is
one the sketch makes. A section whose source fails says so in one line, and the page is still written.

The notes beside the folder are used where they are of its state as it now stands (the page says so); else,
or with --look, the checks are run first. --quick leaves out a picture of each piece. --one-file puts the
pictures inside the page, so that it is one file to send or open anywhere.
"""
from __future__ import annotations

import base64
import contextlib
import html
import io
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from bower import notes as N  # noqa: E402

WAIT = "--wait=all"
TIMEOUT_S = 900  # the most one command is given before its part says it failed. A choice of this tool
SHOWN_CHARS = 6000  # the most words a page shows outside its folded parts. A choice of this tool, from the brief: a person with two minutes
TOP_GROUPS = 5  # lines under the sentence at the top, one a group
GROUP_LINES = 3  # lines a group of what stops it shows before the rest is folded
LINE_CHARS = 90  # a line shown is cut to this many characters at a word
PIECE_THREADS = 3  # pieces drawn at once: light work, so a few side by side. A choice of this tool
SECTIONS = ("What it is for", "What stops it", "Through the years", "Does it stand", "Can it be made", "Can it be put up", "What this page is not")
SHORT_LABELS = {"designer": "Yours, with a move", "designer_cures_pending": "Yours, ways out being worked out", "designer_no_move": "Yours, with no move the table can make", "growth": "A growth run",
                "library": "The plant library", "maker": "The fabricator", "engineer": "An engineer", "site": "The site", "unsorted": "Not sorted", "costs": "Costs for you to accept"}  # the page's shorter words for a group; any other group is said in the table's own


def _stops_groups() -> tuple:
    """The groups of what stops it, read from the table's own list (table.STOPS), so a group the table adds is shown with no change here: each (key, label), a label the page's short
    words or else the table's title (the tool's own gaps say so in it), costs accepted left out (not open), and those not answered last; and where a label is not how the table's
    heading begins, the table's heading, to find its place."""
    try:
        from bower import table as T
        stops = list(T.STOPS)
    except Exception:  # noqa: BLE001 - a table that cannot be read now: the page's own groups, with their short words
        stops = [(k, v) for k, v in SHORT_LABELS.items()]
    cap = lambda t: t[:1].upper() + t[1:]  # noqa: E731
    groups = tuple((k, SHORT_LABELS.get(k, cap(t))) for k, t in stops if k != "accepted") + (("unanswered", "Not answered"),)
    heads = {k: cap(t) for k, t in stops if k in SHORT_LABELS and not cap(t).startswith(SHORT_LABELS[k])}
    return groups, heads


GROUPS, TABLE_HEADS = _stops_groups()  # as the table says them: costs after the open groups
SAYS_WORD = {"fine": "fine", "no": "no", "unknown": "not known", "costs": "costs", "measure": "measured"}
CHECK_NAME = re.compile(r"\s*\[[a-z]+\.[a-z.]+\]|\s*\((?:[a-z]+\.)+[a-z]+\)")
LIBRARY_KEY = re.compile(r"\b[a-z][a-z-]*\.(?:model\.)?[a-z]+\.?[a-z]*[A-Z]\w*")


class Run:
    """The commands run for one page, their words, and the failures, each said in one line."""

    def __init__(self, folder: Path):
        self.folder = folder
        try:
            self.shown = str(folder.resolve().relative_to(HERE)).replace("\\", "/")
            self.arg = self.shown  # given as the page names it, so that the tool's words name it so too
        except ValueError:
            self.shown, self.arg = folder.name, str(folder.resolve())
        self.commands = []

    def clean(self, text: str) -> str:
        """The tool's words with the folder named as the commands name it, never by its whole path on this machine (with either slash, or doubled as JSON writes it)."""
        parts = list(self.folder.resolve().parts)
        parts[0] = parts[0].rstrip("\\/")
        whole = r"[\\/]+".join(re.escape(x) for x in parts)
        return re.sub(whole, lambda m: self.shown, text, flags=re.IGNORECASE)

    def __call__(self, module: str, *args: str) -> tuple[bool, str]:
        verb, args = ((args[0],), args[1:]) if module == "table" else ((), args)  # the table takes its verb before the folder
        shown = " ".join(["python -m", f"bower.{module}", *verb, self.shown, *args])
        self.commands.append(shown)
        try:
            got = subprocess.run([sys.executable, "-m", f"bower.{module}", *verb, self.arg, *args], cwd=HERE, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return False, f"{shown} did not answer within {TIMEOUT_S} s"
        out = self.clean(got.stdout or "")
        if got.returncode != 0:
            last = [x for x in self.clean(got.stderr or got.stdout or "").strip().splitlines() if x.strip()]
            return False, f"{shown} failed: {last[-1] if last else 'no words'}"
        return True, out


# --- words: the tool's, cut short and said once ------------------------------------------------

def _e(text) -> str:
    return html.escape(str(text), quote=True)


def _plain(text: str) -> str:
    """The tool's words without a check's bracketed name or a sentence naming a dotted figure of the plant library (those are said, folded, elsewhere)."""
    text = CHECK_NAME.sub("", str(text))
    sentences = re.split(r"(?<=[^.\d][.])\s+", text)
    return " ".join(x for x in sentences if not LIBRARY_KEY.search(x)).strip()


def _cut(text: str, n: int = LINE_CHARS) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:") + " ..."


def _first_sentence(text: str) -> str:
    m = re.search(r"(?<=[^.\d][.])\s", text)
    return text[:m.start()] if m else text


def _sentences(text: str, k: int) -> str:
    parts = re.split(r"(?<=[^.\d][.])\s+", text)
    return " ".join(parts[:k])


def _says(line: str) -> str:
    m = re.match(r"\s*(?:\[[\d, ]+\]\s*)?\[([a-z]+)\]", line)  # a numbered line's word comes after its numbers
    return m.group(1) if m else ""


def _unprefixed(text: str, about: list) -> str:
    """A note's text without the "B2: " (or "S11, " or "covP1 ") its own thing opens it with."""
    first = (about or [""])[0]
    for lead in (f"{first}: ", f"{first}, ", f"{first} "):
        if first and text.startswith(lead):
            return text[len(lead):]
    m = re.match(r"^[A-Z][\w.]*: ", text)
    return text[m.end():] if m else text


def clause(text: str) -> str:
    """The words up to the first colon, comma or full stop that is not inside brackets nor in a figure: a whole clause, never cut with dots."""
    text = re.sub(r"\s+", " ", CHECK_NAME.sub("", str(text))).strip()
    if text.startswith("(") and ")" in text:  # "(cover of P1.c1, at least 3.05 m by year 3): ..." says its thing in the brackets
        return text[1:text.index(")")].strip()
    depth = 0
    for k, ch in enumerate(text):
        depth += (ch == "(") - (ch == ")")
        if depth == 0 and ch in ":,;" and k > 0:
            return text[:k].strip()
        if depth == 0 and ch == "." and (k + 1 == len(text) or text[k + 1] == " ") and not text[k - 1:k].isdigit():
            return text[:k].strip()
    return text


def short_of(note: dict) -> str:
    """The kind of trouble in a few plain words: the note's own `short` where it carries one, else its first clause."""
    return str(note.get("short") or "").strip() or clause(_unprefixed(_plain(str(note.get("text") or "")), note.get("about") or []))


def _key(note: dict) -> str:
    """What makes two notes the same kind: their `short`, or their check and first clause with every id and figure taken out."""
    if note.get("short"):
        return f"short|{note['short']}"
    return f"{note.get('check')}|" + re.sub(r"\b[A-Za-z]+\d[\w.]*\b|\b\d+(?:\.\d+)?\b", "#", short_of(note))


def _names(names: list) -> str:
    """Names as the table says them (table._names_said): "A", "A and B", "A, B and C", "A, B and 2 more"."""
    names = list(names)
    if len(names) <= 3:
        return " and ".join(names) if len(names) <= 2 else ", ".join(names[:-1]) + " and " + names[-1]
    return ", ".join(names[:2]) + f" and {len(names) - 2} more"


def merged(items: list) -> list:
    """Notes of one kind said once: [(how many, the line)], the most first: "7: a hole too near a timber's end (B2.c1, B3.c1 and 5 more)". A note that is
    the echo of another check's (`echo_of`) is not counted here: its owner's note counts it."""
    kinds = {}
    for n in items:
        if n.get("echo_of"):
            continue
        kinds.setdefault(_key(n), []).append(n)
    out = []
    for group in kinds.values():
        names = []
        for n in group:
            a = (n.get("about") or [""])[0]
            if a and a not in names:
                names.append(a)
        words = short_of(group[0])
        line = (f"{len(group)}: " if len(group) > 1 else "") + words + (f" ({_names(names)})" if names else "")
        out.append((len(group), line))
    return sorted(out, key=lambda x: -x[0])


def shown_chars(page: str) -> int:
    """How many characters of words a page shows outside its folded parts."""
    page = re.sub(r"(?s)<style.*?</style>|<script.*?</script>|<details.*?</details>|<head.*?</head>", "", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return len(re.sub(r"\s+", " ", text).strip())


def _fold(summary: str, inner: str) -> str:
    return f"<details><summary>{_e(summary)}</summary>{inner}</details>"


def _list(lines: list, cls: str = "") -> str:
    return f'<ul class="{cls}">' + "".join(f"<li>{_e(x)}</li>" for x in lines) + "</ul>"


# --- pictures: the sketch's own, drawn here ----------------------------------------------------

def _sketch(folder: Path, out: Path, name: str, *args: str) -> tuple[str | None, str]:
    """A picture the sketch makes, by its own command line run here: (its file name, or None; the failure in a line)."""
    from bower import sketch
    sink = io.StringIO()
    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            code = sketch.main([str(folder), *args, f"--out={out / name}"])
    except Exception as error:  # noqa: BLE001 - a picture that cannot be drawn is said in a line, and the page goes on
        return None, f"the sketch could not draw {name}: {error}"
    if code == 0 and (out / name).exists():
        return name, ""
    last = [x for x in sink.getvalue().splitlines() if x.strip()]
    return None, f"the sketch could not draw {name}: {last[-1] if last else 'no words'}"


def _img(name: str | None, failed: str, alt: str, cls: str = "") -> str:
    if name is None:
        return f'<p class="failed">{_e(failed)}</p>'
    return f'<figure class="{cls}"><a href="{_e(name)}"><img src="{_e(name)}" alt="{_e(alt)}"></a></figure>'


# --- the page ----------------------------------------------------------------------------------

def _groups(run: Run, stops_words: str, stops_json: str) -> tuple[str, list]:
    """The sentence of the whole (the table's headline: yours first, then the costs, then who else is waited on; with its "Since the last look" line where the table said one), and the groups of what stops it: [(label, [notes])], in the order the table says them.
    A line saying the notes are of an earlier state is kept before the headline: it is what the page must say first."""
    said = [x.strip() for x in stops_words.splitlines() if x.strip()]
    lead = [x for x in said[:1] if x.startswith("These notes are of an earlier state")]
    said = said[len(lead):]
    first = " ".join(lead + said[:1] + [x for x in said[1:2] if x.startswith("Since the last look")])
    try:
        got = json.loads(stops_json)
    except json.JSONDecodeError:
        return first, []
    heads = [x for x in stops_words.splitlines() if x and not x.startswith(" ")]  # a heading may end in words after its colon (the ways out being looked for)
    order = []
    for key, label in GROUPS:
        items = [run_clean_note(run, n) for n in got.get(key) or [] if isinstance(n, dict)]
        if not items:
            continue
        place = next((k for k, h in enumerate(heads) if h.startswith(TABLE_HEADS.get(key, label))), len(heads))
        order.append((place, label, items))
    return first, [(label, items) for _, label, items in sorted(order, key=lambda x: x[0])]


def run_clean_note(run: Run, n: dict) -> dict:
    return {**n, "text": run.clean(str(n.get("text") or ""))}


def _wants_table(found: dict, s) -> tuple[str, str]:
    """What it is for as a table, one row a want, and the guessed figures they rest on, once, by plant (folded)."""
    rows, guessed = [], {}
    for n in found.get("notes") or []:
        if n.get("check") != "wants.held" or not isinstance(n.get("figures"), dict) or "want" not in n["figures"]:
            continue
        text = str(n.get("text") or "")
        m = re.match(r"^\S+ \((.*?)\):\s*(.*?)\.\s+(.*)$", text, re.S)
        wanted, why = (m.group(1), m.group(3)) if m else ((n.get("about") or ["?"])[0], text)
        why = _plain(why).split("; ")[0]
        rows.append(f'<tr class="{_e(n.get("says"))}"><td>{_e(wanted)}</td><td class="word">{_e(SAYS_WORD.get(n.get("says"), n.get("says")))}</td><td>{_e(why)}</td></tr>')
    for n in found.get("notes") or []:
        if n.get("check") == "plants.cover":
            for r in n.get("rests_on") or []:
                if isinstance(r, dict) and r.get("status") == "guess" and ".model." in str(r.get("id")):
                    kind, _, figure = str(r["id"]).partition(".model.")
                    said = f"{figure} {r.get('value')} {r.get('unit') or ''}".strip()
                    if said not in guessed.setdefault(kind, []):
                        guessed[kind].append(said)
    if not rows:
        return "<p>No wants are stated: python -m bower.table want gives one.</p>", ""
    table = "<table><thead><tr><th>wanted</th><th>answer</th><th>why</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    fold = _fold(f"The guessed figures the plants' cover rests on, by plant ({sum(len(v) for v in guessed.values())})",
                 "".join(f"<h4>{_e(k)}</h4>" + _list(v) for k, v in guessed.items())) if guessed else ""
    return table, fold


def _cover_by_year(found: dict, s) -> str:
    """The plants' cover of each wanted cable by year, slow to fast, against what is wanted: from the plants' cover notes, read as the wants check reads them."""
    from bower import structure, wants
    mine = [n for n in found.get("notes") or [] if n.get("check") == "plants.cover"]
    asked = [w for w in s.wants if isinstance(w, dict) and w.get("what") == "cover"]
    if not mine or not asked:
        return ""
    years = sorted(structure.phase_years(s).items(), key=lambda kv: kv[1])
    head = "".join(f"<th>{_e(dict((p.get('id'), p.get('name')) for p in s.phases if isinstance(p, dict)).get(pid) or pid)}</th>" for pid, _ in years)
    rows = []
    for w in asked:
        cells = []
        for pid, _ in years:
            got = wants._cover(s, {"of": w["of"], "by": pid}, mine)
            if isinstance(got, str):
                cells.append("?")
            else:
                lo, hi = got.get("band") or (got["hi"], got["hi"])
                cells.append(f"{lo:.2f} m" if abs(hi - lo) < 0.005 else f"{lo:.2f} to {hi:.2f} m")
        least = f"at least {w['least']:g} m" if w.get("least") is not None else ""
        by = dict((p.get("id"), p.get("name")) for p in s.phases if isinstance(p, dict)).get(w.get("by")) or w.get("by") or ""
        rows.append(f"<tr><td>{_e(w['of'])}</td>" + "".join(f"<td>{_e(c)}</td>" for c in cells) + f"<td>{_e(least)} {_e('by ' + str(by)) if by else ''}</td></tr>")
    return f"<table><thead><tr><th>cable</th>{head}<th>wanted</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def _feet_table(found: dict) -> str:
    wind = next((n for n in found.get("notes") or [] if n.get("check") == "standing.wind" and isinstance(n.get("figures"), dict)), None)
    feet = (wind or {}).get("figures", {}).get("feet") or {}
    turning = {}
    for n in found.get("notes") or []:
        if n.get("check") == "standing.feet" and n.get("about"):
            values = [c.get("turning_knm") for c in (n.get("figures") or {}).values() if isinstance(c, dict) and isinstance(c.get("turning_knm"), (int, float))]
            if values:
                turning[n["about"][0]] = max(values)
    if not feet:
        return ""
    rows = []
    for foot, said in feet.items():
        if not isinstance(said, dict):
            continue
        b, sh = said.get("bare") or {}, said.get("sheet") or {}

        def kn(d, key):
            v = d.get(key)
            return f"{v:.2f} kN" if isinstance(v, (int, float)) else "not given"

        def side(d):
            return f"{kn(d, 'side_kn')} {d.get('side_way') or ''}".strip()
        t = turning.get(foot)
        rows.append(f"<tr><td>{_e(foot)}</td><td>{_e(kn(b, 'pulled_up_kn'))}</td><td>{_e(kn(sh, 'pulled_up_kn'))}</td><td>{_e(side(b))}</td><td>{_e(side(sh))}</td><td>{_e(f'{t:.2f} kNm' if t is not None else 'not given')}</td></tr>")
    return ("<table><thead><tr><th>foot</th><th>pulled up, bare</th><th>pulled up, as a sheet</th><th>pushed sideways, bare</th><th>pushed sideways, as a sheet</th>"
            "<th>turned (own weight)</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


# --- the model seen in 3D ---------------------------------------------------------------------

VIEW_SOURCE = Path(__file__).with_name("view3d.mjs")
GROUP_ORDER = ("timber", "cuts", "fixings", "cables", "plants", "blocks", "places")
KIND_WORDS = {"hole": "a hole", "notch": "a notch", "end_cut": "an end cut", "shoe": "a shoe", "cable": "a cable", "tie": "a tie", "block": "a neighbour", "place": "a place"}
GROUPS_3D = {"timber": "timber", "notch": "cuts", "hole": "cuts", "end_cut": "cuts", "cable": "cables", "tie": "cables", "shoe": "fixings", "block": "blocks", "place": "places", "cover": "plants", "stem": "plants", "plant": "plants"}  # as view3d.mjs's GROUPS
KEPT = ("id", "kind", "of", "color", "positions", "indices", "from", "until", "year", "pace", "name", "word")  # what the page keeps of each body


def _model(run: Run, out: Path) -> tuple[dict | None, str]:
    """The model as solids, from the pieces module (schema bower.model/1): (it, or None; the failure in a line)."""
    where = out / "model.json"
    ok, said = run("pieces", f"--model={where.resolve()}")
    run.commands[-1] = run.commands[-1].replace(str(where.resolve()), "<page>/model.json")
    if not ok or not where.exists():
        return None, said if not ok else "the pieces wrote no model"
    try:
        model = json.loads(where.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None, "the pieces' model is not JSON"
    where.unlink()  # it lives inside the page
    if not isinstance(model.get("bodies"), list) or not model["bodies"]:
        return None, "the pieces' model has no bodies"
    return model, ""


def note_line(note: dict) -> str:
    """A note in the list under a picked body: its `short`, else its whole first clause, up to the first semicolon or full stop outside brackets, with its subject."""
    if str(note.get("short") or "").strip():
        return str(note["short"]).strip()
    text = re.sub(r"\s+", " ", _plain(str(note.get("text") or ""))).strip()
    first = (note.get("about") or [""])[0]
    if first and text.startswith(f"{first}: "):
        text = text[len(first) + 2:]
    depth = 0
    for k, ch in enumerate(text):
        depth += (ch == "(") - (ch == ")")
        if depth == 0 and (ch == ";" or (ch == "." and (k + 1 == len(text) or text[k + 1] == " ") and not text[k - 1:k].isdigit())):
            return text[:k].strip()
    return text


def timber_words(folder) -> dict:
    """What each timber is, by what the design's files say of it: a post where it stands on a foot, a branch where it starts on another timber, else its family."""
    folder = Path(folder)
    try:
        s = json.loads((folder / "structure.json").read_text(encoding="utf-8"))
        lines = json.loads((folder / s["timber"]["file"]).read_text(encoding="utf-8")).get("members") or []
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        return {}
    footed = {f.get("line") for f in s.get("feet") or [] if isinstance(f, dict)}
    started = set()
    for m in s.get("meetings") or []:
        joins = [j for j in m.get("joins") or [] if isinstance(j, dict)]
        for j in joins:
            if isinstance(j.get("at_m"), (int, float)) and j["at_m"] <= 0.02 and any(o is not j for o in joins):
                started.add(j.get("line"))
    words = {}
    for m in lines:
        lid = m.get("id")
        words[lid] = "post" if lid in footed else "branch" if (lid in started or m.get("parent")) else (m.get("family") or m.get("role") or "timber")
    return words


def model_info(model: dict, found: dict, rows: dict, words: dict | None = None) -> dict:
    """For each body, what a pointer over it is told: {id: {"label", "notes", "worst"}}. A timber says what it is (the model's own word, else timber_words),
    its section and length from the schedule, and every body counts the open notes about it (no or unknown; an echo of another check's note not counted)."""
    words = words or {}
    years = {y.get("id"): y for y in model.get("years") or [] if isinstance(y, dict)}
    open_notes = [n for n in found.get("notes") or [] if n.get("says") in ("no", "unknown") and not n.get("echo_of")]
    out = {}
    for b in model.get("bodies") or []:
        bid, kind = str(b.get("id")), b.get("kind")
        parts = bid.split(":")
        thing = bid if kind == "timber" else (parts[2] if len(parts) > 2 else parts[0])
        mine = [n for n in open_notes if thing in (n.get("about") or [])]
        shorts = []
        for n in mine:
            s = note_line(n)
            if s and s not in shorts:
                shorts.append(s)
        count = f"{len(mine)} note{'s' if len(mine) != 1 else ''}" if mine else "nothing open"
        if kind == "timber":
            r = rows.get(bid) or {}
            sec = r.get("section_mm") or []
            word = b.get("word") or words.get(bid) or r.get("word") or "timber"
            said = [bid, f"{'an' if word[:1] in 'aeiou' else 'a'} {word}"] + ([" x ".join(f"{v:g}" for v in sec) + " mm"] if sec else [])                 + ([f"{r['length_m']:.2f} m"] if isinstance(r.get("length_m"), (int, float)) else [])
            label = ", ".join(said) + f": {count}"
        elif kind in ("cover", "stem"):
            y = years.get(b.get("year")) or {}
            when = y.get("name") or b.get("year") or ""
            label = (f"cover along {b.get('of') or thing}, as far as the plant has got by {when}" + (f" ({b['pace']} growth)" if b.get("pace") else "") if kind == "cover"
                     else f"a trained stem on {b.get('of') or thing}, at its thickness in {when}") + f": {count}"
        elif kind == "plant":
            label = f"a plant, {b.get('name') or thing}" + (f", in {b['of']}" if b.get("of") else "") + f": {count}"
        else:
            label = f"{KIND_WORDS.get(kind, kind)} for {thing}" + (f" in {b.get('of')}" if b.get("of") and b.get("of") != thing else "") + f": {count}"
        out[bid] = {"label": label, "notes": shorts[:12], "worst": N.worst(n.get("says") for n in mine) if mine else None}
    return out


def viewer(model: dict, info: dict, flat: str) -> str:
    """The model in a canvas to turn, with its tick boxes, the line a pointer is told, and the flat picture folded under it; the view's own source inside."""
    present = []
    for b in model.get("bodies") or []:
        g = GROUPS_3D.get(b.get("kind"), b.get("kind"))
        if g not in present:
            present.append(g)
    present.sort(key=lambda g: GROUP_ORDER.index(g) if g in GROUP_ORDER else len(GROUP_ORDER))
    boxes = "".join(f'<label><input type="checkbox" data-g="{_e(g)}"{"" if g == "places" else " checked"}> {_e(g)}</label>' for g in present)
    boxes += '<label><input type="checkbox" data-g="needs"> what needs you</label>'
    keep = {"bodies": [{k: b[k] for k in KEPT if k in b} for b in model["bodies"]]}
    years = [y for y in model.get("years") or [] if isinstance(y, dict) and y.get("id")]
    if years:
        keep["years"] = years
    slider = ('<div class="v3years" id="v3yearsbar"><button type="button" id="v3play">Play</button> '
              f'<input type="range" id="v3years" min="0" max="{len(years) - 1}" step="1" value="0" aria-label="the year"> <span id="v3year"></span></div>') if years else ""
    data = lambda x: json.dumps(x, separators=(",", ":")).replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")  # noqa: E731 - no markup from the design in the page: nothing in it may close the script
    source = VIEW_SOURCE.read_text(encoding="utf-8")
    return (f'<div class="v3"><canvas id="v3c" tabindex="0" aria-label="the model: drag or use the arrow keys to turn it, plus and minus to come nearer"></canvas>'
            f'{slider}<div class="v3bar">{boxes}</div><p id="v3legend" class="v3line"></p><p id="v3line" class="v3line"><noscript>This page\'s model needs scripts to turn: the flat picture is under it.</noscript></p><ul id="v3notes"></ul></div>'
            + f'<details id="v3flat"><summary>The flat picture</summary>{flat}</details>'
            + f'<script type="application/json" id="v3model">{data(keep)}</script><script type="application/json" id="v3info">{data(info)}</script>'
            + f'<script type="module">\n{source}\nconst q = (id) => document.getElementById(id); const boxes = {{}};\n'
            + 'document.querySelectorAll(".v3bar input").forEach((b) => { boxes[b.dataset.g] = b; });\n'
            + 'start(q("v3c"), JSON.parse(q("v3model").textContent), JSON.parse(q("v3info").textContent), { line: q("v3line"), notes: q("v3notes"), legend: q("v3legend"), boxes, flat: q("v3flat"), years: q("v3years"), play: q("v3play"), yearLine: q("v3year"), yearsBar: q("v3yearsbar") });\n</script>')


LIVE_PAGE = Path(__file__).with_name("live.html")
VIEW_BEGINS, VIEW_ENDS = "/* view3d.mjs: begins */", "/* view3d.mjs: ends */"


def live_view(page: str) -> str:
    """The 3D view's source as live.html carries it, between its two marks."""
    return page[page.index(VIEW_BEGINS) + len(VIEW_BEGINS):page.index(VIEW_ENDS)].strip("\n")


def build_live() -> bool:
    """Put bower/view3d.mjs, as it stands, into bower/live.html between its marks (the live page is one file, nothing fetched): True where it changed."""
    page = LIVE_PAGE.read_text(encoding="utf-8")
    source = VIEW_SOURCE.read_text(encoding="utf-8").strip("\n")
    if live_view(page) == source:
        return False
    if "</script" in source.lower():
        raise ValueError("view3d.mjs holds a closing script tag, which would end the page's script")
    LIVE_PAGE.write_text(page[:page.index(VIEW_BEGINS) + len(VIEW_BEGINS)] + "\n" + source + "\n" + page[page.index(VIEW_ENDS):], encoding="utf-8", newline="\n")
    return True


def model_page(folder, out, one_file: bool = False) -> tuple[Path, float]:
    """The model alone, to turn: the notes beside the folder paint what needs you, as they stand (said, if they are of another state)."""
    began = time.perf_counter()
    folder, out = Path(folder), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    run = Run(folder)
    found = N.read(folder) or {}
    fresh = bool(found) and N.fresh(folder, found)
    ok, sched_json = run("pieces", "--schedule", "--json")
    try:
        rows = {r.get("id"): r for r in json.loads(sched_json).get("rows") or []} if ok else {}
    except json.JSONDecodeError:
        rows = {}
    model, failed = _model(run, out)
    plain, plain_failed = _sketch(folder, out, "plain.png", "--plain", "--size=1400x620")
    body = [viewer(model, model_info(model, found, rows, timber_words(folder)), _img(plain, plain_failed, "as it stands", "wide")) if model else f'<p class="failed">{_e(failed)}</p>' + _img(plain, plain_failed, "as it stands", "wide")]
    note = "" if fresh else (" The notes beside it are of another state, so what needs you may be out of date: python -m bower.table look renews them." if found else " No notes beside it, so nothing needs you yet.")
    from bower import sketch
    s, _ = sketch._read(folder)
    took = time.perf_counter() - began
    return _write_page(out, s.name or folder.name, f"The model of {run.shown}, made {datetime.now().strftime('%Y-%m-%d %H:%M')}.{note}", body, one_file), took


def report(folder, out, quick: bool = False, look: bool = False, one_file: bool = False) -> tuple[Path, float, dict]:
    """Write the page: (its path, seconds taken, seconds by part)."""
    began = time.perf_counter()
    folder, out = Path(folder), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    run = Run(folder)
    spent = {}
    clock = [time.perf_counter()]

    def lap(part: str) -> None:
        now = time.perf_counter()
        spent[part] = spent.get(part, 0.0) + now - clock[0]
        clock[0] = now

    # the notes: kept where they are of this state, else the checks run first
    found = N.read(folder)
    reused = bool(found) and N.fresh(folder, found) and not look
    if not reused:
        ok, words = run("table", "look", WAIT)
        found = N.read(folder) or {}
        if not ok:
            found = found or {}
    lap("the checks" if not reused else "reading the notes")
    ok_w, stops_words = run("table", "said", "--stops")
    ok_j, stops_json = run("table", "said", "--stops", "--json")
    first, groups = _groups(run, stops_words if ok_w else "", stops_json if ok_j else "")
    fallback = ""
    if not ok_w or not first:
        fallback = stops_words if not ok_w else "said --stops gave nothing"
        ok_n, needs = run("table", "said", "--needs")
        first = next((x.strip() for x in needs.splitlines() if x.strip()), "") if ok_n else ""
        fallback += "; the first line of said --needs instead"
    lap("what stops it")

    from bower import sketch
    s, _ = sketch._read(folder)
    name = s.name or folder.name
    state = str(found.get("of") or "")[:12]
    body = []

    ok, sched_json = run("pieces", "--schedule", "--json")
    sched = None
    if ok:
        try:
            sched = json.loads(sched_json)
        except json.JSONDecodeError:
            sched = None
    lap("the schedule")

    # TOP: the model to turn (else the picture), the sentence, a line a group, the needs picture
    plain, plain_failed = _sketch(folder, out, "plain.png", "--plain", "--size=1400x620")  # wide and low, so that the sentence under it is on the first screen
    needs, needs_failed = _sketch(folder, out, "needs.png")
    lap("the two pictures at the top")
    model, model_failed = _model(run, out)
    flat = _img(plain, plain_failed, "as it stands", "wide")
    first_view = viewer(model, model_info(model, found, {r.get("id"): r for r in (sched or {}).get("rows") or []}, timber_words(folder)), flat) if model else flat
    lap("the model")
    top = [f'<p class="whole">{_e(_plain(first))}</p>']
    if fallback:
        top.append(f'<p class="failed">{_e(fallback)}</p>')
    lines = []
    for label, items in groups[:TOP_GROUPS]:
        kinds = merged(items)
        if kinds:
            c, line = kinds[0]
            lines.append(f"{label}, {len(items)}. Most often" + (f", {c} times" if c > 1 else "") + ": " + re.sub(r"^\d+: ", "", line))
    top.append(_list(lines, "groups"))
    if not model:
        top.append(f'<p class="note">No model to turn: {_e(model_failed)}</p>')
    body.append(first_view + "".join(top) + _img(needs, needs_failed, "painted by what needs you, with the numbered moves", "wide"))

    def section(k: int, inner: str) -> None:
        body.append(f'<section id="s{k}"><h2>{_e(SECTIONS[k - 1])}</h2>\n{inner}\n</section>')

    # WHAT IT IS FOR
    table, fold = _wants_table(found, s)
    section(1, table + fold)

    # WHAT STOPS IT
    parts = []
    for label, items in groups:
        kinds = merged(items)
        shown = [t for _, t in kinds[:GROUP_LINES]]
        rest = [t for _, t in kinds[GROUP_LINES:]]
        parts.append(f"<h3>{_e(label)}, {len(items)}</h3>" + _list(shown) + (_fold(f"{len(rest)} more kinds", _list(rest)) if rest else ""))
        everything = [f"{(n.get('about') or [''])[0]}: {_plain(n.get('text') or '')}" for n in items]
        parts.append(_fold(f"each of the {len(items)}, in full", _list(everything)))
    section(2, "".join(parts) or "<p>Nothing stops it.</p>")
    lap("the words")

    # THROUGH THE YEARS
    no_run = any(str(n.get("check", "")).startswith("grown.") and str(n.get("text", "")).startswith("No grown run") for n in found.get("notes") or [])
    if no_run:
        section(3, "<p>No growth run, so the years would be one picture each year alike: python -m bower.table grow grows one. Cover by year, slow to fast growth, from the plants' figures:</p>"
                + (_cover_by_year(found, s) or "<p>No cover is wanted, or the plants say none.</p>"))
    else:
        ok = _sketch(folder, out, "years.png", "--years", "--sheet")
        years = "years_sheet.png" if (out / "years_sheet.png").exists() else None
        section(3, _img(years, ok[1] or "the sketch drew no sheet of the years", "through the years", "wide"))
    lap("the years")

    # DOES IT STAND
    wind = next((n for n in found.get("notes") or [] if n.get("check") == "standing.wind"), None)
    parts = []
    if wind:
        two = re.split(r"(?<=[^.\d][.])\s+", _plain(run.clean(str(wind.get("text") or ""))))[:2]
        parts.append(f"<p>{_e(' '.join(x.split('; ')[0].rstrip('.') + '.' for x in two))}</p>")
        pic, failed = _sketch(folder, out, "wind.png", "--check=standing.wind")
        parts.append(_img(pic, failed, "the wind at the feet", "wide"))
        offers = [m for n in found.get("notes") or [] if str(n.get("check", "")).startswith("standing.") for m in n.get("moves") or [] if isinstance(m, dict)]
        best = next((m for m in offers if isinstance(m.get("would"), dict)), offers[0] if offers else None)
        if best:
            parts.append(f"<p>Offered: {_e(_first_sentence(_plain(run.clean(str(best.get('words') or ''))).split(' python -m')[0]).rstrip(':'))}</p>")
    else:
        parts.append("<p>No wind is asked of it yet: python -m bower.table look --check=standing.wind asks it.</p>")
    parts.append(_feet_table(found))
    rest = [f"{_plain(_first_sentence(run.clean(str(n.get('text') or ''))))}" for n in found.get("notes") or [] if str(n.get("check", "")).startswith("standing.") and n is not wind]
    if rest:
        parts.append(_fold(f"The other {len(rest)} standing notes, first sentences", _list(rest)))
    section(4, "".join(parts))
    lap("standing")

    # CAN IT BE MADE
    parts = []
    if not sched:
        parts.append(f'<p class="failed">{_e(sched_json if not ok else "the pieces gave no schedule")}</p>')
    else:
        parts.append(f'<p class="verdict">{_e(str(sched.get("verdict") or "").capitalize())}</p>')
        making = [run_clean_note(run, n) for n in found.get("notes") or [] if str(n.get("check", "")).startswith(("making.", "make.")) and n.get("says") == "no"]
        kinds = merged(making)
        if kinds:
            parts.append(_list([t for _, t in kinds[:GROUP_LINES]]))
            if len(kinds) > GROUP_LINES:
                parts.append(_fold(f"{len(kinds) - GROUP_LINES} more kinds in the way", _list([t for _, t in kinds[GROUP_LINES:]])))
        rows, ids = [], []
        for r in sched.get("rows") or []:
            st, sec, mass = r.get("stack") or {}, r.get("section_mm") or [], r.get("mass_kg")
            ids.append(r.get("id"))
            rows.append("<tr>" + "".join(f"<td>{_e(x)}</td>" for x in (
                r.get("id"), " x ".join(f"{v:g}" for v in sec) + " mm" if sec else "", f"{r.get('length_m', 0):.3f} m" if isinstance(r.get("length_m"), (int, float)) else "",
                f"{st.get('lamellae')} x {st.get('lamella_mm')} mm" if st else "", r.get("glue_lines", ""),
                f"{mass:.0f} kg" + (" (guess)" if r.get("density_status") == "guess" else "") if isinstance(mass, (int, float)) else "")) + "</tr>")
        t = sched.get("totals") or {}
        parts.append("<table><thead><tr><th>piece</th><th>section</th><th>length</th><th>lamellae</th><th>glue lines</th><th>weight</th></tr></thead><tbody>" + "".join(rows)
                     + f"</tbody><tfoot><tr><td>{_e(t.get('pieces', ''))} pieces</td><td></td><td></td><td>{_e(t.get('timber_m3', ''))} m3</td><td>{_e(t.get('glue_lines', ''))}</td>"
                     + f"<td>{_e(round(t['mass_kg'])) if isinstance(t.get('mass_kg'), (int, float)) else ''} kg</td></tr></tfoot></table>")
        if quick:
            parts.append('<p class="note">--quick: no picture of each piece.</p>')
        elif ids:
            try:
                every = sketch.pieces_figures(folder)  # read once for all of them
            except Exception:  # noqa: BLE001 - each is then read alone
                every = {}

            def one(pid):
                try:
                    sketch.piece_sheet(folder, pid, figures=every.get(pid)).save(out / f"piece-{pid}.png")
                    return pid, f"piece-{pid}.png", ""
                except Exception as error:  # noqa: BLE001
                    return pid, None, f"{pid}: {error}"
            with ThreadPoolExecutor(PIECE_THREADS) as pool:
                drawn = list(pool.map(one, ids))
            parts.append('<div class="pieces">' + "".join(_img(f, failed, f"piece {pid}") for pid, f, failed in drawn) + "</div>")
            lap("a picture of each piece")
    section(5, "".join(parts))

    # CAN IT BE PUT UP
    try:
        record, sentences, other = sketch.assembly_figures(folder)
        panels = sketch.assembly_panels(folder, (1400, 900), None, record, sentences)
        head = next((x for x in other if x.startswith("[")), "")
        sketch._foot(sketch.sheet(panels), ([head] if head else []) + sketch.ASSEMBLY_LEGEND).save(out / "assembly.png")
        section(6, f"<p>{_e(re.sub(r'^\[\w+\]\s*', '', head))}</p>" + _img("assembly.png", "", "the order of putting up", "wide"))
    except Exception as error:  # noqa: BLE001
        section(6, f'<p class="failed">The order of putting up could not be drawn: {_e(error)}</p>')
    lap("the order of putting up")

    # WHAT THIS PAGE IS NOT
    from bower import table as T
    lines = [T.LEGEND]
    if sched and sched.get("not_here"):
        lines.append("Not here: " + ", ".join(sched["not_here"]) + ".")
    engineer = next((m for c in found.get("checks") or [] if isinstance(c, dict) for m in c.get("more") or [] if isinstance(m, str) and "an engineer" in m), "")
    if engineer:
        lines.append(engineer)
    guesses, guessed_notes = {}, 0
    for n in found.get("notes") or []:
        ids = sorted({str(r.get("id")) for r in n.get("rests_on") or [] if isinstance(r, dict) and r.get("status") == "guess"})
        if ids or n.get("guess"):
            guessed_notes += 1
        for i in ids:
            guesses[i] = guesses.get(i, 0) + 1
    lines.append(f"{guessed_notes} notes rest on a guess, on {len(guesses)} guessed figures." if guessed_notes else "No note says it rests on a guess.")
    lines.append(("These words are the notes already said for this state, reused" if reused else "The checks were run for this page") + f"; the state is {state or 'not known'}.")
    inner = _list(lines[:5])
    if guesses:
        inner += _fold("Which guess, and how many notes rest on it", _list([f"{k}: {v} note{'s' if v != 1 else ''}" for k, v in sorted(guesses.items(), key=lambda kv: -kv[1])]))
    lap("the rest")
    took = time.perf_counter() - began
    inner += _fold("The commands, and where the time went", "<pre>" + _e("\n".join(run.commands + [f"python -m bower.sketch {run.shown} ... (the pictures, drawn here)"])) + "</pre>"
                   + _list([f"{k}: {v:.1f} s" for k, v in spent.items()] + [f"all: {took:.1f} s"]))
    section(7, inner)

    made = datetime.now().strftime("%Y-%m-%d %H:%M")
    head_line = f"Made {made} from {run.shown}, state {state or 'not known'}{', the notes reused' if reused else ''}."
    return _write_page(out, name, head_line, body, one_file), took, spent


def _write_page(out: Path, name: str, head_line: str, body: list, one_file: bool) -> Path:
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(name)}: where it stands</title>
<style>
.v3 canvas {{ width: 100%; height: 62vh; max-height: 560px; min-height: 280px; display: block; background: #fafaf8; border: 1px solid #ddd; touch-action: none; }}
.v3 canvas:focus {{ outline: 2px solid #7aa7d6; }} .v3bar {{ font-size: 0.9em; margin: 0.3em 0; }} .v3bar label {{ margin-right: 0.9em; white-space: nowrap; }}
.v3years {{ display: flex; align-items: center; gap: 0.6em; margin: 0.3em 0; font-size: 0.95em; }} .v3years input {{ flex: 1; }} #v3year {{ min-width: 14em; }}
.v3line {{ font-size: 0.9em; color: #333; min-height: 1.4em; margin: 0.2em 0; }} #v3notes {{ font-size: 0.85em; color: #444; }}
body {{ font-family: system-ui, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; margin: 0 auto; max-width: 1000px; padding: 0.8em; color: #222; line-height: 1.4; }}
h1 {{ font-size: 1.5em; margin: 0.2em 0; }} h2 {{ border-top: 1px solid #ccc; padding-top: 0.5em; margin-top: 1.2em; font-size: 1.2em; }} h3 {{ font-size: 1em; margin: 0.8em 0 0.2em; }} h4 {{ margin: 0.5em 0 0; }}
.made {{ color: #666; font-size: 0.85em; margin: 0; }} .whole {{ font-size: 1.15em; font-weight: 600; }} .note {{ color: #666; }} .failed {{ color: #a00; }}
img {{ max-width: 100%; height: auto; border: 1px solid #ddd; display: block; }} figure {{ margin: 0.4em 0; }}
.pieces {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5em; }} @media (max-width: 600px) {{ .pieces {{ grid-template-columns: 1fr; }} }}
ul {{ padding-left: 1.2em; margin: 0.3em 0; }} details {{ margin: 0.3em 0; color: #444; }} summary {{ cursor: pointer; color: #555; }}
table {{ border-collapse: collapse; width: 100%; font-size: 0.9em; margin: 0.4em 0; }} td, th {{ border: 1px solid #ddd; padding: 0.2em 0.4em; text-align: left; vertical-align: top; }}
tr.fine td.word {{ background: #e5efe0; }} tr.no td.word {{ background: #f6d5d1; }} tr.unknown td.word {{ background: #e6e0f3; }} .verdict {{ font-weight: bold; }}
pre {{ white-space: pre-wrap; font-size: 0.8em; background: #f6f6f6; padding: 0.5em; }}
@media print {{ body {{ max-width: none; }} section {{ break-inside: avoid-page; }} a {{ color: inherit; text-decoration: none; }} }}
</style></head><body>
<h1>{_e(name)}</h1>
<p class="made">{_e(head_line)} A page whose state is not the table's <code>of</code> is stale.</p>
{chr(10).join(body)}
</body></html>
"""
    if one_file:
        def inline(m):
            path = out / html.unescape(m.group(2))
            return f'{m.group(1)}="data:image/png;base64,{base64.b64encode(path.read_bytes()).decode()}"' if path.exists() else m.group(0)
        page = re.sub(r'<a href="[^"]+">(<img [^>]+>)</a>', r"\1", page)
        page = re.sub(r'(src)="([^"]+\.png)"', inline, page)
    path = out / "index.html"
    path.write_text(page, encoding="utf-8")
    return path


def main(argv) -> int:
    if argv == ["--build-live"]:
        print("bower/live.html now carries bower/view3d.mjs as it stands" if build_live() else "bower/live.html already carries bower/view3d.mjs as it stands")
        return 0
    args = [a for a in argv if not a.startswith("--")]
    opts = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "") for a in argv if a.startswith("--"))
    wrong = sorted(set(opts) - {"out", "quick", "look", "one-file", "model-only"})
    if len(args) != 1 or not opts.get("out") or wrong:
        print(f"not known: --{', --'.join(wrong)}" if wrong else __doc__.strip().splitlines()[2].strip())
        return 2
    if not (Path(args[0]) / "structure.json").exists():
        print(f"{args[0]} holds no structure.json")
        return 1
    if "model-only" in opts:
        path, took = model_page(args[0], opts["out"], "one-file" in opts)
        print(f"wrote {path} in {took:.1f} s (the model alone, to turn)")
        return 0
    path, took, spent = report(args[0], opts["out"], "quick" in opts, "look" in opts, "one-file" in opts)
    page = path.read_text(encoding="utf-8")
    print(f"wrote {path} in {took:.1f} s ({'; '.join(f'{k} {v:.1f} s' for k, v in spent.items())}); {shown_chars(page)} characters shown outside the folded parts")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
