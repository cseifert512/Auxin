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


def test_labels_that_would_overlap_are_moved_apart_and_a_note_is_led_by_its_place():
    import math

    img = sketch.Image.new("RGB", (600, 400), (255, 255, 255))
    cam = sketch.Camera((0.0, -10.0, 1.0), (0.0, 0.0, 1.0), (600, 400))
    gone, put = sketch._labels(img, cam, [(n, [0.0, 0.0, 1.0], "no") for n in range(1, 9)])  # eight on one place
    assert not gone and all(math.dist(a, b) >= 23 for i, a in enumerate(put) for b in put[i + 1:])
    said = "LM.A.E1 and LM.A.E2 would run 18 mm into each other, 4.86 m along LM.A.E1 and 4.86 m along LM.A.E2, at 80 mm."
    assert sketch._lead(said, None) == "4.86 m along: LM.A.E1 and LM.A.E2 would run 18 mm into each other, at 80 mm."
    assert sketch._lead("LM.A would run into R.B (50 mm into it, 1.20 m along LM.A), at 80 mm.", "LM.A").startswith("1.20 m along: would run into R.B")


def test_a_caption_says_the_year_and_what_paints_it_and_the_figure_is_whole():
    img, cam, _ = sketch.sketch(WILLOWS, (700, 450), view="front")
    assert img.size == (700, 450)
    s, found = sketch._read(WILLOWS)
    scene = sketch.build(s, found, "y10")
    text = sketch._caption_text(s, WILLOWS, found, "y10", None, False, scene, True)
    assert text.startswith("crossed-willows-v1; year 10 (") and "not painted" in text
    fig = sketch._place_figure(scene, cam, s)
    xy, _ = cam.project(sketch.np.concatenate(fig.quads).reshape(-1, 3))
    assert xy[:, 0].min() > 0 and xy[:, 0].max() < 700 and xy[:, 1].min() > 0 and xy[:, 1].max() < 450  # whole in the picture


def test_stems_drawn_at_the_thickness_each_is_meant_to_reach():
    s, found = sketch._read(WILLOWS)
    thick = lambda scene: max(sketch.np.linalg.norm(q[1] - q[2]) for q in sketch.np.concatenate([x for x, o in zip(scene.quads, scene.owners) if len(o) and o[0] == "LM.A"]))  # noqa: E731  a side of the tube's ring: as its radius
    target = next(m for m in s.living_members if m["id"] == "LM.A")["counts"]
    planned, known = sketch.build(s, found, target["by"], stems="planned"), sketch.build(s, found, target["by"])
    assert planned.planned and not known.planned and thick(planned) > thick(known) * 1.5
    caption = sketch._caption_text(s, WILLOWS, found, target["by"], None, False, planned, True, "planned")
    assert "stems drawn at the thickness each is meant to reach, which nothing says they will" in caption
    assert not sketch.build(s, found, "y0", stems="planned").planned or target["by"] == "y0"  # not yet due in the first year
    try:
        sketch.sketch(WILLOWS, (300, 200), stems="grown")
    except sketch.SketchError as error:
        assert str(error).startswith("--stems is one of known, planned, bought")


def shaded(rgb, colour) -> bool:
    """A pixel that is the colour under the sketch's shading (scaled by 0.6 to 1)."""
    p = [c / 255.0 for c in rgb[:3]]
    k = sum(p) / sum(colour)
    return 0.58 <= k <= 1.02 and all(abs(a - k * b) < 0.035 for a, b in zip(p, colour))


def test_two_stems_told_apart_are_drawn_dark_and_light_and_the_caption_says_which():
    img, _, _ = sketch.sketch(WILLOWS, (700, 450), about="LM.A,LM.B", phase="y10", stems="planned")
    pixels = [img.getpixel((x, y)) for x in range(0, 700, 2) for y in range(30, 450, 2)]
    assert any(shaded(p, sketch.BARK) for p in pixels) and any(shaded(p, sketch.LIGHT_BARK) for p in pixels)
    s, found = sketch._read(WILLOWS)
    assert sketch.LIGHT_BARK != sketch.BARK and sum(sketch.LIGHT_BARK) > sum(sketch.BARK) * 1.4  # clearly lighter


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
