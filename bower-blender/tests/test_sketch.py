"""A sketch of a folder with no Blender (bower/sketch.py). Needs Pillow and numpy: python tests/test_sketch.py

The snapshots are read from ../releases; the grove is ignored by git and is passed over where it is not on this machine.
"""
import json
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402
from bower import sketch  # noqa: E402
from bower import structure  # noqa: E402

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


def with_notes(tmp, found, more=None):
    """A copy of the willows with made-up notes beside it (and other files, by name)."""
    folder = Path(tmp) / WILLOWS.name
    shutil.copytree(WILLOWS, folder)
    (folder / "notes.json").write_text(json.dumps(found), encoding="utf-8")
    for name, content in (more or {}).items():
        (folder / name).write_text(json.dumps(content), encoding="utf-8")
    return folder


PAINTED_NO = {"paint": {"R.A": {"step_m": 0.1, "says": "n" * 40}}, "notes": [{"check": "timber.meet", "about": ["R.A"], "says": "no", "text": "made up", "at": [1.2, 0.0, 2.2096]},
                                                                            {"check": "timber.meet", "about": ["R.B"], "says": "unknown", "text": "It touches no other timber, made up."},
                                                                            {"check": "timber.meet", "about": ["LM.A"], "says": "fine", "text": "made up"}]}


def test_plain_paints_nothing_and_outlines_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        folder = with_notes(tmp, PAINTED_NO)
        img, _, _ = sketch.sketch(folder, (700, 450), view="front", plain=True)
        assert img.size == (700, 450)  # no legend under it
        assert not any(reddish(img.getpixel((x, y))) for x in range(0, 700, 2) for y in range(20, 450, 2))


def test_a_thing_whose_word_is_no_has_a_red_outline_outside_it():
    s, _ = sketch._read(WILLOWS)
    scene = sketch.build(s, {"notes": [{"check": "room.stems", "about": ["LM.A"], "says": "no", "text": "made up"}]}, "y10")
    assert scene.alarm == {"LM.A"}  # a stem no paint reaches, named no by a note
    cam = sketch._fitted(scene, sketch._orbit(*sketch._middle(scene), 200.0, 22.0, (700, 450)))
    img = sketch.draw(scene, cam, s)
    assert sum(reddish(img.getpixel((x, y))) for x in range(0, 700) for y in range(0, 450)) > 200  # a ring of red, though the stem itself is brown
    quiet = sketch.build(s, None, "y10")
    assert not quiet.alarm


def test_a_plan_is_straight_down_with_north_and_a_grid():
    img, cam, said = sketch.sketch(WILLOWS, (700, 450), plan=True)
    assert cam.ortho_m is not None and cam.forward[2] < -0.999 and "plan" in said
    assert abs(cam.right[0] - 1.0) < 1e-9 and abs(cam.up[1] - 1.0) < 1e-9  # east to the right, north up
    s, found = sketch._read(WILLOWS)
    scene = sketch.build(s, found, "y0")
    bare, gridded = sketch.draw(scene, cam, s), sketch.draw(scene, cam, s, plan=True)  # the same, with and without the grid and the north arrow
    differ = sum(bare.getpixel((x, y)) != gridded.getpixel((x, y)) for x in range(0, 700, 2) for y in range(0, 450, 2))
    assert differ > 300, differ


def test_places_are_drawn_faint_and_named_in_every_view():
    s, found = sketch._read(WILLOWS)
    s.places = [{"id": "PL.1", "at": [1.2, -1.5], "size": [1.6, 0.8], "turned": 0, "headroom_m": 2.2, "note": ""}]
    scene = sketch.build(s, found, "y0")
    (pid, corners), = scene.places
    assert pid == "PL.1" and len(corners) == 8 and abs(corners[4][2] - corners[0][2] - 2.2) < 1e-9
    assert sum(1 for seg in scene.segments if seg[3] == "PL.1") == 12
    for cam in (sketch._fitted(scene, sketch._orbit(*sketch._middle(scene), 200.0, 22.0, (700, 450))), None):
        if cam is None:  # the plan
            img, cam, _ = sketch.sketch(WILLOWS, (700, 450), plan=True, s=s, found=found)
        else:
            img = sketch.draw(scene, cam, s)
        (xy,), _ = cam.project([corners[0]])
        x0, y0 = round(xy[0]), round(xy[1])
        near = [img.getpixel((x, y)) for x in range(max(0, x0 - 4), min(700, x0 + 5)) for y in range(max(0, y0 - 4), min(450, y0 + 5))]
        assert any(abs(p[2] - p[0]) > 15 for p in near), near  # the box's blue-grey edge, where the timber is grey


def test_cables_are_at_least_two_pixels_wide_in_their_own_colour_and_off_their_face():
    s, found = sketch._read(WILLOWS)
    s.cables = [{"id": "C.1", "kind": "along", "line": "R.A", "from_m": 0.5, "to_m": 3.0, "side": "depth+", "off_m": 0.004, "diameter_mm": 4, "surface": "smooth", "standing": {"status": "given", "source": "made up"}}]
    scene = sketch.build(s, None, "y0", plain=True)
    segs = [seg for seg in scene.segments if seg[3] == "C.1"]
    assert segs and all(seg[4] / 2 >= 2 for seg in segs) and all(seg[2] == sketch.CABLE for seg in segs)
    on_face = sketch.structure.cable_points(s, s.cables[0], sketch.STEP_M)
    assert abs(sketch.np.linalg.norm(sketch.np.asarray(segs[0][0]) - sketch.np.asarray(on_face[0])) - sketch.CABLE_OFF_M) < 1e-6
    seen = 0
    for bearing in (0.0, 90.0, 180.0, 270.0):  # from whichever side the face it is on looks to
        cam = sketch._fitted(scene, sketch._orbit(*sketch._middle(scene), bearing, 22.0, (700, 450)))
        img = sketch.draw(scene, cam, s)
        seen = max(seen, sum(1 for x in range(0, 700) for y in range(0, 450) for p in (img.getpixel((x, y)),) if p[2] > p[0] + 40 and p[1] > p[0] + 30))
    assert seen > 40, seen


def test_notes_with_no_place_are_listed_with_no_dot_and_fine_ones_counted():
    s, _ = sketch._read(WILLOWS)
    rows = sketch._placeless(s, PAINTED_NO, None, None)
    assert rows[0] == (None, "unknown", "whole line R.B: It touches no other timber, made up.") and rows[-1] == (None, "fine", "and 1 note with no place that says fine")
    with tempfile.TemporaryDirectory() as tmp:
        folder = with_notes(tmp, PAINTED_NO)
        img, _, _ = sketch.sketch(folder, (700, 450), view="front", marks=True)
        assert img.size[1] > 450 + 26  # the legend, then a strip with three rows


def test_stems_are_drawn_as_the_panel_says_and_the_caption_says_where_that_comes_from():
    s, _ = sketch._read(WILLOWS)
    found = {"stems": {"LM.A": {"y10": {"low_mm": 92, "high_mm": 98, "from": "observed"}}, "LM.B": {"y10": {"low_mm": None, "from": "stock"}}}}
    out, unknown, sources = sketch.thickness(s, found, "y10")
    assert out == {"LM.A": 92.0, "LM.B": None} and unknown == [] and sources == {"LM.A": "measured on stems of this kind, the low figure of 92 to 98 mm", "LM.B": "as bought"}
    scene = sketch.build(s, found, "y10")
    caption = sketch._caption_text(s, WILLOWS, found, "y10", None, False, scene, True)
    assert "LM.A drawn 92 mm: measured on stems of this kind" in caption, caption


def test_each_year_s_stem_is_drawn_at_the_plants_low_figure_and_a_year_not_known_says_what_is_missing():
    s, _ = sketch._read(WILLOWS)
    lost = "A stem of salix-alba measured at the foot 5 seasons after planting, in its observations."
    by_phase = {"y0": {"low_mm": 30, "high_mm": 30, "from": "stock", "status": "given"},
                "y5": {"low_mm": None, "high_mm": None, "from": None, "status": "unknown", "missing": lost},
                "y10": {"low_mm": 92, "high_mm": 98, "from": "observed", "status": "guess"}}
    found = {"notes": [{"check": "living.thick", "about": [m], "says": "unknown", "text": "made up", "figures": {"thickness_by_phase": by_phase}} for m in ("LM.A", "LM.B")]}
    late, early = sketch.build(s, found, "y10"), sketch.build(s, found, "y5")
    assert not late.unsized and late.sources["LM.A"] == (92.0, "measured on stems of this kind, the low figure of 92 to 98 mm (a guess)")
    caption = sketch._caption_text(s, WILLOWS, found, "y10", None, False, late, True)
    assert "LM.A and 1 more drawn 92 mm: measured on stems of this kind, the low figure of 92 to 98 mm (a guess)" in caption, caption
    assert sorted(early.unsized) == ["LM.A", "LM.B"] and early.missing["LM.A"] == lost.rstrip(".")
    caption = sketch._caption_text(s, WILLOWS, found, "y5", None, False, early, True)
    assert "stems drawn as bought: no thickness is known for year 5; for each the plants' voice is missing a stem of salix-alba measured at the foot 5 seasons after planting" in caption, caption
    thick = lambda scene: max(sketch.np.linalg.norm(q[1] - q[2]) for q in sketch.np.concatenate([x for x, o in zip(scene.quads, scene.owners) if len(o) and o[0] == "LM.A"]))  # noqa: E731
    assert thick(late) > thick(early) * 2  # 92 mm against 30 as bought


def test_each_plant_s_route_is_drawn_green_slow_then_paler_to_fast_and_nothing_without_the_answer():
    s, _ = sketch._read(WILLOWS)
    cover = {"checks": [{"id": "plants.cover"}], "notes": [{"check": "plants.cover", "about": ["PL.A"], "says": "unknown", "text": "made up",
                                                           "figures": {"route": [{"on": "R.A", "from_m": 0.0, "to_m": 2.0}, {"on": "R.B", "from_m": 1.0, "to_m": 3.0}], "by_phase": {"y5": {"slow_m": 1.0, "fast_m": 2.5}}}}]}
    scene = sketch.build(s, None, "y5", cover=cover)
    slow = [r for r in scene.routes if r[2] == sketch.GREEN_SLOW]
    fast = [r for r in scene.routes if r[2] == sketch.GREEN_FAST]
    length = lambda rs: sum(float(sketch.np.linalg.norm(b - a)) for a, b, _ in rs)  # noqa: E731
    assert abs(length(slow) - 1.0) <= 0.11 and abs(length(fast) - 1.5) <= 0.11, (length(slow), length(fast))
    assert sketch.build(s, None, "y10", cover=cover).routes == []  # no figure for that year
    assert sketch.build(s, None, "y5", cover={"checks": [], "notes": cover["notes"]}).routes == [] and sketch.build(s, None, "y5").routes == []
    with tempfile.TemporaryDirectory() as tmp:
        folder = with_notes(tmp, {}, {"voice.plants.json": cover})
        img, _, _ = sketch.sketch(folder, (700, 450), view="front", phase="y5")
        green = [p for x in range(0, 700, 2) for y in range(0, 450, 2) for p in (img.getpixel((x, y)),) if p[1] > p[0] + 50 and p[1] > p[2] + 50]
        assert green


def test_a_place_taken_out_of_brackets_leaves_no_empty_brackets():
    led = sketch._lead("MT.4 is stated bolted: N.1 and E.1 meet at 88 degrees (4.12 m along N.1 and 4.39 m along E.1) and are bolted", "MT.4")
    assert "()" not in led and led.startswith("4.12 and 4.39 m along: MT.4 is stated bolted: N.1 and E.1 meet at 88 degrees and are bolted"), led


def test_years_are_framed_alike_and_a_line_taken_away_is_a_ghost_from_that_year():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        (folder / "notes.json").unlink(missing_ok=True)
        record = json.loads((folder / "structure.json").read_text(encoding="utf-8"))
        record["lines"] = {"R.B": {"phases": {"from": None, "until": "y5"}}}  # R.B taken away in year 5
        (folder / "structure.json").write_text(json.dumps(record), encoding="utf-8")
        seen, real = [], sketch.draw

        def watched(scene, cam, s, **kw):
            ghost = {o[0] for g, o in zip(scene.ghost, scene.owners) if len(o) and g.all()}
            seen.append((tuple(cam.location), tuple(cam.target), cam.lens_mm, cam.ortho_m, "R.B" in ghost))
            return real(scene, cam, s, **kw)
        sketch.draw = watched
        try:
            for choices in ({"plain": True}, {"plan": True}, {"about": "R.B"}):
                seen.clear()
                pictures = sketch.years(folder, (500, 320), **choices)
                assert [label.split(":")[0] for label, _ in pictures] == ["year 0 (Planted)", "year 3 (Year 3)", "year 5 (Year 5)", "year 10 (Year 10)"], [p[0] for p in pictures]
                frames = seen[1:]  # the first draw only chose the framing
                assert len(frames) == 4 and len({f[:4] for f in frames}) == 1, choices  # one camera for every year
                assert [f[4] for f in frames] == [False, False, True, True], frames
                assert "R.B is taken away" in pictures[2][0] and "nothing in the structure changes" in pictures[1][0]
        finally:
            sketch.draw = real
        sheet = sketch.sheet(pictures)
        assert sheet.size[0] > 500


def test_a_tried_nudge_shows_the_line_in_two_places_and_leaves_the_folder_as_it_was_to_the_byte():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        files = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
        seen, real = [], sketch.draw

        def watched(scene, cam, s, **kw):
            quads, _, _, _, ghost, owners = scene.arrays()
            full = quads[(owners == "R.B") & ~ghost].reshape(-1, 3)
            then = quads[ghost & (owners == "")].reshape(-1, 3)
            seen.append((full.mean(axis=0) if len(full) else None, then.mean(axis=0) if len(then) else None, tuple(cam.location)))
            return real(scene, cam, s, **kw)
        sketch.draw = watched
        try:
            nudge = f"python -m bower.table nudge {folder} R.B -1 0 0 0.4"
            for choices in ({}, {"plain": True}):
                seen.clear()
                (label, img), = sketch.try_pictures(folder, [nudge], (500, 320), wait_s=0.0, **choices)
                full, then, _ = seen[-1]
                assert full is not None and then is not None, seen  # drawn full where it would be, and as a ghost where it is
                assert 0.05 < full[2] - then[2] < 0.4, (full, then)  # the end raised 0.4 m: the line as a whole rises by part of that
            seen.clear()
            pictures = sketch.try_pictures(folder, [nudge], (500, 320), side_by_side=True, wait_s=0.0, plain=True)
            assert [p[0].split(";")[0] for p in pictures] == ["now, before the moves tried", "after the moves tried"]
            assert len({f[2] for f in seen}) == 1  # now and after from one camera
        finally:
            sketch.draw = real
        assert {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()} == files  # nothing in the folder changed, nor came


def test_a_try_takes_what_try_takes_short_moves_and_moves_with_commas_in_them():
    assert sketch.split_tries("7,8,9") == ["7", "8", "9"] and sketch.split_tries("7 8") == ["7", "8"]
    assert sketch.split_tries("restring S11 --through=B1,P2") == ["restring S11 --through=B1,P2"]
    assert sketch.split_tries("restring S11 --through=B1,P2, restring S8 --through=B5") == ["restring S11 --through=B1,P2", "restring S8 --through=B5"]
    assert sketch.split_tries("branch B9 P1@1 --to=0.5,1,2") == ["branch B9 P1@1 --to=0.5,1,2"]  # a number after a move's comma is the move's own
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        (label, img), = sketch.try_pictures(folder, ["nudge R.B -1 0 0 0.4"], (400, 260), wait_s=0.0)  # short, as `try` takes it
        assert img.size[0] == 400
        try:
            sketch.try_pictures(folder, ["frobnicate R.B"], (400, 260), wait_s=0.0)
            raise AssertionError("what is not a move was taken")
        except sketch.SketchError:
            pass


def test_a_try_outlines_red_only_the_noes_it_brings_and_what_it_makes_in_violet():
    no = lambda check, about, kind="k": {"check": check, "about": about, "says": "no", "kind": kind}  # noqa: E731
    before = {"notes": [no("timber.meet", ["MT.2", "P2", "B5"]), no("making.send", ["P1.c1"]), {"check": "x", "about": ["R1"], "says": "fine"}]}
    after = {"notes": [no("making.send", ["P1.c1"], "other words"), no("room.spans", ["S11", "B1"])]}
    brought, stays, gone = sketch.noes_brought(before, after)
    assert [n["about"] for n in brought] == [["S11", "B1"]] and (stays, gone) == (1, 1)  # the same check about the same things is the same no, its kind read differently
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        s = structure.read(folder, sound=False)
        ids = [m.id for m in s.lines]
        found = {"notes": [no("timber.meet", ids)]}  # a no on every timber: the plain picture outlines each red
        seen, real = [], sketch.draw

        def watched(scene, cam, s, **kw):
            seen.append((set(scene.alarm), set(scene.tried)))
            return real(scene, cam, s, **kw)
        sketch.draw = watched
        try:
            sketch.sketch(folder, (300, 200), s=s, found=found)
            sketch.sketch(folder, (300, 200), s=s, found=found, alarm={ids[0]}, tried={ids[1], "nothing such"})
        finally:
            sketch.draw = real
        assert seen[0] == (set(ids), set()) and seen[1] == ({ids[0]}, {ids[1]}), seen
    words = sketch._try_key([no("room.spans", ["S11", "B1"])], 12, 6, set(), False)
    assert "outlined red: a no the moves bring (1, on" in words and "12 no there before and still there" in words and "6 no there before gone" in words
    assert "bring no new no" in sketch._try_key([], 3, 0, set(), False)


def test_what_was_tried_is_said_in_one_line_that_a_caption_does_not_break():
    assert sketch.tried_words([{"did": "reshape", "thing": "E.1", "facing": "section turned 40"}, {"did": "reshape", "thing": "E.2", "facing": "section turned 40"}]) == "tried: 2 moves (E.1, E.2: sections turned)"
    said = sketch.tried_words([{"did": "train", "thing": "LM.5"}, {"did": "bond", "thing": "BD.5"}, {"did": "join", "thing": "MT.6"}, {"did": "join", "thing": "MT.7"}])
    assert said == "tried: 4 moves (LM.5 trained, BD.5 bonded, MT.6 and MT.7 joined)" and "; " not in said, said
    assert sketch.tried_words([{"did": "restring", "cable": "S11"}, {"did": "restring", "cable": "S8"}]) == "tried: 2 moves (S11, S8: restrung)"  # a cable's move names its cable


def test_what_moves_with_a_line_is_found_moved():
    s = structure.read(WILLOWS, sound=False)
    assert sketch.moved_by(s, s) == set()
    from dataclasses import replace
    line = s.lines[0]
    a = line.path.anchors[-1]
    from bower.centreline import Anchor, BezierPath
    raised = Anchor(tuple(a.co[:2]) + (a.co[2] + 0.3,), a.handle_left, a.handle_right, a.depth_axis)
    after = replace(s, lines=[replace(line, path=BezierPath(list(line.path.anchors[:-1]) + [raised]))] + list(s.lines[1:]))
    moved = sketch.moved_by(s, after)
    assert line.id in moved and not ({m.id for m in s.lines[1:]} & moved)
    assert {m["id"] for m in s.living_members if isinstance(m, dict) and m.get("along") == line.id} <= moved


def colours_of(scene, owner):
    return {tuple(c) for c, o in zip(scene.colours, scene.owners) if len(o) and o[0] == owner for c in c}


COSTLY = {"checks": [{"id": "making.laminate", "asks": "Can our line laminate it?", "book": "making"}, {"id": "timber.meet", "asks": "Do they meet?", "book": None}],
          "paint": {"R.A": {"step_m": 0.1, "says": "c" * 40}, "R.B": {"step_m": 0.1, "says": "c" * 40}},
          "paint_by_check": {"making": {"R.A": {"step_m": 0.1, "says": "c" * 40}, "R.B": {"step_m": 0.1, "says": "c" * 40}},
                             "timber.meet": {"R.B": {"step_m": 0.1, "says": "u" * 40}}},
          "notes": [{"check": "making.laminate", "about": ["R.A"], "says": "costs", "text": "made up", "figures": {"glue_lines": 40, "deep": {"count": 9}}},
                    {"check": "making.laminate", "about": ["R.B"], "says": "costs", "text": "made up", "figures": {"glue_lines": 120, "deep": {"count": 9}}},
                    {"check": "timber.meet", "about": ["R.B"], "says": "unknown", "text": "made up", "moves": [{"do": "meet", "command": "python -m bower.table meet x MT.1 bolted", "words": "State it bolted."}]}]}


def test_costs_are_not_painted_unless_asked_and_an_unknown_is_not_hidden_under_one():
    s, _ = sketch._read(WILLOWS)
    quiet = sketch.build(s, COSTLY, "y0")
    assert colours_of(quiet, "R.A") == {sketch.TIMBER}  # its costs are its own colour
    assert tuple(sketch.SAID["unknown"]) in colours_of(quiet, "R.B")  # the merged paint says costs there: each check's own paint keeps the unknown
    loud = sketch.build(s, COSTLY, "y0", costs=True)
    assert tuple(sketch.SAID["costs"]) in colours_of(loud, "R.A")
    assert sketch.costs_noted(COSTLY) == 2 and sketch.costs_noted(COSTLY, "timber.meet") == 0
    items = sketch.legend_items(["fine", "no", "unknown"], "costs: 2 notes, not painted (--costs)")
    assert items[-1] == (None, "costs: 2 notes, not painted (--costs)") and not any(label == "costs" for _, label in items)
    with tempfile.TemporaryDirectory() as tmp:
        folder = with_notes(tmp, COSTLY)
        bare, _, _ = sketch.sketch(folder, (700, 450), view="front")
        assert bare.size[1] > 450  # the legend says the costs not painted
        plain, _, _ = sketch.sketch(folder, (700, 450), view="front", plain=True)
        assert plain.size == (700, 450)  # --plain as it was: no legend


def test_costs_with_a_check_are_graded_light_to_dark_by_its_own_figure():
    s, _ = sketch._read(WILLOWS)
    scene = sketch.build(s, COSTLY, "y0", check="making.laminate", costs=True)  # its paint is kept under its book, "making"
    graded = scene.grade
    assert graded["by"] == "glue_lines" and graded["ends"] == ((40.0, "R.A"), (120.0, "R.B"))
    near = lambda owner, colour: any(max(abs(a - b) for a, b in zip(c, colour)) < 1e-9 for c in colours_of(scene, owner))  # noqa: E731
    assert near("R.A", sketch.COSTS_LIGHT) and near("R.B", sketch.COSTS_DARK)
    (_, label), = [i for i in sketch.legend_items(["costs"], "", graded)]
    assert label == "costs, light to dark by glue lines: 40 (R.A) to 120 (R.B)", label
    flat = {**COSTLY, "notes": [dict(n, figures={"deep": {"count": 9}}) for n in COSTLY["notes"]]}
    assert "no figure that differs" in sketch.build(s, flat, "y0", check="making.laminate", costs=True).grade["why"]
    assert sketch.build(s, COSTLY, "y0", check="making.laminate").grade is None  # graded only with --costs


def test_an_unknown_is_painted_only_where_a_move_at_the_table_would_answer_it_and_its_offer_is_marked():
    s, _ = sketch._read(WILLOWS)
    found = {"checks": [{"id": "making.twist", "asks": "Does it twist?", "book": None}, {"id": "timber.meet", "asks": "Do they meet?", "book": None}],
             "paint": {"R.A": {"step_m": 0.1, "says": "u" * 40}, "R.B": {"step_m": 0.1, "says": "u" * 40}},
             "notes": [{"check": "making.twist", "about": ["R.A"], "says": "unknown", "text": "Only the maker's figures settle it."},
                       {"check": "timber.meet", "about": ["R.B"], "says": "unknown", "text": "made up", "at": [1.2, 0.0, 2.2096],
                        "moves": [{"do": "meet", "command": "python -m bower.table meet x MT.1 bolted", "words": "State what this meeting is: bolted, made up."}]},
                       {"check": "making.twist", "about": ["R.B"], "says": "unknown", "text": "made up", "moves": [{"do": "ease", "words": "Ease it, in words only."}]}],
             "offers": [{"n": 1, "note": 1, "notes": [1], "command": "python -m bower.table meet x MT.1 bolted", "words": "State what this meeting is: bolted, made up.", "check": "timber.meet", "about": ["R.B"]}]}
    quiet = sketch.build(s, found, "y0")
    assert colours_of(quiet, "R.A") == {sketch.TIMBER} and tuple(sketch.SAID["unknown"]) in colours_of(quiet, "R.B")
    assert tuple(sketch.SAID["unknown"]) in colours_of(sketch.build(s, found, "y0", unknown=True), "R.A")  # --unknown paints them all
    assert sketch.unknowns_unanswerable(found) == 2 and sketch.unknowns_unanswerable(found, "timber.meet") == 0
    (n, at, word, text), = sketch._offer_marks(quiet, None, found, None, False, False)
    assert (n, at, word, text) == (1, [1.2, 0.0, 2.2096], "unknown", "R.B: state what this meeting is"), text
    assert sketch._offer_marks(quiet, None, found, "making.twist", False, False) == []  # only offers of painted notes
    assert sketch._offer_marks(quiet, None, {**found, "unnumbered": True}, None, False, False) == []
    no = {**found, "notes": [dict(found["notes"][1], says="no", at=None)]}
    no["offers"] = [dict(found["offers"][0], note=0, notes=[0])]
    (_, at, word, _), = sketch._offer_marks(sketch.build(s, no, "y0"), None, no, None, False, False)
    assert word == "no" and len(at) == 3  # no place of its own: the middle of what it is about
    items = sketch.legend_items(["fine", "no", "unknown"], ["unknown with nothing to do at the table: 2 notes, not painted (--unknown)"])
    assert items[-1][1].startswith("unknown with nothing to do at the table: 2 notes")


def test_an_answerable_unknown_paints_only_its_own_check_s_stretch():
    found = {"checks": [{"id": "making.twist", "book": "making"}, {"id": "timber.meet", "book": None}],
             "paint": {"R.B": {"step_m": 0.1, "says": "u" * 40}},
             "paint_by_check": {"making": {"R.B": {"step_m": 0.1, "says": "f" * 20 + "u" * 20}}, "timber.meet": {"R.B": {"step_m": 0.1, "says": "u" * 20 + "f" * 20}}},
             "notes": [{"check": "making.twist", "about": ["R.B"], "says": "unknown", "text": "Only the maker's figures settle it."},
                       {"check": "timber.meet", "about": ["R.B"], "says": "unknown", "text": "made up", "moves": [{"command": "python -m bower.table meet x MT.1 bolted", "words": "State it."}]}]}
    assert sketch._paint(found, None, None, False, False)["R.B"]["says"] == "u" * 20 + "f" * 20  # the twist's stretch is not painted
    assert sketch._paint(found, None, None, False, True)["R.B"]["says"] == "u" * 40
    assert sketch._paint(found, None, "making.twist", False, False)["R.B"]["says"] == "f" * 20 + "." * 20


def test_a_near_miss_is_seen_square_to_the_gap_with_its_figure_from_the_meetings_measure():
    s, _ = sketch._read(WILLOWS)
    got = sketch.nearest(s, "R.A", "R.B")
    from bower import meetings
    if hasattr(meetings, "how_near"):
        said = meetings.how_near(s, "R.A", "R.B")
        assert abs(got["clear_m"] - said["clear_m"]) < 1e-9 and "as the meetings check measures it" in got["how"]
    else:  # as the code falls back: the centre lines, said so
        print("    meetings.how_near is not in this checkout: the centre-line figure is tested instead")
        assert "centre line to centre line" in got["how"]
    across = sketch._across(got)
    assert abs(float(sketch.np.linalg.norm(across)) - 1.0) < 1e-9 and abs(across @ got["ta"]) < 0.2  # square to the first line where they pass
    img = sketch.near(WILLOWS, "R.A", "R.B", (500, 320))
    assert img.size == (500, 320)
    for pair in (("R.A", "R.Z"), ("R.A", "R.A")):
        try:
            sketch.nearest(s, *pair)
        except sketch.SketchError:
            pass
        else:
            raise AssertionError(pair)
    with tempfile.TemporaryDirectory() as tmp:
        assert sketch.main([str(WILLOWS), "--near=R.A", f"--out={Path(tmp) / 'n.png'}"]) == 1  # one line is refused in words


def test_two_timbers_that_cross_are_seen_from_across_their_face_each_filling_a_tenth_of_the_picture():
    size = (700, 450)
    seen = {}
    sketch.near(WILLOWS, "R.A", "R.B", size, seen=seen)
    cam, scene, middle, reach = seen["cam"], seen["scene"], seen["middle"], seen["reach"]
    w, h = size
    for line in ("R.A", "R.B"):
        pts = sketch.np.array([p for p in scene.points[line] if sketch.np.linalg.norm(sketch.np.asarray(p) - middle) <= reach * 2], dtype=float)
        xy, z = cam.project(pts)
        xy = xy[z > 0]
        x0, y0 = sketch.np.clip(xy.min(axis=0), 0, [w, h])
        x1, y1 = sketch.np.clip(xy.max(axis=0), 0, [w, h])
        share = (x1 - x0) * (y1 - y0) / (w * h)
        assert share >= 0.1, (line, round(float(share), 3))


def test_a_tie_to_a_block_is_drawn():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / WILLOWS.name
        shutil.copytree(WILLOWS, folder)
        path = folder / "structure.json"
        s = json.loads(path.read_text(encoding="utf-8"))
        s["blocks"] = [{"id": "house", "at": [0.0, 3.0], "size": [6.0, 2.0], "turned": 0.0, "height_m": 4.0}]
        s["ties"] = [{"id": "TY1", "line": "R.A", "at_m": 1.0, "to": "house", "point": [0.0, 2.0, 1.0], "holds": "pin"}]
        path.write_text(json.dumps(s, indent=2), encoding="utf-8")
        st, found = sketch._read(folder)
        scene = sketch.build(st, found, sketch._phase(st, None, None), None, "known")
        rods = [seg for seg in scene.segments if seg[3] == "TY1"]
        assert len(rods) == 1 and tuple(rods[0][1]) == (0.0, 2.0, 1.0) and rods[0][4] == sketch.TIE_PX, rods


def test_one_sheet_for_a_look_has_the_picture_the_plan_the_years_and_the_moves_under_them():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "needs.png"
        assert sketch.main([str(WILLOWS), "--needs", "--sheet", f"--out={out}", "--size=300x200"]) == 0
        with sketch.Image.open(out) as img:
            s, _ = sketch._read(WILLOWS)
            assert img.width >= 2000 and img.height > 200 * 2  # two rows at the least: the picture, the plan and each year


PIECE = {"id": "P9", "section_mm": [60.0, 100.0], "length_m": 2.0, "flat": [[x / 10.0, 0.0, 0.0] for x in range(21)], "twist_deg": [[0.0, -90.0], [2.0, -90.0]],
         "making": {"plan": {"stack": {"lamellae": {"count": 5, "thickness_mm": 20.0}, "layers": {"count": 2, "thickness_mm": 30.0}}},
                    "features": {"schema": "bower.features/1", "features": [
                        {"kind": "foot", "for": "P9.start.foot", "at_m": 0.0, "end": "start", "detail": {"holds": "stiff", "what": "a made-up shoe"}},
                        {"kind": "notch", "for": "MT.1", "other": "B9", "at_m": 1.0, "face": "width+", "length_mm": 80.0, "width_mm": 100.0, "depth_mm": 20.0, "skew_deg": 0.0, "pass_mm": 40.0,
                         "bottom_centre_mm": [1000.0, 0.0, 10.0], "normal": [0.0, 0.0, 1.0], "along": [1.0, 0.0, 0.0], "across": [0.0, 1.0, 0.0]},
                        {"kind": "hole", "for": "P9.c1", "at_m": 1.8, "through": "a cable's fixing", "centre_mm": [1800.0, 0.0, -30.0], "axis": [0.0, 0.0, -1.0], "stated": ["where it is"], "not_stated": ["the hole's diameter"]}]}}}


def test_a_piece_is_drawn_from_its_own_figures_its_notch_from_the_feature_s_numbers():
    solid = sketch.piece_solid(PIECE)
    assert abs(abs(solid["W"][5] @ [0.0, 0.0, 1.0]) - 1.0) < 1e-9 and abs(abs(solid["D"][5] @ [0.0, 1.0, 0.0]) - 1.0) < 1e-9  # at -90 the depth lies in the piece's plane
    old = sketch.notch_shape(PIECE["making"]["features"]["features"][1], solid)
    assert old["schema"] == 1 and any(sketch.V1_WORDS in x for x in old["said"]) and not old["red"]
    assert abs(old["mouth"][:, 2].mean() - 0.030) < 1e-9 and abs(old["floor"][:, 2].mean() - 0.010) < 1e-9  # its mouth on the face 30 mm out, its floor 20 mm in
    assert abs(sketch.np.ptp(old["floor"][:, 0]) - 0.080) < 1e-9 and abs(sketch.np.ptp(old["floor"][:, 1]) - 0.100) < 1e-9  # square across: 80 mm along, the piece's own 100 mm across
    real = sketch.piece_figures
    sketch.piece_figures = lambda folder, pid: (PIECE, ["P9: 3 features to cut or fix", "  1.000 m: notch for MT.1 (B9) in its width+ face, made up"])
    try:
        img = sketch.piece_sheet(None, "P9", (500, 320))
    finally:
        sketch.piece_figures = real
    assert img.width >= 2000 and img.height > 320  # the whole piece and the close view, the features' words under them
    try:
        sketch.piece_solid({"id": "P0", "flat": []})
    except sketch.SketchError as error:
        assert "no centre line" in str(error)


def slot(**more):
    f = {"kind": "notch", "for": "MT.1", "other": "B9", "at_m": 1.0, "face": "width+", "length_mm": 80.0 / 0.866025, "depth_mm": 20.0, "skew_deg": 30.0, "pass_mm": 40.0,
         "bottom_centre_mm": [1000.0, 0.0, 10.0], "normal": [0.0, 0.0, 1.0], "along": [1.0, 0.0, 0.0], "across": [0.0, 1.0, 0.0],
         "slot_mm": 80.0, "run": [0.5, 0.866025, 0.0], "across_mm": 100.0, "through": True}
    f.update(more)
    return f


def test_a_notch_of_the_second_schema_is_a_slot_on_its_run_right_across_the_face_or_stopped_and_a_disagreement_is_red():
    solid = sketch.piece_solid(PIECE)
    got = sketch.notch_shape(slot(), solid)
    assert got["schema"] == 2 and not got["red"] and not got["said"], got["said"]
    assert abs(sketch.np.ptp(got["floor"][:, 1]) - 0.100) < 1e-6  # edge to edge of the 100 mm face
    edge = got["floor"][got["floor"][:, 1] > 0.049]
    assert abs(abs(edge[0, 0] - edge[1, 0]) - 0.080 / 0.866025) < 1e-6  # the slot's 80 mm, square to its run, takes 92 mm along the piece
    stopped = sketch.notch_shape(slot(through=False, stops_mm=[20.0, 30.0]), solid)
    assert abs(sketch.np.ptp(stopped["floor"][:, 1]) - (0.100 - 0.050 * 0.866025)) < 1e-6 and not stopped["red"]  # 20 and 30 mm short of the edges, along its slanting run
    nothing = sketch.notch_shape(slot(through=False, stops_mm=[70.0, 60.0]), solid)
    assert nothing["red"] and "so nothing is cut" in nothing["said"][0]
    off = sketch.notch_shape(slot(bottom_centre_mm=[1000.0, 0.0, 20.0]), solid)  # its floor 10 mm too high: the mouth stands off the face
    assert off["red"] and "its mouth lies 10 mm outside the piece's face" in " ".join(off["said"])
    long = sketch.notch_shape(slot(length_mm=150.0), solid)
    assert "length_mm says 150 mm along the piece; a 80 mm slot on that run takes 92" in " ".join(long["said"])
    img = sketch.Image.new("RGB", (400, 260), (255, 255, 255))
    cam = sketch.Camera((1.0, -0.5, 1.5), (1.0, 0.0, 0.0), (400, 260))
    said = sketch._draw_features(img, cam, solid, [slot(play_mm=1.4), dict(slot(play_mm=0.3), **{"for": "MT.2"})], None)
    assert "MT.1: the cut leaves up to 1.4 mm of play beside B9" in said and not any("MT.2: the cut leaves" in x for x in said)
    deep = sketch.notch_shape(slot(depth_mm=60.0, bottom_centre_mm=[1000.0, 0.0, -30.0]), solid)
    assert "it would cut right through" in " ".join(deep["said"])


ORDER = {"steps": [{"pieces": ["R.A"], "taken_away": False, "joins_made": [], "cases": {"fixed": {"stands": True, "falls": [], "propped": False, "prop_until": None},
                                                                                       "pinned": {"stands": False, "falls": ["R.A"], "propped": True, "prop_until": 2}}},
                   {"pieces": ["R.B"], "taken_away": False, "joins_made": [{"meeting": "MT.1", "what": "bound", "piece": "R.B", "with": "R.A"}],
                    "cases": {"fixed": {"stands": True, "falls": []}, "pinned": {"stands": True, "falls": []}}}],
         "never": ["LM.Z"], "still_propped": {"fixed": [], "pinned": []}}


def test_the_order_of_putting_up_is_a_panel_a_step_from_one_view_with_props_falls_and_the_assembly_s_own_words():
    seen, real = [], sketch.draw

    def watched(scene, cam, s, **kw):
        quads, colours, _, _, ghost, owners = scene.arrays()
        colour = lambda o: {tuple(c) for c, w, g in zip(colours, owners, ghost) if w == o and not g}  # noqa: E731
        seen.append({"cam": tuple(cam.location), "props": sum(1 for seg in scene.segments if seg[3] == "prop"), "A": colour("R.A"), "B": colour("R.B")})
        return real(scene, cam, s, **kw)
    sketch.draw = watched
    try:
        words = {1: "R.A on its foot: made up.", 2: "R.B bound to R.A: made up."}
        panels = sketch.assembly_panels(WILLOWS, (400, 260), None, ORDER, words)
        assert [label for label, _ in panels][:2] == ["1. R.A on its foot: made up.", "2. R.B bound to R.A: made up."]
        assert panels[-1][0] == "never put up: LM.Z" and len(panels) == 3  # the last panel: what is never put up
        assert len({x["cam"] for x in seen}) == 1  # one view for every step
        assert tuple(sketch.SAID["no"]) in seen[0]["A"] and seen[0]["props"] == 1 and not seen[0]["B"]  # it falls on pins: red and propped; R.B not up yet
        assert tuple(sketch.GOING_UP) in seen[1]["B"] and sketch.TIMBER in seen[1]["A"] and seen[1]["props"] == 1  # R.B goes up coloured, R.A plain, its prop kept until step 2
        seen.clear()
        assert len(sketch.assembly_panels(WILLOWS, (400, 260), "2", ORDER, words)) == 2 and seen[0]["props"] == 1  # one step, and the end
    finally:
        sketch.draw = real
    for wrong in ("0-1", "2-1", "x", "1-3"):
        try:
            sketch._steps_range(wrong, 2)
        except sketch.SketchError:
            continue
        raise AssertionError(wrong)
    assert sketch._steps_range("3-6", 12) == [3, 4, 5, 6] and sketch._steps_range(None, 2) == [1, 2]


def _box(scene, centre, axes, half, colour, owner):
    """A box as six quads, each with its outward normal; axes are three unit vectors, half its half sizes along them."""
    c, ax, hf = np.asarray(centre, float), [np.asarray(x, float) for x in axes], half
    for k in range(3):
        u, v = ax[(k + 1) % 3] * hf[(k + 1) % 3], ax[(k + 2) % 3] * hf[(k + 2) % 3]
        for sign in (1, -1):
            mid = c + sign * ax[k] * hf[k]
            scene.quad([mid - u - v, mid + u - v, mid + u + v, mid - u + v], colour, sign * ax[k], owner=owner)
    return c, ax, hf


def _hits(eye, point, box, grow):
    """Whether the straight line from the eye to a point passes through a box grown by `grow` m."""
    c, ax, hf = box
    a = np.array([(eye - c) @ x for x in ax])
    d = np.array([(point - c) @ x for x in ax]) - a
    lo, hi = -np.asarray(hf) - grow, np.asarray(hf) + grow
    with np.errstate(divide="ignore", invalid="ignore"):
        t0, t1 = (lo - a) / d, (hi - a) / d
    near, far = np.nanmax(np.minimum(t0, t1)), np.nanmin(np.maximum(t0, t1))
    return bool(near <= far and far > 0 and near < 0.999)


def _faces_show(scene, boxes, colours_of, s, size=(600, 450)):
    """From eight bearings and two heights, every sampled point of each box's near faces shows its own colour wherever no other box stands between it and the eye,
    and does not where one plainly does. Points within 3 cm of being hidden or not are left out. Returns (points checked, hidden ones among them)."""
    centre = np.mean([b[0] for b in boxes.values()], axis=0)
    checked = hidden = 0
    for height in (12.0, 40.0):
        for bearing in range(0, 360, 45):
            cam = sketch._orbit(centre, 2.6, bearing, height, size)
            img = np.asarray(sketch.draw(scene, cam, s, ground=False), dtype=int)
            for name, (c, ax, hf) in boxes.items():
                for k in range(3):
                    for sign in (1, -1):
                        normal = sign * ax[k]
                        mid = c + normal * hf[k]
                        if normal @ sketch._unit(mid - cam.location) > -0.3:  # behind, or seen so nearly edge on that it is a pixel or two wide
                            continue
                        u, v = ax[(k + 1) % 3] * hf[(k + 1) % 3], ax[(k + 2) % 3] * hf[(k + 2) % 3]
                        for i in np.linspace(-0.5, 0.5, 9):
                            for j in np.linspace(-0.5, 0.5, 5):
                                pt = mid + u * i + v * j
                                others = [b for n, b in boxes.items() if n != name]
                                wide, tight = any(_hits(cam.location, pt, b, 0.03) for b in others), any(_hits(cam.location, pt, b, -0.03) for b in others)
                                if wide != tight:
                                    continue
                                (xy,), _ = cam.project([pt])
                                x, y = int(xy[0]), int(xy[1])
                                if not (0 <= x < size[0] and 0 <= y < size[1]):
                                    continue
                                checked += 1
                                hidden += wide
                                assert colours_of[name](img[y, x]) != wide, (name, bearing, height, (round(i, 2), round(j, 2)), img[y, x].tolist(), "hidden" if wide else "in view")
    return checked, hidden


RED = lambda px: px[0] > px[1] + 60 and px[0] > px[2] + 60  # noqa: E731
BLUE = lambda px: px[2] > px[0] + 60 and px[2] > px[1] + 30  # noqa: E731


def test_a_post_in_front_of_a_wide_wall_is_drawn_whole_from_every_side():
    s, _ = sketch._read(WILLOWS)
    scene = sketch._Scene()  # the post near the wall's end, as the hedgescreen's P5 is, where the wall's middle can be nearer the eye than the post's
    boxes = {"post": _box(scene, (2.2, 0.0, 1.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0.1, 0.1, 1.0), (0.85, 0.15, 0.15), "post"),
             "wall": _box(scene, (0.0, 0.7, 1.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (3.5, 0.1, 1.1), (0.6, 0.6, 0.6), "wall")}  # its near face half a metre behind the post
    checked, hidden = _faces_show(scene, boxes, {"post": RED, "wall": lambda px: not RED(px)}, s)
    assert checked > 300 and hidden > 20  # seen from in front and hidden from behind
    print(f"    post and wall: {checked} points, {hidden} rightly hidden")


def test_a_timber_passing_in_front_of_another_at_a_shallow_angle_is_drawn_in_front_where_it_is():
    s, _ = sketch._read(WILLOWS)
    scene = sketch._Scene()
    a = math.radians(8.0)  # B lies behind A from the south, and its middle well off to one side, where a sort by middles goes wrong
    along = (math.cos(a), math.sin(a), 0.0)
    boxes = {"A": _box(scene, (0.0, 0.0, 1.0), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (2.0, 0.08, 0.08), (0.85, 0.15, 0.15), "A"),
             "B": _box(scene, (1.6, 0.3, 1.02), (along, (-math.sin(a), math.cos(a), 0.0), (0, 0, 1)), (2.0, 0.08, 0.08), (0.15, 0.25, 0.85), "B")}
    checked, hidden = _faces_show(scene, boxes, {"A": RED, "B": BLUE}, s)
    assert checked > 300 and hidden > 10
    print(f"    two timbers at 8 degrees: {checked} points, {hidden} rightly hidden")


def test_the_depth_buffer_tests_only_the_pixels_a_face_covers_and_skips_what_is_off_the_picture_or_turned_away():
    s, _ = sketch._read(WILLOWS)
    scene = sketch._Scene()
    scene.quad([(-0.5, 0, -0.5), (0.5, 0, -0.5), (0.5, 0, 0.5), (-0.5, 0, 0.5)], (0.5, 0.5, 0.5), (0, -1, 0))  # a metre square, facing the camera
    scene.quad([(-0.5, 0.1, -0.5), (-0.5, 0.1, 0.5), (0.5, 0.1, 0.5), (0.5, 0.1, -0.5)], (0.5, 0.5, 0.5), (0, 1, 0))  # its back, turned away
    scene.quad([(30, 0, 0), (31, 0, 0), (31, 0, 1), (30, 0, 1)], (0.5, 0.5, 0.5), (0, -1, 0))  # far off to one side
    cam = sketch.Camera((0, -10, 0), (0, 0, 0), (200, 200), ortho_m=2.0)  # drawn at twice the size: the square is 200 pixels a side
    began = time.perf_counter()
    sketch.draw(scene, cam, s, ground=False)
    got = sketch.DRAWN
    assert got["faces_filled"] == 1 and got["faces_off"] == 1 and got["faces_turned_away"] == 1, got
    assert 200 * 200 <= got["pixels_tested"] <= 202 * 202 + 3 * 202, got  # its own pixels, grown half a pixel round, and its two triangles' shared edge tested twice: no more
    scene.segments.append(((-0.5, -1, 0), (0.5, -1, 0), (0.1, 0.1, 0.1), "cable", 3))  # a line 200 pixels long and 3 wide, in front
    sketch.draw(scene, cam, s, ground=False)
    line = sketch.DRAWN["pixels_tested"] - got["pixels_tested"]
    assert sketch.DRAWN["lines_drawn"] == 1 and 200 * 3 <= line <= 205 * 5, sketch.DRAWN  # a strip about 4 wide, its shared edge twice
    print(f"    {got['pixels_tested']} pixels for the square, {line} for the line; {time.perf_counter() - began:.3f} s")


def test_the_wind_is_drawn_from_its_figures_only_at_the_feet_both_bounds_with_its_scale_and_what_is_not_given_named():
    s, found = sketch._read(WILLOWS)
    feet = {"R.A.foot": {"bare": {"down_kn": -10.0, "pulled_up_kn": 10.0, "up_from": "north", "side_kn": 1.0, "side_way": "east"},
                         "sheet": {"down_kn": -40.0, "pulled_up_kn": 40.0, "up_from": "north-east", "side_kn": 3.0, "side_way": "south"}},
            "R.B.foot": {"bare": {"down_kn": 2.0, "pulled_up_kn": 0.0, "up_from": "west"}, "sheet": {"down_kn": -5.0, "pulled_up_kn": 5.0, "up_from": "west", "side_kn": 0.5, "side_way": "north"}}}
    note = {"check": sketch.WIND_CHECK, "about": [], "says": "no", "text": "Words.", "phase": "y5", "figures": {"feet": feet}}
    found = dict(found or {}, notes=[note], checks=[{"id": sketch.WIND_CHECK, "asks": "What does a wind do to it?", "book": "standing"}])
    got = sketch.wind_arrows(s, found, "y5", 4.0)
    assert got["kn_per_m"] == {"up": 50.0, "side": 5.0}  # round figures: the longest arrow of each kind within 0.35 of the radius (1.4 m)
    by = {(f, b, k): (np.asarray(e) - np.asarray(st), v) for st, e, _, _, k, f, b, v in got["arrows"]}
    up, v = by[("R.A.foot", "sheet", "up")]
    assert v == 40.0 and np.allclose(up, [0, 0, 0.8])  # up, 40 kN at 50 kN a metre
    side, _ = by[("R.A.foot", "sheet", "side")]
    assert np.allclose(side, [0, -0.6, 0])  # pushed south 3 kN at 5 kN a metre
    assert by[("R.B.foot", "bare", "up")][1] == -2.0 and by[("R.B.foot", "bare", "up")][0][2] < 0  # pushed down, drawn pointing down
    assert ("R.B.foot", "bare", "side") not in by and got["missing"] == ["R.B.foot: sideways bare"], got["missing"]  # not given: not drawn, and said
    assert got["worst"] == [("sheet", "north-east", "R.A.foot", 40.0), ("bare", "north", "R.A.foot", 10.0)]
    img, _, _ = sketch.sketch(WILLOWS, (500, 330), s=s, found=found, check=sketch.WIND_CHECK, bearing=(200.0, 22.0))
    assert img.height > 330  # the legend's scale below
    none = sketch.wind_arrows(s, dict(found, notes=[]), "y5", 4.0)
    assert none["arrows"] == [] and "has no notes here" in none["missing"][0]


def test_a_picture_into_a_folder_not_there_makes_the_folder():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "not" / "yet" / "there.png"
        assert sketch.main([str(WILLOWS), f"--out={out}", "--size=300x200"]) == 0 and out.exists()
        stem = Path(tmp) / "also" / "round"
        assert sketch.main([str(WILLOWS), "--turn=2", f"--out={stem}", "--size=300x200"]) == 0 and (stem.parent / "round_001.png").exists()


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
