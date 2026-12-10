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
from dataclasses import replace as _replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

# A test's folder is gone when the test ends: no judging of offers is started apart from it (the command lines a test runs inherit this), and a voice asked apart that is still
# writing into it when it is taken away does not fail the test (each test file imports this one).
import functools as _functools  # noqa: E402
import os as _os  # noqa: E402

_os.environ["BOWER_JUDGE_APART"] = "0"
if not isinstance(tempfile.TemporaryDirectory, _functools.partial):
    tempfile.TemporaryDirectory = _functools.partial(tempfile.TemporaryDirectory, ignore_cleanup_errors=True)

from bower import structure, voices  # noqa: E402
from bower.centreline import Anchor, BezierPath, add, arc_path, cross, mul, sub, unit  # noqa: E402
from bower.member import Member  # noqa: E402
from bower.structure import Structure, StructureError  # noqa: E402

SNAPSHOT = REPO.parent / "releases" / "six-bay-radial-v3"
voices.TIMEOUT_S = 1800.0  # a test never depends on how fast the laptop is: a look in a test waits until each voice has answered (a test of a voice stopped at its time gives its own)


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
        record["features"] = [{"id": "P.feature.1"}]
        (folder / structure.STRUCTURE_FILE).write_text(json.dumps(record), encoding="utf-8")
        _refused(lambda: structure.read(folder), "features", "no shape for yet")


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


# --- trained trees: living members, bonds and phases --------------------------------------

CROSS_AT = None  # how far along each rib the two cross, worked out once


def _rib(name: str, x: float, lean: float) -> Member:
    """A lattice rib, 80 by 220 mm, on an arc in the upright plane y = 0, its depth square to that plane as a lattice's is to its surface."""
    path = arc_path((x, 0.0, 0.0), (lean * math.cos(math.radians(70.0)), 0.0, math.sin(math.radians(70.0))), (lean, 0.0, -1.0), 8.5, 3.6)
    return Member(name, "primary", 0.08, 0.22, BezierPath(Anchor(a.co, a.handle_left, a.handle_right, (0.0, 1.0, 0.0)) for a in path.anchors), None, "rib", (f"{name}.foot", f"{name}.top"))


def _crossing(a: BezierPath, b: BezierPath) -> tuple[float, float]:
    """Where two lines that cross are nearest each other: how far along each."""
    best = min((math.dist(a.station_at(a.length * i / 400).point, b.station_at(b.length * j / 400).point), a.length * i / 400, b.length * j / 400) for i in range(401) for j in range(401))
    _, x, y = best
    for step in (0.004, 0.001, 0.00025, 0.0000625):
        _, x, y = min((math.dist(a.station_at(x + i * step).point, b.station_at(y + j * step).point), x + i * step, y + j * step) for i in range(-4, 5) for j in range(-4, 5))
    return x, y


def crossed() -> Structure:
    """Two ribs that cross flush in one layer, each standing on a foot, a willow trained along each on the same face, and one bond where they cross."""
    global CROSS_AT
    lines = [_rib("R.A", 0.0, 1.0), _rib("R.B", 2.4, -1.0)]
    if CROSS_AT is None:
        CROSS_AT = _crossing(*(structure.as_filed(m).path for m in lines))
    stock = {"diameter_mm": 30, "length_m": 3.5, "age_years": 3, "standing": {"status": "given", "source": "made up for a test"}}
    counts = {"diameter_mm": 80, "by": "y10", "standing": {"status": "given", "source": "a target made up for a test"}}
    return Structure(
        name="crossed",
        lines=lines,
        feet=structure.ground_ends(lines),
        beds=[{"id": "bed.A", "at_m": [0.15, -0.35, 0.0], "radius_m": 0.3, "depth_m": 0.6}, {"id": "bed.B", "at_m": [2.25, -0.35, 0.0], "radius_m": 0.3, "depth_m": 0.6}],
        plants=[{"id": f"PL.{k}", "taxon": "salix-alba", "bed": f"bed.{k}", "climbs": [], "stock": dict(stock), "cut": "not_cut"} for k in "AB"],
        phases=[{"id": "y0", "name": "Planted", "year": 0}, {"id": "y3", "name": "Year 3", "year": 3}, {"id": "y5", "name": "Year 5", "year": 5}, {"id": "y10", "name": "Year 10", "year": 10}],
        living_members=[
            {"id": "LM.A", "plant": "PL.A", "along": "R.A", "from_m": 0.0, "to_m": None, "side": "depth-", "gap_m": 0.0, "after": None, "tie_every_m": 0.5, "counts": dict(counts)},
            {"id": "LM.B", "plant": "PL.B", "along": "R.B", "from_m": 0.0, "to_m": None, "side": "depth-", "gap_m": 0.03, "after": None, "tie_every_m": 0.5, "counts": dict(counts)},
        ],
        bonds=[{"id": "BD.1", "joins": [{"living": "LM.A", "at_m": round(CROSS_AT[0], 4)}, {"living": "LM.B", "at_m": round(CROSS_AT[1], 4)}], "how": "crossed", "held_by": "tied", "bark": "left",
                "plan": [{"state": "held", "by": "y0"}, {"state": "grown_over", "by": "y5"}, {"state": "tested", "by": "y10", "test": {"what": "pulled apart square to the face"}}]}],
        standing={"status": "guess", "source": "made up for a test"},
    )


def test_a_trained_tree_holds_together_and_comes_back():
    s = crossed()
    assert structure.faults(s) == [], structure.faults(s)
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(s, tmp)
        filed = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        assert all(key in filed["living_members"][0] for key in structure.LIVING_DERIVED) and all(key in filed["bonds"][0] for key in structure.BOND_DERIVED)
        back = structure.read(folder)
        for kind in structure.KINDS:
            assert getattr(back, kind) == getattr(s, kind), kind  # what is worked out is never read back
        before = (folder / structure.STRUCTURE_FILE).read_bytes()
        structure.write(back, folder, replace=True)
        assert (folder / structure.STRUCTURE_FILE).read_bytes() == before
        # a structure with none of the three is written as it was before they came
        plain = json.loads((_written(small(), tmp) / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        assert not any(kind in plain for kind in structure.LATER_KINDS)


def test_each_fault_of_a_trained_tree_is_named():
    def change(act, *words):
        s = crossed()
        act(s)
        found = structure.faults(s)
        assert any(all(word in fault for word in words) for fault in found), f"{words} not in {found}"

    lm, bd, ph = (lambda s: s.living_members[0]), (lambda s: s.bonds[0]), (lambda s: s.phases)
    change(lambda s: lm(s).update(plant="PL.C"), "LM.A", "its plant 'PL.C' is not a plant")
    change(lambda s: lm(s).update(along="R.C"), "LM.A", "'R.C', which is not a line or a cable")
    change(lambda s: lm(s).update(after="LM.C"), "LM.A", "grows on from 'LM.C', which is not a living member")
    change(lambda s: lm(s).update(after="LM.A"), "LM.A", "grows on from itself")
    change(lambda s: lm(s).update(after="LM.B"), "LM.A", "a member of another plant")
    change(lambda s: (s.living_members[1].update(plant="PL.A", after="LM.A"), lm(s).update(after="LM.B")), "LM.A", "come round to itself")
    change(lambda s: lm(s)["counts"].update(by="y7"), "LM.A", "counts by 'y7', which is not a phase")
    change(lambda s: lm(s)["counts"].pop("standing"), "LM.A", "counts is the thickness")
    change(lambda s: lm(s).update(to_m=3.7), "LM.A", "to_m 3.7 runs off the end of R.A", "3.600 m long")
    change(lambda s: lm(s).update(from_m=-0.2), "LM.A", "from_m -0.2 runs off the end of R.A")
    change(lambda s: lm(s).update(from_m=1.0, to_m=1.0), "LM.A", "from_m and to_m are the same place")
    change(lambda s: lm(s).update(from_m=None, to_m=None), "LM.A", "from its far end to its far end")
    change(lambda s: lm(s).update(from_m=3.7, to_m=1.0), "LM.A", "from_m 3.7 runs off the end of R.A")  # against its line, still on it or refused
    change(lambda s: lm(s).update(side="top"), "LM.A", "side 'top'")
    change(lambda s: lm(s).update(gap_m=-0.01), "LM.A", "gap_m")
    change(lambda s: lm(s).update(tie_every_m=0), "LM.A", "tie_every_m")
    change(lambda s: bd(s)["joins"][1].update(at_m=3.65), "BD.1", "its end at 3.65 m is off LM.B, which runs 3.600 m")
    change(lambda s: lm(s).update(to_m=2.0), "BD.1", "is off LM.A, which runs 2.000 m")  # a member shortened leaves its bond's end off it
    change(lambda s: bd(s)["joins"].append({"living": "LM.A", "at_m": 1.0}), "BD.1", "joins exactly two things")
    change(lambda s: bd(s).update(joins=[{"living": "LM.A", "at_m": 1.0}]), "BD.1", "joins exactly two things")
    change(lambda s: bd(s).update(joins=[{"line": "R.A", "at_m": 1.0}, {"line": "R.B", "at_m": 1.0}]), "BD.1", "joins two lines")
    change(lambda s: bd(s).update(joins=[{"living": "LM.A", "at_m": 1.0}, {"living": "LM.A", "at_m": 2.0}]), "BD.1", "joins LM.A to itself")
    change(lambda s: bd(s)["joins"][0].update(line="R.A"), "BD.1", "not both or neither")
    change(lambda s: bd(s)["joins"][0].update(living="LM.C"), "BD.1", "'LM.C' is not on a living member")
    change(lambda s: bd(s).update(joins=[{"living": "LM.A", "at_m": 1.0}, {"line": "R.B", "at_m": 4.0}]), "BD.1", "its end at 4.0 m is off R.B")
    change(lambda s: bd(s).update(how="grafted"), "BD.1", "how 'grafted'")
    change(lambda s: bd(s).update(held_by="glued"), "BD.1", "held_by 'glued'")
    change(lambda s: bd(s).update(bark="peeled"), "BD.1", "bark 'peeled'")
    change(lambda s: bd(s)["plan"][1].update(by="y3", state="grown_over") or bd(s)["plan"][0].update(by="y5"), "BD.1", "phases are out of order")
    change(lambda s: bd(s)["plan"][1].update(state="knitting"), "BD.1", "state 'knitting' is not one of")
    change(lambda s: bd(s)["plan"][1].update(state="merged_wood"), "BD.1", "state 'merged_wood' is not one of")
    change(lambda s: bd(s)["plan"][2].pop("test"), "BD.1", "tested by y10 and names no test")
    change(lambda s: bd(s)["plan"][2].update(test={"what": " "}), "BD.1", "names no test")
    change(lambda s: bd(s)["plan"][1].update(by="y15"), "BD.1", "grown_over by 'y15', which is not a phase")
    change(lambda s: bd(s)["plan"].__setitem__(1, {"state": "held", "by": "y5"}), "BD.1", "goes back down, or stays on, the ladder")
    change(lambda s: bd(s)["plan"].insert(1, {"state": "parted", "by": "y3"}), "BD.1", "goes on after parted")
    change(lambda s: bd(s).update(plan=[]), "BD.1", "its plan is a list of steps")
    change(lambda s: ph(s).reverse(), "phases are in order of year", "y5 (year 5) comes after y10 (year 10)")
    change(lambda s: ph(s).append({"id": "y10b", "name": "Year 10 again", "year": 10}), "y10b", "is the same year as y10")
    change(lambda s: ph(s).append({"id": "y10", "name": "Year 11", "year": 11}), "y10", "2 things have this id")
    change(lambda s: ph(s).append({"id": "y11", "name": "Year 11", "year": 10.5}), "y11", "a whole count of growing seasons")
    change(lambda s: s.plants[0].update(cut="topped"), "PL.A", "cut 'topped'")
    change(lambda s: s.plants[0]["stock"].update(diameter_mm=0), "PL.A", "stock: diameter_mm")
    change(lambda s: s.plants[0]["stock"].pop("standing"), "PL.A", "stock: its standing")
    change(lambda s: (s.living_members.pop(0), s.plants[0].pop("stock")), "PL.A", "at least one thing to climb")  # a plant that is trained as nothing, climbs nothing and is no tree to be trained


def test_a_living_member_s_run_is_worked_out():
    s = crossed()
    a, b = (structure.living_record(s, m) for m in s.living_members)
    line = structure.as_filed(s.lines[0])
    for k, point in enumerate(a["points_m"]):  # on the depth- face, the bark on it, the centre half the stock's 30 mm out
        st = line.path.station_at(line.path.length * k / (len(a["points_m"]) - 1))
        assert math.dist(point, add(st.point, mul(st.depth_axis, -(0.11 + 0.015)))) < 2e-4, k
    assert abs(b["points_m"][0][1] - -(0.11 + 0.03 + 0.015)) < 1e-6  # the second stands its 30 mm gap off
    assert a["centre_at_mm"] == 30 and abs(a["length_m"] - 3.6) < 1e-3
    assert abs(a["tightest_bend_m"] - 8.5) < 0.01, a["tightest_bend_m"]  # off the face across the plane of the bend, so bent as its rib
    # on the side face towards the centre of its bend, a stem's bend is its rib's less how far in it lies
    radius = structure.living_record(s, dict(s.living_members[0], side="width+"))["tightest_bend_m"]
    assert abs(radius - (8.5 - (0.04 + 0.015))) < 0.002, radius
    # a straight run has no bend; a stock with no diameter leaves the points on the line the bark is tied along
    s.plants[0]["stock"]["diameter_mm"] = None
    bare = structure.living_record(s, s.living_members[0])
    assert bare["centre_at_mm"] is None and abs(bare["points_m"][0][1] - -0.11) < 1e-6
    straight = Structure(name="straight", lines=[Member("S", "primary", 0.08, 0.22, BezierPath([Anchor((0, 0, 0), (0, 0, 0), (0, 0, 1), (0, 1, 0)), Anchor((0, 0, 3), (0, 0, 2), (0, 0, 3), (0, 1, 0))]))],
                         beds=[{"id": "bed", "at_m": [0, -0.3, 0], "radius_m": 0.3}], plants=[{"id": "P", "taxon": "salix-alba", "bed": "bed", "climbs": []}])
    run = structure.living_record(straight, {"id": "L", "plant": "P", "along": "S", "from_m": 0.5, "to_m": 2.5, "side": "depth+", "gap_m": 0.01, "after": None, "tie_every_m": None, "counts": None})
    assert run["tightest_bend_m"] is None and run["tightest_bend_at_m"] is None and abs(run["length_m"] - 2.0) < 1e-9
    assert run["points_m"][0] == [0.0, 0.12, 0.5] and run["points_m"][-1] == [0.0, 0.12, 2.5]
    # along a cable it lies on the cable, from where it starts along it
    straight.cables = [{"id": "S.c1", "kind": "along", "line": "S", "from_m": 0.0, "to_m": None, "side": "width+", "off_m": 0.05, "diameter_mm": 4, "standing": {"status": "guess", "source": "a test"}}]
    on_cable = {"id": "L", "plant": "P", "along": "S.c1", "from_m": 1.0, "to_m": None, "side": None, "gap_m": None, "after": None, "tie_every_m": None, "counts": None}
    assert structure.faults(_replace(straight, living_members=[on_cable])) == []
    run = structure.living_record(straight, on_cable)
    assert run["points_m"][0] == [0.09, 0.0, 1.0] and abs(run["length_m"] - 2.0) < 1e-9
    assert any("side and gap_m are for a member along a line" in f for f in structure.faults(_replace(straight, living_members=[dict(on_cable, side="depth+")])))
    against = dict(on_cable, from_m=None, to_m=1.0)  # against the cable, from its far end
    assert structure.faults(_replace(straight, living_members=[against])) == []
    run = structure.living_record(straight, against)
    assert run["points_m"][0] == [0.09, 0.0, 3.0] and run["points_m"][-1] == [0.09, 0.0, 1.0] and abs(run["length_m"] - 2.0) < 1e-9


def test_a_member_may_run_against_its_line_and_is_worked_out_in_the_order_it_grows():
    s = crossed()
    forward = dict(s.living_members[0], from_m=0.5, to_m=3.0)
    back = dict(s.living_members[0], from_m=3.0, to_m=0.5)
    whole_back = dict(s.living_members[0], from_m=None, to_m=0.0)
    assert structure.faults(_replace(s, living_members=[back, s.living_members[1]], bonds=[])) == []
    there, here, whole = (structure.living_record(s, m) for m in (forward, back, whole_back))
    line = structure.as_filed(s.lines[0])
    far = add(line.path.station_at(line.path.length).point, mul(line.path.station_at(line.path.length).depth_axis, -(0.11 + 0.015)))
    assert math.dist(whole["points_m"][0], far) < 2e-4  # its first point is at the line's far end
    assert here["points_m"] == there["points_m"][::-1] and abs(here["length_m"] - there["length_m"]) < 1e-9
    assert abs(here["tightest_bend_m"] - there["tightest_bend_m"]) < 1e-6
    # its tightest bend is measured from where it starts, the way it grows (the same place on the timber either way)
    assert abs(here["tightest_bend_at_m"] - (2.5 - there["tightest_bend_at_m"])) < 0.03, (here["tightest_bend_at_m"], there["tightest_bend_at_m"])
    # a bond's end is from where the member starts: 0.5 m along a member that starts at 3.0 m and runs back is 2.5 m along its line
    bond = {"id": "B", "joins": [{"living": "LM.A", "at_m": 0.5}, {"line": "R.B", "at_m": 1.0}], "how": "crossed", "held_by": "tied", "bark": "left", "plan": [{"state": "held", "by": "y0"}]}
    end = structure.bond_ends(_replace(s, living_members=[back, s.living_members[1]]), bond)[0]
    st = line.path.station_at(2.5)
    assert math.dist(end["point"], add(st.point, mul(st.depth_axis, -(0.11 + 0.015)))) < 2e-4
    assert sum(a * b for a, b in zip(end["tangent"], st.tangent)) < -0.999  # and it runs the way it grows, down its line


def test_a_bond_s_ends_gap_and_angle_are_worked_out():
    s = crossed()
    bond = structure.bond_record(s, s.bonds[0])
    assert bond["gap_mm"] == 0.0 and bond["gap_unknown"] is None  # the second lies its stock's thickness off, so their barks touch where they cross
    one, two = bond["ends_m"]
    assert abs(one[0] - 1.2) < 1e-3 and abs(two[0] - 1.2) < 1e-3 and abs(one[1] - -0.125) < 1e-6 and abs(two[1] - -0.155) < 1e-6
    ta, tb = (structure.as_filed(m).path.station_at(at).tangent for m, at in zip(s.lines, CROSS_AT))
    assert abs(bond["angle_deg"] - math.degrees(math.acos(abs(sum(x * y for x, y in zip(ta, tb)))))) < 0.01
    s.living_members[1]["gap_m"] = 0.0  # both on the face: they would pass through each other by a stock's thickness
    assert structure.bond_record(s, s.bonds[0])["gap_mm"] == -30.0
    s.plants[1]["stock"]["diameter_mm"] = None
    bare = structure.bond_record(s, s.bonds[0])
    assert bare["gap_mm"] is None and "PL.B has no stock diameter" in bare["gap_unknown"]
    # a stem held to a timber: from its bark to the timber's face
    s = crossed()
    s.bonds[0]["joins"][1] = {"line": "R.B", "at_m": CROSS_AT[1]}
    held = structure.bond_record(s, s.bonds[0])
    assert held["gap_mm"] == 0.0 and abs(held["ends_m"][1][1]) < 1e-6
    s.bonds[0]["joins"][1]["at_m"] = 7.0
    assert structure.bond_record(s, s.bonds[0])["ends_m"] is None  # off its line: nothing is worked out


def test_a_bond_moves_with_its_rib():
    s = crossed()
    before = structure.bond_record(s, s.bonds[0])
    line = s.lines[0]
    shifted = BezierPath(Anchor(add(a.co, (0.0, 0.0, 0.1)), add(a.handle_left, (0.0, 0.0, 0.1)), add(a.handle_right, (0.0, 0.0, 0.1)), a.depth_axis) for a in line.path.anchors)
    s.lines[0] = _replace(line, path=shifted)
    after = structure.bond_record(s, s.bonds[0])
    assert abs(after["ends_m"][0][2] - before["ends_m"][0][2] - 0.1) < 1e-4 and after["ends_m"][1] == before["ends_m"][1]
    assert after["gap_mm"] > 50.0  # the two stems are now apart where the bond says they meet


def test_the_record_refuses_what_nobody_could_have_seen():
    from bower import record as R

    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(crossed(), tmp)

        def refused(line, *words):
            try:
                R.add(folder, line)
            except R.RecordError as error:
                assert all(word in str(error) for word in words), f"{error} does not say {words}"
                return
            raise AssertionError(f"{line} was taken")

        taped = {"on": "2029-06-12", "about": "LM.A", "at_m": 1.2, "diameter_mm": 41, "by": "tape"}
        seen = {"on": "2031-05-02", "about": "BD.1", "state": "grown_over", "by": "seen"}
        R.add(folder, taped)
        R.add(folder, seen)
        refused({"on": "2034-09-20", "about": "BD.1", "state": "tested", "by": "seen"}, "tested names its test")
        refused({"on": "2034-09-20", "about": "BD.1", "state": "tested", "by": "pulled", "test": {"what": "pulled apart", "result": "gave at 2 kN"}}, "tested names its test")
        refused({"on": "2033-05-02", "about": "BD.1", "state": "merged_wood", "by": "seen"}, "merged_wood shows only in a cut section")
        refused({"on": "2033-05-02", "about": "BD.1", "state": "shared_ring", "by": "seen"}, "shared_ring shows only in a cut section")
        refused({"on": "2033-05-02", "about": "BD.1", "state": "knitting", "by": "seen"}, "state 'knitting'")
        refused({"on": "2033-05-02", "about": "LM.A", "state": "held", "by": "seen"}, "'LM.A' is not a bond")
        refused({"on": "2033-05-02", "about": "BD.1", "at_m": 1.0, "diameter_mm": 50, "by": "tape"}, "'BD.1' is not a living member")
        refused(dict(taped, at_m=3.7), "at_m 3.7 is off LM.A, which runs 3.600 m")
        refused(dict(taped, on="12 June 2029"), "YYYY-MM-DD")
        refused(dict(taped, state="held"), "one of them only")
        refused({k: v for k, v in taped.items() if k != "by"}, "how it was known")
        cut = {"on": "2033-05-02", "about": "BD.1", "state": "merged_wood", "by": "cut"}
        tested = {"on": "2034-09-20", "about": "BD.1", "state": "tested", "by": "pulled", "test": {"what": "pulled apart square to the face", "result": "gave at 2 kN", "source": "made up for a test"}}
        R.add(folder, cut)
        R.add(folder, tested)
        assert R.read(folder, structure.read(folder)) == [taped, seen, cut, tested]  # in the order added
        # what is there is never rewritten: a line put in by hand that is wrong stops the record being read, or added to
        with open(folder / R.RECORD_FILE, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"on": "2035-01-01", "about": "BD.1", "state": "shared_ring", "by": "seen"}) + "\n")
        refused(taped, "line 5", "shared_ring shows only in a cut section")
        assert (folder / R.RECORD_FILE).read_text(encoding="utf-8").count("\n") == 5



def test_a_line_s_faces_are_said_in_words():
    post = structure.faces(small(), "P.1")  # a post leaning out from its module: two faces turn as it rises
    assert sorted(post["faces"][f]["word"] for f in structure.SIDES) == sorted(structure.FACE_WORDS[2:]) or {post["up"], post["down"]} <= set(structure.SIDES)
    assert post["towards the middle"] != post["away from the middle"] and post["faces"][post["towards the middle"]]["word"] == "towards the middle"
    assert set(post["turns"]) == {"depth+", "depth-"} and all(t["deg"] > structure.FACE_TURNS_DEG for t in post["turns"].values())
    assert post["turns"]["depth+"]["start"] == "away from the middle" and post["turns"]["depth+"]["end"] == "down"
    rib = structure.faces(crossed(), "R.A")  # a leaning rib, its faces steady along it
    assert rib["towards the middle"] == "width+" and rib["away from the middle"] == "width-" and not rib["turns"]
    assert {rib["faces"]["depth+"]["word"], rib["faces"]["depth-"]["word"]} == {"clockwise", "anticlockwise"}
    s = crossed()
    assert structure.face_named(s, "R.A", "towards-middle") == "width+" and structure.face_named(s, "R.A", "away") == "width-" and structure.face_named(s, "R.A", "sideways") is None


def test_a_line_may_be_there_for_some_phases_only():
    s = _replace(crossed(), line_phases={"R.B": {"from": None, "until": "y10"}})
    assert structure.faults(s) == []
    first, last = s.phases[0]["id"], "y10"
    assert structure.present(s, "R.B", first) and not structure.present(s, "R.B", last) and structure.present(s, "R.A", last)
    assert structure.lines_in(s, first) == ["R.A", "R.B"] and structure.lines_in(s, last) == ["R.A"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(s, tmp)
        record = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        assert record["lines"] == {"R.B": {"phases": {"from": None, "until": "y10"}}}
        assert structure.read(folder).line_phases == s.line_phases
        plain = Path(tmp) / "plain" / "crossed"
        structure.write(crossed(), plain)
        assert "lines" not in json.loads((plain / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))  # a structure without it is written as before
    for stay, words in (({"from": "y10", "until": first}, "not later than"), ({"from": "y99", "until": None}, "not a phase"),
                        ({"until": None, "when": "always"}, "nothing else"), ("always", "each a phase id or null")):
        assert any(w in f for f in structure.faults(_replace(s, line_phases={"R.B": stay})) for w in [words]), (stay, structure.faults(_replace(s, line_phases={"R.B": stay})))
    assert any("not a line of this structure" in f for f in structure.faults(_replace(s, line_phases={"R.Z": {"from": None, "until": None}})))


def test_a_sensor_is_on_a_line_a_stem_or_a_bond():
    s = crossed()
    s.sensors = [{"id": "SN.1", "on": "R.A", "at_m": 1.0, "reads": "movement"}, {"id": "SN.2", "on": s.living_members[0]["id"], "at_m": 0.5, "reads": "strain", "note": "a test"},
                 {"id": "SN.3", "on": s.bonds[0]["id"], "reads": "sap"}]
    assert structure.faults(s) == []
    assert structure.sensor_point(s, s.sensors[0]) == [round(c, 4) for c in structure.as_filed(s.lines[0]).path.station_at(1.0).point]
    assert all(len(structure.sensor_point(s, x)) == 3 for x in s.sensors)
    with tempfile.TemporaryDirectory() as tmp:
        folder = _written(s, tmp)
        assert structure.read(folder).sensors == s.sensors
    for sensor, words in (({"id": "SN.9", "on": "R.Z", "at_m": 1.0, "reads": "movement"}, "not a line, a living member or a bond"),
                          ({"id": "SN.9", "on": "R.A", "at_m": 99.0, "reads": "movement"}, "99 m along R.A"),
                          ({"id": "SN.9", "on": "R.A", "reads": "movement"}, "how far along R.A"),
                          ({"id": "SN.9", "on": "R.A", "at_m": 1.0, "reads": "smell"}, "not one of"),
                          ({"id": "SN.9", "on": s.bonds[0]["id"], "at_m": 1.0, "reads": "sap"}, "has no at_m")):
        faults = structure.faults(_replace(s, sensors=[sensor]))
        assert any(words in f and f.startswith("SN.9") for f in faults), (words, faults)


def run_all(names: dict, after=None) -> None:
    """Run every test_ in a file's globals, each to its end whatever the others do; then, as the last lines, each failing test's name and
    the assertion's own message (or, where it gives none, the line that failed), so that the tail of a log says what failed. Exits 1 on any failure."""
    import traceback

    tests = [fn for name, fn in sorted(names.items()) if name.startswith("test_") and callable(fn)]
    failed = []
    import re as _re

    written = set(_re.findall(r"^def (test_\w+)\(", Path(names["__file__"]).read_text(encoding="utf-8"), _re.M)) if names.get("__file__") else set()
    unrun = sorted(written - {fn.__name__ for fn in tests})
    if unrun:  # tests written below the runner would never run
        failed.append(f"FAILED  the runner: {len(unrun)} tests are written below `if __name__ == \"__main__\"` and are not run: {', '.join(unrun[:5])}")
    for fn in tests:
        try:
            fn()
        except BaseException as e:  # noqa: BLE001 - a test's own SystemExit or KeyboardInterrupt is passed on below
            if isinstance(e, KeyboardInterrupt):
                raise
            traceback.print_exc()
            frame = traceback.extract_tb(e.__traceback__)[-1]
            said = str(e).strip() or f"(no message) at {Path(frame.filename).name}:{frame.lineno}: {(frame.line or '').strip()}"
            failed.append(f"FAILED  {fn.__name__}: {type(e).__name__}: {said}")
            continue
        print(f"ok  {fn.__name__}")
    if after is not None:
        after()
    print(f"{len(tests) - len(failed) + bool(unrun)} passed, {len(failed)} failed")
    for line in failed:
        print(line[:2000])
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    run_all(globals())
