"""Does anything pass through a neighbour, and how far off does the structure stand? (bower/blocks.py). No Blender needed: python tests/test_blocks.py"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import blocks, sketch  # noqa: E402
from bower.centreline import Anchor, BezierPath  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure  # noqa: E402

SIDE = 0.1


def straight(line_id, start, end, depth_axis=(1.0, 0.0, 0.0)):
    third = tuple((b - a) / 3.0 for a, b in zip(start, end))
    a = Anchor(start, tuple(p - t for p, t in zip(start, third)), tuple(p + t for p, t in zip(start, third)), depth_axis)
    b = Anchor(end, tuple(p - t for p, t in zip(end, third)), tuple(p + t for p, t in zip(end, third)), depth_axis)
    return Member(line_id, "primary", SIDE, SIDE, BezierPath((a, b)), family="rib")


def posts(lean=0.0) -> Structure:
    """Two posts 3 m tall at y = 0, the second leaning north by `lean` at its top; a wall 0.3 m thick, 4 m high, its south face 0.6 m north of them."""
    s = Structure("posts", [straight("P1", (0.0, 0.0, 0.0), (0.0, 0.0, 3.0)), straight("P2", (2.0, 0.0, 0.0), (2.0, lean, 3.0))])
    s.blocks = [{"id": "WALL", "at": [1.0, 0.75], "size": [7.0, 0.3], "turned": 0, "height_m": 4.0, "base_m": 0, "note": "a wall"}]
    return s


def test_a_wall_clear_of_the_structure_is_a_measure_of_how_far_off_it_stands():
    checks, notes, paint = blocks.check(posts())
    assert checks[0]["id"] == blocks.CHECK and checks[0]["asks"] == blocks.ASKS and checks[0]["blocks"]["fine"] == 1 and paint == {}
    (note,) = notes
    assert note.get("measure") and note["says"] == "fine" and note["about"][0] == "WALL" and note["waits_on"] == "site"
    assert abs(note["figures"]["nearest"]["apart_m"] - (0.6 - SIDE / 2)) < 1e-6  # the posts' north faces, 0.55 m off
    assert abs(note["at"][1] - SIDE / 2) < 1e-6 and "0.55 m" in note["text"]


def test_a_post_leaning_into_the_wall_says_no_how_far_in_and_where_and_is_painted_there():
    checks, notes, paint = blocks.check(posts(lean=0.75))
    (no,) = [n for n in notes if n["says"] == "no"]
    assert checks[0]["blocks"]["no"] == 1 and no["about"] == ["WALL", "P2"] and no["waits_on"] == "designer"  # the table moves what passes in
    (e,) = no["figures"]["enters"]
    assert e["what"] == "P2" and 0.05 < e["into_m"] <= 0.15 + 1e-6 and 0.6 <= no["at"][1] <= 0.9  # in the wall, at most half its thickness
    letters = paint["P2"]["says"]
    assert letters[0] == "f" and "n" in letters  # its foot is clear; it is painted where it is in the wall


def test_each_year_a_line_comes_or_goes_has_its_own_notes():
    s = posts(lean=0.75)
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y5", "name": "Five", "year": 5}]
    s.line_phases = {"P2": {"from": None, "until": "y5"}}
    notes = blocks.check(s)[1]
    assert [(n["phase"], n["says"]) for n in notes] == [("y0", "no"), ("y0", "fine"), ("y5", "fine")]
    assert notes[2]["figures"]["nearest"]["what"] == "P1"


def test_the_box_is_the_rule_written_for_block_box():
    s = posts()
    corners = blocks.box(s, s.blocks[0])
    assert corners[0] == [-2.5, 0.6, 0.0] and corners[2] == [4.5, 0.9, 0.0] and corners[4][2] == 4.0


def test_no_blocks_no_check():
    s = posts()
    s.blocks = []
    assert blocks.check(s) == ([], [], {})


def test_the_sketch_draws_a_block_plain_never_painted_and_says_when_it_is_seen_through():
    s = posts(lean=0.75)
    found = {"paint": {"P2": {"step_m": 0.1, "says": "n" * 31}}, "notes": blocks.check(s)[1]}
    scene = sketch.build(s, found, None)
    assert [bid for bid, _ in scene.blocks] == ["WALL"] and "WALL" not in scene.alarm and "P2" in scene.alarm
    wall = [c for c, o in zip(scene.colours, scene.owners) if len(o) and o[0] == "WALL"]
    assert len(wall) == 6 and all(tuple(c[0]) == sketch.BLOCK for c in wall)
    south = sketch._fitted(scene, sketch._orbit(*sketch._middle(scene), 180.0, 15.0, (700, 450)))
    north = sketch._fitted(scene, sketch._orbit(*sketch._middle(scene), 0.0, 15.0, (700, 450)))
    assert sketch._seen_through(scene, south) == [] and sketch._seen_through(scene, north) == ["WALL"]


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for name, fn in tests:
        fn()
        print("ok ", name)
    print(f"{len(tests)} passed")
