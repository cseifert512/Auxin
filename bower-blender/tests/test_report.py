"""The page that says where a design stands (bower/report.py). Plain Python: python tests/test_report.py

Writes pages for a copy of a frozen snapshot from ../releases in a scratch folder: about a minute, since the checks are run once.
"""
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import report  # noqa: E402

WILLOWS = REPO.parent / "releases" / "crossed-willows-v1"
FOLDED = re.compile(r"(?s)<details.*?</details>")


def note(check, about, text, says="no"):
    return {"check": check, "about": about, "text": text, "says": says}


def test_notes_of_one_kind_are_said_once_with_a_count_and_the_tool_s_names_stay_out_of_what_shows():
    items = [note("making.send", [c], f"{c[:2]}: the hole for {c} at 0.000 m is 0 mm from its start, where 44 mm is asked") for c in ("B2.c1", "B3.c1", "P1.c1", "P2.c1")]
    items.append(note("timber.meet", ["MT.1"], "MT.1 is stated bound, but P1 and B1 are not side by side there"))
    got = report.merged(items)
    assert got[0][0] == 4 and got[0][1].startswith("B2.c1, B3.c1, P1.c1 and 1 more: the hole for B2.c1") and got[1][0] == 1, got
    words = "By year 3 it covers 3.10 m (plants.cover). It rests on these guessed figures: clematis-armandi: extension.leaderMPerSeason 2.50 m. Fine  [standing.timber]"
    assert report._plain(words) == "By year 3 it covers 3.10 m. Fine", report._plain(words)


def test_what_shows_is_counted_without_the_folded_parts():
    page = "<html><head><title>x</title></head><body><p>five</p><details><summary>a</summary>" + "y" * 500 + "</details><p>six &amp;</p></body></html>"
    assert report.shown_chars(page) == len("five six &")


def test_a_command_that_fails_is_said_in_one_line_with_its_folder_named_as_the_commands_name_it():
    run = report.Run(WILLOWS)
    ok, said = run("table", "no-such-verb")
    assert not ok and "failed" in said and str(WILLOWS.resolve()) not in said and "\n" not in said, said
    assert run.clean(str(WILLOWS.resolve()).replace("\\", "/") + " and " + str(WILLOWS.resolve()).replace("\\", "\\\\")) == f"{run.shown} and {run.shown}"


def test_a_page_is_short_with_the_rest_folded_its_pictures_beside_it_nothing_outside_and_one_file_on_asking():
    if not WILLOWS.exists():
        print("    skipped: no releases beside this checkout")
        return
    scratch = Path(tempfile.mkdtemp())
    try:
        folder = scratch / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        began = time.perf_counter()
        path, took, spent = report.report(folder, scratch / "page", quick=True)
        page = path.read_text(encoding="utf-8")
        for heading in report.SECTIONS:
            assert f"<h2>{heading}</h2>" in page, heading
        assert report.shown_chars(page) <= report.SHOWN_CHARS, report.shown_chars(page)
        shown = FOLDED.sub("", page)
        assert not report.LIBRARY_KEY.search(re.sub(r"<[^>]+>", " ", shown)) and not re.search(r"\[[a-z]+\.[a-z.]+\]", shown)
        named = set(re.findall(r'(?:src|href)="([^"]+)"', page))
        assert named and all((path.parent / n).exists() for n in named), [n for n in named if not (path.parent / n).exists()]
        assert not re.search(r"[A-Za-z]:[\\/]|\\\\|/Users/|/home/|file:|https?:", page), re.search(r".{40}(?:[A-Za-z]:[\\/]|/Users/|/home/|file:|https?:).{40}", page)
        assert "<script" not in page and "@import" not in page and "url(" not in page
        assert "a picture of each piece" not in spent  # --quick
        again, took_again, _ = report.report(folder, scratch / "one", quick=True, one_file=True)  # the notes now kept: reused
        single = again.read_text(encoding="utf-8")
        assert "the notes reused" in single and all(src.startswith("data:image/png;base64,") for src in re.findall(r'src="([^"]+)"', single)) and "href=" not in single
        print(f"    {report.shown_chars(page)} characters shown; {took:.0f} s with the checks, {took_again:.0f} s with the notes kept; {time.perf_counter() - began:.0f} s in all")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print(f"{len(tests)} passed")
