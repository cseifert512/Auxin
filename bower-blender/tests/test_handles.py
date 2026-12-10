"""Where a person takes hold of a timber (bower/handles.py), held against the table's own nudge. Plain Python: python tests/test_handles.py"""
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import handles as H  # noqa: E402
from bower import table as T  # noqa: E402

WILLOWS = REPO.parent / "releases" / "crossed-willows-v1"


def test_nudging_anchor_i_by_d_moves_handle_i_by_d_and_no_other():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        before = H.handles(T.read(folder))
        assert before and {h["kind"] for h in before} <= {"end", "middle"}
        first = before[0]["line"]
        mine = [h for h in before if h["line"] == first]
        assert mine[0]["kind"] == "end" and mine[-1]["kind"] == "end" and [h["anchor"] for h in mine] == list(range(len(mine)))
        for i in (0, len(mine) - 1, len(mine) // 2):
            was = H.handles(T.read(folder))
            d = (0.05, -0.02, 0.03)
            T.nudge(str(folder), first, i, d)
            now = H.handles(T.read(folder))
            assert len(now) == len(was)
            for a, b in zip(was, now):
                moved = [round(y - x, 6) for x, y in zip(a["at"], b["at"])]
                if a["line"] == first and a["anchor"] == i:
                    assert moved == [round(v, 6) for v in d], (i, moved)
                else:
                    assert moved == [0.0, 0.0, 0.0], (a, b)


def test_a_moved_handle_is_said_as_the_table_s_move():
    assert H.nudge_words("B1", 2, (0.005, 0.0, -0.01)) == "nudge B1 2 0.005 0 -0.01"
    assert H.nudge_words("R.A", 0, (-0.0, 0.12345, 1.0)) == "nudge R.A 0 0 0.1235 1"


def test_the_points_along_a_timber_run_end_to_end_evenly_by_length():
    s = T.read(WILLOWS)
    got = H.along(s)
    line = s.lines[0]
    mine = got[line.id]
    ends = H.handles(s)
    first = [h for h in ends if h["line"] == line.id]
    assert abs(mine["length"] - line.path.length) < 1e-6
    assert all(abs(a - b) < 1e-6 for a, b in zip(mine["points"][0], first[0]["at"])) and all(abs(a - b) < 1e-6 for a, b in zip(mine["points"][-1], first[-1]["at"]))
    gaps = [sum((x - y) ** 2 for x, y in zip(p, q)) ** 0.5 for p, q in zip(mine["points"], mine["points"][1:])]
    assert max(gaps) <= H.ALONG_STEP_M + 1e-6  # chords no longer than the step: a click is placed to within it


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print(f"{len(tests)} passed")
