"""The structure folder: what is written comes back, and what does not hold together is refused.

    python tests/test_structure.py

Needs no Blender. The last test reads a snapshot from ../releases and is passed over where
that folder is not there.
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import structure  # noqa: E402
from bower.centreline import Anchor, BezierPath, add, arc_path, cross, mul, sub, unit  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure, StructureError  # noqa: E402

SNAPSHOT = REPO.parent / "releases" / "six-bay-radial-v3"


def _twisted(path: BezierPath, turn_deg: float) -> BezierPath:
    """The same curve with its section turned steadily along it, by `turn_deg` at the far end."""
    last, anchors = len(path.anchors) - 1, []
    for i, a in enumerate(path.anchors):
        tangent = unit(sub(a.handle_right, a.handle_left))
        angle = math.radians(turn_deg) * i / last
        axis = add(mul(a.depth_axis, math.cos(angle)), mul(cross(tangent, a.depth_axis), math.sin(angle)))
        anchors.append(Anchor(a.co, a.handle_left, a.handle_right, axis))
    return BezierPath(anchors)


def _mirrored(m: Member, name: str, about_x: float) -> Member:
    """The member's mirror image in the upright plane x = about_x."""

    def point(p):
        return (2.0 * about_x - p[0], p[1], p[2])

    def way(v):
        return None if v is None else (-v[0], v[1], v[2])

    anchors = [Anchor(point(a.co), point(a.handle_left), point(a.handle_right), way(a.depth_axis)) for a in m.path.anchors]
    return Member(name, m.role, m.width, m.depth, BezierPath(anchors), name.split(".")[0], m.family, tuple(n.replace(m.id, name) for n in m.nodes), way(m.end_cut), way(m.start_cut))


def _moved(m: Member, name: str, turn_deg: float, to) -> Member:
    """The member turned about the upright axis through the origin, anticlockwise seen from above, then moved by `to`."""
    cos, sin = math.cos(math.radians(turn_deg)), math.sin(math.radians(turn_deg))

    def way(v):
        return None if v is None else (cos * v[0] - sin * v[1], sin * v[0] + cos * v[1], v[2])

    def point(p):
        return add(way(p), to)

    anchors = [Anchor(point(a.co), point(a.handle_left), point(a.handle_right), way(a.depth_axis)) for a in m.path.anchors]
    return Member(name, m.role, m.width, m.depth, BezierPath(anchors), name.split(".")[0], m.family, tuple(n.replace(m.id, name) for n in m.nodes), way(m.end_cut), way(m.start_cut))


def small() -> Structure:
    """Two posts of two timbers each, the second the mirror image of the first, with what stands at them."""
    plain = arc_path((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 2.4, 3.1)
    turned = _twisted(arc_path((0.0, 0.2, 0.0), (0.0, 0.0, 1.0), (1.0, 0.6, 0.0), 1.9, 2.7), 35.0)
    one = Member("P.1", "primary", 0.06, 0.14, plain, "P", "branch", ("P.1.foot", "P.1.tip"), end_cut=unit((1.0, 0.0, 0.2)))
    two = Member("P.2", "primary", 0.06, 0.14, turned, "P", "reach", ("P.2.foot", "P.2.tip"))
    lines = [one, two, _mirrored(one, "Q.1", 1.5), _mirrored(two, "Q.2", 1.5)]
    return Structure(
        name="two-posts",
        lines=lines,
        places=[{"id": "P.bench", "word": "bench", "level_m": 0.45, "clear_above_m": 1.4, "solids": [{"type": "ring", "part": "seat", "centre_m": [0.0, 0.0], "inner_m": 0.5, "outer_m": 1.1, "from_m": 0.39, "to_m": 0.45}]}],
        feet=structure.ground_ends(lines),
        beds=[{"id": "P.bed", "at_m": [0.0, 0.1, 0.0], "radius_m": 0.3, "depth_m": 0.6}, {"id": "Q.bed", "at_m": [3.0, 0.1, 0.0], "radius_m": 0.3, "depth_m": 0.6}],
        plants=[{"id": "P.vine", "taxon": "a-vine", "bed": "P.bed", "climbs": ["P.1"]}],
        modules=[
            {"id": "P", "type": "post", "origin_m": [0.0, 0.0, 0.0], "mirrored": False, "turn_deg": 0.0, "members": ["P.1", "P.2", "P.1.foot", "P.2.foot", "P.bed"]},
            {"id": "Q", "type": "post", "origin_m": [3.0, 0.0, 0.0], "mirrored": True, "turn_deg": 0.0, "members": ["Q.1", "Q.2", "Q.1.foot", "Q.2.foot", "Q.bed"]},
        ],
        views=[
            {"id": "path", "projection": "persp", "location_m": [4.0, -6.0, 1.6], "target_m": [1.5, 0.0, 1.8], "lens_mm": 28.0, "season": "summer", "year": 5},
            {"id": "plan", "projection": "ortho", "location_m": [1.5, 0.0, 30.0], "target_m": [1.5, 0.0, 0.0], "ortho_scale_m": 8.0},
        ],
        dressing={"ground_radius_m": 9.0, "scale_figure": {"position_m": [0.9, -1.5], "height_m": 1.75}, "colours": {"ground": [0.56, 0.6, 0.5], "families": {"branch": [0.76, 0.56, 0.33]}}},
        standing={"status": "guess", "source": "made up for a test"},
        made={"by": "tests/test_structure.py"},
        sample_spacing_m=0.1,
    )


def _written(s: Structure, tmp: str, **how) -> Path:
    folder = Path(tmp) / s.name
    structure.write(s, folder, **how)
    return folder


def _refused(act, *words) -> str:
    try:
        act()
    except StructureError as error:
        assert all(word in str(error) for word in words), f"{error} does not say {words}"
        return str(error)
    raise AssertionError(f"nothing was refused, where {words} should have been")


def test_a_sound_structure_has_no_faults():
    assert structure.faults(small()) == []


def test_what_is_written_comes_back():
    s = small()
    with tempfile.TemporaryDirectory() as tmp:
        back = structure.read(_written(s, tmp))
    assert back.exact
    for kind in structure.KINDS + ("site", "dressing", "standing", "made", "name", "sample_spacing_m"):
        assert getattr(back, kind) == getattr(s, kind), kind
    assert [m.id for m in back.lines] == [m.id for m in s.lines]
    for was, now in zip(s.lines, back.lines):
        assert (was.role, was.width, was.depth, was.parent, was.family, was.nodes) == (now.role, now.width, now.depth, now.parent, now.family, now.nodes)
        for a, b in ((was.end_cut, now.end_cut), (was.start_cut, now.start_cut)):
            assert (a is None) == (b is None) and (a is None or math.dist(a, b) < 1e-6)
        assert abs(was.path.length - now.path.length) < 2e-5
        # a curve is filed to a hundredth of a millimetre and a facing to a millionth, and comes back that close
        for k in range(41):
            here, there = was.path.station_at(was.path.length * k / 40), now.path.station_at(now.path.length * k / 40)
            assert math.dist(here.point, there.point) < 3e-5, (was.id, k)
            assert math.dist(here.depth_axis, there.depth_axis) < 2e-5, (was.id, k)


def test_a_turned_section_comes_back_turned():
    """The facing that a snapshot's file leaves out: without it this line would come back facing one way all along."""
    with tempfile.TemporaryDirectory() as tmp:
        back = structure.read(_written(small(), tmp))
    line = next(m for m in back.lines if m.id == "P.2")
    start, end = line.path.station_at(0.0), line.path.station_at(line.path.length)
    plain = arc_path((0.0, 0.2, 0.0), (0.0, 0.0, 1.0), (1.0, 0.6, 0.0), 1.9, 2.7)
    untwisted = plain.station_at(plain.length).depth_axis
    turn = math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(end.depth_axis, untwisted))))))
    assert abs(turn - 35.0) < 0.01, turn
    assert math.dist(start.depth_axis, plain.station_at(0.0).depth_axis) < 1e-5


def test_writing_what_was_read_gives_the_same_files():
    with tempfile.TemporaryDirectory() as tmp:
        first = _written(small(), tmp)
        before = {name: (first / name).read_bytes() for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)}
        structure.write(structure.read(first), first, replace=True)
        for name, data in before.items():
            assert (first / name).read_bytes() == data, name
        assert b"\r" not in before[structure.STRUCTURE_FILE] and b"-0.0," not in before[structure.TIMBER_FILE]


def test_a_frozen_folder_is_not_written_over():
    s = small()
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(s, tmp)
        _refused(lambda: structure.write(s, folder), "already there")
        structure.write(s, folder, replace=True)
        _refused(lambda: structure.write(s, Path(tmp) / "another-name"), "folder of its own name")


def test_a_changed_timber_file_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(small(), tmp)
        timber = folder / structure.TIMBER_FILE
        timber.write_bytes(timber.read_bytes().replace(b'"width_m":0.06', b'"width_m":0.07', 1))
        _refused(lambda: structure.read(folder), "not the one this structure was written with")


def test_kinds_still_to_come_are_refused():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(small(), tmp)
        record = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        record["meetings"] = [{"id": "P.meeting.1"}]
        (folder / structure.STRUCTURE_FILE).write_text(json.dumps(record), encoding="utf-8")
        _refused(lambda: structure.read(folder), "meetings", "no shape for yet")


def test_a_file_out_of_shape_is_refused_in_words():
    """Whatever is in a structure.json, reading it ends in a refusal that says what is wrong, not in a crash."""
    for key, value, words in (
        ("places", ["a bench"], ("places[0]", "every thing has an id")),
        ("beds", {"id": "P.bed"}, ("beds", "is a list of things")),
        ("standing", "a guess", ("standing", "is a set of named values")),
        ("site", None, ("site", "is a set of named values")),
        ("feet", [{"id": "P.1.foot", "line": "P.1", "end": "start", "at_m": "the ground"}], ("P.1.foot", "a foot names a line")),
        ("modules", [{"id": "P", "type": "post", "origin_m": [0, 0, 0], "members": "all of them"}], ("P", "a module has a type")),
        ("views", [{"id": "plan"}], ("plan", "a view is persp or ortho")),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            folder = _written(small(), tmp)
            record = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
            record[key] = value
            (folder / structure.STRUCTURE_FILE).write_text(json.dumps(record), encoding="utf-8")
            _refused(lambda: structure.read(folder), *words)
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(small(), tmp)
        record = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        del record["timber"]["sha256"]
        (folder / structure.STRUCTURE_FILE).write_text(json.dumps(record), encoding="utf-8")
        _refused(lambda: structure.read(folder), "lacks", "the hash")


def test_a_folder_that_is_not_a_structure_says_so():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "empty"
        folder.mkdir()
        _refused(lambda: structure.read(folder), "has no structure.json")


def test_each_fault_is_named():
    def change(act, *words):
        s = small()
        act(s)
        found = structure.faults(s)
        assert any(all(word in fault for word in words) for fault in found), f"{words} not in {found}"
        _refused(lambda: structure.check(s), *words)

    change(lambda s: s.beds.append({"id": "P.bench", "at_m": [1.0, 1.0, 0.0], "radius_m": 0.2}), "P.bench", "2 things have this id")
    change(lambda s: s.places.append({"id": "P.1", "word": "table", "level_m": 0.7}), "P.1", "2 things have this id")
    change(lambda s: s.places.append({"word": "table", "level_m": 0.7}), "every thing has an id")
    change(lambda s: s.feet[0].update(line="P.9"), "a foot names a line")
    change(lambda s: s.feet[0].update(at_m=[0.0, 0.0, 0.25]), "0.250 m from the start of P.1")
    change(lambda s: s.feet[0].update(end="end"), "from the end of P.1")
    change(lambda s: s.plants[0].update(bed="P.bench"), "P.vine", "is not a bed")
    change(lambda s: s.plants[0].update(climbs=["P.1", "P.bed"]), "P.vine", "'P.bed'", "not a cable or a line")
    change(lambda s: s.plants[0].pop("taxon"), "P.vine", "taxon")
    change(lambda s: s.modules[0]["members"].append("P.3"), "'P.3'", "is not in this structure")
    change(lambda s: s.modules[1]["members"].append("P.bed"), "P.bed", "is in both P and Q")
    change(lambda s: s.modules[1]["members"].append("P"), "a module is not a member of a module")
    change(lambda s: s.modules[1]["members"].remove("Q.bed"), "Q", "is not a copy of P")
    change(lambda s: s.lines.__setitem__(2, Member("Q.1", "primary", 0.08, 0.14, s.lines[2].path, "Q", "branch", s.lines[2].nodes, s.lines[2].end_cut)), "Q", "is not a copy of P", "Q.1 is like nothing there")
    change(lambda s: s.lines.__setitem__(2, Member("Q.1", "primary", 0.06, 0.14, s.lines[2].path, "Q", "branch", s.lines[2].nodes)), "is not a copy of P", "Q.1 is like nothing there")  # its end left square
    change(lambda s: s.lines.__setitem__(3, Member("Q.2", "primary", 0.06, 0.14, _twisted(s.lines[3].path, 3.0), "Q", "reach", s.lines[3].nodes)), "is not a copy of P", "Q.2 is like nothing there")  # turned three degrees more by its far end
    change(lambda s: s.modules[1].update(mirrored=False), "Q", "is not a copy of P")
    change(lambda s: s.modules[1].update(turn_deg=90.0), "Q", "is not a copy of P")
    change(lambda s: s.modules[1].update(turn_deg="a quarter"), "Q", "turn_deg is a number")
    change(lambda s: s.beds[1].update(at_m=[3.0, 0.105, 0.0]), "is not a copy of P", "Q.bed is like nothing there")
    change(lambda s: s.beds[1].update(depth_m=0.9), "is not a copy of P", "Q.bed is like nothing there")
    change(lambda s: s.views[0].update(target_m=s.views[0]["location_m"]), "path", "looks at the place it stands")
    change(lambda s: s.views[1].pop("ortho_scale_m"), "plan", "ortho_scale_m")
    change(lambda s: s.views[0].update(year=-1), "path", "year")
    change(lambda s: s.places[0].update(status="certain"), "P.bench", "status 'certain'")
    change(lambda s: s.places[0]["solids"][0].update(to_m=0.3), "P.bench", "top above its underside")
    change(lambda s: s.places[0]["solids"].append({"type": "box"}), "P.bench", "a solid is one of")
    change(lambda s: s.places[0]["solids"][0].update(centre_m=[0.0, 0.0, 0.0]), "P.bench", "its centre being (x, y)")
    change(lambda s: s.places[0].pop("level_m"), "P.bench", "level of the surface")
    change(lambda s: s.beds[0].update(radius_m=0.0), "P.bed", "a radius")
    change(lambda s: s.site.update(ground={"type": "sloping"}), "site", "flat ground")
    change(lambda s: s.site.update(latitude_deg=120.0), "site", "latitude_deg")
    change(lambda s: s.dressing.pop("scale_figure"), "dressing")
    change(lambda s: s.dressing.update(colours={"sky": [0.0, 0.0, 1.0]}), "dressing: colours")
    change(lambda s: s.dressing.update(colours={"families": {"reach": [0.2, 0.4, 1.4]}}), "dressing: colours")
    change(lambda s: s.standing.update(status="sure"), "standing")
    change(lambda s: setattr(s, "name", "two posts"), "no spaces or slashes")
    change(lambda s: setattr(s, "lines", []), "at least one line")


def test_a_copy_turned_and_moved_is_still_a_copy():
    """A third post: the first one turned 70 degrees, moved, and stood half a metre up."""
    s, at = small(), (5.0, 2.0, 0.5)
    more = [_moved(s.lines[0], "T.1", 70.0, at), _moved(s.lines[1], "T.2", 70.0, at)]
    s.lines += more
    s.feet += structure.ground_ends(more, level=0.5)
    s.beds.append({"id": "T.bed", "at_m": [5.0 - 0.1 * math.sin(math.radians(70.0)), 2.0 + 0.1 * math.cos(math.radians(70.0)), 0.5], "radius_m": 0.3, "depth_m": 0.6})
    s.modules.append({"id": "T", "type": "post", "origin_m": list(at), "mirrored": False, "turn_deg": 70.0, "members": ["T.1", "T.2", "T.1.foot", "T.2.foot", "T.bed"]})
    assert structure.faults(s) == [], structure.faults(s)
    s.modules[2]["turn_deg"] = 69.0
    assert any("T: is not a copy of P" in fault for fault in structure.faults(s))
    s.modules[2].update(turn_deg=70.0, origin_m=[5.0, 2.0, 0.502])
    assert any("T: is not a copy of P" in fault for fault in structure.faults(s))
    # a line drawn from its other end is the same line
    s.modules[2].update(origin_m=list(at))
    s.lines[5] = Member("T.2", "primary", 0.06, 0.14, s.lines[5].path.reversed(), "T", "reach", ("T.2.tip", "T.2.foot"))
    s.feet[-1]["end"] = "end"
    assert structure.faults(s) == [], structure.faults(s)


def test_every_end_on_the_ground_is_a_foot():
    s = small()
    feet = structure.ground_ends(s.lines)
    assert [(f["id"], f["line"], f["end"]) for f in feet] == [("P.1.foot", "P.1", "start"), ("P.2.foot", "P.2", "start"), ("Q.1.foot", "Q.1", "start"), ("Q.2.foot", "Q.2", "start")]
    assert all(f["at_m"][2] == 0.0 and f["detail"] is None for f in feet)
    # a line with no nodes, and two lines that share a node, still get feet with names of their own
    bare = Member("R.1", "primary", 0.06, 0.14, s.lines[0].path)
    twin = Member("R.2", "primary", 0.06, 0.14, s.lines[0].path, nodes=("P.1.foot", "R.2.tip"))
    names = [f["id"] for f in structure.ground_ends([s.lines[0], bare, twin])]
    assert names == ["P.1.foot", "R.1.start.foot", "R.2.start.foot"], names


def test_a_structure_is_counted():
    count = structure.summary(small())
    assert (count["lines"], count["feet"], count["beds"], count["plants"], count["modules"], count["views"], count["places"]) == (4, 4, 2, 1, 2, 2, 1)
    assert count["lines_by_family"] == {"branch": 2, "reach": 2} and count["modules_by_type"] == {"post": 2}
    assert count["timber_length_m"] == 11.6 and count["timber_exact"]


def test_a_snapshot_s_timber_is_read():
    """A snapshot holds no structure.json, and its lines leave out each anchor's facing: read all the same, and said to be inexact."""
    if not SNAPSHOT.exists():
        print(f"    passed over: no {SNAPSHOT}")
        return
    _refused(lambda: structure.read(SNAPSHOT), "has no structure.json")
    record = json.loads((SNAPSHOT / structure.TIMBER_FILE).read_text(encoding="utf-8"))
    lines, exact = structure.read_timber(SNAPSHOT)
    assert not exact and len(lines) == len(record["members"]) > 100
    for line, filed in zip(lines, record["members"]):
        assert (line.id, line.family, line.width, line.depth) == (filed["id"], filed["family"], filed["width_m"], filed["depth_m"])
        assert abs(line.path.length - filed["length_m"]) < 2e-4, line.id
        stations = line.path.stations(record["sample_spacing_m"])
        assert len(stations) == len(filed["points_m"]), line.id
        for station, point, axis in zip(stations, filed["points_m"], filed["depth_axes"]):
            assert math.dist(station.point, point) < 2e-4, line.id  # the curve itself comes back
            assert math.dist(station.depth_axis, axis) < 0.01, line.id  # its facing only nearly: within about half a degree


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")
