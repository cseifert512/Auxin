"""A sketch of a folder with no Blender (bower/sketch.py). Needs Pillow and numpy: python tests/test_sketch.py

The snapshots are read from ../releases; the grove is ignored by git and is passed over where it is not on this machine.
"""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import sketch  # noqa: E402

RELEASES = REPO.parent / "releases"
WILLOWS, GROVE = RELEASES / "crossed-willows-v1", RELEASES / "trial-grove-stop1"
RED = tuple(round(c * 255) for c in sketch.SAID["no"])


def reddish(rgb) -> bool:
    """Near the window's red, under any of the sketch's shading (it darkens a face by up to about four tenths)."""
    r, g, b = rgb[:3]
    return r > 110 and g < 0.45 * r and b < 0.45 * r


def red_near(img, xy, within: int = 8) -> bool:
    x0, y0 = round(xy[0]), round(xy[1])
    w, h = img.size
    return any(reddish(img.getpixel((x, y))) for x in range(max(0, x0 - within), min(w, x0 + within + 1)) for y in range(max(0, y0 - within), min(h, y0 + within + 1)))


def test_it_writes_a_picture_of_the_size_asked_for_the_willows_and_the_grove():
    for folder in (WILLOWS, GROVE):
        if not folder.exists():
            continue
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sketch.png"
            began = time.perf_counter()
            assert sketch.main([str(folder), f"--out={out}", "--size=700x450"]) == 0
            print(f"    {folder.name}: {time.perf_counter() - began:.2f} s")
            with sketch.Image.open(out) as img:
                assert img.size == (700, 450) and img.format == "PNG"


def test_a_folder_with_no_notes_still_draws_and_has_no_red():
    img, cam, said = sketch.sketch(WILLOWS, (700, 450), view="front")
    assert img.size == (700, 450) and "front" in said
    assert not any(reddish(img.getpixel((x, y))) for x in range(0, 700, 2) for y in range(0, 450, 2))


def test_a_line_painted_no_is_the_window_s_red_where_it_projects():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        at = [1.2, 0.0, 2.2096]  # where R.A and R.B cross, as meetings.py places it
        found = {"paint": {"R.A": {"step_m": 0.1, "says": "n" * 40}, "R.B": {"step_m": 0.1, "says": "n" * 40}},
                 "notes": [{"check": "timber.meet", "about": ["R.A", "R.B"], "says": "no", "text": "a made-up note for a test", "at": at}]}
        (folder / "notes.json").write_text(json.dumps(found), encoding="utf-8")
        img, cam, _ = sketch.sketch(folder, (700, 450), view="front")
        (xy,), _ = cam.project([at])
        assert red_near(img, xy), xy
        marked, _, _ = sketch.sketch(folder, (700, 450), view="front", marks=True)
        assert marked.size[0] == 700 and marked.size[1] > 450  # the strip under it
        about, _, _ = sketch.sketch(folder, (700, 450), about="R.A", marks=True)
        assert about.size[1] > 450


def test_an_unknown_view_id_phase_or_check_is_refused_in_words():
    for choice, said in (({"view": "nowhere"}, "There is no view 'nowhere' in structure.json: its views are front, plan."),
                         ({"about": "R.Z"}, "Nothing in this structure called 'R.Z' can be drawn"),
                         ({"phase": "y99"}, "There is no phase 'y99' in this structure"),
                         ({"check": "room.stems"}, "The notes say nothing of a check 'room.stems'")):
        try:
            sketch.sketch(WILLOWS, (300, 200), **choice)
        except sketch.SketchError as error:
            assert str(error).startswith(said), str(error)
        else:
            raise AssertionError(f"{choice} was drawn")


def test_a_turn_and_a_sheet():
    with tempfile.TemporaryDirectory() as tmp:
        assert sketch.main([str(WILLOWS), "--turn=4", f"--out={Path(tmp) / 'round'}", "--sheet", "--size=400x260"]) == 0
        names = sorted(p.name for p in Path(tmp).iterdir())
        assert names == ["round_000.png", "round_001.png", "round_002.png", "round_003.png", "round_sheet.png"]


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
